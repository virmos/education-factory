from __future__ import annotations

from khtn.domain.errors import require

ITEM_TYPES = ("MCQ", "TRUE_FALSE", "SHORT_ANSWER")
BLUEPRINT_READY = "READY"
BLUEPRINT_INCOMPLETE = "INCOMPLETE"


def bank_reference(item):
    return {"question_id": str(item["id"]), "revision": int(item.get("revision", 1)),
            "concept_id": item.get("concept_id"), "item_type": item.get("item_type"),
            "content_sha256": item.get("content_sha256")}


def build_blueprint(bank, cells):
    require(isinstance(bank, list), "BLUEPRINT_BANK", "Ngân hàng câu hỏi không hợp lệ.", 422)
    require(isinstance(cells, list) and bool(cells), "BLUEPRINT_CELLS",
            "Ma trận đề cần ít nhất một ô.", 422, [{"field": "cells", "code": "min_items"}])
    used_ids, used_content = set(), set()
    selected, missing = [], []
    for index, cell in enumerate(cells):
        item_type = cell.get("item_type")
        concept_id = cell.get("concept_id")
        count = cell.get("count")
        require(item_type in ITEM_TYPES, "BLUEPRINT_TYPE", "Loại câu hỏi không hợp lệ.", 422,
                [{"field": f"cells.{index}.item_type", "code": "enum"}])
        require(isinstance(count, int) and not isinstance(count, bool) and count > 0, "BLUEPRINT_COUNT",
                "Số lượng của ô trong ma trận không hợp lệ.", 422,
                [{"field": f"cells.{index}.count", "code": "integer"}])
        picked = 0
        for item in bank:
            if picked >= count:
                break
            if item.get("item_type") != item_type or item.get("concept_id") != concept_id:
                continue
            if item.get("status") not in (None, "ACTIVE"):
                continue
            item_id = str(item.get("id"))
            fingerprint = item.get("content_sha256") or item.get("prompt")
            if item_id in used_ids or (fingerprint is not None and fingerprint in used_content):
                continue
            used_ids.add(item_id)
            if fingerprint is not None:
                used_content.add(fingerprint)
            selected.append({**bank_reference(item), "cell_index": index})
            picked += 1
        if picked < count:
            missing.append({"cell_index": index, "item_type": item_type, "concept_id": concept_id,
                            "missing": count - picked})
    return {"status": BLUEPRINT_INCOMPLETE if missing else BLUEPRINT_READY,
            "cells": [{"cell_index": index, "item_type": cell.get("item_type"),
                       "concept_id": cell.get("concept_id"), "count": cell.get("count")}
                      for index, cell in enumerate(cells)],
            "items": selected, "missing": missing, "total": len(selected)}
