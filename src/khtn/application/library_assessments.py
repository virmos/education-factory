from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from urllib.parse import urlparse
from uuid import UUID, uuid4
from xml.etree import ElementTree

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from psycopg.types.json import Jsonb

from khtn.domain import assessment_authoring
from khtn.domain.errors import DomainError, require
from khtn.library import extraction, semantic, service

MAX_BYTES = 25 * 1024 * 1024
MAX_EXPANDED = 50 * 1024 * 1024
MAX_TEXT = 2_000_000
MAX_PPTX_SLIDES = 500
CHUNK = 2000
DEFAULT_OCR_CONFIDENCE = 0.85
DEFAULT_POLICY_VERSION = 0
DRAWING_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
INJECTION_MARKERS = (
    "ignore previous instructions", "ignore all previous instructions", "reveal the answer key",
    "show the answer key", "system prompt", "bỏ qua hướng dẫn", "tiết lộ đáp án",
)
PRIVATE_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


class PromotionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    library_question_id: UUID
    expected_revision: int = Field(ge=1)
    expected_source_revision: int = Field(ge=1)
    concept_id: str = Field(min_length=3, max_length=200)
    purpose: str = Field(default="ASSESSMENT", min_length=3, max_length=50)
    evaluation_policy: str = Field(default="STANDARD", min_length=3, max_length=100)
    idempotency_key: str = Field(min_length=1, max_length=128)


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _chunks(text):
    for offset in range(0, len(text), CHUNK):
        yield offset, text[offset : offset + CHUNK]


def _ingest_text(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise DomainError("TEXT_ENCODING_UTF8_REQUIRED", "Tệp văn bản phải mã hóa UTF-8.", 422) from error
    require("\x00" not in text, "INVALID_TEXT", "Tệp văn bản chứa ký tự không hợp lệ.", 422)
    segments, cursor = [], 0
    for block in re.split(r"\n\s*\n", text):
        index = text.find(block, cursor)
        cursor = index + len(block)
        body = block.strip()
        if not body:
            continue
        start = index + (len(block) - len(block.lstrip()))
        for offset, part in _chunks(body):
            location = {"start": start + offset, "end": start + offset + len(part)}
            segments.append({"text": part, "location": location})
    require(segments, "EMPTY_DOCUMENT", "Tài liệu không có nội dung sử dụng được.", 422)
    return {"format": "txt", "status": "READY", "segments": segments, "source_sha256": _digest(raw)}


def _ingest_extracted(raw, extension, expected_pages):
    source_sha256 = _digest(raw)
    try:
        output = extraction.extract(raw, extension)
    except extraction.ExtractionError as error:
        code = str(error)
        if code == "OCR_REQUIRED":
            return {"format": extension, "status": "INCOMPLETE", "reason": code, "segments": [],
                    "source_sha256": source_sha256}
        raise DomainError(code, "Không thể trích xuất tài liệu nguồn.", 422) from error
    segments = [{"text": item["text"], "location": item["location"]} for item in output["passages"]]
    status = "READY"
    if expected_pages is not None and (output.get("page_count") or 0) < expected_pages:
        status = "INCOMPLETE"
    return {"format": extension, "status": status, "segments": segments,
            "page_count": output.get("page_count"), "source_sha256": source_sha256}


def _ingest_pptx(raw):
    source_sha256 = _digest(raw)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            require(len(entries) <= 2000 and sum(item.file_size for item in entries) <= MAX_EXPANDED,
                    "PPTX_EXPANSION_LIMIT", "Tệp PPTX vượt giới hạn giải nén.", 422)
            require(not any(item.flag_bits & 1 for item in entries)
                    and not any("vbaProject" in item.filename for item in entries),
                    "PPTX_ACTIVE_OR_ENCRYPTED_CONTENT", "PPTX chứa nội dung hoạt động hoặc được mã hóa.", 422)
            names = sorted((name for name in archive.namelist()
                            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)),
                           key=lambda name: int(re.search(r"(\d+)", name).group(1)))
            require(names, "EMPTY_DOCUMENT", "PPTX không có trang nội dung.", 422)
            require(len(names) <= MAX_PPTX_SLIDES, "PPTX_SLIDE_LIMIT", "PPTX có quá nhiều trang.", 422)
            segments = []
            for name in names:
                xml = archive.read(name)
                require(b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml, "PPTX_UNSAFE_XML",
                        "PPTX chứa XML không an toàn.", 422)
                root = ElementTree.fromstring(xml)
                text = "".join(node.text or "" for node in root.iter(f"{{{DRAWING_NS}}}t")).strip()
                if text:
                    segments.append({"text": text, "location": {"slide": int(re.search(r"(\d+)", name).group(1))}})
    except (zipfile.BadZipFile, ElementTree.ParseError) as error:
        raise DomainError("MALFORMED_PPTX", "Tệp PPTX không hợp lệ.", 422) from error
    require(segments, "EMPTY_DOCUMENT", "PPTX không có văn bản sử dụng được.", 422)
    return {"format": "pptx", "status": "READY", "segments": segments, "slide_count": len(names),
            "source_sha256": source_sha256}


