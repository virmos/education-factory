from __future__ import annotations

import hashlib
import json
from datetime import datetime
from uuid import uuid4

from psycopg.types.json import Jsonb

from khtn.domain.assessment_common import as_uuid
from khtn.domain.errors import require
from khtn.domain.scope import active_user

ELIGIBLE_ROLES = {"teacher", "lead", "administrator"}
REVIEWER = "REVIEWER"
ADJUDICATOR = "ADJUDICATOR"
ASSIGNED = "ASSIGNED"
REVOKED = "REVOKED"
OPEN = "OPEN"
BLIND_COMMITTED = "BLIND_COMMITTED"
REVEALED = "REVEALED"
ADJUDICATED = "ADJUDICATED"
WITHDRAWN = "WITHDRAWN"
CORRECTION = "CORRECTION"
DISCLOSED_STATUSES = {REVEALED, ADJUDICATED}
DATA_STEWARD_ROLES = {"lead", "administrator"}


def _digest(value) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _require_class_member(c, principal, class_id):
    user = active_user(c, principal)
    require(user["role"] in ELIGIBLE_ROLES, "REVIEWER_NOT_AUTHORIZED",
            "Tài khoản không có quyền duyệt nhãn.", 403)
    row = c.execute(
        """SELECT 1 FROM memberships WHERE tenant_id=%s AND user_id=%s AND class_id=%s
           AND revoked_at IS NULL AND starts_at<=now() AND now()<ends_at""",
        (principal.tenant_id, principal.user_id, as_uuid(class_id))).fetchone()
    require(row is not None, "NOT_FOUND", "Không tìm thấy lớp trong phạm vi được phép.", 404)
    return user


def _load_round(c, principal, round_id, lock=False):
    row = c.execute("SELECT * FROM data_review_rounds WHERE tenant_id=%s AND id=%s"
                    + (" FOR UPDATE" if lock else ""),
                    (principal.tenant_id, as_uuid(round_id))).fetchone()
    require(row is not None, "DATA_REVIEW_NOT_FOUND", "Không tìm thấy đợt duyệt nhãn.", 404)
    return row


def _load_item(c, round, item_id):
    row = c.execute("SELECT * FROM data_review_items WHERE tenant_id=%s AND round_id=%s AND id=%s",
                    (round["tenant_id"], round["id"], as_uuid(item_id))).fetchone()
    require(row is not None, "DATA_REVIEW_ITEM_NOT_FOUND", "Không tìm thấy mục cần duyệt.", 404)
    return row


def _reviewer_assignment(c, principal, item):
    row = c.execute(
        """SELECT * FROM data_review_assignments WHERE tenant_id=%s AND item_id=%s
           AND reviewer_id=%s AND role=%s""",
        (principal.tenant_id, item["id"], principal.user_id, REVIEWER)).fetchone()
    require(row is not None and row["status"] == ASSIGNED, "REVIEWER_NOT_ASSIGNED",
            "Tài khoản không được phân duyệt mục này.", 403)
    return row


def _require_reviewer(c, principal, round, item):
    assignment = _reviewer_assignment(c, principal, item)
    require(item["author_id"] != principal.user_id, "REVIEWER_AUTHOR_CONFLICT",
            "Người tạo mục không được tự duyệt nhãn.", 403)
    _require_class_member(c, principal, round["class_id"])
    return assignment


def _require_participant(c, principal, round):
    _require_class_member(c, principal, round["class_id"])
    row = c.execute(
        """SELECT 1 FROM data_review_assignments WHERE tenant_id=%s AND round_id=%s
           AND reviewer_id=%s AND status=%s""",
        (principal.tenant_id, round["id"], principal.user_id, ASSIGNED)).fetchone()
    require(row is not None, "REVIEWER_NOT_ASSIGNED", "Tài khoản không tham gia đợt duyệt này.", 403)


def _require_active(round):
    require(round["status"] != WITHDRAWN, "DATA_REVIEW_WITHDRAWN",
            "Đợt duyệt đã bị thu hồi và không còn hiệu lực.", 409)


