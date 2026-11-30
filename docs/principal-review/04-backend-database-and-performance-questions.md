# 04. Backend, Database & Performance Questions

**Author:** Principal Systems Architect & Engineering Lead  
**Scope:** Backend Code Quality, PostgreSQL Performance, Concurrency Internals, and Runtime Profiling  
**Target Repository:** `khtn-evidence-assistant`  

---

## 1. Backend & Database Engineering Analysis

The backend codebase exhibits high architectural discipline (typed Pydantic schemas, explicit SQL statements without heavy ORM magic, and transaction boundaries). However, from a **database engineering and low-level runtime perspective**, several architectural choices will cause severe degradation or outright failure under production workloads.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                       THREADPOOL & CONNECTION CONTENTION                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│   FastAPI Web Requests (e.g. 50 concurrent students submitting an exam)         │
│     │   │   │   │   │   │   │   │   │   │   │   │   │   │   │   │   │   │       │
│     ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼   ▼       │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │ Starlette Threadpool (anyio.to_thread.run_sync) - up to 40 threads      │   │
│   └────────────────────────────────────┬────────────────────────────────────┘   │
│                                        │                                        │
│                                        ▼                                        │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │ Psycopg3 ConnectionPool: min_size=1, max_size=6, timeout=5s             │   │
│   │                                                                         │   │
│   │  [ Conn 1 ] [ Conn 2 ] [ Conn 3 ] [ Conn 4 ] [ Conn 5 ] [ Conn 6 ]       │   │
│   └────────────────────────────────────┬────────────────────────────────────┘   │
│                                        │                                        │
│       ◄─── 44 threads BLOCKED waiting for connection (timeout=5s) ───►          │
│                                        │                                        │
│                                        ▼                                        │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │ PostgreSQL 16+ Primary (Lock Timeout 2s, Statement Timeout 5s)          │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Core Technical Bottlenecks

