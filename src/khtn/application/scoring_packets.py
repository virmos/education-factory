"""Scoped immutable scoring input/transport custody; no grade authority.

Transport callers must commit start_attempt before issuing a remote request.
These functions deliberately do not issue network calls or claim exactly-once
remote execution. Raw responses are restricted internal diagnostics, not UI data.
"""

import hashlib
import json
import re
from uuid import uuid4

from psycopg.types.json import Jsonb

from khtn.domain.assessment_common import as_uuid, require_teacher, ensure_enrolled
from khtn.domain.errors import require
from khtn.domain.scope import authorize_class
from khtn.domain.scoring_contract import canonicalize_answer, answer_sha256, criteria_sha256

OUTCOMES = {
    "SUCCESS",
    "REFUSED",
    "TIMEOUT",
    "INVALID_OUTPUT",
    "UNAVAILABLE",
    "SOURCE_UNAVAILABLE",
    "CANCELLED",
    "UNKNOWN_EXECUTION",
}
POLICY_FIELDS = {
    "model_id",
    "model_version",
    "prompt_version",
    "policy_version",
    "schema_version",
    "temperature",
}


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def _submission(c, actor, submission_id, action="read"):
    require_teacher(c, actor)
    row = c.execute(
        """SELECT s.*,a.class_id FROM student_submissions s
        JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id
        WHERE s.tenant_id=%s AND s.id=%s""",
        (actor.tenant_id, as_uuid(submission_id)),
    ).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy bài làm.", 404)
    authorize_class(c, actor, row["class_id"], action)
    ensure_enrolled(c, actor.tenant_id, row["student_id"], row["class_id"])
    return row


def freeze_packet(c, actor, submission_id, execution_policy):
    row = _submission(c, actor, submission_id, "instruct")
    require(
        isinstance(execution_policy, dict) and set(execution_policy) == POLICY_FIELDS,
        "SCORING_POLICY_INVALID",
        "Chính sách mô hình không hợp lệ.",
        422,
    )
    require(
        all(
            isinstance(execution_policy[key], str) and 0 < len(execution_policy[key].strip()) <= 200
            for key in POLICY_FIELDS - {"temperature"}
        )
        and type(execution_policy["temperature"]) in (float, int)
        and execution_policy["temperature"] == 0,
        "SCORING_POLICY_INVALID",
        "Chính sách mô hình không hợp lệ.",
        422,
    )
    answer = canonicalize_answer(row["answer_text"])
    rubric = row["rubric_snapshot"]
    bound = rubric.get("criteria_sha256")
    require(
        not bound or bound == criteria_sha256(rubric["criteria"]),
        "SCORING_RUBRIC_STALE",
        "Tiêu chí chấm không khớp bản đã chốt.",
        409,
    )
    refs = {
        "whole-answer": {
            "kind": "ANSWER_SCOPE",
            "start": 0,
            "end": len(answer),
            "answer_sha256": answer_sha256(answer),
        }
    }
    for index, match in enumerate(re.finditer(r"[^\n.!?]+[.!?]?", answer)):
        if match.group().strip():
            refs[f"answer-{index + 1}"] = {
                "kind": "ANSWER_SPAN",
                "start": match.start(),
                "end": match.end(),
                "quote": match.group(),
                "answer_sha256": answer_sha256(answer),
            }
    packet = {
        "schema_version": "scoring-context-v1",
        "tenant_id": str(actor.tenant_id),
        "class_id": str(row["class_id"]),
        "submission_id": str(row["id"]),
        "answer_revision": str(row["id"]),
        "rubric_id": str(row["rubric_id"]),
        "question": row["question_snapshot"],
        "rubric": rubric,
        "answer": answer,
        "answer_sha256": answer_sha256(answer),
        "rubric_sha256": _digest(rubric),
        "evidence_refs": refs,
        "execution_policy": execution_policy,
    }
    digest = _digest(packet)
    c.execute(
        """INSERT INTO ai_scoring_packets(tenant_id,id,submission_id,created_by,packet_sha256,packet)
        VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,submission_id,packet_sha256) DO NOTHING""",
        (actor.tenant_id, uuid4(), row["id"], actor.user_id, digest, Jsonb(packet)),
    )
    stored = c.execute(
        """SELECT * FROM ai_scoring_packets
        WHERE tenant_id=%s AND submission_id=%s AND packet_sha256=%s""",
        (actor.tenant_id, row["id"], digest),
    ).fetchone()
    return _packet_view(stored)


def _packet_view(row):
    require(
        _digest(row["packet"]) == row["packet_sha256"],
        "SCORING_PACKET_CHANGED",
        "Dữ liệu chấm đã thay đổi.",
        409,
    )
    return {"id": str(row["id"]), "packet_sha256": row["packet_sha256"], "packet": row["packet"]}


def _authorized_packet(c, actor, packet_id, action="read"):
    row = c.execute(
        "SELECT * FROM ai_scoring_packets WHERE tenant_id=%s AND id=%s", (actor.tenant_id, as_uuid(packet_id))
    ).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy gói dữ liệu chấm.", 404)
    source = _submission(c, actor, row["submission_id"], action)
    _packet_view(row)
    packet = row["packet"]
    require(
        packet["answer_sha256"] == answer_sha256(source["answer_text"])
        and packet["rubric_sha256"] == _digest(source["rubric_snapshot"])
        and packet["question"] == source["question_snapshot"],
        "SCORING_PACKET_STALE",
        "Bài làm hoặc tiêu chí đã chốt không còn khớp gói chấm.",
        409,
    )
    return row


