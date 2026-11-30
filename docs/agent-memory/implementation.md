# MVC implementation context

User authorizes local implementation of docs/mvc/01–08, all A1–A6 mandatory.
No real learner collection, external contact, contract execution, shared
production deployment or incurred costs are authorized. User does not yet know
school/vendor/deployment/reviewers; prepare a Vietnam school selection package.

At startup all application files were untracked. Preserve them. Initial source
archive and hashes are in `evidence/codex-mvc-20260905-implementation-01/`.
Original `data/demo.db` must not be used for destructive testing. Baseline API
replay uses a temporary DB; browser baseline uses `/tmp/khtn-mvc-baseline-20260905.db`.

Roadmap and global memory were read in the initial implementation session.
`docs/implementation/tracker.json` is current status; specifications remain
unchanged. `feature_list.json` is harness routing. Empty/partial routes are
blockers, not skipped passes. All six acceptance requirements remain unmet.

Architecture: modular FastAPI, PostgreSQL, real OIDC identity plus class policy,
immutable typed evidence, deterministic clauses, task-trained concept ranker,
durable vendor delivery/readback. Existing visual direction is retained.
Local synthetic identities/content can test mechanics only. Do not invent
reviewed curriculum, training rights, vendor receipts or outcome results.

Continuation state: migrations 001–013 applied on isolated local PostgreSQL.
New app is `python -m khtn --local`; `--with-inference` explicitly opts into the
experimental loopback ranker. Durable EXPORT worker is separate and jobs have
lease fencing/rechecks. Browser-backed CSV/XLSX downloads were independently
parsed after app restart; evidence under implementation-01. Imported result
correction now revises result/evidence atomically and stales old comments/files.
Full roadmap remains incomplete (instructional/group flows, vendor, intended
production/legal and real study still outstanding); no acceptance claim.

User supplied four math PDFs and asked to continue training on publicly
available books. No license/permission reference was actually supplied. Record
this honestly in `ml/source_intake.json`; user authorizes local experimental
processing, not fabricated rights evidence. Images/OCR stay in `.local/`.
Training used 58 explicitly generated train-only observations (six book-inspired
out-of-scope algebra observations), no teacher reviews and no held-out claims.
Three seeds 17/29/43 adapt the final two pretrained multilingual encoder layers.
Seed 17 was rerun with exactly matching checkpoint tree hashes. Weights and raw
development records are in `.local/models/` and `.local/ml-data/`; code/cards in
`ml/`. A1 remains unmet. Never relabel these examples as human-authored or sealed.

T09 continuation: migration008 team_assignments on local DB. Two-account browser
handoff sent/accepted/completed a live ten-member group (earlier correction removed
Minh); isolated API fixture verifies eleven members. Per-learner eligible sources
use keyset pagination; returned contributions pin evidence revision IDs and register
staleness dependencies under event locks. Browser correction shows stale warning
without rewriting historical membership/response; separate ten-member control stays
unchanged. Evidence `team-verification.json`; suite100 passed. T09/E04 still partial:
reviewed check integration and full prescribed eleven-member browser corpus pending.
App PID2512364 port8872, worker unchanged. No ML service or acceptance promotion.

Current continuation (2026-09-05): migrations 010–013 add candidate/check
administration, durable vendor deliveries and temporal ID mappings, content-free
telemetry, and no-fabrication A2/A6 analysis support. The local worker was
restarted with `--vendor`; the synthetic receiver still cannot close A3. The
full unit/integration suite now passes 141 tests. The routed harness run
`codex-mvc-20260905-verification-03` records zero command failures but correctly
marks all partial/no-command routes blocked.

Fresh browser evidence exercised a real candidate → draft → approve →
administer → item-review path for a synthetic learner. It exposed and fixed an
approve/read boundary bug: the transition response omitted `student_id`, so the
UI now performs an authoritative GET before rendering administration. The
capture includes each mutation, 200 response, follow-up read, telemetry event,
and the rendered REVIEWED dialog plus an unaffected class workspace. Print
student/key artifacts were independently hash-checked, and the study CLI
rejects `TEST_FIXTURE` under `--require-authorized`.

Tracker and run evidence are updated in `docs/implementation/tracker.json` and
`evidence/codex-mvc-20260905-implementation-01/run.json`. A1 remains blocked by
rights/held-out/promotion failure; A2–A6 remain blocked by missing named
partners, production deployment and legal/evaluation authorization. Never
describe the MVC as accepted while those gates are unmet.

Recovery/accessibility continuation (2026-09-05): added
`scripts/rehearse_recovery.py`. It validates the labeled local PostgreSQL
container, streams a matching-version custom dump into a uniquely named
temporary database, replays checksummed migrations, compares key business
counts, and performs a scoped roster read through the runtime/identity roles;
the temporary destination is forcibly dropped and the source remains untouched.
The rehearsal is recorded in
`evidence/codex-mvc-20260905-implementation-01/recovery-rehearsal-20260905.json`
and routed as a partial E11 check. Fresh 390px overflow/label and dialog focus
evidence is now tracked for E12; desktop/200% zoom, keyboard corpus, process
restart mutation and full acceptance-stack checks remain open.

Final local verification continuation (2026-09-05 09:36 UTC): the teacher-facing
result-import workspace is now served by the production-shaped static allowlist.
A fresh browser session selected the scoped assessment, rendered malformed-header
and invalid-unit errors, required a correction reason, created a new preview,
and completed a teacher-confirmed replay commit (`created=0`, `replayed=1`). The
commit response was followed by `GET /imports/results/previews/{id}` returning
`COMMITTED`; the unchanged 42-learner class roster was retained as a control.
The synthetic source counts remained 164 result keys, 165 revisions and 166
evidence events. A 390px viewport check reported document/client width 375 and
exposed both import labels. Final full suite: 141 passed, 1 warning; all
JavaScript syntax checks and changed-file Ruff checks pass. Routed verifier 07
ran every configured automated command successfully but correctly left partial
routes BLOCKED. E01 remains partial because the browser run is one-row/replay,
not the prescribed 164-row corpus; E11/E12 and A1–A6 remain unmet.

Role-boundary continuation (2026-09-05 09:47 UTC): the class attempts endpoint
now returns `can_import` from the active membership, and the workspace disables
file/preview controls for the read-only lead account while retaining roster and
attempt visibility. A fresh lead browser capture and integration test verify the
message and server-side denied preview write. Final suite after this guard is
142 passed with one warning; the recovery rehearsal still passes with matching
13-migration hashes and untouched source.


Final verification continuation (2026-09-05): added fill-only dependency records at
`integrations/vendor-intake.json`, `docs/implementation/deployment-security-intake.json`,
`docs/implementation/legal-operational-intake.json`, and
`docs/implementation/evaluation-intake.json`. Each is `PENDING_INPUT` and contains no
credentials, learner data, vendor approval or legal signoff. Added
`docs/implementation/security-control-matrix.md` and linked it from the README and
local operations runbook; it maps local isolation/session/request/database/authorization,
outbox/replay, recovery and observability checks while keeping TLS/MFA/managed
secrets/deletion-incident exercises and independent assessment explicitly external.

The latest full suite is 142 passed with one dependency deprecation warning; all six
JavaScript files pass `node --check`; changed Python files pass Ruff. Routed verifier
`codex-mvc-20260905-verification-10` matches the final routing hash and records 17
zero-exit commands with all 19 scenarios BLOCKED where partial or field/deployment
checks remain. The latest disposable restore rehearsal matches all 13 migration hashes
and key business counts, rejects a corrupt dump and leaves the source untouched. The
empty acceptance example is still rejected with exit 1. App and vendor worker remain
alive on loopback. All A1-A6 remain unmet; never call the MVC accepted.

Large-file import continuation (2026-09-05 10:34 UTC): the result preview now renders a
maximum of 40 rows per page while retaining every server-parsed row, issue and correction
field. Draft correction values/reasons persist across pager rerenders and a new upload
resets the page/drafts. A fresh Playwright run verified the 164-row synthetic fixture
(163 valid, one invalid at line 96), page 2 traversal, correction to 164 valid rows and
200 responses for preview/revision; a separate post-change single-row run verified
teacher-confirmed commit and repeat replay (`created=0`, `replayed=1`) with 200 responses.
The agent-browser full-row timeout is preserved as historical harness evidence; the
independent Playwright surface is responsive. `demo_readiness.py` now checks the pager
and returns `READY_FOR_SYNTHETIC_DEMO`; the new artifacts are listed in the tracker and
run note. Full suite remains 142 passed with one warning, JS syntax and targeted Ruff
pass, routed verifier 11 has zero command failures but all 19 routes BLOCKED, and the
acceptance verifier final3 exits 1. A1–A6 are still unmet and no MVC acceptance claim is
permitted.

Verifier-refresh continuation (2026-09-05 10:39 UTC): after refreshing the E01 routing evidence, verifier
`codex-mvc-20260905-verification-12` was rerun against the current `feature_list.json` (SHA-256
`88a7171cddc00120bb4f1d5eb078dca02573ff8c5cda4ee5d31c669eb63f2692`). Every configured executable command
returned exit 0 and no route failed; all 19 scenarios remain explicitly BLOCKED because the routes are
partial or specification-only. The verifier exits 1 with `technical_success: false` and `mvc_acceptance:
UNMET`. The tracker and run evidence now include verifier 12. The local synthetic demo is ready; A1–A6
remain blocked by rights, authorized field study, named vendor receipt/readback, intended production security,
legal/operational authorization and measured teacher-time evidence.

E01 matrix continuation (2026-09-05 10:44 UTC): added
`scripts/rehearse_import_matrix.py`, a disposable PostgreSQL/runtime rehearsal that records
only status codes, error codes, hashes and business counts. It passed invalid-row atomicity,
malformed headers, semantic replay and changed-content conflicts (`IDEMPOTENCY_CONFLICT` and
`RESULT_CONFLICT`), duplicate-file rejection, and an injected eighth-row database fault with
zero partial writes followed by a successful retry. The persistent source database preview
count stayed unchanged and the temporary database was dropped. Verifier
`codex-mvc-20260905-verification-13` matches feature routing SHA-256
`d055dda4c7b7885266669bb4b6abcaa7cd6eaccabe2ec088e6437cedab3aec0a`; E01 is now VERIFIED,
E02–E19 remain BLOCKED, and technical/MVC acceptance remains false. A1–A6 still require real
rights, field-study, vendor, deployment/security, legal and teacher-time evidence.

E12 continuation (2026-09-05 10:53 UTC): added
`scripts/rehearse_accessibility.py`, a CLI-first disposable Playwright rehearsal for the modular workspace.
It verifies a 1440px desktop layout, 200% zoom without horizontal overflow and with visible critical
controls, 390px mobile labels/overflow, keyboard activation of a roster profile, native dialog focus
containment through Tab, Escape close/focus return, and the expected initial unauthenticated session
probe with no other console errors. It saves a screenshot and structured JSON. The worksheet-rendering
test is routed alongside it. Verifier `codex-mvc-20260905-verification-14` matches feature routing
SHA-256 `897049e16b3eea33cc13645e01e4ee9875b2e22aa6913c74253c6d56e0249edd`; E01 and E12 are VERIFIED,
E02–E11/E13–E19 remain BLOCKED, and technical/MVC acceptance remains false.

E11 continuation (2026-09-05 10:58 UTC): added
`scripts/rehearse_restart_boundary.py`. It queues a synthetic export through the runtime API,
claims it with the worker, closes the first app database before publication, expires the lease,
starts a fresh app/worker, verifies one READY manifest and fences the old lease as `LEASE_LOST`.
The accessibility rehearsal now also logs out, reloads, and verifies no roster/dialog state is
resurrected from browser cache. Verifier `codex-mvc-20260905-verification-15` matches routing
SHA-256 `8aabec2e711746ef5aa8d932320225d746a7fd781dee21fc507d8a0c0eaea8d7`; E01, E11 and E12
are VERIFIED, E02–E10/E13–E19 remain BLOCKED, and technical/MVC acceptance remains false.

Final local checks continuation (2026-09-05 11:01 UTC): the repository suite remains green at
142 passed with one Starlette dependency deprecation warning. All web JavaScript files pass
`node --check`; `demo_readiness.py`, `rehearse_import_matrix.py`, `rehearse_accessibility.py`,
and `rehearse_restart_boundary.py` pass Ruff. Readiness final6 returns
`READY_FOR_SYNTHETIC_DEMO` with all 16 checks passing and A1–A6 explicitly
`BLOCKED_EXTERNAL_EVIDENCE`. No persistent source data was reset.

Supervisor/developer review continuation (2026-09-05 13:55 UTC): user requested
architecture/demo review and improvements, then confirmed no school/vendor selected.
Current review is docs/implementation/supervisor-review-20260905.md; historical
plan/index now point to it. Added teacher task navigation and moved metrics below
workflows. Fixed readiness exceptions incorrectly yielding READY, fresh routed
artifact ownership and source drift detection, cluster-role migration race via
common maintenance DB lock, and filename HTML injection in import preview.
Fresh isolated browser import covers 164-row invalid/correct/confirm/commit/replay,
filename literal rendering and unchanged roster. Rehearsals now get unique command
artifact folders. Full run codex-review-20260905-complete-1344 recorded 34 zero-exit
commands, 11 verified routes and 8 blocked external/partial routes; 144 tests passed.

Follow-up extracted export contracts/use cases into src/khtn/application/exports.py;
API and worker share it without importing HTTP handlers into background jobs.
New boundary test plus full suite: 145 passed, one dependency warning. Restarted
local app and vendor worker gracefully; current processes were launched by this
session with logs evidence/codex-review-20260905-export-service/{app,worker}.log.
Fresh affected routes codex-export-service-verify-1355: 13 zero-exit commands,
E06/E07/E08/E11 verified, E16 blocked for actual vendor. Browser downloads parsed
independently, restart lease/recovery checked, unchanged source manifest and every
artifact hash verified. Structured phase evidence in each review run.json.
Prepared docs/implementation/demo-evaluation-sheet.md for agreed adult fictional-case
walkthroughs; none conducted. No outreach, real learner collection, vendor writes,
production deployment or acceptance authorized. A1–A6 remain UNMET; overall goal
is active because acceptance/competitive outcomes require external evidence.


ML pre-training review (2026-09-05, codex-ml-review-20260905): latest user requests
improving approach before new training. No new model training or deployment.
Fresh original checkpoint scoring reproduces raw top1 10/46, top3 26/46 and all
abstention. Added experimental grouped RankNet+BCE anchor, BM25/RRF controls,
dev-only policy selection and matched-coverage selective bootstrap comparisons.
Reject existing 1200-row synthetic v3: same generator disguised by split-specific
author IDs (GENERATOR_SPLIT_LEAKAGE). Generator now preserves true author/template
families. Keep old artifacts; no new independent test claimed. Initial 12-case
local reviewer batch is prepared, unreviewed. See current ML approach review,
model/data cards and run evidence. E14/model advantage/local acceptance remain
unmet. Existing SSH auth was denied; no credentials handled and no remote job.


Retrieval strategy continuation (codex-retrieval-strategy-20260905): inspected user
GPU evaluation. Fixed calibration mismatch: random-head score was used to select
thresholds for cosine evaluation. Failed policies now remain null/non-executable.
Added frozen cached MiniLM/E5 retrieval and a development-only benchmark runner;
downloaded E5-small revision 614241f622f53c4eeff9890bdc4f31cfecc418b3 (MIT).
Fresh 160-row retired-dev evaluation favors E5, but 42 new unreviewed synthetic
stress observations show both fixed policies fail coverage/OOS; no winner promoted.
Strategy: pretrained retrieval, independent scope/clarification evaluation and
clean evidence-linked corpus before further adaptation. No training or serving
change at that point. See docs/implementation/retrieval-strategy-20260905.md and run evidence.

Scope-gate continuation (codex-retrieval-strategy-20260905): added deterministic
high-precision `ml/scope_gate.py` with candidate, administrative, unrelated,
unsupported-topic, insufficient-evidence and prompt-injection outcomes. The
adapter and loopback service gate before emission; service preserves the bounded
schema with a zero vector/threshold 1.0 for blocked text. Fresh benchmark-scope-v3
and stress-scope-v3 reports show all 12 stress no-match rows blocked and zero
scope-gated false suggestions, while semantic ranking remains unchanged. The
gate is a diagnostic quarantine, not reviewed acceptance data or a learned
scope classifier. Focused ML and boundary tests pass (25). RankNet E5 adaptation
completed across seeds 17/29/43 but is weaker on stress and remains experimental.

Supervised retrieval continuation (2026-09-06): added `observation_listwise_loss`
and evaluated a three-seed E5 ListNet-style cross-encoder ablation; its stress
top-one range was 63.3–73.3% with no feasible policy. Added
`observation_contrastive_loss` and `ml/train_embedding.py`, which fine-tunes the
last two E5 layers against the complete concept catalog with multi-positive
softmax and a no-match cosine ceiling. Three CUDA seeds reached 23/30 stress
top-one (76.7%) versus frozen E5 20/30, while one of twelve OOS cases still
survived the raw operating region for every seed. On the retired 160-row
development diagnostic the seeds reached 98.3%, 95.8% and 99.2% top-one; seed
43 has the lowest development loss and is retained as the next experimental
candidate. The stronger no-match ablation did not improve stress policy
feasibility. `ml/serve.py` now supports the experimental E5 checkpoint contract;
candidate/admin boundary smoke for seed 43 passed. No rights-backed held-out
corpus, teacher study or promotion exists. See
`evidence/codex-retrieval-strategy-20260905/contrastive-evaluation-summary-v1.json`
and the updated retrieval strategy/model card.

Serving-policy continuation (2026-09-06): wired the selected seed-43
development score-plus-top1/top2-margin policy into the experimental loopback
service through a checkpoint-bound sidecar. A high-margin candidate uses the
0.2384 score threshold; a low-margin candidate is returned with threshold 1.0
and therefore abstains through the existing adapter contract. The administrative
scope control still returns an all-zero vector at threshold 1.0. The boundary
smoke passed and the full suite records 173 passed with one dependency warning;
the post-ablation routed E14 command passes 26 tests in run 16.
The sidecar is diagnostic only; rights-backed data, sealed held-out evaluation,
teacher review and promotion remain absent.

Prototype enrichment continuation (2026-09-06): acquired a VOER candidate
bundle and rejected its nine added snippets because neither diagnostic slice
changed. Built a revision-hashed, one-page-per-concept Vietnamese Wikipedia
catalog from the existing CC BY-SA source bundle (39 added excerpts). With the
same frozen seed-43 E5 checkpoint, retrieval-only scoring improved generated
stress raw top-one 22/30 -> 24/30 and raw top-three 28/30 -> 29/30; the retired
diagnostic stayed unchanged. A compact two-prototype retraining variant reached
23/30 and was rejected. `ml/serve.py` now accepts an experimental catalog path
and rejects a checkpoint/content/catalog policy mismatch before constructing the
retriever. Catalog serving passed candidate/ambiguous/administrative boundary
checks. All catalogs and labels remain unreviewed/legally pending; local
acceptance and teacher readiness are still unmet. Consolidated evidence:
`evidence/codex-retrieval-strategy-20260905/wikimedia-strategy-comparison-v1.json`.

Hard-negative continuation (2026-09-06): added an optional
positive-versus-hardest-negative hinge to the supervised E5 contrastive loss
and ran one bounded seed-43 CUDA candidate (margin 0.08, weight 0.5, two
epochs, compact Wikimedia training view). It was rejected: enriched stress
ranking fell from 24/30 to 23/30 raw top-one and from 29/30 to 28/30 raw
top-three, while the unchanged score-plus-margin policy transferred at only
6/30 coverage. Retrieval-only Wikimedia enrichment remains selected. The
objective and trainer tests pass; the candidate and decision are recorded in
`evidence/codex-retrieval-strategy-20260905/hardneg-strategy-comparison-v1.json`.

Full-catalog continuation (2026-09-06): trained standard supervised E5
contrastive adaptation against the complete Wikimedia multi-prototype catalog
with seed 43 for two CUDA epochs. Raw enriched stress top-one improved to
25/30, but top-three fell to 28/30 and the retained frozen policy covered only
10/30. A 70%-coverage policy selected on the same duplicated stress/ranknet
fixture is not independent evidence. Hold the checkpoint as a challenger and
keep retrieval-only enrichment selected; see
`evidence/codex-retrieval-strategy-20260905/wikimedia-full-trained-strategy-comparison-v1.json`.

Curriculum-boundary continuation (2026-09-06): archived the official Grade 8
KHTN program PDF from the THCS An Đồng mirror as reference-only evidence
(90 pages, SHA-256
`4d8098825841e7de430c298cd76b9e93310682949d92b21d1440c54b75ffa14a`). Added
`scripts/build_curriculum_alignment.py` and the generated
`.local/ml-data/khtn8-curriculum-alignment-v1-20260906.json`. The existing
30-label catalog has only partial objective matches and misses 13 official
units (including safety, reaction rate/catalyst, stoichiometry, Archimedes,
thermal expansion, homeostasis, reproductive health and environmental
balance). Do not add more synthetic training rows until the ontology is
expanded and the next corpus has rights and independent subject review.
Candidate Wikimedia discovery also found 11 revision-hashed pages relevant to
10 of the missing units; they remain a source-intake bundle only and have not
entered training or evaluation. See
`.local/ml-data/khtn8-gap-source-map-v1-20260906.json` and the curriculum audit
run under `evidence/codex-retrieval-strategy-20260906-curriculum/`.
The high-precision scope gate was then extended to quarantine explicit phrases
for those missing units. Ten gate cases (including an in-catalog negative
control) passed, and the routed E14 command still reports 26 passing tests;
the route remains blocked because independent held-out and teacher evidence
are absent.
The follow-up ontology now has 43 candidate labels: all 30 legacy IDs plus 13
new units, with two legacy shared-unit mappings recorded for subject review.
The next-training protocol fixes rights/reviewer admission, family-disjoint
splits, a custodian-held 300-in-scope/200-OOS sealed test, a prospective
challenge set and the BM25/frozen-E5/prototype-E5/contrastive-E5/RRF comparison.
The protocol now also includes a development-only split-conformal prediction
set policy (target coverage 0.90, maximum set size 3, OOS limit 0.05),
implemented in `ml/selection.py` and
`scripts/evaluate_conformal_policy_dev.py`. On the retired diagnostic, seed-43
supervised E5 plus the Wikimedia catalog reached 109/120 bounded set coverage
with 0/40 OOS suggestions; the same policy is rejected on the stress slice
(21/30 coverage, 1/12 OOS). These are diagnostic results only. The consolidated
comparison is
`evidence/codex-retrieval-strategy-20260906-model-comparison/strategy-comparison-v1.json`.

