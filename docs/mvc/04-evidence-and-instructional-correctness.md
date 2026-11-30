# Evidence and instructional correctness

This document defines product behavior, not just implementation suggestions. Acceptance cases here apply to the API, browser rendering, printed content, and downloaded files. A passing helper test cannot substitute for a failing customer surface.

## 1. Import teacher-scored results without inventing meaning

An assessment version declares a set of question criteria. Each criterion declares the allowed outcome vocabulary and the exact concept/direction it represents. The import adapter translates those declared codes; it does not compare a learner answer to a key, infer correctness, fill a missing outcome, or attach every concept in the question to every result.

Example target contract:

```json
{
  "assessment_version": "mvc-chem-01-v1",
  "question_id": "q3",
  "criterion_id": "unit-conversion",
  "task_family": "volume-cm3-to-l-basic-v1",
  "rubric_version": "volume-direct-v1",
  "allowed_units": ["cm3", "cm³", "mL", "L"],
  "outcomes": {
    "MISSED_UNIT_CONVERSION": {
      "concept_id": "MATH.UNIT.VOLUME",
      "direction": "DIFFICULTY",
      "assertion_code": "unit_conversion_not_demonstrated"
    },
    "UNDERSTOOD": {
      "concept_id": "MATH.UNIT.VOLUME",
      "direction": "UNDERSTANDS",
      "assertion_code": "unit_conversion_demonstrated"
    },
    "NEEDS_REVIEW": {
      "concept_id": "MATH.UNIT.VOLUME",
      "direction": "NEUTRAL",
      "assertion_code": "not_yet_reviewed"
    }
  }
}
```

Names above are example stable product codes, not verified official curriculum identifiers. Curriculum reviewer approves actual mapping and nomenclature. In the current implementation, successful q3 answers map to the main chemistry concept while unit errors map to a secondary Math concept; replace that asymmetry with a criterion contract.

Normalize Unicode, BOM, declared number/string fields and recognized unit aliases only. Preserve original recorded answer separately. A wrong but syntactically valid answer such as `250 L` is not an import error when the teacher supplied a difficulty code. A unit outside the vocabulary is a structural error. Do not normalize an answer into a corrected answer.

Required input identity: explicit selected `assessment_attempt_id` plus versioned question and criterion identifiers. A file name/hash is provenance, not logical result identity. New attempt means an actual retest, not a renamed file. Identical content for another authorized attempt is valid new evidence only after that distinct attempt is explicitly selected.

### Preview and commit

States: `PREVIEW_INVALID → PREVIEW_VALID → COMMITTED`; a correction creates a new preview revision, invalidating the old commit token. Preview can expire or be cancelled. Invalid previews remain inspectable without altering official result/evidence tables.

Use these independent counts:

```text
supplied_rows = valid_rows + invalid_rows
expected_cells = supplied_unique_cells + missing_cells       # supported fixture without duplicates
commit_allowed = invalid_rows == 0 AND no_identity_conflicts AND mappings_current
committed_new + replayed_existing = valid_rows                # success with exact identity replay
```

Duplicates are validation errors; do not hide them inside the second equality. Conflicting existing logical results require correction mode, not ordinary commit. The whole valid preview is one transaction. Failure injected after result N rolls back results, evidence, audit success, current pointers, and idempotency response together.

Missing result cells are coverage warnings unless the selected school profile explicitly requires completeness. A missing cell is not a result with `DIFFICULTY`. Header errors and row errors use the same `issues[]` shape so the browser cannot crash on an absent property.

Commit returns a reconciliation report including supplied, valid, invalid, missing, newly written, replayed, per-concept observations, preview/source/profile hashes and actor. An explicit correction supersedes old evidence and marks dependent hypotheses/comments/exports stale in the same transaction. No silent “rollback” of already reviewed downstream work.

## 2. Class patterns must count the thing they claim

Canonical result selection is `current approved revision of each logical result within requested class, assessment attempt and period`. An approved `NEEDS_REVIEW` import fact means the supplied result is unreviewed; it does not count as demonstrated understanding or difficulty.

For each concept:

- `eligible_learners`: enrolled learners expected to have the selected question/criterion at the assessment time.
- `observed_learners`: distinct eligible learners with at least one qualifying reviewed observation in scope.
- `difficulty_learners`: distinct observed learners with a teacher-supplied difficulty assertion in scope.
- `missing_learners`: eligible learners with no qualifying observation for that concept. Display unreviewed/neutral separately if present.
- `result_count`: number of qualifying item-criterion records; never label this “students.”

