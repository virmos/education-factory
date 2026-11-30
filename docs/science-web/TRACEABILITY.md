# TRACEABILITY — Web Science

**Status**: Draft
**Rule**: every source question maps to a decision, a requirement, a component, a
test, and an evidence level. A row without a test is a defect.

---

## 1. Source-question closure

| Q | Question | Decision | Requirements | Components | Tests | Evidence |
|---|---|---|---|---|---|---|
| Q1 | Domain and suffix | `02` §Q1, `recon/domain-market.md` | FR-100–104 | Edge, tenant resolver, DNS | T801, T406 | Domain registration receipt; host routing test |
| Q2 | Ingest existing bank | `02` §Q2, `CONTENT-PIPELINE` §4 | FR-070–073 | Import adapters, candidates, review | T002a, T701–T703 | 20-row import with localized errors; keys reviewed |
| Q3 | LO/SE and matrix | `02` §Q3, `CONTENT-PIPELINE` §5–6 | FR-074–076 | Curriculum, blueprint, coverage | T003, T010, T704 | Approved Grade 4 Unit 5 LO/SE set; coverage report |
| Q4 | Results → advice | `02` §Q4, `ALGORITHMS` A6 | FR-040–045 | Learning, advice, result UI | T302–T305 | Every session has a traceable action |
| Q5 | One bank, two indexes | `02` §Q5, `DATA-MODEL` §5 | FR-001–005 | Content graph, authoring | T108, T-01 | Same item_version via both queries |
| Q6 | One web, two audiences | `02` §Q6, `UX-FLOWS` §1–3 | FR-100–104 | Public tenant, class runtime | T401–T407 | Anonymous + class E2E |
| Q7 | Four question groups | `02` §Q7 | FR-006–007 | Item model, scoring, authoring | T108, T703 | Archetype coverage report |
| Q8 | Pedagogy | `02` §Q8, `HLD` §9 | FR-005, FR-040 | Phenomenon, progression, rubrics | T501–T507 | 10 reviewed phenomena; CER rubric |
| Q9 | Media structure | `02` §Q9, `UX-FLOWS` §5 | FR-026, FR-110 | Phenomenon player, media pipeline | T503–T506 | WCAG pass; low-bandwidth completion |
| Q10 | Smallest architecture | `02` §Q10, `ARCHITECTURE` | FR-001–008 | Monolith, Postgres, object storage | T101–T114 | Load smoke; no new infra |
| Q11 | Safety and review | `02` §Q11, `ARCHITECTURE` §10 | FR-055–060, FR-112 | Intake, moderation, rights, review | T601–T608, T802 | Adversarial suite; zero unsafe release |
| Q12 | Delivery | `02` §Q12, `plan.md` | All P1 slices | Phases S0–S6 | T201–T707 | E3 per gate |

---

## 2. Requirement-to-component matrix

| Requirement group | Domain module | Application service | API | Data |
|---|---|---|---|---|
| FR-001–008 content | `domain/content_graph`, `domain/authoring` | `content_service`, `authoring_service` | `content`, `studio` | `content.*`, `authoring.*` |
| FR-020–027 practice | `domain/practice` | `practice_service` | `practice` | `practice.*` |
| FR-030–037 scoring | `domain/scoring_policy` | `scoring_service` | `practice`, `teach` | `learning.formative_*` + existing assessment spine |
| FR-040–045 advice | `domain/advice_policy` | `advice_service` | `results` | `learning.advice_*` |
| FR-055–060 photo | `domain/intake` | `intake_service` | `intake` | `intake.*` |
| FR-070–076 authoring | `domain/authoring` | `authoring_service` | `studio` | `authoring.*` |
| FR-090–093 teacher | `domain/practice` | `practice_service`, `scoring_service` | `teach` | `practice.*`, `learning.*` |
| FR-100–104 access | `domain/scope` | `public_service` | `public` | `identity.*`, RLS |
| FR-110–113 a11y/privacy | cross-cutting | `telemetry`, `retention` | all | `ops.*` |

---

## 3. MUST coverage

