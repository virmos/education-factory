ALTER TABLE curriculum_graph_imports
  ADD COLUMN validation_report jsonb NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE curriculum_graph_imports
  ADD CONSTRAINT curriculum_graph_import_validation_report_object
  CHECK (jsonb_typeof(validation_report) = 'array');