def _vote_view(row):
    return {"vote_id": str(row["id"]), "reviewer_id": str(row["reviewer_id"]),
            "revision": row["revision"], "label": row["label"], "sealed": row["sealed"],
            "committed_at": _iso(row["committed_at"])}


def _item_view(c, principal, round, item, disclosed):
    draft = c.execute("SELECT * FROM data_review_drafts WHERE tenant_id=%s AND item_id=%s AND reviewer_id=%s",
                      (round["tenant_id"], item["id"], principal.user_id)).fetchone()
    own = c.execute("SELECT * FROM data_review_votes WHERE tenant_id=%s AND item_id=%s AND reviewer_id=%s",
                    (round["tenant_id"], item["id"], principal.user_id)).fetchone()
    view = {"id": str(item["id"]), "index": item["item_index"], "content": item["content"],
            "author_id": str(item["author_id"]),
            "draft": ({"revision": draft["revision"], "label": draft["label"]} if draft else None),
            "own_vote": (_vote_view(own) if own else None)}
    if disclosed:
        votes = c.execute(
            "SELECT * FROM data_review_votes WHERE tenant_id=%s AND item_id=%s ORDER BY committed_at,id",
            (round["tenant_id"], item["id"])).fetchall()
        revision = c.execute(
            "SELECT * FROM data_review_label_revisions WHERE tenant_id=%s AND item_id=%s "
            "ORDER BY revision DESC LIMIT 1", (round["tenant_id"], item["id"])).fetchone()
        view["model_label"] = item["model_label"]
        view["model_revision"] = item["model_revision"]
        view["other_votes"] = [_vote_view(row) for row in votes if row["reviewer_id"] != principal.user_id]
        view["all_votes"] = [_vote_view(row) for row in votes]
        view["label_revision"] = ({"revision": revision["revision"], "label": revision["label"],
                                   "source": revision["source"]} if revision else None)
    return view


def _round_view(row):
    return {"id": str(row["id"]), "class_id": str(row["class_id"]), "title": row["title"],
            "status": row["status"], "revision": row["revision"], "created_at": _iso(row["created_at"])}


def _validated_user_ids(c, principal, ids, *, label):
    resolved = []
    for value in ids:
        user_id = as_uuid(value)
        row = c.execute("SELECT 1 FROM users WHERE tenant_id=%s AND id=%s AND active",
                        (principal.tenant_id, user_id)).fetchone()
        require(row is not None, "DATA_REVIEW_ASSIGNEE", f"{label} không hợp lệ.", 422)
        resolved.append(user_id)
    return resolved


