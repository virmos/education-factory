CREATE TABLE recommendation_query_watermarks (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 tenant_id uuid NOT NULL, student_id uuid NOT NULL,
 watermark timestamptz NOT NULL, status text NOT NULL,
 selected_ids jsonb NOT NULL CHECK(jsonb_typeof(selected_ids)='array'),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id)
);
CREATE INDEX recommendation_watermark_lookup
 ON recommendation_query_watermarks(tenant_id,student_id,watermark DESC,id);
CREATE INDEX lesson_plans_scope_sort ON lesson_plans(tenant_id,class_id,updated_at DESC,id);
CREATE INDEX lesson_plans_scope_sort_asc ON lesson_plans(tenant_id,class_id,updated_at ASC,id);
CREATE INDEX student_submissions_bounded
 ON student_submissions(tenant_id,student_id,submitted_at DESC,id DESC);
CREATE INDEX student_evaluations_submission ON student_evaluations(tenant_id,submission_id);
ALTER TABLE recommendation_query_watermarks ENABLE ROW LEVEL SECURITY;
ALTER TABLE recommendation_query_watermarks FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON recommendation_query_watermarks
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON recommendation_query_watermarks TO khtn_runtime;
