# Implementation Plan: Web Science Practice Platform

**Branch**: `010-science-practice-web` | **Date**: 2026-11-21 | **Spec**: [spec.md](spec.md)
**Readiness State**: Draft; gauntlet complete (conditional pass)

## Four-axis contract

| Axis | Plan obligation |
|---|---|
| Domain | Content authoring, student assessment runtime, scoring, knowledge-gap diagnosis, remediation; overlaps authorization, async workers, data model, UI, security/privacy, curriculum graph. Reuse `docs/system-design/01`–`04`, `07`, `08`; extend `specs/001`, `003`, `004`, `009`. |
| When to use which | **CT-01** for the dual-path practice product; **CT-03** for item/concept/mastery rule changes; **CT-05** for new API contracts; **CT-06** for the two entry modes and phenomenon player; **CT-07** for import, AI generation, moderation, scoring; **CT-08** for public/class authorization. |
| Checklist | Constitution; document-writing checklist; spec-tightness parity; spec lint; new-feature-pack admission at implementation start. |
| Measurement | **E3** runtime-observed evidence for P1 slices; closure conjunction per measurement rubrics §7. Learning efficacy is out of scope. |

## Summary

Build one web product with two entry modes over one content graph. Extend the
current FastAPI/Postgres monolith with a content domain (phenomena, outcomes,
success evidence, anchors), item versioning with dual curriculum/concept links, a
practice session runtime with offline resume, a formative mastery projection, a
typed advice engine, a moderated photo-question intake, and a rights-gated
publication pipeline. Preserve the existing teacher-approval gate for assessment
evidence; do not add a third evidence spine.

## Technical Context

| Item | Choice | Rationale |
|---|---|---|
| Language | Python 3.12 | Matches runtime |
| Framework | FastAPI 0.116, Uvicorn | Reuse |
| Database | PostgreSQL 16, psycopg 3 | Reuse; RLS, outbox, JSONB |
| Async | Postgres `durable_jobs`, outbox, lease fencing | Reuse; no broker |
| Frontend | Static HTML/CSS/ES modules, SSR for public pages, IndexedDB for practice | Reuse; no build step |
| Media | S3-compatible object storage + CDN; self-hosted, no third-party embeds | CSP self-only |
| AI | Existing provider pool + gateway; schema-constrained, temperature 0 for scoring | Reuse governance |
| Search | Postgres FTS + concept/archetype joins | No new cluster |
| Auth | OIDC staff; class code + roster for learners; signed guest cookie for public | Reuse + new public tenant |
| Testing | pytest unit/integration, browser harness, axe, load smoke | Reuse |
| Deployment | One region, two web replicas, one worker pool, one scheduler, managed Postgres + object storage | Smallest correct |

**Performance goals**: session start p95 ≤ 800 ms; item fetch p95 ≤ 300 ms; answer
write p95 ≤ 500 ms at 150 rps; rubric feedback p95 ≤ 8 s or `202`; offline resume
within 60 s.

**Scale**: 20k MAU, 2k DAU, 150 rps peak, 1.6M responses/month, ≤ 60 GB Postgres
in year one.

## Constitution Check

| Principle | Plan response | Gate |
|---|---|---|
| Human-in-the-loop / high-risk AI | Formative practice is a separate track; summative evidence uses teacher approval; AI is labeled draft | `evidence_admission` tests, review queue |
| Explainability / non-MCQ rigor | CER and investigation rubrics with criterion evidence; no score without evidence | Rubric fixtures, reviewer inter-rater sample |
| Child data / tenant isolation | Public tenant with guest identity; RLS on every new table; photo quarantine; no identity inference | Isolation matrix, adversarial upload suite |
| Adversarial input / non-determinism | Schema-constrained output, injection screen, temperature 0 for scoring, replay tests | Golden set, prompt-injection tests |
| Durable async | Outbox + receipts + idempotent replay | Crash/replay tests |

No principle is waived. If the photo slice cannot meet the child-safety gate, it
does not ship.

## Phase plan

