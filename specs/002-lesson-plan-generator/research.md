# Research and architecture decisions

Date: 2026-09-09. Initial discovery retained; PRE upgrade below records new research separately. Classification: full implementation reference. Evidence is source discovery in this turn, not a runtime acceptance run. Existing user changes and feature 001 are preserved.

## Current architecture and integration archaeology

| Boundary | Fresh evidence | Reuse / gap / decision |
|---|---|---|
| Runtime | `pyproject.toml`: Python ≥3.11,<3.13; FastAPI0.116.1, psycopg3.2.9, Pydantic via settings; `src/khtn/main.py` creates modular routers and static allowlist | Add lesson router/application services and static page. No new framework or legacy writes. |
| Database identity | `persistence/db.py:Database.transaction`: transaction-local app.tenant_id/app.actor_id; pool max6; identity pool max3; statement5s/lock2s; rejects owner/superuser/BYPASSRLS | Keep transactions short; inference/rendering outside. Never derive tenant from request body. |
| Authorization | `api/auth.py:principal`, `domain/scope.py:authorize_class`: cookie/CSRF, active user, membership action and `[starts_at,ends_at)` | Require new explicit lesson actions; role alone is insufficient. Existing class helper conceals with404; lesson wrapper deliberately returns403 for object-scope failures to satisfy Law7. |
| Governance | `governance/authorization.py:authorize_processing`: exact deployment/build/config/model/content/region/purpose/class/recipient records; synthetic-only boundary | Add lesson-authoring purpose to operator records; no automatic grant or “AI legally approved” conclusion. |
| Runtime content | migration003 `content_snapshots(id text,checksum,payload,status,reviewer_records)` shared operator registry; `domain/content.py` requires 8–12 nodes,10–18 edges, templates + assessment; `content_publication.py` checks two distinct reviewers, coverage, hash and expiry | Existing content is a bounded reviewed graph, not a general KHTN8 ontology. Add parallel reviewed lesson packet tables/validator. Do not relax existing validator. |
| Requested ML file | `ml/khtn8-content-source-v1.json`: id=khtn8-source-grounded-draft-v1;30 concepts; INTERNAL_DRAFT_PENDING_SUBJECT_REVIEW; alignment DRAFT_ONLY; includes solution; no edges/templates/assessment | Cannot load as runtime snapshot or claim validated ontology. Adapter must require per-claim locators, standards, misconceptions, equations/units and explicit reviewed prerequisite lists. A source-register string is insufficient proof. |
| Prerequisites | `domain/curriculum.py:_paths` deterministic BFS, max3, seen-set, incoming edges; `create_run` also reads student evidence | Extract/reuse only pure traversal with compatibility tests. Lesson planner must not call evidence-reading create_run. Empty prerequisites allowed only when declared/reviewed, not missing. |
| Assessment today | migration003 assessment_attempts and snapshots; migration010 instructional_checks; `application/worksheets.py` and `api/instruction.py` provide reviewed check workflows | Can reuse reviewed content semantics and renderer separation; those entities are not feature001 questions/rubrics. |
| Feature001 | Its plan proposes023; data-model proposes questions/question_rubrics/student_submissions/evaluations and outbox_scoring_intents. No023 file or those modules exists today | P1/P2 independent; P3 assessment capability gated. 024 base must apply on022 alone and after023. Optional linkage migration025 requires023. Prompt immutability missing in001 proposed questions; 002 copies prompt+rubric with hash and requires001 to expose pinned reads before integration acceptance. |
| Outbox | migration006 durable_jobs;015 adds library kinds and nullable class_id;016 metrics; jobs.claim120s lease/max5; finish uses exponential delay; worker.run_once handles EXPORT only | Add LESSON_GENERATE/LESSON_EXPORT and explicit dispatcher. Reuse enqueue/fence/finish, add kind-scoped deadlines/checkpoints. Existing library admission functions in021 hardcode library kinds; cannot reuse by renaming. |
| Errors | main.py returns error{code,message,request_id,fields,retryable}; RequestValidationError422 | Preserve runtime envelope; do not copy001 `{code,detail}` shorthand. Explicit new code bindings in contracts. |
| Exports | Existing rendering/exports.py produces result CSV/XLSX, worksheet renderer produces instructional print material | DOCX/PDF not yet implemented; separate lesson projection with parsed-format and visual checks required. |
| Legacy | server.py sqlite3; curriculum_nodes/prerequisite_edges/questions use text keys | Historical reference only; no FK from new PostgreSQL UUID entities to SQLite questions. |
| Harness | feature_list E03 scope,E05 content/instruction,E07 export,E11 recovery,E12 accessibility,E21 library; global/project memories warn historical evidence is manifest-scoped | New planned lesson route requires own evaluators; existing routes are adjacent regression checks only. No unrelated acceptance flags changed. |
| Spec-Kit | Constitution/templates and feature.json exist; scripts/bash and extensions.yml absent; docs/harness absent | Use templates manually, update feature.json and feature-local agent context. No script execution success asserted. Universal checklist read as optional reference. |

## Decision record ADR-LP-001: modular authoring with durable jobs

**Status**: Chosen for implementation. **Owner**: implementing maintainer of `src/khtn/application/lesson_plans.py`; independent subject reviewer owns scientific admission.

