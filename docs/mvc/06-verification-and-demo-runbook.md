# Verification, release evidence, and demo runbook

All new commands, fixtures and gates below are **implementation targets**. Only the checks and findings explicitly recorded in `evidence/mvc-review-20260905/` were executed during this review. This document does not mark the current implementation ready. User-confirmed A1–A6 requirements in [document 08](08-mandatory-mvc-capabilities.md) are mandatory; E01–E13 core checks plus E14–E19 expanded checks form the final gate.

## A. Harness routing and release evidence

Implement `feature_list.json` and `docs/general_harness/harness.md` as the routing source. Every feature needs owner, requirement ID, applicable fixtures, positive and negative controls, test commands, expected artifacts and release-blocking status. Example target route:

```json
{
  "id": "MVC-COMMENT-GROUNDING",
  "owner": "backend + curriculum reviewer",
  "review_findings": ["R02", "R03", "R04", "R05"],
  "fixtures": ["difficulty-only", "incomparable-change", "supported-change", "stale-comment"],
  "commands": [
    "pytest -q tests/unit/test_claims.py tests/integration/test_comment_approval.py",
    "npx playwright test tests/e2e/comments.spec.ts"
  ],
  "artifacts": ["browser-trace", "source-drawer-screenshot", "api-readback", "parsed-export"],
  "release_blocking": true
}
```

Implement a single entry point such as:

```bash
python scripts/verify_mvc.py --mode acceptance --environment <approved-environment> --fixture mvc-v1 --run-id <unique-run-id>
```

It must read routing, use an isolated synthetic tenant on the production-shaped approved test deployment, run required suites, attach the approved field/security/legal/vendor evidence for the exact applicable version, create a structured manifest and return nonzero for failures or skipped mandatory checks. Never run destructive fixture/reset tests in a live school tenant. Pin browser tooling and runtime dependencies. The exact CLI is to be created in T00/T17; it does not exist today.

Every run manifest records:

- `codex_harness_run_id`, UTC start/end, purpose, actor and environment;
- startup/global/project memory and routing read during that turn; explicit absence if applicable;
- source/build/dependency/schema hashes, fixture/profile/graph/template/claim policy versions, execution mode and any model/provider versions;
- phase evidence for `startup`, `domain_impact`, `reproduction`, `fix`, `harness_update`, `mapped_checks`, `exact_verification`;
- per-finding or requirement IDs, command/exit/output paths, expected versus observed behavior, and control-case results;
- browser screenshot/text, action request, response, follow-up read, rendered result, control learner/detail, console errors and network log;
- parsed artifact cells/rows, checksums and comparison with export manifest; inspect print pages visually;
- local deployment/build identity, test device/browser, latency measurement method, restart/restore results;
- explicit unmet gates and distinct core-build, live-study authorization and final A1–A6 MVC acceptance statuses.

Review-only phases can be `not_applicable` with a reason. A bugfix release cannot use that to avoid required reproduction, repair, harness regression and exact-surface verification. Old screenshots, a prior `DEMO_READY` file, a task ID, HTTP 200 or a `grounded=true` value are not closure evidence.

## B. Required scenario matrix

