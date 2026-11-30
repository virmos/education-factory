from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import subprocess
import sys
from uuid import uuid4

from psycopg.types.json import Jsonb

from khtn.domain.assessment_common import as_uuid, ensure_enrolled, require_teacher
from khtn.domain.errors import DomainError, require
from khtn.domain.scope import authorize_class
from khtn.persistence import jobs

NEEDS_REVIEW = "NEEDS_REVIEW"
READY = "READY"
SUBMITTED = "SUBMITTED"
SYMBOL_CONFIDENCE_FLOOR = 0.90
SUPPORTED_TEMPLATES = {
    "khtn-omr-a4-v2": {"page_count": 2},
    "khtn-omr-a4-v3": {"page_count": 3},
}

MAX_PAPER_BYTES = 4 * 1024 * 1024
ALLOWED_MEDIA_TYPES = {"image/png", "image/jpeg", "image/webp", "image/tiff", "application/pdf"}
EXTRACTION_ENGINE = "pillow-omr-v1"
SYMBOL_FLOOR = 0.45
UNCERTAIN_FLOOR = 0.12
AMBIGUOUS_MARGIN = 0.12
ALIGNMENT_UNCERTAIN = "ALIGNMENT_UNCERTAIN"
ANCHOR_SEARCH = 260
ANCHOR_THRESHOLD = 200
ANCHOR_TOLERANCE = 10
ANCHORS = ((60, 60), (940, 60), (60, 1340), (940, 1340))
OMR_TEMPLATES = {
    "khtn-omr-a4-v2": {"page_count": 2, "page_size": (1000, 1400), "rows": 4, "choices": 5,
                       "origin": (170, 300), "x_step": 150, "y_step": 180, "radius": 24,
                       "anchors": ANCHORS, "anchor_radius": 30},
    "khtn-omr-a4-v3": {"page_count": 3, "page_size": (1000, 1400), "rows": 4, "choices": 5,
                       "origin": (170, 300), "x_step": 150, "y_step": 180, "radius": 24,
                       "anchors": ANCHORS, "anchor_radius": 30},
}
CHOICE_LABELS = "ABCDEFGH"


