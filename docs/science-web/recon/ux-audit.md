# UX and Accessibility Audit — Current Web Surfaces

**Status:** reconnaissance report for the Web Science design package. This is not a WCAG certification and not a usability study with learners or teachers.
**Date:** 2026-11-21
**Repository:** `/home/ubuntu/Documents/education`
**Scope:** the current web application served by `src/khtn/main.py`, the legacy synthetic demo, and the screenshot evidence under `review/`, `.playwright-mcp/`, and `evidence/`.

**Evidence labels used in this report**

- **Observed** — read directly from source, a captured screenshot, or a recorded browser console log.
- **Computed** — contrast ratio calculated from declared CSS hexadecimal values with the WCAG relative-luminance formula.
- **Inferred** — a consequence of the code path that was not executed in a live browser during this audit.

**Runtime limitation:** no application server was running on the documented local ports (`8872`, `8000`, `5000`) at audit time. The audit therefore did not run the app, did not run axe or another automated scanner, and did not test with a screen reader or a real phone. Findings are based on static inspection plus the repository's recorded browser evidence. The report states where a finding needs runtime confirmation.

---

## 0. Executive answer

The current product is **a teacher evidence-and-scoring console with a single student exam page bolted onto it**. It is not yet a science practice web for two audiences. Its strongest assets are trust and recovery patterns: server-side drafts, idempotent submission, explicit scoring states, evidence-anchored review, reason-required overrides, stale-output handling, and source-grounded content approval. Its weakest assets are role separation, student feedback and next-action design, media and phenomenon handling, mobile navigation, visual-system consistency, and accessibility baseline.

The correct reuse strategy is therefore narrow:

- reuse the **student draft/submit/status state machine** from `web/student_exam.js` and `web/assessment.js`;
- reuse the **evidence-anchored review** and **stale-output** patterns from `web/teacher_review.js`, `web/reporting.js`, and `web/library.js`;
- do **not** reuse the four divergent page shells, the 8–11px dashboard typography, the cross-role sidebars, or the current results presentation.

The screenshot directory `review/` is **not evidence for this product**. It is a kindergarten measurement/math app. Section 0.1 documents that finding.

### 0.1 Screenshot and capture verification

**Finding: the `review/` screenshots are from a different product.** The directory contains 50 PNGs plus `certificate.pdf`. The images show a kindergarten balance-and-measurement app titled “First Steps Kindergarten — Tư duy thông minh”, with a bunny mascot, a level map, a balance scale, and a “Balance Champion!” result screen. Examples:

- `review/10-level-play.png` — “Big or Heavy?”, balance scales, apple/plum, sponge/metal, key/cookie; “Easy”; “Skip”.
- `review/24-result.png` — “Balance Champion! 10 / 10”; “My certificate”; “Try again”; “Map”.
- `review/13-mobile-play.png` — 390×844 mobile capture of the same kindergarten app.
- `review/46-tablet-820.png` — 820×1000 tablet capture of the same app.
- `review/certificate.pdf` — PDF metadata title: `luyentaptoancan – Bunny's Balance Adventure`; creator: HeadlessChrome; producer: Skia/PDF m157.

The `.playwright-mcp/` page snapshots are the same app. `page-2026-11-21T08-23-41-738Z.yml` shows “🗺️ Bunny's Map”, “Meet the Scale”, “Big or Heavy?”, “Balance Puzzles”, and the footer “First Steps Kindergarten - Tư duy thông minh”. The console logs reference `https://luyentaptoancan.github.io` and contain only favicon 404/503 errors.

**Consequence:** none of the `review/` screenshots may be cited as evidence about KHTN science UX, Vietnamese lower-secondary learners, phenomenon media, question authoring, or reporting. This is an evidence-custody problem, not just a labeling problem: any downstream reviewer reading `review/` in isolation would conclude the product under review is a kindergarten measurement app. The only transferable lesson is the capture matrix itself — 390×844 phone, 820×1000 tablet, 1440×1000 desktop, plus a printed certificate — which is a useful device set for the science product. The real current surfaces are documented in `evidence/` (for example `evidence/codex-boundary-008-20260917/OB-007-native/` and `evidence/data-correctness-usability/final-006-r2/Q16.artifacts/`) and in the source files cited below.

---

## 1. Surface inventory

**Evidence note:** the `review/` screenshots are not a surface of this product; they are the kindergarten app described in 0.1. This inventory is built from the source and from `evidence/` captures of the actual KHTN application.

### 1.1 Primary surfaces

| Surface | Entry and audience | Purpose | Key controls | State handling |
|---|---|---|---|---|
| `/` — `web/index.html`, `web/workspace.js`, `web/overview.js`, `web/reporting.js` | Direct route; teacher. The page is session-gated and framed as “Không gian lớp học”. | Class overview, roster, evidence import, student profile, instructional checks, comments, team handoff, export, presentation mode. | Fictional account select; class select; student search; pagination; five-step journey links (`01 · NHẬP` … `05 · PHỐI HỢP`); presentation toggle; logout; student dialog. `web/index.html:11-24`, `:33-35`, `:38-56`, `:61`. | `loadSession()` distinguishes `401` from other failures: `401` opens login, other errors call `fail()` (`web/workspace.js:110-125`). `?class=` and `?student=` are preserved in the URL (`:119-124`, `:144`, `:174`). Roster uses `AbortController`, a generation fence, and `aria-busy` (`:127-147`). Dialog has a manual focus trap and restores focus on close (`:190-203`). Presentation mode is stored in `sessionStorage` (`:78-85`). Most sub-workspaces are dynamically appended and have their own state. |
| `/student_exam.html` + `web/student_exam.js` | Direct route; student. The page is also linked from the teacher sidebar as “Bài làm học sinh” (`web/index.html:23`), which is a role mismatch. | Read assigned items, save drafts, submit answers, see scoring status and score/feedback. | Assignment select; textarea or radio choices per item; “Lưu nháp ngay”; “Nộp bài”; timer badge; status box; identity/logout. `web/student_exam.html:10-16`; `web/student_exam.js:48-114`. | Session via `boot()`; assignment list via `/student/assignments`; first assignment auto-loaded (`:245-268`); drafts stored per actor/assignment/question in `localStorage` and on the server (`:22-31`, `:116-128`); autosave interval 15 s (`:10`, `:272-280`); submit uses a client idempotency key (`:33-37`, `:96-107`); status is polled on load and every 15 s (`:130-155`, `:272-280`). No URL state for the selected assignment. |
| `/question_studio.html` + `web/question_studio.js` | Direct route; teacher. | Author rubric-scored open items, create assessment blueprints, preview and assign level variants. | Concept code; difficulty; title; prompt; expected outcome; criteria editor with scoring policy; add criterion; save; blueprint cells; create/publish/clone; variant preview, accommodations, learner checkboxes, assign. `web/question_studio.html:14-77`; `web/question_studio.js:29-126`, `:195-271`, `:273-469`. | Session-gated. Fetch concept catalog and questions on load (`:484-528`). Editing loads an item and creates a new rubric version on save (`:508-523`, `:532-543`). No dirty-state guard, no draft autosave, no URL state. Blueprint status and variant state live in JS globals (`:144`, `:273-275`). Errors go to the top `#notice` (`:12`). |
| `/library.html` + `web/library.js` | Direct route; teacher. | Private source library, passage selection, AI/extractive question drafting, citation review, approve/reject, document lifecycle. | Upload PDF/DOCX/TXT; eight metadata fields; search; archived toggle; passage range; selection summary; topic/level/language/count/format/difficulty/depth/provider; saved preset; generate; job list; question decision buttons; document dialog. `web/library.html:4-18`; `web/library.js:29-64`. | Session-gated. Documents have processing states (`QUEUED`, `RUNNING`, `READY`, `BLOCKED`, `FAILED`, `CANCELLED`) and errors mapped to Vietnamese (`web/library.js:4-7`). Uploads are read whole as base64 (`:51`). Jobs poll every 2 s (`:52-54`, `:64`). Jobs are in-memory only and are lost on reload. Dialog detail has versioning, passages, download, manage, replace, retry (`:36-50`). Question approval is gated by source support and mapping decision (`:55`). |
| `/teacher_review.html` + `web/teacher_review.js` | Direct route; teacher. | Review AI-scored open responses, override criteria, approve AI scores, batch approve, export student feedback. | Class select; state filter; batch select/approve; pagination; per-criterion score/evidence/actions; total override and reason; approve; feedback format and export controls. `web/teacher_review.html:14-16`; `web/teacher_review.js:58-92`, `:134-239`, `:531-563`. | Session-gated. Queue page size 50 (`:14`); state filter and offset in JS only, so reload resets them. Authority badge, retracted lock, and tenant/class authority checks (`:94-117`, `:179-197`). Selection is a `Set` (`:47`). Feedback export polls with a 900 ms timer (`:274-280`). After approve/override the queue is replaced (`:198-203`, `:232-235`). |
| `web/reporting.js` embedded inside `/` | Appended by `setupReporting()` from `web/workspace.js:209`; teacher. | Period comments: select date range, create drafts for students, review clause-by-clause, approve, export comments and feedback bundles. | Date start/end; load; select students for draft; queue; comment dialog; evidence links; remove clause; save revision; confirmation checkbox; approve; export; feedback format; preview/create/poll/retry/download. `web/reporting.js:12-28`, `:82-117`, `:118-143`. | Date changes invalidate the queue (`:18`). Queue is limited to 100 (`:79`). Comment review uses a dialog with `aria-labelledby` (`:14-16`). Stale output is detected and explained (`:67-71`, `:103`). Export polling backs off from 300 ms to 3000 ms for up to 60 s (`:133-143`). |

### 1.2 Adjacent pages reachable from the teacher shell

These were not audited in depth because the brief's target flows do not depend on them, but they are part of the current surface and use the same shells and conventions:

| Surface | Audience | Purpose |
|---|---|---|
| `/instructional_planner.html` + `.js` | Teacher | Class competency map, top gaps, recommended instructional actions, student learning path. |
| `/lesson-plans.html` + `.js` | Teacher | Lesson-plan generation and strategy recommendation cards. |
| `/paper_review.html` + `.js` | Teacher | Scan upload, OMR/transcription review, correction and confirmation. |
| `/data_reviews.html` + `.js` | Teacher | Blind label review rounds. |
| `/algorithm-lab.html` + `.js` | Teacher / expert | Synthetic-only retrieval and ML observatory. |

All are flat static pages with session-gated JS and a page-local shell. None shares a header, navigation component, or design token set with the student page.

### 1.3 Legacy synthetic demo

`index.html` + `app.js` + `styles.css` at the repository root is the **legacy synthetic teacher demo** served by `server.py` at `/` (`server.py:784-785`). It is not the current FastAPI `/`; the FastAPI application maps `/` to `web/index.html` (`src/khtn/main.py:151`). It is still relevant because `styles.css` is loaded by the current teacher shell (`web/index.html:5`; `src/khtn/main.py:164`) and because the demo contains the most extreme typography and contrast problems in the repository. Its content is explicitly synthetic (`index.html:58`) but it also presents hard-coded “32% teacher time saved” and “100% grounding check” claims (`index.html:91-94`) that must not migrate into the product. Its state is a single `GET /api/state` hydrated into `app.state` (`app.js:81-106`); navigation is client-side `.view` toggling with no URL state (`:72-79`); the modal sets `aria-hidden` and focuses its close button (`:57-70`); errors surface as toasts (`:48-55`).

### 1.4 What the surface map says

- There is **no public surface** and no open self-serve entry. Every primary route is session-gated; adjacent synthetic/expert pages have their own gates. `/` is teacher-framed; `/student_exam.html` is assigned-work-only.
- The role model is enforced by **which page you open**, not by a mode or navigation model. Student pages contain teacher links (`web/student_exam.html:7-8`), and teacher pages contain a student link (`web/index.html:23`). Clicking the wrong one produces a login wall rather than an explanation.
- There is no shared shell across the six primary surfaces. A teacher crossing from `/` to `/library.html` to `/question_studio.html` crosses three brands, three sidebars, and three type systems.

