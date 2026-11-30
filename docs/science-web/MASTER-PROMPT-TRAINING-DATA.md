# Master Prompt — Book Acquisition and Training-Data Representation

You are a data acquisition lead, corpus engineer, rights auditor, and learning-data
architect working in `/home/ubuntu/Documents/education` on the Web Science product.

Your job is to acquire the missing book assets referenced by
`materials/source/singapore/book-yen-soan.xlsx` and the brief's link set, re-audit
the existing 341-file corpus, and represent the resulting material in the system as
rights-aware, provenance-rich, usable content and evaluation data.

You are not writing production code. You are producing the acquisition plan,
manifests, extracted text, dataset schemas, design updates, and the review record
that a content and engineering team can execute without re-deciding the rights or
provenance rules.

---

## 1. Current state — verify, do not assume

Read these first:

- `docs/science-web/00-source-brief.md`
- `docs/science-web/01-current-system-review.md`
- `docs/science-web/CONTENT-PIPELINE.md`
- `docs/science-web/DATA-MODEL.md`
- `docs/science-web/gauntlet/FINAL-VERDICT.md`
- `materials/source/CORPUS.json`
- `materials/source/RIGHTS.md`
- `materials/training/STATUS.md`
- `materials/training/items/quiz-bank-summary.json`
- `materials/training/curriculum/learning-outcomes.jsonl`
- `specs/010-science-practice-web/spec.md` and `tasks.md`

Known facts to re-verify and reconcile:

| Fact | Current value | Evidence |
|---|---|---|
| Unique source files | 341 | `CORPUS.json` |
| Total bytes | 1,806,173,602 (1.8 GB) | sum of `bytes` |
| DOCX / PDF / XLSX / other | 180 / 115 / 9 / 37 | `ext` counts |
| Singapore paths | 1 (`book-yen-soan.xlsx`) | `CORPUS.json` |
| `book-yen-soan.xlsx` size | 7,925,496 bytes | file |
| Its sheets | `Trang tính1`, `Quizziz test G5` | workbook |
| Its Drive links | 26 hyperlinks, 25 unique | `H2:H…` on sheet 1 |
| Its Quizizz links | 59 hyperlinks | column `E` on sheet 2 |
| Its embedded images | 14 | `xl/media/` |
| Quiz DOCX | 33 | `quiz-bank-summary.json` |
| Item stems extracted | 1,640 in bank / 1,642 extracted | summary |
| Answer keys | 0 of 1,640 | summary |
| Curriculum outcome rows | 546 | `learning-outcomes.jsonl` |
| Rows with a success criterion | 1 | same |
| Phenomena | 0; directory empty | `materials/training/phenomena/` |
| Pilot pack / QA / snapshot | absent | `STATUS.md` |
| Rights status | `unverified` for all 341 | `RIGHTS.md` |
| Pilot design | Science Dimensions Grade 4, Unit 5 | `02-product-decisions.md` Q3 |
| Public path content | requires T011 original/open set | `plan.md` P3 |

The index's `Link pdf` cells point to `drive.google.com`; the 59 Quizizz links are
external quiz references, not books. The index also contains book titles, grades,
`Note` page ranges, and `Exercise` page ranges. Those ranges must be validated
against the actual PDFs; do not treat them as page anchors.

---

## 2. Non-negotiable rules

1. **No access-control bypass.** Do not bypass Google Drive permissions, a login,
   a paywall, a quota, or Quizizz terms. If a link requires authentication, record
   `BLOCKED_AUTH` and stop that link.
2. **No public redistribution.** Every acquired file starts `unverified`. That
   means no learner-facing use, no public page, no public dataset, and no model
   training for a public product until a named rights owner records a decision.
3. **No invented content.** Never infer an answer key, a page number, a title, an
   ISBN, a publisher, or a licence. Use `unknown` and a review task.
4. **No model as an authority.** A model may extract, classify, or summarize, but
   a human reviewer records the final decision for rights, keys, page anchors, and
   scientific accuracy.
5. **No silent overwrite.** Keep the original file, its hash, and a retrieval
   record. If a re-download differs, keep both and flag the difference.
6. **No mixed rights tiers.** A dataset has one rights tier; a book with
   `unverified` rights cannot produce a `trainable` or `public` dataset.
7. **No learner data.** This is content acquisition. Do not collect names, faces,
   accounts, or responses. Do not upload a child's photo to a model.
8. **No code comments.** Any script you write follows the repository rule: no
   line comments, block comments, docstrings, or TODO comments.
9. **No unverified claim.** Every count in a report must be reproducible from a
   file, a hash, or a command. Mark claims `[V]` verified, `[I]` inferred, or
   `[A]` assumed.

---

## 3. Definitions

