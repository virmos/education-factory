# Remediation execution quickstart

## Current scope

This is a planning package: 16 obligations, 51 unchecked tasks and 87 required child scenarios. It does not fix or qualify the product. Start at R001; use obligations.json for E/I/V bindings, scenario-variants.json for exact cases, and contracts/interfaces.md for selected routes and code taxonomy. Preserve parent004/005 obligations and existing evidence.

## Available authoring check

From repository root:

```bash
python3 specs/005-competitive-mvc/remediation/tools/validate_pack.py
```

This validates planning references and rejects 16 deliberately invalid planning mutations. It does not execute product tests, validate runtime receipts or claim MVC readiness.

## Implementation run

1. Read global/project memory, constitution, current feature004/005 artifacts and harness routing. Record a fresh codex_harness_run_id. R001 freezes the current baseline; R002 applies the exact reopening overlay while keeping original receipt bytes.
2. Build R003 runner and RM01–RM04 fail-closed proof enforcement first. Proposed `scripts/rehearse_competitive_remediation.py` and `tests/integration/test_competitive_remediation.py` must be created; commands naming them are not currently runnable acceptance checks.
3. Assign disjoint AI implementer work to paper (RM05–RM07), blueprint/variant (RM08–RM09), and feedback (RM10–RM11) once proof infrastructure is ready. Serialize migrations and shared worker/API edits. AI operators run actual app and worker processes on synthetic fixtures. Each change starts with the wrong-behavior assertion and nearest control and ends with its actual boundary readback.
4. Execute real-browser RM12 and preserved CM11/CM16 RM13, then audit all inherited parent/harness obligations in RM14. Any newly found gap becomes an explicit child and task; no implicit bulk pass.
5. Implement unified qualifier RM15. Freeze one release and execute RM16 with a separate AI verifier. Any source change invalidates the frozen run and triggers a new run. Map browser/API/worker/download checks from current routing rather than relying only on pytest.
6. Update status only from current profile-compliant receipts. LOCAL can become AI_ENGINEERING_READY_LOCAL_SYNTHETIC. COMPETITIVE requires LOCAL+CM25; SCHOOL requires LOCAL+CM28–CM33. Missing genuine evidence remains BLOCKED_EXTERNAL, with exact missing input and owner.

## Proposed command shape after implementation

```bash
.venv/bin/python scripts/rehearse_competitive_remediation.py --obligation RM05 --output evidence/competitive-remediation/<run>/RM05.json
```

Replace `<run>` with the recorded ID. The runner must enforce required profiles and every child/control. Run prerequisite services, seed recipes and mapped checks documented by the implemented harness; this plan deliberately does not invent currently absent launch flags or passing output.

## Stop/recovery rules

Stop qualification on any cross-actor leak, stale result, uncommitted job, mismatched source/runtime, missing control or invalid document. Retain failed evidence, repair the mapped escape, restart with a fresh manifest and independently replay. Rollback disables new writes/dispatch and preserves records. No serving flag or genuine approval is changed by local preparation.
