# Data model and PostgreSQL design

**Status**: Implementation design, not an applied migration. Base target: `src/khtn/persistence/migrations/024_lesson_plan_generator.sql`; optional feature001 link constraints in025. Runtime is currently through022;023 is planned by001. Existing migrations/checksums must not be rewritten. PostgreSQL syntax uses existing UUID tenant/user/class keys and `forbid_evidence_rewrite()`.

## Aggregate and entity schemas

```text
lesson_curriculum_packets (shared operator-owned; reviewed + versioned)
    +-- lesson_curriculum_concepts (explicit graph and claim packet)
             ^
             | pinned version/concept
users/classes -- lesson_plans -- lesson_plan_revisions -- learning_activities
                      |                 |                  +-- pedagogy JSONB
                      |                 |                  +-- logistics JSONB
                      |                 |                  +-- tiers JSONB
                      |                 +-- lesson_plan_reviews
                      |                 +-- lesson_assessment_links (025)
                      +-- lesson_job_inputs -- durable_jobs -- lesson_provider_calls
                      +-- lesson_export_manifests (revision/hash + file bytes)
```

| Entity | Canonical fields / representation | Constraints and consumer |
|---|---|---|
| LessonPlan | tenant/id/class/owner; current_revision; status; clone parent+revision; created/updated | A generated shell has null current_revision until atomic first publication. Creator/class never change. All normal content reads join current immutable revision. |
| LessonPlanRevision | tenant/plan/revision; curriculum_version/concept; content JSONB; content_sha256; created_by/time | PlanContent schema in authoring contract; contains full activities for transport. Child learning_activities is a transactional projection, never an independent writer. Historical review history is separate. |
| LearningActivity | tenant/plan/revision/id/order/setting/period/minutes/locked; payload JSONB | Activity schema; unique order and ID per revision; outside-class period null. JSONB includes content, expected product, objectives, refs, dependencies, pedagogy/logistics/tiers. SQL columns equal payload. |
| PedagogicalBlock | pattern, stages, scaffold, rationale, steps, cognitive_load, optional dual_coding/worked_example/retrieval, omission_rationale | Embedded in activity, no global mutable pattern reference. A pattern version is frozen in job inputs; output contains resolved steps. |
| LogisticsBlock | mode, group_sizes, roles, equipment, setup/transition/cleanup, visual/audible cues, safety | Embedded; sum groups equals class size for in-class tasks; resource quantities multiplied by group count only for PER_GROUP. Outside-class SOLO records one learner, not class group allocation. |
| DifferentiationTier | tier1/2/3, demand, prompt,hints,expected_evidence,claim_ids | Exactly one of each; Tier1 ≥1 hint; Tier3 requires reviewer/verifier evidence of extension. No student assignment/classification field. |
| LessonPlanReview | immutable id/revision/hash/reviewer/decision/reason/checks/time | Reviewer not author; active scoped lesson_review membership and role lead/administrator; approval all five true. Rejection reason nonblank. |
| LessonCurriculumPacket | immutable version/hash + reviewed concepts/edges/claims/outcomes, status/validity, reviewer records | Public curriculum only; no school/private uploads. Runtime read-only. Revocation mutable by operator; no in-place content replacement. |
| LessonJobInput | job→plan; base_revision; frozen_input; deadline/expiry | Frozen generation or export request + canonical packet/policy/provider/template snapshots; unique job. Server owns lineage and actor. |
| LessonProviderCall | job/call_no/lease; dispatch fields; state; usage | Receipts survive refused/invalid output; terminal immutable; unknown tokens nullable. No source content in metrics/logs. |
| LessonExportManifest | id/job/plan/revision/hash/review snapshot/format/bytes/hash/expiry | One per job. Renderer returns bytes to atomic publication; download requires current authority and unrevoked content. |

JSON Schema checks structure; semantic validators check reference closure, group equations, scientific claim identity, stage coverage, precedence and time totals. PostgreSQL enforces identity, RLS, projection integrity and exact period totals with a deferred trigger. No claim that a JSONB type check validates scientific truth.

## Base migration024 DDL

The following is the proposed base DDL. The file `contracts/schema.sql` contains this extract so it can be parsed/rehearsed independently. It is intentionally not installed into the runtime migrations during specification authoring.

<!-- schema-ddl:start -->

