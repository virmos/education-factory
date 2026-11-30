# Consumer research: Lesson Plan Generator

**Feature Directory**: `specs/002-lesson-plan-generator` · **Date**: 2026-09-09 · **Status**: discovery complete; new consumers planned.

## 1. Mutated / created entity attributes

| Entity field family | New/edit/reset semantics | Storage | Consumers |
|---|---|---|---|
| Identity: tenant,id,owner,class,clone lineage | Server-issued; immutable; clone makes new ID in same class | lesson_plans | C01,C03,C05,C06,C07,C09,C10 |
| Version/title/notes/header | Title and notes edit creates revision; header server resolved then teacher-confirmed; empty notes clears | revision.content; plan.current_revision | C01,C03,C04,C05,C08,C09 |
| Curriculum/concept/packet hash/objectives | Frozen per lesson; different concept requires a new generation request; no cross-version silent substitution | revision + packet registry | C02,C03,C04,C05,C08,C10 |
| Duration/class size/dominant pedagogy | Frozen generation parameters; duration/class size can be edited with full revalidation; class identity cannot | revision.content | C01,C03,C04,C08,C09 |
| Activities/id/order/period/setting/minutes/locks/dependencies | IDs retained within lineage; order/minutes edited; outside-class excluded from in-class clock; full replacement | learning_activities + revision.content | C03,C04,C05,C08,C09 |
| Pedagogy/pattern/stages/scaffold/aids/steps | Swap is complete block replacement; null optional aid requires rationale; text escaped | activity.payload.pedagogy | C03,C04,C05,C08,C09 |
| Logistics/mode/group sizes/roles/equipment/availability/safety/cues/overhead | Explicit equipment unavailability invalidates dependent experiment; sum groups to class size | activity.payload.logistics | C03,C04,C05,C08,C09 |
| Tiers1–3/demand/prompt/hints/evidence/claim refs | Whole collection required; cannot silently default absent Tier3 | activity.payload.tiers | C03,C04,C05,C08,C09 |
| Status/review/checks/reason/actor/time/hash | Transition command; server stamps actor/time; immutable review; new revision loses approval | plans + reviews | C01,C03,C05,C06,C08,C09 |
| Job/attempt/deadline/error/lease/frozen input/provider usage | Server-only; polling reflects durable receipt; errors bounded/no raw content | durable_jobs + lesson_job_inputs/calls | C06,C07 |
| Artifact/format/hash/expiry/revision/review snapshot | Immutable manifest; bytes purged72h; no replacement with newer revision | lesson_export_manifests | C07,C08 |
| Assessment refs/question/rubric/hash | Select at server-authorized picker; clear via next revision; no client-authored snapshot | revision + optional025 links | C04,C08,C09,C10 |

## 2. Consumer surface and interactive control inventory

Every new frontend component below lives in planned `web/lesson-plans.js` (same vanilla JS convention as `web/library.js`) unless specified. New backend reads/writes live in `src/khtn/api/lesson_plans.py` → `application/lesson_plans.py` → `domain/lesson_planner.py`. Existing `web/index.html` provides navigation; existing `main.py` static allowlist must include the new assets.