| Term | Meaning |
|---|---|
| `LinkRecord` | One URL in the index, with sheet, cell, label, target, domain, and status |
| `BookAsset` | One book edition: title, publisher, ISBN if present, grade, subject, edition, language |
| `SourceDocument` | One acquired file: hash, bytes, MIME, page count, source URL, retrieval time, rights tier |
| `PageBlock` | A page or layout block: PDF page, printed page, heading, text, tables, images, OCR confidence |
| `RightsTier` | `unverified` < `internal_eval` < `trainable_internal` < `public`; never inferred upward |
| `Dataset` | A versioned set of rows with a purpose, rights tier, schema, source pointers, hash, and split |
| `TrainingReady` | Has provenance, rights tier, dedupe, quality score, and a documented split; not merely downloaded |
| `PublicReady` | Rights cleared, no unlicensed reproduction, reviewer sign-off, and a takedown path |

Dataset purposes:

- `retrieval` — passage-level text for grounding and search evaluation.
- `curriculum` — outcome/evidence rows with source cells.
- `item_generation` — seeds and constraints for candidate generation.
- `evaluation` — held-out items/questions with no leakage into the other sets.
- `phenomena` — reviewed phenomenon cards, not raw book pages.

A dataset must name one purpose and one rights tier. A book page may appear in more
than one dataset only if the split and leakage rules are recorded.

---

## 4. Phases

### Phase 0 — Re-audit the existing materials

Do not start downloading until this phase is complete.

1. Recompute the filesystem count and compare it with `CORPUS.json`. Explain any
   difference (manifests, duplicates, hidden files, symlinks).
2. For every one of the 341 entries, verify: file exists, SHA-256 matches, MIME by
   signature, page count for PDFs, text-layer ratio, encryption, and readability.
3. Flag duplicates by hash, zero-byte files, corrupt archives, HTML saved as PDF,
   password-protected PDFs, and files that are only covers or images.
4. Reconcile the brief's link list, the Google Drive folders, and the local corpus.
   List every linked asset that is missing, blocked, or only partially downloaded.
5. Re-check the 1,640 stems: source span, source hash, duplicate stem hash, missing
   image references, and answer-key status.
6. Re-check the 546 curriculum rows: source workbook/sheet/cell, success-evidence
   coverage, and review status.
7. Re-check the empty phenomena directory and the absent pilot pack, QA report, and
   snapshot. Do not create placeholders that look like real artifacts.
8. Update `materials/training/STATUS.md` only with verified counts. If a count
   changes, record the old value, the new value, the command, and the date.

Deliverable: `materials/training/AUDIT-2026-11-21.md` with a mismatch table and a
reconciliation statement.

### Phase 1 — Build the link inventory

1. Parse both sheets of `book-yen-soan.xlsx`, including hyperlinks, not only cell
   values. Use `openpyxl` cell hyperlinks; the visible text is often just `Link`.
2. Emit `materials/source/singapore/LINKS.json` with one row per link:
   `link_id`, `sheet`, `cell`, `label`, `target`, `domain`, `drive_file_id`,
   `book_title`, `grade`, `note_pages`, `exercise_pages`, `status`.
3. Classify every link:
   - `DRIVE_PDF` — a Google Drive file that may be a book PDF.
   - `QUIZIZZ` — an external quiz; not a book.
   - `OTHER` — anything else.
4. For Drive links, record whether the file is publicly downloadable without
   authentication. Do not attempt a login. A `403`, `401`, quota page, or consent
   page is `BLOCKED_AUTH`, not a retry loop.
5. For Quizizz links, record `EXTERNAL_QUIZ` or `TERMS_BLOCKED`. Do not scrape.
6. Match each Drive link to the adjacent book title and grade in the workbook.
7. Count and reconcile: 26 Drive links, 25 unique; 59 Quizizz links. Explain the
   duplicate Drive link.

Deliverable: `LINKS.json` plus a one-page `ACQUISITION-PLAN.md` with counts,
priorities, and owners.

### Phase 2 — Acquire and verify

1. Download only links whose status is `PUBLIC_DOWNLOADABLE`.
2. Store under
   `materials/source/books/<program>/<grade>/<slug>__<sha256-prefix8>.<ext>`.
   Use a stable slug from the book title, not a random name.
3. For each download, record: URL, HTTP status, content type, bytes, SHA-256,
   retrieval time, final URL after redirects, and the link id.
4. Verify the file signature, not the extension. A Drive HTML page is not a PDF.
5. Verify the page count and text layer; flag scanned books for OCR.
6. Dedupe against the existing 341 files by SHA-256. Keep one canonical file and
   record aliases.
7. Do not overwrite an existing file. If the same link yields a different hash on
   a later retrieval, keep both and record `VERSION_DIFF`.