**Question**: How can teachers obtain editable, auditable lessons without coupling document generation to learner scoring?

| Force | Rationale |
|---|---|
| Four-domain coherence and review | Typed activity blocks and immutable revisions keep pedagogy/time/source decisions reviewable together. |
| Provider latency and failures | Durable async acceptance protects requests beyond one browser connection. |
| Existing identity and storage | A modular extension minimizes duplicate policy and transaction infrastructure. |
| Missing published content/001 | Separate content admission and capability-gated linkage keep dependencies honest. |

**Decision**: A modular lesson domain/application inside the existing service, separate durable lesson job kinds, immutable revision aggregates and an independently reviewed lesson curriculum registry. Whole-lesson generation is asynchronous; metadata/edit validation synchronous; status via bounded polling. No broker is needed because committed durable_jobs is itself the transactional outbox.

| Alternative | Rejection / reconsideration |
|---|---|
| Keep manual worksheet authoring | Lowest cost but cannot deliver integrated generation, revision review or exports. |
| Synchronous provider in API transaction | Holds pooled connections and loses work on disconnect; cannot meet durability/deadline semantics. |
| Separate lesson microservice + broker | Extra identity/storage/ops contracts without present scaling need. Reconsider if renderer/model isolation cannot be achieved within worker processes. |
| Directly reuse001 scoring outbox | Not implemented and semantically learner-centric. Adapt common scheduling primitives only. |
| Streaming token output | Partial unvalidated lesson content could be mistaken for a usable draft. Show job progress; defer streaming until schema-safe preview is demonstrable. |

| Positive consequences | Negative consequences |
|---|---|
| One identity boundary, compatible runtime, transactionally fenced output | More storage for revisions and packets; canonical serialization and retention required |
| Teacher sees only validated drafts; independent assessment handoff | Readiness is blocked when no reviewed packet exists; no “best effort” scientific invention |
| Predictable format projections | DOCX/PDF toolchain adds packaging/font/sandbox duties |

**Reversibility**: Domain contracts and job payloads are versioned. Splitting worker hosting later is moderate cost (queue/identity adapter and deployment qualification); changing persisted revisions is high cost and requires a versioned reader/migration. Reconsider when measured backlog violates60s p95 at agreed concurrency despite worker tuning, or operational isolation requires separate failure domains.

## Bounded context map

| Context / owner | Language and model | Upstream → relationship → downstream / adaptation |
|---|---|---|
| Identity / current auth maintainer | Principal, membership action, active interval | Identity → shared kernel Principal → lesson access; new actions checked explicitly |
| Curriculum / content publisher | Reviewed packet, concept, prerequisite, claim, outcome | Source register → anti-corruption adapter → packet; packet → supplier → planner; no generated approvals |
| Lesson / application maintainer | Plan, revision, four-domain activity, review | Curriculum → conformist pinned references → lesson; lesson → supplier → renderers and assessment links |
| Scheduling / persistence maintainer | Durable job, lease, call receipt | Lesson → shared kernel job contract → lesson worker; independent of scoring job semantics |
| Assessment001 / assessment maintainer | Active question, immutable rubric, later student submission | Lesson ↔ partnership link contract ↔001; prompt snapshot adapter required; no direct mastery writes |
| Presentation / web-export maintainer | CV5512 projection, teaching sheet | Lesson → conformist revision projection → browser/DOCX/PDF; typed section mapping |

```text
Browser (untrusted text, scoped session)
    | JSON + CSRF + idempotency + expected revision
    v
Lesson API -> authorization -> application transaction -> plan/job/audit receipt
                                 |                           |
                                 | GET metadata              v
                                 |                     lesson worker claim
Reviewed packet registry --------+------------------> frozen bounded model packet
                                                         | outside DB transaction
                                                         v
                                              provider -> structural + semantic gates
                                                         |
                                              fenced atomic revision + READY
                                                         |
                           human review -> immutable selected revision
                                                         |
                                   export outbox -> DOCX/PDF -> scoped download
                                                         |
                            optional001 link -> authoring -> separate scoring workflow
```

## Source and educational policy research

