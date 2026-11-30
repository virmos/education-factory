# Customer outcomes, journeys, and fixture contract

**Acceptance scope:** all six capabilities and evidence in [document 08](08-mandatory-mvc-capabilities.md) are mandatory. The synthetic journeys and five-teacher tests here are formative/rehearsal work; they do not replace the trained-model, vendor, production, compliance, effectiveness or measured-savings gates.

## Product promise

“Sau một bài kiểm tra ngắn, tổ KHTN biết nhóm nào cần kiểm tra lại kỹ năng nào, ai sẽ làm việc đó trước tiết tiếp theo, và có thể dùng lại minh chứng đã xác nhận khi viết nhận xét.”

English: after a short assessment, the teaching team can identify an observed class pattern, assign the next check before the next lesson, and reuse confirmed evidence when preparing comments.

This is a proposed value proposition. The repository does not contain customer interviews proving its frequency, urgency, or willingness to pay. The MVC must make these assumptions testable.

## Critical jobs and evidence of value

| Job / audience | Current workaround to investigate | Product action | Visible demo proof | Customer validation |
| --- | --- | --- | --- | --- |
| C1: decide what to revisit before the next lesson / KHTN teacher | Manually scan question results, tally misconceptions, prepare another worksheet | Correct class/concept matrix → source rows → selected group → reviewed check | Exact 11-person group, explicit denominator, one usable sheet | Time a comparable manual task and app task, including input preparation; ask whether the action fits the next real lesson |
| C2: retain a handoff / KHTN and Math teachers | Search chats/notes and ask a colleague what was observed | Assign group check or question; colleague accepts and supplies evidence; requester sees update | Two separate teacher sessions, same assignment, scope-denied control | Colleague identifies requested task, due date, and evidence without verbal explanation |
| C3: avoid acting on a weak explanation / teacher and subject lead | Reteach the entire topic or guess a prerequisite | Reviewed dependency path + support/conflict + discriminating check | Supported, unresolved and dismissed branches; no learner diagnosis | Two teachers explain what the available evidence does and does not establish |
| C4: write a specific, defensible comment / teacher | Search old notes and produce generic text or copy prior comments | Period-scoped claim draft → source drawer → structured edit → approval | Before/after rows, one editable clause, blocked unsupported addition | At least 30% median paired reduction in total comment-preparation time, with quality review and preparation cost included |
| C5: evaluate whether the school should continue / academic lead | Rely on enthusiasm and a polished presentation | Small evaluation report with timing, omissions, review burden, failures, next-step owner | Measured sample size and dates; missing measurements say so | Lead identifies budget owner, data owner, and a bounded next trial with a date |
| C6: deliver a usable vendor record / administrator | Reformat/reconcile spreadsheets and copy records between systems | Profile-based approved snapshot through the named vendor’s supported interface | Actual receipt/readback, selected scope, row reconciliation and failure recovery | School acceptance of the documented vendor capability matrix; example export alone cannot close A3 |

Priority is C1 + C2, with C3 explaining instructional trust and C4 + C6 completing evidence reuse. A beautiful individual “AI insight” card alone does not establish the concept.

## Required surfaces

Use Vietnamese as the primary product language. Technical identifiers belong in a details drawer. For example, display “Cần kiểm tra đổi đơn vị” with the source code available on demand, “Chờ xác nhận” instead of NEEDS_REVIEW, and “Có minh chứng trái chiều” instead of “contradictory positive signal.”

| Surface | Required controls and behavior | Empty/error behavior |
| --- | --- | --- |
| Class workspace | Class, assessment/attempt, period, observed-concept filter; results matrix; due/overdue assignments | No results means zero observed, no pattern claim or prefilled next action |
| Import review | Select supported profile/assessment; upload; per-line errors; fix or replace file; new immutable preview; confirm | Error summary links to rows; commit disabled AND rejected by API until resolved |
| Group detail | Actual member list, distinct learner count, source result per member, explicit snapshot date | Missing or superseded source invalidates proposed group until refreshed/reviewed |
| Team inbox | Assigned teacher, task, due time, selected students, source facts, requested concept, accept/decline and response | Unassigned teacher cannot see the task; no external messages are sent by the app |
| Evidence inbox | Draft/review/quarantine tabs, search, class/student filters, saved text and chosen assertions | A saved item survives close/refresh; quarantined text has a redaction path and never appears downstream |
| Student profile | Real selected student, period, timeline, evidence drawer, independent candidate/check/activity history | Sparse profile stays sparse; no global latest-hypothesis fallback |
| Hypothesis detail | Target, candidate selection, reviewed path with rationale, support, conflicts, missing check, teacher decision | Evidence band is descriptive; contradiction and abstention remain visible |
| Activity detail | Purpose, group or learner, complete student sheet/key, version, owner, planned/administered date, result form | No “improved” default; absent/not reviewed is explicit; invalid or incomplete items cannot be approved |
| Comment queue | Class + period, each learner's coverage, draft/blocked/approved/stale filters, clause editor, source drawer | No evidence gives a workflow notice, not an invented learner comment; no one-click approve-all |
| Export/integration preview | Included/excluded rows, profile/version, validation, destination, delivery status and receipt/readback | Empty/stale selection blocks publication; ambiguous vendor timeout enters reconciliation rather than blind resend |
| Evaluation summary | Actual session metrics, sample counts, baseline linkage, quality findings | No baseline means “not measured”; seeded numbers never appear as achieved savings |

