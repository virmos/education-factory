# Feature002 implementation context

Date2026-09-09. Source of truth: constitution + this pack + current code. Generated manually because `.specify/scripts/bash/{setup-plan,check-prerequisites,update-agent-context}.sh` are absent. Do not fabricate their successful execution or overwrite repository global rules.

Feature root: `specs/002-lesson-plan-generator`. Objective: four-domain single-concept lesson authoring, immutable human-reviewed revisions, editor, CV5512/teaching projection, durable generation/export, optional001 question linkage.

Current implementation: modular FastAPI/PostgreSQL, teacher/lead/admin session/class membership, durable_jobs120s/max5, migration022 latest. ML30-concept register is unreviewed and lacks edges/templates/assessment. Existing content validator8–12 concepts must remain unchanged. Feature001/023 is proposed only. Shared app errors use nested error{code,message,request_id,fields,retryable}.

Legacy v1 P1=45minutes/5E,5 in-class activities + outside-class application,3tiers each. P2=editing/90minutes/Gagne. Exact class total excludes application homework; separate45-minute periods. P3=DOCX/PDF + teaching clock + pinned001 assessment handoff. Never directly write grades/mastery from lesson operations.

Migration024 base independent of023;025 optional FK linkage needs023. New `lesson_author` and `lesson_review` membership actions explicitly provisioned; lesson object denial403, existing namespaces retain404. All production source/model/institutional approval remains operator/reviewer-owned. Test fixtures are never scientific or legal acceptance.

Run tools/validate_pack.py for artifact checks. Runtime tasks and obligation selectors remain PLANNED. Complete each test before/alongside implementation, then real worker/browser/artifact proof. Preserve pre-existing dirty files and unrelated A1–A6/E21 acceptance states.

PRE extension: P1 gains concept-only v2 recommendation/generation using a provisioned current class profile and Equipment/Room/Pace chips. The six-candidate deterministic policy prunes before scoring35M+30C+20T+15E; Plan B is reranked under degraded resources. Group seats1–60 exactly once; no learner identities. Profiles require administrator plus classroom_profile_manage; teacher overrides are per request. Missing/ambiguous defaults409, recommendation lifetime900s; profile/source changes invalidate consumption, not historical records. PRE flag defaults off and deployment requires verified profiles before enabling. Both5E/Gagne may be recommended in v2 P1; legacy v1 scope stays compatible.

Proposed026 in contracts/pre-schema.sql depends on024, independent of025. V2 curriculum annotations and authoring/activity/export metadata are explicit additional definitions. Use v2 endpoint variants for v2 bodies; v1 endpoints cannot silently serialize v2 plans. Existing saved v1 plans receive no fabricated advice. PlanB after generation creates a new asynchronous revision; failures preserve prior content, success resets review toDRAFT.

55 tasks/95 planned obligations now govern the pack. Run tools/validate_pack.py, tools/validate_pre.py and tools/verify_sql.py --pre for current design evidence. The pure reference oracle is a policy illustration, not the deployed engine; weights, latency targets, science and competitor advantage remain unvalidated in product. Read research.md PRE policy and tasks.md integration dependencies before coding.
