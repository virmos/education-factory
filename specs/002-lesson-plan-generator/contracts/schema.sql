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
