CREATE TABLE candidate_runs (
  tenant_id uuid NOT NULL, id uuid NOT NULL, class_id uuid NOT NULL, student_id uuid NOT NULL,
  attempt_id uuid NOT NULL, target_concept text NOT NULL, lookback_days integer NOT NULL CHECK(lookback_days BETWEEN 1 AND 365),
  evidence_cutoff timestamptz NOT NULL, graph_version text NOT NULL, policy_version text NOT NULL,
  fingerprint text NOT NULL, created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,attempt_id,class_id) REFERENCES assessment_attempts(tenant_id,id,class_id),
  FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id)
);
CREATE TABLE candidate_items (
  tenant_id uuid NOT NULL, id uuid NOT NULL, run_id uuid NOT NULL, concept_id text NOT NULL,
  path jsonb NOT NULL, evidence_band text NOT NULL CHECK(evidence_band IN ('INSUFFICIENT','PRELIMINARY','CORROBORATED','CONFLICTED')),
  direct_count integer NOT NULL CHECK(direct_count>=0), corroboration_count integer NOT NULL CHECK(corroboration_count>=0),
  conflict_count integer NOT NULL CHECK(conflict_count>=0), latest_observed_at timestamptz,
  reasons jsonb NOT NULL, state text NOT NULL DEFAULT 'ELIGIBLE' CHECK(state IN ('ELIGIBLE','SELECTED','DISMISSED','SUPPORTED','UNRESOLVED')),
  decision_reason text NOT NULL DEFAULT '', decision_by uuid, decision_at timestamptz,
  version integer NOT NULL DEFAULT 1, PRIMARY KEY(tenant_id,id),
  FOREIGN KEY(tenant_id,run_id) REFERENCES candidate_runs(tenant_id,id),
  FOREIGN KEY(tenant_id,decision_by) REFERENCES users(tenant_id,id)
);
CREATE TABLE instructional_checks (
  tenant_id uuid NOT NULL, id uuid NOT NULL, run_id uuid NOT NULL, candidate_id uuid NOT NULL,
  class_id uuid NOT NULL, student_id uuid NOT NULL, concept_id text NOT NULL, template_id text NOT NULL,
  content_id text NOT NULL, purpose text NOT NULL CHECK(purpose IN ('EXPLORATORY_GROUP','EXPLORATORY_PRACTICE','TARGETED_PRACTICE')),
  state text NOT NULL CHECK(state IN ('DRAFT','APPROVED','ADMINISTERED','REVIEWED','CANCELLED')),
  version integer NOT NULL DEFAULT 1, created_by uuid NOT NULL, approved_by uuid, administered_at timestamptz,
  reviewed_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,run_id,candidate_id,purpose),
  FOREIGN KEY(tenant_id,run_id) REFERENCES candidate_runs(tenant_id,id),
  FOREIGN KEY(tenant_id,candidate_id) REFERENCES candidate_items(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,approved_by) REFERENCES users(tenant_id,id)
);
CREATE TABLE instructional_check_attendance (
  tenant_id uuid NOT NULL, check_id uuid NOT NULL, student_id uuid NOT NULL,
  status text NOT NULL CHECK(status IN ('PRESENT','ABSENT','NOT_ADMINISTERED')),
  recorded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,check_id,student_id),
  FOREIGN KEY(tenant_id,check_id) REFERENCES instructional_checks(tenant_id,id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id)
);
CREATE TABLE instructional_item_reviews (
  tenant_id uuid NOT NULL, id uuid NOT NULL, check_id uuid NOT NULL, student_id uuid NOT NULL,
  item_id text NOT NULL, outcome text NOT NULL CHECK(outcome IN ('UNDERSTANDS','DIFFICULTY','NEUTRAL')),
  recorded_answer text NOT NULL DEFAULT '', note text NOT NULL DEFAULT '', evidence_id uuid,
  reviewer_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,check_id,student_id,item_id),
  FOREIGN KEY(tenant_id,check_id) REFERENCES instructional_checks(tenant_id,id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,evidence_id) REFERENCES evidence_events(tenant_id,id),
  FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id)
);
CREATE TABLE instructional_exit_tickets (
  tenant_id uuid NOT NULL, id uuid NOT NULL, check_id uuid NOT NULL, student_id uuid NOT NULL,
  outcome text NOT NULL CHECK(outcome IN ('UNDERSTANDS','DIFFICULTY','NEUTRAL')),
  recorded_answer text NOT NULL DEFAULT '', reviewer_id uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,check_id,student_id),
  FOREIGN KEY(tenant_id,check_id) REFERENCES instructional_checks(tenant_id,id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id)
);
DO $$ DECLARE tbl text; BEGIN
  FOREACH tbl IN ARRAY ARRAY['candidate_runs','candidate_items','instructional_checks','instructional_check_attendance','instructional_item_reviews','instructional_exit_tickets'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tbl);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',tbl);
    EXECUTE format('GRANT SELECT,INSERT,UPDATE ON %I TO khtn_runtime',tbl);
  END LOOP;
END $$;