def create_round(c, principal, body):
    _require_class_member(c, principal, body["class_id"])
    title = body.get("title")
    require(isinstance(title, str) and len(title.strip()) >= 3, "DATA_REVIEW_TITLE",
            "Tiêu đề đợt duyệt không hợp lệ.", 422)
    raw_items = body.get("items")
    require(isinstance(raw_items, list) and raw_items, "DATA_REVIEW_ITEMS",
            "Đợt duyệt cần ít nhất một mục.", 422)
    reviewer_ids = list(dict.fromkeys(_validated_user_ids(c, principal, body.get("reviewer_ids") or [],
                                                          label="Người duyệt")))
    adjudicator_ids = list(dict.fromkeys(_validated_user_ids(c, principal, body.get("adjudicator_ids") or [],
                                                             label="Người phân xử")))
    require(len(reviewer_ids) >= 2, "DATA_REVIEW_REVIEWERS", "Cần ít nhất hai người duyệt độc lập.", 422)
    require(bool(adjudicator_ids), "DATA_REVIEW_ADJUDICATOR", "Cần ít nhất một người phân xử.", 422)
    require(not set(reviewer_ids) & set(adjudicator_ids), "ADJUDICATOR_NOT_INDEPENDENT",
            "Người phân xử phải độc lập với người duyệt.", 422)
    for reviewer_id in reviewer_ids + adjudicator_ids:
        member = c.execute(
            """SELECT 1 FROM memberships WHERE tenant_id=%s AND user_id=%s AND class_id=%s
               AND revoked_at IS NULL AND starts_at<=now() AND now()<ends_at""",
            (principal.tenant_id, reviewer_id, as_uuid(body["class_id"]))).fetchone()
        require(member is not None, "DATA_REVIEW_ASSIGNEE", "Người được phân không thuộc lớp.", 422)
    normalised = []
    for position, item in enumerate(raw_items, start=1):
        content = item.get("content")
        require(isinstance(content, dict) and isinstance(content.get("question"), str)
                and content["question"].strip() and isinstance(content.get("answer"), str),
                "DATA_REVIEW_CONTENT", "Nội dung mục duyệt không hợp lệ.", 422)
        model_label = item.get("model_label")
        require(isinstance(model_label, dict) and model_label, "DATA_REVIEW_MODEL_LABEL",
                "Nhãn gợi ý của mô hình không hợp lệ.", 422)
        author_id = as_uuid(item.get("author_id"))
        author = c.execute("SELECT 1 FROM users WHERE tenant_id=%s AND id=%s AND active",
                           (principal.tenant_id, author_id)).fetchone()
        require(author is not None, "DATA_REVIEW_AUTHOR", "Tác giả mục duyệt không hợp lệ.", 422)
        require(author_id not in reviewer_ids, "REVIEWER_AUTHOR_CONFLICT",
                "Người tạo mục không được tự duyệt nhãn.", 403)
        require(author_id not in adjudicator_ids, "ADJUDICATOR_AUTHOR_CONFLICT",
                "Người tạo mục không được phân xử nhãn của mình.", 403)
        normalised.append({"index": position, "content": {"question": content["question"],
                                                          "answer": content["answer"]},
                           "author_id": author_id, "model_label": model_label})
    payload = {"class_id": str(as_uuid(body["class_id"])), "title": title.strip(),
               "reviewer_ids": [str(value) for value in reviewer_ids],
               "adjudicator_ids": [str(value) for value in adjudicator_ids],
               "items": [{"index": item["index"], "content": item["content"],
                          "author_id": str(item["author_id"]), "model_label": item["model_label"]}
                         for item in normalised]}
    round_id = uuid4()
    round_row = c.execute(
        """INSERT INTO data_review_rounds(tenant_id,id,actor_id,class_id,title,status,idempotency_key,payload_hash)
           VALUES(%s,%s,%s,%s,%s,'OPEN',%s,%s) RETURNING *""",
        (principal.tenant_id, round_id, principal.user_id, as_uuid(body["class_id"]), title.strip(),
         body["idempotency_key"], _digest(payload))).fetchone()
    for item in normalised:
        item_id = uuid4()
        c.execute(
            """INSERT INTO data_review_items(tenant_id,id,round_id,item_index,content,author_id,model_label)
               VALUES(%s,%s,%s,%s,%s,%s,%s)""",
            (principal.tenant_id, item_id, round_id, item["index"], Jsonb(item["content"]),
             item["author_id"], Jsonb(item["model_label"])))
        for reviewer_id in reviewer_ids:
            c.execute(
                """INSERT INTO data_review_assignments(tenant_id,id,round_id,item_id,reviewer_id,role,status,assigned_by)
                   VALUES(%s,%s,%s,%s,%s,'REVIEWER','ASSIGNED',%s)""",
                (principal.tenant_id, uuid4(), round_id, item_id, reviewer_id, principal.user_id))
        for adjudicator_id in adjudicator_ids:
            c.execute(
                """INSERT INTO data_review_assignments(tenant_id,id,round_id,item_id,reviewer_id,role,status,assigned_by)
                   VALUES(%s,%s,%s,%s,%s,'ADJUDICATOR','ASSIGNED',%s)""",
                (principal.tenant_id, uuid4(), round_id, item_id, adjudicator_id, principal.user_id))
    return {"round": _round_view(round_row), "item_count": len(normalised),
            "reviewer_ids": [str(value) for value in reviewer_ids],
            "adjudicator_ids": [str(value) for value in adjudicator_ids]}