```sql
-- Proposed migration024; requires existing migrations001-022, not planned023.
CREATE TABLE lesson_curriculum_packets (
 version text PRIMARY KEY, sha256 text NOT NULL CHECK(sha256 ~ '^[a-f0-9]{64}$'),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 status text NOT NULL CHECK(status IN ('INTERNAL_DRAFT','PUBLISHED','REVOKED')),
 reviewer_records jsonb NOT NULL CHECK(jsonb_typeof(reviewer_records)='array'),
 valid_from timestamptz NOT NULL, valid_until timestamptz NOT NULL,
 CHECK(valid_until>valid_from)
);
CREATE TABLE lesson_curriculum_concepts (
 version text NOT NULL REFERENCES lesson_curriculum_packets(version), concept_id text NOT NULL,
 title text NOT NULL, packet jsonb NOT NULL CHECK(jsonb_typeof(packet)='object'),
 PRIMARY KEY(version,concept_id)
);
GRANT SELECT ON lesson_curriculum_packets,lesson_curriculum_concepts TO khtn_runtime;
CREATE TABLE lesson_plans (
 tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL,
 class_id uuid NOT NULL, owner_id uuid NOT NULL,
 status text NOT NULL CHECK(status IN ('GENERATING','DRAFT','IN_REVIEW','APPROVED','ARCHIVED','FAILED')),
 current_revision integer CHECK(current_revision>=1),
 cloned_from_id uuid, cloned_from_revision integer,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,owner_id) REFERENCES users(tenant_id,id),
 CHECK((cloned_from_id IS NULL)=(cloned_from_revision IS NULL)),
 CHECK(status IN ('GENERATING','FAILED','ARCHIVED') OR current_revision IS NOT NULL)
);
CREATE TABLE lesson_plan_revisions (
 tenant_id uuid NOT NULL, plan_id uuid NOT NULL, revision integer NOT NULL CHECK(revision>=1),
 curriculum_version text NOT NULL, concept_id text NOT NULL,
 content jsonb NOT NULL CHECK(jsonb_typeof(content)='object'),
 content_sha256 text NOT NULL CHECK(content_sha256 ~ '^[a-f0-9]{64}$'),
 created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,plan_id,revision),
 FOREIGN KEY(tenant_id,plan_id) REFERENCES lesson_plans(tenant_id,id),
 FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id),
 FOREIGN KEY(curriculum_version,concept_id) REFERENCES lesson_curriculum_concepts(version,concept_id),
 CHECK(content->>'curriculum_version'=curriculum_version),
 CHECK(content->>'concept_id'=concept_id),
 CHECK(jsonb_typeof(content->'activities')='array'),
 CHECK((content->>'duration_minutes')::integer IN (45,90))
);
ALTER TABLE lesson_plans ADD FOREIGN KEY(tenant_id,id,current_revision)
 REFERENCES lesson_plan_revisions(tenant_id,plan_id,revision) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE lesson_plans ADD FOREIGN KEY(tenant_id,cloned_from_id,cloned_from_revision)
 REFERENCES lesson_plan_revisions(tenant_id,plan_id,revision);
CREATE TABLE learning_activities (
 tenant_id uuid NOT NULL, plan_id uuid NOT NULL, revision integer NOT NULL, id uuid NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 18),
 setting text NOT NULL CHECK(setting IN ('IN_CLASS','OUTSIDE_CLASS')),
 period integer, duration_minutes integer NOT NULL CHECK(duration_minutes BETWEEN 1 AND 45),
 duration_locked boolean NOT NULL, payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 PRIMARY KEY(tenant_id,plan_id,revision,id), UNIQUE(tenant_id,plan_id,revision,ordinal),
 FOREIGN KEY(tenant_id,plan_id,revision) REFERENCES lesson_plan_revisions(tenant_id,plan_id,revision),
 CHECK((setting='IN_CLASS' AND period IN (1,2)) OR (setting='OUTSIDE_CLASS' AND period IS NULL)),
 CHECK((payload->>'id')::uuid=id AND (payload->>'order')::integer=ordinal),
 CHECK(payload->>'setting'=setting AND (payload->>'duration_minutes')::integer=duration_minutes),
 CHECK((payload->>'duration_locked')::boolean=duration_locked),
 CHECK((payload->>'period')::integer IS NOT DISTINCT FROM period),
 CHECK(jsonb_typeof(payload->'pedagogy')='object' AND jsonb_typeof(payload->'logistics')='object'),
 CHECK(jsonb_array_length(payload->'tiers')=3)
);
CREATE TABLE lesson_plan_reviews (
 tenant_id uuid NOT NULL, id uuid NOT NULL, plan_id uuid NOT NULL, revision integer NOT NULL,
 reviewer_id uuid NOT NULL, decision text NOT NULL CHECK(decision IN ('APPROVE','REJECT')),
 content_sha256 text NOT NULL CHECK(content_sha256 ~ '^[a-f0-9]{64}$'), reason text NOT NULL,
 checks jsonb NOT NULL CHECK(jsonb_typeof(checks)='object'), created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,plan_id,revision),
 FOREIGN KEY(tenant_id,plan_id,revision) REFERENCES lesson_plan_revisions(tenant_id,plan_id,revision),
 FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id),
 CHECK(decision!='REJECT' OR length(btrim(reason))>0),
 CHECK(decision!='APPROVE' OR checks='{"curriculum":true,"pedagogy":true,"logistics":true,"differentiation":true,"safety":true}'::jsonb)
);
ALTER TABLE durable_jobs DROP CONSTRAINT durable_jobs_kind_check;
ALTER TABLE durable_jobs ADD CONSTRAINT durable_jobs_kind_check
 CHECK(kind IN ('EXPORT','LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP','LESSON_GENERATE','LESSON_EXPORT'));
CREATE TABLE lesson_job_inputs (
 tenant_id uuid NOT NULL, job_id uuid NOT NULL, plan_id uuid NOT NULL, base_revision integer,
 frozen_input jsonb NOT NULL CHECK(jsonb_typeof(frozen_input)='object'),
 input_sha256 text NOT NULL CHECK(input_sha256 ~ '^[a-f0-9]{64}$'),
 deadline_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,job_id),
 FOREIGN KEY(tenant_id,job_id) REFERENCES durable_jobs(tenant_id,id),
 FOREIGN KEY(tenant_id,plan_id) REFERENCES lesson_plans(tenant_id,id),
 FOREIGN KEY(tenant_id,plan_id,base_revision) REFERENCES lesson_plan_revisions(tenant_id,plan_id,revision),
 CHECK(expires_at>deadline_at)
);
CREATE TABLE lesson_provider_calls (
 tenant_id uuid NOT NULL, job_id uuid NOT NULL, call_no integer NOT NULL CHECK(call_no BETWEEN 1 AND 10),
 lease_token uuid NOT NULL, operation text NOT NULL CHECK(operation IN ('GENERATE','VERIFY')),
 model text NOT NULL, temperature numeric NOT NULL CHECK(temperature=0.0),
 request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[a-f0-9]{64}$'),
 state text NOT NULL CHECK(state IN ('DISPATCHED','SUCCEEDED','REFUSED','FAILED','UNKNOWN')),
 input_tokens bigint CHECK(input_tokens>=0), output_tokens bigint CHECK(output_tokens>=0),
 error_code text, started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
 PRIMARY KEY(tenant_id,job_id,call_no),
 FOREIGN KEY(tenant_id,job_id) REFERENCES lesson_job_inputs(tenant_id,job_id),
 CHECK((state='DISPATCHED')=(finished_at IS NULL))
);
CREATE TABLE lesson_export_manifests (
 tenant_id uuid NOT NULL, id uuid NOT NULL, job_id uuid NOT NULL, plan_id uuid NOT NULL, revision integer NOT NULL,
 format text NOT NULL CHECK(format IN ('DOCX','PDF')), projection jsonb NOT NULL,
 content_sha256 text NOT NULL CHECK(content_sha256 ~ '^[a-f0-9]{64}$'),
 artifact_sha256 text NOT NULL CHECK(artifact_sha256 ~ '^[a-f0-9]{64}$'),
 bytes bytea, created_at timestamptz NOT NULL DEFAULT now(), expires_at timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,job_id),
 FOREIGN KEY(tenant_id,job_id) REFERENCES lesson_job_inputs(tenant_id,job_id),
 FOREIGN KEY(tenant_id,plan_id,revision) REFERENCES lesson_plan_revisions(tenant_id,plan_id,revision),
 CHECK(expires_at>created_at)
);
CREATE TABLE lesson_admission (
 tenant_id uuid PRIMARY KEY REFERENCES tenants(id),
 external_enabled boolean NOT NULL DEFAULT false,
 max_pending integer NOT NULL DEFAULT 10 CHECK(max_pending BETWEEN 1 AND 100),
 max_running integer NOT NULL DEFAULT 2 CHECK(max_running BETWEEN 1 AND 10),
 daily_calls integer NOT NULL DEFAULT 100 CHECK(daily_calls BETWEEN 1 AND 10000),
 policy_version text NOT NULL
);
GRANT SELECT ON lesson_admission TO khtn_runtime;
CREATE INDEX lesson_plan_list ON lesson_plans(tenant_id,class_id,owner_id,status,updated_at DESC,id);
CREATE INDEX lesson_revision_concept ON lesson_plan_revisions(tenant_id,concept_id,plan_id,revision);
CREATE INDEX lesson_revision_title ON lesson_plan_revisions(tenant_id,lower(content->>'title'),plan_id,revision);
CREATE INDEX lesson_jobs_due ON lesson_job_inputs(tenant_id,deadline_at);
CREATE INDEX lesson_artifacts_expiry ON lesson_export_manifests(tenant_id,expires_at);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['lesson_plans','lesson_plan_revisions','learning_activities','lesson_plan_reviews',
 'lesson_job_inputs','lesson_provider_calls','lesson_export_manifests','lesson_admission'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
 END LOOP;
 FOREACH t IN ARRAY ARRAY['lesson_plan_revisions','learning_activities','lesson_plan_reviews','lesson_job_inputs'] LOOP
  EXECUTE format('GRANT SELECT,INSERT ON %I TO khtn_runtime',t);
  EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite()',t);
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON lesson_plans,lesson_provider_calls,lesson_export_manifests TO khtn_runtime;
CREATE FUNCTION validate_lesson_revision_projection() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r record; projected jsonb; expected integer; actual integer; bad integer;
BEGIN
 SELECT * INTO STRICT r FROM lesson_plan_revisions
 WHERE tenant_id=NEW.tenant_id AND plan_id=NEW.plan_id AND revision=NEW.revision;
 SELECT jsonb_agg(payload ORDER BY ordinal) INTO projected FROM learning_activities
 WHERE tenant_id=NEW.tenant_id AND plan_id=NEW.plan_id AND revision=NEW.revision;
 IF projected IS DISTINCT FROM r.content->'activities' THEN RAISE EXCEPTION 'LESSON_PROJECTION_MISMATCH'; END IF;
 expected:=(r.content->>'duration_minutes')::integer;
 SELECT coalesce(sum(duration_minutes),0) INTO actual FROM learning_activities
 WHERE tenant_id=NEW.tenant_id AND plan_id=NEW.plan_id AND revision=NEW.revision AND setting='IN_CLASS';
 SELECT count(*) INTO bad FROM (
   SELECT period,sum(duration_minutes) AS mins FROM learning_activities
   WHERE tenant_id=NEW.tenant_id AND plan_id=NEW.plan_id AND revision=NEW.revision AND setting='IN_CLASS'
   GROUP BY period
 ) x WHERE mins<>45 OR period>expected/45;
 IF actual<>expected OR bad<>0 THEN RAISE EXCEPTION 'TIME_TOTAL_INVALID'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER revision_projection AFTER INSERT ON lesson_plan_revisions
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION validate_lesson_revision_projection();
CREATE CONSTRAINT TRIGGER activity_projection AFTER INSERT ON learning_activities
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION validate_lesson_revision_projection();
-- JSON presence/type guards complement strict application schemas.
ALTER TABLE lesson_plan_revisions ADD CHECK(content ?& ARRAY['title','concept_id','curriculum_version','duration_minutes','class_size','activities','objectives','assessment_links']);
ALTER TABLE learning_activities ADD CHECK(payload ?& ARRAY['id','order','setting','period','duration_minutes','duration_locked','pedagogy','logistics','tiers']);
CREATE FUNCTION guard_lesson_activity_tiers() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE tiers integer[];
BEGIN
 SELECT array_agg((v->>'tier')::integer ORDER BY (v->>'tier')::integer) INTO tiers
 FROM jsonb_array_elements(NEW.payload->'tiers') v;
 IF tiers IS DISTINCT FROM ARRAY[1,2,3] THEN RAISE EXCEPTION 'DIFFERENTIATION_INVALID'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lesson_activity_tiers BEFORE INSERT ON learning_activities
 FOR EACH ROW EXECUTE FUNCTION guard_lesson_activity_tiers();
CREATE FUNCTION guard_lesson_plan_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(NEW)-ARRAY['status','current_revision','updated_at']) IS DISTINCT FROM
    (to_jsonb(OLD)-ARRAY['status','current_revision','updated_at']) THEN
  RAISE EXCEPTION 'LESSON_IDENTITY_IMMUTABLE'; END IF;
 IF NEW.status='APPROVED' AND NOT EXISTS(SELECT 1 FROM lesson_plan_reviews r
   WHERE r.tenant_id=NEW.tenant_id AND r.plan_id=NEW.id AND r.revision=NEW.current_revision
   AND r.decision='APPROVE') THEN RAISE EXCEPTION 'LESSON_APPROVAL_REQUIRED'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lesson_plan_identity BEFORE UPDATE ON lesson_plans
 FOR EACH ROW EXECUTE FUNCTION guard_lesson_plan_identity();
CREATE FUNCTION guard_lesson_review() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE owner uuid; hash text;
BEGIN
 SELECT owner_id INTO STRICT owner FROM lesson_plans WHERE tenant_id=NEW.tenant_id AND id=NEW.plan_id;
 SELECT content_sha256 INTO STRICT hash FROM lesson_plan_revisions
 WHERE tenant_id=NEW.tenant_id AND plan_id=NEW.plan_id AND revision=NEW.revision;
 IF owner=NEW.reviewer_id OR hash<>NEW.content_sha256 THEN RAISE EXCEPTION 'LESSON_REVIEW_MISMATCH'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lesson_review_identity BEFORE INSERT ON lesson_plan_reviews
 FOR EACH ROW EXECUTE FUNCTION guard_lesson_review();
CREATE FUNCTION guard_lesson_packet() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'LESSON_PACKET_IMMUTABLE'; END IF;
 IF (to_jsonb(NEW)-'status') IS DISTINCT FROM (to_jsonb(OLD)-'status') OR
    NOT(NEW.status=OLD.status OR (OLD.status='INTERNAL_DRAFT' AND NEW.status IN ('PUBLISHED','REVOKED')) OR
        (OLD.status='PUBLISHED' AND NEW.status='REVOKED')) THEN
  RAISE EXCEPTION 'LESSON_PACKET_IMMUTABLE'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lesson_packet_identity BEFORE UPDATE OR DELETE ON lesson_curriculum_packets
 FOR EACH ROW EXECUTE FUNCTION guard_lesson_packet();
CREATE TRIGGER lesson_concept_identity BEFORE UPDATE OR DELETE ON lesson_curriculum_concepts
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE FUNCTION guard_lesson_call() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'LESSON_CALL_IMMUTABLE'; END IF;
 IF OLD.state<>'DISPATCHED' OR NEW.state='DISPATCHED' OR
   (to_jsonb(NEW)-ARRAY['state','input_tokens','output_tokens','error_code','finished_at']) IS DISTINCT FROM
   (to_jsonb(OLD)-ARRAY['state','input_tokens','output_tokens','error_code','finished_at']) THEN
  RAISE EXCEPTION 'LESSON_CALL_IMMUTABLE'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lesson_call_identity BEFORE UPDATE OR DELETE ON lesson_provider_calls
 FOR EACH ROW EXECUTE FUNCTION guard_lesson_call();
CREATE FUNCTION guard_lesson_artifact() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'LESSON_ARTIFACT_IMMUTABLE'; END IF;
 IF (to_jsonb(NEW)-'bytes') IS DISTINCT FROM (to_jsonb(OLD)-'bytes') OR
    NEW.bytes IS NOT NULL OR OLD.expires_at>now() THEN RAISE EXCEPTION 'LESSON_ARTIFACT_IMMUTABLE'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER lesson_artifact_identity BEFORE UPDATE OR DELETE ON lesson_export_manifests
 FOR EACH ROW EXECUTE FUNCTION guard_lesson_artifact();
```

