"""The exact bounded source packet is the authority for returned provider citations."""

import hashlib
import json
from khtn.domain.errors import DomainError
from khtn.library.grounding import rank


def packet(passages, topic, char_limit):
    remaining = char_limit
    included = []
    # Rank within the authorized selection, then keep whole stable passages.
    for p in rank(passages, topic):
        if len(p["text"]) > remaining:
            continue
        included.append(
            {
                k: str(p[k]) if k in {"id", "document_id", "version_id"} else p[k]
                for k in [
                    "id",
                    "document_id",
                    "version_id",
                    "document_revision",
                    "text",
                    "location",
                    "sha256",
                ]
            }
        )
        remaining -= len(p["text"])
    manifest = [
        {k: p[k] for k in ["id", "document_id", "version_id", "sha256", "location"]} for p in included
    ]
    digest = hashlib.sha256(
        json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
    return included, {
        "sha256": digest,
        "passages": manifest,
        "characters": char_limit - remaining,
        "selected_count": len(passages),
        "included_count": len(included),
        "omitted_count": len(passages) - len(included),
        "retrieval_version": "bounded-ranked-passages-v1",
    }


def canonical_citations(citations, context):
    by_id = {str(p["id"]): p for p in context}
    result = []
    for cite in citations:
        passage = by_id.get(str(cite.get("passage_id")))
        if (
            not passage
            or cite.get("document_id") != passage["document_id"]
            or cite.get("version_id") != passage["version_id"]
        ):
            raise DomainError(
                "CITATION_OUTSIDE_MODEL_CONTEXT", "AI trích dẫn đoạn không có trong ngữ cảnh đã gửi.", 422
            )
        if "location" in cite and cite["location"] != passage["location"]:
            raise DomainError("CITATION_LOCATION_MISMATCH", "Vị trí trích dẫn không khớp nguồn.", 422)
        if "passage_sha256" in cite and cite["passage_sha256"] != passage["sha256"]:
            raise DomainError("CITATION_HASH_MISMATCH", "Mã kiểm tra đoạn trích không khớp nguồn.", 422)
        excerpt = cite.get("excerpt")
        if not isinstance(excerpt, str) or not excerpt or excerpt not in passage["text"]:
            raise DomainError("EXCERPT_MISMATCH", "Đoạn trích không khớp nội dung nguồn.", 422)
        result.append(
            {
                "document_id": passage["document_id"],
                "version_id": passage["version_id"],
                "passage_id": passage["id"],
                "document_revision": passage["document_revision"],
                "location": passage["location"],
                "passage_sha256": passage["sha256"],
                "excerpt": excerpt,
            }
        )
    return result
