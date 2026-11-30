# Mandatory MVC capabilities and acceptance evidence

**Scope revision:** 5 September 2026, following the user's requirement that MVC include trained AI, instructional effectiveness, vendor integration, production security, legal compliance, and measured time savings.

**User-confirmed acceptance requirement:** all six are mandatory, with corresponding evidence before MVC acceptance. Implementation and validation are separately tracked; no evidence is fabricated or represented as already collected. This document replaces the earlier model-optional, export-only, localhost-only MVC boundary. Public demonstrations still use fictional data; authorized field validation uses a separate approved environment and cohort.

## Acceptance contract

| ID | Required outcome | Minimum substantive implementation | Required acceptance record |
| --- | --- | --- | --- |
| A1 | Trained AI | A model actually trained/adapted on a rights-cleared Vietnamese educational task dataset, deployed in the normal teacher workflow | Dataset provenance and splits, reproducible training run, weight/checkpoint hash, held-out results versus baselines, deployed inference trace on an unseen case |
| A2 | Instructional effectiveness | Reviewed checks/practice and a prospective study of the complete teacher-assisted intervention workflow | Predeclared protocol, appropriate comparison, actual learner outcomes, delayed transfer/retention assessment, uncertainty and attrition analysis; positive result on the predeclared criterion |
| A3 | Vendor integration | One authorized connector to a named school-selected vendor, against its real supported test/production interface | Actual request/response and destination readback or vendor import receipt, reconciliation, replay/error tests, vendor/profile/version and school acceptance |
| A4 | Production security | Real identity, class/tenant controls, PostgreSQL, TLS, secrets/key management, audited operations and recovery on the intended deployment | Versioned control matrix, independent assessment/retest, zero unresolved critical/high findings, isolation/deletion/restore/incident exercises on the release build |
| A5 | Legal compliance for the defined use | Approved operating purpose, data lifecycle, agreements, notices/authorization, AI/content/vendor processing review and any applicable obligations | Counsel/school-reviewed applicability register, executed required documents and operational tests, dated authorization bound to product version/cohort/hosting |
| A6 | Measured time savings | Task instrumentation and paired evaluation including source preparation, review/correction, coordination and export | Actual baseline and app task times, predefined success criterion, quality/noninferiority checks, participant/task denominators and uncertainty |

These requirements are conjunctive for the expanded acceptance gate: one does not substitute for another. A pretrained API call alone does not satisfy A1's domain-training requirement. A synthetic exit ticket does not satisfy A2. An exported file that has never reached a vendor-supported interface does not satisfy A3. A security checklist, policy page, or percentage displayed in the UI is not proof of A4–A6.

Track each as `PLANNED → IMPLEMENTED → VERIFIED → ACCEPTED`, with `BLOCKED`, `INCONCLUSIVE`, or `FAILED` where applicable. Instructional effectiveness and time savings are empirical outcomes: implementation can complete even if the measured outcome fails. The final MVC acceptance gate then stays unmet while the product or study is revised; deadlines do not turn a null result into success.

### Evidence records and change control

Implement one acceptance record per A1–A6, separate from the raw application audit log. Required fields: requirement/status, accountable owner, protocol/criterion version frozen before evaluation, build/config/schema/model/content/vendor versions, environment/cohort/purpose scope, evidence artifact URI and checksum, collection date, observed result and uncertainty where applicable, limitations, verifier, acceptance approver/date, expiry/review date and superseded-record reference. Restricted study/legal/security artifacts stay in access-controlled storage; commit only sanitized manifests and permitted summaries. Examples and empty templates remain `PLANNED`.

Suggested target paths are `docs/acceptance/criteria.yaml`, `scripts/verify_acceptance.py`, `evidence/<run-id>/acceptance-manifest.json`, and restricted report references supplied through deployment configuration. The verifier checks artifact existence/hash, required fields, version/scope applicability and reviewer decisions, then returns nonzero for any missing, expired, failed or inconclusive mandatory record. It cannot automatically judge whether a study is valid or a legal obligation applies: named qualified reviewers make those decisions and the verifier checks their recorded authorization.

