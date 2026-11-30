"""Worker adapter for durable book-graph staging."""

from khtn.domain import book_graph
from khtn.persistence import jobs
from psycopg.types.json import Jsonb


def process_job(db, settings, actor, job):
    del settings
    payload = job["payload"]
    proposal = payload.get("proposal")
    if not isinstance(proposal, dict):
        from khtn.domain.errors import DomainError
        raise DomainError("GRAPH_IMPORT_PAYLOAD", "Tác vụ nhập đồ thị thiếu gói dữ liệu.", 422)
    with db.transaction(actor) as c:
        jobs.fence(c, job)
        result = book_graph.stage(c, actor, proposal, persist_validation_failure=True)
        c.execute("UPDATE durable_jobs SET payload=payload || %s,metrics=metrics || %s "
                  "WHERE tenant_id=%s AND id=%s",
                  (Jsonb({"result": result}), Jsonb({"graph_import_id": result["id"]}),
                   actor.tenant_id, job["id"]))
        if result["state"] == "FAILED_VALIDATION":
            jobs.finish(c, job, "BLOCKED", error_code="CURRICULUM_CYCLE_DETECTED",
                        result_id=result["id"])
            return {"id": str(job["id"]), "state": "BLOCKED",
                    "error_code": "CURRICULUM_CYCLE_DETECTED", "graph_import_id": result["id"]}
        jobs.finish(c, job, "READY", result_id=result["id"])
    return {"id": str(job["id"]), "state": "READY", "graph_import_id": result["id"]}
