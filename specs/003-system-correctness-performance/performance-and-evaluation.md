# Performance and algorithmic evaluation contract

All numeric gates below are targets. This planning turn measured no production latency or pedagogical effectiveness. Do not convert the historical 494 tests or a six-strategy vector replay into competitive performance.

## Workload and instrumentation

Each run records commit plus dirty source hashes, lock/environment hashes, DB schema/config, CPU/RAM/process count, fixture seed/hash, policy version, request mix, clock/RTT and cold/warm state. Record SQL count/time, pool wait, transaction/lock wait, pure solve time, serialization/payload size, HTTP latency, UI render time, job queue/service time and provider attempts/cost separately. Generate an arrival schedule independent of prior response completion; retain scheduled-arrival and request-start latencies so queuing is not hidden. Failed/timed-out requests remain in denominators.

PRE baseline: 1,000 measured requests, 20 authenticated sessions, 2 tenants, 10 active classes per tenant; alternate 45/90-minute, 1/30/32/60-seat and sparse/full resource fixtures. Include 10% stale/revoked/invalid cases with exact expected statuses, no LLM calls. Warm up separately (100 requests), also report first-request/cold results without discarding them. Three full repetitions on the same manifest; report every run. Sweep 1/5/20/40 sessions for saturation discovery; only 20-session gate is a proposed commitment.

| Gate | Target and measurement | Failure response |
|---|---|---|
| Pure PRE | p95≤5ms; exact canonical output and feasibility; repeated 10,000 fixed contexts | Profile first; never weaken feasibility or drop outputs |
| PRE HTTP | valid-request p95≤200ms, p99≤400ms, unexpected error rate 0% in qualification workload; intentional 4xx counted separately | Block rollout; identify pool/query/lock/serialization bottleneck |
| Teacher card | p95≤500ms from last input change through 150ms debounce + configured 100ms RTT to rendered usable controls | Trace request count and context fencing; avoid caching authorization |
| Profile list | page size 25, total/count stable, ≤3 data SELECTs excluding fixed auth/session setup across 10/1,000/10,000 profiles; p95≤200ms | Replace per-item reads with joined batch and scoped count; explain plans mandatory |
| Graph | ≤depth+4 data SELECTs (depth=4), capped traversal 2,000 nodes/10,000 edges, explicit truncation; p95≤200ms on 10,000-node stored graph at 20 sessions | Batch adjacency and mastery; cap work visibly; no invented deficit |
| Mastery recompute | O(1) result-row transfer for latest-five + lifetime aggregate, p95≤200ms at 100,000-event fixture | Index/filter by admitted evidence; evaluate maintained aggregate only if DB scan dominates |
| Mixed queue fairness | two-tenant 100-job bounded burst with fixed synthetic generation/export adapters, queue p95≤10s, zero duplicate publish, no one-tenant starvation after capacity release | Separate admission/capacity issue from model time; preserve jobs and report backlog |
| Stability | 30-minute mixed test, bounded caches with declared entry/byte cap; steady-state RSS growth≤10% between final two ten-minute windows | Disable cache/flag; retain complete trace |

List and graph query budgets count application data SELECTs, excluding a measured fixed authentication overhead. Record both numbers to prevent hiding work in helpers. Use EXPLAIN (ANALYZE, BUFFERS) only on isolated fixtures. Proposed indexes follow actual query plans; do not add every possible composite index. First optimize demonstrated N+1/full-result reads. Cache only immutable inputs/results keyed by tenant/class/profile+annotation+policy+aggregate hashes and source mode, bounded by size; always recheck current permissions and expiry at consume/publish. No global cache of actor-authorized cards.

Generation/provider real-world service time is NOT_BASELINED. Fixed templates and fake-provider burst tests prove queue mechanics only. Before a provider-backed release, freeze timeout/token/attempt/cost budgets against actual provider settings, run true worker-backed latency tests and report p50/p95/p99 with timeout/unknown-cost rates. No fabricated provider SLO.

## Correctness and deterministic algorithm oracle