| Surface ID | Route / view / query | Bound controls | Exact outcome / gap |
|---|---|---|---|
| C01 | `/lesson-plans.html` list; GET /lesson-plans | Class picker, q, concept/status/duration filters, title/updated sort, previous/next | SQL authorized current-revision/shell projection; renamed title search; exact count;25+1 pages; each filter independently asserted; filter change resets page. No post-page filtering. |
| C02 | Generate drawer; GET /lesson-curriculum | Reviewed version/concept picker, source drawer, class size,45/90,dialect pattern, title/notes, Create | Unknown/unreviewed choice rejected even on direct request. Class/concept switch clears dependent form. Existing web/curriculum.js is a student evidence view; do not repurpose its learner selectors. |
| C03 | Draft detail; GET /lesson-plans/{id} and revisions/{revision} | Expand activity/source/tier, validate, submit, clone, archive, revision selector | Same revision/hash in all four-domain cards; 15 in-class +3 outside cards; current/historical and stale labels visible; no arbitrary HTML. |
| C04 | Activity editor inside detail; PUT /lesson-plans/{id}; POST /rebalance | Title/notes, order up/down or drag, pattern selector, duration/lock, period, equipment availability, grouping, tier prompts, clear links, Save | Persist → authoritative GET → reopen; exact5/15/9/9/7; stale409; null/clear handling; computed grouping/equipment values reflected in preview and files. |
| C05 | Review queue/detail; list status=IN_REVIEW; GET/POST /reviews | Reviewer class picker, curriculum/pedagogy/logistics/differentiation/safety checks, reason, approve/reject | Independent lead sees only authorized submitted plans; actor cannot approve own draft; exact hash; audit read same decision, reviewer, timestamp; private draft unrelated owner remains hidden. |
| C06 | Job strip; GET /lesson-jobs/{job_id} | Poll, Cancel, Retry, navigate to plan | Terminal action/current authority; late response discard by session+class+plan+job+request sequence. No lease tokens/raw provider packet exposed. |
| C07 | Export jobs/files; POST /exports; GET /lesson-artifacts/{id} | Format dropdown DOCX/PDF, Export, download | Export uses selected revision; retry preserves frozen input;401/403/409/410 exact; read grants/source checked again. |
| C08 | DOCX/PDF consumers; application/lesson_exports.py → rendering/lesson_plan.py | Selected revision and format; document reader downstream | Four body groups plus annex; each format parsed independently; exact text/IDs/times/units and draft label; pinned fonts raster layout proof. |
| C09 | `/lesson-plans.html?plan_id=…&view=teach`; GET /execution-sheet?revision=N | Start/pause/resume/next, role cards, optional sound, print, collapse hints | Derived from same revision; no clock for outside-class task; safe visual cues, pause on reload, isolation on logout/switch. |
| C10 | Assessment picker and authoring handoff; GET /assessment-choices; POST /assessment-links | Query, choose active question/rubric, open question, clear link | Feature001 capability detected; exact prompt/rubric hash; no same-tenant unowned question disclosure; missing capability409. Planned001 question page integration is a dependency, not present UI. |

All six template categories are covered: discovery/query C01; selection C02/C10; mutation/readback C03/C04; computation C04/C06; artifact C07/C08/C09; supervision/audit C05/C06. No secondary repository was supplied; `server.py`/legacy SQLite and current student heatmap/export CSV/XLSX are discovered but excluded from new lesson writers. Their invariants get adjacent regression checks when shared infrastructure changes.

## 3. Transformation boundaries and data flow

1. Raw authenticated HTTP: UUID/body/query/header types and CSRF; scope from session, not payload. Input normalization NFC/trim happens before canonical hash. Text displayed as text, never executable instructions.
2. Curriculum adapter: source-register IDs → reviewed version, outcomes, claims and explicit complete prerequisites. Source type and completeness checked before choosing any prompt; missing one referenced source rejects the whole request.
3. Transaction: current actor/class/purpose permission → idempotency record → plan shell + immutable job input + durable job + audit receipt. Rollback leaves none. Frozen title is visible in list while generating.
4. Worker: claim real committed job → provider-call receipt → bounded packet outside transaction → provider JSON → strict schema → reference/science/pedagogy/timing validation → independent semantic assessment bound to content/settings hash. Packet-derived metadata replaces model-authored provenance, not vice versa.
5. Publication: fence lease/deadline and current permission/packet status; atomic revision + activity projection + job READY. API detail, list and review queue read same committed state.
6. Review/edit: expected revision/hash → append immutable revision or review → update head/status → reread. No client response-only optimistic state is closure evidence.
7. Export: selected revision → immutable CV5512 projection → sandbox render outside DB → atomic manifest+READY → authorized download → independent DOCX/PDF parse + raster review.
8. Assessment: picker query → question/rubric identity and read grant → server-frozen snapshot in new lesson revision → exact authoring navigation. No scoring event emitted.

## 4. Invariants and negative controls

Scope is tenant AND owner/class grant AND current state. Reviewers can read other authors' IN_REVIEW/APPROVED/ARCHIVED reviewed plans in assigned classes; they cannot browse unrelated private DRAFT/FAILED/GENERATING plans. Owning teacher needs active `lesson_author` to mutate; readers need `read` plus ownership or eligible review access. `lesson_review` is provisioned explicitly; lead/administrator role is an additional requirement, never a blanket bypass. All unknown/unauthorized lesson object IDs give403; authorized missing revision uses403 LESSON_ACCESS_DENIED for missing revisions too, avoiding a second lookup convention in this namespace. Validation runs only after access checks.

Dates are timezone-aware UTC in storage; displays use tenant timezone. Membership valid at exactly starts_at and invalid at ends_at. Packet valid at valid_from and invalid at valid_until. A queued export retains earlier revision, but revocation is effective immediately for future publication/download; historical authorized preview gets stale warning. No future review record authorizes present use.

