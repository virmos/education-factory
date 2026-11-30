import unicodedata

from khtn.library.contracts import Generate, QuestionChange, Decision, Preset
from khtn.library import questions
from psycopg.types.json import Jsonb
from uuid import UUID, uuid4
from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from khtn.api.auth import principal
from khtn.library import service
from khtn.library.contracts import Upload, DocumentChange
from khtn.persistence.commands import execute_command
from khtn.persistence import jobs
from khtn.domain.errors import require

router = APIRouter(prefix="/api/v1/library")

VIETNAMESE_ACCENTS = "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"


def fold_text(value):
    decomposed = unicodedata.normalize("NFD", value)
    return (
        "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
        .replace("đ", "d")
        .replace("Đ", "D")
        .lower()
    )


VIETNAMESE_PLAIN = fold_text(VIETNAMESE_ACCENTS)


class ResourceCopy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_source_revision: int = Field(ge=1)


def command(request, actor, c, operation, payload, apply):
    return execute_command(
        c, actor, operation, request.headers.get("idempotency-key"), payload, request.state.request_id, apply
    )


@router.post("/documents", status_code=202)
def upload(body: Upload, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)
        return command(
            request,
            actor,
            c,
            "LIBRARY_UPLOAD",
            body.model_dump(mode="json"),
            lambda: service.upload(c, actor, body, request.app.state.settings),
        )


@router.get("/documents")
def documents(request: Request, q: str = "", archived: bool = False):
    actor = principal(request)
    require(len(q) <= 200, "QUERY_LIMIT", "Từ khóa quá dài.")
    with request.app.state.db.transaction(actor) as c:
        return {"items": service.list_documents(c, actor, q, archived)}


@router.get("/resources")
def resources(
    request: Request,
    q: str = "",
    subject: str = "",
    grade: str = "",
    status: str = "ACTIVE",
    sort: str = "updated_at",
    limit: int = 40,
    offset: int = 0,
):
    actor = principal(request)
    require(len(q) <= 200, "QUERY_LIMIT", "Từ khóa quá dài.")
    require(status in {"ACTIVE", "ARCHIVED", "DELETED", "ALL"}, "STATUS_FILTER", "Trạng thái không hợp lệ.")
    require(0 < limit <= 100, "PAGE_LIMIT", "Kích thước trang không hợp lệ.")
    require(0 <= offset, "PAGE_LIMIT", "Phạm vi không hợp lệ.")
    orderings = {
        "updated_at": "d.updated_at DESC,d.id",
        "oldest": "d.updated_at ASC,d.id",
        "title": "lower(d.title) ASC,d.id",
        "title_desc": "lower(d.title) DESC,d.id",
    }
    require(sort in orderings, "SORT_INVALID", "Tiêu chí sắp xếp không hợp lệ.")
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)
        clauses = [
            "d.tenant_id=%s",
            "(d.owner_id=%s OR d.visibility='SCHOOL' OR (d.visibility='TEACHERS' AND %s=ANY(d.shared_with)))",
        ]
        params = [actor.tenant_id, actor.user_id, actor.user_id]
        if status != "ALL":
            clauses.append("d.state=%s")
            params.append(status)
        if q:
            pattern = "%" + fold_text(q) + "%"
            clauses.append(
                "(translate(lower(d.title),%s,%s) LIKE %s OR translate(lower(d.metadata::text),%s,%s) LIKE %s)"
            )
            params.extend(
                [VIETNAMESE_ACCENTS, VIETNAMESE_PLAIN, pattern, VIETNAMESE_ACCENTS, VIETNAMESE_PLAIN, pattern]
            )
        if subject:
            clauses.append("d.metadata->>'subject'=%s")
            params.append(subject)
        if grade:
            clauses.append("d.metadata->>'grade'=%s")
            params.append(grade)
        where = " AND ".join(clauses)
        total = c.execute(
            "SELECT count(*) AS n FROM library_documents d WHERE " + where, params
        ).fetchone()["n"]
        rows = c.execute(
            "SELECT d.*,v.number,v.state AS processing_state,v.error_code,v.byte_size,v.passage_count,v.page_count "
            "FROM library_documents d JOIN library_versions v ON v.tenant_id=d.tenant_id AND v.id=d.current_version "
            "WHERE " + where + " ORDER BY " + orderings[sort] + " LIMIT %s OFFSET %s",
            [*params, limit, offset],
        ).fetchall()
        return {"items": rows, "total": total, "limit": limit, "offset": offset}


