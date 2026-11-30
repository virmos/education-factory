from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from . import pedagogy_advisor
from .errors import require
from .scope import authorize_class
from .boundary_activation import require_enabled

SCHEMA_VERSION = "aggregate-snapshot-v1"
FORMULA_VERSION = "aggregate-v1"
WINDOW = timedelta(days=30)
MIN_ENROLLED = 10
MIN_COVERAGE = Decimal("0.80")
MASTERY_THRESHOLD = Decimal("0.6")
PENDING_STATES = ("PENDING_REVIEW", "AUTO_VERIFIED", "FLAGGED")
REASONS = ("TOO_FEW_ENROLLED", "LOW_COVERAGE", "STALE_EVIDENCE", "FUTURE_EVIDENCE_EXCLUDED",
           "INCOMPATIBLE_SCALE", "PROJECTION_PENDING")
_CACHE = {}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def _as_of(value):
    if value is None:
        return datetime.now(timezone.utc)
    require(isinstance(value, datetime) and value.tzinfo is not None, "INVALID_REQUEST",
            "Thoi diem as-of phai kem mui gio.", 422, [{"field": "as_of", "code": "timezone"}])
    return value.astimezone(timezone.utc)


def _concepts(concept_ids):
    require(isinstance(concept_ids, (list, tuple)) and concept_ids, "INVALID_REQUEST",
            "Can it nhat mot khai niem.", 422, [{"field": "concept_id", "code": "required"}])
    cleaned = []
    for concept_id in concept_ids:
        require(isinstance(concept_id, str) and concept_id.strip(), "INVALID_REQUEST",
                "Ma khai niem khong hop le.", 422, [{"field": "concept_id", "code": "invalid"}])
        cleaned.append(concept_id)
    require(len(cleaned) == len(set(cleaned)), "INVALID_REQUEST", "Ma khai niem bi trung.", 422,
            [{"field": "concept_id", "code": "duplicate"}])
    require(len(cleaned) <= 50, "INVALID_REQUEST", "Qua nhieu khai niem.", 422,
            [{"field": "concept_id", "code": "limit"}])
    return sorted(cleaned)


def _enrollment_rows(c, tenant_id, class_id, as_of):
    return c.execute(
        """SELECT student_id, seat, starts_at, ends_at FROM enrollments
           WHERE tenant_id=%s AND class_id=%s AND starts_at<=%s AND %s<ends_at
           ORDER BY student_id""",
        (tenant_id, class_id, as_of, as_of)).fetchall()


def _evidence_rows(c, tenant_id, class_id, concept_ids):
    return c.execute(
        """SELECT e.id, e.state, e.semantic_state, e.reviewed_at, e.max_score, e.total_score,
              e.scoring_source,e.detected_misconceptions,e.human_regraded,
              s.student_id, s.submitted_at,
              s.question_snapshot->>'concept_id' AS snapshot_concept_id,
              q.concept_id AS live_concept_id,
              COALESCE(s.question_snapshot->>'concept_id', q.concept_id) AS concept_id
           FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           JOIN assignments a ON a.tenant_id=s.tenant_id AND a.id=s.assignment_id
           JOIN questions q ON q.tenant_id=s.tenant_id AND q.id=s.question_id
           WHERE e.tenant_id=%s AND a.class_id=%s
             AND COALESCE(s.question_snapshot->>'concept_id', q.concept_id) = ANY(%s)
             AND NOT EXISTS (SELECT 1 FROM jsonb_array_elements(s.rubric_snapshot->'criteria') criterion
               WHERE criterion->>'concept_id' IS NOT NULL AND criterion->>'mapping_reviewed_by' IS NOT NULL)
           UNION ALL
           SELECT e.id,e.state,e.semantic_state,e.reviewed_at,o.maximum AS max_score,o.earned AS total_score,
              e.scoring_source,e.detected_misconceptions,e.human_regraded,s.student_id,s.submitted_at,
              o.concept_id AS snapshot_concept_id,q.concept_id AS live_concept_id,o.concept_id
           FROM criterion_concept_observations o
           JOIN evaluation_evidence_events event ON event.tenant_id=o.tenant_id AND event.id=o.event_id
           JOIN evaluation_evidence_heads head ON head.tenant_id=event.tenant_id
             AND head.evaluation_id=event.evaluation_id AND head.head_event_id=event.id
           JOIN student_evaluations e ON e.tenant_id=event.tenant_id AND e.id=event.evaluation_id
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           JOIN questions q ON q.tenant_id=s.tenant_id AND q.id=s.question_id
           WHERE o.tenant_id=%s AND o.class_id=%s AND o.concept_id=ANY(%s)
             AND event.kind IN ('CONFIRMED','CORRECTED')
           ORDER BY id,concept_id""",
        (tenant_id, class_id, list(concept_ids), tenant_id, class_id, list(concept_ids))).fetchall()


