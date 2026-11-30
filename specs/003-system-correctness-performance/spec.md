# Feature Specification: System correctness, performance and algorithmic competitiveness

**Feature**: 003-system-correctness-performance | **Date**: 2026-09-11 | **Status**: Draft
**Branch**: master, unchanged. **User intent**: review gauntlet progress and plan specific improvements.

## Outcomes and scenarios

1. P1 Teacher selects fallback B for32 students and sees16 pairs, demonstrator resources and the same method in activities/teaching/downloads. The old A revision remains available; no-feasible action is explained and rejected422. This repairs a freshly reproduced semantic defect.
2. P1 A reviewer sees the exact generated revision and explicitly checks curriculum/pedagogy/logistics/differentiation/safety. Class switch/logout or stale profile never restores an old card or authorizes a stale publish.
3. P2 A teacher confirms answer-bound criterion evidence; the student and teacher see the same points/quotes. Pending/rejected observations do not change trusted mastery. A fully mastered concept does not become a fabricated bottleneck.
4. P2 The diagnostic system recommends eligible uncompleted items and explicitly explains missing evidence/inventory; large profile/graph/history fixtures remain within measured query and latency budgets.
5. P3 A versioned policy may consume a qualified classroom aggregate, with UNKNOWN preserving baseline behavior. Independent review and comparisons establish ranking quality; utility never represents a grade or learning probability.
6. P3 An authorized teacher places content into one qualified LMS and reconciles an approved result. Local success without the external platform is labeled mechanical evidence only.

## Functional and nonfunctional obligations

Every row is independently rejectable. Exact boundaries, data contracts and workloads are expanded in plan.md, contracts/interfaces.md and performance-and-evaluation.md. Implementation/evaluator/verification IDs are planned handoff IDs, not completed tasks.