<!-- schema-ddl:end -->

## Guard ownership and limits

The DDL includes identity/immutability guards for packets, concepts, plans, reviews, provider receipts and artifact metadata; expired bytes alone can be purged. It rejects duplicate tier IDs and mismatched activity projections. Application validation still enforces deep closed schemas, scientific meaning, current role/class permissions and source/claim truth. The DDL rehearsal validates its declared constraints, not an implemented API or provider. `lesson_admission` remains operator-owned; runtime cannot relax limits. Publication verifies evidence files/registry authority equivalent to `content_publication.verify_files`.

The base DDL intentionally stores no learner data and no FK to nonexistent001 tables. If023 arrives before024, keep its tables separate. If another migration takes024 before implementation, choose the next free number and update this pack and tests atomically; do not rename an applied migration.

## Optional025 assessment linkage

Only install this migration once001 question/rubric tables exist. Prove rubric ownership via a composite FK; a rubric UUID alone cannot prove it belongs to the selected question. Add the unique key additively; do not mutate historical rubric definitions.

```sql
ALTER TABLE question_rubrics ADD CONSTRAINT rubric_question_identity
 UNIQUE(tenant_id,question_id,id);
CREATE TABLE lesson_assessment_links (
 tenant_id uuid NOT NULL,plan_id uuid NOT NULL,revision integer NOT NULL,activity_id uuid NOT NULL,
 question_id uuid NOT NULL,rubric_id uuid NOT NULL,rubric_version integer NOT NULL,
 snapshot jsonb NOT NULL, snapshot_sha256 text NOT NULL CHECK(snapshot_sha256 ~ '^[a-f0-9]{64}$'),
 PRIMARY KEY(tenant_id,plan_id,revision,activity_id,question_id),
 FOREIGN KEY(tenant_id,plan_id,revision,activity_id) REFERENCES learning_activities(tenant_id,plan_id,revision,id),
 FOREIGN KEY(tenant_id,question_id,rubric_id) REFERENCES question_rubrics(tenant_id,question_id,id)
);
ALTER TABLE lesson_assessment_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE lesson_assessment_links FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lesson_assessment_links
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON lesson_assessment_links TO khtn_runtime;
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON lesson_assessment_links
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
```