| Phase | Duration | Deliverables | Exit |
|---|---|---|---|
| P-1 Content readiness | 3–5 weeks | Reviewed keys for the pilot unit, approved Grade 4 Unit 5 success evidence, 8–12 phenomena, 40–60 item pilot pack, QA report, frozen snapshot | Gate M: every pilot item has a reviewed key; every pilot outcome has approved SE; every source has a rights decision; the pack covers four archetypes |
| P0 Foundation | 3–4 weeks | Migrations 057+, content graph, item versions, dual links, session shell, objective scoring, formative projection | One item resolves through both paths; synthetic session yields immutable evidence |
| P1 Class Path | 3–4 weeks | Assignment, pinned versions, resume, result, class insights, review queue | 2 classes × 30 synthetic learners; no lost answers |
| P2 Advice | 2–3 weeks | Anchors, A6 advice, concept cards, text question composer | Every completed session has ≥1 traceable action; anchor coverage measured |
| P3 Open Path | 3 weeks | Public tenant, guest, diagnostic, sitemap, the T011 original/open set, merge | Anonymous completion + merge once; no internal or HMH content in the public path |
| P4 Phenomena | 3–4 weeks | Phenomenon entities, media derivatives, player, captions, fallback | WCAG AA pass; low-bandwidth completion; 10 reviewed phenomena |
| P5 Photo | 3–4 weeks | Quarantine, moderation, vision, question feedback, teacher queue | Adversarial suite passes; zero unsafe release in test |
| P6 Authoring | 3–4 weeks | DOCX/XLSX/Forms adapters, blueprint, validators, review, coverage | 200-row import ≥ 90% auto-mapped |

Content review runs in parallel from P0. A class-only pilot can start after P1; the
open-path claim requires P3; photo questions require P4 + P5.

## Architecture approach

1. **Extend the monolith.** New domain modules: `content_graph`, `authoring`,
   `practice`, `learning`, `advice`, `intake`. Application services own
   transactions. API modules stay thin.
2. **One item, many links.** `items` identity, immutable `item_versions`,
   `item_curriculum_links`, `item_concept_links`, `item_phenomenon_links`.
3. **Practice is a new session layer.** Do not alter the one-attempt
   `student_submissions` uniqueness; link a summative practice response to a new
   assessment submission.
4. **Formative vs assessment.** `formative_evidence`/`formative_mastery` for
   learner advice; existing adaptive spine for admitted evidence. No third spine,
   no mixing.
5. **Frozen versions.** Assignment pins item versions; links are published on the
   version; evidence references the version.
6. **Rights-gated public projection.** `public_visibility` and `rights_records`;
   the open path queries only `cleared` + published.
7. **No new infrastructure.** Postgres, object storage, CDN; no Redis, broker,
   search cluster, or pgvector in year one.
8. **Self-hosted media.** The current CSP forbids third-party embeds; the
   phenomenon player uses project derivatives.

## Key interfaces

- `POST /practice/sessions` and `/responses` and `/submit`
- `GET /practice/results/{id}` and `/advice`
- `POST /intake/uploads`, `/complete`, `/questions`
- `POST /teach/review/{response_id}/decision`
- `POST /studio/imports`, `/items/{id}/publish`, `GET /studio/coverage`
- Event types: `practice.session.started`, `practice.response.saved`,
  `practice.session.submitted`, `learning.evidence.appended`,
  `advice.generated`, `intake.upload.moderated`, `item.published`.

Detailed payloads are in `docs/science-web/API.md` and `contracts/`.

## Data model approach

- New schemas: `content`, `authoring`, `practice`, `learning`, `intake`, `ops`.
- Tenant-owned tables carry `tenant_id`, RLS, and composite indexes.
- Item versions are immutable after publication; a trigger rejects content edits.
- Evidence is append-only; corrections add a superseding row.
- Media assets are addressed by id and derivative profile; quarantine has no
  public URL.
- Migrations are additive and checksummed; the current `questions`/rubric tables
  remain for historical assessment.

## Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Item-version migration breaks the assessment spine | Medium | High | Parallel tables, dual-read verification, feature flag, no destructive migration |
| RLS leak through a new table | Low | Critical | Every migration includes RLS + isolation tests; review checklist |
| Public content rights | High | High | Internal-only default; rights record; takedown; no public HMH content; T011 original set |
| Answer keys and success evidence absent | Certain | High | T002a keys and T010 success evidence gate P-1; no scoring or blueprint before they pass |
| Photo safety incident | Low | Critical | Quarantine, moderation, no identity inference, fail closed, human escalation |
| Teacher review capacity | High | High | One-unit pilot, 48 h SLA, AI drafts, queue metrics |
| Offline conflict | Medium | Medium | Per-item sequence, canonical row, both attempts audited |
| AI cost/latency | Medium | Medium | Budget caps, cache, deterministic fallback, small model routing |
| Accessibility regressions | Medium | High | axe gate, manual script, component checklist |

## Data-protection gate (blocks real learner data)

No real learner route, photo upload, or school pilot is enabled until every
applicable row is recorded. This is FR-114; a policy note is not a gate.