- Independent enumerator accepts only hard-feasible candidates; compare exact feasible set, factor integers, chosen ID and tie order (-score, transition minutes, ID). Reordering input dictionaries/catalog insertion never changes canonical output.
- Exhaust 1..60 seats and valid layout/block cases, 45/90 minutes, inventory boundary count−1/count/count+1. Every required seat appears once, group bounds/roles and resource basis are respected. Explicitly invalid profiles are rejected, not repaired.
- Metamorphic controls: removing resources never creates a formerly infeasible strategy; disabling movement cannot enable movement-required work; fallback excludes primary and independently re-prunes changed inventory. Score monotonicity assertions apply to a candidate's own factor/score; do not assert global rank invariance without fixing other candidates.
- Time allocator preserves locked slots and per-period 45 totals. Legacy example 5/12/10/10/8 with Explore locked15 must preview5/15/9/9/7; do not use equal division that silently changes the intended objective. Unallocatable minima produce422 and zero revision changes.
- Graph oracle: all-mastered, missing evidence, cycle, diamond, deep chain, disconnected targets and target permutations. Use best depth per node and deterministic shortest path; separately retain target provenance. A cap emits truncation. UNKNOWN is not a measured zero or claimed bottleneck.
- Item selector ranking is explicit tuple: admissible active item, gap priority, unseen/recent-completion penalty, requested difficulty fit, stable ID. Eligible secondary gaps fill empty bottlenecks. Report eligible fill rate=100% where inventory permits, duplicate IDs=0, avoidable repeats=0 on deterministic fixtures.

## Pedagogical and competitor evaluation

Phase A mechanics: synthetic exhaustive/mutation fixtures. Required feasibility violations=0, unsupported explanation claims=0, cross-tenant leaks=0. These are engineering controls, not evidence of learning gains.

Phase B expert ranking: begin with at least 30 independently authored lesson-context families, stratified across factual/conceptual/procedural/metacognitive content, layouts, support levels and resource constraints. Thirty is a pilot corpus, not an adequate universal sample. Keep panel calibration families disjoint from held-out families. Blind two qualified reviewers to policy identity; retain individual ranks, disagreements and adjudication. Report nDCG@3, pairwise preference agreement, feasible-choice rate, fallback acceptability and teacher correction burden. Baselines: existing v1, simple feasible-rule baseline, proposed expert policy, aggregate-ablation policy. Use paired family bootstrap 95% intervals; release requires zero feasibility regressions and no material worsening of correction burden. A superiority claim requires lower confidence bound above zero on the preregistered primary measure, not one point estimate.

Phase C teacher workflow: at least 5 adult teachers for an initial usability pilot (not population efficacy), randomized/counterbalanced equal-context tasks. Include setup, context entry, generation, checking/correction, review and export. Initial local usability target: ≥4/5 complete independently; stale/no-feasible state explained correctly; report all failures. Preparation-time improvement target: median paired reduction≥20% against the existing workflow, with confidence interval and content-quality non-inferiority; inadequate power/inconclusive interval cannot establish advantage. Pre-register any broader study size using observed variance and independent schools before collection.

Commercial comparison uses the same allowed inputs/time limits/export requirements; preserve missing-product/access cases. Algorithmic quality, authoring usability, interoperability and learning outcomes are separate columns, never a single invented competitiveness score. No new learning-outcome claim without an authorized study and field acceptance.

Policy admission: AHP matrices CR<0.10 plus real panel identities/method/dissent/hash; arithmetic provenance alone does not validate pedagogical efficacy. Learned L2 remains denied until approved minimum event/context counts, independent holdout, power/design and registry promotion exist. Expert policy remains baseline if any condition is absent.

## Algorithm evaluation amendment

[Training design](algorithms/model-training.md) defines exact objectives and score-policy parity. [Generation design](algorithms/curriculum-generation.md) defines bounded DP and source-coverage oracles. [Scoring design](algorithms/scoring.md) defines numeric/anchor/trusted-evidence fixtures.

Add benchmark dimensions: criterion count/answer length/Unicode offsets and restricted-expression caps; activity count4/9/18,period45/90 and locked/minimum conflicts; source passages/prototypes10/100/1,000 with fixed token budget; retriever batch1/8/32 and catalogue43/1,000 concepts. Measure training peak memory and token/sample throughput separately from frozen-inference latency. New generator/scorer/provider budgets remain unqualified until manifest-bound measurement; existing PRE budgets do not apply to arbitrary inference.

Scoring reports exact tick error, criterion agreement, false award/deduction, anchor validity and review coverage. Generation reports mandatory outcome/source/safety coverage, unsupported claims, constraint violations, cognitive-demand review and teacher correction time. Retrieval reports raw and selective metrics with all-label metrics only for that declared task. No average metric masks a critical science/safety or authority violation. Frozen historical scores remain diagnostics and are not rerun as a newly sealed holdout.

## Remaining-gap measurement and corpus handoff

Implement the proposed benchmark_pre.py and benchmark_diagnostics.py with [resolution-plan.md §4](resolution-plan.md#4-w3--deterministic-algorithms-and-measured-budgets-rg-008012) and BenchmarkReceipt in [resolution contracts](contracts/resolution-contracts.md). Existing budgets remain unmeasured by this authoring turn. [Data program](data-program.md) defines denominator-aware sample planning, family/author clustering, independent human IRR and a proposed uncertainty admission rule to freeze before qualification. Teacher pilot/field/A1–A6 evidence remains separate from local or agent-generated diagnostics.