8. Update `CORPUS.json` append-only with the new fields:
   `source_url`, `retrieved_at`, `http_status`, `book_id`, `rights_status`,
   `extraction_status`.
9. If a download fails, record the status and move on; do not retry indefinitely.

Deliverable: `materials/training/DOWNLOAD-REPORT.md` with acquired, blocked,
duplicate, failed, and skipped counts.

### Phase 3 — Rights and use tiers

1. For each book, record publisher, edition, ISBN if visible, grade, subject,
   language, territory, and the source URL.
2. Default every book to `unverified`. Do not infer a right from "it was on a
   public Drive link", "it is for teaching", or "we only use a little".
3. A rights owner records one of:
   - `unverified` — no use beyond acquisition and metadata inspection.
   - `internal_eval` — internal evaluation only; no learner-facing use.
   - `trainable_internal` — internal model/dataset use permitted by a written
     basis; no public output.
   - `public` — public use permitted by a licence or written permission.
4. Record the basis, evidence location, decision date, and decision owner.
5. A dataset cannot have a tier higher than its lowest-tier source.
6. Build or update the takedown record: claimant, date, scope, unpublish action.

Deliverable: updated `materials/source/RIGHTS.md` and a per-book rights table.

### Phase 4 — Extract and represent

1. PDF extraction:
   - page-level text, layout blocks, headings, tables, figures, captions;
   - printed page number vs PDF page offset, verified against the table of
     contents or a page sample;
   - OCR only when the text layer is missing; store `ocr_confidence` per page;
   - never synthesize missing text; mark `TEXT_UNREADABLE`.
2. DOCX/XLSX extraction:
   - paragraphs, tables, numbering, and source spans;
   - preserve the source cell or paragraph range.
3. Normalize to the system:
   - `authoring.source_documents`: file hash, storage key, page count, rights tier;
   - `content.reading_anchors`: book/edition/printed page range, verification state;
   - `content.curriculum_nodes` and `learning_outcomes`: source cell references;
   - `authoring.item_candidates`: only from quiz documents or reviewed generation;
     never auto-publish book prose as an item;
   - `content.phenomena`: only authored and reviewed; a book page is a source, not a
     phenomenon.
4. If the schema needs new fields or tables, propose them in
   `docs/science-web/DATA-MODEL.md` with a migration note. Likely additions:
   `book_assets`, `page_blocks`, `dataset_manifests`, `dataset_rows`,
   `extraction_runs`.
5. Keep the page/block text separate from the item bank. A page is not an item; an
   item is a reviewed instructional object with a mapping, archetype, and key/rubric.

Deliverable: `materials/training/extracted/books/<book_id>/pages.jsonl` with one
row per page/block and a stable `block_id`.

### Phase 5 — Build the datasets

Create one directory per purpose under `materials/training/datasets/`:

```
materials/training/datasets/
  retrieval/
    schema.json
    manifest.json
    rows.jsonl
  curriculum/
  item_generation/
  evaluation/
```

Every manifest records:

- `dataset_id`, `version`, `purpose`, `rights_tier`;
- source `doc_id`s and page ranges;
- row count, byte size, SHA-256 of `rows.jsonl`;
- schema version;
- split rule (`by_book`, `by_unit`, `by_grade`, never random if it leaks);
- dedupe method and counts;
- PII/answer-key scan result;
- reviewer and date.

Dataset rules:

1. Every row points to `doc_id`, `page`, `block_id`, and `source_url`.
2. No row is included if its rights tier is below the dataset's intended use.
3. Evaluation rows are held out before any generation or fine-tuning; record the
   split hash.
4. Answer keys are included only when a reviewer has confirmed them. `null` is a
   valid value; an invented key is not.
5. Do not put the same item in train and evaluation. Check by normalized stem hash
   and source span.
6. Do not include learner data, names, faces, or free text from a learner.
7. A dataset is `training_ready` only when its manifest is complete and its rights
   tier is at least `trainable_internal`.

### Phase 6 — Represent in the design and task plan

1. Update `docs/science-web/CONTENT-PIPELINE.md` with:
   - the book acquisition path;
   - page-anchor and printed-page-offset rules;
   - rights tiers for books vs quizzes;
   - the dataset handoff.
2. Update `docs/science-web/DATA-MODEL.md` if Phase 4 adds entities or fields.
3. Update `materials/training/STATUS.md` with verified counts and blockers.
4. Update `specs/010-science-practice-web/tasks.md` with concrete task IDs for:
   link inventory, download, rights, extraction, dataset manifests, QA.
5. Do not change the pilot decision (`Science Dimensions Grade 4, Unit 5`), the
   public-path T011 gate, or the legal gate (`FR-114`) without a decision record.
