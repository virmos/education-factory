from __future__ import annotations

import base64
import binascii
import hashlib
import json
from decimal import Decimal
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from .assessment_common import as_uuid, require_teacher, self_student
from .canonical_replay import canonical_json, canonical_sha256, replay
from .errors import DomainError, require
from .scope import Principal, active_user, authorize_class
from .knowledge_diagnostics import recompute_for_submission

SCHEMA_VERSION = "evidence-mutation-v1"
LINEAGE_SCHEMA_VERSION = "evidence-lineage-v1"
LINEAGE_BOUND = "BOUND"
LINEAGE_LEGACY_UNBOUND = "LEGACY_UNBOUND"
PROJECTION_VERSION = "trusted-v2"
CONFIRMED_KINDS = {"CONFIRMED", "CORRECTED"}
REASON_CODES = {"RUBRIC_CORRECTION", "ANSWER_REVISION", "REVIEW_ERROR", "AUTHORITY_REVOKED"}
MAX_REASON_CODEPOINTS = 1000


def _digest(value):
    return canonical_sha256(value)


def _sha256_text(value):
    return hashlib.sha256((value or "").encode("utf-8")).hexdigest()


def _authority_receipt(actor):
    return "TEACHER:" + hashlib.sha256(
        f"{actor.tenant_id}:{actor.user_id}:{actor.authentication_method}".encode("utf-8")).hexdigest()


def _answer_sha256(submission):
    return _sha256_text(submission["answer_text"])


def _rubric_sha256(submission):
    return _digest(submission["rubric_snapshot"])


def _concept_id(submission):
    return submission["question_snapshot"]["concept_id"]


def _criterion_decisions(criteria_scores):
    decisions = []
    for item in criteria_scores or []:
        awarded = Decimal(str(item.get("awarded_points", 0)))
        maximum = Decimal(str(item.get("max_points", 0)))
        anchors = [item["evidence_anchor"]] if item.get("evidence_anchor") else []
        decisions.append({
            "criterion_id": item.get("criterion_id"),
            "ticks": item.get("proposed_ticks"),
            "tick_scale": item.get("tick_scale"),
            "awarded_points": float(awarded),
            "max_points": float(maximum),
            "status": item.get("status"),
            "error_kind": item.get("error_kind"),
            "anchors": anchors,
        })
        if item.get('proposal_run_id'):
            # Keep the decision's source binding in the immutable event. The
            # mutable evaluation projection may later contain a correction.
            decisions[-1]['proposal_provenance'] = {
                'run_id': item['proposal_run_id'],
                'packet_sha256': item.get('proposal_packet_sha256'),
                'attempt_id': item.get('proposal_attempt_id'),
                'validator_version': item.get('validator_version'),
            }
            decisions[-1]['teacher_explanation'] = {
                'reasoning': item.get('reasoning', ''),
                'evidence_availability': item.get('evidence_availability'),
                'evidence_quote': item.get('evidence_quote', ''),
            }
    return decisions


