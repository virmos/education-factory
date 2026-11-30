"""Shared builders for adaptive-assessment integration tests."""

from scripts.seed_mvc import fixture_id

CLASS_8A1 = fixture_id("class-8a1")
TENANT = fixture_id("school-demo")


def question_body(concept_id="KHTN8.CHEM.MASS_CONSERVATION", title="Bảo toàn khối lượng", max_points=10.0):
    half = max_points / 2
    return {
        "concept_id": concept_id,
        "title": title,
        "prompt": "Giải thích định luật bảo toàn khối lượng trong phản ứng xảy ra trong bình kín.",
        "expected_outcome": "Nêu và vận dụng được định luật bảo toàn khối lượng.",
        "difficulty_level": "STANDARD",
        "rubric": {
            "criteria": [
                {"id": "crit_law", "name": "Phát biểu định luật", "max_points": half,
                 "description": "Phát biểu khối lượng các chất được bảo toàn trong phản ứng kín",
                 "benchmark_exemplars": ["Khối lượng các chất phản ứng bằng khối lượng sản phẩm"]},
                {"id": "crit_apply", "name": "Vận dụng tính toán", "max_points": max_points - half,
                 "description": "Áp dụng định luật để giải thích hoặc tính khối lượng chất",
                 "benchmark_exemplars": ["Khối lượng sản phẩm bằng tổng khối lượng chất tham gia"],
                 "misconception_codes": ["GAS_LOSS_CONFUSION"]},
            ],
            "misconceptions": [
                {"code": "GAS_LOSS_CONFUSION", "name": "Khí không có khối lượng",
                 "deduction_guideline": "Trừ điểm khi cho rằng khí sinh ra không có khối lượng."},
            ],
        },
    }


def create_question(client, body=None, key="q-create"):
    body = body or question_body()
    response = client.post("/api/v1/questions", json=body, headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def create_assignment(client, question_id, key="a-create", **overrides):
    body = {"class_id": str(CLASS_8A1), "title": "Bài tập KHTN", "question_ids": [question_id],
            "allow_late_submissions": False}
    body.update(overrides)
    response = client.post("/api/v1/assessment/assignments", json=body, headers={"Idempotency-Key": key})
    assert response.status_code == 201, response.text
    return response.json()


def submit(client, assignment_id, question_id, answer, key="sub-1", duration=30):
    return client.post(
        f"/api/v1/assignments/{assignment_id}/submit",
        json={"question_id": question_id, "answer_text": answer, "idempotency_key": key,
              "response_duration_seconds": duration},
    )


def score_now(app):
    import khtn.worker as worker

    return worker.run_scoring_once(app.state.db, app.state.settings, TENANT)


def student_id_for(client, subject):
    from scripts.seed_mvc import fixture_id as _fixture

    legacy = subject.replace("student-", "")
    return _fixture(legacy)
