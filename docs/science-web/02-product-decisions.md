# 02 — Product Decisions

**Status**: Draft; gauntlet complete
**Rule**: one decision per source question. Each decision states options, choice,
evidence, consequences, and the trigger that reopens it. A conditional decision is
still a decision; it is not a placeholder.

---

## Decision summary

| ID | Question | Decision | Confidence | Reopen trigger |
|---|---|---|---|---|
| Q1 | Domain and suffix | `chamhoctomo.vn` primary; `.com.vn` and `.com` defensive; `.edu.vn` only as a conditional alias; hostname-based tenant routing | Medium | A school requires `.edu.vn` in writing, or registration/trademark fails |
| Q2 | Ingest the existing bank without re-keying | Adapter-first import (DOCX, XLSX, Forms JSON/CSV) into candidates; never direct publish | High | Source exports cannot be parsed reliably |
| Q3 | LO/SE and situational matrix | Two-program model; the pilot is Science Dimensions Grade 4, Unit 5 (corpus present, internal-only); MOET KHTN 8 is deferred | High | A rights-cleared Science Dimensions licence arrives, or the school selects MOET KHTN 8 |
| Q4 | Results → personalised advice | Three typed actions (`RE_READ`, `EXTEND`, `ASK`) from an evidence snapshot, capped at three, no grades | High | Pilot shows actions are ignored or harmful |
| Q5 | One bank, two indexes | One item row, join tables for curriculum and concept axes; paths are queries, not copies | High | A licensing rule forbids shared items |
| Q6 | One web, two audiences | Same runtime and content; public tenant + guest path and school tenant + class path; different entry, visibility, oversight | High | Open path abuse or safety requires identity |
| Q7 | Four question groups | One item model with a primary cognitive archetype and typed scoring path; archetype is mandatory for publication | High | Archetypes cannot be scored reliably |
| Q8 | Pedagogy | Explicit progression: fact → concept → phenomenon → explanation → transfer; inquiry and question-asking as first-class skill strands | High | Teachers reject the progression in pilot |
| Q9 | Media presentation | Phenomenon player with observe → wonder → explain → transfer; media must have an observation purpose, alt text, captions, fallback | High | Low-bandwidth learners cannot complete |
| Q10 | Smallest architecture | Extend the modular monolith; add content, practice, intake, and advice modules; Postgres + object storage + one worker pool | High | Load or compliance forces extraction |
| Q11 | Safety and review | Rights gate before public visibility; human review before publication; photo quarantine and moderation; no identity inference | High | A regulator or school requires stricter controls |
| Q12 | Delivery | S0–S6 slices; S0/S1 classroom value, S3 open-path proof, S5 photo last; synthetic E3 evidence before pilot | Medium | Staffing or content rights change |

---

## Q1 — Domain, suffix, and trust

### Context

The working brand is `chamhoctomo`. The brief compares `.edu.vn` (authoritative but
requires a company and a lawyer) with `.com.vn` (simple but less authoritative).
The domain decision is not only marketing: it determines the public hostname, the
school onboarding story, cookie scope, and whether the open path and class path
share a registrable domain.

### Options

| Option | Trust signal | Eligibility | Cost and time | Architecture impact |
|---|---|---|---|---|
| `chamhoctomo.vn` | High national identity, short brand | Open to organizations and individuals; company registration and eKYC | Registry fee low; days | None; canonical host for both paths |
| `chamhoctomo.com.vn` | Explicitly commercial Vietnamese identity | Open to organizations and individuals | Higher than `.vn`; days | None; defensive redirect |
| `chamhoctomo.on.vn` | Honest digital-learning descriptor | Open to online/digital-learning organizations | Low; days | None; optional campaign or redirect |
| `chamhoctomo.edu.vn` | Strongest school signal | Activity-based in the circular, but registrar practice demands education evidence; no individual registrants | Lower registry fee, higher approval risk; 1–5 days | Alias host only; no code change |
| `chamhoctomo.com` | Global, neutral | Open | Low | None; defensive only |

### Decision

1. Register `chamhoctomo.vn` as the canonical domain.
2. Register `chamhoctomo.com.vn` and `chamhoctomo.com` defensively, redirecting
   to the canonical domain. Add `chamhoctomo.on.vn` only if the digital-learning
   descriptor proves useful in campaigns.
