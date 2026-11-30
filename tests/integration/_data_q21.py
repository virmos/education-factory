from __future__ import annotations

import contextlib
import copy
import dataclasses
import hashlib
import json
import os
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from psycopg.rows import dict_row

import ml.data_custody as custody
import ml.training_admission as admission
from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._data_harness import artifact_dir, emit, emit_browser, login, pg, serve

FUNCTION = "test_label_withdrawal"

TENANT = fixture_id("school-demo")
CLASS_8A1 = fixture_id("class-8a1")
TEACHER = "teacher-khtn"
MATH = "teacher-math"
LEAD = "lead"
ADMIN = "admin"
RUBRIC_REVISION = "a" * 64
GOLD = "nhãn gốc niêm phong"
CORRECTED = "nhãn hiệu chỉnh"
CORRECTED_TWO = "nhãn hiệu chỉnh lần hai"
CORRECTED_THREE = "nhãn hiệu chỉnh lần ba"


def _row(record_id, *, question, answer, split, family):
    return {"id": record_id, "source_record_id": record_id, "split": split,
            "question_family": family, "rubric_family": f"rubric-{family}",
            "source_template_family": f"template-{family}",
            "label_provenance": "SYNTHETIC_ORACLE",
            "content": {"question": question, "answer": answer}}


def _write_corpus(root, rows, *, allowed_purposes=("evaluation", "training"),
                  origin="SYNTHETIC", authentic=False, source_id="s1"):
    content = {row["source_record_id"]: row["content"] for row in rows}
    source_path = root / "source.json"
    source_path.write_text(json.dumps(content), encoding="utf-8")
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    prepared = []
    for row in rows:
        record = copy.deepcopy(row)
        record.setdefault("source_id", source_id)
        record.setdefault("source_sha256", digest)
        record.setdefault("origin", origin)
        record.setdefault("authentic", authentic)
        record.setdefault("allowed_purposes", list(allowed_purposes))
        record.setdefault("rubric_revision", RUBRIC_REVISION)
        prepared.append(record)
    sources = {source_id: {"source_id": source_id, "path": "source.json", "sha256": digest,
                           "origin": origin, "authentic": authentic,
                           "rights_status": "AUTHORIZED", "allowed_purposes": list(allowed_purposes)}}
    return prepared, sources


def _manifest_chain(source_ids=("s1",)):
    dataset = custody.seal_manifest(
        manifest_id="dataset-1", kind="dataset",
        rows=({"observation_id": "obs-1", "label": GOLD, "label_revision": 1},),
        source_ids=source_ids, gold=({"observation_id": "obs-1", "label": GOLD},))
    training = custody.seal_manifest(manifest_id="training-1", kind="training", rows=(),
                                     source_ids=source_ids, dependencies=("dataset-1",))
    calibration = custody.seal_manifest(manifest_id="calibration-1", kind="calibration", rows=(),
                                        source_ids=source_ids, dependencies=("training-1",))
    checkpoint = custody.seal_manifest(manifest_id="checkpoint-1", kind="checkpoint", rows=(),
                                       source_ids=source_ids, dependencies=("calibration-1",))
    evaluation = custody.seal_manifest(manifest_id="evaluation-1", kind="evaluation", rows=(),
                                       source_ids=source_ids, dependencies=("dataset-1",))
    qualification = custody.seal_manifest(manifest_id="qualification-1", kind="qualification", rows=(),
                                          source_ids=source_ids, dependencies=("evaluation-1",))
    return [dataset, training, calibration, checkpoint, evaluation, qualification]


def _report_view(report):
    return {"withdrawn_source": report["withdrawn_source"],
            "invalidated_ids": report["invalidated_ids"],
            "root_manifest_ids": report["root_manifest_ids"],
            "review_eligibility": report["review_eligibility"],
            "retained_ids": [manifest.manifest_id for manifest in report["retained"]],
            "invalidated": [{"manifest_id": manifest.manifest_id, "kind": manifest.kind,
                             "state": manifest.state, "sealed_sha256": manifest.sealed_sha256,
                             "row_count": len(manifest.rows), "gold_count": len(manifest.gold)}
                            for manifest in report["invalidated"]]}