Reviewed-corpus handoff continuation (2026-09-06): added
`scripts/admit_reviewed_corpus.py` and the `sealed_test` split to the ML data
contract. The admission command now enforces the protocol's split names,
published content, rights and reviewer signatures, family isolation, challenge
prospectivity and size gates. A full admission must emit a train/dev-only
JSONL handoff plus a non-overwriting sealed manifest containing IDs, review
hashes and label commitments but no text or labels. Training runners reject
`sealed_test` before model loading. The focused ML suite and routed E14 each
pass 36 tests; the route remains blocked by the absence of a rights-authorized
reviewed corpus, independent held-out evaluation and teacher workflow evidence.
Fresh proof is in
`evidence/codex-retrieval-strategy-20260906-curriculum/harness-checks-20260906-28.json`,
`E14-0-20260906-28.log` and `focused-ml-v12.log`.

Sealed-evaluation continuation (2026-09-06): added
`scripts/evaluate_sealed_corpus.py`. A custodian can now verify the admitted
label-free manifest, per-row review and label commitments, a selection-locked
confirmatory protocol, immutable model predictions and a policy frozen on dev.
The evaluator reports raw, score-selected and conformal set metrics without
retuning and excludes raw text/labels from its output; a tampered commitment
fails before prediction loading. The routed E14 proof reports 38 focused tests
and the repository suite reports 187 passing tests. Readiness remains blocked
by the absence of a real rights-authorized corpus, independent teacher-held-out
evaluation and teacher workflow evidence.

Curriculum-review admission continuation (2026-09-06): added
`scripts/admit_curriculum_ontology.py` and four focused tests. The command
checks draft concept identity, exact curriculum PDF hash/page evidence, active
reviewer roles, reviewer-to-draft content hashes and independence. One
curriculum reviewer can admit train/dev vocabulary wording; sealed vocabulary
use requires two independent reviewers and adjudication on any disagreement.
The report never grants observation training rights or promotion. The current
13-row gap batch fails with missing exact evidence, missing reviewers and
unverified source-rights status, which is the expected external-review
boundary. The focused route now passes 47 tests and the full repository suite
passes 196 tests with one existing Starlette deprecation warning.

Prototype-catalog admission continuation (2026-09-06): added
`scripts/admit_prototype_catalog.py`. It binds each external retrieval excerpt
to the catalog text, source revision and an explicit rights record for
retrieval-catalog and model-serving use, then requires two independent active
curriculum reviewers. The 39-excerpt Wikimedia catalog currently fails closed
with no submitted review or rights records; it remains experimental retrieval
vocabulary and cannot authorize training or promotion.

Source-backed corpus continuation (2026-09-06): acquired 32 of 38 targeted
Wikimedia Vietnamese pages (six titles missing) with revision/content hashes,
and three VOER pages with zero fetch errors and a recorded CC BY 3.0 default
notice. Merged candidate register contains 71 sources; none of the new records
is training-authorized. Added `scripts/build_curriculum_source_derived_dataset.py`
to generate a split-safe 43-label diagnostic artifact: 1,200 rows with
616/206/378 train/dev/test counts, 901 source-derived rows, 299 explicit OOS
rows and no source-page overlap. Fixed future authoring timestamps, duplicate
IDs and cross-split template leakage; the experimental validator now passes
with zero errors. Added `tests/unit/test_curriculum_source_derived_dataset.py`
including a negative copied-row split-leakage control. This is still generated,
unreviewed and candidate-rights data, so training/promotion remain blocked.

Experimental CUDA continuation (2026-09-06): used the local GTX 1660 SUPER for
one seed-43 supervised E5 adaptation on an 822-row train/dev-only projection
(616/206, two epochs). The checkpoint is deterministic, hash-recorded and
marked `EXPERIMENTAL_NOT_PROMOTED`; its 99.36% dev raw top-one versus 71.79%
for frozen E5 is an optimistic same-dev diagnostic because the dev split chose
the checkpoint. Keep the frozen E5 plus reviewed prototype strategy as the
serving primary, retain BM25+MiniLM RRF as the clean-corpus challenger, and
do not promote the adaptation until rights-authorized teacher-reviewed data
and an independent sealed benchmark exist. Evidence is
`khtn8-v4-dev-adapted-retrieval-comparison.json`.

Seeds 17 and 29 were subsequently run with the same CUDA configuration; raw
dev top-one was 97.44% and 99.36% versus 99.36% for seed 43 (98.72% mean,
0.91-point population standard deviation). This is a stability check on the
generated diagnostic only, not a promotion signal. The seed record is
`khtn8-v4-dev-adaptation-seed-stability.json`.

Vietnamese model continuation (2026-09-06): downloaded pinned Apache-2.0
`AITeamVN/Vietnamese_Embedding` and the smaller PhoBERT
`dangvantuan/vietnamese-embedding` for frozen diagnostics. The AITeamVN model
reached 76.92% raw top-one; BM25+AITeamVN RRF reached 82.05% raw top-one and
90.32% selective top-one at 79.49% coverage with 0% OOS suggestions. The
PhoBERT model reached 66.03% and had no feasible score/margin policy. Keep
frozen E5 plus reviewed prototype enrichment primary; carry BM25+AITeamVN RRF
as the next reviewed-data challenger. No external checkpoint is promoted.

Verification refresh (2026-09-06): fixed the Vietnamese evaluator so every
result carries an explicit candidate identifier, model-card URL, revision and
segmentation contract. Re-ran both frozen encoders and refreshed the RRF
artifact. Fresh evidence is 54 routed E14 tests, 203 full-suite tests and 37
scope/integration tests; the route remains blocked by absent reviewed,
teacher-held-out and workflow surfaces. Keep frozen E5 plus reviewed prototype
enrichment primary and carry BM25+AITeamVN RRF as the next challenger.

Added a disjoint policy-transfer diagnostic: grouped source-family calibration
and evaluation partitions keep OOS denominators in both slices and prevent
threshold tuning on the measured rows. The BM25+AITeamVN fusion transferred
95.0% emitted top-one at 61.5% coverage and 0% OOS suggestions; the dense
AITeamVN conformal transfer reached 92.3% set coverage and 81.5% bounded
coverage. This is still generated dev evidence only.

Continuation (2026-09-06): added format-aware loading to the Vietnamese
diagnostic evaluator, including explicit PyTorch/safetensors and slow/fast
tokenizer metadata. The pinned multilingual MPNet control tied AITeamVN at
76.92% raw top-one but was weaker on top-three and grouped transfer, so it was
rejected. Added tested weighted RRF to `ml/retrieval.py` and a persisted
weighted BM25+AITeamVN diagnostic: 87.18% raw top-one and 97.44% raw top-three,
but only 55.38% disjoint transfer coverage at 100% emitted top-one. Keep it as
a high-precision review-queue option; equal RRF remains the required control
and frozen E5 with reviewed prototype enrichment remains primary.

Hard-negative continuation (2026-09-06): added the predeclared per-observation
max-negative hinge to supervised E5 adaptation (margin 0.10, weight 0.50).
Seed 43 reached 100% raw top-one on the generated 206-row dev projection and
0.2095 development objective loss. On the retired 30-label cross-version
diagnostic it reached 90.83% raw top-one, 95.83% raw top-three and 94.78%
selected top-one at 95.83% coverage with 2.5% OOS false suggestions. The
paired selected advantage over the prior adaptation is 5.22 points (95% CI
1.72–9.44); grouped generated-data transfer is 100% emitted top-one at
86.15% coverage with 0% OOS suggestions. This is the best experimental
training challenger, not a promotion signal.

Seeds 17 and 29 were repeated with the same objective. Across seeds 17/29/43,
the retired cross-version raw top-one mean was 89.72% with a 0.79-point
population standard deviation; selected top-one averaged 93.31% with 1.11
points of spread, 95.56% coverage and 2.5% OOS false suggestions. This
stability result narrows single-seed risk but does not replace reviewed,
sealed teacher evidence.

Serving continuation: added a hash-bound split-conformal policy loader and
fail-closed prediction-set handling to `ml/serve.py`. The policy is tied to the
hard-negative checkpoint/content hashes; exact candidate, ambiguous and
administrative requests pass the serving check, while empty or oversized sets
return a zero-vector abstention. Evidence is recorded in
`hard-negative-e5-comparison.json`, `hardneg-conformal-serving-policy-v1.json`
and `hardneg-conformal-scope-serving-check-v3.json`. Rights-authorized teacher
review, sealed held-out labels, latency and workflow acceptance remain open.

Hard-negative grid continuation (2026-09-06): repeated the max-negative hinge
with margin 0.20 and weight 0.50 for seeds 17/29/43. The retired diagnostic
means are 90.00% raw top-one, 93.57% selected top-one, 95.00% coverage and
3.33% OOS false suggestions, a small change over the 0.10/0.50 reference.
Select this recipe for the next rights-backed reviewed-data run while keeping
frozen E5 plus reviewed prototype enrichment as serving primary. The selected
margin-0.20/weight-0.50 seed-43 CPU reload check is 795.44 ms load/index,
28.86 ms p95 sequential query, and zero reload drift; target hardware and
concurrent capacity remain unmeasured. A 26-row label-blind teacher review packet is
prepared with 17 proposed train and 9 proposed dev rows; no review or rights
authorization is implied. Evidence is in
`evidence/codex-retrieval-strategy-20260906-curriculum/hard-negative-e5-grid-ablation-20260906.json`
and `.local/ml-review/codex-retrieval-strategy-20260906-curriculum/teacher-review-batch-v3-manifest.json`.

Teacher-review admission continuation (2026-09-06): added
`scripts/admit_teacher_review_batch.py`. It verifies the packet hash and
candidate-data binding, reviewer authority, exact source revision/span
evidence, and selected concepts before constructing ordinary observations;
`admit` still fails closed on draft content, unauthorized rights and generated
rows. The current blank packet was exercised and rejected with 26 missing
first-review decisions, preserving the real blocker in
`teacher-review-admission-pending-v2.json`.

The gate-by-gate teacher-use readiness record is
`teacher-use-readiness-v1.json`; it remains NO-GO while rights, subject review,
sealed held-out evaluation and teacher workflow acceptance are absent.

Confidence-calibration follow-up (2026-09-06): added deterministic scalar
temperature fitting with grouped development calibration/evaluation. The fit
hit the lower bound (`0.02`) and raised OOS mean maximum softmax confidence
from `0.0277` to `0.8412`, so it is rejected for teacher serving. Keep the
independent scope gate and split-conformal prediction-set boundary; the
artifact is `.local/ml-data/khtn8-curriculum-v4-dev-hardneg-temperature-calibration-v2/result.json`.

ML/school review continuation (6 September 2026): current-turn audit confirms all
1,200 v4 rows generated and none reviewed. No retraining, school contact or
promotion. See docs/implementation/ml-school-review-20260906.md and proposed
.local/ml-data/khtn8-next-training-protocol-v2-20260906.json. First partner
candidate is HNUE Nguyễn Tất Thành (Hanoi), second THCS Nguyễn Văn Luông (HCMC);
no agreement/vendor confirmed. V2 adds original adult-authored data, independent
selection/calibration, school transfer and measured teacher workflows; separate
calibration handoff, cluster analysis and custodian ledger remain engineering
requirements, not implemented guarantees.

Fail-first corrections: conformal n+1 rank no longer clamps impossible small
samples; nonfinite bounds reject finite serving policy. OOS/scope/size-filtered
coverage has no inherited nominal guarantee. Serving rejects explicit failed
policies even when their threshold is finite. RRF uses sorted single-pass rank
construction with exact parity and ~89x local speedup at 10k labels (fusion only).
The contrastive docstring now correctly says any-positive mass and smooth OOS
penalty, not uniform-positive targets or a hard ceiling. Existing weights remain
unchanged. Evidence: evidence/codex-ml-school-review-20260906/run.json; 215 tests,
real-checkpoint local API controls and E14 command succeeded. E14/teacher/MVC
acceptance remain BLOCKED. No target-device concurrency or deployment claim.

Public-curriculum authorization continuation (6 September 2026): user explicitly
authorized public school/curriculum research and continued local training. This
supersedes the earlier pause on local synthetic experiments, but is not evidence
of school agreement, textbook rights, teacher review or production acceptance.
Research verified national KNTT choice for 2026–2027, NVL's historical Grade 8
KHTN guide listing and HNUE Grade 6A1 biodiversity peer-review/AI workflow. No
school personal records or textbook text entered training. See
public-curriculum-training-20260906.md for sources and school-specific limits.

Created 102 original AI-authored cases across 43 labels; existing sensitive
validator rejected one (preserved), leaving 101 train-only rows, 86 in-scope/15
OOS. Fixed two epochs, seed43, last two E5 layers, margin .20/weight .50, frozen
base. No dev for checkpoint selection. CUDA retry uses deterministic CuBLAS env.
Checkpoint .local/models/public-curriculum-original-e5-20260906-retry/seed-43 is
EXPERIMENTAL_NOT_PROMOTED. Fresh generated-dev result: 135/156 top-one (86.54%)
and 156/156 top-three versus frozen E5 112/156 and 144/156; equal BM25/new RRF
is weaker. No independent held-out, OOS-calibration or teacher outcome claim.
E14 executes 108 passing tests, route remains blocked. Full evidence is in
evidence/codex-public-curriculum-training-20260906/run.json. Prior deployments,
weights and reviewed-data readiness gates were not changed.

### 2026-09-06 — production ML controls and broader diagnostics

Run `codex-production-ml-20260906` downloaded OpenBookQA (4,957/500/500 preserved upstream splits), built 229 AI-authored/mapped train rows, froze 50 synthetic diagnostic cases, and trained fixed two-epoch E5 seeds 17/29/43. All seeds and frozen/prior/lexical baselines are in `evidence/codex-production-ml-20260906/evaluation.json`. Candidates score 52.5–57.5% stress top-one versus 55% BM25; no-diacritic accuracy regressed to 10–20%. Do not cite old generated-dev gains as teacher readiness. Scope-only probe permits 9/10 OOS examples and existing scope rules still assume 30 labels versus the draft43 catalog. No model promoted; real production factory rejection verified.

The same run now includes a controlled 451-row accent-augmented handoff (222 derived rows) and six-seed diagnostics. Accent-augmented candidates reach 65.0–67.5% stress top-one, 75.0–82.5% top-three and 40% no-diacritic top-one; this remains below the 90% top-three acceptance target. Catalog-bound scope plus privacy/admin/insufficient-evidence controls block 10/10 synthetic OOS notes. `ml/promotion_registry.py` and the serving `--release` path require a promoted checkpoint/manifest with `promotion_allowed=true` and `acceptance_eligible=true`, exact policy hash, present hash-matching acceptance dossier and externally verified acceptance record; promoted responses use the `TRAINED` mode while development responses stay experimental. Current artifacts remain rejected. Fresh suite: 228 passed; E14 routed 85 tests pass but route is BLOCKED for mandatory external acceptance surfaces.

An expanded single-seed diagnostic trained on the 616-row legacy train split
and 206-row legacy dev projection reached 99.4% exposed-dev top-one but only
55.0% new-stress top-one/62.5% top-three and 25.0% no-diacritic top-one. Keep
`evidence/codex-production-ml-20260906/expanded-evaluation.json` as overfit
evidence; it does not qualify the unreviewed, rights-pending legacy corpus for
promotion.

Both trainers require `--partition-manifest` outside experimental mode and reject explicit calibration rows early. `ml/release_controls.py` binds complete train/selection rows and an atomic SQLite consumption ledger prevents sealed-row reuse under another output path, assuming protected stable custody. Ledger deletion/path replacement is not adversary-proof. E14 now routes release-control tests and removes duplicate `test_ml_review.py` invocation. Fresh suite: 222 passed; E14 command79 passed, route remains BLOCKED for acceptance evidence. Blank115-row teacher-review CSV exists under `.local/ml-data/production-candidate-20260906/`; zero human reviews. Full outcome and remaining engineering/field gates: `docs/implementation/production-ml-readiness-20260906.md`. Preserve the diagnostic set as exposed regression data; do not reuse it as a fresh acceptance holdout.

### 2026-09-06 — demo gauntlet loop 1

Active goal: visually, technically and correctly improve the demo into a compelling competitor-level presentation. User confirmed audience: teachers, school leaders and technical evaluators. Goal remains active; do not mark it complete on this loop.

Added source-backed class briefing in web/overview.js, dark sidebar/focus card, class picker above the fold and direct group/source navigation. Counts use authoritative distinct union and student-question coverage; missing is not incorrect. New browser gauntlet reproduced and fixed delayed same-scope trend responses overwriting newer data via trendRequest generation. E02 now routes projection tests and agent-browser rehearsal. Agent-browser clicks need explicit scrollintoview for offscreen controls; first runner timeout retained separately from product failure.

A6 analyzer fail-first controls showed 100 failed/abandoned tasks could preserve a successful savings criterion. It now blocks that criterion when accounting excludes failed/abandoned/unmatched work, records omitted time/missing-time counts, and rejects duplicate failed observations. This is still completed-pair descriptive analysis, not a full authorized field-study result.

Evidence: evidence/codex-demo-gauntlet-20260906-01/run.json and codex-demo-gauntlet-routes-20260906-01/checks.json. 231 tests; 37 zero-exit routed commands; 11 verified and 8 blocked routes; current source/artifact hashes verified. App restarted in session 7878, PID211561, log in current run; existing worker unchanged. Fresh desktop/mobile screenshots and parsed export/recovery/browser evidence retained. All A1–A6 remain unmet.

Next loop: trustworthy task-time/failure/abandonment collection with scope binding (current track callers still have null durations); smooth source-to-learner/check continuity (source currently exposes raw DIFFICULTY/concept/template codes and requires closing to find the learner); polish loading/error states and technical inspection; reproducible presentation package. Presenter guide and competitor published-capability references are docs/implementation/demo-presenter-guide-20260906.md and demo-gauntlet-20260906.md. No measured competitive superiority or learning/time benefit claim. No external outreach, school data or vendor writes.

### 2026-09-06 — demo gauntlet loop 2

The second gauntlet loop added `web/task-clock.js` and wired the browser task
lifecycle through workspace, workflow, reporting, team and import actions. The
clock keeps active and elapsed milliseconds separately, pauses hidden-tab time,
is idempotent on repeated starts, clears at scope changes and records an
abandonment only when that scenario has an open clock. Terminal events close
successful save/review/correction/handoff/export paths. A browser rehearsal
verified a timed `TASK_ABANDONED` event (`active_ms=1030`, `elapsed_ms=1030`) and
a new `TASK_STARTED` after closing the dialog. Telemetry remains content-free;
this instrumentation does not establish teacher-time savings or field-study
acceptance.

The evidence drawer now continues directly into the same learner profile. The
fresh E02 browser route passed exact API-to-card projection, distinct-group
drilldown, authoritative source readback, source-to-learner continuation, stale
same-scope response rejection, class switching and logout clearing (8/8). The
first loop-2 routed run exposed a privacy guard rejection for the literal
`student` download metric; mapping the audience to `pupil|teacher` fixed it,
and the focused E05/E08 rechecks plus the final route are clean. The failed
output remains retained as reproduction evidence.

Final local evidence is under
`evidence/codex-demo-gauntlet-20260906-02-final/`, with the run record at
`evidence/codex-demo-gauntlet-20260906-02/run.json`. The final routed verifier
executed 38 commands across 19 routes: 11 VERIFIED, 8 BLOCKED declared
partial/external routes and no FAILED route. `scripts/demo_readiness.py` reports
`READY_FOR_SYNTHETIC_DEMO` with 16/16 checks. The full unit/integration/P0
suite is 237 passed with one dependency deprecation warning; JS syntax and
Ruff checks pass. E13 remains BLOCKED for the unimplemented paired study and
mandatory surfaces; E10 and E14–E19 remain external, experimental or
unimplemented. MVC acceptance is still unmet. No school, vendor, production,
learning-outcome or time-savings claim is authorized.

### 2026-09-06 — demo gauntlet loop 3

Added a reversible presentation mode to the modular workspace. The top-bar
toggle sets an `aria-pressed` state, shows a banner that names the fictional
scope, hides the operational measurement section and restores it without a
reload. Logout clears the mode. The overview now includes a compact evidence
spine showing source work → priority group → teacher confirmation, while the
existing source-to-learner button remains the continuation action.

Hardened `summarizeAssessment` so malformed or absent roster/concept/count
values cannot render an overconfident card: counts are finite non-negative
integers, observed is bounded by eligible, difficulty by observed, and meters
are capped. Added a regression for malformed counts. The browser rehearsal now
checks presentation focus/restoration as well as the prior projection, source,
scope, stale-response and logout boundaries, and captures both normal and
presentation screenshots.

Fresh run `codex-demo-gauntlet-20260906-03` records all phases through
`exact_verification`; its current routed artifact is
`evidence/codex-demo-gauntlet-20260906-03-final4/checks.json`. The final routed
run executed 38 commands across 19
routes: 11 VERIFIED, 8 declared BLOCKED and 0 FAILED; source/artifact hashes
are recorded. `scripts/demo_readiness.py` remains
`READY_FOR_SYNTHETIC_DEMO` with 16/16 checks. A clock-boundary regression keeps
rounded active time inside rounded elapsed time; the direct browser route now
passes that invariant after a retained one-millisecond failure. The full suite
is 239 passed with one dependency warning. E10 and E13–E19 remain blocked by experimental,
external or unimplemented acceptance surfaces; MVC acceptance remains unmet.
No real learner, school, vendor, deployment, learning-outcome or time-savings
claim is authorized.

### 2026-09-06 — demo gauntlet loop 4: algorithm observatory

Run: `evidence/codex-demo-gauntlet-20260906-04-algorithms/run.json`.
The existing active goal asks for visual/technical/correctness improvement with
algorithm depth. No goal completion or competitive superiority was claimed.

Added synthetic-only `/algorithm-lab.html`, linked in the workspace sidebar,
with recorded real E5/BM25/RRF scores and source-confirmed exact excerpts,
measured inverted-index and PostgreSQL B-tree comparisons, prerequisite graphs,
and a two-replica/single-writer CP/AP simulator. No free-text model or LLM
answering was installed; the classroom inference deployment is unchanged.
The report lives at `.local/algorithm-lab.json`, explicitly copied from this
run's `benchmark.json`. Its source hashes are checked by the report API; stale
reports return 503. The display labels recorded inference and simulated CAP.

BM25 now uses precomputed inverted postings while preserving the full score
vocabulary; independent scan parity and a no-scan sentinel cover it. Real
classroom prerequisite `_paths` now uses deterministic BFS, excludes the target
in cycles and chooses shortest routes. The fail-first graph test is retained.
The four authored retrieval cases are not held-out evaluation. The high-heels
case exposes lexical/dense/fused disagreement and requires source confirmation;
changing source/query clears the excerpt. The curated stock-price abstention
must never be relabeled a learned scope gate. All ML remains experimental.

The PostgreSQL comparison uses a session-local 100k-row temp table only, stores
20 exact result rows, real plans, index build/storage costs and nine timing
samples. Across two fresh runs BM25 was ~18–21x faster; the B-tree query elapsed
ratio was ~36–42x. These are local synthetic warm sequential diagnostics,
not product end-to-end performance, school capacity or competitor advantage.

