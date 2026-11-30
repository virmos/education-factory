from __future__ import annotations

import json
import os
from collections.abc import Callable
from uuid import NAMESPACE_URL, uuid5

os.environ.setdefault("npm_config_cache", "/tmp/opencode/khtn-q11-npm-cache")

import psycopg
from psycopg.types.json import Jsonb

from scripts.rehearse_accessibility import Browser
from scripts.seed_mvc import fixture_id
from tests.integration._assessment import CLASS_8A1, TENANT
from tests.integration._data_harness import emit, emit_browser, pg, serve
from tests.integration.conftest import login

FUNCTION = "test_review_pagination"

CLASS_8A2 = fixture_id("class-8a2")
CLASS_8A3 = uuid5(NAMESPACE_URL, "khtn-mvc-v1:class-8a3")
TEACHER = fixture_id("school-demo:teacher-khtn")
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"
TOTAL = 101
PENDING = 80
APPROVED = 15
RETRACTED = 6
ANSWER = "Khối lượng các chất phản ứng bằng khối lượng sản phẩm trong bình kín."
CRITERIA = [
    {"criterion_id": "crit_law", "max_points": 5.0, "awarded_points": 3.0,
     "reasoning": "Nêu đúng định luật bảo toàn khối lượng.", "evidence_quote": "khối lượng"},
    {"criterion_id": "crit_apply", "max_points": 5.0, "awarded_points": 2.0,
     "reasoning": "Vận dụng còn thiếu bước.", "evidence_quote": "bảo toàn"},
]
STATES = ["PENDING_REVIEW"] * PENDING + ["TEACHER_APPROVED"] * APPROVED + ["RETRACTED"] * RETRACTED


def _uuid(key):
    return uuid5(NAMESPACE_URL, f"khtn-q11:{key}")


def _evaluation_ids(tag, count):
    return [str(_uuid(f"{tag}-evaluation-{index}")) for index in range(count)]


def _seed_class(connection, class_id, tag, count, states, submitted_at, confidence):
    question_id = _uuid(f"{tag}-question")
    rubric_id = _uuid(f"{tag}-rubric")
    assignment_id = _uuid(f"{tag}-assignment")
    connection.execute(
        """INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,created_by)
           VALUES(%s,%s,%s,%s,%s,%s,'STANDARD',%s) ON CONFLICT DO NOTHING""",
        (TENANT, question_id, CONCEPT, f"Q11 {tag}", "Giải thích định luật bảo toàn khối lượng.",
         "Nêu và vận dụng được định luật bảo toàn khối lượng.", TEACHER))
    connection.execute(
        """INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,misconceptions,created_by)
           VALUES(%s,%s,%s,1,10,%s,'[]'::jsonb,%s) ON CONFLICT DO NOTHING""",
        (TENANT, rubric_id, question_id, Jsonb({"version": 1, "criteria": CRITERIA}), TEACHER))
    connection.execute(
        """INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,allow_late_submissions,created_by)
           VALUES(%s,%s,%s,%s,%s,false,%s) ON CONFLICT DO NOTHING""",
        (TENANT, assignment_id, class_id, f"Q11 {tag}", Jsonb([str(question_id)]), TEACHER))
    question_snapshot = {"concept_id": CONCEPT}
    rubric_snapshot = {"version": 1, "criteria": CRITERIA, "misconceptions": []}
    for index in range(count):
        connection.execute(
            """INSERT INTO students(tenant_id,id,legacy_id,external_id,display_name,user_id)
               VALUES(%s,%s,%s,%s,%s,NULL) ON CONFLICT DO NOTHING""",
            (TENANT, _uuid(f"{tag}-student-{index}"), f"q11-{tag}-{index:03d}",
             f"Q11-{tag.upper()}-{index:03d}", f"Q11 {tag} học sinh {index:02d}"))
        connection.execute(
            """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
               answer_text,question_snapshot,rubric_snapshot,idempotency_key,is_late,anomaly_flags,submitted_at,
               status,answer_sha256,answer_normalization_version)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,false,'[]'::jsonb,%s,'SCORED','','nfc-lf-v1')
               ON CONFLICT DO NOTHING""",
            (TENANT, _uuid(f"{tag}-submission-{index}"), assignment_id, _uuid(f"{tag}-student-{index}"),
             question_id, rubric_id, f"{ANSWER} (bài {index})", Jsonb(question_snapshot), Jsonb(rubric_snapshot),
             f"q11-{tag}-{index:03d}", submitted_at))
        connection.execute(
            """INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,
               detected_misconceptions,feedback_text,confidence_score,scoring_source,state,teacher_notes,semantic_state)
               VALUES(%s,%s,%s,5,10,%s,'[]'::jsonb,'',%s,'MODEL',%s,'','REVIEWABLE') ON CONFLICT DO NOTHING""",
            (TENANT, _uuid(f"{tag}-evaluation-{index}"), _uuid(f"{tag}-submission-{index}"),
             Jsonb(CRITERIA), confidence, states[index]))