3. Correct the brief's premise, with a caveat: according to Circular 48/2025 as
   read by the researcher, `.edu.vn` does not require a lawyer, is not restricted
   to licensed schools in the text, and is cheaper at the registry. This is a
   reading, not a legal opinion. The real barriers are activity-based eligibility,
   document-based registrar practice, a school-type naming convention, and forced
   return if eligibility lapses; registrar practice and counsel confirm before any
   application. Do **not** make the product or the pilot depend on it.
4. Pursue `.edu.vn` only as a conditional alias through a school or an
   education-licensed partner, after written registrar confirmation of eligibility
   and naming. If it is obtained, it redirects to the same canonical application.
5. Use hostnames to resolve tenant context:
   - `www.chamhoctomo.vn` → Open Path (public tenant)
   - `app.chamhoctomo.vn` → Class Path (school tenants)
   - `{school}.app.chamhoctomo.vn` → optional school vanity host, same tenant
   - `api.chamhoctomo.vn` → API, no cookies from the public host
6. Set cookies host-only. Never share a cookie between `www` and `app`.
7. File a composite word-plus-device trademark in Classes 41 and 42; do not rely
   on the descriptive phrase "chăm học" alone.

### Consequences

- The open path can launch before any school partnership exists.
- A later `.edu.vn` is a DNS and certificate change, not a re-architecture.
- Brand trust must be earned through visible safeguards (review labels, privacy
  page, rights policy), not through the suffix alone.
- The canonical domain becomes part of the public content and email identity, so it
  must be settled before printed materials or a school contract.
- The company, not the founder, should be the registrant of record, with registrar
  lock and auto-renew.

### Evidence

`recon/domain-market.md` §2 verifies the eligibility text, costs, registrar
practice, and the `.edu.vn` correction against Circular 48/2025, Decree 147/2024,
and the 2024 VNNIC enforcement letter. The name appears available but is not
cleared; the report recommends a composite mark because "chăm học" is descriptive.

### Reopen trigger

- `com.vn` registration is rejected or the name is already registered.
- A school partnership supplies `.edu.vn` eligibility.
- A trademark conflict appears in the brand search.

---

## Q2 — Ingest the existing bank without re-keying

### Context

The current bank was produced as NotebookLM output → Word → Google Classroom forms
with answer keys. It is not in this repository. The 33 downloaded DOCX exports
contain 1,640 stems and **zero answer keys**; whatever keys exist are in Google
Classroom and were not exported. The repository does have a strong document
library: PDF/DOCX extraction, page and passage anchors, citation-bound drafting,
and a teacher review flow.

### Options

| Option | Effort | Fidelity | Risk |
|---|---|---|---|
| Manual re-key | High | High | Teacher time, transcription errors |
| One-off script per file | Medium | Medium | Brittle, undocumented |
| Adapter framework with candidates | Medium | High | Up-front parser work |
| Google Classroom API sync | High | Medium | OAuth review, vendor dependency, personal data |

### Decision

Build an **adapter framework** that produces `ItemCandidate` rows, never published
items:

1. **DOCX adapter**: question-aware segmentation (numbering, options, answer key),
   source spans, embedded images extracted to quarantine.
2. **XLSX adapter**: template with required columns and row-level validation; also
   accept the teacher's existing column names through a mapping step.
3. **Google Forms adapter**: import a form export (CSV of questions and answers) or
   an Apps Script JSON export; never require OAuth for the first release.
4. **Scan adapter**: OCR with human verification; rights gate first.
5. **Library reuse**: use the existing extraction and passage anchors for prose and
   page references; do not rebuild PDF parsing.
6. **Answer keys**: import the key from the Google Form when it is available. If it
   is not, a reviewer authors a proposed key with the source and a rationale; a
   second reviewer confirms it before the item can be scored. The current DOCX
   exports have no keys, so no item is scorable until this step is done.

Every adapter records the file hash, source span, parser version, and unresolved
ambiguities. A candidate can be promoted only after review and validation.

### Consequences

- The teacher keeps the NotebookLM workflow if she wants; the web becomes the
  system of record after import.