class PaperImportEmulator:
    def __init__(self, templates=None, confidence_floor=SYMBOL_CONFIDENCE_FLOOR):
        self.templates = dict(SUPPORTED_TEMPLATES if templates is None else templates)
        self.confidence_floor = confidence_floor
        self._jobs = {}
        self._scored = {}
        self._counter = 0

    def submit(self, *, raw_sha256, template_id, pages, learner_candidates):
        require(isinstance(raw_sha256, str) and len(raw_sha256) == 64, "PAPER_HASH_INVALID",
                "Bản quét thiếu mã băm gốc.", 422)
        existing = self._jobs.get(raw_sha256)
        if existing is not None:
            return {**existing, "replayed": True}
        analysis = self._analyse(template_id=template_id, pages=pages,
                                 learner_candidates=learner_candidates)
        self._counter += 1
        job = {"job_id": f"paper-import-{self._counter}", "raw_sha256": raw_sha256,
               "original_raw_sha256": raw_sha256, "revision": 1, **analysis}
        self._jobs[raw_sha256] = job
        return {**job, "replayed": False}

    def _analyse(self, *, template_id, pages, learner_candidates):
        template = self.templates.get(template_id)
        if template is None:
            return self._review("TEMPLATE_UNSUPPORTED", template_id)
        indices = sorted(page["index"] for page in pages)
        if indices != list(range(1, template["page_count"] + 1)):
            return self._review("PAGE_MISSING", template_id)
        candidates = list(learner_candidates or [])
        if len(candidates) > 1:
            return self._review("LEARNER_AMBIGUOUS", template_id)
        if not candidates:
            return self._review("LEARNER_UNKNOWN", template_id)
        items = {}
        for page in pages:
            for symbol in page.get("symbols", []):
                if float(symbol.get("confidence", 0.0)) < self.confidence_floor:
                    return self._review("SYMBOL_UNCERTAIN", template_id)
                items[symbol["question_id"]] = {"question_id": symbol["question_id"], "value": symbol["value"],
                                                "source_region_id": symbol["source_region_id"]}
        return {"status": READY, "reason": None, "template_id": template_id, "learner_id": candidates[0],
                "items": items, "corrected": False}

    def _review(self, reason, template_id):
        return {"status": NEEDS_REVIEW, "reason": reason, "template_id": template_id, "learner_id": None,
                "items": {}, "corrected": False}

    def confirm(self, job_id, *, expected_revision, learner_id, items):
        job = self._job(job_id)
        require(job["revision"] == expected_revision, "PAPER_REVISION_CONFLICT",
                "Bản nhập đã thay đổi; hãy tải lại.", 409)
        require(bool(learner_id) and isinstance(items, dict) and bool(items), "PAPER_CONFIRMATION",
                "Cần học sinh và câu trả lời đã hiệu chỉnh.", 422)
        corrected = {"job_id": job_id, "raw_sha256": job["raw_sha256"],
                     "original_raw_sha256": job["original_raw_sha256"], "revision": job["revision"] + 1,
                     "status": READY, "reason": None, "template_id": job["template_id"],
                     "learner_id": learner_id, "items": dict(items), "corrected": True}
        self._jobs[job["raw_sha256"]] = corrected
        return corrected

    def score(self, job_id, *, idempotency_key):
        job = self._job(job_id)
        require(job["status"] == READY, "PAPER_REVIEW_REQUIRED",
                "Bản nhập chưa sẵn sàng để chấm điểm.", 422)
        require(bool(idempotency_key), "PAPER_IDEMPOTENCY", "Thiếu khóa thao tác.", 422)
        existing = self._scored.get(job_id)
        if existing is not None:
            return {**existing, "replayed": True}
        submission = {"submission_id": f"paper-submission-{job_id}", "job_id": job_id,
                      "raw_sha256": job["raw_sha256"], "original_raw_sha256": job["original_raw_sha256"],
                      "learner_id": job["learner_id"], "items": dict(job["items"]), "status": SUBMITTED,
                      "idempotency_key": idempotency_key}
        self._scored[job_id] = submission
        return {**submission, "replayed": False}

    def _job(self, job_id):
        for job in self._jobs.values():
            if job["job_id"] == job_id:
                return job
        raise DomainError("PAPER_NOT_FOUND", "Không tìm thấy lượt nhập bản giấy.", 404)

    def job_count(self):
        return len(self._jobs)

    def submissions(self):
        return list(self._scored.values())


def bubble_center(template_id, row, choice):
    geometry = OMR_TEMPLATES[template_id]
    origin_x, origin_y = geometry["origin"]
    return (origin_x + int(choice) * geometry["x_step"], origin_y + int(row) * geometry["y_step"])