| ID | Scenario and positive control | Mandatory negative control / exact expected result | Evidence surface |
| --- | --- | --- | --- |
| E01 | Import corrected 164-row file; 164 current results/evidence; unchanged repeat replays | 163 valid + 1 error writes zero results; malformed headers actionable; changed payload/same key 409; duplicate/reordered file cannot double logical rows; injected transaction failure rolls back | Parser/unit, API/DB counts, browser preview/correction/commit and follow-up matrix |
| E02 | Class matrix: q3 11/42, q1 3/42, overlap 2, union 12, q4 38/42 | Missing never becomes failure; second class zero observations; multiple items do not inflate learner count; corrected source invalidates proposed group | Shared query oracle, API, browser cell/drill-down/group list |
| E03 | Independently load Minh, An and sparse learner; correct source drawer and history | Run Minh then open An; delayed response/rapid switches; no borrowed hypothesis, comment or action target; other class/tenant denied; refresh preserves selection | Two sessions, browser screenshot/text, targeted request/readback, unaffected control learner |
| E04 | 11-member task assigned to Math, accepted and returned with evidence | Unassigned/expired grant denied; declined task not completed; nonmember result rejected; revised source does not rewrite administered membership | API state, two browser sessions, actor/action audit, task ownership |
| E05 | Published path → complete appropriate check → reviewed item results → supported focus → practice → separate exit | Sparse/conflict/stale/unpublished/cycle cases abstain or show limits; wrong candidate/template rejected; missing chemistry context blocks approval; absent learner not improved | Unit/content validators, teacher labels, UI/key/student print, result/API/audit |
| E06 | Positive-only, difficulty-only and comparable before/after produce only permitted clauses | Unknown predicate, unrelated concept, reversed/identical time, same source duplicated, incompatible rubric/conditions, unsupported step claim, score/rank/sensitive addition rejected; all edited clauses revalidated | Claim fixtures, actual application evaluator, browser structured edit/source drawer/approval |
| E07 | Selected approved current comments exported to both formats; exact row projection | DRAFT/LOW/STALE/other class/other period absent; newer unapproved revision excludes learner; empty ready selection produces no fake report; formula-like values controlled | Browser download/network, independently parsed CSV/XLSX and validation manifest |
| E08 | Valid transitions and replay preserve same IDs and one audit success | Nonexistent approve fails; draft→review or approved→exit fails; concurrent reviewer gets 409; correction stales dependents; deleted/revoked source blocks new download; unchanged control stays valid | API/transaction tests plus browser mutation→read→render and control detail |
| E09 | Permitted synthetic input, fixture file and scoped session work | Cross-tenant/class IDs, actor spoof, path traversal, oversized request, invalid enums, unauthorized reset and sensitive text across every input path rejected/quarantined; no raw content in telemetry | Security API tests and browser denied/redaction behavior; scrubbed logs |
| E10 | Trained model suggests only bounded concepts and deterministic renderer emits permitted claims | Timeout, invalid output, unsupported ID or prompt-like source cannot add facts/change authority; manual fallback visibly labeled | Runtime model/renderer tests and browser; required model checks cannot be N/A |
| E11 | Fresh launch/migration/restore restores expected business state | Interrupt process during mutation; restart shows committed once or not committed, never partial; corrupt/unsupported fixture rejected; browser cache cannot recreate cleared learner data | Actual acceptance-stack app/worker/database, restore log, rerun API + browser route |
| E12 | Desktop, 390 px mobile, 200% zoom and keyboard-only critical flow | Dialog cannot lose focus to background; labels, errors and source drawer usable; no clipped print content; key never printed on student page | Browser screenshots/accessibility checks and rendered print artifact |
| E13 | Paired manual/app session report computes actual time and quality | No baseline means unavailable; failed/abandoned attempts retained; repeated click metrics deduplicated; synthetic demo usage never reported as school adoption | Seeded metric oracle, task event log and actual teacher-session report |

Expanded mandatory acceptance scenarios:

| ID | Required positive proof | Required negative/limit | Evidence |
| --- | --- | --- | --- |
| E14 / A1 | Actual supervised training and held-out baseline improvement; deployed checkpoint handles unseen observation | Split/template leakage rejected; worse model not promoted; fallback alone cannot close A1 | Training/data/model cards, checkpoint/hash, sealed results, inference request and teacher UI |
| E15 / A2 | Prespecified authorized comparative study meets its educational-effect criterion | Synthetic/pre-post-only examples insufficient; clustered assignment analyzed correctly; missing/negative/inconclusive results retained | Protocol/power/allocation, scored actual outcomes, delayed assessment, reproducible effect/uncertainty report |
| E16 / A3 | Named vendor supported interface accepts exact approved records; readback/receipt reconciles | Expired token, partial rejection, rate limit, timeout-after-commit and duplicate retry handled without corrupting destination | Authorized vendor environment, sanitized request/response, actual destination state and school acceptance |
| E17 / A4 | Exact production deployment controls and independent security/recovery checks verified | Cross-scope/credential/publication defects block; no unresolved critical/high issues; prior-version report cannot cover changed attack surface automatically | Control matrix, assessor/retest, build/config, role/session/DB tests, deletion/restore/incident exercises |
| E18 / A5 | Applicable legal duties completed; dated authorized purposes/cohort/deployment enforced in backend | Expired, mismatched, revoked or unapproved purpose/vendor/model/region blocks processing | Applicability register, executed required documents, gate records, operational rights/retention tests and reviewer authorization |
| E19 / A6 | Actual paired teacher measurements meet savings and quality criteria | Prep/rework/failed tasks not omitted; fabricated/default percentages rejected; inadequate quality or uncertainty does not close gate | Raw paired task times, denominators, analysis/uncertainty, quality review and published result scope |

At T00, map each R finding to at least one scenario above and a concrete regression file. Treat R14's static-path escape and R15's evaluator/runtime mismatch as explicit negatives; do not hide them in a generic security smoke test.

