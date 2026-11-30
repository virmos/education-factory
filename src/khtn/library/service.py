"""Tenant-scoped source library commands. All reads authorize before exposing content."""

import base64
import binascii
import hashlib
from pathlib import PurePath
from uuid import uuid4
from psycopg.types.json import Jsonb
from khtn.domain.errors import require
from khtn.domain.scope import active_user
from khtn.persistence import jobs


def teacher(c, actor):
    user = active_user(c, actor)
    require(
        user["role"] in {"teacher", "lead"}, "TEACHER_REQUIRED", "Chỉ giáo viên được sử dụng thư viện.", 403
    )
    return user


def policy(c, actor):
    return c.execute("SELECT * FROM library_policy WHERE tenant_id=%s", (actor.tenant_id,)).fetchone() or {
        "external_ai": False,
        "version": 0,
        "max_bytes": 10 * 1024**3,
        "daily_generation_limit": 100,
        "max_pending": 20,
        "daily_token_limit": 1000000,
        "school_ingestion_per_minute": 120,
        "teacher_ingestion_per_minute": 30,
        "school_generation_per_minute": 20,
        "teacher_generation_per_minute": 6,
    }


def visible_sql():
    return "(d.owner_id=%s OR d.visibility='SCHOOL' OR (d.visibility='TEACHERS' AND %s=ANY(d.shared_with)))"


def document(c, actor, document_id, *, write=False, lock=False):
    teacher(c, actor)
    row = c.execute(
        "SELECT d.* FROM library_documents d WHERE d.tenant_id=%s AND d.id=%s AND "
        + visible_sql()
        + (" FOR UPDATE" if lock else ""),
        (actor.tenant_id, document_id, actor.user_id, actor.user_id),
    ).fetchone()
    require(row and row["state"] != "DELETED", "NOT_FOUND", "Không tìm thấy tài liệu được phép xem.", 404)
    if write:
        require(row["owner_id"] == actor.user_id, "NOT_FOUND", "Chỉ chủ tài liệu được thay đổi.", 404)
    return row


def version(c, actor, document_id, version_id, *, active=False, lock=False):
    doc = document(c, actor, document_id, lock=lock)
    row = c.execute(
        "SELECT * FROM library_versions WHERE tenant_id=%s AND document_id=%s AND id=%s",
        (actor.tenant_id, document_id, version_id),
    ).fetchone()
    require(row, "NOT_FOUND", "Không tìm thấy phiên bản tài liệu.", 404)
    if active:
        require(
            doc["state"] == "ACTIVE" and doc["current_version"] == row["id"] and row["state"] == "READY",
            "SOURCE_UNAVAILABLE",
            "Chọn phiên bản hiện tại đã xử lý của tài liệu đang hoạt động.",
            409,
        )
    return doc, row


def quota(c, actor, kind):
    # Serialize tenant admission; no racing uploads can overspend a quota.
    c.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,915))", (str(actor.tenant_id),))
    p = policy(c, actor)
    workload = "ingestion" if kind == "LIBRARY_EXTRACT" else "generation"
    kinds = ["LIBRARY_EXTRACT"] if workload == "ingestion" else ["LIBRARY_GENERATE", "LIBRARY_MAP"]
    # Count all accepted jobs, including cancelled/failed ones. Replays do not
    # execute admission again; manual retries create and consume a new job.
    recent = c.execute(
        "SELECT count(*) AS school, count(*) FILTER(WHERE actor_id=%s) AS teacher "
        "FROM durable_jobs WHERE tenant_id=%s AND kind IN ('LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP') AND kind=ANY(%s) "
        "AND created_at>statement_timestamp()-interval '60 seconds'",
        (actor.user_id, actor.tenant_id, kinds),
    ).fetchone()
    require(
        recent["teacher"] < p[f"teacher_{workload}_per_minute"],
        "TEACHER_RATE_LIMIT",
        "Bạn đã đạt giới hạn tác vụ trong một phút. Chờ 60 giây rồi thử lại; vẫn có thể xem tài liệu và câu hỏi.",
        429,
    )
    require(
        recent["school"] < p[f"school_{workload}_per_minute"],
        "SCHOOL_RATE_LIMIT",
        "Trường đã đạt giới hạn tác vụ trong một phút. Chờ 60 giây rồi thử lại; vẫn có thể xem tài liệu và câu hỏi.",
        429,
    )
    pending = c.execute(
        "SELECT count(*) AS n FROM durable_jobs WHERE tenant_id=%s AND kind LIKE 'LIBRARY_%%' "
        "AND state IN ('QUEUED','RUNNING','RETRY')",
        (actor.tenant_id,),
    ).fetchone()["n"]
    require(
        pending < p["max_pending"], "LIBRARY_BUSY", "Hàng đợi của trường đã đầy. Vui lòng thử lại sau.", 503
    )
    if kind != "LIBRARY_EXTRACT":
        count = c.execute(
            "SELECT count(*) AS n FROM durable_jobs WHERE tenant_id=%s AND kind IN "
            "('LIBRARY_GENERATE','LIBRARY_MAP') AND created_at>=(date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC')",
            (actor.tenant_id,),
        ).fetchone()["n"]
        require(
            count < p["daily_generation_limit"], "DAILY_QUOTA", "Đã đạt giới hạn tạo câu hỏi trong ngày.", 429
        )
    return p