Technical lead assembles the dossier; ML/curriculum reviewers verify A1, an evaluation lead independent of feature authors verifies A2/A6, school/integration owners verify A3, an independent assessor and security owner verify A4, and qualified legal/school/product owners verify A5. The school sponsor and product owner accept G4 only after every verifier has closed its requirement. Assign actual names at G0; an unassigned role is not a signoff.

Material changes reopen affected records. Model/data/label changes reopen A1 and require an A2/A6 impact review; instructional content, allocation, outcome definition or core workflow changes require the evaluation lead to determine whether A2/A6 need new data. Vendor contract/permissions changes reopen A3 and affected A4/A5 controls. Identity, hosting, processing purpose or recipients reopen A4/A5. Preserve the originally evaluated build and results; do not relabel old field findings as collected on a newer build. Nonmaterial changes need a documented applicability review and focused regression evidence before the earlier report can support acceptance.

## A1 — Train useful AI for the actual teacher task

### Training objective and boundary

Train a Vietnamese educational **observation-to-concept relevance model**. Given a teacher's observation and a reviewed concept/rubric description, predict relevance to help the teacher find the right concept among the published slice. This solves capture/search effort and ambiguity. The trained model runs on the normal capture/review path and is visible through top-three suggestions with explanations/source descriptions.

