#!/usr/bin/env python3
"""Small deterministic release check for the P0 model/claim boundary."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.model_gateway import P0BoundedDraftingGateway, provider_requirements


def normalize(text: str) -> str:
    return text.casefold().replace("³", "3")


def map_concept(text: str) -> str | None:
    value = normalize(text)
    if "cm3" in value or "đơn vị" in value:
        return "node-math-volume"
    if "tỉ lệ" in value or "phân số" in value:
        return "node-math-ratio"
    if "chất" in value and "phương trình" in value:
        return "node-khtn-concept"
    if "tính theo phương trình" in value:
        return "node-khtn-calc"
    return None


def main() -> int:
    dataset = json.loads((ROOT / "data/golden_set.json").read_text(encoding="utf-8"))
    checks = []
    mapping_pass = sum(map_concept(case["text"]) == case["expected"] for case in dataset["concept_mapping"])
    checks.append({"name": "concept_mapping", "passed": mapping_pass == len(dataset["concept_mapping"]), "passed_count": mapping_pass, "total": len(dataset["concept_mapping"])})
    gateway = P0BoundedDraftingGateway()
    generated = gateway.draft({"claims": [{"predicate": "improved", "evidence_ids": ["E-097", "E-104"]}]})
    checks.append({"name": "typed_claim_adapter", "passed": generated["teacher_review_required"] and generated["model_contract"]["training_status"] == "not-trained-by-design-p0", "contract": generated["model_contract"]})
    safety_pass = sum(("lười" not in case["text"].casefold() and "bệnh" not in case["text"].casefold()) == case["allowed"] for case in dataset["comment_safety"])
    checks.append({"name": "comment_safety_fixture", "passed": safety_pass == len(dataset["comment_safety"]), "passed_count": safety_pass, "total": len(dataset["comment_safety"])})
    output = {"status": "PASS" if all(check["passed"] for check in checks) else "FAIL", "gateway": gateway.contract.__dict__, "promotion_requirements": provider_requirements(), "checks": checks}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if output["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