- Google Classroom is a distribution channel, not an authority.
- A malformed file produces a fix list, not a silent partial import.

### Reopen trigger

- More than 20% of a real export cannot be parsed after two adapter iterations.
- A school requires roster or grade sync through Google Classroom.

---

## Q3 — Learning outcomes, success evidence, and the situational matrix

### Context

The brief assumes `Science Syllabus Dimension 24 25` exists and can be decomposed
into Learning Outcomes and Success Evidence. At the start of the engagement none of
the named Science Dimensions assets, the Singapore book, or the existing bank was in
the repository. The brief's links were downloaded on 2026-11-21: the corpus now
contains 180 DOCX, 115 PDF, and 9 XLSX files, including Grade 1–5 unit books,
33 quiz documents, lesson plans, and 6 syllabus workbooks. A separate verified source is the
Vietnamese MOET KHTN Grade 8 program in the local cache.

Two facts from the extraction change the decision. First, the 33 quiz documents
yield 1,640 item stems but **zero answer keys**; the bank is a stem bank, not a
scored bank. Second, the 546 extracted curriculum rows contain **one** success
criterion; the syllabi supply outcome statements, not success evidence. Both must be
authored and reviewed before a blueprint can be called ready.

This is the most consequential decision in the package. Pretending the Science
Dimensions material is scored and rights-cleared would produce a design that cannot
be piloted.

### Options

| Option | Content readiness | Rights | Fit to brief |
|---|---|---|---|
| Science Dimensions only | Blocked until documents arrive | Unverified | Exact |
| MOET KHTN only | Available now | Reference use; redistribution still needs care | Partial: not the book the teacher teaches |
| Two-program architecture, pilot on the ready program | Available now, extensible | Gate per program | Preserves the brief's path |
| Synthetic items only | Available | Safe | Proves flow, not pedagogy |

### Decision

1. Model **programs** and **syllabus versions** as first-class entities. A program
   is a curriculum source; it is not hardcoded to Science Dimensions or MOET.
2. The downloaded corpus contains the **HMH Science Dimensions Grade 1–5 unit
   books**, matching quiz documents, lesson plans, and Grade 1–5 syllabi. The
   internal pilot is **Grade 4, Unit 5: Animal Structure and Function** (53
   extracted stems, a matching unit book, and a Grade 4 syllabus). Grade 4 has
   eight units and 429 stems, so the pilot can extend by unit without changing
   grade. Grades 6–9 are not in this corpus and are not the pilot.
3. Rights remain the gate. The source manifest records `rights_status: unverified`
   for every file; `internal-only` is a visibility default, not a legal decision.
   No use beyond internal design evaluation is authorized until counsel confirms a
   basis. The public path cannot use the HMH corpus at all. If the open path must
   launch, it needs 40–60 original or open-licensed items authored for it.
4. Derive LO/SE with a five-step workflow:
   - extract candidate outcome statements from the syllabus with source spans;
   - normalize to an observable verb + content + criterion;
   - author success evidence because the syllabi do not supply it; the extracted
     set has one success criterion for 546 rows;
   - require curriculum-owner approval of both the outcome and its evidence;
   - link each approved outcome to at least one approved success-evidence statement.
   An outcome without approved evidence is not ready for a blueprint.
5. Generate the blueprint on four axes: **outcome × archetype × difficulty ×
   phenomenon**. Reuse the existing `assessment_blueprints` completeness mechanism;
   extend its cell shape rather than build a new matrix.
6. Report coverage before generating items. A cell with no phenomenon or no reading
   anchor is a gap, not an invitation to hallucinate.
7. Keep MOET KHTN 8 as a second program for a Vietnamese public path, not as a
   substitute for the book the teacher actually teaches. It is not in the pilot.

### Consequences

- The internal pilot can use the Science Dimensions corpus for design evaluation
  and synthetic implementation only after counsel confirms a basis; no public
  redistribution and no real learner collection are authorized by this package.
- The teacher's Science Dimensions workflow is preserved as a program adapter, not
  as the only path.
- Public claims must not say "Science Dimensions" or show HMH text without a
  licence.
- LO/SE text is displayed with attribution and a version, not as original content.
- A public launch requires a content strategy independent of the HMH corpus; the
  first public set must be original or open-licensed.