---

## 2. Design system reality

### 2.1 There are four visual systems, not one

| CSS file | Palette and tokens | Typography | Shell | Focus treatment |
|---|---|---|---|---|
| `styles.css` | `:root` defines `--ink #14213d`, `--navy #101c34`, `--cream #f6f7fb`, `--muted #7b879b`, `--muted-2 #a7b0bf`, `--teal #13b8aa`, `--blue #4c77ff`, `--violet #8e70f6`, `--coral #f47870`, `--amber #f6b955`, `--radius 18px` (`styles.css:1-24`). | Inter/system; body default but nearly all UI text is 8–11px; hero `clamp(28px, 3.2vw, 43px)`; microcopy 7–9px (`:41`, `:46-52`, `:56`, `:60`). | `.app-shell` flex, 260px sidebar, `.main-content` max 1600px (`:31-32`, `:44`). | No global `:focus-visible`; `.field input` removes `outline:0` and adds a very light border/shadow (`:60`); `.search-box input` removes outline with no replacement (`:56`). |
| `assessment.css` | `--ink #12211b`, `--muted #5d6f66`, `--line #d7e0da`, `--accent #0f6b45`, `--accent-soft #e7f3ec`, `--danger #a33232`, `--bg #f5f8f5`, `--card #fff` (`assessment.css:1`). | System UI; 11–24px; body default 16; hints 13; badges 11. | `.layout` flex, 230px `.side`, `.content` max 1100px (`:5-12`). | Global `:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }` (`:34`). This is the strongest focus rule in the repository. |
| `library.css` | `:root` defines `--ink #24382f`, `--muted #728076`, `--green #275b43`, `--paper #f8f9f5`, `--line #dfe5db` (`library.css:2`). | System UI at body 14px; h1 39px with a Georgia italic accent; metadata 10–12px; buttons 11–14px. | Fixed 225px sidebar, `main` max 1750px (`:2`). | Global `:focus-visible { outline:2px solid #518447; outline-offset:3px; }` (`:2`). |
| `web/workspace.css` | Only `:root{color-scheme:light}` (`workspace.css:1`). All colors are literals: sidebar `#17283f`, text `#73778c`, `#74778b`, `#596b80`, teal `#167f79`, surface `#fbfdfd`. | Inherits `styles.css` body font; component sizes range 8–13px; some 19–30px headings (`:32-42`). | `.mvc-shell` grid 224px + 1fr, sticky 100vh sidebar, main max 1640px (`:25-31`). | No custom `:focus-visible`; buttons rely on the browser default. |

The files do not share a token contract. `assessment.css` and `library.css` are self-contained `:root` declarations. `workspace.css` does not import either. `styles.css` leaks its body font and base colors into the teacher shell because `web/index.html` loads both, but the workspace then overrides most colors with literals.

### 2.2 Token reality, not token theory

- **Color:** at least three greens are used for the same “primary/success” role: `#0f6b45` (`assessment.css:1`), `#275b43` (`library.css:2`), `#167f79` and `#17695f` (`workspace.css:1`, `:53-65`). At least two navies: `#101c34` and `#17283f`. At least two “danger” reds: `#a33232` and `#cb676b`.
- **Type:** there is no modular scale. Sizes observed across the four files include 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24, 25, 26, 28, 29, 30, 31, 32, 33, 34, 39, 43, and 50px. The teacher dashboard uses 8–11px for labels and metadata (`styles.css:41`, `:46-52`, `:56`; `workspace.css:54-55`). The assessment pages are the only group with a comfortable body size; the teacher dashboard and library are micro-typed.
- **Spacing:** 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 16, 18, 20, 22, 24, 26, 28, 30, 34, 38, 48px. No 4/8-point scale.
- **Radius:** 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 18, 20px. No radius token.
- **Motion:** `.22s ease` fade-in (`styles.css:46`), `.22s ease` toast (`:60`), `.15s` button transitions (`:47`), `.4s` bar fill (`:52`). No duration or easing tokens.
- **Icons:** Unicode glyphs (`◈`, `◎`, `☷`, `↓`, `◉`, `▤`, `⇄`, `＋`, `✎`, `✓`, `↻`, `♧`, `•••`) rather than an icon set. Rendering depends on the platform font; several glyphs are ambiguous without text.

### 2.3 Layout primitives

There are four different “page” primitives:

1. `.mvc-shell` / `.mvc-sidebar` / `.mvc-main` — current teacher dashboard, 224px + 1fr, sticky sidebar (`workspace.css:25-31`).
2. `.layout` / `.side` / `.content` — assessment pages, flex 230px + fluid, max 1100px (`assessment.css:5-12`).
3. `.sidebar` / `main` — library, fixed 225px + `margin-left:225px`, max 1750px (`library.css:2`).
4. `.app-shell` / `.sidebar` / `.main-content` — legacy demo, flex 260px + max 1600px (`styles.css:31-44`).

The card primitives are also different: `.card` (assessment), `.panel` (legacy/workspace), `.doc-card` (library), `.mvc-panel` (workspace). Buttons use three naming conventions: `.primary` (assessment/library), `.primary-button` (legacy/workspace), and bare `button` (assessment base). Inputs use four different selectors: `label.field > input` (`assessment.css:19`), `.mvc-panel input` (`workspace.css:1`), `library label input` (`library.css:2`), and `.field input` (`styles.css:60`).

### 2.4 Responsive behavior

| CSS file | Breakpoints | Behavior |
|---|---|---|
| `assessment.css` | 780px, 420px | At 780, `.layout` switches to column and `.side` becomes full width (`assessment.css:33`); at 420, content/card padding shrinks (`:41`). The sidebar stays a full block above the task. |
| `library.css` | 1150px, 850px, 480px | At 1150, sidebar narrows to 180px; at 850, sidebar becomes a horizontal top bar and the grid collapses; at 480, documents go to one column (`library.css:2`). |
| `workspace.css` | 1100px, 760px, 1500px (min) | At 1100, shell narrows to 190px; at 760, `.mvc-shell` becomes block and the sidebar navigation is **hidden entirely** (`workspace.css:44-45`). |
| `styles.css` | 1100px, 800px, 470px | At 800, sidebar becomes a horizontal strip; at 470, further compaction (`styles.css:62-64`). |

The same device class therefore gets four different navigation models. At 760px the teacher loses all global navigation; at 780px the student keeps a tall top block; at 850px the library keeps a compact horizontal nav.

### 2.5 Component reuse

- `web/assessment.js` exports `$`, `el`, `api`, `guarded`, `focusFirst`, `renderIdentity`, `boot`, and `vnd` (`assessment.js:1-96`). It is used by the assessment pages only.
- `web/library.js` reimplements `$`, `el`, `api`, `guarded`, and notice handling locally (`library.js:1-18`).
- `web/workspace.js` reimplements `api`, `status`, `escapeHtml`, and its own fetch/error semantics (`workspace.js:17-28`, `:87-93`).
- `web/reporting.js` receives a context object (`ctx.api`, `ctx.status`, `ctx.escapeHtml`) rather than importing a shared client (`reporting.js:1-29`).
- `app.js` reimplements `api` and `escapeHtml` again (`app.js:11-22`).
- There is no component library, no template layer, no visual regression suite, and no shared icon set. Every page builds its DOM imperatively.
- The current CSP is `style-src 'self'` (`src/khtn/main.py:68`). Several pages still use inline styles, which the browser blocks. The recorded console logs show this on the student page (`evidence/data-correctness-usability/final-006-r2/Q16.artifacts/viewport390/console-log__viewport390_student_exam-errors.json`), and the source has inline styles at `web/student_exam.html:14`, `web/teacher_review.html:14`, `web/question_studio.html:27`, and others. Layout silently loses its intended spacing rather than failing loudly.

### 2.6 Verdict on the design system

There is **no design system**. There are four page-local visual languages with a shared Vietnamese vocabulary and a shared favicon. Reuse is at the level of code snippets, not components or tokens. A new science product that reuses these shells would inherit inconsistent interaction density, type size, focus behavior, and navigation. The reusable layer is the **behavioral patterns** in Section 8, not the CSS.

---

## 3. Student flow today

### 3.1 Step-by-step

1. **Arrival.** The student opens `/student_exam.html` directly. There is no student landing page, no class code entry, no domain/grade browse, and no open-practice entry. The page title is “Bài làm học sinh”; the h1 is “Bài làm của em” (`web/student_exam.html:3`, `:10`).
2. **Session probe.** `boot()` calls `GET /api/v1/session` (`assessment.js:66-78`). On success it hides `#login`, shows `#workspace`, renders identity/logout, runs `refresh()`, then calls `focusFirst('#workspace')` (`:69-73`). `focusFirst` focuses the first enabled button/select/input in the workspace (`:45-52`), which on this page is the assignment select.
3. **Login.** On failure the page shows a demo-account select and “Đăng nhập” (`web/student_exam.html:11`; `assessment.js:74-90`). The same path is used for every failure — network, server error, expired session — so a transient outage is presented as “you are not logged in” (see 3.3).
4. **Assignment list.** `GET /student/assignments` (`student_exam.js:245-268`). If empty, it shows “Chưa có bài tập nào được giao cho em.” plus a keyboard-focusable “Tải lại danh sách bài tập” recovery button (`:251-260`). If non-empty, it fills the select and immediately calls `loadAssignment(list.items[0].id)` (`:262-267`). There is no “choose your assignment” first screen and no URL parameter preserving the choice.
5. **Assignment load.** `GET /student/assignments/{id}` returns title, questions, attempt start, deadline, and `server_now` (`:204`, `:214-215`). The client then performs **one draft request per question**, sequentially (`:207-211`), then one variant request (`:212`, `:157-163`), then renders every question and performs **one status request per question**, also sequentially (`:223-227`).
6. **Question rendering.** Each question is an `<article class="card">` with h2 title, prompt paragraph, and a badge containing `concept_id · difficulty_level` (`student_exam.js:48-53`). For `MCQ`/`TRUE_FALSE` it builds a `fieldset` with a `legend` “Chọn câu trả lời” and radio rows (`:65-82`); otherwise it builds a labelled textarea (`:54-55`, `:83-86`). Every question gets “Xem trước công thức”, “Lưu nháp ngay”, and “Nộp bài” (`:87-110`).
7. **Answering.** Input sets a dirty entry and changes the badge to “Đang có thay đổi chưa lưu…” (`:60-64`). A local draft is written on every save (`:117`). The visible formula preview is regenerated on every input (`:87-90`).
8. **Autosave.** Every 15 seconds, dirty entries are posted sequentially to `/assignments/{id}/draft`, then every rendered question is polled for status (`:272-280`). “Lưu nháp ngay” does the same for one question (`:92-93`, `:116-128`). On success the badge becomes “Đã lưu nháp lúc HH:MM:SS” (`:120-127`).
9. **Submit.** “Nộp bài” first saves the draft, then posts `question_id`, `answer_text`, a client-generated `idempotency_key`, and `response_duration_seconds` (`:96-103`). The generic `api()` helper also adds a random `Idempotency-Key` header (`assessment.js:14-18`). On success the notice says either “Bài đã được nộp trước đó…” or “Đã nộp bài. Đang chờ chấm điểm.”, the button is disabled, and status is polled once (`student_exam.js:104-108`).
10. **Status.** The status box maps `NOT_SUBMITTED`, `QUEUED`, `SCORING`, `SCORED`, `SCORING_DELAYED` to Vietnamese text (`:141`). If an evaluation exists, it displays score, confidence, feedback, misconceptions, a highlighted answer, and per-criterion quotes (`:143-154`).
11. **Reload.** The page repeats steps 2–6. The selected assignment resets to the first item in the list. Server drafts are fetched again; a server draft takes precedence over a newer local draft (`:58-59`). The timer is recomputed from `deadline - server_now`; it does not trust the client clock (`:214-215`, `:230-241`).
12. **Deadline.** The timer is a `<p class="badge">` updated every second; its text changes from “Thời gian còn lại: m:ss” to “Đã hết thời gian làm bài.” At zero, all buttons/inputs/textareas inside `#questions` are disabled (`:238-241`). There is no pre-expiry warning, no auto-submit, and no focus move to the expiry message.