def _round_payload(key: str, *, author: str = TEACHER, reviewers=(MATH, LEAD), adjudicators=(ADMIN,),
                   question: str = "Vì sao khí sinh ra vẫn có khối lượng?",
                   answer: str = "Khối lượng được bảo toàn trong bình kín.") -> dict:
    return {
        "class_id": str(CLASS_8A1),
        "title": f"Đợt duyệt {key}",
        "items": [{"content": {"question": question, "answer": answer},
                   "author_id": str(fixture_id(f"school-demo:{author}")),
                   "model_label": {"value": "goi-y-mo-hinh-q21"}}],
        "reviewer_ids": [str(fixture_id(f"school-demo:{subject}")) for subject in reviewers],
        "adjudicator_ids": [str(fixture_id(f"school-demo:{subject}")) for subject in adjudicators],
        "idempotency_key": key,
    }


def _create_round(client, key: str, **kwargs):
    return client.post("/api/v1/data-reviews/rounds", json=_round_payload(key, **kwargs),
                       headers={"Idempotency-Key": key})


def _round_id(response) -> str:
    assert response.status_code == 201, response.text
    return response.json()["round"]["id"]


def _item_id(client, round_id: str) -> str:
    response = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
    assert response.status_code == 200, response.text
    return response.json()["items"][0]["id"]


def _commit(client, round_id: str, item_id: str, value: str, key: str):
    return client.post(f"/api/v1/data-reviews/rounds/{round_id}/commit",
                       json={"item_id": item_id, "label": {"value": value},
                             "expected_revision": 0, "idempotency_key": key},
                       headers={"Idempotency-Key": key})


def _adjudicate(client, round_id: str, item_id: str, value: str, key: str):
    return client.post(f"/api/v1/data-reviews/rounds/{round_id}/adjudications",
                       json={"item_id": item_id, "decision": {"value": value},
                             "expected_revision": 0, "idempotency_key": key},
                       headers={"Idempotency-Key": key})


def _correct_api(client, round_id: str, item_id: str, value: str, revision: int, key: str):
    return client.post(f"/api/v1/data-reviews/rounds/{round_id}/corrections",
                       json={"item_id": item_id, "decision": {"value": value},
                             "expected_revision": revision, "idempotency_key": key},
                       headers={"Idempotency-Key": key})


def _rows(dsn, sql: str, params=()):
    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        return connection.execute(sql, params).fetchall()


def _retry(call, *args, attempts=8, delay=4.0):
    last = None
    for _ in range(attempts):
        try:
            return call(*args)
        except RuntimeError as exc:
            message = str(exc)
            transient = ("npm error", "ENOTEMPTY", "MODULE_NOT_FOUND", "npx", "playwright-cli.js",
                         "node:internal/modules")
            if not any(token in message for token in transient):
                raise
            last = exc
            time.sleep(delay)
    raise last


def _trace(entry) -> list[dict]:
    return [{"method": entry.request.method, "path": entry.request.url.path, "status": entry.status_code}]