def _seed(dsn):
    with psycopg.connect(dsn) as connection:
        connection.execute(
            """INSERT INTO classes(tenant_id,id,legacy_id,name,school_year,grade)
               VALUES(%s,%s,'class-8a3','8A3','2026–27',8) ON CONFLICT DO NOTHING""",
            (TENANT, CLASS_8A3))
        connection.execute(
            """INSERT INTO memberships(tenant_id,id,user_id,class_id,subject,actions,starts_at,ends_at,granted_by)
               VALUES(%s,%s,%s,%s,'KHTN',%s,'2026-08-01T00:00:00+07:00','2027-08-01T00:00:00+07:00',%s)
               ON CONFLICT DO NOTHING""",
            (TENANT, _uuid("membership-8a3"), TEACHER, CLASS_8A3,
             ["read", "instruct", "assign", "evidence"], TEACHER))
        _seed_class(connection, CLASS_8A1, "8a1", TOTAL, STATES, "2026-09-10T08:00:00+07:00", 0.5)
        _seed_class(connection, CLASS_8A2, "8a2", 3, ["PENDING_REVIEW"] * 3,
                    "2026-09-11T08:00:00+07:00", 0.9)
        connection.commit()


def _fetch_page(client, class_id, offset=0, limit=50, state=None):
    params = {"class_id": str(class_id), "offset": offset, "limit": limit}
    if state:
        params["state"] = state
    response = client.get("/api/v1/evaluations/review-queue", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _collect(client, class_id, limit=50, state=None):
    items, offset, total = [], 0, None
    while True:
        page = _fetch_page(client, class_id, offset, limit, state)
        total = page["total"]
        items.extend(page["items"])
        if not page["has_more"]:
            return items, total
        offset = page["next_offset"]


def _open_review(browser):
    browser.open("/teacher_review.html")
    browser.run("""async () => {
      await page.waitForFunction(() => document.querySelectorAll('#account option').length > 1);
      await page.evaluate(() => { document.querySelector('#account').value = 'teacher-khtn'; });
      await page.evaluate(() => document.getElementById('login-button').click());
      await page.waitForSelector('#workspace:not([hidden])');
      await page.waitForSelector('#queue .card, #queue p');
      return true;
    }""")


def _choose_class(browser, class_id, expected_text):
    browser.run("""async () => {
      await page.evaluate((value) => {
        const select = document.getElementById('class-select');
        select.value = value;
        select.dispatchEvent(new Event('change'));
      }, %s);
      return true;
    }""" % json.dumps(str(class_id)))
    browser.run("""async () => {
      await page.waitForFunction((text) => {
        const info = document.getElementById('review-page-info');
        return info && info.textContent.includes(text);
      }, %s);
      return true;
    }""" % json.dumps(expected_text))


def _page_through(browser):
    collected = []
    for _ in range(8):
        collected.extend(browser.eval(
            "() => [...document.querySelectorAll('#queue .card')].map(card => card.dataset.evaluation)"))
        more = browser.eval(
            "() => { const next = document.getElementById('review-next'); return !!(next && !next.disabled); }")
        if not more:
            break
        previous = browser.eval("() => document.getElementById('review-page-info').textContent")
        browser.run("""async () => {
          await page.evaluate(() => document.getElementById('review-next').click());
          return true;
        }""")
        browser.run("""async () => {
          await page.waitForFunction((text) => {
            const info = document.getElementById('review-page-info');
            return info && info.textContent !== text;
          }, %s);
          return true;
        }""" % json.dumps(previous))
    return collected


def _approve(client, evaluation_id):
    response = client.post(f"/api/v1/evaluations/{evaluation_id}/approve", json={})
    assert response.status_code == 200, response.text
    return response.json()


def _pages_50_50_1():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        expected = set(_evaluation_ids("8a1", TOTAL))
        pages = [_fetch_page(client, CLASS_8A1, offset, 50) for offset in (0, 50, 100)]
        assert [len(page["items"]) for page in pages] == [50, 50, 1], [len(page["items"]) for page in pages]
        assert [page["total"] for page in pages] == [TOTAL, TOTAL, TOTAL], [page["total"] for page in pages]
        ids = [item["id"] for page in pages for item in page["items"]]
        assert len(ids) == TOTAL and len(set(ids)) == TOTAL, (len(ids), len(set(ids)))
        assert set(ids) == expected
        assert pages[0]["has_more"] is True and pages[0]["next_offset"] == 50
        assert pages[1]["has_more"] is True and pages[1]["next_offset"] == 100
        assert pages[2]["has_more"] is False and pages[2]["next_offset"] is None
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                _open_review(browser)
                collected = _page_through(browser)
                assert len(collected) == TOTAL and len(set(collected)) == TOTAL, (len(collected), len(set(collected)))
                assert set(collected) == expected
                info = browser.eval("() => document.getElementById('review-page-info').textContent")
                assert str(TOTAL) in info, info
                emit_browser(browser, "pages_50_50_1")
            finally:
                browser.close()
        emit("api-trace", "pages_50_50_1",
             [{"path": "/api/v1/evaluations/review-queue", "offset": page["offset"], "limit": page["limit"],
               "total": page["total"], "items": len(page["items"]), "has_more": page["has_more"],
               "next_offset": page["next_offset"]} for page in pages])
        emit("db-readback", "pages_50_50_1",
             {"total_rows": TOTAL, "page_sizes": [len(page["items"]) for page in pages],
              "distinct_ids": len(set(ids)), "browser_distinct_ids": len(set(collected))})


def _total_filter():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        unfiltered = _fetch_page(client, CLASS_8A1, 0, 50)
        pending = _fetch_page(client, CLASS_8A1, 0, 50, "PENDING_REVIEW")
        approved = _fetch_page(client, CLASS_8A1, 0, 50, "TEACHER_APPROVED")
        retracted = _fetch_page(client, CLASS_8A1, 0, 50, "RETRACTED")
        assert unfiltered["total"] == TOTAL, unfiltered["total"]
        assert pending["total"] == PENDING, pending["total"]
        assert approved["total"] == APPROVED, approved["total"]
        assert retracted["total"] == RETRACTED, retracted["total"]
        assert all(item["state"] == "PENDING_REVIEW" for item in pending["items"])
        pending_items, pending_total = _collect(client, CLASS_8A1, 50, "PENDING_REVIEW")
        pending_pages = [_fetch_page(client, CLASS_8A1, 0, 50, "PENDING_REVIEW"),
                         _fetch_page(client, CLASS_8A1, 50, 50, "PENDING_REVIEW")]
        assert [len(page["items"]) for page in pending_pages] == [50, 30]
        assert len(pending_items) == pending_total == PENDING
        assert len({item["id"] for item in pending_items}) == PENDING
        emit("api-trace", "total_filter",
             [{"path": "/api/v1/evaluations/review-queue", "state": "ALL", "total": unfiltered["total"]},
              {"path": "/api/v1/evaluations/review-queue", "state": "PENDING_REVIEW", "total": pending["total"]},
              {"path": "/api/v1/evaluations/review-queue", "state": "TEACHER_APPROVED", "total": approved["total"]},
              {"path": "/api/v1/evaluations/review-queue", "state": "RETRACTED", "total": retracted["total"]}])
        emit("db-readback", "total_filter",
             {"all": unfiltered["total"], "pending": pending["total"], "approved": approved["total"],
              "retracted": retracted["total"], "pending_ids": len({item["id"] for item in pending_items})})


def _stable_ties():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        first = [_fetch_page(client, CLASS_8A1, offset, 50) for offset in (0, 50, 100)]
        second = [_fetch_page(client, CLASS_8A1, offset, 50) for offset in (0, 50, 100)]
        first_ids = [item["id"] for page in first for item in page["items"]]
        second_ids = [item["id"] for page in second for item in page["items"]]
        assert first_ids == second_ids
        assert len(first_ids) == len(set(first_ids)) == TOTAL
        assert first_ids == sorted(first_ids)
        with psycopg.connect(dsn) as connection:
            tie_rows = connection.execute(
                "SELECT count(*) FROM student_submissions s JOIN assignments a "
                "ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id "
                "WHERE s.tenant_id=%s AND a.class_id=%s AND s.submitted_at='2026-09-10T08:00:00+07:00'",
                (TENANT, CLASS_8A1)).fetchone()[0]
        assert tie_rows == TOTAL, tie_rows
        emit("api-trace", "stable_ties",
             [{"path": "/api/v1/evaluations/review-queue", "pass": index + 1, "offset": page["offset"],
               "items": len(page["items"])} for index, page in enumerate(first + second)])
        emit("db-readback", "stable_ties",
             {"tied_rows": tie_rows, "repeat_identical": first_ids == second_ids,
              "ordered_by_id": first_ids == sorted(first_ids)})


def _class_reset():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                _open_review(browser)
                next_disabled = browser.eval(
                    "() => document.getElementById('review-next').disabled")
                assert next_disabled is False, next_disabled
                previous = browser.eval("() => document.getElementById('review-page-info').textContent")
                browser.run("""async () => {
                  await page.evaluate(() => document.getElementById('review-next').click());
                  return true;
                }""")
                browser.run("""async () => {
                  await page.waitForFunction((text) => document.getElementById('review-page-info').textContent !== text, %s);
                  return true;
                }""" % json.dumps(previous))
                browser.run("""async () => {
                  await page.evaluate(() => {
                    const box = document.querySelector('#queue input[data-select]');
                    box.checked = true;
                    box.dispatchEvent(new Event('change'));
                  });
                  return true;
                }""")
                selected_before = browser.eval("() => document.getElementById('review-selection').textContent")
                assert "1" in selected_before, selected_before
                _choose_class(browser, CLASS_8A2, "3 kết quả")
                state = browser.eval("""() => ({
                  info: document.getElementById('review-page-info').textContent,
                  nextDisabled: document.getElementById('review-next').disabled,
                  previousDisabled: document.getElementById('review-previous').disabled,
                  selection: document.getElementById('review-selection').textContent,
                  checked: [...document.querySelectorAll('#queue input[data-select]')].filter(box => box.checked).length,
                  cards: [...document.querySelectorAll('#queue .card')].map(card => card.dataset.evaluation),
                })""")
                assert "Trang 1/1" in state["info"], state
                assert state["nextDisabled"] and state["previousDisabled"], state
                assert state["selection"] == "" and state["checked"] == 0, state
                assert set(state["cards"]) == set(_evaluation_ids("8a2", 3)), state
                emit_browser(browser, "class_reset")
            finally:
                browser.close()
        api_state = _fetch_page(client, CLASS_8A2, 0, 50)
        assert api_state["total"] == 3, api_state
        assert {item["id"] for item in api_state["items"]} == set(_evaluation_ids("8a2", 3))
        emit("api-trace", "class_reset",
             [{"path": "/api/v1/evaluations/review-queue", "class": "8a1", "total": TOTAL},
              {"path": "/api/v1/evaluations/review-queue", "class": "8a2", "total": api_state["total"]}])
        emit("db-readback", "class_reset",
             {"reset_info": state["info"], "selection": state["selection"],
              "checked": state["checked"], "cards": len(state["cards"])})


def _post_mutation():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        before = _fetch_page(client, CLASS_8A1, 0, 50, "PENDING_REVIEW")
        assert before["total"] == PENDING, before["total"]
        target = before["items"][0]["id"]
        approval = _approve(client, target)
        after_pending = _fetch_page(client, CLASS_8A1, 0, 50, "PENDING_REVIEW")
        after_approved = _fetch_page(client, CLASS_8A1, 0, 50, "TEACHER_APPROVED")
        unfiltered = _fetch_page(client, CLASS_8A1, 0, 50)
        assert after_pending["total"] == PENDING - 1, after_pending["total"]
        assert target not in {item["id"] for item in after_pending["items"]}
        assert after_approved["total"] == APPROVED + 1, after_approved["total"]
        assert target in {item["id"] for item in after_approved["items"]}
        assert unfiltered["total"] == TOTAL, unfiltered["total"]
        correction = client.post(
            f"/api/v1/evaluations/{target}/correct",
            json={"override_total_score": 9.0, "reason": "Chỉnh điểm sau khi rà soát lại bài làm",
                  "criteria_overrides": [{"criterion_id": "crit_law", "awarded_points": 5.0},
                                         {"criterion_id": "crit_apply", "awarded_points": 4.0}],
                  "expected_evidence_revision": approval["evidence_revision"]},
            headers={"Idempotency-Key": f"q11-correct-{target}"})
        assert correction.status_code == 200, correction.text
        corrected = correction.json()
        assert corrected["total_score"] == 9.0, corrected
        refreshed = _fetch_page(client, CLASS_8A1, 0, 50, "TEACHER_APPROVED")
        row = next(item for item in refreshed["items"] if item["id"] == target)
        assert row["total_score"] == 9.0 and row["state"] == "TEACHER_APPROVED", row
        emit("api-trace", "post_mutation",
             [{"path": "/evaluations/review-queue", "state": "PENDING_REVIEW", "total": PENDING},
              {"path": "/evaluations/{id}/approve", "status": 200, "evidence_revision": approval["evidence_revision"]},
              {"path": "/evaluations/review-queue", "state": "PENDING_REVIEW", "total": after_pending["total"]},
              {"path": "/evaluations/{id}/correct", "status": 200, "total_score": corrected["total_score"]},
              {"path": "/evaluations/review-queue", "state": "TEACHER_APPROVED", "total": refreshed["total"]}])
        emit("db-readback", "post_mutation",
             {"pending_before": PENDING, "pending_after": after_pending["total"],
              "approved_after": refreshed["total"], "corrected_score": row["total_score"], "target": target})


def _concurrent_page_policy():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        expected = set(_evaluation_ids("8a1", TOTAL))
        first = [_fetch_page(client, CLASS_8A1, offset, 50) for offset in (0, 50, 100)]
        first_ids = [item["id"] for page in first for item in page["items"]]
        assert set(first_ids) == expected and len(first_ids) == TOTAL
        target = next(item["id"] for item in first[0]["items"] if item["state"] == "PENDING_REVIEW")
        _approve(client, target)
        second = [_fetch_page(client, CLASS_8A1, offset, 50) for offset in (0, 50, 100)]
        second_ids = [item["id"] for page in second for item in page["items"]]
        assert [page["total"] for page in second] == [TOTAL, TOTAL, TOTAL]
        assert len(second_ids) == TOTAL and len(set(second_ids)) == TOTAL, (len(second_ids), len(set(second_ids)))
        assert set(second_ids) == expected
        assert first_ids == second_ids
        emit("api-trace", "concurrent_page_policy",
             [{"path": "/evaluations/review-queue", "phase": "before-edit", "offset": page["offset"],
               "items": len(page["items"]), "total": page["total"]} for page in first]
             + [{"path": "/evaluations/{id}/approve", "phase": "concurrent-unrelated-edit", "status": 200}]
             + [{"path": "/evaluations/review-queue", "phase": "after-edit", "offset": page["offset"],
                 "items": len(page["items"]), "total": page["total"]} for page in second])
        emit("db-readback", "concurrent_page_policy",
             {"policy": "offset/limit over immutable (submitted_at DESC, id); re-fetch offset 0 after mutation",
              "identical_pages": first_ids == second_ids, "distinct_ids": len(set(second_ids)), "total": TOTAL})


def _empty_control():
    with pg() as (client, app, dsn):
        _seed(dsn)
        login(client, "teacher-khtn")
        empty = _fetch_page(client, CLASS_8A3, 0, 50)
        single = _fetch_page(client, CLASS_8A2, 0, 50)
        assert empty["items"] == [] and empty["total"] == 0, empty
        assert empty["has_more"] is False and empty["next_offset"] is None, empty
        assert single["total"] == 3 and len(single["items"]) == 3 and single["has_more"] is False, single
        assert single["items"][0]["state"] == "PENDING_REVIEW"
        with serve(app) as origin:
            browser = Browser(origin)
            try:
                _open_review(browser)
                _choose_class(browser, CLASS_8A3, "0 kết quả")
                empty_state = browser.eval("""() => ({
                  empty: !!document.querySelector('#queue [data-empty]'),
                  cards: document.querySelectorAll('#queue .card').length,
                  notice: document.getElementById('notice').textContent,
                  info: document.getElementById('review-page-info').textContent,
                  nextDisabled: document.getElementById('review-next').disabled,
                })""")
                assert empty_state["empty"] and empty_state["cards"] == 0, empty_state
                assert empty_state["notice"] == "", empty_state
                assert "0 kết quả" in empty_state["info"] and empty_state["nextDisabled"], empty_state
                _choose_class(browser, CLASS_8A2, "3 kết quả")
                single_state = browser.eval("""() => ({
                  cards: [...document.querySelectorAll('#queue .card')].map(card => card.dataset.evaluation),
                  info: document.getElementById('review-page-info').textContent,
                  nextDisabled: document.getElementById('review-next').disabled,
                  notice: document.getElementById('notice').textContent,
                })""")
                assert set(single_state["cards"]) == set(_evaluation_ids("8a2", 3)), single_state
                assert "Trang 1/1" in single_state["info"] and single_state["nextDisabled"], single_state
                assert single_state["notice"] == "", single_state
                emit_browser(browser, "empty_control")
            finally:
                browser.close()
        emit("api-trace", "empty_control",
             [{"path": "/api/v1/evaluations/review-queue", "class": "8a3", "total": empty["total"],
               "items": len(empty["items"]), "has_more": empty["has_more"]},
              {"path": "/api/v1/evaluations/review-queue", "class": "8a2", "total": single["total"],
               "items": len(single["items"]), "has_more": single["has_more"]}])
        emit("db-readback", "empty_control",
             {"empty_total": empty["total"], "empty_cards": empty_state["cards"],
              "single_total": single["total"], "single_cards": len(single_state["cards"]),
              "single_info": single_state["info"]})


CASES: dict[str, Callable[[], None]] = {
    "pages_50_50_1": _pages_50_50_1,
    "total_filter": _total_filter,
    "stable_ties": _stable_ties,
    "class_reset": _class_reset,
    "post_mutation": _post_mutation,
    "concurrent_page_policy": _concurrent_page_policy,
    "empty_control": _empty_control,
}
