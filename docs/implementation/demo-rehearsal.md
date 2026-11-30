# Synthetic MVC demo rehearsal

**Status:** `READY_FOR_SYNTHETIC_DEMO`; this is a local presentation package,
not MVC acceptance. The demo uses fictional school records and the explicit
`local-synthetic-receiver`. It must not be presented as a school pilot, vendor
synchronization, trained-model acceptance, instructional effect, legal approval,
or teacher-time result.

## Preflight

Run the non-destructive readiness check against the running local app:

```bash
.venv/bin/python scripts/demo_readiness.py \
  --output evidence/<codex-run>/demo-readiness.json
```

The check validates the `mvc-v1` fixture hashes, canonical import controls,
loopback health, synthetic login, scoped class/roster/assessment access,
versioned content, bounded trend projection and content-free metrics. It omits
session credentials from its output. A clean run returns
`READY_FOR_SYNTHETIC_DEMO`; an existing persistent demo database may have
changed counts, so the check records current bounded values instead of silently
resetting data.

Run the local import, failure/recovery and accessibility rehearsals before presenting
the workflow:

```bash
.venv/bin/python scripts/rehearse_import_browser.py --local \
  --evidence-dir evidence/<codex-run>
.venv/bin/python scripts/rehearse_import_matrix.py --local \
  --output evidence/<codex-run>/import-negative-matrix.json
.venv/bin/python scripts/rehearse_restart_boundary.py --local \
  --output evidence/<codex-run>/restart-boundary.json
.venv/bin/python scripts/rehearse_accessibility.py --local \
  --evidence-dir evidence/<codex-run>
.venv/bin/python scripts/rehearse_instructional_browser.py --local \
  --evidence-dir evidence/<codex-run>
.venv/bin/python scripts/rehearse_scope_browser.py --local \
  --evidence-dir evidence/<codex-run>
.venv/bin/python scripts/rehearse_trends_browser.py --local \
  --evidence-dir evidence/<codex-run>
```

The browser command creates a separate database and proves the complete 164-row
preview/correction/confirmed-commit/replay flow, including literal filename
rendering and an unchanged roster. The import-matrix command uses another
disposable PostgreSQL database to exercise invalid-row
atomicity, changed-content conflicts, reordered/duplicate files and an injected
rollback. The restart command interrupts a leased export before publication and verifies
one-manifest recovery plus old-lease fencing. The accessibility command checks desktop, 200%
zoom, 390 px mobile, keyboard dialog focus and logout/reload cache clearing;
it also writes a screenshot. These commands are local synthetic evidence and
do not establish any A1–A6 acceptance gate.
The three browser commands exercise the instructional candidate/check/practice
flow, learner identity and scope transitions, and class trend/source readback;
they write JSON traces and (for the scope and trends routes) screenshots. They
use only fictional loopback fixtures and do not establish school outcomes,
production identity assurance or external authorization.

Before a presentation, confirm:

- PostgreSQL is the labeled loopback container and the app/worker use the local
  synthetic settings.
- `demo/mvc-v1/manifest.json` and its source files still match their hashes.
- The browser uses a clearly fictional account; the class and assessment are
  visible and the import capability is teacher-scoped.
- No real learner data, credentials, external vendor account, textbook source
  text, or private reviewer material is loaded.
- The presenter can show a visibly labeled work-in-progress message wherever
  trained, field, vendor, security, legal, or savings evidence is unavailable.

## Lead with one coherent story

Use the five-step guide at the top of the current workspace to move between the
existing tools. Each link moves keyboard focus to its section while preserving
the chosen class. It is navigation, not a completed-task badge.

For a six-minute first conversation, say: “Before tomorrow's lesson, which
pupils need another check, and what source supports that decision?” Show the
current q3 group and exact observed/eligible counts, open a source, choose a
learner from that group, run the reviewed check/practice path, and inspect a
source-linked report clause. End with CSV/XLSX readback and the correction/stale
boundary. Counts in the persistent demo can change; read them from the screen,
never recite the original eleven as if it were current.

Keep the error matrix, team handoff, manual inference fallback, worker recovery
and measurement details for the expanded sequence below. The synthetic vendor
receipt is an API/worker evidence artifact, not a currently implemented teacher
vendor dashboard. Show the routed E16 contract output and receipt/hash readback
as an explicitly local technical demonstration. Do not imply the reporting UI
has delivered into a school system.

