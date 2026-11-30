# CLI, workflow and diagnostic contract

Status: proposed changes. Existing flags are identified explicitly. New flags and wrappers are not implemented by this planning package.

## Existing entrypoint retained

`python3.12 /home/ubuntu/web-server/scripts/lint_spec.py --spec specs/006-spec-lint-enforcement --stage pre-tasks --format json`

Existing `--spec`, `--all`, `--changed-since`, `--stage`, `--report`, `--harness-root`, `--verify-lock` and `--emit-lock` remain compatibility surfaces. `--clock` remains diagnostic/test-only for authority checks and must be refused for production admission. Local lock emission remains a developer operation, never a trust decision for the same untrusted candidate.

## Proposed additions

| Interface | Semantics |
|---|---|
| `--subject <kind:id>` | Explicit spec/feature-pack/tooling subject; repeatable; aliases resolved against registry sidecar. |
| `--receipt-ref <provider:run:attempt>` | Reference resolved through trusted read-only provider; no arbitrary receipt path establishes trust. |
| `--migrate --dry-run` | Produce reviewable migration patch/report; no changes to source files, registry state or evidence. Applying a patch is a separately explicit action. |
| `--scope-only` | Separate routing result listing affected/not-applicable subjects; never returns a spec-lint pass for zero subjects. |
| Thin workflow gate | Wrapper passes actual intended action and subject to external `workflow` module; policy, not caller, maps action to required stage. |

`--evidence-manifest` compatibility accepts a diagnostic import or verified reference payload; a self-authored object is not a production VerifiedReceipt. `--run-adapters` may request extras but cannot disable mandatory adapters derived from policy.

No command strings from spec/ledger content are executed. Adapter IDs resolve through protected versioned registration. For CI, subject and policy roots come from trusted job configuration/base policy; an untrusted PR cannot replace provider credentials/trust roots via flags/environment.

## Exit and eligibility matrix

| Condition | Exit | accountingComplete | transitionEligible | readyEligible | admissionEligible |
|---|---:|---|---|---|---|
| Valid authoring | 0 | stage-specific | only authoring operation | false | false |
| Complete pre-tasks | 0 | true for pre-tasks | task generation only | false | false |
| Complete ready | 0 | true | implementation planning boundary | true | false |
| Trusted complete admission | 0 | true | admission | true | true |
| Invalid declaration/relationship/evidence | 1 | may be true | false | false | false |
| Missing required input/provider/timeout | 2 | false | false | false | false |
| Honest blocked required obligation | 1 when requesting its dependent transition | true if fully dispositioned | false | false | false |
| Diagnostic fixture receipt | 0 possible for diagnostic operation only | diagnostic | false for real admission | stage-dependent | false |

If an admission request supplies a fixture receipt, return a violation/incomplete result as appropriate, never exit 0 on the admission operation. A diagnostic fixture run must use an explicitly diagnostic command/claim scope.

## Report envelope proposal

```json
{
  "schema": "spec-lint-report/v2",
  "runId": "example-diagnostic-run",
  "stage": "ready",
  "claimScope": "static-ready-only",
  "subject": {"kind": "tooling", "id": "006-spec-lint-enforcement"},
  "semanticInputDigest": "sha256:EXAMPLE_NOT_A_REAL_DIGEST",
  "accountingComplete": true,
  "transitionEligible": false,
  "ready_eligible": false,
  "admission_eligible": false,
  "exitCode": 1,
  "checks": {"applied": ["SL-P3-002"], "completed": ["SL-P3-002"], "incomplete": [], "notApplicable": []},
  "diagnostics": [{
    "rule_id": "SL-P3-002",
    "severity": "error",
    "artifact": "repo:specs/example/enforcement-ledger.json",
    "location": {"json_pointer": "/3/evaluator"},
    "related_ids": {"obligation": "OB-004", "task": "T001"},
    "expected": "task explicitly covers OB-004 and its consumer variant",
    "actual": "task covers only OB-001",
    "repair": "Bind the matching evaluator task or declare the missing work; keep readiness false."
  }]
}
```

The example is illustrative, not evidence or a valid digest fixture. Preserve v1 report field compatibility through a documented versioned serializer. New diagnostic IDs in the scenario catalog are reserved semantic contracts; register them before implementation and do not reuse existing IDs for unrelated meanings.

## Atomic transition sequence

```text
resolve action -> derive required stage -> snapshot input versions
  -> validate required checks -> validate review/provider where needed
  -> atomically publish immutable candidate snapshot + report
  -> consumer validates grant digest/action/stage -> consumes same snapshot
  -> propose result for checkout only if current checkout still matches
```

Before snapshot publication, changing input versions yields exit 2 and no advance. After publication, the action reads only that immutable snapshot: changes to the mutable checkout cannot enter the authorized action. If the checkout changes before result application/promotion, require a new candidate instead of applying the stale result. Final hash comparison followed by mutable-file consumption is expressly forbidden. The wrapper must not set `.specify/feature.json`, promote status or overwrite current successful output until the gate permits its intended operation. Read-only discovery remains read-only. Context switches A -> B -> A re-resolve the subject and current digests, never reuse B's report.

## Adapter contract

Adapter registration declares executable ID/version, input/output schema, time/resource limits, allowed roots, and applicability. Output carries status, selected IDs, completed IDs, per-ID outcomes, diagnostics and artifact references. Invalid/truncated/empty JSON, missing IDs, nonzero exit and timeout are incomplete/violating according to the cause; zero child collection for nonempty required scope never succeeds. Clean up process groups and temporary files on success/failure/cancel/timeout.
