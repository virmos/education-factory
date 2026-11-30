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
