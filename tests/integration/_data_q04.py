from __future__ import annotations

import contextlib
import json
import os
import time
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from psycopg.rows import dict_row

from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._data_harness import artifact_dir, emit, emit_browser, login, pg, serve

FUNCTION = "test_blind_label_roundtrip"

TENANT = fixture_id("school-demo")
CLASS_8A1 = fixture_id("class-8a1")
TEACHER = "teacher-khtn"
MATH = "teacher-math"
LEAD = "lead"
ADMIN = "admin"
MODEL_VALUE = "goi-y-mo-hinh-q04"
OTHER_VALUE = "phieu-nguoi-khac-q04"
MATH_VALUE = "phieu-giao-vien-toan-q04"
LEAD_VALUE = "phieu-to-truong-q04"


def _user_id(subject: str) -> str:
    return str(fixture_id(f"school-demo:{subject}"))


def _round_payload(key: str, *, author: str = TEACHER, reviewers=(MATH, LEAD), adjudicators=(ADMIN,),
                   model_value: str = MODEL_VALUE, question: str = "Vì sao khí sinh ra vẫn có khối lượng?",
                   answer: str = "Khối lượng được bảo toàn trong bình kín.") -> dict:
    return {
        "class_id": str(CLASS_8A1),
        "title": f"Đợt duyệt {key}",
        "items": [{"content": {"question": question, "answer": answer},
                   "author_id": _user_id(author), "model_label": {"value": model_value}}],
        "reviewer_ids": [_user_id(subject) for subject in reviewers],
        "adjudicator_ids": [_user_id(subject) for subject in adjudicators],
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


def _blind_two_reviewers():
    api_trace = []
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        response = _create_round(client, "q04-blind")
        round_id = _round_id(response)
        api_trace += _trace(response)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        first = _commit(client, round_id, item_id, MATH_VALUE, "q04-blind-math")
        assert first.status_code == 201, first.text
        api_trace += _trace(first)
        login(client, LEAD)
        before = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert before.status_code == 200, before.text
        assert before.json()["items"][0]["own_vote"] is None, before.json()
        assert OTHER_VALUE not in json.dumps(before.json())
        second = _commit(client, round_id, item_id, LEAD_VALUE, "q04-blind-lead")
        assert second.status_code == 201, second.text
        api_trace += _trace(second)
        login(client, MATH)
        resumed = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()["items"][0]["own_vote"]["label"]["value"] == MATH_VALUE, resumed.json()
        votes = _rows(dsn, "SELECT reviewer_id,label,sealed FROM data_review_votes "
                           "WHERE tenant_id=%s AND item_id=%s ORDER BY reviewer_id",
                      (TENANT, UUID(item_id)))
        assert len(votes) == 2, votes
        assert len({row["reviewer_id"] for row in votes}) == 2, votes
        assert all(row["sealed"] for row in votes), votes
        emit("api-trace", "blind_two_reviewers", api_trace)
        emit("db-readback", "blind_two_reviewers",
             {"votes": [{"reviewer_id": str(row["reviewer_id"]), "label": row["label"],
                         "sealed": row["sealed"]} for row in votes]})


def _model_suggestion_hidden():
    api_trace = []
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        response = _create_round(client, "q04-model")
        round_id = _round_id(response)
        api_trace += _trace(response)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        hidden = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert hidden.status_code == 200, hidden.text
        assert "model_label" not in hidden.json()["items"][0], hidden.json()
        assert MODEL_VALUE not in json.dumps(hidden.json())
        first = _commit(client, round_id, item_id, MATH_VALUE, "q04-model-math")
        assert first.status_code == 201, first.text
        api_trace += _trace(first)
        still_hidden = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert "model_label" not in still_hidden.json()["items"][0], still_hidden.json()
        early = client.post(f"/api/v1/data-reviews/rounds/{round_id}/reveal", json={})
        assert early.status_code == 409, early.text
        assert early.json()["error"]["code"] == "REVEAL_NOT_PERMITTED", early.json()
        login(client, LEAD)
        second = _commit(client, round_id, item_id, LEAD_VALUE, "q04-model-lead")
        assert second.status_code == 201, second.text
        api_trace += _trace(second)
        login(client, MATH)
        revealed = client.post(f"/api/v1/data-reviews/rounds/{round_id}/reveal", json={})
        assert revealed.status_code == 200, revealed.text
        api_trace += _trace(revealed)
        item = revealed.json()["items"][0]
        assert item["model_label"]["value"] == MODEL_VALUE, item
        assert {vote["label"]["value"] for vote in item["all_votes"]} == {MATH_VALUE, LEAD_VALUE}, item
        emit("api-trace", "model_suggestion_hidden", api_trace)
        emit("db-readback", "model_suggestion_hidden",
             {"model_label": item["model_label"], "status": revealed.json()["round"]["status"]})


def _other_vote_hidden():
    api_trace = []
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        response = _create_round(client, "q04-other")
        round_id = _round_id(response)
        api_trace += _trace(response)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        first = _commit(client, round_id, item_id, MATH_VALUE, "q04-other-math")
        assert first.status_code == 201, first.text
        api_trace += _trace(first)
        blinded = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert blinded.status_code == 200, blinded.text
        own = blinded.json()["items"][0]
        assert own["own_vote"]["label"]["value"] == MATH_VALUE, own
        assert "other_votes" not in own, own
        assert LEAD_VALUE not in json.dumps(blinded.json())
        login(client, LEAD)
        second = _commit(client, round_id, item_id, LEAD_VALUE, "q04-other-lead")
        assert second.status_code == 201, second.text
        api_trace += _trace(second)
        login(client, MATH)
        revealed = client.post(f"/api/v1/data-reviews/rounds/{round_id}/reveal", json={})
        assert revealed.status_code == 200, revealed.text
        api_trace += _trace(revealed)
        other = revealed.json()["items"][0]["other_votes"]
        assert [vote["label"]["value"] for vote in other] == [LEAD_VALUE], other
        emit("api-trace", "other_vote_hidden", api_trace)
        emit("db-readback", "other_vote_hidden", {"other_votes": other})


def _browser_login(browser, subject: str):
    browser.run("""async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate((value) => { document.querySelector('#account').value = value; }, %s);
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForFunction(() => document.querySelectorAll('#round-select option').length > 0);
      return true;
    }""" % json.dumps(subject))


def _autosave_resume():
    api_trace = []
    with pg() as (client, app, dsn):
        login(client, TEACHER)
        response = _create_round(client, "q04-autosave")
        round_id = _round_id(response)
        api_trace += _trace(response)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        saved = client.post(f"/api/v1/data-reviews/rounds/{round_id}/labels",
                            json={"item_id": item_id, "label": {"value": "bản nháp một"},
                                  "expected_revision": 0})
        assert saved.status_code == 200, saved.text
        assert saved.json()["revision"] == 1, saved.json()
        api_trace += _trace(saved)
        resumed = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert resumed.status_code == 200, resumed.text
        item = resumed.json()["items"][0]
        assert item["draft"]["label"]["value"] == "bản nháp một", item
        assert item["draft"]["revision"] == 1, item
        assert "model_label" not in item and "other_votes" not in item, item
        assert MODEL_VALUE not in json.dumps(resumed.json())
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
                _retry(_browser_login, browser, MATH)
                _retry(browser.run, """async () => {
                  await page.waitForSelector('[data-item] textarea[data-label]');
                  return true;
                }""")
                shown = _retry(browser.eval, "() => document.querySelector('[data-item] textarea[data-label]').value")
                assert shown == "bản nháp một", shown
                state = _retry(browser.run, """async () => {
                  await page.evaluate(() => {
                    const area = document.querySelector('[data-item] textarea[data-label]');
                    area.value = 'bản nháp hai';
                    area.dispatchEvent(new Event('input'));
                  });
                  await page.evaluate(() => {
                    [...document.querySelectorAll('[data-item] button')]
                      .find((node) => node.textContent === 'Lưu nháp').click();
                  });
                  await page.waitForFunction(() => document.getElementById('status').textContent.includes('Đã lưu nháp'));
                  return await page.evaluate(() => ({status: document.getElementById('status').textContent,
                    sealed: document.querySelectorAll('[data-sealed]').length,
                    body: document.body.innerText}));
                }""")
                assert state["sealed"] == 0, state
                assert MODEL_VALUE not in state["body"], state
                _retry(browser.reload)
                _retry(browser.run, """async () => {
                  await page.waitForSelector('#workspace:not([hidden])');
                  await page.waitForSelector('[data-item] textarea[data-label]');
                  return true;
                }""")
                _retry(browser.install_network)
                _retry(browser.run, """async () => {
                  await page.evaluate(() => {
                    document.getElementById('round-select').dispatchEvent(new Event('change'));
                  });
                  await page.waitForSelector('[data-item] textarea[data-label]');
                  return true;
                }""")
                reloaded = _retry(browser.eval, """() => ({value: document.querySelector('[data-item] textarea[data-label]').value,
                  sealed: document.querySelectorAll('[data-sealed]').length,
                  body: document.body.innerText})""")
                assert reloaded["value"] == "bản nháp hai", reloaded
                assert reloaded["sealed"] == 0, reloaded
                assert MODEL_VALUE not in reloaded["body"], reloaded
                _retry(emit_browser, browser, "autosave_resume")
            finally:
                with contextlib.suppress(Exception):
                    _retry(browser.close, attempts=3)
        stored = _rows(dsn, "SELECT revision,label FROM data_review_drafts "
                            "WHERE tenant_id=%s AND item_id=%s AND reviewer_id=%s",
                       (TENANT, UUID(item_id), UUID(_user_id(MATH))))
        assert stored[0]["revision"] == 2, stored
        assert stored[0]["label"]["value"] == "bản nháp hai", stored
        emit("api-trace", "autosave_resume", api_trace)
        emit("db-readback", "autosave_resume", {"draft": stored[0]})


def _author_alias():
    api_trace = []
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        rejected = _create_round(client, "q04-author", author=TEACHER, reviewers=(TEACHER, LEAD))
        assert rejected.status_code == 403, rejected.text
        assert rejected.json()["error"]["code"] == "REVIEWER_AUTHOR_CONFLICT", rejected.json()
        api_trace += _trace(rejected)
        control = _create_round(client, "q04-author-control", author=TEACHER, reviewers=(MATH, LEAD))
        assert control.status_code == 201, control.text
        api_trace += _trace(control)
        stored = _rows(dsn, "SELECT count(*) AS total FROM data_review_assignments "
                            "WHERE tenant_id=%s AND round_id=%s AND role='REVIEWER'",
                       (TENANT, UUID(_round_id(control))))
        assert stored[0]["total"] == 2, stored
        emit("api-trace", "author_alias", api_trace)
        emit("db-readback", "author_alias", {"control_assignments": stored[0]["total"],
                                             "rejected_code": rejected.json()["error"]["code"]})


def _revoked_reviewer():
    api_trace = []
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        response = _create_round(client, "q04-revoked")
        round_id = _round_id(response)
        api_trace += _trace(response)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "UPDATE data_review_assignments SET status='REVOKED',revoked_at=now() "
                "WHERE tenant_id=%s AND round_id=%s AND reviewer_id=%s AND role='REVIEWER'",
                (TENANT, UUID(round_id), UUID(_user_id(MATH))))
            connection.commit()
        login(client, MATH)
        denied = client.get(f"/api/v1/data-reviews/rounds/{round_id}/items")
        assert denied.status_code == 403, denied.text
        assert denied.json()["error"]["code"] == "REVIEWER_NOT_ASSIGNED", denied.json()
        api_trace += _trace(denied)
        denied_commit = _commit(client, round_id, item_id, MATH_VALUE, "q04-revoked-math")
        assert denied_commit.status_code == 403, denied_commit.text
        assert denied_commit.json()["error"]["code"] == "REVIEWER_NOT_ASSIGNED", denied_commit.json()
        api_trace += _trace(denied_commit)
        login(client, LEAD)
        control = _commit(client, round_id, item_id, LEAD_VALUE, "q04-revoked-lead")
        assert control.status_code == 201, control.text
        api_trace += _trace(control)
        statuses = _rows(dsn, "SELECT reviewer_id,status FROM data_review_assignments "
                              "WHERE tenant_id=%s AND round_id=%s AND role='REVIEWER' ORDER BY status",
                         (TENANT, UUID(round_id)))
        assert sorted(row["status"] for row in statuses) == ["ASSIGNED", "REVOKED"], statuses
        emit("api-trace", "revoked_reviewer", api_trace)
        emit("db-readback", "revoked_reviewer",
             {"statuses": [{"reviewer_id": str(row["reviewer_id"]), "status": row["status"]}
                           for row in statuses]})


