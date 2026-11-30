# Phase 0 research and decisions

Primary specialist: architecture-decisions; confidence high. Requested artifact is a concrete improvement plan, dominant surface is execution/data consistency across teaching consumers, phase is review and design. One bounded independent research agent inspected the algorithm/evidence modules as required by the speckit-plan research workflow; its source findings were checked against the checkout. No independent implementation approval is claimed.

## D1: Exact enumeration and constrained execution

Decision: retain enumeration of six candidates; compile the selected candidate into a hard execution contract and independently validate generated activities. Rationale: fresh fallback probe shows the algorithm→consumer handoff fails even when ranking and DB binding are correct. Complexity is O(K×(N+R)) for K=6 strategies, N≤60 seats, R bounded resource requirements; sorting six scores is negligible. Alternatives: metadata-only tagging fails observed behavior; approximate optimization/LLM selection has no justified quality or latency advantage. Reconsider only if candidate/constraint growth creates a measured budget breach. Owner: domain maintainer.

## D2: Policy calibration and mastery are separate changes

Decision: preserve v1 heuristic history; implement expert policy admission separately from the optional mastery aggregate policy. Each is an explicit version, not a silent change to _utility. Rationale: expert weight elicitation does not establish learning impact, and present mastery admits unreviewed evaluations. Alternatives: learned L2 now is rejected without approved independent observations; blindly adding a fifth mastery coefficient risks double-counting pace/load and feedback loops. Revisit learned selection only with preregistered data sufficiency/power plan, independent contexts, time-split holdout, baseline comparison and registry approval. Do not invent numeric N/M from the incomplete A2.4 gate; training stays denied until an approved policy supplies both and the study design supports them.

Implementation decision for first aggregate experiment: coarse prerequisite-readiness category derived deterministically from reviewed coverage/bin counts, then applied to a versioned cognitive-support factor table; no opaque learner score appended to 35/30/20/15. Missing/insufficient aggregate produces the original v1 ranking exactly. Competing alternatives include class-profile-only baseline and aggregate without ranking effect (display-only); evaluate both in shadow before enabling the experimental policy. No learned efficacy probabilities.

## D3: Graph and retrieval first, before another training round

Decision: exact bounded multi-source traversal with best distances and target provenance; attempt-aware deterministic eligible item ranking. Read the graph/mastery in batches and cap expansion. Rationale: current traversal invents a bottleneck when none exists and can suppress later targets; current item selector ignores attempts. Retain lexical/frozen-embedding/hybrid comparison in existing retrieval work as a separate axis. Existing production-ML-readiness report documents rejected candidates and exposed diagnostic sets; never reuse those sets as sealed acceptance data. Alternatives: extra training cannot repair graph or authority bugs; ANN at the current small concept catalogue is premature.

## D4: Keep a single canonical projection

Decision: runtime v2 models, JSON Schema, DB constraints and export mapping must agree; introduce explicit legacy projection and a shared versioned v2 projection. Rationale: the current renderer exports basic content successfully but loses recommendation semantics. Alternatives: patch each consumer separately causes drift; rewrite historical v1 records breaks reproducibility. Cost: adapter and migration tests. Revisit when an approved new template requires a new projection version.

## D5: Interoperability is a bounded adapter, not a generic connector claim