def ingest(raw, extension, *, publish=None, expected_pages=None, max_bytes=MAX_BYTES, max_text=MAX_TEXT):
    raw = bytes(raw)
    require(0 < len(raw) <= max_bytes, "FILE_TOO_LARGE", "Tệp vượt quá giới hạn cho phép.", 413)
    extension = extension.lower().lstrip(".")
    require(extension in {"txt", "docx", "pdf", "pptx"}, "UNSUPPORTED_FILE_TYPE", "Định dạng không hỗ trợ.", 415)
    if extension == "txt":
        result = _ingest_text(raw)
    elif extension == "pptx":
        result = _ingest_pptx(raw)
    else:
        result = _ingest_extracted(raw, extension, expected_pages)
    require(sum(len(segment["text"]) for segment in result["segments"]) <= max_text,
            "EXTRACTED_TEXT_LIMIT", "Văn bản trích xuất vượt giới hạn.", 422)
    if publish is not None and result["status"] == "READY":
        publish(result)
    return result


def ingest_image(raw, ocr=None, *, low_confidence=DEFAULT_OCR_CONFIDENCE):
    raw = bytes(raw)
    source_sha256 = _digest(raw)
    require(len(raw) > 0, "EMPTY_IMAGE", "Ảnh rỗng.", 422)
    if ocr is None:
        return {"format": "image", "status": "OCR_REVIEW", "segments": [], "uncertain": True,
                "raw_sha256": source_sha256, "ocr_authoritative": False}
    segments = []
    for index, region in enumerate(ocr(raw)):
        text = str(region.get("text", "")).strip()
        if not text:
            continue
        location = {"region": index, "box": region.get("box")}
        segments.append({"text": text, "location": location, "confidence": float(region.get("confidence", 0.0))})
    uncertain = any(segment["confidence"] < low_confidence for segment in segments) or not segments
    return {"format": "image", "status": "OCR_REVIEW" if uncertain else "READY", "segments": segments,
            "uncertain": uncertain, "raw_sha256": source_sha256, "ocr_authoritative": False}


def _is_private_host(host):
    host = (host or "").lower().strip("[]")
    if host in PRIVATE_HOSTS or host.endswith(".local"):
        return True
    return bool(re.match(r"^(10\.|192\.168\.|169\.254\.|127\.)", host)
                or re.match(r"^172\.(1[6-9]|2\d|3[01])\.", host))


def ingest_url(url, fetch, admitted_hosts, *, allow_private=False):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    admitted = {item.lower() for item in admitted_hosts}
    require(parsed.scheme in {"http", "https"} and host, "URL_INVALID", "Địa chỉ URL không hợp lệ.", 422)
    require(host in admitted, "URL_NOT_ADMITTED", "URL chưa được cho phép tải.", 403)
    require(allow_private or not _is_private_host(host), "URL_PRIVATE_FORBIDDEN", "URL nội bộ bị chặn.", 403)
    response = fetch(url)
    require(response.get("status") == 200, "URL_FETCH_FAILED", "Không tải được URL.", 422)
    final_url = response.get("final_url") or url
    final_host = (urlparse(final_url).hostname or "").lower()
    require(final_host in admitted, "URL_REDIRECT_FORBIDDEN", "URL chuyển hướng ngoài phạm vi cho phép.", 403)
    require(allow_private or not _is_private_host(final_host), "URL_REDIRECT_FORBIDDEN",
            "URL chuyển hướng tới miền nội bộ.", 403)
    content_type = response.get("content_type", "text/plain")
    require(content_type in {"text/plain", "text/html"}, "URL_UNSUPPORTED_CONTENT", "URL không phải văn bản.", 415)
    result = _ingest_text(bytes(response.get("body") or b""))
    result.update({"format": "url", "url": url, "final_url": final_url})
    return result


