# Round 09 — Operations, SRE, and support

**Verdict**: PASS after fixes
**Lens**: Can a small team run this on a bad day without improvising a data
protection decision?
**Scope**: `ARCHITECTURE` §11–§12; `OPERATIONS.md`; `LLD` §11;
`spec.md` NFR-003/NFR-008; `tasks.md` T804/T809–T812.

---

## Findings

### R9-01 — There was no on-call ownership or severity model

**Severity**: P0
**Location**: `ARCHITECTURE` §9/§12; whole package
**Claim**: The design had SLOs, alerts, and a failure model, but no named on-call
role, no severity definitions, no paging authority, and no incident commander. A
suspected CSAM image and a copy typo had the same operating model.

**Evidence**: ARCHITECTURE §9 alerts; §12 SLOs; no operations document.

**Why it matters**: A child-safety incident or a cross-tenant leak needs a decision
maker in minutes. "The team will handle it" is not an operating model.

**Disposition**: **Fixed.** Added `OPERATIONS.md` §1 ownership and §2 severity:
SEV1 for exposure, cross-tenant leak, unsafe image release, or total outage; SEV2 for
core-path degradation; SEV3 for one school/feature; SEV4 for cosmetic. A safety
incident is always SEV1. Named primary/secondary, safety owner, content owner,
counsel, and support lead are listed.

### R9-02 — The restore target had no drill evidence

**Severity**: P1
**Location**: `ARCHITECTURE` §12; `tasks.md` T804
**Claim**: RPO ≤ 15 min / RTO ≤ 4 h was a table row. T804 existed but had no
schedule, no acceptance evidence, and no requirement to read a row or fetch an
object from the restored copy.

**Evidence**: ARCHITECTURE §12; T804 "Backup/restore drill"; OPERATIONS did not
exist.

**Why it matters**: A green backup job is not a restore. The first real restore
should not be the incident.

**Disposition**: **Fixed.** OPERATIONS §5 defines quarterly PITR and object-store
restores, with evidence: a read row, an object fetch, timestamps, and a receipt. A
status-only check is explicitly not a drill.

### R9-03 — The single-leader scheduler had no failover test

**Severity**: P1
**Location**: `ARCHITECTURE` §3.3; `tasks.md`
**Claim**: The scheduler is a single leader elected by a Postgres advisory lock. If
the leader dies, another must take over without double-draining the outbox or
double-running retention. No test or runbook existed.

**Disposition**: **Fixed.** Added T810: kill the leader, verify one new leader, an
expired lease is recovered, and no outbox event is drained twice. OPERATIONS §4.5
covers the outbox path.

### R9-04 — Deletion had no durable receipt

**Severity**: P1
**Location**: `DATA-MODEL` §9/§12; `API` retention; `tasks.md` T607
**Claim**: The API returned a "receipt id", but there was no `deletion_receipts`
table; a deletion job could finish without a durable record of scope and result.

**Evidence**: `ops` tables; API §9; retention table.

**Why it matters**: A guardian deletion request needs proof of what was deleted and
what was retained under a legal hold.

**Disposition**: **Fixed.** Added `ops.deletion_receipts` in Round 4 with scope,
status, timestamps, and evidence hash. Added T809: drill the cascade, verify no
deleted content remains, and make a second request idempotent. OPERATIONS §4.8
defines the procedure and the legal-hold exception.

### R9-05 — Dead-lettered outbox events had no replay path

**Severity**: P1
**Location**: `LLD` §11; `ARCHITECTURE` §12
**Claim**: The outbox status included `dead`, and the architecture said "alert and
replay", but there was no operator command, audit requirement, or rule against a
bulk replay.

**Evidence**: `ops.outbox_events`; LLD job table; ARCHITECTURE §12.

**Why it matters**: A dead scoring event left a learner "being checked" forever, or
an operator ran a bulk replay and duplicated advice.

**Disposition**: **Fixed.** OPERATIONS §4.5: inspect the event by `dedupe_key`,
replay one event with an operator audit, require service-owner approval for a bulk
replay, and verify one downstream consumer after replay. The `dedupe_key` unique
constraint from Round 4 makes the replay safe.

### R9-06 — Support had no scripts or boundaries

**Severity**: P1
**Location**: whole package
**Claim**: The design had no support workflow for "my class code doesn't work",
"my photo was rejected", "delete my data", or "I can't use the screen reader".
Without a boundary, support would ask for the photo by email or read the roster.

**Evidence**: no support section; UX/API cover the user-facing states only.

**Disposition**: **Fixed.** OPERATIONS §7 defines first response, resolution, and
boundary for each request. Support has no production database access, never reads a
roster, never requests the original image by email/chat, and does not bypass the
class join. Added T812 to drill the scripts.

### R9-07 — Cost anomalies had an alert but no owner or first action

**Severity**: P1
**Location**: `ARCHITECTURE` §9; `ALGORITHMS` A14
**Claim**: The alert list included "AI spend above 80% of daily budget", but no
owner, no 7-day anomaly check, and no decision about what to disable first.

**Disposition**: **Fixed.** OPERATIONS §6: page the platform lead; first action is
to disable generation and photo interpretation, not practice; monthly review
compares actuals to A14 and updates unit costs. The public tenant caps remain.

### R9-08 — Feature-flag rollback was untested

**Severity**: P2
**Location**: `TRACEABILITY` gaps; `LLD` §10
**Claim**: `ws_advice_v2` could be disabled, but no test proved the old path serves
and no stale typed action remains.

**Disposition**: **Fixed.** Added T811 and updated the traceability gap. The flag is
recorded in the session/advice snapshot, so a rollback is auditable.

### R9-09 — The public sitemap test gap was stale

**Severity**: P3
**Location**: `TRACEABILITY` §6
**Claim**: The gap list said "no test for public sitemap exclusion", but T405 already
verifies no internal or draft URL.

**Disposition**: **Closed** in the traceability table. The gap was documentation
drift, not a missing control.

---

## Residual risks

1. The first release has no 24/7 staffed NOC. SEV1 outside business hours depends on
   the named primary answering; the contract must say so.
2. The safety owner is not named yet; this is a blocking appointment, not a doc
   change.
3. The managed Postgres RPO/RTO must be verified in the provider contract; the design
   cannot guarantee it.
4. A single-region deployment cannot meet a 99.9% availability claim; the SLO stays
   at 99.5% until a second region exists.

## Round decision

No open P0. Every alert now has an owner and a first action; every destructive or
safety-sensitive operation has a receipt; the restore and failover paths have named
drills.