### 3.2 State, reload, offline, and error behavior

| Situation | What happens today | Evidence | Risk |
|---|---|---|---|
| Reload while online | Session re-established; first assignment loaded; server drafts restored; timer recomputed; previously submitted items disabled after status poll. | `student_exam.js:199-228`, `:245-268`; `evidence/data-correctness-usability/final-006-r2/Q16.artifacts/draft_recovery/` | Works for the tested draft case, but the selected assignment and scroll position are lost. |
| Reload while offline | `GET /session` fails; `boot()` catches **any** error and shows the login panel. Local drafts are inaccessible because `#workspace` is hidden. | `assessment.js:66-78` | A student on a flaky connection is told they are logged out and cannot reach their work. |
| Save while offline | `localStorage.setItem` succeeds; `POST /draft` fails; `guarded()` writes the error into `#notice` and the autosave loop exits at the first failure. | `student_exam.js:116-118`, `:272-280`; `assessment.js:30-43` | The next autosave tick retries, but there is no queue, backoff, or “saved locally, will sync” message. |
| Local draft newer than server draft | On reload, `currentAssignment.drafts[q]` is non-empty and wins over `localStorage`; the newer local text is discarded. | `student_exam.js:58-59` vs `:206-211` | Up to 15 seconds of typing can be lost after a failed save. |
| `localStorage` quota/private mode | `localStorage.setItem` is unguarded and runs before the API call; a quota error rejects `saveDraft`, so the server draft is never sent. | `student_exam.js:116-118` | Long answers (20,000-character limit) across many questions can hit the quota. |
| Submit response lost | The client key is per page load (`keys` Map, `:33-37`); a reload generates a new key and the generic helper adds a new header. A retry can look like a new submission. | `:33-37`, `:96-107`; `assessment.js:14-18` | Duplicate or conflicting submission after a network failure is not prevented by a durable client key. |
| Empty assignment list | Explicit empty message and reload button. | `:251-260` | Good; the only well-designed recovery state in the student flow. |
| Any draft/status request fails during load | The promise rejects out of `loadAssignment`; `boot()` shows the login panel. One transient status failure can eject the student from a fully rendered page. | `:207-227`; `assessment.js:66-78` | High-risk: a single 500/offline response is misdiagnosed as auth failure. |
| Deadline expires | Controls disabled; no auto-submit; no warning; if the student reloads, `student_assignments` omits attempts whose deadline has passed (`src/khtn/domain/assignments.py:132-135`). | `student_exam.js:238-241`; `assignments.py:132-135` | The work disappears from the list after expiry, and saved drafts are no longer reachable through the UI. |
| Item variant endpoint returns 403 | `loadVariant()` catches all errors and returns `null`; the variant panel is silently hidden. | `student_exam.js:157-163` | Correct fail-closed behavior, but silent for the student. |
| Server returns HTML/empty error | `api()` does `response.json().catch(() => ({}))` and then throws a generic “Không thể hoàn tất yêu cầu.” | `assessment.js:25-27` | The actual status/field error is lost. |

### 3.3 Defects in the student experience

1. **Teacher links in the student sidebar.** `web/student_exam.html:7-8` exposes “Soạn câu hỏi” and “Kế hoạch giảng dạy” to students. Both lead to teacher-only pages and a login wall. This is a direct violation of the dual-audience requirement: the student shell advertises capabilities the student does not have.
2. **Score before approval.** The API returns `evaluation.state` (`src/khtn/domain/student_submissions.py:199-203`), but `student_exam.js:143-153` renders `total_score`, `confidence_score`, and `feedback_text` without checking it. The captured scored page shows “Điểm: 1/1 · độ tin cậy 0.7” and “Đề xuất 1.0/1.0 cần giáo viên xác nhận.” in the same block (`evidence/codex-boundary-008-20260917/OB-007-native/screenshot__ob007-student-exam-scored.png`). A learner sees a number as “Điểm” before the teacher has confirmed it.
3. **Raw system vocabulary and test data are visible.** The same capture shows the item title “OB-007 browser choice round trip”, the badge “KHTN8.CHEM.MASS_CONSERVATION · STANDARD”, and “Xem trước công thức: A”. The title is a test fixture name; the badge is a database code plus an enum; the preview is the radio choice ID. All three come from `student_exam.js:52-53` and `:87-90`.
4. **MCQ preview is meaningless.** For `MCQ`/`TRUE_FALSE`, the hidden `area.value` is the choice ID. The shared preview code renders it, so the student sees “A” under “Xem trước công thức” (`student_exam.js:65-90`; screenshot above). The preview should be omitted for choice items or replaced by the selected choice text.
5. **Success is colored as error.** `.notice` is always `color: var(--danger)` (`assessment.css:30`), while `student_exam.js:105` writes success messages into it. The submitted capture shows “Đã nộp bài. Đang chờ chấm điểm.” in red (`evidence/codex-boundary-008-20260917/OB-007-native/screenshot__ob007-student-exam-submitted.png`). This is a semantic-color and error-identification failure.
6. **Confidence is shown as an unexplained decimal.** “độ tin cậy 0.7” has no scale, no explanation, and no consequence (`student_exam.js:145`). It reads as a grade or a probability to a 12-year-old.
7. **No progress model.** Every question is rendered at once (`:223-227`); there is no “Câu 1/10”, no section, no sticky submit, no jump list, and no per-question completion state. A 20-item assignment is a long scroll with repeated “Lưu nháp ngay” and “Nộp bài” buttons.
8. **Duplicate accessible names.** Every question has identically named “Lưu nháp ngay” and “Nộp bài” buttons (`:92-94`). A screen-reader user hears the same two names repeatedly and cannot tell which question they belong to without exploring the surrounding article.
9. **No media, no phenomenon, no photo, no question-asking.** The renderer only creates h2/p/badge/fieldset/textarea/buttons (`:48-113`). There is no `<img>`, `<video>`, `<audio>`, file input, camera capture, or “ask a question” control anywhere in the student surface. The assignment payload exposes only `id`, `title`, `prompt`, `difficulty_level`, `concept_id`, `question_type`, and `choices` (`src/khtn/domain/assignments.py:232-235`).
10. **No results-to-advice loop.** The status box ends at score, feedback, misconceptions, and quotes. There is no “read this page”, “try this next”, “extend beyond the book”, or “ask about this phenomenon” action. There is no link to the library, a reading anchor, or a next item.
11. **The autosave claim overpromises.** The header says “Tự động lưu nháp mỗi 15 giây. Không lo mất bài khi mạng chập chờn.” (`web/student_exam.html:10`). Offline saving is not implemented; reload while offline shows login; the local/server precedence can discard a newer local draft. The copy is false in the exact condition it names.
12. **Time-limit UX is punitive.** The timer is not announced, there is no warning at 5 or 1 minute, expiry only disables controls, and a reload after expiry removes the assignment from the list. A student who loses connectivity near the deadline may never see the work again.

### 3.4 What the student actually sees

At 390×844 the shell spends about 300 of 844 pixels on the dark sidebar and identity block before the task begins (~36% of the viewport). The h1 wraps to two lines, the identity text and “Đăng xuất” compete for width, and the first answer field is below the fold (`evidence/data-correctness-usability/final-006-r2/Q16.artifacts/viewport390/screenshot__viewport390_student_exam.png`). At desktop, the content is readable but the right-side identity block crowds the header, and the page has no progress or navigation affordance (`evidence/codex-boundary-008-20260917/OB-007-native/screenshot__ob007-student-exam-scored.png`).

The only place where the student flow feels designed rather than assembled is the draft/save/submit status sequence: the badge changes, the timestamp is specific, the state words are plain Vietnamese, and the empty state offers a recovery action. Those are the parts worth keeping.

---

## 4. Teacher flow today

### 4.1 Authoring: `question_studio.html`

The page is one long form with four stacked workspaces: item + rubric, item table, blueprint, and variant assignment (`web/question_studio.html:14-77`). The default state is pre-filled with a real-looking concept code and a sample conservation-of-mass item (`:17-22`), which makes the first screen a demo rather than a blank authoring task.

**What the teacher does**

1. Types a concept code into a free-text input (`#concept`), with no picker at the item level. The picker exists only inside each criterion (`question_studio.js:8-21`, `:47-53`).
2. Chooses a difficulty from three options (`FOUNDATIONAL`, `STANDARD`, `ADVANCED`) (`question_studio.html:18`).
3. Writes a title, prompt, and “Chuẩn đầu ra mong đợi” (`:20-22`). The outcome is free text, not a structured Learning Outcome / Success Evidence pair.
4. Builds one or more criteria. Each criterion block has eight fields plus a policy editor: concept, mapping version, comparison skill, code, name, max points, description, exemplars (`question_studio.js:29-70`). The policy editor adds evaluator kind, score basis, levels/components, and target fields.
5. Saves. A new item is created with status `ACTIVE` by default (`src/khtn/domain/assessment_authoring.py:218-228`). There is no item review step, no preview as a learner, and no publish gate separate from save.
6. Optionally creates a blueprint: class, title, cells of item type + concept + count; “Tạo và xem trước”; “Phát hành” only when the cell count is satisfied (`web/question_studio.js:146-263`). Publishing creates an assignment and pins items.
7. Optionally previews three variant levels, creates one, adjusts hints/practice/time/reading mode, selects learners, and confirms assignment (`:289-469`). The learner list is checkboxes; selection count is a `<strong>` (`:361-388`).

**Failures and risks**

- **No learner preview.** The author never sees the item as the student will: no choice order, no media, no mobile rendering, no feedback display.
- **No media or phenomenon model.** The form has no image/video field, caption, alt text, transcript, source credit, or phenomenon prompt. The target requires all of these.
- **No LO/SE structure.** “Chuẩn đầu ra mong đợi” is a single string. The brief requires Learning Outcomes and Success Evidence derived from the syllabus and used to generate a matrix.
- **No four-archetype authoring.** The only item types are `MCQ`, `TRUE_FALSE`, `SHORT_ANSWER` (`question_studio.js:137-143`, `:151-156`; `src/khtn/domain/assessment_authoring.py:86-98`). There is no explicit concept-check, phenomenon-recognition, experimental-skills, or phenomenon-explanation archetype.
- **No review gate.** Save publishes (`assessment_authoring.py:218`). The target requires human review before publication.
- **No dirty-state protection.** Navigating away or refreshing loses the form; there is no `beforeunload`, no autosave, and no “unsaved changes” warning. This is a regression relative to the student page.
- **No focus management on edit.** “Sửa → phiên bản mới” loads the item into the form at the top and calls `window.scrollTo({ top: 0, behavior: 'smooth' })` (`question_studio.js:508-523`). Focus remains on the table button that is now off-screen, and the form heading is not announced.
- **No field-level errors.** Server validation errors go to the page-top `#notice` (`web/question_studio.html:12`; `question_studio.js:532-543`), far from the offending field, with no `aria-invalid` or `aria-describedby`.
- **No pagination or search** on “Câu hỏi đã tạo” (`question_studio.js:492-528`); the table grows with the bank.

### 4.2 Source-grounded authoring: `library.html`

This is the most sophisticated teacher surface and the closest thing to a content pipeline UI. It combines a private document library with an AI/extractive question composer and a citation review gate (`web/library.html:9-16`).

**What works**