Use a suitable pretrained multilingual encoder as initialization and perform actual supervised adaptation on the task. Compare a lexical/dictionary baseline, the unadapted encoder baseline, and the trained model. A cross-encoder reranker is the initial design candidate for this small concept set; benchmark CPU/GPU latency and Vietnamese quality before fixing the backbone. Sentence Transformers documents train/evaluation dataset handling and supervised cross-encoder training; the implementation must pin the selected runtime/model versions. [Official training documentation](https://www.sbert.net/docs/cross_encoder/training_overview.html).

Do not train a model to assign learner correctness, scores, ranks, traits or stable deficits. Teacher-reviewed assertions, deterministic claim compilation, and state transitions remain authoritative. The model may rank published concepts; it cannot approve evidence. The generative wording layer may remain constrained templates because A1 is satisfied by a useful trained ranking model, not by uncontrolled generation.

### Dataset and labeling

Initial collection budget: approximately **1,200 distinct observation examples**, including ordinary paraphrases, diacritics/typing variation, hard negatives between related concepts, ambiguous/multi-concept observations, and out-of-scope/no-match cases. This is a planning target, not a sample-size guarantee or an already available dataset. Author examples with qualified teachers and original/authorized material; real child records are unnecessary for initial training.

Each record includes rights/source record, author/source family, observation text, allowed concept IDs, relevance labels, ambiguity/no-match labels, rubric/content version, reviewer IDs and adjudication. Keep identity/family/health/discipline content outside the training purpose. Labels for challenge/test items are independently reviewed by two teachers; disagreements remain visible before adjudication.

Split by **author/source/scenario family before generating paraphrases or pair expansion**. Proposed allocation is 60% training, 20% development and 20% sealed test. Positive/negative concept pairs derived from one observation stay in the same split. Near-duplicate and template-family checks must prevent artificial inflation of held-out performance. Include a separate prospective challenge batch authored after the model is frozen.

Dataset expansion may use generated candidate examples only after teacher review, with source flags and a cap decided in the dataset card. Do not mix generated training material into a supposedly human-authored challenge set or treat many paraphrases as independent observations. The small corpus may need expansion if performance plateaus or confidence intervals are too wide.

### Training, evaluation and deployment

1. Freeze label/content schema, split manifest and baseline metrics. Select the backbone only after license, language coverage, deployment and hardware checks.
2. Train on relevance pairs with loss matched to the label schema; tune on development data only. Run multiple fixed seeds, track learning curves and select once under a written rule. Keep the sealed test for final evaluation. Once inspected results influence tuning, retire that test from confirmatory use and collect a fresh sealed set; preserve all failed evaluations and do not select the best repeated test result.
3. Evaluate top-one/top-three accuracy on in-scope examples, ranking quality, false suggestions on no-match cases, abstention coverage, and slices for ambiguous/short/noisy text. Report counts and confidence intervals by observation, not expanded pair count.
4. Proposed promotion criteria: top-three accuracy at least 90% on the eligible sealed set; out-of-scope false suggestion rate at most 5% under the chosen abstention policy; at least five percentage points top-one improvement over the strongest unadapted baseline, with a paired uncertainty analysis supporting a real improvement. Adjust these thresholds only before final evaluation, with a recorded product rationale.
5. Verify improvement in actual teacher mapping/correction time; retrieval metrics alone do not establish A6. If the trained model cannot outperform a strong baseline, A1 deployment/promotion is blocked pending better data/objective/model, rather than deploying a worse model to tick a box.
6. Package base-model identity/license, code and dependency versions, seed, training configuration, dataset/split hashes, evaluation report, weight/checkpoint hash and rollback record. Store artifacts in controlled private storage.
7. Deploy the trained checkpoint through a bounded inference service. Target P95 concept suggestion latency below 1.5 seconds at the declared workload; set timeout, request limits and a deterministic manual fallback. Log execution mode and actual checkpoint version per request without learner prose.
8. Demonstrate a newly entered, held-out observation reaching the deployed trained model, followed by teacher confirmation. Show real input/output and model-version provenance in the technical drawer. A prerecorded response is a separate labeled fallback and cannot close A1.

Suggested target artifacts: `ml/data_card.md`, `ml/model_card.md`, `ml/train.py`, `ml/evaluate.py`, frozen split manifests, `src/khtn/ai/concept_ranker.py`, model registry records, and model/runtime contract tests. These are new work, not existing files.

## A2 — Establish instructional effectiveness

### What is being evaluated

Primary estimand: the effect of the **teacher-controlled evidence → selected check → practice → follow-up workflow** on learners' performance on the chosen skill/transfer task, compared with the school's defined usual practice. This is a bundled workflow claim. It does not isolate the causal contribution of the trained model; that would require a separately powered model-on/model-off study.

Teacher satisfaction, successful content generation, task completion, and a synthetic before/after chart do not establish learner improvement. One learner's before/after change also does not establish that the intervention caused it.

### Prospective study work

1. Appoint an education-evaluation lead, school owner and curriculum reviewers. Freeze intended cohort, inclusion rules, learning objective, usual-practice comparator, intervention duration/intensity and prohibited uses.
2. Select a randomized design where feasible. Choose allocation unit based on delivery and contamination risk: classroom/group allocation when teachers share activities, or learner allocation only when independent delivery is credible. Randomize within relevant blocks and preserve an auditable allocation file. Do not treat learners as independent when assignment is clustered.
3. Before recruitment, calculate required sample/cluster count using a predeclared smallest meaningful effect, variance, intraclass correlation if relevant, attrition, significance and power. The earlier two-class, 80–100 learner envelope is not assumed sufficient. Recruit additional classes/schools or explicitly retain an inconclusive feasibility result.
4. Predeclare one primary outcome, preferably a curriculum-aligned delayed transfer/retention measure approximately 7–14 days after practice. Include a baseline and immediate check as secondary measures. Use alternate but reviewed equivalent forms; test familiarity must not become the apparent treatment effect.
5. Independent reviewers validate item alignment and scoring rubrics. Teachers/research assessors score learner work; the application does not auto-grade. Blind assessors to allocation where feasible and measure scoring agreement on a subsample.
6. Keep ordinary instructional access/support and comparator exposure documented. Track attendance, assistance, teacher contact time, protocol adherence, contamination, missing outcomes and adverse/unintended effects. Apply school/counsel/ethics approvals before any real learner data or intervention study.
7. Analyze under the prespecified assignment/intent-to-treat approach, with baseline adjustment and uncertainty appropriate to the allocation unit. Report attrition by arm, missing-data assumptions and sensitivity analyses. Do not exclude struggling/nonadherent students after viewing results or keep sampling until significance appears.
8. Proposed acceptance: effect estimate meets the **predeclared educationally meaningful threshold**, with uncertainty supporting a positive effect on the primary outcome and no material harm signal. The evaluation lead must specify the numeric threshold and inferential rule before enrollment. If estimates are uncertain, record A2 as INCONCLUSIVE, not effective.

The US Institute of Education Sciences' What Works Clearinghouse handbooks provide methodological references for evaluating education studies; use them to guide design rigor, not to claim WWC certification or Vietnamese regulatory approval. [Official handbook resources](https://ies.ed.gov/ncee/wwc/Handbooks).

Required artifacts: protocol/analysis plan and version/date, power rationale, approved cohort/allocation, content/rubric versions, consent/authorization references where required, de-identified analysis dataset, reproducible analysis code, complete outcome/attrition table, effect estimates/intervals, limitations and independent reviewer signoff. Keep raw learner records restricted; public demo displays approved aggregate findings and synthetic individual cases.

## A3 — Integrate with one actual vendor

### Select and secure a real interface

Select the vendor used by the design-partner school in Week 1, such as vnEdu or SMAS **only if that school/vendor supplies an authorized supported interface**. No callable vendor API, credentials or test tenant were available in the reviewed repository. The plan does not assume either vendor has a suitable public API.

Obtain named vendor/product/version, school agreement, API or supported import/export specification, data contract, authentication/scopes, sandbox or approved test account, rate limits, retry/error behavior, support contact and terms. A marketing page or a spreadsheet generated locally is insufficient. If no usable interface is available, this is an explicit A3 blocker; do not replace it silently with a mock or hidden browser bridge.

Minimum integrated journey: **read school roster/class identifiers from the vendor's supported interface, ingest one real test assessment-result flow where supported, and deliver teacher-approved progress-comment drafts through an authorized supported destination workflow**. Lock the exact supported directions at the interface review. If the vendor offers only a documented file exchange for a direction, run it through that real destination and retain its receipt/readback; label it file-based integration rather than API synchronization.

Do not promise assessment-result retrieval if the vendor does not expose item-level outcomes. A supported roster import and approved-comment delivery can close A3 for the documented interface, while the item-level CSV remains a separate input path. The school must accept this exact capability matrix.

### Connector contract

- Use an adapter translating vendor IDs/schema into internal tenant/class/student/attempt identities; never match names fuzzily without teacher/admin review.
- Store mappings by vendor connection, tenant and external ID; handle renamed students, moved classes, inactive enrollment and reused IDs with explicit version/date context.
- Store credentials encrypted in the approved secret manager. Request least-privilege scopes; do not put tokens in logs, fixtures or browser storage.
- Use an outbox for outbound records committed with the approved source revision. External calls occur outside domain locks. Record payload fingerprint, destination, attempt/status, receipt ID and readback result.
- Respect documented rate limits. Retry transient errors with bounded backoff; treat validation/auth/permission failures distinctly. If a write times out, query by idempotency/reference key before retry where supported. Where vendor idempotency/readback is absent, route ambiguous writes to manual reconciliation rather than risk duplicate official records.
- Reject stale/unapproved comments and wrong-period/class mappings. Conflicts require review; do not overwrite a newer vendor record silently. Official signing/submission occurs only where explicitly authorized and within the documented integration scope.
- Exercise expired credentials, partial batch rejection, malformed IDs, duplicate webhook/event, rate limit, timeout after remote commit, changed schema and vendor outage. Reconcile included/failed/pending rows and destination state.

Acceptance uses the actual vendor environment and supported interface with synthetic authorized test records first. Capture sanitized requests/responses, destination UI/readback, exact identifiers/counts, profile/version, audit and school/vendor acceptance. Sandbox verification is described as sandbox integration; production connection needs its own acceptance before claiming live synchronization.

## A4 — Verify production security on the intended environment

Use the production-shaped stack during MVC development and acceptance: FastAPI, PostgreSQL with migrations and scoped constraints/RLS, real OIDC-compatible identity, MFA for privileged access, TLS, private storage, managed secrets/keys, hardened deployment and audit. Local SQLite and fictional role switching remain developer fixtures only.

Threat-model at least tenant/class disclosure, impersonation, school/vendor credential theft, poisoned uploads/model prompts, unsupported learner claims, unauthorized report publication, compromised support access, data restoration after deletion and dependency compromise.

Adopt a pinned OWASP ASVS control baseline, with applicability and evidence recorded per requirement. ASVS 5.0.0 is listed as the stable release on the official project page checked for this revision. Target applicable Level 2 requirements and add risk-specific controls; a checklist is not a certification. [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/).

Required implementation and verification:

- Real session lifecycle, logout/revocation, CSRF/origin policy, scoped authorization and two-tenant/class negatives on UI/API/jobs/exports/vendor callbacks.
- Non-owner/non-BYPASSRLS runtime DB role; transaction-local scope; connection-pool reuse tests; least-privilege migrations and support roles.
- Private objects/signed expiry, upload expansion/type/size limits, encrypted storage/backups, KMS ownership, rotation/recovery and credentials separated by environment.
- Locked dependencies, vulnerability/SBOM review, secret scanning, build provenance, signed/versioned release artifacts where supported, no debug/source/data serving.
- Content-free logs/metrics, purpose-bound append-only audit permissions, alerting, incident ownership, access-review procedures and tenant-safe operator tooling.
- Backup restore on the actual stack, deletion/revocation propagation including restored backups, vendor-token revocation, worker crash/retry, and load/resource-exhaustion checks.
- Independent security assessment of the deployed release candidate; remediation and retest. Zero unresolved critical/high findings at acceptance; no waiver for a known tenant boundary, child-data disclosure, credential or unauthorized publication defect.

Record exact build/config/schema/region/dependency versions, test scope, assessor, unresolved lower-severity findings and decisions. Reopen security acceptance after material identity/data-flow/integration/model-serving changes. “Production security” means the defined controls were verified for this deployment, not that the product is invulnerable.

## A5 — Operational legal compliance for the defined use

Assign a qualified Vietnamese privacy/legal adviser and accountable school/product owners at inception. Their applicability assessment must cover the actual trained model, learner-specific outputs, research/measurement activities, vendor connection, storage, telemetry and intended recipients. Training, testing, school use and research may have distinct purposes and authorizations; permission for one is not presumed to authorize another.

Create an obligation register with: authoritative current source, provision, applicability rationale, required action/control, responsible party, evidence reference, due/effective/expiry date and reviewer. Validate current privacy, education-data/record, AI, child-data, copyright/content licensing, research/ethics and contractual/vendor requirements as applicable. Do not repeat the source plan's legal interpretations without checking current text and the exact use case.

The official listing identifies Decree 142/2026/NĐ-CP as an implementing decree for the AI Law, effective 1 May 2026. This metadata is a starting reference, not a legal classification of this application. [Official decree record](https://vanban.chinhphu.vn/?docid=218029&orggroupid=2&pageid=27160).

Deliver required agreements and operational controls: controller/processor responsibilities, data inventory/purpose/recipients, lawful-basis and notice/consent process where applicable, AI classification and resulting conformity/other duties, processing/transfer assessments and filings if required, subprocessors, training/content rights, retention/deletion, access/correction/objection/withdrawal handling, incident process, school/vendor permissions and research approvals where required. These are counsel-reviewed applicability questions, not a blanket assertion that every listed document is legally mandatory in every deployment.

Implement a versioned authorization gate in the application: deployment, functions/model version, cohort, allowed purposes, recipients/vendors, dates and evidence references. Backend rejects disallowed processing, expired approval and unauthorized data paths; a static badge cannot enforce this. Changing purpose, model behavior, vendor route or hosting triggers the responsible review and may suspend the affected operation.

Acceptance requires completed applicable obligations, required executed documents and filings/approvals, operational tests of the approved procedures, and dated school/legal/product release authorization for the named use. Counsel's assessment and compliance evidence must disclose scope and residual questions; do not call a policy template or generic legal disclaimer compliance. The current request authorizes planning, not contract execution, external filings or real child-data collection.

## A6 — Demonstrate net time savings with equivalent quality

Retain the paired, counterbalanced task protocol in document 02, and make it an acceptance requirement. Recruit an initial 8–12 teachers where feasible, covering the relevant KHTN/Math/reporting workflows; the evaluation lead sets the final sample based on observed within-teacher variability and desired precision. Five-teacher usability testing is an earlier formative stage.

Measure complete matched tasks: source preparation/outcome-code mapping, import correction, finding the class group, colleague clarification, activity preparation, evidence review, comment drafting/editing and export/vendor reconciliation. Separate one-time onboarding from recurring work, but include and report it. Separate active labor from waiting/elapsed time and hidden researcher assistance. Record failed/abandoned attempts, corrections, exception handling and coordination effort.

Primary proposed gate: at least **30% reduction in paired median recurring comment-preparation time**, with a prespecified paired uncertainty analysis supporting improvement and no unacceptable loss of comment correctness/usefulness. Also require positive net recurring labor savings across the agreed end-to-end C1–C6 task bundle, including preparation and integration cleanup, under a prespecified paired analysis. A faster comment step cannot close A6 when total work increases or the net result is inconclusive. Freeze task weights/frequency, quality criteria and allowable degradation before sessions; critical unsupported claims are never acceptable tradeoffs.

Use matched unfamiliar cases and counterbalanced task order. Blind teacher/subject reviewers to tool/manual origin where feasible. Preserve raw paired times and task IDs, report participant/task denominators and variation, and use teacher-level clustering for uncertainty when multiple tasks come from one teacher. Record measured ranges and the specific workflow; avoid extrapolating annual savings from a brief scripted demo without usage-frequency evidence.

Acceptance report includes baseline/app task definitions, data and analysis code, preparation/rework included, quality results, uncertainty, onboarding costs, limitations and reviewer signoff. Demo KPI displays the actual approved report/version and sample; there is no default success percentage.

## Build and validation gates

| Gate | Can proceed when | Does not authorize |
| --- | --- | --- |
| G0: scope/contracts | Named school/vendor owners; data/content rights plan; training and study protocols; production architecture | Real learner data or vendor writes |
| G1: synthetic integrated build | Core correctness plus deployed trained AI, production controls and authorized vendor sandbox flow pass technical tests | Live-school processing or effectiveness claims |
| G2: live study authorization | Applicable legal/security/vendor/school/ethics requirements satisfied for exact deployment/cohort/purposes | New purposes, training reuse or expanded cohort |
| G3: outcome validation | Actual A2 and A6 measurements meet prespecified criteria with quality review | Broad nationwide/general-population effectiveness claims |
| G4: MVC acceptance | A1–A6 evidence complete and current; integrated demo and technical regressions pass | Automatic future-version or new-vendor approval |

Public demo uses synthetic individual records, a real authorized vendor test environment, the deployed trained model, and approved aggregate outcome/security/compliance summaries. Prepared synthetic learner responses remain labeled; they explain workflow rather than serve as evidence of effectiveness.

## Additional delivery packages and estimate

These are incremental to T00–T17's **58–82 technical implementation days**. T18–T29 cover training/integration/production/field-evaluation work absent from that estimate. Existing application extraction work is retained, but SQLite-only and fictional-auth acceptance is replaced, not rebuilt twice. Estimates include software/data/ML engineering effort; teacher labeling, study recruitment/delivery, independent assessment, legal/vendor review and infrastructure charges are additional.

| Task | Scope / primary owner | Dependencies | Technical days | Acceptance |
| --- | --- | --- | --- | --- |
| T18 | Dataset rights, labeling pipeline, splits and training baseline / ML + curriculum | T01, T07; approved training purpose | 8–12 | Auditable dataset, independent challenge labels, no leakage |
| T19 | Supervised training, sealed evaluation and model card / ML | T18 | 8–12 | A1 quality/baseline gates and reproducible checkpoint |
| T20 | Deployed inference, registry, observability and rollback / ML + platform | T19, T23; T06 review contract | 5–8 | Real unseen inference in teacher flow; tested fallback |
| T21 | Vendor access/specification and contract mapping / integration engineer + school | T01; authorized vendor discussions/access | 3–5 | Named interface, capability matrix, credentials/test account, error/replay contract |
| T22 | Connector, outbox/reconciliation and vendor acceptance / integration engineer | T21, T04, T14, T23, applicable T25 authorization | 10–15 | Actual destination readback and negative/retry tests |
| T23 | Production PostgreSQL/identity/infra/key/storage controls / platform + backend | T02, T03; approved deployment design | 12–18 | Real identity/scope and production-shaped runtime verified |
| T24 | Security exercises, independent assessment support/remediation / security + backend | T20, T22, T23, T25 control design | 8–12 | A4 controls and external retest complete |
| T25 | Compliance register, backend gate and operational workflows / legal owner + backend | G0 purpose/data-flow design; school/legal decisions | 5–8 | A5 applicable obligations and live gate enforced |
| T26 | Study protocol/power, measurement and allocation tooling / evaluation lead + data engineer | T01, T07; legal/ethics review before recruitment | 5–8 | Prespecified analysis and feasible recruitment/sample plan |
| T27 | Field data collection support and effectiveness analysis / evaluation lead + data engineer | G2, T26, stable T11/T20/T22 | 6–10 | A2 actual primary/delayed outcome report |
| T28 | Paired workflow timing and quality evaluation / product + data engineer | T16, stable T20/T22, approved participant protocol | 3–5 | A6 measured net savings and quality report |
| T29 | Final integrated release evidence and school demo / QA + technical lead | T17, A1–A6 technical/field records | 4–6 | G4 exact-build six-capability dossier |
| **Increment** | | | **77–119** | |
| **Combined** | T00–T29 | | **135–201** | |

With a 20% reserve, plan **162–242 technical days**, plus external work/waiting. Planning envelope: **16–24 calendar weeks** with roughly 3–4 technical FTE across application, ML and platform/integration, plus dedicated curriculum, evaluation, QA/security and legal/school participation. This is a conditional capacity estimate, not a promise that a positive effect or vendor/legal approval will arrive on schedule. Re-estimate once vendor access, dataset production rate, statistical sample needs and school calendar are known.

Indicative sequence: Weeks 1–3 scope/vendor/legal/study/data setup; Weeks 2–10 core application, production controls, training and connectors; Weeks 9–13 integrated security/content/vendor verification and live authorization; Weeks 13–20 authorized field evaluation including delayed outcomes; Weeks 20–24 analysis, remediation, final acceptance and demo. Overlap only work whose prerequisites are satisfied. External approvals or an inconclusive study can extend the schedule or block acceptance.

The earlier 7–10 week local concept estimate remains historical and does not describe this scope. Scope cuts may remove extra units, OCR/audio, additional vendors, generic free-form generation, graph editor or optional convenience UI. They must not silently remove any of A1–A6.
