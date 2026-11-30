from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PYTHON = ROOT / ".venv/bin/python"
EVIDENCE = ROOT / "evidence/remaining-gaps-w0"
sys.path.insert(0, str(ROOT))


def _run(args, env=None):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=900, env=env)


def test_semantic_audit(tmp_path):
    from scripts import build_semantic_audit as audit_module

    result = _run([str(PYTHON), "scripts/build_semantic_audit.py"])
    assert result.returncode == 0, result.stderr
    emitted = json.loads((EVIDENCE / "semantic_audit.json").read_text())
    assert emitted["record_count"] == 101

    audit = audit_module.build_audit()
    records = audit["records"]
    expected_order = [f"O{i:02}" for i in range(1, 102)]
    assert [record["obligation_id"] for record in records] == expected_order
    assert len({record["obligation_id"] for record in records}) == 101
    assert audit["record_count"] == 101

    non_null_fields = set(audit_module.REQUIRED_FIELDS) - {"rejection_receipt", "rejection_reason", "reviewer_id"}
    for record in records:
        for field in audit_module.REQUIRED_FIELDS:
            assert field in record, (record["obligation_id"], field)
        assert record["status"] in audit_module.STATUSES
        for field in non_null_fields:
            assert record[field] not in (None, ""), (record["obligation_id"], field)
        assert isinstance(record["assertion_ids"], list)
        assert record["assertion_ids"]
        assert len(record["clause_hash"]) == 64
        assert len(record["fixture_hash"]) == 64
        if record["status"] == "ENFORCED":
            assert record["rejection_receipt"] is None
        else:
            assert record["rejection_receipt"] is not None
            assert record["rejection_reason"]

    enforced = [record["selector"] for record in records if record["status"] == "ENFORCED"]
    assert len(enforced) == len(set(enforced))
    assert enforced
    assert any(record["status"] != "ENFORCED" for record in records)

    by_id = {record["obligation_id"]: record for record in records}

    o85 = by_id["O85"]
    assert "latency" in o85["property"]
    assert o85["status"] == "MISBOUND"
    assert "vector" in o85["rejection_reason"].lower()
    assert o85["status"] != "ENFORCED"

    o96 = by_id["O96"]
    assert "provenance" in o96["property"]
    assert o96["status"] != "ENFORCED"
    assert "provenance" in o96["rejection_reason"].lower()

    o100 = by_id["O100"]
    assert o100["property"] in {"admissible_learning_events", "learning_event_admission"}
    assert o100["status"] != "ENFORCED"
    assert any(token in o100["rejection_reason"].lower() for token in ("holdout", "gate", "admission", "learning"))

    o101 = by_id["O101"]
    assert "dispatch" in o101["property"] or "write" in o101["property"]
    assert o101["status"] != "ENFORCED"
    assert "dispatch" in o101["rejection_reason"].lower()

    duplicate = json.loads((ROOT / "specs/002-lesson-plan-generator/obligations.json").read_text())
    duplicate["obligations"].append(dict(duplicate["obligations"][0]))
    duplicate_path = tmp_path / "duplicate.json"
    duplicate_path.write_text(json.dumps(duplicate))
    with pytest.raises(ValueError):
        audit_module.load_ledger(duplicate_path)

    with pytest.raises(ValueError):
        audit_module.validate_clause_revisions([{"id": "O01", "sources": ["FR-999"]}], {})


def _normalize(name):
    return name.lower().replace("_", "-")


def _pyproject_dev_names(path):
    data = tomllib.loads(path.read_text())
    names = []
    for entry in data["dependency-groups"]["dev"]:
        names.append(_normalize(re.split(r"[<>=!~; ]", entry, maxsplit=1)[0]))
    return sorted(names)


def _uv_lock_dev_names(path):
    data = tomllib.loads(path.read_text())
    package = next(item for item in data["package"] if item["name"] == "khtn-evidence-assistant")
    names = [_normalize(entry["name"]) for entry in package["dev-dependencies"]["dev"]]
    return sorted(names)


def _lock_drift(pyproject_path, lock_path):
    return _pyproject_dev_names(pyproject_path) != _uv_lock_dev_names(lock_path)


def _write_dev_pyproject(path, names):
    body = "[dependency-groups]\ndev = [" + ", ".join(f'"{name}"' for name in names) + "]\n"
    path.write_text(body)


