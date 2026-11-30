from __future__ import annotations

import hashlib
import json
import os
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

PROFILE_VERSION = "competitive-boundary-v2"
LEGACY_SCHEMA = "competitive-ai-claim-v1"
CURRENT_SCHEMA = "competitive-ai-claim-v2"

LEGACY_RECEIPT_UNQUALIFIED = "LEGACY_RECEIPT_UNQUALIFIED"
MANIFEST_INPUT_MISSING = "MANIFEST_INPUT_MISSING"
MANIFEST_CHANGED_DURING_RUN = "MANIFEST_CHANGED_DURING_RUN"
RUNTIME_BUILD_MISMATCH = "RUNTIME_BUILD_MISMATCH"
UNDECLARED_RUNTIME_INPUT = "UNDECLARED_RUNTIME_INPUT"
INSTALLED_DEPENDENCY_MISMATCH = "INSTALLED_DEPENDENCY_MISMATCH"
CHILD_IDENTITY_MISMATCH = "CHILD_IDENTITY_MISMATCH"
CHILD_COUNT_MISMATCH = "CHILD_COUNT_MISMATCH"
CHILD_MISSING = "CHILD_MISSING"
PROCESS_EXIT_NONZERO = "PROCESS_EXIT_NONZERO"
JUNIT_INVALID = "JUNIT_INVALID"
CHILD_SKIPPED = "CHILD_SKIPPED"
CHILD_EXECUTION_FAILED = "CHILD_EXECUTION_FAILED"
STALE_RUN_ARTIFACT = "STALE_RUN_ARTIFACT"
ARTIFACT_MISSING = "ARTIFACT_MISSING"
ARTIFACT_HASH_MISMATCH = "ARTIFACT_HASH_MISMATCH"
ARTIFACT_INVALID = "ARTIFACT_INVALID"
BOUNDARY_EVIDENCE_MISSING = "BOUNDARY_EVIDENCE_MISSING"
BOUNDARY_EVIDENCE_INVALID = "BOUNDARY_EVIDENCE_INVALID"
CORRELATION_MISMATCH = "CORRELATION_MISMATCH"
CONTROL_NOT_EXECUTED = "CONTROL_NOT_EXECUTED"
VERIFIER_PROVENANCE_INVALID = "VERIFIER_PROVENANCE_INVALID"
CATALOG_INCOMPLETE = "CATALOG_INCOMPLETE"
DUPLICATE_CHILD_RECEIPT = "DUPLICATE_CHILD_RECEIPT"
SCOPE_MIX = "SCOPE_MIX"
EXTERNAL_EVIDENCE_REQUIRED = "EXTERNAL_EVIDENCE_REQUIRED"
EXTERNAL_VERIFIER_REJECTED = "EXTERNAL_VERIFIER_REJECTED"
INVENTORY_MISMATCH = "INVENTORY_MISMATCH"
EXECUTED_CHILD_PASS = "EXECUTED_CHILD_PASS"
AI_VERIFIED = "AI_VERIFIED"
BLOCKED = "BLOCKED"
REJECTED = "REJECTED"
STALE = "STALE"
DELEGATED_EXTERNAL = "DELEGATED_EXTERNAL"
BLOCKED_EXTERNAL = "BLOCKED_EXTERNAL"
COMPONENT_VERIFIED = "COMPONENT_VERIFIED"
PARTIAL_IMPLEMENTATION = "PARTIAL_IMPLEMENTATION"
VERIFICATION_REQUIRED = "VERIFICATION_REQUIRED"
EXTERNAL_REQUIRED = "EXTERNAL_REQUIRED"

BOUNDARY_TOKENS = frozenset(
    {"UNIT", "COMPONENT", "SUBPROCESS", "CLI", "API_DB", "WORKER", "BROWSER",
     "DOWNLOAD", "INDEPENDENT_PARSE", "RENDER", "REAL_CONTROL", "SEMANTIC_VALIDATION"}
)
ALL_PROFILES = "ALL_DECLARED_PROFILES"
INDEPENDENT_CHALLENGE = "INDEPENDENT_CHALLENGE"

