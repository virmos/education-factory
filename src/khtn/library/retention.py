"""Content-free deletion tombstones and repeatable purge/recovery operations."""

from datetime import datetime, timezone
from uuid import UUID
from psycopg.types.json import Jsonb

from khtn.domain.errors import require

LICENSE_BASES = frozenset({"ORIGINAL_WORK", "EXPRESS_LICENSE", "WRITTEN_PERMISSION"})
UNAUTHORIZED_BASES = frozenset({"PUBLIC_URL", "AI_APPROVAL", "SEARCH_RESULT", "MODEL_OUTPUT"})
AUDIT_FIELDS = ("event_id", "tenant_id", "document_id", "deleted_at", "reason_code")
PROMPT_ALLOWED = frozenset({"operation", "excerpt", "question", "answer", "topic", "level", "language"})
PROMPT_FORBIDDEN = frozenset(
    {"student_name", "student_id", "email", "phone", "answer_text", "display_name", "raw_child_answer"}
)


def _aware(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    require(isinstance(value, datetime) and value.tzinfo is not None,
            "RIGHTS_EVIDENCE_REQUIRED", "Hồ sơ quyền thiếu mốc thời gian hợp lệ.", 409)
    return value


def validate_rights(record):
    require(isinstance(record, dict), "RIGHTS_EVIDENCE_REQUIRED", "Thiếu hồ sơ quyền sử dụng.", 409)
    require(bool(record.get("source_id")) and isinstance(record.get("source_revision"), int)
            and record["source_revision"] > 0,
            "RIGHTS_EVIDENCE_REQUIRED", "Hồ sơ quyền phải gắn đúng nguồn và phiên bản.", 409)
    evidence = record.get("evidence_sha256", "")
    require(isinstance(evidence, str) and len(evidence) == 64
            and all(ch in "0123456789abcdef" for ch in evidence),
            "RIGHTS_EVIDENCE_REQUIRED", "Thiếu bằng chứng giấy phép nguồn.", 409)
    require(record.get("license_basis") in LICENSE_BASES | UNAUTHORIZED_BASES,
            "RIGHTS_LICENSE_REQUIRED", "Cơ sở giấy phép không được hỗ trợ.", 403)
    purposes = record.get("purposes")
    require(isinstance(purposes, dict) and bool(purposes),
            "RIGHTS_EVIDENCE_REQUIRED", "Hồ sơ quyền thiếu mục đích sử dụng.", 409)
    _aware(record.get("valid_until"))
    return record


def authorize_use(record, purpose, recipient, now=None):
    validate_rights(record)
    basis = record["license_basis"]
    require(basis not in UNAUTHORIZED_BASES, "RIGHTS_LICENSE_REQUIRED",
            "URL công khai hoặc phê duyệt AI không phải là giấy phép.", 403)
    require(isinstance(purpose, str) and isinstance(recipient, str) and bool(recipient),
            "PURPOSE_NOT_AUTHORIZED", "Mục đích hoặc người nhận không hợp lệ.", 403)
    allowed = record["purposes"].get(purpose)
    require(isinstance(allowed, list) and recipient in allowed, "PURPOSE_NOT_AUTHORIZED",
            "Mục đích và người nhận chưa được cho phép cho nguồn này.", 403)
    moment = now or datetime.now(timezone.utc)
    require(moment < _aware(record["valid_until"]), "RIGHTS_EXPIRED",
            "Quyền sử dụng nguồn đã hết hạn.", 410)
    return {
        "authorized": True,
        "source_id": record["source_id"],
        "source_revision": record["source_revision"],
        "purpose": purpose,
        "recipient": recipient,
        "license_basis": basis,
    }


def audit_projection(rows):
    return [{key: row[key] for key in AUDIT_FIELDS if key in row} for row in rows]


def minimize_prompt(payload):
    require(isinstance(payload, dict) and bool(payload), "PROMPT_FIELD_UNKNOWN",
            "Prompt rỗng hoặc sai định dạng.", 422)
    require(not (set(payload) & PROMPT_FORBIDDEN), "PROMPT_DATA_NOT_MINIMIZED",
            "Prompt chứa dữ liệu học sinh không cần thiết.", 422)
    require(set(payload) <= PROMPT_ALLOWED, "PROMPT_FIELD_UNKNOWN",
            "Prompt chứa trường không được hỗ trợ.", 422)
    return {key: payload[key] for key in sorted(payload)}


def purge(c, tenant_id, document_id):
    # Caller owns authorization/transaction. Recovery uses this same purge with
    # an operator connection while the restored database is isolated from traffic.
    c.execute(
        "SELECT id FROM library_documents WHERE tenant_id=%s AND id=%s FOR UPDATE", (tenant_id, document_id)
    )
    questions = c.execute(
        "SELECT id FROM library_questions WHERE tenant_id=%s AND citations @> %s FOR UPDATE",
        (tenant_id, Jsonb([{"document_id": str(document_id)}])),
    ).fetchall()
    reason = {"supported": False, "reason": "SOURCE_DELETED"}
    for question in questions:
        qid = question["id"]
        c.execute(
            "UPDATE library_questions SET content='{}',citations='[]',settings='{}',validation=%s,"
            "state='STALE',revision=revision+1,approved_by=NULL,approved_at=NULL,mapping_decision='PENDING' "
            "WHERE tenant_id=%s AND id=%s",
            (Jsonb(reason), tenant_id, qid),
        )
        c.execute(
            "DELETE FROM library_question_revisions WHERE tenant_id=%s AND question_id=%s", (tenant_id, qid)
        )
        c.execute(
            "UPDATE idempotency_records SET response=%s WHERE tenant_id=%s AND operation LIKE 'LIBRARY_%%' AND response->>'id'=%s",
            (Jsonb({"id": str(qid), "state": "STALE", "source_deleted": True}), tenant_id, str(qid)),
        )
    from khtn.library.objects import remove

    remove(c, tenant_id, document_id)
    c.execute(
        "DELETE FROM library_passages WHERE tenant_id=%s AND version_id IN (SELECT id FROM library_versions WHERE tenant_id=%s AND document_id=%s)",
        (tenant_id, tenant_id, document_id),
    )
    c.execute(
        "UPDATE library_versions SET state='DELETED' WHERE tenant_id=%s AND document_id=%s",
        (tenant_id, document_id),
    )
    c.execute(
        "UPDATE durable_jobs SET state='CANCELLED',lease_token=NULL,lease_until=NULL,payload='{}' WHERE tenant_id=%s AND kind LIKE 'LIBRARY_%%' "
        "AND (payload->>'document_id'=%s OR payload->'selections' @> %s)",
        (tenant_id, str(document_id), Jsonb([{"document_id": str(document_id)}])),
    )
    c.execute(
        "UPDATE library_documents SET state='DELETED',title='Deleted document',metadata='{}',visibility='PRIVATE',shared_with='{}',"
        "revision=revision+CASE WHEN state='DELETED' THEN 0 ELSE 1 END,updated_at=now() WHERE tenant_id=%s AND id=%s",
        (tenant_id, document_id),
    )
    c.execute(
        "INSERT INTO library_deletions(tenant_id,document_id) VALUES(%s,%s) ON CONFLICT DO NOTHING",
        (tenant_id, document_id),
    )
    return {"document_id": str(document_id), "questions_purged": len(questions)}


def require_operator(c):
    from khtn.domain.errors import require

    role = c.execute(
        "SELECT rolsuper OR rolbypassrls AS allowed FROM pg_roles WHERE rolname=current_user"
    ).fetchone()
    require(
        role and role["allowed"],
        "LEDGER_OPERATOR_REQUIRED",
        "Export/replay requires an operator role able to see every tenant.",
        403,
    )


def export_ledger(c):
    from datetime import datetime, timezone

    require_operator(c)
    instance = c.execute("SELECT instance_id FROM library_recovery_identity WHERE singleton").fetchone()[
        "instance_id"
    ]
    events = c.execute(
        "SELECT event_id,tenant_id,document_id,deleted_at FROM library_deletions ORDER BY event_id"
    ).fetchall()
    head_event_id = max((e["event_id"] for e in events), default=0)
    return {
        "format": "khtn-library-deletions-v2",
        "instance_id": str(instance),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "head_event_id": head_event_id,
        "event_count": len(events),
        "events": [
            {
                "event_id": e["event_id"],
                "tenant_id": str(e["tenant_id"]),
                "document_id": str(e["document_id"]),
                "deleted_at": e["deleted_at"].isoformat(),
            }
            for e in events
        ],
    }


def ledger_bytes(ledger):
    import json

    return (json.dumps(ledger, sort_keys=True, separators=(",", ":")) + "\n").encode()


def replay_ledger(c, raw, expected_sha256, expected_head_event_id=None):
    import hashlib
    import json
    from datetime import datetime
    from khtn.domain.errors import require

    require(
        hashlib.sha256(raw).hexdigest() == expected_sha256,
        "LEDGER_HASH_MISMATCH",
        "Deletion ledger does not match the trusted checkpoint.",
        409,
    )
    from khtn.domain.errors import DomainError

    require_operator(c)
    try:
        ledger = json.loads(raw)
        require(
            isinstance(ledger, dict) and isinstance(ledger.get("events"), list),
            "LEDGER_FORMAT",
            "Unsupported deletion ledger.",
            422,
        )
        format_version = ledger.get("format")
        is_v2 = format_version == "khtn-library-deletions-v2"
        require(
            set(ledger)
            == (
                {"format", "instance_id", "exported_at", "head_event_id", "event_count", "events"}
                if is_v2
                else {"format", "instance_id", "exported_at", "events"}
            )
            and format_version in {"khtn-library-deletions-v1", "khtn-library-deletions-v2"},
            "LEDGER_FORMAT",
            "Unsupported deletion ledger.",
            422,
        )
        require(
            datetime.fromisoformat(ledger["exported_at"]).tzinfo is not None,
            "LEDGER_FORMAT",
            "Ledger checkpoint requires a timezone.",
            422,
        )
        head_event_id = 0
        if is_v2:
            head_event_id = ledger["head_event_id"]
            require(
                type(head_event_id) is int
                and head_event_id >= 0
                and type(ledger["event_count"]) is int
                and ledger["event_count"] == len(ledger["events"]),
                "LEDGER_FORMAT",
                "Invalid deletion ledger head.",
                422,
            )
            require(
                type(expected_head_event_id) is int and expected_head_event_id == head_event_id,
                "LEDGER_FRESHNESS_REQUIRED",
                "Replay requires the separately trusted current ledger head.",
                409,
            )
        # Validate the entire ledger before the first mutation; callers commit once.
        events, seen, seen_event_ids = [], set(), set()
        for e in ledger["events"]:
            require(
                isinstance(e, dict)
                and set(e)
                == (
                    {"event_id", "tenant_id", "document_id", "deleted_at"}
                    if is_v2
                    else {"tenant_id", "document_id", "deleted_at"}
                ),
                "LEDGER_FORMAT",
                "Unexpected deletion fields.",
                422,
            )
            tenant, document = UUID(e["tenant_id"]), UUID(e["document_id"])
            timestamp = datetime.fromisoformat(e["deleted_at"])
            require(
                timestamp.tzinfo is not None and (tenant, document) not in seen,
                "LEDGER_FORMAT",
                "Invalid or duplicate deletion event.",
                422,
            )
            if is_v2:
                event_id = e["event_id"]
                require(
                    type(event_id) is int
                    and event_id > 0
                    and event_id <= head_event_id
                    and event_id not in seen_event_ids,
                    "LEDGER_FORMAT",
                    "Invalid or duplicate deletion event id.",
                    422,
                )
                seen_event_ids.add(event_id)
            else:
                event_id = None
            seen.add((tenant, document))
            events.append((event_id, tenant, document, timestamp))
        if is_v2:
            require(
                (max(seen_event_ids, default=0) == head_event_id),
                "LEDGER_FORMAT",
                "Deletion ledger head does not match its events.",
                422,
            )
    except (ValueError, TypeError, AttributeError) as exc:
        raise DomainError("LEDGER_FORMAT", "Malformed deletion ledger.", 422) from exc
    instance = c.execute("SELECT instance_id FROM library_recovery_identity WHERE singleton").fetchone()[
        "instance_id"
    ]
    require(
        str(instance) == ledger["instance_id"],
        "LEDGER_INSTANCE_MISMATCH",
        "Deletion ledger belongs to another installation.",
        409,
    )
    if is_v2:
        local_head = c.execute("SELECT COALESCE(max(event_id),0) AS head FROM library_deletions").fetchone()[
            "head"
        ]
        require(
            local_head <= head_event_id,
            "LEDGER_TARGET_AHEAD",
            "Restored target contains deletion events newer than the trusted ledger.",
            409,
        )
    # Read every potentially conflicting row before the first INSERT/purge. A
    # unique event id can otherwise be silently swallowed by ON CONFLICT when
    # it belongs to a different document, and a later conflict could leave an
    # earlier event applied in a caller-managed transaction.
    existing_by_document = {}
    existing_by_event = {}
    if events:
        existing_rows = c.execute(
            "SELECT tenant_id,document_id,event_id,deleted_at FROM library_deletions "
            "WHERE tenant_id=ANY(%s) AND document_id=ANY(%s)",
            ([tenant for _, tenant, _, _ in events], [document for _, _, document, _ in events]),
        ).fetchall()
        existing_by_document = {(row["tenant_id"], row["document_id"]): row for row in existing_rows}
        if is_v2:
            existing_by_event = {
                row["event_id"]: row
                for row in c.execute(
                    "SELECT tenant_id,document_id,event_id,deleted_at FROM library_deletions WHERE event_id=ANY(%s)",
                    ([event_id for event_id, _, _, _ in events],),
                ).fetchall()
            }
        for event_id, tenant, document, timestamp in events:
            existing_document = existing_by_document.get((tenant, document))
            if is_v2:
                existing_event = existing_by_event.get(event_id)
                require(
                    not existing_event
                    or (
                        existing_event["tenant_id"] == tenant
                        and existing_event["document_id"] == document
                        and existing_event["deleted_at"] == timestamp
                    ),
                    "LEDGER_EVENT_CONFLICT",
                    "Deletion event differs from the target ledger.",
                    409,
                )
                require(
                    not existing_document
                    or (
                        existing_document["event_id"] == event_id
                        and existing_document["deleted_at"] == timestamp
                    ),
                    "LEDGER_EVENT_CONFLICT",
                    "Deletion event differs from the target ledger.",
                    409,
                )
    for event_id, tenant, document, timestamp in events:
        if is_v2:
            c.execute(
                "INSERT INTO library_deletions(event_id,tenant_id,document_id,deleted_at) VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (event_id, tenant, document, timestamp),
            )
        else:
            c.execute(
                "INSERT INTO library_deletions(tenant_id,document_id,deleted_at) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING",
                (tenant, document, timestamp),
            )
        purge(c, tenant, document)
    if is_v2 and head_event_id:
        c.execute("SELECT setval('public.library_deletions_event_id_seq',%s,true)", (head_event_id,))
    return {"replayed_documents": len(events), "ledger_sha256": expected_sha256, "instance_id": str(instance)}