All modals need a visible title, associated accessible label, keyboard focus containment, Escape handling, focus return, and reachable actions at 390 px width and 200% zoom. Pending requests disable only the relevant action. Errors retain form data. Refresh restores selected entity/period through URL parameters or routes; no student content in persistent browser storage.

## Journey A: turn a result sheet into a group action

1. Teacher opens Class 8A1 and the named assessment attempt. The profile describes the input as already teacher-scored; converting a raw score sheet into outcome codes is outside the application and must be included in the baseline if teachers do it manually.
2. Upload the corrupted synthetic result file. Preview shows **164 supplied result rows, 163 valid and one invalid**. Four other expected item observations are absent. Absence is a coverage warning, not a fabricated failure or automatic parse error.
3. Correct the invalid unit string through a row correction/new preview. Show old and corrected values, reason, revision, and source row. Commit remains blocked until all 164 supplied rows validate.
4. Commit once. Observe 164 current results and 164 linked evidence events. Repeating the same request or semantically identical file leaves counts unchanged.
5. Inspect q3 unit conversion: **11 difficulty / 42 observed**, with 42 eligible. Inspect q1 chemistry concept: **3 / 42 observed**. Inspect q4: 38 observed, four not observed. Matrix cells and group membership use the same query contract.
6. Select the 11-person unit group; inspect Minh plus another member's source. Create an **exploratory group check**, set a due lesson/date, and assign the Math teacher.
7. Switch to the assigned teacher's real authenticated test account in the synthetic demonstration tenant. Open the inbox, accept the task, review the original activity, and add an original relevant observation. Switch back and refresh to see the contribution with actor/time.

Acceptance: nothing in this path requires a learner-specific deficit diagnosis. The check explores a class pattern. The handoff is a persisted in-app assignment, not a static colleague portrait or an actual email/chat send.

## Journey B: inspect a learner and select the right next check

1. Open Minh's record from the group. The teacher selects the target concept.
2. Show separately: current unit-conversion difficulty; an independent earlier volume observation; ratio evidence as its own candidate; chemistry-concept understanding only where directly observed. A chemistry equation-reading success does not prove calculation competence.
3. Select one candidate; inspect graph version, edge rationale and evidence. The service says “worth checking” or “corroborated observations,” never a probability or cause.
4. Review and approve the relevant discriminating check. Display the complete student sheet separately from the teacher key.
5. Record administration, each item response and its teacher-entered outcome. Leave unanswered items unreviewed. Teacher chooses supported, unresolved, or dismissed with a reason; the service verifies eligibility and persists the decision.
6. For a supported candidate, choose a relevant practice template and complete a separate follow-up. For unresolved/dismissed, keep or revise the instructional plan; do not show a confirmed-gap badge.
7. Open An next and then a no-evidence learner. Their state must be independent. This is a required presenter action, not merely a hidden test.

Acceptance: a group assignment can be completed without confirming a specific individual gap; targeted practice needs either a supported reviewed candidate or an explicitly labeled teacher-selected exploratory purpose. The purpose and strength of evidence remain distinct.

## Journey C: reuse the evidence without overstating it

1. Select Class 8A1 and a reporting period. Generate a batch with a row-level ready/blocked result.
2. Show Minh's permitted clause about the two comparable checks, An's demonstrated fact or next-step clause, and a sparse learner's “additional evidence required” notice. The app does not force all learners into the same template.
3. Open a source chip. Show exact assertion, teacher wording, observed time, source question/check, reviewer, concept and revision.
4. Change an allowed phrase or remove a clause using the structured editor. Add a next step only from a supported fact and teacher-selected activity. An unsupported score/rank cannot retain the evidence badge or be approved.
5. Approve the exact revision. Modify/supersede one supporting evidence record in a rehearsal branch: its comment becomes stale and export blocks until review.
6. Preview selected approved comments, deliver through the chosen vendor’s supported interface, and inspect actual destination receipt/readback plus the school-shaped file and validation report. Official signature/submission remains a separate authorized action unless expressly within the approved integration contract.

## Synthetic fixture manifest

