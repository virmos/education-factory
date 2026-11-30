"""Local synthetic tenant-load evidence, never a production capacity claim."""

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from uuid import uuid4
import httpx
from scripts.rehearse_handoff_isolated import isolated_runtime, _config, _dsn
from scripts.seed_mvc import fixture_id
from scripts.library_fixtures import text_pdf


def percentile(values, p):
    return sorted(values)[min(len(values) - 1, int((len(values) - 1) * p))]


def benchmark(output):
    output.mkdir(parents=True, exist_ok=True)
    if (output / "benchmark.json").exists():
        raise RuntimeError("Refusing to overwrite evidence")
    result = {
        "environment": {
            "kind": "isolated-local-synthetic",
            "platform": platform.platform(),
            "cpu": platform.processor(),
            "logical_cpus": os.cpu_count(),
            "python": sys.version,
            "httpx": httpx.__version__,
        },
        "production_capacity_verified": False,
        "assumptions": {"registered_teachers": 3000, "schools": 100},
        "measured_fixture": {
            "tenants": 2,
            "teachers": 2,
            "documents": 50,
            "passages": 100000,
            "concurrent_clients": 30,
            "queue_burst_documents_per_tenant": 5,
            "queue_burst_workers": 10,
        },
        "checks": {},
    }
    config = _config()
    with isolated_runtime(config, import_results=False) as (origin, database):
        clients = []
        documents = []
        ingestion = []
        baseline_jobs = []
        env = {
            **os.environ,
            "KHTN_MODE": "synthetic",
            "KHTN_DATABASE_URL": _dsn(config, database, "khtn_runtime"),
            "KHTN_IDENTITY_DATABASE_URL": _dsn(config, database, "khtn_identity"),
            "KHTN_PUBLIC_ORIGIN": origin,
        }

        def worker(tenant, kind="extract"):
            p = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "khtn.library.worker",
                    "--tenant",
                    str(fixture_id(tenant)),
                    "--kind",
                    kind,
                    "--once",
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if p.returncode:
                raise RuntimeError("Worker failed: " + p.stderr[:500])
            output = p.stdout.strip()
            return json.loads(output) if output else None

        tenant_specs = [("school-demo", "teacher-khtn"), ("school-control", "control-teacher")]
        baseline_documents_per_tenant = 20
        burst_documents_per_tenant = 5

        def source_text(tenant, i, label):
            return "\n\n".join(
                f"Density is mass divided by volume. {label} {tenant} fixture {i} paragraph {j}."
                for j in range(2000)
            )

        def upload_source(client, tenant, i, label):
            text = source_text(tenant, i, label)
            upload = client.post(
                "/api/v1/library/documents",
                headers={"Idempotency-Key": str(uuid4())},
                json={
                    "title": f"{label.title()} {tenant} source {i}",
                    "filename": "notes.txt",
                    "content_base64": base64.b64encode(text.encode()).decode(),
                },
            )
            upload.raise_for_status()
            return upload.json()

        def queue_wait_snapshot(job_refs):
            values = []
            usage_values = []
            for tenant_index, job_id in job_refs:
                job = clients[tenant_index].get("/api/v1/library/jobs/" + str(job_id))
                job.raise_for_status()
                metrics = job.json().get("metrics") or {}
                if metrics.get("queue_wait_ms") is None:
                    raise RuntimeError(f"Missing queue-wait metric for {job_id}")
                values.append(float(metrics["queue_wait_ms"]))
            for client in clients:
                usage = client.get("/api/v1/library/usage")
                usage.raise_for_status()
                usage_values.extend(
                    float(row["queue_wait_p95_ms"])
                    for row in usage.json()["items"]
                    if row.get("queue_wait_p95_ms") is not None
                )
            return {
                "p95_ms": percentile(values, 0.95) if values else None,
                "samples": len(values),
                "usage_p95_ms": max(usage_values) if usage_values else None,
            }

        for tenant, subject in tenant_specs:
            client = httpx.Client(base_url=origin, headers={"Origin": origin}, timeout=60)
            auth = client.post("/api/v1/auth/demo", json={"subject": subject})
            auth.raise_for_status()
            client.headers["X-CSRF-Token"] = auth.json()["csrf_token"]
            clients.append(client)
            owned = []
            for i in range(baseline_documents_per_tenant):
                start = time.monotonic()
                document = upload_source(client, tenant, i, "original")
                owned.append(document)
                baseline_jobs.append((tenant_specs.index((tenant, subject)), document["job_id"]))
                state = worker(tenant)
                if state["state"] != "READY":
                    raise RuntimeError(str(state))
                ingestion.append((time.monotonic() - start) * 1000)
            documents.append(owned)

        sequential_queue_wait = queue_wait_snapshot(baseline_jobs)
        burst_specs = [
            (tenant_index, i)
            for tenant_index, (tenant, _subject) in enumerate(tenant_specs)
            for i in range(burst_documents_per_tenant)
        ]
        burst_jobs = []

        def burst_upload(spec):
            tenant_index, i = spec
            tenant = tenant_specs[tenant_index][0]
            return tenant_index, upload_source(clients[tenant_index], tenant, i, "burst")

        burst_upload_start = time.monotonic()
        with ThreadPoolExecutor(max_workers=len(burst_specs)) as pool:
            for tenant_index, document in pool.map(burst_upload, burst_specs):
                documents[tenant_index].append(document)
                burst_jobs.append((tenant_index, document["job_id"]))
        burst_upload_seconds = time.monotonic() - burst_upload_start

        burst_worker_start = time.monotonic()
        with ThreadPoolExecutor(max_workers=len(burst_specs)) as pool:
            burst_results = list(pool.map(worker, [tenant_specs[index][0] for index, _ in burst_specs]))
        burst_worker_seconds = time.monotonic() - burst_worker_start
        if len([item for item in burst_results if item]) != len(burst_specs) or any(
            item is None or item["state"] != "READY" for item in burst_results
        ):
            raise RuntimeError(f"Burst worker did not finish every document: {burst_results}")
        burst_queue_wait = queue_wait_snapshot(burst_jobs)
        result["queue_wait"] = {
            "scope": "20 sequential documents per tenant plus controlled 10-document two-tenant burst",
            "p95_ms": burst_queue_wait["p95_ms"],
            "samples": burst_queue_wait["samples"],
            "target_p95_ms": 120000,
            "sequential": {
                **sequential_queue_wait,
                "target_p95_ms": 10000,
                "scope": "20 sequential upload/claim documents per tenant",
            },
            "burst": {
                **burst_queue_wait,
                "target_p95_ms": 120000,
                "documents": len(burst_specs),
                "workers": len(burst_specs),
                "upload_seconds": burst_upload_seconds,
                "worker_seconds": burst_worker_seconds,
                "scope": "10-document two-tenant upload burst with 10 independent workers",
            },
        }
        raw = text_pdf(100)
        uploaded = clients[0].post(
            "/api/v1/library/documents",
            headers={"Idempotency-Key": str(uuid4())},
            json={
                "title": "100-page original benchmark",
                "filename": "hundred.pdf",
                "content_base64": base64.b64encode(raw).decode(),
            },
        )
        uploaded.raise_for_status()
        start = time.monotonic()
        worker("school-demo")
        pdf_seconds = time.monotonic() - start
        result["ingestion"] = {
            "text_document_2000_passages_p95_ms": percentile(ingestion, 0.95),
            "pdf100_seconds": pdf_seconds,
            "pdf_pages_per_second": 100 / pdf_seconds,
        }
        bodies = [
            {
                "selections": [{"document_id": owned[0]["id"], "version_id": owned[0]["version_id"]}],
                "settings": {"topic": "Density", "level": "8", "language": "en", "count": 1},
            }
            for owned in documents
        ]

        def request(i):
            tenant = i % 2
            start = time.monotonic()
            if i % 3 == 0:
                r = clients[tenant].get("/api/v1/library/documents")
                kind = "metadata"
            elif i % 3 == 1:
                r = clients[tenant].post("/api/v1/library/search", json=bodies[tenant])
                kind = "retrieval"
            else:
                r = clients[tenant].get("/api/v1/library/documents/" + documents[1 - tenant][0]["id"])
                kind = "denial"
            elapsed = (time.monotonic() - start) * 1000
            if kind == "denial":
                assert r.status_code == 404
            else:
                assert r.status_code == 200, r.text[:200]
                if kind == "metadata":
                    assert all(
                        row["owner_id"] == r.json()["items"][0]["owner_id"] for row in r.json()["items"]
                    )
                if kind == "retrieval":
                    assert all(row["document_id"] == documents[tenant][0]["id"] for row in r.json()["items"])
            return kind, elapsed, r.status_code

        start = time.monotonic()
        with ThreadPoolExecutor(max_workers=30) as pool:
            requests = list(pool.map(request, range(300)))
        result["load"] = {"requests": len(requests), "seconds": time.monotonic() - start, "results": {}}
        for kind in ["metadata", "retrieval", "denial"]:
            values = [ms for k, ms, status in requests if k == kind]
            result["load"]["results"][kind] = {
                "count": len(values),
                "p50_ms": percentile(values, 0.5),
                "p95_ms": percentile(values, 0.95),
                "p99_ms": percentile(values, 0.99),
            }
        generation = clients[0].post(
            "/api/v1/library/generations", headers={"Idempotency-Key": str(uuid4())}, json=bodies[0]
        )
        generation.raise_for_status()
        start = time.monotonic()
        generated = worker("school-demo", "generate")
        generation_seconds = time.monotonic() - start
        result["generation"] = {
            "seconds": generation_seconds,
            "emitted": generated.get("emitted_count"),
            "provider": "local-extractive-v1",
        }
        result["checks"] = {
            "metadata_p95_under_500ms": result["load"]["results"]["metadata"]["p95_ms"] < 500,
            "retrieval_p95_under_750ms": result["load"]["results"]["retrieval"]["p95_ms"] < 750,
            "pdf_at_least_5pages_per_second": 100 / pdf_seconds >= 5,
            "generation_under_60s": generation_seconds < 60,
            "queue_wait_sequential_p95_under_10s": result["queue_wait"]["sequential"]["p95_ms"] is not None
            and result["queue_wait"]["sequential"]["p95_ms"] < result["queue_wait"]["sequential"]["target_p95_ms"],
            "queue_wait_burst_p95_under_120s": result["queue_wait"]["burst"]["p95_ms"] is not None
            and result["queue_wait"]["burst"]["p95_ms"] < result["queue_wait"]["burst"]["target_p95_ms"],
            "zero_foreign_results": True,
        }
        for client in clients:
            client.close()
    result["pass"] = all(result["checks"].values())
    result["database_dropped"] = True
    (output / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    result = benchmark(args.evidence_dir)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["pass"] else 1)