CAP model tests cover 7776 five-action schedules. E20 now routes unit/oracle
checks, the fresh benchmark (including local cached E5 inference), and an
18-check browser rehearsal. The source manifest includes `demo/algorithms`.
Final route `codex-demo-gauntlet-20260906-04-final2`: 41 commands exit zero,
12 VERIFIED, 8 BLOCKED (E10, E13–E19), no FAILED. Source/command/artifact hashes
were independently checked. Full suite 244 passed with one dependency warning;
readiness remains 16/16. App restarted under PID447442 (run app.log); existing
local worker retained. No production deployment or real partition induced.

Retained failures: graph fail-first; missing PYTHONPATH in initial benchmark;
OS argv size in model test (use stdin); first-click smooth-scroll race (removed
animation); network interceptor navigation stall and unsupported advertised
addinitscript command (use evaluated fetch-503 injection plus the real refresh
control). Initial routed run was interrupted before those runner fixes; final2
is the completed evidence. Final browser checks include recovery after report
failure and geometry checks preventing graph edges crossing unrelated nodes.

Next loop: benchmark actual scoped application queries at tenant/catalog scale
before adding production indexes; independent reviewed retrieval/abstention
corpus; algorithm-report freshness in readiness; recorded final-manifest story;
real isolated replica faults only if building that topology. Keep A1–A6 unmet
and the goal active. Presenter guide now includes a three-minute technical encore.

### Loop 5 in progress — user prioritizes comprehensible Vietnamese

Latest explicit user steering: application/demo is too hard to understand,
Vietnamese is terrible, English/internal codes leak (INSUFFICIENT,
edge-volume-calculation), excessive repeated data confuses teachers. User
requests full review and a meaningful deep-learning demo, not only BFS.
This takes priority over the initially proposed query benchmark; do not drop
that broader performance objective, but teacher UX is the immediate work.

Current run `evidence/codex-demo-gauntlet-20260906-05-scope-performance/run.json`
is IN PROGRESS, not completion evidence. Added `web/teacher-language.js` with
localized candidate presentation. Missing-information candidates are collapsed,
non-selectable, with an explanation and next steps; available candidates show
Vietnamese concept paths, not edge IDs. Source dates remain. Added same-learner
back-to-profile/add-note actions. Removed internal template/purpose/state codes
from check screens, translated exit ticket to bài kiểm tra cuối hoạt động,
source drawer uses concept titles, renamed evidence inbox/timeline to bài làm
và ghi chép. Report clauses hide raw concept IDs. Admin metrics are collapsed.
Overview wording now describes graded answers rather than abstract observations.

Fresh focused suite: 16 tests successful; language + overview tests successful.
`instructional-v2/instructional-e05-browser.json` is a successful isolated
end-to-end check, including parsed student/key downloads. Initial instructional
failure retained: old assertions required raw template codes in visible text;
runner now checks Vietnamese presentation. E05 routes teacher-language unit
regression. A real browser screenshot `teacher-candidates.png` shows the sparse
case. Overview browser process session21170 was launched and needs polling.
Local app restarted in session50574 (app.log); persistent data preserved.

Outstanding: full Vietnamese audit including imports, AI explanation, admin
labels, algorithm lab bilingual copy, raw data-generated content and errors;
ensure meaningful semantics rather than merely hiding fields. Strengthen new
browser regression for exact user case plus actionable same-learner continuation.
Build a clear teacher-centered deep-learning walkthrough with actual inference,
show inputs/output/source/abstention, not just BFS. No model deployment changed.
Re-run mapped routes after final source freeze; do not claim full gauntlet or
all-pages language completion based on current focused checks. Goal stays active.

### Loop 6 — Vietnamese AI explanation and import labels

Fresh run `evidence/codex-demo-gauntlet-20260906-06-vietnamese/run.json` complete
for this bounded change; overall user goal remains ACTIVE. Prior loop5 was
progress, not blocked. Current user priority remains full Vietnamese usability
and meaningful deep learning, alongside original technical/performance goal.

Changed algorithm-lab heading to “AI gợi ý. Giáo viên quyết định.”, localized
navigation/labels, added four-step teacher story (question → deep model comparison
→ suggested documents → teacher confirmation). Explains E5 representation,
Transformer layers and normalized comparison in Vietnamese. Explicitly labels
recorded model results: selecting a query DOES NOT trigger new inference. BFS
is now clearly separate from deep learning. Indexing copy translated; plan/CAP
technical details remain inspectable. Imports render Vietnamese field labels
and no longer show the source hash in the preview summary. New shared helper
importFieldLabel keeps machine field values unchanged.

Verification: suite245 passed, one dependency warning; fresh routed
`codex-demo-gauntlet-20260906-06-routes` selected E01/E02/E05/E12/E20, all VERIFIED,
15 commands, source unchanged; all source/artifact/log hashes rechecked.
Includes real 164-row import browser, overview, instructional/parsed worksheet,
accessibility, fresh algorithm benchmark, and observatory browser with new
teacher_learning_story check. Visual screenshot reviewed. Run JSON phases all
complete; this does NOT close whole language audit or model requirements.

Read `docs/implementation/teacher-language-review-20260906.md` for explicit
remaining work. Next substantial priority: actual free-text local deep-learning
inference with clear teacher input/output/source/abstention and load bounds,
not another layer of explanatory copy. Existing local E5 and experimental
checkpoints are available; inspect current serving configuration before changes.
Classroom app remains without inference enabled; no promotion claimed. Also
review imported/data-generated text, error messages, source review form internal
fields, translated admin event/outcome enums, stale UI state and learner scope.
Do not infer usability or competitive superiority from automated checks.

### Loop 7 — live free-text neural retrieval

Run `evidence/codex-demo-gauntlet-20260906-07-live-ai/run.json` complete for
bounded local demo scope; overall goal remains ACTIVE. Implemented actual
E5 inference on new free text with cached passage representations, BM25/RRF
ranking and three source passages. Teacher can select an exact quotation or
reject all suggestions. No generated answer, student mutation or model promotion.
Authenticated, CSRF protected, synthetic-only endpoint; 5–500 characters,
nonblocking single inference lock; session checked again after inference.
Model and corpus hashes returned. Input edits clear output and invalidate
pending response. UI is Vietnamese; technical timing details collapsed.

Suite: 247 passed, one dependency deprecation warning. Fresh E20 route
`codex-demo-gauntlet-20260906-07-routes`: all four commands VERIFIED, source
unchanged. Independently checked 248 source/log/artifact hashes. Browser proves
new density and pressure questions, exact quotation, reject-all and stale response
rejection after editing; no page errors or console messages. Warm server times
33.75 and 26.31 ms are two observations only, not a latency SLO. Initial browser
runner failures preserved: duplicate top-level `const f` in injected test wrapper;
fixed by function scope. Shell `python` unavailable; use `.venv/bin/python`.

Next: continue whole-app Vietnamese/data-generated text audit, source-review
forms with internal identifiers, more legible compact source cards; independently
assess teacher comprehension. Live demo has no automatic out-of-domain detection:
requires teacher judgment and must not be advertised as reliable answer generation.
Live form currently lives inside measured-report section, so unavailable recorded
report also hides form; separate availability next. No whole-gauntlet acceptance
or competition superiority established. Local app remains running on 8872,
process 536806 (exec session16232); fixtures retained. No deployment performed.

### Loop 8 — independent demo availability and source layout

Current run `evidence/codex-demo-gauntlet-20260906-08-independent-ai/run.json`
records all phases for bounded UI work. Previous turn classified progress.
Reproduced report 503 hiding live AI input with fail-first browser assertion;
retained before.log and before screenshot. Live section now stays available
independently; recorded retrieval and measured indexing/graph hide on report
failure. Report retry preserves live question. Corrected mixed-language
performance eyebrow; live/replay labels explicit. Source cards three columns
on wide displays, one on smaller. Screenshot visually inspected.
Fresh E20 four-command route `codex-demo-gauntlet-20260906-08-routes` VERIFIED;
source unchanged; hashes independently checked. Browser proves actual inference
while report error injected, quote/rejection/stale-response behaviors and recovery.
Existing graph/CAP/mobile controls remain verified. No full suite repeated for
HTML/CSS/load-display change; mapped E20 tests plus browser and syntax/lint used.
Goal stays ACTIVE. Next substantial UX item is source review form in
web/workflows.js openEvidence: review-family and review-rubric still ask teachers
for internal comparison identifiers. Inspect content contracts before replacing
with named choices; never merge non-comparable observations through a UI default.
Outcome-code history and generated error text also remain to audit. Independent
teacher testing, full route acceptance and model scientific validation unmet.

### Loop 9 — named source choices in teacher review

Run `evidence/codex-demo-gauntlet-20260906-09-review-form/run.json` complete for
bounded source-selection change; previous turn progress, overall goal ACTIVE.
`reviewTaskChoices` in teacher-language.js derives named choices from template
items/follow-up and assessment questions. Keeps exact family/rubric pair;
assessment vs practice not conflated. openEvidence now asks which question was
observed and shows original prompt/answer. No implicit default; concept change
(and AI concept click) clears pair. Teacher explicitly selects custom task or,
when correcting, may keep original pair. Custom names remain capped at 100 chars;
conditions always explicit. Backend/API comparison rules unchanged.

Fail-first browser before/ retained: no named selector in old form. New runner
`scripts/rehearse_review_form_browser.py` mapped to E08, destination owned by
verify_mvc. Proves capture → named choice → concept change clears → select again
→ approve → authoritative GET exact context. Selected-task screenshot inspected.
Full suite 248 passed, one dependency warning. Fresh E05/E08 route
`codex-demo-gauntlet-20260906-09-routes` all six commands VERIFIED, unchanged
source; 261 hashes independently checked. No page errors. Includes existing
reporting and isolated instructional workflow checks.

Next: strengthen actual browser coverage for custom task, correction preserving
original pair and AI-driven concept switch; inspect no-selection validation and
mobile long option labels. `docs/implementation/review-form-context.md` describes
limits. Still need generated-language audit: assessment dropdown leaks version
id, question/history codes, import validation errors, admin state labels. No
independent teacher comprehension or full model/classroom acceptance established.

### Loop 10 — correction branches and named assessment labels

Run `evidence/codex-demo-gauntlet-20260906-10-review-branches/run.json`
records bounded completion; overall goal ACTIVE. assessmentLabel in shared
teacher-language.js replaces raw assessment_version in both workflow and import
selects with Vietnamese numbered label/date-time, preserving original IDs.
Expanded review browser: correction explicitly retains source family/rubric,
custom task correction persists custom pair, old historical pair preserved,
class/import option names and IDs match. All 11 browser checks true. New helper
unit regression covers code hiding and invalid date fallback.

First expanded runner failed on empty assertions in original unreviewed revision;
fixed nested iteration, preserved failure. before-v2 proves all branch checks
but assessment_name_vietnamese false before product fix. First routed E01/E08
also encountered missing files in shared npx cache; terminal failures preserved.
Created private cache `/tmp/education-playwright-cache-loop10`, recorded versions
(@playwright/cli 0.1.19, playwright/core 1.63.0-alpha-2026-08-31), reran E01/E08
sequentially in `codex-demo-gauntlet-20260906-10-retry`: VERIFIED. E05/E12 VERIFIED
in `codex-demo-gauntlet-20260906-10-routes`; source unchanged and hashes checked.
Use private npm_config_cache for future existing Playwright runners; do not run
concurrent npx installs in shared cache. No package pinning claim.

Next: after approval, openEvidence immediately displays another blank correction
form; teacher can think more action is required. Gate correction UI behind clear
“Sửa ghi chép” action and show concise confirmed summary first, preserving the
same-source continuity. Add same-surface test for deliberate edit opening. Still
need missing-choice validation and AI concept-change browser control, generated
outcome/import-error/admin labels, full model evaluation and teacher usability.

### Loop 11 — confirmed source view and deliberate correction

Run `evidence/codex-demo-gauntlet-20260906-11-confirmed-view/run.json` complete
for bounded UX change; overall goal ACTIVE. Approved observations now show saved
status and “Sửa ghi chép”; correction form hidden until explicit edit. Cancel
resets draft and context, sends no write, returns focus to edit; ignored during
pending save. Shared modal resets scroll to top whenever content changes.
Fail-first browser before.log proves original blank form problem. First route
screenshot exposed retained scroll; corrected and repeated mapped checks.
Final `codex-demo-gauntlet-20260906-11-scroll-routes`: E05/E08/E12 VERIFIED,
nine commands, unchanged source and independently rechecked hashes. E08 browser
15 checks true, approved screenshot inspected, no page errors. Preserves exact
custom/retained comparison pairs and history. No backend changes or full-suite
claim this turn. Private npm cache from loop10 used sequentially without errors.

NEXT substantial technical priority: actually enable and verify trained concept
suggestions in teacher workflow, not only standalone E5 algorithm lab. Read
`docs/implementation/local-operations.md` experimental serving instructions.
Current `.local/inference/deployment.json` pins first prespecified seed17 at
`.local/models/experimental-relevance-v1/seed-17`; checkpoint files exist,
hash 36ae36d470f57aad23e77382b713d1bbb4c583e4b1dda4b0b14e050cb76a9b26.
No ranker listening on 8873 when inspected this turn. Local app on 8872 remains
without --with-inference. To enable synthetic experiment: start ml.serve with
--experimental --checkpoint and --token-file .local/inference/token (never echo
token), then restart app with --local --with-inference after verifying pinned
identity and dependencies. Verify actual suggestion/fallback and concept switch
clears source selection; record context/evidence. No production promotion or
scientific effectiveness claim. Existing generated-data model may abstain;
inspect behavior honestly, do not lower thresholds to force impressive output.
Full all-pages language audit and independent teacher assessment remain pending.

### Loop 12 — real teacher inference and serving-contract escape

Run `evidence/codex-demo-gauntlet-20260906-12-teacher-ai/run.json` records
bounded engineering completion; overall goal ACTIVE. Found real integration bug:
ml.serve emits optional catalog_id/catalog_sha256, while concept_ranker required
exact old six-field schema. Every healthy model response was discarded as manual
fallback. Fail-first actual browser + unit contract evidence retained. Adapter
now explicitly accepts optional catalog fields only matching configured identity;
unknown fields and wrong model/content/catalog still refused. Settings adds
model_catalog_id/model_catalog_hash; complete ID+SHA256 pair validated and local
explicit deployment loads it. Original seed17 deployment has no catalog.

New `scripts/rehearse_teacher_ai_browser.py` owns ephemeral loopback app/model
processes using actual pinned seed17 checkpoint. Teacher capture/suggestions,
actual model process termination -> manual fallback, restart -> pinned model
recovery, unchanged authority and no browser errors. E10 routes it instead of
old no-model-only fallback script. Current novel volume fixture ABSTAINS: honest
explicit abstention is tested, no thresholds changed, no accuracy claim. AI click
clears comparison branch is conditional on nonempty suggestions and was NOT
exercised; do not claim it tested with this checkpoint/fixture.

253 suite tests pass, one dependency warning. E08 four commands verified in
`codex-demo-gauntlet-20260906-12-routes`. Final E10 two commands exit0 in
`codex-demo-gauntlet-20260906-12-final-model-route`, source unchanged and hashes
checked. E10 remains PARTIAL/BLOCKED because independent reviewed data/model
acceptance unmet. Do not change status just to get green. After initial combined
run only E10 descriptive unmet-surface note changed; full suite/product code
unchanged. Run note distinguishes command evidence from scenario acceptance.

MAIN DEMO NOW OPTED INTO EXPERIMENTAL INFERENCE: app PID613888 exec session17475,
port8872, --local --with-inference; ranker PID613318 exec session37371 port8873,
OMP/MKL threads2. Prior app536806 and initial ranker603047 stopped gracefully.
Main browser proof `main-demo/teacher-ai.json` shows EXPERIMENTAL_TRAINED, pinned
hash, explicit abstention, teacher authority, no page errors; screenshot viewed.
Model checkpoint remains original first prespecified seed17, not promoted.
Token never emitted. Isolated E10 processes are cleaned up, main pair retained.

Next: evaluate why trained model abstains on straightforward volume observation,
using transparent diagnostics and existing development protocol; do not lower
thresholds just to force labels or select using held-out data. Verify useful
ranking/model behavior before claiming WOW. Independent school evidence remains
unavailable. Also all-page generated Vietnamese audit, AI selection-reset branch,
and teacher comprehension still outstanding. Old un-routed fallback script has
stale button label and expects no-model runtime; use new E10 route instead.

### Loop 13 — current model ranking diagnostic

Run `evidence/codex-demo-gauntlet-20260906-13-model-diagnostic/run.json`
complete for development diagnostic ONLY; full goal ACTIVE and model quality
not fixed. Fresh actual ranker response for volume fixture: ratio0.1169,
volume0.0925, threshold0.5. Lowering threshold would not repair incorrect order.
Model card already documented historical collapse; new fixed 20-case AI-authored
probe confirms weak ranking. `demo/model-diagnostics/teacher-v1.json` frozen
before first inference, 16 expected in-scope labels (8 accentless) +4 OOS, no
independent reviews; never reuse as unseen/acceptance labels.

`scripts/compare_teacher_models.py` compares BM25, frozen E5, current seed17 and
fixed balanced seed17. Raw top1/top3 hits out of16: 12/15, 8/11, 2/8, 2/6.
Then explicitly exploratory after-baseline prototype experiment, only original
train records and positive labels from original58 dataset: BM25 15/16, E5 9/14,
equal RRF 11/15. No new training/threshold tuning/checkpoint selection/deployment
performed. Main 8872+8873 experimental seed17 pair from loop12 remains running.
Do not claim adding deep learning improves this small problem: lexical control
is stronger. No validated OOS precision or independent generalization result.

Final report final-comparison.json retains scores, source/model/fixture hashes,
provenance and limits; source stability and dimensions checked. 22 focused
retrieval/ranker tests pass; lint passes. Docs updated:
`docs/implementation/teacher-model-diagnostic-20260906.md`, ml/model_card.md.
Tool refuses overwrite and non-training exemplar sources. Intermediate reports
retained. No UI changes so no new browser claim. E10/E14 remain PARTIAL.

Next useful work: full generated Vietnamese UI audit still unfinished (raw
outcome/history/import-error/admin codes), and test AI concept selection clearing
comparison fields using a bounded explicit test fixture if actual model abstains.
For model improvements, prioritize representative descriptions/examples and
independently reviewed labels; avoid another parameter/model sweep over exposed
20-case probe. Existing 43-label E5 models are incompatible with current8-label
teacher catalog and cannot simply replace deployment. Need explicit catalog/
workflow design and new protocol before broader live deep-learning demo.

### Loop 14 — result correction/history Vietnamese and question labels

Run `evidence/codex-demo-gauntlet-20260906-14-result-language/run.json`
complete for bounded UX change; overall goal ACTIVE. Shared outcomeLabel maps
using question.outcomes[code].direction, never guesses from code spelling;
unknown result explicitly unresolved. questionLabel shows ordinal/concept title.
Used in result correction options/history, trends and group source buttons.
Wire codes/IDs/revisions unchanged. Removed “minh chứng” from correction wording.

New disposable-runtime browser `scripts/rehearse_result_language_browser.py`,
mapped E08 and runner-owned destination, verifies imported result correction to
UNDERSTOOD with 0,25 L, authoritative followup read, original history and another
student control unchanged. Fail-first before.log/image proves raw enums exposed
previously. Unit test includes custom code and misleading DIFFICULTY code mapped
to NEUTRAL to ensure authoritative semantics. Final E05/E08 seven commands
VERIFIED in `codex-demo-gauntlet-20260906-14-routes`, source unchanged, hashes
checked. Screenshot corrected-history.png inspected; no page errors. Isolated
DB dropped; persistent demo data unchanged by this new test. Existing app/ranker
from loop12 still running with experimental model.

Next UX: web/workspace.js refreshMetrics renders raw event_type/outcome;
web/imports.js displays server issue.message directly and fields need an exact
invalid-file review. Dynamic outcome/history paths now localized but full all-page
audit not complete. Model quality remains as loop13; do not imply serving success
means useful ranking. Reassess demo-specific goal requirements separately from
school/production acceptance: no user asked for production deployment, and
external A1–A6 records must not be invented or treated as demonstrated demo value.

### Loop 15 — usable Vietnamese CSV dialect, template and guide

Run `evidence/codex-demo-gauntlet-20260906-15-vietnamese-csv/run.json` complete
for bounded import work; full goal ACTIVE. Optional VI_HEADERS alongside legacy
HEADERS. Teacher phrases map via authoritative question outcome direction only
when unique; no arbitrary alias selection. Source labels Giáo viên/Nhà trường
normalize to teacher/school. Canonical digest unchanged, cross-dialect replay
is idempotent. correct_preview preserves original header dialect and refuses
HEADERS/CELL_COUNT errors so editing another cell cannot discard extra cells.
Web serves BOM UTF8 headers-only result-template.csv. Link and fill guidance
include expandable per-assessment question/criterion code table (codes necessary
to fill external file, not primary teacher labels). /content fetched with attempt
list; epoch guards guide refresh. Attempt change clears preview and invalidates
pending upload response. Correction/commit in-flight context changes still need
separate guard audit; do not claim all async paths covered.

Fail-first integration before.log retained. 257 suite tests pass, one dependency
warning. E01 final `codex-demo-gauntlet-20260906-15-final-import-route` all3
commands VERIFIED, unchanged source/hashes checked. E12 verified in guide-routes;
afterward only browser oracle changed to open closed details before reading.
False initial guide assertion preserved. Browser downloads actual CSV, parses
headers, imports Vietnamese164 with one invalid unit, fixes it, commits164,
replays legacy164 without duplicates, exact projections and roster control.
Code-guide screenshot inspected. Docs: docs/implementation/vietnamese-csv.md.
Main app restarted from PID613888, exec session33354, --local --with-inference;
see demo-app.log for current PID. Ranker PID613318 remains. main-template.json
verifies main runtime route returns parsed Vietnamese headers. Data retained.

Next: telemetry/admin raw enum labels and exact invalid-file wording; pending
correction/commit context boundary browser probes. Original model still weak
(loop13), do not claim quality from serving. Keep demo-vs-production acceptance
scope explicit; no production launch requested and no school evidence invented.


### Codex gauntlet loop 16 — delayed import responses (2026-09-06)

Run: `codex-demo-gauntlet-20260906-16-import-context`. Reproduced real late correction and commit responses overwriting the newly selected class UI; completion event incorrectly used the new class. Fixed epoch/context ownership in `web/imports.js`, including file changes and repeated preview submissions. Successful server commits still notify their original class. Added mandatory isolated held-response browser regression to E01 with original-class persistence and unaffected other-class controls. Final `codex-demo-gauntlet-20260906-16-exact-routes/checks.json`: four commands exit 0; six browser checks true; source/artifact hashes verified; screenshot inspected. Main runtime unchanged. Broader goal remains active; model usefulness still weak and no external acceptance claimed. Next investigate whether current-class import refreshes rendered workflow overview (workspace listener currently refreshes reporting only); this is an unverified lead, not a diagnosed bug.