In one transaction verify question.status=ACTIVE, current source is authorized, question.concept_id equals the plan concept (or a reviewed prerequisite explicitly selected in the activity), rubric.question_id matches, rubric.version equals input, all rubric criteria/max-score sum match the001 contract, and the canonical snapshot digest equals the picker digest. Snapshot contains prompt, expected_outcome, criteria, misconceptions, total_max_score and identities. Revisions contain only link references, not a forged client-authored question snapshot. Backend reconstructs snapshot under row locks. The001 navigation must expose pinned question/rubric reads; mutable title/prompt fields in its current draft design require this extension before P3 completion. No submission or evaluation row is created by linking.

## Reviewed packet contract

`lesson_curriculum_concepts.packet` is closed typed JSON containing `concept_id`, `title`, `description`, `standard_outcomes[{id,locator,text}]`, `prerequisites[{concept_id,rationale,source_id,locator}]`, `prerequisites_complete:boolean`, `claims[{id,text,source_id,locator,sha256,kind}]`, `misconceptions[{id,incorrect_claim,correction_claim_id}]`, `equations[{id,expression,balanced_species,claim_id}]`, `units[{symbol,quantity,dimension,claim_id}]` and `source_records[{id,uri,sha256,rights_ref}]`. `kind` is FACT/ANSWER/SAFETY/PROCEDURE. IDs are unique; all links resolve within the version. Claim and source hashes must match admitted content. Empty equations are valid for a concept with none; missing equations field is invalid. Require a misconception safeguard for each admitted lesson concept. Reviewed packets may reuse matching legacy content IDs through an explicit adapter mapping; never infer a mapping from matching titles.

