# 08. Security, Privacy & Compliance Governance

## 1. Security objectives

| Objective | Concrete meaning |
|---|---|
| Confidentiality | Student answers, identities, and evaluations are visible only to the student, their teachers, and authorized admins |
| Integrity | A score cannot change without an attributable, tamper-evident record; no student input can alter another student's record |
| Availability | An exam window survives provider outages, replica promotion, and worker loss (`00 §11`) |
| Accountability | Every privileged action is attributable to an actor and is recorded in an append-only chain |
| Privacy by design | Only the minimum data needed for a pedagogical decision crosses any boundary; PII never reaches an external model (`08 §4`) |
| Contestability | A learner or guardian can obtain human review of any automated evaluation (`08 §6`) |

Security controls are layered so that no single control is load-bearing. The prompt
injection analysis (`03 §4`) is the clearest example: even a total bypass of the model's
instruction-following cannot change a stored score, because post-validation and the audit
chain are deterministic server code.

---

## 2. Threat model

### 2.1 Assets

| Asset | Sensitivity | Why it matters |
|---|---|---|
| Student identity and roster | High (children's PII) | Legal exposure; harm from disclosure |
| Student free-text answers | High | May contain personal disclosures |
| Evaluation results and diagnoses | High | Can affect instruction, placement, self-perception |
| Rubrics and answer keys | Medium–High | Leakage enables cheating; key exposure invalidates assessment |
| Credentials, tokens, keys | Critical | Root of all other controls |
| Audit chain | Critical | Basis for accountability |

### 2.2 Adversaries

| Adversary | Capability | Primary temptation |
|---|---|---|
| Curious or malicious student | Controls own client and answer text | Cheat; attempt prompt injection; view others' data |
| Insider (staff) | Legitimate broad access | Look up records without purpose |
| External attacker | Network + application attacks | Bulk PII theft; ransomware |
| Malicious file uploader | Controls document bytes | Parser RCE, zip bomb, XXE (`01 §3.1`) |
| Negligent operator | Misconfiguration | Cross-tenant leak via missing RLS/GUC |

### 2.3 STRIDE analysis by component

| Component | Spoofing | Tampering | Repudiation | Info disclosure | DoS | Elevation |
|---|---|---|---|---|---|---|
| Client runtime | Stolen session token → MFA, short access TTL | Local draft edit → server is source of truth | Integrity telemetry is advisory only | XSS → CSP, text-only rendering (`02 §8`) | Client-side only | No client privileges |
| API server | Token forgery → JWKS + alg allowlist | Parameter tampering → validation | Audit events | IDOR → RLS + ownership policies | Rate limits (`06 §8`) | Scope checks |
| Ingestion parser | File type spoof → MIME sniff | XXE / malformed XML → hardened parser | Ingestion actor recorded | Quarantine list | Zip bomb → ratio cap, sandbox | Process isolation |
| Scoring worker | Provider spoof → gateway auth | Injected rubric/answer → post-validation | Model/prompt version pinned | Prompt exfiltration → egress allowlist | Token budget | No DB DDL rights |
| LLM boundary | Prompt injection → L2–L8 of `03 §3.3` | Output tampering → schema + L6 | Evaluation immutable | Training use by provider → contractual + scrubbed | Cost cap | No tool/network access |
| Database | Connection spoof → TLS/mTLS | Row tampering → RLS, append-only tables | Hash chain | Bulk read → least privilege, purpose audit | Connection limits | Role separation |
| Object storage | Presigned URL reuse → short TTL | Content replacement → checksum | Access log | Public bucket → private + signed URLs | Size caps | Scoped credentials |
| Audit store | — | Chain break → daily verification | Chain + WORM export | Read restriction | — | Append-only grants |

### 2.4 Trust boundaries

The boundaries B1–B6 defined in `00 §5.2` are the units of control. Every request enters
through B1 and B2; every student-derived byte crosses B4; every secret crosses B5. A
security review of a new feature MUST state which boundaries it crosses and which existing
control covers each crossing.

---

## 3. Authentication, authorization, and least privilege

### 3.1 Authentication

Specified in `06 §2`: OIDC, short-lived access tokens, rotating refresh tokens with reuse
detection, asymmetric algorithm allowlist, and a 60 s clock skew. Additions here:

- **MFA** is required for `TEACHER`, `ADMIN`, and `SYS_ADMIN` roles; `amr` in the token is
  checked, not merely assumed from the IdP.
- **Session binding** to the tenant is enforced at token validation, not at query time, so
  there is no path where a token for tenant A can produce a query scoped to tenant B.
- **Break-glass** access uses a separate, time-boxed credential with just-in-time
  approval, automatic expiry (≤ 60 min), full session recording, and a mandatory
  post-action review. It cannot be used silently.

### 3.2 RBAC matrix

Legend: ✔ allowed (subject to ABAC below), — denied, ◐ conditional.

| Resource / action | Student | Teacher | Admin | Sys Admin |
|---|:---:|:---:|:---:|:---:|
| View published questions | ◐ assigned window | ✔ tenant | ✔ tenant | ✔ global |
| Create / edit / ingest questions | — | ✔ tenant | ✔ tenant | ✔ global |
| Publish rubric | — | ✔ assigned | ✔ tenant | ✔ global |
| Start / take assessment | ◐ enrolled, window | — | — | — |
| Read / write own draft | ✔ own | — | — | — |
| Read all attempts | — | ✔ assigned class | ✔ tenant | ✔ global |
| View AI evaluations | ◐ published | ✔ tenant | ✔ tenant | ✔ global |
| Override score | — | ✔ assigned | ✔ tenant | — |
| View own diagnostic | ✔ own | ✔ assigned | ✔ tenant | ✔ global |
| View cohort gap matrix | — | ✔ assigned class | ✔ tenant | ✔ global |
| Manage users / tenants | — | — | ✔ tenant | ✔ global |
| Access audit chain | — | — | ◐ read | ✔ read |
| Break-glass | — | — | ◐ approved | ◐ approved |

### 3.3 ABAC conditions

Role alone is insufficient. Every access decision also evaluates:

| Condition | Rule |
|---|---|
| Tenant match | `resource.tenant_id = token.tenant_id` (also enforced by RLS, `05 §6`) |
| Class assignment | A teacher may see an attempt only if they own the assessment's class or co-teach it |
| Ownership | A student may see only their own attempts, drafts, reports |
| Time window | A student may start an attempt only within `[starts_at, due_at]` |
| Purpose | Audit, export, and integration reads require an explicit purpose recorded in the access log |
| State | A student may not read evaluations while the attempt is `IN_PROGRESS` |

The application enforces ABAC; RLS enforces tenant and ownership as a second, independent
layer.

### 3.4 Least privilege

| Principal | Database rights |
|---|---|
| API | DML on application tables, no DDL |
| Scoring worker | DML on `evaluation_results`, `job_outbox`; read on questions/rubrics |
| Diagnostic worker | DML on mastery/reports; no access to credentials |
| Migration principal | DDL; used only by the migration job, separate credentials |
| Audit reader | `SELECT` on `audit_events` only |
| App role | No ownership of tables (so RLS applies), no `BYPASSRLS` |

`BYPASSRLS` is granted to no application principal. The migration principal is audited and
its use is alarmed.

---

## 4. Cryptography and PII protection

### 4.1 Encryption

| Data | Control |
|---|---|
| In transit (external) | TLS 1.3, HSTS, modern cipher suite policy |
| In transit (internal) | mTLS between services and to the database |
| At rest (volume) | Provider-managed encryption |
| At rest (sensitive columns) | Envelope encryption: AES-256-GCM data keys (DEK) wrapped by a KMS/HSM key-encryption key (KEK) |
| Keys | KEK rotation ≤ 90 days; DEK rotation annual or on suspected compromise; re-encryption is background and resumable |
| Passwords | Not stored; authentication is delegated to OIDC |
| Backups | Encrypted with a separate key; restoration requires dual approval |

Sensitive columns (free-text answers when retained, identity mappings) are encrypted
field-level, so a database dump without KMS access yields ciphertext.

### 4.2 De-identification pipeline (LLM egress)

No raw PII may cross boundary B4. The pipeline runs before every inference call:

```
database row
   │
   ▼
[1] Structured detectors: email, phone (VN formats), national ID, date of birth,
    address patterns, student code patterns
[2] Name detection: NER plus an exact match against the tenant's roster names
[3] Redaction: replace each hit with a typed, consistently-numbered placeholder
    ([PERSON_1], [EMAIL_1]), so coreference survives
[4] Pseudonymization: replace the subject id with HMAC(secret, subject_id) → sub_anon_*
[5] Egress allowlist: only {scrubbed answer, item text, rubric, nonce} may be serialized
[6] Canary: a harmless canary string in the prompt; if it appears in the output,
    the call fails and an alert fires
   │
   ▼
scrubbed inference payload
```

Pseudonyms are stable within a request but not linkable across requests without the HMAC
secret, so a provider cannot build longitudinal profiles from the payloads alone.

**Verification (QA-8):** synthetic submissions contain canary PII; a test asserts the
canaries never appear in the serialized egress payload or in prompt logs. The test runs in
CI and on a schedule against production-like traffic.

### 4.3 Crypto-shredding for erasure

Erasure requests are satisfied by destroying the subject's DEK. Because identity fields are
encrypted with a per-subject key, key destruction renders them unrecoverable without
rewriting dependent rows. The destruction is itself an audited event, so the deletion is
provable (`05 §11`).

### 4.4 Data classification and handling

| Class | Examples | Handling |
|---|---|---|
| C3 Restricted | Free-text answers, diagnoses, keys | Field encryption; no logs; no external egress unscrubbed |
| C2 Confidential | Roster, scores, teacher notes | Access-controlled; encrypted at rest; purpose logged |
| C1 Internal | Rubrics, item banks | Tenant-scoped; leakage controls |
| C0 Public | Published curriculum codes | No special handling |

---

## 5. Privacy, retention, and children's data

### 5.1 Regulatory mapping

| Obligation | Source | Control |
|---|---|---|
| Lawful basis and consent for children's data | Vietnam Law 91/2025/QH15; Decree 356/2025/NĐ-CP | School/parent consent flow; consent record; age gating; no processing for non-educational purposes |
| Cross-border transfer requirements | Law 91/2025/QH15 | Primary data hosted in-country; only scrubbed, non-identifying inference payloads cross the boundary; transfer register maintained |
| Data subject rights (access, correction, erasure, withdrawal) | Law 91/2025/QH15; GDPR analogues | Request workflow with identity verification; erasure via crypto-shredding (`08 §4.3`); withdrawal blocks further processing |
| Educational records | FERPA analogue | Purpose-limited access; no disclosure without consent except as required by law; access log |
| AI high-risk duties | Decision 33/2026/QĐ-TTg; Decree 142/2026/NĐ-CP | Classification before use; HITL; explainability; logging; non-discrimination; post-market monitoring (`08 §6`) |
| Security of processing | Both regimes | Controls in `08 §3`–`§4`; incident response `08 §8` |

This mapping is a design summary, not a legal opinion; the platform MUST be reviewed by
qualified counsel before a real-school deployment (`08 §11`).

### 5.2 Data minimization

- The runtime collects only what an answer requires; telemetry has no content column
  (`05 §5.10`).
- The LLM payload is an allowlist of fields, not a redaction of a larger object. A new
  field cannot leak by default because it is absent from the serializer.
- Cohort analytics enforce $k$-anonymity; clusters below 5 students are suppressed
  (`07 §6.3`).

### 5.3 Retention and erasure

Retention windows are defined in `05 §11`. Erasure, access, and correction workflows are
first-class features with audited outcomes. A withdrawal of consent stops processing and
schedules deletion under policy; it does not silently disable a toggle while data remains.

### 5.4 Data Protection Impact Assessment (DPIA)

A DPIA is mandatory before any real-school processing. It covers: purposes and lawful
basis; categories of children's data; necessity and proportionality; risk to rights and
freedoms; the high-risk AI analysis; mitigations; residual risk; and the approval record.
The DPIA is versioned and revisited when a change alters the processing (new data source,
new AI purpose, new subprocessor, new jurisdiction).

---

## 6. AI governance

### 6.1 High-risk classification and its consequences

Automated evaluation, testing, and ranking of learners fall within the high-risk
education category. The platform therefore assumes the following duties **before**
launch, not after:

| Duty | Implementation |
|---|---|
| Human oversight | HITL by default: automated evaluation is provisional until confirmed (`03 §6`) |
| Technical documentation | Model cards, data sheets, evaluation reports, and versioned prompts |
| Logging and traceability | Every evaluation records model, prompt, rubric hash, input hash, and confidence (`05 §5.7`) |
| Accuracy and robustness | Confidence calibration, injection defenses, and measured override rates (`03 §5`) |
| Non-discrimination | Quarterly parity audits (`08 §7`) |
| Transparency | Student/parent-facing explanation of what AI does, what data is used, and how to contest |
| Change management | Any change to model, prompt, or threshold is a governed change with regression tests |
| Incident reporting | AI-related incidents follow `08 §8` and applicable notification duties |

### 6.2 No black-box grading

For every awarded or deducted point, the system MUST persist:

1. an exact evidence quote from the student's submission (verified as a substring,
   `03 §4`);
