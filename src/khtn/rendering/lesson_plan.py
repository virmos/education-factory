"""Deterministic CV5512-style lesson projection rendered to DOCX and PDF. No model, no network."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import zipfile
from xml.sax.saxutils import escape

TEMPLATE_VERSION = "cv5512-v1"
CONVERTER_VERSIONS = {"DOCX": "khtn-docx-v1", "PDF": "khtn-pdf-v1"}
PROJECTION_PART = "khtn/projection.json"

CV_GROUPS = [
    ("CV1", "Khởi động", ("ENGAGE", "ATTENTION", "OBJECTIVES", "RECALL")),
    ("CV2", "Hình thành kiến thức", ("EXPLORE", "EXPLAIN", "PRESENT", "GUIDANCE")),
    ("CV3", "Luyện tập", ("ELABORATE", "PRACTICE", "FEEDBACK")),
    ("CV4", "Vận dụng", ("EVALUATE", "ASSESS", "TRANSFER", "APPLICATION")),
]
STAGE_TO_GROUP = {stage: group_id for group_id, _, stages in CV_GROUPS for stage in stages}
GROUP_NAMES = {group_id: name for group_id, name, _ in CV_GROUPS}

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="json" ContentType="application/json"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _paragraph(text, bold=False):
    run = f'<w:r><w:rPr>{"<w:b/>" if bold else ""}</w:rPr><w:t xml:space="preserve">{escape(str(text))}</w:t></w:r>'
    return f"<w:p>{run}</w:p>"


def _document(paragraphs):
    body = "".join(paragraphs)
    sect = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{body}{sect}</w:body></w:document>")


def recommendation_view(content):
    metadata = content.get("recommendation_metadata")
    if not isinstance(metadata, dict):
        return None
    reasons = metadata.get("reasons") or []
    selection = metadata.get("selection") or {}
    return {
        "schema_version": metadata.get("schema_version"),
        "strategy": metadata.get("strategy"),
        "candidate_id": metadata.get("candidate_id"),
        "policy_version": metadata.get("policy_version"),
        "policy_sha256": metadata.get("policy_sha256"),
        "recommendation_id": selection.get("recommendation_id"),
        "recommendation_sha256": selection.get("recommendation_sha256"),
        "choice": selection.get("choice"),
        "selection_status": metadata.get("selection_status"),
        "reasons": reasons,
        "primary_reason": reasons[0].get("text_vi") if reasons else None,
    }


def _activity_materials(activity):
    materials = []
    for item in activity.get("logistics", {}).get("equipment", []):
        materials.append({"name": item["name"], "quantity": item["quantity"], "scope": item["scope"],
                          "alternative": item.get("alternative")})
    return materials


def _sources(content):
    metadata = content.get("recommendation_metadata")
    if not isinstance(metadata, dict):
        return {"kind": "NONE", "reasons": [], "pruned": [], "field_sources": []}
    selection = metadata.get("selection") or {}
    record = metadata.get("recommendation_record") or {}
    resolved = record.get("resolved_context") or {}
    return {
        "kind": "PRE",
        "recommendation_id": selection.get("recommendation_id"),
        "recommendation_sha256": selection.get("recommendation_sha256"),
        "choice": selection.get("choice"),
        "policy_version": metadata.get("policy_version"),
        "policy_sha256": metadata.get("policy_sha256"),
        "reasons": [{"code": reason.get("code"), "principle_ids": reason.get("principle_ids", []),
                     "context_fields": reason.get("context_fields", [])}
                    for reason in metadata.get("reasons") or []],
        "pruned": [{"candidate_id": item.get("candidate_id"), "reason_codes": item.get("reason_codes", []),
                    "context_fields": item.get("context_fields", [])}
                   for item in record.get("pruned") or []],
        "field_sources": resolved.get("field_sources", []),
    }


def _activity_projection(activity):
    tiers = sorted(activity.get("tiers", []), key=lambda item: item["tier"])
    return {
        "id": activity["id"],
        "order": activity["order"],
        "setting": activity["setting"],
        "period": activity.get("period"),
        "duration_minutes": activity["duration_minutes"],
        "duration_locked": activity["duration_locked"],
        "title": activity["title"],
        "stage": activity["stage"],
        "cv_group": STAGE_TO_GROUP.get(activity["stage"]),
        "content": activity["content"],
        "expected_product": activity["expected_product"],
        "objectives": list(activity.get("objectives", [])),
        "tiers": [{"tier": tier["tier"], "demand": tier["demand"], "prompt": tier["prompt"],
                   "hints": list(tier.get("hints", [])), "expected_evidence": tier["expected_evidence"]}
                  for tier in tiers],
        "materials": _activity_materials(activity),
    }


def build_projection(content, review=None):
    activities = content["activities"]
    projected = [_activity_projection(activity) for activity in activities]
    cv_groups = {group_id: {"name": GROUP_NAMES[group_id], "activity_ids": []} for group_id, _, _ in CV_GROUPS}
    for activity in projected:
        group_id = activity["cv_group"]
        if group_id is not None:
            cv_groups[group_id]["activity_ids"].append(activity["id"])
    in_class = [activity for activity in projected if activity["setting"] == "IN_CLASS"]
    periods = {}
    for activity in in_class:
        periods[activity["period"]] = periods.get(activity["period"], 0) + activity["duration_minutes"]
    materials = {}
    for activity in projected:
        for item in activity["materials"]:
            materials.setdefault(item["name"], {"name": item["name"], "scope": item["scope"],
                                                "quantity": item["quantity"], "alternative": item["alternative"]})
    sources = _sources(content)
    view = recommendation_view(content)
    metadata = content.get("recommendation_metadata") if isinstance(content.get("recommendation_metadata"), dict) else {}
    record = metadata.get("recommendation_record") if isinstance(metadata.get("recommendation_record"), dict) else {}
    fallback = record.get("fallback") if isinstance(record.get("fallback"), dict) else {}
    appendix = {
        "reasons": [{"code": reason.get("code"), "text_vi": reason.get("text_vi")}
                    for reason in (view.get("reasons") if view else [])],
        "pruned": [{"candidate_id": item.get("candidate_id"), "reason_codes": item.get("reason_codes", [])}
                   for item in record.get("pruned", [])],
        "fallback_status": fallback.get("status"),
    }
    result = {
        "schema_version": "lesson-projection-v2",
        "template_version": TEMPLATE_VERSION,
        "title": content["title"],
        "concept_id": content["concept_id"],
        "curriculum_version": content["curriculum_version"],
        "duration_minutes": content["duration_minutes"],
        "class_size": content["class_size"],
        "activity_ids": [activity["id"] for activity in projected],
        "activity_count": len(projected),
        "outside_class": [activity["id"] for activity in projected if activity["setting"] == "OUTSIDE_CLASS"],
        "activities": projected,
        "cv_groups": cv_groups,
        "timing": {"total_in_class": sum(periods.values()), "periods": {str(key): value for key, value in sorted(
            (key, value) for key, value in periods.items() if key is not None)},
            "per_activity": {activity["id"]: activity["duration_minutes"] for activity in projected}},
        "materials": list(materials.values()),
        "sources": sources,
        "pre_appendix": appendix,
        "tier_prompts": sum(len(activity["tiers"]) for activity in projected),
        "review_decision": review["decision"] if review else None,
        "review_revision": review["revision"] if review else None,
        "reviewer_id": str(review["reviewer_id"]) if review and review.get("reviewer_id") else None,
        "review_content_sha256": review["content_sha256"] if review and review.get("content_sha256") else None,
        "recommendation": recommendation_view(content),
    }
    result["projection_sha256"] = hashlib.sha256(canonical(result)).hexdigest()
    return result


def projection(content, review=None):
    return build_projection(content, review)


def projection_sha256(projection):
    data = dict(projection)
    data.pop("projection_sha256", None)
    return hashlib.sha256(canonical(data)).hexdigest()


def _text_lines(projection):
    lines = [projection["title"]]
    lines.append("GIÁO ÁN ĐÃ DUYỆT" if projection.get("review_decision") == "APPROVE" else "BẢN NHÁP")
    lines.append(f"Khái niệm: {projection['concept_id']} · Thời lượng: {projection['duration_minutes']} phút · "
                 f"Sĩ số: {projection['class_size']}")
    recommendation = projection.get("recommendation")
    if recommendation:
        lines.append("CHIẾN LƯỢC ĐƯỢC CHỌN")
        lines.append(f"Chiến lược: {recommendation.get('strategy')} ({recommendation.get('candidate_id')})")
        for index, reason in enumerate(recommendation.get("reasons") or [], 1):
            lines.append(f"Lý do {index}: {reason.get('text_vi', '')}")
    lines.append("BỐN NHÓM HOẠT ĐỘNG CV5512")
    for group_id, group in projection["cv_groups"].items():
        lines.append(f"{group_id} {group['name']}: " + ", ".join(group["activity_ids"]))
    lines.append("THIẾT BỊ VÀ HỌC LIỆU")
    for item in projection["materials"]:
        scope = "theo nhóm" if item["scope"] == "PER_GROUP" else "cả lớp"
        lines.append(f"- {item['name']} ({scope}) x{item['quantity']}")
    lines.append("TIẾN TRÌNH DẠY HỌC")
    for activity in projection["activities"]:
        lines.append(f"{activity['order']}. {activity['title']} ({activity['duration_minutes']} phút) "
                     f"[{activity['stage']} / {activity['cv_group']}]")
        lines.append(f"Yêu cầu: {activity['expected_product']}")
        lines.append(f"Nội dung: {activity['content']}")
        for tier in activity["tiers"]:
            lines.append(f"  Mức {tier['tier']} [{tier['demand']}]: {tier['prompt']}")
            lines.append(f"    Minh chứng: {tier['expected_evidence']}")
    lines.append("PHỤ LỤC THỰC HIỆN")
    for activity in projection["activities"]:
        lines.append(f"{activity['title']}: " + "; ".join(
            f"{item['name']}={item['scope']}" for item in activity["materials"]))
    lines.append("PHỤ LỤC PRE")
    sources = projection["sources"]
    if sources.get("kind") == "PRE":
        lines.append(f"Nguồn: {sources.get('recommendation_id')} {sources.get('recommendation_sha256')}")
        for reason in sources.get("reasons", []):
            lines.append(f"Lý do nguồn {reason.get('code')}: {', '.join(reason.get('principle_ids', []))}")
        for item in sources.get("pruned", []):
            lines.append(f"Đã loại {item.get('candidate_id')}: {', '.join(item.get('reason_codes', []))}")
    return lines


def render_docx(projection):
    lines = _text_lines(projection)
    paragraphs = []
    for index, line in enumerate(lines):
        paragraphs.append(_paragraph(line, bold=index in {0, 1} or line in {
            "CHIẾN LƯỢC ĐƯỢC CHỌN", "BỐN NHÓM HOẠT ĐỘNG CV5512", "THIẾT BỊ VÀ HỌC LIỆU",
            "TIẾN TRÌNH DẠY HỌC", "PHỤ LỤC THỰC HIỆN", "PHỤ LỤC PRE"}))
    embedded = canonical(projection)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr("word/document.xml", _document(paragraphs))
        archive.writestr(PROJECTION_PART, embedded)
    return buffer.getvalue()


def _pdf_escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _pdf_objects(projection):
    stream_lines = ["BT", "/F1 10 Tf", "12 TL", "40 800 Td"]
    for line in _text_lines(projection):
        stream_lines.append(f"({_pdf_escape(line)}) Tj T*")
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("utf-8")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
         b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    return objects


def render_pdf(projection):
    objects = _pdf_objects(projection)
    embedded = base64.b64encode(canonical(projection))
    out = bytearray(b"%PDF-1.4\n")
    out += b"%KHtnProjection " + embedded + b"\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_position = len(out)
    size = len(objects) + 1
    out += f"xref\n0 {size}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref_position}\n%%EOF\n".encode()
    return bytes(out)


def render_artifact(projection, fmt):
    if fmt == "DOCX":
        return render_docx(projection)
    if fmt == "PDF":
        return render_pdf(projection)
    raise ValueError(f"unsupported format {fmt}")
