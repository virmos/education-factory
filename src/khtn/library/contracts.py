from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Metadata(Contract):
    subject: str = Field(default="", max_length=100)
    grade: str = Field(default="", max_length=50)
    course: str = Field(default="", max_length=100)
    book: str = Field(default="", max_length=150)
    edition: str = Field(default="", max_length=100)
    chapter: str = Field(default="", max_length=150)
    topic: str = Field(default="", max_length=150)
    tags: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def tags_bounded(self):
        if any(len(t) > 80 for t in self.tags):
            raise ValueError("Tag too long")
        return self


class Upload(Contract):
    title: str = Field(min_length=1, max_length=200)
    filename: str = Field(min_length=1, max_length=200)
    content_base64: str = Field(min_length=1, max_length=35_000_000)
    metadata: Metadata = Field(default_factory=Metadata)
    replace_document_id: UUID | None = None
    expected_revision: int | None = None


class DocumentChange(Contract):
    expected_revision: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    metadata: Metadata = Field(default_factory=Metadata)
    visibility: Literal["PRIVATE", "SCHOOL", "TEACHERS"] = "PRIVATE"
    shared_with: list[UUID] = Field(default_factory=list, max_length=100)
    state: Literal["ACTIVE", "ARCHIVED", "DELETED"] = "ACTIVE"


class Selection(Contract):
    document_id: UUID
    version_id: UUID
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    section: str = Field(default="", max_length=200)
    passage_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def page_range(self):
        if self.page_end and (not self.page_start or self.page_end < self.page_start):
            raise ValueError("Invalid page range")
        return self


class GenerationSettings(Contract):
    topic: str = Field(min_length=2, max_length=500)
    level: str = Field(min_length=1, max_length=100)
    language: Literal["vi", "en"] = "vi"
    count: int = Field(default=5, ge=1, le=20)
    format: Literal["SHORT_ANSWER", "MULTIPLE_CHOICE", "TRUE_FALSE"] = "SHORT_ANSWER"
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"
    cognitive_depth: Literal["RECALL", "UNDERSTAND", "APPLY", "ANALYZE"] = "UNDERSTAND"
    strict_sources_only: Literal[True] = True
    provider: Literal["extractive", "external"] = "extractive"


class Generate(Contract):
    selections: list[Selection] = Field(min_length=1, max_length=20)
    settings: GenerationSettings
    existing_question: str = Field(default="", max_length=4000)
    existing_answer: str = Field(default="", max_length=4000)


class QuestionContent(Contract):
    question: str = Field(min_length=1, max_length=4000)
    answer: str = Field(min_length=1, max_length=4000)
    explanation: str = Field(default="", max_length=4000)
    choices: list[str] = Field(default_factory=list, max_length=6)
    additions: str = Field(default="", max_length=4000)


class QuestionChange(Contract):
    expected_revision: int = Field(ge=1)
    content: QuestionContent


class Decision(Contract):
    expected_revision: int = Field(ge=1)
    decision: Literal["ACCEPT", "REJECT", "APPROVE"]


class Preset(Contract):
    name: str = Field(min_length=1, max_length=100)
    settings: GenerationSettings


class ScientificBinding(Contract):
    binding_version: Literal["scientific-binding-v1"] = "scientific-binding-v1"
    output_field_path: str = Field(min_length=1, max_length=500)
    output_span: dict | None = None
    output_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    kind: Literal["EXACT_EXTRACT", "REVIEWED_PARAPHRASE", "VERIFIED_CALCULATION", "SAFETY_PROCEDURE"]
    claim_ids: list[str] = Field(min_length=1)
    source_manifest_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_locators: list[dict] = Field(default_factory=list)
    support_review_receipt: dict | None = None
    derivation: dict | None = None


class ContentCoverageReceipt(Contract):
    receipt_version: Literal["content-coverage-v1"] = "content-coverage-v1"
    denominator: int = Field(ge=0)
    supported: int = Field(ge=0)
    unsupported: int = Field(ge=0)
    uncited: int = Field(ge=0)
    uncovered_fields: list[str] = Field(default_factory=list)
    status: Literal["ADMITTED", "NEEDS_REVIEW"]