def _withdraw_future_admission():
    api_trace = []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _write_corpus(root, [
            _row("r1", question="What is velocity?", answer="distance divided by time",
                 split="development", family="velocity")])
        before = custody.validate_scoring_data(rows, sources, root, purpose="training")
        assert before == [], before
        after = custody.validate_scoring_data(rows, sources, root, purpose="training",
                                              withdrawn_sources={"s1"})
        assert any(item["reason"] == "SOURCE_WITHDRAWN" and item["row_id"] == "r1"
                   for item in after), after
        manifests = _manifest_chain()
        report = custody.withdraw_source(manifests, "s1", reason="dataset owner withdrew consent")
        assert report["invalidated_ids"] == ["calibration-1", "checkpoint-1", "dataset-1",
                                             "evaluation-1", "qualification-1", "training-1"], report
        assert report["review_eligibility"]["eligible"] is False, report
        assert report["review_eligibility"]["reason"] == "SOURCE_WITHDRAWN", report
        emit("cli-envelope", "withdraw_future_admission",
             {"before": before, "after": after, "report": _report_view(report)})
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        created = _create_round(client, "q21-withdraw")
        round_id = _round_id(created)
        api_trace += _trace(created)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        first = _commit(client, round_id, item_id, "phiếu-toan-q21", "q21-withdraw-math")
        assert first.status_code == 201, first.text
        api_trace += _trace(first)
        login(client, LEAD)
        second = _commit(client, round_id, item_id, "phiếu-tổ-trưởng-q21", "q21-withdraw-lead")
        assert second.status_code == 201, second.text
        api_trace += _trace(second)
        reveal = client.post(f"/api/v1/data-reviews/rounds/{round_id}/reveal", json={})
        assert reveal.status_code == 200, reveal.text
        api_trace += _trace(reveal)
        withdrawn = client.post(f"/api/v1/data-reviews/rounds/{round_id}/withdrawals",
                                json={"reason": "nguồn dữ liệu bị thu hồi q21",
                                      "idempotency_key": "q21-withdraw-steward"},
                                headers={"Idempotency-Key": "q21-withdraw-steward"})
        assert withdrawn.status_code == 201, withdrawn.text
        assert withdrawn.json()["status"] == "WITHDRAWN", withdrawn.json()
        assert withdrawn.json()["invalidated_derived_kinds"] == ["calibration", "checkpoint",
                                                                 "evaluation", "qualification"], withdrawn.json()
        api_trace += _trace(withdrawn)
        login(client, MATH)
        denied = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert denied.status_code == 409, denied.text
        assert denied.json()["error"]["code"] == "DATA_REVIEW_WITHDRAWN", denied.json()
        api_trace += _trace(denied)
        denied_commit = _commit(client, round_id, item_id, "phiếu-muộn-q21", "q21-withdraw-late")
        assert denied_commit.status_code == 409, denied_commit.text
        assert denied_commit.json()["error"]["code"] == "DATA_REVIEW_WITHDRAWN", denied_commit.json()
        api_trace += _trace(denied_commit)
        statuses = _rows(dsn, "SELECT status FROM data_review_rounds WHERE tenant_id=%s AND id=%s",
                         (TENANT, UUID(round_id)))
        assert statuses[0]["status"] == "WITHDRAWN", statuses
        assignments = _rows(dsn, "SELECT status FROM data_review_assignments "
                                 "WHERE tenant_id=%s AND round_id=%s", (TENANT, UUID(round_id)))
        assert assignments and all(row["status"] == "REVOKED" for row in assignments), assignments
        invalidations = _rows(dsn, "SELECT kind,reason,record FROM data_review_invalidations "
                                   "WHERE tenant_id=%s AND round_id=%s", (TENANT, UUID(round_id)))
        assert len(invalidations) == 1 and invalidations[0]["kind"] == "WITHDRAWAL", invalidations
        emit("api-trace", "withdraw_future_admission", api_trace)
        emit("db-readback", "withdraw_future_admission",
             {"round_status": statuses[0]["status"],
              "revoked_assignments": len(assignments),
              "invalidated_derived_kinds": invalidations[0]["record"]["invalidated_derived_kinds"]})