### Codex gauntlet loop 17 — assessment freshness (2026-09-06)

Run `codex-demo-gauntlet-20260906-17-overview-refresh`: reproduced committed164 but rendered overview0/168 and all skill bars0/0. E01 fail-first browser preserved. Added narrow refreshAssessment export (selected assessment only, existing class/attempt/request guards) and matching-class evidence-changed listener refresh alongside reporting. Open forms and selection preserved. Mandatory E01 browser asserts rendered164/168, counts3/42,0/42,11/42,0/38 without reload, screenshot, API readback and controls. Final routes `codex-demo-gauntlet-20260906-17-routes` E01 four commands and `codex-demo-gauntlet-20260906-17-workflow-routes` E05 two/E08 five commands verified, source/artifact hashes independently match. Overview screenshot inspected. Main PID648910 unchanged. Remaining visible language issues: overview q3 and Đường minh chứng wording, native file input English. Broad goal active; model quality remains weak.


### Codex gauntlet loop 18 — teacher overview language (2026-09-06)

Run `codex-demo-gauntlet-20260906-18-teacher-overview`: fail-first actual overview language assertion captured q3/ĐƯỜNG MINH CHỨNG/unsupported nguồn đã đọc claim. Rewrote priority explanation, removed repeated workflow chips and unsupported checkmark, replaced technical section with three plain how-to steps. Native CSV file input remains keyboard accessible under Vietnamese visible label/focus ring; filename textContent and class-clear reset. Browser proves Space opens chooser, separate CLI upload sets file, exact name readback and HTML filename control. Initial chooser-in-one-script failures preserved; CLI yields at native dialogs. Shared rehearsal error includes first/last output for diagnosis. Final `codex-demo-gauntlet-20260906-18-final-routes`: E01 four/E02 four commands verified; hashes checked; desktop/import screenshots inspected. Main runtime port8872 directly read by E02. Goal remains active. Next language/realism gaps include narrow assessment selector truncation, synthetic recorded answers still English, admin telemetry labels; model quality remains weak.


### Codex gauntlet loop 19 — source language and provenance (2026-09-06)

Run `codex-demo-gauntlet-20260906-19-source-language`: reproduced source q3/DIFFICULTY despite translated correction form. Added nullable result_payload to detail current/history, inbox and timeline by exact evidence_revision_id (one tenant-scoped batch read). New migration014 B-tree (tenant_id,evidence_revision_id), applied locally. Shared evidenceText displays original answer/unit with catalog question/outcome labels, leaves manual text alone, exposes missing synthetic placeholder as missing original answer (no invented response). Raw source and each historical payload untouched. E01 test checks all read surfaces after correction, retention, tenant404. E08 source browser before/after+history and control student. Final E01four/E08five/E11five commands VERIFIED in `codex-demo-gauntlet-20260906-19-routes`, hashes independently verified. Main direct live2 source/timeline/inbox checks alltrue; initial offscreen click probe timed out, corrected with explicit scroll (not product bug). Screenshots inspected. Main PID684692/session52284 --local --with-inference, model service unchanged. Contract docs/implementation/source-display.md. Still missing realistic answers in historical synthetic q1/q2/q4 fixtures; now stated honestly. Broader goal remains active.


### Codex gauntlet loop 20 — live algorithm comparison (2026-09-06)

Run `codex-demo-gauntlet-20260906-20-live-comparison`. Exposed live lexical/neural/combined stage lists and bounded score catalog, separate timings and lexical zero-match disclosure. UI lets teacher switch top3 without rerunning inference; switch discards prior confirmation, quotes exact selected source. BM25 inverted index cached alongside E5 until corpus hash changes (previously rebuilt each request). Added unit cache/invalidation/zero-match controls and E20 browser exact lists/quotes/no-extra-call/reset/independent RRF rank formula. E20 four commands VERIFIED in `codex-demo-gauntlet-20260906-20-routes`, all source/artifact hashes match; live16 checks true, screenshot inspected. Actual example third lexical force vs neural area, combined force; differences not accuracy claims. Main PID696315/session60442 port8872 --local --with-inference; ranker unchanged. Docs live-retrieval-comparison.md. Broad goal still active, teacher-label ranker weak; seven-document retrieval demo remains synthetic/exploratory.


### Codex gauntlet loop 21 — actual-vector semantic map (2026-09-06)

Run `codex-demo-gauntlet-20260906-21-semantic-map`. Actual E5 query vector now supplies both original cosine scores and a corpus-only PCA projection; one vector per document, cached basis, stable signs, finite/degenerate handling. No second encoder call. Add embedding_map response with dimensions/retained variance/document-query coordinates. SVG and accessible legend show query gold, selected source purple, exact source preview/confirmation and original cosine. UI warns projection may change apparent proximity; variance is not accuracy. Canonical document coordinates fixed; viewport can zoom to include query. E20 tests planar distance, fixed corpus coordinates, 2/3 isotropic variance, invalid/degenerate vectors,384dim real browser, exact source,no extra request,keyboard/mobile fit. Final E20four commands VERIFIED in `codex-demo-gauntlet-20260906-21-final-routes`; hashes independently match; live21 checks true; desktop/mobile screenshots inspected. Initial cropped screenshot retained. Main PID703798/session1042 port8872 --local --with-inference; ranker unchanged. Docs semantic-map.md. Broad goal active; teacher-label model quality still weak and seven-document map is explanatory only.


### Codex gauntlet loop 22 — teacher CAP scenario (2026-09-06)

Run `codex-demo-gauntlet-20260906-22-teacher-cap`. Replace nodeA/B version-only and policy radio with fictional teacher correction and simultaneous CP/AP read cards. Pure compareReads shared with transition, read history records both outcomes. Version parity alternates labels; same label does not hide stale revision. Explicitly says isolated replica cannot know remote writes; observer stale knowledge not replica detection. No real server calls. E20 bounded7,776 schedules check both reads/purity; browser healthy/partition beforewrite/afterwrite/repeatedlabel/heal/reset+network control. E20four commands VERIFIED in `codex-demo-gauntlet-20260906-22-routes`, all hashes match; algorithm24 checks true, liveAI controls pass, screenshot inspected. Main PID703798 unchanged, static assets fresh. Docs teacher-cap-scenario.md. Broad goal active; no real partition/deployment CAP claim.


### Codex gauntlet loop 23 — diagnose teacher training fit (2026-09-06)

Run `codex-demo-gauntlet-20260906-23-ranker-fit`. Original checkpoint36ae36... seed17 and exact training data1a6756... scored58train-only rows:46positive,12nomatch; top1=10/46/top3=26/46 vs constant perconcept prior7/46,20/46; BCE0.349001 vs0.350446. Winner distribution decimal30,ratio27,steps1. Limited learning even against training labels (not zero learning or unique cause). Added ml/training_fit.py and scripts/diagnose_ranker_fit.py, hashes/exclusive output/no heldout/no tuning. Future ml/train manifests record training_fit and codehash after final weights selected; tiny-model trainer test proves train-only scoring and manifest/summary roundtrip. Final `codex-demo-gauntlet-20260906-23-final-routes`: E14two commands exit0,95tests pass, exact real diagnostic repeated identically. E14 statusBLOCKED/runner1 remains due existing PARTIAL mandatory evaluation surfaces, not command failure or goal impasse. Source/artifact hashes independently match. Modelcard and docs/ranker-training-fit.md updated. No model/threshold/service change; PID613318 still original ranker, main703798. Next investigate optimization/representation assumptions through isolated training-fit experiments before more threshold adjustments or claims about generalization. Broad goal ACTIVE.


### Codex gauntlet loop 24 — fixed learnability experiment (2026-09-06)

Run `codex-demo-gauntlet-20260906-24-learnability`. Prespecified originalMiniLM,58originaltrain rows,seed17,20epochs,ListNet+existing anchor,lr1e-4,batch4observations,tail2,last epoch regardless results. Finished209.53s CPU. New `.local/models/codex-learnability-20260906-24/seed-17` hashfc4334fcd4994b3f2882bd756d3acb456fc46350e77f502c7eeace85e6199549:46/46 trainpositive top1/top3 vs original10/46,26/46; BCE0.141202. Separate checkpoint reload exactly reproduces manifest fit. At existing0.5,46/46 positive emitted,0/12 nomatch emitted; training-only, not calibrated/unseen metrics. Recipe changes multiple factors, so not objective-only causal attribution. No dev/sealed/exposed20case probe read, no seed sweep or promotion. Extended diagnose_ranker_fit optional --checkpoint/--data with hash/split guards; defaults original. E14two commands exit0,97tests; statusBLOCKED/runner1 remains PARTIAL external surfaces, not command failure or root impasse; hashes verified. Docs ranker-learnability.md. Original servingPID613318 and main703798 unchanged. Next: transfer to new observations/label quality and isolated serving checks before any default demo-model replacement; do not call train46/46 generalization. Goal ACTIVE.

### Gauntlet25 — fixed candidate transfer and isolated teacher inference (2026-09-06)

`evidence/codex-demo-gauntlet-20260906-25-transfer`: fixed original vs loop24 seed17, unchanged0.5 threshold, existing EXPOSED AI-authored20case development fixture. Actual in-process serving+adapter: original top1=2/16, top3=8/16, abstains16; candidate top1=11/16,top3=13/16, correct emitted12, incorrect extras10, no-match false suggestion1/4. Candidate NOT made default; no new training/tuning. Details in `docs/implementation/ranker-transfer.md`. Candidate real owned-process teacher browser correctly suggests volume, clears prior task context, preserves unapproved state, removes suggestions on actual process termination, recovers same hash;8checks and screenshots. Runner now accepts optional `--checkpoint` and always uses disposable seeded DB. Initial SecretStr assignment bug retained in browser/; corrected browser-retry complete. First routing source changed during correction, superseded by `codex-demo-gauntlet-20260906-25-final-routes`: E10 14tests+browser, E14 97tests+original-fit diagnostic, all4commands exit0, all source/artifact hashes independently rechecked. E10/E14 remain PARTIAL/BLOCKED for unmet independent acceptance, not engineering failure. Main app/checkpoint/deployment unchanged. Next address abstention on no observed work and accentless confusion without tuning on these exposed cases; separately prepared evaluation needed.

### 2026-09-07 — teacher-library SaaS goal, first implementation IN PROGRESS

New user /goal request is preserved at `evidence/codex-library-20260907-01/request.txt` (original attachment ecdafe34…/pasted-text-1.txt). Implement full Phase1 teacher document library + grounded questions, centralized SaaS architecture/capacity, later roadmap only. This is the active goal; do NOT equate reading the attachment or delivering the first cloze slice with goal completion. No token budget. Goal tool already had an active goal so create_goal correctly refused a duplicate; keep the existing goal active.

Read global AGENTS, repo memory, architecture/contracts/instructional correctness, feature_list and harness this turn. No repository AGENTS found. Used staff-engineer-mode/architecture-decisions and agent-browser. No subagents authorized/spawned. Preserved independent edits in web/algorithm-lab.{html,css,js}, existing export-worker log and unrelated gauntlet evidence; these files changed independently during the turn. Do not overwrite them.

New `src/khtn/library/` modules, `api/library.py`, migrations015/016, standalone `/library.html` UI linked from workspace. Tenant RLS + active teacher and document owner/ACL; private default, explicit school/user grants. Version IDs/hashes immutable, PDF physical page vs unknown printed page, DOCX heading/paragraph and TXT offsets. Original bytes currently in transactional PostgreSQL `library_objects`, NOT S3. JSON/base64 upload25MiB, bounded sandbox `bwrap --unshare-all`, system runtimes+one parser only, no network/home/secrets,256MiB/CPU/file/FD/time limits. Scanned/any empty PDF page visibly OCR_REQUIRED, no silent empty index. DOCX ZIP/XML limits. Preview paginated200passages with citation-focused batch lookup. Selection pins docs/versions/page ranges/sections/passages. Document rename/metadata/version/archive/delete/share; delete removes live objects/passages/derived question text and related source-bearing job payloads.

Library extraction/generation/mapping workers reuse durable lease/fence but have distinct kind filters and optional class_id. Current EXPORT workers claim only EXPORT. Per-tenant pending/storage/daily job limits serialize admission; external jobs reserve150k tokens for bounded retries; some content-free job metrics. External AI is school-policy denied by default, policy row operator-writable only; custom fixed HTTPS adapter has no redirects/tools, bounded schema/body/timeout. No real external provider configured or exercised. Current strict validator only verifies exact cloze reconstruction, not general semantic question/answer entailment. Local generation and existing-question mapping conservative, unsupported outputs abstain. Teacher edits create revisions/reset draft/revalidate; accept source then approve separately; regeneration creates a new draft preserving old. Revoke hides derived question as well as citation; replacement preserves old citation and marks stale. No upload-to-training path exists.

Performance escape: Python search fetched/scored2000selected passages per request, causing metadata p95 narrowly fail500ms at506.43ms in route03. Replaced library search endpoint with authorized PostgreSQL full-text ranking (same exact source/page/passage filters), emitting20results. New direct negative regression covers private/foreign/selected passage + no-match. Route04 saw467ms metadata /504ms retrieval p95 but source_unchanged=false solely because the new test was added midrun. Retained failure, no threshold relaxation. Route05 is final focused run with the new test frozen; inspect checks.json before claiming results. Every benchmark owns50TXTdocs/100kpassages across2tenants, plus100short one-line PDF pages,30concurrent clients/300requests. These are local warm synthetic mechanics, not100school/3000teacher, real textbook/OCR or provider capacity.

Fresh first full suite279tests, later full-current.log291tests (before final indexed-search test, now292 expected but do not assume). Focused indexed scope12tests passed. Browser first/route02/route03/route04 exercise real separate worker processes: upload→ready→preview→select→generate→citation→edit→confirm→approve→reload; mapping, no-match, abstention, other teacher empty, mobile and console. Runtime negatives cover formats/malformed/scanned, duplicate, retries/cancel, account revoke during extraction, shared teacher revoke before/after generation, deletion purge, replacement and provider outage/forged citation. Broader lifecycle/browser matrix remains unfinished.

Mapped compatibility follow-up: route02 exposed existing CSP inline styles in imports.js/curriculum.js, old main export worker absent (last log DB timeout), and restore schema mismatch before migrations. Replaced inline styles with static workspace.css classes without weakening CSP. Added `scripts/rehearse_reporting_isolated.py` owning disposable app/database/EXPORT worker, mapped reporting routes E06/E07/E08 and registered destination ownership. Applied additive015/016 to local main khtn DB, preserved data. Route03 source_unchanged=true: E03/E07/E11/E12 VERIFIED; E17/E18 BLOCKED declared external; E21 commands tests/browser0 but load1 (506ms). E21 remains PARTIAL; do not change status to IMPLEMENTED until full request satisfied. E21 route04 all commands0 but source manifest changed test; route05 must supersede.

Dedicated persistent local demo: `http://127.0.0.1:44659/library.html`, database `khtn_library_demo_20260907`, mode0600 `.local/library-demo/runtime.json`. App/worker processes refreshed to current code:1420515(app),1420516(extract),1420517(generate),1420518(map), original main app retained. Two original Vietnamese synthetic note documents and two unapproved drafts seeded through runtime, no fabricated human approval. agent-browser session `library-demo-review` inspected screenshot `evidence/codex-library-20260907-01/demo-library.png`. Codex browser panel opening queued. Do not reset this demo; recorded PIDs must be verified before stopping. Original main database migrates16 now, old missing export worker was not restarted because isolated reporting owns its own.

Architecture/dataflow/capacity/retention/deployment/roadmap: `docs/adr/0002-teacher-library-saas.md`, `docs/implementation/teacher-library-saas.md`. Scope record/run phases in evidence run.json deliberately partial; final source/artifact verification update pending route05. Every requested later feature is plan-only.

NEXT work (goal remains ACTIVE, not externally blocked yet): complete real provider adapters/general supported pedagogical generation and semantic existing-question mapping, richer independent support validation/revalidation (local cloze is insufficient for full request); hosted object storage adapter/migration/purge outbox + backup deletion ledger/recovery; sustained peak/burst fair scheduling/rate limits/provider slots/retry cost metrics; exhaustive same-surface lifecycle/permissions/retry/format/source-selection browser matrix; chapter/title/version metadata completeness, citation location validation (current local generator trusted locations but external arbitrary citation location needs strict canonical verification), stable cache/context transitions, localized AI additions and synthetic banner. Current code records grade/difficulty but does not demonstrate pedagogical adaptation, and true/false/application/analysis unsupported. No production or fullPhase1 completion claim. Optional S3 SDK documentation was inspected, no SDK installed or cloud contacted. There is still meaningful authorized engineering work; do not mark blocked only because external deployment credentials are absent.

First-slice final follow-up: route05 source_unchanged=true, E21 all3commands exit0; E21 remains BLOCKED due PARTIAL scope. Latest benchmark metadata101.57/retrieval111.39ms p95, all isolation/ingestion/generation targets met. Shared-host variability is explicit; no controlled causal speedup claim. Independently verified272source hashes and13artifact/log hashes, no mismatch. Focused18tests and14browser checks. Full-final-slice suite is running in exec session57745; read log before reporting count. Evidence run phases remain partial for FULL user goal. Goal must remain active and continue next substantial requirements, not another cosmetic loop. New default actual-demo processIDs1420515/1420516/1420517/1420518, same44659origin and preserved own DB. Screenshot visually inspected. Reporting isolation and CSP/recovery follow-ups all resolved in route03; no need to rerun those unchanged paths absent new concerns.

Full-final-slice completed:292tests passed,1existing dependency warning. Browser demo-review session closed; server/workers remain. First-slice-checkpoint.json records all7phases complete ONLY for the explicitly bounded local conservative slice, parent run/full user goal stays partial/ACTIVE. No fullPhase1 completion.

### 2026-09-07 — teacher library exact model context, second bounded checkpoint

Run `codex-library-20260907-02-context`; full original /goal remains ACTIVE and Phase1 incomplete. Read attachment/global/project memory/routing/ADR this turn, no subagents. Fail-first logs prove invented citation location and selected-but-unsent model context were previously accepted. New `library/context.py` ranks authorized passages into a bounded whole-passage packet and retains a hashed manifest. Provider citations resolve only against that exact packet; metadata is derived canonically, conflicting location/hash and non-exact excerpts reject. Grounding verifier v2 checks exact location/hash. Question reads revalidate current citation integrity instead of trusting stored supported flags; regression corrupts/restores the same saved row. Regeneration excludes historical context manifest from input settings. UI gives actionable Vietnamese rejection messages.

New `scripts/library_provider_fixture.py` owns a deterministic loopback HTTPS provider/certificate with explicit child-process CA trust, no real AI/key. E21 adds `rehearse_library_browser.py --local --external-fixture`: real app→separateworker→TLSadapter→canonicaldraft→citation→edit/accept/approve/reload plus wrong-page rejection, poll/network follow-up shows unchanged questions and visible rendered error. Fixture is not semantic model quality. Final screenshot `evidence/codex-library-20260907-context-route02/E21-2-artifacts/rejected-provider-citation.png` visually inspected; original attempt missed error below viewport, corrected scroll+rendered assertion and reran route.

Full suite294 passed1deprecation warning81.15s before final historical-validation regression. That regression passed separately; final frozen E21 focused21tests, localbrowser14checks, HTTPSbrowser17checks, syntheticbenchmark all commands exit0. Route02 source_unchanged true;274sourcefiles and24artifacts/logs independently rehashed, zero mismatches. Benchmark100kpassages2tenants30clients300requests: metadata p95103.35ms, retrieval116.31ms, no foreign results;100one-linePDFpages190.94pages/s, local cloze0.51s. No real textbook/OCR/model/100school/3000teacher sustained capacity claim. E21 route remains BLOCKED for PARTIAL implementation, not test failure. Run JSON all7phases complete only for this bounded change; full_phase1_complete=false. Persistent demo not refreshed this turn; isolated instances prove current changes. Independently changing algorithm-lab files left untouched.

Next priorities: general source-grounded generation/semantic mapping with pedagogical settings and real vendor adapter/evaluation; object storage migration and deletion/backup ledger; peak/burst fairness, rate/cost admission and broader lifecycle browser coverage. Do not stop at this provenance foundation or equate exact cloze questions with the full user request. Goal remains active, no genuine impasse.

### 2026-09-07 — teacher library shared admission, third bounded checkpoint

Run `codex-library-20260907-03-admission`; previous turn progress; full goal ACTIVE, incomplete. Attachment/global memory/project memory/ADR/routing/harness and performance-and-capacity specialist read this turn, agent-browser CLI core consulted. No repo AGENTS/CLAUDE found. No subagents. Preserve independent algorithm-lab files and unrelated logs.

Migration017 adds positive operator-managed rolling60s limits: school/teacher ingestion120/30, generation20/6. `service.quota` counts accepted durable jobs of all states within the window under existing school advisory transaction lock. Static library-kind predicate enables partial admission index even with prepared queries. Mapping shares generation; manual extraction retry shares ingestion. Automatic worker retries remain within original job; cancellation does not refund; idempotent replay free. No extra process-local state/service/table. Default no-policy values match SQL defaults. `/usage` adds scoped recent counts/limits; teacher sees own only. Domain 429 errors are retryable with Retry-After60 and actionable Vietnamese message, reads preserved. Positive-only limits avoid promising eventual retry for a zero/disabled allowance.

Fail-first teacher1 test accepted2 before fix, retained log. Runtime negatives8concurrent uploads againstschool3 yields exactly3accepted/5rate429; independenttenant permitted; teacherusage excludes otherteacher; deterministic61s expiry reopens; replay consumes1; cancelledgeneration still blocksmapping; ingestion separate; zero policy rejected by SQL. New browser check uses owned operator schoolgeneration1 and teacher100 after several completed runs, real generate click429/body/header→rendered wait→followup questions GET unchanged, screenshot rate-limit.png. Initial browser had false console assertion expecting429 console entry but actualconsole empty; restored original strict no-error assertion. Final screenshots visually inspected.

Full suite298passed1deprecation warning83.36s before final positive-only policy regression/query predicate. Final E21 focused25tests, localbrowser15checks, HTTPSfixturebrowser18checks and benchmark all four commands exit0. Route01 superseded (source changed during config correction); final `evidence/codex-library-20260907-admission-route02/checks.json` source_unchanged true.275sourcefiles and26artifacts/logs independently rehashed, no mismatches.100kpassages2tenants30clients300requests: metadata p95105.22ms retrieval108.14ms noforeign; localcloze0.53s, one-linePDF194.56pages/s. No production saturation knee/sustained fairness/realmodel/3000teacher capacity claim. E21 still PARTIAL/BLOCKED for full gaps. Run JSON all7phases complete only for this admission change, full_phase1_complete=false. Main/persistentdemo schema/code processes not upgraded; isolated runtime verifies migration017. Apply additive017 before restarting demo/newcode.

