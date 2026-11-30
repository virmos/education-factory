# Interface and evidence contracts

All new paths below are proposals. Existing API routes remain authoritative until an implementation task deliberately extends them with compatibility checks. Consumer-research.md identifies existing symbols. A provider fixture is a test double; a real worker is an operating-system process that executes the ordinary job path.

## 1. Verification dispatcher and receipts

Proposed CLI: `.venv/bin/python scripts/verify_competitive_mvc.py --scope LOCAL|COMPETITIVE|SCHOOL --output <fresh-directory>/decision.json`, or `--obligation CMxx`. LOCAL selects CM01–CM24, CM26, CM27 and CM34, including A1–A6 preparation children inside CM26. It excludes actual CM25 competitor trials and CM28–CM33 external acceptance. COMPETITIVE adds CM25. SCHOOL adds CM28–CM33 and delegates actual acceptance to the existing acceptance verifier. No selector silently narrows mandatory children.

Exit 0 means only selected-scope completion, 2 invalid input/evidence, 3 failed execution, 4 blocked/inconclusive. `--output` refuses overwriting an existing run. Selected/executed/evidenced IDs must match exactly; every child has status, expected/observed values, source/control evidence and runtime identity. A missing test, skipped test, missing process, mock-only proof or changed manifest cannot yield success. The implementation must validate before aggregate arithmetic; input status is an allowlist, not a denylist.

Required evidence fields: schema_version, run_id, obligation_id, child_id, actor_kind, actor_id, verifier_id, model_identity, prompt_sha256, claim_scope, dataset_origin, environment, source_manifest_sha256, input_sha256, protocol_sha256, command argv, exit_code, timestamps, expiry, artifacts(path/sha256/type), expected, observed, negative_control, nearest_control, result and limitations. Do not log credentials or unrestricted student text. AI claims always retain authentic_qualified=false and serving_authorized=false. Measured competitive conclusions live in a separately validated comparison result and are scoped to actual executed tasks.

The canonical persisted field names are result, claim_scope, actor_kind=AI and dataset_origin from data-model.md and ai-claim.schema.json. Unknown/conflicting aliases reject. Schema validation alone cannot authenticate execution, compare implementer/verifier identity, or establish rights; the evaluator must enforce those semantic rules.

## 2. New source bridge and paper workflow

Proposed `POST /api/v1/library/questions/{id}/assessment-copy` takes expected_source_revision, rubric_revision, purpose and idempotency_key. Success returns assessment_question_id and immutable source binding. Repeated identical request returns the same ID; changed reused key or stale expected revision gives 409; unauthorized source 403; malformed mapping 422. The new bridge verifies source use rights independently of UI visibility.

Proposed `POST /api/v1/paper-imports` accepts a protected artifact reference, supported template ID and class revision. It returns 202 + job ID. `GET /api/v1/paper-imports/{id}` authorizes tenant/class/actor. `POST .../{id}/confirm` binds expected transcription revision, learner/item mappings and corrected text. Unknown learner, missing page or unresolved ambiguity returns 422 PAPER_REVIEW_REQUIRED with zero submissions. Confirmation uses the ordinary durable submission contract, not a direct completed-score write.

```json
{"expected_revision": 2, "learner_id": "synthetic-learner-07", "items": [{"question_id": "q1", "text": "v = s / t", "source_region_id": "page1-r3"}], "idempotency_key": "paper-example-2"}
```

Original pages, OCR alternatives, coordinates and reviewer corrections are retained in protected scope. Teacher persona confirmation in a fixture has actor_kind=AI and does not count as authentic transcription review.

## 3. Feedback, rubric and lifecycle

Existing evaluation endpoints gain compatible per-criterion ticks and expected_revision. Total is derived from sum(ticks)/tick_scale using decimal arithmetic. Total-only disagreement rejects 422 REVIEW_VALUE, stale revision 409, foreign actor 403; zero authority writes in all negatives. Review queue, learner status, dashboard and exports display the same current revision. Batch result lists every requested ID exactly once with terminal status; partial outcome cannot be reported READY without its failures.

Rubric import must round-trip criterion IDs, order, allowed ticks, maxima, descriptions, evidence rules and scale through import → edit → export; malformed or unsupported rubrics reject before mutation. Assessment format settings must have matching student renderer, submitted answer schema and grader. Keys and feedback exports are separate scope checks.

## 4. Interoperability

Implement explicit capabilities per destination: roster read, native assignment/rubric/submission read, approved grade/feedback write, correction and readback. A supported LMS native assignment → local criterion review → destination grade round trip is required for CP15; unsupported external-tool/LTI submission formats produce a declared unsupported result, not empty successful import. Existing OneRoster/LTI/AGS support is assessed per actual destination; do not assume a vendor API.

