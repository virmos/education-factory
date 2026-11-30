from __future__ import annotations

import hashlib
from collections.abc import Callable

from scripts.qualify_competitive_mvc import (
    AI_ENGINEERING_READY,
    AI_VERIFIED,
    BLOCKED,
    BLOCKED_EXTERNAL,
    LOCAL_IDS,
    build_status_overlay,
    load_catalog,
)
from tests.integration._data_harness import emit

FUNCTION = "test_status_overlay"


def _digest(tag: str) -> str:
    return hashlib.sha256(tag.encode("utf-8")).hexdigest()


def _receipt(obligation_id: str, child_id: str, manifest: str) -> dict:
    return {"obligation_id": obligation_id, "child_id": child_id, "result": AI_VERIFIED,
            "source_manifest_sha256": manifest}


def _complete_local(catalog: dict) -> list[dict]:
    rows: list[dict] = []
    for oid in sorted(catalog):
        if oid not in set(LOCAL_IDS):
            continue
        for child in catalog[oid]["required_children"]:
            rows.append(_receipt(oid, child, catalog[oid]["source_manifest_sha256"]))
    return rows


def _subset_parent() -> None:
    catalog = load_catalog()
    historical = sorted(LOCAL_IDS)[:16]
    partial = [row for row in _complete_local(catalog)
               if row["obligation_id"] in set(historical)]
    overlay = build_status_overlay(catalog, {"LOCAL": partial}, historical_accepted=historical)
    emit("cli-envelope", "subset_parent", {"historical": historical, "local": overlay["local_verdict"]["result"]})
    assert overlay["historical"]["status"] == "HISTORICAL_ACCEPTED_SUBSET", overlay["historical"]
    assert overlay["historical"]["promoted_to_current"] is False, overlay["historical"]
    assert overlay["local_verdict"]["result"] == BLOCKED, overlay["local_verdict"]
    assert overlay["whole_system_ready"] is False, overlay


def _historical_overlay() -> None:
    catalog = load_catalog()
    historical = sorted(LOCAL_IDS)[:10]
    overlay = build_status_overlay(catalog, {}, historical_accepted=historical)
    emit("cli-envelope", "historical_overlay", {"audited": overlay["cm_audited"]})
    assert overlay["historical"]["accepted_obligations"] == historical, overlay["historical"]
    assert set(overlay["components"]) == {"implementation", "verification", "acceptance"}, overlay["components"]
    assert overlay["local_verdict"]["result"] != AI_ENGINEERING_READY, overlay["local_verdict"]
    assert overlay["competitive_verdict"]["result"] in (BLOCKED, BLOCKED_EXTERNAL), overlay["competitive_verdict"]
    assert overlay["school_verdict"]["result"] == BLOCKED_EXTERNAL, overlay["school_verdict"]


def _scope_selection() -> None:
    catalog = load_catalog()
    overlay = build_status_overlay(catalog, {})
    emit("cli-envelope", "scope_selection", {"audited": overlay["cm_audited"],
                                             "local": overlay["local_selection_count"]})
    assert overlay["cm_audited"] == 34, overlay["cm_audited"]
    assert overlay["local_selection_count"] == 27, overlay["local_selection"]
    assert overlay["local_selection"] == sorted(set(LOCAL_IDS)), overlay["local_selection"]
    external = sorted(oid for oid in catalog if oid not in set(LOCAL_IDS))
    assert len(external) == 7, external
    assert set(external) == {"CM25", "CM28", "CM29", "CM30", "CM31", "CM32", "CM33"}, external


def _valid_complete() -> None:
    catalog = load_catalog()
    overlay = build_status_overlay(catalog, {"LOCAL": _complete_local(catalog)})
    emit("cli-envelope", "valid_complete", {"local": overlay["local_verdict"]["result"]})
    assert overlay["local_verdict"]["result"] == AI_ENGINEERING_READY, overlay["local_verdict"]
    assert overlay["local_verdict"]["evidenced_ids"] == overlay["local_selection"], overlay["local_verdict"]
    assert overlay["components"]["implementation"] is True, overlay["components"]
    assert overlay["whole_system_ready"] is False, overlay
    assert overlay["school_verdict"]["result"] == BLOCKED_EXTERNAL, overlay["school_verdict"]


CASES: dict[str, Callable[[], None]] = {
    "subset_parent": _subset_parent,
    "historical_overlay": _historical_overlay,
    "scope_selection": _scope_selection,
    "valid_complete": _valid_complete,
}