Query controls need separately unequal source/current values. Test two owners, two tenants, two classes,26 rows, equal title ties, filtered-out first-page rows, escaped `%`/`_`, blank q and invalid sort/limit. Mocked list arrays cannot prove query semantics. Transition races use two HTTP sessions and DB locks, not only an isolated pure function.

Malformed body/header/query/path cases: omitted/null/blank/wrong type, negative/decimal/overflow, unknown enums and extra fields→422 INVALID_REQUEST with field path; oversized body→413. Numeric query strings are parsed with bounds (HTTP query is text); JSON bodies use strict integer types. CSRF403/session401 take precedence. Nonempty untrusted instructions in notes must not modify schema/source/temperature/policy; no raw notes in logs.

## PRE upgrade consumer closure (C11–C14; supersedes manual-first C02)

C01–C10 remain. New default C02 uses concept + Equipment/Room/Pace chips, inherited verified context, instant card and Generate; manual configuration is an explicit compatibility lane. C01 v2 list wraps both v1/v2 content; old v1 list remains v1-only. C03/C04/C05/C08/C09 now display/freeze the selected recommendation, context and why/override/stale status. Reordering one activity does not erase its source advice; a material edit sets TEACHER_MODIFIED with reason and passes hard feasibility again. C10 references are revalidated after PlanB replacement; changing the science objective cannot preserve an incompatible assessment link.

| Surface | Entrypoint and backend | Controls / field mutation | Exact proof |
|---|---|---|---|
| C11 Profile management | `/lesson-plans.html?view=profiles`; GET/PUT `/api/v2/classroom-profiles`; profile resolver + SQL head/revision | Authorized class, room,seat blocks,movement,inventory counts/capabilities,pace/variance/prior knowledge/attention/noise,validity,verify/revoke; admin+classroom_profile_manage | Independent administrator save→teacher first-use defaults; stale revision409; foreign403; no role-only bypass. Class summaries never learner names. |
| C12 Express context + card | POST `/api/v2/pedagogical-recommendations`; `pedagogy_advisor.py` pure prune/score/partition | Concept picker;3chip groups; clear override; current movable default badge; collapsed details; Why drawer | Effective values/provenance round-trip; exactly2reasons; score/factor/prune IDs; material chip change recomputes; late request discarded; no LLM/network source fetch in advice. |
| C13 PlanB and explicit selection | POST `/api/v2/lesson-plans`, `/switch-strategy`; immutable advice consumer | Generate, PlanB, disabled explanation, feasible manual alternative with reason, recompute stale | Profile unchanged; selected fallback hash/materials/grouping→worker→newDRAFT;409 stale; unavailable422; old revision survives failed replacement. |
| C14 Recommendation history | GET `/api/v2/pedagogical-recommendations/{id}` and versioned plan/revision | Open score breakdown/source principles, selected vs original, rejected candidates and context delta | Owner/class scope403; expired card remains historical but cannot generate; plan metadata exported unchanged; current capacity check distinct from historical score. |

Created fields map: classroom_profiles.id/class/head/state→C11,C12; profile_revisions.context/hash/validity/verifier/template provenance→C11,C12,C14; recommendation.profile/policy/packet/annotation hashes,weights/rank/pruned/fallback/created/expiry→C12–C14; plan initial_context/initial_strategy and revision selected metadata→C03–C10,C13,C14; activity binding reason/structure/accountability→C04,C08,C09. Query counts/pickers apply current effective scope/profile, not post-filtered cached rows.

PRE boundary chain: verified school-template/class profile publication→authorized teacher resolution→source annotation→normalized overrides→hard feasibility/grouping→integer scoring→persisted recommendation→UI card→selected primary/fallback→atomic frozen generation job→LLM candidate→same physical/time/grounding validation→revision→review/export/teaching. Tests must traverse administration to teacher first use; fixture-only insertion cannot prove this handoff. Profiling updates during chip requests, after card creation, during generation and before export all have distinct consumer checks.

Clear/reset matrix: omitted overrides inherits; `{}` clears all existing ephemeral overrides when recomputing; null rejects; `pace` clear removes only pace override; room switch resolves a verified alternate layout/profile and invalidates grouping/resource-dependent cards; equipment reductions only affect request context; restoring omitted availability never resurrects a revoked profile. User-entered class size differing from verified seat coverage requires profile correction, not invented seats. Counterfactual PlanB context is explicitly labeled until selected. Profile changes never retroactively rewrite stored recommendation/review/export bytes.