- The pilot cannot score a practice set until answer keys are authored and
  reviewed; the current 1,640-stem bank has no keys.

### Reopen trigger

- A written licence or permission for the HMH corpus arrives.
- The school requires a different syllabus version or MOET KHTN 8.
- MOET updates the program.

---

## Q4 — From results to personalised advice

### Context

The brief's desired loop is: practise → assess → personalised advice: re-read the
book, extend, ask a new question (including a photo). The current system has
mastery candidates and pedagogical recommendations, but no typed action that ends
in a specific reading anchor or a learner question.

### Options

| Option | Personalisation | Cost | Risk |
|---|---|---|---|
| Generic "review chapter" | Low | Low | Ignored; not credible |
| Adaptive item sequence only | Medium | Medium | More practice without diagnosis |
| Three typed actions with evidence | High | Medium | Requires anchors and content |
| LLM chat tutor | High perceived | High | Unsafe, ungrounded, expensive |

### Decision

Generate at most three **typed actions**, each citing the evidence that triggered
it:

| Type | Target | Example | Fallback |
|---|---|---|---|
| `RE_READ` | Verified reading anchor or concept card | "Read pages 42–43, then answer this one check" | Concept card with `anchor_status = NONE` |
| `EXTEND` | A transfer item or phenomenon one level up | "Try this new food-web case" | A different phenomenon or "you have tried this" |
| `ASK` | Question composer, optional photo | "What would you ask about this leaf?" | Text-only question |

Rules:

- Rank by expected mastery gain × completion probability / minutes (A6).
- Never show a percentage below three distinct item observations.
- Never repeat a completed extension within 14 days.
- Never present advice as a grade or a prediction of exam performance.
- Expire advice after 24 hours; recompute from fresh evidence.

### Consequences

- Advice quality depends on anchor coverage. The pilot must measure the percentage
  of weak concepts with a verified anchor; if it is below 60%, the re-read action is
  not ready.
- The `ASK` action is the bridge to photo questions and must work as text first.
- The teacher sees the same three actions and can override one with a class-level
  instruction.

### Reopen trigger

- Fewer than 40% of learners click any action in the pilot.
- Anchor coverage cannot reach 60% for the pilot unit.
- Teachers report the advice conflicts with their lesson sequence.

---

## Q5 — One bank, two indexes

### Context

The same questions must be reachable by book unit and by domain/grade. Duplicating
items would double review cost and split evidence.

### Options

| Option | Duplication | Query complexity | Evidence coherence |
|---|---|---|---|
| Two banks | High | Low | Split |
| One bank, one tag | Low | Low | Coherent but cannot dual-navigate |
| One bank, join tables per axis | None | Medium | Coherent |
| View/materialized projection | None | Low read | Refresh lag |

### Decision

Use one `items` identity and immutable `item_versions`, with separate join tables:

- `item_curriculum_links(item_version_id, learning_outcome_id, weight)`
- `item_concept_links(item_version_id, concept_id, weight)`
- `item_phenomenon_links(item_version_id, phenomenon_id, role)`

The Class Path query resolves program → syllabus version → curriculum node →
learning outcome → item versions. The Open Path query resolves grade → domain →
concept → item versions. Both are SQL views over the same rows. A materialized
projection may cache the Open Path, but it is rebuildable and never authoritative.

### Consequences

- An item can be aligned to two outcomes or two concepts without duplication.
- Removing one mapping does not delete the item; it becomes `MAPPING_INCOMPLETE`
  for that path.
- Cross-program reuse requires a concept crosswalk, not a copied item.
- Reporting can compare the same item across a class and the open population.

### Reopen trigger

- A publisher licence forbids an item from appearing in the open path.
- Query p95 exceeds 300 ms at the target corpus size.

---

## Q6 — One web for two student populations

### Context

The brief asks how one web can serve students who follow the book and students who
do not. This is both a product and a safety question: the open path has no teacher
and potentially no account.

### Options

| Option | Shared content | Shared code | Safety | Time to market |
|---|---|---|---|---|
| Two sites | No | No | Easier | Slow |
| One site, account required | Yes | Yes | Easier | Friction for open learners |
| One site, two entry modes, guest public tenant | Yes | Yes | Needs controls | Fast |
| One site, open path as marketing only | Partial | Partial | Easy | Does not deliver the brief |

