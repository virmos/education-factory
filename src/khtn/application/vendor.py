from __future__ import annotations

from khtn.domain.errors import DomainError, require

SIMULATOR = "SIMULATOR"
VENDOR = "VENDOR"
LOCAL_SYNTHETIC = "LOCAL_SYNTHETIC"
IMPORTED = "IMPORTED"
UNSUPPORTED_SUBMISSION = "UNSUPPORTED_SUBMISSION"
DEFAULT_CAPABILITIES = frozenset({
    "roster_read", "native_assignment_read", "native_rubric_read", "native_submission_read",
    "grade_write", "grade_readback", "correction_write",
})


class DestinationTimeout(Exception):
    pass


def verify_receipt(receipt):
    require(receipt.get("destination_kind") == SIMULATOR, "VENDOR_RECEIPT_UNAVAILABLE",
            "Biên nhận vendor thật không tồn tại cục bộ.", 403)
    require(receipt.get("claim_scope") == LOCAL_SYNTHETIC, "SCOPE_VIOLATION",
            "Biên nhận mô phỏng phải giữ phạm vi LOCAL_SYNTHETIC.", 403)
    require(receipt.get("authentic_qualified") is False and receipt.get("serving_authorized") is False,
            "VENDOR_RECEIPT_UNAVAILABLE", "Biên nhận mô phỏng không được cấp quyền thật.", 403)
    return receipt


