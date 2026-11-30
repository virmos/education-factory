# Demo gauntlet — 6 September 2026

Objective: improve visual presentation, technical behavior and correctness until the synthetic teacher workflow withstands a repeated browser gauntlet and makes a compelling, evidence-backed demonstration. The objective remains active; this is the first implementation loop, not a claim of competitor superiority or accepted school MVC.

## Audience confirmed in this turn

Teachers, school leaders and technical evaluators. Lead with the classroom task, then expose source/revision, scope, negative-control and export evidence on demand. Do not make the opening screen an engineering dashboard. School leaders should see actual coverage and review boundaries; operational click counts are not adoption or learning outcomes.

## Competitive reference and intended distinction

MagicSchool publicly presents integrated planning, assessment and feedback tools, reusable resource context and workflow navigation ([teacher platform](https://www.magicschool.ai/magicschool), [back-to-school workflow](https://www.magicschool.ai/back-to-school)). Brisk documents teacher inspection of student work and feedback ([official help](https://help.briskteaching.com/hc/en-us/articles/39593067925396-How-do-I-view-student-work-and-Brisk-Boost-s-feedback)). These official pages were searched this turn; this was a published-capability comparison, not a hands-on competitive benchmark.

Our design hypothesis is to make one concrete KHTN task exceptionally inspectable: identify who needs another check, open the exact source, review the check and practice, then approve a source-linked comment and verify its export. Broad tool count, AI generation speed, school learning gains and competitive superiority are not demonstrated here. Teacher walkthrough evidence is still needed to establish whether the presentation is more compelling in practice.

## Loop 1: named risks and changes

- **False savings:** a new control adds 100 failed or abandoned app tasks to an otherwise favorable paired comparison. Before the fix, the criterion still succeeded. The analyzer now makes incomplete workflow accounting explicitly inconclusive for the criterion, preserves excluded effort and missing-time counts, and rejects duplicated failed rows. Complete-pair statistics remain labeled descriptive. This does not implement a complete field study analysis or resolve independent study acceptance.
- **Hidden teaching story:** a new scoped classroom briefing presents authoritative distinct learner counts, observation coverage with student-question denominators, missing observations, the largest group requiring another check, and direct source drilldown. Missing observations are never relabeled incorrect answers; overlapping groups are never summed as distinct pupils.
- **Stale same-scope response:** the new browser gauntlet holds an old response, completes a newer one, then releases the old response with a sentinel count. It failed before the request-version guard and succeeds afterward. Assessment changes clear the previous briefing and actionable table while loading.
- **Visual hierarchy and access:** navy sidebar, compact class picker, clean metric row, dark teaching-focus card, accessible skill bars and compact workflow navigation. Source actions use existing authorized dialogs. Existing desktop/zoom/mobile/keyboard checks are rerun against these changes.

The dashboard is a projection of the existing scoped API response, not an additional or cached data source. No learner claims are inferred by a model. Frontend labels distinguish synthetic content and missing school acceptance.

## Gate and failure policy

Unit controls protect denominator and analysis correctness. The browser briefing route protects exact API-to-display parity, visible source navigation, older-response rejection, class transitions and logout clearing. E02 now mandates both. E13's negative control explicitly names excluded effort and duplicate failures. The complete routed harness protects related imports, reporting, worksheets, scope, recovery and accessibility. A failure blocks the affected demo claim; retain the failed output and fix the behavior before rerunning. Do not suppress failed routes or mark external A1–A6 complete.

## Work remaining for the next loop

1. Implement trustworthy task measurement with active versus elapsed time, failure/abandonment, scope binding and a paired manual workflow; do not treat event counts or request latency as teacher labor.
2. Improve source/check/comment continuity, empty/error/loading states and presentation navigation based on another fresh browser walkthrough.
3. Build a reproducible presentation package and rehearse the short story on the final source/fixture/config manifest, including failure recovery and parsed exports.
4. Collect independent adult fictional-case walkthrough feedback when participants are available; competitive impressiveness remains a design hypothesis until that evidence exists. No outreach is authorized by this goal.
5. Keep ML experimental/unpromoted and school/vendor/security/legal/outcome acceptance separate. Those external records remain unmet.

## Evidence

Current run context: `evidence/codex-demo-gauntlet-20260906-01/run.json`. Retained failures: `timing-fail-first.log`, `briefing-fail-first-v2/overview.json`. The initial browser runner off-screen click timeout is separately retained in `briefing-fail-first.log`; scrolling to the control before the actual click corrected the runner, not product behavior.

Full unit/integration suite: 231 passed with one dependency deprecation warning. The live synthetic preflight returned READY_FOR_SYNTHETIC_DEMO with 16/16 checks. Final routed counts and source/artifact hash verification are recorded below after completion.

Final routed run: 37 zero-exit commands; 11 VERIFIED routes and 8 BLOCKED mandatory external/partial routes; no FAILED route. Source was unchanged during the run and every final source, command log and recorded artifact hash was checked against the manifest. Technical_success remains false and MVC acceptance remains UNMET. These results validate the implemented loop, not the whole active goal.

## Loop 2: measurement and continuity

The second loop closed the two highest-risk demo gaps from Loop 1. A small
client-side task clock now records active time separately from wall-clock time,
pauses while the tab is hidden, starts idempotently, clears on scope changes and
records scoped abandonment on dialog close. Successful saves, reviews,
corrections, handoffs and exports close the corresponding clock. The browser
timing rehearsal proves a timed `TASK_ABANDONED` event followed by a fresh start,
with content-free telemetry metadata. This is instrumentation for a future
paired workflow study; it is not a teacher-time result.

The source drawer now offers a direct continuation into the same learner's
profile. The E02 browser route verifies the eight-step path: exact API projection,
distinct-group drilldown, authoritative source readback, source-to-learner
continuation, stale same-scope response rejection, class switching and logout
clearing. Worksheet download telemetry also uses privacy-safe `pupil|teacher`
codes; the first loop-2 run caught and retained the server's rejection of the
literal `student` value before the fix.

Fresh evidence is retained in
`evidence/codex-demo-gauntlet-20260906-02-final/checks.json`,
`E02-3-artifacts/overview.json`, `E13-1-artifacts/task-timing.json` and
`evidence/codex-demo-gauntlet-20260906-02/readiness-final.json`. The final routed
run executed 38 commands across 19 routes: 11 VERIFIED routes, 8 explicitly
BLOCKED routes and no FAILED route.
The local readiness check is 16/16 and the full suite is 237 passed with one
dependency deprecation warning. E13 remains BLOCKED because its paired study
and remaining mandatory surfaces are not implemented; E10 and E14–E19 retain
their declared experimental, external or unimplemented gates.

The next work is to package and rehearse the eight-minute story on the final
manifest, gather independent fictional-case walkthrough feedback, and complete
the authorized evidence needed for MVC: reviewed curriculum and held-out model
evaluation, a paired teacher workflow study, school approval, production
security/legal review, deployment controls and any real vendor handoff. The
visual and technical polish is ready for a truthful synthetic demonstration;
competitive superiority and school acceptance remain hypotheses.

## Loop 3: presentation focus and defensive projection

The third loop added a reversible **Chế độ trình bày** toggle to the live
workspace. It keeps the class briefing, focus card and evidence path visible
while hiding operational measurement; the banner states that the data remains
fictional, and the toggle restores the inspection surface without a reload. A
new evidence spine makes the intended story explicit: source work → priority
group → teacher confirmation. Both desktop and focused browser checks exercise
the behavior, with the presentation screenshot retained beside the normal one.

The overview projection now treats malformed or missing counts defensively:
roster and concept arrays are optional, counts are non-negative integers,
observed values cannot exceed eligible cells, difficulty cannot exceed observed
cells, and meters are bounded before rendering. This prevents a partial response
from becoming a polished but false classroom claim. A clock-boundary regression
also guarantees rounded active time never exceeds rounded elapsed time. Seven
focused projection and task-clock tests pass, and the full suite is now 239
passed with one dependency warning.

Fresh loop-3 evidence is under
`evidence/codex-demo-gauntlet-20260906-03/`,
`evidence/codex-demo-gauntlet-20260906-03-overview-final/` and
`evidence/codex-demo-gauntlet-20260906-03-final4/`. The final routed verifier
again executed 38 commands across 19 routes: 11 VERIFIED, 8 declared BLOCKED
and 0 FAILED. This improves the demo's clarity and failure posture; it does not
change the external MVC gates or establish competitive superiority.

## Loop 4: algorithm observatory and real algorithm improvements

The synthetic workspace now links to `/algorithm-lab.html`, a responsive,
separate presentation surface for recorded neural retrieval, source-confirmed
extractive answers, measured indexing, prerequisite graphs and a CAP simulator.
The page explicitly separates recorded measurements, browser calculations and
simulation. It does not mount real learner records or enable a model in the
classroom workflow.

Two algorithm changes affect existing application/development code:

- BM25 builds inverted postings with precomputed term contributions, instead of
  inspecting every document's term counter for every query. It still allocates
  the complete score vocabulary for existing RRF consumers, including zero
  scores. Query time is O(N + matching postings), not falsely advertised as
  independent of catalog size. Independent scan parity and a no-scan sentinel
  protect the optimization. Build time/memory tradeoffs remain relevant.
- Prerequisite traversal uses deterministic breadth-first search. The retained
  fail-first counterexample has both a long-first diamond and a two-edge cycle.
  The old implementation returned the target and a longer path. The new one
  never returns the target, chooses shortest paths within the existing three-edge
  bound and uses stable adjacency ordering. Existing evidence snapshots are not
  rewritten. Sorting adjacency costs O(E log E); traversal is O(V + E), with
  path-copy work bounded by the small depth limit.

`benchmark_algorithm_lab.py` records the interpreter/platform, five source hashes,
original fictional corpus, nine warm timing samples after one warmup, score parity
at 1k/10k/50k documents, and real PostgreSQL query plans before/after a composite
B-tree. Its 100k rows live only in a session-local temporary table. It retains
exact 20-row query output, planner-selected index use, index build time and bytes.
SQL elapsed samples include driver/EXPLAIN overhead and are not capacity claims.
The index has storage and write-maintenance costs. See
[PostgreSQL index types](https://www.postgresql.org/docs/current/indexes-types.html).

With `--neural`, the benchmark runs the cached multilingual E5-small transformer
on CPU, records all checkpoint-file hashes and exposes actual cosine, lexical
and RRF scores for four authored demonstration questions. The high-heels query
is deliberately retained as a disagreement: lexical top-one is pressure, dense
top-one is buoyancy, fusion top-one is area. The UI names that disagreement and
requires explicit source confirmation for any excerpt; changing query or source
clears it. The displayed target is an author's fixture label, not a verified
learner diagnosis. The stock-price query's abstention is explicitly a curated
scenario, not evidence of a general scope classifier. This is source-confirmed
extractive answering, not unrestricted LLM-generated RAG. No accuracy claim can
be inferred from these four queries.

The CAP panel models a single writer and two replicas. A cut followed by a write
then an isolated read demonstrates either CP refusal or an AP stale read.
Healing converges; reset clears history and restores CP. The bounded model test
checks 7,776 schedules of length five, including intermediate states and input
immutability. This is educational simulation, not live distributed fault injection
or proof of system consensus. During partitions, strict consistency and availability
cannot both be guaranteed in the theorem's model; see
[Gilbert and Lynch's publication list](https://www.comp.nus.edu.sg/~gilbert/biblio.html).
The existing application still uses PostgreSQL transactions, version checks and
outbox retries; outbox delivery does not guarantee database write availability.

The read-only report API is synthetic-only and rejects missing or source-stale
reports. Install a measured artifact explicitly after generating it:

```bash
PYTHONPATH=.:src .venv/bin/python scripts/benchmark_algorithm_lab.py --local --neural \
  --output evidence/UNIQUE_RUN/benchmark.json
cp evidence/UNIQUE_RUN/benchmark.json .local/algorithm-lab.json
```

E20 routes the oracle/model tests, fresh benchmark and browser gauntlet. The
browser covers main-workspace navigation, API-to-metric parity, explicit source
confirmation and clearing, abstention, graph paths, CP/AP/healing/reset, mobile
layout, screenshots, console/network and report-fetch failure. E05 and E14
retain the existing application graph and retrieval checks. External acceptance
and competitive superiority remain unproven. New source and result evidence is
under `evidence/codex-demo-gauntlet-20260906-04-algorithms/`.

Loop-4 final verification: 244 tests passed with one dependency deprecation
warning. `codex-demo-gauntlet-20260906-04-final2` executed 41 zero-exit commands,
12 VERIFIED routes, 8 explicitly BLOCKED routes, zero FAILED. Its source,
command and artifact hashes were independently rechecked. E20's final browser
report has 18 successful assertions and no console/page errors. Two local
benchmark runs measured roughly 18–21x BM25 query speedup and 36–42x SQL elapsed
ratio; the UI displays the explicitly installed first run and its timestamp.
These ratios apply only to the disclosed synthetic warm sequential workload.
Readiness remains 16/16; MVC acceptance is UNMET and the broader goal is active.
