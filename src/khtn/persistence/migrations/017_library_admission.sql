-- Operator-managed positive rolling limits.
ALTER TABLE library_policy
 ADD COLUMN school_ingestion_per_minute integer NOT NULL DEFAULT 120 CHECK(school_ingestion_per_minute>0),
 ADD COLUMN teacher_ingestion_per_minute integer NOT NULL DEFAULT 30 CHECK(teacher_ingestion_per_minute>0),
 ADD COLUMN school_generation_per_minute integer NOT NULL DEFAULT 20 CHECK(school_generation_per_minute>0),
 ADD COLUMN teacher_generation_per_minute integer NOT NULL DEFAULT 6 CHECK(teacher_generation_per_minute>0);
CREATE INDEX library_admission_window ON durable_jobs(tenant_id,created_at DESC)
 INCLUDE(actor_id,kind) WHERE kind IN ('LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP');
