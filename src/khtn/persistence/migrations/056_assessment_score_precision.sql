-- Tick-based rubrics can have finer precision than hundredths. Preserve the
-- submitted Decimal rather than silently rounding the score projection.
-- Integer criterion ticks and their scale remain the authoritative arithmetic.
ALTER TABLE student_evaluations ALTER COLUMN total_score TYPE numeric;
ALTER TABLE student_evaluations ALTER COLUMN max_score TYPE numeric;
ALTER TABLE question_rubrics ALTER COLUMN total_max_score TYPE numeric;
