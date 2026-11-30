# Web Science — Design Package

**Status**: Draft design; gauntlet complete (10/10, 89 findings, design-side P0 closed)
**Verdict**: CONDITIONAL PASS with external blockers B1–B12
**Date**: 2026-11-21
**Working domain**: `chamhoctomo.vn`
**Spec Kit feature**: `specs/010-science-practice-web/`
**Source**: Google Doc "Web Sci" (accessed 2026-11-21)
**Materials**: `materials/source/` (downloaded corpus), `materials/training/` (derived)

---

## 1. What this package answers

The source brief asks for one web product that serves two student populations, uses
a Science Dimensions question bank, adds a textbook-independent domain/grade index,
turns results into personalised advice (re-read, extend, ask with a photo), and
builds understanding from facts → concepts → phenomena. It also asks which domain
to register.

The package answers all twelve source questions in `02-product-decisions.md` and
specifies the product in `specs/010-science-practice-web/`.

The short answer:

- **One content graph, two paths.** The Class Path follows book/syllabus units; the
  Open Path follows domain/grade. Both resolve to the same item versions.
- **Practice and assessment are separate tracks.** Immediate formative feedback and
  a labelled teacher class aggregate are allowed; admitted assessment evidence
  keeps the existing teacher-approval gate.
- **Every result ends in three actions.** Re-read a verified anchor, extend with a
  transfer task, or ask a question (optionally from a photo).
- **Phenomena are first-class objects**, not media attached to a quiz.
- **Photographs are last and fail closed.** Quarantine, moderation, EXIF strip, no
  identity inference, 30-day retention.
- **The public path is rights-gated.** The downloaded books are internal-only until
  a licence or permission exists.

---

## 2. Reading order

| Step | Document | Why |
|---|---|---|
| 1 | [00-source-brief.md](00-source-brief.md) | The brief, glossary, assumptions, Q1–Q12 |
| 2 | [01-current-system-review.md](01-current-system-review.md) | What exists, what is reused, the two-spine correction |
| 3 | [02-product-decisions.md](02-product-decisions.md) | One decision per source question |
| 4 | [HLD.md](HLD.md) | Actors, containers, flows, quality attributes, capacity |
| 5 | [ARCHITECTURE.md](ARCHITECTURE.md) | Modules, runtime, tenancy, media, AI gateway, deployment |
| 6 | [LLD.md](LLD.md) | State machines, transactions, idempotency, offline, errors |
| 7 | [DATA-MODEL.md](DATA-MODEL.md) | Tables, invariants, RLS, retention, migration |
| 8 | [ALGORITHMS.md](ALGORITHMS.md) | Mastery, selection, advice, anchors, photo, blueprint |
| 9 | [API.md](API.md) | Endpoints, payloads, auth matrix, error contracts |
| 10 | [UX-FLOWS.md](UX-FLOWS.md) | Two doors, session, phenomenon player, advice, photo |
| 11 | [CONTENT-PIPELINE.md](CONTENT-PIPELINE.md) | Import, LO/SE, blueprint, AI generation, review, rights |
| 12 | [TRACEABILITY.md](TRACEABILITY.md) | Q → requirement → component → test → evidence |
| 13 | [OPERATIONS.md](OPERATIONS.md) | On-call, severity, runbooks, restore, support, change control |
| 14 | [specs/010-science-practice-web/](../../specs/010-science-practice-web/) | Spec, plan, research, data model, contracts, tasks, checklist |

The recon evidence is in [`recon/`](recon/):
`current-system.md`, `content-assets.md`, `ux-audit.md`, `domain-market.md`.

The gauntlet record is in [`gauntlet/`](gauntlet/), one file per round plus a final
verdict.

---

## 3. Materials

The brief's links were downloaded on 2026-11-21 into `materials/source/`:

- 341 unique files, 1.8 GB: 180 DOCX, 115 PDF, 9 XLSX, 37 other.
- 33 quiz DOCX, Grade 1–5 unit books, lesson plans, 6 syllabus workbooks, and a Singapore
  book/page index. Exact counts and file types are in
  [`materials/training/STATUS.md`](../../materials/training/STATUS.md).
- Every file has a SHA-256, `rights_status: unverified`, and no rights basis. See
  [`materials/source/RIGHTS.md`](../../materials/source/RIGHTS.md).

`materials/training/` contains only what was actually extracted:

- 1,640 item stems with source spans and **zero answer keys**;
- 546 curriculum outcome rows, of which **one** has a success criterion;
- an empty `phenomena/` directory;
- **no** pilot pack, QA report, or frozen snapshot.

The materials gate is defined in `specs/010.../tasks.md` Phase 0. Gate M is
**blocked** on keys, success evidence, phenomena, the pilot pack, and QA. No
downloaded book is public. No item is teacher-reviewed. No answer key exists,
official or proposed.

---

## 4. Status and evidence

| Claim | Status |
|---|---|
| Domain | Recommendation only; `chamhoctomo.vn` is not confirmed registered |
| Source brief accessed and normalized | Verified |
| Current system mapped | Verified at commit `af455084` |
| Links downloaded and hashed | Verified 2026-11-21; 341 unique files |
| Item stems extracted | Verified, 1,640 candidates with source spans |
| Answer keys | **Absent: 0 of 1,640**; blocker B1 |
| Curriculum outcomes | 546 extracted, unreviewed; 1 success criterion; blocker B2 |
| Phenomena | **Absent**; blocker B3 |
| Pilot pack and QA | **Absent**; blocker B4 |
| Rights | **Unverified for all 341 files**; no public or learner use |
| Design | Draft; gauntlet complete; conditional pass |
| Implementation | None |
| Pilot | None |
| Real learner data | None; blocked by FR-114 until DPIA, DPA, consent, and breach procedure |
| Learning efficacy | Not claimed |

The exact counts, evidence paths, and blockers are in
[`materials/training/STATUS.md`](../../materials/training/STATUS.md).

---

## 5. Claims discipline

The package is a design, not a pilot result. External copy must follow this table.

| May say | Must not say |
|---|---|
| "Designed for Grade 4 Science Dimensions practice" | "Official Science Dimensions partner" or "HMH-approved" |
| "Practice signals, not grades" | "Personalised learning proven to improve scores" |
| "Teacher-reviewed" only when the review record exists | "AI teacher" or "automatically graded" |
| "E3 synthetic run" when the named evidence exists | "Pilot-proven", "school-approved", "safe for children" |
| "Mastery band" with a sample size and the heuristic caveat | A percentage mastery or a rank |
| "Rights unverified" for the downloaded corpus | "Licensed content" or "public domain" |

The domain `chamhoctomo.vn` is a recommendation, not a registration. Do not print it
on a school document until the registration receipt exists. The product name and the
`.edu.vn` path are not legal claims.

## 6. Document conventions

- `MUST`, `MUST NOT`, `SHOULD`, `MAY` follow RFC 2119.
- `[target]` is a design target; `[assumption]` is unverified; `[measured]` has a
  procedure and result.
- Vietnamese terms appear in parentheses on first use.
- Mermaid diagrams carry a caption naming the claim they support.
- No code comments in schemas or snippets.
