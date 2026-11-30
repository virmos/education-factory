"""Reviewed lesson curriculum packet admission and runtime resolution."""
from __future__ import annotations

import hashlib
import json
import re

from .errors import require
from .lesson_contracts import canonical_bytes

PACKET_FIELDS = ("concept_id", "title", "prerequisites_complete", "standard_outcomes", "prerequisites", "claims",
                 "misconceptions", "source_records")
CLAIM_KINDS = {"FACT", "ANSWER", "SAFETY", "PROCEDURE"}


def validate_packet(payload):
    require(isinstance(payload, dict), "LESSON_PACKET", "Gói chương trình không hợp lệ.", 422)
    require(isinstance(payload.get("concepts"), list) and payload["concepts"], "LESSON_PACKET",
            "Gói chương trình cần danh sách khái niệm.", 422)
    for index, concept in enumerate(payload["concepts"]):
        field = f"concepts.{index}"
        for key in PACKET_FIELDS:
            require(key in concept, "LESSON_PACKET", f"Thiếu trường {key} trong gói chương trình.", 422,
                    [{"field": f"{field}.{key}", "code": "required"}])
        require(isinstance(concept["prerequisites_complete"], bool), "LESSON_PACKET",
                "Cờ hoàn chỉnh tiên quyết phải là boolean.", 422, [{"field": f"{field}.prerequisites_complete", "code": "type"}])
        claim_ids = [claim["id"] for claim in concept["claims"]]
        require(len(set(claim_ids)) == len(claim_ids), "LESSON_PACKET", "Mã minh chứng bị trùng.", 422)
        for claim in concept["claims"]:
            require(claim.get("kind") in CLAIM_KINDS, "LESSON_PACKET", "Loại minh chứng không hợp lệ.", 422,
                    [{"field": f"{field}.claims", "code": "kind"}])
            require(len(claim.get("sha256", "")) == 64, "LESSON_PACKET", "Minh chứng thiếu mã băm.", 422)
            require(re.fullmatch(r"[0-9a-f]{64}", claim.get("sha256", "") or "") is not None, "LESSON_PACKET",
                    "Mã băm minh chứng không phải chuỗi hex hợp lệ.", 422,
                    [{"field": f"{field}.claims", "code": "digest"}])
        source_ids = {source["id"] for source in concept["source_records"]}
        require(all(claim["source_id"] in source_ids for claim in concept["claims"]), "LESSON_PACKET",
                "Minh chứng tham chiếu nguồn không tồn tại.", 422, [{"field": f"{field}.claims", "code": "reference"}])
        require(any(item.get("incorrect_claim") for item in concept["misconceptions"]), "LESSON_PACKET",
                "Cần có biện pháp phòng ngừa hiểu sai.", 422, [{"field": f"{field}.misconceptions", "code": "required"}])
    from .curriculum_graph import validate_graph
    ids = [item['concept_id'] for item in payload['concepts']]
    edges = [(item['concept_id'], prerequisite) for item in payload['concepts']
             for prerequisite in item['prerequisites']]
    validate_graph(ids, edges)
    return payload


def packet_sha256(payload):
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def publish_packet(c, version, payload, reviewer_records, valid_from, valid_until):
    validate_packet(payload)
    digest = packet_sha256(payload)
    require(len(reviewer_records) >= 2, "LESSON_PACKET_REVIEW", "Cần ít nhất hai người duyệt độc lập.", 422)
    c.execute(
        """INSERT INTO lesson_curriculum_packets(version,sha256,payload,status,reviewer_records,valid_from,valid_until)
           VALUES(%s,%s,%s,'PUBLISHED',%s,%s,%s)""",
        (version, digest, json.dumps(payload, ensure_ascii=False), json.dumps(reviewer_records, ensure_ascii=False),
         valid_from, valid_until),
    )
    for concept in payload["concepts"]:
        c.execute(
            """INSERT INTO lesson_curriculum_concepts(version,concept_id,title,packet) VALUES(%s,%s,%s,%s)""",
            (version, concept["concept_id"], concept["title"], json.dumps(concept, ensure_ascii=False)),
        )
    return {"version": version, "sha256": digest}


def current_version(c, concept_id):
    rows = c.execute(
        """SELECT p.version FROM lesson_curriculum_packets p
           JOIN lesson_curriculum_concepts cc ON cc.version=p.version
           WHERE cc.concept_id=%s AND p.status='PUBLISHED' AND p.valid_from<=now() AND now()<p.valid_until
           ORDER BY p.version""",
        (concept_id,),
    ).fetchall()
    require(len(rows) == 1, "CONTENT_REVIEW_REQUIRED",
            "Cần đúng một gói chương trình hiện hành cho khái niệm.", 409)
    return rows[0]["version"]


def load_concept(c, version, concept_id, allow_draft=False):
    packet = c.execute("SELECT * FROM lesson_curriculum_packets WHERE version=%s", (version,)).fetchone()
    require(packet is not None, "CONTENT_UNAVAILABLE", "Không tìm thấy gói chương trình.", 409,
            [{"field": "curriculum_version", "code": "not_found"}])
    concept = c.execute("SELECT * FROM lesson_curriculum_concepts WHERE version=%s AND concept_id=%s",
                        (version, concept_id)).fetchone()
    require(concept is not None, "CONCEPT_GROUNDING_MISSING", "Không tìm thấy khái niệm trong gói chương trình.",
            422, [{"field": "concept_id", "code": "not_found"}])
    if packet["status"] != "PUBLISHED":
        require(allow_draft and packet["status"] == "INTERNAL_DRAFT", "CONTENT_REVIEW_REQUIRED",
                "Gói chương trình chưa được duyệt cho sử dụng thực tế.", 409)
    else:
        valid = c.execute("SELECT %s<=now() AND now()<%s AS ok", (packet["valid_from"], packet["valid_until"])).fetchone()
        require(valid["ok"], "CONTENT_UNAVAILABLE", "Gói chương trình đã hết hiệu lực.", 409)
    return {**concept["packet"], "_packet_status": packet["status"], "_packet_sha256": packet["sha256"]}


def validate_book_batch(payload, existing_edges=()):
    """Validate a large extracted graph against the committed edge set."""
    from .book_graph import validate_book_graph
    return validate_book_graph(payload, existing_edges)


def stage_book_graph(c, actor, payload):
    """Persist a review proposal; this function never mutates active edges."""
    from .book_graph import stage
    return stage(c, actor, payload)