Next prioritize actual general source-grounded generation and semantic mapping, pedagogical settings, real vendor adapter and support revalidation/evaluation. Do not continue substituting conservative cloze mechanics for that requirement. Storage/deletion ledger, cost/global provider controls and broader lifecycle/peak tests also remain. Goal active; no true impasse.

### 2026-09-07 — general external questions, mapping and revision-bound support assessment

Run `codex-library-20260907-04-semantic`; previous turn progress; full /goal ACTIVE. Attachment/global memory/project memory/ADR/routing/harness read this turn; llm-evaluation specialist applied. No subagents; independent algorithm-lab changes preserved. General generation was previously cloze-only and external mapping bypassed provider. Fail-first general-paraphrase test emitted0, retained. This turn changes the actual general workflow, not another cloze-only substitute.

`provider.py` now fixed custom HTTPS operations GENERATE/MAP/VERIFY. General prompt forwards pedagogical settings and selected sources; mapping preserves existing question/answer exactly. All structurally valid external candidates receive one batched separate support call (including cloze candidates so format/depth cannot bypass). Deterministic citation/format checks, strict four support booleans, complete unique candidate-index coverage, exact positive evidence quotes. Any false dimension abstains. `semantic.py` binds server-owned assessment to exact content/citations/settings; current source integrity still checked at read/approval. Model verdict is explicitly probabilistic and UI-labelled, teacher confirmation/approval separate. Optional `KHTN_LIBRARY_VERIFIER_MODEL`; empty means same generation model in a separate call, not independent-model evidence. Native vendor API adapter still absent; no actual model pedagogical/semantic quality qualification.

External question edits clear approval/confirmation and queue LIBRARY_MAP revalidation with original question ID, edited payload and expected revision. It updates assessment on that existing draft, creates no replacement question. Later edits fence old work at preparation and publication. Permissions/policy checked before each model boundary and publication. Policy/quota denial preserves edited draft and visible unsupported reason without fake pending work. Cancellation projects REVALIDATION_CANCELLED; terminal worker failure projects its code only if revision still matches. UI watches the returned revalidation_job_id and disables ACCEPT/APPROVE while unsupported. Initial implementation accidentally regenerated original content during revalidation; content binding caught it, browser timed out with unsupported draft. Diagnosed with fresh persisted raw hash and calls, corrected actual review-payload branch; logs retained.

Requests max64k UTF8 bytes, replies200k, max45s/call; batched verify bounds two calls within120s lease (fence rejects overrun). Conservative external reservation760k tokens/job covers5attempts×2calls×(64kinputbytes+12kreportedoutput); successful usage sums generation+verification. Actual failed/retry cost accounting/provider pricing/real throughput still pending. No new migration for semantics; main/demo not restarted or migrated this turn (schema017 required before new app startup).

Fixture `scripts/library_provider_fixture.py` now deterministic general question “How can density be calculated?” with answer “Divide mass by volume.” and separate VERIFY; not an LLM. HTTPS browser exercises full upload/citation workflow, wrong answer “Multiply mass and volume.” fails async support and disables approval; correction+teacher addition reverified, confirmed/approved and survivesreload. Semantic MAP preserves input; wrong answer/no-match, unrelated topic abstention, wrong page, rate/private/console controls retained. Actual recorded operations GENERATE→VERIFY→VERIFY(wrongedit)→VERIFY(correctedit)→MAP→VERIFY→MAP(no-match)→GENERATE(gap)→GENERATE(wrongpage). Screenshot unsupported-edit.png and approved.png visually inspected. Unit/runtime negatives cover forged/missing verdict evidence, duplicate/missing indices, nonboolean result, false support dimension, content/settings/hash binding, MC/TF structure, superseded edit, policy denial and cancel.

Full suite307passed1warning84.87s before final lifecycle projection/format additions. Final frozen E21 route02:34focused tests,15localbrowser checks,20HTTPSbrowser checks,benchmark all4commands exit0; source_unchanged true.277sourcefiles27artifacts/logs rehashed with0mismatches. Route01 all0 but sourcechanged, superseded.100kpassages2tenants30clients300requests: metadata p95114.26ms retrieval126.27ms, noforeign; localcloze0.50s,100one-linePDF197.90pages/s. Not realmodel or productioncapacity. Run JSON all7phases complete only for this protocol/workflow scope; full_phase1_complete false, E21 PARTIAL/BLOCKED for broader remaining acceptance, not command failures.

Next prioritize native vendor adapter and actual model evaluation across languages/formats/depth/grades and adversarial/unanswerable cases. Current custom endpoint is not a usable direct vendor account configuration. Docs record provisional reviewed quality gates>=95%support,>=90%settings eachslice and zerocriticalleak/forgedsource/false-support on adversarial negatives; cases/teacherlabels/realruns still needed. Object storage/deletion-backup ledger, failed-retry cost/provider slots/global quotas, broader lifecyclebrowser and sustainedpeak/fairness also remain. Do not call the full goal complete based on deterministic fixture semantic verdicts; no genuine global impasse.

### 2026-09-07 — native Responses adapter

Run `codex-library-20260907-05-responses`; previous turn progress; fullgoal ACTIVE. Read attachment/global memory/project memory/ADR/routing/harness this turn, OpenAI Docs and llm-evaluation specialist. Official structured-output guide and Responses-create reference searched/fetched (developer/platform canonical URLs sometimes internal-error; working structured page and CLI-reference create page linked in implementation docs). No direct docs/key tool was available. Scoped credential observation: neither OPENAI_API_KEY nor KHTN_LIBRARY_PROVIDER_KEY in current environment, no project .env* files; do not claim no key anywhere. No live provider API call. No subagents; independent algorithm-lab files preserved.

New `library/responses.py` converts internal GENERATE/MAP/VERIFY into native Responses strict closed schemas, trusted instructions+single user data message, storefalse/streamfalse/tools[], no previousresponse/conversation. Config `KHTN_LIBRARY_PROVIDER_PROTOCOL` custom(default)|openai_responses; URL still explicit, documented https://api.openai.com/v1/responses and key/model via operator environment. Use exact model identity (prefer pinned snapshot) because envelope model must match config. Separate verifier model option retained. Existing bounded HTTP transport avoids hidden SDK retries. Completed assistant singletext required, reasoning ignored, refusal/incomplete/tool output/missing usage/model-authored usage/ambiguous outputs rejected. API envelope owns model/token metadata; no generated usage trusted. UI actionable refusal/incomplete errors. Question settings persist protocol; regenerate strips provenance from GenerationSettings (runtime regression preserves old question/new ID).

Owned HTTPS fixture optionally wraps/unwraps real Responses wire shape and asserts store/schema/tools/context fields. Browser `--external-fixture --native-responses` runs actual app/workers, persists protocol and exercises general question/mapping/edited wrong-answer rejection/correction/revalidation/approval/reload, private/rate/citation/console controls. E21 now5commands:focusedtests,localbrowser,customHTTPSbrowser,nativeResponsesHTTPSbrowser,benchmark. Fail-first native dispatch test missing store retained. Native adapter8unit tests cover envelope negatives and recursively closed schema; combined adapter/provider/semantic18passed initial.

Final fullsuite317passed1deprecationwarning84.43s. Frozen `evidence/codex-library-20260907-responses-route01/checks.json`:43focused tests,15local+21custom+21native browserchecks,benchmark all5commands0; source_unchanged true.279sourcefiles40artifacts/logs independently hashed, no mismatches. Native approved.png and unsupported-edit.png visually inspected; allthree consoles/errors empty.100kpassages2tenants30clients300requests metadata p9599.11ms retrieval108.17ms noforeign; localcloze0.51s100one-linePDF197.50pages/s. No actual OpenAI account/model or productioncapacity qualification. Runall7phases complete for adapter/workflow only, E21PARTIAL/BLOCKED for full gaps, fullphase1false. No main/persistentdemo refresh this turn; no new migration beyond017.

Next: real account/model evaluation needs configured credentials/model; native adapter now exists, do not list it as unimplemented. Continue independent object backend/deletion-backup ledger, failed/retry cost accounting and global provider limits/fairness/peak/lifecycle verification while account qualification is unavailable. Current protocol fixtures are not real model semantic/pedagogical evidence. Default1M dailytoken allowance admits only1worstcase760k reservation; operator must deliberately raise budget for generation+edit revalidation (>=1.52M) as docs explain. Goal active; missing live credentials is not a global impasse while substantial implementation remains.


## 2026-09-07 library deletion journal and actual restore replay

Goal still ACTIVE/full_phase1false. Run `evidence/codex-library-20260907-06-retention/run.json` all7phases complete for bounded deletion/replay only. Fresh attachment/global/project/routing/ADR/backup specialist reads. Migration018 adds tenant-RLS immutable content-free `library_deletions` and stable installation identity. `library/retention.py` consolidates API purge: originals/passages, linked question content/settings/citations/validation history, source-bearing jobs, defensive legacy question receipt cleanup, document title/metadata/share scrub plus tombstone same transaction. Version filenames/counts/hash and audit metadata retained explicitly; do not claim total metadata erasure. Operator-only export avoids partial-RLS ledger. Strict hash/installation/full event validation before mutations, no duplicate events; repeat replay safe. CLI scripts/library_retention.py accepts DSN envvarname, new0600 export path, replay needs independently trusted latest hash. Publishing/freshness/durability outside backup failure domain remains unimplemented.

New scripts/rehearse_library_retention.py owns actual predelete pg_dump, live API delete, actual extract/generate worker subprocesses, CLI journal export, restored private database and scoped API baseline showing resurrection, CLI replay twice, wronghash/installation negatives and source-free storage/control hashes. Initial restore omittedACLs and runtime library download failed InsufficientPrivilege (`recovery02.log`); current owned dump/restore retains ACLs. migrate() only repairs core grants: do not assume --no-acl restores library rights. Baselinebackup must include018identity; predatingidentity requires reviewed reconciliation, never rewrite identity to bypass check. Purge/ledger scaffold was written before baseline; actual oldbackup assertion was captured before replay, not a retroactive fail-first claim.

E21 now6commands, also routes realbackupreplay. Allthree browservariants add actualsource delete plus retainedcontrol upload/preview and deletedquestion rendered/readback proof. Initial browser fixture used a pre-reload JS trace; corrected with new deletion trace. Integration test covers scope/operator/immutability, malformedlater-event no partial mutation, defensive legacy receipt fixture (no claim current responses leaked excerpts). Final frozen `evidence/codex-library-20260907-retention-route01/checks.json`:44focused,17local/23custom/23native browserchecks,benchmark,recovery all6commands0,sourceunchanged. Fullsuite322passed1warning91.13s. Manifests independently rehashed no mismatch. Finalnative deletion screenshot inspected; consoles/errors empty. Actual two-source restore+validation0.964s,zero deletions lost vs synchronously exportedcheckpoint,not hosted RTO/RPO.100kpassages2tenants30clients300requests p95metadata102.79msretrieval114.77msnoforeign,localcloze0.53s,100one-linePDF196.75pages/s,not productioncapacity.

No persistent demo/main migration/restart. Dedicated demo was last updated first library turn; migrations017/018 pending there, preserve ownedprocess checks before refresh. Next independent work: object storage adapter with actual upload/extract/download/delete/recovery boundaries (currently four direct library_objects sites:service upload,worker extract,API download,retention purge), separate journal durability, failed/retry cost accounting/globalproviderlimits/fairness/peak, remaining lifecycle matrix. Actual provider account quality needs configured credentials/model but is not global impasse. Do not mark goal complete or blocked; E21 remainsPARTIAL and routeBLOCKED intentionally despite executedcommands0.


## 2026-09-07 real object adapter / staging / cleanup and paired restore

Previous turn progress; goal ACTIVE/full_phase1false. Run `evidence/codex-library-20260907-07-objects/run.json` all7phases complete for bounded object work. Fresh attachment/global/project/routing/ADR/harness and distributed-data-and-consistency specialist read; no repoAGENTS/CLAUDE found. New019 makes library_objects.content nullable with remote descriptor; adds RLS library_object_cleanup outbox. New objects.py stages upload intent in DB before remote PUT; worker conditionally writes immutable installation/tenant/doc/version/hash key, GETs length+SHA, then clears staging in same transaction. Lostack/rollback leaves stagedbytes+intent; retry412 checksbytes. Download authorizedfirst, namespace/configchecked and byteshashed. Delete records evenstagedremote intents before originalrowdelete; cleanup worker (`--kind cleanup`) delete+HEAD404, retry5 thenFAILED; DONE retains daily recheck for late PUT. Activebucket mustunversioned, enabled/suspendedrefused to avoidhiddenversions. Boto3=1.40.18 locked,botocore1.40.76; SDK retries1attempt,3/15secconnect/readtimeouts, not an overall slow-drip deadline. SettingsS3endpoint/bucket/region/accesskey/secret, HTTPS except syntheticloopback; credential rotation supported, metadata locations cannotconfigrebind. One configuredstore/staticcredentials/no workloadidentity/no directupload; hostedqualification pending.

Operator `scripts/library_object_admin.py --dsn-env NAME --tenant UUID --action status|stage|transfer|retry-cleanup --limit 25`: stagecommits first, transfers each documentlocked originalindependently, re-runs skipcompleted; cleanuprepairresetaftercausefixed. /library/usage includes owner/school storagecounts/bytes/cleanupstates. UI actionable storageerrorcodes. Retentionpurge routesobjects.remove; replay still transactional activepurge but remoteerasequeued, recoverymustdraincleanup beforetraffic. OldPGdefault fullyretained. Versionfilenames/counts/hash/auditmetadata retention unchanged.

Ownedfixture scripts/library_object_fixture.py uses minio/minio@sha256:a1ea29fa28355559ef137d71fc570e508a214ec84ff8083e39bc5428980b015e (pulled RELEASE.2025-04-22T22-12-26Z), randomcredentials/bucket,256M/1CPU,loopbackonly,finallyremovecontainer. Newruntime tests realS3 staging/oldobjectmigration/corruption/namespacewrong/configwrong/private/crossschool, lostPUTackconditionalretry, deletionoutagefivefail/operatorrepair, latePUTrecheck, bucketversioningdenial. No mocksforobjectserver; injectedfailafterrealPUT explicitlysynthetic. Browser --s3-fixture actual4workerprocesses + remotedownloadhash/cleanup404/control. Pairedrestore --s3-fixture copies2remoteoriginals into temporary0600files alongsideactualpgdump, performsliveAPIdelete+cleanup, restoresboth, provesresurrectionbaseline, replayscurrentledger+actualcleanup, verifiescontrolhash. Localcopiedsnapshot notindependentdurability.

E21 eightcommands:47focusedtests;17local/23custom/23nativebrowserchecks;PGbenchmark;PGrestore;20S3browserchecks;S3pairedrestore. Finalfrozen `evidence/codex-library-20260907-objects-route01/checks.json` all8commands0,sourceunchanged. Fullsuite325passed1deprecationwarning95.64s. Independentrehashedsource/artifacts nomismatch. FinalS3deletionscreenshot inspected, allbrowserconsoles/errors empty. PairedlocalS3restore1.858s,2originals1localquestion,zero lostdeletionsvs synchronouscheckpoint; nohostedRTO/RPOclaim. PGbenchmark100kpassages2tenants30clients300requests p95metadata100.45msretrieval105.67msnoforeign; localcloze0.523s;100one-linePDF171.09pages/s. BenchmarkstillPG—notremoteobjectcapacityproof.

No maindb/persistentdemo refresh. Main/demo migration017/018/019 pending (lastrefreshfirstlibraryturn); inspectownedprocess/runtime config before additiveupdate/restart. Next: provider retry/failed usagecost and globalquotas/fairness/peak; independentexternaljournal/backups freshness/durability; remaining lifecyclematrix including S3replace/allversions and actualmodelquality; persistentdemoupdate. Optional housekeepingrisk: cleanup currently ordersnext_check, so a huge overdueDONEdailyrecheckbacklog coulddelaynewPENDINGdeletes; prioritizepending andmeasure beforeproductionqualification. Do not listS3adapter asunimplemented; hostedvalidation stillpending. E21PARTIAL/BLOCKED forfullgaps; goalnotblockedwhileindependentworkremains.


## 2026-09-07 provider per-call accounting across failure/retry

Goal ACTIVE/full_phase1false; previous turn progress. Run `evidence/codex-library-20260907-08-accounting/run.json` all7phases complete for accounting only. Fresh attachment/global/project/ADR/routing/harness/cost-aware-reliability read, no repoAGENTS/CLAUDE. Failfirst actual worker receives120/30 tokens then rejects wrong-model output; old API lacks provider_accounting and successful-job-only metrics omit cost (`fail-first.log`). New020 library_provider_calls tenantRLS immutable identity/terminal outcome, starts DISPATCHED before actual HTTP, finishes REPORTED when strict nonnegative token pair exists, elseUNKNOWN. ContextVar session bound by actualgenerationworker; adapterunitcalls outside session unmetered. Includesjobattempt/op/protocol/model/requestbytes/hash/rates, no raw requests/responses/excerpts. NativeusagefromAPIenvelope even refusal/incomplete; customusagefromtrustedservicecontract. Non200/timeout/malformed/oversize or crashedDISPATCHED unknown—notzero. Ratesperexactmodel KHTN_LIBRARY_PROVIDER_RATES map input_per_million/output_per_million/currency/version (finitepositiveorzeroDecimals), snapshotatdispatch, historicalnotrepriced. Modelmismatch/unconfigured/unknownunpriced. Estimatesuncachedtokenrates, notinvoice ormonetarycap.

accounting.finish independentoflease/publication/sourcevisibility so cancellation/revocation/deletion can'terasepaidwork. Locksjobrow whilefinishingreceipt+aggregateprojectiontoavoid overlappingfinishlostupdates. process_job external finalmetrics nooverwritespriorcalltotals. API provider_accounting usesUTCcallstartday, scopedteacher/schooladmin, knowncounts/unknown/unpriced, decimalstringcostsgroupedcurrency/version/model, complete_estimateflag. Existing conservative760k reservation/retries/pending/rates unchanged; runtime-day admissionrollover andglobalprovidercaps stillpending. Initialimplementation Jsonb(sum bigint returnedDecimal) failed, correctedSQLcasts; regressionlogsretained.

Two runtime tests cover wrongmodeltokens,timeoutretry/nativerefusal/ratesnapshot,cancellationafterdispatch,sourcepurge,immutableterminalrows,teacher/crossschoolabsence/adminschooltotal. BothHTTPSbrowservariants now failfirstVERIFY503 withrealworkerretry; finalbillingread aftersourceDELETE equalsfixtureallcalls. Finalfrozen `evidence/codex-library-20260907-accounting-route01/checks.json`:49focused,17local/24custom/24native/20S3browserchecks,PGbenchmark/PGrestore/S3restore,all8commands0/sourceunchanged. Fullsuite327passed1deprecationwarning97.66s. Independentsource/artifactrehashnomismatches. Nativeapprovedscreenshotfreshinspected; allconsoles/errors empty. Eachproviderfixture11calls,10known1000input+1000output synthetic0.0060USD,1unknown/unpriced,complete_estimatefalse. Notactualproviderbill/realmodelquality/productioncapacity.

No persistentdemo/main refresh; migrations017-020 pending there (lastrefreshfirstlibraryturn), inspectownedprocesses before additiveupdate/restart. Next: globalprovider concurrency/rate/token controls with non-starving backpressure; fixruntime-day rollover (currentreservation chargedjobcreationday); requestcorrelation/invoicereconciliation ifneeded; immutablegeneratedcandidate retrycheckpoint couldavoidregeneratingafterverifierfailure but currentretry deliberatelycallsagain andnowcountsall. Continueindependentexternaldeletionjournal/backups freshness, S3cleanupPENDINGpriority vs overdueDONErechecks, full lifecycle/S3replace-allversions andproviderqualityevaluation, then currentdemo. Do not list provider retry accounting or configuredrateestimates asunimplemented; true monetarycaps/globalcapacity/actualbillingqualification stillpending. E21PARTIAL, fullgoalnotblockedwhileimplementationremains.


## 2026-09-07 provider global admission and durable backpressure

Goal remains ACTIVE/full_phase1false. Fresh attachment/global/project memory,
ADR, E21 routing/harness and `llm-serving-cost-and-latency` specialist reads.
Run `evidence/codex-library-20260907-09-provider-admission/run.json` records all
seven phases for this bounded change. No subagents. Existing algorithm-lab and
unrelated legacy files remain preserved.

Fail-first `fail-first.log` shows a fresh migrated test database had no shared
provider pool, so workers had no global/per-school in-flight, rolling token/call,
or fair backpressure invariant. Migration021 adds operator-owned `library_provider_pools`,
durable tenant-scoped permits and fair waiters. Default envelope is8 global/2
school in-flight,60 calls/minute,4,560,000 reserved tokens/minute and76,000 per
call. Daily school reservation and ten-call/job limits are checked before the
receipt is inserted. Pool-row plus tenant/day advisory locks coordinate separate
workers. Known terminal receipts release a slot; unknown timeout/crash receipts
hold it until the120-second permit expiry. Rolling calls/tokens remain charged
after release because provider quota was consumed.

`library/admission.py` projects capacity denials to durable RETRY, clears the
lease and decrements the claim attempt so waiting does not burn retry budget or
create a fake usage receipt. Pending runnable schools are ordered by least recent
grant. `questions.process_job` persists the first successful external generation
candidate set before VERIFY; a capacity retry reuses it only when model,
protocol and prompt versions match, then re-runs current citation/format/policy/
support checks. No repeated GENERATE call is made while the verifier waits.

New integration controls cover operator-only configuration, four-way concurrent
global cap, two-school fair next turn, rolling token/day limits, ten-call envelope,
unknown permit hold/expiry and seven deferred verifier retries with attempts=0
and one GENERATE fixture call. E21 command0 now has54 focused tests. Final
`evidence/codex-library-20260907-admission-route05/checks.json` has all eight
commands at exit0 and source/artifact manifest verification has295 source files
and61 artifacts with zero mismatches; E21 remains BLOCKED because its overall
implementation_status is PARTIAL. Full suite after the exact source set is332
passed with one Starlette deprecation warning. The benchmark passed on the same
route:100k passages/2 tenants/30 clients, metadata p9592.58ms, retrieval99.49ms,
PDF170.10pages/s and local generation0.529s. An earlier same-source run missed
metadata p95 at586.8ms under shared host load; the rerun is retained and no
threshold was relaxed.

Persistent `khtn` and `khtn_library_demo_20260907` databases were migrated
through021 without resetting rows. Owned demo app/extract/generate/map processes
were restarted detached (PIDs and liveness in `demo-restart02.json`); a fresh
browser login rendered the two synthetic source cards and `/library/usage`
returned HTTP200 with admission limits and zero provider calls. Screenshot,
snapshot, usage response and worker/app logs are under the run evidence.

