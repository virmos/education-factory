-- Preserve top-level routing policy alongside immutable rubric revisions.
ALTER TABLE question_rubrics ADD COLUMN proposal_policy jsonb NOT NULL DEFAULT '{}'::jsonb
 CHECK(jsonb_typeof(proposal_policy)='object');