| Clause | Wave / consumer | Observable acceptance oracle | I / E / V |
|---|---|---|---|
| FR-001 | W0 / C06 | All O01–O101 classified by actual assertions; every mandatory property has an owner, failing mutant and real-path verifier; missing schema library/collection failure blocks readiness | I001 / E001 / V001 |
| FR-002 | W0 / C11 | Configured scorer/API and direct worker invocation produce zero model calls and zero authoritative learner writes under disabled feature; deterministic PRE still works | I002 / E002 / V002 |
| FR-003 | W1 / C06 | Selected fallback B materializes16 pairs, demo-only resources and valid timing; primary A control uses8 teams of4; initial v2 creates one job directly | I003 / E003 / V003 |
| FR-004 | W1 / C03 | Unchanged valid source before900s consumes; expiry at900s/profile revoke/source change/authority revoke blocks consume or final publish; old revision remains | I004 / E004 / V004 |
| FR-005 | W1 / C03 | Same key/body one receipt/job/revision; changed payload409; simultaneous switches from same head permit one publication; failed replacement preserves parent | I005 / E005 / V005 |
| FR-006 | W2 / C01 | Exact v2 request/response schema across every endpoint; v1 fixtures unchanged and never silently emit v2 content | I006 / E006 / V006 |
| FR-007 | W2 / C02 | Card/chips show verified default, primary two reasons, all pruned causes and actionable Plan B; clear override restores current default; unavailable fallback disabled and API422 | I007 / E007 / V007 |
| FR-008 | W2 / C03 | Held old class/concept/profile/session responses cannot replace latest state after change/clear/logout; authorized old job history survives | I008 / E008 / V008 |
| FR-009 | W2 / C07 | Independent reviewer explicitly checks5 items against exact content hash; missing check denies approval; author cannot self-approve | I009 / E009 / V009 |
| FR-010 | W2 / C09 | Preview/teaching/DOCX/PDF preserve exact projection/revision hash,4 CV groups, all activities/tiers/materials and PRE appendix; prior artifact remains unchanged | I010 / E010 / V010 |
| FR-011 | W2 / C05 | Locked Explore15 previews5/15/9/9/7;90min periods each45; impossible minima422; no-op unchanged | I011 / E011 / V011 |
| FR-012 | W2 / C10 | Fallback objective change revalidates pinned question/rubric/criterion hash; incompatible link requires explicit relink or rejects and retains parent | I012 / E012 / V012 |
| FR-013 | W4 / C11 | Each criterion binds exact answer revision/quote offsets/rubric; sum exact, finite numeric bounds; teacher/student readback agrees | I013 / E013 / V013 |
| FR-014 | W4 / C12 | Pending/rejected/retracted/fallback excluded; one confirmed event applied once; correction and concurrent recompute equal canonical replay | I014 / E014 / V014 |
| FR-015 | W3 / C12 | Mastered graph has zero bottlenecks; target order permutations give equal gap sets/shortest paths; unknown/truncation explicit; cycle terminates | I015 / E015 / V015 |
| FR-016 | W3 / C12 | Eligible unseen items backfill empty bottlenecks; completed item avoided when alternative exists; stable order; empty pool explicit | I016 / E016 / V016 |
| FR-017 | W5 / C13 | Aggregate≥10 enrolled/≥80%coverage/≤30day evidence is scoped and versioned; otherwise UNKNOWN gives original v1 result; no student identifiers/text in PRE | I017 / E017 / V017 |
| FR-018 | W5 / C02 | Policy admission requires real provenance and CR<0.10 for expert label; immutable v1 replays; learned policy denied without approved counts/holdout/registry | I018 / E018 / V018 |
| FR-019 | W5 / C02 | Exact feasible set/score/tie ordering matches independent oracle; resource/movement reductions never add feasibility; fallback independently validated | I019 / E019 / V019 |
| FR-020 | W5 / C02 | Every rendered explanation clause binds computed factor/context/principle; invented source/efficacy rejected; deterministic text fallback | I020 / E020 / V020 |
| FR-021 | W6 / C14 | Launch/deep-link state/nonce/deployment/context replay controls; authorized content returns to correct LMS context | I021 / E021 / V021 |
| FR-022 | W6 / C14 | Only confirmed grade revisions enter outbox; timeout retry reconciles correct remote score/maximum; older revision cannot overwrite newer; instructor override surfaced | I022 / E022 / V022 |
| FR-023 | W6 / C14 | Roster stage/preview/commit/readback preserves external IDs and tenant/class mapping; withdrawal/replay handled; separate adapter requirement recorded | I023 / E023 / V023 |
| FR-024 | W2 / C01 | 26 scoped plans page25+1, edited title/count/sort stable; foreign tenant absent; profiles default25 with same scoped count | I024 / E024 / V024 |
| NFR-001 | W3 / C06 | Fixed1000request/20session/2tenant workload meets HTTPp95≤200ms/p99≤400ms,cardp95≤500ms,solvep95≤5ms with all traces retained | I025 / E025 / V025 |
| NFR-002 | W3 / C12 | Profile≤3 and graph≤depth+4 data SELECTs; bounded latest5 transfer; p95≤200ms at declared scale with exact oracle parity | I026 / E026 / V026 |
| NFR-003 | W3 / C06 | Two-tenant100job burst queuep95≤10s and no duplicates/starvation;30min steady-state memory bounded per evaluation contract | I027 / E027 / V027 |
| NFR-004 | W5 / C13 | Frozen independent families, baseline/ablation predictions and paired intervals recorded; missing competitor access remains NOT_RUN; no unsupported superiority | I028 / E028 / V028 |
| NFR-005 | W0 / C06 | New flags default off; pure domain dependencies enforced; source/config/schema hashes bind every gate; additive rollback retains history | I029 / E029 / V029 |

## Edge timelines

TL1 lost acknowledgment/retry→one durable result; TL2 profile/source/permission revoked after card or during generation→no stale publication; TL3 two authors switch same head→one winner; TL4 class/account/concept changes during fetch→latest context only; TL5 worker/render crash→resumable job or explicit failure and intact prior revision; TL6 teacher correction/retraction races recompute→canonical trusted projection; TL7 external grade timeout/newer revision→reconciled latest approved value; TL8 dependency/schema/collector unavailable→readiness blocked, never partial green.

## Scope and assumptions