def _adjudicate_retains_votes():
    api_trace = []
    with pg() as (client, _app, dsn):
        login(client, TEACHER)
        response = _create_round(client, "q04-adjudicate")
        round_id = _round_id(response)
        api_trace += _trace(response)
        login(client, MATH)
        item_id = _item_id(client, round_id)
        first = _commit(client, round_id, item_id, MATH_VALUE, "q04-adj-math")
        assert first.status_code == 201, first.text
        api_trace += _trace(first)
        login(client, LEAD)
        second = _commit(client, round_id, item_id, LEAD_VALUE, "q04-adj-lead")
        assert second.status_code == 201, second.text
        api_trace += _trace(second)
        before = _rows(dsn, "SELECT id,reviewer_id,revision,label FROM data_review_votes "
                            "WHERE tenant_id=%s AND item_id=%s ORDER BY committed_at,id",
                       (TENANT, UUID(item_id)))
        assert len(before) == 2, before
        login(client, MATH)
        unauthorized = client.post(f"/api/v1/data-reviews/rounds/{round_id}/adjudications",
                                   json={"item_id": item_id, "decision": {"value": "khong-duoc"},
                                         "expected_revision": 0, "idempotency_key": "q04-adj-denied"},
                                   headers={"Idempotency-Key": "q04-adj-denied"})
        assert unauthorized.status_code == 403, unauthorized.text
        assert unauthorized.json()["error"]["code"] == "ADJUDICATOR_NOT_ASSIGNED", unauthorized.json()
        api_trace += _trace(unauthorized)
        login(client, ADMIN)
        adjudication = client.post(f"/api/v1/data-reviews/rounds/{round_id}/adjudications",
                                   json={"item_id": item_id, "decision": {"value": "nhãn-phân-xử"},
                                         "expected_revision": 0, "idempotency_key": "q04-adj-admin"},
                                   headers={"Idempotency-Key": "q04-adj-admin"})
        assert adjudication.status_code == 201, adjudication.text
        api_trace += _trace(adjudication)
        body = adjudication.json()
        assert body["label_revision"]["revision"] == 1, body
        assert body["label_revision"]["label"]["value"] == "nhãn-phân-xử", body
        assert set(body["label_revision"]["raw_vote_ids"]) == {str(row["id"]) for row in before}, body
        after = _rows(dsn, "SELECT id,reviewer_id,revision,label FROM data_review_votes "
                           "WHERE tenant_id=%s AND item_id=%s ORDER BY committed_at,id",
                      (TENANT, UUID(item_id)))
        assert after == before, (after, before)
        revisions = _rows(dsn, "SELECT revision,label,raw_vote_ids FROM data_review_label_revisions "
                               "WHERE tenant_id=%s AND item_id=%s", (TENANT, UUID(item_id)))
        assert len(revisions) == 1 and revisions[0]["revision"] == 1, revisions
        with psycopg.connect(dsn) as connection:
            with pytest.raises(psycopg.errors.RaiseException):
                connection.execute("UPDATE data_review_label_revisions SET label='{}'::jsonb "
                                   "WHERE tenant_id=%s AND item_id=%s", (TENANT, UUID(item_id)))
            connection.rollback()
        emit("api-trace", "adjudicate_retains_votes", api_trace)
        emit("db-readback", "adjudicate_retains_votes",
             {"retained": [{"vote_id": str(row["id"]), "reviewer_id": str(row["reviewer_id"]),
                            "label": row["label"]} for row in after],
              "label_revision": {"revision": revisions[0]["revision"],
                                 "raw_vote_ids": revisions[0]["raw_vote_ids"]}})


CASES: dict[str, Callable[[], None]] = {
    "blind_two_reviewers": _blind_two_reviewers,
    "model_suggestion_hidden": _model_suggestion_hidden,
    "other_vote_hidden": _other_vote_hidden,
    "autosave_resume": _autosave_resume,
    "author_alias": _author_alias,
    "revoked_reviewer": _revoked_reviewer,
    "adjudicate_retains_votes": _adjudicate_retains_votes,
}