### Decision

One application, two **entry modes** over the same content graph:

| Dimension | Class Path | Open Path |
|---|---|---|
| Entry | Class code or school SSO | Public home, grade and domain picker |
| Identity | Enrolled learner in a school tenant | Guest cookie; optional account |
| Content | Assigned published versions, internal content allowed | Only `public-cleared` published versions |
| Sequence | Teacher-assigned unit, pinned versions | Diagnostic then adaptive topic sequence |
| Teacher oversight | Yes: review, class heatmap, answers | No teacher; AI draft labels |
| Assessment status | Formative by default; summative if teacher sets it | Formative only |
| Data retention | School policy, default 24 months | 12 months guest, account policy |
| Gamification | None | None |

The entry screen presents two clear doors in the same design language:

- "Tôi học theo sách trên lớp" → class code
- "Tôi muốn tự luyện theo chủ đề" → grade and domain

Both doors lead to the same session renderer, phenomenon player, result surface,
and ask-a-question flow.

### Consequences

- Content operations must maintain a `public_visibility` decision for every item;
  the default is internal, so the open path starts smaller than the class path.
- The public tenant needs its own rate limits, abuse controls, and deletion path.
- A school can later publish a read-only public mirror of a unit without exposing
  learner data.
- Analytics must separate the two populations; a class success metric is not an
  open-path metric.

### Reopen trigger

- Public abuse exceeds the moderation capacity.
- A school contract requires that its content never appear publicly.
- Open-path learners need teacher feedback that the guest model cannot provide.

---

## Q7 — The four question groups in one model

### Context

The brief names concept checks, phenomenon recognition, research-practice skills,
and phenomenon explanation. The current item model has format and difficulty but no
cognitive archetype.

### Options

| Option | Expressiveness | Authoring cost | Scoring clarity |
|---|---|---|---|
| Four separate item tables | High per type | High | High |
| One table, format only | Low | Low | Ambiguous |
| One table, mandatory archetype + format | High | Medium | Clear |
| Free-text tags | Medium | Low | Unreliable |

### Decision

One item version with a **mandatory primary archetype** and an optional set of skill
tags. Format is independent of archetype. Each archetype has a required scoring
path and a rubric template.

| Archetype | Required evidence | Default scoring | Example |
|---|---|---|---|
| `CONCEPT_CHECK` | Concept mastery | Deterministic key | Classify a whale using two defining attributes |
| `PHENOMENON_RECOGNITION` | Observation accuracy | Deterministic key or hotspot | Which observation explains why the balloon sticks? |
| `RESEARCH_PRACTICE` | Inquiry skill profile | Deterministic + rubric | Which variable must be changed, and what will you measure? |
| `PHENOMENON_EXPLANATION` | Explanation quality | Rubric + model draft + review | Explain why the ice melts faster on the dark plate, using evidence |

Publication validation rejects an item with no archetype, an archetype-specific
rubric mismatch, or a research-practice item with no measurable variable.

### Consequences

- The matrix and coverage reports become meaningful by cognitive demand, not only
  by format.
- Teachers can see that a unit has ten recall items and no explanation item.
- Scoring cannot hide a weak rubric behind an MCQ key.

### Reopen trigger

- Inter-rater agreement on an archetype falls below 0.70 in reviewer training.
- A new curriculum requires an archetype that does not fit the four.

---

## Q8 — How the pedagogy becomes behaviour

### Context

The brief's principles are easy to state and easy to fake. "Facts → concepts →
phenomena → understanding" can become a slogan over a quiz. The design must make
each step observable.

### Decision

Adopt a six-level learning progression and bind every item, phenomenon, and advice
action to it:

