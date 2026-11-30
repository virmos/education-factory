# 03. System Architecture & Distributed Design Questions

**Author:** Principal Systems Architect & Engineering Lead  
**Scope:** Distributed Patterns, Transaction Boundaries, Outbox Mechanics, Concurrency, and System Architecture  
**Target Repository:** `khtn-evidence-assistant`  

---

## 1. System Architecture Deep-Dive

The KHTN Evidence Assistant is structured as a **modular monolith** with independent asynchronous worker processes. It deliberately avoids microservices and Kubernetes orchestration overhead, consolidating relational metadata, evidence ledgers, and job queues into PostgreSQL.

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                            MODULAR MONOLITH CORE                                 │
│                                                                                  │
│   FastAPI Web Process(es)                       Asynchronous Worker Process(es)  │
│  ┌───────────────────────┐                     ┌──────────────────────────────┐  │
│  │ HTTP Request Handlers │                     │ Leased Job Poller            │  │
│  │ Pydantic Validation   │                     │ FOR UPDATE SKIP LOCKED       │  │
│  └──────────┬────────────┘                     └──────────────┬───────────────┘  │
│             │                                                 │                  │
│             ▼                                                 ▼                  │
│  ┌───────────────────────┐                     ┌──────────────────────────────┐  │
│  │ Application Services  │                     │ Worker Orchestration         │  │
│  │ (Command Idempotency) │                     │ (Lease Fencing, Retries)     │  │
│  └──────────┬────────────┘                     └──────────────┬───────────────┘  │
│             │                                                 │                  │
│             ▼                                                 ▼                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐     │
│  │                             Domain Core                                 │     │
│  │   Curriculum Graph • Scoring Rules • Evidence Ledger • Pedagogy         │     │
│  └──────────────────────────────────┬──────────────────────────────────────┘     │
│                                     │                                            │
└─────────────────────────────────────┼────────────────────────────────────────────┘
                                      │
                   ┌──────────────────┴──────────────────┐
                   ▼                                     ▼
        ┌──────────────────────┐              ┌──────────────────────┐
        │  PostgreSQL 16+ RLS  │              │ S3 / Object Storage  │
        │  (Transactional DB   │              │ (Immutable PDF/Docx  │
        │   & Durable Outbox)  │              │  Originals & Blobs)  │
        └──────────────────────┘              └──────────────────────┘