Decision: select one platform sandbox for LTI launch, Deep Linking and grade readback; only confirmed teacher grades may be delivered. Documented protocols are separately scoped. LTI Core defines the platform/tool launch and security contract; it is not a roster import. [LTI Core 1.3](https://www.imsglobal.org/spec/lti/v1p3/).

Deep Linking supports selecting and returning content links into a platform. Plan the teacher's actual picker and return path with replay/context checks. [Deep Linking 2.0](https://www.imsglobal.org/spec/lti-dl/v2p0).

AGS separates line-item management, score submission and result readback. Reconcile the remote result because a successful score POST alone does not establish the displayed grade, and an instructor may change it. [AGS 2.0](https://www.imsglobal.org/spec/lti-ags/v2p0).

OneRoster is a separate exchange family; implement staged import/mapping only for the chosen school requirement. Do not describe LTI success as OneRoster support. [OneRoster 1.2](https://www.imsglobal.org/spec/oneroster/v1p2).

Alternatives: all platforms at once multiplies test/operational scope; no interoperability leaves an adoption gap but is acceptable during local correctness repair. Google Classroom requires its own supported integration design rather than assuming the LTI adapter applies. Actual deployment credentials, scopes and platform versions are recorded before W6 qualification; unavailability blocks only that external qualification.

## Competitive evidence (official documentation checked 2026-09-11)

| Axis | Documented reference capability | Repository gap / measured comparison |
|---|---|---|
| Mastery | Khan Academy describes tracking progress across skills and course/unit mastery. [Official explanation](https://support.khanacademy.org/hc/en-us/articles/360007253831-Using-self-paced-practice-and-Mastery-in-the-classroom) | Existing per-concept state needs trusted input/valid diagnosis/PRE bridge. Compare task success and calibration only with an authorized reviewed corpus; no parity claim now. |
| Authoring | Diffit supports source/topic input, differentiated materials and editable classroom resources. [Official FAQ](https://web.diffit.me/faq) | Complete PRE consumer, actionable adaptation and reviewed export. Compare teacher completion time including correction/review, not just generation time. |
| Rubric feedback | Gradescope supports rubric-based grading with granular criterion feedback. [Official guide](https://guides.gradescope.com/hc/en-us/articles/22249389005709-Grading-submissions-with-rubrics) | Add exact answer-bound evidence anchors and consistent teacher/student readback. No Turnitin plagiarism-detection equivalence claimed. |
| Rejection explanation | Internal target rather than a universal competitor assertion | Expose all pruned strategies, exact resource deficits and feasible counterfactuals. Evaluate teacher comprehension and ability to act. |
| CV5512 / Circular 22 | Repository contractual target, not a newly verified legal finding | Structural template parity plus designated educator/operator review; no compliance label from an XML/schema test. |

We did not access competitor accounts or run head-to-head trials. MagicSchool, Canvas and Google Classroom are requested comparison targets; documentation research here does not establish their complete current feature sets. The next comparative run records actual product/version/settings, equal inputs, allowed assistance, missing capabilities and raw outputs. Missing access is NOT_RUN, not a loss or a win.

## Uncertainty disposition

Resolved engineering defaults: stay modular; exact six-candidate enumeration; new execution compiler; versioned projection; teacher-confirmed evidence; shadow aggregate; one LMS adapter at a time. Explicit external gates: panel provenance, lawful reviewed data, real teacher trial, school template applicability and LMS sandbox registration. These are not unresolved implementation guesses and cannot be signed by the implementation agent. Spec Kit helper scripts and extension hooks are absent; use manual template workflow and feature-local agent-context. No source grading/model version is assumed accepted.

## Algorithm research amendment

Current-code research separated rubric scoring, PRE utility, curriculum assembly and concept retrieval training. The detailed [scoring](algorithms/scoring.md), [generation](algorithms/curriculum-generation.md) and [training](algorithms/model-training.md) documents contain formulas, alternatives and source references. A bounded independent research agent inspected training paths; findings were cross-checked against source. Direct local probes tested scoring and generation; model training and live provider behavior were not exercised.

Decisions: retain teacher authority and explicit UNKNOWN; require grounded CurriculumIR and selected execution before text generation; use exact bounded time allocation; maintain the existing retrieval training families with shared admission and policy parity; defer generative fine-tuning and learned grading/PRE until separate evidence-gated proposals. Mathematical loss definitions explain optimization behavior, not efficacy. Primary ListNet/E5/calibration research is linked in the training document and was checked this turn.