def list_rounds(c, principal, *, page=1, page_size=50):
    _ = active_user(c, principal)
    rows = c.execute(
        """SELECT r.* FROM data_review_rounds r WHERE r.tenant_id=%s
           AND EXISTS (SELECT 1 FROM data_review_assignments a WHERE a.tenant_id=r.tenant_id
             AND a.round_id=r.id AND a.reviewer_id=%s AND a.status=%s)
           ORDER BY r.created_at DESC, r.id LIMIT %s OFFSET %s""",
        (principal.tenant_id, principal.user_id, ASSIGNED, page_size, (page - 1) * page_size)).fetchall()
    total = c.execute(
        """SELECT count(*) AS total FROM data_review_rounds r WHERE r.tenant_id=%s
           AND EXISTS (SELECT 1 FROM data_review_assignments a WHERE a.tenant_id=r.tenant_id
             AND a.round_id=r.id AND a.reviewer_id=%s AND a.status=%s)""",
        (principal.tenant_id, principal.user_id, ASSIGNED)).fetchone()["total"]
    return {"rounds": [_round_view(row) for row in rows], "total": total,
            "page": page, "page_size": page_size}


def list_items(c, principal, round_id, *, page=1, page_size=50):
    round = _load_round(c, principal, round_id)
    _require_active(round)
    _require_participant(c, principal, round)
    rows = c.execute(
        """SELECT i.* FROM data_review_items i JOIN data_review_assignments a
           ON a.tenant_id=i.tenant_id AND a.item_id=i.id
           WHERE i.tenant_id=%s AND i.round_id=%s AND a.reviewer_id=%s AND a.status=%s
           ORDER BY i.item_index, i.id LIMIT %s OFFSET %s""",
        (principal.tenant_id, round["id"], principal.user_id, ASSIGNED,
         page_size, (page - 1) * page_size)).fetchall()
    total = c.execute(
        """SELECT count(*) AS total FROM data_review_items i JOIN data_review_assignments a
           ON a.tenant_id=i.tenant_id AND a.item_id=i.id
           WHERE i.tenant_id=%s AND i.round_id=%s AND a.reviewer_id=%s AND a.status=%s""",
        (principal.tenant_id, round["id"], principal.user_id, ASSIGNED)).fetchone()["total"]
    disclosed = round["status"] in DISCLOSED_STATUSES
    return {"round": _round_view(round), "items": [_item_view(c, principal, round, item, disclosed)
                                                   for item in rows],
            "total": total, "page": page, "page_size": page_size,
            "phase": ("REVEALED" if disclosed else "BLIND")}


def save_draft(c, principal, round_id, body):
    round = _load_round(c, principal, round_id)
    _require_active(round)
    require(round["status"] in (OPEN, BLIND_COMMITTED), "DATA_REVIEW_PHASE",
            "Đợt duyệt đã công bố; không thể lưu nháp.", 409)
    item = _load_item(c, round, body["item_id"])
    _require_reviewer(c, principal, round, item)
    require(isinstance(body.get("label"), dict) and body["label"], "DATA_REVIEW_LABEL",
            "Nhãn nháp không hợp lệ.", 422)
    expected = body.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0,
            "DATA_REVIEW_REVISION", "Số bản nháp không hợp lệ.", 422)
    draft = c.execute("SELECT * FROM data_review_drafts WHERE tenant_id=%s AND item_id=%s AND reviewer_id=%s",
                      (round["tenant_id"], item["id"], principal.user_id)).fetchone()
    current = draft["revision"] if draft else 0
    require(expected == current, "DATA_REVIEW_REVISION_CONFLICT",
            "Bản nháp đã thay đổi; hãy tải lại.", 409)
    if draft is None:
        row = c.execute(
            """INSERT INTO data_review_drafts(tenant_id,id,item_id,reviewer_id,label,revision)
               VALUES(%s,%s,%s,%s,%s,1) RETURNING *""",
            (principal.tenant_id, uuid4(), item["id"], principal.user_id,
             Jsonb(body["label"]))).fetchone()
    else:
        row = c.execute(
            """UPDATE data_review_drafts SET label=%s,revision=revision+1,updated_at=now()
               WHERE tenant_id=%s AND id=%s RETURNING *""",
            (Jsonb(body["label"]), principal.tenant_id, draft["id"])).fetchone()
    return {"item_id": str(item["id"]), "revision": row["revision"], "saved": True,
            "sealed_disclosed": False}


def _item_vote_count(c, round, item):
    return c.execute("SELECT count(*) AS total FROM data_review_votes WHERE tenant_id=%s AND item_id=%s",
                     (round["tenant_id"], item["id"])).fetchone()["total"]