2. the rubric criterion and learning objective it maps to;
3. for deductions, the misconception code or the specific missing step.

A score without these is a defect, and the API refuses to expose it as final. This rule is
the technical expression of the explainability duty and of basic fairness to a learner.

### 6.3 Contestability

- A student or guardian can request human review of any evaluation.
- A request creates a review task assigned to the teacher, with the evaluation, evidence,
  and rubric side by side.
- The outcome is recorded, and an upheld automated score remains provisional in the
  student's view until the review completes.
- Contestation rates and outcomes are tracked as a governance metric, not just a support
  metric.

### 6.4 Model change control

| Change | Required evidence |
|---|---|
| Prompt wording | Regression set; no metric regression beyond tolerance |
| Model version | Golden-set comparison across two providers; calibration re-check |
| Confidence threshold | Precision of auto-commit re-derived on current labels (`03 §5.2`) |
| Rubric | Re-publish as a new version; no retroactive scoring |
| Any change | Recorded in the change log with approver and date |

---

## 7. Audit and fairness

### 7.1 Tamper-evident audit chain

`audit_events` commits each row to the previous row's hash (`05 §5.9`). The chain was
verified live: after inserting two events, recomputing each `row_hash` from `prev_hash` and
the canonical payload returned true for both rows, and row 2's `prev_hash` equalled row 1's
`row_hash`.