def _copy_document(c, actor, document_id, expected_revision):
    source = service.document(c, actor, document_id)
    require(
        source["revision"] == expected_revision,
        "REVISION_CONFLICT",
        "Tài liệu đã thay đổi; hãy tải lại.",
        409,
    )
    version = c.execute(
        "SELECT * FROM library_versions WHERE tenant_id=%s AND document_id=%s AND id=%s",
        (actor.tenant_id, document_id, source["current_version"]),
    ).fetchone()
    require(version, "NOT_FOUND", "Không tìm thấy phiên bản nguồn.", 404)
    copy_id, version_id = uuid4(), uuid4()
    lineage = {
        "source_document_id": str(document_id),
        "source_version_id": str(version["id"]),
        "source_owner_id": str(source["owner_id"]),
        "source_sha256": version["sha256"],
    }
    metadata = {**(source["metadata"] or {}), "resource_lineage": lineage}
    c.execute(
        "INSERT INTO library_documents(tenant_id,id,owner_id,title,metadata,visibility,shared_with,state,"
        "current_version) VALUES(%s,%s,%s,%s,%s,'PRIVATE','{}','ACTIVE',%s)",
        (actor.tenant_id, copy_id, actor.user_id, source["title"], Jsonb(metadata), version_id),
    )
    c.execute(
        "INSERT INTO library_versions(tenant_id,id,document_id,number,filename,media_type,sha256,byte_size,"
        "object_key,state,extraction_version,page_count,passage_count) "
        "VALUES(%s,%s,%s,1,%s,%s,%s,%s,%s,'READY',%s,%s,%s)",
        (
            actor.tenant_id,
            version_id,
            copy_id,
            version["filename"],
            version["media_type"],
            version["sha256"],
            version["byte_size"],
            version["object_key"],
            version["extraction_version"],
            version["page_count"],
            version["passage_count"],
        ),
    )
    c.execute(
        "INSERT INTO library_passages(tenant_id,id,version_id,ordinal,location,text,sha256) "
        "SELECT tenant_id,gen_random_uuid(),%s,ordinal,location,text,sha256 FROM library_passages "
        "WHERE tenant_id=%s AND version_id=%s",
        (version_id, actor.tenant_id, version["id"]),
    )
    return {"id": str(copy_id), "version_id": str(version_id), "lineage": lineage}


