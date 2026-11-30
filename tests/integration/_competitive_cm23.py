from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

CRITICAL = [
    {"id": "class-select", "order": 1, "focusable": True, "activation": "SELECT", "required": True},
    {"id": "search", "order": 2, "focusable": True, "activation": "TYPE", "required": True},
    {"id": "next", "order": 3, "focusable": True, "activation": "ENTER", "required": True},
    {"id": "previous", "order": 4, "focusable": True, "activation": "ENTER", "required": True},
]


def _node(expression, payload):
    script = (
        "const L = await import('./web/workspace.mjs');\n"
        "const input = JSON.parse(process.argv[1] || '{}');\n"
        "const out = await (async (L, input) => { " + expression + " })(L, input);\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    completed = subprocess.run(['node', '--input-type=module', '-e', script, json.dumps(payload)],
                               cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def _mobile():
    adaptive = [
        {"id": "class-select", "required": True, "minWidth": 160},
        {"id": "search", "required": True, "minWidth": 120},
        {"id": "next", "required": True, "minWidth": 96},
    ]
    phone = _node("return L.responsivePlan(input.view);", {"view": {"viewportWidth": 390, "zoom": 1, "controls": adaptive}})
    assert phone["reachable"] is True, phone
    assert phone["compact"] is True, phone
    assert phone["minTouchPx"] == 44, phone
    assert phone["missed"] == [], phone
    wrong = [{"id": "class-select", "required": True, "minWidth": 520}]
    clipped = _node("return L.responsivePlan(input.view);", {"view": {"viewportWidth": 390, "zoom": 1, "controls": wrong}})
    assert clipped["reachable"] is False, clipped
    assert clipped["missed"] == ["class-select"], clipped
    desktop = _node("return L.responsivePlan(input.view);", {"view": {"viewportWidth": 1280, "zoom": 1, "controls": wrong}})
    assert desktop["reachable"] is True and desktop["compact"] is False, desktop


def _zoom():
    adaptive = [{"id": "class-select", "required": True, "minWidth": 180}]
    zoomed = _node("return L.responsivePlan(input.view);", {"view": {"viewportWidth": 390, "zoom": 2, "controls": adaptive}})
    assert zoomed["effectiveWidth"] == 195, zoomed
    assert zoomed["reachable"] is True, zoomed
    fixed = [{"id": "class-select", "required": True, "minWidth": 320}]
    clipped = _node("return L.responsivePlan(input.view);", {"view": {"viewportWidth": 390, "zoom": 2, "controls": fixed}})
    assert clipped["reachable"] is False, clipped
    assert clipped["missed"] == ["class-select"], clipped
    control = _node("return L.responsivePlan(input.view);", {"view": {"viewportWidth": 390, "zoom": 1, "controls": fixed}})
    assert control["reachable"] is True and control["effectiveWidth"] == 390, control


def _keyboard():
    plan = _node("return L.keyboardPlan(input.controls);", {"controls": CRITICAL})
    assert plan["ok"] is True, plan
    assert plan["sequence"] == ["class-select", "search", "next", "previous"], plan
    assert [entry["activation"] for entry in plan["activations"]] == ["SELECT", "TYPE", "ENTER", "ENTER"], plan
    unreachable = [dict(entry) for entry in CRITICAL]
    unreachable[1]["focusable"] = False
    wrong = _node("return L.keyboardPlan(input.controls);", {"controls": unreachable})
    assert wrong["ok"] is False and wrong["code"] == "UNREACHABLE_CONTROL", wrong
    assert wrong["missing"] == ["search"], wrong
    duplicated = [dict(entry) for entry in CRITICAL]
    duplicated[2]["id"] = "search"
    duplicate = _node("return L.keyboardPlan(input.controls);", {"controls": duplicated})
    assert duplicate["ok"] is False and duplicate["code"] == "DUPLICATE_CONTROL", duplicate


def _focus():
    view = {"triggerId": "open-student", "dialogId": "student-dialog",
            "focusables": ["close-dialog", "open-candidate-run"]}
    plan = _node("return L.focusPlan(input.view);", {"view": view})
    assert plan["ok"] is True, plan
    assert plan["open"] == {"focus": "close-dialog", "trap": "student-dialog"}, plan
    assert plan["close"] == {"focus": "open-student"}, plan
    assert plan["restore"] == "open-student", plan
    missing = dict(view)
    missing.pop("triggerId")
    wrong = _node("return L.focusPlan(input.view);", {"view": missing})
    assert wrong["ok"] is False and wrong["code"] == "FOCUS_RETURN_MISSING", wrong
    empty = dict(view, focusables=[])
    trapped = _node("return L.focusPlan(input.view);", {"view": empty})
    assert trapped["ok"] is False and trapped["code"] == "FOCUS_RETURN_MISSING", trapped


def _late_selection():
    switched = _node(
        "const fence = L.createSelectionFence();"
        "const first = fence.begin('class-8a1');"
        "const second = fence.begin('class-control');"
        "return { late: fence.commit(first, 'a'), current: fence.commit(second, 'b') };", {})
    assert switched["late"] == {"applied": False, "reason": "LATE_RESPONSE_CANCELLED"}, switched
    assert switched["current"] == {"applied": True, "value": "b"}, switched
    cleared = _node(
        "const fence = L.createSelectionFence();"
        "const token = fence.begin('class-8a1');"
        "fence.clear();"
        "return fence.commit(token, 'a');", {})
    assert cleared == {"applied": False, "reason": "LATE_RESPONSE_CANCELLED"}, cleared
    control = _node(
        "const fence = L.createSelectionFence();"
        "const token = fence.begin('class-8a1');"
        "return { state: fence.isCurrent(token), commit: fence.commit(token, 'a') };", {})
    assert control["state"] is True and control["commit"] == {"applied": True, "value": "a"}, control


def _failure_messages():
    forbidden = _node("return { failure: L.failureMessage(input.error), pending: L.pendingLabel(true) };",
                      {"error": {"status": 403, "code": "FORBIDDEN"}})
    assert forbidden["failure"]["role"] == "alert", forbidden
    assert forbidden["failure"]["live"] == "assertive", forbidden
    assert forbidden["failure"]["pending"] is False, forbidden
    assert "quyền" in forbidden["failure"]["text"], forbidden
    assert forbidden["pending"]["pending"] is True and forbidden["pending"]["success"] is False, forbidden
    assert forbidden["pending"]["live"] == "polite", forbidden
    unknown = _node("return L.failureMessage(input.error);", {"error": {"status": 500, "code": "SYNTHETIC_FAILURE"}})
    lowered = unknown["text"].lower()
    assert "thành công" not in lowered and "đã lưu" not in lowered, unknown
    assert unknown["retryable"] is True, unknown
    network = _node("return L.failureMessage(input.error);", {"error": {"status": 0}})
    assert network["network"] is True and network["retryable"] is True, network
    control = _node("return L.pendingLabel(false);", {})
    assert control["pending"] is False and control["success"] is False and control["text"] == "", control


CASES: dict[str, Callable[[], None]] = {
    "mobile": _mobile,
    "zoom": _zoom,
    "keyboard": _keyboard,
    "focus": _focus,
    "late_selection": _late_selection,
    "failure_messages": _failure_messages,
}