Preserve existing 001/002/E01–E21 and their acceptance restrictions. New learner evidence mechanics are limited to trusted teacher review, diagnosis and an optional anonymous classroom aggregate; no automatic punitive standing or runtime AI grading. Existing per-concept state is reused. No learned L2 training, model promotion, commercial account writes, teacher recruitment or shared deployment is performed by this plan. Local synthetic mechanics and field educational/legal/integration acceptance are distinct. W6 external qualification depends on a selected platform; W0–W5 useful engineering work can proceed independently.

## Success criteria

Next round succeeds only when the fallback execution defect is rejected before publication, the actual teacher workflow and artifacts agree, and semantic harness evidence is fresh. Later waves must meet declared accuracy/feasibility/query/latency gates independently; passing more tests alone is not competitiveness. No runtime acceptance until all applicable real-boundary verifiers and designated reviews exist.

## Algorithm requirements amendment (AR-001–AR-020)

These user-requested clauses refine the original outcomes with explicit scoring/generation/training semantics. Detailed formulas and examples are normative design references in [scoring](algorithms/scoring.md), [curriculum generation](algorithms/curriculum-generation.md) and [model training](algorithms/model-training.md). They do not authorize model training or grading runtime changes in this review turn.

| Clause | Wave / consumer | Observable acceptance oracle | I / E / V |
|---|---|---|---|
| AR-001 | W4 / C11 | No lexical overlap or empty-term rule assigns authoritative points; negation control remains reviewable and blank evidence returns null proposal | I030 / E030 / V030 |
| AR-002 | W4 / C11 | Finite integer ticks sum exactly;200cm matches2m,201cm inclusive tolerance,202cm outside,200s wrong dimension; malformed numbers422 | I031 / E031 / V031 |
| AR-003 | W4 / C11 | Answer hash/revision/codepoint offsets reproduce exact quote; Unicode highlight and teacher/student readback agree | I032 / E032 / V032 |
| AR-004 | W0 / C11 | Lexical result is never MODEL; pending/fallback/suspicious state cannot auto-promote or enter mastery; provider absent does not create a zero grade | I033 / E033 / V033 |
| AR-005 | W4 / C12 | Eligible confirmed recent ratios.8,.2 yield.533; no evidenceUNKNOWN; retraction/replay canonical; class population distinct and independent of display paging | I034 / E034 / V034 |
| AR-006 | W1 / C16 | CurriculumIR verifies actual claim bytes/hash/locators,unique IDs,all references,independent authorized reviewers and graph admission | I035 / E035 / V035 |
| AR-007 | W1 / C16 | Prerequisite closure/topological sequence stable; cycle gives implicated IDs; no invented edges or title-only catalogue merge | I036 / E036 / V036 |
| AR-008 | W1 / C06 | Bounded source packet covers every mandatory outcome/claim/safety span; excess mandatory budget gives explicit incomplete IDs | I037 / E037 / V037 |
| AR-009 | W1 / C06 | SelectedExecutionSpec drives observation mode,groups,resource counts,period schedule and source bindings; independent activity validator rejects mismatch | I038 / E038 / V038 |
| AR-010 | W1 / C05 | DP over reviewed integer bounds/locks gives exact45 each period and deterministic minimum cost; impossible budget422 with no revision | I039 / E039 / V039 |
| AR-011 | W2 / C06 | Every scientific assertion/calculation/safety step binds admitted evidence; unsupported statement rejected; tier operators and criteria align beyond labels | I040 / E040 / V040 |
| AR-012 | W7 / C15 | Both trainers reject nonpublished content before model/tokenizer/output; same reviewed manifest+PUBLISHED admits | I041 / E041 / V041 |
| AR-013 | W7 / C15 | TRAIN/SELECTION/CALIBRATION/SEALED dependence components disjoint including OOS/augmentation/near-duplicates; calibration tools enforce custody | I042 / E042 / V042 |
| AR-014 | W7 / C15 | Task declares any-positive retrieval vs all-label tagging; independent gradient/loss oracle verifies both losses and no-positive anchors | I043 / E043 / V043 |
| AR-015 | W7 / C15 | Training subset explicit; selection/calibration use exact full serving prototype view; omitted-prototype adversary caught | I044 / E044 / V044 |
| AR-016 | W7 / C15 | Checkpoint chosen by preregistered selection-only task rule; independent calibration refit; all seed/failure/cost/gradient traces retained | I045 / E045 / V045 |
| AR-017 | W7 / C15 | Offline/live shared decision yields exact same emitted IDs for scope block,low margin,negative cosine/tie and set-size bound | I046 / E046 / V046 |
| AR-018 | W7 / C15 | Training prototype microbatch gradient/loss matches small full oracle; inference matrix/segment scores match scalar within declared tolerance; peaks measured | I047 / E047 / V047 |
| AR-019 | W7 / C15 | Release binds checkpoint/tokenizer/data/catalog/score policy and actual execution receipt; raw/selective/coverage/OOS/family intervals separated | I048 / E048 / V048 |
| AR-020 | W1 / C06 | Generation output provenance distinguishes TEMPLATE and PROVIDER_DRAFT; bounded failed repair does not overwrite approved revision; no retrieval checkpoint described as generator training | I049 / E049 / V049 |