The following is a **new fixture specification**, not a description of the existing 43-row file. Keep the old fixture as a regression case; name new assets by scenario and version.

| Asset | Required content and independent expected outcome |
| --- | --- |
| `demo/mvc-v1/manifest.json` | Fixture version, fixed school calendar/timezone, scenario clock, checksums, assessment/rubric/content versions, expected query counts, expected learner decisions; no runtime hardcoding to fixture IDs |
| Roster | Existing 84 fictional learners across two classes; a second synthetic tenant with at least two learners for denial tests |
| Users | KHTN teacher, explicitly shared Math teacher, unassigned teacher, academic lead, administrator; two separate browser sessions |
| Assessment | Four questions for 42 enrolled learners: q1 chemistry interpretation; q2 ratios; q3 volume conversion; q4 calculation-step presentation. Each question defines its permissible typed assertions and task family |
| Result file | 164 supplied rows from 168 expected cells. q1, q2, q3 have 42 each; q4 has 38. All outcomes come from the synthetic teacher-scoring fixture |
| Pattern | q3 difficulty group = learners 001–011; q1 difficulty group = 010–012. Intersection = 2; union = 12. Matrix counts are per concept; combined group deduplicates learners |
| Corrupted file | Same 164 rows, one q3 unit vocabulary error for learner 011. Outcome unchanged. Preview 163 valid + 1 error; no result writes before correction |
| Comparison fixtures | Explicit pre/post check attempts with same concept, rubric version, task family and conditions. Include non-comparable, reversed-time, same-event-copy and post-period cases |
| Learner scenarios | Minh: corroborated volume check; An: one weak observation; learner 003: recent conflict; learner 012: chemistry-concept issue, not volume; learner 043: no evidence; another learner: ongoing difficulty without progress |
| Curriculum | 8–12 original/authorized concepts, 10–18 reviewed prerequisite edges, versioned source pointers, separate publication and reviewer records; no fabricated textbook page references |
| Templates | At least three candidate-specific complete checks and three five-minute practice activities, including volume and ratios, with alternate follow-up forms; student/key versions match |
| Comments/export | At least three ready, two insufficient and one stale profile in a dedicated reporting scenario; assert exactly which IDs export. Separate scenario reset avoids relying on timed learner actions |
| Negative cases | Unknown IDs, cross-class/tenant references, malformed headers, duplicate attempt, changed-content retry, declined assignment, missing result, sensitive note, expired/superseded evidence, invalid clause, formula-like spreadsheet text |

Keep base, partially completed, and reporting-ready scenarios separate. A preloaded result is labeled “previously prepared synthetic example”; it is not represented as work just performed. A scenario reset may restore data, but no normal endpoint should fabricate completion evidence.

## Customer research plan

Product owner recruits five teachers across at least two teaching roles, one academic lead, and one administrator. Use adults and fictional data. Do not contact anyone automatically as part of implementation.

Before detailed UI work, obtain a real **blank** source/export template and start the actual vendor-access/interface work in A3. An example profile can unblock development but cannot satisfy MVC vendor acceptance. Observe a manual result-tally and reporting task. Record: source preparation time, time to find a group, intervention preparation, colleague clarification, comment preparation, export reformatting, and error corrections. Ask what must happen before the next lesson, who owns it, and what failure costs the team time.

For the MVC test, counterbalance manual/app task order and use matched synthetic cases; do not run the same learned case twice and call the difference savings. Record active time and total elapsed time separately. Include conversion into required outcome codes and correction overhead. Keep a session identifier and paired task identifier; do not silently discard failed or abandoned attempts.

Formative usability thresholds (final A2/A6 outcome acceptance is specified in document 08):

- Four of five teachers complete import/correction → group assignment, source lookup, and approve/export without facilitator clicks.
- Median active observation capture and individual follow-up entry are each below 30 seconds, measured on at least ten attempts across participants.
- Median paired comment-preparation reduction is at least 30%; report raw paired times, dispersion, errors and quality alongside the percentage. Five teachers provide directional concept evidence, not population-wide proof.
- At least 80% of reviewed drafts are usable with light structured edits; at least 70% of candidate/check cards are useful for the next instructional decision. Publish denominators and disagreements.
- Two curriculum reviewers find no critical mathematical, scientific, wording, or answer-key error in any demo item.
- Academic lead names a practical next trial, responsible owner and decision date. Interest without a next action is weaker evidence than a trial commitment.

Final MVC acceptance also requires the task-specific trained model and prospective instructional-effectiveness study in document 08; neither is optional. If preparing coded inputs costs more than the group/reporting tasks save, prioritize a lower-effort input adapter or simpler capture workflow. If team handoff is rarely needed, reduce it to teacher follow-up tracking. If hypotheses are not useful but evidence reuse is, keep the evidence/class/reporting core and defer graph expansion.