Provider account quotas, monetary admission, invoice reconciliation, hosted
failover/durability, sustained peak/burst fairness, real model quality and the
remaining replacement/all-versions lifecycle matrix remain open. Do not claim
production capacity or full Phase1 acceptance from these local controls. Next
useful work is lifecycle/cleanup prioritization and independent backup/journal
freshness, then reviewed real-model evaluation; keep E21 PARTIAL and the goal
active while those engineering and external gates remain.


## 2026-09-07 UTC lifecycle boundaries and cleanup priority

Goal remains ACTIVE/full_phase1false. Fresh attachment/global/project memory,
ADR, E21 routing/harness and backup, privacy-lifecycle and distributed-data
specialist reads are recorded in
`evidence/codex-library-20260907-10-lifecycle/run.json`. This bounded change
addresses two paired lifecycle risks: daily quota queries used the database
session timezone, and object cleanup selected due `DONE` repair rows before new
`PENDING` deletion intents.

Fail-first controls are persisted in `cleanup-fail-first.log` and
`utc-fail-first.log`. The first seeded two-row cleanup run selected the routine
`a-routine-recheck` instead of the new `z-new-delete`; the UTC test changed the
session timezone to `Pacific/Kiritimati`, placed a completed generation job one
second before UTC midnight and hit `DAILY_QUOTA` under the old expression.

`objects.cleanup_once` now orders `(state='PENDING') DESC,next_check,key`, so
fresh deletion work takes the next due slot while content-free DONE rechecks
remain eventual repair. Daily generation enqueue, service quota and usage
readback all compare against
`date_trunc('day',now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'`. The focused
post-fix run `lifecycle-focused.log` passes both controls. Documentation and
E21 negative/unverified routing now state the UTC boundary and pending-first
cleanup invariant. Final lifecycle route03 runs all eight E21 commands at
exit0; E21 remains BLOCKED only because its declared implementation status is
PARTIAL.

Remaining lifecycle work includes independent deletion-journal publication and
freshness, hosted backup/object retention and failover, S3 replacement and
all-version cleanup, sustained cleanup throughput, and actual provider/model
quality. Keep local synthetic evidence separate from production claims; do not
mark E21 or the full goal complete.


## 2026-09-07 deletion-ledger head and replay freshness

Goal remains ACTIVE/full_phase1false. Run
`evidence/codex-library-20260907-11-journal/run.json` records the bounded
checkpoint work; fresh attachment/global/project memory, ADR, E21 routing and
backup/privacy/distributed-data specialist reads were used. The prior
retention export had no completeness watermark, so a correctly hashed export
could not prove which deletion rows were included or be checked against an
independently published latest head.

Fail-first `fail-first.log` adds an export head/count assertion and fails with
`KeyError` on the old v1 export. Additive migration022 gives immutable
`library_deletions` rows a monotonic `event_id` sequence. Export is now v2 with
`head_event_id`, `event_count` and event IDs ordered in one snapshot. Replay
validates the complete shape, requires the separately trusted hash and head,
rejects a restored target with newer events or conflicting event identities,
and advances the sequence after imported rows; reviewed v1 ledgers remain
readable. Replay preflights both document identities and global event IDs so a
collision with another document, or a later conflict after an earlier new
event, cannot be hidden by `ON CONFLICT` or partially applied. The CLI requires
`--expected-head-event-id` for replay and reports the exported head.

The retention integration and both actual restore rehearsals pass with the
new head argument: PostgreSQL and S3 paths preserve the old-source baseline,
replay twice, scrub derived content, remove restored remote originals and keep
the control hash. The missing-head CLI negative is captured in
`cli-missing-head.log`; persistent main and demo databases were migrated
through022. The final E21 route in
`evidence/codex-library-20260907-journal-route07/checks.json` ran all eight
mapped commands successfully after the event-id collision and checkpoint
publisher fixes; E21 remains
`BLOCKED` only because the feature implementation is still marked `PARTIAL`.
The operator CLI now publishes a mode0600 v2 ledger plus an atomically replaced
`latest.json` manifest with file and directory fsync; `--verify-dir` compares the
live all-tenant head/count and installation identity to that manifest without
mutating data. The PostgreSQL and S3 restore rehearsals consume the manifest with
`--replay-checkpoint`, read back `FRESH`, and pass. The current-source full suite is 338 tests passed with one existing warning. Independent
journal storage, scheduled alert delivery, backup expiry and hosted RPO/RTO remain operator gaps.


## 2026-09-07 replacement-version remote cleanup coverage

The S3 lifecycle audit found that the implementation already selected every
`library_versions.object_key` for a deleted document, but the mapped tests only
proved cleanup for one version. Added an integration regression that uploads and
extracts version 1, replaces it with version 2, verifies both immutable remote
objects and exact version history, deletes the document, runs the real cleanup
path for both intents, and proves the bucket is empty. The focused object and
replacement suite passes 7 tests; the post-change full suite passes 339 tests
with one existing dependency warning. E21 routing now treats
replacement-version handoff and all-version cleanup as locally covered. Fresh
route10 reran all eight mapped commands: browser and PostgreSQL/S3 restore
paths passed, while its in-sequence synthetic benchmark recorded metadata p95
529.62ms. An immediate isolated rerun of the same benchmark passed at
389.51ms (retrieval 491.07ms); both observations are retained because the
shared development host is not a controlled capacity environment. Hosted
object durability, retention, failover and sustained throughput remain
deployment gates.


## 2026-09-07 strict deletion-checkpoint scheduler signal

Goal remains ACTIVE/full_phase1false. The read-only `--verify-dir` command
already compared the published all-tenant deletion head/count and installation,
but it always exited successfully; a scheduler could therefore miss a stale
or inconsistent handoff unless it parsed the JSON itself. Added opt-in
`--fail-on-nonfresh`, restricted to `--verify-dir`, which keeps `FRESH` at exit
0 and returns exit 2 for every other freshness status. The default verifier
behavior remains read-only status reporting.

Unit and CLI coverage passes, and the fresh E21 route in
`evidence/codex-library-20260907-watch-route01/checks.json` runs all eight
mapped commands at exit 0 with the route correctly blocked only by E21's
declared `PARTIAL` status. The full suite is 341 tests passed with one existing
dependency warning; the independent source/artifact manifest has zero
mismatches. This supplies a deterministic local scheduler signal but does not
qualify hosted checkpoint storage, retention, key durability, alert delivery or
RPO/RTO.


## 2026-09-07 durable queue-wait observability

Goal remains ACTIVE/full_phase1false. The durable job claim path already wrote
`queue_wait_ms`, but `/library/usage` exposed only current queue age and
processing p95; the benchmark therefore could not report the declared queue
wait target. Added a content-free `queue_wait_p95_ms` aggregate to each scoped
usage row and made the synthetic benchmark read both tenant views, retaining a
clearly labeled sequential upload/claim baseline and a 10-second target. Peak
and burst queue qualification remains a hosted saturation concern.

The focused telemetry control passes, fresh E21 route
`evidence/codex-library-20260907-queue-route01/checks.json` runs all eight
mapped commands at exit 0 and remains blocked only by E21's declared
`PARTIAL` status, and the full suite is 342 tests passed with one existing
dependency warning. The route measured queue-wait p95 439.399ms across two
tenant rows, metadata p95 98.06ms and retrieval p95 97.93ms. These are local
synthetic measurements, not production capacity evidence.


## 2026-09-07 queue-wait baseline measurement

The durable job claim metric was already recorded, but it was not exposed as a
historical percentile and the benchmark did not include queue waiting. Added
`queue_wait_p95_ms` to the scoped `/library/usage` response and made the
100k-passage benchmark read both tenant views. The measured sequential
upload/claim baseline is 439.399ms across two tenant rows against the
provisional 10-second target; peak and burst queue behavior remains a hosted
worker-saturation gate. Fresh route
`evidence/codex-library-20260907-queue-route01/checks.json` ran all eight E21
commands at exit 0 and the full suite is 342 passed with one existing warning.


## 2026-09-12 scoring competitiveness implementation

User authorized implementing specs/004-scoring-competitiveness and resolving/updating checklist blockers. All 20 checklist questions now have contract review references; G0 structural checks remain distinct from product acceptance. Fresh run: evidence/scoring-v2-implementation/run.json. Historical v1 five dossier escapes reproduced on disposable synthetic files; 273 historical files hashed without disclosing sealed item contents. T001–T009 add an explicit fail-closed obligation dispatcher and v2 policy/anchor checks, with O01/O02 real CLI adapters. Mandatory inventory is three paths, six hybrid thresholds, 12 relative rules and 100 slice rules. Strict JSON rejects duplicate keys/nonfinite numbers; anchor binds all seven required roles and actual evaluator bytes. v1 remains historical; no model/runtime flags changed. Full v2 CLI currently returns BLOCKED/EXECUTION_BINDING_MISSING after valid preconditions: next implement T010–T027 execution identity, atomic receipts, exact inventory/metric recomputation and regression qualification. All later artifact/model/application/release tasks remain required; authentic evidence and serving authorization must not be fabricated.


Scoring execution continuation: T010–T018 implement v2 freeze/runner and `scoring_execution.py` primitives. Actual deterministic/hybrid/pure workers on an open synthetic case produce schema-validated receipts, actual import paths/hashes, installed versions checked against uv.lock, effective config/full-artifact hashes, seed and source revision digest. Crashes, timeout, source drift, stale manifest/result, metadata mismatch and reused output directories reject. O03/O04/O05 dispatch bindings require both focused adversarial tests and the real three-path benchmark. Failure before worker launch legitimately records empty imports; successful receipts still require nonempty imports. Full acceptance currently blocks after execution checks with INVENTORY_BINDING_MISSING. Next T019–T027: exact sealed case/criterion inventories, independent raw metric reconstruction and all-path R6 regression. No scoring weights or serving switches changed.


Scoring inventory/metrics continuation: T019–T024 add `scoring_metrics.py`, v2 raw prediction records, exact source case/criterion/tag/rubric identity and reconstruction of typed metrics plus checks against historical rounded fields. Raw N/A is allowed only for a source-derived zero denominator; missing/duplicate probe inventories, invalid ticks, mismatched totals/authority or forged aggregates reject. A distinct fixed-two-label F1 and conservative all-attempt abstention error are named alongside historical present-label macro-F1. Full v2 acceptance now checks fixed R6 source hash and 150/163 counts and blocks at QUALITY_BINDING_MISSING until O08. New --validate-result CLI is a content preflight only, never offline qualification. Next T025–T027: quality floor and exact relative/slice comparisons, then actual all-path R6 replay.

Scoring quality/artifact/semantics continuation (2026-09-12): T025–T048 are implemented. O08 checks all three paths with exact and historical rounded comparisons and pins original baseline result bytes/predictions. Its pinned-result replay is arithmetic verification, not a new R6 model run. The full acceptance command now connects quality checks after policy/anchor/execution/content validation; fresh all-path R6 model qualification remains pending. O09 adds strict versioned CPU/float32/longest_first configurations, actual two-process restart checks and v2 loader use in workers. O10 hashes full artifact lineage and embedded data receipts. `.local/models/scoring-nli-v4-explicit-v2` is a separate explicit legacy migration; original model/receipts stay unchanged. All 203 shipped tensors were exactly reconstructed as a 50/50 upstream/u6 average, with missing position_ids copied from upstream; this does not claim historical training was rerun.

O11 already satisfied the open formula/unit isolation control; its adapter now tests criterion/clause permutations. O12 fixes full credit on unresolved same-subject support+denial. O13 rejects Boolean evidence-end offsets and verifies raw Unicode anchors. O14 uses explicit positive tick weights summing to the maximum, nearest allowed rounding with ties lower, retained exact pre-snap values, and nonoverlapping component evidence. O15 labels confidence diagnostic, preserves explicit policy-requested abstention through validation, and records null prediction ticks plus all-attempt cost/coverage. It does not invent a confidence-threshold abstention policy. Contract adapters O01–O15 are installed; task ledger now distinguishes IMPLEMENTED_UNQUALIFIED from PLANNED. Historical receipts are source snapshots and must be refreshed at the final gate. Current run/evidence is under evidence/scoring-v2-implementation. Next T049–T069: evaluation data/provenance, split/annotation custody, prospective paired statistics/ablations and performance accounting; then all application/release tasks remain. No serving authority, authentic data, external reviews or full feature qualification are claimed.


Scoring correctness continuation (2026-09-12, codex-scoring-review-ef1612da6b6b):
Current worktree contains O16–O19 prototype code beyond the last recorded O15
checkpoint. Fresh review reproduced CT-19 sample inflation: 60 zero-credit and
60 partial responses with three criteria each incorrectly satisfied the 150
response floors. compare_scoring_candidates now counts whole-response gold
totals; mixed zero/full responses count as partial. Criterion-weighted errors
remain separate; empty metric denominators return INCONCLUSIVE. Added a strict
file-backed arithmetic CLI with immutable output and input hashes; it explicitly
sets execution_authenticated=false and superiority_claim=false even if arithmetic
is ELIGIBLE. Seven evaluation tests and O16–O18 synthetic adapters passed in this
run; O16 now includes the admission-to-execution and actual scoring CLI controls.
Fail-first and positive/negative file receipts are retained under
`evidence/codex-scoring-review-ef1612da6b6b/run.json`.

Do not close O19 from arithmetic: prospective lock/claim still needs binding to
actual paired execution and independent custody. O16–O18 synthetic adapter success
does not establish authentic qualification or finish the broader task audit.
O20–O36 and G1–G6 current-manifest qualification remain open. No serving flags,
model weights, historical R6 items or authentic rights/reviewer records changed.


Comparison custody continuation (2026-09-12, codex-comparison-custody-7bf85bf07bb5):
Reproduced a second-use escape: reformatting the confirmation JSON changed its
byte hash and reset the one-use ledger. Locks/claims now use version3 with both
raw byte bindings and canonical data identity; JSONL case ordering is normalized.
Legacy byte-only ledger entries require reviewed migration, never automatic reset.
Concurrent claimants yield exactly one winner. Added run_scoring_comparison.py:
locked execution_paths select existing workers, both manifest corpora must match
confirmation, claim publication precedes baseline/candidate launches, and actual
result/receipt hashes are retained in immutable paired-execution.json. Failed
attempts remain consumed; repeat runs reject before launching another worker.
The runner produces execution evidence only and never a superiority claim.

Twelve evaluation/execution tests passed, including actual three-path model workers;
eight evaluation tests were refreshed after import-lint annotations. New runner
passes Ruff. Exact local paired positive and failed-attempt CLI receipts are under
`evidence/codex-comparison-custody-7bf85bf07bb5/run.json`. O19 remains incomplete:
connect paired raw prediction normalization/source identities to authenticated
statistical comparison and verify the prospective protocol trust boundary.
Do not infer authentic custody, reviewer authority or competitiveness from these
synthetic mechanical fixtures. O20–O36 and full G1–G6 remain required.


Spec Kit contributor handoff (2026-09-12): user redirected the active normalization
work to updating the detailed plan so others can take over. Updated feature004
plan.md with current-state/evidence table and added handoff.md with startup,
authorization, exact O19 normalization/protocol steps, required rejection controls,
O16–O18 audit, O20–O36 execution waves, consumer/monitor/rollback requirements and
ownership boundaries. Synced quickstart, agent-context, .agent rules, task guidance,
data model, research, consumer notes and obligation implementation notes. Preserved
all 114 task IDs/check states and 14 child scenarios; did not mark incomplete tasks
or gates accepted. Dispatcher O01–O18 inventory was inspected from current source.

Authoring validation passed (36 obligations, 114 tasks, 14 variants, 7 gates and
10 rejected negative controls); relative documentation links validated. Evidence:
`evidence/codex-paired-inputs-368392be33b2/handoff.json` and
`handoff-authoring-validation.json`. No model/product test was executed for this
documentation delivery. That run's original implementation phases remain pending:
normalization code was not started before the handoff request. Resume from
`specs/004-scoring-competitiveness/handoff.md`, not the obsolete first-batch plan.
Spec Kit helper scripts/hooks are absent and manual synchronization is explicit.
Broader correctness/implementation goal remains active and unqualified.

O16–O18 gauntlet closure (2026-09-13, run
`codex-gauntlet-o16-o18-20260912T173523Z-28981`): local E/I/V closes T049–T057
(IMPLEMENTED_UNQUALIFIED). O16 requires explicit non-empty `allowed_purposes`
(omitted/empty rejects `PURPOSE_UNAUTHORIZED`), asserts exact provenance
reason/exit/row identity including `DATA_POLICY_INVALID` exit 3, traces training
versus diagnostic purposes, and records bounded actual-trainer
positive/negative/denied-rights/drift receipts. O17 binds near-duplicate review
authority to registry revision/person/author/expiry/exact two-row digests, catches
renamed/paraphrased source-derived families via canonical lineage, and consumes a
sealed split admission into the lock/worker corpus path with a digest-bound access
log (`scripts/admit_split_corpus.py`; `scoring-comparison-lock-v4`). O18 resolves
author identity through the registry `person_id` (the `ghost` alias is rejected
`REVIEWER_AUTHOR_CONFLICT`), preserves both initial ratings and computes agreement
before adjudication. Legacy `DataCustody.human_admission` no longer emits
self-generated `blind:*` evidence and has no production consumer. Dispatcher
O16–O19 is ACCEPTED (exit 0); `regression.xml` 23 passed; `E14.xml` 105 passed; all
selective/canonical/reject-all mutation probes detected. Residual blocker:
statistical protocol stays bound to lock v3, so the split-bound v4 path is verified
at the lock/worker layer only. Authentic authority and reviewer appointment remain
BLOCKED/4; `authentic_qualified=false`, `serving_authorized=false`.

O17→O19 v4 handoff (2026-09-13, run `codex-gauntlet-o17-o19-v4-20260913`):
`scripts/compare_scoring_candidates.py::statistical_protocol` accepts split-bound
lock v4 and calls `scripts/build_scoring_evaluation.py::verify_split_binding`, which
recomputes every row digest against the executed corpus and checks the sealed
admission digest and sealed-before-lock timeline. `test_statistical_protocol_split_bound`
exercises admission → lock → workers → statistics with a valid
INCONCLUSIVE/INSUFFICIENT_SAMPLE control and exact `COMPARISON_LOCK_INVALID`,
`SPLIT_CORPUS_CHANGED`, `SPLIT_RECEIPT_CHANGED` and `SPLIT_ADMISSION_AFTER_LOCK`
rejections. The split access log read-validate-append-replace is serialized under an
exclusive `fcntl` file lock; `test_split_access_log_serializes_two_processes` proves
both concurrent entries survive with unique sequences. `tests/unit/test_scoring_dispatch.py`
no longer expects O19 to be unbound: missing-binding coverage uses deliberately
unbound O36 and a now-bound O19 ACCEPTED control. Scoring escapes closed:
`data_custody._normalized_identity` ignores U+2800/U+FFFC invisible symbols
(`test_training_rejects_blank_symbol_evasions`), and `HEDGE_MARKERS`/`hedged_frame`
return REQUIRES_REVIEW instead of over-credit in both `propose_criterion` and
`scoring_model.infer` (`test_hedged_frame_does_not_over_credit`,
`test_hedged_frame_does_not_over_credit_through_model`). O20–O22 add local
`controlled_ablations`, `partial_improvement` and
`scripts/benchmark_scoring_runtime.py::performance_budget` with an all-attempt cost
denominator. Dispatcher O19–O22 ACCEPTED; `regression.xml` 62 passed; `model.xml`
35 passed. Authentic custody, authentic reviewer authority, authentic paired runs
and named-hardware runs remain external; `authentic_qualified=false`,
`serving_authorized=false` remain truthful.


## 2026-09-13 competitive MVC planning

User requested Spec Kit planning for overlapping MagicSchool/Wayground/Azota capabilities and AI agents for unavailable teacher/reviewer labor. New active roadmap is specs/005-competitive-mvc, with 34 obligations, 108 unchecked implementation tasks and 203 required child scenarios. Three AI agents produced competitor/consumer/AI evidence research; reviews corrected missing ingestion/rubric/LMS/team cases and local/external dependency leaks. Includes contracts/schema, data model, tasks, gates, competitive mappings, quickstart and an authoring-only validator with 13 negative controls. Parent004 remains intact and inherited; the September 13 O21 invalid-status and O22 one-attempt/NaN/artificial-workload findings are planned repairs, not fixed here.

AI_VERIFIED means a scoped executed AI check; no product checks were executed in this planning delivery. AI_ENGINEERING_READY remains a future local goal. Agents may operate actual software workers and fictional teacher roles, prepare all A1–A6 evidence machinery and independent adversarial simulations. Actual human/learner outcomes, rights, supported vendor receipts and school/legal authorization cannot be fabricated or converted from AI fixtures. Competitive access and school acceptance are separate from local work. No product code, database, model or serving flags changed. Spec Kit helper scripts/hooks absent; context updated manually. Planning evidence: evidence/codex-competitive-mvc-plan-20260913/.

### 2026-09-13 W0 local implementation (run `codex-competitive-mvc-impl-20260913`)

15 of 108 tasks are now checked with receipts. T001–T003: `evidence/competitive-mvc/codex-competitive-mvc-impl-20260913/startup.json`; the actor/scope/claim policy and locked `specs/005-competitive-mvc/contracts/fixture-manifest.json`; and `scripts/verify_competitive_mvc.py`, a fail-closed dispatcher that runs each child selector under JUnit XML and maps missing/absent/skipped children to `BLOCKED` (exit 4), refuses overwrite, and has passing `--self-test` negative controls. T004–T012 and T079–T081 implement CM01/CM02/CM03/CM26: `src/khtn/governance/ai_evidence.py`, the `partial_improvement` status/finite/ordered-interval repair in `scripts/compare_scoring_candidates.py`, the `performance_budget` finite/manifest/warm-sample repair in `scripts/benchmark_scoring_runtime.py`, and `scripts/run_ai_review_panel.py`. `tests/integration/test_competitive_mvc.py` has 26 parametrized child cases; the four parent receipts (`CM01.json`, `CM02.json`, `CM03.json`, `CM26.json`) are ACCEPTED, schema-valid, hash-verified, all children `AI_VERIFIED`. An independent verifier mutation-tested every fix (all required fail-first mutations caught) and found two dispatcher defects (skipped-test fail-open, schema-invalid receipts) that were repaired and re-verified. Regression: `test_scoring_evaluation.py` 26/26 passed.

Remaining CM04–CM24, CM25, CM27–CM34 are unimplemented and unchecked; CM25/CM28–CM33 are `BLOCKED_EXTERNAL`. All receipts keep `authentic_qualified=false`, `serving_authorized=false`, `superiority_claim=false`. LOCAL readiness is not claimed. Resolution ledger: `evidence/competitive-mvc/codex-competitive-mvc-impl-20260913/resolution.json`.