The version payload owns complete expected concept/source sets and reviewed DAG; removing any one referenced prerequisite/source/outcome makes admission fail. Operator publication requires two distinct reviewers (subject and scientific/Vietnamese), exact coverage of concept/claim/outcome/edge IDs, rights and authority artifacts, valid dates and hash. Runtime checks status and `[valid_from,valid_until)` plus attestation validity before enqueue, submit, approve, export and delivery. INTERNAL_DRAFT is only usable by server-configured synthetic fixtures and is prominently labeled; request schemas expose no synthetic switch.

## State transitions and invariants

```text
GENERATING --worker commit--> DRAFT --submit valid revision--> IN_REVIEW
    |                          ^                                | approve
    +--failure--> FAILED       |                                v
                               +------reject---------------- APPROVED
                                                             |
                                               edit -> new DRAFT revision
Any owner-accessible stable state -> ARCHIVED (cancel pending jobs first)
Clone -> new DRAFT revision1, new owner identity, same authorized class
```

Reject preserves the reviewed revision; submitting the unchanged rejected content must create a new reviewable revision (same content hash allowed) because reviews are unique per revision. A normal no-op save does not increment revision. A new submit after rejection is the explicit revision-creation exception. IN_REVIEW edits are denied409 STATE_CONFLICT until review completes; a draft author can request cancellation of review by creating a new draft revision through an explicitly confirmed edit action (not included in v1; user must wait for reviewer). Archival never makes a plan public. A failed initial job leaves FAILED/null revision; retry sets GENERATING. Approved plans cannot silently reuse approval after edits or clone. `source_stale` is computed from current packet status/validity; historical stored payload is unchanged.

Jobs use existing QUEUED/RUNNING/RETRY/READY/BLOCKED/FAILED/CANCELLED states. “TIMED_OUT” is an error code on FAILED, not a new state. Author cancel only transitions nonterminal job to CANCELLED; repeat cancel returns the same receipt; already READY gives409 STATE_CONFLICT. Retry allocates a new job for unchanged frozen inputs only after rechecking current authority/source, gets a new300s deadline, retains parent job identity in frozen_input and never overwrites old receipt. Export retry retains selected revision; generation retry is rejected if the plan has since acquired a different usable revision.

## Query and reset semantics

All list selection, count, sort and pagination operate after tenant+actor+class filters, against the current revision; plan shell falls back to frozen request title/concept/duration from its initial job. Freeze and index shell metadata in an explicit query CTE; never search only successful revisions. Limit25/default,100max, offset≥0. Titles are NFC-normalized on write and query, case-insensitive via lower; accent-insensitive matching is not promised. Literal `%` and `_` are escaped; SQL uses bound parameters. The list and total run in one repeatable-read snapshot. Sort tie-breaker is plan UUID ascending; offset pagination consistency is within one response, not a snapshot across concurrent requests. A changed filter resets offset0.

```sql
-- Stable successful-revision projection; shell branch UNION ALL uses frozen_input.request.
SELECT p.id,p.status,r.content->>'title' AS title,r.revision
FROM lesson_plans p JOIN lesson_plan_revisions r
 ON r.tenant_id=p.tenant_id AND r.plan_id=p.id AND r.revision=p.current_revision
WHERE p.tenant_id=%(tenant_id)s AND p.class_id=%(class_id)s
 AND (p.owner_id=%(actor_id)s OR %(has_review_grant)s)
 AND lower(r.content->>'title') LIKE %(escaped_pattern)s ESCAPE '\'
ORDER BY lower(r.content->>'title'),p.id LIMIT %(limit)s OFFSET %(offset)s;
```

