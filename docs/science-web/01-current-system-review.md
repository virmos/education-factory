# 01 — Current System Review

**Status**: Evidence-based review for the Web Science design
**Method**: Read-only inspection of the repository at `af455084`; live runtime was
not running, so this is code and recorded-evidence review, not a production audit
**Evidence**: `recon/current-system.md`, `recon/content-assets.md`, `recon/ux-audit.md`,
`recon/domain-market.md`

---

## 1. What the current system is

The repository contains two applications:

1. A preserved legacy SQLite prototype (`server.py`, `index.html`, `app.js`,
   `data/demo.db`) with four questions and synthetic data.
2. The current application under `src/khtn`: a FastAPI modular monolith over
   PostgreSQL, with static ES-module front ends under `web/` and CLI workers.

The current application is a **school-scoped, teacher-mediated assessment and
evidence platform**, not a self-serve learning product. It is explicitly synthetic
and not accepted for school use (`README.md:3-8`). It is the correct base for Web
Science's content, scoring, and evidence mechanics, but not for its public,
phenomenon-centred, self-serve surface.

### 1.1 Runtime reality

| Aspect | Reality | Evidence |
|---|---|---|
| Language | Python 3.11–3.12, FastAPI 0.116, psycopg 3, Uvicorn | `pyproject.toml` |
| Database | PostgreSQL mandatory; two roles (`khtn_runtime`, `khtn_identity`); forced RLS | `persistence/db.py:8-36` |
| Coordination | Postgres outbox, durable jobs, lease fencing; no Redis, broker, or Celery | `persistence/jobs.py`, `worker.py` |
| Frontend | Static HTML/CSS/ES modules; no build step, no framework, no service worker | `web/`, `main.py:150-191` |
| Search | Postgres FTS (`simple`) plus exact citation validation; no pgvector | `library/grounding.py` |
| Media | Library originals and paper scans; no item media, no phenomenon player | `library/objects.py`, `034` |
| Auth | OIDC for staff, opaque sessions, provisioned accounts, class enrollment for learners | `api/auth.py`, `api/oidc.py` |
| Deployment | Single web process plus separately started tenant workers; synthetic mode is loopback-only | `__main__.py`, `worker.py` |
| Tests | pytest unit/integration, browser harness, migration checks | `tests/`, `scripts/` |

### 1.2 The decisive architectural facts

**Fact 1 — Teacher approval is the admission gate for assessment evidence.**
`evidence_admission.py` admits an evaluation only when it is `TEACHER_APPROVED`,
has valid score bounds, and is not a fallback or suspicious. Auto-approval is off
by default and requires a model score, confidence ≥ 0.92, no misconceptions, and
two flags. This is a constitution-level rule, not a UI preference.

**Fact 2 — There are two evidence spines.** The legacy
`evidence_events`/`student_mastery_states` spine serves imported results and
teacher observations. The adaptive spine
(`student_submissions`/`student_evaluations`/`evaluation_evidence_events`/
`criterion_concept_observations`) serves the newer assessment runtime. They are
not unified. Adding a third "practice" spine without a rule would create double
counting and contradictory mastery.

**Fact 3 — Content is frozen by snapshot and hash.** Assignments freeze question
and rubric snapshots at publication; submissions freeze them again; evaluations
bind answer hash, rubric hash, and evidence revisions. "One item, many axes" must
be frozen into the published version, not resolved by a live join to mutable
metadata.

**Fact 4 — The content domain is missing.** There is no textbook edition, unit,
learning outcome, success evidence, phenomenon, or media-asset table. Concepts have
only `subject` and `grade`; library `book`/`chapter` are free-text strings. The
exam matrix exists, but its axes are concept × item type × count.

**Fact 5 — The runtime is a Postgres-backed monolith.** Features that assume Redis,
a broker, pgvector, SSE, a service worker, a CDN, or a horizontally scaled web tier
are new infrastructure, not reuse.

---

## 2. Capability review

| Capability | Decision | Why | Main risk |
|---|---|---|---|
| Tenant, RLS, identity core | **Reuse, extend** | Composite keys, forced RLS, non-owner runtime, transaction-local context are sound | Class enrollment is the authorization atom; a public learner has no place in it |
| Staff OIDC and sessions | **Reuse** | Opaque sessions, CSRF, PKCE/nonce, MFA for privileged roles | Provisioned accounts assume a school IdP |
| Item/rubric authoring | **Extend** | Versioned rubric, tick arithmetic, criterion validation, misconception codes | One primary concept per item; no archetype; no retirement |
| Blueprint matrix | **Extend** | Deterministic bank query, missing-cell report, publish gate | Axes are concept × format × count, not outcome × archetype × difficulty × phenomenon |
| Assignment/exam runtime | **Extend, new session layer** | Snapshot publication, deadlines, drafts, idempotent submit, polling | One attempt per item; no retry; no offline queue; unique constraint blocks practice |
| Objective scoring | **Reuse** | Exact choice comparison is deterministic and cheap | No distractor misconception mapping or confidence |
| Open-response scoring | **Extend, do not replace** | Substantial Vietnamese science rule engine, evidence-grounded | Heuristic, KHTN-tuned; requires review; not calibrated |
| LLM scoring | **Extend with governance** | Frozen packets, verifier, teacher decision, schema checks | Default off; no qualification; no vision |
| Teacher review | **Reuse** | Queue, override, correction, retraction, lineage, audit | Requires class membership; not a moderation queue |
| Mastery/diagnosis | **Extend** | Bounded prerequisite traversal, evidence bands, insufficient-evidence states | Heuristic; teacher-approved admission; two stores |
| Recommendations | **Extend, replace learner surface** | Deterministic two-item selection with gap priority | Not personalized advice; no anchors or typed actions |
| Curriculum graph | **Extend** | Cycle guards, revisions, crosswalks, owner review | No book/unit/LO/SE hierarchy; tenant-local |
| Library ingestion | **Reuse, extend** | Page anchors, passage selection, citation-bound drafting, review | Cloze-only; no question-aware Word/Forms import |
| Object storage | **Extend** | SHA-verified staging, optional S3, paper scans | No EXIF strip, derivatives, moderation, or student upload |
| Public/open access | **New** | No guest tenant, public catalogue, SEO, or rate limit | Serving the current API publicly would fail every request |
| Phenomenon/media | **New** | No entity, player, alt text, or media rights | Largest UI and content gap |
| Student questions/photos | **New** | Teacher-only authoring; no student upload | Highest child-safety risk |
| Item search/dedupe/retirement | **New** | No text search, tags, duplicate merge, retire writer | Bank cannot scale safely |

