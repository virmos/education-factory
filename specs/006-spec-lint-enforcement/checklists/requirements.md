# Planning quality and readiness checklist

Status: planning review. Checked items mean the named planning artifact exists and was compared, not that proposed behavior is implemented.

- [x] Spec defines author/reviewer/CI outcomes and scopes tooling separately from HR product changes.
- [x] 26 requirements map to independently addressable scenarios and acceptance rows.
- [x] 64 scenarios retain exact wrong behavior, expected rejection, nearest control and same-consumer proof.
- [x] Consumer inventory evaluates all six template categories and C01–C09 tool surfaces.
- [x] Source interpretation is labeled; original review evidence is preserved separately.
- [x] Stage design avoids requiring actual tasks before task generation.
- [x] Trust anchors, expected scope and current window are independent of submitted evidence.
- [x] Exact ID-set reconciliation, cleanup, timeouts, source races and restart behavior are specified.
- [x] Plan covers ownership, v1/v2 compatibility, migration/debt, CI provisioning, rollback and performance measurements.
- [x] Existing/proposed commands are separated and unavailable controller/updater interfaces are recorded.
- [x] Compared with prior machine-linter plan for architecture, code/interface examples, tradeoffs, operational detail and migration depth.
- [ ] OP-03 full implementation startup/source reads and per-pilot canonical/harness review complete.
- [ ] tasks.md generated, all reserved bindings resolve, mandatory foundation/release tasks included.
- [ ] Full ready lint and independent post-task analyze complete against original intake.
- [ ] Every new/changed evaluator demonstrates intended rejection and nearest control.
- [ ] OP-01 trusted receipt provider, OP-06 independent review provider and OP-02 clean CI/required-check integration verified.
- [ ] Registry/canonical/harness/index parity and runtime/public admission evidence complete where applicable.

## Eight-parity disposition

| Parity | Planning disposition | Gate still required |
|---|---|---|
| P1 status | Draft consistently; no product registry changes | Promotion validates all affected current surfaces/namespaces |
| P2 requirements | Spec, source mappings, acceptance and scenarios mapped | Tasks and canonical product projections when applicable |
| P3 binding | Reserved typed task roles, executable evaluator null/written-only | Actual task bindings at ready, executed selectors at admission |
| P4 consumers | C01–C09 explicit | Same-consumer execution and independent scope review |
| P5 authority | D-01–D-08 engineering decisions; no ambiguous HR arithmetic | Trusted provider/window/CI configuration evidence |
| P6 fields | Typed report and request representations defined | v2 schema and real parsing/output verification |
| P7 receipts | Original review labeled historical; no new admission claimed | Trusted current controller and runtime receipts |
| P8 indexes | Package inventory and ranges generated from source data | Revalidate after tasks/schema/consumer edits |
