# Planning review and readiness

**Draft — no implementation or runtime acceptance.** This authoring review covers the new package, not an independent agent review. Source review cannot prove the absence of all other defects.

## Coverage and inherited claims

All original R01–R13 and graph G01–G03 have explicit FR/OB/evaluator/implementation/verification bindings. The package has 22 obligations and 69 implementation tasks; T001–T036 have fresh local implementation evidence while the remaining tasks stay unchecked. Scenario count is computed by tools/validate_plan.py and recorded in README.md. Every obligation has failure, nearest control and replay plus mechanism-specific children. Planned test selectors are deliberately not described as whole-pack acceptance results.

| Inherited assurance | Why it must be reopened | New coverage |
|---|---|---|
| 006 Q08 scoring correctness | incidental numeric match, missing zero-score anchor, incomplete human replacement admission | OB-009/010/011 |
| 006 Q09 correction/retraction parity | criterion totals versus replay, missing projection dispatch | OB-003/004/020 |
| 006 Q10 failure schedules | real shipped worker and late revision behavior | OB-004/005/016/022 |
| 006 Q13/Q14 blueprint/variants | publication drift, generic membership bypass, MCQ round trip, availability | OB-006/007/008/014 |
| 006 Q15 feedback; Q17 context | real export dispatch, same-consumer readback and stale selections | OB-005/020 |
| 006 Q19/Q20 routing/qualification | added mandatory children cannot inherit old acceptance | OB-022 |
| Existing curriculum/graph claims | unknown treated as deficit, siloed evidence, historical conflict and stale candidates; storage lacks multi-node enforcement | OB-001/002/012/013/015–019 |

Historical003/004/005/006 receipts remain immutable and meaningful only for their recorded manifests/environments. This pack does not rewrite old completed task checkboxes or broad registry status. T069 adds runtime routing after tests exist; draft008 is currently selected through .specify/feature.json and this index.

## Eight-parity disposition

| Gate | Current disposition |
|---|---|
| P1 status | All008 artifacts say Draft/planned. Registry has no008 runtime qualification entry; adding one is a release task, not a claim now. |
| P2 IDs | Local22 FR/OB mappings and source finding conservation checked. External canonical synchronization not claimed; user Codex memory makes Reasonix optional. |
| P3 evaluators |22 non-null planned evaluator task/selector bindings. None is an executed product acceptance result. |
| P4 consumers |12 concrete consumer instances, source path, writer, artifact and real-path assertions in consumer-research.md. External linter manifest mapping remains incomplete. |
| P5 authority |10 source-grounded decisions plus field authority and revision contracts. External engine authority bindings not fully encoded. |
| P6 fields | Per-field stored type/unit/mutability and display/post-back contracts in data-model.md. External engine field-schema mapping remains incomplete. |
| P7 receipts | Planning receipts only; historical runtime receipts referenced as historical. No fresh fix/green claim. |
| P8 links/counts | Local validator checks Markdown links, counts, IDs and required children. Cross-directory review links are valid repo links but external engine disallows escaping the spec directory. |

## Verification performed and limitations

The repository Spec Kit setup/prerequisite scripts resolve008 successfully. Context update `update-agent-context.sh agy` succeeds for the existing context file; it warns that the template for creating new files is absent. An explicit current-focus note corrects stale historical claims that all helper scripts are absent.

The optional semantic linter was attempted. System Python3.8 fails importing its modern type annotations. Retrying with the project's Python3.12 runs the engine but exits2: its parser does not recognize this pack's requirement headings, task checklist and ledger shape, and it reports registry/consumer/field/failure-lens/conservation manifest omissions. The local validator is intentionally narrower and does not override that result. Full Implementation-Ready status is withheld until a compatible canonical manifest/parser adapter and all parity checks are satisfied. Retain exact reports in planning-evidence.json's directory; do not loosen the engine or pretend its errors are product failures.

Owner: implementation lead for authoring interoperability, database/curriculum engineer for isolation/role and migration proof, release engineer for all real boundary receipts. Rerun the three quickstart authoring commands after adapters or artifacts change. The planning deliverable is usable as a detailed implementation roadmap; it is not semantic admission or product closure.

## Cross-artifact analysis

No original finding is intentionally deferred. Formula relationships, trigger isolation and complete merged-batch validation are separate obligations rather than one generic DAG checkbox. Diagnosis policy is explicitly an initial engineering choice with teacher review, not validated psychometric inference. Additional book ingestion edge integration is proposed; the current library worker is not falsely described as already writing prerequisite edges.

The main remaining admission gap is interoperability with the imported specification linter and its registry/manifest schema. Runtime risks to resolve by the prescribed tasks include SERIALIZABLE behavior under deployed RLS/roles, legacy graph quarantine, unavailable old rubric snapshots, provider classification quality and real worker/format dispatch. These are testable implementation gates; no runtime success is asserted by source inspection.
