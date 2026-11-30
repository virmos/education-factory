"""Build a topic-specific prototype catalog from the archived Wikimedia bundle.

The bundle is a rights-aware topic source, not a reviewed assessment corpus.
This script makes a retrieval-only catalog with page/revision hashes so that a
subject reviewer can audit or remove every external prototype independently.
"""

import argparse
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path


PAGE_FOR_CONCEPT = {
    "chemical_reaction": 77061,
    "conservation_mass": 79478,
    "chemical_equation": 567157,
    "mol": 75420,
    "solution": 183800,
    "acid": 5632,
    "base": 5630,
    "ph": 23842,
    "oxide": 424134,
    "salt": 12955,
    "fertilizer": 99561,
    "density": 40619,
    "pressure": 25583,
    "liquid_pressure": 58152,
    "force_moment": 24380,
    "current": 7719,
    "circuit": 9816,
    "voltage": 26547,
    "heat_energy": 54577,
    "heat_exchange": 124623,
    "body_organization": 375250,
    "locomotor": 248255,
    "digestive": 34055,
    "respiratory": 469956,
    "circulatory": 6291,
    "excretory": 15010203,
    "nervous": 206643,
    "endocrine": 42440,
    "ecosystem": 16162,
    "biodiversity": 286043,
}

# Extra terms target known diagnostic confusions while staying within the
# topic page.  They are retrieval cues, not new labels or generated examples.
EXTRA_PATTERNS = {
    "chemical_reaction": ["phản ứng hoá học", "magie"],
    "base": ["bazơ", "natri hydroxide", "chỉ thị"],
    "pressure": ["áp suất", "diện tích", "lực"],
    "heat_exchange": ["trao đổi nhiệt", "nhiệt độ cao", "cân bằng nhiệt"],
    "excretory": ["thận", "nước tiểu", "niệu đạo"],
    "nervous": ["phản xạ", "kích thích", "nơ-ron"],
    "biodiversity": ["đa dạng sinh học", "hệ sinh thái"],
}


def _sha256(value):
    return hashlib.sha256(value).hexdigest()


def _strip_wikitext(value):
    value = re.sub(r"<ref[^>]*>.*?</ref>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<[^>]+>", " ", value)
    # Remove templates in repeated passes so nested citation templates do not
    # leak markup into the prototype text.
    for _ in range(5):
        updated = re.sub(r"\{\{[^{}]*\}\}", " ", value, flags=re.S)
        if updated == value:
            break
        value = updated
    value = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", value)
    value = re.sub(r"\[\[([^\]]+)\]\]", r"\1", value)
    value = re.sub(r"\[https?://[^ ]+ ([^\]]+)\]", r"\1", value)
    value = re.sub(r"'{2,5}", "", value)
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def _sentences(value):
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", value) if part.strip()]


def _snippet(sentences, pattern, max_chars=900):
    pattern = pattern.casefold()
    for i, sentence in enumerate(sentences):
        if pattern in sentence.casefold():
            selected = sentences[max(0, i - 1): min(len(sentences), i + 2)]
            return " ".join(selected)[:max_chars].rstrip()
    return None