def test_locked_preflight(tmp_path):
    imported = _run([str(PYTHON), "-c", "import jsonschema; from jsonschema import Draft202012Validator"])
    assert imported.returncode == 0, imported.stderr

    pyproject = ROOT / "pyproject.toml"
    lock = ROOT / "uv.lock"
    pyproject_names = _pyproject_dev_names(pyproject)
    lock_names = _uv_lock_dev_names(lock)
    assert pyproject_names == lock_names
    assert "jsonschema" in pyproject_names and "referencing" in pyproject_names

    hashes = {
        "pyproject.toml": hashlib.sha256(pyproject.read_bytes()).hexdigest(),
        "uv.lock": hashlib.sha256(lock.read_bytes()).hexdigest(),
        "interpreter": "python3.12",
    }
    for value in hashes.values():
        assert re.fullmatch(r"[0-9a-f]{64}", value) or value.startswith("python")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "locked_preflight.json").write_text(json.dumps({
        "status": "LOCKED",
        "dev_dependencies": pyproject_names,
        "uv_lock_dev_dependencies": lock_names,
        "hashes": hashes,
        "jsonschema_import": "PASS",
    }, indent=2, ensure_ascii=False) + "\n")

    collected = _run([
        str(PYTHON), "-m", "pytest", "--collect-only", "-q",
        "tests/integration/test_pre_contracts.py", "tests/unit/test_lesson_contracts.py",
    ])
    assert collected.returncode == 0, collected.stderr
    match = re.search(r"(\d+) tests collected", collected.stdout + collected.stderr)
    assert match and int(match.group(1)) > 0

    validator = _run([str(PYTHON), "specs/002-lesson-plan-generator/tools/validate_pack.py"])
    assert validator.returncode == 0, validator.stderr
    payload = json.loads(validator.stdout)
    assert payload["status"] == "PASS"
    assert payload["schemas"] > 0 and payload["endpoints"] > 0

    stub = tmp_path / "stub"
    stub.mkdir()
    for module in ("jsonschema", "referencing"):
        (stub / f"{module}.py").write_text('raise ImportError("strict prerequisite control")\n')
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = str(stub)
    blocked = _run([str(PYTHON), "specs/002-lesson-plan-generator/tools/validate_pack.py"], env=env)
    assert blocked.returncode != 0
    blocked_payload = json.loads(blocked.stdout)
    assert blocked_payload["status"] not in {"PASS", "PARTIAL"}
    assert blocked_payload["readiness"] == 0

    perturbed = tmp_path / "pyproject.toml"
    _write_dev_pyproject(perturbed, pyproject_names + ["phantom-dependency==9.9.9"])
    assert _lock_drift(perturbed, lock) is True
    real_collected = _run([
        str(PYTHON), "-m", "pytest", "--collect-only", "-q", "tests/unit/test_lesson_contracts.py",
    ])
    assert real_collected.returncode == 0
    assert "tests collected" in real_collected.stdout


def test_remaining_routes():
    document = json.loads((ROOT / "feature_list.json").read_text())
    features = document["features"]
    ids = [feature["id"] for feature in features]
    assert ids[:21] == [f"E{i:02}" for i in range(1, 22)]
    assert len(ids) == len(set(ids))

    routes = {feature["id"]: feature for feature in features if feature["id"] >= "E22"}
    required_consumers = {
        "pre_api",
        "pre_worker",
        "pre_browser",
        "pre_export",
        "rubric_retraction_readback",
        "performance_runners",
        "lms_lti_deep_link",
        "lms_ags",
        "lms_oneroster",
    }
    assert required_consumers <= {feature.get("consumer") for feature in features}

    required_fields = [
        "source_obligations",
        "implementation_id",
        "evaluator_id",
        "verification_id",
        "commands",
        "artifact_types",
        "scope",
        "owner",
        "cadence",
        "refresh_triggers",
        "failure_response",
        "readiness",
    ]
    for consumer in required_consumers:
        route = next(feature for feature in features if feature.get("consumer") == consumer)
        for field in required_fields:
            assert route.get(field) not in (None, "", [], {}), (consumer, field)
        assert route["commands"]
        for command in route["commands"]:
            assert isinstance(command, list)
            assert len(command) >= 2
            assert all(isinstance(argument, str) and argument for argument in command)
        assert route["artifact_types"]
        assert route["readiness"] in {"READY", "PLANNED", "PARTIAL", "BLOCKED_EXTERNAL"}

    runner_text = " ".join(" ".join(command) for command in routes["E27"]["commands"])
    assert "scripts/benchmark_pre.py" in runner_text
    assert "scripts/benchmark_diagnostics.py" in runner_text

    for route_id in ("E28", "E29", "E30"):
        assert routes[route_id]["readiness"] == "BLOCKED_EXTERNAL"

    browser_commands = routes["E24"]["commands"]
    assert any(
        command[1].endswith(".py") and "pytest" not in " ".join(command)
        for command in browser_commands
    )
    assert all("TestClient" not in " ".join(command) for command in browser_commands)

    for route_id, route in routes.items():
        if route["readiness"] != "READY":
            continue
        for command in route["commands"]:
            if command[1] == "-m":
                for argument in command[2:]:
                    if argument.startswith("tests/"):
                        assert (ROOT / argument).is_file(), (route_id, argument)
            else:
                assert (ROOT / command[1]).is_file(), (route_id, command[1])

    harness = (ROOT / "docs/general_harness/harness.md").read_text()
    assert "HarnessRouteProposal v1" in harness
    assert "E01–E21 remain intact" in harness
    assert "BLOCKED_EXTERNAL" in harness