### 2.1 Connection Pool Sizing & Thread Starvation
In [`db.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L10-L13):
```python
self.pool = ConnectionPool(
    settings.database_url.get_secret_value(),
    min_size=1,
    max_size=6,
    kwargs={"row_factory": dict_row},
    open=False,
    timeout=5
)
```
- **The Problem:** `max_size=6` is catastrophically low for any web application serving more than 1–2 concurrent users.
- **The Execution Flow:**
  1. A student submits an answer via `POST /assignments/{id}/submit` ([`submissions.py`](file:///home/ubuntu/Documents/education/src/khtn/api/submissions.py#L85)).
  2. The route is declared as synchronous `def submit(...)`, forcing FastAPI to offload execution to Starlette's worker threadpool.
  3. Inside the thread, `with request.app.state.db.transaction(actor) as c:` calls `pool.connection(timeout=5)`.
  4. With 6 connections, if 6 requests take 800ms each (due to schema checks, idempotency verification, and inserting scoring outbox rows), the 7th through 50th concurrent requests queue in memory.
  5. After 5.0 seconds, queued requests raise `PoolTimeout`, returning immediate HTTP 500/503 errors to students during an active exam.

### 2.2 In-Memory Request Buffering in ASGI Middleware
In [`main.py`](file:///home/ubuntu/Documents/education/src/khtn/main.py#L43-L55):
```python
body_limit = 35_000_000 if scope['path'] == '/api/v1/library/documents' else self.settings.max_body_bytes
if size < 0 or size > body_limit:
    return await reject(413, "BODY_TOO_LARGE", "Yêu cầu quá lớn.")
body = bytearray()
while True:
    message = await receive()
    if message["type"] == "http.disconnect":
        return
    body.extend(message.get("body", b""))
    if len(body) > body_limit:
        return await reject(413, "BODY_TOO_LARGE", "Yêu cầu quá lớn.")
    if not message.get("more_body", False):
        break
```
- **Heap Allocation Overhead:** The entire request body is buffered into a Python `bytearray`. Python `bytearray.extend()` repeatedly reallocates memory as chunks stream in.
- **Garbage Collection Pressure:** When a 30MB file completes buffering, it is converted to `bytes(body)` and passed to downstream handlers. This creates two 30MB allocations in memory per upload. Ten simultaneous teacher uploads consume over 600MB of RAM, triggering Python stop-the-world garbage collection pauses and ballooning the container RSS memory footprint.
- **Standard Solution:** Stream multipart uploads directly to disk temporary files (`tempfile.SpooledTemporaryFile`) or stream directly to object storage (S3 multipart upload).

### 2.3 Row-Level Security (RLS) Query Planning Overhead
In [`002_authorization.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/002_authorization.sql#L15-L17):
```sql
CREATE POLICY tenant_scope ON authorization_gates
USING(tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
WITH CHECK(tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
```
- **Function Call per Row Evaluation:** In queries that perform sequential scans or joins across large tables (e.g. `evidence_events` or `student_submissions`), evaluating `current_setting('app.tenant_id', true)::uuid` on every row incurs a CPU penalty.
- **Index Optimization:** While composite indexes starting with `tenant_id` are defined on many tables, several analytical queries (e.g. cross-class trends, prerequisite path lookups) risk falling back to sequential scans if PostgreSQL's cost-based query planner cannot inline the session variable into index scans.

### 2.4 Dead Tuple Churn from Outbox Polling & Immutability
- **The Worker Loop:** The background worker polls `outbox_scoring_intents` and `durable_jobs` every 500ms using `UPDATE ... SET status='PROCESSING', attempts=attempts+1 ... WHERE ... RETURNING *`.
- **Tuple Churn:** In PostgreSQL, every `UPDATE` creates a new row version (MVCC). A queue table subject to hundreds of updates per minute accumulates thousands of dead tuples. Unless PostgreSQL's `autovacuum` is aggressively tuned with custom table-level settings (`autovacuum_vacuum_scale_factor = 0.05`, `autovacuum_vacuum_cost_limit = 1000`), the outbox tables will suffer from index bloat and degraded sequential scan performance.

---

## 3. Principal Engineer Backend Questions

The following questions must be answered by backend engineers, database administrators, and infrastructure leads to guarantee sub-second p95 latency and rock-solid uptime.

### Category A: Connection Pooling, Concurrency & Threading

1. **Async vs. Sync FastAPI Architecture:**
   > Why are I/O-bound database routes declared as synchronous `def` rather than native asynchronous `async def` using `psycopg.AsyncConnectionPool`? With synchronous route definitions, every HTTP request occupies an operating system thread from Starlette's threadpool. What is the measured thread context-switching overhead and memory usage when 200 concurrent clients connect?

2. **Connection Pool Sizing Strategy for Production:**
   > With `max_size=6` in [`db.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L10), how was this number determined? In a production deployment running 4 Uvicorn worker processes behind an Nginx reverse proxy, 4 workers $\times$ 6 connections = 24 total connections. But if one worker experiences a burst of long-running export queries, its 6 connections are instantly exhausted while another worker sits idle. Why is connection pooling managed in-process rather than via an external transaction-level proxy like **PgBouncer**?

3. **Lock Timeout and Deadlock Recovery:**
   > Every transaction sets `lock_timeout='2s'` and `statement_timeout='5s'`. When a transaction hits a lock timeout while waiting on a row lock in `idempotency_records` ([`commands.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/commands.py#L14-L16)), it raises a Postgres exception `55P03` (`lock_not_available`). In [`main.py`](file:///home/ubuntu/Documents/education/src/khtn/main.py#L104-L108), generic exceptions are caught and return a static 500 `INTERNAL_ERROR` with `"retryable": false`. Why is a lock timeout treated as a fatal non-retryable 500 error instead of a retryable 503 or transient 409 conflict?

---

### Category B: Query Performance, Indexing & RLS

4. **RLS Planner Sub-optimality & Prepared Statements:**
   > When using server-side prepared statements with dynamic RLS policies based on `current_setting('app.tenant_id')`, PostgreSQL may generate a generic query plan rather than a custom plan, sometimes failing to use tenant-specific index statistics. Have `EXPLAIN (ANALYZE, BUFFERS)` benchmarks been executed for core queries (`concept-trends`, `student-evaluations`) with 500,000 synthetic rows across 50 tenants to verify that the query planner consistently chooses Index Cond rather than Filter?

5. **JSONB Deep-Query Indexing:**
   > Tables such as `learning_activities` ([`024_lesson_plan_generator.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/024_lesson_plan_generator.sql#L48-L60)) and `pedagogical_recommendations` ([`026_pedagogical_recommendations.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/026_pedagogical_recommendations.sql#L31-L54)) store rich JSONB payloads with database constraints inspecting nested properties (`CHECK (payload->>'setting'=setting)`). Are GIN indexes (or expression B-tree indexes) defined for commonly queried JSONB keys, or does filtering on activity parameters require full table scans of JSONB blobs?

6. **Pagination and Memory Exhaustion in Roster & Evidence APIs:**
   > In [`roster.py`](file:///home/ubuntu/Documents/education/src/khtn/api/roster.py) and [`evidence.py`](file:///home/ubuntu/Documents/education/src/khtn/api/evidence.py), endpoints accept queries without mandatory page size limits or using offset-based pagination. When a school has 1,500 students and 50,000 historical evidence events, what prevents a client from requesting `limit=50000` and loading all rows into Python memory at once? Where is keyset/cursor-based pagination enforced at the repository boundary?

---

### Category C: Memory, Buffering & Subprocess Safety

7. **Streaming Multipart Uploads vs. Bytearray Buffering:**
   > Why does the `RequestBoundary` middleware buffer the entire HTTP request body into memory before handing it off to FastAPI? For large PDF imports (up to 35MB), why is the request not processed as a streaming multipart form (`python-multipart` streaming to disk or S3 directly) to keep memory usage at $O(1)$ constant buffer size (~64KB)?

8. **PyMuPDF Memory Leaks and Sandbox Safety:**
   > The project uses `pymupdf==1.28.2` (MuPDF C-library wrapper) to render and extract text from student PDFs. In production, MuPDF can leak native C memory when processing complex, malformed, or maliciously crafted PDF vector graphics. If PyMuPDF runs inside the main FastAPI or worker process, a native segfault or C memory leak will crash the entire Python interpreter. Why is document extraction not isolated inside sandboxed, disposable worker subprocesses or containerized micro-tasks?

9. **ReportLab Export CPU Starvation:**
   > PDF worksheet and exam rendering uses `reportlab==5.0.1` ([`rendering/worksheet.py`](file:///home/ubuntu/Documents/education/src/khtn/rendering/worksheet.py)). ReportLab PDF generation is purely CPU-bound and executes under Python's Global Interpreter Lock (GIL). When multiple teachers generate PDF worksheets simultaneously, does this CPU-bound rendering monopolize the Python worker process, starving asynchronous event loops or database connection handling?

---

### Category D: Database Maintenance, Bloat & Migration Governance

10. **Autovacuum Tuning for Queue & Outbox Tables:**
    > Both `durable_jobs` and `outbox_scoring_intents` undergo continuous `INSERT`, `UPDATE`, and `DELETE`/terminal-state transitions. What are the specific `ALTER TABLE ... SET (autovacuum_vacuum_scale_factor = ...)` settings configured for these outbox tables? If left at the PostgreSQL default of 20%, a table with 100,000 historical rows requires 20,000 dead tuples before autovacuum triggers, leading to massive index bloat. What is the archival and table partitioning strategy?

11. **Migration Rollback & Zero-Downtime Deployments:**
    > The repository contains 36 forward SQL migrations. If migration 035 fails halfway through deployment in production, or if an application bug forces a rollback to the previous version, how does the team roll back the database? Why are there no matching `down.sql` rollback scripts or contract/expand zero-downtime deployment patterns documented?

12. **Idempotency Record Pruning & WAL Write Amplification:**
    > Every single state-changing API request inserts an entry into `idempotency_records` ([`commands.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/commands.py#L11-L13)) and `audit_events`. Over a single school semester with 1,000 students and 50 teachers, millions of rows will be written. Where is the partitioned retention policy that archives or purges expired idempotency records (older than 24–48 hours) without locking the table?

---

### Category E: Testing, Benchmarking & Production Observability

13. **Synthetic Unit Test Mismatch with Production PostgreSQL:**
    > The test suite boasts 384 passing unit tests in 29 seconds. However, the majority of unit tests run against in-memory mocks, SQLite fixtures, or single-connection disposable PostgreSQL containers with zero concurrent transactions. Where is the concurrent load testing suite (e.g. Locust, k6, or Gatling) demonstrating that the application maintains p95 $< 500\text{ms}$ under 50 concurrent active users on realistic cloud infrastructure (2 vCPU, 4GB RAM)?

14. **Lack of APM & Database Query Metrics:**
    > Operational telemetry in [`telemetry.py`](file:///home/ubuntu/Documents/education/src/khtn/api/telemetry.py) deliberately redacts student data to preserve privacy. However, what telemetry exists for **infrastructure performance**? Where are the Prometheus metrics or OpenTelemetry spans recording connection pool acquisition wait times, database transaction duration, slow SQL queries ($>100\text{ms}$), outbox queue lag, and external AI provider HTTP latency?

15. **DeBERTa PyTorch Serving vs. Process Architecture:**
    > In [`pyproject.toml`](file:///home/ubuntu/Documents/education/src/khtn/pyproject.toml#L26), `torch==2.8.0` and `transformers==4.56.2` are listed under optional ML dependencies, configured to run CPU-only wheels (`pytorch-cpu`). Loading a 12-layer DeBERTa model into CPU memory consumes ~1.5GB of RAM per worker process. If multiple Uvicorn workers or background processes load PyTorch independently, memory usage scales linearly ($N \times 1.5\text{GB}$). Why is the neural scoring model not served via a dedicated, centralized inference endpoint (ONNX Runtime, TorchServe, or Triton) over gRPC/HTTP?

