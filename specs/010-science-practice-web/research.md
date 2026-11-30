# Research: Web Science Practice Platform

**Date**: 2026-11-21
**Status**: Draft
**Evidence levels**: repository inspection `[V]`, web verification `[W]`,
inference `[I]`, assumption `[A]`

---

## 1. Research questions

1. Does the repository contain the brief's named assets and a usable item bank?
2. Can the current item, scoring, and evidence spine support practice and advice?
3. Which content model is required for dual navigation and phenomena?
4. What is the smallest architecture that serves both audiences?
5. What are the legal and child-safety constraints on the book content and photos?
6. What is a realistic first content slice?

---

## 2. Findings

### 2.1 The named assets are absent from the repository

`[V]` No Science Dimensions book, `Science Syllabus Dimension 24 25`,
`Book Yến soạn.xlsx`, quiz link set, NotebookLM Word export, or Google Classroom
form export existed in the repository before this engagement.

`[V]` The brief's links resolve to:

- a Google Sheets quiz index with 33 Word quiz documents and 66 Classroom links;
- a Drive folder of grade-level unit books and lesson materials;
- a Drive folder of Grade 1–5 syllabus spreadsheets;
- a 1,000-row Singapore book/page index with 85 links.

`[V]` The links were downloaded on 2026-11-21 into `materials/source/`: 341 unique
files, 1.8 GB, 180 DOCX, 115 PDFs, 9 XLSX. These are the actual materials, not the
repository's earlier claims.

`[I]` The corpus is sufficient to build a Grade 4 pilot with real quiz stems, unit
books, lesson plans, and syllabi. It is not sufficient to score or publish a bank:
all 1,640 extracted items lack answer keys, the phenomena directory is empty, and
every source remains `rights_status: unverified`.

### 2.2 The current system is a strong assessment spine with no content

`[V]` The current application has 117 tables, forced RLS, immutable rubrics,
snapshot publication, teacher review, and an adaptive assessment runtime. It has no
textbook/unit/LO/SE model, no phenomenon or media model, no student upload, no
public tenant, and no learner advice object. The seeded bank is empty; the legacy
demo has four questions.

`[I]` Reuse the spine, build the content domain. Do not fork the evidence model.

### 2.3 Teacher approval is the admission gate

`[V]` `evidence_admission.py` admits only teacher-approved evaluations; auto
approval is off and requires strict conditions. The constitution classifies
automated learner evaluation as high-risk.

`[I]` A practice product that wants immediate feedback must introduce a separate
**formative** track, not relax the assessment gate. The design does this with
`formative_evidence` and `formative_mastery`; summative evidence stays in the
existing spine.

### 2.4 Two evidence spines already exist

`[V]` The legacy imported-result spine and the adaptive assessment spine are not
unified. Adding a third would double count.

`[I]` The new formative projection must be explicitly non-admissible and must never
be summed with assessment evidence. A dashboard that mixes them is a defect.

### 2.5 The exam matrix exists; the axes are wrong for this product

`[V]` `assessment_blueprints` stores cells of `{concept_id, item_type, count}` and
reports missing cells. The UI calls it "ma trận đề".

`[I]` Extend the cell shape to outcome × archetype × difficulty × phenomenon;
reuse the completeness and publish gate. Do not build a second matrix subsystem.

### 2.6 Media is the largest implemented gap

`[V]` No item media column, no phenomenon table, no media derivatives, no alt text,
no student upload. The library has page anchors and paper scans, but not a media
domain.

`[I]` A phenomenon player without a phenomenon entity would be a media carousel
over a text schema. Build the entity and the rights record first.

### 2.7 Domain and rights

`[W]` `.edu.vn` is activity-based in Circular 48/2025, not restricted to licensed
schools; registrar practice is stricter, and a product brand may fail a school-type
naming convention. `.vn` is the recommended primary; `.com.vn` and `.com` are
defensive. No lawyer is required by the circular.

`[W]` Article 25(1)(c) of the IP Law can plausibly cover a closed, access-controlled
classroom pilot, not a public question bank or a scanned library. "AI-generated"
does not cure derivative rights. NotebookLM output remains book-derived.

`[W]` Law 91/2025, Decree 356/2025, and Decree 330/2026 impose age gating, guardian
consent, DPIA, cross-border filing, and 72-hour breach notification. Photo upload is
the highest-risk feature.

`[I]` The class pilot can use internal content with a rights record and counsel
review; the public path must launch with original or open-licensed content only.

### 2.8 Google Classroom

`[W]` The Classroom API cannot create quiz assignments or write grades into
teacher-created coursework. Add-ons require paid Workspace tiers. The practical
first release is a file import/export plus a "Share to Classroom" link, not an API
dependency.

---

## 3. Alternatives considered

### 3.1 Two products versus one

| Option | Content cost | Speed | Risk |
|---|---|---|---|
| Two separate sites | Double | Slow | Drift, split evidence |
| One site, duplicated banks | Double review | Medium | Identity fragmentation |
| One site, one item store, two query paths | Single review | Fast | Query and mapping complexity |
| One site, one tag only | Low | Fast | Cannot dual-navigate |

