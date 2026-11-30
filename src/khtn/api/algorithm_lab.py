"""Synthetic-only, read-only display of an explicitly installed benchmark artifact."""

import hashlib
import json
from pydantic import BaseModel, ConfigDict, Field, field_validator
from khtn.ai.demo_retrieval import DemoRetriever
from khtn.api.auth import principal
from fastapi import APIRouter, Request
from khtn.config import ROOT
from khtn.domain.errors import require

router = APIRouter()
REPORT_SOURCES = (
    "ml/retrieval.py",
    "ml/embedding_retriever.py",
    "src/khtn/domain/curriculum.py",
    "demo/algorithms/corpus.json",
    "scripts/benchmark_algorithm_lab.py",
)


def current_report():
    try:
        report = json.loads((ROOT / ".local/algorithm-lab.json").read_text())
        expected = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in REPORT_SOURCES}
        require(report.get("sources") == expected, "DEMO_REPORT_STALE", "Cần chạy lại phép đo.", 503)
        require(
            report.get("schema_version") == 1 and report.get("promotion_allowed") is False,
            "DEMO_REPORT_INVALID",
            "Bản đo không hợp lệ.",
            503,
        )
        return report
    except (OSError, ValueError):
        require(False, "DEMO_REPORT_UNAVAILABLE", "Chưa có bản đo thuật toán.", 503)


@router.get("/api/v1/demo/algorithm-report")
def algorithm_report(request: Request):
    require(request.app.state.settings.mode == "synthetic", "NOT_FOUND", "Không tìm thấy.", 404)
    return current_report()


live_retriever = DemoRetriever()


class DemoQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=5, max_length=500)

    @field_validator("text")
    @classmethod
    def meaningful(cls, value):
        require(len(value.strip()) >= 5, "QUERY_TOO_SHORT", "Hãy nhập câu hỏi rõ hơn.", 422)
        return value.strip()


@router.post("/api/v1/demo/retrieve")
def live_search(body: DemoQuery, request: Request):
    require(request.app.state.settings.mode == "synthetic", "NOT_FOUND", "Không tìm thấy.", 404)
    principal(request)
    result = live_retriever.search(body.text)
    # Authentication may have expired or been revoked during a cold model load.
    principal(request)
    return result
