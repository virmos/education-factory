"""Curated question recommendations for diagnosed prerequisite gaps."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from psycopg.types.json import Jsonb

from .assessment_common import RECOMMENDED_QUESTIONS_COUNT

DIFFICULTY_RANK = {"FOUNDATIONAL": 0, "STANDARD": 1, "ADVANCED": 2}
MIN_TIMESTAMP = datetime.min.replace(tzinfo=timezone.utc)
COMPLETED_STATUSES = ("SCORED",)


def _as_uuid(value):
    return value if isinstance(value, UUID) else UUID(str(value))


def _ordered_gaps(gaps):
    return sorted(gaps, key=lambda gap: 0 if gap.get("is_bottleneck") else 1)


def _desired_rank(gap):
    return 0 if len(gap.get("prerequisite_path", [])) > 1 else 1


def _eligible_items(c, tenant_id, concept_ids):
    if not concept_ids:
        return []
    return c.execute(
        """SELECT q.id,q.title,q.concept_id,q.difficulty_level,q.created_at
           FROM questions q
           JOIN question_rubrics r ON r.tenant_id=q.tenant_id AND r.question_id=q.id
             AND r.version=q.current_rubric_version AND r.is_active
           WHERE q.tenant_id=%s AND q.concept_id=ANY(%s) AND q.status='ACTIVE'
           ORDER BY q.concept_id,q.id""",
        (tenant_id, list(concept_ids)),
    ).fetchall()


def _attempt_summary(c, tenant_id, student_id, question_ids, watermark):
    if not question_ids:
        return {}
    rows = c.execute(
        """SELECT s.question_id,
                  max(s.submitted_at) FILTER (WHERE s.status=ANY(%s)) AS last_completed_at,
                  bool_or(s.status=ANY(%s)) AS completed,
                  count(*) AS attempts
           FROM student_submissions s
           WHERE s.tenant_id=%s AND s.student_id=%s AND s.question_id=ANY(%s) AND s.submitted_at<=%s
           GROUP BY s.question_id""",
        (list(COMPLETED_STATUSES), list(COMPLETED_STATUSES), tenant_id, student_id,
         list(question_ids), watermark),
    ).fetchall()
    return {row["question_id"]: row for row in rows}


def _candidate(row, gap_priority, desired_rank, attempt):
    completed = bool(attempt and attempt["completed"])
    last_completed = attempt["last_completed_at"] if completed else MIN_TIMESTAMP
    if last_completed is None:
        last_completed = MIN_TIMESTAMP
    return {
        "stable_item_id": str(row["id"]),
        "concept_id": row["concept_id"],
        "gap_priority": gap_priority,
        "difficulty_distance": abs(DIFFICULTY_RANK.get(row["difficulty_level"], 9) - desired_rank),
        "last_completed_at": last_completed,
        "completed": completed,
        "attempts": attempt["attempts"] if attempt else 0,
    }


def _sort_key(candidate):
    return (candidate["gap_priority"], candidate["difficulty_distance"],
            candidate["last_completed_at"], candidate["stable_item_id"])


def _item(row, gap, candidate):
    purpose = 'REMEDIAL_PREREQUISITE' if len(gap.get('prerequisite_path', [])) > 1 else 'TARGETED_PRACTICE'
    if gap.get('truncated') or gap.get('state') in {'UNKNOWN','REVIEW_NEEDED','OBSERVED_DIFFICULTY','CONFLICTED'}:
        purpose = 'DIAGNOSTIC_CHECK'
    elif gap.get('state') == 'CORROBORATED_CANDIDATE':
        purpose = 'TEACHER_REVIEW'
    elif gap.get('state') in {'RECOVERED','OBSERVED_SUCCESS'}:
        purpose = 'TARGETED_PRACTICE'
    return {
        "question_id": candidate["stable_item_id"],
        "title": row["title"],
        "concept_id": row["concept_id"],
        "difficulty_level": row["difficulty_level"],
        "purpose": purpose,
        "completed_before": candidate["completed"],
    }


def recommend(c, tenant_id, student_id, gaps, count=RECOMMENDED_QUESTIONS_COUNT):
    ordered = _ordered_gaps(gaps)
    priority = {}
    desired = {}
    for index, gap in enumerate(ordered):
        if gap["concept_id"] not in priority:
            priority[gap["concept_id"]] = index
            desired[gap["concept_id"]] = _desired_rank(gap)
    watermark = c.execute("SELECT now() AS ts").fetchone()["ts"]
    if not ordered:
        items, reasons = [], {"eligible": 0, "unseen": 0, "completed": 0, "selected": 0}
    else:
        rows = _eligible_items(c, tenant_id, list(priority))
        unique = {}
        for row in rows:
            unique.setdefault(str(row["id"]), row)
        attempts = _attempt_summary(c, tenant_id, student_id, list(unique), watermark)
        candidates = []
        for item_id, row in unique.items():
            concept_id = row["concept_id"]
            attempt = attempts.get(row["id"]) or attempts.get(item_id)
            candidate = _candidate(row, priority.get(concept_id, len(priority)),
                                   desired.get(concept_id, 1), attempt)
            candidates.append((candidate, row))
        unseen = sorted((c for c in candidates if not c[0]["completed"]), key=lambda pair: _sort_key(pair[0]))
        completed = sorted((c for c in candidates if c[0]["completed"]), key=lambda pair: _sort_key(pair[0]))
        chosen = unseen[:count]
        if len(chosen) < count:
            chosen = chosen + completed[:count - len(chosen)]
        items = [_item(row, ordered[priority[row["concept_id"]]] if row["concept_id"] in priority else {},
                       candidate) for candidate, row in chosen]
        reasons = {"eligible": len(unique), "unseen": len(unseen), "completed": len(completed),
                   "selected": len(items)}
    if len(items) == count:
        status = "EXACT_FILL"
    elif items:
        status = "PARTIAL_INVENTORY"
    else:
        status = "EXHAUSTED"
    c.execute(
        """INSERT INTO recommendation_query_watermarks(tenant_id,student_id,watermark,status,selected_ids)
           VALUES(%s,%s,%s,%s,%s)""",
        (tenant_id, _as_uuid(student_id), watermark, status,
         Jsonb([item["question_id"] for item in items])),
    )
    return {"status": status, "items": items, "reasons": reasons, "watermark": watermark.isoformat()}