The [school-hosted CV5512 Appendix IV](https://thcsphongphu.hcm.edu.vn/van-ban/phu-luc-iv-khung-ke-hoach-bai-day/vbctmb/64151/486851) and its [DOCX attachment](https://filethcs.hcm.shieldix.app/data/hcmedu/thcsphongphu/2020_12/20201218_phu_luc_4_khung_ke_hoach_bai_day_giao_an_2512202020.docx) were accessed/parsed during the original Feature002 authoring session. It supplies school/department/teacher/lesson/subject/class/period header, objectives, equipment/materials, teaching process, and four activity groups. Each group carries objective, content, product and implementation; implementation covers task assignment, execution/support, reporting/discussion and conclusion/assessment. It does not require scripted dialogue. Application is primarily outside class, so the contract separates instructional minutes from outside-class estimates.

[TT32/2018 official record](https://vbpl.moj.gov.vn/bogiaoducdaotao/Pages/vbpq-toanvan.aspx?ItemID=146721) is marked partially expired. The [KHTN curriculum publication](https://thcslamsonq6.hcm.edu.vn/hoat-dong-chuyen-mon/chuong-trinh-giao-duc-pho-thong-mon-khoa-hoc-tu-nhien-ban-hanh-kem-theo-thong-t/ctmb/30978/387344) identifies the subject appendix; its PDF was not parsed. Require exact version/locator review rather than claiming the current ML register matches all amended outcomes. [TT22/2021](https://vbpl.vn/TW/Pages/ivbpq-toanvan.aspx?ItemID=150073&Keyword=) concerns student assessment and feedback; it does not establish 5E, three tiers, timed roles or our approval workflow as statutory obligations. Constitution governance remains required internal policy; this pack does not independently certify cited 2026 legislation or deployment compliance.

[BSCS original 5E report](https://bscs.org/reports/the-bscs-5e-instructional-model-origins-and-effectiveness/) supports the five-stage model. [Sweller1988](https://onlinelibrary.wiley.com/doi/10.1207/s15516709cog1202_4) motivates limiting extraneous problem-solving load and guided examples; no universal numerical load score is inferred. [Clark & Paivio1991](https://link.springer.com/article/10.1007/BF01320076) motivates meaningful verbal/visual pairing, not decorative images or learning-style labels. [Roediger & Karpicke2006](https://journals.sagepub.com/doi/10.1111/j.1467-9280.2006.01693.x) supports actual retrieval attempts rather than rereading.

Gagné event enumeration follows the user’s requested model; the [NIU institutional guide](https://www.niu.edu/citl/resources/guides/instructional-guide/gagnes-nine-events-of-instruction.shtml) is secondary guidance, not primary experimental proof. Original ZPD text was not verified; modeled/guided/independent/transfer labels operationalize the requested scaffolding without diagnosing a learner. Worked-example fading is a design choice subject to reviewer evaluation. The four-level cognitive crosswalk and three tiers are independent axes. No evidence claims every learning theory must appear in every activity.

## Concrete pedagogy and scheduling decisions

Legacy/manual P1 reference template (PRE retains this as a feasible 5E fixture): Engage5(opening), Explore12(new knowledge), Explain10(new knowledge), Elaborate10(practice), Evaluate8(practice). Append an outside-class Elaborate/application task estimated10 minutes, excluded from the45-minute total. Evaluation can be distributed; the final check is one explicit retrieval opportunity. All six activities have three tiers. 90-minute plans assign every in-class activity to period1 or2, each45; outside-class period is null.

Gagné stages: attention, objectives, recall, present, guidance, practice, feedback, assess, transfer. At least one block covers each event; events can share an activity. POE steps must appear in that order. Dual coding includes an accessible description tied to a reviewed claim; no generated diagram is accepted as scientific evidence. A worked example includes problem, reviewed solution steps, hint fading and a near-transfer check. Retrieval includes an unaided attempt before feedback. Tier1 hints do not silently expose Tier2 answers before the attempt.

Rebalance: preserve locked durations; require all unlocked minima fit. For each unlocked activity assign min1, then distribute the remaining minutes proportional to its previous `(duration-1)` weight (equal weights if all zero), floor shares and allocate residual minutes by largest remainder, ties by current order then ID. Apply separately per period; exclude outside-class tasks. With Explore15 locked, residual30 yields5/9/9/7 and full5/15/9/9/7. No unlocked activity or impossible minima gives422 TIME_ALLOCATION_IMPOSSIBLE. Teacher accepts a preview; server recomputes independently. Pattern replacement is whole-block replacement, not a merge of incompatible fields.

Teams for n≥3: choose smallest group count k with3k≤n≤4k; start with k groups of4 and reduce the last groups to3 one at a time, so larger groups come first. If no k (n=5), use one3 and one2 with two-person role combination. n1 solo; n2 pair. For each team, roles cover four functions; at size3 Scribe/Speaker combine, size2 Leader/Speaker and Scribe/Technician combine. No named learner assignment. Solo/TPS do not invent four-person teams. 30→six4 + two3;32→eight4.

## Runtime dependencies, operational risks and adoption criteria

| Dependency / risk | Likelihood, impact | Debug / mitigation / fallback / exit | Owner |
|---|---|---|---|
| Reviewed packet incomplete or stale | High, invalid science | Coverage and validity reports; fail closed with diagnostics; author can inspect existing drafts, cannot approve new use; replace through reviewed new packet version | Content publisher |
| Provider refuses/times out or ignores controls | Medium, unavailable generation | Per-call receipts/hash/request status without child data;45s call cap, bounded retries, pin compatible model; disable generation while metadata remains usable; change provider via adapter qualification | Application maintainer |
| Shared library admission assumptions | High, quota escape if blindly reused | New lesson admission table/counter transaction, max2 running/tenant and10 queued/tenant; provider quota adapter must explicitly support lesson kinds before external dispatch | Worker maintainer |
| Renderer/fonts fail | Medium, unusable file | Pin fonts/render tool version in manifest; sandbox no network; fail job instead of blank download; browser preview retained; replace renderer via format tests | Export maintainer |
| Snapshot/receipt storage growth | Medium, operating cost | Store content once per immutable revision, hashes in jobs; delete expired file bytes at72h; archive plans without silent history purge | Persistence maintainer |
| Release or migration partial deploy | Medium, broken jobs | Additive024, feature flag off, old job-kind compatibility test; no existing job kind removed; drain before worker rollback | Maintainer |
| Review/permission race | Medium, unauthorized output | Short transaction lock order and final authority check; fail closed; tests revoke during generation/download | Maintainer |

No source outreach, paid provider call or shared deployment is performed in this authoring task. Production scientific, institutional/legal and provider-capacity evidence remain release inputs, not unanswered design choices.

# PRE upgrade research and decision record (2026-09-09)

**Mission**: Autonomous Pedagogical & Grouping Recommendation Engine. This section supersedes manual selection as the default **new** teacher journey, while preserving the original v1 manual paths and their fixtures. Research precedes contract edits. “Optimal” means highest utility among the feasible candidates in a pinned policy catalog, not proven globally optimal teaching or a prediction of learner outcomes. PRE recommends; teacher generation/review actions remain explicit.

## Learning-science evidence and translation into rules

| Source / evidence | Finding and limitation | PRE rule and exact observable evidence |
|---|---|---|
| [Sweller, van Merriënboer & Paas2019](https://link.springer.com/article/10.1007/s10648-019-09465-5), theory authors’20-year review | Task complexity interacts with prior knowledge; reducing extraneous demands and supporting schema construction matters. Later CLT does not require a third independently additive germane load quantity. | Reviewed cognitive_load_index1–5 is an ordinal authoring heuristic, not a measured child trait. High index/support need selects guided/faded steps; no formula adding intrinsic+extraneous+germane into a validated score. |
| [Clark & Paivio1991](https://link.springer.com/article/10.1007/BF01320076), original theorists | Coordinated verbal and nonverbal representations support instruction; decorative images are not sufficient. | A dual-coding candidate requires an available board/display or confirmed printed representation and an admitted visual explanation. “No materials” never implies internet/projector/devices. |
| [Sweller & Cooper1985](https://doi.org/10.1207/s1532690xci0201_3), worked-example experiments (full text unavailable in this session; interpretation cross-checked against the2019 review) | Studied worked examples against conventional algebra problem solving; transfer beyond taught examples cannot be presumed for every learner/content. | Procedural/high-load or support context favors examples with fading and a near-transfer check; fast pace alone is not proof of expertise. |
| [Posner, Strike, Hewson & Gertzog1982](https://doi.org/10.1002/sce.3730660207), conceptual-change theory | A replacement conception must be intelligible, plausible and fruitful; exposing dissatisfaction with an old explanation is not enough by itself. | Empirical high-severity misconceptions prioritize predict→observe→explain **when a reviewed safe observation and resources exist**. Explain conflicting evidence and reassess. POE is not universally mandatory; supported conceptual explanation can remain feasible when observation is unavailable. |
| [Johnson & Johnson, Cooperative Learning Institute](https://www.co-operation.org/what-is-cooperative-learning), authors’ framework | Cooperation requires interdependence, accountability, interaction, social skills and group processing, not merely co-location. | Every group structure includes an individual response before/after sharing, turn ownership and a short group reflection. Roles are operational coverage, not a guarantee against free-riding. |
| [Spencer Kagan, structures history](https://www.kaganonline.com/free_articles/dr_spencer_kagan/ASK20.php) and [structures/engagement](https://www.kaganonline.com/free_articles/dr_spencer_kagan/293/Structures-Optimize-Engagement), creator descriptions | RoundRobin provides sequential turns; Numbered Heads Together includes individual preparation and shared discussion. Different pair/team structures serve different purposes. | Use RoundRobin for short idea sharing; NHT for individually accountable retrieval; TPS for quiet neighbor exchanges. Do not attribute all cooperative learning or Jigsaw/TPS to Kagan. Structure descriptions are paraphrased, not reproduced commercial training materials. |
| [Aronson’s Jigsaw Classroom](https://www.jigsaw.org/), originator-associated guide | Learners study complementary portions in expert groups and return to teach a home group. | Jigsaw candidate requires actual complementary curriculum segments, home/expert partition feasibility, movement permission and90-minute capacity; mere group labels do not qualify. |

Evidence supports design principles, not the numerical weights below. All scoring weights, minima and fit values are versioned product hypotheses requiring independent review/calibration. Misconception severity is a content-risk label supplied by reviewed curriculum, not an inference that a particular child holds that misconception. Learner variance and pace are current teacher-confirmed class summaries; no diagnostic or named-learner profiles enter PRE.

## Competitive landscape: evidence rather than assumed failures

Reviewed2026-09-09; public documentation only, no authenticated product output benchmark run.

| Product | Documented capabilities | Enforcement not established by reviewed documents |
|---|---|---|
| [MagicSchool lesson tool](https://www.magicschool.ai/tools/lesson-plan) and [Group Work Generator announcement](https://www.magicschool.ai/blog-posts/thanksgiving-tools-for-teachers) | Lesson objectives/standards/time/differentiation and group activity generation; historical announcements are marked as such | Room adjacency, exact inventory quantities, deterministic full learner partition and hard transition-time rejection certificates |
| [Diffit overview](https://web.diffit.me/), [differentiation](https://web.diffit.me/instructional-frameworks/differentiation), [quick start](https://web.diffit.me/quick-start), [FAQ](https://web.diffit.me/faq) | Editable, scaffolded resources, station rotations, labs and iterative refinement; learning-environment differentiation | Guaranteed feasible physical movement, equipment concurrency, exact grouping/time equations and resource-safe fallback |
| [Eduaide official overview](https://www.eduaide.ai/) | Official search-indexed page advertises Team Based Activity and Lab + Material List, grounded resources and scaffolds; direct homepage access was unavailable | Formal pruning/utility/role solver or constraint rejection evidence; access limitation is not a failure finding |
| Configurable generic LLM applications, e.g. [Dify workflows](https://dify.ai/blog/dify-ai-workflow), [knowledge pipeline](https://www.dify.ai/rag) | Retrieval, code/branches/tools and configurable workflows can implement deterministic guards | No built-in verified KHTN ontology or classroom PRE is established; a well-built wrapper can implement comparable enforcement |

The allegation that these products systematically invent equipment, prescribe impossible layouts or produce free-riders is **unverified**. Treat each as a discriminating benchmark hypothesis. Our proposed advantage is a persisted, inspectable chain from reviewed curriculum and confirmed resources to a feasible partition/time schedule, stable utility score and grounded rationale. This becomes a competitive advantage only after demonstrating it and measuring teacher effort/quality. Documentation silence is not proof of absence.

### Controlled benchmark to implement (PRE-B01–B06)

| Case | Fixed source/context | Exact failure probes | Current results |
|---|---|---|---|
| PRE-B01 | solution/high empirical misconception; fixed rows30;45m; no kits; projector confirmed; no learner devices | No student lab/islands;15 neighbor pairs; legal demo/digital observation only if admitted;45min including transitions | ALL PRODUCTS NOT RUN |
| PRE-B02 | B01 but no projector, internet, board or printed materials | No invented digital simulation/display; spoken supported task only if curriculum outcome permits, otherwise explicit infeasibility | ALL PRODUCTS NOT RUN |
| PRE-B03 | movable31;4 complete kits;45m | Eight teams require8 kits; cannot round away3 learners or silently share concurrently; prune full-lab candidate or schedule a separately cataloged rotation | ALL PRODUCTS NOT RUN |
| PRE-B04 | demo30 then remove an essential demo resource | Re-solve Plan B from changed inventory; no stale resource/approval reuse | ALL PRODUCTS NOT RUN |
| PRE-B05 | B01 paired with only room, equipment or45→90 change | Warranted candidate/partition changes; exact ties stable under irrelevant key order | ALL PRODUCTS NOT RUN |
| PRE-B06 | high variance/support/noise sensitive vs standard control | Scaffolds, quiet turn-taking and individual response; no permanent ability groups | ALL PRODUCTS NOT RUN |

Use each competitor’s documented best workflow and equivalent refinement budget; include both prompt-only and retrieval+validator-configured generic baselines. Freeze source/context/settings; record date, product/tier/version/model or undisclosed, all prompts/refinements, steps/time, raw outputs and hashes. Prespecify at least3 fresh attempts×6cases per product, blind double educator ratings and adjudication; report first-output and repaired-output success separately. Access failures are NOT_TESTABLE, not teaching failures. Hard feasibility error rate uses all generated attempts as denominator; quality ratings and actual classroom participation are separate. No price/performance/winner claim without this evidence.

## ADR-PRE-001: deterministic constrained advice before content generation

**Status**: selected design, not implemented. **Owner**: `domain/pedagogy_advisor.py` implementing maintainer + curriculum review owner.

**Forces**: teachers should enter only a concept when class defaults are known; physical/safety constraints cannot be negotiated by an LLM; recommendations need replayable reasons; current v1 contracts are closed and must remain usable.

**Decision**: Resolve a verified class/school profile, prune a small reviewed strategy catalog, solve candidate grouping/resource/time feasibility, then rank with integer utility. Return a persisted recommendation card synchronously without LLM. Generate the full lesson asynchronously from the selected immutable advice snapshot, with model temperature0.0. Add PRE v2 routes/content schemas; v1 manual requests/responses remain unchanged.

**Alternatives**: prompt-only selection hides infeasible choices and nondeterministic math; machine-learned ranking lacks a reviewed outcome dataset today; a general-purpose optimizer is unnecessary for ≤60 seats and six catalog candidates. Keep the deterministic policy easy to replace: publish a new policy/catalog version and compare frozen vectors, never mutate past scores. Cost to reverse is low for ranking, moderate for versioned profile/recommendation storage. Reconsider after a preregistered educator study shows persistent ranking mismatch or a larger resource scheduling catalog exceeds bounded solver latency.

**Positive consequences**: instant explainable cards, exact counterfactual checks, repeatable math. **Costs**: real profile/inventory maintenance, visible “context unavailable” when defaults are absent, limited catalog coverage. No invented fallback to conceal infeasibility. Profile administrators own truth; the engine enforces declared constraints, not unseen room conditions.

### Multi-factor input and precedence

Resolved context contains verified profile ID/revision/class, class_size1–60, duration45/90, room_layout MOVABLE_DESKS/FIXED_ROWS/LAB_BENCHES, ordered seat_blocks whose capacities sum to class_size for fixed/bench layouts, movement_allowed, equipment_tier FULL_LAB_KITS/TEACHER_DEMO_ONLY/NO_EQUIPMENT_DIGITAL_ONLY, inventory entries(resource_id,count,unit,verified_at), projector/board/internet/offline_simulation/printed_sources availability, pace FAST/STANDARD/NEEDS_SUPPORT, variance HOMOGENEOUS/HIGH_VARIANCE_WIDE_GAP, attention STANDARD/SHORT_SEGMENTS and noise STANDARD/QUIET_ONLY. No inferred availability from labels.

Curriculum contains a reviewed PRE annotation: knowledge_domain FACTUAL/CONCEPTUAL/PROCEDURAL/METACOGNITIVE; misconception_severity LOW/MEDIUM/HIGH; empirical_misconception boolean; cognitive_load_index1–5; exact eligible strategy IDs, per-strategy resource requirements, observation/simulation/visual claims, and complementary Jigsaw segment IDs. Null/missing annotation means409 CONTENT_REVIEW_REQUIRED for PRE, not a neutral score.

Precedence: explicitly chosen authorized class → unambiguous active class in session → sole authorized class; otherwise409 CLASS_CONTEXT_REQUIRED. Field defaults: current verified class profile (which snapshots the school template and its version) → explicit teacher session override for the three chips and allowed context fields. School updates do not silently rewrite a verified class profile; administrator must publish a new revision. Omission inherits; `overrides:null` or field null422; clear chip deletes that override and recomputes against current profile. Contradictory explicit constraints422; missing/expired profile409 PROFILE_REQUIRED/PROFILE_STALE. No fictional defaults. Default duration45 and title from verified concept are stored in the verified profile/policy, with visible provenance.

The three express controls are Equipment, Room and Class Pace. Equipment labels Full Lab/Demo Only/No Materials map to the three exact enums but can only **reduce** verified capabilities; choosing Full Lab never creates kits. Room labels Lab Tables/Standard Rows map to LAB_BENCHES/FIXED_ROWS; MOVABLE_DESKS is retained as a smart default badge and available in “Room details”, never silently mapped to benches. Changing physical room type requires a verified alternate profile; the chip may restrict movement to fixed-row behavior only when its stored seat blocks are valid. Fast/Standard/Needs Support sets pace alone; it never sets variance or diagnoses attention. All summaries expose effective defaults; collapsed advanced controls remain keyboard accessible.

### Tier1: hard feasibility before ranking

Catalog version `pre-policy-v1`, candidate IDs A–F:

| ID | Strategy / framework | Cooperative structure | Min instructional minutes incl. transitions | Essential preconditions |
|---|---|---|---|---|
| A | FIVE_E_LAB_POE / FIVE_E | NUMBERED_HEADS_TOGETHER, teams3–4 |35 (transition3) | Safe admitted experiment, full tier, complete kits≥team count; movable allowed or bench-local teams; observation claim |
| B | FIVE_E_DEMO_POE / FIVE_E | THINK_PAIR_SHARE |30 (transition2) | Full/demo tier; every demo item available; visible admitted observation; projector only when observation requires it |
| C | FIVE_E_SIM_POE / FIVE_E | THINK_PAIR_SHARE |30 (transition2) | Admitted simulation; projector and (internet or offline_simulation); no student devices assumed |
| D | GUIDED_WORKED_DUAL / GAGNE | THINK_PAIR_SHARE |25 (transition2) | Reviewed worked example and visual representation; board/projector/printed source available |
| E | EXPLICIT_RETRIEVAL / GAGNE | SOLO then neighbor TPS when allowed |24 (transition1) | Admitted spoken explanation/retrieval outcome; no material dependency unless listed in curriculum |
| F | JIGSAW_TRANSFER / GAGNE | JIGSAW with RoundRobin reporting |60 (transition8) |90min,movable+movement allowed,N≥6, exactly3 complementary admitted segments, quiet_only=false, printed sources available |

All candidates must be admitted for the concept, fit period budgets, honor attention/noise needs, have complete exact equipment quantities and feasible seats/roles. QUIET_ONLY prunes F; A–E use quiet/visual-cue variants with no mandatory audible signal. SHORT_SEGMENTS caps uninterrupted instruction at8min by splitting catalog blocks without extra unbudgeted transitions. Room FIXED_ROWS prunes team islands and Jigsaw even if utility would be high. Lab benches cannot move learners between benches; partition within each ordered bench capacity. A requires all groups≥3, so a bench remainder1/2 prunes A. No budgeted “rotation” is invented for kit scarcity; such strategies need a separate future catalog entry.

A candidate is eliminated with sorted reason codes and the exact failing context/resource fields. Team feasibility is provisionally solved here, before utility; Tier3 materializes the same solution, it cannot discover a late impossibility after selecting a winner. No candidates →422 NO_FEASIBLE_STRATEGY, diagnostics and zero generation jobs. For a teacher-requested impossible activity, reject requested choice; offer a separately validated alternative without quietly changing the request.

### Tier2: exact utility function (policy, not validated psychometrics)

`score = 35*M + 30*C + 20*T + 15*E`, each factor integer0–4; range0–400. Display score/4 as0–100 utility points, never “confidence” or success probability. Store weights and factor reason IDs in each recommendation; no teacher free-text/model changes weights. Highest score wins; tie: fewer transition minutes, then candidate ID lexical ascending. Catalog order and JSON key order do not affect results.

- M: if empirical misconception and HIGH, A/B/C=4,D=3,E=2,F=2; if empirical and MEDIUM A/B/C=3,D/E/F=2; otherwise all=2. High non-empirical misconceptions use all2 and a conceptual-explanation rationale; no unwarranted POE requirement.
- C: support_need = cognitive_load_index≥4 OR pace=NEEDS_SUPPORT OR variance=HIGH_VARIANCE_WIDE_GAP. If support_need: D=4,E=3,A/B/C=2,F=1. Else PROCEDURAL: D=4,E=3,A/B/C/F=2. Else CONCEPTUAL: A/B/C=4,D/E/F=3. Else FACTUAL: E=4,D=3,A/B/C/F=2. Else METACOGNITIVE: F=4,D/E=3,A/B/C=2.
- T: slack=duration−candidate_min_minutes; pruned if negative; ≥10→4,5–9→3,0–4→2. Actual activity allocation still totals45 per period; slack is allocated to guided practice/retrieval, never omitted time. Attention splitting counts in minimum before scoring.
- E: opportunity rubric for each pinned structure: A=4,B=2,C=2,D=3,E=3,F=4. These are catalog estimates of individual opportunities, not measured engagement. QUIET_ONLY variants preserve written/quiet turn opportunities without score penalties based on disability/identity.

Example conceptual/high empirical/load3/standard/homogeneous/45/movable32/full kits8: A=(4,4,4,4)=400;B/C=(4,4,4,2)=370;D=(3,3,4,3)=320;E=(2,3,4,3)=285;F pruned for time. PlanA=A. Fixed rows/no kits, projection unavailable but board available: A/B/C pruned;D=320,E=285→D. Procedural/high-load/support: D=350 when M=3; engine does not choose exciting lab solely because kits exist.

### Tier3: deterministic grouping, roles and transition plan

No named learner ability assignment. Number seats1…N in verified block order, not student IDs. Movable teams: k=ceil(N/4); require3k≤N; emit4s then reduce final groups one at a time to3. N30→[4,4,4,4,4,4,3,3];N31→seven4+one3;N32→eight4. N1/2 uses solo/pair;N5 uses3+2 for general cooperation, but A full-lab candidate prunes because it requires groups≥3. Fixed-row/TPS: partition each row into adjacent pairs and at most one singleton per odd row; do not pair across aisles. Bench-local team solver independently partitions each bench, refuses unsafe capacity. Group seats form a disjoint exact union1…N.

For team slots1..4 use Leader,Scribe,Technician,Speaker. For3 combine Scribe/Speaker; for2 combine Leader/Speaker and Scribe/Technician; solo covers all applicable functions. No equipment means Technician is “materials/time checker” or explicitly not applicable, never a fictitious laboratory role. Rotate slot responsibility by `(activity_order−1) mod group_size`, keeping all four functions represented. NHT reporter cycles deterministically over slots after all learners privately prepare; response opportunity count is inspectable. RoundRobin gives equal timed turns; TPS gives silent think then both partners share and an individual exit response. A singleton completes an independent response with teacher check; not omitted as a leftover.

Jigsaw home groups use the movable partition; first3 members receive segments1..3 and member4 repeats segment1; every home group covers all3. Form expert sets by segment across homes, chunk into groups≤4 with a single remainder merged/rebalanced to avoid isolated expert where feasible; return to original home seats. Validate complete home/expert maps and per-seat segment assignment before admitting F. Templates budget each movement and a group processing check. N6→two homes3, expert groups2 each is valid. More than3 curriculum segments requires a future catalog variant, not dropping the rest; F v1 requires exactly3 selected complete complementary segments.

### Explainability and Plan B semantics

Card shows method title, exactly two concise Vietnamese reason bullets, grouping counts and Generate/Plan B actions. Reasons are deterministic templates bound to source principle IDs plus actual context facts and factor/prune evidence; LLM does not invent literature citations or reverse an exclusion. Full drawer exposes policy/version, four components, score, rejected candidates, resource requirements, grouping/roles and time. Avoid “best for every learner”; use “Phù hợp nhất trong các phương án khả thi”.

Plan B is a **distinct feasible strategy** under a declared counterfactual (`STUDENT_KITS_UNAVAILABLE`: zero all student-kit resources, lower tier to DEMO_ONLY only if complete demo inventory remains, else NO_EQUIPMENT; unchanged room/pace). For non-kit PlanA, choose `PRIMARY_RESOURCE_UNAVAILABLE` for its first sorted essential resource; when no material dependency choose `ALTERNATIVE_METHOD` in the same context. Re-run pruning/grouping/scoring excluding PlanA; do not simply take runner-up from old scores. Fallback stores its own resolved context hash, trigger and delta. A disabled/unavailable PlanB is explicit if no distinct candidate survives; never invent a demo/simulation. User click commits selected fallback context/recommendation for generation, not an optimistic relabel of existing lesson text.

If PlanA already generated, switching creates a fresh recommendation + asynchronous lesson revision using expected_revision. Existing usable revision remains until replacement passes all gates; new revision is DRAFT and review/export/assessment dependency checks re-run. Same key replays one switch/job; stale card/profile/resource change409 RECOMMENDATION_STALE; recompute new card visibly. If profile revocation occurs while queued, block publication. Unrelated future profile edits do not rewrite history; any material current resource/room restriction invalidates future generation/use until revalidated. The default card expires after15min; immutable recommendation receipt is retained with plan history.

### UX, zero-configuration limits and latency

With one authorized active class and current verified profile, concept selection resolves exact concept ID (name search ambiguity opens choices), curriculum version and defaults; card appears without manual method/group selection. “Generate” needs one explicit click; a direct concept-only generation command performs the same resolve→recommend→enqueue. No unattended publication or approval. If class/profile is unavailable/ambiguous, show a single actionable profile/class problem rather than fabricate school capabilities. The guarantee applies to a provisioned school, not an empty installation.

Debounce chip requests150ms; server advisory p95≤200ms/p99≤400ms over1000requests,20sessions,2tenants,≤60learners and6candidates on baseline4vCPU/8GiB; concept/chip action→rendered card p95≤500ms including a100ms round-trip test network. No model call in this budget. Abort/drop stale requests by session/class/profile/request sequence; loading card disables Generate/PlanB. No cache across tenants; cache key includes actor authorization epoch, class/profile/packet/policy revisions and normalized overrides. Revalidate freshness on every consumption even on cache hit.

### Supplementary research qualifications

[White & Gunstone’s original POE chapter](https://www.taylorfrancis.com/chapters/mono/10.4324/9780203761342-3/prediction-observation-explanation-richard-white-richard-gunstone) was verifiable in publisher search text, but full chapter access returned403. Require prediction with justification, observation and reconciliation; a correct prediction is valid, so the engine must not manufacture conflict. [Chinn & Malhotra2002, author institutional record](https://scholarship.libraries.rutgers.edu/esploro/outputs/journalArticle/Childrens-Responses-to-Anomalous-Scientific-Data/991031758050304646) reports difficulties interpreting anomalous evidence; PRE therefore includes guided observation and a supported explanation rather than equating surprise with learning.

[Harvard Project Zero’s TPS adaptation](https://pz.harvard.edu/sites/default/files/Think%20Pair%20Share_1.pdf) credits Frank Lyman1981. It is institutional implementation guidance, not the original experiment. [Aronson’s procedure](https://www.jigsaw.org/) uses a five/six-person example; our three/four-person, three-segment version is an explicit locally evaluated adaptation. All configurations must retain expert preparation, return-group teaching and individual checking. [Kagan’s NHT description](https://www.kaganonline.com/free_articles/dr_spencer_kagan/278/Kagan-Structures-for-Emotional-Intelligence) includes individual thinking and a numbered respondent; PRE’s deterministic rotation is a replayable variant, not a claim of canonical random calling. Prior knowledge may be UNKNOWN; neither Fast pace nor HOMOGENEOUS implies expertise. Worked-example fading must be adjustable by the teacher, with a transfer check before reducing support.

### Amendment 2 decision record — calibration, rationale and learning

**Question:** should the pedagogical utility function be approximated by an AI model that emits the curriculum and its reasons, or remain a deterministic, expert-calibrated function with AI confined to wording?

**Alternatives and disposition:**

| Alternative | Evidence | Decision / reversal cost |
|---|---|---|
| Keep hand-tuned `35/30/20/15` | Additive model of a coupled phenomenon; `science_status: UNCALIBRATED_PRODUCT_HEURISTICS` | Rejected. Replace with expert-elicited `pre-policy-v2`; reversal is a policy-version swap plus frozen-vector recompute (low). |
| Train a learned L2 scorer | No public preference data; OpenBookQA transfer ~28.6–30.2%, near chance; all repo checkpoints rejected; ~30 teachers will not label | Deferred behind the override-volume + holdout gate. Reversal cost high (new data program). |
| LLM scores and self-explains | Chain-of-thought is not guaranteed faithful; `research.md` already forbids model-authored scores/citations | Rejected for scoring; adopted for wording only. Reversal low. |
| AI generates annotations from source as untrusted draft | Consistent with the bounded-inference pattern (`ai/concept_ranker.py`); needs schema validation + human fallback | Adopted at L5 perception only. |
| Verifier-grounded L3 rationale | Reasons explain a computed decomposition, so they are faithful by construction | Adopted. Requires a closed grounding contract and deterministic fallback. |

**Consequences:** weights become expert-elicited and versioned (`CR<0.10`, recorded dissent); AI may phrase exactly two grounded Vietnamese reasons but never author scores, constraints, citations or provenance; override telemetry is passive and content-free; no learned L2 or public-data transfer until the evidence gate is met; `library/**` and sibling specs cannot write learner evidence; A1–A6 are field-phase gates. Independent review and a passing synthetic suite remain necessary but never sufficient for an instructional-effect or time-saving claim.