def commit(c, principal, round_id, body):
    round = _load_round(c, principal, round_id, lock=True)
    _require_active(round)
    require(round["status"] in (OPEN, BLIND_COMMITTED), "DATA_REVIEW_PHASE",
            "Đợt duyệt đã công bố; không thể cam kết thêm.", 409)
    item = _load_item(c, round, body["item_id"])
    _require_reviewer(c, principal, round, item)
    require(isinstance(body.get("label"), dict) and body["label"], "DATA_REVIEW_LABEL",
            "Nhãn cam kết không hợp lệ.", 422)
    expected = body.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0,
            "DATA_REVIEW_REVISION", "Số bản nháp không hợp lệ.", 422)
    existing = c.execute("SELECT * FROM data_review_votes WHERE tenant_id=%s AND item_id=%s AND reviewer_id=%s",
                         (round["tenant_id"], item["id"], principal.user_id)).fetchone()
    if existing is not None:
        return _vote_view(existing)
    draft = c.execute("SELECT * FROM data_review_drafts WHERE tenant_id=%s AND item_id=%s AND reviewer_id=%s",
                      (round["tenant_id"], item["id"], principal.user_id)).fetchone()
    current = draft["revision"] if draft else 0
    require(expected == current, "DATA_REVIEW_REVISION_CONFLICT",
            "Bản nháp đã thay đổi; hãy tải lại.", 409)
    row = c.execute(
        """INSERT INTO data_review_votes(tenant_id,id,item_id,reviewer_id,revision,label,sealed,committed_at)
           VALUES(%s,%s,%s,%s,%s,%s,true,now()) RETURNING *""",
        (principal.tenant_id, uuid4(), item["id"], principal.user_id, expected + 1,
         Jsonb(body["label"]))).fetchone()
    items = c.execute("SELECT * FROM data_review_items WHERE tenant_id=%s AND round_id=%s",
                      (round["tenant_id"], round["id"])).fetchall()
    if all(_item_vote_count(c, round, candidate) >= 2 for candidate in items) and round["status"] == OPEN:
        c.execute("UPDATE data_review_rounds SET status=%s,revision=revision+1,updated_at=now() "
                  "WHERE tenant_id=%s AND id=%s", (BLIND_COMMITTED, principal.tenant_id, round["id"]))
    return _vote_view(row)


def reveal(c, principal, round_id):
    round = _load_round(c, principal, round_id, lock=True)
    _require_active(round)
    _require_participant(c, principal, round)
    items = c.execute("SELECT * FROM data_review_items WHERE tenant_id=%s AND round_id=%s ORDER BY item_index,id",
                      (round["tenant_id"], round["id"])).fetchall()
    counts = {item["id"]: _item_vote_count(c, round, item) for item in items}
    require(all(count >= 2 for count in counts.values()) and bool(items), "REVEAL_NOT_PERMITTED",
            "Chưa thể công bố trước khi hai người duyệt cam kết.", 409)
    if round["status"] != REVEALED:
        c.execute("UPDATE data_review_rounds SET status=%s,revision=revision+1,updated_at=now() "
                  "WHERE tenant_id=%s AND id=%s", (REVEALED, principal.tenant_id, round["id"]))
        round = _load_round(c, principal, round_id)
    return {"round": _round_view(round),
            "items": [_item_view(c, principal, round, item, True) for item in items]}