def read_packet(c, actor, packet_id):
    row = _authorized_packet(c, actor, packet_id)
    attempts = c.execute(
        """SELECT a.id,a.request_sha256,COALESCE(r.outcome,'UNKNOWN_EXECUTION') AS outcome,
        r.provider_request_id,r.response_sha256,r.response,r.input_tokens,r.output_tokens
        FROM ai_scoring_attempts a LEFT JOIN ai_scoring_attempt_results r
        ON r.tenant_id=a.tenant_id AND r.attempt_id=a.id
        WHERE a.tenant_id=%s AND a.packet_id=%s ORDER BY a.created_at,a.id""",
        (actor.tenant_id, row["id"]),
    ).fetchall()
    return {**_packet_view(row), "attempts": [{**item, "id": str(item["id"])} for item in attempts]}


def start_attempt(c, actor, packet_id, request_sha256):
    packet_id = as_uuid(packet_id)
    c.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 9010))",
        (str(actor.tenant_id) + ":" + str(packet_id),),
    )
    row = _authorized_packet(c, actor, packet_id, "instruct")
    require(
        isinstance(request_sha256, str) and re.fullmatch("[a-f0-9]{64}", request_sha256),
        "SCORING_REQUEST_INVALID",
        "Mã yêu cầu chấm không hợp lệ.",
        422,
    )
    budget = c.execute(
        """SELECT count(*) AS attempts FROM ai_scoring_attempts
                          WHERE tenant_id=%s AND packet_id=%s""",
        (actor.tenant_id, row["id"]),
    ).fetchone()
    require(
        budget["attempts"] < 2,
        "SCORING_ATTEMPT_BUDGET",
        "Đã hết số lượt chấm cho gói dữ liệu này; cần giáo viên xem xét.",
        409,
    )
    remaining = c.execute(
        "SELECT extract(epoch FROM (%s + interval '120 seconds' - clock_timestamp())) AS seconds",
        (row["created_at"],),
    ).fetchone()["seconds"]
    require(remaining > 0, "SCORING_DEADLINE_EXCEEDED", "Tác vụ chấm đã hết thời hạn.", 409)
    attempt_id = uuid4()
    c.execute(
        "INSERT INTO ai_scoring_attempts(tenant_id,id,packet_id,created_by,request_sha256) VALUES(%s,%s,%s,%s,%s)",
        (actor.tenant_id, attempt_id, row["id"], actor.user_id, request_sha256),
    )
    return {
        "id": str(attempt_id),
        "packet_id": str(row["id"]),
        "outcome": "UNKNOWN_EXECUTION",
        "timeout_seconds": min(30.0, float(remaining)),
    }


def finish_attempt(
    c,
    actor,
    attempt_id,
    *,
    outcome,
    response,
    provider_request_id=None,
    input_tokens=None,
    output_tokens=None,
):
    # Serialize first completion without granting UPDATE on immutable records.
    attempt_id = as_uuid(attempt_id)
    c.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 9009))",
        (str(actor.tenant_id) + ":" + str(attempt_id),),
    )
    attempt = c.execute(
        "SELECT * FROM ai_scoring_attempts WHERE tenant_id=%s AND id=%s",
        (actor.tenant_id, attempt_id),
    ).fetchone()
    require(attempt is not None, "NOT_FOUND", "Không tìm thấy lượt chấm.", 404)
    # A revocation forbids new work/read/publication, but the admitted executor
    # must still record a late charge/refusal. This internal port returns no
    # learner content and is not exposed as a teacher-facing API.
    require(attempt["created_by"] == actor.user_id, "FORBIDDEN", "Không có quyền ghi lượt chấm.", 403)
    require(
        isinstance(outcome, str) and outcome in OUTCOMES,
        "SCORING_OUTCOME_INVALID",
        "Trạng thái lượt chấm không hợp lệ.",
        422,
    )
    require(
        all(value is None or type(value) is int and value >= 0 for value in (input_tokens, output_tokens)),
        "SCORING_USAGE_INVALID",
        "Số liệu sử dụng không hợp lệ.",
        422,
    )
    require(
        provider_request_id is None
        or isinstance(provider_request_id, str)
        and 0 < len(provider_request_id) <= 300,
        "SCORING_REQUEST_INVALID",
        "Mã yêu cầu không hợp lệ.",
        422,
    )
    digest = _digest(response)
    existing = c.execute(
        "SELECT * FROM ai_scoring_attempt_results WHERE tenant_id=%s AND attempt_id=%s",
        (actor.tenant_id, attempt["id"]),
    ).fetchone()
    if existing is not None:
        expected = {
            "outcome": outcome,
            "response_sha256": digest,
            "provider_request_id": provider_request_id,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
        }
        require(
            all(existing[key] == value for key, value in expected.items()),
            "ATTEMPT_RESULT_CONFLICT",
            "Kết quả lượt chấm đã được ghi.",
            409,
        )
        return {"id": str(attempt["id"]), "outcome": outcome, "replayed": True}
    c.execute(
        """INSERT INTO ai_scoring_attempt_results(tenant_id,attempt_id,outcome,provider_request_id,
        response_sha256,response,input_tokens,output_tokens) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            actor.tenant_id,
            attempt["id"],
            outcome,
            provider_request_id,
            digest,
            Jsonb(response),
            input_tokens,
            output_tokens,
        ),
    )
    return {"id": str(attempt["id"]), "outcome": outcome, "replayed": False}
