from tests.integration.conftest import login

PAGES = ["/question_studio.html", "/student_exam.html", "/teacher_review.html", "/instructional_planner.html",
         "/lesson-plans.html", "/assessment.css", "/assessment.js", "/lesson-plans.css",
         "/question_studio.js", "/student_exam.js", "/teacher_review.js", "/instructional_planner.js",
         "/lesson-plans.js"]


def test_assessment_pages_served(pg_app):
    client, app, dsn = pg_app
    login(client, "teacher-khtn")
    for path in PAGES:
        response = client.get(path)
        assert response.status_code == 200, (path, response.status_code)
        assert response.content
