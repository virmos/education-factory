"""Disposable teacher library browser and actual worker-process rehearsal."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
from scripts.rehearse_handoff_isolated import isolated_runtime, _config, _dsn
from scripts.seed_mvc import fixture_id

ROOT = Path(__file__).resolve().parents[1]


def rehearse(output, external_fixture=None, object_store=None):
    output.mkdir(parents=True, exist_ok=True)
    if (output / "browser.json").exists():
        raise RuntimeError("Refusing to replace previous evidence")
    config = _config()
    browser_session = "library-" + uuid4().hex[:8]

    def browser(*args):
        p = subprocess.run(
            ["agent-browser", "--session", browser_session, "--json", *args],
            capture_output=True,
            text=True,
            timeout=55,
        )
        result = json.loads(p.stdout)
        if p.returncode or not result.get("success"):
            raise RuntimeError(p.stdout)
        return result.get("data", {})

    def js(code):
        return browser("eval", code).get("result")

    def click(selector):
        browser("scrollintoview", selector)
        browser("click", selector)

    result = {"checks": {}, "environment": "isolated-local-synthetic", "provider": "local-extractive-v1"}
    with isolated_runtime(config, import_results=False) as (origin, database):
        if external_fixture:
            import psycopg

            with psycopg.connect(_dsn(config, database)) as c:
                c.execute(
                    "INSERT INTO library_policy(tenant_id,external_ai,daily_token_limit,teacher_generation_per_minute) VALUES(%s,true,10000000,30)",
                    (fixture_id("school-demo"),),
                )
            result["provider"] = "synthetic-context-fixture-v1"

        workers = []
        logs = []
        env = {
            **os.environ,
            "KHTN_MODE": "synthetic",
            "KHTN_DATABASE_URL": _dsn(config, database, "khtn_runtime"),
            "KHTN_IDENTITY_DATABASE_URL": _dsn(config, database, "khtn_identity"),
            "KHTN_PUBLIC_ORIGIN": origin,
        }
        try:
            for kind in ["extract", "generate", "map", "cleanup"]:
                log = (output / (kind + "-worker.log")).open("w")
                logs.append(log)
                workers.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "khtn.library.worker",
                            "--tenant",
                            str(fixture_id("school-demo")),
                            "--kind",
                            kind,
                        ],
                        cwd=ROOT,
                        env=env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                )
            browser("open", origin + "/library.html")
            browser("wait", "#login-button")
            browser("select", "#account", "teacher-khtn")
            click("#login-button")
            browser("wait", "#show-upload")
            js(
                """(()=>{window.libraryTrace=[];window.libraryErrors=[];addEventListener('error',e=>libraryErrors.push(e.message));const original=window.fetch;window.fetch=async(...args)=>{const start=performance.now();const r=await original(...args);const body=await r.clone().json().catch(()=>null);libraryTrace.push({url:String(args[0]),method:args[1]?.method||'GET',status:r.status,body,elapsed_ms:performance.now()-start});return r;};})()"""
            )
            source = "Density is the mass divided by the volume of a material.\n\nDensity helps compare materials with equal volumes."
            fixture = output / "physics.txt"
            fixture.write_text(source)
            click("#show-upload")
            browser("fill", "#upload-title", "Physics — teacher source")
            browser("upload", "#upload-file", str(fixture.resolve()))
            browser("fill", "[data-meta=subject]", "Physics")
            browser("fill", "[data-meta=grade]", "8")
            click("#upload-form button[type=submit]")
            browser("wait", "--fn", "document.querySelector('.doc-card .status')?.textContent==='Sẵn sàng'")
            uploaded = js("libraryTrace.find(t=>t.method==='POST'&&t.url.endsWith('/documents')).body")
            result["checks"]["upload_actual_worker_ready"] = bool(uploaded["version_id"])
            if object_store:
                import hashlib
                import psycopg
                from psycopg.rows import dict_row

                with psycopg.connect(_dsn(config, database), row_factory=dict_row) as c:
                    record = c.execute("SELECT content,remote FROM library_objects").fetchone()
                assert record["content"] is None
                remote = record["remote"]
                data = (
                    object_store["client"]
                    .get_object(Bucket=remote["bucket"], Key=remote["key"])["Body"]
                    .read()
                )
                result["checks"]["worker_remote_handoff_exact_original"] = data == source.encode()
                download_path = (
                    f"/api/v1/library/documents/{uploaded['id']}/versions/{uploaded['version_id']}/download"
                )
                readback = js(
                    "(async()=>{const r=await fetch("
                    + json.dumps(download_path)
                    + ");const b=await r.arrayBuffer();const h=await crypto.subtle.digest('SHA-256',b);return {status:r.status,sha256:[...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join('')};})()"
                )
                result["checks"]["browser_download_remote_original_hash"] = readback == {
                    "status": 200,
                    "sha256": hashlib.sha256(source.encode()).hexdigest(),
                }
                result["remote_download"] = readback
            click(".doc-card .card-actions button")
            browser("wait", ".passage")
            result["checks"]["exact_preview"] = source.split("\n\n")[0] in js(
                "document.querySelector('#detail-content').innerText"
            )
            browser("screenshot", str((output / "preview.png").resolve()))
            click("#close-detail")
            browser("check", ".doc-card input[type=checkbox]")
            browser("fill", "#topic", "Density")
            browser("select", "#language", "en")
            browser("fill", "#count", "1")
            if external_fixture:
                browser("select", "#provider", "external")
                external_fixture["control"]["fail_verify_once"] = True
            click("#generate-button")
            browser("wait", ".question-card h3")
            q = js("libraryTrace.filter(t=>t.url==='/api/v1/library/questions').at(-1).body.items[0]")
            if external_fixture:
                result["checks"]["configured_protocol_persisted"] = (
                    q["settings"]["provider_protocol"] == external_fixture["protocol"]
                )
                result["checks"]["general_question_has_support_assessment"] = (
                    q["content"]["question"] == "How can density be calculated?"
                    and q["validation"]["supported"]
                    and q["validation"]["verifier_version"] == "source-support-review-v1"
                )
                result["checks"]["provider_context_bound_to_draft"] = (
                    q["settings"]["context_manifest"]["included_count"] == 2
                    and q["citations"][0]["passage_id"]
                    in [p["id"] for p in q["settings"]["context_manifest"]["passages"]]
                    and q["citations"][0]["location"].get("paragraph") in {1, 2}
                )
            result["checks"]["draft_with_exact_version"] = (
                q["state"] == "DRAFT" and q["citations"][0]["version_id"] == uploaded["version_id"]
            )
            click(".question-card .citation")
            browser("wait", ".selected-source")
            result["checks"]["click_citation_exact_passage"] = q["citations"][0]["excerpt"] in js(
                "document.querySelector('.selected-source').innerText"
            )
            browser("screenshot", str((output / "citation.png").resolve()))
            click("#close-detail")
            click(".question-card .actions button:nth-child(4)")
            if external_fixture:
                browser("fill", "[data-question-field=answer]", "Multiply mass and volume.")
                click("#detail-content button[type=submit]")
                browser("wait", "--fn", "!document.querySelector('#detail-dialog').open")
                browser(
                    "wait",
                    "--fn",
                    "document.querySelector('.question-card').innerText.includes('Không tìm thấy nguồn đủ căn cứ')",
                )
                current = js(
                    "(async()=>{const r=await fetch('/api/v1/library/questions');return (await r.json()).items[0];})()"
                )
                result["unsupported_edit_readback"] = current
                result["checks"]["material_edit_async_rejection"] = (
                    current["content"]["answer"] == "Multiply mass and volume."
                    and not current["validation"]["supported"]
                    and current["state"] == "DRAFT"
                    and js("document.querySelector('.question-card .actions button:nth-child(3)').disabled")
                )
                browser("scrollintoview", ".question-card")
                browser("screenshot", str((output / "unsupported-edit.png").resolve()))
                click(".question-card .actions button:nth-child(4)")
                browser("fill", "[data-question-field=answer]", q["content"]["answer"])
            browser(
                "fill",
                "[data-question-field=additions]",
                "Teacher addition: discuss the units after answering.",
            )
            click("#detail-content button[type=submit]")
            browser("wait", "--fn", "!document.querySelector('#detail-dialog').open")
            browser(
                "wait",
                "--fn",
                "document.querySelector('.question-card').innerText.includes('Teacher addition:')",
            )
            if external_fixture:
                browser(
                    "wait",
                    "--fn",
                    "document.querySelector('.question-card').innerText.includes('AI đã đánh giá mức hỗ trợ')",
                )
            click(".question-card .actions button:nth-child(1)")
            browser(
                "wait",
                "--fn",
                "!document.querySelector('.question-card .actions button:nth-child(3)').disabled",
            )
            click(".question-card .actions button:nth-child(3)")
            browser(
                "wait", "--fn", "document.querySelector('.question-card .status').textContent==='Đã duyệt'"
            )
            result["checks"]["edit_revalidate_confirm_approve"] = True
            browser("screenshot", str((output / "approved.png").resolve()))
            trace = js("libraryTrace")
            result["trace"] = trace
            browser("reload")
            browser("wait", ".question-card h3")
            result["checks"]["approved_survives_reload"] = (
                js("document.querySelector('.question-card .status').textContent") == "Đã duyệt"
            )
            # Existing teacher-authored exact reconstruction mapping and explicit no-match.
            browser("check", ".doc-card input[type=checkbox]")
            browser("fill", "#topic", "Density")
            browser("select", "#language", "en")
            browser("fill", "#count", "1")
            click("#generate-form summary")
            if external_fixture:
                browser("select", "#provider", "external")
            browser("fill", "#existing-question", q["content"]["question"])
            browser("fill", "#existing-answer", q["content"]["answer"])
            click("#generate-button")
            browser("wait", "--fn", "document.querySelectorAll('.question-card').length===2")
            result["checks"]["teacher_question_mapping"] = True
            browser("fill", "#existing-answer", "invented unsupported answer")
            click("#generate-button")
            browser("wait", "--text", "Không tìm thấy nguồn đủ căn cứ")
            result["checks"]["mapping_no_supported_match"] = True
            browser("fill", "#existing-question", "")
            browser("fill", "#existing-answer", "")
            browser("fill", "#topic", "photosynthesis")
            click("#generate-button")
            browser("wait", "--text", "Nguồn đã chọn chưa đủ thông tin")
            result["checks"]["unsupported_source_abstention"] = True
            if external_fixture:
                external_fixture["control"]["mode"] = "wrong-location"
                js(
                    """(()=>{window.badCitationTrace=[];const prior=window.fetch;window.fetch=async(...args)=>{const response=await prior(...args);const body=await response.clone().json().catch(()=>null);badCitationTrace.push({url:String(args[0]),status:response.status,body});return response;};})()"""
                )
                before_count = js("document.querySelectorAll('.question-card').length")
                browser("fill", "#topic", "Density")
                browser("select", "#provider", "external")
                click("#generate-button")
                browser(
                    "wait",
                    "--fn",
                    "badCitationTrace.some(t=>t.body?.error_code==='CITATION_LOCATION_MISMATCH')",
                )
                actual = js(
                    "(async()=>{const r=await fetch('/api/v1/library/questions');return {status:r.status,body:await r.json()};})()"
                )
                result["checks"]["provider_wrong_page_no_draft"] = (
                    actual["status"] == 200 and len(actual["body"]["items"]) == before_count
                )
                result["wrong_page_trace"] = js("badCitationTrace")
                result["provider_calls"] = external_fixture["control"]["calls"]
                browser("wait", "--text", "Trích dẫn AI không khớp vị trí trong nguồn")
                browser("scrollintoview", "#jobs .job:last-child")
                result["wrong_page_rendered"] = js(
                    "document.querySelector('#jobs .job:last-child').innerText"
                )
                result["checks"]["provider_rejection_visible"] = (
                    "Trích dẫn AI không khớp vị trí trong nguồn" in result["wrong_page_rendered"]
                )
                browser("screenshot", str((output / "rejected-provider-citation.png").resolve()))
            # Operator policy change in the owned database must reach real UI admission.
            import psycopg

            with psycopg.connect(_dsn(config, database)) as c:
                c.execute(
                    "INSERT INTO library_policy(tenant_id,school_generation_per_minute,teacher_generation_per_minute) "
                    "VALUES(%s,1,100) ON CONFLICT(tenant_id) DO UPDATE SET "
                    "school_generation_per_minute=1,teacher_generation_per_minute=100",
                    (fixture_id("school-demo"),),
                )
            js(
                """(()=>{window.rateTrace=[];const prior=window.fetch;window.fetch=async(...args)=>{const r=await prior(...args);rateTrace.push({url:String(args[0]),status:r.status,retryAfter:r.headers.get('Retry-After'),body:await r.clone().json().catch(()=>null)});return r;};})()"""
            )
            count_before_rate = js("document.querySelectorAll('.question-card').length")
            click("#generate-button")
            browser("wait", "--text", "Trường đã đạt giới hạn tác vụ trong một phút")
            browser("scrollintoview", "#notice")
            result["rate_rendered"] = js("document.querySelector('#notice').innerText")
            readback = js(
                "(async()=>{const r=await fetch('/api/v1/library/questions');return {status:r.status,body:await r.json()};})()"
            )
            result["rate_trace"] = js("rateTrace")
            rejected = [t for t in result["rate_trace"] if t["status"] == 429]
            result["checks"]["school_rate_limit_visible_preserves_read"] = (
                len(rejected) == 1
                and rejected[0]["body"]["error"]["code"] == "SCHOOL_RATE_LIMIT"
                and rejected[0]["retryAfter"] == "60"
                and readback["status"] == 200
                and len(readback["body"]["items"]) == count_before_rate
                and "60 giây" in result["rate_rendered"]
            )
            browser("screenshot", str((output / "rate-limit.png").resolve()))
            # Same-surface deletion plus an unrelated uploaded/extracted control.
            js(
                """(()=>{window.deletionTrace=[];const prior=window.fetch;window.fetch=async(...args)=>{const r=await prior(...args);deletionTrace.push({url:String(args[0]),method:args[1]?.method||'GET',status:r.status,body:await r.clone().json().catch(()=>null)});return r;};})()"""
            )
            control_file = output / "retained-control.txt"
            control_file.write_text("A plant uses sunlight to produce its food.")
            click("#show-upload")
            browser("fill", "#upload-title", "Retained biology control")
            browser("upload", "#upload-file", str(control_file.resolve()))
            click("#upload-form button[type=submit]")
            browser(
                "wait",
                "--fn",
                "document.querySelectorAll('.doc-card').length===2 && [...document.querySelectorAll('.doc-card .status')].every(e=>e.textContent==='Sẵn sàng')",
            )
            # Label comes from the rendered source card, observed earlier in this run.
            source_index = js(
                "[...document.querySelectorAll('.doc-card')].findIndex(e=>e.querySelector('h3').textContent==='Physics — teacher source')"
            )
            assert source_index >= 0
            click(f".doc-card:nth-child({source_index + 1}) .card-actions button:last-child")
            browser("wait", "#detail-content form")
            browser("select", "#detail-content form > label:last-of-type select", "DELETED")
            click("#detail-content form button[type=submit]")
            browser("wait", "--text", "Nguồn đã bị xóa. Nội dung dẫn xuất không còn khả dụng.")
            browser("wait", "--fn", "document.querySelectorAll('.doc-card').length===1")
            result["deletion_trace"] = js(
                "deletionTrace.filter(t=>t.method==='PATCH'&&t.url.endsWith('/documents/"
                + uploaded["id"]
                + "'))"
            )
            result["deletion_readback"] = js(
                "(async()=>{const r=await fetch('/api/v1/library/questions');return {status:r.status,body:await r.json()};})()"
            )
            deleted_questions = result["deletion_readback"]["body"]["items"]
            result["checks"]["browser_delete_scrubs_rendered_and_readback_questions"] = (
                len(result["deletion_trace"]) == 1
                and result["deletion_trace"][0]["status"] == 200
                and len(deleted_questions) == count_before_rate
                and all(
                    q["content"] == {}
                    and q["citations"] == []
                    and q["state"] == "STALE"
                    and not q["validation"]["supported"]
                    for q in deleted_questions
                )
                and js("document.querySelector('.doc-card h3').textContent") == "Retained biology control"
            )
            click(".doc-card .card-actions button")
            browser("wait", ".passage")
            result["checks"]["delete_control_exact_preview_preserved"] = (
                "A plant uses sunlight to produce its food."
                in js("document.querySelector('#detail-content').innerText")
            )
            click("#close-detail")
            browser("scrollintoview", "#questions")
            result["deletion_rendered"] = js("document.querySelector('#questions').innerText")
            if object_store:
                import time
                from botocore.exceptions import ClientError

                for _ in range(100):
                    with psycopg.connect(_dsn(config, database), row_factory=dict_row) as c:
                        cleanup = c.execute(
                            "SELECT state,attempts,error_code FROM library_object_cleanup"
                        ).fetchone()
                    if cleanup and cleanup["state"] == "DONE":
                        break
                    assert all(p.poll() is None for p in workers)
                    time.sleep(0.1)
                else:
                    raise AssertionError("Remote cleanup worker did not finish")
                try:
                    object_store["client"].head_object(Bucket=remote["bucket"], Key=remote["key"])
                except ClientError as exc:
                    assert exc.response["ResponseMetadata"]["HTTPStatusCode"] == 404
                else:
                    raise AssertionError("Deleted source remains in object storage")
                result["checks"]["actual_cleanup_worker_remote_404_control_retained"] = (
                    object_store["client"].list_objects_v2(Bucket=remote["bucket"])["KeyCount"] == 1
                )
                result["object_cleanup"] = cleanup
                result["object_environment"] = {
                    "image": object_store["image"],
                    "kind": "owned-local-compatible-service",
                    "hosted_qualified": False,
                }
            browser("screenshot", str((output / "source-deleted.png").resolve()))
            if external_fixture:
                from decimal import Decimal

                accounting_readback = js(
                    "(async()=>{const r=await fetch('/api/v1/library/usage');return {status:r.status,body:await r.json()};})()"
                )
                actual = accounting_readback["body"]["provider_accounting"]
                calls = external_fixture["control"]["calls"]
                known = sum(c["http_status"] == 200 for c in calls)
                result["checks"]["retry_and_rejected_output_usage_survives_source_delete"] = (
                    accounting_readback["status"] == 200
                    and actual["calls"] == len(calls)
                    and actual["unknown_usage_calls"] == 1
                    and actual["unpriced_calls"] == 1
                    and not actual["complete_estimate"]
                    and actual["reported_input_tokens"] == known * 100
                    and actual["reported_output_tokens"] == known * 100
                    and sum(Decimal(c["estimated_cost"]) for c in actual["costs"])
                    == Decimal(known) * Decimal(".0006")
                )
                result["provider_accounting"] = accounting_readback
            # Negative: independent teacher cannot see the private source or derived questions.
            click("#identity button")
            browser("wait", "#login-button")
            browser("select", "#account", "teacher-math")
            click("#login-button")
            browser("wait", "#show-upload")
            result["checks"]["private_control_empty"] = js(
                "document.querySelectorAll('.doc-card').length===0 && document.querySelectorAll('.question-card').length===0"
            )
            browser("set", "viewport", "390", "844")
            result["checks"]["mobile_no_overflow"] = js("document.documentElement.scrollWidth<=innerWidth")
            browser("screenshot", str((output / "mobile-private-control.png").resolve()))
            result["console"] = browser("console")
            result["errors"] = browser("errors")
            result["checks"]["no_browser_errors"] = not result["errors"].get("errors")
            result["checks"]["no_console_errors"] = not [
                m for m in result["console"].get("messages", []) if m.get("type") == "error"
            ]
            result["checks"]["workers_alive"] = all(p.poll() is None for p in workers)
            result["pass"] = all(result["checks"].values())
        finally:
            try:
                browser("close")
            except Exception:
                pass
            for p in workers:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            for log in logs:
                log.close()
    result["database_dropped"] = True
    (output / "browser.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument(
        "--external-fixture",
        action="store_true",
        help="Own synthetic HTTPS provider, no actual AI quality claim",
    )
    parser.add_argument(
        "--native-responses",
        action="store_true",
        help="Use native Responses wire contract with owned HTTPS fixture",
    )
    parser.add_argument(
        "--s3-fixture",
        action="store_true",
        help="Own local object server and verify actual remote handoff/deletion",
    )
    args = parser.parse_args()
    if args.native_responses and not args.external_fixture:
        parser.error("--native-responses requires --external-fixture")
    from contextlib import nullcontext
    from scripts.library_object_fixture import object_fixture

    with object_fixture() if args.s3_fixture else nullcontext(None) as object_store:
        if object_store:
            os.environ.update(object_store["environment"])
        if args.external_fixture:
            import tempfile
            from scripts.library_provider_fixture import provider_fixture

            with (
                tempfile.TemporaryDirectory(prefix="khtn-provider-tls-") as tmp,
                provider_fixture(Path(tmp), native=args.native_responses) as fixture,
            ):
                os.environ.update(
                    {
                        "KHTN_LIBRARY_PROVIDER_PROTOCOL": "openai_responses"
                        if args.native_responses
                        else "custom",
                        "KHTN_LIBRARY_PROVIDER_URL": fixture["url"],
                        "KHTN_LIBRARY_PROVIDER_KEY": "synthetic-library-fixture-token",
                        "KHTN_LIBRARY_PROVIDER_MODEL": "synthetic-context-fixture-v1",
                        "SSL_CERT_FILE": fixture["certificate"],
                        "KHTN_LIBRARY_PROVIDER_RATES": json.dumps(
                            {
                                "synthetic-context-fixture-v1": {
                                    "input_per_million": "2",
                                    "output_per_million": "4",
                                    "currency": "USD",
                                    "version": "synthetic-rates-v1",
                                }
                            }
                        ),
                    }
                )
                result = rehearse(args.evidence_dir, fixture, object_store)
        else:
            result = rehearse(args.evidence_dir, object_store=object_store)
    print(json.dumps({"pass": result["pass"], "checks": result["checks"]}, indent=2))
    raise SystemExit(0 if result["pass"] else 1)
