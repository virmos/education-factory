"""Conservative, independently checkable cloze grounding; ranking is never support."""

import hashlib
import json
import re
import unicodedata

PROMPT_VERSION = "selected-sources-cloze-v1"
VERIFIER_VERSION = "exact-reconstruction-v2"
SCIENTIFIC_BINDING_VERSION = "scientific-binding-v1"
COVERAGE_RECEIPT_VERSION = "content-coverage-v1"
BINDING_KINDS = ("EXACT_EXTRACT", "REVIEWED_PARAPHRASE", "VERIFIED_CALCULATION", "SAFETY_PROCEDURE")
PARAPHRASE_KINDS = ("REVIEWED_PARAPHRASE", "SAFETY_PROCEDURE")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
COVERAGE_META_KEYS = {"schema_version", "id", "concept_id", "curriculum_version", "locale", "language"}
STOP = {"the", "is", "a", "an", "of", "in", "on", "and", "to", "la", "cua", "va", "nhung", "mot", "cac"}


def tokens(text):
    text = "".join(
        c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c)
    ).replace("đ", "d")
    return set(re.findall(r"[^\W_]+", text, re.UNICODE)) - STOP


def rank(passages, topic):
    wanted = tokens(topic)
    scored = [(len(tokens(p["text"]) & wanted), p) for p in passages]
    return [p for score, p in sorted(scored, key=lambda x: (-x[0], str(x[1]["id"]))) if score > 0]


def validate_citations(citations, passages):
    by_id = {str(p["id"]): p for p in passages}
    if not citations:
        return {"supported": False, "reason": "NO_SUPPORTED_MATCH", "verifier_version": VERIFIER_VERSION}
    for cite in citations:
        p = by_id.get(str(cite.get("passage_id")))
        if (
            not p
            or str(p["version_id"]) != cite.get("version_id")
            or str(p["document_id"]) != cite.get("document_id")
        ):
            return {"supported": False, "reason": "CITATION_NOT_FOUND", "verifier_version": VERIFIER_VERSION}
        if cite.get("location") != p["location"]:
            return {
                "supported": False,
                "reason": "CITATION_LOCATION_MISMATCH",
                "verifier_version": VERIFIER_VERSION,
            }
        if cite.get("passage_sha256") != p["sha256"]:
            return {
                "supported": False,
                "reason": "CITATION_HASH_MISMATCH",
                "verifier_version": VERIFIER_VERSION,
            }
        excerpt = cite.get("excerpt", "")
        if (
            not excerpt
            or excerpt not in p["text"]
            or hashlib.sha256(p["text"].encode()).hexdigest() != p["sha256"]
        ):
            return {"supported": False, "reason": "EXCERPT_MISMATCH", "verifier_version": VERIFIER_VERSION}
    return {"supported": True, "reason": "EXACT_CITATIONS", "verifier_version": VERIFIER_VERSION}


def validate(content, citations, passages):
    integrity = validate_citations(citations, passages)
    if not integrity["supported"]:
        return integrity
    for cite in citations:
        excerpt = cite["excerpt"]
        # Restrict local emission to an exact reconstruction task. A retrieved
        # answer sharing words with a question is deliberately insufficient.
        question = content.get("question", "")
        prefix = next(
            (x for x in ("Complete the sentence: ", "Điền phần còn thiếu: ") if question.startswith(x)), None
        )
        if not prefix:
            return {
                "supported": False,
                "reason": "QUESTION_SUPPORT_UNVERIFIED",
                "verifier_version": VERIFIER_VERSION,
            }
        stem = question[len(prefix) :]
        answer = content.get("answer", "")
        if stem.count("____") != 1 or not answer or stem.replace("____", answer) != excerpt:
            return {"supported": False, "reason": "ANSWER_NOT_ENTAILED", "verifier_version": VERIFIER_VERSION}
        explanation = content.get("explanation", "")
        if explanation != excerpt:
            return {
                "supported": False,
                "reason": "EXPLANATION_NOT_ENTAILED",
                "verifier_version": VERIFIER_VERSION,
            }
        choices = content.get("choices", [])
        if choices and (answer not in choices or len(set(choices)) != len(choices)):
            return {"supported": False, "reason": "INVALID_CHOICES", "verifier_version": VERIFIER_VERSION}
    return {
        "supported": True,
        "reason": "EXACT_SOURCE_RECONSTRUCTION",
        "verifier_version": VERIFIER_VERSION,
        "scope": "Verifies a source reconstruction exercise, not the truth of the uploaded book.",
    }


