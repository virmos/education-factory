# Relational Data Model: Student Management & Adaptive Assessment

This data model defines the PostgreSQL relational schema, constraints, indices, and foreign keys supporting non-MCQ question authoring, student drafts, submissions, asynchronous semantic scoring, and prerequisite knowledge graph analytics.

All tables incorporate `tenant_id uuid NOT NULL` and Row-Level Security (RLS) policies.

---

## Entity-Relationship Diagram

```
                       ┌─────────────────────────┐
                       │         tenants         │
                       └─────────────────────────┘
                                    │
           ┌────────────────────────┼────────────────────────┐
           ▼                        ▼                        ▼
┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
│       users         │  │       classes       │  │      students       │
└─────────────────────┘  └─────────────────────┘  └─────────────────────┘
           │                        │                        │
           │                        ▼                        │
           │             ┌─────────────────────┐             │
           │             │     assignments     │             │
           │             └─────────────────────┘             │
           │                        │                        │
           ▼                        ▼                        ▼
┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
│      questions      │  │   student_drafts    │  │student_mastery_state│
└─────────────────────┘  └─────────────────────┘  └─────────────────────┘
           │                        │
           ▼                        ▼
┌─────────────────────┐  ┌─────────────────────┐
│  question_rubrics   │  │ student_submissions │
└─────────────────────┘  └─────────────────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │ student_evaluations │
                         └─────────────────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │    audit_events     │
                         └─────────────────────┘
```

---

## Schema DDL Specifications