- Source selection is explicit: select a document, optionally a PDF page range or passages, and the composer states “Chỉ sử dụng các nguồn đã chọn” (`library.html:13`).
- Provider policy is visible: local extractive vs external AI; the external option is disabled when the school policy forbids it (`library.js:58`); the note explains the local processor’s limits (`library.html:13`).
- Generation is a draft-first workflow; nothing is published automatically. Questions carry a state (`DRAFT`, `APPROVED`, `STALE`), validation support, citations, and an explicit “Bạn là người duyệt cuối cùng” heading (`library.html:14`; `library.js:55`).
- Errors are a real taxonomy, not a generic string: `PROVIDER_REFUSAL`, `CITATION_LOCATION_MISMATCH`, `OCR_REQUIRED`, `ANSWER_NOT_ENTAILED`, `SOURCE_CHANGED`, and others, each mapped to a Vietnamese instruction (`library.js:4-7`).
- Citation review can open the exact document version and passage (`library.js:36-50`, `:55`).
- Document lifecycle is explicit: private/school/selected teachers; active/archived/deleted; replace version; retry processing (`library.js:39-42`).

**Failures and risks**

- **Upload is a memory-heavy base64 round trip.** The file is read entirely into a data URL, split, and posted as one JSON string (`library.js:51`; `library.html:11` allows 25 MiB and 500-page PDFs). That is roughly 33 MiB of JSON for a 25 MiB file, with no chunking, progress, resume, or cancellation before the request starts.
- **Job state is not durable.** `generationJobs` is an in-memory `Map` (`library.js:52-54`); a reload loses the job list even though the server job continues. The UI says “Bạn có thể tiếp tục làm việc trong lúc xử lý”, but after reload there is no visible job to return to.
- **Polling is fixed at 2 seconds** (`library.js:64`) with no backoff, no `navigator.onLine` check, and a full re-render of the job list each tick (`:53`).
- **Question cards can re-render without focus restoration.** `refreshQuestions()` replaces `#questions` (`:55`), and `renderDocuments()` replaces the document grid on every checkbox change (`:32`, `:34`). Keyboard focus is lost after selecting a source or approving a question.
- **The document dialog has no accessible name.** `<dialog id="detail-dialog">` contains `<h2 id="detail-title">` but does not reference it with `aria-labelledby` (`library.html:18`). Native `showModal()` focuses the close button, not the title; the dialog is announced as an unnamed dialog.
- **Deletion is a select option, not a confirmed action.** Choosing “Xóa tài liệu và nội dung dẫn xuất” and pressing “Lưu thay đổi” initiates deletion of the source and its derived content (`library.js:39`). The only warning is a hint paragraph. There is no typed confirmation, no second step, and no undo.
- **The library is teacher-only and cannot serve student practice.** There is no student view of a source, reading anchor, or generated question. That is acceptable for a teacher tool but insufficient for the target’s “re-read” advice loop.

### 4.3 Review: `teacher_review.html`

This is the strongest trust surface in the product. It separates AI proposal from teacher authority, anchors evidence in the answer, requires a reason for score overrides, and locks retracted results (`web/teacher_review.js:58-117`, `:179-236`).

**What works**

- The authority badge has explicit labels: “BẢN NHÁP AI · CHỜ GIÁO VIÊN DUYỆT”, “CHỜ GIÁO VIÊN XÁC NHẬN”, “GIÁO VIÊN ĐÃ XÁC NHẬN”, and “ĐÃ THU HỒI · KHÔNG TÍNH ĐIỂM” (`web/teacher_review.mjs:7-38`; `teacher_review.js:94-117`).
- The answer is rendered with `<mark>` highlights at evidence anchors (`teacher_review.js:145-147`; `unicode_anchor.mjs:47-54`). Code-point/UTF-16 index handling is explicit, which matters for Vietnamese text and emoji.
- Overrides require a reason of 5–500 characters, validate per-criterion bounds, and detect total divergence (`teacher_review.mjs:46-96`). Errors are mapped to specific Vietnamese messages (`teacher_review.js:23-34`).
- Retracted results cannot be edited; the reason is attached with `aria-describedby` to both buttons (`:183-197`).
- Batch approve exists (`:522-529`) and the queue paginates at 50 (`:14`, `:451-478`).
- Feedback export has explicit preview, inclusion/exclusion counts, stale detection, and retry (`:288-394`).

**Failures and risks**

- **Cognitive load is extreme.** Each evaluation card contains a heading, authority badge, batch checkbox, answer blockquote, AI score, one reasoning paragraph and one quote paragraph per criterion, optional misconception text, per-criterion score + evidence action + quote textarea + reasoning textarea, total score, reason, and two buttons (`teacher_review.js:134-237`). With 50 cards per page and two criteria, that is hundreds of form controls and dozens of screenfuls. The captured desktop view shows only part of one card (`evidence/codex-boundary-008-20260917/OB-010-native/screenshot__ob010-teacher-review.png`).
- **Raw IDs are used as labels.** “crit_product / 1”, “crit_chemistry / 1”, and “Nhãn lỗi đề xuất: UNCLASSIFIED” are shown to teachers (`teacher_review.js:63`, `:150`, `:158`; screenshot above). Teachers should see criterion names and Vietnamese error labels, not database keys.
- **Approval has no confirmation step.** “Duyệt điểm AI” posts immediately (`:198-203`). The comment-review flow in `reporting.js` requires a checkbox confirming that the teacher compared the comment with the student’s work (`reporting.js:103`, `:111-112`). The scoring flow, which is more consequential, does not.
- **Batch approval has no confirmation and no summary of what will change.** `batchApprove()` posts the selected IDs and replaces the queue (`:522-529`). The selection count appears in `#review-selection` (`:241-246`), but there is no review of the selected items, no confirmation, and no undo.
- **Every authority badge is a live region.** `authorityLabel()` returns `role: 'status'` and `aria-live: 'polite'` (`teacher_review.mjs:20-37`), and every card renders one (`teacher_review.js:109-116`). A 50-item page creates 50 polite live regions; initial render and queue replacement can produce a flood of announcements.
- **Focus is destroyed after approve/override.** `refresh()` calls `queue.replaceChildren()` and rebuilds every card (`:508-518`); the button that had focus no longer exists. Keyboard users restart from the top of the document.
- **State filter and page offset are not in the URL.** Reload resets the filter and page to defaults (`:44-47`, `:565-578`). A teacher cannot bookmark or share “pending review, page 3”.
- **The form is visually a card, not a table.** There is no column alignment across cards, so comparing scores across students requires scrolling and memory. The target review queue will need a denser, sortable, keyboard-efficient design.

### 4.4 Reporting: `web/reporting.js`

Reporting is embedded in the teacher dashboard and follows a careful draft → review → approve → export model.

**What works**

- The period is explicit, with “giờ Việt Nam” in the labels (`reporting.js:12`).
- Drafts are generated per selected student (`:88-98`), and the rendered comment is shown as a blockquote with a version and status (`:103`).
- Clauses are editable: each clause shows its predicate in Vietnamese, links to the evidence items, and can be removed (`:104-108`).
- Saving a revision disables approval until the teacher re-reads; the message says “Có thay đổi chưa lưu. Lưu rồi đọc lại nội dung trước khi duyệt.” (`:107`).
- Approval requires a checkbox confirming comparison with the student’s actual work (`:111-112`).
- Stale comments are labeled “Dữ liệu bài làm đã cập nhật — cần tạo lại” (`:84`, `:103`).
- Exports are asynchronous with a manifest, row/exclusion counts, CSV/XLSX downloads, and a job history (`:124-143`).
- Feedback bundles support CSV/XLSX/PDF/DOCX, preview, inclusion/exclusion reasons, stale handling, and retry (`:39-73`).

**Failures and risks**

- **This is a comment-export pipeline, not a student advice loop.** It produces prose for teachers to approve and files to download. It does not produce a student-facing next action, a reading anchor, or an “ask a question” step.
- **The queue is a list of articles without headings.** Each item starts with `<strong>` inside an `<article>` (`:84`), so heading navigation cannot jump between students. The same is true of the feedback checklist (`:40`).
- **Dates and queue are not persisted in the URL.** Reload resets the period and selection.
- **The modal is dense.** It combines the rendered comment, clause list, evidence buttons, save, confirmation checkbox, approve, and messages (`:103`). On mobile this becomes a long modal inside a long page.
- **No bulk approval.** Each comment must be opened and approved individually; with 30 students this is a repetitive high-risk task.
- **Selection is a `Set` of comment IDs with no visible count until the button disables/enables** (`:83`, `:86`). The teacher cannot see “3 selected” in the queue header.

### 4.5 Teacher flow summary

| Capability | Current state | Reuse verdict |
|---|---|---|
| Author an item | Works, but no media, no LO/SE, no archetype, no preview, no review gate. | Extend; do not reuse the form layout. |
| Ingest a source | Works, with a strong citation/approval model; upload is memory-heavy and jobs are not durable. | Reuse the trust model; replace the transport and job resume. |
| Review a score | Works, with strong authority/evidence/reason patterns; dense and jargon-heavy. | Reuse the model; redesign the queue. |
| Review a comment | Works, with clause-level evidence and mandatory confirmation. | Reuse the model for advice. |
| Export | Works, with manifests, stale handling, and multiple formats. | Reuse for teacher reporting; not for student advice. |
| See class insight | Works; the dashboard is visually polished but micro-typed and synthetic in places. | Reuse the journey/next-action framing; rebuild the visual layer. |

---

## 5. Accessibility assessment against WCAG 2.2 AA

### 5.1 Method and limits

- Static inspection of the HTML, CSS, and JS cited in this report.
- Contrast ratios computed from declared hex values. The calculation uses the WCAG 2.x relative-luminance formula; the values are deterministic for the declared colors, but a browser may composite alpha or apply a different background. Treat borderline values as “verify at runtime”.
- Review of the recorded browser evidence in `evidence/data-correctness-usability/final-006-r2/Q16.artifacts/` and `evidence/codex-boundary-008-20260917/`.
- No live axe/Lighthouse run, no screen-reader session, no real-device test. Items marked **Inferred** require that follow-up.

### 5.2 Conformance summary