def _payload_hash(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _open_images(content, media_type):
    if media_type == "application/pdf" or content[:5] == b"%PDF-":
        import fitz
        from PIL import Image

        try:
            document = fitz.open(stream=content, filetype="pdf")
            images = []
            for page in document:
                pixmap = page.get_pixmap(dpi=150)
                images.append(Image.open(io.BytesIO(pixmap.tobytes("png"))).convert("L"))
        except Exception as exc:
            raise DomainError("PAPER_MEDIA_INVALID", "Không đọc được bản PDF.", 422) from exc
        require(bool(images), "PAPER_MEDIA_INVALID", "Bản PDF không có trang đọc được.", 422)
        return images
    from PIL import Image

    try:
        image = Image.open(io.BytesIO(content))
    except Exception as exc:
        raise DomainError("PAPER_MEDIA_INVALID", "Không đọc được ảnh bản giấy.", 422) from exc
    try:
        total = image.n_frames
    except AttributeError:
        total = 1
    frames = []
    for index in range(total):
        image.seek(index)
        frames.append(image.convert("L").copy())
    return frames


def _fill_ratio(image, center, radius):
    x, y = int(center[0]), int(center[1])
    box = image.crop((x - radius, y - radius, x + radius, y + radius))
    data = box.tobytes()
    dark = sum(1 for value in data if value < 128)
    return dark / max(1, len(data))


def _locate_anchor(blurred, expected, search=ANCHOR_SEARCH, threshold=ANCHOR_THRESHOLD):
    left = max(0, expected[0] - search)
    top = max(0, expected[1] - search)
    right = min(blurred.width, expected[0] + search + 1)
    bottom = min(blurred.height, expected[1] + search + 1)
    if right <= left or bottom <= top:
        return None
    window = blurred.crop((left, top, right, bottom))
    data = window.tobytes()
    strongest = max(data)
    if strongest < threshold:
        return None
    index = data.index(strongest)
    return (left + index % window.width, top + index // window.width)


def _alignment_reason(image, geometry):
    anchors = geometry.get("anchors")
    if not anchors:
        return None
    from PIL import ImageFilter

    radius = int(geometry.get("anchor_radius", 30))
    dark = image.point(lambda value: 255 if value < 128 else 0)
    blurred = dark.filter(ImageFilter.BoxBlur(radius))
    detected = [_locate_anchor(blurred, tuple(anchor)) for anchor in anchors]
    found = [value for value in detected if value is not None]
    if not found:
        return None
    if len(found) != len(anchors):
        return ALIGNMENT_UNCERTAIN
    for anchor, value in zip(anchors, detected):
        if abs(value[0] - anchor[0]) > ANCHOR_TOLERANCE or abs(value[1] - anchor[1]) > ANCHOR_TOLERANCE:
            return ALIGNMENT_UNCERTAIN
    return None


def extract_marks(content, *, media_type, template_id, slots, learner_candidates=None):
    candidates = list(learner_candidates or [])
    result = {"engine": EXTRACTION_ENGINE, "template_id": template_id, "status": READY, "reason": None,
              "pages": [], "regions": []}
    if len(candidates) > 1:
        return {**result, "status": NEEDS_REVIEW, "reason": "LEARNER_AMBIGUOUS"}
    if not candidates:
        return {**result, "status": NEEDS_REVIEW, "reason": "LEARNER_UNKNOWN"}
    geometry = OMR_TEMPLATES.get(template_id)
    if geometry is None:
        return {**result, "status": NEEDS_REVIEW, "reason": "TEMPLATE_UNSUPPORTED"}
    require(isinstance(slots, list) and bool(slots), "PAPER_ITEMS", "Danh sách ô trả lời trống.", 422)
    try:
        images = _open_images(content, media_type)
    except DomainError as error:
        return {**result, "status": NEEDS_REVIEW, "reason": error.code}
    for page in sorted({int(slot["page"]) for slot in slots}):
        if page < 1 or page > len(images):
            return {**result, "status": NEEDS_REVIEW, "reason": "PAGE_MISSING"}
    for index, image in enumerate(images, start=1):
        width, height = image.size
        result["pages"].append({"page_index": index, "width": width, "height": height})
    for image in images:
        alignment = _alignment_reason(image, geometry)
        if alignment is not None:
            return {**result, "status": NEEDS_REVIEW, "reason": alignment}
    reason = None
    for slot in slots:
        page_index = int(slot["page"])
        row = int(slot["row"])
        image = images[page_index - 1]
        ratios = [_fill_ratio(image, bubble_center(template_id, row, choice), geometry["radius"])
                  for choice in range(geometry["choices"])]
        best = max(ratios)
        choice_index = ratios.index(best)
        ordered = sorted(ratios, reverse=True)
        second = ordered[1] if len(ordered) > 1 else 0.0
        confidence = min(0.99, round(float(best), 4))
        center = bubble_center(template_id, row, choice_index)
        radius = geometry["radius"]
        bbox = [center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius]
        raw_text = ""
        if not math.isfinite(confidence):
            reason = reason or "NONFINITE_CONFIDENCE"
            confidence = 0.0
        elif best < UNCERTAIN_FLOOR:
            reason = reason or "SYMBOL_UNCERTAIN"
            confidence = min(confidence, 0.1)
        elif best < SYMBOL_FLOOR:
            reason = reason or "SYMBOL_UNCERTAIN"
        elif second >= SYMBOL_FLOOR and best - second < AMBIGUOUS_MARGIN:
            reason = reason or "SYMBOL_AMBIGUOUS"
        else:
            raw_text = CHOICE_LABELS[choice_index]
            confidence = best
        result["regions"].append({"page": page_index, "row": row, "bbox": bbox,
                                  "question_id": str(slot["question_id"]), "raw_text": raw_text,
                                  "confidence": confidence, "choice": choice_index})
    if reason:
        result["status"] = NEEDS_REVIEW
        result["reason"] = reason
    return result


def validate_extraction(result):
    for region in result.get("regions", []):
        confidence = region.get("confidence")
        require(isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
                and math.isfinite(float(confidence)), "NONFINITE_CONFIDENCE",
                "Độ tin cậy không hợp lệ; cần rà soát thủ công.", 422)
    return result


def run_extraction_subprocess(request, timeout=120):
    command = [sys.executable, "-m", "khtn.application.paper_assessments", "--extract"]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True)
    try:
        stdout, stderr = process.communicate(json.dumps(request), timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise DomainError("PAPER_EXTRACT_TIMEOUT", "Quá thời gian trích xuất bản giấy.", 409)
    require(process.returncode == 0, "PAPER_EXTRACT_FAILED", "Tiến trình trích xuất thất bại.", 500,
            [{"field": "stderr", "code": "process"}])
    result = json.loads(stdout)
    identity = {"pid": process.pid, "argv": command, "returncode": process.returncode,
                "engine": EXTRACTION_ENGINE, "stderr_bytes": len(stderr)}
    return result, identity


def _object_view(row):
    return {"object_id": str(row["id"]), "sha256": row["sha256"], "byte_size": row["byte_size"],
            "media_type": row["media_type"], "created_at": row["created_at"].isoformat()}


def store_object(c, principal, *, content, media_type):
    require_teacher(c, principal, "import")
    require(isinstance(content, (bytes, bytearray)) and 0 < len(content) <= MAX_PAPER_BYTES,
            "PAPER_UPLOAD_SIZE", "Kích thước bản quét không hợp lệ.", 422)
    require(media_type in ALLOWED_MEDIA_TYPES, "PAPER_MEDIA_TYPE", "Định dạng bản quét không được hỗ trợ.", 422)
    payload = bytes(content)
    _open_images(payload, media_type)
    digest = hashlib.sha256(payload).hexdigest()
    existing = c.execute("SELECT * FROM paper_import_objects WHERE tenant_id=%s AND sha256=%s",
                         (principal.tenant_id, digest)).fetchone()
    if existing is not None:
        return _object_view(existing)
    object_id = uuid4()
    row = c.execute(
        """INSERT INTO paper_import_objects(tenant_id,id,actor_id,sha256,content,byte_size,media_type)
           VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (principal.tenant_id, object_id, principal.user_id, digest, payload, len(payload), media_type),
    ).fetchone()
    return _object_view(row)


def _load_object(c, principal, object_id):
    row = c.execute("SELECT * FROM paper_import_objects WHERE tenant_id=%s AND id=%s",
                    (principal.tenant_id, as_uuid(object_id))).fetchone()
    require(row is not None, "PAPER_SCOPE", "Không có quyền truy cập bản quét.", 403)
    return row


def _load_import(c, principal, import_id, lock=False):
    row = c.execute("SELECT * FROM paper_imports WHERE tenant_id=%s AND id=%s"
                    + (" FOR UPDATE" if lock else ""),
                    (principal.tenant_id, as_uuid(import_id))).fetchone()
    require(row is not None, "PAPER_SCOPE", "Không có quyền truy cập lượt nhập.", 403)
    return row


def _normalise_slots(c, assignment, raw_items):
    require(isinstance(raw_items, list) and bool(raw_items), "PAPER_ITEMS", "Danh sách câu hỏi trống.", 422)
    assignment_questions = {str(as_uuid(value)) for value in assignment["question_ids"]}
    slots, seen_regions, seen_questions = [], set(), set()
    for item in raw_items:
        question_id = str(as_uuid(item.get("question_id")))
        page, row = int(item.get("page")), int(item.get("row"))
        require(question_id in assignment_questions, "PAPER_ASSIGNMENT",
                "Câu hỏi không thuộc bài tập được giao.", 422)
        require(question_id not in seen_questions, "PAPER_DUPLICATE_ITEM", "Câu hỏi bị lặp.", 422)
        require((page, row) not in seen_regions, "PAPER_DUPLICATE_REGION", "Vùng trả lời bị lặp.", 422)
        seen_questions.add(question_id)
        seen_regions.add((page, row))
        slots.append({"question_id": question_id, "page": page, "row": row})
    return slots


def _import_view(c, row, replayed=False):
    pages = c.execute("SELECT * FROM paper_import_pages WHERE tenant_id=%s AND import_id=%s "
                      "ORDER BY extraction_revision,page_index",
                      (row["tenant_id"], row["id"])).fetchall()
    revision = c.execute("SELECT * FROM paper_transcription_revisions WHERE tenant_id=%s AND import_id=%s "
                         "ORDER BY revision DESC LIMIT 1", (row["tenant_id"], row["id"])).fetchone()
    return {"id": str(row["id"]), "status": row["status"], "class_id": str(row["class_id"]),
            "assignment_id": str(row["assignment_id"]), "template_id": row["template_id"],
            "object_id": str(row["object_id"]), "object_sha256": row["object_sha256"],
            "page_count": row["page_count"], "expected_items": row["expected_items"],
            "extraction_revision": row["extraction_revision"], "review_revision": row["review_revision"],
            "learner_id": str(row["learner_id"]) if row["learner_id"] else None,
            "failure_reason": row["failure_reason"],
            "pages": [{"page_index": page["page_index"], "width": page["width"], "height": page["height"],
                       "regions": page["regions"], "extraction_revision": page["extraction_revision"],
                       "engine": page["engine"]} for page in pages],
            "transcription": _revision_view(revision) if revision else None,
            "replayed": replayed}


def _revision_view(row):
    return {"revision": row["revision"], "learner_id": str(row["learner_id"]), "items": row["items"],
            "corrected": row["corrected"], "reviewer_id": str(row["reviewer_id"]),
            "source_sha256": row["source_sha256"], "created_at": row["created_at"].isoformat()}


def admit_import(c, principal, body):
    require_teacher(c, principal, "import")
    class_id, assignment_id = as_uuid(body.get("class_id")), as_uuid(body.get("assignment_id"))
    object_row = _load_object(c, principal, body.get("object_id"))
    authorize_class(c, principal, class_id, "import")
    assignment = c.execute("SELECT * FROM assignments WHERE tenant_id=%s AND id=%s",
                           (principal.tenant_id, assignment_id)).fetchone()
    require(assignment is not None and assignment["class_id"] == class_id, "PAPER_ASSIGNMENT",
            "Bài tập không thuộc lớp được phép.", 422)
    slots = _normalise_slots(c, assignment, body.get("expected_items"))
    template_id = body.get("template_id")
    derived = SUPPORTED_TEMPLATES.get(template_id, {}).get("page_count")
    page_count = int(body.get("page_count") or derived or max(slot["page"] for slot in slots))
    require(page_count > 0, "PAPER_PAGES", "Số trang không hợp lệ.", 422)
    learner_id = body.get("learner_id")
    if learner_id is not None:
        learner_id = as_uuid(learner_id)
        ensure_enrolled(c, principal.tenant_id, learner_id, class_id)
    key = body.get("idempotency_key")
    require(isinstance(key, str) and 1 <= len(key) <= 128, "IDEMPOTENCY_KEY_REQUIRED",
            "Yêu cầu cần mã thao tác hợp lệ.", 400)
    payload_hash = _payload_hash({"class_id": str(class_id), "assignment_id": str(assignment_id),
                                  "object_id": str(object_row["id"]), "template_id": template_id,
                                  "page_count": page_count, "learner_id": str(learner_id) if learner_id else None,
                                  "expected_items": slots, "idempotency_key": key})
    existing = c.execute("SELECT * FROM paper_imports WHERE tenant_id=%s AND actor_id=%s AND idempotency_key=%s"
                         + " FOR UPDATE", (principal.tenant_id, principal.user_id, key)).fetchone()
    if existing is not None:
        require(existing["payload_hash"] == payload_hash, "IDEMPOTENCY_CONFLICT",
                "Mã thao tác đã được dùng với nội dung khác.", 409)
        return _import_view(c, existing, replayed=True)
    import_id = uuid4()
    row = c.execute(
        """INSERT INTO paper_imports(tenant_id,id,actor_id,class_id,assignment_id,template_id,template_version,
             object_id,object_sha256,page_count,expected_items,status,learner_id,idempotency_key,payload_hash)
           VALUES(%s,%s,%s,%s,%s,%s,1,%s,%s,%s,%s,'QUEUED',%s,%s,%s) RETURNING *""",
        (principal.tenant_id, import_id, principal.user_id, class_id, assignment_id, template_id,
         object_row["id"], object_row["sha256"], page_count, Jsonb(slots), learner_id, key, payload_hash),
    ).fetchone()
    job = jobs.enqueue(c, principal, class_id, "PAPER_EXTRACT",
                       {"import_id": str(import_id), "object_id": str(object_row["id"])})
    view = _import_view(c, row)
    view["job_id"] = job["id"]
    return view


def get_import(c, principal, import_id):
    row = _load_import(c, principal, import_id)
    return _import_view(c, row)


def patch_transcription(c, principal, import_id, body):
    require_teacher(c, principal, "import")
    row = _load_import(c, principal, import_id, lock=True)
    authorize_class(c, principal, row["class_id"], "import")
    require(row["extraction_revision"] >= 1, "PAPER_REVIEW_REQUIRED",
            "Bản giấy chưa được trích xuất.", 409)
    expected = body.get("expected_revision")
    require(isinstance(expected, int) and not isinstance(expected, bool) and expected >= 0, "PAPER_REVISION",
            "Số bản hiệu chỉnh không hợp lệ.", 422)
    require(expected == row["review_revision"], "PAPER_REVISION_CONFLICT",
            "Bản nhập đã thay đổi; hãy tải lại.", 409)
    learner_id = as_uuid(body.get("learner_id"))
    ensure_enrolled(c, principal.tenant_id, learner_id, row["class_id"])
    expected_questions = {str(as_uuid(slot["question_id"])) for slot in row["expected_items"]}
    items, seen = [], set()
    for item in body.get("items") or []:
        question_id = str(as_uuid(item.get("question_id")))
        text = item.get("corrected_text")
        require(question_id in expected_questions, "PAPER_INVENTORY", "Câu trả lời không khớp bản trích xuất.", 422)
        require(question_id not in seen, "PAPER_DUPLICATE_ITEM", "Câu hỏi bị lặp.", 422)
        require(isinstance(text, str) and len(text.strip()) >= 2, "PAPER_ITEM_TEXT",
                "Nội dung hiệu chỉnh không hợp lệ.", 422)
        seen.add(question_id)
        items.append({"question_id": question_id, "source_region_id": item.get("source_region_id"),
                      "corrected_text": text.strip()})
    require(seen == expected_questions and len(items) == len(expected_questions), "PAPER_INVENTORY",
            "Bản hiệu chỉnh thiếu câu trả lời.", 422)
    revision = row["review_revision"] + 1
    inserted = c.execute(
        """INSERT INTO paper_transcription_revisions(tenant_id,id,import_id,revision,learner_id,items,corrected,
             reviewer_id,source_sha256) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (principal.tenant_id, uuid4(), row["id"], revision, learner_id, Jsonb(items),
         bool(body.get("corrected")), principal.user_id, row["object_sha256"]),
    ).fetchone()
    c.execute("UPDATE paper_imports SET review_revision=%s,learner_id=%s,status='REVIEWABLE',updated_at=now() "
              "WHERE tenant_id=%s AND id=%s", (revision, learner_id, principal.tenant_id, row["id"]))
    return _revision_view(inserted)


def _png_bytes(image):
    buffer = io.BytesIO()
    image.convert("L").save(buffer, format="PNG")
    return buffer.getvalue()


def page_image(c, principal, import_id, page_index):
    row = _load_import(c, principal, import_id)
    authorize_class(c, principal, row["class_id"], "read")
    object_row = _load_object(c, principal, row["object_id"])
    images = _open_images(object_row["content"], object_row["media_type"])
    index = int(page_index)
    require(1 <= index <= len(images), "PAPER_PAGE", "Trang bản quét không tồn tại.", 404)
    return _png_bytes(images[index - 1])


def region_crop(c, principal, import_id, question_id):
    row = _load_import(c, principal, import_id)
    authorize_class(c, principal, row["class_id"], "read")
    wanted = str(as_uuid(question_id))
    pages = c.execute("SELECT * FROM paper_import_pages WHERE tenant_id=%s AND import_id=%s "
                      "ORDER BY extraction_revision DESC,page_index",
                      (principal.tenant_id, row["id"])).fetchall()
    target, bbox = None, None
    for page in pages:
        for region in page["regions"] or []:
            if str(region.get("question_id")) == wanted:
                target, bbox = page, region.get("bbox")
                break
        if bbox is not None:
            break
    require(bbox is not None, "PAPER_REGION", "Không tìm thấy vùng trả lời.", 404)
    object_row = _load_object(c, principal, row["object_id"])
    images = _open_images(object_row["content"], object_row["media_type"])
    image = images[target["page_index"] - 1]
    pad = 24
    left = max(0, int(bbox[0]) - pad)
    top = max(0, int(bbox[1]) - pad)
    right = min(image.width, int(bbox[2]) + pad)
    bottom = min(image.height, int(bbox[3]) + pad)
    crop = image.crop((left, top, right, bottom))
    if crop.width < 140:
        factor = max(1, 140 // max(1, crop.width))
        crop = crop.resize((crop.width * factor, crop.height * factor))
    return _png_bytes(crop)


def import_results(c, principal, import_id):
    require_teacher(c, principal, "read")
    row = _load_import(c, principal, import_id)
    authorize_class(c, principal, row["class_id"], "read")
    bindings = c.execute(
        """SELECT b.revision,b.learner_id,b.submission_id,s.question_id,s.status AS submission_status,
                  e.id AS evaluation_id,e.total_score,e.max_score,e.state AS evaluation_state,
                  e.confidence_score,e.feedback_text
           FROM paper_submission_bindings b
           JOIN student_submissions s ON s.tenant_id=b.tenant_id AND s.id=b.submission_id
           LEFT JOIN student_evaluations e ON e.tenant_id=s.tenant_id AND e.submission_id=s.id
           WHERE b.tenant_id=%s AND b.import_id=%s ORDER BY s.question_id""",
        (principal.tenant_id, row["id"])).fetchall()
    submissions = []
    for binding in bindings:
        submissions.append({
            "revision": binding["revision"], "learner_id": str(binding["learner_id"]),
            "submission_id": str(binding["submission_id"]), "question_id": str(binding["question_id"]),
            "submission_status": binding["submission_status"],
            "evaluation_id": str(binding["evaluation_id"]) if binding["evaluation_id"] else None,
            "total_score": float(binding["total_score"]) if binding["total_score"] is not None else None,
            "max_score": float(binding["max_score"]) if binding["max_score"] is not None else None,
            "state": binding["evaluation_state"],
            "confidence_score": float(binding["confidence_score"]) if binding["confidence_score"] is not None else None,
            "feedback_text": binding["feedback_text"],
        })
    return {"import_id": str(row["id"]), "review_revision": row["review_revision"],
            "learner_id": str(row["learner_id"]) if row["learner_id"] else None,
            "status": row["status"], "submissions": submissions}


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--extract"]:
        request = json.loads(sys.stdin.read())
        content = base64.b64decode(request["content_b64"])
        result = extract_marks(content, media_type=request["media_type"], template_id=request["template_id"],
                               slots=request["slots"], learner_candidates=request.get("learner_candidates"))
        sys.stdout.write(json.dumps(result))
        return 0
    sys.stderr.write("unsupported paper extractor command\n")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
