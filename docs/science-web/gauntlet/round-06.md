# Round 06 — Security, privacy, and child safety

**Verdict**: PASS after fixes, with external legal blockers
**Lens**: Can a child use this product without a new safety or privacy failure?
**Scope**: `ARCHITECTURE` §10; `spec.md` FR-055–061/100–114; `LLD` §3.4/§4.8/§7;
`DATA-MODEL` §2/§8/§10; `UX-FLOWS` §2.1/§7; `API` §2/§6.

---

## Findings

### R6-01 — Photo upload had no consent gate

**Severity**: P0
**Location**: `spec.md` FR-055–060; `UX-FLOWS` §3.2/§7.2; `DATA-MODEL` §2/§8
**Claim**: UX said a photo question "requires an age gate and a consent step" and
"if the learner is under the configured age, the photo path is disabled", but there
was no configured age, no requirement, no consent check in the upload flow, and no
tenant data-processing agreement. `identity.consents` existed but nothing read it.

**Evidence**: FR-055–060 contained no consent clause; LLD §4.8 started at upload;
DATA-MODEL had a `consents` table but no enforcement.

**Why it matters**: A minor could upload a photo to a model and a teacher queue with
no recorded basis. That is the highest-risk processing in the product.

**Disposition**: **Fixed.** Added FR-061: an active photo consent (and guardian
consent where required) plus a recorded tenant DPA before any upload. LLD §4.8 now
starts with the consent check and returns `403 PHOTO_CONSENT_REQUIRED`; the text
path remains. The data model states that a consent row without evidence is invalid
and that the tenant DPA is checked separately. Added T-23.

### R6-02 — "Crop or reject" a face was an untestable policy

**Severity**: P0
**Location**: `ALGORITHMS` A10; `LLD` §3.4; `spec.md` US4/FR-057; `UX-FLOWS` §7
**Claim**: The photo pipeline said a face "triggers crop or reject" and rejected only
when a face occupied more than 10% of the frame. A smaller face could pass, and the
crop path had no threshold, reviewer, or test.

**Evidence**: A10 stage 5; LLD §3.4; TRACEABILITY gap "no test for face crop versus
reject".

**Why it matters**: A child's face is the one thing the product says it will not
process. "Crop" is a second, unreviewed processing path.

**Disposition**: **Fixed.** The first release **rejects any image with a detectable
face**; no crop, no identity, no "incidental face" exception. A crop feature is
deferred until a DPIA, a human review process, and a documented threshold exist.
Updated A10, LLD §3.4, US4, FR-057, UX §7.2, and closed the traceability gap. T-14
and T-24 cover the reject and escalation paths.

### R6-03 — There was no runtime data-protection gate

**Severity**: P0
**Location**: `spec.md` FR-114; `plan.md` rollout; `ARCHITECTURE` §10
**Claim**: The design named DPIA, consent, and breach notification in research, but
no requirement or plan gate blocked real learner data. A pilot could start with a
green synthetic suite and a policy paragraph.

**Evidence**: `plan.md` rollout stages; `research.md` §2.7; `README` status.

**Why it matters**: Synthetic evidence is not consent. A school pilot with real
children without a DPIA, DPA, and guardian consent is a legal and ethical failure.

**Disposition**: **Fixed.** Added FR-114: real learner data and photo upload are
blocked until DPIA, school DPA, guardian consent, breach procedure, and any
cross-border filing are recorded. Added the gate table to `plan.md`, §10.5 to
ARCHITECTURE, `ws_real_learner_data` (default off, startup fails without gate IDs),
and a README status row. The gate is a runtime gate, not a note.

### R6-04 — The CSAM/self-harm response was a single sentence

**Severity**: P1
**Location**: `ARCHITECTURE` §10.1/§10.2
**Claim**: The threat model said "CSAM, self-harm, faces" with "human escalation";
the child-safety rules said "a suspected unsafe image is quarantined... escalated to
the safety owner". There was no who, when, how, what to preserve, or what not to do.

**Evidence**: ARCHITECTURE §10.1 image-abuse row; §10.2 bullet.

**Why it matters**: An operator facing a suspected CSAM image needs a procedure that
does not create a second harm (copying the image into a chat, showing it to a general
reviewer, or notifying the child).

**Disposition**: **Fixed.** Added §10.4 safety incident runbook: stop the pipeline,
quarantine, preserve only hash/metadata/access log, escalate to safety owner within
1 hour and counsel within 4 hours, neutral learner message, report only as counsel
advises or law requires, block repeat abuse, post-incident review and DPIA update.
Added T-24.