def concept_binding(row):
    if "snapshot_concept_id" in row:
        return "PINNED" if row.get("snapshot_concept_id") else "LEGACY_UNBOUND"
    return "PINNED"


def _binding_counts(rows):
    bindings = [concept_binding(row) for row in rows]
    pinned = bindings.count("PINNED")
    legacy = bindings.count("LEGACY_UNBOUND")
    if not bindings:
        label = None
    elif legacy == 0:
        label = "PINNED"
    elif pinned == 0:
        label = "LEGACY_UNBOUND"
    else:
        label = "MIXED"
    return {"concept_binding": label, "pinned_count": pinned, "legacy_unbound_count": legacy}


def _latest_per_student(rows):
    latest = {}
    for row in rows:
        student_id = row["student_id"]
        if student_id not in latest or row["reviewed_at"] > latest[student_id]["reviewed_at"]:
            latest[student_id] = row
    return latest


def _statistics(eligible_rows):
    latest = _latest_per_student(eligible_rows)
    ratios = []
    for row in latest.values():
        maximum = Decimal(str(row["max_score"]))
        if maximum > 0:
            ratios.append(Decimal(str(row["total_score"])) / maximum)
    count = len(ratios)
    mean_ratio = (sum(ratios) / Decimal(count)) if count else None
    mastered = sum(1 for ratio in ratios if ratio >= MASTERY_THRESHOLD)
    return {
        "mean_score_ratio": str(mean_ratio) if mean_ratio is not None else None,
        "mastery_rate": str(Decimal(mastered) / Decimal(count)) if count else None,
        "grading_derived_count": count,
        "direct_observation_count": 0,
        "merged": False,
        "threshold": str(MASTERY_THRESHOLD),
    }


def _concept_snapshot(rows, enrolled_count, as_of):
    window_start = as_of - WINDOW
    from .evidence_admission import admission
    approved = [row for row in rows if admission(row)['eligible'] and row['reviewed_at'] is not None]
    eligible_rows = [row for row in approved if window_start <= row["reviewed_at"] <= as_of]
    eligible_students = {row["student_id"] for row in eligible_rows}
    eligible_count = len(eligible_students)
    coverage = (Decimal(eligible_count) / Decimal(enrolled_count)) if enrolled_count else None
    scales = {str(row["max_score"]) for row in eligible_rows}
    reasons = []
    if enrolled_count < MIN_ENROLLED:
        reasons.append("TOO_FEW_ENROLLED")
    if coverage is not None and coverage < MIN_COVERAGE:
        reasons.append("LOW_COVERAGE")
    if any(row["reviewed_at"] < window_start for row in approved):
        reasons.append("STALE_EVIDENCE")
    if any(row["reviewed_at"] > as_of for row in approved):
        reasons.append("FUTURE_EVIDENCE_EXCLUDED")
    if len(scales) > 1:
        reasons.append("INCOMPATIBLE_SCALE")
    if any(row["state"] in PENDING_STATES and window_start <= row["submitted_at"] <= as_of for row in rows):
        reasons.append("PROJECTION_PENDING")
    latest = _latest_per_student(eligible_rows)
    conflict_count = sum(1 for row in latest.values() if row["semantic_state"] == "CONTRADICTED")
    snapshot = {
        "concept_id": None,
        "enrolled_count": enrolled_count,
        "eligible_count": eligible_count,
        "coverage": str(coverage) if coverage is not None else None,
        "unknown_count": enrolled_count - eligible_count,
        "conflict_count": conflict_count,
        "statistics": _statistics(eligible_rows) if not reasons else None,
    }
    snapshot.update(_binding_counts(eligible_rows))
    return snapshot, reasons