| Gate | Evidence | Owner |
|---|---|---|
| DPIA | Signed DPIA covering responses, mastery, photos, logs, retention, and cross-border transfer | Product lead + counsel |
| School data-processing agreement | Executed agreement naming the school as controller or joint controller as counsel advises | Product lead |
| Guardian consent | Recorded consent for each minor where required, with withdrawal path | School + product |
| Breach procedure | 72-hour notification runbook, contact list, and a tabletop exercise | Security owner |
| Cross-border filing | Filing or exemption opinion if any processor stores data outside Vietnam | Counsel |

The synthetic and local modes may run before the gate because they use fictional
identities and loopback-only data. The gate is about real learners.

## Go/no-go gates

| Gate | Class pilot | Open path | Photo questions |
|---|---|---|---|
| Content | T002a keys, T010 SE, T006 pilot pack, T007 QA, T009 snapshot | T011 original/open set | T011 or a reviewed in-class set |
| Legal | FR-114 DPIA, DPA, consent, breach procedure | FR-114 plus a public privacy notice | FR-114 plus photo consent and retention |
| Safety | Class scope, no public profile | Rate limits, moderation, no learner identity | Safety owner named, T608 passes, face-reject policy |
| Evidence | E3 class run, zero lost answers | E3 anonymous run, zero internal items | E3 adversarial upload suite |
| Operations | T804 restore, T810 scheduler | T803 load smoke, T811 rollback | T809 deletion, T812 support |

A "go" on one path does not imply a "go" on another. The class pilot may start while
the open path is closed; the open path may start while photos are disabled.

## Rollout and rollback

| Stage | Gate | Rollback |
|---|---|---|
| Local | Unit + integration + migration | n/a |
| Staging | E2E class/open, import rehearsal, axe, load smoke | Revert flag |
| Canary | 5% public traffic, 30 min | Disable `ws_open_path` |
| Class pilot | One school, one grade, one unit, consent | Close assignment, keep data |
| Wider pilot | 3 schools, 2 grades, 2 units | Disable new content, keep evidence |

Feature flags: `ws_practice_v1`, `ws_open_path`, `ws_public_content`,
`ws_phenomena`, `ws_photo_intake`, `ws_ai_rubric`, `ws_advice_v2`. Defaults off
except `ws_practice_v1` in the pilot tenant.

A rollback never deletes learner evidence. It disables new sessions and preserves
read-only results.

## Success criteria

- P-1: 100% of pilot items have a reviewed key; every pilot outcome has approved
  success evidence; every source has a rights decision; 40–60 items cover four
  archetypes and 8–12 phenomena.
- P1: 2 classes × 30 synthetic learners complete with zero lost answers.
- P2: every completed session has at least one traceable advice action.
- P3: anonymous learner completes a diagnostic and merges once; zero internal
  items in public responses.
- P4: 10 phenomena reviewed; WCAG AA critical violations zero; low-bandwidth item
  completion works.
- P5: adversarial photo suite passes; no unsafe image reaches a model or a teacher.
- P6: 200-row import ≥ 90% auto-mapped; every error localized; T807 adversarial
  suite and T808 golden set pass, or the model path is not promotable.

## Pilot measures (targets, not claims)

These are product and operations measures for the pilot. They are not learning
efficacy evidence; an efficacy claim needs the separate study named in the non-goals.

| Measure | Target | Instrument | Owner |
|---|---|---|---|
| Session completion | ≥ 70% of started sessions submitted | Product event + server session | Product lead |
| Advice action click | ≥ 40% of completed sessions click one action | Product event | Product lead |
| Anchor coverage | ≥ 60% of weak concepts in the pilot unit have a verified anchor | Studio coverage report | Content lead |
| Teacher review time | ≤ 20 minutes per 30 constructed responses | Review queue timestamps | Content lead |
| Key review | 100% of pilot items have a second-reviewer key | T002a file | Content lead |
| Safety | 0 SEV1 incidents; 0 unsafe images released | Incident log + moderation audit | Safety owner |
| Accessibility | 0 critical/serious axe violations; manual script passes | T506 | Frontend lead |
| Learning gain | Not measured in this release; no claim | n/a | Research lead |

A target that misses in the pilot is a finding, not a failure of the design. It
reopens the relevant decision in `02-product-decisions.md`.

## Non-goals

High-stakes exams, proctoring, social features, native apps, LMS replacement,
public learner profiles, automatic publication, and efficacy claims.

## Open questions

1. Resolved: the pilot is Science Dimensions Grade 4, Unit 5. The open question is
   whether a separate 40–60 item original/open-licensed set can be authored for the
   public path before S3; if not, S3 is deferred.
2. Is the public path open at launch or behind a waitlist?
3. Does the school require Zalo notifications or Google Classroom sync?
4. Which vision provider meets no-training and Vietnam-region requirements?
5. What is the review SLA the content team can actually sustain?