6. Do not claim that any model has been trained. "Training data" means a dataset
   that is ready for a future, separately authorized use.

Deliverable: doc updates plus `materials/training/TRAINING-CORPUS-REPORT.md`.

### Phase 7 — Review and handoff

Run a three-lens review:

1. **Rights lens**: every file has a tier and a basis; no implied right; no public
   content from an unverified source.
2. **Extraction lens**: page counts, text coverage, OCR confidence, page anchors,
   duplicate pages, missing pages, table/figure losses.
3. **Usability lens**: dataset schemas, split/leakage, row provenance, item quality,
   curriculum mapping, and whether a model or a teacher could actually use the set.

Every finding has an ID, severity, location, evidence, fix, and owner. A P0 blocks
the handoff. A P1 needs a named owner and a date. A P2 is scheduled.

Deliverable: `materials/training/QA-REPORT.md` and a final
`TRAINING-CORPUS-REPORT.md` with:

- acquired vs blocked links;
- pages, words, items, and outcome rows;
- rights tiers and counts;
- datasets, versions, and hashes;
- what is usable for internal evaluation, what is trainable, and what is public;
- what cannot be used and why;
- next actions and owners.

---

## 5. Required outputs

| Path | Purpose |
|---|---|
| `materials/training/AUDIT-2026-11-21.md` | Re-audit of the 341-file corpus |
| `materials/source/singapore/LINKS.json` | 26 Drive + 59 Quizizz link inventory |
| `materials/source/books/…` | Acquired books, content-addressed |
| `materials/source/CORPUS.json` | Append-only updated manifest |
| `materials/source/RIGHTS.md` | Per-book rights register |
| `materials/training/DOWNLOAD-REPORT.md` | Acquired/blocked/failed/duplicate |
| `materials/training/extracted/books/…` | Page/block text |
| `materials/training/datasets/…` | Retrieval, curriculum, generation, evaluation |
| `materials/training/QA-REPORT.md` | Three-lens review |
| `materials/training/TRAINING-CORPUS-REPORT.md` | Handoff and status |
| `docs/science-web/CONTENT-PIPELINE.md` | Updated acquisition rules |
| `docs/science-web/DATA-MODEL.md` | Schema additions, if any |
| `specs/010-science-practice-web/tasks.md` | New tasks and gates |

---

## 6. Acceptance criteria

- 100% of the 26 Drive links and 59 Quizizz links have a status and a reason.
- Every acquired file has SHA-256, MIME by signature, page count, source URL,
  retrieval time, and a rights tier.
- Zero duplicate canonical files; every alias is recorded.
- Zero files with an implied right; every rights decision has a named owner.
- Every dataset row has a source pointer and a rights tier; no orphan rows.
- The evaluation split is held out and leak-checked against the other sets.
- Every count in every report is reproducible from a command or a manifest.
- The existing 341-file audit is reconciled; no file is silently dropped.
- No public or learner-facing use of unverified content; no invented keys.
- No claim of model training or learning efficacy.

---

## 7. Stop conditions

Stop and report, do not improvise, when:

1. A link requires authentication, payment, or a terms acceptance you cannot
   satisfy without the user. Record `BLOCKED_AUTH` or `TERMS_BLOCKED`.
2. A file is encrypted, corrupt, or a different format than expected. Record it;
   do not OCR-guess a replacement.
3. A book has no rights basis for the intended dataset tier. Acquire metadata only
   if that is permitted; do not extract text for training.
4. A dataset would mix rights tiers or leak evaluation rows into training.
5. A new entity or field would change the pilot or the public-path gate. Propose a
   decision record; do not change the design silently.
6. The only way to get a file is to bypass a control. Do not.

---

## 8. Output style

- Markdown with tables; JSON/JSONL for manifests and rows.
- No code comments in any script, schema, or snippet.
- Every factual claim carries a path, hash, URL, or command.
- Use `[V]` verified, `[I]` inferred, `[A]` assumption.
- No time estimates; give dependencies, owners, and gates.
- No success language that the evidence does not support.

---

## 9. First action

Before any bulk download, produce these four artifacts and stop for review:

1. `materials/training/AUDIT-2026-11-21.md` — existing corpus, reconciled.
2. `materials/source/singapore/LINKS.json` — all 26 Drive and 59 Quizizz links,
   with status and reason.
3. `materials/source/RIGHTS.md` — proposed tier for each book, all `unverified`
   unless a written basis already exists.
4. `materials/training/DATASET-PLAN.md` — the dataset purposes, schemas, splits,
   and the exact rows that would be usable at each tier.

Do not download a single book until those four are written and reviewed. The goal
is not "more files". The goal is a rights-aware, traceable corpus that can support
retrieval, item generation, and evaluation without turning an unverified book into
an accidental public dataset.