### 2026-09-13 feature 005 full local completion (run `codex-competitive-mvc-impl-20260913`)

All 34 obligations CM01–CM34 now have case modules and executed `LOCAL_SYNTHETIC` receipts with every required child `AI_VERIFIED`; all 108 tasks are checked. `scripts/verify_competitive_mvc.py --scope LOCAL` is `ACCEPTED` (27/27); `--scope SCHOOL` is `BLOCKED` (27 local accepted, CM25/CM28–CM33 `BLOCKED_EXTERNAL`). `final.json` holds the scope-separated verdicts and release manifest; `resolution.json` summarises the run. New/changed modules include `src/khtn/application/library_assessments.py`, `paper_assessments.py`, `vendor.py`, `src/khtn/domain/pedagogical_recommendations.py`, `scripts/compare_competitive_workflows.py`, `scripts/qualify_competitive_mvc.py`, plus additive helpers in the named domain/api/library modules and `web/workspace.mjs`/`web/teacher_review.mjs`.

Independent verifiers mutation-tested every obligation. Real defects found and fixed: CM11 cross-actor idempotency replay (student-scoped lookup plus migration `033_submission_actor_idempotency.sql`); CM16 legacy empty-snapshot concept recategorization (added `COALESCE(snapshot, live)` so explicit snapshots stay pinned while the inherited W5 legacy controls still pass); and the dispatcher skipped-test/schema-validity defects. Regression at completion: `tests/unit` 384 passed, `tests/integration` 509 passed.

Unresolved local limitations, stated honestly: CM12 is an in-memory paper emulator without persisted worker/scoring wiring; CM15/CM08/CM17 additions are domain functions not yet routed; CM23 executes `web/workspace.mjs` while its receipt binds `web/workspace.js`; receipts bind implementation paths and the dispatch harness rather than case modules; the study/acceptance analyzers trust caller-declared authenticity metadata. CM25 and CM28–CM33 remain `BLOCKED_EXTERNAL`; no authentic, comparator, vendor, school, legal, security, teacher or superiority claim is made.


## 2026-09-14 competitive MVC remediation plan

User requested detailed Spec Kit plan for remaining gaps. Active supplement: `specs/005-competitive-mvc/remediation/plan.md`; 16 obligations, 51 unchecked tasks, 87 children, exact parent reopening overlay. Two AI reviewers inspected consumer/evidence planning; corrections recorded in review-resolution.md. Authoring validator checks catalogs and rejects 16 invalid plan mutations; no new runtime verification. Implementation order: evidence enforcement; real paper/scoring, blueprints/variants, feedback jobs/valid documents; browser/inherited audit; scoped frozen requalification. Preserve all prior evidence and source changes. SCHOOL=LOCAL+CM28–CM33; COMPETITIVE=LOCAL+CM25. AI work never fabricates teacher participation or external authority. Manual Spec Kit fallback; feature selection remains005.


## 2026-09-14 system data/correctness/usability review and planning

New active Spec Kit package: specs/006-data-correctness-usability/. Review found function-level browser-profile shortcuts and minimal receipt acceptance at final reconciliation; fresh probes are in evidence/codex-system-improvement-review-20260914/. This is review evidence, not a repaired product claim. Current saved LOCAL readiness remains false. Plan covers truthful qualification, dataset/exposure inventory, independent blind labels, exact scoring/lifecycle parity, scan robustness, reviewer/paper/blueprint/variant/feedback browser journeys, queue pagination, accessibility and scoped qualification. 21 planned obligations, 66 unchecked tasks, 156 mandatory planned children. Independent document review addressed child completeness, derivative withdrawal, governed tick scales and agreement denominators. Spec Kit scripts/hooks are absent; feature pointer/context synchronized manually. No product code, data, old receipts, model or serving flags changed.


## 2026-09-17 — Feature008 planning

Active Spec Kit pointer is specs/008-system-boundary-remediation. User requested detailed remediation plan for the13-finding system review and added graph defenses. Created22 obligations/69 unchecked E-I-V tasks, consumer/data/contracts/migration/rollout design and authoring validation. Draft only; product code unchanged. PostgreSQL graph writes are proposed SERIALIZABLE with database isolation/cycle guards, merged-batch SCC validation and separate equation associations. Existing content.py already detects cycles; improvement adds exact paths and storage/concurrency protection. External linter interoperability blocks Implementation-Ready; see review.md and planning evidence. Previous receipts remain historical.

## 2026-09-17 — Feature008 implementation checkpoint (not qualified)

Run `evidence/codex-boundary-008-20260917/run.json` owns fresh local synthetic evidence. Preserve unrelated dirty/untracked baseline. Migrations 037–042 introduce graph guards/revisions, immutable publication/attempt data, human regrade validity, equation associations, criterion concept observations, and scoped content locking. Integrated questions keep their legacy primary concept while reviewed frozen criterion mappings produce independent concept outcomes (one source count per concept). Full fallback regrades require every criterion allocation plus explicit preserve/replace/unavailable explanation decisions; original inference provenance remains intact. Updated teacher review sends correction revisions and explanation decisions. A visual export check reproduced stale original score prose after override; corrected criteria/summary now follow teacher allocations, with prior feedback in audit.

Fresh receipts: 428 tests in final-local-checkpoint.xml (before final feedback-summary patch), 38 affected policy tests, persisted history/membership controls, JS delayed-context tests, real MCQ browser submit→shipped scoring worker→reload with retained timer and 5/5 result. CSV/XLSX/PDF/DOCX downloaded through shipped worker; independent parsing and stale-after-retraction rejection; PDF/DOCX rendered/inspected. Bundled Poppler/LibreOffice need newer glibc than host: use explicit host /usr/bin tools; canonical render_docx.py was invoked with explicit host soffice resolver. Do not treat those receipts as whole-pack qualification. Full named 173-child evaluators, reviewed mapping catalog lifecycle, graph ingestion/recovery, migration/rollback, crash/reorder tests, all consumer/browser paths and release gates remain incomplete. Full regression log may be active; inspect process/session before rerunning. Goal stays ACTIVE. No deployed environment was changed.

### Feature008 continuation — integrated consumers and correction ticks

Migrations now extend through 043: graph replacement increments the committed revision once per transaction, and the quarantine recovery CLI validates a reviewed replacement under active guards with explicit apply. The fail-closed `scripts/qualify_boundary.py` checks current source/config hashes, every obligation/child, native artifacts and completion phases; the present run deliberately does not qualify. Only T001/T002 and the OB009 task triplet are checked; OB009's receipt is historical to its exact recorded source inventory, not current whole-pack qualification.

Integrated chemistry/pressure outcomes now reach the learner learning path, class plan and aggregate evidence independently (1 and 0 instead of broadcasting 0.5). Question authoring uses a scoped concept catalog picker; real browser edit/save/reload produced rubric version 2 with both mappings and unchanged MCQ version 1 (`mapping-browser-receipt.json`). Source windows treat unknown/single difficulty conservatively and recommend a diagnostic check. Existing primary concept remains navigation/backward compatibility metadata. Full taxonomy version/retirement lifecycle and book ingestion remain open.

Teacher correction tick regression reproduced stale `proposed_ticks`. Corrections now derive exact integer ticks from the frozen rubric scale, enforce its allowed values and reject client ticks that disagree with points. UI posts ticks alongside compatibility points. Fresh checks: `ticks-regression.xml` 43 passed; `tick-scale-unit.log` 17 passed; syntax checks and delayed-context JS checks passed. No whole-pack completion claim. Benchmark receipt first failed with INPUT_HASH_MISMATCH during concurrent source edits; original terminal preserved and stable-source rerun passed in `benchmark-receipt-rerun.xml`. Do not modify source during source-bound execution receipt tests.

Read-only review recorded next concrete gaps in `next-boundaries.json`: last mapped source revoked may expose legacy mastery before projection; equation quantity kinds are not yet checked against units; class-plan candidate actions need explicit teacher-review semantics; individual attempt expiry must gate list content as well as detail/draft/submit. Full remaining regression was running in session 6877 (`run_remaining.py`, 719 selected tests); inspect its final XML before another full run. The temporary mapping browser and fixture server were closed. Goal remains active, deployment unchanged.

Follow-up checks closed three of those consumer gaps: active mapped history now suppresses legacy fallback immediately after retraction, equation participants enforce quantity-kind unit compatibility, and class-plan candidate actions are marked `TEACHER_REVIEW` with no suggested duration. The instructional planner displays `Chưa có bằng chứng` for null class mastery and overall progress instead of converting null to 0%. Fresh evidence: `equation-revocation.xml` 3 passed, `consumer-boundary-latest.xml` 2 passed, `browser-planner-latest.log` 4 passed. The 719-test source-frozen regression ended 718 passed/1 failed; the lone benchmark receipt passed on a stable-source rerun and the concurrent-edit terminal is preserved. Goal remains active and qualification is intentionally incomplete.

Migration 044 adds reviewed taxonomy concept versions, seeds version 1 for existing and new concepts, rejects retired mappings during authoring, and hides retired concepts from new mapping choices while preserving historical labels. `taxonomy-lifecycle.xml` passed 3. Timed learner attempts now disappear from the student assignment list after their individual deadline, matching detail/draft/submit rejection; `assignment-clock.xml` passed 4. These changes still require a complete migration/rollback rehearsal and full child receipts.

Migration 045 enforces one active taxonomy version per concept. Retiring version 1 and inserting reviewed version 2 was exercised through the authoring API (`taxonomy-version2.xml` passed 1). The consolidated feature-focused suite passed 88 tests after these changes (`feature-focused-final.xml`).

The final boundary integration file was rerun after migration 045 and the current consumer fixes: 44 passed in `boundary-final.xml`. This is the strongest current feature receipt, but it still does not replace the missing native receipts for the remaining declared scenario children.

### Feature008 continuation — grounded score explanations and aligned browser receipt

Scoring proposals now retain a bounded answer quote for zero and partial outcomes,
carry only the supported descriptive tags `SLIP`, `CONCEPTUAL`, `AMBIGUOUS` or
`UNCLASSIFIED`, and validate Unicode codepoint anchors against the submitted
answer. Unsupported tags are rejected; non-empty answers cannot silently lose the
evidence quote. Suspicious and fallback paths also remain review-only while
retaining their grounded text. The teacher review card displays the proposed tag
as a review hint. Fresh checks: `tests/unit/test_boundary_zero_explanations.py`
4 passed, scoring/anchor unit checks 24 passed, criterion and W4A/W4B integration
checks 15 passed, trusted-evidence/prompt-injection/teacher-override checks 14
passed, and `boundary-after-error-kind.xml` 44 passed.

The disposable authoring browser receipt was rebuilt after the earlier revision
label mismatch. `mapping-final-receipt.json` now binds one real PUT (HTTP 200), a
reload showing persisted v2, authenticated API readback with chemistry and
pressure criterion mappings, a redacted HAR, empty console capture, and separate
inspection artifacts that explicitly label the next edit as v3. The qualification
checker was rerun and remains fail-closed because the manifest, all 22 obligation
receipts, 173 child receipts, migration rehearsal, operational worker proofs and
release gates are still absent. The goal remains active and unqualified.

### Feature008 continuation — input boundary hardening and current regression

Migrations `046_boundary_concept_scope.sql` and
`047_boundary_concept_scope_tenant.sql` add a security-definer scope probe so
graph authoring can reject a foreign-tenant concept with a generic `FORBIDDEN`
response even when row-level security hides that concept from the caller. Graph
replacement now applies explicit edge and endpoint limits before validation, and
the API permits the oversized payload to reach the stable `GRAPH_LIMIT_EXCEEDED`
domain error. Rubric authoring validates multiple-choice choice shape, unique IDs,
and target membership before persistence. `test_ob021_graph_scope_limits_and_malformed_choices_are_atomic`
proves unchanged graph/question state for the rejected own-unknown, foreign,
oversized, and malformed-choice writes.

Fresh evidence: `ob021-input-limits.xml` 1 passed; the OB-015–OB-021 focused
regression `graph-input-regression.xml` passed 7; the full boundary suite
`boundary-current.xml` passed 45; `compileall` and the affected browser module
syntax checks passed. `run.json` now records migration head 047 and these receipts.
The qualification checker was rerun after the changes and still exits 1 by design:
the named manifest, all obligation/child receipts, migration rollback, worker
crash/reorder, consumer parity, and release gates remain incomplete. No hosted
deployment or authentic educational qualification was performed.

The scope probe is tenant-bound to `app.tenant_id`, so a runtime caller cannot
probe an arbitrary tenant by passing a different UUID. It is used by question
primary-concept creation/update,
criterion mappings, and equation participants. A foreign tenant ID returns the
generic 403 `FORBIDDEN`; an unknown ID that is not present in another tenant
remains a 422 domain error. The extended OB-021 path covers all four authoring
surfaces and confirms the graph/question state is unchanged after each rejection.
The refreshed `boundary-current.xml` remains 45 passed, and the focused
scope/authoring regression is 15 passed.
Feature 008 continuation — release manifest and rollout gate (2026-09-17)

Added `scripts/boundary_release.py` for the final release boundary. The
manifest builder derives the current scenario-child inventory and source hashes,
requires explicit PostgreSQL/runtime/isolation/fixture observations, validates
all rollback rehearsal booleans, and writes atomically without overwriting an
existing manifest by default. The decision command composes the existing
fail-closed qualifier with the recorded environment and rollback assertions;
any incomplete receipt, stale identity, environment mismatch, or missing
rollback proof returns `DISABLED`. It never creates obligation receipts or
authorizes synthetic evidence. Focused tests are in
`tests/unit/test_boundary_release.py` and `test_ob022` in
`tests/integration/test_boundary_008.py`; whole-pack qualification remains
blocked until native receipts and migration/worker/browser parity evidence are
present.

Feature 008 continuation — tenant activation and migration rollback (2026-09-17)

Migration `048_boundary_feature_activation.sql` adds a tenant-scoped,
RLS-protected activation row. Diagnostics readers require the diagnostics
switch and graph mutation requires the graph-import switch; missing state fails
closed. Synthetic fixtures explicitly enable these switches for local mechanics
tests. `scripts/boundary_activation.py` is maintenance-only: enable requires an
`ENABLED` source-bound release decision and records its manifest hash; rollback
clears serving switches and appends `BOUNDARY_ROLLBACK` while retaining graph
guards, attempts, jobs, and audit history. `scripts/rehearse_boundary_migrations.py`
now applies migrations 001–036 then 037–048 on a disposable database and checks
legacy readers, worker/open-attempt/export schemas, and guard triggers. The
latest rehearsal passed; the source-bound release manifest now records all
rollback assertions true, while qualification still remains incomplete.

`scripts/rehearse_boundary_rollback.py` now covers the missing open-attempt
path on a fresh fully migrated disposable database: it publishes through the
application, opens a learner attempt, invokes the maintenance rollback, and
checks that the attempt, graph guard, and audit event remain while diagnosis
and graph imports return 503. The rehearsal passed and is recorded in
`rollback-rehearsal.json`; the release manifest must be regenerated from the
current source inventory before using that result.

That paragraph records the earlier checkpoint through migration 048. The
current checkpoint supersedes it with the final 049–050 rehearsal records
described below.

The projection worker now fences late leases against newer source revisions.
When an older outbox row is replayed after a correction, its full replay uses
the current source watermark and preserves the newer projection target instead
of regressing it. The fail-first regression
`projection-order-fail-first-product.xml` caught the target moving from 2 to 1;
`projection-order-fixed.xml` passes after the watermark fence.

Feature 008 continuation — reviewed crosswalk and queued book graph intake
(2026-09-17)

Migration `049_boundary_taxonomy_crosswalk.sql` adds a tenant-scoped,
owner-reviewed `curriculum_taxonomy_crosswalks` catalog. Source namespace and
identifier revisions are explicit; activation retires the previous active row,
retirement preserves the target history, and a retired target never resolves as
active. The API and audit CLI expose the lifecycle without changing the
criterion-level mapping contract.

Migration `050_boundary_book_graph_imports.sql` adds source-located,
versioned book graph proposals and preserves every pre-existing durable job kind
when admitting `LIBRARY_GRAPH`. Only accepted, high-confidence learning
prerequisites reach the active DAG; equation associations and uncertain edges
remain review records. `/api/v1/curriculum-graph/proposals/queue` dispatches a
proposal through the leased library worker, and job/import readback proves the
worker retry path leaves no partial import. Crosswalk, graph, migration, and
rollback focused checks pass; whole-pack qualification remains incomplete until
the required native child, browser, and deployment receipts are present.

Migration `051_boundary_book_graph_validation.sql` adds the durable
`validation_report` array to staged imports. Queued workers now retain a closed
SCC report as `FAILED_VALIDATION`, finish the durable job as `BLOCKED` with
`CURRICULUM_CYCLE_DETECTED`, and leave active prerequisite edges and graph
revision unchanged. Synchronous authoring remains fail-closed with the existing
422 cycle response. The current local migration, rollback, and worker-restart
rehearsals pass through 051; release qualification is still intentionally
disabled because the 173-child native receipt set is incomplete.

### Feature 008 continuation — current boundary hardening (2026-09-17)

The source-bound inventory now excludes generated cache/build trees (`.mypy_cache`,
`.pytest_cache`, `.ruff_cache`, `__pycache__`, and related output directories),
so release hashes cover authored source and configuration only. Book-graph
staging uses the same tenant scope probe as the other concept authoring paths:
foreign-tenant identifiers return `FORBIDDEN`, while unknown local identifiers
return the existing 422 endpoint error before any import row is written.

Rubric validation now rejects unsupported item types explicitly. The generic
assignment snapshot supplies stable `true`/`false` choice IDs for a TRUE_FALSE
criterion that intentionally has no authored MCQ choices, and the domain
scorer accepts that boolean contract case-insensitively. Focused evidence
`truefalse-scope-release.xml` (18 passed), `boundary-current-rerun.xml`
(59 passed), changed-source Ruff, and compile checks all pass. Qualification
was rerun against the refreshed manifest and remains fail-closed: the current
run still lacks the complete 22-obligation/173-child native receipt set and
therefore the rollout decision remains `DISABLED`.

The TRUE_FALSE boundary now also requires a case-insensitive `true`/`false`
target at authoring time (`RUBRIC_TARGET`). The real generic assignment path
was exercised end to end: publication returned the synthesized boolean choices,
the learner submitted `true`, and the worker scored the frozen rubric. The
focused contract suite and book-graph scope regression pass. A full repository
snapshot taken just before these final focused additions completed with 1,228
passed and three existing dependency warnings; the current boundary/instruction
suite then completed with 60 passed and the contract suite with 19 passed. This
evidence does not replace the missing obligation receipts or change the
fail-closed rollout decision.

Feature 008 continuation — integrated criterion routing and assignment scope
(2026-09-17)

The integrated KHTN path now treats `questions.concept_id` as navigation metadata
when a frozen rubric contains reviewed criterion mappings. The generic mastery
worker skips the synthetic primary-concept row in that case, while diagnosis
continues to consume the active `criterion_concept_observations` rows. Variant
watermarks and learner assignment now read the same criterion evidence window,
so mapped-domain evidence remains actionable without introducing a
`question_concepts` join table. A fail-first mutation that disabled this guard
produced the forbidden primary mastery row; the corrected regression passes.

The generic assignment status route now checks the requested question against
the already-authorized assignment inventory and returns `404` for an outside
question. This closes a status-probing edge without changing the readable
post-deadline polling behavior needed by the learner surface. The current
boundary/instruction integration suite is 61 passed and the contract suite is
19 passed; source Ruff and compile checks pass. The refreshed source-bound
manifest matches the current 585-file inventory. Qualification still exits 1
and the rollout decision remains `DISABLED` because the complete 22-obligation,
173-child native receipt set is not present.

The fresh repository-wide run after this change completed 1,230 tests with one
`J1_keyboard` accessibility timeout in the batched data-usability harness. An
isolated rerun of that exact child passed; the intermittent harness result stays
recorded as a limitation rather than being treated as a product regression.

Feature 008 continuation — grounded scoring boundary (2026-09-17)

Numeric criterion evidence now starts at the reviewed quantity label and ends at
the containing sentence, so a sibling criterion cannot be cited as numeric
evidence. Worked-example rejection runs before that trimming so the control
remains review-needed. The teacher review card states explicitly when a
proposed error tag has no grounded quote instead of implying one. OB-010 now has
a seven-child parametrized integration evaluator: missing evidence is rejected,
partial and zero scores retain bounded quotes and supported tags, the Unicode
anchor maps through the shipped worker/readback path, and the correct chemistry
control remains 1/1. Fresh evidence is in
`evidence/codex-boundary-008-20260917/ob010-grounded-current.xml` (18 passed),
`boundary-grounded-routing-current.xml` (79 passed), and
`grounded-adjacent-current.xml` (21 passed). The qualification checker still
returns unqualified because the remaining obligation/child receipts are not
present; rollout remains disabled.

The OB-010 real consumer path is now also exercised in a disposable browser
run. `scripts/rehearse_boundary_ob010_browser.py` creates wrong and correct
submissions through the application routes, scores them with the shipped
worker, opens `teacher_review.html`, records the `UNAVAILABLE` evidence action,
and verifies the follow-up review queue renders `Chưa có trích dẫn minh chứng;
cần giáo viên xem xét.` without fabricating a citation. The receipt and
screenshot are under `evidence/codex-boundary-008-20260917/OB-010-native/`,
with the exact request trace and control row in `OB-010.json`. This closes
T033 for OB-010 only; the feature pack remains fail-closed.

Feature 008 continuation — unknown-state and evaluator closure (2026-09-18)

OB-002 now has a current source-bound receipt. Its PostgreSQL evaluator covers
missing and explicit-null evidence, a reviewed three-source control that
becomes a teacher-review candidate without `confirmed_gap`, and an idempotent
replay. The shipped instructional planner was exercised in a browser with the
same synthetic tenant: the rendered path says `Chưa có bằng chứng`, does not
invent `0%`, records the learning-path `GET 200`, and retains only the expected
session/CSP console messages. The screenshot and request trace are in
`evidence/codex-boundary-008-20260917/OB-002-native/` and T007–T009 are checked
in `tasks.md`.

The planned evaluator entrypoints for OB-001 and OB-007 are now present and
green. OB-001 covers integrated criterion routing, unmapped/unknown taxonomy
labels, same-concept aggregation, replay, and mapping save/reload; OB-007
covers the one-character choice round trip, invalid choices, missing answer
keys, replay, and a free-response sibling. Their per-child PostgreSQL results
are emitted under the run evidence, while their native browser tasks remain
open until a fresh current-manifest browser rehearsal is available. The
current source-bound inventory is 586 authored files; qualification still
fails closed because the other obligation receipts and all 173 child proofs
are not yet present.

Feature 008 continuation — MCQ consumer receipt (2026-09-18)

