"""Explicit tenant worker with bounded leases; no network or rendering in transactions."""

import argparse
import base64
import logging
import signal
import threading
from uuid import UUID, uuid4
from khtn.config import Settings, local_settings
from khtn.domain.scope import Principal
from khtn.domain.errors import DomainError, require
from khtn.persistence.db import Database
from khtn.persistence import jobs
from khtn.application.exports import Export, prepare_export, publish_export
from khtn.rendering.exports import render
from khtn.domain import vendor
from khtn.domain.semantic_evaluator import evaluate_submission, auto_approve
from khtn.application.assessment_scoring import scoring_dispatch, persisted_evaluator_kinds
from khtn.domain.knowledge_diagnostics import recompute_for_submission
from psycopg.types.json import Jsonb

log = logging.getLogger("khtn.worker")

SCORING_MAX_ATTEMPTS = 3
SCORING_LEASE_SECONDS = 180


def worker_actor(tenant, user=UUID(int=0)):
    return Principal(tenant, user, UUID(int=0), "", "", "worker")


def run_once(db, settings, tenant_id, kinds=None):
    with db.transaction(worker_actor(tenant_id)) as c:
        job = jobs.claim(c, tenant_id, kinds or ["EXPORT", "PAPER_EXTRACT"])
    if not job:
        return None
    if job["kind"] == "PAPER_EXTRACT":
        return _run_paper_extract(db, tenant_id, job)
    actor = worker_actor(tenant_id, job["actor_id"])
    try:
        if job["kind"] != "EXPORT":
            raise DomainError("JOB_KIND", "Loại tác vụ không được hỗ trợ.", 422)
        body = Export.model_validate(job["payload"])
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            rows, exclusions = prepare_export(c, actor, body, settings)
        artifacts = render(rows)
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            publish_export(c, actor, job["id"], body, rows, exclusions, artifacts, settings)
            jobs.finish(c, job, "READY", result_id=job["id"])
        return {"id": str(job["id"]), "state": "READY"}
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else "WORKER_ERROR"
        state = "BLOCKED" if isinstance(exc, DomainError) else "FAILED" if job["attempts"] >= 5 else "RETRY"
        if code == "LEASE_LOST":
            return {"id": str(job["id"]), "state": "LEASE_LOST"}
        # Only bounded categories reach operational logs; never source/payload.
        log.warning("job=%s error_code=%s", job["id"], code)
        try:
            with db.transaction(actor) as c:
                jobs.finish(c, job, state, error_code=code)
        except DomainError as fence_error:
            if fence_error.code != "LEASE_LOST":
                raise
        return {"id": str(job["id"]), "state": state, "error_code": code}