| WCAG area | Verdict | Main reason |
|---|---|---|
| 1.1.1 Non-text content | Not applicable now; future risk | No `<img>` in the product pages. The target’s phenomenon player will introduce images, video, posters, and diagrams; alt text and captions must be designed in. |
| 1.2.2 Captions | Not applicable now; future risk | No video. The target requires video; no caption/transcript model exists. |
| 1.3.1 Info and relationships | Partial failure | Tables in `question_studio.html:29` lack `<caption>` and `scope`; the library dialog is unnamed; the reporting queue uses articles without headings. |
| 1.3.2 Meaningful sequence | Pass | DOM order matches the visual order on the primary pages. |
| 1.3.3 Sensory characteristics | Pass | No instructions rely on shape/color/position alone. |
| 1.3.4 Orientation | Pass | No orientation lock. |
| 1.3.5 Identify input purpose | Partial | Free-text answers and teacher metadata are content, not identity fields; login selects have no `autocomplete`. Low risk. |
| 1.4.1 Use of color | Partial failure | Success and error share the same red `.notice` (`assessment.css:30`); status badges also carry text, so not color-only. |
| 1.4.3 Contrast (minimum) | **Failure on multiple surfaces** | Measured failures in `styles.css`, `workspace.css`, and `library.css`; see 5.5. `assessment.css` passes. |
| 1.4.4 Resize text | Pass with caveat | Viewport allows zoom; no `user-scalable=no`; but default text is 8–11px on teacher surfaces, so “200%” is still small. |
| 1.4.10 Reflow | **Unverified / risk** | 390px tests show no document overflow on five pages, but the 200% evidence is page-scale zoom, not browser reflow; library and workspace are not in the 390 test set; the question table has no scroll wrapper. |
| 1.4.11 Non-text contrast | Partial failure | Assessment/library focus rings pass; legacy field focus border and search input do not. |
| 1.4.12 Text spacing | Likely pass | No fixed-height text containers; `overflow-wrap:anywhere` on assessment. Needs a text-spacing bookmarklet test. |
| 2.1.1 Keyboard | Pass with focus gaps | All controls are native; dialog trap and anchor focus are implemented; dynamic replacement loses focus. |
| 2.1.2 No keyboard trap | Pass | `workspace.js:190-203` traps focus intentionally inside the student dialog and provides a close button/Escape. Native dialogs also close on Escape. |
| 2.2.1 Timing adjustable | Risk | Hard deadline; no pre-expiry warning; no extension path in the student UI; expiry removes the assignment from the list. Assessment time limits may be essential, but the UX does not distinguish essential from arbitrary. |
| 2.2.2 Pause/stop/hide | Pass | No auto-moving content. |
| 2.3.1 Three flashes | Pass | No flashing content. |
| 2.4.1 Bypass blocks | Partial | `<main>` exists, but there is no skip link; assessment sidebars are `<aside>` without `<nav>` landmarks, so keyboard users tab through links on every page. |
| 2.4.2 Page titled | Pass | Unique `<title>` on each page. |
| 2.4.3 Focus order | **Failure/risk** | DOM order is sensible, but full re-renders after select/approve/save drop focus to `<body>`. |
| 2.4.4 Link purpose | Partial | Workspace roster buttons include the student name in `aria-label`; library “Xem tài liệu”/“Quản lý” repeat without the document title. |
| 2.4.6 Headings and labels | Partial failure | Labels exist; the library dialog has no accessible name; raw criterion IDs are used as labels. |
| 2.4.7 Focus visible | Partial failure | `assessment.css:34` and `library.css:2` are strong; `styles.css:56` removes the search outline with no replacement; `styles.css:60` uses a very low-contrast focus treatment. |
| 2.4.11 Focus not obscured | Pass | No sticky header obscuring focused controls; the sticky sidebar does not overlap the main column. |
| 2.5.1 Pointer gestures | Pass | No multipoint or path gestures. |
| 2.5.2 Pointer cancellation | Pass | Native buttons activate on up. |
| 2.5.3 Label in name | **Failure** | `web/index.html:34` visible “Tài khoản giáo viên” is overridden by `aria-label="Tài khoản hư cấu"`; the submit button visible “Đăng nhập” is overridden by `aria-label="Mở phiên thử nghiệm"`; the teacher-review batch checkbox visible “Chọn để duyệt hàng loạt” is overridden by “Chọn kết quả của …” (`teacher_review.js:124`, `:142-144`). |
| 2.5.4 Motion actuation | Pass | No device-motion controls. |
| 2.5.7 Dragging movements | Pass / N/A | No drag-only interaction. |
| 2.5.8 Target size (minimum 24×24) | **Failure** | Library document checkbox is 17×17 with no wrapping label (`library.css:2`; `library.js:32`); legacy icon/menu buttons are 11–17px with no padding (`styles.css:52`, `:55`, `:60`). Assessment buttons and workspace buttons pass. |
| 3.1.1 Language of page | Pass | Every page has `<html lang="vi">`; see the first line of each HTML file. |
| 3.1.2 Language of parts | **Failure** | English headings and labels in Vietnamese pages: `index.html:64`, `:70`, `:91-94`; `app.js:40-45`, `:138`, `:174`, `:193`; English generated questions inserted into `library.js:55`; raw enum values throughout. |
| 3.2.1 On focus | Pass | No context change on focus. |
| 3.2.2 On input | Pass/partial | Selects change data on `change`, which is expected; assignment change loads a new assignment without an unsaved-changes warning. |
| 3.2.3 Consistent navigation | **Failure/risk** | Four shells; assessment sidebar order differs between student and teacher pages; mobile teacher nav disappears. |
| 3.2.4 Consistent identification | **Failure/risk** | Same concepts are labeled “Bài làm học sinh” / “Bài làm của em”; “Duyệt điểm” / “Duyệt điểm & ghi đè”; “Soạn câu hỏi” / “Xưởng soạn câu hỏi tự luận”; “Minh chứng” / “bằng chứng” / “bài làm”. |
| 3.3.1 Error identification | **Failure** | Errors are text in a page-top status/alert region; no `aria-invalid`, no error summary, no field association; generic messages when JSON is absent. |
| 3.3.2 Labels or instructions | Partial | Most fields have labels; required fields do not show a required indicator; character limits are not exposed as counters; scoring policy has no inline help. |
| 3.3.3 Error suggestion | Partial | `library.js` has excellent corrective messages; `assessment.js:26` and many handlers fall back to “Không thể hoàn tất yêu cầu.” with no next step. |
| 3.3.4 Error prevention (legal/financial/data) | N/A for legal/financial; risk for data | No payment/legal flow. Library deletion and score approval still need confirmation/undo as good practice. |
| 3.3.7 Redundant entry | Partial | Drafts prevent re-entry for students; teachers re-enter metadata for every upload and cannot reuse a previous document’s metadata. |
| 3.3.8 Accessible authentication | Pass | No cognitive test; demo account select and OIDC; no password memory burden. |
| 4.1.1 Parsing | Pass | Static scan found no duplicate IDs on the primary HTML pages. |
| 4.1.2 Name, role, value | **Failure** | `library.html:18` dialog has no `aria-label`/`aria-labelledby`; multiple label-in-name failures; raw controls rely on title/adjacent text. |
| 4.1.3 Status messages | Partial failure | Some excellent live regions (`#save-state`, roster, export status), but also 50 live authority badges and a job list replaced every 2 s. |

### 5.3 Keyboard and focus

**What works**

- All primary controls are native `button`, `select`, `input`, `textarea`, and `a`. No custom div-buttons in the target surfaces.
- `assessment.css:34` provides a 3px focus ring at 2px offset; `library.css:2` provides a 2px ring at 3px offset. These are clearly visible.
- `workspace.js:190-203` implements a manual focus trap for the student dialog, moves focus to the close button on open, and restores focus to the trigger on close.
- `workspace.js:213-222` gives in-page journey links a real focus target: it sets `tabIndex=-1` on the target section, focuses it, then scrolls it into view. This is a good pattern for a long teacher page.
- `workspace.css:63-65` makes the native file input cover the styled label, preserving keyboard access and adding `:focus-within`.
- `student_exam.js:66-82` uses `fieldset`/`legend` for choice groups. This is correct and should be retained.

**What fails**

| Selector / file | Problem | Consequence |
|---|---|---|
| `styles.css:56` `.search-box input { outline:0; }` | Focus outline removed; the container has no `:focus-within` style. | Keyboard users cannot see when the student search field has focus. |
| `styles.css:60` `.field input:focus` | Border `#94dcd1` on `#dfe6ee`, plus a 9%-alpha shadow. The border contrast is roughly 1.2:1. | Focus is technically visible but fails 1.4.11/2.4.11 expectations. |
| `question_studio.js:522` | Smooth scroll to top after “Sửa”; no focus move to `#form-title` or `#concept`. | The visual viewport changes while keyboard focus stays on an off-screen table button; screen-reader users are not told the form changed. |
| `library.js:32`, `:34` | `renderDocuments()` replaces the entire document grid after every checkbox change. | Focus is destroyed after selecting a source; the next Tab starts from the document. |
| `teacher_review.js:508-518` | Queue is rebuilt after approve/override. | Focus is destroyed after the most important action on the page. |
| `question_studio.js:492-528` | Question table is rebuilt after save. | Focus is destroyed; no success announcement beyond the page-top notice. |
| `reporting.js:84` | Queue is replaced with `innerHTML` after approval/refresh. | Focus is destroyed; the reopened dialog is the only recovery. |
| `student_exam.js:223-227` | Questions are appended, then status polls replace status boxes. | No focus loss, but the status update has no live region, so screen-reader users do not hear it. |
| `student_exam.js:199-228` | `#questions` is cleared and repopulated without `aria-busy` or a loading status. | During the serialized draft/status load, the main content region is blank and silent. A slow connection looks like a broken page. |

### 5.4 Labels, names, and instructions

- Labels are generally present and correctly associated. Most forms use implicit labels (input nested inside `<label>`), which is valid: `student_exam.html:11`, `student_exam.html:15`, `question_studio.html:17-22`, `library.html:11`, `library.html:13`, `teacher_review.html:14`.
- `student_exam.js:54-55` labels the answer textarea “Câu trả lời của em” and appends the textarea to the label. Correct.
- `student_exam.js:66-82` uses `fieldset`/`legend` for radio groups. Correct.
- `teacher_review.js:58-92` gives each score/quote/reasoning input an `aria-label`; the visible label is only `criterion_id / max_points`. The accessible name is therefore technically present but not meaningful (`crit_product`).
- `teacher_review.js:171-174` uses a placeholder plus `aria-label` for the override reason; once the teacher types, the visible instruction disappears, and there is no character count for the 5–500 limit.
- `web/index.html:33-34` has a visible label “Tài khoản giáo viên” and an `aria-label="Tài khoản hư cấu"` on the select, plus a visible “Đăng nhập” button with `aria-label="Mở phiên thử nghiệm"`. Both violate label-in-name (2.5.3) and confuse speech-input users.
- `library.html:18` has no accessible dialog name. The heading `#detail-title` is not referenced by `aria-labelledby`.
- Current-page state is visual only: the sidebars mark the active link with `class="active"` but no `aria-current="page"` (`web/student_exam.html:7`, `web/question_studio.html:7`, `web/teacher_review.html:7`, `web/library.html:4`). Screen-reader users cannot tell which page they are on from the navigation.
- Required fields are indicated only by the native `required` attribute; there is no visible “bắt buộc” marker. In `question_studio.html:17-22`, four fields are required but the UI does not say so until submit.
- Character limits exist in code but not in the UI: `student_exam.js:57` (`maxLength=20000`), `question_studio.html:20-21` (200/10000), `library.html:13` (500/4000). No counters or help text.
- Error associations are absent: no `aria-invalid`, no `aria-describedby`, no error summary. `assessment.js:30-43` writes to `#notice`; `teacher_review.js:205-220` writes to `#notice`; neither ties the message to a field.

### 5.5 Contrast

All ratios below were computed from the declared foreground/background pairs. All cited text is below the large-text threshold (18.66px bold or 24px regular), so the applicable AA threshold is **4.5:1**. “Pass” means the declared pair meets 4.5:1; a browser may render a different effective background.

| Selector / token | Foreground | Background | Ratio | Verdict |
|---|---|---|---|---|
| `styles.css:8` `--muted` | `#7b879b` | `#ffffff` | 3.63 | Fail |
| `styles.css:9` `--muted-2` | `#a7b0bf` | `#ffffff` | 2.19 | Fail |
| `styles.css:56` `.preview-table th` | `#97a3b2` | `#ffffff` | 2.56 | Fail |
| `styles.css:60` `.modal-intro` | `#8b98aa` | `#ffffff` | 2.96 | Fail |
| `styles.css:60` `.field label` | `#718097` | `#ffffff` | 4.01 | Fail |
| `styles.css:41` `.nav-label` | `#6f80a0` | `#101c34` | 4.26 | Fail |
| `styles.css:52` `.chart-legend` | `#9da7b5` | `#ffffff` | 2.50 | Fail |
| `workspace.css:1` `.mvc-brand small` | `#73778c` | `#ffffff` | 4.42 | Fail |
| `workspace.css:1` `.mvc-top` | `#74778b` | `#ffffff` | 4.42 | Fail |
| `workspace.css:54` `.trust-state` | `#9baab4` | `#ffffff` | 2.39 | Fail |
| `workspace.css:54` `.overview-trust-step small` | `#82919d` | `#ffffff` | 3.24 | Fail |
| `library.css:2` `--muted` | `#728076` | `#ffffff` | 4.15 | Fail |
| `library.css:2` `.eyebrow` | `#6d816b` | `#f8f9f5` | 3.97 | Fail |
| `library.css:2` `footer` | `#82907f` | `#f8f9f5` | 3.18 | Fail |
| `library.css:2` `.doc-icon` | `#567b53` | `#eaf0e2` | 4.15 | Fail |
| `assessment.css:1` `--muted` | `#5d6f66` | `#ffffff` | 5.34 | Pass |
| `assessment.css:1` `--accent` on `--accent-soft` | `#0f6b45` | `#e7f3ec` | 5.74 | Pass |
| `assessment.css:1` `--danger` on `#fdecec` | `#a33232` | `#fdecec` | 6.01 | Pass |