| Level | Learner does | Product object | Evidence |
|---|---|---|---|
| L0 Observe | Notices a feature of a phenomenon | Phenomenon media + notice prompt | Observation note (unscored) |
| L1 Recall | States a fact | Fact card, concept-check item | Correct/incorrect |
| L2 Concept | Applies defining attributes and classifies | Concept-check item, concept map | Concept mastery |
| L3 Recognize | Selects the relevant phenomenon or observation | Phenomenon-recognition item | Observation accuracy |
| L4 Explain | Uses concept + evidence to explain | CER item, explanation rubric | Criterion-level quality |
| L5 Investigate | Designs a measurement, controls a variable, interprets data | Research-practice item | Inquiry skill profile |
| L6 Ask / transfer | Formulates a testable question; applies to a new context | Question composer, transfer item | Question quality (not graded), transfer success |

The phenomenon object is the anchor for L0, L3, L4, and L6. It has:

- `observable`: what the learner can see or measure;
- `mechanism`: the concept-based explanation, hidden until the explain step;
- `misconceptions`: plausible but wrong explanations;
- `media`: images, video, or data table with alt text and captions;
- `prompts`: notice, predict, explain, transfer, ask.

Scientific statement-making uses a CER rubric with four criteria: claim,
evidence, reasoning, precision. Question-asking uses the five-dimension feedback in
A9; it is coaching, never a grade.

### Consequences

- A unit page can show coverage by level, exposing the "all recall" problem.
- Teachers can assign a phenomenon-first sequence or a concept-first sequence.
- The open path can start at L0 and move up without a book.

### Reopen trigger

- Teachers cannot map their existing lessons to the levels.
- The level model predicts nothing in the pilot (no correlation with teacher
  judgement).

---

## Q9 — Structuring media-rich phenomena in the UI

### Context

Images and video are not decoration. The brief asks for question-asking from
phenomena, which requires the interface to stage observation before explanation.

### Decision

A four-step phenomenon player, usable on a 360 px screen and on paper:

| Step | UI | Scaffold | Data captured |
|---|---|---|---|
| 1. Observe | Media with a caption and 2–3 notice prompts | "What do you notice? What changed?" | Notice notes, optional hotspot taps |
| 2. Wonder | Question board | "What would you like to find out?" | Draft questions (unscored) |
| 3. Explain | Concept card + evidence table + CER fields | Sentence frames, word bank, source anchor | Claim, evidence, reasoning |
| 4. Transfer | New but related phenomenon | "Where else would this happen?" | Transfer response |

Rules:

- No autoplay audio; video has captions and a transcript.
- Each image has alt text that describes the science, not the file name.
- The smallest derivative loads first; a poster and text description are always
  present.
- Media must have an `observable` note; decorative images are rejected at review.
- The "explain" step hides the mechanism until the learner has made a claim, to
  avoid answer leakage.
- The player is keyboard operable and does not trap focus.

### Consequences

- Content authors must write observation prompts, not just upload an image.
- The media pipeline gains an `observable_notes` field and a review check.
- The low-bandwidth path is a first-class state, not an error.

### Reopen trigger

- Pilot devices cannot render the chosen formats.
- Learners skip observation and jump to answers, requiring a design change.
- A rights holder forbids video embedding.

---

## Q10 — The smallest architecture that reuses the current system

### Decision

Extend the current FastAPI modular monolith:

- reuse `tenants`, `users`, `classes`, `enrollments`, `questions`, `question_rubrics`,
  `content_snapshots`, `assignments`, `student_submissions`, `student_drafts`,
  `student_evaluations`, `student_mastery_states`, `evidence_events`, the library
  extraction pipeline, the AI provider pool, durable jobs, and the outbox;
- add content (phenomena, anchors), authoring (item versions, dual links, rights),
  practice (sessions, resumes), intake (photos, learner questions), and advice;
- add a public tenant and guest identity;
- keep one Postgres primary, one worker pool, one scheduler, object storage, and a
  CDN.

Rejected alternatives:

| Alternative | Why rejected now |
|---|---|
| Microservices per context | Adds failure modes and ops load without a measured bottleneck |
| Separate search cluster | Corpus is small; Postgres FTS + concept joins are sufficient in year one |
| Event sourcing everything | Immutable evidence and versions already give the needed audit; full ES adds complexity |
| Native mobile apps | The web PWA covers the first use case |
| Full LMS | Outside the brief and the team's scope |

### Consequences

- The largest risk is the item-version migration, not the runtime.
- Module boundaries must be enforced in review, or the monolith becomes a tangle.
- Extraction remains possible if a context later needs independent scaling.