def _run_paper_extract(db, tenant_id, job):
    from khtn.application import paper_assessments as paper

    actor = worker_actor(tenant_id, job["actor_id"])
    import_id = job["payload"]["import_id"]
    try:
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            import_row = c.execute("SELECT * FROM paper_imports WHERE tenant_id=%s AND id=%s FOR UPDATE",
                                   (tenant_id, import_id)).fetchone()
            require(import_row is not None, "PAPER_NOT_FOUND", "Không tìm thấy lượt nhập bản giấy.", 404)
            object_row = c.execute("SELECT * FROM paper_import_objects WHERE tenant_id=%s AND id=%s",
                                   (tenant_id, import_row["object_id"])).fetchone()
            require(object_row is not None, "PAPER_NOT_FOUND", "Không tìm thấy bản quét.", 404)
            c.execute("UPDATE paper_imports SET status='EXTRACTING',updated_at=now() "
                      "WHERE tenant_id=%s AND id=%s", (tenant_id, import_id))
        request = {"content_b64": base64.b64encode(object_row["content"]).decode("ascii"),
                   "media_type": object_row["media_type"], "template_id": import_row["template_id"],
                   "slots": import_row["expected_items"],
                   "learner_candidates": [str(import_row["learner_id"])] if import_row["learner_id"] else []}
        result, identity = paper.run_extraction_subprocess(request)
        paper.validate_extraction(result)
        status = "REVIEWABLE" if result["status"] == paper.READY else "NEEDS_REVIEW"
        with db.transaction(actor) as c:
            jobs.fence(c, job)
            revision = import_row["extraction_revision"] + 1
            for page in result.get("pages", []):
                regions = [region for region in result["regions"] if region["page"] == page["page_index"]]
                c.execute(
                    """INSERT INTO paper_import_pages(tenant_id,id,import_id,page_index,width,height,regions,
                         extraction_revision,engine) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (tenant_id, uuid4(), import_id, page["page_index"], page["width"], page["height"],
                     Jsonb(regions), revision, result["engine"]))
            c.execute("""UPDATE paper_imports SET status=%s,extraction_revision=%s,failure_reason=%s,updated_at=now()
                         WHERE tenant_id=%s AND id=%s""",
                      (status, revision, None if status == "REVIEWABLE" else result.get("reason"),
                       tenant_id, import_id))
            jobs.finish(c, job, "READY", result_id=import_row["id"])
        return {"id": str(import_row["id"]), "state": "READY", "status": status, "process": identity}
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else "PAPER_WORKER_ERROR"
        if code == "LEASE_LOST":
            return {"id": str(job["id"]), "state": "LEASE_LOST"}
        state = "BLOCKED" if isinstance(exc, DomainError) else ("FAILED" if job["attempts"] >= 5 else "RETRY")
        log.warning("job=%s error_code=%s", job["id"], code)
        try:
            with db.transaction(actor) as c:
                jobs.finish(c, job, state, error_code=code)
        except DomainError as fence_error:
            if fence_error.code != "LEASE_LOST":
                raise
        return {"id": str(job["id"]), "state": state, "error_code": code}


def _claim_scoring(c, tenant_id):
    c.execute(
        """UPDATE outbox_scoring_intents SET status='PENDING',lease_until=NULL,updated_at=now()
           WHERE tenant_id=%s AND status='PROCESSING' AND lease_until<now()""",
        (tenant_id,),
    )
    intent = c.execute(
        """SELECT * FROM outbox_scoring_intents WHERE tenant_id=%s AND attempts<%s AND status='PENDING'
           AND next_retry_at<=now() ORDER BY created_at,id FOR UPDATE SKIP LOCKED LIMIT 1""",
        (tenant_id, SCORING_MAX_ATTEMPTS),
    ).fetchone()
    if not intent:
        return None
    return c.execute(
        """UPDATE outbox_scoring_intents SET status='PROCESSING',attempts=attempts+1,
           lease_until=now()+(%s*interval '1 second'),updated_at=now()
           WHERE tenant_id=%s AND id=%s RETURNING *""",
        (SCORING_LEASE_SECONDS, tenant_id, intent["id"]),
    ).fetchone()


def _fence_intent(c, intent):
    current = c.execute("SELECT * FROM outbox_scoring_intents WHERE tenant_id=%s AND id=%s FOR UPDATE",
                        (intent["tenant_id"], intent["id"])).fetchone()
    require(
        current is not None and current["status"] == "PROCESSING"
        and current["attempts"] == intent["attempts"]
        and c.execute("SELECT %s>now() AS valid", (current["lease_until"],)).fetchone()["valid"],
        "SCORING_LEASE_LOST", "Tác vụ chấm điểm đã được giao lại.", 409,
    )
    return current


def run_scoring_once(db, settings, tenant_id, infer=None):
    actor = worker_actor(tenant_id)
    with db.transaction(actor) as c:
        intent = _claim_scoring(c, tenant_id)
        if not intent:
            return None
        submission = c.execute("SELECT * FROM student_submissions WHERE tenant_id=%s AND id=%s",
                               (tenant_id, intent["submission_id"])).fetchone()
        assignment = c.execute("SELECT allow_auto_approval,created_by FROM assignments WHERE tenant_id=%s AND id=%s",
                               (tenant_id, submission["assignment_id"])).fetchone()
        c.execute("UPDATE student_submissions SET status='SCORING' WHERE tenant_id=%s AND id=%s",
                  (tenant_id, submission["id"]))
    try:
        if persisted_evaluator_kinds(submission['rubric_snapshot']) & {'SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'}:
            # This outbox owns legacy grade drafts. A versioned proposal must
            # never be converted into its zero-valued fallback representation.
            scheduled = None
            with db.transaction(actor) as c:
                _fence_intent(c, intent)
                if (settings.assessment_proposal_scoring_enabled
                        and settings.assessment_model_scoring_enabled
                        and settings.library_provider_url):
                    from khtn.application.scoring_admission import schedule_proposal

                    scheduled = schedule_proposal(
                        c, worker_actor(tenant_id, assignment['created_by']),
                        submission['id'], settings,
                    )
                c.execute("""UPDATE outbox_scoring_intents SET status='COMPLETED',lease_until=NULL,
                    error_message=%s,updated_at=now()
                    WHERE tenant_id=%s AND id=%s""",
                          (None if scheduled else 'SCORING_PROPOSAL_ROUTE_REQUIRED', tenant_id, intent['id']))
                c.execute("UPDATE student_submissions SET status='SCORING_DELAYED' WHERE tenant_id=%s AND id=%s",
                          (tenant_id, submission['id']))
            if scheduled:
                return {'id': str(submission['id']), 'state': 'PROPOSAL_QUEUED',
                        'run_id': scheduled['run_id']}
            return {'id': str(submission['id']), 'state': 'PROPOSAL_REQUIRED'}
        infer_fn, provenance = scoring_dispatch(settings, infer, submission["rubric_snapshot"])
        result = evaluate_submission(settings, submission, infer=infer_fn, provenance=provenance,
                                     expected_answer_revision=str(intent["submission_id"]))
        approved = settings.assessment_auto_approval_enabled and auto_approve(result, assignment["allow_auto_approval"])
        state = "AUTO_VERIFIED" if approved else "PENDING_REVIEW"
        with db.transaction(actor) as c:
            _fence_intent(c, intent)
            existing = c.execute("SELECT id FROM student_evaluations WHERE tenant_id=%s AND submission_id=%s",
                                 (tenant_id, submission["id"])).fetchone()
            if existing:
                evaluation_id = existing["id"]
                c.execute(
                    """UPDATE student_evaluations SET total_score=%s,max_score=%s,criteria_scores=%s,
                       detected_misconceptions=%s,feedback_text=%s,confidence_score=%s,scoring_source=%s,state=%s,
                       semantic_state=%s
                       WHERE tenant_id=%s AND id=%s""",
                    (result["total_score"], result["max_score"], Jsonb(result["criteria_scores"]),
                     Jsonb(result["detected_misconceptions"]), result["feedback_text"], result["confidence_score"],
                     result["scoring_source"], state, result.get("semantic_state", "REVIEWABLE"),
                     tenant_id, evaluation_id),
                )
            else:
                evaluation_id = uuid4()
                c.execute(
                    """INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,
                         detected_misconceptions,feedback_text,confidence_score,scoring_source,state,semantic_state)
                       VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (tenant_id, evaluation_id, submission["id"], result["total_score"], result["max_score"],
                     Jsonb(result["criteria_scores"]), Jsonb(result["detected_misconceptions"]),
                     result["feedback_text"], result["confidence_score"], result["scoring_source"], state,
                     result.get("semantic_state", "REVIEWABLE")),
                )
            c.execute("UPDATE student_submissions SET status='SCORED' WHERE tenant_id=%s AND id=%s",
                      (tenant_id, submission["id"]))
            c.execute("""UPDATE outbox_scoring_intents SET status='COMPLETED',lease_until=NULL,updated_at=now()
                         WHERE tenant_id=%s AND id=%s""", (tenant_id, intent["id"]))
            if result["scoring_source"] == "FALLBACK":
                c.execute(
                    """INSERT INTO scoring_audit_logs(tenant_id,id,submission_id,category,detail)
                       VALUES(%s,%s,%s,'SCORING_FALLBACK_REVIEW',%s)""",
                    (tenant_id, uuid4(), submission["id"], Jsonb({"reason": result.get("fallback_reason")})),
                )
            recompute_for_submission(c, tenant_id, submission["id"])
        return {"id": str(submission["id"]), "state": "SCORED", "score": result["total_score"]}
    except Exception as exc:
        code = exc.code if isinstance(exc, DomainError) else "SCORING_ERROR"
        with db.transaction(actor) as c:
            current = c.execute("SELECT * FROM outbox_scoring_intents WHERE tenant_id=%s AND id=%s FOR UPDATE",
                                (tenant_id, intent["id"])).fetchone()
            if (current is None or current["status"] != "PROCESSING"
                    or current["attempts"] != intent["attempts"]):
                return {"id": str(submission["id"]), "state": "LEASE_LOST", "error_code": code}
            attempts = current["attempts"]
            if attempts >= SCORING_MAX_ATTEMPTS:
                c.execute("""UPDATE outbox_scoring_intents SET status='FAILED',error_message=%s,lease_until=NULL,
                             updated_at=now() WHERE tenant_id=%s AND id=%s""", (code, tenant_id, intent["id"]))
                c.execute("UPDATE student_submissions SET status='SCORING_DELAYED' WHERE tenant_id=%s AND id=%s",
                          (tenant_id, submission["id"]))
                state = "FAILED"
            else:
                backoff = min(60, 5 * (2 ** attempts))
                c.execute("""UPDATE outbox_scoring_intents SET status='PENDING',error_message=%s,lease_until=NULL,
                             next_retry_at=now()+(%s*interval '1 second'),updated_at=now()
                             WHERE tenant_id=%s AND id=%s""", (code, backoff, tenant_id, intent["id"]))
                state = "RETRY"
            c.execute("""INSERT INTO scoring_audit_logs(tenant_id,id,submission_id,category,detail)
                         VALUES(%s,%s,%s,%s,%s)""",
                      (tenant_id, uuid4(), submission["id"], code, Jsonb({"attempt": attempts})))
        log.warning("scoring submission=%s error_code=%s", submission["id"], code)
        return {"id": str(submission["id"]), "state": state, "error_code": code}