### R6-05 — The model was asked to certify its own no-identity behavior

**Severity**: P1
**Location**: `ALGORITHMS` A10 model contract
**Claim**: The output contract included `identity_inference: "none"` and the
validator "rejects any output containing a name, age...". The model's self-report was
treated as a control; a model could return `none` and still emit a name.

**Evidence**: A10 output contract and validator sentence.

**Why it matters**: Self-attestation is not a safety control, especially for a
vision model.

**Disposition**: **Fixed.** `identity_inference` is now advisory only. An independent
PII/identity classifier and denylist run over every output string; a name is rejected
even when the model self-reports `none`.

### R6-06 — A class code exposed the roster

**Severity**: P0
**Location**: `UX-FLOWS` §2.1; `ARCHITECTURE` §10.1; `API` §2
**Claim**: The class join flow was "enter class code, select name from the roster".
Anyone who knew or guessed a class code could enumerate children's names and see the
class. The threat model called the residual "shared code in a class", but the leak was
the roster, not just access.

**Evidence**: UX §2.1; API authorization matrix had no join endpoint; FR-100–104
did not require membership proof.

**Why it matters**: A roster of minors is personal data. A code is not an
authentication factor when it is shared in a classroom.

**Disposition**: **Fixed.** Added FR-105: a learner must prove membership with a
per-learner PIN or school SSO before any roster, name, or assignment is shown. Added
`POST /class/join` with a neutral `404 CLASS_JOIN_FAILED` for a wrong code or PIN,
no roster, rate limits, and audit. Updated UX §2.1, the threat model, and T-25.

### R6-07 — The upload URL rules were incomplete

**Severity**: P1
**Location**: `API` §6
**Claim**: The API said the signed URL is host-only and the client must not send the
cookie, but did not specify CORS, URL lifetime, object-key randomness, or bucket
public-access denial.

**Disposition**: **Fixed.** Added: CORS allows only `PUT` from the app origin, URL
expires in 10 minutes, object key is random, public read is disabled.

### R6-08 — The IP rate limit would block a school class

**Severity**: P1
**Location**: `API` §4/§10; `spec.md` constants
**Claim**: `POST /public/guest` allowed 10 per IP per hour, and photo upload 20 per
IP per hour. A class behind one NAT could be blocked, or a single abuser could
consume the quota.

**Disposition**: **Fixed.** Guest creation is 30/hour with a 10/minute burst; photo
upload is 5/learner/hour, 20/hour/public IP, and 120/hour/school IP for enrolled
learners. School classes use the class path, not guest creation.

### R6-09 — One guest could exhaust the public AI budget

**Severity**: P1
**Location**: `ALGORITHMS` A14; `spec.md` FR-060
**Claim**: The budget was per tenant. The public tenant is one tenant, so one abusive
guest could consume the day's budget and disable photo interpretation for everyone.

**Disposition**: **Fixed.** Added per-guest (1%) and per-IP (10%) caps; hitting a cap
stops that actor's generation/photo calls but leaves deterministic practice running.
FR-060 and A14 state it.

### R6-10 — Audit metadata could contain free text

**Severity**: P1
**Location**: `DATA-MODEL` §9
**Claim**: `ops.audit_events.metadata` was `jsonb` with no schema; FR-112 forbids
learner content in logs, but an operator could write a question or answer into it.

**Disposition**: **Fixed.** Audit metadata uses a closed, allowlisted schema (action,
object type, reason code, object ids); free text is rejected. The prose states it.

### R6-11 — RLS and role gaps (cross-reference Round 4)

**Severity**: P1
**Location**: `DATA-MODEL` §10
**Claim**: Missing `nullif`, `FORCE`, and public policies would have failed open or
required a join. (Details in R4-09/R4-10.)

**Disposition**: **Fixed in Round 4**; this round confirms the security impact.

---

## Residual risks

1. Consent and legal gates are external. The product blocks real data until they are
   recorded, but the design cannot produce a DPIA or a school agreement.
2. Face detection is probabilistic. The first release rejects on any detection, so a
   false positive costs a legitimate photo; a false negative remains a residual risk.
3. Hash matching for CSAM is only used where legally available; the runbook does not
   replace a legal reporting obligation.
4. A per-learner PIN can be shared. The residual is classroom social risk, not an
   authentication bypass; repeated failures are rate-limited and audited.

## Round decision

No open P0 that the design can fix. The product now fails closed on consent, faces,
unsafe images, roster enumeration, and real learner data; the remaining P0s are
external legal and content gates.