Delivery key binds tenant, external assignment/learner, local evaluation revision and payload digest. Timeout-after-commit requires destination lookup before retry. Same revision publishes once; newer approved revision is an explicit update. Removed scope or revoked credentials block writes. Simulator and actual vendor server identities differ in the receipt schema and presentation. External contacts and writes require session authorization; the plan itself is not that authorization.

## 5. Operational protocol and negative controls

CM03/CM22 require real PID/container identity, worker claim, lease, raw attempt and terminal inventory. Memory records include RSS plus device metrics when applicable; tracemalloc alone cannot represent full model memory. Cold starts use fresh processes/model loads. A loop label is not proof. All attempts include failure/invalid/retry/abandonment cost and latency. Record queue wait independently from inference.

CM34.school_rejection_control is a **synthetic gate test** proving that absent genuine A1–A6 evidence blocks SCHOOL. It is required for LOCAL and never requires fabricated external evidence. Actual school acceptance is exclusively CM28–CM33/M1. Each AI preparation child may reach AI_VERIFIED independently while its corresponding external parent remains BLOCKED_EXTERNAL.

## 6. Competitive numerical decision

Freeze 12 workflow families ×30 cases (360), grouped into the research document's eight reporting bundles. Completion ≥95% in every family; candidate-minus-comparator completion lower one-sided 95% bound ≥−0.05. Noncritical error candidate-minus-comparator upper one-sided 95% bound ≤0.02; no critical authority/isolation/key-leak failures permitted. A small sample may be INCONCLUSIVE; do not equate observed zero failures with proof of a tight margin. Pilot variance determines a prospectively expanded sample before confirmation.

Cost parity ≤1.10× cheapest quality-qualified comparator per usable output, with unknown cost left unknown. Optional cost superiority ≥20% lower cost against each named comparator separately. Workflow advantage ≥20% improvement on the prespecified evidence-to-next-lesson journey with quality guardrail; AI timing claims explicitly concern agent-operated tasks. Scoring superiority uses feature004's larger corpus and family bootstrap, not the 360 workflow cases. Correct multiplicity across 16 capability families using prespecified Holm adjustment at familywise 0.05 for confirmatory superiority; descriptive exploratory results remain labeled exploratory. Neither research suggestions nor failed experiments may retroactively rewrite these locked thresholds.

## 7. Actor, scope and claim policy (T002)

Local engineering receipts use the canonical claim schema `contracts/ai-claim.schema.json` and are governed by these closed allowlists. Unknown, absent or conflicting aliases reject; schema validity alone never authenticates execution.

- `actor_kind` is exactly `AI`. `HUMAN` and `EXTERNAL_AUTHORIZED` are reserved external evidence classes that no AI execution may occupy: an AI-produced artifact must never be relabeled, and a request to promote it exits 2 `SCOPE_VIOLATION`.
- `claim_scope` is exactly one of `LOCAL_SYNTHETIC` or `NAMED_TEST`. `HUMAN_FIELD`, `VENDOR`, `SCHOOL` and production scopes are external and not selectable locally.
- `dataset_origin` is exactly one of `SYNTHETIC` or `RIGHTS_EVIDENCED`. Synthetic rows may never satisfy an authentic/rights gate, and origin survives every downstream projection, export and split.
- `result` is exactly one of `PLANNED`, `RUNNING`, `AI_VERIFIED`, `FAILED`, `BLOCKED`, `INCONCLUSIVE`, `STALE`, `EXPIRED`. `AI_VERIFIED` additionally requires nonempty immutable release identifiers, `exit_code == 0`, at least one hashed artifact, nonempty `expected`/`observed`, actor/verifier provenance differing from each other, and timestamps within their expiry; missing `source_manifest_sha256`, `input_sha256`, `protocol_sha256` or `prompt_sha256` rejects.
- `authentic_qualified`, `serving_authorized` and `superiority_claim` are always `false` in AI claims. A forge, a stale hash, a changed environment or a builder reviewing its own output exits 2 `SCOPE_VIOLATION`; the nearest control is the identical artifact retaining its correct synthetic scope and independent verifier.

The locked local synthetic fixture manifest is `contracts/fixture-manifest.json`. It hashes every fixture in `tests/fixtures/competitive/` and the inherited `tests/fixtures/scoring/` corpus. Fixtures are original, synthetic, `dataset_origin=SYNTHETIC` and may not include real learner data, sealed challenge items or third-party content. Any added or mutated fixture invalidates prior local receipts and must be re-locked before evidence is regenerated.