Label “11/42 observed; 42 eligible” for the unit fixture. If one concept spans several items, preserve the item grid and show mixed evidence rather than forcing a binary student mastery label. Multiple concepts overlap: do not add their counts to infer the number of affected learners. The specified union of unit and chemistry groups is 12 distinct learners, not 14.

Compute the headline, matrix, drill-down and group selection from one domain projection and stable query fingerprint. The fingerprint includes class, attempt IDs, concept filters, evidence/result revision set and policy version. Render the axis from actual scale. Sorting group lists uses seat/name/ID, not risk rank.

Source correction makes an unapproved group proposal stale. Approved/administered group membership is an immutable snapshot: display the changed evidence and let the teacher create a revised assignment, preserving who actually received the activity. Do not quietly remove a learner from historical administration.

## 3. Evidence payload and review

Store observation text and teacher-reviewed typed assertions separately. A typed assertion expresses only the narrow, observable claim the teacher selected. Example:

```json
{
  "evidence_id": "event-uuid",
  "revision_id": "revision-uuid",
  "student_id": "student-uuid",
  "source_event_id": "attempt:item:criterion",
  "source_kind": "TEACHER_REVIEWED_CHECK",
  "observed_at": "2026-09-03T02:00:00Z",
  "approved_at": "2026-09-03T02:03:00Z",
  "status": "APPROVED",
  "assertions": [{
    "id": "assertion-uuid",
    "concept_id": "MATH.UNIT.VOLUME",
    "direction": "DIFFICULTY",
    "assertion_code": "unit_conversion_not_demonstrated",
    "task_family": "volume-cm3-to-l-basic-v1",
    "rubric_version": "volume-direct-v1",
    "conditions": "independent-no-aid",
    "teacher_confirmed": true
  }]
}
```

`observed_at` is when the learning event happened, not import time. `captured_at`, `approved_at` and audit transaction time are separate. For multi-criterion observations, direction belongs to each assertion; a global direction cannot reliably represent mixed understanding.

Review lifecycle:

| From | Command | Preconditions | To / side effect |
| --- | --- | --- | --- |
| New | Save | Valid student, text and time | NEEDS_REVIEW, or QUARANTINED if content is flagged |
| NEEDS_REVIEW | Edit draft | Author/reviewer scope and expected version | New draft revision; no downstream use |
| QUARANTINED | Redact and recheck | Original visible only to authorized reviewer; replacement text supplied | NEEDS_REVIEW if allowed; never automatically approved |
| NEEDS_REVIEW | Approve | Explicit reviewed assertions, published concept mapping, authorized reviewer | APPROVED immutable payload and source links |
| APPROVED | Correct | Replacement content/assertions + reason; complete approval for replacement | Old revision SUPERSEDED; current pointer moves; dependent outputs STALE |
| Draft/review | Discard | Authorized action | DISCARDED, retained as policy permits; not downstream evidence |
| Current evidence | Revoke/delete | Authorized request and recorded scope | Unavailable for new output; dependents stale/revoked; content erasure per policy |

Quarantine checks run on every free-text ingress, including result notes, handoff comments, activity edits, hypothesis decision notes and final comment controls. A substring list is only a heuristic; do not claim comprehensive sensitive-data detection. Keep development/public-demo inputs synthetic; authorized study inputs are restricted to the approved cohort/purpose under A5. Use narrow controls where possible and test a reviewed adversarial set. Excluded content must not enter model requests, general audit details, metrics or exports. Avoid logging the original flagged phrase; record a category code.

## 4. Hypotheses are ranked questions, not causal diagnoses

Build a published graph snapshot with directed `prerequisite → dependent` edges, rationale, provenance/license pointer, reviewer and version. Reject cycles at publication; also use visited-path protection and max depth 3 at runtime. Only nodes AND edges published in the selected snapshot can participate. Preserve path edge IDs and versions, not just titles. Reviewers decide whether a relationship is a general prerequisite or only relevant to a particular task context.

Runtime algorithm:

