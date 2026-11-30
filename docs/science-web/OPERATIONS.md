# OPERATIONS — Web Science

**Status**: Draft; gauntlet complete
**Scope**: on-call, severity, runbooks, backups, cost, support, change control
**Companions**: `ARCHITECTURE.md` §10–§12, `LLD.md` §11, `plan.md` rollout

This document is the operating contract for the first release. It assumes one
region, one Postgres primary with a replica, two web replicas, one worker pool, one
scheduler, and object storage. It does not assume a 24/7 staffed NOC; it assumes a
named primary and secondary on-call engineer with a documented escalation path.

---

## 1. Ownership

| Role | Accountable for | First release holder |
|---|---|---|
| Service owner | Availability, SLO, release approval | Platform lead |
| On-call primary | Triage, mitigation, incident command | Named engineer, weekly rotation |
| On-call secondary | Backup, handoff, data restore | Named engineer, weekly rotation |
| Security/safety owner | Child-safety incidents, suspected CSAM, breach | Named safety lead |
| Content owner | Rights takedown, content unpublish | Content lead |
| Legal counsel | Breach notification, law-enforcement contact, DPIA | External counsel |
| Support lead | Class join, photo rejection, deletion requests | Support lead |

A rotation without a named secondary is not on-call. A runbook without a named owner
is a draft.

---

## 2. Severity and response

| Severity | Definition | Response | Update cadence | Examples |
|---|---|---|---|---|
| SEV1 | Learner data exposed, cross-tenant leak, unsafe image released, service unavailable for all | Page primary and secondary now; incident commander; legal/safety notified | Every 30 min | RLS failure, public photo leak, DB down |
| SEV2 | Core learner path degraded for many, scoring stopped, public path down | Page primary; secondary informed | Every 2 h | Scoring backlog > 100, AI provider down > 15 min |
| SEV3 | Single school or feature degraded, workaround exists | Ticket + next business day | Daily | One class cannot join, photo intake down |
| SEV4 | Cosmetic, content, or single-user issue | Normal queue | Weekly | Copy error, one rejected photo |

A suspected CSAM or self-harm image is always SEV1, even if the service is healthy.
A cross-tenant read is always SEV1 until the scope is proven zero.

---

## 3. SLOs and error budget

The targets are in `ARCHITECTURE.md` §12. The operating rules:

- At 50% of the monthly error budget, feature releases freeze; only fixes ship.
- At 100%, the service owner must publish a reliability review before the next
  feature release.
- A p95 latency breach for 10 minutes pages the primary; a single 5xx spike does not.
- The outbox age alert at 5 minutes is a page, not a ticket, because it precedes
  lost scoring and advice.

---

## 4. Runbooks

### 4.1 AI provider down or rate-limited

1. Confirm the gateway health and the provider status page.
2. Do not disable deterministic scoring. Objective items continue.
3. Fail over to the approved secondary provider for the task class. If none is
   approved, mark rubric items `PENDING_REVIEW` and queue them.
4. If the outage exceeds 15 minutes, page SEV2 and post a status note.
5. When the provider returns, drain the queue with idempotent jobs; do not resubmit
   a learner session.
6. Record `AiInvocation.outcome` and the failover event.

### 4.2 Scoring backlog

1. Check `score.session` and `score.rubric` queue depth and oldest age.
2. Scale the worker replica count by one; do not scale the web tier.
3. Prioritise summative scoring over generation and advice precompute.
4. If the backlog is caused by one malformed payload, dead-letter that job and
   continue; do not stop the queue.
5. If the backlog exceeds 30 minutes, page SEV2 and show the learner "being checked".

### 4.3 Postgres primary failure

1. Confirm the failure from the health endpoint and the provider console.
2. Fail over to the replica using the managed-service runbook; update the connection
   string through the secret store, not a code change.
3. Enter read-only mode: concept pages and cached media remain; answer saves queue
   in the client. Do not claim a submission is persisted.
4. After failover, reconcile queued answers by `client_response_id`; the partial
   unique index and idempotency record prevent duplicates.
5. Run the isolation test and a sample read before reopening writes.
6. Record RPO/RTO actuals against the 15 min / 4 h targets.

### 4.4 Media or CDN failure

1. The item must remain completable with poster/text. Verify the fallback, not just
   the CDN status.
2. Purge the failing path only after the origin is healthy; a purge during an origin
   outage makes the incident worse.
3. If the same-origin `/media` proxy is the bottleneck, scale the web tier or move
   the proxy to the CDN with the same hostname; do not add a cross-origin host
   without a CSP change and security review.

### 4.5 Outbox stuck or dead-lettered

1. Query the oldest pending and dead events by `available_at`.
2. For a dead event, inspect `last_error_code` and the payload hash; do not print
   learner content.
3. Replay only the specific `dedupe_key` with an operator audit entry. A bulk replay
   requires the service owner's approval.
4. If the event is a publish/index event, the item remains readable by ID and shows
   "indexing"; if it is a scoring event, the learner sees "being checked".
5. After replay, verify one downstream consumer (search, result, advice) before
   closing.