Operational rules:

- The application role has `INSERT` and `SELECT` on `audit_events` but **not** `UPDATE` or
  `DELETE`.
- A scheduled job verifies the chain from the last verified checkpoint and alarms on any
  break.
- Periodically, the chain head is exported to WORM object storage with a signed manifest,
  so an attacker with database access cannot rewrite history without detection against the
  independent copy.
- Verification procedure (runs as of any checkpoint):

```sql
SELECT count(*) AS broken
  FROM (
    SELECT row_hash,
           prev_hash,
           digest(prev_hash || convert_to(
               concat_ws('|', tenant_id::text, actor_id::text, action,
                         entity_type, entity_id::text,
                         coalesce(after_state::text, ''), created_at::text),
               'UTF8'), 'sha256') AS expected,
           lag(row_hash) OVER (PARTITION BY tenant_id ORDER BY sequence) AS prior
      FROM audit_events
     WHERE tenant_id = :tenant
  ) v
 WHERE row_hash <> expected
    OR (prior IS NOT NULL AND prior <> prev_hash);
```

### 7.2 Privileged action visibility

Human review of every override is possible because overrides carry a required reason and
are separate immutable rows (`05 §5.7`). Administrative actions (role changes, exports,
break-glass use, erasure) are audit-chain events with `before_state` and `after_state`.