def generate(passages, settings):
    if settings.cognitive_depth not in {"RECALL", "UNDERSTAND"} or settings.format == "TRUE_FALSE":
        return [], "LOCAL_FORMAT_OR_DEPTH_UNSUPPORTED"
    ranked = rank(passages, settings.topic)
    results = []
    seen = set()
    for p in ranked:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", p["text"]):
            sentence = sentence.strip()
            words = list(re.finditer(r"\S+", sentence))
            if (
                len(words) < 5
                or len(sentence) > 500
                or not (tokens(sentence) & tokens(settings.topic))
                or sentence in seen
            ):
                continue
            # A broad opaque blank prevents inventing an unsupported factual claim.
            start = words[max(2, len(words) // 2)].start()
            answer = sentence[start:]
            prompt = (
                ("Điền phần còn thiếu: " if settings.language == "vi" else "Complete the sentence: ")
                + sentence[:start]
                + "____"
            )
            choices = []
            if settings.format == "MULTIPLE_CHOICE":
                # Distractors are explicitly AI additions, never source assertions.
                choices = [
                    answer,
                    "Không có thông tin này." if settings.language == "vi" else "This information is absent.",
                    "Tất cả đều đúng." if settings.language == "vi" else "All options are correct.",
                ]
                if len(set(choices)) < 3:
                    continue
            content = {
                "question": prompt,
                "answer": answer,
                "explanation": sentence,
                "choices": choices,
                "additions": "AI-authored cloze wording and distractors; answer and explanation quote the source.",
            }
            citation = {
                "document_id": str(p["document_id"]),
                "version_id": str(p["version_id"]),
                "passage_id": str(p["id"]),
                "document_revision": p["document_revision"],
                "location": p["location"],
                "excerpt": sentence,
                "passage_sha256": p["sha256"],
            }
            results.append({"content": content, "citations": [citation]})
            seen.add(sentence)
            if len(results) >= settings.count:
                return results, None
    return results, "INSUFFICIENT_SELECTED_SOURCE_INFORMATION" if len(results) < settings.count else None


def canonical_claim_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def claim_sha256(claim) -> str:
    payload = {key: value for key, value in claim.items() if key != "sha256"}
    return hashlib.sha256(canonical_claim_bytes(payload)).hexdigest()


def verify_claim_digest(claim) -> dict:
    if not isinstance(claim, dict):
        return {"valid": False, "reason": "CLAIM_INVALID"}
    declared = claim.get("sha256")
    if not isinstance(declared, str) or HEX64.fullmatch(declared) is None:
        return {"valid": False, "reason": "DIGEST_FORMAT"}
    if claim_sha256(claim) != declared:
        return {"valid": False, "reason": "DIGEST_MISMATCH"}
    return {"valid": True, "reason": "DIGEST_MATCH", "sha256": declared}


def admit_source(source) -> dict:
    if not isinstance(source, dict) or not source.get("source_id"):
        return {"admitted": False, "reason": "SOURCE_INVALID"}
    declared = source.get("sha256")
    if not isinstance(declared, str) or HEX64.fullmatch(declared) is None:
        return {"admitted": False, "reason": "DIGEST_FORMAT"}
    if source.get("canonical_claim") is not None:
        actual = hashlib.sha256(canonical_claim_bytes(source["canonical_claim"])).hexdigest()
    elif isinstance(source.get("text"), str):
        actual = hashlib.sha256(source["text"].encode()).hexdigest()
    else:
        return {"admitted": False, "reason": "SOURCE_BYTES_MISSING"}
    if actual != declared:
        return {"admitted": False, "reason": "DIGEST_MISMATCH"}
    if source.get("revoked") is True:
        return {"admitted": False, "reason": "SOURCE_REVOKED"}
    return {"admitted": True, "reason": "DIGEST_MATCH", "sha256": declared}


def collect_text_fields(output):
    fields = []
    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                child = f"{path}.{key}" if path else key
                if key in COVERAGE_META_KEYS:
                    continue
                walk(value, child)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]")
        elif isinstance(node, str) and len(node.strip()) >= 3:
            fields.append((path, node))
    walk(output, "")
    return fields


def _source_index(sources):
    if isinstance(sources, dict):
        return {source["source_id"]: source for source in sources.values()}
    return {source["source_id"]: source for source in sources}


def _exact_extract(binding, sources):
    for locator in binding.get("source_locators", []):
        source = sources.get(locator.get("source_id"))
        if not source or admit_source(source)["admitted"] is False:
            return "SOURCE_NOT_ADMITTED"
        text = source.get("text", "")
        span = locator.get("span") or {}
        start, end = span.get("start"), span.get("end")
        if not isinstance(start, int) or not isinstance(end, int) or not 0 <= start < end <= len(text):
            return "SPAN_INVALID"
        if text[start:end] != locator.get("quote"):
            return "EXTRACT_MISMATCH"
    return None


def _verified_calculation(binding):
    derivation = binding.get("derivation") or {}
    for field in ("operation", "version", "inputs", "units", "result", "reviewed_receipt"):
        if not derivation.get(field):
            return "CALCULATION_INCOMPLETE"
    if derivation.get("reviewed") is not True:
        return "CALCULATION_NOT_REVIEWED"
    return None


def _paraphrase(binding, output_text, registry):
    receipt = binding.get("support_review_receipt") or {}
    current = hashlib.sha256(output_text.encode()).hexdigest()
    if receipt.get("output_sha256") != current:
        return "PARAPHRASE_OUTPUT_CHANGED"
    reviewer = (registry or {}).get("reviewers", {}).get(receipt.get("reviewer_id"))
    if not reviewer or reviewer.get("active") is not True or reviewer.get("independent") is not True:
        return "PARAPHRASE_REVIEW_UNAUTHORIZED"
    if receipt.get("source_manifest_hash") != binding.get("source_manifest_hash"):
        return "PARAPHRASE_SOURCE_MISMATCH"
    for locator in binding.get("source_locators", []):
        source = (binding.get("_sources") or {}).get(locator.get("source_id"))
        if source and source.get("revoked") is True:
            return "SOURCE_REVOKED"
    return None


def evaluate_grounding(output, bindings, sources, registry=None, previous_revision=None):
    index = _source_index(sources)
    for source in index.values():
        source.setdefault("_admitted", admit_source(source)["admitted"])
    fields = collect_text_fields(output)
    field_map = dict(fields)
    binding_by_path = {}
    records = []
    for binding in bindings or []:
        path = binding.get("output_field_path")
        kind = binding.get("kind")
        record = {"path": path, "kind": kind, "reasons": [], "admitted": False}
        if kind not in BINDING_KINDS:
            record["reasons"].append("UNKNOWN_BINDING_KIND")
        if path not in field_map:
            record["reasons"].append("OUTPUT_FIELD_MISSING")
        if not binding.get("claim_ids"):
            record["reasons"].append("UNCITED")
        for claim in binding.get("claims", []):
            digest = verify_claim_digest(claim)
            if not digest["valid"]:
                record["reasons"].append(digest["reason"])
        if kind == "EXACT_EXTRACT":
            reason = _exact_extract(binding, index)
            if reason:
                record["reasons"].append(reason)
        elif kind == "VERIFIED_CALCULATION":
            reason = _verified_calculation(binding)
            if reason:
                record["reasons"].append(reason)
        elif kind in PARAPHRASE_KINDS:
            binding["_sources"] = index
            reason = _paraphrase(binding, field_map.get(path, ""), registry)
            if reason:
                record["reasons"].append(reason)
        record["admitted"] = not record["reasons"] and not binding.get("contradicted")
        if binding.get("contradicted"):
            record["reasons"].append("CONTRADICTED_CLAIM")
        binding_by_path.setdefault(path, []).append(record)
        records.append(record)
    uncovered = []
    uncited = 0
    for path, text_value in fields:
        entries = binding_by_path.get(path)
        if not entries:
            uncovered.append(path)
            continue
        if not any(entry["admitted"] for entry in entries):
            uncovered.append(path)
        if any("UNCITED" in entry["reasons"] for entry in entries):
            uncited += 1
    supported = len(fields) - len(uncovered)
    publish_allowed = not uncovered and all(entry["admitted"] for entry in records) and bool(fields)
    coverage = {
        "version": COVERAGE_RECEIPT_VERSION,
        "denominator": len(fields),
        "supported": supported,
        "unsupported": len(uncovered),
        "uncited": uncited,
        "uncovered_fields": uncovered,
    }
    return {
        "version": SCIENTIFIC_BINDING_VERSION,
        "status": "ADMITTED" if publish_allowed else "NEEDS_REVIEW",
        "publish_allowed": publish_allowed,
        "coverage": coverage,
        "bindings": records,
        "previous_revision": previous_revision,
        "retained_revision": previous_revision,
        "limitation": "Structural citation integrity and semantic support are separate; reviewer assertion alone is not evidence.",
    }