```

---

## 2. Distributed Architecture Evaluation

### 2.1 The Transactional Outbox & Leased Worker Pattern
The system avoids external message brokers (RabbitMQ, Kafka, Redis) in favor of a PostgreSQL-backed **Transactional Outbox** pattern ([`jobs.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py), [`worker.py`](file:///home/ubuntu/Documents/education/src/khtn/worker.py)):
- **Enqueuing:** Application mutations write business state (e.g. `student_submissions`) and outbox records (`outbox_scoring_intents`, `durable_jobs`) in the **same atomic database transaction**.
- **Claiming:** Independent worker processes poll the outbox using `SELECT ... FOR UPDATE SKIP LOCKED`, claim a batch, increment an `attempts` counter, and set a monotonic `lease_until` timestamp.
- **Fencing:** On completion, before committing results, [`fence(c, job)`](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py#L72-L86) locks the job row to verify that the worker still holds the lease token and that `lease_until > now()`.

### 2.2 Dual-Store Consistency (PostgreSQL + Object Storage)
In [`docs/adr/0002-teacher-library-saas.md`](file:///home/ubuntu/Documents/education/docs/adr/0002-teacher-library-saas.md#L126-L148), the architecture addresses document storage for school textbooks and teacher materials (estimated at 600GB across 100 schools).
- **Staging vs. Remote:** Raw file bytes are initially received and staged in PostgreSQL before being transferred to private object storage.
- **Tombstones & Deletion Head:** Physical object deletion uses monotonic event IDs in a deletion ledger ([`022_library_deletion_heads.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/022_library_deletion_heads.sql)), ensuring backup restorations cannot accidentally resurrect deleted documents.

### 2.3 Provider Admission Gateway & Circuit Breaking
In [`provider.py`](file:///home/ubuntu/Documents/education/src/khtn/library/provider.py) and [`021_library_provider_admission.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/021_library_provider_admission.sql), calls to external LLM providers (e.g., OpenAI Responses, DeBERTa inference) pass through a central database admission gate:
- Limits: 8 global in-flight calls, 2 concurrent calls per school, 60 calls/minute, and 4.56M reserved tokens/minute.
- Fast backpressure: If quotas are exhausted, `CapacityWait` puts the job back into `RETRY` state with exponential backoff without burning worker attempts or charging false usage receipts.

---

## 3. Principal Engineer System Architecture Questions

The following questions evaluate whether the distributed system design can survive high-concurrency production deployments without data corruption, split-brain conditions, or service collapse.

### Category A: Modular Monolith vs. Distributed Boundaries

1. **Failure Domain Blast Radius in the Shared Monolith:**
   > In [`create_app`](file:///home/ubuntu/Documents/education/src/khtn/main.py#L110-L140), all routers (`library`, `questions`, `submissions`, `evaluations`, `lesson_plans`, `algorithm_lab`, `exports`) run inside a single FastAPI ASGI instance sharing one database connection pool. If an administrative teacher triggers an export of 500 student report cards or a heavy lesson plan generation batch, it can consume all available database connections and CPU cores, degrading interactive response times for students currently typing exam answers. Why are batch-generation and student-facing assessment APIs hosted in the same runtime failure domain rather than split into distinct deployables or isolated process pools?

2. **Domain Boundary Purity vs. SQL Leakage:**
   > Architectural documentation claims strict DDD boundaries where the domain has zero knowledge of transport or persistence. However, across `src/khtn/domain/`, numerous functions take raw database connection cursors `c` as direct parameters (e.g. `recommend(c, tenant_id, ...)` in [`adaptive_recommender.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/adaptive_recommender.py#L92), `_observations(c, actor, ...)` in [`curriculum.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/curriculum.py#L45)). Why is raw SQL query execution coupled directly inside domain modules rather than behind clean Repository pattern interfaces? How can domain logic be unit-tested without a live PostgreSQL database?

3. **Subprocess Isolation & Process Zombie Risks:**
   > In [`worker.py`](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L89), paper extraction invokes external CLI processes synchronously: `result, identity = paper.run_extraction_subprocess(request)`. If the subprocess hangs on a malformed PDF or consumes 100% CPU during image binarization, what prevents it from holding the worker thread indefinitely? Where are the OS-level cgroups, CPU quotas, memory limits, and SIGKILL timeout boundaries enforced for these subprocesses?

---

### Category B: Transactional Outbox, Leasing & Fencing Mechanics

4. **The Split-Brain Publication Window:**
   > Consider the fencing mechanism in [`jobs.fence(c, job)`](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py#L72-L86):
   > ```python
   > with db.transaction(actor) as c:
   >     jobs.fence(c, job)
   >     publish_export(c, actor, job["id"], ...)
   >     jobs.finish(c, job, "READY")
   > ```
   > If an external export write (e.g., uploading the rendered PDF to S3 or calling an external vendor API) occurs **before** the final database transaction, a slow worker whose lease expired might have already performed the external write before `fence()` rejects the database update. How does the architecture ensure idempotency and prevent duplicate remote writes when a lease is lost during an external I/O call?

5. **`FOR UPDATE SKIP LOCKED` Scalability Knee:**
   > Both [`jobs.claim()`](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py#L29-L34) and [`_claim_scoring()`](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L129-L133) run `SELECT ... FOR UPDATE SKIP LOCKED` on `durable_jobs` and `outbox_scoring_intents`. When a school district with 100 schools executes 50 concurrent worker instances polling every 500ms, this generates 100 polling transactions per second on the primary database, even when queues are completely empty. At what concurrency level does WAL lock contention and transaction ID wrap-around become a bottleneck on the Postgres primary? Why has a notification mechanism (such as PostgreSQL `LISTEN/NOTIFY`) not been implemented to eliminate idle busy-waiting?

6. **Worker Crash Recovery & Lease Orphan Staleness:**
   > In [`worker.py`](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L240-L256), `reconcile_orphaned_scoring_jobs()` resets `PROCESSING` jobs whose leases expired back to `PENDING`. However, `SCORING_LEASE_SECONDS` is set to 180 seconds (3 minutes). If a worker crashes mid-scoring during a live exam, the student's submission remains stuck in `SCORING` state for up to 3 minutes before recovery. Is a 3-minute stalling window acceptable for an interactive student exam experience?

---

### Category C: Data Handoff, Storage Tiering & Object Durability

7. **The Two-Phase Commit Problem in Large File Ingestion:**
   > When a teacher uploads a 25MB scanned document, it is stored in PostgreSQL `paper_import_objects.content` before a background job transfers it to object storage. If the worker crashes after writing the object to S3 but before committing the database transaction that updates the file status and clears the staging table, the S3 object becomes orphaned. Conversely, if S3 fails, the database retains the large blob. Where is the two-phase reconciliation process that audits orphaned remote blobs against database records?

8. **Deletion Ledger Replay & Backup RPO/RTO Inconsistencies:**
   > In [`ADR 0002`](file:///home/ubuntu/Documents/education/docs/adr/0002-teacher-library-saas.md#L148-L173), a monotonic event ID and deletion ledger are used to prevent deleted files from being resurrected upon restoring an older database snapshot. If an operator restores a 24-hour-old database backup following a disaster, but the S3 object store was NOT restored (or vice versa), how does the system detect and resolve the divergence between PostgreSQL metadata and physical S3 object existence without throwing 500 errors to users?

9. **Object Immutability vs. Right to Erasure:**
   > Documents are stored under immutable keys derived from SHA-256 hashes. If a student or teacher exercises their right to erasure under Law 91/2025/QH15 (GDPR-equivalent Article 17), but their handwritten work or biometric photo has been chunked, embedded, and indexed across multiple passage records, how does the system physically trace and delete all derivative chunks and vector representations while maintaining cryptographic ledger consistency?

---

### Category D: Provider Gateway, Admission Controls & Fail-Closed Safety

10. **Global Rate-Limiting Lock Serialization:**
    > In [`021_library_provider_admission.sql`](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/021_library_provider_admission.sql), the shared provider admission controller uses a PostgreSQL table row lock and advisory locks to serialize rate-limiting counters across all application nodes. Does this row-level lock become a centralized serialization chokepoint when dozens of worker processes concurrently request inference permits? What is the measured lock wait latency under peak load?

11. **Fail-Closed vs. High Availability in School Exam Scenarios:**
    > The architectural philosophy emphasizes "fail-closed": if external AI inference fails, times out, or returns mismatched schemas, the job fails or abstains ([`provider.py`](file:///home/ubuntu/Documents/education/src/khtn/library/provider.py#L53-L75)). In a high-stakes 45-minute midterm exam, if an external LLM API experiences an outage, 100% of student non-MCQ submissions will fail into `SCORING_DELAYED` or `NEEDS_REVIEW`. Is there an automated, seamless fallback to the deterministic lexical evaluator that allows students and teachers to proceed without system lockup?

12. **Token Envelope Safety & Adversarial Extraction:**
    > The provider adapter reserves a conservative 760,000-token envelope and caps outgoing payloads at 64,000 UTF-8 bytes ([`provider.py`](file:///home/ubuntu/Documents/education/src/khtn/library/provider.py#L86)). What happens if a teacher uploads a malicious or densely formatted textbook excerpt designed to maximize output tokens, causing the model to exceed its output quota mid-generation? How does the parser handle truncated JSON streams from the provider without throwing unhandled exceptions?

---

### Category E: Multi-Tenancy, Caching & Replicated Reads

13. **Connection Pooling & RLS Session Variable Leakage:**
    > The application relies on `current_setting('app.tenant_id', true)` for RLS. The second argument `true` ensures the setting is local to the current transaction. However, what guarantees exist that every single database interaction occurs strictly within an active `with db.transaction(principal):` block? If any developer accidentally executes a query directly on `pool.connection()` without setting `app.tenant_id`, does the query fail closed (returning 0 rows), or does it inherit a previously unset or stale session setting?

14. **Read Replicas & RLS Policy Enforcement:**
    > If read replicas are introduced to offload analytical queries (such as class-wide concept trends over 100,000 student results), read-only transactions must still execute `SET LOCAL app.tenant_id = ...`. In standard PostgreSQL replication, executing `SET LOCAL` is permitted in read-only transactions, but connection pooling proxies (like PgBouncer in transaction pooling mode) can discard session parameters or introduce replication lag. How will the system maintain read-your-writes consistency for student submissions across read replicas?

15. **Cross-Tenant Entity Reference Attack Surfaces:**
    > In APIs accepting composite references (e.g. `assignment_id`, `question_id`, `student_id`), the database enforces composite foreign keys `FOREIGN KEY (tenant_id, question_id) REFERENCES questions(tenant_id, id)`. However, if an API endpoint receives an ID from Tenant A and an ID from Tenant B in the same payload, does the application-level validation reject the mismatched tenant references before attempting database execution, or does it rely solely on Postgres constraint violations?

