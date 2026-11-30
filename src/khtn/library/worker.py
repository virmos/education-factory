"""Independent library worker pool, reusing durable lease/fence semantics."""

import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from uuid import UUID, uuid5, NAMESPACE_URL
from khtn.config import Settings, local_settings
from khtn.domain.errors import DomainError, require
from khtn.persistence.db import Database
from khtn.persistence import jobs
from khtn.worker import worker_actor
from khtn.library import service
from psycopg.types.json import Jsonb


def extract_isolated(raw, extension):
    # No inherited environment (DB DSNs, provider keys, session tokens). Resource
    # limits live inside the executable parser; a wall deadline bounds subprocesses.
    script = Path(__file__).with_name("extraction.py")
    require(
        shutil.which("bwrap"),
        "EXTRACTION_SANDBOX_UNAVAILABLE",
        "Bộ xử lý cần sandbox Linux; liên hệ người vận hành.",
        503,
    )
    sandbox = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind",
        "/lib",
        "/lib",
        "--ro-bind",
        "/lib64",
        "/lib64",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        str(script),
        "/extract.py",
        os.path.realpath(sys.executable),
        "-I",
        "/extract.py",
        extension,
    ]
    process = subprocess.run(
        sandbox,
        input=raw,
        capture_output=True,
        timeout=50,
        env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
        start_new_session=True,
    )
    try:
        output = json.loads(process.stdout)
    except (ValueError, UnicodeDecodeError):
        raise DomainError("EXTRACTION_FAILED", "Không thể đọc tệp. Hãy kiểm tra tệp hoặc thử lại.", 422)
    require(
        not process.returncode and "error_code" not in output,
        output.get("error_code", "EXTRACTION_FAILED"),
        "Không thể trích xuất; bản quét cần OCR trước khi tải lại.",
        422,
    )
    return output