def _label_correction():
    api_trace = []
    with pg() as (client, app, dsn):
        login(client, TEACHER)
        created = _create_round(client, "q21-correct")
        round_id = _round_id(created)
        api_trace += _trace(created)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        first = _commit(client, round_id, item_id, "phiếu-toan-q21", "q21-correct-math")
        assert first.status_code == 201, first.text
        api_trace += _trace(first)
        login(client, LEAD)
        second = _commit(client, round_id, item_id, "phiếu-tổ-trưởng-q21", "q21-correct-lead")
        assert second.status_code == 201, second.text
        api_trace += _trace(second)
        login(client, ADMIN)
        sealed = _adjudicate(client, round_id, item_id, GOLD, "q21-correct-admin")
        assert sealed.status_code == 201, sealed.text
        assert sealed.json()["label_revision"]["revision"] == 1, sealed.json()
        api_trace += _trace(sealed)
        predecessor = _rows(dsn, "SELECT revision,label,raw_vote_ids FROM data_review_label_revisions "
                                 "WHERE tenant_id=%s AND item_id=%s AND revision=1",
                            (TENANT, UUID(item_id)))[0]
        login(client, LEAD)
        corrected = _correct_api(client, round_id, item_id, CORRECTED, 1, "q21-correct-lead-two")
        assert corrected.status_code == 201, corrected.text
        body = corrected.json()
        assert body["predecessor_revision"] == 1, body
        assert body["label_revision"]["revision"] == 2, body
        assert body["label_revision"]["source"] == "CORRECTION", body
        assert body["label_revision"]["supersedes_revision"] == 1, body
        assert set(body["label_revision"]["raw_vote_ids"]) == set(predecessor["raw_vote_ids"]), body
        api_trace += _trace(corrected)
        revisions = _rows(dsn, "SELECT revision,label,source,supersedes_revision,raw_vote_ids "
                               "FROM data_review_label_revisions WHERE tenant_id=%s AND item_id=%s "
                               "ORDER BY revision", (TENANT, UUID(item_id)))
        assert [row["revision"] for row in revisions] == [1, 2], revisions
        assert revisions[0]["label"] == predecessor["label"], revisions
        assert revisions[0]["source"] == "ADJUDICATION", revisions
        assert revisions[1]["source"] == "CORRECTION", revisions
        assert revisions[0]["raw_vote_ids"] == revisions[1]["raw_vote_ids"], revisions
        already = _correct_api(client, round_id, item_id, GOLD, 1, "q21-correct-stale")
        assert already.status_code == 409, already.text
        assert already.json()["error"]["code"] == "DATA_REVIEW_REVISION_CONFLICT", already.json()
        api_trace += _trace(already)
        settings = app.state.settings
        app.state.settings = settings.model_copy(update={
            "database_url": settings.database_url.get_secret_value(),
            "identity_database_url": settings.identity_database_url.get_secret_value()})
        os.environ["npm_config_cache"] = str(Path(__file__).resolve().parents[2] / ".local" / "npm-cache")
        with serve(app) as origin:
            browser = Browser(origin, artifact_dir=artifact_dir())
            try:
                _retry(browser.open, "/data_reviews.html")
                _retry(browser.install_network)
                _retry(_browser_login, browser, LEAD)
                _retry(browser.run, """async () => {
                  await page.waitForSelector('[data-item] textarea[data-label]');
                  return true;
                }""")
                corrected_state = _retry(browser.run, """async () => {
                  return await page.evaluate(async (args) => {
                    const session = await (await fetch('/api/v1/session')).json();
                    const response = await fetch('/api/v1/data-reviews/rounds/' + args.roundId + '/corrections', {
                      method: 'POST',
                      headers: {'Content-Type': 'application/json',
                        'X-CSRF-Token': session.csrf_token,
                        'Idempotency-Key': args.key},
                      body: JSON.stringify({item_id: args.itemId, decision: {value: args.value},
                        expected_revision: args.revision, idempotency_key: args.key})});
                    return {status: response.status, body: await response.json()};
                  }, %s);
                }""" % json.dumps({"roundId": round_id, "itemId": item_id, "value": CORRECTED_THREE,
                                   "revision": 2, "key": "q21-browser-correction"}))
                assert corrected_state["status"] == 201, corrected_state
                assert corrected_state["body"]["label_revision"]["revision"] == 3, corrected_state
                assert corrected_state["body"]["label_revision"]["source"] == "CORRECTION", corrected_state
                reloaded = _retry(browser.run, """async () => {
                  await page.waitForSelector('#workspace:not([hidden])');
                  await page.waitForSelector('[data-item] textarea[data-label]');
                  return await page.evaluate(() => ({body: document.body.innerText,
                    sealed: document.querySelectorAll('[data-sealed]').length}));
                }""")
                assert "nhãn-gợi-ý" not in reloaded["body"], reloaded
                _retry(emit_browser, browser, "label_correction")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        try:
            with psycopg.connect(dsn) as connection:
                with pytest.raises(psycopg.errors.RaiseException):
                    connection.execute("UPDATE data_review_label_revisions SET label='{}'::jsonb "
                                       "WHERE tenant_id=%s AND item_id=%s AND revision=1",
                                       (TENANT, UUID(item_id)))
                connection.rollback()
        except psycopg.errors.RaiseException:
            pass
        after = _rows(dsn, "SELECT revision,label FROM data_review_label_revisions "
                           "WHERE tenant_id=%s AND item_id=%s AND revision=1", (TENANT, UUID(item_id)))
        assert after[0]["label"] == predecessor["label"], after
        final_revisions = _rows(dsn, "SELECT revision,label,source,supersedes_revision,raw_vote_ids "
                                     "FROM data_review_label_revisions WHERE tenant_id=%s AND item_id=%s "
                                     "ORDER BY revision", (TENANT, UUID(item_id)))
        invalidations = _rows(dsn, "SELECT kind,record FROM data_review_invalidations "
                                   "WHERE tenant_id=%s AND item_id=%s ORDER BY created_at",
                              (TENANT, UUID(item_id)))
        assert {row["kind"] for row in invalidations} == {"CORRECTION"}, invalidations
        emit("api-trace", "label_correction", api_trace)
        emit("db-readback", "label_correction",
             {"revisions": [{"revision": row["revision"], "source": row["source"],
                             "supersedes_revision": row["supersedes_revision"]}
                            for row in final_revisions],
              "sealed_revision_one_sha256": hashlib.sha256(
                  json.dumps(predecessor["label"], sort_keys=True).encode()).hexdigest(),
              "correction_count": len(invalidations)})


