# Round 05 — System architecture and scale

**Verdict**: PASS after fixes
**Lens**: Is the deployment model the smallest correct one, and do the capacity,
latency, media, search, and async claims agree with each other?
**Scope**: `HLD` §5/§11/§12; `ARCHITECTURE` §2–§14; `ALGORITHMS` A11/A14;
`DATA-MODEL` §11; `spec.md` NFR-001/NFR-002.

---

## Findings

### R5-01 — The AI cost model used a workload ten times smaller than the capacity model

**Severity**: P0
**Location**: `ALGORITHMS` A14; `HLD` §11
**Claim**: The capacity model assumed 20,000 MAU, 160,000 sessions, 1.6M responses,
320,000 scoring calls, and 8,000 photo calls. A14 used 2,000 active learners and
reported 32,000 scoring calls and 800 photo calls. The two tables were presented as
the same plan.

**Evidence**: HLD §11 calculations; A14 `32,000` and `800`; A14 total `$68.80`.

**Why it matters**: A tenfold cost underestimate is a budget failure, and a tenfold
capacity overestimate is an infrastructure failure. The reader cannot tell which
number is the plan.

**Disposition**: **Fixed.** A14 now has two explicit scenarios: a 2,000-learner
pilot and the HLD year-one 20,000 MAU. The year-one row is 320,000 scoring calls,
8,000 photos, and `$328/month` at the same illustrative unit costs. The text states
that a table mixing the two workloads is a defect.

### R5-02 — The HLD said "no Redis" and then listed Redis

**Severity**: P1
**Location**: `HLD` §5.2
**Claim**: The rationale said the first release "deliberately adds no Redis"; the
deployables table included a `redis` row for rate limits and cache. `ARCHITECTURE`
says rate-limit counters live in PostgreSQL.

**Evidence**: HLD §5 caption and §5.2; ARCHITECTURE §4.4.

**Why it matters**: An operator reading the table would provision a service the
design does not need, and the capacity/cost model would be wrong.

**Disposition**: **Fixed.** Removed the Redis row. The deployables are web, worker,
scheduler, Postgres, and object storage only. Rate limits use Postgres counters with
bounded contention; the extraction trigger remains a measured bottleneck.

### R5-03 — Duplicate detection needed an embedding index the architecture deferred

**Severity**: P1
**Location**: `ALGORITHMS` A11; `DATA-MODEL` §11; `ARCHITECTURE` §4.3
**Claim**: A11 used dense embedding cosine and the index table listed HNSW on an
embedding, while the architecture said no vector index in year one and deferred
dense retrieval.

**Evidence**: A11 near-duplicate rules; DATA-MODEL index row; ARCHITECTURE §4.3;
research §3.5.

**Why it matters**: Either the design quietly requires a vector store and an
embedding pipeline, or the duplicate threshold cannot run. A near-duplicate check
that never runs is worse than none because the reviewer trusts it.

**Disposition**: **Fixed.** Year one uses MinHash/Jaccard only (`≥0.85`); the
embedding cosine is deferred with the vector index. Removed the HNSW index row.
The worked example now uses Jaccard values.

### R5-04 — The media CDN could not load under the current CSP

**Severity**: P1
**Location**: `ARCHITECTURE` §7.2; `HLD` §5/§13; `DATA-MODEL` §4.2
**Claim**: The architecture said media is served from object storage/CDN, while the
current CSP is `default-src 'self'; img-src 'self' data:` with no `media-src`. A
cross-origin CDN or bucket hostname would be blocked for both images and video.

**Evidence**: `src/khtn/main.py` CSP header; ARCHITECTURE §7.2; HLD §5 CDN edge.

**Why it matters**: The phenomenon player is the core of the product; a blocked
image is a blank item. Adding a wildcard CSP would weaken every other surface.

**Disposition**: **Fixed.** The first release serves all public derivatives through
a same-origin `/media/*` route that proxies the object store; the document never
names a cross-origin media host. A later separate host requires explicit
`img-src`/`media-src` entries and a security review; wildcards are forbidden. Added
QA-13 to test the actual CSP.

### R5-05 — The design said both "never waits for a model" and "synchronous AI call"

**Severity**: P1
**Location**: `HLD` §5 caption/§8.1; `ARCHITECTURE` §3.1; `LLD` §4.4
**Claim**: HLD §5 said the only synchronous external call on the learner path is the
AI gateway for constructed-response feedback; HLD §8.1 said the learner never waits
for model inference and rubric scoring is queued; LLD §4.4 returns `202` and queues
all rubric items. Three statements, two meanings.

**Evidence**: HLD §5 caption; HLD §8.1; LLD §4.4; NFR-002.

**Why it matters**: A developer could put the model call on the submit request,
violating the latency target and the learner experience.

**Disposition**: **Fixed.** The request path performs no model call for session
delivery, item fetch, or answer save. Rubric scoring and photo interpretation are
worker jobs. An explicit "explain my answer" action may call the gateway with a
3-second timeout; otherwise it returns `202`. HLD §5, HLD §8.1, and ARCHITECTURE
§3.1 now agree.

### R5-06 — Vietnamese search was specified as `simple` without normalization

**Severity**: P1
**Location**: `ARCHITECTURE` §4.3; `DATA-MODEL` §5/§11
**Claim**: Search used `to_tsvector('simple', stem)`; `simple` does not normalize
Vietnamese diacritics, so "năng lượng" and "nang luong" do not match. The current
system uses `simple` for English-ish library text, not for a Vietnamese catalogue.

**Evidence**: ARCHITECTURE §4.3 index; current `library/grounding.py` config;
content is Vietnamese-first.

**Why it matters**: The public catalogue and concept search would fail on the most
common input method (unaccented typing).

**Disposition**: **Fixed.** Added a `stem_search` column maintained by the publish
writer as lowercase/unaccented text; the GIN index targets it. The migration must
enable `unaccent` or pre-normalize; a missing extension is a startup error. Exact
diacritics remain in the displayed stem.

### R5-07 — "Five times headroom" was a target, not a measurement

**Severity**: P2
**Location**: `HLD` §11
**Claim**: The capacity model says a single 4 vCPU/16 GB node and a primary/replica
are sufficient with 5× headroom, but no load test exists.

**Evidence**: HLD §11; T803 is planned, not run.

**Why it matters**: The number may be quoted as a benchmark.

**Disposition**: **Fixed by wording**: the paragraph already says "planning numbers,
not benchmarks"; the 5× claim is now explicitly a target to be measured by T803.
The residual risk is recorded in the final verdict.

### R5-08 — Postgres FTS is adequate for the year-one corpus only

**Severity**: P2
**Location**: `ARCHITECTURE` §4.3; research §3.5
**Claim**: The design defers a search cluster based on a 5k–50k item corpus. That is
a reasonable assumption but not a measured limit.

**Disposition**: **Recorded as an assumption** with a reopen trigger: a search
quality test or corpus above 1M items reopens the decision. No code change.

---

## Residual risks

1. The capacity and cost numbers are planning figures. T803 (load smoke) and the
   first month of AI usage are the evidence that can close them.
2. The same-origin `/media` proxy adds application bandwidth; a CDN in front of the
   same hostname is required, not optional.
3. Postgres rate-limit counters under a 150 rps burst need a measured contention
   test; a single counter row would be a hotspot.
4. The single-region 99.5% target is honest but not high availability.

## Round decision

No open P0. The architecture has one workload, one cache/queue story, one media
origin, and one search plan. The remaining numbers are targets with named tests.