def run_once(db, settings, tenant, kind="LIBRARY_EXTRACT"):
    with db.transaction(worker_actor(tenant)) as c:
        job = jobs.claim(c, tenant, kinds=[kind])
    if not job:
        return None
    actor = worker_actor(tenant, job["actor_id"])
    started = time.monotonic()
    try:
        if kind != "LIBRARY_EXTRACT":
            process_job = None
            if kind == "LIBRARY_GRAPH":
                from khtn.library.graph import process_job
            else:
                from khtn.library.questions import process_job

            from khtn.library.accounting import session

            with session(db, actor, job):
                return process_job(db, settings, actor, job)
        payload = job["payload"]
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            d, v = service.version(c, actor, UUID(payload["document_id"]), UUID(payload["version_id"]))
            require(
                d["state"] == "ACTIVE" and d["current_version"] == v["id"],
                "SOURCE_UNAVAILABLE",
                "Nguồn đã thay đổi.",
                409,
            )
            from khtn.library import objects

            raw = objects.read(c, actor.tenant_id, v, settings, promote=True)
            revision = d["revision"]
            c.execute(
                "UPDATE library_versions SET state='RUNNING',error_code=NULL WHERE tenant_id=%s AND id=%s",
                (tenant, v["id"]),
            )
        require(
            hashlib.sha256(raw).hexdigest() == v["sha256"],
            "CONTENT_HASH_MISMATCH",
            "Tệp gốc không khớp mã kiểm tra.",
            409,
        )
        output = extract_isolated(raw, v["media_type"])
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            d, current = service.version(
                c, actor, UUID(payload["document_id"]), UUID(payload["version_id"]), lock=True
            )
            require(
                d["revision"] == revision and d["state"] == "ACTIVE" and d["current_version"] == v["id"],
                "SOURCE_CHANGED",
                "Nguồn hoặc quyền đã thay đổi trong khi xử lý.",
                409,
            )
            c.execute("DELETE FROM library_passages WHERE tenant_id=%s AND version_id=%s", (tenant, v["id"]))
            for n, passage in enumerate(output["passages"], 1):
                text = passage["text"]
                c.execute(
                    "INSERT INTO library_passages(tenant_id,id,version_id,ordinal,location,text,sha256) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                    (
                        tenant,
                        uuid5(NAMESPACE_URL, f"khtn:{tenant}:{v['id']}:{n}"),
                        v["id"],
                        n,
                        Jsonb(passage["location"]),
                        text,
                        hashlib.sha256(text.encode()).hexdigest(),
                    ),
                )
            c.execute(
                "UPDATE library_versions SET state='READY',error_code=NULL,extraction_version=%s,page_count=%s,passage_count=%s "
                "WHERE tenant_id=%s AND id=%s",
                (
                    output["extraction_version"],
                    output["page_count"],
                    len(output["passages"]),
                    tenant,
                    v["id"],
                ),
            )
            c.execute(
                "UPDATE durable_jobs SET metrics=metrics || %s WHERE tenant_id=%s AND id=%s",
                (
                    Jsonb(
                        {
                            "processing_ms": round((time.monotonic() - started) * 1000, 2),
                            "pages": output["page_count"],
                            "passages": len(output["passages"]),
                            "bytes": len(raw),
                        }
                    ),
                    tenant,
                    job["id"],
                ),
            )
            jobs.finish(c, job, "READY", result_id=v["id"])
        return {"id": str(job["id"]), "state": "READY"}
    except Exception as exc:
        from khtn.library.admission import CapacityWait, defer

        if isinstance(exc, CapacityWait):
            try:
                with db.transaction(actor) as c:
                    defer(c, job, exc)
            except DomainError as fence_error:
                if fence_error.code != "LEASE_LOST":
                    raise
                return {"id": str(job["id"]), "state": "LEASE_LOST"}
            return {
                "id": str(job["id"]),
                "state": "RETRY",
                "error_code": exc.code,
                "retry_after": exc.retry_after,
            }
        code = exc.code if isinstance(exc, DomainError) else "WORKER_ERROR"
        if code == "LEASE_LOST":
            return {"id": str(job["id"]), "state": "LEASE_LOST"}
        retryable = not isinstance(exc, DomainError) or exc.status == 503
        state = ("FAILED" if job["attempts"] >= 5 else "RETRY") if retryable else "BLOCKED"
        try:
            with db.transaction(actor) as c:
                jobs.finish(c, job, state, error_code=code)
                if job["payload"].get("revalidate_question_id") and state != "RETRY":
                    c.execute(
                        "UPDATE library_questions SET validation=%s WHERE tenant_id=%s AND id=%s AND revision=%s",
                        (
                            Jsonb({"supported": False, "reason": code}),
                            tenant,
                            UUID(job["payload"]["revalidate_question_id"]),
                            job["payload"]["expected_revision"],
                        ),
                    )
                if kind == "LIBRARY_EXTRACT":
                    c.execute(
                        "UPDATE library_versions SET state=%s,error_code=%s WHERE tenant_id=%s AND id=%s AND state!='DELETED'",
                        (state, code, tenant, UUID(job["payload"]["version_id"])),
                    )
        except DomainError as fence_error:
            if fence_error.code != "LEASE_LOST":
                raise
        return {"id": str(job["id"]), "state": state, "error_code": code}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--tenant", type=UUID, action="append", required=True)
    parser.add_argument("--kind", choices=["extract", "generate", "map", "graph", "cleanup"], default="extract")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    settings = local_settings() if args.local else Settings()
    db = Database(settings)
    db.open()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    try:
        while not stop.is_set():
            # One job per tenant per round prevents a busy tenant starving others.
            for tenant in args.tenant:
                if args.kind == "cleanup":
                    from khtn.library.objects import cleanup_once

                    result = cleanup_once(db, settings, tenant)
                else:
                    result = run_once(db, settings, tenant, "LIBRARY_" + args.kind.upper())
                if result:
                    print(json.dumps(result), flush=True)
            if args.once:
                break
            stop.wait(0.25)
    finally:
        db.close()


if __name__ == "__main__":
    main()