1. Teacher selects a target. Retrieve relevant current assertions for this learner only, inside a configured lookback (MVC default 60 days, shown in the details and editable through a versioned policy).
2. Enumerate published prerequisite candidates within three edges. Attach matching concept-specific assertions with source-event identity, task family, observed time and direction.
3. Deduplicate correlated evidence: reimports, quoted notes and verification copies of the same task do not count as independent corroboration. Use `source_event_id` and an explicit teacher-reviewed relationship for quoted observations; when unknown, count conservatively.
4. Partition evidence into direct difficulty, corroboration, positive conflicts and excluded/stale. No evidence on a node is absence, not evidence of a gap.
5. Assign an **evidence band**, not a calibrated confidence probability:
   - `INSUFFICIENT`: no direct current reviewed difficulty on that candidate. A positive-only case is not a deficit candidate.
   - `PRELIMINARY`: one independent direct difficulty event; offer a concept to check.
   - `CORROBORATED`: at least two independent events, including direct candidate evidence, in different task instances; no unresolved comparable positive conflict at or after the most recent negative observation.
   - `CONFLICTED`: relevant comparable positive and negative evidence cannot be reconciled by order/context; show both and request a discriminating check.
6. Order eligible candidates with a deterministic tuple: appropriate evidence band, number of independent direct observations (capped to prevent volume dominating), most recent relevant observation, path length, stable concept code. Display each reason; band never measures the probability of a child's deficit.
7. Render facts only: number/dates of observations, node/path rationale, current conflicts and a reviewed proposed check. A generated summary does not change a teacher decision.

A recent positive event may make an earlier concern outdated; a later negative event may reopen it. When task conditions are different or unknown, label mixed/incomparable evidence and abstain from resolving it automatically. Both teacher reviewers must approve the rule on fixtures before publication. Never use source **kind** count alone as independence.

Teacher can select a different eligible candidate, dismiss with reason, or retain preliminary status. `SUPPORTED` is allowed only with a reviewed matching verification attempt and an explicit teacher decision; it means this check supports this instructional focus, not a permanent mastery/deficit label. A new graph/evidence version produces a new run, not a silent rewrite of history.

## 5. Checks and practice content must be usable

Each template includes intended concept, discriminating purpose, prerequisite constraints, complete prompts/context, accepted-answer explanation, criterion rubric, safe parameter domain, alternate forms, estimated time, content version, source/rights status and two reviewer records. One reviewer should cover the relevant subject and one check mathematical/scientific and Vietnamese-language clarity. Reviewer identities in seed data must be labeled fictional unless actual review occurred.

Original illustration for a volume-focused check, **pending actual curriculum review**:

| Item | Student prompt | Teacher key / what it distinguishes |
| --- | --- | --- |
| V1 | “Một chai có 250 cm³ dung dịch. Viết thể tích theo lít. Cho biết 1 L = 1000 cm³.” | 0.25 L. Basic volume conversion with the conversion factor provided |
| R1 | “Một mẫu dùng 2 phần A và 3 phần B. Khi dùng 4 phần A, cần mấy phần B để giữ nguyên tỉ lệ?” | 6 parts B. Proportional reasoning separated from chemistry facts |
| C1 | “Cho 2H₂ + O₂ → 2H₂O. Theo hệ số phương trình, 2 mol H₂ phản ứng vừa đủ với bao nhiêu mol O₂?” | 1 mol O₂. Interpreting supplied stoichiometric coefficients; no gas-volume assumptions |

Do not assume these three results prove the same skill. Store one reviewed criterion per item, then let the teacher interpret the distinguishing pattern. This is content-key validation, not automatic marking of the learner's response. Avoid gas-volume problems without explicit temperature/pressure/molar-volume assumptions.

A practice sheet needs actual teaching structure: a short worked example, two guided items, and one independent check that fits five minutes. For volume practice: explain dividing cm³ by 1000, show one worked conversion, two new values, then a separate alternate-form exit item. Use exact decimal/rational arithmetic for template keys, unit dimensional checks, and exhaustive validation over the small supported parameter set. Reject parameter combinations that produce unintended complexity or ambiguous answers.

A ratio-focused candidate receives ratio practice, not the same volume sheet with a changed heading. A chemistry-concept candidate receives an appropriate original interpretation activity. An unsupported candidate has no ready practice template and should offer manual teacher planning with a clear limitation.

Store canonical content data and render it into both UI and print. Teacher edits create a new draft content version and revalidate keys/parameters. Arbitrary edits to scientific content require qualified review; the MVC can offer only safe parameter/wording controls instead. Student print excludes the key; teacher print includes it. Both carry the same template/revision ID, and the student sheet fits one A4 page at the supported font size.