### 7.3 Fairness auditing

Quarterly, an automated audit measures, per protected group (at minimum: school, gender,
grade, and for sufficiently large samples, language background):

| Metric | Definition | Threshold |
|---|---|---|
| Auto-commit rate parity | Difference in $\Pr[\text{auto-commit}]$ across groups | $|\Delta| \le 0.05$ |
| Override rate parity | Difference in teacher-override rate | $|\Delta| \le 0.05$ |
| Score error parity | $|\text{teacher} - \text{AI}|$ mean difference | not significant at $p < 0.05$ |
| Calibration parity | ECE per group | each $\le 0.08$ |
| Access parity | False-negative diagnostic rate across groups | $|\Delta| \le 0.05$ |

A breach raises a governance incident, freezes auto-commit for the affected rubric class,
and routes all evaluations to human review until remediated. The audit is documented even
when it finds nothing, so absence of evidence is not mistaken for evidence of absence.

---

## 8. Incident response

### 8.1 Severity

| Severity | Example | Response |
|---|---|---|
| SEV-1 | Confirmed PII breach; cross-tenant exposure; audit chain break | Page immediately; contain; notify per law |
| SEV-2 | Auth bypass; injection that changed a stored score; mass mis-scoring | Page; contain; affected scores re-reviewed |
| SEV-3 | Degraded scoring; provider outage | Ticket during business hours; degrade gracefully |
| SEV-4 | Cosmetic or single-user issue | Backlog |