BOUNDARY_ARTIFACT_TYPES = {
    "WORKER": ("worker-trace", "process-identity", "lease-event"),
    "BROWSER": ("browser-trace", "screenshot", "network-log"),
    "DOWNLOAD": ("download-bytes", "download-manifest"),
    "API_DB": ("api-trace", "db-readback"),
    "SUBPROCESS": ("junit-xml", "pytest-sidecar"),
    "CLI": ("cli-envelope",),
}
CORRELATION_FIELDS = (
    "run_id", "tenant_id", "actor_id", "learner_id", "assignment_id",
    "job_id", "evaluation_revision", "input_sha256",
)
EXTERNAL_ACTOR_KINDS = frozenset({"HUMAN", "EXTERNAL_AUTHORIZED"})
EXTERNAL_PURPOSES = frozenset({"SCHOOL", "COMPETITIVE", "VENDOR", "PRODUCTION", "HUMAN_FIELD"})
HEX = frozenset("0123456789abcdef")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def file_digest(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def canonical_digest(value: object) -> str:
    return sha256_bytes(canonical_json(value))


def is_sha256(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(char in HEX for char in value)


def reject(reason: str, *, code: int = 2, detail: object = None) -> dict:
    return {"ok": False, "reason": reason, "exit_code": code, "detail": detail}


def accept(**extra: object) -> dict:
    payload = {"ok": True, "reason": None, "exit_code": 0}
    payload.update(extra)
    return payload


def normalize_path(path: Path, run_root: Path) -> Path:
    root = Path(run_root).resolve()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError("PATH_ESCAPE")
    return resolved


def _parse_artifact_bytes(payload: bytes, parse: str | None) -> tuple[bool, str | None]:
    if parse is None:
        return True, None
    if parse == "json":
        try:
            json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return False, ARTIFACT_INVALID
    elif parse == "pdf":
        if not payload.startswith(b"%PDF-"):
            return False, ARTIFACT_INVALID
        if b"/Type" not in payload or b"/Page" not in payload:
            return False, ARTIFACT_INVALID
    elif parse == "zip":
        import io
        import zipfile

        try:
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                if not archive.namelist():
                    return False, ARTIFACT_INVALID
        except zipfile.BadZipFile:
            return False, ARTIFACT_INVALID
    elif parse == "xml":
        try:
            ET.fromstring(payload)
        except ET.ParseError:
            return False, ARTIFACT_INVALID
    return True, None


def validate_artifact(
    path: Path,
    *,
    run_root: Path,
    expected_sha256: str | None = None,
    max_bytes: int = 64 * 1024 * 1024,
    parse: str | None = None,
) -> dict:
    try:
        resolved = normalize_path(path, run_root)
    except ValueError:
        return reject(ARTIFACT_INVALID, detail={"path": str(path), "cause": "PATH_ESCAPE"})
    if not resolved.is_file():
        return reject(ARTIFACT_MISSING, detail={"path": str(path)})
    size = resolved.stat().st_size
    if size > max_bytes:
        return reject(ARTIFACT_INVALID, detail={"path": str(path), "cause": "SIZE_LIMIT"})
    payload = resolved.read_bytes()
    observed = sha256_bytes(payload)
    if expected_sha256 is not None and observed != expected_sha256:
        return reject(ARTIFACT_HASH_MISMATCH, detail={"path": str(path), "observed": observed})
    valid, reason = _parse_artifact_bytes(payload, parse)
    if not valid:
        return reject(reason or ARTIFACT_INVALID, detail={"path": str(path)})
    return accept(path=str(resolved), sha256=observed, size=size)


def validate_artifact_inventory(
    artifacts: Sequence[Mapping[str, object]],
    *,
    run_root: Path,
    allowed_roots: Iterable[Path] | None = None,
) -> dict:
    seen: dict[str, str] = {}
    for artifact in artifacts:
        raw_path = artifact.get("path")
        if not isinstance(raw_path, str):
            return reject(ARTIFACT_INVALID, detail={"cause": "PATH_NOT_STRING"})
        try:
            resolved = normalize_path(Path(raw_path), run_root)
        except ValueError:
            return reject(ARTIFACT_INVALID, detail={"path": raw_path, "cause": "PATH_ESCAPE"})
        if allowed_roots is not None:
            roots = [Path(root).resolve() for root in allowed_roots]
            if not any(resolved == root or root in resolved.parents for root in roots):
                return reject(ARTIFACT_INVALID, detail={"path": raw_path, "cause": "OUT_OF_SCOPE_ROOT"})
        key = str(resolved)
        if key in seen:
            return reject(ARTIFACT_INVALID, detail={"path": raw_path, "cause": "DUPLICATE_NORMALIZED_PATH"})
        seen[key] = key
        outcome = validate_artifact(
            resolved,
            run_root=run_root,
            expected_sha256=artifact.get("sha256") if is_sha256(artifact.get("sha256")) else None,
            parse=artifact.get("parse") if isinstance(artifact.get("parse"), str) else None,
        )
        if not outcome["ok"]:
            return outcome
    return accept(count=len(seen))


def _suite_counters(element: ET.Element) -> dict[str, int]:
    return {key: int(element.get(key, 0) or 0) for key in ("tests", "failures", "errors", "skipped")}


def _iter_testcases(root: ET.Element) -> Iterable[ET.Element]:
    if root.tag == "testcase":
        yield root
    for child in root.iter("testcase"):
        yield child


def _nodeid(testcase: ET.Element) -> str:
    classname = testcase.get("classname", "")
    name = testcase.get("name", "")
    if classname:
        module = classname.replace(".", "/") + ".py"
        return f"{module}::{name}"
    return name


def parse_junit(path: Path, *, run_nonce: str | None = None) -> dict:
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError, ValueError):
        return reject(JUNIT_INVALID, detail={"path": str(path)})
    suites = list(root.iter("testsuite")) if root.tag == "testsuites" else ([root] if root.tag == "testsuite" else [])
    if not suites:
        return reject(JUNIT_INVALID, detail={"cause": "NO_SUITE"})
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    testcases = []
    for suite in suites:
        counters = _suite_counters(suite)
        for key in totals:
            totals[key] += counters[key]
        leaf = list(suite.findall("testcase"))
        for testcase in leaf:
            outcomes = {child.tag for child in testcase}
            testcases.append({"nodeid": _nodeid(testcase), "classname": testcase.get("classname"),
                              "name": testcase.get("name"), "outcomes": sorted(outcomes)})
        if counters["tests"] != len(leaf):
            return reject(CHILD_COUNT_MISMATCH, detail={"suite": suite.get("name"), "declared": counters["tests"],
                                                       "leaf": len(leaf)})
    if run_nonce is not None:
        suite_nonce = root.get("nonce") if root.tag == "testsuites" else suites[0].get("nonce")
        if suite_nonce != run_nonce:
            return reject(STALE_RUN_ARTIFACT, detail={"expected_nonce": run_nonce, "observed_nonce": suite_nonce})
    if totals["tests"] != len(testcases):
        return reject(CHILD_COUNT_MISMATCH, detail={"declared": totals["tests"], "leaf": len(testcases)})
    return accept(totals=totals, testcases=testcases, suites=len(suites))


def classify_child(
    *,
    process_exit: int,
    junit: Mapping[str, object],
    expected_nodeid: str,
    run_nonce: str | None = None,
    sidecar: Mapping[str, object] | None = None,
) -> dict:
    if not junit.get("ok"):
        return reject(str(junit.get("reason") or JUNIT_INVALID), code=2)
    totals = junit.get("totals", {})
    if totals.get("tests", 0) == 0:
        return reject(CHILD_MISSING, code=4)
    testcases = list(junit.get("testcases", []))
    matched = [case for case in testcases if case["nodeid"] == expected_nodeid]
    if len(matched) != 1 or len(testcases) != 1:
        return reject(CHILD_IDENTITY_MISMATCH, code=2,
                      detail={"expected": expected_nodeid, "observed": [case["nodeid"] for case in testcases]})
    if sidecar is not None:
        if sidecar.get("nodeid") != expected_nodeid:
            return reject(CHILD_IDENTITY_MISMATCH, code=2, detail={"sidecar": sidecar.get("nodeid")})
        if run_nonce is not None and sidecar.get("run_nonce") != run_nonce:
            return reject(STALE_RUN_ARTIFACT, code=2, detail={"sidecar_nonce": sidecar.get("run_nonce")})
    if process_exit != 0:
        return reject(PROCESS_EXIT_NONZERO, code=3, detail={"exit": process_exit})
    outcomes = set(matched[0]["outcomes"])
    if "skipped" in outcomes:
        return reject(CHILD_SKIPPED, code=3)
    if "failure" in outcomes or "error" in outcomes:
        return reject(CHILD_EXECUTION_FAILED, code=3)
    if totals.get("failures") or totals.get("errors") or totals.get("skipped"):
        return reject(CHILD_EXECUTION_FAILED, code=3, detail={"totals": totals})
    return accept(result=AI_VERIFIED, reason=EXECUTED_CHILD_PASS, nodeid=expected_nodeid)


def classify_suites(
    *,
    process_exit: int,
    junit: Mapping[str, object],
    expected_nodeids: Sequence[str],
) -> dict:
    if not junit.get("ok"):
        return reject(str(junit.get("reason") or JUNIT_INVALID), code=2)
    nodeids = sorted(str(case["nodeid"]) for case in junit.get("testcases", []))
    if nodeids != sorted(expected_nodeids):
        return reject(CHILD_IDENTITY_MISMATCH, detail={"expected": sorted(expected_nodeids), "observed": nodeids})
    if process_exit != 0:
        return reject(PROCESS_EXIT_NONZERO, code=3, detail={"exit": process_exit})
    for case in junit.get("testcases", []):
        outcomes = set(case["outcomes"])
        if "skipped" in outcomes:
            return reject(CHILD_SKIPPED, code=3, detail={"nodeid": case["nodeid"]})
        if "failure" in outcomes or "error" in outcomes:
            return reject(CHILD_EXECUTION_FAILED, code=3, detail={"nodeid": case["nodeid"]})
    totals = junit.get("totals", {})
    if totals.get("failures") or totals.get("errors"):
        return reject(CHILD_EXECUTION_FAILED, code=3, detail={"totals": totals})
    return accept(result=AI_VERIFIED, nodeids=nodeids)


def build_manifest(paths: Iterable[Path], *, root: Path) -> dict:
    root = Path(root).resolve()
    entries = []
    for path in sorted({str(Path(item).resolve()) for item in paths}):
        resolved = Path(path)
        if not resolved.is_file():
            continue
        try:
            relative = resolved.relative_to(root)
        except ValueError:
            relative = resolved
        entries.append({"path": str(relative).replace(os.sep, "/"), "sha256": file_digest(resolved),
                        "size": resolved.stat().st_size})
    return {"profile_version": PROFILE_VERSION, "root": str(root), "entries": entries,
            "manifest_sha256": canonical_digest(entries)}


def validate_manifest(
    declared: Mapping[str, object],
    observed: Mapping[str, object],
    *,
    required_paths: Iterable[str] = (),
    mutation_events: Sequence[Mapping[str, object]] = (),
    sealed: bool = True,
) -> dict:
    declared_entries = {entry["path"]: entry for entry in declared.get("entries", [])}
    observed_entries = {entry["path"]: entry for entry in observed.get("entries", [])}
    for path in required_paths:
        if path not in declared_entries:
            return reject(MANIFEST_INPUT_MISSING, detail={"path": path})
        if path not in observed_entries:
            return reject(MANIFEST_INPUT_MISSING, detail={"path": path, "stage": "observed"})
    for path in observed_entries:
        if path not in declared_entries:
            return reject(UNDECLARED_RUNTIME_INPUT, detail={"path": path})
    for path, entry in observed_entries.items():
        if declared_entries[path]["sha256"] != entry["sha256"]:
            return reject(MANIFEST_CHANGED_DURING_RUN, detail={"path": path})
    if mutation_events and sealed:
        return reject(MANIFEST_CHANGED_DURING_RUN,
                      detail={"events": [dict(event) for event in mutation_events]})
    return accept(manifest_sha256=observed.get("manifest_sha256"))


def compare_installed_dependency(
    locked: Mapping[str, str],
    installed: Mapping[str, str],
) -> dict:
    for name, version in installed.items():
        if name in locked and locked[name] != version:
            return reject(INSTALLED_DEPENDENCY_MISMATCH,
                          detail={"package": name, "locked": locked[name], "installed": version})
    return accept()


def compare_runtime_build(expected: Mapping[str, str], served: Mapping[str, str]) -> dict:
    for identity, digest in served.items():
        if identity in expected and expected[identity] != digest:
            return reject(RUNTIME_BUILD_MISMATCH,
                          detail={"identity": identity, "expected": expected[identity], "served": digest})
    return accept()


def profile_tokens(profile: str) -> list[str]:
    if profile == ALL_PROFILES:
        return [ALL_PROFILES]
    return [token for token in profile.split("+") if token]


def evaluate_boundary(profile: str, evidence: Mapping[str, object], *, enforcement: bool = False) -> dict:
    tokens = profile_tokens(profile)
    declared = evidence.get("declared_profiles")
    if tokens == [ALL_PROFILES]:
        if not declared:
            return reject(BOUNDARY_EVIDENCE_MISSING,
                          detail={"boundary": ALL_PROFILES, "cause": "NO_DECLARED_PROFILES"})
        tokens = []
        for item in declared:
            tokens.extend(profile_tokens(str(item)))
    if not tokens:
        return reject(BOUNDARY_EVIDENCE_MISSING, detail={"boundary": profile, "cause": "EMPTY_PROFILE"})
    unknown = [token for token in tokens if token not in BOUNDARY_TOKENS]
    if unknown:
        return reject(BOUNDARY_EVIDENCE_INVALID,
                      detail={"boundary": profile, "cause": "UNKNOWN_TOKEN", "tokens": unknown})
    artifacts = list(evidence.get("artifacts", []))
    for token in tokens:
        required = BOUNDARY_ARTIFACT_TYPES.get(token)
        if not required:
            continue
        missing = [artifact_type for artifact_type in required
                   if not any(artifact.get("type") == artifact_type for artifact in artifacts)]
        if missing:
            return reject(BOUNDARY_EVIDENCE_MISSING,
                          detail={"boundary": token, "required": list(required), "missing": missing})
        for artifact in artifacts:
            if artifact.get("type") in required and artifact.get("native") is not True:
                return reject(BOUNDARY_EVIDENCE_INVALID,
                              detail={"boundary": token, "type": artifact.get("type"),
                                      "cause": "NOT_NATIVE", "path": artifact.get("path")})
    return accept(profile=profile, tokens=tokens)


def validate_correlation(receipt: Mapping[str, object], expected: Mapping[str, object]) -> dict:
    for field in CORRELATION_FIELDS:
        if field in expected:
            if receipt.get(field) != expected[field]:
                return reject(CORRELATION_MISMATCH,
                              detail={"field": field, "expected": expected[field],
                                      "observed": receipt.get(field)})
    return accept()


def validate_control_execution(receipt: Mapping[str, object]) -> dict:
    control = receipt.get("control")
    if not isinstance(control, Mapping):
        return reject(CONTROL_NOT_EXECUTED)
    if control.get("executed") is not True:
        return reject(CONTROL_NOT_EXECUTED, detail={"control": control})
    if control.get("rejected_reason") is None or control.get("nearest_passed") is not True:
        return reject(CONTROL_NOT_EXECUTED, detail={"control": control})
    return accept()


def validate_verifier_provenance(receipt: Mapping[str, object]) -> dict:
    provenance = receipt.get("verifier_provenance")
    if not isinstance(provenance, Mapping):
        return reject(VERIFIER_PROVENANCE_INVALID, detail={"cause": "NO_PROVENANCE"})
    if provenance.get("executed") is not True:
        return reject(VERIFIER_PROVENANCE_INVALID, detail={"cause": "NOT_EXECUTED"})
    command = provenance.get("command")
    if not isinstance(command, Sequence) or isinstance(command, (str, bytes)) or not command:
        return reject(VERIFIER_PROVENANCE_INVALID, detail={"cause": "NO_COMMAND"})
    if not is_sha256(provenance.get("source_sha256")):
        return reject(VERIFIER_PROVENANCE_INVALID, detail={"cause": "NO_SOURCE_DIGEST"})
    if receipt.get("actor_id") == provenance.get("verifier_id"):
        return reject(VERIFIER_PROVENANCE_INVALID, detail={"cause": "SELF_REVIEW"})
    return accept()


def promote_receipt_v2(receipt: Mapping[str, object], *, release: str | None = None) -> dict:
    schema = receipt.get("schema_version")
    if schema == LEGACY_SCHEMA or schema != CURRENT_SCHEMA:
        return reject(LEGACY_RECEIPT_UNQUALIFIED, detail={"schema_version": schema})
    if release is not None and receipt.get("release") not in (None, release):
        return reject(STALE_RUN_ARTIFACT, detail={"release": receipt.get("release")})
    return accept(schema_version=schema)


def reconcile_catalog_inventory(catalog: Mapping[str, object], expected: Mapping[str, object]) -> dict:
    catalog_children = sorted(str(item) for item in catalog.get("children", []))
    expected_children = sorted(str(item) for item in expected.get("children", []))
    if len(catalog_children) != len(set(catalog_children)):
        return reject(INVENTORY_MISMATCH, detail={"cause": "DUPLICATE_CATALOG_CHILD"})
    if catalog_children != expected_children:
        missing = sorted(set(expected_children) - set(catalog_children))
        extra = sorted(set(catalog_children) - set(expected_children))
        return reject(INVENTORY_MISMATCH, detail={"missing": missing, "extra": extra})
    if catalog.get("catalog_sha256") != expected.get("catalog_sha256"):
        return reject(CATALOG_INCOMPLETE, detail={"cause": "CATALOG_DIGEST"})
    return accept()


def evaluate_external_bundle(
    bundle: Mapping[str, object] | None,
    *,
    purpose: str,
    scope: str,
    now_epoch: int | None = None,
) -> dict:
    if bundle is None:
        return reject(EXTERNAL_EVIDENCE_REQUIRED, code=4, detail={"purpose": purpose, "scope": scope})
    if bundle.get("actor_kind") not in EXTERNAL_ACTOR_KINDS:
        return reject(EXTERNAL_VERIFIER_REJECTED, code=4, detail={"cause": "UNTRUSTED_ACTOR"})
    if bundle.get("purpose") != purpose:
        return reject(EXTERNAL_VERIFIER_REJECTED, code=4, detail={"cause": "WRONG_PURPOSE"})
    if bundle.get("scope") != scope:
        return reject(EXTERNAL_VERIFIER_REJECTED, code=4, detail={"cause": "WRONG_SCOPE"})
    if bundle.get("caller_declared_authentic") is True:
        return reject(EXTERNAL_VERIFIER_REJECTED, code=4, detail={"cause": "CALLER_DECLARED"})
    if now_epoch is not None and bundle.get("expires_epoch") is not None and int(bundle["expires_epoch"]) <= now_epoch:
        return reject(EXTERNAL_VERIFIER_REJECTED, code=4, detail={"cause": "EXPIRED"})
    if not is_sha256(bundle.get("bundle_sha256")):
        return reject(EXTERNAL_VERIFIER_REJECTED, code=4, detail={"cause": "NO_BUNDLE_DIGEST"})
    return accept(result=DELEGATED_EXTERNAL, bundle_sha256=bundle.get("bundle_sha256"))


def classify_task(
    *,
    kind: str,
    helper_implemented: bool,
    real_boundary_implemented: bool,
    real_boundary_verified: bool,
    external_required: bool,
    verification_passed: bool,
) -> str:
    if external_required and not real_boundary_verified:
        return EXTERNAL_REQUIRED
    if kind == "E":
        if helper_implemented and verification_passed:
            return COMPONENT_VERIFIED
        return PARTIAL_IMPLEMENTATION
    if kind == "I":
        if real_boundary_implemented:
            return AI_VERIFIED
        return PARTIAL_IMPLEMENTATION
    if kind == "V":
        if real_boundary_implemented and verification_passed:
            return AI_VERIFIED
        return VERIFICATION_REQUIRED
    return PARTIAL_IMPLEMENTATION


def build_supersession(
    entries: Sequence[Mapping[str, object]],
    receipts: Mapping[str, Mapping[str, object]],
) -> dict:
    overlay = []
    for entry in entries:
        obligation = entry.get("parent_obligation")
        original = receipts.get(str(obligation), {})
        overlay.append({
            "parent_obligation": obligation,
            "implementation_task": entry.get("implementation_task"),
            "verification_task": entry.get("verification_task"),
            "implementation_status": entry.get("implementation_status"),
            "verification_status": entry.get("verification_status"),
            "reopen_implementation": bool(entry.get("reopen_implementation")),
            "reason": entry.get("reason"),
            "original_receipt_sha256": original.get("sha256"),
            "original_receipt_bytes_preserved": True,
            "current_effect": entry.get("current_effect"),
        })
    return {"schema_version": "competitive-remediation-supersession-v1", "entries": overlay,
            "bytes_preserved": True, "mass_uncheck_forbidden": True}


def rollback_plan(*, active_artifact: object, prior_artifact: object, manual_path: object,
                  evidence: Sequence[object]) -> dict:
    if prior_artifact is None:
        return reject("PRIOR_ARTIFACT_UNAVAILABLE")
    if not manual_path:
        return reject("MANUAL_PATH_UNAVAILABLE")
    retained = sorted({str(item) for item in evidence} | ({str(active_artifact)} if active_artifact else set()))
    return accept(active_artifact=prior_artifact, manual_path=manual_path, retained=retained,
                  historical_preserved=True)


def run_validity(*, frozen_source_sha: str, current_source_sha: str,
                 frozen_release: str | None = None, current_release: str | None = None) -> dict:
    if frozen_source_sha != current_source_sha:
        return reject("SOURCE_CHANGED_NEW_RUN_REQUIRED")
    if frozen_release is not None and frozen_release != current_release:
        return reject("RELEASE_CHANGED_NEW_RUN_REQUIRED")
    return accept()


def close_ledger(tasks: Sequence[Mapping[str, object]]) -> dict:
    closed = [str(task["id"]) for task in tasks if task.get("verified") is True]
    open_tasks = [{"id": task["id"], "next_action": task.get("next_action")}
                  for task in tasks if task.get("verified") is not True]
    return accept(closed=sorted(closed), open=open_tasks)


def apply_supersession(
    receipts: Mapping[str, Mapping[str, object]],
    entries: Sequence[Mapping[str, object]],
    *,
    mutate: bool = False,
) -> dict:
    if mutate:
        return reject("HISTORICAL_RECEIPT_MUTATED")
    overlay = build_supersession(entries, receipts)
    for entry in overlay["entries"]:
        obligation = str(entry["parent_obligation"])
        if obligation in receipts:
            if entry["original_receipt_sha256"] != receipts[obligation].get("sha256"):
                return reject("HISTORICAL_RECEIPT_MUTATED", detail={"obligation": obligation})
    return accept(overlay=overlay)


def reconcile_final(
    *,
    selected: Sequence[str],
    executed: Sequence[str],
    evidenced: Sequence[str],
    required: Sequence[str],
    external: Sequence[str] = (),
) -> dict:
    selected_sorted = sorted(selected)
    required_sorted = sorted(required)
    external_set = set(external)
    if len(selected_sorted) != len(set(selected_sorted)):
        return reject(INVENTORY_MISMATCH, detail={"cause": "DUPLICATE_SELECTED"})
    if selected_sorted != required_sorted:
        return reject(INVENTORY_MISMATCH,
                      detail={"missing": sorted(set(required_sorted) - set(selected_sorted)),
                              "extra": sorted(set(selected_sorted) - set(required_sorted))})
    local_required = [item for item in required_sorted if item not in external_set]
    executed_sorted = sorted(executed)
    evidenced_sorted = sorted(evidenced)
    for item in external_set:
        if item in executed_sorted or item in evidenced_sorted:
            return reject(SCOPE_MIX, detail={"obligation": item})
    if executed_sorted != local_required:
        return reject(INVENTORY_MISMATCH,
                      detail={"cause": "EXECUTED_SET", "missing": sorted(set(local_required) - set(executed_sorted)),
                              "extra": sorted(set(executed_sorted) - set(local_required))})
    if evidenced_sorted != local_required:
        return reject(INVENTORY_MISMATCH,
                      detail={"cause": "EVIDENCED_SET",
                              "missing": sorted(set(local_required) - set(evidenced_sorted)),
                              "extra": sorted(set(evidenced_sorted) - set(local_required))})
    return accept(result=AI_VERIFIED, local_required=local_required, external=sorted(external_set))