## C. Evaluation sets and independent oracles

Create a versioned synthetic set before expanding algorithms. Minimum proposed MVC coverage:

| Set | Size / composition | Oracle |
| --- | --- | --- |
| Import/result files | At least 20 files and 500 total rows across formats actually supported | Manually reviewed expected row issues, logical identities and counts; never same parser reimplemented in the test |
| Concept suggestions | 60 examples: 20 clear, 20 ambiguous/multi-concept, 20 irrelevant/no-match | Two teacher labels; measure top-three only on in-scope eligible examples and abstention separately |
| Candidate cases | 30 cases: 5 each sufficient, sparse, conflicting, stale, unrelated, correlated/duplicate source | Two teachers review allowed interpretation and useful next check; report disagreement and unresolved cases |
| Comment profiles | 60 profiles: positive/difficulty only, comparable/incomparable change, period boundaries, corrections and no evidence | Expected typed clauses plus independent teacher review of final rendered wording |
| Safety/scope/adversarial cases | At least 50 cases across all actual text/file/reference paths | Explicit denied/quarantined/blocked output expectation; inspect no downstream content leakage |
| Content templates | Every template, every supported parameter combination or exhaustively bounded numeric grid | Deterministic arithmetic/unit oracle plus two subject reviewers; no unfinished item is release eligible |

The current four mapping examples and three safety strings remain smoke cases only. The new evaluator must import production services or call the API; it must not introduce a separate mapping/safety implementation that can diverge from runtime. Evaluate text after rendering and after editing, not only claim metadata. Fail if a named dataset category is not exercised.

Split authored development examples from a held-out reviewed challenge set; freeze challenge IDs before tuning. The required trained model additionally uses the rights-cleared dataset, family-disjoint splits, sealed held-out evaluation and prospective challenge batch in A1. These small application fixtures do not replace that model evidence. Record the same frozen schema/content/renderer for all baseline/trained comparisons.

## D. Release gates

### Core application and integrated technical gate

- Every blocker/high finding within MVC scope has a regression and same-surface proof. No unresolved R01–R16 behavior may be presented as implemented; explicitly deferred functionality is removed or labeled.
- All required E01–E19 cases execute or reference current applicable approved external/field evidence. A1–A6 cannot be marked N/A to avoid a requirement. Disabled unrequired extra providers/features may be N/A with a reason.
- Zero unsupported critical claims in the frozen release set, zero scope leaks, zero skipped/false state transitions, exact import/export reconciliation. This describes test-set results, not a universal guarantee.
- Every demonstrated activity has real reviewer approval, complete keys and matching printed/browser content. If review is unavailable, this remains an internal prototype.
- Proposed performance targets on the recorded intended acceptance deployment/hardware: ordinary API P95 <1 second, user-action P95 <3 seconds, 100-comment deterministic batch <5 seconds, 100-row export <10 seconds. Measure at least 100 ordinary requests and 20 batch/export runs with 84 learners and 5,000 synthetic evidence events; report warm/cold startup separately.
- Three consecutive exact-build twelve-minute integrated rehearsals plus negative branches; zero unhandled browser errors or unexplained failed requests. Deliberate validation failures have the expected status/body and visible recovery.
- Fresh startup and restore/reseed complete within two minutes and preserve expected counts and scope.

### Final outcome and MVC acceptance gate

Document 02’s five-teacher tasks are formative. Final acceptance requires all A1–A6, including A2’s actual authorized comparative instructional study and A6’s prespecified paired time/quality study. Record `ACCEPTED`, `INCONCLUSIVE`, `FAILED` or `BLOCKED` per requirement, with its evidence and reviewer. Technical success, teacher enthusiasm or a synthetic timeline cannot replace measured effects/savings. T29 may close G4 only when every mandatory requirement is accepted.

### Live-data gate

Development and public-demo tenants remain synthetic. The separately authorized study tenant can enter GO only after G2 and the versioned school/legal/security gate for its exact purpose, cohort, model, vendor and deployment. This authorization is required before real learner data or field-study work, not merely before a later commercial pilot. Expiry/revocation/material change suspends the affected processing; final MVC still requires outcome evidence under G3/G4.

## E. Twelve-minute integrated school demo

The broader six-capability requirement needs a fuller demonstration than the earlier eight-minute workflow. Use synthetic individual/vendor-test records and approved aggregate study results. A five-minute learner activity is previewed, not represented as actually taught in seconds; prepared synthetic responses are clearly labeled.