def upload(c, actor, body, settings=None):
    teacher(c, actor)
    try:
        raw = base64.b64decode(body.content_base64, validate=True)
    except (ValueError, binascii.Error):
        require(False, "INVALID_BASE64", "Tệp tải lên không hợp lệ.")
    require(0 < len(raw) <= 25 * 1024**2, "FILE_TOO_LARGE", "Tệp phải nhỏ hơn hoặc bằng 25 MiB.", 413)
    extension = PurePath(body.filename).suffix.lower().lstrip(".")
    require(extension in {"pdf", "docx", "txt"}, "UNSUPPORTED_FILE_TYPE", "Chỉ hỗ trợ PDF, DOCX và TXT.", 415)
    require(
        (extension != "pdf" or raw.startswith(b"%PDF-"))
        and (extension != "docx" or raw.startswith(b"PK\x03\x04")),
        "FILE_SIGNATURE",
        "Nội dung không khớp loại tệp.",
        415,
    )
    p = quota(c, actor, "LIBRARY_EXTRACT")
    used = c.execute(
        "SELECT COALESCE(sum(byte_size),0) AS n FROM library_versions WHERE tenant_id=%s AND state!='DELETED'",
        (actor.tenant_id,),
    ).fetchone()["n"]
    require(used + len(raw) <= p["max_bytes"], "STORAGE_QUOTA", "Trường đã đạt giới hạn lưu trữ.", 429)
    digest = hashlib.sha256(raw).hexdigest()
    if body.replace_document_id:
        doc = document(c, actor, body.replace_document_id, write=True, lock=True)
        require(
            doc["revision"] == body.expected_revision,
            "REVISION_CONFLICT",
            "Tài liệu đã thay đổi; hãy tải lại.",
            409,
        )
        previous = c.execute(
            "SELECT number,sha256 FROM library_versions WHERE tenant_id=%s AND id=%s",
            (actor.tenant_id, doc["current_version"]),
        ).fetchone()
        require(previous["sha256"] != digest, "DUPLICATE_UPLOAD", "Nội dung trùng phiên bản hiện tại.", 409)
        doc_id, number = doc["id"], previous["number"] + 1
    else:
        duplicate = c.execute(
            "SELECT d.id FROM library_documents d JOIN library_versions v ON "
            "v.tenant_id=d.tenant_id AND v.id=d.current_version WHERE d.tenant_id=%s "
            "AND d.owner_id=%s AND d.state!='DELETED' AND v.sha256=%s",
            (actor.tenant_id, actor.user_id, digest),
        ).fetchone()
        require(not duplicate, "DUPLICATE_UPLOAD", "Tài liệu này đã có trong thư viện của bạn.", 409)
        doc_id, number = uuid4(), 1
    version_id = uuid4()
    if not body.replace_document_id:
        c.execute(
            "INSERT INTO library_documents(tenant_id,id,owner_id,title,metadata,current_version) VALUES(%s,%s,%s,%s,%s,%s)",
            (
                actor.tenant_id,
                doc_id,
                actor.user_id,
                body.title,
                Jsonb(body.metadata.model_dump()),
                version_id,
            ),
        )
    else:
        c.execute(
            "UPDATE library_documents SET current_version=%s,revision=revision+1,updated_at=now() WHERE tenant_id=%s AND id=%s",
            (version_id, actor.tenant_id, doc_id),
        )
        invalidate(c, actor, doc_id)
    key = f"{doc_id}/{version_id}/{digest}"
    from khtn.library import objects

    objects.stage(c, actor.tenant_id, key, raw, settings)
    c.execute(
        "INSERT INTO library_versions(tenant_id,id,document_id,number,filename,media_type,sha256,byte_size,object_key) "
        "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (actor.tenant_id, version_id, doc_id, number, body.filename, extension, digest, len(raw), key),
    )
    job = jobs.enqueue(
        c, actor, None, "LIBRARY_EXTRACT", {"document_id": str(doc_id), "version_id": str(version_id)}
    )
    return {"id": str(doc_id), "version_id": str(version_id), "job_id": job["id"], "state": "QUEUED"}


