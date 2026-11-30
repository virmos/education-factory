"""Class-wide mastery heatmap and remedial instructional planning."""
from decimal import Decimal

from .assessment_common import MASTERY_SUCCESS_THRESHOLD, as_uuid, require_teacher
from .scope import authorize_class
from .boundary_activation import require_enabled

_SEVERITY = (("CRITICAL", Decimal("0.6")), ("MODERATE", Decimal("0.3")))
_ACTIONS = {
    "CRITICAL": "WHOLE_CLASS_MINI_LESSON",
    "MODERATE": "SMALL_GROUP_REMEDIATION",
    "LOW": "PEER_ASSISTED_REVIEW",
}


def _severity(impacted):
    for label, threshold in _SEVERITY:
        if impacted >= threshold:
            return label
    return "LOW"


def class_plan(c, actor, class_id, concept_id=None, band=None, since=None, limit=50, offset=0):
    require_enabled(c, actor.tenant_id, "diagnostics")
    require_teacher(c, actor)
    class_id = as_uuid(class_id)
    authorize_class(c, actor, class_id, "read")
    student_count = c.execute(
        """SELECT count(DISTINCT e.student_id) AS n FROM enrollments e WHERE e.tenant_id=%s AND e.class_id=%s
           AND e.starts_at<=now() AND now()<e.ends_at""",
        (actor.tenant_id, class_id),
    ).fetchone()["n"]
    clauses = ["ms.tenant_id=%s", "e.class_id=%s", "e.starts_at<=now()", "now()<e.ends_at"]
    params = [actor.tenant_id, class_id]
    if concept_id:
        clauses.append("ms.concept_id=%s")
        params.append(concept_id)
    if band:
        clauses.append("ms.evidence_band=%s")
        params.append(band)
    if since:
        clauses.append("ms.last_evaluated_at>=%s")
        params.append(since)
    rows = c.execute(
        f"""SELECT ms.*, cc.name AS concept_name
            FROM student_mastery_states ms
            JOIN enrollments e ON e.tenant_id=ms.tenant_id AND e.student_id=ms.student_id
            JOIN curriculum_concepts cc ON cc.tenant_id=ms.tenant_id AND cc.concept_id=ms.concept_id
            WHERE {' AND '.join(clauses)} ORDER BY ms.concept_id,ms.student_id""",
        tuple(params),
    ).fetchall()
    states = {(row['student_id'],row['concept_id']): {
        'concept_id':row['concept_id'],'concept_name':row['concept_name'],'score':row['mastery_score'],
        'candidate':row['mastery_score'] is not None and row['mastery_score'] < MASTERY_SUCCESS_THRESHOLD}
        for row in rows}
    # One batch read, including retired heads, so revoked mapped evidence cannot
    # fall back to the old whole-question rollup while its worker is pending.
    mapped = c.execute("""SELECT o.*,cc.name AS concept_name,event.kind,
          head.head_event_id=o.event_id AS active
        FROM criterion_concept_observations o
        JOIN curriculum_concepts cc ON cc.tenant_id=o.tenant_id AND cc.concept_id=o.concept_id
        JOIN evaluation_evidence_events event ON event.tenant_id=o.tenant_id AND event.id=o.event_id
        JOIN evaluation_evidence_heads head ON head.tenant_id=event.tenant_id AND head.evaluation_id=event.evaluation_id
        WHERE o.tenant_id=%s AND o.class_id=%s
          AND EXISTS(SELECT 1 FROM enrollments enrollment WHERE enrollment.tenant_id=o.tenant_id
            AND enrollment.student_id=o.student_id AND enrollment.class_id=%s
            AND enrollment.starts_at<=now() AND now()<enrollment.ends_at)
        ORDER BY o.observed_at,o.event_id""",(actor.tenant_id,class_id,class_id)).fetchall()
    groups = {}
    for row in mapped:
        if concept_id and row['concept_id'] != concept_id:
            continue
        groups.setdefault((row['student_id'],row['concept_id']),[]).append(row)
    from .recent_evidence import summarize
    for key, observations in groups.items():
        states.pop(key,None)
        summary = summarize([{**row,'source_id':row['submission_id'],'revision':row['authority_revision'],
                              'reviewed':True} for row in observations])
        evidence_band = ('CONFLICTED' if summary['state']=='CONFLICTED' else
                         'INSUFFICIENT' if summary['state']=='REVIEW_NEEDED' else
                         'UNKNOWN' if not summary['independent_observations'] else
                         'CORROBORATED' if summary['independent_observations']>=3 else 'PRELIMINARY')
        if band and band != evidence_band:
            continue
        if since and max(row['observed_at'] for row in observations) < since:
            continue
        states[key]={'concept_id':key[1],'concept_name':observations[0]['concept_name'],
                     'score':summary['normalized_criterion_score'],
                     'candidate':summary['state']=='CORROBORATED_CANDIDATE',
                     'teacher_review_required':summary['state']=='CORROBORATED_CANDIDATE'}
    by_concept = {}
    for state in states.values():
        by_concept.setdefault(state['concept_id'],[]).append(state)
    summary = []
    for cid, entries in sorted(by_concept.items()):
        scores=[Decimal(str(row['score'])) for row in entries if row['score'] is not None]
        summary.append({'concept_id':cid,'concept_name':entries[0]['concept_name'],
                        'average_mastery':float(sum(scores)/len(scores)) if scores else None,
                        'struggling_student_count':sum(bool(row['candidate']) for row in entries)})
    ranked = sorted(summary, key=lambda item: (-item["struggling_student_count"], item["concept_id"]))
    struggling = [row for row in ranked if row["struggling_student_count"] > 0]
    deficiencies = []
    for row in struggling[:3]:
        impacted = (row["struggling_student_count"] / student_count) if student_count else 0.0
        review_required = any(entry.get('teacher_review_required') for entry in by_concept[row['concept_id']])
        deficiencies.append({"concept_id": row["concept_id"], "gap_severity": _severity(Decimal(str(impacted))),
                             "impacted_percentage": round(impacted, 3),
                             "teacher_review_required": review_required})
    actions = []
    for item, row in zip(deficiencies, struggling[:3]):
        concept = item["concept_id"]
        if item.get('teacher_review_required'):
            actions.append({"concept_id": concept, "intervention_type": "TEACHER_REVIEW",
                            "summary": f"Xem xét thủ công bằng chứng cho {row['concept_name']} trước khi can thiệp.",
                            "suggested_duration_minutes": None, "requires_teacher_review": True})
            continue
        action = _ACTIONS[item["gap_severity"]]
        duration = {"CRITICAL": 15, "MODERATE": 20, "LOW": 25}[item["gap_severity"]]
        actions.append({"concept_id": concept, "intervention_type": action,
                        "summary": f"Ôn tập {row['concept_name']} cho {row['struggling_student_count']} học sinh còn yếu.",
                        "suggested_duration_minutes": duration, "requires_teacher_review": False})
    page = summary[max(offset, 0):max(offset, 0) + min(max(limit, 1), 200)]
    return {"class_id": str(class_id), "student_count": student_count, "concept_mastery_summary": page,
            "top_deficiencies": deficiencies, "recommended_instructional_actions": actions}