OB-007 now has a current source-bound receipt. The real `student_exam.html`
flow renders ordered `A`/`B` choices while withholding the answer key, saves
the selected `A`, submits it with a `201`, and receives a queued status. The
shipped scoring worker then scores the frozen submission; a fresh browser load
reads `Đã chấm`, `Điểm: 1/1`, and `Trích dẫn: A`. The browser receipt records
the request trace, expected session/CSP/variant console messages, and a
screenshot under `evidence/codex-boundary-008-20260917/OB-007-native/`.

The focused OB-007 evaluator passes all seven children, including invalid
choice rejection, absent answer-key handling, idempotent replay, and the
free-response sibling. T022–T024 are checked in `tasks.md`. The current
source-bound inventory is 587 authored files; qualification still exits 1 and
rollout remains disabled because the other obligation receipts and full
173-child native proof set are not present.

Feature 008 continuation — integrated mapping consumer receipt (2026-09-18)

OB-001 now has a current source-bound receipt. The real `question_studio.html`
flow loads an integrated question with chemistry and pressure criterion mappings,
creates version 2 through the authoring form, reloads the editor, and reads the
persisted v2 through the authenticated API. Both mapped selectors and mapping
version 1 remain visible after reload; the browser trace records the PUT 200
and follow-up GET 200, with the screenshot under
`evidence/codex-boundary-008-20260917/OB-001-native/`.

The focused OB-001 evaluator passes all six children, including the
navigation-only primary concept guard, same-concept aggregation, unmapped-label
control, replay, and mapping save/reload. T004–T006 are checked in `tasks.md`.
The current source-bound inventory is 588 authored files; qualification remains
fail-closed for the other obligations and rollout stays disabled.

### OB-003 correction conservation continuation (2026-09-18)

OB-003 now has the six-child evaluator declared in
`tests/integration/test_boundary_008.py::test_ob003`. The focused run is
`evidence/codex-boundary-008-20260917/ob003-integration-current.log` (10 passed,
including the existing correction checks). It rejects unallocated total edits
with `CRITERION_ALLOCATION_REQUIRED`, preserves a quarter point as 25/100
ticks, fences stale revisions, and verifies that SQL state agrees with
canonical event replay. The pre-fix `fail-first-authority.log` remains attached
to the source-bound receipt.

`scripts/rehearse_boundary_ob003_browser.py` uses the shipped worker and the
real `teacher_review.html` form to correct two one-point criteria to `[1, 0]`.
The native trace records `POST /evaluations/{id}/correct` 200, a follow-up
queue read, and authenticated submission/queue readback at effective revision
2. The rendered teacher-confirmed state and screenshot are under
`evidence/codex-boundary-008-20260917/OB-003-native/`. T010–T012 are checked;
the whole Feature 008 qualification and rollout gate remain fail-closed while
the other obligations are unfinished.

### OB-004 projection dispatch and OB-005 feedback export continuation (2026-09-18)

OB-004 now has a seven-child evaluator covering stale retraction admission,
normal confirmation, replay, expired leases, commit-before-ack retry, late old
revisions and the real retraction API. Each child runs the shipped worker and
records the projection watermark/readback; T013–T015 are checked. The
projection-order fail-first receipt remains attached to the current OB-004
source-bound evidence.

OB-005 now has a ten-child evaluator plus the existing four-format regression.
The real durable `FEEDBACK_EXPORT` worker renders CSV, XLSX, PDF and DOCX,
revalidates pinned revisions before publish, and denies stale or revoked
downloads. The focused run has fourteen passes. Current native evidence binds
each child to a worker trace and parsed artifact; PDF render pixels cover the
visible output, while the correction-during-render hook and revocation cases
prove the race and authorization fences. T016–T018 are checked; qualification
and rollout remain fail-closed for the unfinished obligations.

### OB-006 variant authorization continuation (2026-09-18)

OB-006 now has a ten-child evaluator covering unselected same-class learners,
selected learners, replay, generic assignment list/detail, draft, submission,
polling, delivery readback and a foreign tenant. The fail-first `membership.log`
caught a missing durable projection prerequisite before selected-variant
admission; `selected_assignment` now runs the shipped projection worker before
creating the variant assignment. Generic routes then enforce assigned learner
membership at every boundary.

The focused evaluator passes 13 tests including the existing membership
regression, and the native data-correctness rehearsal passes both teacher
membership and student delivery flows. `OB-006.json` binds each child to API
results, browser request/console/database traces and rendered screenshots.
T019–T021 are checked. The full boundary file passes 112 tests with one known
dependency warning; qualification and rollout remain fail-closed while the
other obligations and complete native child set are unfinished.

### OB-008 assignment immutability continuation (2026-09-18)

OB-008 now has a seven-child evaluator covering question edits, rubric edits,
replay, publication/edit ordering, new-publication controls and unrecoverable
legacy snapshots. The pre-fix `fail-first-assessments.log` records the mutable
publication regression. The current path freezes question and rubric snapshots
under authoring locks, rejects direct snapshot tampering with the database
publication trigger, and requires a new publication when legacy lineage is
unrecoverable.

The focused evaluator passes seven children. The native `student_exam.html`
rehearsal reads the old frozen prompt before and after an API edit, then reads
the new prompt from a new publication; request traces and both screenshots are
under `evidence/codex-boundary-008-20260917/OB-008-native/`. T025–T027 are
checked. Qualification and rollout remain fail-closed while the other
obligations and complete native child set are unfinished.

### OB-011 human regrade admission continuation (2026-09-18)

OB-011 now has a six-child evaluator covering fallback exclusion, unchanged
fallback approval, idempotent full replacement, complete criterion regrade and
incomplete replacement. The fail-first `fail-first-fallback.log` records the
pre-fix path where fallback could not be admitted through a full reviewed
replacement. The current admission predicate keeps `scoring_source=FALLBACK`
immutable, requires `human_regraded` across every criterion, and is shared by
mastery and class aggregate consumers.

The focused run is `ob011-integration-current.log` (8 passed including the
existing fallback regression). Each child records direct PostgreSQL evaluation,
event and projection readback under `evidence/codex-boundary-008-20260917/OB-011-native/`.
T034–T036 are checked; qualification and rollout remain fail-closed while the
remaining obligations are unfinished.

### OB-012 recovery and comparability continuation (2026-09-18)

OB-012 now has a seven-child evaluator for recovery, mixed windows, replay,
incomparable evidence, revoked evidence and equal-timestamp ordering. The
shared `recent-comparable-v1` reducer is exercised through diagnosis and the
assessment-variant consumer; five consecutive full successes produce
`RECOVERED` with `CONTINUE_LEARNING`, while controls remain candidate,
conflicted or unknown as their evidence supports. The revoked-source child
uses the public revoke API and the shipped projection worker, and every child
records its database/API readback under
`evidence/codex-boundary-008-20260917/OB-012-native/`.

The focused run is `ob012-integration-current.log` (7 passed), with product
Ruff and compile checks recorded beside it. `OB-012.json` binds all seven
children to those logs and the current source manifest. T037–T039 are checked;
qualification and rollout remain fail-closed for the remaining obligations.

### OB-013 candidate lifecycle continuation (2026-09-18)

OB-013 now covers six children for stale selection, active control, read
replay, revocation before display, revocation after display and the serialized
revoke/apply race. The API evaluator proves old candidate revisions become
`STALE` and selection returns `CANDIDATE_STALE`, while an unrelated active
candidate remains selectable. `rehearse_boundary_ob013_browser.py` performs
the same candidate read before and after source revocation on
`instructional_planner.html`, captures the planner reload, request trace,
console filtering and screenshot.

The focused run is `ob013-integration-current.log` (6 passed), and the native
browser receipt is under
`evidence/codex-boundary-008-20260917/OB-013-native/`. `OB-013.json` binds all
six children and the browser proof to the manifest. T040–T042 are checked;
qualification and rollout remain fail-closed for unfinished obligations.

### OB-014 assignment availability continuation (2026-09-18)

OB-014 now covers eleven children for server-clock pre-start fencing, inclusive
start, exclusive deadline, frozen attempt duration, no-deadline replay,
assignment-end truncation, repeated start, and accepted idempotency retry after
expiry. The evaluator checks detail, draft and final submission responses, and
records the effective attempt deadline directly from the isolated database.
`rehearse_boundary_ob014_browser.py` drives the shipped `student_exam.html`
surface: before start it observes `ASSIGNMENT_NOT_STARTED` with no question
rendered, after opening it reads the rendered question and timer, then
browser-originated draft and submit calls return `ASSIGNMENT_EXPIRED`; an exact
accepted payload replays successfully after expiry.

The focused run is `ob014-integration-current.log` (11 passed). Native browser
JSON, request trace, console capture and screenshot live under
`evidence/codex-boundary-008-20260917/OB-014-native/`, and `OB-014.json` binds
all eleven children to the current source manifest. T043–T045 are checked;
the release decision remains `DISABLED` until every later obligation has fresh
native evidence.

### OB-015 database DAG invariant continuation (2026-09-18)

OB-015 now covers ten PostgreSQL children for self, two-node and long cycles,
updates, multirow atomicity, tenant scope, replay and a valid diamond. The
tenant-bound trigger rejects `CURRICULUM_CYCLE_DETECTED` with SQLSTATE 23514;
the focused run is `ob015-integration-current.log` (11 passed, including the
existing graph regression). Per-child database readbacks and JUnit XML are
under `OB-015-native/`, with a current fail-first record for the legacy direct
write path.

### OB-016 concurrent graph mutation continuation (2026-09-18)

OB-016 exercises serializable opposite-edge writers, three-way contention,
concurrent updates, weaker isolation rejection, retry exhaustion and disjoint
tenant controls. The focused run is `ob016-integration-current.log` (12
passed); all ten child records and the current fail-first concurrency log are
under `OB-016-native/` and bound to the release receipt.

### OB-017 whole-batch graph validation continuation (2026-09-18)

OB-017 validates staged book graphs through the queued worker, including closed
SCC reports, missing references, merge-created cycles, long chains, batch
atomicity, replay and direction adaptation. The focused run is
`ob017-integration-current.log` (17 passed), with API/worker child readbacks
under `OB-017-native/`; no graph revision changes on rejected imports.

### OB-018 equation association separation continuation (2026-09-18)

OB-018 verifies quantity-kind and unit compatibility for reciprocal equations,
keeps equation participation separate from prerequisite traversal, and checks
diagnostic exclusion plus an explicit temporal-edge control. The focused run is
`ob018-integration-current.log` (7 passed), with six database/API child
records under `OB-018-native/`.

### OB-019 graph migration and quarantine continuation (2026-09-18)

OB-019 audits a legacy cycle, preserves its source IDs and audit record,
supports read-only recovery rehearsal, requires reviewed repair, and keeps the
graph write fence active. The focused run is `ob019-integration-current.log`
(10 passed), with migration/database readbacks under `OB-019-native/` and a
current fail-first quarantine record.

### OB-020 revision and consumer closure continuation (2026-09-18)

OB-020 compares authority revisions and projection watermarks across teacher,
learner, diagnostic, aggregate and export consumers, and exercises 101-row
pagination plus a context switch. The focused run is
`ob020-integration-current.log` (10 passed); the native teacher review and CSV
export rehearsal passes on the shipped pages, with browser traces, screenshot,
worker records and parsed CSV under `OB-020-native/`.

### OB-021 scope and input resilience continuation (2026-09-18)

OB-021 rejects foreign, unknown, injection-shaped and over-limit graph inputs
without partial writes while retaining the allowed-size control. The focused
run is `ob021-integration-current.log` (8 passed). The native curriculum page
rehearsal records a 422 `GRAPH_ENDPOINT_INVALID`, rendered graph data, request
trace, console filter and screenshot under `OB-021-native/`.

### OB-022 release evidence and safe rollout continuation (2026-09-18)

OB-022 verifies fail-closed qualification for missing children, stale hashes
and mock-only browser evidence, then checks migration head and rollback
preservation for pending workers and an open learner attempt. The focused run
is `ob022-integration-current.log` (9 passed), with migration/database
readbacks under `OB-022-native/`. The source-bound qualifier now passes all 22
obligations and 173 children in `LOCAL_SYNTHETIC`; no tenant activation is
performed from this local run.

### Feature009 W0 partial implementation (2026-09-19)

User requested implementation of the full009 plan and system review. Added
`upgrade-inventory` mode to existing comparison CLI and native synthetic CLI
checks;35 focused + inherited scoring/custody tests passed in
`evidence/codex-ai-upgrade-20260919T072903Z/protocol-tests-final.log`. This is
mechanical inventory only, not model quality or authenticated holdout custody.
All54 tasks remain unchecked; full W0–W6 objective remains active. Read
`specs/009-evidence-grounded-ai-upgrade/implementation-status.md` for limits and
next actions. No provider calls, serving enablement or deployment performed.

### Feature009 W1 domain core (2026-09-19)

Added strict proposal union, versioned criterion routing, exact ordinal/hybrid
composition and isolated semantic callback in domain/scoring_proposals.py.
80 domain/legacy scoring tests passed; source-bound evidence under
`evidence/codex-ai-proposal-core-20260919T073626Z/`. This is not wired to
authoring/persistence/worker. All54 tasks remain open. Continue by binding
the new contract to scoped immutable packets and durable attempt/proposal
records, then enable explicit published new kinds with API/worker/browser
proof. Do not reinterpret legacy weighted components or expose null as zero.
Ready-stage parity still rejects the draft; keep full goal active.

### Feature009 W1 packet/attempt repository (2026-09-19)

Migration052 and application/scoring_packets.py added immutable scoped frozen
packets and two-phase attempt receipts. Native HTTP-created submissions plus
real disposable PostgreSQL checks verify identity/replay/scope/revocation/stale
answer/older-rubric controls.46 focused tests passed; evidence `evidence/codex-ai-packets-20260919T074509Z`.
No live database migration or external calls. Worker/gateway integration and
public v2 interfaces remain next; all54 task-level obligations still open.

Packet admission follow-up: two-attempt cap serialized per packet (unknown
responses count),120-second admission deadline and30-second timeout ceiling.
48 focused tests passed in evidence/codex-ai-packets-20260919T074509Z/budget-final.log.
Still needs job-level budget/transport wiring; no live provider or throughput claim.

Feature009 gateway increment: scoring_gateway.py assembles frozen custom-protocol
requests, commits attempts before HTTP, records refusal/timeout/format usage.
Protocol-double + DB tests in gateway-current.log under the packet run. New
semantic rubric test data requires explicit DB fixture seeding; authoring/worker
still not connected. Do not mistake transport SUCCESS for semantic validation.

Feature009 stored validation: migration053 + scoring_validation.py add
immutable response/packet/version-bound criterion composition. Persisted replay
creates no extra attempt or grade. Exact numeric sibling survives invalid
semantic output. Evidence evidence/codex-ai-validation-20260919T075731Z. Authoring and worker
wiring still pending; no full task closure.

Feature009 worker increment: migration054 + application/scoring_worker.py
connect existing jobs to gateway and stored validation, with actor/packet job
uniqueness, lease/current-scope/deadline rechecks and replay without a new call.
Cancellation retains usage without publishing. Explicit --proposal-scoring CLI
option added; no live daemon/deployment changed. Evidence evidence/codex-ai-worker-20260919T080130Z.
Next: published new-kind authoring and public v2 command/read flow, provider
qualification and browser review. Full goal remains incomplete.

Feature009 v2 run API: scoring_proposals.py adds feature-flagged POST/GET
proposal runs with scope checks before cached-command replay and redacted
nullable-tick readback. Real DB + HTTP-double test includes worker and revoked
access. New-kind authoring/browser still pending. Evidence evidence/codex-ai-run-api-20260919T080453Z.

Feature009 domain authoring increment: explicit v3 semantic/hybrid policy validation and legacy-dispatch rejection.83 focused unit tests; evidence/codex-ai-authoring-20260919T080907Z. HTTP questions schema and browser still need new-kind support; do not claim authored roundtrip yet.

Feature009 authoring API increment: typed semantic levels/components accepted behind the default-off proposal flag. Migration055 preserves top-level proposal_policy; response and submission snapshots retain scale/maximum/credit allocation. HTTP create→assignment→submit roundtrip plus legacy regression:10 tests, final typed-schema roundtrip1 test. Evidence evidence/codex-ai-authoring-api-20260919T081140Z. Browser controls and legacy-submission scheduling remain incomplete; no full task closure.

Authored API loop now uses HTTP create→assignment→submit→v2 proposal→worker→read, with no substituted rubric snapshot. It exposed legacy outbox zero-fallback projection for v3; legacy worker now settles that outbox as PROPOSAL_REQUIRED without creating an evaluation and leaves submission SCORING_DELAYED for explicit proposal/manual handling.8 integration/regression tests passed. Evidence evidence/codex-ai-authored-loop-20260919T081339Z. Automatic proposal enqueue, learner status and browser experience remain incomplete; no full closure.


Feature009 automatic proposal scheduling: legacy outbox now atomically freezes/enqueues
new-kind submissions using the assignment author's current scope when proposal/model
configuration is enabled. Shared admission keeps manual and automatic commands on
the same packet/job. Disabled configuration remains PROPOSAL_REQUIRED; revoked
access and unsupported protocol enqueue nothing; injected interruption rolls back
packet/job and retries the outbox. No grade or provider attempt at enqueue.
17 integration/legacy-model checks and5 saved scheduling readbacks; evidence
`evidence/codex-ai-auto-schedule-20260919T081708Z`. Browser authoring/review, learner states, provider qualification and
remaining W0–W6 work are open. All54 task-level obligations remain unchecked.


Feature009 studio ordinal authoring increment: semantic level controls and shared-evidence policy now create/edit published criteria; browser readback confirmed version2, ticks0/200 and omission/support conditions; invalid level maximum rejected without a new version. Evidence `evidence/codex-ai-studio-20260919T082206Z`. Five API/page/domain checks. Component-policy preservation was added after browser capture and still needs browser replay. Hybrid component creation, exact-policy editors, mapped repeatable browser evaluator and teacher review remain open. No full obligation closed.


Feature009 hybrid studio increment: component editor plus exact target/numeric unit/tolerance controls, API component unit_dimension, and stale policy cleanup. Repeatable native browser evaluator scripts/rehearse_ai_upgrade_studio.py creates and edits semantic+numeric100/100 ticks, checks reopened fields, rejects a150/200 sum without advancing version2.43 focused regression tests. Evidence evidence/codex-ai-hybrid-studio-20260919. Pre-edit browser fail-first was not captured; full obligation remains open. Next: teacher proposal review and publication integration, worker validation of authored hybrid inputs, mobile and mixed sibling routing proof.


Feature009 authored hybrid worker proof: new test_ai_upgrade_routing.py authors via HTTP, submits, schedules from the legacy outbox, runs real proposal worker with protocol double and checks v2 readback. It reproduced API-null tolerances and first-sentence-only numeric selection escapes. Execution copy now removes null tolerances; unbound numeric evaluator selects only a unique numeric sentence and rejects multiple numeric sentences/examples. Correct20g gives200 ticks; wrong21g gives100; ambiguous/example givesnull.44 focused/inherited tests; evidence evidence/codex-ai-hybrid-routing-20260919. Full AI-002 still needs mixed sibling/manual browser-worker coverage; teacher review/publication and all later waves remain open.


Feature009 teacher proposal read increment: class-scoped paginated list plus frozen answer/criterion-name detail feed a separate teacher draft queue. Null scores stay unscored, criterion evidence and semantic-unverified wording shown; class-switch generation fence clears stale cards. Native browser evaluator scripts/rehearse_ai_proposal_review.py covers HTTP-authored manual+semantic submission, actual worker/protocol double, keyboard open, readback500/null, screenshot and class transition.6 API/worker/page checks. Evidence evidence/codex-ai-proposal-review-20260919. Teacher decision/publication, student approved projections, revision-specific explanation and remaining W2–W6 are still open.


Feature009 initial teacher decision publication: proposal_decisions.py and POST v2 run/decision require complete explicit criterion ticks/explanations, packet hash and expected revision; existing evaluation/event/outbox publish atomically. Incomplete and stale requests reject; identical replay reuses receipt; injected post-event failure rolls everything back. Browser explicit form publishes5 and learner API reads5. Evidence evidence/codex-ai-proposal-decision-20260919. Runtime cannot FOR SHARE identity tables; those added locks were removed instead of broadening grants. Current permission checked, but concurrent identity revocation serialization remains unqualified. Proposal-vs-current-decision display, correction concurrency, high-precision tick compatibility, exports and remaining W2–W6 pending.


Feature009 current-decision readback: v2 run GET returns current teacher decision separately from immutable model composition. Teacher card labels original proposal and published score/revision distinctly; reopen after publication verifies5/revision1 while proposal total remainsnull. API and native browser evidence evidence/codex-ai-current-decision-20260919. Remaining concurrency, precision, exports and W3–W6 work stays open.


Feature009 score precision increment: native authored scale1000 teacher decision3333 ticks reproduced total_score rounding3.333→3.33 in PostgreSQL. Migration056 removes fixed scale on evaluation total/max and rubric maximum; exact integer tick fields remain authority.9 focused/inherited tests plus saved learner readback now preserve3.333. Evidence evidence/codex-ai-score-precision-20260919. Shared DB untouched; exports/browser precision and arbitrary nonterminating-scale handling remain to verify.


Feature009 CSV publication/correction proof: extended precision test executes feedback bundle API→real export worker→download→csv.DictReader, verifies3.333 points,3333 criterion ticks, evaluation identity and authority revision1. Teacher correction produces revision2 and old download409. Evidence evidence/codex-ai-export-parity-20260919. Legacy CSV awarded_ticks/tick_scale columns retain points/max semantics; integer ticks live in criterion_ticks. No production change needed; remaining formats/browser export, concurrency and W3–W6 incomplete.


Feature009 decision concurrency increment: two runtime DB transactions using the same teacher and expected_revision1 yield one revision2 and one409, exactly2 total authority events including initial decision, and stale export409. Submission advisory lock now acquired before source row shared locks to avoid an inspected lock-order hazard; no deadlock reproduction claimed. Evidence evidence/codex-ai-decision-concurrency-20260919. Distinct-teacher and identity-revocation races remain unqualified.


Feature009 immutable decision provenance: authority event criterion_decisions now preserve proposal run/packet/attempt/validator plus teacher explanation for proposal-backed decisions. Native fail-first caught missing binding; revision1 equality after correction and revision2 provenance now verified.9 tests passed; evidence evidence/codex-ai-authority-provenance-20260919. Legacy events unchanged; no backfill or full explanation/qualification closure.


Feature009 revision explanation API: GET /api/v2/evaluations/{id}/explanation?revision=N reads immutable event fields, preserves historical3333 after corrected5000, labels historical non-actionable, returns409 missing revision and403 foreign student. Own-student response excludes proposal provenance; teacher current action hint checks instruct permission. Evidence evidence/codex-ai-revision-explanation-20260919. Browser history and full lifecycle/qualification remain open; legacy events report missing explanations.