```sql
-- 1. Open-Ended Questions Table
CREATE TABLE questions (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  concept_id TEXT NOT NULL,
  title TEXT NOT NULL,
  prompt TEXT NOT NULL,
  expected_outcome TEXT NOT NULL,
  difficulty_level TEXT NOT NULL CHECK(difficulty_level IN ('FOUNDATIONAL', 'STANDARD', 'ADVANCED')),
  current_rubric_version INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')),
  created_by UUID NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id)
);

-- 2. Versioned Question Rubrics Table (Immutable per version)
CREATE TABLE question_rubrics (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  question_id UUID NOT NULL,
  version INTEGER NOT NULL CHECK(version >= 1),
  total_max_score NUMERIC(5, 2) NOT NULL CHECK(total_max_score > 0),
  criteria JSONB NOT NULL,
  /* criteria schema:
     [
       {
         "id": "crit_1",
         "name": "State Law of Conservation",
         "max_points": 3.0,
         "description": "Explains that total mass remains constant in closed reaction",
         "benchmark_exemplars": ["Khối lượng các chất phản ứng bằng khối lượng sản phẩm"]
       }
     ]
  */
  misconceptions JSONB NOT NULL DEFAULT '[]',
  /* misconceptions schema:
     [
       {
         "code": "GAS_LOSS_CONFUSION",
         "name": "Belief that gas product has no mass",
         "deduction_guideline": "Loss of 2.0 points if student claims gas disappears without mass"
       }
     ]
  */
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_by UUID NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, question_id, version),
  FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id)
);

-- 3. Assignments Table
CREATE TABLE assignments (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  class_id UUID NOT NULL,
  title TEXT NOT NULL,
  question_ids JSONB NOT NULL, -- list of UUIDs
  due_date TIMESTAMPTZ,
  time_limit_minutes INTEGER CHECK(time_limit_minutes > 0),
  allow_auto_approval BOOLEAN NOT NULL DEFAULT FALSE,
  status TEXT NOT NULL DEFAULT 'PUBLISHED' CHECK(status IN ('DRAFT', 'PUBLISHED', 'CLOSED')),
  created_by UUID NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, class_id) REFERENCES classes(tenant_id, id),
  FOREIGN KEY (tenant_id, created_by) REFERENCES users(tenant_id, id)
);

-- 4. In-Progress Student Drafts Table (Auto-Saved every 15s)
CREATE TABLE student_drafts (
  tenant_id UUID NOT NULL,
  assignment_id UUID NOT NULL,
  student_id UUID NOT NULL,
  question_id UUID NOT NULL,
  draft_text TEXT NOT NULL,
  last_saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, assignment_id, student_id, question_id),
  FOREIGN KEY (tenant_id, assignment_id) REFERENCES assignments(tenant_id, id),
  FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id),
  FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id)
);

-- 5. Student Final Submissions Table (Immutable Snapshot)
CREATE TABLE student_submissions (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  assignment_id UUID NOT NULL,
  student_id UUID NOT NULL,
  question_id UUID NOT NULL,
  rubric_id UUID NOT NULL,
  answer_text TEXT NOT NULL CHECK(LENGTH(TRIM(answer_text)) >= 2),
  idempotency_key TEXT NOT NULL,
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  status TEXT NOT NULL DEFAULT 'QUEUED' CHECK(status IN ('QUEUED', 'SCORING', 'SCORED', 'SCORING_FAILED')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, assignment_id, student_id, question_id),
  UNIQUE (tenant_id, idempotency_key),
  FOREIGN KEY (tenant_id, assignment_id) REFERENCES assignments(tenant_id, id),
  FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id),
  FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id),
  FOREIGN KEY (tenant_id, rubric_id) REFERENCES question_rubrics(tenant_id, id)
);

-- 6. Student Evaluations Table (AI Semantic Output + Teacher Override)
CREATE TABLE student_evaluations (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  submission_id UUID NOT NULL,
  total_score NUMERIC(5, 2) NOT NULL CHECK(total_score >= 0),
  max_score NUMERIC(5, 2) NOT NULL CHECK(max_score >= total_score),
  criteria_scores JSONB NOT NULL,
  /* criteria_scores schema:
     [
       {
         "criterion_id": "crit_1",
         "awarded_points": 3.0,
         "max_points": 3.0,
         "reasoning": "Accurately stated law of conservation",
         "evidence_quote": "Khối lượng phản ứng luôn bằng sản phẩm"
       }
     ]
  */
  detected_misconceptions JSONB NOT NULL DEFAULT '[]',
  feedback_text TEXT NOT NULL,
  confidence_score NUMERIC(3, 2) NOT NULL CHECK(confidence_score BETWEEN 0.0 AND 1.0),
  state TEXT NOT NULL DEFAULT 'PENDING_REVIEW' CHECK(state IN ('PENDING_REVIEW', 'AUTO_VERIFIED', 'TEACHER_APPROVED', 'FLAGGED')),
  reviewed_by UUID,
  reviewed_at TIMESTAMPTZ,
  teacher_notes TEXT DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, submission_id),
  FOREIGN KEY (tenant_id, submission_id) REFERENCES student_submissions(tenant_id, id),
  FOREIGN KEY (tenant_id, reviewed_by) REFERENCES users(tenant_id, id)
);

-- 7. Student Mastery States (Longitudinal Concept Mastery)
CREATE TABLE student_mastery_states (
  tenant_id UUID NOT NULL,
  student_id UUID NOT NULL,
  concept_id TEXT NOT NULL,
  mastery_score NUMERIC(4, 3) NOT NULL CHECK(mastery_score BETWEEN 0.0 AND 1.0),
  evidence_band TEXT NOT NULL CHECK(evidence_band IN ('INSUFFICIENT', 'PRELIMINARY', 'CORROBORATED', 'CONFLICTED')),
  observed_attempts INTEGER NOT NULL DEFAULT 0,
  successful_attempts INTEGER NOT NULL DEFAULT 0,
  last_evaluated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, student_id, concept_id),
  FOREIGN KEY (tenant_id, student_id) REFERENCES students(tenant_id, id)
);

-- 8. Transactional Outbox Intents Table
CREATE TABLE outbox_scoring_intents (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  submission_id UUID NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
  attempts INTEGER NOT NULL DEFAULT 0,
  next_retry_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  error_message TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, submission_id) REFERENCES student_submissions(tenant_id, id)
);
```