**Decision**: one item store with join tables per axis. The navigation paths are
queries, not copies.

### 3.2 Science Dimensions only versus multi-program

| Option | Readiness | Rights | Fit |
|---|---|---|---|
| Science Dimensions only | Blocked until documents and rights arrive | Unverified | Exact to brief |
| MOET KHTN only | Verified outcome table in local cache | Reference use; public needs care | Partial |
| Multi-program, pilot on the ready one | Ready | Per-program gate | Preserves both |

**Decision**: multi-program model; the pilot is Science Dimensions Grade 4, Unit 5.
The downloaded corpus makes an internal Grade 4 pilot feasible for design and
synthetic implementation; public release still needs a licence and original work.

### 3.3 Evidence model

| Option | Immediate feedback | Teacher gate | Audit | Complexity |
|---|---|---|---|---|
| Relax teacher approval | Yes | No | Good | Low but unconstitutional |
| One new practice spine | Yes | Separate | Good | Medium; third spine risk |
| Formative projection + existing assessment spine | Yes | Yes | Good | Medium; explicit tracks |
| Event sourcing everything | Yes | Yes | Best | High; unnecessary |

**Decision**: formative projection plus existing assessment spine.

### 3.4 Media delivery

| Option | Cost | CSP fit | Low bandwidth |
|---|---|---|---|
| Third-party embed (YouTube) | Low | Fails self-only CSP | Poor |
| Self-hosted MP4/HLS + CDN | Medium | Fits | Good |
| Animated GIF only | Low | Fits | Poor (size) |
| Text + still image only | Low | Fits | Best |

**Decision**: self-hosted derivatives with poster/text fallback; video optional,
not required for an item.

### 3.5 Search

| Option | Ops cost | Quality | Scale |
|---|---|---|---|
| Postgres FTS + joins | Low | Adequate for 5k–50k items | Medium |
| Separate search cluster | High | High | High |
| pgvector HNSW | Medium | Good for paraphrase | Medium |
| Client-side filter | Low | Poor | Low |

**Decision**: Postgres FTS + concept/archetype joins in year one; defer dense
retrieval until measured insufficient.

---

## 4. Decisions

| ID | Decision | Evidence | Reopen |
|---|---|---|---|
| R1 | One content graph, two paths | Content audit, HLD | A licence forbids shared items |
| R2 | Item versioning with dual links | Existing snapshot model | Migration cost too high |
| R3 | Formative projection, no third spine | Constitution, two-spine finding | Constitution changes |
| R4 | Human review for publication and summative scoring | Constitution | A validated auto-approval meets the threshold |
| R5 | Public tenant + guest, rights-cleared projection | Open-path requirement, child data | Abuse or regulation |
| R6 | Self-hosted media, no third-party embeds | CSP | CSP changes |
| R7 | Postgres-only infrastructure | Current runtime | Load or search quality |
| R8 | Photo last, fail closed | Child-safety law | A safer pipeline is validated |
| R9 | `.vn` primary, `.edu.vn` conditional | Domain research | School requirement |
| R10 | One-unit pilot, not one-grade | Content audit arithmetic | Content team capacity grows |

---

## 5. Open assumptions

| ID | Assumption | Verification | Reopen |
|---|---|---|---|
| A1 | Internal classroom use of downloaded books is permitted with a rights record | Counsel review | Rights holder objects |
| A2 | The Grade 4 corpus contains enough stems for a 40–60 item pilot after keys and phenomena are authored | Item-bank extraction plus key authoring | Extraction or review yields fewer |
| A3 | Teachers will review AI drafts within 48 h | Pilot queue metric | SLA missed |
| A4 | A guest public path can be moderated at 20k MAU | Abuse telemetry | Abuse exceeds capacity |
| A5 | Postgres FTS is adequate for the public catalogue | Search quality test | Poor recall |
| A6 | A single region meets the school latency expectation | Pilot RUM | p95 misses |
| A7 | Students have smartphones with 2 GB RAM and intermittent 3G/4G | Device survey | Low-end devices fail |
| A8 | The school accepts a formative-only result surface | Pilot interviews | Grade export required |
| A9 | A vision provider meeting no-training and region rules is available | Procurement | No provider |
| A10 | The content team can sustain 10–20 min per item | Time study | Cost too high |

---

## 6. Evidence gaps

1. No measured teacher review time.
2. No measured item difficulty or discrimination.
3. No accessibility audit of the new surfaces (only the current UI was reviewed).
4. No load test at 150 rps.
5. No school consent or pilot agreement.
6. No provider contract or data-processing agreement.
7. No rights clearance for any downloaded book.
8. No evidence that the phenomenon player improves understanding.

These gaps are not design failures. They are the reasons the package distinguishes
`[target]`, `[assumption]`, and `[measured]`, and why it does not claim efficacy.
