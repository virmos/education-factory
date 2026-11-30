# Implementation Status

Readiness State: Draft — engine enforcement implemented and locally verified; admission, CI rollout and registry promotion remain open.

## Implemented (external `spec_lint` engine, 2026-09-15)

The documented ready/admission escapes are repaired in the external engine
(`/home/ubuntu/.config/reasonix/workspaces/web-server/scripts/harness/validators/spec_lint/`):
executable JSON Schema validation, path/pointer confinement, trusted-only
admission, requirement-bound evaluators, concrete consumer instances, mandatory
field contracts, structured failure lenses, independent source conservation, and
resolved placeholders. Two independent review rounds found and the fixes closed
additional escapes (whitespace values, placeholder variants, keyword/ID stuffing,
dead consumer warnings, path confinement, unpinned schema, empty conservation
baseline, scope-only transition bypass, self-approved N/A lens, untracked
selection, opt-in adapters, workflow exit protocol).

Documented in `docs/spec-lint/05-enforcement-coverage-ledger.md` with an
evaluator and nearest control per rule. `validation.md` records the executed
evidence. The engine suite is 121+ tests; the original 14-case corpus and the
implementation-review probes reject as intended.

## Not implemented / unchanged

- No product, database, API or frontend behavior is changed.
- No registered feature status is changed.
- The proposed 64 scenario evaluators remain unexecuted; T001–T192 remain
  reserved for later task generation, not existing tasks.
- Real admission is blocked pending OP-01 (trusted read-only receipt provider);
  `--evidence-manifest` is diagnostic-only and can never grant admission.
- OP-02 (hash-pinned CI bundle install and remote required-check configuration),
  OP-03 (complete source reads), OP-04 (portable context updater), OP-05
  (generated tasks plus ready/analyze) and OP-06 (trusted review provider) remain
  open. See `research.md` and `docs/spec-lint/05-enforcement-coverage-ledger.md`.