---

## 3. Hard constraints the design must respect

1. **Tenant isolation is structural.** Every tenant-owned table carries
   `tenant_id`, forced RLS, and composite foreign keys. A public bank needs an
   explicit, separately reviewed trust boundary; it cannot be bolted onto school
   tables.
2. **History is append-only.** Corrections are new rows with a pointer, not
   in-place rewrites. Current-state projections may update, but history may not.
3. **Fail-closed gates are intentional.** Runtime roles cannot be superusers,
   production requires HTTPS and OIDC, graph writes require serializable
   isolation, and suspicious scoring is inadmissible for mastery.
4. **Human-in-the-loop is the default.** Practice can be immediate, but
   assessment evidence cannot.
5. **Request boundary is strict.** Non-GET requires the configured origin and
   JSON; body size is capped; CSP is self-only with no inline script or framing.
   A third-party video embed, font, or analytics tag fails without an explicit
   policy change.
6. **Migrations are additive and checksummed.** New tables arrive as new files
   with their own RLS, grants, and triggers.

---

## 4. What the system does not have

| Gap | Consequence for Web Science |
|---|---|
| Textbook/unit/LO/SE model | Must build a normalized curriculum axis; cannot treat free-text metadata as a textbook index |
| Phenomenon and media model | Must build a first-class phenomenon entity, media derivatives, alt text, rights, and a player |
| Student photo upload | Must build a quarantine, moderation, EXIF strip, retention, and no-identity pipeline |
| Student-generated questions | Must build a learner question object, private-by-default visibility, and a teacher answer queue |
| Open self-serve users | Must build a public tenant, guest identity, rate limits, consent, and deletion |
| Public catalogue/SEO | Must build a read model, CDN caching, sitemap, and rights-cleared projection |
| Item retirement and search | Must build an editorial lifecycle, text search, duplicate detection, and merge |
| Practice attempts and resume | Must build a session model separate from the one-attempt assessment submission |
| Learner-facing advice | Must build typed actions, anchors, reasons, and insufficient-evidence states |
| Media moderation | Must build the safety pipeline; the current data-review workbench is not a moderation system |

---

## 5. The two-spine correction

The first draft of the Web Science design created a new `learning.evidence_events`
and `mastery_estimates` pair. That would have been a **third** evidence spine. The
review rejects that approach.

The corrected design:

- **Formative track**: `learning.formative_evidence` and
  `learning.formative_mastery`, used only for the learner's own next action and
  never for a grade. It is a derived projection over practice responses.
- **Assessment track**: the existing teacher-approved adaptive spine. A summative
  assignment routes through the existing evaluation and admission path.
- **No silent promotion**: an evidence row is never moved from formative to
  assessment; a summative submission is a separate act with its own snapshot and
  review.
- **No mixed dashboard**: teacher reports label the track; the two are not summed.

This preserves the constitution, avoids double counting, and keeps the existing
audit lineage intact.

---

## 6. Claims this package must not make

The current repository does not establish:

1. That the deterministic scorer agrees with expert teachers.
2. That the external model path is available, affordable, or qualified.
3. That the concept graph or prerequisite edges are curriculum-approved.
4. That any textbook or library content has clear rights.
5. That the current UI meets WCAG 2.2 AA; no audit was run.
6. That the system is production-secure; only repository controls were read.
7. That a school has accepted the build.
8. That "mastery" or a "learning path" is a psychometric estimate; it is a
   bounded heuristic.
9. That the brief's named assets were present at the start. The content audit found
   no Science Dimensions book, syllabus, Singapore book, NotebookLM export, or
   Google Classroom forms in the repository. The brief's links were downloaded on
   2026-11-21 into `materials/source/` (341 unique files); they are not
   rights-cleared, and the quiz DOCX contain 1,640 stems with zero answer keys.
   The MOET KHTN Grade 8 program in the local cache remains the only curriculum
   table with an official outcome column.

Any claim in the Web Science package that depends on these is marked
`[assumption]` and carries a verification obligation.

---

## 7. Implications for the design

1. **Extend, don't fork, the evidence and scoring spine.** Use the existing
   review/admission path for summative work; add a clearly labelled formative
   projection.
2. **Build the content domain before the player.** Phenomenon, LO/SE, reading
   anchor, and item version are prerequisites for the UI.
3. **Keep the deployment small.** Postgres, object storage, one worker pool, no
   Redis or search cluster in the first release.
4. **Treat rights and review as product features.** The public path is a
   rights-cleared projection; the class path may use internal content.
5. **Respect the request boundary.** Self-host media, avoid third-party embeds,
   and design the phenomenon player for the existing CSP.
6. **Do not call the heuristic "mastery" in learner copy without a band and a
   sample-size warning.**
