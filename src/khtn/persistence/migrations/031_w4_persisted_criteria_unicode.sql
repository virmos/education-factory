ALTER TABLE question_rubrics ADD COLUMN criteria_sha256 text NOT NULL DEFAULT '';
ALTER TABLE question_rubrics ADD COLUMN schema_version text NOT NULL DEFAULT 'persisted-criterion-v2';
ALTER TABLE student_submissions ADD COLUMN answer_sha256 text NOT NULL DEFAULT '';
ALTER TABLE student_submissions ADD COLUMN answer_normalization_version text NOT NULL DEFAULT 'nfc-lf-v1';