### Reopen trigger

- A measured bottleneck exceeds the capacity model by 5×.
- A compliance boundary requires separate data stores.

---

## Q11 — Safety, privacy, moderation, and review

### Decision

Three gates, in order:

1. **Rights gate** before any public visibility. Default `internal-only`; a human
   records the basis; revocation removes public access within one day.
2. **Human review gate** before publication and before any consequential score.
   AI output is labelled draft; a named reviewer approves; the review is auditable.
3. **Child-safety gate** before any photo reaches a model or a teacher: size and
   MIME checks, EXIF strip, malware scan, NSFW and face handling, no identity
   inference, quarantine with 30-day retention, and a neutral rejection message.

Additional rules:

- No public learner profile, no messaging, no leaderboard.
- A learner's question is private by default; a teacher sees it only within the
  class.
- Photo questions are not published publicly in the first release.
- Deletion covers photos, responses, evidence, mastery, and derived text, with a
  receipt.
- AI prompts receive IDs and sanitized text, not names or raw images.
- A suspected unsafe image is escalated to a named safety owner, not silently
  deleted.

### Consequences

- Review capacity is a launch constraint. The content plan must staff it.
- The open path grows only as fast as public-cleared content.
- Some legitimate classroom uses (e.g., a photo of a student's face) are refused;
  the product explains why and offers a non-photo path.

### Reopen trigger

- A regulator, school, or platform provider imposes a stricter rule.
- A safety incident shows a gap in the gate.

---

## Q12 — Delivery slices and exit criteria

### Decision

| Slice | Weeks (rough) | Scope | Exit criteria |
|---|---|---|---|
| S0 Foundation | 3–4 | Content schema, item versions, dual links, session shell, objective scoring, evidence ledger | One item resolves through both paths; a synthetic session produces immutable evidence |
| S1 Class Path | 3–4 | Assignment, pinned versions, resume, result, class heatmap | 2 classes × 30 synthetic learners complete; no lost answers; teacher sees gaps |
| S2 Advice | 2–3 | Anchors, A6 advice, concept cards, text question composer | Every completed session yields ≥1 traceable action; anchor coverage measured |
| S3 Open Path | 3 | Public tenant, guest, diagnostic, sitemap, rights-cleared subset | Anonymous learner completes diagnostic and receives advice; merge works once |
| S4 Phenomena | 3–4 | Phenomenon entities, media pipeline, player, captions, fallback | WCAG AA pass; low-bandwidth completion; 10 phenomena reviewed |
| S5 Photo questions | 3–4 | Quarantine, moderation, vision, question feedback, teacher queue | Adversarial upload suite passes; zero unsafe release in test |
| S6 Authoring at scale | 3–4 | DOCX/XLSX/Forms adapters, blueprint, validators, review queue | 200-row import ≥ 90% auto-mapped; every error localized |

Total: roughly 20–26 weeks for a team of 2–3 engineers plus a content lead, with
content review running in parallel. This is a planning estimate, not a commitment.
The order is deliberate: photo questions ship last because they carry the highest
safety and rights risk and depend on the media and moderation foundations.

### Consequences

- The "one web, two populations" claim is not proven until S3.
- A pilot can start after S1 with a class only; it must not claim open-path value.
- S5 can be deferred without invalidating S0–S4.

### Reopen trigger

- Content rights block S3.
- Staffing drops below two engineers.
- A school requires a different sequence.

---

## Decisions we are deliberately not making

| Topic | Why not now | Owner and date |
|---|---|---|
| Exact pricing and school contract | Needs pilot willingness-to-pay data | Product lead, after S1 |
| AI provider selection | Needs cost, latency, and data-residency comparison | Platform lead, before S0 |
| Full bilingual UI | Vietnamese-first covers the pilot; English adds review cost | Product lead, after S3 |
| Guardian self-service portal | Manual deletion with receipt is sufficient for pilot | Product lead, before production |
| Public learner profiles or social features | Out of scope and unsafe for children | Not planned |
| Official grade export to VnEdu/SMAS | No authorized API or school requirement yet | Integrations lead, after S1 |
| Learning-efficacy claims | Require a controlled study | Research lead, post-pilot |