| Requirement | Test | Status |
|---|---|---|
| FR-001 | T108 | Open |
| FR-002 | T402 | Open |
| FR-003 | T703 | Open |
| FR-004 | T102 | Open |
| FR-005 | T107 | Open |
| FR-006 | T108 | Open |
| FR-007 | T111 | Open |
| FR-008 | T008, T406 | Open |
| FR-020 | T109 | Open |
| FR-021 | T207 | Open |
| FR-022 | T110 | Open |
| FR-023 | T110 | Open |
| FR-024 | T303 | Open |
| FR-025 | T112 | Open |
| FR-026 | T201 | Open |
| FR-027 | T505 | Open |
| FR-028 | T-26 | Open |
| FR-030 | T111 | Open |
| FR-031 | T205 | Open |
| FR-032 | T206 | Open |
| FR-033 | T104 | Open |
| FR-034 | T113 | Open |
| FR-035 | T112 | Open |
| FR-036 | T206 | Open |
| FR-037 | T106 | Open |
| FR-040 | T302 | Open |
| FR-041 | T303 | Open |
| FR-042 | T301 | Open |
| FR-043 | T302 | Open |
| FR-044 | T304 | Open |
| FR-045 | T305 | Open |
| FR-046 | T304 | Open |
| FR-055 | T601 | Open |
| FR-056 | T603 | Open |
| FR-057 | T604 | Open |
| FR-058 | T605 | Open |
| FR-059 | T605 | Open |
| FR-060 | T601, T608 | Open |
| FR-061 | T601, T-23 | Open |
| FR-070 | T701, T702 | Open |
| FR-071 | T703 | Open |
| FR-072 | T703 | Open |
| FR-073 | T706 | Open |
| FR-074 | T003 | Open |
| FR-075 | T704 | Open |
| FR-076 | T107 | Open |
| FR-090 | T201 | Open |
| FR-091 | T204 | Open |
| FR-092 | T205 | Open |
| FR-093 | T606 | Open |
| FR-100 | T106 | Open |
| FR-101 | T401 | Open |
| FR-102 | T404, T-21 | Open |
| FR-103 | T402 | Open |
| FR-104 | T406 | Open |
| FR-105 | T-25 | Open |
| FR-110 | T506 | Open |
| FR-111 | T506 | Open |
| FR-112 | T802 | Open |
| FR-113 | T607, T809 | Open |
| FR-114 | T-23 | Open |

---

## 4. Algorithm coverage

| Algorithm | Requirement | Test | Worked example |
|---|---|---|---|
| A1 mastery | FR-033–037 | T112 | `ALGORITHMS` §2 |
| A2 calibration | FR-025 | Calibration test | §3 |
| A3 selection | FR-020, FR-022 | T109 | §4 |
| A4 prerequisites | FR-020 | T109 | §5 |
| A5 misconception | FR-091 | T204 | §6 |
| A6 advice | FR-040–045 | T302 | §7 |
| A7 anchor | FR-042 | T301 | §8 |
| A8 diagnostic | FR-020 | T403 | §9 |
| A9 question quality | FR-044 | T304 | §10 |
| A10 photo | FR-055–060 | T604 | §11 |
| A11 duplicate | FR-072 | T703 | §12 |
| A12 blueprint | FR-075 | T704 | §13 |
| A13 import | FR-070 | T701 | §14 |
| A14 cost | FR-060 | T705 | §15 |
| A15 determinism | FR-045 | T305 | §16 |

---

## 5. Evidence levels

| Level | Meaning | What it can close |
|---|---|---|
| E1 | Document or code inspection | Design review only |
| E2 | Unit/integration test on synthetic data | Implementation correctness, not runtime |
| E3 | Runtime-observed on the named surface with request/response and rendered state | P1 slice gate |
| E4 | Controlled pilot with real users and recorded measures | Pilot claims, not efficacy |
| E5 | Independent study | Efficacy claim |

The package is **E1**. The plan requires **E3** for P1 slices. No claim of E4/E5
exists, and none may be inferred from a green test.

---

## 6. Open traceability gaps

| Gap | Why | Owner | Needed by |
|---|---|---|---|
| Photo face policy | Closed: any detectable face rejects; T-14 and the adversarial suite cover it | Safety owner | S5 |
| Public sitemap exclusion | Closed: T405 verifies no internal or draft URL | Frontend lead | S3 |
| `ws_advice_v2` rollback | T811 disables the flag and verifies the old path | Backend lead | S2 |
| CER inter-rater study | T808 double-labels 100 responses; kappa ≥ 0.80 is a release gate | Research lead | Pilot |
| Calibration study | Requires response volume; A2 uses expert priors until then | Learning eng | Post-pilot |
| School consent evidence | External; FR-114 blocks real learner data | Product lead | Pilot |

A gap here is allowed; a gap in a `MUST` row above is not.
