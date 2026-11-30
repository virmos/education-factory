# Source and graph contract

Status: proposed v2 sidecar design, not a change to the installed canonical feature schema.

## Authoring input and trust split

```text
protected policy + reviewed source snapshot -> expected inventory
spec/plan/tasks/sidecars                    -> generated graph
review provider                             -> authorized review of same digests
```

ExpectedInventory cannot be regenerated from only the generated graph and then treated as independent. For existing subjects, compare with the base reviewed source snapshot. New intake requires review of original sources and clause extraction. Each mandatory source section/table row/comment becomes an addressable clause; a compound requirement is split into independently observable obligations.

## Root-qualified reference

```json
{"root":"canonical","path":"source/features/audit-employee-update/feature.yaml","sha256":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}
```

Root aliases are mapped by trusted workspace/CI configuration. Relative path cannot contain traversal or resolve outside its root through symlinks. An author cannot add an arbitrary new root. Duplicate basenames remain distinct. The digest above is illustrative.

## Typed binding example

```json
{
  "obligationId": "OB-012",
  "requirementId": "FR-007",
  "scenarioId": "SCN-012",
  "consumerInstanceId": "C04",
  "sourceVariant": "wrong-existing-task",
  "implementationTaskId": "T035",
  "evaluatorTaskId": "T034",
  "verificationTaskId": "T036",
  "state": "planned"
}
```

At pre-tasks, these IDs are reserved work. At ready, they must exist as tasks with explicit role and coverage. At admission, the evaluator resolves to a registered executable selector and its exact observed assertion. A task that covers only another requirement cannot satisfy this binding. Multiple explicit variants may share a task; each variant still requires its own result mapping.

## Schema dispatch

- v1 manifest validates against the existing schema, with documented compatibility repairs instead of permissive guessing.
- Proposed `spec-lint-subject/v2` references independently versioned inventory, graph, review and canonical artifacts. Strict additionalProperties rules and version dispatch apply at every layer.
- Add sidecar schemas for source/fact inventory, scenario catalog and task bindings. Keep original and interpreted text distinct.
- Mandatory artifact rules depend on subject kind, change type and stage. Tooling subject can omit product feature.yaml with policy classification; product subject cannot omit it when its gate requires it.
- Required IDs in current plan/spec/acceptance/tasks/canonical surfaces must resolve; historical/tutorial code examples do not supply current coverage.
- Scoped placeholder detection uses mandatory fields/sections, not global bans on literal words and not only author-declared patterns.

## Reviewed exclusion

Required fields: stable ID, exact target IDs, rationale, owner, independent reviewer reference, approved source/policy digest, effectiveAt, expiresAt and optional supersedes. Supersession is additive, no cycles. At expiry the exclusion is invalid; no null/blank expiry means forever. Exclusions cannot remove required receipt trust, skip a mandatory runtime assertion or waive a changed obligation to obtain promotion.

## Baseline semantics

A legacy DebtEntry preserves an exact finding signature (rule, subject, entity, source digest), owner, reviewer, expiry and reason. A baseline is not an applicability exclusion: the obligation remains required and the finding remains visible. Report/debt lanes can account for untouched legacy debt; ready/admission promotion always evaluates the full rule. New or worsened findings and touched obligations cannot inherit a baseline. Dry-run migration must not rewrite baseline dates or source hashes to hide drift.