## 6. Workflow states and teacher result entry

| Resource | Legal transition | Required facts and atomic side effects |
| --- | --- | --- |
| Assignment | OPEN → ACCEPTED or DECLINED | Named assignee, scope, explicit decision; decline reason; audit |
| Assignment | ACCEPTED → COMPLETED or CANCELLED | Matching check/contribution refs or cancellation reason; requester sees update |
| Check | DRAFT → APPROVED | Complete current content hash, reviewer and time |
| Check | APPROVED → ADMINISTERED | Actual administration time, learner/member snapshot and teacher confirmation |
| Check | ADMINISTERED → REVIEWED | Required item reviews complete or explicit not-observed statuses; no auto-selected outcome; result evidence created once |
| Candidate | NEEDS_REVIEW/PROVISIONAL → SUPPORTED, UNRESOLVED or DISMISSED | Explicit teacher decision referencing current reviewed matching check; SUPPORTED unavailable if required discriminating items are not reviewed |
| Practice | DRAFT → APPROVED → ADMINISTERED → CLOSED | Approved content, actual delivery, per-learner exit review; state/version and idempotency on every command |
| Any uncompleted attempt | → CANCELLED | Authorized reason; no evidence fabrication; completed attempts corrected through revisions |

Evidence bands (such as PRELIMINARY or CONFLICTED) describe input strength; lifecycle states (such as PROVISIONAL or SUPPORTED) record teacher workflow. Store them in separate fields. The MVC treats reviewed check results and the teacher's candidate interpretation as separate commands. A combined UI submit may send both atomically only when both decisions are explicitly present. A generic “SUPPORTED” click without item evidence is insufficient.

Purpose values:

- `EXPLORATORY_GROUP_CHECK`: teacher-selected class pattern; no individual verified gap required.
- `EXPLORATORY_PRACTICE`: teacher-selected instructional focus, visibly provisional.
- `TARGETED_PRACTICE`: requires a supported, current learner/candidate check.

Group administration records who attended. Learner-level result states include `REVIEWED`, `NOT_OBSERVED`, `ABSENT`, and `PENDING`; distinguish these from performance outcomes. A group may be completed administratively with explicit missing results, but cannot claim every member improved. One learner's result never closes another learner's attempt. Double submit/retry returns the same evidence IDs.

Replace the current `IMPROVED` outcome shortcut with teacher-entered item criteria such as `DEMONSTRATED`, `NOT_YET_DEMONSTRATED`, and `NOT_OBSERVED`, plus conditions/assistance. Progress is a separately validated comparison of observations; it is not created automatically by clicking an exit-ticket button.

## 7. Compile evidence into claims and clauses

Do not promise that arbitrary Vietnamese prose can be deterministically checked for entailment from a few concept tags. Constrain the claim language and rendering surface so correctness is testable.

```json
{
  "claim_id": "claim-uuid",
  "predicate": "improved",
  "student_id": "student-uuid",
  "concept_id": "MATH.UNIT.VOLUME",
  "before": {"assertion_id": "a-before", "revision_id": "r-before"},
  "after": {"assertion_id": "a-after", "revision_id": "r-after"},
  "comparison_policy": "same-rubric-family-conditions-v1",
  "render_template": "observed-change-two-checks-vi-v1"
}
```

Allowed predicates and rules:

| Predicate | Required evidence | Forbidden broadening |
| --- | --- | --- |
| `demonstrated` | Current approved assertion for the exact concept/criterion with UNDERSTANDS, observed in reporting period | Stable mastery, all-topic understanding, score, ranking, or future prediction |
| `needs-practice` | Current approved DIFFICULTY assertion for that exact observable skill, with contradiction/recency policy applied; teacher selects the proposed next step | “Needs clearer calculation steps” unless an explicit step-presentation criterion supports it; causal diagnosis |
| `improved` | Two distinct independent current assertions; same learner/concept, compatible task family and same rubric/conditions or an explicitly reviewed equivalence; before DIFFICULTY, after UNDERSTANDS; strictly ordered observed times, both in period | Assuming all notes/checks are comparable, claiming intervention causality, generalizing to an unobserved second concept |

Clause validation sequence:

