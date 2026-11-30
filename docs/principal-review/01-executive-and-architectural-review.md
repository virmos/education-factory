# 01. Executive & Architectural Review

**Author:** Principal Systems Architect & Engineering Lead  
**Scope:** Architecture, Structural Boundaries, Modularity, and Systemic Risk  
**Target Repository:** `khtn-evidence-assistant`  

---

## 1. Context & Architectural Evolution

The KHTN Evidence Assistant represents an evolution from a monolithic single-file prototype (`server.py`, ~69KB, utilizing in-memory dictionaries and SQLite) into a layered, modular MVC-style architecture under [`src/khtn`](file:///home/ubuntu/Documents/education/src/khtn).

```mermaid
flowchart TD
  subgraph Client_Tier [Client Tier]
    TeacherUI[Teacher Browser - PWA / Desktop]
    StudentUI[Student Assessment Browser]
  end

  subgraph API_Edge [API Gateway & Edge Protection]
    Boundary[RequestBoundary Middleware\nOrigin, Length, CSP, Memory Buffer]
    AuthLayer[OIDC / Session Auth\nPrincipal Resolution]
  end

  subgraph Modular_Core [Modular Application Monolith]
    API[FastAPI Thin Routers\n/api/v1/*]
    AppService[Application Services\nExports, Scoring, Lessons]
    Domain[Domain Core\nCurriculum DAG, Evidence, Claims, Pedagogy]
    Gov[Governance & Acceptance\nAI Gates, Scope Isolation]
  end

  subgraph Data_Tier [Persistence & Storage Tier]
    PG[(PostgreSQL 16+\nRLS, 36 Migrations, Triggers)]
    ObjStore[(Object Storage\nStaging / S3 Artifacts)]
  end

  subgraph Asynchronous_Tier [Asynchronous Worker Subsystem]
    Worker[khtn.worker & lesson_worker\nLeased Job Claim SKIP LOCKED]
    Outbox[Durable Outbox\nScoring, Exports, Vendor]
    Inference[Bounded AI Adapter\nmDeBERTa / OpenAI Responses]
  end

  TeacherUI -->|JSON / HTTPS| Boundary
  StudentUI -->|JSON / HTTPS| Boundary
  Boundary --> AuthLayer
  AuthLayer --> API
  API --> AppService
  AppService --> Domain
  Domain --> Gov
  AppService --> PG
  Worker -->|Poll Leases| PG
  Worker --> ObjStore
  Worker --> Inference
```

### Key Milestones Achieved
1. **Migration to PostgreSQL with Strict Schema Controls:** 36 progressive migration files (`001_foundation.sql` through `036_data_review_withdrawal.sql`) enforcing foreign keys, composite tenant keys `(tenant_id, id)`, cryptographic SHA-256 checks, and immutability triggers.
2. **Domain-Driven Design (DDD) Bounded Contexts:** Clear separation between `domain/` (pure business logic, free of web/transport imports), `application/` (orchestration, workflows), `api/` (Pydantic schemas, HTTP status codes), and `persistence/` (SQL execution, connection pooling).
3. **Formal Governance & Synthetic Gauntlet:** Incorporation of offline evaluation frameworks (`scoring_policy_v2.json`, `data-correctness-usability-status-20260914.md`), proving 156/156 synthetic scenarios in local test environments.

---

## 2. Deep Architectural Strengths

### 2.1 Defense-in-Depth Multi-Tenancy
The system implements multi-tenancy at the database engine level via PostgreSQL Row-Level Security (RLS) ([`002_authorization.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/002_authorization.sql#L13-L17)). In [`Database.open()`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L18-L24), the application verifies at boot that the runtime role is strictly forbidden from having `SUPERUSER` or `BYPASSRLS` privileges, and owns no tables.

Every transaction executes:
```sql
SELECT set_config('app.tenant_id', %s, true);
SELECT set_config('app.actor_id', %s, true);
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '2s';
```
The third parameter `true` scopes the configuration strictly to the local transaction block, preventing setting contamination across pooled connection reuse.

### 2.2 Immutability by Design
Crucial entities such as question rubrics ([`023_student_adaptive_assessments.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/023_student_adaptive_assessments.sql#L44-L47)), curriculum packets, and classroom profile revisions are physically prevented from being updated or deleted by PostgreSQL triggers:
```sql
CREATE OR REPLACE FUNCTION reject_rubric_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'question_rubrics revisions are immutable' USING ERRCODE='55000'; END $$;
CREATE TRIGGER question_rubrics_immutable BEFORE UPDATE OR DELETE ON question_rubrics
  FOR EACH ROW EXECUTE FUNCTION reject_rubric_mutation();
```
Updates require an explicit increment in `revision`, leaving historical audit trails intact.

### 2.3 Optimistic Lease Fencing in Asynchronous Jobs
In [`jobs.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py#L72-L86), the worker uses a fencing token pattern:
- Worker claims a job with `UPDATE durable_jobs SET state='RUNNING', lease_token=uuid4(), lease_until=now()+interval '120s' ... FOR UPDATE SKIP LOCKED`.
- Before publishing results, `fence(c, job)` verifies that the current database row still holds the identical `lease_token` and `lease_until > now()`.
- If a slow worker stalls (e.g., long GC pause or external AI latency) and its lease expires, another worker can claim the job; the stalled worker is blocked on publication with `LEASE_LOST (409)`.

### 2.4 Prompt Injection Boundary
In [`semantic_evaluator.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/semantic_evaluator.py#L25-L66), untrusted student input is stripped of dangerous instruction phrases and wrapped in strict structural delimiters (`<student_untrusted_response>...</student_untrusted_response>`) before prompting LLMs or classifiers, neutralizing direct prompt override attacks.

---

## 3. Critical Architectural Tensions & Flaws

Despite these strengths, there are significant architectural tensions that threaten production scalability, reliability, and maintainability.

### 3.1 Synchronous Web Threadpool vs. Connection Pool Chokepoint
- **The Design:** FastAPI route handlers are declared as synchronous `def` functions (e.g. [`submissions.py`](file:///home/ubuntu/Documents/education/src/khtn/api/submissions.py#L38), [`evidence.py`](file:///home/ubuntu/Documents/education/src/khtn/api/evidence.py)).
- **The Bottleneck:** Starlette routes synchronous functions to `anyio.to_thread.run_sync`. Meanwhile, [`Database`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L10) initializes `psycopg_pool.ConnectionPool` with `min_size=1, max_size=6, timeout=5`.
- **The Failure Mode:** When 30 concurrent students submit assessment answers, 24 worker threads block on `pool.connection(timeout=5)`. After 5 seconds, any thread unable to obtain a connection crashes with a timeout. Furthermore, if any query hits `lock_timeout='2s'`, requests cascade into 500 errors. 
- **Verdict:** An active connection pool of 6 is suitable only for single-user local debugging. For a school cohort of 200–500 active users, this architecture will collapse under concurrency.

### 3.2 Whole-Body In-Memory Buffering in Middleware
- **The Code:** [`RequestBoundary.__call__`](file:///home/ubuntu/Documents/education/src/khtn/main.py#L46-L55) reads the entire HTTP request into a memory `bytearray`:
  ```python
  body = bytearray()
  while True:
      message = await receive()
      body.extend(message.get("body", b""))
      if len(body) > body_limit:
          return await reject(413, "BODY_TOO_LARGE", "Yêu cầu quá lớn.")
  ```
- **The Impact:** For PDF paper imports (`/api/v1/library/documents`), `body_limit` is set to **35MB**.
- **The Risk:** If 10 teachers concurrently upload scanned 20MB test books or student exam sheets, the Python process allocates **350MB to 500MB of unmanaged heap RAM** purely in Starlette ASGI middleware before request routing begins. Under container resource limits (e.g., 1GB–2GB RAM), this is an instantaneous Out-Of-Memory (OOM) kill trigger.

### 3.3 Dual-Write Consistency: PostgreSQL vs. Object Storage
- **The Pattern:** Documents are uploaded, staged into PostgreSQL `BYTEA` columns (`paper_import_objects.content`), and later handed off to remote object storage or processed via subprocesses.
- **The Trade-off:** Storing large binary objects (PDFs, multi-page exam scans) in PostgreSQL causes massive WAL (Write-Ahead Logging) write amplification, bloats PostgreSQL shared buffers, degrades vacuum performance, and causes database backup sizes to explode.
- **Missing Architecture:** True direct-to-S3 pre-signed upload URLs with asynchronous webhook notification and two-phase database commitment.

### 3.4 Outbox Polling vs. Event-Driven Scheduling
- In [`worker.py`](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L286-L310), the worker runs in an infinite polling loop with `stop.wait(0.5)`.
- It iterates across tenant IDs sequentially: `for tenant in args.tenant: run_once(...); run_scoring_once(...); ...`.
- **The Issue:** This design suffers from:
  1. **Tenant Unfairness:** If Tenant A has 1,000 pending scoring intents, Tenant B starves behind Tenant A in single-threaded worker loops.
  2. **Database Polling Burn:** Polling tables with `SKIP LOCKED` every 500ms across multiple idle tenants burns CPU cycles and generates continuous read queries in PostgreSQL.
  3. **No Dynamic Sharding:** Workers cannot easily be auto-scaled across Kubernetes pods without manual coordination of tenant lists.

---

## 4. Systemic Failure Mode Analysis

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        SYSTEMIC FAILURE MODES                           │
└─────────────────────────────────────────────────────────────────────────┘
   │
   ├─► [1. DB Pool Exhaustion]
   │    • 6 connections max in pool
   │    • 30 concurrent HTTP clients -> ConnectionPool timeout after 5s
   │    • Cascading 500 / 503 HTTP responses across entire school
   │
   ├─► [2. Memory Pressure / OOM]
   │    • 35MB raw bytearray buffer in ASGI middleware
   │    • Concurrent PDF / Paper upload -> Heap spikes -> Process OOM killed
   │
   ├─► [3. Heuristic Curriculum Brittle Failures]
   │    • String splitting on ' · ' in curriculum.py
   │    • Inadvertent student or teacher text formatting crashes parsing
   │
   ├─► [4. Synchronous Subprocess Execution]
   │    • Paper OCR / extraction invokes external CLI subprocess synchronously
   │    • CPU saturation on web/worker node freezes FastAPI event loop
   │
   └─► [5. Legal Compliance Deadlock]
        • Automated scoring classified under Decision 33/2026/QĐ-TTg
        • Pilot deployment without certified conformity risks legal sanctions
```

---

## 5. Technology Stack Assessment

| Component | Current Technology | Principal Engineer Assessment | Recommendation |
|---|---|---|---|
| **Web Framework** | FastAPI 0.116.1 + Starlette | Good choice for schema validation and OpenAPI, but synchronous route definitions block worker threads. | Convert I/O-bound routes to `async def` with `AsyncConnectionPool`, or increase threadpool bounds and connection pool capacity. |
| **Database Driver** | Psycopg 3.2.9 (`psycopg[binary,pool]`) | Premier Python PostgreSQL driver with native binary protocol and connection pooling. Pool sizing is misconfigured. | Tune `min_size=10, max_size=50` per replica; use PgBouncer for transaction-level connection multiplexing. |
| **Relational Store** | PostgreSQL 16+ | Excellent choice. RLS, JSONB, CTEs, and trigger support are utilized effectively. | Add table partitioning for audit/telemetry logs; purge or offload large binary columns. |
| **Object Storage** | Local filesystem / simulated Boto3 | Fragile for multi-node production clusters. | Mandate S3/MinIO compatible object store with pre-signed client uploads. |
| **ML Inference** | Local PyTorch mDeBERTa / HTTP LLM | High compute and memory footprint if co-located with web server. | Decouple ML inference into dedicated Triton Inference Server or Ray Serve workers with GPU acceleration. |
| **Document Processing** | PyMuPDF (fitz) + ReportLab | Fast, C-based PDF rendering, but prone to memory leaks if processing corrupt PDFs in-process. | Isolate PDF and image processing in sandboxed, memory-capped worker processes. |

---

## 6. Risk Taxonomy

### Critical Severity (P0)
- **Database Pool Starvation:** `max_size=6` will drop connections under basic classroom usage.
- **Middleware Memory Bloat:** Unbounded bytearray concatenation for 35MB uploads risks fatal OOM.
- **Regulatory Exposure:** Non-MCQ scoring without Ministry of Education AI classification.

### High Severity (P1)
- **Sequential Tenant Polling:** Worker loop processes tenants sequentially without fair share queues.
- **Binary Data in Relational WAL:** Large file contents in `paper_import_objects` degrades database throughput.
- **String Delimiter Heuristics:** Reliance on `' · '` parsing in [`curriculum.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/curriculum.py#L66-L70) is prone to silent data corruption.

### Medium Severity (P2)
- **Lack of Distributed Tracing:** Audit events record `request_id`, but there is no OpenTelemetry propagation across async workers and provider gateways.
- **Missing Zero-Downtime Migration Policy:** 36 sequential SQL migrations lack rollback scripts (`down.sql`) and backward-compatible blue/green schema migration plans.