class LmsSimulator:
    destination_kind = SIMULATOR

    def __init__(self, capabilities=None):
        self.capabilities = DEFAULT_CAPABILITIES if capabilities is None else frozenset(capabilities)
        self.roster = {}
        self.mappings = {}
        self.assignments = {}
        self.submissions = {}
        self.grades = {}
        self.writes = []

    def supports(self, capability):
        return capability in self.capabilities

    def load_roster(self, entries):
        for entry in entries:
            require(bool(entry.get("external_id")), "VENDOR_ROSTER", "Danh sách đích thiếu mã ngoài.", 422)
            self.roster[str(entry["external_id"])] = dict(entry)
        return {"count": len(entries)}

    def bind_mapping(self, *, entity_type, internal_id, external_id, valid_from, valid_to=None):
        require(entity_type in {"CLASS", "STUDENT", "ASSIGNMENT", "QUESTION"}, "VENDOR_MAPPING",
                "Loại thực thể ánh xạ không hợp lệ.", 422)
        require(bool(internal_id) and bool(external_id) and bool(valid_from), "VENDOR_MAPPING",
                "Ánh xạ cần mã nội bộ, mã ngoài và hiệu lực.", 422)
        key = (entity_type, str(internal_id))
        existing = self.mappings.get(key)
        require(existing is None or existing["external_id"] == str(external_id), "VENDOR_MAPPING_CONFLICT",
                "Mã nội bộ đã ánh xạ tới một mã ngoài khác.", 409)
        record = {"entity_type": entity_type, "internal_id": str(internal_id), "external_id": str(external_id),
                  "valid_from": valid_from, "valid_to": valid_to}
        self.mappings[key] = record
        return record

    def mapping(self, entity_type, internal_id):
        record = self.mappings.get((entity_type, str(internal_id)))
        require(record is not None, "VENDOR_MAPPING", "Chưa có ánh xạ nội bộ tới đích.", 404)
        return record

    def resolve(self, entity_type, internal_id):
        return self.mapping(entity_type, internal_id)["external_id"]

    def reverse(self, entity_type, external_id):
        for (kind, _internal), record in self.mappings.items():
            if kind == entity_type and record["external_id"] == str(external_id):
                return record["internal_id"]
        raise DomainError("VENDOR_MAPPING", "Mã đích chưa được ánh xạ.", 404)

    def resolve_by_name(self, display_name):
        raise DomainError("VENDOR_MAPPING",
                          f"Không được ánh xạ mặc định theo tên hiển thị: {display_name}.", 422)

    def _require_capability(self, capability):
        require(self.supports(capability), "VENDOR_CAPABILITY",
                "Đích không hỗ trợ năng lực cần thiết.", 403)

    def _delivery_key(self, tenant_id, assignment_external_id, learner_external_id, revision):
        return (str(tenant_id), str(assignment_external_id), str(learner_external_id), int(revision))

    def _grade_record(self, tenant_id, assignment_external_id, learner_external_id, revision):
        key = self._delivery_key(tenant_id, assignment_external_id, learner_external_id, revision)
        return self.grades.get(key)

    def publish_grade(self, *, tenant_id, assignment_external_id, learner_external_id, revision, score,
                      payload_digest, idempotency_key, simulate_timeout=False):
        self._require_capability("grade_write")
        require(bool(idempotency_key) and bool(payload_digest), "VENDOR_DELIVERY_KEY",
                "Cần khóa gửi ổn định và mã băm nội dung.", 422)
        revision = int(revision)
        published = (str(tenant_id), str(assignment_external_id), str(learner_external_id))
        revisions = [stored for (tenant, assignment, learner, stored) in self.grades
                     if (tenant, assignment, learner) == published]
        if revisions and revision < max(revisions):
            raise DomainError("VENDOR_REVISION_STALE", "Bản đánh giá cũ hơn bản đã công bố.", 409)
        existing = self._grade_record(tenant_id, assignment_external_id, learner_external_id, revision)
        if existing is not None:
            require(existing["payload_digest"] == payload_digest, "VENDOR_IDEMPOTENCY",
                    "Cùng bản đánh giá nhưng khác nội dung điểm.", 409)
            return {**existing, "replayed": True}
        record = {"destination_kind": SIMULATOR, "claim_scope": LOCAL_SYNTHETIC,
                  "authentic_qualified": False, "serving_authorized": False, "tenant_id": str(tenant_id),
                  "assignment_external_id": str(assignment_external_id),
                  "learner_external_id": str(learner_external_id), "revision": revision, "score": score,
                  "payload_digest": payload_digest, "idempotency_key": idempotency_key,
                  "destination_grade_id": f"sim-grade-{len(self.grades) + 1}"}
        self.grades[self._delivery_key(tenant_id, assignment_external_id, learner_external_id, revision)] = record
        self.writes.append({"revision": revision, "payload_digest": payload_digest})
        if simulate_timeout:
            raise DestinationTimeout(record["destination_grade_id"])
        return {**record, "replayed": False}

    def read_grade(self, *, tenant_id, assignment_external_id, learner_external_id, revision):
        self._require_capability("grade_readback")
        record = self._grade_record(tenant_id, assignment_external_id, learner_external_id, revision)
        require(record is not None, "VENDOR_READBACK", "Không tìm thấy điểm tại đích.", 404)
        return record

    def reconcile_grade(self, *, tenant_id, assignment_external_id, learner_external_id, revision,
                        payload_digest):
        record = self.read_grade(tenant_id=tenant_id, assignment_external_id=assignment_external_id,
                                 learner_external_id=learner_external_id, revision=revision)
        require(record["payload_digest"] == payload_digest, "VENDOR_READBACK",
                "Điểm đọc lại tại đích không khớp nội dung gửi.", 409)
        return {**record, "reconciled": True}

    def write_count(self):
        return len(self.writes)

    def import_assignment(self, native):
        self._require_capability("native_assignment_read")
        self._require_capability("native_rubric_read")
        external_id = native.get("external_id")
        external_revision = native.get("external_revision")
        require(bool(external_id) and isinstance(external_revision, int), "VENDOR_NATIVE_ASSIGNMENT",
                "Bài tập gốc cần mã và bản sửa đổi bên ngoài.", 422)
        existing = self.assignments.get(str(external_id))
        if existing is not None:
            require(existing["external_revision"] == external_revision, "VENDOR_REVISION_CONFLICT",
                    "Bản sửa đổi bài tập gốc đã thay đổi; cần đồng bộ lại.", 409)
            return {**existing, "replayed": True}
        record = {"external_id": str(external_id), "external_revision": external_revision,
                  "local_revision": int(native.get("local_revision", 1)), "rubric": native.get("rubric"),
                  "destination_kind": SIMULATOR, "claim_scope": LOCAL_SYNTHETIC}
        self.assignments[str(external_id)] = record
        return {**record, "replayed": False}

    def import_submission(self, native):
        self._require_capability("native_submission_read")
        if native.get("format") == "LTI_EXTERNAL_TOOL":
            return {"status": UNSUPPORTED_SUBMISSION, "destination_kind": SIMULATOR,
                    "claim_scope": LOCAL_SYNTHETIC, "reason": "EXTERNAL_TOOL_UNSUPPORTED", "grade_writes": 0}
        learner_external_id = native.get("learner_external_id")
        question_external_id = native.get("question_external_id")
        source_text = native.get("source_text")
        require(bool(learner_external_id) and bool(question_external_id) and isinstance(source_text, str)
                and bool(source_text), "VENDOR_NATIVE_SUBMISSION",
                "Bài nộp gốc thiếu học sinh, câu hỏi hoặc nội dung.", 422)
        learner_id = self.reverse("STUDENT", learner_external_id)
        question_id = self.reverse("QUESTION", question_external_id)
        record = {"status": IMPORTED, "destination_kind": SIMULATOR, "claim_scope": LOCAL_SYNTHETIC,
                  "learner_id": learner_id, "question_id": question_id,
                  "assignment_external_id": native.get("assignment_external_id"),
                  "learner_external_id": str(learner_external_id),
                  "question_external_id": str(question_external_id), "source_text": source_text,
                  "grade_writes": 0}
        self.submissions[(str(learner_external_id), str(question_external_id))] = record
        return {**record, "replayed": False}
