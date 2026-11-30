"""Shared builders for lesson-plan integration tests."""
from scripts.seed_mvc import fixture_id

CLASS_8A1 = fixture_id("class-8a1")
TENANT = fixture_id("school-demo")
CURRICULUM_VERSION = "synthetic-khtn8-v1"
CONCEPT = "KHTN8.CHEM.MASS_CONSERVATION"


def plan_body(**overrides):
    body = {"concept_id": CONCEPT, "curriculum_version": CURRICULUM_VERSION, "class_id": str(CLASS_8A1),
            "title": "Dung dịch 8A", "duration_minutes": 45, "class_size": 32, "pattern": "FIVE_E", "notes": ""}
    body.update(overrides)
    return body


def create_plan(client, key="lp-1", **overrides):
    response = client.post("/api/v1/lesson-plans", json=plan_body(**overrides),
                           headers={"Idempotency-Key": key})
    assert response.status_code == 202, response.text
    return response.json()


def generate(app):
    from khtn.application.lesson_worker import run_lesson_once

    return run_lesson_once(app.state.db, app.state.settings, TENANT)


def approved_checks():
    return {key: True for key in ["curriculum", "pedagogy", "logistics", "differentiation", "safety"]}
