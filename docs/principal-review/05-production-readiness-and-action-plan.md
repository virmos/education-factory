# 05. Production Readiness & Action Plan

**Author:** Principal Systems Architect & Engineering Lead  
**Scope:** Pilot Readiness, Remediation Roadmap, Strategic ADRs, and Acceptance Checklist  
**Target Repository:** `khtn-evidence-assistant`  

---

## 1. Production Readiness Gap Analysis

The codebase demonstrates rigorous synthetic engineering: as documented in [`data-correctness-usability-status-20260914.md`](file:///home/ubuntu/Documents/education/docs/implementation/data-correctness-usability-status-20260914.md), all 21 Q obligations pass across 156 scenario children under `AI_ENGINEERING_READY_LOCAL_SYNTHETIC`.

However, there is a fundamental distinction between **synthetic software qualification** and **real-world school readiness**:

```
┌────────────────────────────────────────┐       ┌────────────────────────────────────────┐
│     CURRENT STATUS: LOCAL SYNTHETIC    │       │       TARGET STATUS: SCHOOL PILOT      │
├────────────────────────────────────────┤       ├────────────────────────────────────────┤
│ • 156/156 automated checks passed      │       │ • Real Vietnamese secondary teachers   │
│ • Deterministic fixtures & mock data   │  vs   │ • Noisy classroom observations         │
│ • Single-user local concurrency        │       │ • 40-student concurrent exam bursts    │
│ • Fixed 6-connection DB pool           │       │ • Flaky 3G/ADSL school internet        │
│ • Synthetic legal/regulatory gate      │       │ • Strict Decree 356 & Decision 33 Law  │
│ • STATUS: AI_ENGINEERING_READY_LOCAL   │       │ • STATUS: BLOCKED_EXTERNAL (A1–A6)     │
└────────────────────────────────────────┘       └────────────────────────────────────────┘
```

The system is currently marked **`BLOCKED_EXTERNAL`** for both `COMPETITIVE` and `SCHOOL` acceptance tiers. Reaching production school readiness requires executing a focused engineering remediation roadmap.

---

## 2. Prioritized Engineering Roadmap

```mermaid
gantt
    title Production Readiness Roadmap (12-Week Plan)
    dateFormat  YYYY-MM-DD
    section Phase 0: Concurrency & Stability
    Connection Pool & PgBouncer Fix (P0)      :p0_1, 2026-10-01, 7d
    Streaming Upload & Memory Fix (P0)         :p0_2, after p0_1, 7d
    Inference Process Decoupling (P0)          :p0_3, after p0_1, 10d
    section Phase 1: Domain & Pedagogical Calibration
    Step-wise Rubric Partial Credit (P1)       :p1_1, 2026-10-15, 14d
    Prerequisite DAG Normalization (P1)        :p1_2, after p1_1, 10d
    Teacher Workflow Simplification (P1)       :p1_3, after p1_2, 10d
    section Phase 2: Regulatory & Legal Governance
    Decree 356 Parental Consent Flow (P1)      :p2_1, 2026-11-01, 14d
    Decision 33 High-Risk AI Filing (P1)       :p2_2, 2026-11-01, 21d
    Right-to-Erasure Pipeline (P1)             :p2_3, after p2_1, 7d
    section Phase 3: Resilience & Pilot Verification
    OpenTelemetry & APM Setup (P2)             :p3_1, 2026-11-15, 10d
    Autovacuum Tuning & Partitioning (P2)      :p3_2, after p3_1, 7d
    Load & Stress Testing (k6 / 50 VU) (P2)    :p3_3, after p3_2, 10d
    Live Pilot School Acceptance Gate          :milestone, 2026-12-20, 0d
```

### Phase 0: Concurrency, Memory & Process Stability (Weeks 1–2) — P0
*Goal: Eliminate fatal operational bottlenecks that cause crashes or downtime under multi-user load.*

1. **Database Connection Pool Expansion & PgBouncer Integration:**
   - Modify [`db.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L10) to make pool sizing dynamic via environment configuration (`settings.database_pool_min=5`, `settings.database_pool_max=30`).
   - Introduce transaction-mode **PgBouncer** in deployment manifests to pool thousands of client connections into a manageable pool of 20–50 PostgreSQL backend connections.
   - Audit transaction boundaries to ensure zero long-running I/O calls hold database connections.
2. **Streaming Uploads in ASGI Middleware:**
   - Refactor `RequestBoundary` in [`main.py`](file:///home/ubuntu/Documents/education/src/khtn/main.py#L46-L55) to eliminate the raw in-memory `bytearray` buffering of 35MB payloads.
   - Implement true streaming multipart form parsing (`python-multipart` with `SpooledTemporaryFile`), capping in-memory buffer at 64KB per upload.
3. **Decouple CPU-Heavy ML Inference:**
   - Remove CPU-heavy PyTorch / DeBERTa inference from the main web server process.
   - Package the DeBERTa scoring model into a standalone inference worker (e.g. using ONNX Runtime with quantization or Triton Inference Server) communicating over a lightweight internal HTTP/gRPC interface.
4. **Graceful Retry Handling for PostgreSQL Lock Timeouts:**
   - Catch Postgres error code `55P03` (`lock_not_available`) and deadlocks (`40P01`) in FastAPI exception handlers, returning a structured HTTP 503 response with `Retry-After: 1` header instead of a fatal 500 error.

---

### Phase 1: Domain & Pedagogical Calibration (Weeks 3–5) — P1
*Goal: Align scoring and curriculum logic with authentic Vietnamese educational realities.*

1. **Rubric Step-Wise Partial Credit Decomposition:**
   - Overhaul the scoring pipeline in [`semantic_evaluator.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/semantic_evaluator.py) to replace holistic NLI entailment with explicit criterion decomposition.
   - Award discrete partial marks (*điểm thành phần* - 0.25, 0.5, 0.75, 1.0) based on isolated formula checks, substitution checks, and unit verifications.
   - Fix the P1 multicriterion bug identified in `scoring-competitiveness-plan-20260912.md` where a valid formula loses 100% of its credit due to an incorrect sibling clause.
2. **Knowledge Graph Alignment to GDPT 2018 Outcomes:**
   - Re-index the curriculum DAG in `curriculum_concepts` strictly against the official GDPT 2018 Learning Outcomes (*Yêu cầu cần đạt*), using the unified "Kết nối tri thức" textbook series (Decision 3588/QĐ-BGDĐT) as primary reference.
   - Replace the fragile string split on `' · '` in [`curriculum.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/curriculum.py#L66-L70) with a typed, schema-validated JSON payload.
3. **Teacher UI Cognitive Friction Reduction:**
   - Design a "Quick Review" mode in `web/teacher_review.js` allowing teachers to batch-approve high-confidence AI scoring suggestions with one click, while routing ambiguous submissions to a focused manual review queue.

---

### Phase 2: Regulatory & Legal Governance (Weeks 6–8) — P1
*Goal: Ensure total legal safety under Vietnamese privacy and artificial intelligence laws.*

1. **Parental Consent Architecture (Law 91/2025/QH15 & Decree 356/2025/NĐ-CP):**
   - Add database schema migrations modeling the `guardian` entity, linking parents/guardians to student records with recorded digital consent timestamps.
   - Implement verifiable parental consent workflows before student data collection begins.
2. **Right-to-Erasure Pipeline:**
   - Extend [`036_data_review_withdrawal.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/036_data_review_withdrawal.sql) to provide automated data scrubbing across:
     * Student submission texts and uploaded exam images in object storage.
     * Derived text passages and search indexes.
     * Evaluator audit logs and cached embeddings.
   - Preserve anonymized statistical totals so historical class averages remain intact without retaining personally identifiable information (PII).
3. **High-Risk AI Dossier & MOET Filing (Decision 33/2026/QĐ-TTg):**
   - Author a comprehensive Algorithmic Transparency Dossier documenting model weights lineage, training data sources, bias evaluations across Vietnamese linguistic regions, and human-in-the-loop override guarantees.
   - File preliminary documentation with pilot school leadership and local Department of Education and Training (DOET / Sở GD&ĐT) authorities.

---

### Phase 3: Operational Resilience & Pilot Verification (Weeks 9–12) — P2
*Goal: Prepare infrastructure for real-world school operations, monitoring, and scaling.*

1. **Observability & OpenTelemetry Instrumentation:**
   - Instrument FastAPI routes, database transactions, worker jobs, and external provider calls with OpenTelemetry spans and trace context propagation.
   - Expose Prometheus metrics:
     * `khtn_db_pool_available_connections`
     * `khtn_db_transaction_duration_seconds`
     * `khtn_worker_outbox_lag_seconds`
     * `khtn_inference_request_duration_seconds`
2. **PostgreSQL Table Partitioning & Autovacuum Tuning:**
   - Partition `audit_events`, `idempotency_records`, and `telemetry_events` by month (`RANGE (created_at)`).
   - Configure custom autovacuum thresholds on `durable_jobs` and `outbox_scoring_intents`:
     ```sql
     ALTER TABLE durable_jobs SET (
       autovacuum_vacuum_scale_factor = 0.05,
       autovacuum_vacuum_cost_limit = 1000
     );
     ```
3. **Concurrent Load & Chaos Testing:**
   - Build a realistic load test script (using **k6** or **Locust**) simulating:
     * 50 concurrent students starting a quiz at 08:00 AM.
     * Periodic autosave drafts every 30 seconds.
     * Final submissions submitted within a 3-minute window.
     * 3 teachers concurrently grading, reviewing lesson plans, and exporting reports.
   - Target SLA: p95 latency $< 500\text{ms}$, zero connection timeouts, zero 500 errors.

---

## 3. Recommended Architectural Decision Records (ADRs)

To formalize these critical architectural transitions, the engineering team must author the following ADRs:

| ADR Number | Title | Scope & Decision |
|---|---|---|
| **ADR 0003** | *Streaming Multipart Uploads and Direct-to-S3 Storage Pipeline* | Replace whole-body ASGI bytearray buffering with chunked streaming to temporary disk files or direct S3 pre-signed upload URLs. |
| **ADR 0004** | *Decoupled Inference Architecture via Standalone Model Serving* | Isolate PyTorch DeBERTa models into a dedicated inference service (ONNX Runtime / Triton) to eliminate web process memory bloat. |
| **ADR 0005** | *Transaction Connection Pooling and PgBouncer Integration* | Introduce PgBouncer in transaction-pooling mode and make in-app connection pool sizes dynamically configurable. |
| **ADR 0006** | *High-Risk Educational AI Compliance and Human-in-the-Loop Safeguards* | Establish architectural boundaries ensuring all AI scoring remains strictly advisory, satisfying Decision 33/2026/QĐ-TTg. |

---

## 4. Pilot Acceptance Gate Checklist ("School Ready" Gauntlet)

Before deploying this software to a single real teacher or student in a Vietnamese school, the technical lead and product manager must sign off on the following acceptance criteria:

- [ ] **Capacity Verification:** System sustains 50 concurrent active users with p95 response time $< 500\text{ms}$ and 0% dropped connections over a 30-minute test run.
- [ ] **Memory Isolation:** Container RSS memory remains under 1.5GB when 10 simultaneous 25MB PDF exam sheets are uploaded.
- [ ] **Scoring Accuracy & Safety:** No student answer receives zero credit for a valid formula due to sibling clause contradiction (P1 bug verified resolved).
- [ ] **Network Resilience:** Student exam drafts autosave gracefully over simulated 3G mobile networks (300ms latency, 5% packet loss) without data loss.
- [ ] **Data Protection Compliance:** Parent consent capture is live; right-to-erasure test scrubs all student PII while preserving historical class metrics.
- [ ] **Legal Authorization:** Written consent and data processing agreement signed with the pilot school principal in accordance with Law 91/2025/QH15.
- [ ] **Teacher Time Savings Proof:** Time-motion test demonstrates that reviewing a 30-student quiz digitally is at least 30% faster than manual pen-and-paper grading.

