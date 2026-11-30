# Demonstration guide — teachers, school leaders and technical evaluators

This is an eight-minute fictional-data demonstration, followed by an optional technical inspection. Read actual counts from the screen. The app is a local synthetic build, not an accepted school deployment. No measured learning or teacher-time benefit is claimed.

## Opening: the teacher's question

“Before tomorrow's lesson, who needs another check, and what work supports that decision?”

Open the current MVC app at http://127.0.0.1:8872 as the fictional KHTN teacher. The new briefing leads with the class, distinct pupils needing another check, observed student-question cells and missing observations. Explain that one pupil can appear in multiple skill groups; missing observations are not wrong answers.

Use **Chế độ trình bày** in the top bar for the opening story. It keeps the
briefing and evidence spine in view and temporarily hides operational
measurement; the banner labels the fictional scope. Turn it off when a
technical evaluator wants to inspect session metrics.

## Route through one learner, without changing the claim

| Segment | Show | Why it matters |
| --- | --- | --- |
| 0:00–1:00 | Class briefing and largest current group | The teacher starts with an actionable question, with visible denominators. |
| 1:00–2:00 | “Xem nhóm & bài làm nguồn”, then one source | The original student answer is evidence, not the correct answer or an AI diagnosis. Read the teacher-confirmed interpretation separately, then use “Mở hồ sơ …” to continue with that same learner. |
| 2:00–4:00 | Continue from the source into candidate → exploratory check → review | Explain the hypothesis and teacher review; the system does not auto-grade. Show student sheet and teacher key as separate downloads when useful. Task timing is operational telemetry for a future study, not a savings claim. |
| 4:00–5:00 | Targeted practice and separate exit readback | A proposed activity, an administered check and an observed outcome are distinct states. Use synthetic responses and label them. |
| 5:00–6:30 | Source-linked comment, teacher approval, export/readback | A suggestion does not become an official record without review. CSV/XLSX files are local exports; no school vendor delivery is implied. |
| 6:30–7:30 | Show one correction and the stale-source boundary in a dedicated fixture | Technical evaluators see that changed evidence invalidates derived approval or export rather than silently retaining an old conclusion. Use the routed rehearsal if the current learner has no suitable approved report. |
| 7:30–8:00 | State what the product can demonstrate and what is still unproven | School/vendor access, reviewed curriculum and ML, security/legal approval, effects and savings still require independent evidence. |

## Questions for each audience

Teachers: Can you find the next learner to check? Is the original source legible? Is the proposed check usable? Where do you need to leave the flow or repeat work?

School leaders: Are missing observations visible? Who confirms the interpretation and publication? What evidence would you require before a school evaluation? Do not present local counters as school adoption.

Technical evaluators: Inspect the current source manifest and E02 briefing trace; it exercises overlapping-group denominators, delayed same-scope response rejection, scope transitions and logout clearing. Inspect E05 separate student/key artifacts, E07 parsed CSV/XLSX and E11 restart/restore evidence. Explain that the acceptance verifier keeps incomplete external routes blocked even when local commands succeed.

## Optional failure demonstration

Use disposable fixtures for the 164-row invalid/correct/confirmed-commit/replay path. Show failure before correction, the authoritative commit readback and unchanged control roster. For stale responses, use the captured browser gauntlet that holds an old same-class response, completes a newer request and then releases the old one. The newer data remains displayed.

The teacher-time negative control is also available: 100 abandoned app tasks no longer permit a successful savings criterion. The result preserves their effort and says workflow accounting is incomplete. This is a correctness demonstration, not a teacher study.

## Presenter preflight and stop conditions

Run scripts/demo_readiness.py immediately before presenting. Confirm app and export worker, source/fixture hashes, fictional account and class, and current run evidence. A presenter/recovery owner must be identified for the event; none is assigned by this document. Preserve the user's persistent synthetic database; do not reset it to recover rehearsed counts.

If source readback, scope, approval or export verification fails, stop the affected step and inspect the request or job state. Do not retry a write blindly. A recorded walkthrough can be shown with an explicit recorded label. The current gauntlet report lists unresolved product work; a successful local presentation does not close the whole objective or A1–A6.

## Three-minute technical encore: algorithm observatory

Open **Algorithm Observatory** from the synthetic workspace sidebar. Read the
measurement timestamp; all numbers are recorded local measurements, not live
capacity forecasts.

1. **Retrieval, 45 seconds.** Start with the high-heels question. Point out the
   different lexical, neural and fused rankings; explain why top-one alone is
   not enough. Select “Áp suất trên bề mặt”, read its original passage, confirm
   it, and show the exact cited excerpt. Switch sources to demonstrate that
   confirmation clears. The stock-price question is an explicitly curated
   abstention case. The encoder really ran, but the four queries are not an
   evaluation dataset or a trained scope gate.
2. **Indexing, 45 seconds.** Show the 1k/10k/50k inverted-index comparison and
   exact full-score parity. Open the PostgreSQL query plan: the same scoped
   100k-row table returns the same 20 rows before/after a B-tree. Read the
   current timing ratio, index bytes and build time. Do not turn a local warm
   sequential measurement into a production capacity promise.
3. **Graph, 30 seconds.** Switch prerequisite targets; follow the highlighted
   paths and their textual equivalents. Explain shortest-path traversal and
   cycle exclusion. These edges are curriculum structure, not learner evidence.
4. **CAP, 60 seconds.** Cut the link, write v2 at A, read B under CP: unavailable.
   Switch to AP and read B: v1, visibly stale. Heal and read: v2. The complete
   state transition history is inspectable. This is a bounded educational
   model; no actual server partition has been induced.

Use “Tải lại phép đo” after an explicitly refreshed benchmark. A source-stale or
unavailable report hides measured panels and gives an actionable error, while
the separately labeled CAP simulator remains available.