def _evaluation_context(c, actor, evaluation_id, lock=False):
    row = c.execute("SELECT * FROM student_evaluations WHERE tenant_id=%s AND id=%s"
                    + (" FOR UPDATE" if lock else ""), (actor.tenant_id, as_uuid(evaluation_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy kết quả chấm.", 404)
    submission = c.execute("SELECT * FROM student_submissions WHERE tenant_id=%s AND id=%s",
                           (actor.tenant_id, row["submission_id"])).fetchone()
    require(submission is not None, "NOT_FOUND", "Không tìm thấy bài làm.", 404)
    assignment = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                           (actor.tenant_id, submission["assignment_id"])).fetchone()
    question = c.execute("SELECT * FROM questions WHERE tenant_id=%s AND id=%s",
                         (actor.tenant_id, submission["question_id"])).fetchone()
    rubric = c.execute("SELECT * FROM question_rubrics WHERE tenant_id=%s AND id=%s",
                       (actor.tenant_id, submission["rubric_id"])).fetchone()
    return row, submission, assignment, question, rubric


def _lock_head(c, tenant_id, evaluation_id):
    return c.execute("SELECT * FROM evaluation_evidence_heads WHERE tenant_id=%s AND evaluation_id=%s FOR UPDATE",
                     (tenant_id, as_uuid(evaluation_id))).fetchone()


def head_for(c, tenant_id, evaluation_id):
    return c.execute("SELECT * FROM evaluation_evidence_heads WHERE tenant_id=%s AND evaluation_id=%s",
                     (tenant_id, as_uuid(evaluation_id))).fetchone()


def _insert_event(c, actor, evaluation, submission, class_id, kind, evidence_revision, supersedes_event_id,
                  reason_code, reason, criterion_decisions, idempotency_key, body_hash):
    event_id, outbox_id = uuid4(), uuid4()
    return c.execute(
        """INSERT INTO evaluation_evidence_events(tenant_id,id,evaluation_id,submission_id,student_id,class_id,
             question_id,concept_id,rubric_id,answer_revision,answer_sha256,rubric_revision,rubric_sha256,actor_id,
             actor_authority_receipt,kind,evidence_revision,observed_at,supersedes_event_id,reason_code,reason,
             criterion_decisions,scoring_source,misconceptions,idempotency_key,body_hash,projection_outbox_id,human_regraded)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
           RETURNING *""",
        (actor.tenant_id, event_id, evaluation["id"], submission["id"], submission["student_id"], class_id,
         submission["question_id"], _concept_id(submission), submission["rubric_id"], str(submission["id"]),
         _answer_sha256(submission), int(submission["rubric_snapshot"]["version"]), _rubric_sha256(submission),
         actor.user_id, _authority_receipt(actor), kind, evidence_revision, submission["submitted_at"],
         supersedes_event_id, reason_code, reason, Jsonb(criterion_decisions), evaluation["scoring_source"],
         Jsonb(evaluation["detected_misconceptions"]), idempotency_key, body_hash, outbox_id, evaluation.get("human_regraded", False)),
    ).fetchone()


def _advance_head(c, actor, evaluation, event, expected_event_id):
    if expected_event_id is None:
        c.execute(
            """INSERT INTO evaluation_evidence_heads(tenant_id,evaluation_id,head_event_id,evidence_revision,
                 answer_revision,answer_sha256,rubric_revision,rubric_sha256,head_watermark,updated_at)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,now())""",
            (actor.tenant_id, evaluation["id"], event["id"], event["evidence_revision"], event["answer_revision"],
             event["answer_sha256"], event["rubric_revision"], event["rubric_sha256"], event["sequence"]),
        )
        return
    updated = c.execute(
        """UPDATE evaluation_evidence_heads SET head_event_id=%s,evidence_revision=%s,answer_revision=%s,
             answer_sha256=%s,rubric_revision=%s,rubric_sha256=%s,head_watermark=%s,updated_at=now()
           WHERE tenant_id=%s AND evaluation_id=%s AND head_event_id=%s""",
        (event["id"], event["evidence_revision"], event["answer_revision"], event["answer_sha256"],
         event["rubric_revision"], event["rubric_sha256"], event["sequence"], actor.tenant_id, evaluation["id"],
         expected_event_id),
    ).rowcount
    require(updated == 1, "EVIDENCE_REVISION_STALE", "Bằng chứng đã thay đổi, hãy tải lại.", 409)


def _enqueue_projection(c, evaluation, submission, event, status="PENDING"):
    return c.execute(
        """INSERT INTO evaluation_projection_outbox(tenant_id,id,evaluation_id,submission_id,student_id,concept_id,
             target_watermark,input_watermark,status,next_retry_at)
           VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,now()) RETURNING *""",
        (evaluation["tenant_id"], event["projection_outbox_id"], evaluation["id"], submission["id"],
         submission["student_id"], _concept_id(submission), event["sequence"], event["sequence"], status),
    ).fetchone()


def append_authority(c, actor, evaluation, submission, assignment=None, kind="CONFIRMED", reason_code=None,
                     reason="", idempotency_key=None, payload=None, expected_revision=None, publish=True):
    if assignment is None:
        assignment = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                               (actor.tenant_id, submission["assignment_id"])).fetchone()
    head = _lock_head(c, actor.tenant_id, evaluation["id"])
    current_revision = head["evidence_revision"] if head else 0
    if expected_revision is not None:
        require(isinstance(expected_revision, int) and not isinstance(expected_revision, bool)
                and expected_revision == current_revision, "EVIDENCE_REVISION_STALE",
                "Bằng chứng đã thay đổi, hãy tải lại.", 409)
    resolved = "CORRECTED" if kind in CONFIRMED_KINDS and head is not None else kind
    body_hash = _digest(payload) if payload is not None else None
    event = _insert_event(c, actor, evaluation, submission, assignment["class_id"], resolved, current_revision + 1,
                          head["head_event_id"] if head else None, reason_code, reason,
                          _criterion_decisions(evaluation["criteria_scores"]), idempotency_key, body_hash)
    _advance_head(c, actor, evaluation, event, head["head_event_id"] if head else None)
    emit_concept_observations(c, actor, evaluation, submission, assignment, event)
    outbox = _enqueue_projection(c, evaluation, submission, event)
    projection_state = "PENDING"
    if publish:
        result = publish_projection(c, outbox)
        projection_state = "CURRENT" if result.get("state") == "CURRENT" else "PENDING"
    return {"schema_version": SCHEMA_VERSION, "event_id": str(event["id"]),
            "evidence_revision": event["evidence_revision"], "target_watermark": event["sequence"],
            "projection_state": projection_state}


def _validate_reason(code, reason):
    require(code in REASON_CODES, "EVIDENCE_REASON_CODE", "Mã lý do không hợp lệ.", 422,
            [{"field": "reason_code", "code": "enum"}])
    require(isinstance(reason, str) and 1 <= len(reason) <= MAX_REASON_CODEPOINTS, "EVIDENCE_REASON",
            "Cần nêu lý do thu hồi.", 422, [{"field": "reason", "code": "length"}])


def retract(c, actor, evaluation_id, payload, request_id=None):
    require_teacher(c, actor)
    row, submission, assignment, question, rubric = _evaluation_context(c, actor, evaluation_id, lock=True)
    authorize_class(c, actor, assignment["class_id"], "instruct")
    head = _lock_head(c, actor.tenant_id, row["id"])
    head_event = (c.execute("SELECT * FROM evaluation_evidence_events WHERE tenant_id=%s AND id=%s",
                            (actor.tenant_id, head["head_event_id"])).fetchone() if head is not None else None)
    require(head_event is not None and head_event["kind"] in CONFIRMED_KINDS, "EVIDENCE_STATE_INVALID",
            "Bằng chứng không ở trạng thái có thể thu hồi.", 422)
    expected = payload.get("expected_evidence_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool), "EVIDENCE_REVISION",
            "Thiếu phiên bản bằng chứng mong đợi.", 422,
            [{"field": "expected_evidence_revision", "code": "integer"}])
    require(expected == head["evidence_revision"], "EVIDENCE_REVISION_STALE",
            "Bằng chứng đã thay đổi, hãy tải lại.", 409)
    _validate_reason(payload.get("reason_code"), payload.get("reason"))
    event = _insert_event(c, actor, row, submission, assignment["class_id"], "RETRACTED", head["evidence_revision"] + 1,
                          head["head_event_id"], payload["reason_code"], payload["reason"].strip(), [],
                          None, _digest(payload))
    _advance_head(c, actor, row, event, head["head_event_id"])
    c.execute("UPDATE student_evaluations SET state='RETRACTED' WHERE tenant_id=%s AND id=%s",
              (actor.tenant_id, row["id"]))
    _enqueue_projection(c, row, submission, event)
    return {"schema_version": SCHEMA_VERSION, "evaluation_id": str(row["id"]),
            "evidence_revision": event["evidence_revision"], "event_id": str(event["id"]),
            "projection_state": "PENDING", "target_watermark": event["sequence"]}


def _current_source_watermark(c, tenant_id, student_id, concept_id):
    row = c.execute("SELECT COALESCE(MAX(sequence),0) AS watermark FROM evaluation_evidence_events "
                    "WHERE tenant_id=%s AND student_id=%s AND concept_id=%s",
                    (tenant_id, student_id, concept_id)).fetchone()
    return int(row["watermark"])


def publish_projection(c, outbox):
    tenant_id, student_id, concept_id = outbox["tenant_id"], outbox["student_id"], outbox["concept_id"]
    c.execute("""INSERT INTO trusted_mastery_projections(tenant_id,student_id,concept_id,projection_version,
         evidence_band) VALUES(%s,%s,%s,%s,'UNKNOWN') ON CONFLICT DO NOTHING""",
              (tenant_id, student_id, concept_id, PROJECTION_VERSION))
    c.execute("SELECT 1 FROM trusted_mastery_projections WHERE tenant_id=%s AND student_id=%s AND concept_id=%s "
              "FOR UPDATE", (tenant_id, student_id, concept_id))
    current = _current_source_watermark(c, tenant_id, student_id, concept_id)
    if int(outbox["input_watermark"]) != current:
        c.execute("""UPDATE evaluation_projection_outbox SET status='PENDING',lease_until=NULL,updated_at=now()
                     WHERE tenant_id=%s AND id=%s""", (tenant_id, outbox["id"]))
        return {"state": "REQUEUED", "applied_watermark": None, "target_watermark": outbox["target_watermark"]}
    events = c.execute("SELECT * FROM evaluation_evidence_events WHERE tenant_id=%s AND student_id=%s "
                       "AND concept_id=%s ORDER BY sequence,id",
                       (tenant_id, student_id, concept_id)).fetchall()
    summary = replay(events)
    recompute_for_submission(c, tenant_id, outbox["submission_id"])
    # A late lease from an older event may be published after a newer
    # correction has already advanced the projection.  The replay is based on
    # the latest source watermark, so its target must never move backwards to
    # the stale outbox target.
    target_watermark = max(current, int(outbox["target_watermark"]))
    c.execute("""UPDATE trusted_mastery_projections SET applied_watermark=%s,target_watermark=%s,state='CURRENT',
         projection_version=%s,projection_sha256=%s,mastery_score=%s,evidence_band=%s,observed_attempts=%s,
         successful_attempts=%s,eligible_event_ids=%s,as_of=now(),updated_at=now()
         WHERE tenant_id=%s AND student_id=%s AND concept_id=%s""",
              (current, target_watermark, PROJECTION_VERSION, summary["projection_sha256"],
               summary["mastery_score"], summary["evidence_band"], summary["observed_attempts"],
               summary["successful_attempts"], Jsonb(summary["eligible_event_ids"]), tenant_id, student_id,
               concept_id))
    c.execute("UPDATE evaluation_projection_outbox SET status='COMPLETED',lease_until=NULL,updated_at=now() "
              "WHERE tenant_id=%s AND id=%s", (tenant_id, outbox["id"]))
    return {"state": "CURRENT", "applied_watermark": current, "target_watermark": target_watermark,
            "projection_sha256": summary["projection_sha256"]}


def _worker_actor(tenant_id):
    return Principal(tenant_id, UUID(int=0), UUID(int=0), "", "", "worker")


def _claim_projection(c, tenant_id):
    c.execute("""UPDATE evaluation_projection_outbox SET status='FAILED',lease_until=NULL,
                 error_code='PROJECTION_ATTEMPTS_EXHAUSTED',updated_at=now()
                 WHERE tenant_id=%s AND attempts>=3 AND
                 (status='PENDING' OR (status='PROCESSING' AND lease_until<now()))""", (tenant_id,))
    c.execute("""UPDATE evaluation_projection_outbox SET status='PENDING',lease_until=NULL,updated_at=now()
                 WHERE tenant_id=%s AND status='PROCESSING' AND (lease_until IS NULL OR lease_until<now())""",
              (tenant_id,))
    row = c.execute("""SELECT * FROM evaluation_projection_outbox WHERE tenant_id=%s AND status='PENDING' AND attempts<3
         AND next_retry_at<=now() ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1""",
                    (tenant_id,)).fetchone()
    if row is None:
        return None
    current = _current_source_watermark(c, tenant_id, row["student_id"], row["concept_id"])
    return c.execute("""UPDATE evaluation_projection_outbox SET status='PROCESSING',attempts=attempts+1,
         input_watermark=%s,lease_until=now()+(180*interval '1 second'),updated_at=now()
         WHERE tenant_id=%s AND id=%s RETURNING *""", (current, tenant_id, row["id"])).fetchone()


def run_projection_once(db, tenant_id):
    actor = _worker_actor(tenant_id)
    with db.transaction(actor) as c:
        outbox = _claim_projection(c, tenant_id)
    if outbox is None:
        return None
    try:
        with db.transaction(actor) as c:
            current = c.execute('SELECT * FROM evaluation_projection_outbox WHERE tenant_id=%s AND id=%s FOR UPDATE',
                                (tenant_id, outbox['id'])).fetchone()
            valid = (current['status'] == 'PROCESSING' and current['attempts'] == outbox['attempts'] and
                     c.execute('SELECT %s>now() AS valid', (current['lease_until'],)).fetchone()['valid'])
            require(valid, 'PROJECTION_LEASE_LOST', 'Tác vụ đã được giao lại.', 409)
            return publish_projection(c, outbox)
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else 'PROJECTION_ERROR'
        with db.transaction(actor) as c:
            status = 'FAILED' if outbox['attempts'] >= 3 else 'PENDING'
            changed = c.execute("""UPDATE evaluation_projection_outbox SET status=%s,error_code=%s,
                lease_until=NULL,next_retry_at=now()+(%s*interval '1 second'),updated_at=now()
                WHERE tenant_id=%s AND id=%s AND status='PROCESSING' AND attempts=%s""",
                (status, code, 2 ** outbox['attempts'], tenant_id, outbox['id'], outbox['attempts'])).rowcount
        return {'state': status if changed else 'LEASE_LOST', 'error_code': code}


def run_projections(db, tenant_id, max_iterations=100):
    results = []
    for _ in range(max_iterations):
        result = run_projection_once(db, tenant_id)
        if result is None:
            break
        results.append(result)
    return results


def _encode_cursor(evaluation_id, snapshot_watermark, sequence, event_id):
    raw = canonical_json({"evaluation_id": str(evaluation_id), "snapshot_watermark": int(snapshot_watermark),
                          "sequence": int(sequence), "event_id": str(event_id)})
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_cursor(cursor, evaluation_id):
    if cursor in (None, ""):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8"))
    except (ValueError, TypeError, binascii.Error, UnicodeError):
        require(False, "INVALID_CURSOR", "Con trỏ không hợp lệ.", 422)
    require(isinstance(data, dict) and data.get("evaluation_id") == str(evaluation_id), "INVALID_CURSOR",
            "Con trỏ không hợp lệ.", 422)
    try:
        return {"snapshot_watermark": int(data["snapshot_watermark"]), "sequence": int(data["sequence"]),
                "event_id": str(data["event_id"])}
    except (KeyError, TypeError, ValueError):
        require(False, "INVALID_CURSOR", "Con trỏ không hợp lệ.", 422)


def _authorize_lineage(c, actor, submission, assignment):
    user = active_user(c, actor)
    if user["role"] in {"teacher", "lead", "administrator"}:
        try:
            authorize_class(c, actor, assignment["class_id"], "read")
        except DomainError as exc:
            if exc.status != 404:
                raise
            require(False, "FORBIDDEN", "Không có quyền xem bằng chứng này.", 403)
        return True
    student = self_student(c, actor)
    require(student["id"] == submission["student_id"], "FORBIDDEN", "Không có quyền xem bằng chứng này.", 403)
    return False


def _max_sequence(c, tenant_id, evaluation_id):
    row = c.execute("SELECT COALESCE(MAX(sequence),0) AS watermark FROM evaluation_evidence_events "
                    "WHERE tenant_id=%s AND evaluation_id=%s", (tenant_id, as_uuid(evaluation_id))).fetchone()
    return int(row["watermark"])


def _projection_view(c, tenant_id, student_id, concept_id, snapshot):
    row = c.execute("SELECT * FROM trusted_mastery_projections WHERE tenant_id=%s AND student_id=%s "
                    "AND concept_id=%s", (tenant_id, student_id, concept_id)).fetchone()
    pending = c.execute("SELECT COALESCE(MAX(target_watermark),0) AS watermark FROM evaluation_projection_outbox "
                        "WHERE tenant_id=%s AND student_id=%s AND concept_id=%s AND status IN ('PENDING','PROCESSING')",
                        (tenant_id, student_id, concept_id)).fetchone()["watermark"]
    if row is None:
        state = "CURRENT" if snapshot == 0 and not pending else "PENDING"
        return {"state": state, "applied_watermark": 0, "target_watermark": int(pending or snapshot),
                "projection_version": PROJECTION_VERSION, "projection_sha256": None}
    state = "PENDING" if pending or row["applied_watermark"] < row["target_watermark"] else "CURRENT"
    return {"state": state, "applied_watermark": int(row["applied_watermark"]),
            "target_watermark": int(max(row["target_watermark"], pending or 0, snapshot)),
            "projection_version": row["projection_version"], "projection_sha256": row["projection_sha256"]}


def _criterion_view(decision):
    return {"criterion_id": decision.get("criterion_id"), "ticks": decision.get("ticks"),
            "anchors": decision.get("anchors") or []}


def _event_view(row):
    return {"event_id": str(row["id"]), "sequence": int(row["sequence"]), "kind": row["kind"],
            "evidence_revision": row["evidence_revision"],
            "supersedes_event_id": str(row["supersedes_event_id"]) if row["supersedes_event_id"] else None,
            "observed_at": row["observed_at"].isoformat(), "recorded_at": row["recorded_at"].isoformat(),
            "reason_code": row["reason_code"],
            "criteria": [_criterion_view(item) for item in (row["criterion_decisions"] or [])]}


def _audit_view(row):
    return {"event_id": str(row["id"]), "actor_id": str(row["actor_id"]),
            "actor_authority_receipt": row["actor_authority_receipt"], "reason": row["reason"]}


def lineage(c, actor, evaluation_id, limit=25, cursor=None):
    evaluation, submission, assignment, question, rubric = _evaluation_context(c, actor, evaluation_id)
    is_teacher = _authorize_lineage(c, actor, submission, assignment)
    pinned = _decode_cursor(cursor, evaluation["id"])
    head = head_for(c, actor.tenant_id, evaluation["id"])
    snapshot = pinned["snapshot_watermark"] if pinned else _max_sequence(c, actor.tenant_id, evaluation["id"])
    clauses = ["tenant_id=%s", "evaluation_id=%s", "sequence<=%s"]
    params = [actor.tenant_id, evaluation["id"], snapshot]
    if pinned is not None:
        clauses.append("(sequence,id)>(%s,%s)")
        params.extend([pinned["sequence"], as_uuid(pinned["event_id"])])
    rows = c.execute("SELECT * FROM evaluation_evidence_events WHERE " + " AND ".join(clauses)
                     + " ORDER BY sequence,id LIMIT %s", (*params, limit + 1)).fetchall()
    page = rows[:limit]
    next_cursor = (_encode_cursor(evaluation["id"], snapshot, page[-1]["sequence"], page[-1]["id"])
                   if len(rows) > limit else None)
    response = {
        "schema_version": LINEAGE_SCHEMA_VERSION, "evaluation_id": str(evaluation["id"]),
        "answer_revision": head["answer_revision"] if head else str(submission["id"]),
        "answer_sha256": head["answer_sha256"] if head else _answer_sha256(submission),
        "rubric_revision": head["rubric_revision"] if head else int(submission["rubric_snapshot"]["version"]),
        "rubric_sha256": head["rubric_sha256"] if head else _rubric_sha256(submission),
        "current_evidence_revision": head["evidence_revision"] if head else 0,
        "execution_lineage": LINEAGE_BOUND if head is not None else LINEAGE_LEGACY_UNBOUND,
        "snapshot_watermark": snapshot,
        "projection": _projection_view(c, actor.tenant_id, submission["student_id"], _concept_id(submission),
                                       snapshot),
        "events": [_event_view(row) for row in page],
        "next_cursor": next_cursor,
    }
    if is_teacher:
        response["reviewer_audit"] = [_audit_view(row) for row in page]
    return response


def emit_concept_observations(c, actor, evaluation, submission, assignment, event):
    from .evidence_admission import admission
    if event['kind'] not in CONFIRMED_KINDS or not admission(evaluation)['eligible']:
        return
    criteria = submission['rubric_snapshot'].get('criteria', [])
    # Historical snapshots may contain score-shaped rows instead of authoring
    # criteria. They remain explicitly unmapped, without inventing an ID.
    mappings = {r['id']: r for r in criteria if isinstance(r, dict) and r.get('id')}
    grouped = {}
    for decision in evaluation['criteria_scores']:
        mapping = mappings.get(decision['criterion_id'], {})
        concept = mapping.get('concept_id')
        if not concept or not mapping.get('mapping_version') or not mapping.get('mapping_reviewed_by'):
            continue
        grouped.setdefault(concept, []).append((mapping, decision))
    for concept, items in grouped.items():
        versions = {m['mapping_version'] for m, _ in items}
        # Conflicting mappings cannot manufacture a longitudinal observation.
        if len(versions) != 1:
            continue
        earned = sum(Decimal(str(d['awarded_points'])) for _, d in items)
        maximum = sum(Decimal(str(d['max_points'])) for _, d in items)
        grounded = all(d.get('evidence_quote') and d['evidence_quote'] in submission['answer_text']
                       for _, d in items if Decimal(str(d['awarded_points'])) < Decimal(str(d['max_points'])))
        version = next(iter(versions))
        comparison = _digest({'concept': concept, 'mapping': version,
                              'skills': sorted((m.get('skill_id') or m['id'], str(m['max_points']), m.get('tick_scale')) for m, _ in items),
                              'demand': submission['question_snapshot']['difficulty_level']})
        c.execute('''INSERT INTO criterion_concept_observations(tenant_id,event_id,concept_id,submission_id,
             student_id,class_id,mapping_version,comparison_key,authority_revision,earned,maximum,grounded,observed_at,criteria)
             VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING''',
             (actor.tenant_id,event['id'],concept,submission['id'],submission['student_id'],assignment['class_id'],
              version,comparison,event['evidence_revision'],earned,maximum,grounded,submission['submitted_at'],
              Jsonb([d for _, d in items])))


def concept_diagnosis(c, tenant_id, student_id, concept_id):
    return concept_diagnoses(c, tenant_id, student_id, [concept_id])[concept_id]


def concept_diagnoses(c, tenant_id, student_id, concept_ids):
    from .recent_evidence import summarize
    rows = c.execute('''SELECT o.*,e.evaluation_id,
          (h.head_event_id=e.id AND e.kind IN ('CONFIRMED','CORRECTED')) AS active
        FROM criterion_concept_observations o
        JOIN evaluation_evidence_events e ON e.tenant_id=o.tenant_id AND e.id=o.event_id
        JOIN evaluation_evidence_heads h ON h.tenant_id=e.tenant_id AND h.evaluation_id=e.evaluation_id
        WHERE o.tenant_id=%s AND o.student_id=%s AND o.concept_id=ANY(%s)
        ORDER BY o.observed_at,o.event_id''',
        (tenant_id,student_id,concept_ids)).fetchall()
    observations = {concept_id: [] for concept_id in concept_ids}
    for row in rows:
        observations[row['concept_id']].append({**row, 'source_id': row['submission_id'],
                                              'revision': row['authority_revision'], 'reviewed': True})
    return {concept_id: {'concept_id': concept_id, 'has_mapped_history': bool(items), **summarize(items)}
            for concept_id, items in observations.items()}