@router.post("/documents/{document_id}/copy", status_code=201)
def copy_resource(document_id: UUID, body: ResourceCopy, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return command(
            request,
            actor,
            c,
            "LIBRARY_RESOURCE_COPY",
            {"id": str(document_id), **body.model_dump(mode="json")},
            lambda: _copy_document(c, actor, document_id, body.expected_source_revision),
        )


@router.get("/documents/{document_id}")
def document(
    document_id: UUID,
    request: Request,
    version_id: UUID | None = None,
    offset: int = 0,
    passage_id: UUID | None = None,
):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        require(0 <= offset <= 100000, "PAGE_LIMIT", "Phạm vi không hợp lệ.")
        doc = service.document(c, actor, document_id)
        if passage_id:
            row = c.execute(
                "SELECT ordinal FROM library_passages WHERE tenant_id=%s AND version_id=%s AND id=%s",
                (actor.tenant_id, version_id or doc["current_version"], passage_id),
            ).fetchone()
            require(row, "NOT_FOUND", "Không tìm thấy đoạn trích.", 404)
            offset = ((row["ordinal"] - 1) // 200) * 200
        return service.detail(c, actor, document_id, version_id, offset)


@router.patch("/documents/{document_id}")
def change(document_id: UUID, body: DocumentChange, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.document(c, actor, document_id, write=True)
        return command(
            request,
            actor,
            c,
            "LIBRARY_CHANGE",
            {"id": str(document_id), **body.model_dump(mode="json")},
            lambda: service.change_document(c, actor, document_id, body),
        )


@router.get("/documents/{document_id}/versions/{version_id}/download")
def download(document_id: UUID, version_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        _, v = service.version(c, actor, document_id, version_id)
        from khtn.library import objects

        raw = objects.read(c, actor.tenant_id, v, request.app.state.settings)
    return Response(
        raw,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="source-{version_id}.{v["media_type"]}"',
            "X-Artifact-SHA256": v["sha256"],
        },
    )


@router.post("/documents/{document_id}/retry", status_code=202)
def retry(document_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        d = service.document(c, actor, document_id, write=True, lock=True)
        _, v = service.version(c, actor, document_id, d["current_version"])

        def apply():
            require(
                v["state"] in {"FAILED", "BLOCKED", "CANCELLED"},
                "RETRY_NOT_AVAILABLE",
                "Tài liệu chưa cần thử lại.",
                409,
            )
            service.quota(c, actor, "LIBRARY_EXTRACT")
            c.execute(
                "UPDATE library_versions SET state='QUEUED',error_code=NULL WHERE tenant_id=%s AND id=%s",
                (actor.tenant_id, v["id"]),
            )
            return jobs.enqueue(
                c,
                actor,
                None,
                "LIBRARY_EXTRACT",
                {"document_id": str(document_id), "version_id": str(v["id"])},
            )

        return command(request, actor, c, "LIBRARY_RETRY", {"id": str(document_id)}, apply)


@router.get("/teachers")
def teachers(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)
        return {
            "items": c.execute(
                "SELECT id,display_name FROM users WHERE tenant_id=%s AND active AND role IN ('teacher','lead') ORDER BY display_name",
                (actor.tenant_id,),
            ).fetchall()
        }


@router.get("/policy")
def policy(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)
        return {
            **service.policy(c, actor),
            "training_on_upload": False,
            "scanned_pdf": "OCR_REQUIRED",
            "max_file_mib": 25,
        }


@router.post("/search")
def search(body: Generate, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        ranked = service.search(c, actor, body.selections, body.settings.topic)
        return {
            "items": [{k: v for k, v in p.items() if k != "search_vector"} for p in ranked],
            "retrieval_version": "selected-postgresql-fts-v1",
            "support_verified": False,
        }


@router.post("/generations", status_code=202)
def generate(body: Generate, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.selected_passages(c, actor, body.selections)
        return command(
            request,
            actor,
            c,
            "LIBRARY_GENERATE",
            body.model_dump(mode="json"),
            lambda: questions.enqueue(c, actor, body, request.app.state.settings),
        )


@router.get("/jobs/{job_id}")
def job(job_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        j = questions.job_access(c, actor, job_id)
        return {
            **{
                k: j[k] for k in ["id", "kind", "state", "attempts", "error_code", "created_at", "updated_at"]
            },
            "metrics": j["metrics"],
            "result": j["payload"].get("result"),
        }


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        job_record = questions.job_access(c, actor, job_id)

        def apply():
            row = c.execute(
                "UPDATE durable_jobs SET state='CANCELLED',lease_token=NULL,lease_until=NULL WHERE tenant_id=%s AND id=%s "
                "AND state IN ('QUEUED','RUNNING','RETRY') RETURNING id",
                (actor.tenant_id, job_id),
            ).fetchone()
            require(row, "CANCEL_NOT_AVAILABLE", "Tác vụ đã kết thúc.", 409)
            if job_record["payload"].get("revalidate_question_id"):
                c.execute(
                    "UPDATE library_questions SET validation=%s WHERE tenant_id=%s AND id=%s AND revision=%s",
                    (
                        Jsonb({"supported": False, "reason": "REVALIDATION_CANCELLED"}),
                        actor.tenant_id,
                        UUID(job_record["payload"]["revalidate_question_id"]),
                        job_record["payload"]["expected_revision"],
                    ),
                )
            if job_record["kind"] == "LIBRARY_EXTRACT":
                c.execute(
                    "UPDATE library_versions SET state='CANCELLED' WHERE tenant_id=%s AND id=%s AND state!='DELETED'",
                    (actor.tenant_id, UUID(job_record["payload"]["version_id"])),
                )
            return {"id": str(job_id), "state": "CANCELLED"}

        return command(request, actor, c, "LIBRARY_CANCEL", {"id": str(job_id)}, apply)


@router.get("/questions")
def questions_list(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)
        ids = c.execute(
            "SELECT id FROM library_questions WHERE tenant_id=%s AND owner_id=%s ORDER BY created_at DESC LIMIT 100",
            (actor.tenant_id, actor.user_id),
        ).fetchall()
        # A revoked source must hide its derived content, not just the citation.
        result = []
        from khtn.domain.errors import DomainError

        for row in ids:
            try:
                result.append(questions.question(c, actor, row["id"]))
            except DomainError as exc:
                if exc.code not in {"NOT_FOUND", "SOURCE_UNAVAILABLE"}:
                    raise
        return {"items": result}


@router.get("/questions/{question_id}")
def question(question_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        return questions.question(c, actor, question_id)


@router.patch("/questions/{question_id}")
def revise_question(question_id: UUID, body: QuestionChange, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        questions.question(c, actor, question_id)
        return command(
            request,
            actor,
            c,
            "LIBRARY_QUESTION_EDIT",
            {"id": str(question_id), **body.model_dump(mode="json")},
            lambda: questions.revise(c, actor, question_id, body, request.app.state.settings),
        )


@router.post("/questions/{question_id}/decision")
def decision(question_id: UUID, body: Decision, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        questions.question(c, actor, question_id)
        return command(
            request,
            actor,
            c,
            "LIBRARY_QUESTION_DECISION",
            {"id": str(question_id), **body.model_dump(mode="json")},
            lambda: questions.decide(c, actor, question_id, body),
        )


@router.post("/questions/{question_id}/regenerate", status_code=202)
def regenerate(question_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        q = questions.question(c, actor, question_id)
        settings = {
            k: v
            for k, v in q["settings"].items()
            if k
            not in {"selections", "model_version", "prompt_version", "context_manifest", "provider_protocol"}
        }
        body = Generate(selections=q["settings"]["selections"], settings={**settings, "count": 1})
        return command(
            request,
            actor,
            c,
            "LIBRARY_REGENERATE",
            {"id": str(question_id), "revision": q["revision"]},
            lambda: questions.enqueue(c, actor, body, request.app.state.settings),
        )


@router.get("/presets")
def presets(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)
        return {
            "items": c.execute(
                "SELECT id,name,settings FROM library_presets WHERE tenant_id=%s AND owner_id=%s ORDER BY name",
                (actor.tenant_id, actor.user_id),
            ).fetchall()
        }


@router.post("/presets", status_code=201)
def preset(body: Preset, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        service.teacher(c, actor)

        def apply():
            pid = uuid4()
            c.execute(
                "INSERT INTO library_presets(tenant_id,id,owner_id,name,settings) VALUES(%s,%s,%s,%s,%s)",
                (actor.tenant_id, pid, actor.user_id, body.name, Jsonb(body.settings.model_dump())),
            )
            return {"id": str(pid)}

        return command(request, actor, c, "LIBRARY_PRESET", body.model_dump(mode="json"), apply)


@router.get("/usage")
def usage(request: Request):
    from khtn.domain.scope import active_user

    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        user = active_user(c, actor)
        own = user["role"] != "administrator"
        scope = " AND actor_id=%s" if own else ""
        params = (actor.tenant_id, actor.user_id) if own else (actor.tenant_id,)
        rows = c.execute(
            "SELECT state,kind,count(*) AS jobs,COALESCE(sum((metrics->>'input_tokens')::bigint),0) AS input_tokens, "
            "COALESCE(sum((metrics->>'output_tokens')::bigint),0) AS output_tokens, "
            "COALESCE(sum((metrics->>'reserved_tokens')::bigint),0) AS reserved_tokens, "
            "max(extract(epoch FROM (now()-created_at))) FILTER(WHERE state IN ('QUEUED','RETRY','RUNNING')) AS queue_age_seconds, "
            "percentile_cont(0.95) WITHIN GROUP (ORDER BY NULLIF(metrics->>'queue_wait_ms','')::float) "
            "FILTER (WHERE metrics ? 'queue_wait_ms') AS queue_wait_p95_ms, "
            "percentile_cont(0.95) WITHIN GROUP (ORDER BY (metrics->>'processing_ms')::float) AS processing_p95_ms "
            "FROM durable_jobs WHERE tenant_id=%s AND kind LIKE 'LIBRARY_%%'"
            + scope
            + " AND created_at>=(date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC') GROUP BY state,kind",
            params,
        ).fetchall()
        admission = c.execute(
            "SELECT CASE WHEN kind='LIBRARY_EXTRACT' THEN 'ingestion' ELSE 'generation' END AS workload, "
            "count(*) AS accepted_jobs FROM durable_jobs WHERE tenant_id=%s "
            "AND kind IN ('LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP') "
            "AND created_at>statement_timestamp()-interval '60 seconds'" + scope + " GROUP BY 1",
            params,
        ).fetchall()
        limits = service.policy(c, actor)
        object_scope = " AND d.owner_id=%s" if own else ""
        storage = c.execute(
            "SELECT count(*) AS originals, count(*) FILTER(WHERE o.content IS NOT NULL) AS staged_originals, "
            "count(*) FILTER(WHERE o.content IS NULL) AS remote_originals, COALESCE(sum(v.byte_size),0) AS bytes "
            "FROM library_objects o JOIN library_versions v ON v.tenant_id=o.tenant_id AND v.object_key=o.key "
            "JOIN library_documents d ON d.tenant_id=v.tenant_id AND d.id=v.document_id "
            "WHERE o.tenant_id=%s" + object_scope,
            params,
        ).fetchone()
        cleanup = c.execute(
            "SELECT o.state,count(*) AS originals,min(o.created_at) AS oldest_pending_at FROM library_object_cleanup o "
            "JOIN library_versions v ON v.tenant_id=o.tenant_id AND v.object_key=o.key "
            "JOIN library_documents d ON d.tenant_id=v.tenant_id AND d.id=v.document_id "
            "WHERE o.tenant_id=%s" + object_scope + " GROUP BY o.state",
            params,
        ).fetchall()
        from khtn.library.accounting import summary

        provider_accounting = summary(c, actor, own)
        prefix = "teacher" if own else "school"
        return {
            "scope": "teacher" if own else "school",
            "storage": storage,
            "object_cleanup": cleanup,
            "window": "UTC day",
            "admission": {
                "window_seconds": 60,
                "items": admission,
                "limits": {w: limits[f"{prefix}_{w}_per_minute"] for w in ("ingestion", "generation")},
            },
            "items": rows,
            "cost_formula": "input_tokens / 1000000 * configured input rate + output_tokens / 1000000 * configured output rate",
            "provider_cost_rates_configured": bool(request.app.state.settings.library_provider_rates),
            "provider_accounting": provider_accounting,
        }
