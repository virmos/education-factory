ALTER TABLE student_mastery_states ALTER COLUMN mastery_score DROP NOT NULL;
ALTER TABLE student_mastery_states DROP CONSTRAINT student_mastery_states_evidence_band_check;
ALTER TABLE student_mastery_states ADD CONSTRAINT student_mastery_states_evidence_band_check
 CHECK(evidence_band IN ('UNKNOWN','INSUFFICIENT','PRELIMINARY','CORROBORATED','CONFLICTED'));
ALTER TABLE student_mastery_states ADD COLUMN projection_version text NOT NULL DEFAULT 'v1';
ALTER TABLE student_evaluations DROP CONSTRAINT student_evaluations_state_check;
ALTER TABLE student_evaluations ADD CONSTRAINT student_evaluations_state_check
 CHECK(state IN ('PENDING_REVIEW','AUTO_VERIFIED','TEACHER_APPROVED','FLAGGED','RETRACTED'));
