"""Fetch revision-hashed Vietnamese Wikipedia topic sources for a diagnostic corpus.

The bundle is provenance evidence only.  Wikimedia's CC BY-SA notice is
recorded with each revision, but this command never grants curriculum review,
training authorization, or model redistribution permission.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
TERMS_URL = "https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use"


CONCEPT_SOURCES = {
    "khtn8_intro_safety": [
        "An toàn phòng thí nghiệm",
        "An toàn hóa chất",
        "Dụng cụ thí nghiệm",
    ],
    "khtn8_physical_chemical_changes": [
        "Biến đổi vật lý",
        "Biến đổi hóa học",
        "Phản ứng hóa học",
    ],
    "khtn8_reaction_energy": [
        "Phản ứng tỏa nhiệt",
        "Phản ứng thu nhiệt",
        "Năng lượng hoạt hóa",
    ],
    "khtn8_stoichiometry": [
        "Phương trình hóa học",
        "Mol",
        "Định luật bảo toàn khối lượng",
    ],
    "khtn8_reaction_rate_catalyst": [
        "Tốc độ phản ứng",
        "Xúc tác",
        "Năng lượng hoạt hóa",
    ],
    "khtn8_archimedes": [
        "Lực đẩy Archimedes",
        "Trọng lực",
        "Khối lượng riêng",
    ],
    "khtn8_electricity_static_effects": [
        "Tĩnh điện",
        "Dòng điện",
        "Hiệu ứng nhiệt",
    ],
    "khtn8_thermal_expansion": [
        "Độ giãn nở nhiệt",
        "Nhiệt độ",
        "Nhiệt học",
    ],
    "khtn8_homeostasis": [
        "Cân bằng nội môi",
        "Hệ bài tiết",
        "Hệ thần kinh",
    ],
    "khtn8_skin_thermoregulation": [
        "Da",
        "Mồ hôi",
        "Điều hòa thân nhiệt",
    ],
    "khtn8_reproduction_health": [
        "Sinh sản",
        "Hệ sinh dục",
        "Dậy thì",
    ],
    "khtn8_ecology_factors": [
        "Nhân tố sinh thái",
        "Môi trường",
        "Quần thể (sinh học)",
    ],
    "khtn8_natural_balance_environment": [
        "Cân bằng sinh thái",
        "Bảo vệ môi trường",
        "Biến đổi khí hậu",
    ],
}


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _fetch_titles(titles: list[str]) -> dict:
    query = urlencode(
        {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "prop": "revisions",
            "rvprop": "ids|timestamp|sha1|content",
            "rvslots": "main",
            "titles": "|".join(titles),
        }
    )
    request = Request(
        f"https://vi.wikipedia.org/w/api.php?{query}",
        headers={"User-Agent": "khtn-evidence-assistant/source-acquisition-v1"},
    )
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def acquire(args):
    titles = sorted({title for values in CONCEPT_SOURCES.values() for title in values})
    payload = _fetch_titles(titles)
    pages = []
    missing = []
    for page in payload.get("query", {}).get("pages", []):
        if page.get("missing") or not page.get("revisions"):
            missing.append(page.get("title"))
            continue
        revision = page["revisions"][0]
        content = (revision.get("slots", {}).get("main", {}).get("content") or "")
        if not content.strip():
            missing.append(page.get("title"))
            continue
        page_id = f"wikimedia-vi-page-{page['pageid']}"
        pages.append(
            {
                "id": page_id,
                "title": page["title"],
                "pageid": page["pageid"],
                "url": f"https://vi.wikipedia.org/wiki/{page['title'].replace(' ', '_')}",
                "revision": {
                    "revid": revision.get("revid"),
                    "timestamp": revision.get("timestamp"),
                    "api_sha1": revision.get("sha1"),
                },
                "revision_content_sha256": _sha256(content.encode("utf-8")),
                "content": content,
                "license": "CC BY-SA 4.0 (revision text; preserve attribution and share-alike)",
                "license_url": LICENSE_URL,
                "terms_url": TERMS_URL,
                "training_eligible_candidate": True,
                "reviewed": False,
            }
        )
    by_title = {page["title"]: page for page in pages}
    mapping = {
        concept_id: [by_title[title]["id"] for title in titles_for_concept if title in by_title]
        for concept_id, titles_for_concept in CONCEPT_SOURCES.items()
    }
    missing_mapping = {
        concept_id: [title for title in titles_for_concept if title not in by_title]
        for concept_id, titles_for_concept in CONCEPT_SOURCES.items()
        if any(title not in by_title for title in titles_for_concept)
    }
    result = {
        "schema_version": 1,
        "id": args.id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "CANDIDATE_ONLY_NO_TRAINING_AUTHORIZATION",
        "purpose": "Curriculum gap source candidates for provenance-linked diagnostic scenarios.",
        "rights_policy": "CC BY-SA text is retained for review; no training or model redistribution authorization is inferred until source and subject review are recorded.",
        "license_basis": {"license": "CC BY-SA 4.0", "license_url": LICENSE_URL, "terms_url": TERMS_URL},
        "concept_sources": mapping,
        "pages": pages,
        "requested_titles": titles,
        "missing_titles": missing,
        "missing_mapping": missing_mapping,
        "limitations": [
            "Wikipedia topic pages are reference material, not official Grade 8 curriculum wording or teacher observations.",
            "Every page remains unreviewed; the bundle is not training-authorized or promotion-eligible.",
            "The content field is retained only for local provenance and excerpt review; downstream datasets must not copy passages as observations.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"pages": len(pages), "requested": len(titles), "missing": len(missing), "missing_mapping": missing_mapping}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--id", default="khtn8-wikimedia-curriculum-sources-v2-20260906")
    acquire(parser.parse_args())