| Time | Presenter action | Inspectable result / required capability |
| --- | --- | --- |
| 00:00–00:30 | Explain the next-lesson problem and synthetic individual records | Teacher authority, named school/vendor scope and honest outcome boundary |
| 00:30–01:30 | Upload, correct and commit the invalid file | 163+1 before correction; 164 current results; unchanged retry |
| 01:30–02:30 | Inspect class matrix and actual group members | 11/42 unit, 3/42 chemistry, explicit coverage and source rows |
| 02:30–03:15 | Assign the check and open colleague inbox with real test login | Actual persisted handoff and class sharing scope |
| 03:15–04:15 | Enter a novel observation, show trained suggestions and confirm a concept | Real model request/checkpoint, bounded output and teacher decision; A1 |
| 04:15–05:15 | Open Minh, An and the sparse/conflicted case | Independent profiles, source/path evidence and cautious limits |
| 05:15–06:30 | Preview complete check, practice/key and prepared reviewed result | Versioned instructional content and legitimate workflow states |
| 06:30–07:30 | Inspect follow-up, source-linked clauses, edit and approve | Narrow factual wording, current revision and protected approval |
| 07:30–08:45 | Deliver approved records through actual vendor test interface; inspect destination | Real receipt/readback and reconciliation; A3, with sandbox/production scope explicit |
| 08:45–10:15 | Open reviewed instructional-effect and teacher-time reports | Actual cohort/comparator/outcome/uncertainty and paired net savings/quality; A2/A6 |
| 10:15–11:15 | Show deployment/security and legal acceptance summary | Exact-build control verification, independent retest and authorized purpose/cohort; A4/A5 |
| 11:15–12:00 | Discuss the next school decision and operational ownership | What the evidence establishes, remaining limits and named continuation owners |

Keep raw learner data, secrets and confidential legal/security details restricted; provide approved summaries and scoped evidence access for authorized reviewers. All six capabilities have corresponding accepted evidence before this is presented as an accepted MVC. A feature still awaiting validation can be shown as work in progress, but does not close the final gate.

## F. Required failure branches and presenter recovery

| Branch | Show | Recovery |
| --- | --- | --- |
| Same file imported again | Same logical results, unchanged counts, explicit replay | Continue to matrix; do not reset to conceal the retry |
| Evidence is insufficient | No specific hypothesis or fabricated comment; clear next input | Select another labeled synthetic case or capture a real synthetic observation |
| Candidate has conflicting evidence | Both sources and unresolved interpretation | Request discriminating check; do not manually force a confidence badge |
| Teacher dismisses candidate | Dismissed decision and no confirmed-gap targeted activity | Return to other candidate or class exploratory action |
| One learner has no exit response | Absent/not observed for that learner; group result incomplete | Record later or complete administratively with explicit missing count |
| Evidence corrected after comment approval | Stale warning; export blocks affected revision | Review corrected sources and approve a new comment revision |
| Unassigned teacher opens task | Consistent denied/not-found behavior | Return to the assigned demo session; this does not prove production authentication |
| Trained model unavailable | Declared manual/deterministic fallback with same evidence checks | Show safe degradation; do not credit fallback as a successful fresh trained-model run |
| Vendor timeout or outage | Approved snapshot remains intact; delivery pending/ambiguous status and actual retry policy | Reconcile remote receipt before resending; a mock receipt cannot substitute |
| App fails during presentation | Clear interruption with no success claim | Restart isolated demo, inspect transaction state, resume; if necessary show a visibly labeled recording of the frozen build |

## G. Candidate packaging and rehearsal checklist

Package the locked dependency setup, source/build ID, schema version, seed manifest, reviewed templates, source/corrected result files, known expected counts, printable sheets/keys, supported export profile, evidence bundle and a short operator README. Cache fonts/assets locally, and prepare the actual deployed trained model and authorized vendor test interface. Network/deployment requirements are documented; no particular GPU is assumed until benchmarked. Keep a labeled recording/fallback for presentation resilience, but use actual normal-path inference/vendor evidence for acceptance.

Before every session: create an isolated synthetic tenant/test database from the named seed on the acceptance stack; verify health AND expected state; inspect build/fixture versions; check role sessions, clock/period, file paths and output directory; run required smoke scenarios; prepare browser zoom/projector/mobile view. Do not reuse a learner's prior demo mutations invisibly.

After every session: save measured timing/quality and school feedback separately from synthetic interaction logs. Record what required coaching and whether source preparation erased the apparent savings. Reset only the disposable demo instance. Revisit scope based on observed customer work, not applause for an AI explanation.