## Remaining-gap amendment (RG-001–RG-029, 2026-09-11)

The post-gauntlet gap list is specified in [resolution-plan.md](resolution-plan.md), [data-program.md](data-program.md) and [resolution contracts](contracts/resolution-contracts.md). [resolution-obligations.json](resolution-obligations.json) supplements the original49-row ledger with planned RI/RE/RV handoffs, exact rejection behavior, nearest controls and owners. No runtime issue is resolved or certified by this amendment. Historical implementation reports remain scoped to their recorded manifests.

Future data work shall search primary online sources or generate explicitly synthetic candidates, then spawn distinct classification and blind validation agents. Agent consensus never substitutes for two independent qualified human reviews or authentic authorship. Retrieval, learned PRE and grading have separate data/scope gates. Approximately1,200 observations is an acquisition target;60/20/20 alone cannot meet the500 final held-out requirement. The data program resolves allocation choices without inventing a universal statistical minimum.

| Clause | Wave | Required resolution | I / E / V |
|---|---|---|---|
| RG-001 | W0 | R02 O01–O101 semantic audit: Every O01–O101 has a clause/assertion/mutant/surface classification; no missing or duplicate rows | RI001 / RE001 / RV001 |
| RG-002 | W0 | R11 locked environment and jsonschema: Clean uv sync --locked, nonzero drift failure, import and full mapped collection succeed before runtime acceptance | RI002 / RE002 / RV002 |
| RG-003 | W0 | PRE/rubric/performance/LMS routing: Every required consumer has an executable route and mandatory artifact types; empty routes block | RI003 / RE003 / RV003 |
| RG-004 | W2 | PRE card/chips/pruned reasons/Plan B: V2 primary and fallback, all pruned causes and clear-to-current-default render; forced unavailable fallback422 | RI004 / RE004 / RV004 |
| RG-005 | W2 | Context-epoch fencing: Old success/error/finally/poll cannot commit after class/concept/profile/clear/logout or A→B→A | RI005 / RE005 / RV005 |
| RG-006 | W2 | Real independent review checkboxes: Five explicit checks bind exact content/revision; missing422, stale409, self-review403 | RI006 / RE006 / RV006 |
| RG-007 | W2 | Preview/teaching/PDF/DOCX parity: One projection hash and exact activities/tiers/4 groups/materials/PRE appendix survive browser and parsed artifacts | RI007 / RE007 / RV007 |
| RG-008 | W3 | Missing performance runners and unmeasured budgets: PRE/diagnostic runners retain raw cold/warm/load/query samples and reject all breached budgets | RI008 / RE008 / RV008 |
| RG-009 | W3 | R09 pagination and bounded evidence queries: 26 rows page25+1, same scoped snapshot total; profiles≤3 SELECTs and latest5 plus aggregate transfers bounded rows at100k | RI009 / RE009 / RV009 |
| RG-010 | W3 | R07 multi-source graph BFS: Permutation-invariant gaps/shortest paths, mastered gives zero deficits, UNKNOWN/truncation explicit, depth+4 query cap | RI010 / RE010 / RV010 |
| RG-011 | W3 | R08 attempt-aware selection: Unseen eligible secondary gaps precede avoidable completed repeats; deterministic fill/exhaustion | RI011 / RE011 / RV011 |
| RG-012 | W3 | Per-period integer DP: Each period45, locked values preserved, exact squared-deviation optimum and lexical tie; infeasible422/no write | RI012 / RE012 / RV012 |
| RG-013 | W4 | Retraction/correction canonical replay and HTTP lineage: Duplicates/correction/retraction/racing recompute equal independent full replay; paged lineage and student readback bind current watermark | RI013 / RE013 / RV013 |
| RG-014 | W4 | Numeric evaluator persisted-criteria wiring: Persisted target2m/tolerance.01 accepts200/201cm, rejects202cm/200s; changing stored tolerance changes proposal | RI014 / RE014 / RV014 |
| RG-015 | W4 | Unicode highlight and student readback: Exact codepoint quote renders through UTF16 conversion in teacher/student reopened pages | RI015 / RE015 / RV015 |
| RG-016 | W5 | Expert AHP pre-policy-v2 admission: Real independent panel provenance and individual/combined CR<.10; immutable v1 replay | RI016 / RE016 / RV016 |
| RG-017 | W5 | Independent enumeration and held-out comparison: Exact feasible set/score/ties/fallback match no-production-helper oracle; family-held-out metrics and paired intervals retained | RI017 / RE017 / RV017 |
| RG-018 | W5 | Classroom aggregate bridge: ≥10 enrolled/≥80% eligible coverage/≤30days per concept else UNKNOWN and exact v1; no learner IDs/text | RI018 / RE018 / RV018 |
| RG-019 | W6 | LTI1.3 Deep Linking sandbox: Pinned official protocol/registration, one-use state/nonce, correct course durable link and reopened launch | RI019 / RE019 / RV019 |
| RG-020 | W6 | AGS durable reconciliation: Confirmed revision only, timeout readback, newer revision protection and override/retraction REVIEW_REQUIRED | RI020 / RE020 / RV020 |
| RG-021 | W6 | OneRoster stage/preview/commit/readback: Version-pinned separate adapter, complete snapshot/explicit withdrawals, stable scoped external IDs and replay | RI021 / RE021 / RV021 |
| RG-022 | W7 | T01 shared published-content admission: Both trainers reject nonpublished/rights/review failure before model/tokenizer/network/output initialization | RI022 / RE022 / RV022 |
| RG-023 | W7 | T02/T04/T05/T07 prototype/loss/selection/microbatch: TRAIN-only cap; full serving-view selection/calibration; declared task/loss and selection rule; gradient/loss microbatch oracle plus memory diagnostics | RI023 / RE023 / RV023 |
| RG-024 | W7 | T03/T06 ScoreContract, partition custody, promotion registry: Exact emitted IDs across sealed/serving, OOS-inclusive component isolation, actual checkpoint receipt and independent registry activation | RI024 / RE024 / RV024 |
| RG-025 | W1/W2 | Axis-7 science claims and claim digests: Hex64 plus exact bytes; every science/safety/calculation/tier claim supported before publish and artifact approval | RI025 / RE025 / RV025 |
| RG-026 | W7 | Online/generated intake and distinct classifier/validator agents: Read-only source receipts, distinct agents with blind validator commit, human reviews separate; generated remains diagnostic by default | RI026 / RE026 / RV026 |
| RG-027 | W7/W5 | Sample sizes and three data purposes: Frozen design meets≥300 in-scope/≥200 OOS plus independent precision gates; L2 N/M justified; grader program separately authorized | RI027 / RE027 / RV027 |
| RG-028 | W4 | Scoring plateau and human-IRR corpus: Exposed synthetic cases diagnostic; paired task-matched human IRR and uncertainty; authoritative coverage0 before teacher confirmation | RI028 / RE028 / RV028 |
| RG-029 | External | A1–A6 teacher/vendor/security/legal/deployment/independent review: Separate release-bound evidence for every A1–A6; teacher pilot and paired prep-time study preserve failures/uncertainty | RI029 / RE029 / RV029 |