def build_snapshot(c, actor, class_id, concept_ids, as_of=None, use_cache=True):
    require_enabled(c, actor.tenant_id, "diagnostics")
    authorize_class(c, actor, class_id, "read")
    as_of = _as_of(as_of)
    concepts = _concepts(concept_ids)
    enrollments = _enrollment_rows(c, actor.tenant_id, class_id, as_of)
    enrolled_count = len({row["student_id"] for row in enrollments})
    enrollment_revision = digest([{
        "student_id": str(row["student_id"]), "seat": row["seat"],
        "starts_at": row["starts_at"].isoformat(), "ends_at": row["ends_at"].isoformat(),
    } for row in enrollments])
    evidence = _evidence_rows(c, actor.tenant_id, class_id, concepts)
    evidence_watermark = digest([{
        "id": str(row["id"]), "state": row["state"], "semantic_state": row["semantic_state"],
        "reviewed_at": row["reviewed_at"].isoformat() if row["reviewed_at"] else None,
        "concept_id": row["concept_id"], "snapshot_concept_id": row["snapshot_concept_id"],
        "live_concept_id": row["live_concept_id"],
        "total_score": str(row['total_score']), "max_score": str(row['max_score']),
        "scoring_source": row['scoring_source'], "human_regraded": row['human_regraded'],
    } for row in evidence])
    database = c.execute("SELECT current_database() AS name").fetchone()["name"]
    cache_key = digest({
        "database": database,
        "tenant_id": str(actor.tenant_id), "class_id": str(class_id),
        "enrollment_revision": enrollment_revision, "evidence_watermark": evidence_watermark,
        "concept_ids": concepts, "formula_version": FORMULA_VERSION,
        "policy_sha256": pedagogy_advisor.policy_sha256(), "as_of": as_of.isoformat(),
    })
    if use_cache and cache_key in _CACHE:
        return _CACHE[cache_key]
    per_concept = []
    reason_codes = []
    for concept_id in concepts:
        rows = [row for row in evidence if row["concept_id"] == concept_id]
        item, reasons = _concept_snapshot(rows, enrolled_count, as_of)
        item["concept_id"] = concept_id
        per_concept.append(item)
        for reason in reasons:
            if reason not in reason_codes:
                reason_codes.append(reason)
    reason_codes.sort(key=REASONS.index)
    state = "UNKNOWN" if reason_codes else "QUALIFIED"
    concept_bindings = {item["concept_id"]: item["concept_binding"] for item in per_concept}
    legacy_unbound = sorted(item["concept_id"] for item in per_concept
                            if item["concept_binding"] in ("LEGACY_UNBOUND", "MIXED"))
    snapshot = {
        "schema_version": SCHEMA_VERSION,
        "tenant_id": str(actor.tenant_id),
        "class_id": str(class_id),
        "enrollment_revision": enrollment_revision,
        "as_of": as_of.isoformat(),
        "concept_ids": concepts,
        "concept_bindings": concept_bindings,
        "legacy_unbound_concepts": legacy_unbound,
        "evidence_watermark": evidence_watermark,
        "formula_version": FORMULA_VERSION,
        "policy_version": pedagogy_advisor.POLICY_VERSION,
        "policy_sha256": pedagogy_advisor.policy_sha256(),
        "science_status": pedagogy_advisor.POLICY["science_status"],
        "state": state,
        "reason_codes": reason_codes,
        "per_concept": per_concept,
        "cache_key": cache_key,
        "baseline": None,
    }
    if state == "UNKNOWN":
        snapshot["baseline"] = {
            "policy_version": pedagogy_advisor.POLICY_VERSION,
            "policy_sha256": pedagogy_advisor.policy_sha256(),
            "science_status": pedagogy_advisor.POLICY["science_status"],
            "aggregate_features": False,
            "per_concept": [{"concept_id": item["concept_id"], "enrolled_count": item["enrolled_count"],
                             "eligible_count": item["eligible_count"], "coverage": item["coverage"]}
                            for item in per_concept],
        }
    snapshot["snapshot_sha256"] = digest({key: value for key, value in snapshot.items()
                                          if key != "snapshot_sha256"})
    if use_cache:
        _CACHE[cache_key] = snapshot
    return snapshot


def aggregate_evidence(evidence, enrolled_count, concept_ids, as_of):
    per_concept, reason_codes = [], []
    for concept_id in concept_ids:
        rows = [row for row in evidence if row["concept_id"] == concept_id]
        item, reasons = _concept_snapshot(rows, enrolled_count, as_of)
        item["concept_id"] = concept_id
        per_concept.append(item)
        for reason in reasons:
            if reason not in reason_codes:
                reason_codes.append(reason)
    reason_codes.sort(key=REASONS.index)
    return {"concept_ids": list(concept_ids), "per_concept": per_concept,
            "eligible_count": sum(item["eligible_count"] for item in per_concept),
            "conflict_count": sum(item["conflict_count"] for item in per_concept),
            "reason_codes": reason_codes, "fingerprint": digest(per_concept)}


def apply_correction(rows, evaluation_id, state, reviewed_at):
    corrected = []
    for row in rows:
        if str(row["id"]) == str(evaluation_id):
            item = dict(row)
            item["state"] = state
            item["reviewed_at"] = reviewed_at
            corrected.append(item)
        else:
            corrected.append(row)
    return corrected