def adjudicate(c, principal, round_id, body):
    round = _load_round(c, principal, round_id, lock=True)
    _require_active(round)
    _require_class_member(c, principal, round["class_id"])
    item = _load_item(c, round, body["item_id"])
    assignment = c.execute(
        """SELECT * FROM data_review_assignments WHERE tenant_id=%s AND item_id=%s
           AND reviewer_id=%s AND role=%s""",
        (principal.tenant_id, item["id"], principal.user_id, ADJUDICATOR)).fetchone()
    require(assignment is not None and assignment["status"] == ASSIGNED, "ADJUDICATOR_NOT_ASSIGNED",
            "Tài khoản không được phân xử mục này.", 403)
    votes = c.execute("SELECT * FROM data_review_votes WHERE tenant_id=%s AND item_id=%s "
                      "ORDER BY committed_at,id", (round["tenant_id"], item["id"])).fetchall()
    require(len(votes) >= 2, "ADJUDICATION_NOT_PERMITTED",
            "Cần hai phiếu cam kết trước khi phân xử.", 409)
    require(isinstance(body.get("decision"), dict) and body["decision"], "DATA_REVIEW_DECISION",
            "Quyết định phân xử không hợp lệ.", 422)
    expected = body.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0,
            "DATA_REVIEW_REVISION", "Số bản phân xử không hợp lệ.", 422)
    latest = c.execute("SELECT * FROM data_review_label_revisions WHERE tenant_id=%s AND item_id=%s "
                       "ORDER BY revision DESC LIMIT 1", (round["tenant_id"], item["id"])).fetchone()
    current = latest["revision"] if latest else 0
    require(expected == current, "DATA_REVIEW_REVISION_CONFLICT",
            "Bản nhãn đã thay đổi; hãy tải lại.", 409)
    raw_votes = [_vote_view(row) for row in votes]
    revision_id = uuid4()
    revision_row = c.execute(
        """INSERT INTO data_review_label_revisions(tenant_id,id,item_id,revision,label,source,
             adjudicator_id,raw_vote_ids) VALUES(%s,%s,%s,%s,%s,'ADJUDICATION',%s,%s) RETURNING *""",
        (principal.tenant_id, revision_id, item["id"], current + 1, Jsonb(body["decision"]),
         principal.user_id, Jsonb([str(row["id"]) for row in votes]))).fetchone()
    adjudication_id = uuid4()
    c.execute(
        """INSERT INTO data_review_adjudications(tenant_id,id,item_id,adjudicator_id,decision,raw_votes,
             label_revision_id) VALUES(%s,%s,%s,%s,%s,%s,%s)""",
        (principal.tenant_id, adjudication_id, item["id"], principal.user_id, Jsonb(body["decision"]),
         Jsonb(raw_votes), revision_id))
    c.execute("UPDATE data_review_rounds SET status=%s,revision=revision+1,updated_at=now() "
              "WHERE tenant_id=%s AND id=%s", (ADJUDICATED, principal.tenant_id, round["id"]))
    return {"adjudication_id": str(adjudication_id), "item_id": str(item["id"]),
            "label_revision": {"revision": revision_row["revision"], "label": revision_row["label"],
                               "source": revision_row["source"],
                               "raw_vote_ids": revision_row["raw_vote_ids"]},
            "retained_votes": raw_votes}


def withdraw_round(c, principal, round_id, body):
    round = _load_round(c, principal, round_id, lock=True)
    user = _require_class_member(c, principal, round["class_id"])
    require(user["role"] in DATA_STEWARD_ROLES, "DATA_REVIEW_WITHDRAWAL_NOT_AUTHORIZED",
            "Chỉ người quản lý dữ liệu được thu hồi đợt duyệt.", 403)
    reason = body.get("reason")
    require(isinstance(reason, str) and len(reason.strip()) >= 3, "DATA_REVIEW_REASON",
            "Lý do thu hồi không hợp lệ.", 422)
    require(round["status"] != WITHDRAWN, "DATA_REVIEW_WITHDRAWN",
            "Đợt duyệt đã bị thu hồi.", 409)
    revoked = c.execute(
        """UPDATE data_review_assignments SET status=%s,revoked_at=now()
           WHERE tenant_id=%s AND round_id=%s AND status=%s RETURNING id""",
        (REVOKED, principal.tenant_id, round["id"], ASSIGNED)).fetchall()
    updated = c.execute(
        """UPDATE data_review_rounds SET status=%s,revision=revision+1,updated_at=now()
           WHERE tenant_id=%s AND id=%s RETURNING *""",
        (WITHDRAWN, principal.tenant_id, round["id"])).fetchone()
    invalidated_kinds = ["calibration", "checkpoint", "evaluation", "qualification"]
    record = {"round_id": str(round["id"]), "reason": reason.strip(),
              "revoked_assignments": len(revoked),
              "invalidated_derived_kinds": invalidated_kinds}
    invalidation_id = uuid4()
    c.execute(
        """INSERT INTO data_review_invalidations(tenant_id,id,round_id,item_id,actor_id,kind,reason,record)
           VALUES(%s,%s,%s,NULL,%s,'WITHDRAWAL',%s,%s)""",
        (principal.tenant_id, invalidation_id, round["id"], principal.user_id,
         reason.strip(), Jsonb(record)))
    return {"round": _round_view(updated), "status": WITHDRAWN, "reason": reason.strip(),
            "revoked_assignments": len(revoked), "invalidation_id": str(invalidation_id),
            "invalidated_derived_kinds": invalidated_kinds}


