from __future__ import annotations

import contextlib
import copy
import json
import re
import zipfile
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import unescape

from khtn.application.lesson_provider import build_candidate
from khtn.domain import lesson_planner
from khtn.domain.errors import DomainError
from khtn.domain.lesson_contracts import AssessmentLink, bind_content
from khtn.rendering.lesson_plan import PROJECTION_PART, build_projection, render_docx
from scripts.seed_mvc import _synthetic_lesson_concept
from tests.integration import conftest
from tests.integration._lesson import approved_checks, create_plan, generate
from tests.integration.conftest import login

RECORD_PATH = Path(__file__).resolve().parents[2] / "specs/002-lesson-plan-generator/examples/pedagogical-recommendation.json"
TITLE = "Định luật bảo toàn khối lượng"


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _reject(callback, code, status):
    try:
        callback()
    except DomainError as error:
        assert error.code == code, (error.code, code)
        assert error.status == status, (error.status, status)
        return error
    raise AssertionError(f"expected DomainError {code}")


def _concept():
    return _synthetic_lesson_concept(
        "KHTN8.CHEM.MASS_CONSERVATION", TITLE,
        "Trong phản ứng kín, tổng khối lượng các chất được bảo toàn.",
        [("claim-mass", "Khối lượng các chất phản ứng bằng khối lượng sản phẩm.", "FACT")],
    )


def _request():
    return {"concept_id": "KHTN8.CHEM.MASS_CONSERVATION", "curriculum_version": "synthetic-khtn8-v1",
            "class_id": str(uuid4()), "title": TITLE, "duration_minutes": 45, "class_size": 32,
            "pattern": "FIVE_E", "notes": ""}


def _record():
    return json.loads(RECORD_PATH.read_text())


def _bound_content():
    base = build_candidate(_request(), _concept())
    link = AssessmentLink(activity_id=base.activities[0].id, question_id=uuid4(), rubric_id=uuid4(),
                          rubric_version=2, snapshot_sha256="a" * 64)
    return bind_content(base.model_copy(update={"assessment_links": [link]}), _record(), "PRIMARY")


def _docx_projection(raw):
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        return json.loads(archive.read(PROJECTION_PART).decode("utf-8"))


def _docx_text(raw):
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        document = archive.read("word/document.xml").decode("utf-8")
    return unescape(" ".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", document)))


def _rebalanced(content):
    targets = {"ENGAGE": 5, "EXPLORE": 15, "EXPLAIN": 9, "ELABORATE": 9, "EVALUATE": 7}
    updated = copy.deepcopy(content)
    for activity in updated["activities"]:
        if activity["setting"] == "IN_CLASS":
            activity["duration_minutes"] = targets[activity["stage"]]
    return updated


def _duration():
    content = _bound_content()
    totals = lesson_planner.plan_totals(content)
    assert totals["declared_minutes"] == 45
    assert totals["in_class_minutes"] == 45
    assert totals["periods"] == {"1": 45}
    assert totals["balanced"] is True
    assert lesson_planner.require_balanced_plan(content) == totals
    broken = copy.deepcopy(content.model_dump(mode="json"))
    broken["activities"][0]["duration_minutes"] += 1
    from khtn.domain.lesson_contracts import parse_plan_content

    _reject(lambda: lesson_planner.require_balanced_plan(parse_plan_content(broken)),
            "LESSON_TIME_TOTAL", 422)


def _source_anchor():
    content = _bound_content()
    anchors = lesson_planner.source_anchors(content)
    pre = [item for item in anchors if item["kind"] == "PRE"]
    assessments = [item for item in anchors if item["kind"] == "ASSESSMENT"]
    assert len(pre) == 1 and len(assessments) == 1
    link = content.assessment_links[0]
    assert assessments[0]["question_id"] == str(link.question_id)
    assert assessments[0]["rubric_version"] == 2
    assert assessments[0]["snapshot_sha256"] == "a" * 64
    projection = build_projection(content.model_dump(mode="json"))
    assert projection["sources"]["kind"] == "PRE"
    assert projection["sources"]["recommendation_id"] == pre[0]["recommendation_id"]
    assert projection["sources"]["recommendation_sha256"] == pre[0]["recommendation_sha256"]
    embedded = _docx_projection(render_docx(projection))
    assert embedded["sources"] == projection["sources"]
    plain = build_candidate(_request(), _concept())
    assert lesson_planner.source_anchors(plain) == []


def _strategy():
    content = _bound_content()
    binding = lesson_planner.strategy_binding(content)
    assert binding["choice"] == "PRIMARY"
    assert binding["strategy"] == _record()["primary"]["strategy"]
    assert binding["recommendation_sha256"] == _record()["recommendation_sha256"]
    projection = build_projection(content.model_dump(mode="json"))
    assert projection["recommendation"]["strategy"] == binding["strategy"]
    text = _docx_text(render_docx(projection))
    assert binding["strategy"] in text
    plain = build_candidate(_request(), _concept())
    _reject(lambda: lesson_planner.strategy_binding(plain), "STRATEGY_MISSING", 409)


def _docx_parity():
    content = _bound_content()
    projection = build_projection(content.model_dump(mode="json"))
    embedded = _docx_projection(render_docx(projection))
    assert embedded == projection
    assert embedded["timing"]["total_in_class"] == 45
    assert embedded["recommendation"]["strategy"] == lesson_planner.strategy_binding(content)["strategy"]
    assert embedded["sources"] == projection["sources"]
    assert embedded["activities"][0]["objectives"] == projection["activities"][0]["objectives"]


def _edit_revision():
    with _pg() as (client, app, _dsn):
        login(client, "teacher-khtn")
        created = create_plan(client, key="cm07-edit")
        assert generate(app)["state"] == "READY"
        detail = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
        assert detail["current_revision"] == 1
        first = client.put(f"/api/v1/lesson-plans/{created['id']}",
                           json={"expected_revision": 1, "content": _rebalanced(detail["content"])},
                           headers={"Idempotency-Key": "cm07-edit-1"})
        assert first.status_code == 200, first.text
        assert first.json()["revision"] == 2
        stale = client.put(f"/api/v1/lesson-plans/{created['id']}",
                           json={"expected_revision": 1, "content": _rebalanced(detail["content"])},
                           headers={"Idempotency-Key": "cm07-edit-2"})
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "VERSION_CONFLICT"
        reread = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
        assert reread["current_revision"] == 2
        assert reread["content_sha256"] == first.json()["content_sha256"]
        login(client, "lead")
        approved = client.post(f"/api/v2/lesson-plans/{created['id']}/review",
                               json={"expected_revision": 2, "content_sha256": reread["content_sha256"],
                                     "checks": approved_checks()},
                               headers={"Idempotency-Key": "cm07-review"})
        assert approved.status_code == 200, approved.text
        assert approved.json()["state"] == "APPROVED"
        login(client, "teacher-khtn")
        blocked = client.put(f"/api/v1/lesson-plans/{created['id']}",
                             json={"expected_revision": 2, "content": _rebalanced(detail["content"])},
                             headers={"Idempotency-Key": "cm07-edit-3"})
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "LESSON_STATE"
        final = client.get(f"/api/v1/lesson-plans/{created['id']}").json()
        assert final["current_revision"] == 2
        assert final["content_sha256"] == reread["content_sha256"]


CASES: dict[str, Callable[[], None]] = {
    "duration": _duration,
    "source_anchor": _source_anchor,
    "strategy": _strategy,
    "edit_revision": _edit_revision,
    "docx_parity": _docx_parity,
}