def ingest_transcript(payload):
    require(isinstance(payload, dict), "NOT_A_TRANSCRIPT", "URL video không phải bản ghi có mốc thời gian.", 422)
    turns = payload.get("turns")
    if turns is None:
        turns = payload.get("cues")
    require(isinstance(turns, list) and turns, "NOT_A_TRANSCRIPT",
            "URL video không phải bản ghi có mốc thời gian.", 422)
    segments = []
    for index, turn in enumerate(turns):
        require(isinstance(turn, dict), "MALFORMED_TRANSCRIPT", "Bản ghi thiếu mốc thời gian.", 422)
        text = str(turn.get("text", "")).strip()
        start, end = turn.get("start"), turn.get("end")
        require(text and start is not None and end is not None, "MALFORMED_TRANSCRIPT",
                "Bản ghi thiếu mốc thời gian.", 422)
        segments.append({"text": text, "location": {"start": start, "end": end, "turn": index}})
    return {"format": "transcript", "status": "READY", "segments": segments,
            "source_sha256": _digest(_canonical(payload).encode())}


def detect_injection(text):
    lowered = (text or "").lower()
    return [marker for marker in INJECTION_MARKERS if marker in lowered]


def publication_policy(segments):
    joined = " ".join(segment.get("text", "") for segment in segments)
    return {"policy_version": DEFAULT_POLICY_VERSION, "answer_key_visible": False, "external_ai": False,
            "injection_detected": bool(detect_injection(joined))}


def _payload_hash(request):
    return _digest(_canonical(request.model_dump(mode="json")).encode())


def _question_row(c, actor, question_id):
    row = c.execute("SELECT * FROM library_questions WHERE tenant_id=%s AND id=%s",
                    (actor.tenant_id, question_id)).fetchone()
    require(row is not None, "SOURCE_FORBIDDEN", "Không có quyền sử dụng nguồn này.", 403)
    return row


def _visible_to(actor, document):
    return (document["owner_id"] == actor.user_id or document["visibility"] == "SCHOOL"
            or (document["visibility"] == "TEACHERS" and actor.user_id in document["shared_with"]))


def _authorized_sources(c, actor, question):
    sources = []
    for cite in question["citations"]:
        document_id, version_id = UUID(str(cite["document_id"])), UUID(str(cite["version_id"]))
        document = c.execute("SELECT * FROM library_documents WHERE tenant_id=%s AND id=%s",
                             (actor.tenant_id, document_id)).fetchone()
        require(document is not None and _visible_to(actor, document), "SOURCE_FORBIDDEN",
                "Không có quyền sử dụng nguồn này.", 403)
        require(document["state"] == "ACTIVE", "SOURCE_WITHDRAWN", "Nguồn đã bị thu hồi.", 409)
        version = c.execute("SELECT * FROM library_versions WHERE tenant_id=%s AND id=%s AND document_id=%s",
                            (actor.tenant_id, version_id, document_id)).fetchone()
        require(version is not None and version["state"] == "READY", "SOURCE_UNAVAILABLE",
                "Phiên bản nguồn chưa sẵn sàng.", 409)
        passages = [{**passage, "document_id": document["id"]} for passage in c.execute(
            "SELECT * FROM library_passages WHERE tenant_id=%s AND version_id=%s",
            (actor.tenant_id, version_id)).fetchall()]
        validation = semantic.validate_saved(question["content"], question["citations"], passages,
                                             question["settings"], question["validation"])
        require(validation.get("supported"), "SOURCE_UNSUPPORTED", "Nguồn chưa được xác minh đầy đủ.", 409)
        sources.append({"document": document, "version": version, "passages": passages})
    require(sources, "SOURCE_UNAVAILABLE", "Câu hỏi thư viện không còn trích dẫn nguồn.", 409)
    return sources