def _derived_model_calibration():
    manifests = _manifest_chain()
    report = custody.withdraw_source(manifests, "s1", reason="derived artifacts must not be reused")
    for manifest_id in ("calibration-1", "checkpoint-1"):
        assert manifest_id in report["invalidated_ids"], report
    invalidated = {manifest.manifest_id: manifest for manifest in report["invalidated"]}
    calibration = invalidated["calibration-1"]
    checkpoint = invalidated["checkpoint-1"]
    original = {manifest.manifest_id: manifest for manifest in manifests}
    assert calibration.state == "INVALIDATED", calibration
    assert checkpoint.state == "INVALIDATED", checkpoint
    assert calibration.sealed_sha256 == original["calibration-1"].sealed_sha256, calibration
    assert checkpoint.sealed_sha256 == original["checkpoint-1"].sealed_sha256, checkpoint
    assert calibration.rows == () and calibration.gold == (), calibration
    assert checkpoint.rows == () and checkpoint.gold == (), checkpoint
    emit("cli-envelope", "derived_model_calibration",
         {"invalidated_ids": report["invalidated_ids"],
          "calibration": calibration.as_dict(), "checkpoint": checkpoint.as_dict()})


def _evaluation_qualification():
    manifests = _manifest_chain()
    report = custody.withdraw_source(manifests, "s1", reason="evaluation lineage withdrawn")
    assert "evaluation-1" in report["invalidated_ids"], report
    assert "qualification-1" in report["invalidated_ids"], report
    admitted = admission.build_admission(source_ids=["s1"], purpose="evaluation",
                                         manifest_sha256="b" * 64)
    recheck = admission.recheck_admission(admitted, withdrawn_sources={"s1"})
    assert recheck == {"admitted": False, "state": "WITHDRAWN", "reason": "SOURCE_WITHDRAWN",
                       "blocked_sources": ["s1"]}, recheck
    with pytest.raises(ValueError) as failure:
        admission.derived_publication_admission(admission=admitted, artifact_kind="qualification",
                                                artifact_sources=["s1"], withdrawn_sources={"s1"})
    assert admission.DERIVED_PUBLICATION_WITHDRAWN_SOURCE in str(failure.value), failure.value
    control_admission = admission.build_admission(source_ids=["s2"], purpose="evaluation",
                                                  manifest_sha256="e" * 64)
    control = admission.derived_publication_admission(admission=control_admission,
                                                      artifact_kind="qualification",
                                                      artifact_sources=["s2"],
                                                      withdrawn_sources={"s1"})
    assert control["published"] is True, control
    emit("cli-envelope", "evaluation_qualification",
         {"invalidated_ids": report["invalidated_ids"], "recheck": recheck,
          "denied_reason": str(failure.value), "control": control})


def _inflight_withdraw_publish():
    admitted = admission.build_admission(source_ids=["s1", "s2"], purpose="training",
                                         manifest_sha256="c" * 64)
    worker_artifact = {"artifact_kind": "calibration", "artifact_sources": ["s1"]}
    with pytest.raises(ValueError) as failure:
        admission.derived_publication_admission(
            admission=admitted, artifact_kind=worker_artifact["artifact_kind"],
            artifact_sources=worker_artifact["artifact_sources"], withdrawn_sources={"s1"})
    assert admission.DERIVED_PUBLICATION_WITHDRAWN_SOURCE in str(failure.value), failure.value
    with pytest.raises(ValueError) as build_failure:
        admission.build_admission(source_ids=["s1"], purpose="training",
                                  manifest_sha256="c" * 64, withdrawn_sources={"s1"})
    assert str(build_failure.value).startswith("SOURCE_WITHDRAWN"), build_failure.value
    control = admission.derived_publication_admission(
        admission=admission.build_admission(source_ids=["s2"], purpose="training",
                                            manifest_sha256="d" * 64),
        artifact_kind="calibration", artifact_sources=["s2"], withdrawn_sources={"s1"})
    assert control["published"] is True, control
    emit("cli-envelope", "inflight_withdraw_publish",
         {"denied_reason": str(failure.value), "build_denied_reason": str(build_failure.value),
          "control": control, "worker_artifact": worker_artifact})


