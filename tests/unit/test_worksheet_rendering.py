import json
from pathlib import Path

from khtn.rendering.worksheet import render_pair
from khtn.domain.content import validate_content


ROOT = Path(__file__).resolve().parents[2]


def test_student_sheet_and_teacher_key_share_content_but_do_not_leak_answers(tmp_path):
    content = validate_content(json.loads((ROOT / "demo/mvc-v1/content.json").read_text()))
    student, key, content_hash = render_pair(content, "volume-practice-v1")
    template = next(t for t in content["templates"] if t["id"] == "volume-practice-v1")
    answers = [item["answer_key"] for item in [*template["items"], template["follow_up"]]]
    assert f'mvc-content-sha256" content="{content_hash}' in student
    assert f'mvc-content-sha256" content="{content_hash}' in key
    assert "Phiếu học tập" in student and "Đáp án và tiêu chí giáo viên" in key
    assert all(answer not in student for answer in answers)
    assert all(answer in key for answer in answers)
    assert "response-line" in student and '<p class="answer">' not in student


def test_worksheet_renderer_is_deterministic(tmp_path):
    content = validate_content(json.loads((ROOT / "demo/mvc-v1/content.json").read_text()))
    first = render_pair(content, "ratio-check-v1")
    second = render_pair(content, "ratio-check-v1")
    assert first == second