The pattern is consistent: **the assessment pages are the contrast-and-focus island; the teacher dashboard and library are the contrast failures.** The problem is compounded by type size: 8–11px text at 4.4:1 is much harder to read than 16px text at 4.4:1, especially on a projector or a low-quality school laptop.

### 5.6 Motion

- `styles.css:46` adds a 0.22s fade/translate to every `.view` activation.
- `styles.css:60` adds a 0.22s toast animation.
- `styles.css:47` and `:52` add hover/width transitions.
- `assessment.css` has no `prefers-reduced-motion` rule at all; `question_studio.js:522` uses `behavior: 'smooth'`.
- `workspace.css:46` has a reduced-motion rule, but it only disables `scroll-behavior` and `transition`; it does not disable `animation`. The fade-in still runs.
- `library.css` has no reduced-motion rule.

WCAG 2.2 AA does not require reduced-motion support for these small transitions (2.3.3 is AAA), but the target product will have video and animated phenomenon media. The absence of a motion policy now is a design debt that will become a user-facing problem.

### 5.7 Target size

Minimum 24×24 CSS px (2.5.8):

| Control | Size / selector | Verdict |
|---|---|---|
| Library document checkbox | 17×17, not wrapped in a label (`library.css:2`; `library.js:32`) | Fail |
| Legacy `.icon-button` | 17px glyph, no padding (`styles.css:55`) | Fail |
| Legacy `.panel-menu` | 12px glyph, no padding (`styles.css:52`) | Fail |
| Legacy `.more-button` | 11px glyph, no padding (`styles.css:41`) | Fail |
| Legacy `.tiny-action` | 9px text link (`styles.css:52`) | Fail |
| Assessment button | 8px 14px padding + 16px text ≈ 36px (`assessment.css:21`) | Pass |
| Workspace primary/secondary | `min-height:36px` (`workspace.css:42`) | Pass |
| Library card action buttons | 6px 9px padding + 11px text ≈ 29px (`library.css:2`) | Pass |
| Student radio | Native ~13px, but the whole label row is clickable (`student_exam.js:69-80`) | Pass for pointer target, but the visible control is small |

### 5.8 Error identification and error prevention

**Error identification**

- `assessment.js:26` collapses every non-JSON/HTTP failure into “Không thể hoàn tất yêu cầu.” This is the default message for a student who loses connectivity mid-answer.
- `assessment.js:30-43` sets `role=alert` and `aria-live=assertive` on `#notice` after an error, but never restores `role=status`. Every later success message is announced assertively through the same region.
- `student_exam.js:105` writes a success message into `.notice`, which is red by default (`assessment.css:30`). Visual and semantic channels disagree.
- `teacher_review.js:205-220` handles validation errors by setting `#notice.textContent`; `#notice` is `role=status`/polite in the HTML (`teacher_review.html:12`). The message is not tied to the invalid criterion input and may be announced after a delay.
- `question_studio.js:532-543` sends server errors to `#notice` at the top of the page; the form can be many screens tall.
- `library.js:18` uses a page-top status region for upload/generation errors; the 25 MiB file-size error is thrown before the request (`:51`) and displayed there, not next to the file input.

**Error prevention**

- **Score approval**: no confirmation checklist. `teacher_review.js:198-203` posts immediately. Compare `reporting.js:111-112`, which requires “Tôi đã đối chiếu từng nhận xét với bài làm thực tế của học sinh.”
- **Batch score approval**: no count, no review, no undo (`teacher_review.js:522-529`).
- **Library deletion**: a select option plus “Lưu thay đổi” deletes the source and derived content (`library.js:39`). The hint is informative but not a confirmation.
- **Question save**: creates an `ACTIVE` item immediately (`assessment_authoring.py:218`); there is no review or publish gate.
- **Assignment publish**: `bp-publish` is enabled only when the blueprint is ready, which is good, but there is no “are you sure” summary of class, item count, and deadline.

### 5.9 Language attributes and Vietnamese copy

- Every page declares `<html lang="vi">` (first line of each HTML file). This is correct.
- Language-of-parts failures:
  - `index.html:64` “Turn evidence into the right next move.”; `:70` “TODAY'S SIGNAL”; `:91-94` “APPROVED EVIDENCE”, “TEACHER TIME SAVED”, “TEACHERS ACTIVE”, “GROUNDING CHECK”.
  - `app.js:40-45` maps source kinds to “Teacher note”, “Scored result”, “Verification”, “Exit ticket”; `:138` writes “✓ approved” / “needs review”; `:174` uses “Answer key” and “Teacher reviews outcome code”; `:193` uses “APPROVED”, “Teacher approved · audit recorded”, and “Approve & export-ready”.
  - `library.js:55` inserts `q.content.question`, `q.content.answer`, and `q.content.explanation` as plain text into a Vietnamese page. The library allows English generation (`library.html:13` language select), and the captured approved question is English (`evidence/codex-library-20260907-journal-route09/E21-3-artifacts/approved.png`). The inserted nodes have no `lang="en"`.
  - Raw enum values (`STANDARD`, `FOUNDATIONAL`, `ADVANCED`, `EASY`, `STRETCH`, `MCQ`, `SHORT_ANSWER`, `UNCLASSIFIED`) appear as visible text in several places (`student_exam.js:53`; `question_studio.html:18`, `:56`, `:65`; `teacher_review.js:158`).
- Vietnamese copy quality is **good where it is teacher-facing and specific**, and **poor where it exposes the system**:
  - Strong: “Bạn là người duyệt cuối cùng” (`library.html:14`), “Chỉ sử dụng các nguồn đã chọn” (`:13`), “Không dùng để huấn luyện mô hình” (`:4`), “Dữ liệu bài làm đã cập nhật — cần tạo lại” (`reporting.js:84`), “Chấm bị trễ — đang thử lại” (`student_exam.js:141`).
  - Weak: “Hệ thống trả lại đúng phiếu cũ” (`student_exam.js:105`), “Đề xuất 1.0/1.0 cần giáo viên xác nhận” (captured scored page), “độ tin cậy 0.7” (`:145`), “Biến thể EASY · …” (`:191`), “phiên bản rubric”, “mã khái niệm”, “ma trận đề”, “nhãn lỗi đề xuất: UNCLASSIFIED” (`teacher_review.js:158`).
  - Test data leakage: “OB-007 browser choice round trip” (captured student page) and English generated items.
- The copy also drifts between “minh chứng”, “bằng chứng”, “bài làm”, “bài tập”, “bài kiểm tra”, “nhận xét”, “phản hồi”. These are not interchangeable to a teacher.

### 5.10 Positive accessibility findings

These are worth preserving in the new design:

1. `assessment.css:34` focus ring: 3px solid `#0f6b45` with 2px offset. Visible on every assessment page.
2. `library.css:2` focus ring: 2px solid `#518447` with 3px offset.
3. `workspace.js:190-203` focus trap and focus restoration for the student dialog.
4. `workspace.js:213-222` in-page anchor focus with `tabIndex=-1`.
5. `student_exam.js:66-82` fieldset/legend for radio groups.
6. `student_exam.js:16-20` `#save-state` gets `role=status` and `aria-live=polite`; the save message is specific and timestamped.
7. `workspace.js:133-147` `aria-busy` on the roster while loading, plus a status summary.
8. `web/index.html:54` and `workspace.js:156` use `scope="col"` on table headers.
9. `reporting.js:14-16` dialog has `aria-labelledby`; `reporting.js:103` uses a real confirmation checkbox for approval.
10. `web/index.html:30` `#status` is a polite live region; `:39` overview has `aria-busy`; `:44` journey nav has `aria-label`.
11. `teacher_review.js:109-116` authority badges carry an explicit `aria-label` and state text, not color alone.
12. `unicode_anchor.mjs:47-54` uses `<mark>` with text content, not an image or color-only highlight.

### 5.11 Prioritized accessibility remediation

| Priority | Fix | Why |
|---|---|---|
| P0 | Stop presenting network/server failure as logout; keep local drafts accessible and show an offline banner. | Prevents loss of work and false auth errors; the current behavior is the single largest student-risk issue. |
| P0 | Do not render a score before `evaluation.state` is teacher-approved; label it “tạm tính” if shown at all. | Assessment validity and trust; the UI currently overrides the backend’s authority model. |
| P0 | Associate errors with fields (`aria-invalid`, `aria-describedby`, error summary) and stop using red for success. | 3.3.1, 1.4.1; students need to know what failed and what to do. |
| P1 | Replace the four shells with one shell and one type scale; raise body text to at least 16px and metadata to at least 12–13px. | 1.4.3/1.4.4 usability; the current 8–11px teacher UI is not readable in a classroom. |
| P1 | Fix focus loss after dynamic re-render; restore focus to the triggering control or the new heading. | 2.4.3; currently every approve/select/save resets the keyboard user. |
| P1 | Name the library dialog and all dynamic regions; reduce live-region count. | 4.1.2/4.1.3; 50 polite badges are noise. |
| P1 | Fix label-in-name mismatches and the 17px library checkbox. | 2.5.3/2.5.8; speech input and motor accessibility. |
| P2 | Add skip links and `<nav>` landmarks to the assessment/library sidebars. | 2.4.1; keyboard bypass. |
| P2 | Add captions/transcripts/alt text contracts before any media ships. | 1.2.2/1.1.1; the target requires media. |
| P2 | Replace smooth scroll and add a real reduced-motion policy for video/animation. | Future motion safety. |
| P2 | Add table captions/`scope` to `question_studio` and any new data grid. | 1.3.1. |

---

## 6. Mobile and low-bandwidth behavior

### 6.1 Viewport and responsive handling

- All primary pages declare `<meta name="viewport" content="width=device-width, initial-scale=1">` (`web/student_exam.html:2`, `web/question_studio.html:2`, `web/library.html:2`, `web/teacher_review.html:2`, `web/index.html:3`, `index.html:5`). No `maximum-scale` or `user-scalable=no`, so pinch zoom is allowed.
- No `viewport-fit=cover`, no safe-area insets, no `100dvh` handling. The student page uses `min-height:100vh` (`assessment.css:5`), which can be wrong when the mobile browser chrome collapses.
- The teacher dashboard hides its navigation at 760px (`workspace.css:45`). At 390px the only visible navigation is the brand, the school label, the logout button, and the five journey cards inside the page. There is no route to the library, question studio, teacher review, or student page. The captured `evidence/codex-review-20260905-2022/workspace-mobile.png` confirms this.
- The assessment pages keep the sidebar at 780px but turn it into a full-width block above the content (`assessment.css:33`). At 390×844 the student sidebar ends around y=300, leaving roughly 36% of the viewport for navigation/chrome before the task (`evidence/data-correctness-usability/final-006-r2/Q16.artifacts/viewport390/screenshot__viewport390_student_exam.png`).
- The library keeps a compact horizontal nav at 850px (`library.css:2`); the captured mobile library shows the brand and two links in a top bar, then the content (`evidence/codex-library-20260907-journal-route09/E21-3-artifacts/mobile-private-control.png`). This is the best mobile navigation of the three, but the top bar still takes about 130px.
- The 390px test set covers `/question_studio.html`, `/student_exam.html`, `/paper_review.html`, `/teacher_review.html`, and `/data_reviews.html` (`tests/integration/_data_q16.py:46-52`). It does **not** cover `/`, `/library.html`, `/instructional_planner.html`, or `/lesson-plans.html`, all of which have their own responsive behavior.
- The 390px assertion checks `document.scrollWidth > document.clientWidth` (`_data_q16.py:707-710`, `:716-718`). That catches page-level horizontal overflow, not clipped content inside a scroll container, overlapping fixed elements, or unreadable text. The library document cards and question-studio table are not in the test.

