# Requirements Checklist — Web Science

**Status**: Draft
**Purpose**: prove that every requirement has a scenario, an evaluator, and a
disposition. A checked box without evidence is not a pass.

---

## 1. Source-question closure

| Q | Decision | Requirement | Scenario | Evaluator | Status |
|---|---|---|---|---|---|
| Q1 | `02-product-decisions.md` §Q1 | FR-100–104 | Public/class host routing, rights revocation | T801, T406 | Open |
| Q2 | §Q2 | FR-070 | DOCX/XLSX/Forms import | T701, T702 | Open |
| Q3 | §Q3 | FR-074, FR-075 | LO/SE approval, blueprint coverage | T003, T704 | Open |
| Q4 | §Q4 | FR-040–045 | Result → 3 actions | T302, T303 | Open |
| Q5 | §Q5 | FR-001, FR-002 | Same item via both paths | T108, T-01 | Open |
| Q6 | §Q6 | FR-100–104 | Guest and class paths | T401–T407 | Open |
| Q7 | §Q7 | FR-006, FR-007 | Archetype mandatory; scoring path | T108, T703 | Open |
| Q8 | §Q8 | FR-005, FR-040 | Phenomenon and progression | T501–T507 | Open |
| Q9 | §Q9 | FR-026, FR-110 | Player, media fallback, a11y | T503–T506 | Open |
| Q10 | §Q10 | FR-001–008 | Modular monolith reuse | T101–T114 | Open |
| Q11 | §Q11 | FR-055–060, FR-112 | Photo safety, privacy | T601–T608, T802 | Open |
| Q12 | §Q12 | All P1 slices | Phased delivery | T201–T707 | Open |

---

## 2. Functional coverage

| Requirement | Scenario | Negative control | Evaluator | Status |
|---|---|---|---|---|
| FR-001 one item, many links | Both paths resolve | Unmapped item excluded | T108 | Open |
| FR-002 dual query | Class and open list | Internal item absent from open | T402 | Open |
| FR-003 publish validation | Incomplete item blocked | Key missing → block | T703 | Open |
| FR-004 immutable versions | Edit creates v2 | v1 unchanged after edit | T102 | Open |
| FR-005 typed content graph | Phenomenon + concept + LO | Orphan entity rejected | T107 | Open |
| FR-006 mandatory archetype | Publication requires one | Unknown archetype → block | T108 | Open |
| FR-007 item types | Each type renders and scores | Invalid contract → 422 | T111 | Open |
| FR-008 rights default | Public requires cleared | Unverified → internal only | T008, T406 | Open |
| FR-020 session intent | Class and open sessions | Unknown intent → 400 | T109 | Open |
| FR-021 local save | Offline write | Network loss → local | T207 | Open |
| FR-022 resume | Reload resumes | No duplicate | T110 | Open |
| FR-023 one canonical response | Replay | Divergent → 409 | T110 | Open |
| FR-024 no grade | Result | No score field | T303 | Open |
| FR-025 insufficient evidence | n < 3 | No percentage | T112 | Open |
| FR-026 pinned version | Assignment serves v1 | Retired v1 → 409 | T201 | Open |
| FR-027 media fallback | Poster/text | CDN failure | T505 | Open |
| FR-028 mechanism reveal | Claim first | No mechanism in payload | T-26 | Open |
| FR-030 deterministic objective | No model call | Stub asserts zero | T111 | Open |
| FR-031 rubric evidence | Criterion evidence | Low confidence → review | T205 | Open |
| FR-032 review routing | Summative | No auto-admit | T206 | Open |
| FR-033 immutable evidence | Append | Update rejected | T104 | Open |
| FR-034 idempotent scoring | Replay | No double evidence | T113 | Open |
| FR-035 supersession | Correction | Old row retained | T112 | Open |
| FR-036 practice vs assessment | Two tracks | Practice not in report | T206 | Open |
| FR-037 no third spine | Reuse existing | No new admitted table | T106 | Open |
| FR-040 max 3 actions | Advice | 4th rejected | T302 | Open |
| FR-041 reason and fallback | Every action | Missing anchor → card | T303 | Open |
| FR-042 reading anchor | Specific page | No anchor → explicit | T301 | Open |
| FR-043 no repeat extend | Dedupe | Completed → alternate | T302 | Open |
| FR-044 ask action | Composer | No correct answer required | T304 | Open |
| FR-045 deterministic advice | Same snapshot | Replay | T305 | Open |
| FR-046 unscored skill log | Observation/question | Not in mastery | T304 | Open |
| FR-055 upload limits | 10 MB | 11 MB → 413 | T601 | Open |
| FR-056 moderation before model | Safe gate | Unsafe → no model | T603 | Open |
| FR-057 no identity | Validator | Identity field → reject | T604 | Open |
| FR-058 AI label | Three questions | Label present | T605 | Open |
| FR-059 consent | Visibility | Private default | T605 | Open |
| FR-060 budget/rate limit | Cap | 429/503 | T601, T608 | Open |
| FR-061 photo consent | Upload | No consent → photo disabled | T601, T-23 | Open |
| FR-070 import adapters | DOCX/XLSX/Forms | Unsupported → 415 | T701, T702 | Open |
| FR-071 candidates only | Import | No publish | T703 | Open |
| FR-072 validators | 10 rules | Blocking vs warn | T703 | Open |
| FR-073 human reviewer | Publish | No reviewer → block | T706 | Open |
| FR-074 LO/SE approval | Syllabus | Unapproved → no blueprint | T003 | Open |
| FR-075 blueprint | Coverage | Uncovered cell listed | T704 | Open |
| FR-076 retirement | Retire | Historical readable | T107 | Open |
| FR-090 assign | Teacher | Class scope | T201 | Open |
| FR-091 class insight | Aggregate | No child ranking | T204 | Open |
| FR-092 review | Rubric | Comment visible | T205 | Open |
| FR-093 teacher answer | Question queue | Optional | T606 | Open |
| FR-100 tenant isolation | RLS | Cross-tenant 404 | T106 | Open |
| FR-101 guest session | No account | Rate limit | T401 | Open |
| FR-102 merge once | Idempotent | Second → 409 | T404 | Open |
| FR-103 public cleared only | Catalogue | Internal absent | T402 | Open |
| FR-104 takedown | Revocation | 410 within 60 s | T406 | Open |
| FR-105 class join | Code + PIN | Code alone no roster | T-25 | Open |
| FR-110 WCAG AA | Five surfaces | axe + manual | T506 | Open |
| FR-111 language | `lang` attributes | Vietnamese default | T506 | Open |
| FR-112 no PII in logs | Telemetry | Grep + test | T802 | Open |
| FR-113 deletion | Request | Receipt | T607, T809 | Open |
| FR-114 data-protection gate | Real learner data | Blocked until DPIA/consent/DPA | T-23 | Open |