The architectural review and competitive rationale are in
[the current supervisor review](supervisor-review-20260905.md). No claim of
superior learning outcomes or measured time savings is supported yet.

## Twelve-minute local sequence

| Time | Action | Inspectable local result |
| --- | --- | --- |
| 00:00–01:00 | Log in as the fictional KHTN teacher and choose 8A1 | Server session, class scope, 42-learner roster |
| 01:00–02:30 | Open the canonical result-import panel and preview the invalid CSV | Per-row validation, bounded preview pages for larger files, and no write before correction |
| 02:30–03:30 | Correct the invalid unit, preview again, confirm and replay | New preview version, teacher confirmation, commit/readback, replay counts |
| 03:30–05:00 | Inspect class trends and a source row | Distinct learner counts, missing coverage and source-linked group |
| 05:00–07:00 | Run the candidate → check → administer → review → support → targeted practice → exit path | Persisted state transitions, attendance, teacher outcomes and a separate exit readback |
| 07:00–08:30 | Open a learner profile and source-linked report draft | Scoped history, cautious hypothesis wording and stale-source boundary |
| 08:30–09:30 | Show the export UI and synthetic receiver contract/receipt artifact | Durable job state and loopback receiver only |
| 09:30–10:30 | Show the experimental inference panel and safe manual fallback | Explicit experimental label; no promotion or learner grading claim |
| 10:30–11:15 | Show metrics and recovery artifacts | Content-free telemetry, disposable restore and checksum comparison |
| 11:15–12:00 | State the acceptance boundary | A1–A6 are `UNMET`; show the exact external inputs still required |

Existing same-surface captures support the sequence: import correction and
readback in `evidence/codex-mvc-20260905-implementation-01/import-browser-capture.json`
and `import-browser-followup.json`, instructional transitions in
`evidence/codex-mvc-20260905-implementation-01/instructional-e05-browser.json`,
scope transitions in `evidence/codex-mvc-20260905-implementation-01/scope-e03-rehearsal.json`,
trend/source readback in `evidence/codex-mvc-20260905-implementation-01/trends-e02-rehearsal.json`,
metrics in `evaluation-metrics-capture.json`, and recovery in
`recovery-rehearsal-20260905-final3.json`. These artifacts are synthetic or
local engineering evidence and remain labeled accordingly.

## Recovery during the presentation

If a request fails, preserve the visible error and request ID. Do not retry a
write blindly or reset the database to hide a changed count. For the local
worker, inspect the durable job/receipt state and reconcile before retrying. If
the app process is interrupted, restart the labeled local process, reload the
browser, and re-run the readiness check. A recording or screenshot is a
presentation fallback only; it cannot replace a normal-path API/readback check.

The demo is complete for local synthetic presentation when the readiness check
passes and the presenter can execute the sequence. MVC acceptance remains
blocked until the six mandatory evidence records are independently reviewed and
current for one exact release scope.

## Current verification package

Use `evidence/codex-review-20260905-2022/run.json` for this review's context,
regressions and final routed run. The verifier places each command's fresh
screenshots and structured output in its own artifact directory and fingerprints
source before and after execution. Readiness exceptions now return BLOCKED.
Local migration setup also has a four-database concurrency regression.

A future rerun must use a new ID. The command is intentionally nonzero while
E10/E13–E19 and A1–A6 remain partial or externally blocked; inspect command exit
codes and the exact scoped result rather than treating that as a passing MVC.

## Printable materials from the approved check

After “Duyệt bản nháp sau khi đối chiếu”, the administration dialog offers
“Tải phiếu học sinh” and “Tải đáp án giáo viên”. Download them separately, open
the saved HTML in the browser, and use the browser's Print command. The student
sheet contains questions and response space; the teacher key contains answers
and scoring criteria. Local synthetic files carry an explicit fictional-content
label. Downloading does not record attendance, administration or a learner result.

The endpoint uses the approved check's pinned content/template and current
version. Draft, canceled, changed-version, unauthorized, revoked-content and
stale-source requests cannot produce a new file. The isolated E05 rehearsal now
uses actual browser downloads, parses both files, checks content hashes and
answer separation, inspects print-media layout, and tests stale rejection after
revoking a source. It drops its temporary database afterward.

Fresh evidence for this addition: `evidence/codex-worksheet-20260905-1410/run.json`.
Independent curriculum review and school authorization remain open.
