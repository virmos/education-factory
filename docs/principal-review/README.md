# KHTN Evidence Assistant: Principal Engineer Architectural & Domain Review

**Author:** Principal Systems Architect & Engineering Lead  
**Scope:** Repository `/home/ubuntu/Documents/education` (`khtn-evidence-assistant` v0.2.0)  
**Date:** September 2026  
**Status:** Comprehensive Technical Review & Strategic Architectural Inquiry  

---

## Executive Summary

The **Trợ lý Minh chứng KHTN** (Natural Science Evidence Assistant) is an ambitious, technically sophisticated educational platform tailored to the Vietnamese secondary education landscape (Lower Secondary KHTN - Khoa học Tự nhiên, Grades 6–9, with initial focus on Grade 8 Chemistry, Physics, and Biology integration under the **GDPT 2018** curriculum).

The repository has undergone a significant transformation from a legacy SQLite P0 prototype (`server.py`) to a rigorous modular MVC-shaped FastAPI application under `src/khtn`. The engineering discipline displayed in this codebase is unusually high for early-stage educational software:
- **Defense in Depth:** Multi-tenant Row-Level Security (RLS) bound to session variables with strict non-superuser runtime role checks ([`db.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L18-L24)).
- **Event & Content Immutability:** Revision-controlled entities, cryptographic payload hashing (SHA-256), and PostgreSQL database triggers explicitly preventing mutation on approved rubrics and evidence.
- **Durable Async Mechanics:** Asynchronous outbox and leased job queues utilizing `FOR UPDATE SKIP LOCKED` with explicit fencing tokens and retry backoff ([`jobs.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py#L72-L86)).
- **Fail-Closed Governance:** Strict provider admission controls, token caps, synthetic/production scope boundaries, prompt injection boundaries (`<student_untrusted_response>`), and offline ML qualification gauntlets (`scoring_policy_v2.json`).

However, as a **Principal Engineer**, evaluating this codebase through the lens of real-world school deployment, enterprise operational resilience, pedagogical effectiveness, and Vietnamese regulatory compliance reveals critical latent risks, architectural bottlenecks, and unvalidated domain premises. 

The system currently exhibits a tension between **hyper-strict formal synthetic qualification** (hundreds of passing deterministic checks in isolated environments) and the **messy operational reality of Vietnamese schools** (intermittent connectivity, uncalibrated teacher grading variance, burst concurrency during exam periods, high-risk AI regulatory classification, and database connection exhaustion).

---

## Review Dossier Navigation

This technical review is organized into five in-depth architectural documents:

```
docs/principal-review/
├── README.md                                              # This executive navigation & overview
├── 01-executive-and-architectural-review.md              # System-wide architectural assessment & risk taxonomy
├── 02-domain-and-pedagogical-architecture-questions.md   # KHTN GDPT 2018, Thông tư 22, legal compliance, & domain questions
├── 03-system-architecture-and-distributed-design-questions.md # Modular monolith, outbox, leasing, consistency, & system questions
├── 04-backend-database-and-performance-questions.md     # PostgreSQL, pooling, async vs sync, memory, & backend questions
└── 05-production-readiness-and-action-plan.md            # Gap analysis, P0-P2 remediation roadmap, & pilot criteria
```

### Document Directory & Reading Order

| Document | Focus Area | Key Themes | Target Audience |
|---|---|---|---|
| [**01. Executive & Architectural Review**](01-executive-and-architectural-review.md) | High-level system architecture, technology stack, and engineering scorecard | Architecture strengths, systemic failure modes, architectural trade-offs, technology stack audit | CTO, VP of Eng, Lead Architects |
| [**02. Domain & Pedagogical Questions**](02-domain-and-pedagogical-architecture-questions.md) | Domain validity, pedagogy, and Vietnamese legal frameworks | KHTN GDPT 2018, Thông tư 22/2021, Công văn 5512, Law 91/2025, Decree 356/2025, Decision 33/2026 (High-risk AI), 15 Domain Questions | Product Managers, Curriculum Specialists, Legal Counsel |
| [**03. System Architecture Questions**](03-system-architecture-and-distributed-design-questions.md) | Distributed system patterns, transaction boundaries, and integrations | Outbox pattern, lease fencing, dual-write consistency, provider admission, fail-closed gates, 15 Architecture Questions | Principal Engineers, Systems Architects, Tech Leads |
| [**04. Backend & Performance Questions**](04-backend-database-and-performance-questions.md) | Database internals, connection pool sizing, runtime concurrency | PostgreSQL pool limits (`max_size=6`), RLS overhead, `SKIP LOCKED` worker queues, Starlette threadpool saturation, PyMuPDF memory leaks, 15 Backend Questions | Senior Backend Engineers, Database Engineers, SREs |
| [**05. Production Readiness & Action Plan**](05-production-readiness-and-action-plan.md) | Operational roadmap and pilot migration path | Synthetic test gauntlet vs live school reality, P0/P1/P2 remediation backlog, required ADRs, Pilot Gauntlet Checklist | Engineering Management, Release Teams |

---

## Architectural Scorecard

| Architectural Pillar | Score (1–5) | Principal Engineer Assessment |
|---|:---:|---|
| **Data Integrity & Immutability** | ⭐⭐⭐⭐⭐ (5/5) | Outstanding. Cryptographic digests, revisioned schemas, database triggers preventing updates on historical rubrics, and robust idempotency keys. |
| **Security & Multi-Tenancy** | ⭐⭐⭐⭐☆ (4/5) | Strong RLS implementation using PostgreSQL session variables; separation of runtime and identity roles; content-free telemetry. Vulnerable to pool-level session leakage if misconfigured. |
| **Distributed Asynchrony & Outbox** | ⭐⭐⭐⭐☆ (4/5) | Well-implemented database outbox with optimistic leasing (`FOR UPDATE SKIP LOCKED`) and fencing tokens. Lacks cross-process distributed tracing and dead-letter queue introspection. |
| **Scalability & Concurrency** | ⭐⭐☆☆☆ (2/5) | Critical bottlenecks. Pool size capped at 6 connections, synchronous `def` endpoints executing on threadpools, whole-file bytearray in-memory buffering in middleware, single-tenant worker round-robin. |
| **Domain & Pedagogical Realism** | ⭐⭐⭐☆☆ (3/5) | Mathematically elegant DAG and heuristic candidate reasoning, but highly susceptible to sparse/noisy classroom data; assumes teachers will review hundreds of granular rubric criteria. |
| **Legal & Regulatory Compliance** | ⭐⭐⭐☆☆ (3/5) | Well-researched awareness of Law 91/2025 and Decree 356, but high operational risk under Decision 33/2026 / Decree 142/2026 regarding High-Risk AI in education. |
| **Observability & Operability** | ⭐⭐⭐☆☆ (3/5) | Redacted telemetry is privacy-preserving, but production operations will be blind without distributed trace IDs, APM query monitoring, and structured JSON logs. |

---

## Immediate P0 Findings (Blockers for Live School Pilots)

1. **Database Connection Pool Starvation:** `Database` pool max size is hardcoded to 6 ([`db.py`](file:///home/ubuntu/Documents/education/src/khtn/persistence/db.py#L10)). A burst of 30 students submitting exam drafts or 5 concurrent teachers generating lesson plans will completely exhaust the pool, triggering 503 errors within 5 seconds.
2. **In-Memory Request Buffering of Large Documents:** `RequestBoundary` middleware buffers up to 35MB payloads in raw Python `bytearray` in heap memory ([`main.py`](file:///home/ubuntu/Documents/education/src/khtn/main.py#L43-L54)). Concurrent uploads of scanned exam papers will cause memory pressure and potential OOM restarts on containerized hosts.
3. **Synchronous Database Calls in Starlette Threadpool:** FastAPI routes use synchronous `def` definitions with blocking Psycopg calls. Thread context switching and threadpool saturation under concurrent load will inflate p95 latency well past the 500ms target.
4. **Pedagogical Graph Causality vs Correlation:** Prerequisite traversal (`_paths` in [`curriculum.py`](file:///home/ubuntu/Documents/education/src/khtn/domain/curriculum.py#L17-L42)) assumes a single missing Math 6 prerequisite explains a Grade 8 Chemistry gap. In practice, sparse classroom observation data cannot support causal attribution without severe risk of misguiding teachers.
5. **High-Risk AI Legal Classification Exposure:** Automated submission scoring with DeBERTa NLI and rubric evaluation falls directly under Vietnamese Decision 33/2026/QĐ-TTg regarding automated evaluation/ranking of learners. Operating in a live school without formal regulatory filing and certified conformity assessment presents substantial legal exposure.