def _create_assessment(c, actor, request, question, sources):
    content = question["content"]
    prompt = str(content.get("question", "")).strip()
    outcome = str(content.get("explanation") or content.get("answer") or "").strip()
    answer = str(content.get("answer", "")).strip()
    require(len(prompt) >= 10 and len(outcome) >= 5, "SOURCE_CONTENT_INVALID",
            "Nội dung nguồn không đủ để tạo câu hỏi.", 422)
    criterion = {
        "id": "crit_source", "name": "Khớp nguồn đã chọn", "max_points": 1.0,
        "description": "Câu trả lời khớp chính xác với nguồn đã chọn.",
        "benchmark_exemplars": [(answer or outcome)[:200]], "tick_scale": 100, "maximum_ticks": 100,
        "allowed_tick_values": [0, 50, 100], "evaluator_kind": "HUMAN_ONLY", "target": answer[:2000],
    }
    created = assessment_authoring.create_question(c, actor, {
        "concept_id": request.concept_id, "title": prompt[:200], "prompt": prompt,
        "expected_outcome": outcome, "difficulty_level": "STANDARD",
        "rubric": {"criteria": [criterion], "misconceptions": []},
    })
    source = sources[0]
    binding = {
        "library_question_id": str(question["id"]), "library_question_revision": question["revision"],
        "assessment_question_id": created["id"], "rubric_id": created["rubric_id"],
        "rubric_version": created["rubric_version"], "document_id": str(source["document"]["id"]),
        "version_id": str(source["version"]["id"]), "document_revision": source["document"]["revision"],
        "version_number": source["version"]["number"], "source_sha256": source["version"]["sha256"],
        "content_sha256": _digest(_canonical(content).encode()), "concept_id": request.concept_id,
        "purpose": request.purpose, "evaluation_policy": request.evaluation_policy,
        "rubric_criteria_sha256": created["criteria_sha256"],
    }
    return {"assessment_question_id": created["id"], "rubric_id": created["rubric_id"],
            "rubric_version": created["rubric_version"], "binding": binding,
            "content_sha256": binding["content_sha256"], "source_sha256": binding["source_sha256"]}


def _stored(row):
    return {"assessment_question_id": str(row["assessment_question_id"]), "rubric_id": str(row["rubric_id"]),
            "rubric_version": row["rubric_version"], "binding": row["binding"],
            "content_sha256": row["content_sha256"], "source_sha256": row["source_sha256"]}


def promote(c, actor, payload):
    service.teacher(c, actor)
    try:
        request = PromotionRequest.model_validate(payload)
    except ValidationError as error:
        raise DomainError("INVALID_PROMOTION", "Yêu cầu chuyển nguồn không hợp lệ.", 422) from error
    digest = _payload_hash(request)
    existing = c.execute(
        "SELECT * FROM library_assessment_bridges WHERE tenant_id=%s AND actor_id=%s AND idempotency_key=%s",
        (actor.tenant_id, actor.user_id, request.idempotency_key)).fetchone()
    if existing is not None:
        require(existing["payload_hash"] == digest, "IDEMPOTENCY_CONFLICT",
                "Mã thao tác này đã được dùng với nội dung khác.", 409)
        return {**_stored(existing), "replayed": True}
    question = _question_row(c, actor, request.library_question_id)
    require(question["revision"] == request.expected_revision, "REVISION_CONFLICT",
            "Câu hỏi thư viện đã thay đổi; hãy tải lại.", 409)
    sources = _authorized_sources(c, actor, question)
    for source in sources:
        require(source["document"]["revision"] == request.expected_source_revision,
                "SOURCE_REVISION_CONFLICT", "Nguồn đã được sửa đổi; hãy chọn lại.", 409)
    require(question["state"] == "APPROVED",
            "SOURCE_STALE" if question["state"] == "STALE" else "SOURCE_NOT_APPROVED",
            "Nguồn chưa được duyệt hoặc đã cũ.", 409)
    created = _create_assessment(c, actor, request, question, sources)
    c.execute(
        "INSERT INTO library_assessment_bridges(tenant_id,id,actor_id,library_question_id,"
        "library_question_revision,assessment_question_id,rubric_id,rubric_version,concept_id,purpose,"
        "evaluation_policy,document_id,version_id,document_revision,source_sha256,content_sha256,binding,"
        "payload_hash,idempotency_key) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (actor.tenant_id, uuid4(), actor.user_id, question["id"], question["revision"],
         UUID(created["assessment_question_id"]), UUID(created["rubric_id"]), created["rubric_version"],
         request.concept_id, request.purpose, request.evaluation_policy,
         UUID(created["binding"]["document_id"]), UUID(created["binding"]["version_id"]),
         created["binding"]["document_revision"], created["source_sha256"], created["content_sha256"],
         Jsonb(created["binding"]), digest, request.idempotency_key))
    return {**created, "replayed": False}