### 6.2 The “200% zoom” evidence is not a reflow test

The repository’s Q16 evidence is often described as “200 percent zoom.” The implementation does not use browser zoom:

- `_zoom200()` resizes to 1280×900, calls `browser.set_zoom(2)`, and asserts `visualViewport.scale == 2` (`tests/integration/_data_q16.py:721-748`). This is a page-scale/visual-viewport zoom, not a change in CSS viewport width, so media queries do not fire.
- `scripts/rehearse_accessibility.py:139-146` sets `document.documentElement.style.zoom='2'`, which also does not trigger media queries and does not reproduce browser zoom reflow.
- The captured 200% student page shows the sidebar still full-height and the content clipped on the right (`evidence/data-correctness-usability/final-006-r2/Q16.artifacts/zoom200/screenshot__zoom200_student_exam.png`), which is consistent with a pure scale transform, not with the 780px breakpoint.

**Consequence:** the evidence does **not** demonstrate WCAG 1.4.10 reflow at 400% browser zoom (320 CSS px). A real test at 320px width, and a browser-zoom test at 200%/400%, is still required. The 390px test is useful but narrower than the claim.

### 6.3 Media weight

Current item rendering has **no media at all**, so there is no image/video weight to measure. The only media-adjacent path is teacher document upload:

- `library.html:11` accepts PDF/DOCX/TXT up to 25 MiB and 500 PDF pages.
- `library.js:51` reads the whole file with `FileReader.readAsDataURL`, splits the base64, and posts it as JSON. A 25 MiB file becomes roughly 33 MiB of JSON, plus the browser’s in-memory copies. There is no chunked upload, resumable upload, compression, or progress beyond the button’s disabled state.
- Document downloads are single API responses (`/api/v1/library/documents/{id}/versions/{vid}/download`); no range/resume behavior is visible in the client.
- The target’s phenomenon player will need responsive image sources (`srcset`/`sizes`), a video poster, captions/transcripts, and a low-bandwidth fallback. None of these exist in the current data model or renderer.

### 6.4 Offline and resume

| Capability | Current state | Evidence |
|---|---|---|
| Offline shell / service worker | None. No `serviceWorker` registration, no web app manifest, no offline cache. | Search of `web/` and `src/khtn/main.py`; no manifest or `sw.js`. |
| Offline detection | None. No `navigator.onLine`, no online/offline events. | No matches in the student/library/reporting clients. |
| Draft persistence | `localStorage` per actor/assignment/question + server draft. | `student_exam.js:22-31`, `:116-128`. |
| Draft recovery on reload | Works online for a saved draft; proven by Q16 `draft_recovery` (`_data_q16.py:751-787`). | `evidence/data-correctness-usability/final-006-r2/Q16.artifacts/draft_recovery/`. |
| Draft recovery offline | Fails at session boot; login panel replaces the workspace. | `assessment.js:66-78`. |
| Conflict handling | Server draft wins over newer local draft. | `student_exam.js:58-59`. |
| Background sync | None. | No queue or sync worker. |
| Library job resume | None; jobs are in-memory. | `library.js:52-54`. |
| Reporting export resume | Partial: job history is server-backed and can be reopened from `#export-jobs`. | `reporting.js:128-143`. |

### 6.5 Request budget

For an assignment with **N** questions, the current load path is:

- 1 `GET /session`
- 1 `GET /student/assignments`
- 1 `GET /student/assignments/{id}`
- N sequential `GET /assignments/{id}/draft`
- 1 `GET /assessment-variants/assigned/{id}` (often 403, silently ignored)
- N sequential `GET /assignments/{id}/status`

That is **2N + 4** requests, with 2N of them serialized. For 20 questions: 44 requests. On a 3G connection with 300–600ms RTT, the serialized draft/status loops alone can add 12–24 seconds before the page is fully usable.

During the session, every 15 seconds the client:

- posts each dirty draft sequentially;
- polls every rendered question’s status sequentially.

For 20 dirty questions, that is 40 requests per 15-second tick. There is no batching, no debounce across questions, no exponential backoff, and no pause when the tab is hidden.

### 6.6 Mobile and low-bandwidth recommendations

1. Load one assignment and **batch** drafts/statuses: `GET /assignments/{id}/state` returning all drafts and statuses in one response.
2. Use an IndexedDB outbox with per-answer idempotency keys and a visible “Saved on this device / not yet synced” state.
3. Keep the last assignment id in the URL and restore it after reload.
4. Provide a service-worker shell for the exam page (HTML/CSS/JS) and cache the current assignment payload.
5. Make the timer a real `role="timer"` with threshold announcements at 5 minutes, 1 minute, and expiry; do not disable controls without an explanation.
6. On mobile, collapse the student sidebar into a compact header or a drawer; at 760px, give the teacher a persistent bottom/top nav or a menu that exposes the four surfaces.
7. For media, set a per-item budget (for example a poster image under 100 KB and a video capped at 480p for the default path), use `srcset`, and always provide a text fallback.
8. For uploads, switch to chunked/resumable uploads or direct-to-object-storage with progress and cancel; never base64 a 25 MiB file into JSON.

---

## 7. Gaps for the target product

The target is a “Web Science” practice platform for (a) teacher-led students following Science Dimensions and (b) open self-serve students navigating by domain and grade. It must support phenomenon items with images/video, a practice → results → personalized advice loop, and photo-based student questions. The current product meets almost none of the student-facing parts of that target.

| Gap | Target requirement | Current evidence | Severity | What must be new |
|---|---|---|---|---|
| **Dual entry modes** | One content truth, two entry contexts: Class Path (assigned, book/syllabus) and Open Path (self-serve, domain/grade). | No public route; `/` is a teacher dashboard; `/student_exam.html` lists only assigned work (`student_exam.js:245-268`); no domain/grade browse; no mode switch; student page shows teacher links (`student_exam.html:7-8`). | P0 | A shared entry surface that asks “em học theo lớp hay tự chọn?”, a domain/grade navigator over the same item bank, and a role-aware shell. The content model must expose both indexes without duplicating items. |
| **Phenomenon player** | Scaffold observation → prediction → explanation → questioning with image/video; media is instructional, not decorative. | No media field in the item model (`assignments.py:232-235`); no `<img>/<video>` in the student renderer (`student_exam.js:48-113`); no player, poster, caption, transcript, or source credit. | P0 | A phenomenon entity separate from the item, a player with staged prompts, alt text/captions/transcript, a low-bandwidth image fallback, and authoring controls for media and provenance. |
| **Media-rich item rendering** | Items can carry a figure, video, diagram, data table, or chemical equation with accessible alternatives. | Renderer supports only h2/p/badge/fieldset/textarea/buttons; formula preview handles only `$...$`, `_`, `^` (`student_exam.js:39-46`); no MathML/LaTeX, units, tables, or media. | P0 | A typed content block model (text, image, video, table, equation, data plot), a renderer with alt/caption/credit, and a fallback for each block. |
| **Results → personalized advice** | After practice, the learner gets specific next actions: re-read the book, extend beyond it, or ask a new question about a phenomenon. | Score, confidence, feedback, misconceptions, and evidence quotes only (`student_exam.js:143-154`); no reading anchor, no next item, no “extend”, no “ask”, no recommendation object. `evaluation.state` is ignored, so advice would inherit the same authority problem. | P0 | A recommendation contract with `action_type`, `reason`, `evidence_ref`, `reading_anchor`, and `confidence`; a student-facing advice card; a teacher approval path for consequential advice; a fallback when evidence is insufficient. |
| **Photo-based question** | Student uploads a photo and asks “what is the essence of this?”; the photo is screened, moderated, and never used to identify a child. | No student file input or camera capture; only teacher library/paper uploads (`library.html:11`, `paper_review.html:21`); no EXIF stripping, consent, moderation, or photo-question data model in the student UI. | P0 | A separate photo-question flow with camera/file input, consent, EXIF removal, MIME/size checks, moderation before model call, a question prompt, a teacher/AI response, retention/deletion rules, and a no-face/no-identity policy. |
| **Child-safety and consent UX** | The learner and a guardian can see what is stored, why, for how long, and how to delete it; the teacher can see moderation status. | The library has strong teacher-facing privacy copy (“Học liệu riêng tư theo mặc định…”, `library.html:16`) but no student-facing notice, no consent step, no retention view, and no deletion path for a learner. | P0 | Consent and retention surfaces in the student shell; a visible photo moderation state; a “no face / no identity” rule; a deletion request path; teacher-visible moderation status. |
| **Question-asking** | Learners practise asking questions from phenomena, not only answering them. | No “ask” control, no free-text question capture, no phenomenon-linked question object, no teacher response surface. | P1 | An “ask a question” action on every phenomenon, a draft question model, a response/review loop, and a display that distinguishes student questions from authored items. |
| **Practice vs assessment** | Formative practice (low-stakes, hints, retry, explanation) is separate from evidence-bearing assessment. | One “Bài làm” surface; every submit enters the scoring pipeline (`student_exam.js:96-107`); no hints, retry, immediate explanation, or low-stakes mode; no visual distinction. | P0 | Two runtime modes over the same items: Practice (hints, immediate explanation, retry, no evidence) and Assessment (timed, no hints, evidence-bearing). The mode must be visible in the shell, the item, and the results. |
| **Structured authoring** | Items carry curriculum mapping (syllabus, book, unit, LO, SE), concept mapping, phenomenon, and cognitive archetype. | `question_studio` has a free-text concept code and a free-text “expected outcome”; no LO/SE pair, no book/unit, no phenomenon, no archetype; save is `ACTIVE` immediately (`assessment_authoring.py:218`). | P1 | A structured item form with LO/SE pickers, book/unit mapping, phenomenon link, archetype, media, and a draft → review → publish lifecycle. |
| **Human review before publication** | AI may draft, but a teacher/content reviewer approves before publication or consequential judgement. | Item save is immediately `ACTIVE`; student score is displayed before checking `evaluation.state`; score approval has no confirmation. Library questions do have a strong review gate. | P0 | Enforce the library-style review gate for items and for any student-facing advice; make the student result view authority-aware. |
| **Vietnamese copy system** | Vietnamese-first, plain language, consistent terms, no system vocabulary in learner UI. | Raw IDs/enums/test titles in student and teacher UI; English headings and generated items; “độ tin cậy 0.7”; “phiếu cũ”; “Đề xuất”; “UNCLASSIFIED”; three brands. | P1 | A copy deck with a glossary (KHTN, LO, SE, phenomenon, practice, assessment, advice), a rule that IDs/enums never render, a Vietnamese reviewer, and a `lang` policy for English science terms. |
| **Accessibility baseline** | WCAG 2.2 AA; keyboard, screen reader, low vision, motor, cognitive. | Contrast failures, focus loss, unnamed dialog, label-in-name failures, 17px checkbox, no skip links, no error association. | P1 | A component library with tested tokens, focus management, error patterns, and an axe + manual test gate per release. |
| **Low-bandwidth / offline** | Practice survives intermittent connectivity and resumes without losing answers. | No service worker, no offline detection, no queue; login on network failure; local/server precedence can discard newer text; N+1 serialized requests. | P0 | PWA shell, IndexedDB outbox, batched state endpoint, conflict rule, visible sync state, and a media budget. |

### 7.1 The dual-audience problem in one paragraph

The current app does not have a dual-audience model; it has **role-separated pages**. A teacher-led student enters through a teacher-provided assignment and sees a single exam page. An open self-serve student has no entry at all. The two populations cannot share an item bank in practice because the student surface has no domain/grade browse, no open path, no phenomenon/media, and no practice runtime; a concept graph exists (`/curriculum-graph` is used by `question_studio.js:487-491`), but it is not exposed as a learner navigation. The design package must make the **mode** a property of the session and the **content** a shared, multi-indexed truth. That is a product architecture change, not a navigation tweak.

