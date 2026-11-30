# Tasks: Web Science Practice Platform

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`
**Status**: Draft
**Rule**: every task has an observable output and a verification. A task is not done
because code exists; it is done when the named evidence exists.

---

## Phase 0 — Materials and provenance (do first)

### Current status (2026-11-21)

| Task | Status | Evidence |
|---|---|---|
| T001 | Done | `materials/source/CORPUS.json`, 341 unique files |
| T002 | Partial: stems only | 1,640 stems, 0 answer keys, 77 missing image references |
| T002a | Not started | Blocker B1; no key file exists |
| T003 | Partial | 546 outcome rows; 1 success criterion; 0 reviewed |
| T004 | Not started | `materials/training/sources/` is absent |
| T005 | Not started | `materials/training/phenomena/` is empty |
| T006 | Not started | `materials/training/pilot/` is absent |
| T007 | Not started | `materials/training/QA-REPORT.md` is absent |
| T008 | Partial | `materials/source/RIGHTS.md`: all 341 unverified, no basis |
| T009 | Not started | No snapshot exists |
| T010 | Not started | No Grade 4 Unit 5 success-evidence file |
| T011 | Not started | No original/open public item set |

The authoritative counts are in `materials/training/STATUS.md`. A "partial" task is
not a pass; Gate M stays closed.

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T001 | Download and hash every linked asset | `materials/source/CORPUS.json` | 341 unique files, SHA-256 per file, no failed link unrecorded | — |
| T002 | Build the item bank from the 33 quiz DOCX | `materials/training/items/quiz-bank.jsonl` | Every item has source hash and span; missing keys reported, not invented | T001 |
| T002a | Import or author answer keys for the pilot unit | `materials/training/items/keys-proposed.jsonl` | Every pilot item has a key with source, rationale, and a second reviewer; no key inferred from distractor order | T002 |
| T003 | Build the curriculum map from 6 syllabus workbooks | `materials/training/curriculum/curriculum.json` | Units/outcomes per grade; source cell for each | T001 |
| T004 | Build the source map for 115 PDFs and 180 DOCX | `materials/training/sources/source-map.json` | Type, grade, unit, pages, rights for each file | T001 |
| T005 | Extract 40–60 phenomena | `materials/training/phenomena/phenomena.jsonl` | Each has observable, mechanism, prompts, source | T003, T004 |
| T006 | Build the one-unit pilot pack | `materials/training/pilot/` | 40–60 items across 4 archetypes; 8–12 phenomena; rubrics; blueprint | T002–T005 |
| T007 | Audit materials for rights, schema, keys, duplicates | `materials/training/QA-REPORT.md` | Zero unlabelled rights; zero invented keys; duplicate list | T002–T006 |
| T008 | Record the rights position for every source | `materials/source/RIGHTS.md` | Each source has a status and a basis; public set is empty or cleared | T004 |
| T009 | Freeze the pilot content snapshot | `materials/training/pilot/snapshot.json` | Hash of every file; reproducible from the manifest | T006–T008 |
| T010 | Author and approve Grade 4 Unit 5 success evidence | `materials/training/curriculum/G4U5-SE.jsonl` | Every pilot outcome has at least one approved SE; reviewer named; no invented criterion | T003 |
| T011 | Author 40–60 original or open-licensed items for the public path | `materials/training/public/` | No HMH-derived text or figures; rights cleared; four archetypes; reviewer sign-off | T010 |

**Gate M**: no implementation task starts until T002a, T007–T010 pass. A missing
answer key, a missing success criterion, or an unlabelled right is a blocker, not a
warning. T011 is a separate gate for S3; the public path does not launch on the HMH
corpus.

---

## Phase 1 — Foundation (S0)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T101 | Migration 057: content schemas and tables | SQL migration | Applies from a clean DB; rollback plan documented | M |
| T102 | Migration 058: authoring, item versions, links | SQL migration | Immutability trigger tested; Q-weight constraint tested | T101 |
| T103 | Migration 059: practice session and responses | SQL migration | Partial unique index; idempotency test | T102 |
| T104 | Migration 060: formative evidence/mastery, advice | SQL migration | Append-only trigger; no assessment-spine writes | T103 |
| T105 | Migration 061: intake, media, moderation | SQL migration | Quarantine bucket policy; no public URL | T104 |
| T106 | RLS and isolation tests for every new table | Test suite | Foreign tenant read returns zero rows; public role excluded | T101–T105 |
| T107 | Content repository and domain invariants | `domain/content_graph.py` | Unit tests for publish/retire/mapping rules | T102 |
| T108 | Item versioning and dual-link service | `application/authoring_service.py` | One item resolves through both axes | T107 |
| T109 | Session start and item delivery | `application/practice_service.py` | Class and open session start; no answer key in payload | T103, T108 |
| T110 | Response save and resume | API + IndexedDB client | Two-tab conflict test; offline resume test | T109 |
| T111 | Deterministic scoring for objective types | `domain/scoring_policy.py` | No provider call; exact match/numeric/set/order tests | T109 |
| T112 | Evidence append and formative mastery | `domain/learning_model.py` | A1 worked example matches; supersession ignored | T104, T111 |
| T113 | Outbox and worker job kinds | Worker handlers | Crash/replay test; no duplicate evidence | T112 |
| T114 | Feature flags and config validation | `config.py` additions | Startup fails on missing model/price; flags recorded | T113 |

**Gate S0**: one published item resolves through both paths; a synthetic session
yields immutable formative evidence; no assessment-spine row is written.

---

## Phase 2 — Class Path (S1)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T201 | Teacher assignment create/publish | API + UI | Pins item versions; deadline and formative/summative mode | S0 |
| T202 | Class join by code + roster | API + UI | Wrong code neutral; no class enumeration | T201 |
| T203 | Session submit and result shell | API + UI | Idempotent submit; partial-submit rule | T201 |
| T204 | Class insights projection | Read model | Concept bands, misconceptions, freshness; no child ranking | T203 |
| T205 | Teacher review queue | API + UI | Approve/return; evidence quote per criterion; confirmation | T204 |
| T206 | Summative bridge to the assessment spine | Service | Admitted event only after teacher approval; no third spine | T205 |
| T207 | Offline queue and service worker | Client | Full session completes offline; syncs within 60 s | T203 |
| T208 | E2E: 2 classes × 30 learners | Synthetic run | Zero lost answers; zero duplicate canonical responses | T202–T207 |

**Gate S1**: E3 evidence on a synthetic class; teacher can review and admit a
summative response; no learner sees a score in the formative result.

---

## Phase 3 — Advice (S2)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T301 | Reading anchors and verification workflow | Content + Studio | Anchor has edition, page, reviewer, rights | S1 |
| T302 | Advice engine A6 | `domain/advice_policy.py` | At most 3 actions; one per type; evidence refs | T301 |
| T303 | Result and advice UI | Client | Reasons visible; insufficient-evidence state | T302 |
| T304 | Question composer (text) and unscored skill log | Client + API + `learning.skill_observations` | Saves private question; writes a skill observation; no mastery row; no photo needed | T303 |
| T305 | Advice replay and expiry | Test | Same snapshot/policy → same actions; 24 h expiry | T302 |
| T306 | Anchor coverage report | Studio | Percentage of weak concepts with a verified anchor | T301 |

**Gate S2**: every completed session yields at least one traceable action; anchor
coverage measured; no generic "review chapter" fallback without a message.

---

## Phase 4 — Open Path (S3)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T401 | Public tenant and guest identity | Migration + API | Guest cookie host-only; rate limit; no school record | S1 |
| T402 | Public catalogue and concept pages | SSR + API | Only published + cleared; no internal item | T401 |
| T403 | Open diagnostic selection | Service | 8–12 items; coverage and stopping rule | T402 |
| T404 | Guest merge | Service | Merges once; idempotent; evidence retained | T403 |
| T405 | Sitemap, robots, and SEO | Static/SSR | No internal or draft URL | T402 |
| T406 | Rights revocation drill | Ops test | Public page `410` within 60 s cache TTL | T402 |
| T407 | Anonymous E2E | Browser | Completes diagnostic and receives advice; merge once | T403–T405 |

**Gate S3**: the "one web, two populations" claim is proven with an anonymous run
and zero internal content in public responses.

---

## Phase 5 — Phenomena (S4)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T501 | Phenomenon authoring and review | Studio | Observable, mechanism, misconceptions, prompts required | S2 |
| T502 | Media derivatives and CDN | Worker | Poster/card/full/AVIF/WebP; hash; no EXIF | T501 |
| T503 | Phenomenon player | Client | Observe/wonder/explain/transfer; keyboard; reduced motion | T502 |
| T504 | Captions, transcripts, alt text | Content + UI | Every video has both; every image has alt | T503 |
| T505 | Low-bandwidth fallback | Client | Media blocked; item completable; payload ≤ 300 KB | T503 |
| T506 | WCAG 2.2 AA audit | Test + manual | Zero critical/serious axe violations; manual script | T503–T505 |
| T507 | 10 reviewed phenomena | Content | Each has media status, prompts, source, rights | T501 |

**Gate S4**: a learner on a throttled connection completes a phenomenon item; a
screen-reader learner completes the same; media has rights and alt text.

---

## Phase 6 — Photo questions (S5)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T601 | Upload intent and quarantine | API + storage | Signed URL; size/MIME; no public route | S4 |
| T602 | EXIF strip and malware/decode checks | Worker | GPS/XMP absent; corrupt file rejected | T601 |
| T603 | Moderation pipeline | Worker | NSFW/face; no identity; fail closed | T602 |
| T604 | Vision interpretation and validator | Gateway | Observations, concepts, 3 questions; identity fields rejected | T603 |
| T605 | Question composer with photo | Client | Consent; edit/save; text fallback | T604 |
| T606 | Teacher answer queue | API + UI | Teacher answer optional; private default | T605 |
| T607 | Retention and deletion | Worker | Original 30 days; deletion receipt | T601–T606 |
| T608 | Adversarial upload suite | Test | Face, GPS, malware, NSFW, self-harm, oversized, wrong MIME, absent consent | T601–T607 |

**Gate S5**: zero unsafe image reaches a model or a teacher in the test suite; no
GPS stored; a neutral rejection is shown; the text path works.

---

## Phase 7 — Authoring at scale (S6)

| ID | Task | Output | Verification | Depends |
|---|---|---|---|---|
| T701 | DOCX question adapter | Parser | 33 quiz docs; source spans; key reconciliation | M |
| T702 | XLSX and Forms adapters | Parser | Template + mapping; 3 injected errors localized | T701 |
| T703 | Validators and duplicate detection | Service | 10 rules; exact/near duplicate; deterministic solver disagreement blocks; blocking vs warn | T702 |
| T704 | Blueprint with four axes | Service + UI | Coverage report; uncovered cells listed | T703 |
| T705 | AI generation with schema and budget | Gateway | Output valid; budget cap; no auto-publish | T704 |
| T706 | Review and publication flow | UI | Named reviewer; rights gate; public requires two reviewers | T705 |
| T707 | 200-row import benchmark | Test | ≥ 90% auto-mapped; every error localized | T701–T706 |

**Gate S6**: a 200-row import produces candidates, not published items; every error
has a row and field; coverage is visible before generation.

---

## Cross-cutting tasks

| ID | Task | Output | Verification |
|---|---|---|---|
| T801 | Authorization matrix tests | Test suite | Six negative controls pass |
| T802 | Content-free logging and telemetry | Config + tests | No names, answers, photos, or free text in logs |
| T803 | Load smoke at 150 rps | Script + report | p95 targets met or gap recorded |
| T804 | Backup/restore drill | Runbook + receipt | RPO ≤ 15 min, RTO ≤ 4 h |
| T805 | Spec lint and parity gate | Report | Exit 0 or dispositioned findings |
| T806 | Accessibility statement and privacy page | Pages | Plain Vietnamese; contact and deletion path |
| T807 | Prompt-injection and adversarial text suite | Fixtures + test report | Learner answer, OCR, photo text, generated content; zero instruction following; zero out-of-schema escape |
| T808 | Golden evaluation set and double-labelling | `materials/training/golden/` | 200 items, 100 responses, 50 photos, 50 questions; two reviewers; kappa ≥ 0.80 on rubric total |
| T809 | Deletion receipt drill | Runbook + receipt | Scope processed, receipt hash, no deleted content retained, second request idempotent |
| T810 | Scheduler leader failover drill | Runbook + test | One leader; expired lease recovered; no duplicate outbox drain |
| T811 | `ws_advice_v2` rollback drill | Runbook + test | Disable flag; old advice path serves; no stale typed action |
| T812 | Support runbook drill | Runbook + tickets | Class join, photo rejection, deletion, accessibility each have a scripted response |

---

## Dependencies and critical path

```
T001–T009 materials
  → T101–T114 foundation
    → T201–T208 class path
      → T301–T306 advice
        → T401–T407 open path
          → T501–T507 phenomena
            → T601–T608 photo
              → T701–T707 authoring at scale
```

Photo questions are last because they depend on media, moderation, and a working
question composer. Authoring at scale is last because the pilot can use the
extracted bank while the adapters mature.

---

## Definition of done for a task

1. The output exists at the named path.
2. The verification command or manual script has run and its result is recorded.
3. The relevant contract/schema is unchanged or versioned.
4. No new `MUST` lacks a test.
5. The task does not claim an outcome the evidence does not support.
