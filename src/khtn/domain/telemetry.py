"""Content-free task telemetry and aggregate evaluation metrics.

The event contract deliberately excludes learner names, prose, source text and
raw identifiers.  It records matched scenario/session keys so later studies
can compute denominators without turning operational telemetry into a learner
profile.
"""
import math
import re
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from .errors import require


EVENT_TYPES = {
    "TASK_STARTED", "TASK_SAVED", "TASK_REVIEWED", "TASK_APPROVED", "TASK_ABANDONED",
    "SOURCE_PREPARED", "SOURCE_OPENED", "CORRECTION_RECORDED", "HANDOFF_ACCEPTED",
    "MISSING_FOLLOWUP", "EXPORT_RECONCILED", "VENDOR_RECONCILED",
}
OUTCOMES = {"SUCCESS", "FAILURE", "ABANDONED", "UNAVAILABLE", "PENDING"}
KEY_HASH = re.compile(r"^[0-9a-f]{64}$")
META_KEY = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


def _safe_metadata(value):
    require(isinstance(value, dict) and len(value) <= 20, "TELEMETRY_METADATA", "Thông tin đo lường không hợp lệ.", 422)
    safe = {}
    for key, item in value.items():
        require(isinstance(key, str) and META_KEY.fullmatch(key), "TELEMETRY_METADATA", "Tên trường đo lường không hợp lệ.", 422)
        require(not any(token in key.lower() for token in ("name", "text", "student", "email", "phone", "learner")),
                "TELEMETRY_METADATA", "Không ghi dữ liệu định danh vào đo lường.", 422)
        require(item is None or isinstance(item, (bool, int, float, str)), "TELEMETRY_METADATA", "Giá trị đo lường không hợp lệ.", 422)
        if isinstance(item, str):
            require(len(item) <= 80 and not any(token in item.lower() for token in ("name", "text", "student", "email", "phone")),
                    "TELEMETRY_METADATA", "Không ghi dữ liệu định danh vào đo lường.", 422)
        if isinstance(item, float):
            require(math.isfinite(item), "TELEMETRY_METADATA", "Giá trị đo lường không hữu hạn.", 422)
        safe[key] = item
    return safe


def record(c, actor, payload):
    require(payload["event_type"] in EVENT_TYPES, "TELEMETRY_EVENT", "Sự kiện đo lường chưa được hỗ trợ.", 422)
    require(payload["outcome"] in OUTCOMES, "TELEMETRY_OUTCOME", "Kết quả đo lường chưa được hỗ trợ.", 422)
    scenario = payload["scenario"]
    require(isinstance(scenario, str) and 1 <= len(scenario) <= 80 and "\n" not in scenario,
            "TELEMETRY_SCENARIO", "Kịch bản đo lường không hợp lệ.", 422)
    key_hash = payload.get("entity_key_hash")
    require(key_hash is None or (isinstance(key_hash, str) and KEY_HASH.fullmatch(key_hash)),
            "TELEMETRY_ENTITY", "Mã phạm vi đo lường không hợp lệ.", 422)
    active_ms, elapsed_ms = payload.get("active_ms"), payload.get("elapsed_ms")
    require(active_ms is None or type(active_ms) is int and 0 <= active_ms <= 28800000,
            "TELEMETRY_ACTIVE", "Thời gian làm việc không hợp lệ.", 422)
    require(elapsed_ms is None or type(elapsed_ms) is int and 0 <= elapsed_ms <= 86400000,
            "TELEMETRY_ELAPSED", "Thời gian trôi qua không hợp lệ.", 422)
    session_id = payload.get("session_id")
    require(isinstance(session_id, UUID), "TELEMETRY_SESSION", "Thiếu mã phiên đo lường.", 422)
    class_id = payload.get("class_id")
    if class_id is not None:
        from .scope import authorize_class
        authorize_class(c, actor, class_id, "read")
    metadata = _safe_metadata(payload.get("metadata", {}))
    event_id = uuid4()
    c.execute("""INSERT INTO product_events(tenant_id,id,actor_id,session_id,event_type,scenario,class_id,
      entity_key_hash,active_ms,elapsed_ms,outcome,metadata)
      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
      (actor.tenant_id, event_id, actor.user_id, session_id, payload["event_type"], scenario, class_id,
       key_hash, active_ms, elapsed_ms, payload["outcome"], Jsonb(metadata)))
    return {"id": str(event_id), "event_type": payload["event_type"], "scenario": scenario,
            "outcome": payload["outcome"], "session_id": str(session_id)}


def metrics(c, actor, scenario=None, class_id=None, allowed_class_ids=None):
    params = [actor.tenant_id]
    where = "tenant_id=%s"
    if class_id:
        where += " AND class_id=%s"
        params.append(class_id)
    elif allowed_class_ids is not None:
        require(bool(allowed_class_ids), "NOT_FOUND", "Không tìm thấy lớp trong phạm vi được phép.", 404)
        where += " AND (class_id IS NULL OR class_id=ANY(%s))"
        params.append(allowed_class_ids)
    if scenario:
        require(isinstance(scenario, str) and 1 <= len(scenario) <= 80 and "\n" not in scenario,
                "TELEMETRY_SCENARIO", "Kịch bản đo lường không hợp lệ.", 422)
        where += " AND scenario=%s"
        params.append(scenario)
    rows = c.execute(f"""SELECT event_type,outcome,count(*)::int AS count,
      count(DISTINCT session_id)::int AS sessions,
      count(*) FILTER(WHERE active_ms IS NOT NULL)::int AS timed_count,
      coalesce(sum(active_ms),0)::bigint AS active_ms,
      coalesce(sum(elapsed_ms),0)::bigint AS elapsed_ms
      FROM product_events WHERE {where} GROUP BY event_type,outcome ORDER BY event_type,outcome""", params).fetchall()
    totals = c.execute(f"""SELECT count(*)::int AS events,count(DISTINCT session_id)::int AS sessions,
      count(*) FILTER(WHERE outcome='SUCCESS')::int AS successful,
      count(*) FILTER(WHERE outcome='FAILURE')::int AS failed,
      count(*) FILTER(WHERE outcome='ABANDONED')::int AS abandoned,
      count(*) FILTER(WHERE active_ms IS NOT NULL)::int AS timed_events,
      coalesce(sum(active_ms),0)::bigint AS active_ms,
      coalesce(sum(elapsed_ms),0)::bigint AS elapsed_ms
      FROM product_events WHERE {where}""", params).fetchone()
    return {"scenario": scenario, "class_id": str(class_id) if class_id else None, "totals": totals, "by_event": rows,
            "metric_definition": {"active_ms": "sum of reported active labor milliseconds",
                                   "elapsed_ms": "sum of wall-clock milliseconds",
                                   "successful": "events explicitly marked SUCCESS",
                                   "denominator": "all recorded events, including failures and abandonment"}}