---

## 3. Non-functional coverage

| Requirement | Evaluator | Evidence | Status |
|---|---|---|---|
| NFR-001 latency | T803 | Load report | Open |
| NFR-002 AI latency | T604 | Provider timeout test | Open |
| NFR-003 availability | T804 | Restore/failover drill | Open |
| NFR-004 offline 30 min | T207 | Browser offline test | Open |
| NFR-005 accessibility | T506 | axe + manual | Open |
| NFR-006 privacy | T602, T802 | EXIF test, log scan | Open |
| NFR-007 cost | T705 | Budget report | Open |
| NFR-008 observability | T802 | Trace id on every path | Open |
| NFR-009 compatibility | T506 | Browser matrix | Open |
| NFR-010 localization | T506 | String audit | Open |

---

## 4. Failure timelines

| Timeline | Test | Expected |
|---|---|---|
| TL-01 scoring timeout | Provider stub sleeps | 202 pending; retry; no duplicate |
| TL-02 moderation crash | Kill worker | No vision call; quarantine retained |
| TL-03 offline conflict | Two tabs | One canonical; both audited |
| TL-04 index publish fail | Mock index | Item readable by ID; search catches up |
| TL-05 transcode fail | Corrupt media | Poster/text fallback; item completable |
| TL-06 rights revocation | Flag change | Public 410 within 60 s |

---

## 5. Checklist rules

1. A requirement cannot be marked pass without an evaluator result.
2. A negative control is mandatory for every authorization and validation rule.
3. A screenshot is not evidence for a browser-required flow; the request/response,
   rendered state, and refresh behavior are.
4. A green unit test on a mock does not close a runtime obligation.
5. A content item cannot be marked pass without a rights status and a named
   reviewer.
6. A `MUST` with no test is a spec defect, not a backlog item.