### 4.6 Rights takedown

1. The content owner sets the source `rights_status = revoked` and records the
   claimant, basis, and date.
2. Unpublish the public projection and purge the CDN path within one operational
   day; the class path may finish an already-started assignment.
3. Remove the URL from the sitemap and search index; verify with a request that
   returns `410`.
4. Preserve the audit record; do not delete the historical evidence.
5. Notify the claimant and legal counsel; do not argue the claim in the learner UI.

### 4.7 Safety incident

Follow `ARCHITECTURE.md` §10.4. The on-call engineer does not review the image; they
page the safety owner and preserve the metadata. A suspected CSAM image is never
copied to a ticket, chat, or general review queue.

### 4.8 Deletion request

1. Verify the requester's authority (guardian, school, or learner).
2. Create a `deletion_receipt` with the scope and a deadline.
3. Run the cascade job: responses, formative evidence, mastery, questions, photos,
   derived text. Keep aggregate counts only if non-identifying.
4. Verify the receipt hash and a sample query that returns no rows.
5. A second request with the same subject returns the existing receipt; a new scope
   creates a new receipt.
6. If a legal hold applies, record it and do not delete; counsel decides.

### 4.9 Class join failure

1. Confirm the class is active and the join code has not expired.
2. Confirm the learner's PIN was issued and not rotated.
3. Never read the roster to the caller. Never confirm whether a name exists.
4. If the teacher lost the PIN list, the teacher reissues PINs; support does not
   bypass the check.
5. Repeated failures are rate-limited and audited; a class-wide failure is SEV3.

### 4.10 Photo rejection

1. Read the moderation event code, not the image.
2. If the rejection is a face, offer the text path; do not suggest cropping.
3. If the rejection is malware or decode, ask for a new photo.
4. If the learner reports a false rejection, record a sample hash for quality review;
   do not request the original image by email or chat.

---

## 5. Backup and restore

| Item | Target | Procedure | Evidence |
|---|---|---|---|
| Postgres PITR | RPO ≤ 15 min, RTO ≤ 4 h | Managed continuous backup; quarterly restore to staging | Restore receipt with timestamps |
| Object storage | Versioning + 35-day lifecycle | Restore a deleted object and a deleted derivative | Object hash and access log |
| Secrets | Secret store backup, sealed | Restore to staging, rotate after | Access record |
| Audit/deletion receipts | 24 months | Export to immutable storage | Hash and retention check |

The quarterly drill is T804. A drill that only checks the backup job status is not a
restore drill; the team must read a row and fetch an object from the restored copy.

---

## 6. Cost control

- The AI gateway enforces the daily budget and the 20% safety reserve.
- Alerts at 80% of the daily budget and at 120% of the trailing 7-day average.
- The public tenant has per-guest (1%) and per-IP (10%) caps.
- A cost anomaly pages the platform lead; the first action is to disable generation
  and photo interpretation, not to disable practice.
- The monthly cost review compares actuals to the A14 pilot/year-one table and
  updates the unit costs.

---

## 7. Support

| Request | First response | Resolution | Boundary |
|---|---|---|---|
| Class code/PIN | Same business day | Teacher reissues PIN; support never reads a roster | No identity bypass |
| Photo rejected | Same business day | Explain the neutral reason and the text path; no classifier detail | No image by email/chat |
| Delete my data | 2 working days acknowledgement; 30 days completion | Receipt with scope | Legal hold excepted |
| Wrong content | Same business day | Unpublish or correct with a review; rights owner if needed | No silent edit of historical evidence |
| Accessibility barrier | 2 working days | Workaround + fix; WCAG issue logged | No "best effort" closure |

Support does not have production database access. A support engineer can see the
ticket, the request id, and the error code, not the learner's answer or photo.

---

## 8. Change control

- Every release has a change record, a rollback flag, and a named approver.
- Feature flags are server-side, default off, recorded in the session/advice
  snapshot, and audited on change.
- A prompt or model change requires the T808 golden set and the T807 injection suite.
- A schema migration requires a forward-only file, a checksum, and a tested rollback
  path; a destructive change is not allowed in the first release.
- A rights or curriculum change requires the content owner and a review record.
- A safety-control change requires the safety owner and a post-change test.

---

## 9. Post-incident review

Within five working days of a SEV1 or SEV2:

1. Timeline with timestamps and request ids.
2. Learner impact, including whether any data was exposed.
3. Root cause and the control that failed.
4. What the existing tests did not catch.
5. A fail-first regression test and an owner.
6. A DPIA update if the incident involved personal data.
7. A public or school-facing note if the contract requires it.

A review that ends with "be more careful" is not a review.

---

## 10. Open operations questions

1. Who is the named safety owner before the pilot? This is a blocking hire or
   appointment.
2. Does the school provide a 24/7 contact, or is support business-hours only?
3. Is the managed Postgres provider able to meet the 15-minute RPO in the chosen
   region, and is that documented in the contract?
4. Does the CDN support same-hostname media proxying with a purge API?
5. Who signs the monthly cost review, and what is the threshold for a pricing
   renegotiation?
