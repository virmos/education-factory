# Round 07 — UX for two audiences and accessibility

**Verdict**: PASS after fixes
**Lens**: Can a Grade 4 learner and an open learner each complete the loop on a
phone, with a screen reader, and without being misled?
**Scope**: `UX-FLOWS` §1–13; `API` session/result/reveal; `LLD` §4.3/§12;
`spec.md` FR-024–028/105/110–111.

---

## Findings

### R7-01 — The two doors used "lớp" for both grade and classroom

**Severity**: P1
**Location**: `UX-FLOWS` §1/§3.1
**Claim**: The open door said "Chọn lớp" for grade, while the class door said "Nhập
mã lớp" for classroom. A learner cannot tell whether "lớp" means Grade 4 or a
classroom.

**Evidence**: UX §1 mock and explanatory bullet; §3.1 "Grade: 6, 7, 8, or 9".

**Why it matters**: The two-door entry is the product's central UX claim. Ambiguous
copy sends open learners to the class door.

**Disposition**: **Fixed.** The open side uses **"Khối"** for grade and the class
side uses **"lớp"** for classroom. The grade list is data-driven 1–5 with Grade 4 as
the pilot default. Cross-reference R1-01 for the grade-band correction.

### R7-02 — A class code exposed names before membership proof

**Severity**: P0
**Location**: `UX-FLOWS` §2.1; `API` §2
**Claim**: The learner joined by entering a class code and selecting a name from the
roster. The roster was visible to anyone with the code.

**Disposition**: **Fixed in Round 6 (R6-06).** The flow now requires a per-learner
PIN or school SSO; the roster is never returned to a code-only visitor. This round
adds the UX copy: one neutral error for a wrong code or PIN.

### R7-03 — The phenomenon mechanism was hidden only in the client

**Severity**: P1
**Location**: `UX-FLOWS` §5.3; `LLD` §4.3; `API` session payload
**Claim**: The player said "the mechanism is hidden until the learner writes a
claim". If the mechanism was in the session payload and hidden with CSS, a learner
could inspect it, and the "explain first" pedagogy was not enforced.

**Evidence**: UX §5.3; API session payload did not exclude `mechanism`; no reveal
endpoint.

**Why it matters**: The observe → explain sequence is the product's main pedagogical
claim. A client-side hide is not a control.

**Disposition**: **Fixed.** The session payload excludes `mechanism`,
`model_answer`, and `answer_key`. Added
`POST /practice/sessions/{id}/items/{item_version_id}/reveal`: a non-empty claim
(≥10 characters) is required, the reveal is server-side, idempotent after the claim,
and audited. Added FR-028, `CLAIM_REQUIRED`, and T-26.

### R7-04 — The result could say "Vững" with one observation

**Severity**: P1
**Location**: `UX-FLOWS` §6.1; `API` result
**Claim**: The mock result showed "Em đang vững ✓ Dòng năng lượng" without an item
count. The display gate says no band below three distinct items, but the strength
line could bypass it.

**Evidence**: UX §6.1; A1 display rules; API result `sufficient` field.

**Why it matters**: A single correct answer presented as "solid" is the exact
overclaim the package warns about.

**Disposition**: **Fixed.** A strength line requires at least three distinct items.
Below that, the copy is "Bắt đầu tốt" and no band. Added T-27.

### R7-05 — Accessibility had no non-drag path for hotspots

**Severity**: P1
**Location**: `UX-FLOWS` §5.1/§10; `spec.md` FR-110
**Claim**: The accessibility table covered keyboard, screen reader, motion, and
errors, but not image hotspots or drag interactions. A hotspot-only item could be
unanswerable by keyboard or screen reader. Video preload and `Save-Data` were also
unspecified.

**Evidence**: UX §5.1 media table; §10 accessibility table; FR-110.

**Why it matters**: WCAG 2.2 AA is a release gate; a single hotspot-only item fails
it. The low-bandwidth promise also fails if video preloads by default.

**Disposition**: **Fixed.** Every hotspot has a list or keyboard alternative; no
drag-only action. Video preload is off; `Save-Data` is honored; poster first. Added
the rows to UX §10.

### R7-06 — Guest progress loss was undisclosed

**Severity**: P2
**Location**: `UX-FLOWS` §3.2
**Claim**: Progress lived on the device and server against a guest cookie, but the
UI did not say that clearing cookies loses progress.

**Disposition**: **Fixed.** The open path states this before practice and offers an
optional account.

### R7-07 — "Configured age" was not configured

**Severity**: P2
**Location**: `UX-FLOWS` §3.2/§7.2
**Claim**: The photo path said "if the learner is under the configured age", but no
age or configuration existed.

**Disposition**: **Fixed.** The copy now depends on an active photo consent and,
where required, guardian consent; if absent, the photo path is disabled. The exact
legal threshold is a counsel decision in the FR-114 gate, not a hardcoded UX number.

### R7-08 — The result screen's copy could blame the learner

**Severity**: P3
**Location**: `UX-FLOWS` §12
**Claim**: The copy table already prefers "Cần thêm dữ liệu để kết luận" over "Em
yếu phần này", but the weak-concept card in §6.1 still used "Em cần củng cố". That
is acceptable but close to a deficit label.

**Disposition**: **No change required**; the wording is specific and non-punitive.
Recorded as a P3 observation for the pilot copy test.

---

## Residual risks

1. The two-door home page has not been tested with real Grade 4 learners; the copy
   is a design hypothesis.
2. The phenomenon player's four steps may be too long for a 10-minute session; the
   pilot must measure completion and drop-off.
3. WCAG 2.2 AA is a target with an axe + manual script; no audit has run on the new
   surfaces.
4. The `Save-Data` path is specified but not implemented; S4 must prove it.

## Round decision

No open P0. The two audiences have distinct, unambiguous entry copy; the pedagogy
is enforced server-side; the result cannot overclaim; and the accessibility path has
a non-drag alternative.