Full PUT means no implicit merge: omitted required fields422; `notes=""` clears; assessment_links=[] removes references in the next revision; null required concept/period422 (outside-class period must null); nullable pedagogical aids null require omission_rationale. UI concept/class change clears all dependent source/activity/link form state and starts a new draft request, never moves an existing plan to another class. Removing an unavailable equipment alternative invalidates the activity and prevents save/approval/export. Durable receipts keep original action payloads; failed validation rolls back idempotency inserts and audit success.

## Admission and access implementation bindings

The source packet payload is schema-validated using `contracts/curriculum-packet.json` before operator INSERT. Publish the complete packet/concept set in one transaction; the operator publisher rejects late concept insertion into PUBLISHED versions. Runtime has SELECT only, so it cannot populate or revise that registry. Shared curriculum is explicitly public/operator-admitted; school-private sources require a separate tenant-owned adapter and are excluded from v1.

`lesson_plan_reviews` status checks and author/hash guards do not themselves implement class/role permissions: API and worker authorization remain mandatory. The unique review per revision permits one terminal decision; resubmission after rejection explicitly appends a revision, even with unchanged content. GET history is ordered revision descending, supports limit/offset bounds and returns only currently authorized plan records.

Base `PlanContent.assessment_links` MUST be empty unless optional025 capability exists. The link endpoint appends a new full revision and reconstructs every retained/new question snapshot server-side; full PUT verifies links against those stored immutable snapshots and never accepts a new forged digest. No rewrite of a prior revision is needed to clear a link.

# PRE persistence extension (proposed026)

Base024 and optional025 remain unchanged. Proposed026 requires024, not025; `contracts/pre-schema.sql` is executable design DDL. Existing v1 rows retain null PRE fields. It adds the following entities:

| Entity | Fields and relationship | Writer/read semantics |
|---|---|---|
| classroom_profiles | tenant,id,class,current_revision,state; one profile head per class | administrator+classroom_profile_manage via authenticated runtime route; tenant RLS alone does not grant application authority |
| classroom_profile_revisions | profile/revision,context JSONB,hash,template provenance,verifier/time,validity≤30days | immutable; context schema `classroom-context-profile.json`; half-open validity, exact seat sum, explicit capabilities/inventory |
| pedagogical_recommendations | tenant,id,actor,class,profile/revision,concept/curriculum,policy/hash,resolved_context/hash,full output/hash,created/900s expiry | immutable; result schema `pedagogical-recommendation.json`; composite FK enforces profile/class identity; GET scope owner/current class authority |
| lesson_plans additions | initial_recommendation_id,initial_context,initial_strategy,all-null legacy or all-present | initial generation identity only; original plan immutability trigger protects these fields; later switches are revision metadata, never an update of initial advice |
| lesson_plan_revisions addition | recommendation_id; required for lesson-content-v2 | selected primary/fallback provenance and context in content.recommendation_metadata; DB trigger checks full recommendation snapshot/choice/class consistency |
| LearningActivityV2 | original fields + recommendation_binding | activity ID→advice ID/candidate/policy/context hash/structure/reason codes/accountability; outer immutable revision owns lifecycle |

Full JSON schemas remain distinct v1/v2. `PlanContentV2.recommendation_metadata` stores original immutable recommendation plus selected context,choice,policy,score,reasons and AS_RECOMMENDED/TEACHER_MODIFIED. Current teacher-edited activity content may differ while original advice remains auditable; edits require a nonblank override_reason when TEACHER_MODIFIED and hard feasibility against the same selected context. Changing context/strategy requires a newly computed recommendation and switch, not editing metadata client-side. Server constructs metadata; clients may echo it on PUT but any change other than server-approved modification marker/reason is rejected422 RECOMMENDATION_MISMATCH.

Recommendation authority is actor-specific at generation and read. Plan owner/reviewer can inspect the frozen metadata through an authorized plan/revision; opaque recommendation IDs do not grant that access. A lead cannot enumerate another teacher’s private recommendation. Cloning a PRE plan creates a new recommendation receipt for the clone actor using current verified context, then freezes it in a newDRAFT; it never copies another actor’s claim of current authority. Same-actor clone still needs refreshed context/card validity. Historical recommendations are not purged with72h job/file metadata.

Profile publication atomically appends context+increments head; expected_revision0 means new profile, otherwise exact head required. Revocation sets head stateREVOKED without mutating past profile JSON. WriteProfileRequest status is server-determined VERIFIED after validation, not a client attestation bypass. Restoring a revoked profile requires a fresh verified revision; timestamps cannot be in the future. School-template provenance is informational until a separate template registry exists; no FK to an invented school-template table. That class snapshot is the source of truth for runtime defaults.

SQL constraints are structural defense. Application gates additionally enforce administrator membership, source currentness, hashes computed from canonical content, all grouping/resource invariants, annotation completeness and stale-card rejection. RLS is enabled and forced for all three new tables; no cross-tenant UUID-only relation. Profile management statements check tenant+class+expected head before updating; advice uses a same-transaction snapshot and publication rechecks head before accepting a result.

<!-- pre-ddl:start -->