1. Reject unknown predicates, fields, references and template identifiers.
2. Check actor, tenant, learner and current approved revision for **every** reference.
3. Match every referenced assertion individually to concept, criterion, direction and role. No set union across unrelated concepts.
4. Apply period, event order, independence, rubric/task/conditions and conflict rules.
5. Compile a canonical clause through a reviewed template. Compare rendered output/hash to that canonical result; an attached evidence chip cannot validate different text.
6. For any edit, rebuild claims and clauses, rerun validation, increment revision, and clear approval.
7. At approval and export, repeat validation against current evidence and save the exact hashes/versions. Stale inputs block completion.

Example permitted wording: “Ở lần kiểm tra ngày 03/09, em chưa đổi đúng đơn vị thể tích; ở lần kiểm tra cùng dạng ngày 05/09, em đã thực hiện được.” Use this only when the fixture supplies comparable tasks and actual reviewed criteria. A more compact reviewed template may be offered, but it must retain the same narrow meaning.

For difficulty alone, render only the difficulty/teacher-selected next step. For positive-only evidence, render only the demonstrated fact. For incomparable before/after, show separate observed facts or a blocked-progress reason. For no evidence, show a workflow notice outside the learner-comment field. Never start all “sufficient” drafts with a fixed progress sentence.

Structured editor allows selecting a fact, choosing reviewed wording variants, removing a clause, and choosing a supported next-step template. It does not accept arbitrary final prose as grounded. If free text is later supported, keep it clearly unverified and outside the MVC export guarantee until a real verification design exists.

## 8. Mandatory trained-model boundary

Implement A1 in [document 08](08-mandatory-mvc-capabilities.md): train, evaluate and deploy a Vietnamese observation-to-concept relevance model in the normal teacher capture/review path. Record actual checkpoint, dataset/split, training, model/schema and inference-run provenance. A pass-through gateway or an unadapted API call does not satisfy this requirement.

The trained model ranks published concept candidates for an observation; the teacher confirms the mapping. It cannot create authoritative evidence, determine learner correctness, invent a concept/score/trait, change scope, or approve a record. Keep the deterministic predicate validator and canonical clause renderer above. They preserve meaning independently of model quality.

Persist a suggestion run with actor/scope, approved processing purpose, model/checkpoint version, content snapshot, candidate IDs/scores, abstention, latency and teacher selection/edit feedback; exclude unnecessary learner text from logs. Invalid, timed-out or unavailable inference falls back visibly to manual/deterministic suggestions. Fallback is mandatory failure handling, but a fallback-only rehearsal cannot close trained-model acceptance. Additional free-form generative wording remains optional and must not weaken the same claim rules.

## 9. Export is a protected snapshot of approved meaning

Profile fields: profile ID/version, worksheet/title, exact column names/order, required identifier/class/period semantics, maximum lengths, newline rule, Unicode/encoding policy, filename convention, blank-row rule, formula policy and required provenance columns. The example profile is a development fixture. Final MVC requires the school-selected profile and actual authorized vendor receipt/readback under A3; a local administrator dry-run alone does not close vendor integration.

Select only requested learners with current approved comment revisions in the chosen class and period. If a newer unapproved revision exists, report “review pending” and exclude that learner by default; do not silently substitute an older approved comment. A school profile demanding one row per learner may include an empty comment only if explicitly configured and visibly counted. Neutral lack-of-evidence prose is not a completed comment.

Create one immutable export manifest with included revisions, exclusion reasons, evidence fingerprints, profile version, actor and content hash. CSV and XLSX use the same row projection. Revalidate authorization, evidence availability and manifest status at download. Already downloaded files cannot be recalled; record stale/revoked status and show the school that a replacement export is required.

Use UTF-8 BOM when required by the chosen CSV profile; preserve Vietnamese diacritics and leading-zero external IDs. Write XLSX identifiers/text as string cells. CSV quoting alone does not prevent spreadsheet formula interpretation: reject or apply the profile's explicit text-preserving policy for leading formula/control characters, then validate with a spreadsheet reader. Do not silently mutate official identifiers. [OWASP CSV injection guidance](https://owasp.org/www-community/attacks/CSV_Injection).

Validation report must contain actual checks and row-level errors, not a static checkmark: included/excluded counts, ID uniqueness and scope, approved/stale status, final content hash, column order, length/newline/encoding, cell types and output checksums. Parse both exported formats independently and compare exact normalized rows to the manifest.
