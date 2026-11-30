CREATE TABLE data_review_rounds (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 actor_id uuid NOT NULL,
 class_id uuid NOT NULL,
 title text NOT NULL,
 status text NOT NULL DEFAULT 'OPEN'
   CHECK(status IN ('OPEN','BLIND_COMMITTED','REVEALED','ADJUDICATED')),
 revision integer NOT NULL DEFAULT 1 CHECK(revision>=1),
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 payload_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,actor_id,idempotency_key),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);

CREATE TABLE data_review_items (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 round_id uuid NOT NULL,
 item_index integer NOT NULL CHECK(item_index>0),
 content jsonb NOT NULL,
 author_id uuid NOT NULL,
 model_label jsonb NOT NULL,
 model_revision integer NOT NULL DEFAULT 1 CHECK(model_revision>=1),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,round_id,item_index),
 FOREIGN KEY(tenant_id,round_id) REFERENCES data_review_rounds(tenant_id,id),
 FOREIGN KEY(tenant_id,author_id) REFERENCES users(tenant_id,id)
);

CREATE TABLE data_review_assignments (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 round_id uuid NOT NULL,
 item_id uuid NOT NULL,
 reviewer_id uuid NOT NULL,
 role text NOT NULL CHECK(role IN ('REVIEWER','ADJUDICATOR')),
 status text NOT NULL DEFAULT 'ASSIGNED' CHECK(status IN ('ASSIGNED','REVOKED')),
 assigned_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 revoked_at timestamptz,
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,item_id,reviewer_id,role),
 FOREIGN KEY(tenant_id,round_id) REFERENCES data_review_rounds(tenant_id,id),
 FOREIGN KEY(tenant_id,item_id) REFERENCES data_review_items(tenant_id,id),
 FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,assigned_by) REFERENCES users(tenant_id,id)
);

CREATE TABLE data_review_drafts (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 item_id uuid NOT NULL,
 reviewer_id uuid NOT NULL,
 label jsonb NOT NULL,
 revision integer NOT NULL DEFAULT 1 CHECK(revision>=1),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,item_id,reviewer_id),
 FOREIGN KEY(tenant_id,item_id) REFERENCES data_review_items(tenant_id,id),
 FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id)
);

CREATE TABLE data_review_votes (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 item_id uuid NOT NULL,
 reviewer_id uuid NOT NULL,
 revision integer NOT NULL CHECK(revision>=1),
 label jsonb NOT NULL,
 sealed boolean NOT NULL DEFAULT true,
 committed_at timestamptz NOT NULL DEFAULT now(),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,item_id,reviewer_id),
 FOREIGN KEY(tenant_id,item_id) REFERENCES data_review_items(tenant_id,id),
 FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id)
);

CREATE TABLE data_review_label_revisions (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 item_id uuid NOT NULL,
 revision integer NOT NULL CHECK(revision>=1),
 label jsonb NOT NULL,
 source text NOT NULL CHECK(source IN ('ADJUDICATION')),
 adjudicator_id uuid NOT NULL,
 raw_vote_ids jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,item_id,revision),
 FOREIGN KEY(tenant_id,item_id) REFERENCES data_review_items(tenant_id,id),
 FOREIGN KEY(tenant_id,adjudicator_id) REFERENCES users(tenant_id,id)
);

CREATE TABLE data_review_adjudications (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 item_id uuid NOT NULL,
 adjudicator_id uuid NOT NULL,
 decision jsonb NOT NULL,
 raw_votes jsonb NOT NULL,
 label_revision_id uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,item_id) REFERENCES data_review_items(tenant_id,id),
 FOREIGN KEY(tenant_id,adjudicator_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,label_revision_id) REFERENCES data_review_label_revisions(tenant_id,id)
);

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['data_review_rounds','data_review_items','data_review_assignments',
   'data_review_drafts','data_review_votes','data_review_label_revisions',
   'data_review_adjudications'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
 END LOOP;
END $$;

GRANT SELECT,INSERT ON data_review_items,data_review_votes,data_review_label_revisions,
  data_review_adjudications TO khtn_runtime;
GRANT SELECT,INSERT,UPDATE ON data_review_rounds,data_review_assignments,data_review_drafts TO khtn_runtime;

CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON data_review_items
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON data_review_votes
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON data_review_label_revisions
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON data_review_adjudications
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
