"""Prerequisite-graph diagnosis and longitudinal mastery aggregation."""
from decimal import Decimal, ROUND_HALF_UP

from .assessment_common import (
    MASTERY_SUCCESS_THRESHOLD,
    MAX_GRAPH_TRAVERSAL_DEPTH,
    MIN_EVIDENCE_FOR_CORROBORATION,
    as_uuid,
    require_teacher,
)
from .errors import require
from .scope import authorize_class
from .boundary_activation import require_enabled
from .evidence_admission import admission_sql

_ZERO = Decimal("0")
_ONE = Decimal("1")
TRUSTED_PROJECTION_VERSION = "trusted-v2"
MAX_VISITED_NODES = 2000
MAX_TRAVERSED_EDGES = 10000
_ADMISSION = admission_sql()


def has_reviewed_criterion_mappings(rubric_snapshot):
    """Return whether a frozen rubric routes evidence by criterion concept.

    ``questions.concept_id`` is retained as navigation metadata.  Once a
    rubric carries reviewed criterion mappings, the primary question concept
    must not receive a second, synthetic mastery projection from the generic
    question-level worker path.
    """
    criteria = rubric_snapshot.get("criteria", []) if isinstance(rubric_snapshot, dict) else []
    return any(
        isinstance(item, dict)
        and item.get("concept_id")
        and item.get("mapping_version")
        and item.get("mapping_reviewed_by")
        for item in criteria
    )