```sql
-- Proposed026: requires024 base, independent of optional025 and feature001.
CREATE TABLE classroom_profiles (
 tenant_id uuid NOT NULL, id uuid NOT NULL, class_id uuid NOT NULL,
 current_revision integer NOT NULL CHECK(current_revision>0),
 state text NOT NULL CHECK(state IN ('VERIFIED','REVOKED')),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,class_id), UNIQUE(tenant_id,id,class_id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);
CREATE TABLE classroom_profile_revisions (
 tenant_id uuid NOT NULL, profile_id uuid NOT NULL, revision integer NOT NULL CHECK(revision>0),
 context jsonb NOT NULL CHECK(jsonb_typeof(context)='object'),
 context_sha256 text NOT NULL CHECK(context_sha256 ~ '^[a-f0-9]{64}$'),
 school_template_id uuid, school_template_revision integer,
 verified_by uuid NOT NULL, verified_at timestamptz NOT NULL,
 valid_from timestamptz NOT NULL, valid_until timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,profile_id,revision),
 FOREIGN KEY(tenant_id,profile_id) REFERENCES classroom_profiles(tenant_id,id),
 FOREIGN KEY(tenant_id,verified_by) REFERENCES users(tenant_id,id),
 CHECK((school_template_id IS NULL)=(school_template_revision IS NULL)),
 CHECK(school_template_revision IS NULL OR school_template_revision>0),
 CHECK(valid_until>valid_from AND valid_until<=valid_from+interval '30 days'),
 CHECK(verified_at<=valid_from),
 CHECK(context ?& ARRAY['class_size','duration_minutes','room_layout','seat_blocks','movement_allowed','equipment_tier','inventory','pace','learner_variance','prior_knowledge','attention','noise']),
 CHECK(jsonb_typeof(context->'class_size')='number' AND (context->>'class_size')::numeric BETWEEN 1 AND 60 AND (context->>'class_size')::numeric=trunc((context->>'class_size')::numeric)),
 CHECK((context->>'duration_minutes')::integer IN (45,90)),
 CHECK(context->>'room_layout' IN ('MOVABLE_DESKS','FIXED_ROWS','LAB_BENCHES')),
 CHECK(context->>'room_layout'<>'FIXED_ROWS' OR context->'movement_allowed'='false'::jsonb)
);
ALTER TABLE classroom_profiles ADD FOREIGN KEY(tenant_id,id,current_revision)
 REFERENCES classroom_profile_revisions(tenant_id,profile_id,revision) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE pedagogical_recommendations (
 tenant_id uuid NOT NULL,id uuid NOT NULL,actor_id uuid NOT NULL,class_id uuid NOT NULL,
 profile_id uuid NOT NULL,profile_revision integer NOT NULL,
 curriculum_version text NOT NULL,concept_id text NOT NULL,
 policy_version text NOT NULL,policy_sha256 text NOT NULL CHECK(policy_sha256 ~ '^[a-f0-9]{64}$'),
 resolved_context jsonb NOT NULL,context_sha256 text NOT NULL CHECK(context_sha256 ~ '^[a-f0-9]{64}$'),
 recommendation jsonb NOT NULL CHECK(jsonb_typeof(recommendation)='object'),
 recommendation_sha256 text NOT NULL CHECK(recommendation_sha256 ~ '^[a-f0-9]{64}$'),
 created_at timestamptz NOT NULL,expires_at timestamptz NOT NULL,
 PRIMARY KEY(tenant_id,id),UNIQUE(tenant_id,id,class_id),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,profile_id,class_id) REFERENCES classroom_profiles(tenant_id,id,class_id),
 FOREIGN KEY(tenant_id,profile_id,profile_revision) REFERENCES classroom_profile_revisions(tenant_id,profile_id,revision),
 FOREIGN KEY(curriculum_version,concept_id) REFERENCES lesson_curriculum_concepts(version,concept_id),
 CHECK(expires_at=created_at+interval '900 seconds'),
 CHECK(recommendation ?& ARRAY['id','actor_id','class_id','concept_id','curriculum_version','policy_version','policy_sha256','resolved_context','primary','ranked_candidates','pruned','fallback','created_at','expires_at','recommendation_sha256']),
 CHECK((recommendation->>'id')::uuid=id AND (recommendation->>'actor_id')::uuid=actor_id AND (recommendation->>'class_id')::uuid=class_id),
 CHECK(recommendation->>'recommendation_sha256'=recommendation_sha256),
 CHECK(recommendation->>'policy_version'=policy_version AND recommendation->>'policy_sha256'=policy_sha256),
 CHECK(recommendation->>'concept_id'=concept_id AND recommendation->>'curriculum_version'=curriculum_version),
 CHECK(recommendation->'resolved_context'=resolved_context),
 CHECK(resolved_context->>'context_sha256'=context_sha256),
 CHECK((resolved_context->>'profile_id')::uuid=profile_id AND (resolved_context->>'profile_revision')::integer=profile_revision)
);
ALTER TABLE lesson_plans ADD COLUMN initial_recommendation_id uuid;
ALTER TABLE lesson_plans ADD COLUMN initial_context jsonb;
ALTER TABLE lesson_plans ADD COLUMN initial_strategy text;
ALTER TABLE lesson_plans ADD FOREIGN KEY(tenant_id,initial_recommendation_id,class_id)
 REFERENCES pedagogical_recommendations(tenant_id,id,class_id);
ALTER TABLE lesson_plans ADD CHECK((initial_recommendation_id IS NULL)=(initial_context IS NULL) AND
 (initial_recommendation_id IS NULL)=(initial_strategy IS NULL));
ALTER TABLE lesson_plan_revisions ADD COLUMN recommendation_id uuid;
ALTER TABLE lesson_plan_revisions ADD FOREIGN KEY(tenant_id,recommendation_id)
 REFERENCES pedagogical_recommendations(tenant_id,id);
ALTER TABLE lesson_plan_revisions ADD CHECK(
 (content->>'schema_version' IS DISTINCT FROM 'lesson-content-v2' AND recommendation_id IS NULL) OR
 (content->>'schema_version'='lesson-content-v2' AND recommendation_id IS NOT NULL AND content ? 'recommendation_metadata'));
CREATE INDEX pre_profile_lookup ON classroom_profile_revisions(tenant_id,profile_id,valid_until);
CREATE INDEX pre_recommendation_owner ON pedagogical_recommendations(tenant_id,actor_id,class_id,created_at DESC,id);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['classroom_profiles','classroom_profile_revisions','pedagogical_recommendations'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
 END LOOP;
 FOREACH t IN ARRAY ARRAY['classroom_profile_revisions','pedagogical_recommendations'] LOOP
  EXECUTE format('GRANT SELECT,INSERT ON %I TO khtn_runtime',t);
  EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite()',t);
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON classroom_profiles TO khtn_runtime;
CREATE FUNCTION guard_pre_profile() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(NEW)-ARRAY['state','current_revision']) IS DISTINCT FROM
    (to_jsonb(OLD)-ARRAY['state','current_revision']) THEN RAISE EXCEPTION 'PROFILE_IDENTITY_IMMUTABLE'; END IF;
 IF NEW.current_revision<OLD.current_revision THEN RAISE EXCEPTION 'PROFILE_REVISION_CONFLICT'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER profile_identity BEFORE UPDATE ON classroom_profiles
 FOR EACH ROW EXECUTE FUNCTION guard_pre_profile();
CREATE FUNCTION validate_pre_seats() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE seats numeric; bad integer;
BEGIN
 SELECT sum(value::numeric),count(*) FILTER(WHERE value::numeric<1 OR value::numeric>60 OR value::numeric<>trunc(value::numeric))
 INTO seats,bad FROM jsonb_array_elements_text(NEW.context->'seat_blocks');
 IF seats IS DISTINCT FROM (NEW.context->>'class_size')::numeric OR bad<>0 THEN RAISE EXCEPTION 'PROFILE_SEAT_MISMATCH'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER profile_seats BEFORE INSERT ON classroom_profile_revisions
 FOR EACH ROW EXECUTE FUNCTION validate_pre_seats();
CREATE FUNCTION validate_pre_binding() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE rec jsonb; cls uuid; metadata jsonb; chosen jsonb; chosen_context jsonb;
BEGIN
 IF NEW.recommendation_id IS NULL THEN RETURN NEW; END IF;
 SELECT recommendation,class_id INTO STRICT rec,cls FROM pedagogical_recommendations
 WHERE tenant_id=NEW.tenant_id AND id=NEW.recommendation_id;
 IF NOT EXISTS(SELECT 1 FROM lesson_plans WHERE tenant_id=NEW.tenant_id AND id=NEW.plan_id AND class_id=cls) THEN
  RAISE EXCEPTION 'RECOMMENDATION_CLASS_MISMATCH'; END IF;
 metadata:=NEW.content->'recommendation_metadata';
 IF metadata->'selection'->>'choice'='PRIMARY' THEN chosen:=rec->'primary';chosen_context:=rec->'resolved_context';
 ELSIF metadata->'selection'->>'choice'='FALLBACK' AND rec->'fallback'->>'status'='AVAILABLE' THEN
  chosen:=rec->'fallback'->'candidate';chosen_context:=rec->'fallback'->'resolved_context';
 ELSE RAISE EXCEPTION 'FALLBACK_UNAVAILABLE'; END IF;
 IF metadata->'recommendation_record' IS DISTINCT FROM rec OR
    (metadata->'selection'->>'recommendation_id')::uuid IS DISTINCT FROM NEW.recommendation_id OR
    metadata->'selection'->>'recommendation_sha256' IS DISTINCT FROM rec->>'recommendation_sha256' OR
    metadata->>'candidate_id' IS DISTINCT FROM chosen->>'candidate_id' OR
    metadata->>'strategy' IS DISTINCT FROM chosen->>'strategy' OR
    metadata->'context' IS DISTINCT FROM chosen_context THEN
  RAISE EXCEPTION 'RECOMMENDATION_BINDING_MISMATCH'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER revision_pre_binding BEFORE INSERT ON lesson_plan_revisions
 FOR EACH ROW EXECUTE FUNCTION validate_pre_binding();
```