def list_documents(c, actor, query="", include_archived=False):
    teacher(c, actor)
    return c.execute(
        "SELECT d.*,v.number,v.state AS processing_state,v.error_code,v.byte_size,v.passage_count,v.page_count "
        "FROM library_documents d JOIN library_versions v ON v.tenant_id=d.tenant_id AND v.id=d.current_version "
        "WHERE d.tenant_id=%s AND " + visible_sql() + " AND d.state=ANY(%s) "
        "AND (d.title ILIKE %s OR d.metadata::text ILIKE %s) ORDER BY d.updated_at DESC,d.id LIMIT 200",
        (
            actor.tenant_id,
            actor.user_id,
            actor.user_id,
            ["ACTIVE", "ARCHIVED"] if include_archived else ["ACTIVE"],
            "%" + query + "%",
            "%" + query + "%",
        ),
    ).fetchall()


def detail(c, actor, document_id, version_id=None, offset=0):
    doc = document(c, actor, document_id)
    _, v = version(c, actor, document_id, version_id or doc["current_version"])
    passages = c.execute(
        "SELECT id,ordinal,location,text,sha256 FROM library_passages WHERE tenant_id=%s AND version_id=%s "
        "ORDER BY ordinal LIMIT 200 OFFSET %s",
        (actor.tenant_id, v["id"], offset),
    ).fetchall()
    versions = c.execute(
        "SELECT id,number,sha256,state,created_at FROM library_versions WHERE tenant_id=%s AND document_id=%s "
        "ORDER BY number DESC",
        (actor.tenant_id, document_id),
    ).fetchall()
    return {
        "document": doc,
        "version": {k: val for k, val in v.items() if k != "object_key"},
        "versions": versions,
        "passages": passages,
        "next_offset": offset + len(passages) if offset + len(passages) < (v["passage_count"] or 0) else None,
    }


def invalidate(c, actor, document_id, delete=False):
    # Citations preserve exact historical IDs. Never retarget them to replacement text.
    linked = c.execute(
        "SELECT id FROM library_questions WHERE tenant_id=%s AND citations @> %s FOR UPDATE",
        (actor.tenant_id, Jsonb([{"document_id": str(document_id)}])),
    ).fetchall()
    for q in linked:
        c.execute(
            "UPDATE library_questions SET state='STALE',revision=revision+1,approved_by=NULL,approved_at=NULL "
            "WHERE tenant_id=%s AND id=%s",
            (actor.tenant_id, q["id"]),
        )
        if delete:
            c.execute(
                "UPDATE library_questions SET content='{}',citations='[]',settings='{}',validation=%s "
                "WHERE tenant_id=%s AND id=%s",
                (Jsonb({"supported": False, "reason": "SOURCE_DELETED"}), actor.tenant_id, q["id"]),
            )
            c.execute(
                "DELETE FROM library_question_revisions WHERE tenant_id=%s AND question_id=%s",
                (actor.tenant_id, q["id"]),
            )