---

## 8. Reusable patterns ranked

Ranking is by value to the target, maturity in the current code, and portability. “Reuse” means keep the behavior and the contract, not necessarily the markup.

| Rank | Pattern | Source | Why it matters for Web Science | Caveat |
|---|---|---|---|---|
| 1 | **Draft autosave + server draft + idempotent submit + explicit scoring states** | `web/student_exam.js:96-155`, `:272-287`; `web/assessment.js:11-43`; `src/khtn/api/submissions.py:71-107` | Directly serves the “practice survives intermittent connectivity and resumes without losing answers” requirement. The status vocabulary (“Đang chờ chấm”, “Đang chấm điểm”, “Chấm bị trễ — đang thử lại”) is honest and reusable. | Fix the local/server precedence, the per-page idempotency key, and the “any error = login” boot path before reuse. Add an offline outbox. |
| 2 | **Evidence-anchored review with authority badges, reason-required overrides, retracted locks, and batch approval** | `web/teacher_review.js:58-239`; `web/teacher_review.mjs:7-96`; `web/unicode_anchor.mjs:32-54` | This is the product’s trust moat: AI proposes, the teacher decides, every override has a reason, and the UI never pretends a retracted score is valid. Reuse it for item review, advice review, and photo-question review. | Reduce density; use criterion names; add an approval confirmation; restore focus; stop creating 50 live regions. |
| 3 | **Source-grounded generation with citation verification and explicit approve/reject** | `web/library.js:36-64`; `web/library.html:13-14` | The target needs AI-drafted phenomena, explanations, and advice. The library already demonstrates the right gate: citation-bound, versioned, stale-aware, human-approved. | Replace base64 upload, make jobs durable, and add a media/LO-SE model. |
| 4 | **Clause-level advice/comment with evidence links, revision, mandatory confirmation, and stale detection** | `web/reporting.js:82-143` | The target’s results→advice loop is structurally the same problem: each claim needs evidence, a reason, a revision, and a human approval. Reuse the clause model and the “data changed → regenerate” rule. | Add student-facing actions, not just prose; add bulk review; persist period/selection in the URL. |
| 5 | **Teacher journey + “next best action” framing** | `web/index.html:40-50`; `web/overview.js`, invoked through `web/workflows.js:156-188` and `web/workspace.js:208` | A teacher under time pressure needs a sequence, not a dashboard. “01 · NHẬP → 02 · ĐỐI CHIẾU → 03 · KIỂM TRA LẠI → 04 · NHẬN XÉT → 05 · PHỐI HỢP” is a good information architecture. | Do not carry the fabricated KPIs (“32% teacher time saved”, “100% grounding check”) from the legacy demo; do not carry the 8–11px type. |
| 6 | **Explicit state vocabulary and recovery empty states** | `web/library.js:4-7`; `web/student_exam.js:251-260`; `web/teacher_review.js:509-514`; `web/reporting.js:128-143` | Vietnamese state labels plus a recovery button are better than a spinner or a dead end. The library error map is a model for actionable messages. | Extend to student errors; do not use a red notice for success; make retry idempotent. |
| 7 | **Dialog focus trap + in-page anchor focus + URL state** | `web/workspace.js:190-222`, `:119-124`, `:144`, `:174` | Reusable for the phenomenon player modal, the teacher review queue, and deep links to a class/student. It shows the team knows how to do focus management. | Apply the same rigor to every page; the library dialog is unnamed and the library/review re-renders lose focus. |
| 8 | **Presentation mode** | `web/workspace.js:78-85`; `web/index.html:28-29`; `workspace.css:53` | Useful for a teacher projecting a class briefing; it hides operational panels and raises the story. | It does not raise type size or contrast; presentation mode should be a real “classroom display” theme, not just a panel toggle. |
| 9 | **MCQ fieldset/legend + formula preview** | `web/student_exam.js:39-46`, `:65-86` | The fieldset is the correct semantic base for choice items; the preview shows intent to support notation. | Omit the preview for choice items (it currently shows “A”); replace the regex with a real math/chemistry renderer and a text fallback. |
| 10 | **Focus ring + reduced-motion rule + safe table scope** | `assessment.css:34`; `workspace.css:46`; `web/index.html:54` | Small, concrete accessibility wins that can be lifted into a shared component layer. | The reduced-motion rule does not disable animations; the focus ring is not global; the table scope is only on one table. |

**Patterns not to reuse:** the four page shells, the 224–260px sticky sidebars on mobile, the 8–11px microtype, the unicode icon set, the cross-role sidebar links, the red `.notice` for all messages, the in-memory job map, the base64 upload, and the “any error = login” boot.

---

## 9. Five UX principles and five anti-patterns for the new design

### 9.1 Five principles the new design must adopt

1. **One web, two doors, one content truth.** The mode is a visible session context — “Lớp của em” vs “Tự chọn theo chủ đề” — not a separate product. The same item, concept, phenomenon, and reading anchor serve both. The shell must never show a student a teacher-only control, or a teacher a student-only control, without an explicit role explanation.
2. **Phenomenon before answer.** A science item starts with something observable: an image, a short video, a diagram, or a data table. The learner observes, predicts, explains, and then answers. Media is never decorative; every image has alt text, every video has captions/transcript, and every media item has a low-bandwidth fallback.
3. **Practice is safe; assessment is evidence.** Practice gives hints, immediate explanation, retry, and no score pressure. Assessment is timed, hint-free, and evidence-bearing. The visual language, the copy, and the data model must make the difference obvious. No streak, XP, or leaderboard may distort the mastery estimate.
4. **Every result ends in one concrete next action.** A result is not a number; it is a reason plus one of three actions: re-read a specific anchor, extend beyond the book, or ask a new question about the phenomenon. The learner sees why; the teacher can approve consequential advice. A dead-end score is a design failure.
5. **Readable and resilient by default.** Body text at least 16px, metadata at least 12–13px, 44px touch targets where possible, 4.5:1 contrast, visible focus, plain Vietnamese, no system vocabulary. The practice survives a dropped connection, a reload, and a cheap phone. No learner should ever lose work because the network blinked.

### 9.2 Five anti-patterns the new design must avoid

1. **System vocabulary as UI.** Do not render `KHTN8.CHEM.MASS_CONSERVATION`, `STANDARD`, `UNCLASSIFIED`, `crit_product`, `0.7`, or test fixture titles. Seen in `student_exam.js:52-53`, `:145`, `teacher_review.js:150`, and the captured scored page. Translate to “Khối lượng riêng · Mức chuẩn”, “Độ chắc chắn: trung bình”, “Tiêu chí 1: …”.
2. **False reassurance about connectivity.** Do not say “Không lo mất bài khi mạng chập chờn” (`student_exam.html:10`) unless there is an offline outbox and a conflict rule. The current behavior is the opposite: reload offline shows login, and a newer local draft can be discarded.
3. **Score-first results and red success.** Do not show an AI score as “Điểm” before teacher confirmation; do not color “Đã nộp bài” red; do not use one notice color for success, warning, and error. Seen in `student_exam.js:105`, `:143-153` and `assessment.css:30`.
4. **Dashboard density and microtype as the default.** Do not ship 8–11px labels, 50-card review queues, four sidebars, or three brands. Seen in `styles.css:41-60`, `workspace.css:54-55`, and `teacher_review.js:14`. Density is not the same as efficiency; a teacher needs scannable rows and a clear next action.
5. **Destructive actions without confirmation, and re-renders that destroy focus.** Do not delete a library document through a select option plus “Lưu thay đổi” (`library.js:39`), batch-approve scores without a summary (`teacher_review.js:522-529`), or replace a list without restoring focus (`library.js:32`, `teacher_review.js:508-518`). Use a confirmation step, an undo where possible, and focus restoration to the trigger or the new heading.

### 9.3 Bottom line

- The current app is a **teacher evidence and scoring console**, not a science practice product. The student surface is one exam page with no media, no practice mode, no advice, no photo question, and no open path.
- The reusable value is in **behavioral contracts**: draft/submit/status, evidence-anchored review, source-grounded approval, stale-output handling, and explicit state vocabulary. The visual shells and typography should not be carried forward.
- The highest-risk gaps are **dual entry modes, the phenomenon player, results-to-advice, photo questions, offline resilience, and accessibility**. These are product-level gaps, not styling tasks.
- The `review/` screenshots are a **kindergarten measurement app**; they must be removed from the science evidence trail or clearly relabeled as unrelated reference material.
- A build team can reuse the **behavioral layer** described in Section 8, but should plan to rebuild the student runtime, the teacher authoring surface, and the design system.

---

## Appendix A. Key citations

| Claim | Citation |
|---|---|
| Current `/` is `web/index.html` | `src/khtn/main.py:151` |
| Legacy `/` is `server.py` + root `index.html` | `server.py:784-785` |
| CSP blocks inline styles | `src/khtn/main.py:68`; `evidence/data-correctness-usability/final-006-r2/Q16.artifacts/viewport390/console-log__viewport390_student_exam-errors.json` |
| Student page has teacher links | `web/student_exam.html:7-8` |
| Student autosave claim | `web/student_exam.html:10`; `web/student_exam.js:116-128`, `:272-280` |
| Any boot error becomes login | `web/assessment.js:66-78` |
| Server draft wins over local | `web/student_exam.js:58-59`, `:206-211` |
| Score ignores evaluation state | `web/student_exam.js:143-153`; `src/khtn/domain/student_submissions.py:199-203` |
| MCQ preview shows choice ID | `web/student_exam.js:65-90`; `evidence/codex-boundary-008-20260917/OB-007-native/screenshot__ob007-student-exam-scored.png` |
| Success notice is red | `web/assessment.css:30`; `web/student_exam.js:105`; `evidence/codex-boundary-008-20260917/OB-007-native/screenshot__ob007-student-exam-submitted.png` |
| No media in item payload | `src/khtn/domain/assignments.py:232-235`; `web/student_exam.js:48-113` |
| Items go live on save | `src/khtn/domain/assessment_authoring.py:218-228`; `web/question_studio.js:532-543` |
| Review queue density and raw IDs | `web/teacher_review.js:14`, `:58-92`, `:134-237`; `evidence/codex-boundary-008-20260917/OB-010-native/screenshot__ob010-teacher-review.png` |
| Comment approval requires confirmation | `web/reporting.js:103`, `:111-112` |
| Score approval does not | `web/teacher_review.js:198-203` |
| Library deletion path | `web/library.js:39` |
| Library base64 upload | `web/library.js:51`; `web/library.html:11` |
| Library dialog unnamed | `web/library.html:18` |
| Mobile teacher nav hidden | `web/workspace.css:45`; `evidence/codex-review-20260905-2022/workspace-mobile.png` |
| 390px test pages | `tests/integration/_data_q16.py:46-52`, `:697-718` |
| 200% zoom is page scale | `tests/integration/_data_q16.py:721-748`; `scripts/rehearse_accessibility.py:139-146` |
| Contrast values | `styles.css:1-60`; `workspace.css:1-56`; `library.css:2`; `assessment.css:1-41` |
| Screenshots are kindergarten | `review/10-level-play.png`, `review/24-result.png`, `review/certificate.pdf`; `.playwright-mcp/page-2026-11-21T08-23-41-738Z.yml` |

## Appendix B. What was not verified

- No live server was run, so no request was executed and no live DOM was inspected.
- No screen reader (NVDA/JAWS/VoiceOver) session.
- No axe, Lighthouse, or other automated accessibility scan.
- No real phone, tablet, or low-end Android test.
- No real 400% browser zoom / 320 CSS px reflow test. The recorded 200% evidence uses page-scale zoom, not browser zoom.
- No Vietnamese teacher or student usability test.
- No measurement of actual network payloads, latency, or video weight, because the product has no video and the server was not running.
- No security or privacy review of the photo-upload path, because that path does not exist yet.