def reconcile_orphaned_scoring_jobs(db, settings, tenant_id, timeout=SCORING_LEASE_SECONDS):
    actor = worker_actor(tenant_id)
    with db.transaction(actor) as c:
        intents = c.execute(
            """UPDATE outbox_scoring_intents SET status='PENDING',lease_until=NULL,next_retry_at=now(),updated_at=now()
               WHERE tenant_id=%s AND status='PROCESSING'
               AND (lease_until<now() OR updated_at<now()-(%s*interval '1 second')) RETURNING id""",
            (tenant_id, timeout),
        ).fetchall()
        submissions = c.execute(
            """UPDATE student_submissions s SET status='SCORING_DELAYED'
               WHERE s.tenant_id=%s AND s.status='SCORING' AND s.submitted_at<now()-(%s*interval '1 second')
               AND NOT EXISTS (SELECT 1 FROM student_evaluations e WHERE e.tenant_id=s.tenant_id AND e.submission_id=s.id)
               RETURNING s.id""",
            (tenant_id, timeout),
        ).fetchall()
    return {"requeued": len(intents), "recovered": len(submissions)}


def run_vendor_once(db, settings, tenant_id):
    """Process one durable vendor outbox row using its configured adapter."""
    return vendor.run_once(db, settings, tenant_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--tenant", type=UUID, action="append", required=True)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--scoring", action="store_true",
                        help="also process the assessment scoring outbox")
    parser.add_argument("--proposal-scoring", action="store_true",
                        help="also process explicit versioned proposal jobs (review drafts only)")
    parser.add_argument("--lessons", action="store_true",
                        help="also process durable lesson generation jobs")
    parser.add_argument(
        "--vendor",
        action="store_true",
        help="also process the durable vendor outbox (synthetic receiver only in local mode)",
    )
    args = parser.parse_args()
    settings = local_settings() if args.local else Settings()
    db = Database(settings)
    db.open()
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    try:
        while not stop.is_set():
            for tenant in args.tenant:
                from khtn.domain.evidence_events import run_projection_once
                from khtn.application.exports import run_feedback_once
                for dispatch in (
                    lambda: run_projection_once(db, tenant),
                    lambda: run_feedback_once(db, settings, tenant),
                ):
                    result = dispatch()
                    if result:
                        print(result, flush=True)
                result = run_once(db, settings, tenant)
                if result:
                    print(result, flush=True)
                if args.scoring:
                    reconcile_orphaned_scoring_jobs(db, settings, tenant)
                    result = run_scoring_once(db, settings, tenant)
                    if result:
                        print(result, flush=True)
                if args.lessons:
                    from khtn.application.lesson_worker import run_lesson_once, run_export_once
                    result = run_lesson_once(db, settings, tenant)
                    if result:
                        print(result, flush=True)
                    result = run_export_once(db, settings, tenant)
                    if result:
                        print(result, flush=True)
                if args.proposal_scoring:
                    from khtn.application.scoring_worker import run_proposal_once
                    result = run_proposal_once(db, settings, tenant)
                    if result:
                        print(result, flush=True)
                if args.vendor:
                    result = run_vendor_once(db, settings, tenant)
                    if result:
                        print(result, flush=True)
            if args.once:
                break
            stop.wait(0.5)
    finally:
        db.close()


if __name__ == "__main__":
    main()