def build(args):
    content_bytes = args.content.read_bytes()
    base_bytes = args.base_catalog.read_bytes()
    register_bytes = args.register.read_bytes()
    raw_bytes = args.raw_bundle.read_bytes()
    content = json.loads(content_bytes)
    base = json.loads(base_bytes)
    register = json.loads(register_bytes)
    raw = json.loads(raw_bytes)
    if base.get("content_id") != content.get("id"):
        raise ValueError("base catalog/content version mismatch")
    concept_ids = {item["id"] for item in content["concepts"]}
    if concept_ids != set(PAGE_FOR_CONCEPT):
        raise ValueError("concept mapping does not cover the content vocabulary exactly")
    page_by_id = {page.get("pageid"): page for page in raw.get("query", {}).get("pages", [])}
    source_by_id = {item["id"]: item for item in register.get("sources", [])}
    prototypes = {}
    source_manifest = {}
    for concept_id, page_id in PAGE_FOR_CONCEPT.items():
        page = page_by_id.get(page_id)
        source_id = f"wikimedia-vi-page-{page_id}"
        source = source_by_id.get(source_id)
        if not page or page.get("missing") or not source:
            raise ValueError(f"missing source page/register entry for {concept_id}: {page_id}")
        revision = (page.get("revisions") or [{}])[0]
        raw_text = revision.get("slots", {}).get("main", {}).get("content", "") or ""
        raw_hash = _sha256(raw_text.encode("utf-8"))
        if raw_hash != source.get("revision_content_sha256"):
            raise ValueError(f"revision content hash mismatch for {source_id}")
        cleaned = _strip_wikitext(raw_text)
        sentences = _sentences(cleaned)
        patterns = [content_item["title"] for content_item in content["concepts"] if content_item["id"] == concept_id]
        patterns += EXTRA_PATTERNS.get(concept_id, [])
        additions = []
        seen = set()
        for pattern in patterns:
            snippet = _snippet(sentences, pattern)
            if snippet and snippet not in seen:
                seen.add(snippet)
                additions.append({
                    "text": snippet,
                    "source_id": source_id,
                    "title": source["title"],
                    "url": source["url"],
                    "revision": source["revision"],
                    "license": source["license"],
                    "revision_content_sha256": raw_hash,
                    "pattern": pattern,
                    "reviewed": False,
                })
        if not additions:
            # A page-specific first sentence is preferable to silently falling
            # back to a different concept or dropping provenance.
            if not sentences:
                raise ValueError(f"empty cleaned page for {source_id}")
            additions.append({
                "text": sentences[0][:900].rstrip(),
                "source_id": source_id,
                "title": source["title"],
                "url": source["url"],
                "revision": source["revision"],
                "license": source["license"],
                "revision_content_sha256": raw_hash,
                "pattern": "page-first-sentence-fallback",
                "reviewed": False,
            })
        original = base["prototypes"][concept_id]
        base_fields = list(original.get("fields", [original["text"]]))
        fields = base_fields + [item["text"] for item in additions]
        prototypes[concept_id] = {
            **original,
            "base_fields": base_fields,
            "fields": fields,
            "text": "; ".join(fields),
            "external_prototypes": additions,
        }
        source_manifest[concept_id] = {
            "source_id": source_id,
            "page_id": page_id,
            "revision_content_sha256": raw_hash,
            "reviewed": False,
            "prototype_count": len(additions),
        }

    result = {
        "id": args.id,
        "status": "EXPERIMENTAL_WIKIMEDIA_PROTOTYPES_PENDING_SUBJECT_REVIEW",
        "promotion_allowed": False,
        "content_id": content["id"],
        "content_sha256": _sha256(content_bytes),
        "base_catalog_id": base["id"],
        "base_catalog_sha256": _sha256(base_bytes),
        "source_register_id": register.get("id"),
        "source_register_sha256": _sha256(register_bytes),
        "source_bundle_path": ".local/source-cache/20260905/wikimedia-vi-pages-extended.json",
        "source_bundle_sha256": _sha256(raw_bytes),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_manifest": source_manifest,
        "prototypes": prototypes,
        "reviewed": False,
        "limitations": [
            "Wikimedia topic pages are evidence sources, not an official curriculum or reviewed assessment blueprint.",
            "Page text is CC BY-SA 4.0 in the source register; dataset/model redistribution remains pending legal review.",
            "External text changes retrieval vocabulary only; it is not a learner label or entailment annotation.",
            "Synthetic and retired evaluation corpora cannot support teacher-use promotion.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({
        "id": result["id"],
        "status": result["status"],
        "concepts": len(prototypes),
        "added_prototypes": sum(item["prototype_count"] for item in result["source_manifest"].values()),
    }, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--base-catalog", type=Path, required=True)
    parser.add_argument("--register", type=Path, required=True)
    parser.add_argument("--raw-bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    build(parser.parse_args())