def change_document(c, actor, document_id, body):
    d = document(c, actor, document_id, write=True, lock=True)
    require(
        d["revision"] == body.expected_revision,
        "REVISION_CONFLICT",
        "Tài liệu đã thay đổi; hãy tải lại.",
        409,
    )
    for user in body.shared_with:
        require(
            c.execute(
                "SELECT 1 FROM users WHERE tenant_id=%s AND id=%s AND active AND role IN ('teacher','lead')",
                (actor.tenant_id, user),
            ).fetchone(),
            "INVALID_RECIPIENT",
            "Người nhận phải là giáo viên cùng trường.",
        )
    if body.state != "DELETED":
        invalidate(c, actor, document_id)
    c.execute(
        "UPDATE library_documents SET title=%s,metadata=%s,visibility=%s,shared_with=%s,state=%s,revision=revision+1,"
        "updated_at=now() WHERE tenant_id=%s AND id=%s",
        (
            body.title,
            Jsonb(body.metadata.model_dump()),
            body.visibility,
            body.shared_with,
            body.state,
            actor.tenant_id,
            document_id,
        ),
    )
    if body.state == "DELETED":
        from khtn.library.retention import purge

        purge(c, actor.tenant_id, document_id)
    return {"id": str(document_id), "revision": d["revision"] + 1, "state": body.state}


def selected_passages(c, actor, selections, lock=False):
    result = []
    for selection in sorted(selections, key=lambda s: str(s.document_id)):
        d, v = version(c, actor, selection.document_id, selection.version_id, active=True, lock=lock)
        rows = c.execute(
            "SELECT * FROM library_passages WHERE tenant_id=%s AND version_id=%s ORDER BY ordinal",
            (actor.tenant_id, v["id"]),
        ).fetchall()
        chosen = []
        for row in rows:
            location = row["location"]
            if selection.page_start:
                page = location.get("pdf_page")
                if page is None or not selection.page_start <= page <= (
                    selection.page_end or selection.page_start
                ):
                    continue
            if selection.section and selection.section != location.get(
                "section", d["metadata"].get("chapter", "")
            ):
                continue
            if selection.passage_ids and row["id"] not in selection.passage_ids:
                continue
            chosen.append(
                {
                    **row,
                    "document_id": d["id"],
                    "document_title": d["title"],
                    "document_revision": d["revision"],
                    "version_number": v["number"],
                }
            )
        require(
            chosen,
            "EMPTY_SELECTION",
            "Phạm vi đã chọn không có đoạn văn bản; kiểm tra trang hoặc chương.",
            422,
        )
        result.extend(chosen)
    unique = {str(r["id"]): r for r in result}
    require(len(unique) <= 5000, "SELECTION_TOO_LARGE", "Chọn ít tài liệu hoặc phạm vi nhỏ hơn.", 413)
    return list(unique.values())


def search(c, actor, selections, query):
    """Rank in the scoped database index; do not transfer every passage to Python."""
    results = []
    for selection in sorted(selections, key=lambda s: str(s.document_id)):
        d, v = version(c, actor, selection.document_id, selection.version_id, active=True)
        clauses = ["p.tenant_id=%s", "p.version_id=%s"]
        params = [actor.tenant_id, v["id"]]
        if selection.page_start:
            clauses.append("(p.location->>'pdf_page')::int BETWEEN %s AND %s")
            params.extend([selection.page_start, selection.page_end or selection.page_start])
        if selection.section:
            clauses.append("COALESCE(p.location->>'section',%s)=%s")
            params.extend([d["metadata"].get("chapter", ""), selection.section])
        if selection.passage_ids:
            clauses.append("p.id=ANY(%s)")
            params.append(selection.passage_ids)
        where = " AND ".join(clauses)
        require(
            c.execute("SELECT 1 FROM library_passages p WHERE " + where + " LIMIT 1", params).fetchone(),
            "EMPTY_SELECTION",
            "Phạm vi đã chọn không có đoạn văn bản.",
            422,
        )
        rows = c.execute(
            "SELECT p.id,p.version_id,p.ordinal,p.location,p.text,p.sha256, "
            "ts_rank_cd(p.search_vector,plainto_tsquery('simple',%s)) AS rank "
            "FROM library_passages p WHERE "
            + where
            + " AND p.search_vector @@ plainto_tsquery('simple',%s) ORDER BY rank DESC,p.ordinal LIMIT 20",
            [query, *params, query],
        ).fetchall()
        results.extend(
            {
                **r,
                "document_id": d["id"],
                "document_title": d["title"],
                "document_revision": d["revision"],
                "version_number": v["number"],
            }
            for r in rows
        )
    unique = {str(r["id"]): r for r in results}
    return sorted(unique.values(), key=lambda r: (-r["rank"], r["ordinal"], str(r["id"])))[:20]