<!-- pre-ddl:end -->

## PRE lifecycle and failure schedules

| Point | State retained | Required next behavior |
|---|---|---|
| Profile edit during card request | Old response may arrive; new head persists | UI request-sequence/profile guard discards old card; new request recomputes |
| Card created→profile updated/expired | Immutable old advice stays historical | Generate/switch409 RECOMMENDATION_STALE,0jobs; no hidden re-resolution |
| Accepted PRE job→profile revoked | Frozen input/job retained; prior revision untouched | Final worker source/profile check blocks publication; no infeasible lesson released |
| PlanA exists→PlanB replacement fails | Original revision and approval snapshot retained | Job failure actionable; no switch label on old content |
| PlanB replacement commits | NewDRAFT/current revision with full selected fallback context | Previous revision/review/export unchanged; UI/readback/export all follow newhead explicitly |
| Advice900s expired | Recommendation stored,linked plan intact | Historical GET200; consume409; this is not job/file410 expiry |

Query example: `classroom_profiles` joins `classroom_profile_revisions` on tenant,id,current_revision, filters class permission,stateVERIFIED and `valid_from<=now()<valid_until`, then resolves overrides. Never query “latest created” across another class/tenant. Recommendation retrieval filters tenant,id,actor_id and rechecks class membership. Profile list always filters requested authorized class before total; no all-school roster/variance exposure.