def _ratio(total, maximum):
    if not maximum:
        return _ZERO
    return (Decimal(str(total)) / Decimal(str(maximum))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def _mastery_summary(recent, observed, successful):
    if not recent:
        return {"mastery_score": None, "evidence_band": "UNKNOWN", "observed_attempts": 0,
                "successful_attempts": 0}
    weights = [Decimal("0.8") ** index for index in range(len(recent))]
    weighted = sum(_ratio(item["total"], item["maximum"]) * weight
                   for item, weight in zip(recent, weights))
    mastery = (weighted / sum(weights)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    if observed < MIN_EVIDENCE_FOR_CORROBORATION:
        band = "PRELIMINARY"
    else:
        overall = Decimal(successful) / Decimal(observed)
        band = "CONFLICTED" if Decimal("0.4") <= overall <= Decimal("0.6") else "CORROBORATED"
    return {"mastery_score": mastery, "evidence_band": band, "observed_attempts": observed,
            "successful_attempts": successful}


def _watermark(c, as_of):
    if as_of is not None:
        return as_of
    return c.execute("SELECT now() AS ts").fetchone()["ts"]


def recompute_mastery(c, tenant_id, student_id, concept_id, as_of=None):
    watermark = _watermark(c, as_of)
    recent = c.execute(
        f"""SELECT s.submitted_at AS event_time,s.id AS event_id,
              e.total_score AS total,e.max_score AS maximum
           FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           WHERE e.tenant_id=%s AND s.student_id=%s AND s.question_snapshot->>'concept_id'=%s
             AND {_ADMISSION} AND s.submitted_at<=%s
           ORDER BY s.submitted_at DESC,s.id DESC LIMIT 5""",
        (tenant_id, student_id, concept_id, watermark),
    ).fetchall()
    aggregate = c.execute(
        f"""SELECT count(*) AS observed,
              count(*) FILTER (WHERE e.total_score/NULLIF(e.max_score,0)>=%s) AS successful
           FROM student_evaluations e
           JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
           WHERE e.tenant_id=%s AND s.student_id=%s AND s.question_snapshot->>'concept_id'=%s
             AND {_ADMISSION} AND s.submitted_at<=%s""",
        (MASTERY_SUCCESS_THRESHOLD, tenant_id, student_id, concept_id, watermark),
    ).fetchone()
    summary = _mastery_summary(
        [{"total": row["total"], "maximum": row["maximum"]} for row in recent],
        aggregate["observed"], aggregate["successful"])
    return c.execute(
        """INSERT INTO student_mastery_states(tenant_id,student_id,concept_id,mastery_score,evidence_band,
             observed_attempts,successful_attempts,last_evaluated_at,projection_version)
           VALUES(%s,%s,%s,%s,%s,%s,%s,now(),%s)
           ON CONFLICT(tenant_id,student_id,concept_id) DO UPDATE SET mastery_score=EXCLUDED.mastery_score,
             evidence_band=EXCLUDED.evidence_band,observed_attempts=EXCLUDED.observed_attempts,
             successful_attempts=EXCLUDED.successful_attempts,last_evaluated_at=now(),
             projection_version=EXCLUDED.projection_version RETURNING *""",
        (tenant_id, student_id, concept_id, summary["mastery_score"], summary["evidence_band"],
         summary["observed_attempts"], summary["successful_attempts"], TRUSTED_PROJECTION_VERSION),
    ).fetchone()


def recompute_for_submission(c, tenant_id, submission_id):
    row = c.execute("SELECT student_id,question_snapshot->>'concept_id' AS concept_id,rubric_snapshot "
                    "FROM student_submissions WHERE tenant_id=%s AND id=%s",
                    (tenant_id, as_uuid(submission_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy bài làm.", 404)
    # Integrated KHTN questions can map individual criteria to different
    # domains.  Their primary question concept is only a navigation label;
    # criterion_concept_observations is the evidence authority.  Skipping the
    # generic projection here prevents a false primary-domain diagnosis while
    # preserving the append-only event/projection transport contract.
    if has_reviewed_criterion_mappings(row["rubric_snapshot"]):
        return None
    return recompute_mastery(c, tenant_id, row["student_id"], row["concept_id"])


def deficient(row):
    if row is None:
        return False
    if row["mastery_score"] is None:
        return False
    return Decimal(str(row["mastery_score"])) < MASTERY_SUCCESS_THRESHOLD or row["evidence_band"] == "CONFLICTED"


def _targets(c, tenant_id, student_id, target_concept):
    if target_concept is None:
        rows = c.execute(
            """SELECT concept_id FROM student_mastery_states WHERE tenant_id=%s AND student_id=%s
               AND (evidence_band='CONFLICTED' OR mastery_score<%s)
               UNION
               SELECT o.concept_id FROM criterion_concept_observations o
               WHERE o.tenant_id=%s AND o.student_id=%s
               ORDER BY concept_id""",
            (tenant_id, student_id, MASTERY_SUCCESS_THRESHOLD, tenant_id, student_id),
        ).fetchall()
        return sorted({row["concept_id"] for row in rows})
    if isinstance(target_concept, (list, tuple, set)):
        return sorted({str(item) for item in target_concept})
    return [str(target_concept)]


def _reverse_adjacency(c, tenant_id, frontier):
    rows = c.execute(
        """SELECT concept_id,prerequisite_id FROM curriculum_prerequisites
           WHERE tenant_id=%s AND concept_id=ANY(%s) ORDER BY concept_id,prerequisite_id""",
        (tenant_id, list(frontier)),
    ).fetchall()
    adjacency = {}
    for row in rows:
        adjacency.setdefault(row["concept_id"], []).append(row["prerequisite_id"])
    return adjacency


def _bulk_concepts(c, tenant_id, concept_ids):
    rows = c.execute(
        "SELECT concept_id,name FROM curriculum_concepts WHERE tenant_id=%s AND concept_id=ANY(%s)",
        (tenant_id, list(concept_ids)),
    ).fetchall()
    return {row["concept_id"]: row["name"] for row in rows}


def _bulk_mastery(c, tenant_id, student_id, concept_ids):
    rows = c.execute(
        """SELECT * FROM student_mastery_states
           WHERE tenant_id=%s AND student_id=%s AND concept_id=ANY(%s)""",
        (tenant_id, student_id, list(concept_ids)),
    ).fetchall()
    return {row["concept_id"]: row for row in rows}


def _traverse(c, tenant_id, targets):
    omitted_targets = max(0, len(targets) - MAX_VISITED_NODES)
    targets = targets[:MAX_VISITED_NODES]
    best_depth = {}
    paths = {}
    provenance = {}
    prereqs = {}
    for target in targets:
        best_depth[target] = 0
        paths[target] = [target]
        provenance[target] = {target}
    frontier = list(targets)
    visited = len(targets)
    edges = 0
    depth = 0
    truncated = bool(omitted_targets)
    omitted = omitted_targets
    while frontier:
        if depth >= MAX_GRAPH_TRAVERSAL_DEPTH:
            truncated = True
            omitted = len(frontier)
            break
        adjacency = _reverse_adjacency(c, tenant_id, frontier)
        next_frontier = set()
        stop = False
        for node in sorted(frontier):
            node_prereqs = adjacency.get(node, [])
            prereqs.setdefault(node, [])
            prereqs[node].extend(node_prereqs)
            for prereq in node_prereqs:
                edges += 1
                if edges > MAX_TRAVERSED_EDGES:
                    truncated = True
                    omitted = len(frontier) - frontier.index(node)
                    stop = True
                    break
                candidate_depth = best_depth[node] + 1
                candidate_path = paths[node] + [prereq]
                if prereq not in best_depth:
                    if visited >= MAX_VISITED_NODES:
                        truncated = True
                        omitted = len(frontier) - frontier.index(node)
                        stop = True
                        break
                    best_depth[prereq] = candidate_depth
                    paths[prereq] = candidate_path
                    provenance[prereq] = set(provenance[node])
                    next_frontier.add(prereq)
                    visited += 1
                elif candidate_depth < best_depth[prereq]:
                    best_depth[prereq] = candidate_depth
                    paths[prereq] = candidate_path
                    provenance[prereq] = set(provenance[node])
                    next_frontier.add(prereq)
                elif candidate_depth == best_depth[prereq]:
                    if candidate_path < paths[prereq]:
                        paths[prereq] = candidate_path
                    provenance[prereq] = provenance[prereq] | set(provenance[node])
            if stop:
                break
        if stop:
            break
        frontier = sorted(next_frontier)
        depth += 1
    return {"best_depth": best_depth, "paths": paths, "provenance": provenance, "prereqs": prereqs,
            "truncated": truncated, "omitted": omitted, "visited": visited, "edges": edges}


def diagnose_gaps(c, tenant_id, student_id, target_concept=None):
    require_enabled(c, tenant_id, "diagnostics")
    guard = c.execute('SELECT state FROM curriculum_graph_guards WHERE tenant_id=%s',
                      (tenant_id,)).fetchone()
    require(guard is None or guard['state'] == 'VALID', 'GRAPH_QUARANTINED',
            'Đồ thị cần được rà soát trước khi chẩn đoán.', 409)
    targets = _targets(c, tenant_id, student_id, target_concept)
    if not targets:
        return []
    traversal = _traverse(c, tenant_id, targets)
    best_depth = traversal["best_depth"]
    paths = traversal["paths"]
    provenance = traversal["provenance"]
    prereqs = traversal["prereqs"]
    ids = sorted(best_depth)
    names = _bulk_concepts(c, tenant_id, ids)
    mastery = _bulk_mastery(c, tenant_id, student_id, ids)
    from .evidence_events import concept_diagnoses
    diagnoses = concept_diagnoses(c, tenant_id, student_id, ids)
    results = []
    for concept_id in sorted(ids, key=lambda item: (best_depth[item], item)):
        row = mastery.get(concept_id)
        diagnosis = diagnoses[concept_id]
        mapped = diagnosis['has_mapped_history']
        band = ('CONFLICTED' if diagnosis['state'] == 'CONFLICTED' else
                'INSUFFICIENT' if diagnosis['state'] == 'REVIEW_NEEDED' else
                'CORROBORATED' if diagnosis['independent_observations'] >= MIN_EVIDENCE_FOR_CORROBORATION else
                'PRELIMINARY' if diagnosis['independent_observations'] else
                'UNKNOWN') if mapped else row['evidence_band'] if row else 'UNKNOWN'
        results.append({
            **diagnosis,
            "concept_id": concept_id,
            "concept_name": names.get(concept_id, concept_id),
            "mastery_score": diagnosis['normalized_criterion_score'] if mapped else
                             float(row["mastery_score"]) if row and row["mastery_score"] is not None else None,
            "evidence_band": band,
            "evidence_origin": 'REVIEWED_CRITERIA' if mapped else 'LEGACY_PRIMARY_OR_UNMAPPED',
            "is_bottleneck": False,
            "next_action": diagnosis["next_action"],
            "prerequisite_path": paths[concept_id],
            "depth": best_depth[concept_id],
            "target_ids": sorted(provenance[concept_id]),
        })
    for item in results:
        node = item["concept_id"]
        item["is_bottleneck"] = item["state"] == "CORROBORATED_CANDIDATE" and not any(
            diagnoses.get(prereq, {}).get('state') == 'CORROBORATED_CANDIDATE'
            for prereq in set(prereqs.get(node, [])))
    if traversal["truncated"]:
        for item in results:
            item["truncated"] = True
            item["is_bottleneck"] = False
            item["next_action"] = "INCOMPLETE"
    return results


def learning_path(c, principal, student_id):
    require_enabled(c, principal.tenant_id, "diagnostics")
    student_id = as_uuid(student_id)
    student = c.execute("SELECT * FROM students WHERE tenant_id=%s AND id=%s",
                        (principal.tenant_id, student_id)).fetchone()
    require(student is not None, "NOT_FOUND", "Không tìm thấy học sinh.", 404)
    if not (student["user_id"] is not None and student["user_id"] == principal.user_id):
        require_teacher(c, principal)
        enrollment = c.execute("SELECT class_id FROM enrollments WHERE tenant_id=%s AND student_id=%s LIMIT 1",
                               (principal.tenant_id, student_id)).fetchone()
        require(enrollment is not None, "NOT_FOUND", "Học sinh chưa được xếp lớp.", 404)
        authorize_class(c, principal, enrollment["class_id"], "read")
    gaps = diagnose_gaps(c, principal.tenant_id, student["id"])
    states = c.execute("SELECT concept_id,mastery_score FROM student_mastery_states WHERE tenant_id=%s AND student_id=%s "
                       "AND mastery_score IS NOT NULL", (principal.tenant_id, student["id"])).fetchall()
    scores = {row['concept_id']: float(row['mastery_score']) for row in states}
    for gap in gaps:
        if gap.get('has_mapped_history'):
            scores.pop(gap['concept_id'], None)
            if gap['mastery_score'] is not None:
                scores[gap['concept_id']] = gap['mastery_score']
    overall = round(sum(scores.values()) / len(scores), 3) if scores else None
    from .adaptive_recommender import recommend

    recommendation = recommend(c, principal.tenant_id, student["id"], gaps)
    return {"student_id": str(student["id"]), "overall_progress": overall, "diagnosed_gaps": gaps,
            "recommended_questions": recommendation["items"], "recommendation_status": recommendation["status"],
            "recommendation_reasons": recommendation["reasons"]}