def correct_label(c, principal, round_id, body):
    round = _load_round(c, principal, round_id, lock=True)
    user = _require_class_member(c, principal, round["class_id"])
    _require_active(round)
    item = _load_item(c, round, body["item_id"])
    assignment = c.execute(
        """SELECT * FROM data_review_assignments WHERE tenant_id=%s AND item_id=%s
           AND reviewer_id=%s AND role=%s""",
        (principal.tenant_id, item["id"], principal.user_id, ADJUDICATOR)).fetchone()
    require(user["role"] in DATA_STEWARD_ROLES
            or (assignment is not None and assignment["status"] == ASSIGNED),
            "DATA_REVIEW_CORRECTION_NOT_AUTHORIZED",
            "Tài khoản không được hiệu chỉnh nhãn đã niêm phong.", 403)
    decision = body.get("decision")
    require(isinstance(decision, dict) and decision, "DATA_REVIEW_DECISION",
            "Nhãn hiệu chỉnh không hợp lệ.", 422)
    expected = body.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0,
            "DATA_REVIEW_REVISION", "Số bản nhãn không hợp lệ.", 422)
    latest = c.execute("SELECT * FROM data_review_label_revisions WHERE tenant_id=%s AND item_id=%s "
                       "ORDER BY revision DESC LIMIT 1", (round["tenant_id"], item["id"])).fetchone()
    require(latest is not None, "DATA_REVIEW_NO_SEALED_LABEL",
            "Chưa có nhãn niêm phong để hiệu chỉnh.", 409)
    require(expected == latest["revision"], "DATA_REVIEW_REVISION_CONFLICT",
            "Bản nhãn đã thay đổi; hãy tải lại.", 409)
    require(decision != latest["label"], "DATA_REVIEW_REVISION_CONFLICT",
            "Nhãn hiệu chỉnh phải khác nhãn đã niêm phong.", 409)
    revision_row = c.execute(
        """INSERT INTO data_review_label_revisions(tenant_id,id,item_id,revision,label,source,
             adjudicator_id,raw_vote_ids,supersedes_revision)
           VALUES(%s,%s,%s,%s,%s,'CORRECTION',%s,%s,%s) RETURNING *""",
        (principal.tenant_id, uuid4(), item["id"], latest["revision"] + 1, Jsonb(decision),
         principal.user_id, Jsonb(latest["raw_vote_ids"]), latest["revision"])).fetchone()
    invalidated_kinds = ["calibration", "checkpoint", "evaluation", "qualification"]
    record = {"item_id": str(item["id"]), "predecessor_revision": latest["revision"],
              "successor_revision": revision_row["revision"],
              "invalidated_derived_kinds": invalidated_kinds}
    invalidation_id = uuid4()
    c.execute(
        """INSERT INTO data_review_invalidations(tenant_id,id,round_id,item_id,actor_id,kind,reason,record)
           VALUES(%s,%s,%s,%s,%s,'CORRECTION',%s,%s)""",
        (principal.tenant_id, invalidation_id, round["id"], item["id"], principal.user_id,
         "label correction", Jsonb(record)))
    return {"item_id": str(item["id"]), "predecessor_revision": latest["revision"],
            "label_revision": {"revision": revision_row["revision"], "label": revision_row["label"],
                               "source": revision_row["source"],
                               "supersedes_revision": revision_row["supersedes_revision"],
                               "raw_vote_ids": revision_row["raw_vote_ids"]},
            "invalidation_id": str(invalidation_id),
            "invalidated_derived_kinds": invalidated_kinds}