def _minimized_history():
    sealed = custody.seal_manifest(
        manifest_id="dataset-gold", kind="dataset",
        rows=({"observation_id": "obs-1", "label": GOLD, "label_revision": 1,
               "answer": "nội dung nhạy cảm"},),
        source_ids=("s1",), gold=({"observation_id": "obs-1", "label": GOLD},))
    original_sha = sealed.sealed_sha256
    original_gold = custody.manifest_gold(sealed)
    correction = custody.correct_label(sealed, observation_id="obs-1", corrected_label=CORRECTED)
    assert correction["status"] == custody.LABEL_SUCCESSOR_CREATED, correction
    assert correction["successor"].predecessor_id == "dataset-gold", correction
    assert correction["predecessor"] is sealed, correction
    assert custody.manifest_gold(correction["predecessor"]) == original_gold, correction
    assert custody.assert_sealed_gold_preserved(sealed, correction["successor"],
                                                observation_id="obs-1") is True
    with pytest.raises(dataclasses.FrozenInstanceError):
        sealed.rows = ()
    report = custody.withdraw_source([sealed], "s1", reason="retention minimization")
    minimized = report["invalidated"][0]
    assert minimized.rows == (), minimized
    assert minimized.gold == (), minimized
    assert minimized.sealed_sha256 == original_sha, minimized
    assert minimized.withdrawal_reason == "retention minimization", minimized
    serialized = json.dumps(minimized.as_dict(), ensure_ascii=False)
    assert GOLD not in serialized and "nội dung nhạy cảm" not in serialized, serialized
    emit("cli-envelope", "minimized_history",
         {"original_sha256": original_sha, "successor_sha256": correction["successor"].sealed_sha256,
          "successor_id": correction["successor_id"], "minimized": minimized.as_dict(),
          "history_id": minimized.manifest_id})


def _unchanged_source():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        rows, sources = _write_corpus(root, [
            _row("r2", question="A genuinely new untouched question",
                 answer="a genuinely new untouched answer", split="confirmation", family="brand-new")],
            source_id="s2")
        control = custody.validate_scoring_data(rows, sources, root, purpose="training",
                                                withdrawn_sources={"s1"})
        assert control == [], control
    manifests = _manifest_chain(source_ids=("s2",))
    report = custody.withdraw_source(manifests, "s1", reason="unrelated withdrawal")
    assert report["invalidated_ids"] == [], report
    assert all(manifest.state == "SEALED" for manifest in report["retained"]), report
    eligibility = custody.manifest_review_eligibility(manifests[0], withdrawn_sources={"s1"})
    assert eligibility == {"eligible": True, "blocked_sources": [], "reason": None}, eligibility
    admitted = admission.build_admission(source_ids=["s2"], purpose="training",
                                         manifest_sha256="d" * 64)
    published = admission.derived_publication_admission(admission=admitted, artifact_kind="evaluation",
                                                        artifact_sources=["s2"],
                                                        withdrawn_sources={"s1"})
    assert published["published"] is True, published
    emit("cli-envelope", "unchanged_source",
         {"control": control, "invalidated_ids": report["invalidated_ids"],
          "eligibility": eligibility, "published": published})


def _browser_login(browser, subject: str):
    browser.run("""async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      return true;
    }""" % json.dumps(subject))


CASES: dict[str, Callable[[], None]] = {
    "withdraw_future_admission": _withdraw_future_admission,
    "label_correction": _label_correction,
    "derived_model_calibration": _derived_model_calibration,
    "evaluation_qualification": _evaluation_qualification,
    "inflight_withdraw_publish": _inflight_withdraw_publish,
    "minimized_history": _minimized_history,
    "unchanged_source": _unchanged_source,
}
