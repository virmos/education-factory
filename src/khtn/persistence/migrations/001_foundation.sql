CREATE TABLE tenants (
  id uuid PRIMARY KEY, name text NOT NULL, synthetic boolean NOT NULL,
  timezone text NOT NULL DEFAULT 'Asia/Ho_Chi_Minh', created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE users (
  tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL, legacy_id text,
  display_name text NOT NULL, role text NOT NULL CHECK(role IN ('teacher','lead','administrator')),
  active boolean NOT NULL DEFAULT true, PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,legacy_id)
);
CREATE TABLE classes (
  tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL, legacy_id text,
  name text NOT NULL, school_year text NOT NULL, grade integer NOT NULL CHECK(grade BETWEEN 1 AND 12),
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,legacy_id)
);
CREATE TABLE students (
  tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL, legacy_id text,
  external_id text NOT NULL, display_name text NOT NULL, active boolean NOT NULL DEFAULT true,
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,external_id), UNIQUE(tenant_id,legacy_id)
);
CREATE TABLE enrollments (
  tenant_id uuid NOT NULL, id uuid NOT NULL, student_id uuid NOT NULL, class_id uuid NOT NULL,
  seat integer NOT NULL CHECK(seat > 0), starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL,
  CHECK(ends_at > starts_at), PRIMARY KEY(tenant_id,id),
  UNIQUE(tenant_id,class_id,student_id,starts_at),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);
CREATE TABLE memberships (
  tenant_id uuid NOT NULL, id uuid NOT NULL, user_id uuid NOT NULL, class_id uuid NOT NULL,
  subject text NOT NULL, actions text[] NOT NULL, starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL,
  granted_by uuid NOT NULL, revoked_at timestamptz, version integer NOT NULL DEFAULT 1,
  CHECK(ends_at > starts_at), PRIMARY KEY(tenant_id,id),
  FOREIGN KEY(tenant_id,user_id) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,granted_by) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);
CREATE INDEX memberships_lookup ON memberships(tenant_id,user_id,class_id);
-- Identity boundary has a separate DB role. Runtime cannot inspect sessions or
-- account mappings; identity role cannot inspect student/evidence tables.
CREATE TABLE accounts (
  id uuid PRIMARY KEY, issuer text NOT NULL, subject text NOT NULL,
  tenant_id uuid NOT NULL, user_id uuid NOT NULL, active boolean NOT NULL DEFAULT true,
  synthetic boolean NOT NULL DEFAULT false, UNIQUE(issuer,subject),
  FOREIGN KEY(tenant_id,user_id) REFERENCES users(tenant_id,id)
);
CREATE TABLE auth_sessions (
  token_hash text PRIMARY KEY, account_id uuid NOT NULL REFERENCES accounts(id),
  csrf_token text NOT NULL, issued_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL, revoked_at timestamptz,
  authentication_method text NOT NULL, CHECK(expires_at > issued_at)
);
CREATE TABLE oidc_transactions (
  state_hash text PRIMARY KEY, nonce text NOT NULL, verifier text NOT NULL,
  expires_at timestamptz NOT NULL, consumed_at timestamptz
);
CREATE TABLE idempotency_records (
  tenant_id uuid NOT NULL, actor_id uuid NOT NULL, operation text NOT NULL, key text NOT NULL,
  payload_hash text NOT NULL, response jsonb, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,actor_id,operation,key),
  FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id)
);
CREATE TABLE audit_events (
  tenant_id uuid NOT NULL, id uuid NOT NULL, actor_id uuid NOT NULL, action text NOT NULL,
  target_id text NOT NULL, request_id uuid NOT NULL, outcome text NOT NULL,
  detail jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id)
);
