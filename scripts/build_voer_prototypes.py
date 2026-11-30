"""Build an auditable prototype catalog from candidate VOER pages.

This is an enrichment experiment for retrieval vocabulary.  It deliberately
does not turn a web page into an accepted label, a curriculum decision, or a
training record: every added prototype retains page/hash provenance and the
catalog remains development-only until a subject reviewer and legal review
clear the source.
"""

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


# These are intentionally narrow, topic-specific excerpts.  The mapping is a
# hypothesis for retrieval coverage, not a claim that a page is an official
# KHTN8 source.  A future reviewed mapping should be supplied as a new script
# revision and produce a new catalog id.
MAPPING = {
    "chemical_reaction": {
        "page_id": "voer-d88adcaa5067c833",
        "patterns": ["phản ứng hóa học", "Axit + Bazơ"],
        "reason": "reaction examples and a general acid/base reaction rule",
    },
    "acid": {
        "page_id": "voer-d88adcaa5067c833",
        "patterns": ["Axit + Bazơ", "Acid Sulfuric"],
        "reason": "acid/base reaction vocabulary",
    },
    "base": {
        "page_id": "voer-d88adcaa5067c833",
        "patterns": ["Axit + Bazơ", "Kiềm + Nước"],
        "reason": "base and reaction vocabulary",
    },
    "pressure": {
        "page_id": "voer-68c02375226027e2",
        "patterns": ["Áp suất là gì?", "1 bar = 0.1 MPa"],
        "reason": "definition and unit-conversion vocabulary",
    },
    "heat_exchange": {
        "page_id": "voer-7d54fcac81019fe0",
        "patterns": ["trao đổi nhiệt", "Nhiệt độ không khí"],
        "reason": "heat-exchange and temperature vocabulary",
    },
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sentences(text: str):
    # VOER's extracted text can be a single long line.  Keep punctuation and
    # split on sentence boundaries, while retaining short formula fragments.
    parts = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    return [part.strip() for part in parts if part.strip()]


def _snippet(sentences, pattern, *, window=1, max_chars=900):
    pattern_lower = pattern.casefold()
    hits = [i for i, sentence in enumerate(sentences) if pattern_lower in sentence.casefold()]
    if not hits:
        return None
    i = hits[0]
    selected = sentences[max(0, i - window): min(len(sentences), i + window + 1)]
    value = " ".join(selected).strip()
    return value[:max_chars].rstrip() if value else None


def build(args):
    content_bytes = args.content.read_bytes()
    base_bytes = args.base_catalog.read_bytes()
    manifest_bytes = args.manifest.read_bytes()
    content = json.loads(content_bytes)
    base = json.loads(base_bytes)
    manifest = json.loads(manifest_bytes)
    if base.get("content_id") != content.get("id"):
        raise ValueError("base catalog/content version mismatch")
    base_ids = {item["id"] for item in content["concepts"]}
    if set(base.get("prototypes", {})) != base_ids:
        raise ValueError("base catalog vocabulary mismatch")
    pages = {page["id"]: page for page in manifest.get("pages", [])}
    page_errors = manifest.get("errors", [])
    page_records = {}
    for concept_id, spec in MAPPING.items():
        if concept_id not in base_ids:
            raise ValueError(f"mapping contains unknown concept: {concept_id}")
        page = pages.get(spec["page_id"])
        if page is None:
            raise ValueError(f"mapped VOER page missing: {spec['page_id']}")
        text_path = Path(page["text_path"])
        if not text_path.exists():
            raise ValueError(f"mapped VOER text missing: {text_path}")
        if _sha256(text_path) != page["text_sha256"]:
            raise ValueError(f"mapped VOER text hash mismatch: {text_path}")
        page_records[spec["page_id"]] = page

    prototypes = {}
    enrichment = {}
    for concept in content["concepts"]:
        concept_id = concept["id"]
        original = base["prototypes"][concept_id]
        base_fields = list(original.get("fields", [original["text"]]))
        fields = list(base_fields)
        additions = []
        spec = MAPPING.get(concept_id)
        if spec:
            page = page_records[spec["page_id"]]
            sentences = _sentences(Path(page["text_path"]).read_text(encoding="utf-8"))
            for pattern in spec["patterns"]:
                snippet = _snippet(sentences, pattern)
                if snippet and snippet not in fields:
                    fields.append(snippet)
                    additions.append({
                        "text": snippet,
                        "page_id": page["id"],
                        "url": page["url"],
                        "text_sha256": page["text_sha256"],
                        "pattern": pattern,
                        "mapping_reason": spec["reason"],
                        "reviewed": False,
                    })
        prototypes[concept_id] = {
            **original,
            "base_fields": base_fields,
            "fields": fields,
            "text": "; ".join(fields),
            "external_prototypes": additions,
        }
        enrichment[concept_id] = {
            "added": len(additions),
            "page_ids": sorted({item["page_id"] for item in additions}),
            "reviewed": False,
        }

    result = {
        "id": args.id,
        "status": "EXPERIMENTAL_OPEN_SOURCE_PROTOTYPES_PENDING_REVIEW",
        "promotion_allowed": False,
        "content_id": content["id"],
        "content_sha256": hashlib.sha256(content_bytes).hexdigest(),
        "base_catalog_id": base["id"],
        "base_catalog_sha256": hashlib.sha256(base_bytes).hexdigest(),
        "voer_manifest_id": manifest.get("id"),
        "voer_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "mapping": MAPPING,
        "prototypes": prototypes,
        "enrichment": enrichment,
        "reviewed": False,
        "limitations": [
            "VOER page mappings are hypotheses and have not received KHTN8 subject review.",
            "The site default CC BY notice does not prove that every page has no exception; legal review is pending.",
            "The added text changes retrieval vocabulary only; it is not an entailment label or learner evidence.",
            "Synthetic and retired evaluation corpora remain diagnostic and cannot support promotion.",
            f"VOER acquisition recorded {len(page_errors)} fetch errors; absent pages were not silently substituted.",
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
        "enriched_concepts": sum(item["added"] > 0 for item in enrichment.values()),
        "added_prototypes": sum(item["added"] for item in enrichment.values()),
    }, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--content", type=Path, required=True)
    parser.add_argument("--base-catalog", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", required=True)
    build(parser.parse_args())
