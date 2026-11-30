"""Production-shaped app factory. The legacy server is not mounted here."""
from contextlib import asynccontextmanager
import logging
from urllib.parse import urlparse
from uuid import uuid4
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from khtn.api import auth, roster, oidc, evidence, imports, trends, reporting, exports, results, collaboration, instruction, vendor, telemetry
from khtn.config import Settings, ROOT
from khtn.domain.errors import DomainError
from khtn.persistence.db import Database

log = logging.getLogger("khtn")


class RequestBoundary:
    def __init__(self, app, settings):
        self.app, self.settings = app, settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode() for k,v in scope["headers"]}
        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        async def reject(status, code, message):
            response = JSONResponse({"error": {"code": code, "message": message,
                         "request_id": request_id, "fields": [], "retryable": False}}, status_code=status)
            await response(scope, receive, send)
        if scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            if headers.get("origin", "").rstrip("/") != self.settings.public_origin.rstrip("/"):
                return await reject(403, "ORIGIN_REJECTED", "Nguồn yêu cầu không được phép.")
            if headers.get("content-type", "").split(";")[0] != "application/json":
                return await reject(415, "CONTENT_TYPE", "Yêu cầu phải dùng JSON.")
        if headers.get("transfer-encoding") and headers.get("content-length"):
            return await reject(400, "AMBIGUOUS_BODY", "Định dạng yêu cầu không hợp lệ.")
        try:
            size = int(headers.get("content-length", "0"))
        except ValueError:
            return await reject(400, "BODY_LENGTH", "Kích thước yêu cầu không hợp lệ.")
        body_limit = 35_000_000 if scope['path'] == '/api/v1/library/documents' else self.settings.max_body_bytes
        if size < 0 or size > body_limit:
            return await reject(413, "BODY_TOO_LARGE", "Yêu cầu quá lớn.")
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > body_limit:
                return await reject(413, "BODY_TOO_LARGE", "Yêu cầu quá lớn.")
            if not message.get("more_body", False):
                break
        sent = False
        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()
        async def secure_send(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend([
                    (b"x-request-id",request_id.encode()), (b"cache-control",b"no-store"),
                    (b"x-content-type-options",b"nosniff"), (b"referrer-policy",b"no-referrer"),
                    (b"content-security-policy",b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
                ])
                if self.settings.mode == "production":
                    message["headers"].append((b"strict-transport-security",b"max-age=31536000"))
            await send(message)
        await self.app(scope, replay, secure_send)


def create_app(settings: Settings | None = None):
    settings = settings or Settings()
    db = Database(settings)
    @asynccontextmanager
    async def lifespan(app):
        db.open()
        try:
            yield
        finally:
            db.close()
    app = FastAPI(title="KHTN Evidence Assistant", version="0.2.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings, app.state.db = settings, db
    app.add_middleware(RequestBoundary, settings=settings)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[urlparse(settings.public_origin).hostname])
    @app.exception_handler(DomainError)
    async def domain_error(request, exc):
        rate_limited = exc.code in {"TEACHER_RATE_LIMIT", "SCHOOL_RATE_LIMIT"}
        return JSONResponse({"error": {"code": exc.code, "message": exc.message,
                            "request_id": request.state.request_id, "fields": exc.fields,
                            "retryable": exc.status == 503 or rate_limited}}, status_code=exc.status,
                            headers={"Retry-After": "60"} if rate_limited else None)
    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return JSONResponse({"error": {"code": "INVALID_REQUEST", "message": "Kiểm tra lại dữ liệu yêu cầu.",
                    "request_id": request.state.request_id,
                    "fields": [{"field": ".".join(map(str,e["loc"])), "code": e["type"]} for e in exc.errors()],
                    "retryable": False}}, status_code=422)
    @app.exception_handler(Exception)
    async def internal_error(request, exc):
        log.error("request=%s error_type=%s", getattr(request.state, "request_id", "unknown"), type(exc).__name__)
        return JSONResponse({"error": {"code": "INTERNAL_ERROR", "message": "Không thể hoàn tất yêu cầu.",
                    "request_id": getattr(request.state,"request_id",None), "fields": [], "retryable": False}},status_code=500)
    from khtn.api import library
    app.include_router(library.router)
    from khtn.api import questions, submissions, evaluations, analytics, lesson_plans
    app.include_router(questions.router)
    app.include_router(submissions.router)
    app.include_router(evaluations.router)
    from khtn.api import scoring_proposals
    app.include_router(scoring_proposals.router)
    app.include_router(analytics.router)
    app.include_router(lesson_plans.router)
    app.include_router(lesson_plans.router_v2)
    from khtn.api import pedagogical_recommendations
    app.include_router(pedagogical_recommendations.router)
    app.include_router(pedagogical_recommendations.router_v2)
    app.include_router(auth.router)
    app.include_router(oidc.router)
    app.include_router(roster.router)
    app.include_router(evidence.router)
    app.include_router(imports.router)
    app.include_router(trends.router)
    app.include_router(reporting.router)
    app.include_router(exports.router)
    app.include_router(results.router)
    app.include_router(collaboration.router)
    from khtn.api import evaluation_explanations
    app.include_router(evaluation_explanations.router)
    app.include_router(instruction.router)
    app.include_router(vendor.router)
    app.include_router(telemetry.router)
    from khtn.api import paper_imports, assessment_variants
    app.include_router(paper_imports.router)
    app.include_router(assessment_variants.router)
    from khtn.api import algorithm_lab
    app.include_router(algorithm_lab.router)
    from khtn.api import data_reviews
    app.include_router(data_reviews.router)
    from khtn.api import curriculum_graph
    app.include_router(curriculum_graph.router)
    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "build": settings.build_version, "synthetic": settings.mode == "synthetic"}
    # Explicit allowlist: no directory mount, no user-supplied filesystem path.
    static = {"/": (ROOT/"web/index.html", "text/html"),
              "/workspace.js": (ROOT/"web/workspace.js", "text/javascript"),
              "/curriculum.js": (ROOT/"web/curriculum.js", "text/javascript"),
              "/teacher-language.js": (ROOT/"web/teacher-language.js", "text/javascript"),
              "/overview.js": (ROOT/"web/overview.js", "text/javascript"),
              "/task-clock.js": (ROOT/"web/task-clock.js", "text/javascript"),
              "/workspace.mjs": (ROOT/"web/workspace.mjs", "text/javascript"),
              "/team.js": (ROOT/"web/team.js", "text/javascript"),
              "/reporting.js": (ROOT/"web/reporting.js", "text/javascript"),
              "/workflows.js": (ROOT/"web/workflows.js", "text/javascript"),
              "/result-template.csv": (ROOT/"web/result-template.csv", "text/csv; charset=utf-8"),
              "/imports.js": (ROOT/"web/imports.js", "text/javascript"),
              "/workspace.css": (ROOT/"web/workspace.css", "text/css"),
              "/styles.css": (ROOT/"styles.css", "text/css"),
              "/favicon.svg": (ROOT/"favicon.svg", "image/svg+xml")}
    for name, media in [('library.html', 'text/html'), ('library.css', 'text/css'), ('library.js', 'text/javascript')]:
        static['/' + name] = (ROOT/'web'/name, media)
    for name, media in [('assessment.css', 'text/css'), ('assessment.js', 'text/javascript'),
                        ('unicode_anchor.mjs', 'text/javascript'),
                        ('dom_safe.mjs', 'text/javascript'),
                        ('question_studio.html', 'text/html'), ('question_studio.js', 'text/javascript'),
                        ('criterion_policy.js', 'text/javascript'),
                        ('student_exam.html', 'text/html'), ('student_exam.js', 'text/javascript'),
                        ('teacher_review.html', 'text/html'), ('teacher_review.js', 'text/javascript'),
                        ('proposal_review.js', 'text/javascript'),
                        ('teacher_review.mjs', 'text/javascript'),
                        ('instructional_planner.html', 'text/html'), ('instructional_planner.js', 'text/javascript'),
                        ('lesson-plans.html', 'text/html'), ('lesson-plans.js', 'text/javascript'),
                        ('lesson-plans.css', 'text/css'), ('pre_card_logic.js', 'text/javascript'),
                        ('data_reviews.html', 'text/html'), ('data_reviews.js', 'text/javascript'),
                        ('paper_review.html', 'text/html'), ('paper_review.js', 'text/javascript')]:
        static['/' + name] = (ROOT/'web'/name, media)
    if settings.mode == 'synthetic':
        for name, media in [('algorithm-lab.html', 'text/html'), ('algorithm-lab.css', 'text/css'),
                            ('algorithm-lab.js', 'text/javascript'), ('partition-model.js', 'text/javascript')]:
            static['/' + name] = (ROOT/'web'/name, media)
    def static_endpoint(path, media):
        def serve():
            return FileResponse(path, media_type=media)
        return serve
    for route, (path, media) in static.items():
        app.add_api_route(route, static_endpoint(path, media), methods=["GET"], include_in_schema=False)
    return app