### 8.2 Runbook

1. **Detect and declare.** Alert, or a report from any channel, opens an incident with a
   commander.
2. **Contain.** Revoke tokens/keys, disable the affected feature flag, isolate the
   component.
3. **Assess scope.** Use the audit chain and access logs to determine what and who was
   affected.
4. **Eradicate.** Fix and verify with a regression test; add the case to the threat model.
5. **Notify.** Data-protection notification within the statutory window (72 h under the
   applicable regime) when a personal-data breach is likely to result in risk; notify the
   school and affected guardians as required.
6. **Learn.** Blameless post-incident review with tracked actions; update the DPIA and the
   risk register (`00 §13`) when processing or risk changed.

Forensics preserve the audit chain and logs; because logs are designed not to contain PII
(`08 §4.4`), evidence can be shared without re-leaking.

---

## 9. Third parties and supply chain

| Concern | Control |
|---|---|
| Subprocessor register | Maintained with purpose, data categories, and jurisdiction |
| Contractual limits | No training on tenant data without explicit written opt-in; deletion on termination |
| Data residency | Primary processing in-country; cross-border limited to scrubbed inference payloads (`08 §5.1`) |
| Dependencies | SBOM generated per build; SCA gate blocks known-exploited vulnerabilities |
| Container integrity | Images signed; admission policy rejects unsigned images |
| Secrets | In a managed secrets store; never in images, env files, or the repository; scanning blocks commits with secret patterns |
| Supply-chain compromise | Build provenance (SLSA-style) and reproducible builds where feasible |

---

## 10. Secure development lifecycle

| Stage | Control |
|---|---|
| Design | Threat model for every feature; each new data flow names its boundary and control (`08 §2.4`) |
| Implementation | No secrets in code; parameterized queries only; output encoding by default; least privilege |
| Review | Security-relevant changes require a second reviewer with security context |
| Build | SAST, dependency and container scanning, secret scanning, signed artifacts, SBOM |
| Test | Negative tests for every `MUST`; injection corpus; RLS and tenancy tests (`05 §12`); accessibility and privacy canaries |
| Deploy | Staged rollout with feature flags; database migrations reviewed for lock and rewrite risk |
| Operate | SLOs and error budgets (`00 §12`); audit-chain verification; fairness audits; access reviews |
| Retire | Data deleted under retention policy; keys destroyed; subprocessor records closed |

---

## 11. Residual risk and open items

The following are knowingly unresolved and MUST be closed before a real-school pilot:

1. **Legal review.** The regulatory mapping in `08 §5.1` requires confirmation by
   qualified Vietnamese counsel; the DPIA is not yet approved.
2. **AI classification.** Whether the specific deployment is high-risk under Decision
   33/2026/QĐ-TTg must be formally determined, not assumed from this suite.
3. **Provider data handling.** Contractual no-training and retention limits must be
   confirmed for the chosen inference provider, and the de-identification test must pass
   on that provider's actual request path.
4. **Break-glass review capacity.** The break-glass process requires a named reviewer; at
   small scale this is a single point of process failure.
5. **Consent at scale.** Obtaining and recording guardian consent across a school is an
   operational project with its own risks; the technical consent record does not create
   lawful basis by itself.

---

## 12. Verification

| Claim | Method | Target |
|---|---|---|
| Tenancy isolation | Cross-tenant probes on every endpoint + RLS tests (`05 §12`) | 0 leaks |
| Authn hardening | `alg:none`, HS/RS confusion, expired/`aud`-mismatch, replay | 100% rejected |
| Authorization completeness | Automated matrix test: every role × every endpoint | Matches `08 §3.2`; no `◐` resolved without its ABAC condition |
| PII egress (QA-8) | Canary PII in synthetic submissions | 0 canaries in egress payload or logs |
| Crypto-shred erasure | Destroy a subject key; query all dependent paths | No decryptable PII; aggregates intact |
| Audit integrity (QA-12) | Tamper a row, run chain verification | Break detected from the tampered row onward |
| Fairness | Quarterly group audit | All metrics within `08 §7.3` thresholds |
| Break-glass | Simulated after-hours incident | Access time-boxed, recorded, reviewed |
| Incident response | Tabletop exercise + one technical drill | Notification within statutory window |
| Supply chain | Build with an unsigned image and a known-vulnerable dependency | Admission and SCA gates block both |
| Residual items | Review with counsel and governance owner | Items in `08 §11` closed with evidence |
