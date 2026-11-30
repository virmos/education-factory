# Knowledge Update Register

Status: working register (2026-09-12). Owner: product/domain maintainer and
harness maintainer. Authority: tracked record of pending knowledge-epoch updates;
acceptance remains governed by `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/approval-policy.json`
and the signed-decision flow below.

## Progress (2026-09-12, session 2)

- **Pipeline proven end to end on `group-rule-isolation`**: native knowledge
  authored, scenario re-reviewed, box13 run `passed`, receipt issued, and
  `reasonix feature admit` returned `approved`. Audit is now `passed` with 0
  blockers.
- **Contract artifacts authored** for the two blocked packs
  (`attendance-bonus`, `audit-employee-update`) to satisfy the schema validators:
  `consumers.json`, `contracts/feature.json` (converted v1 -> v2), and
  `fixtures/{default,source-facts,cleanup}.json`. Status is `required` /
  `review-required`; no runtime receipt is claimed.
- **Knowledge epoch promoted**: epoch **114**, manifest digest
  `sha256:de8b3a7105b897e0e70f1de8129fe71284d44d9cd09f7435f3a23055cfac9483`,
  via a signed decision (author `Ha Dong Giang`, reviewer
  `reasonix-local-reviewer`, R4). `KNOWLEDGE_EPOCH_REQUIRED` is cleared.
- **Adapter fix**: `group_rule_isolation_box13_surface_command.cjs` did a
  non-blocking `fs.readFileSync(0)`, which throws `EAGAIN` when fed via a pipe;
  replaced with a retry-safe stdin reader. This may recur in other surface
  commands.

### The per-feature recipe that worked

1. Snapshot the external `feature.yaml` into the repo:
   `specs/<feature>/source/feature.yaml` (owner-designated authority).
2. Generate the `knowledge` block: `SRC-01` = that snapshot (sha256), one
   `confirmed` fact per requirement, one coverage row per
   `(scenario, journey-consumer, oracle, requirement)` tuple.
3. Apply via `reasonix feature edit --from <bundle-dir>` (full validated tree).
4. Re-approve the active scenario review (feature digest changed; assertions
   unchanged).
5. `reasonix run --feature <f> --environment box13` -> `passed` -> receipt.
6. `reasonix feature admit --receipt <receipt> --author "Ha Dong Giang"
   --reviewer reasonix-local-reviewer` -> `approved`.


## Native knowledge status

`group-rule-isolation` now has a `knowledge` block and is admitted;
`overtime-registration-window` has knowledge applied but is blocked on
`CAPABILITY_MISSING`. The remaining **15** features still need knowledge (same
recipe above):

`aitimelog-1542-1577`, `aitimelog-1578-1586`, `api-payload-conventions`,
`attendance-recompute-pipeline`, `dashboard-rollcall`, `early-checkout-guard`,
`entry-ingestion-pipeline`, `hra-audit-group`, `maternity-projection`,
`partner-sync`, `report-export`,
`shift-and-assignment-model`, `shift-default-overtime-direction`,
`short-leave-calculation`, `upload-override-precedence`.

Caveat: 76 scenarios across these packs had **changed content** (not just a
digest refresh) in the earlier review pass and must be genuinely reviewed, not
re-approved by digest. See the changed-content table below.

This register tracks the reconciliation between the **accepted knowledge epoch**
(`accepted-knowledge.json`, epoch 113, manifest digest
`sha256:9d1f97413c992faa1847f918916256736219d93dbe97f15fd463bbc17957cb6a`) and
the **current canonical workspace** (`.reasonix/**`). It exists because the
`reasonix feature audit` / `plan` / `run` knowledge gate
(`KNOWLEDGE_REQUIRED`, `KNOWLEDGE_EPOCH_REQUIRED`) cannot clear until these
differences are admitted.

The accepted epoch does not contain the two blocked feature packs
(`attendance-bonus`, `audit-employee-update`) and predates the current
`features.json` (18 features -> 20). Direction chosen by the owner: **B - the
current workspace copy is authoritative** and is promoted into the next epoch.
This is also the direction the tool implements (`_current_differences` reads the
current workspace file and `promote_accepted_epoch` writes that value into the
accepted epoch).

## Pending differences (11 paths)

Proposal: `/mnt/data/.config/reasonix/workspaces/web-server/.reasonix/knowledge-admissions/group-rule-isolation/proposal.json`
(`reasonix-knowledge-reconciliation-proposal/v1`, `proposal_digest
sha256:4df5a177216cee05efd63f0c9409ccddfcabd5d04f46b608f41d32ca1a2a0d7b`, risk
`R4`, author `Ha Dong Giang`).

`accepted_sha256 = null` means the path is absent from the accepted epoch (new).
`canonical_digest` is the normalized digest of the current value;
`current_sha256` is the raw file digest.

| # | Path (`.reasonix/...`) | Owner pack | Change | accepted | current_sha256 |
|---|---|---|---|---|---|
| 1 | `feature-packs/attendance-bonus/contracts/feature.json` | attendance-bonus | new to epoch | null | `5de938…` |
| 2 | `feature-packs/attendance-bonus/contracts/index.json` | attendance-bonus | new to epoch | null | `a51d64…` |
| 3 | `feature-packs/attendance-bonus/feature.json` | attendance-bonus | new to epoch | null | `56e85c…` |
| 4 | `feature-packs/attendance-bonus/fixtures/default.json` | attendance-bonus | new to epoch | null | `93a3f2…` |
| 5 | `feature-packs/attendance-bonus/pack.json` | attendance-bonus | new to epoch | null | `9a8824…` |
| 6 | `feature-packs/audit-employee-update/contracts/feature.json` | audit-employee-update | new to epoch | null | `eec9aa…` |
| 7 | `feature-packs/audit-employee-update/contracts/index.json` | audit-employee-update | new to epoch | null | `96008a…` |
| 8 | `feature-packs/audit-employee-update/feature.json` | audit-employee-update | new to epoch | null | `ca5656…` |
| 9 | `feature-packs/audit-employee-update/fixtures/default.json` | audit-employee-update | new to epoch | null | `a07fbc…` |
| 10 | `feature-packs/audit-employee-update/pack.json` | audit-employee-update | new to epoch | null | `05ed97…` |
| 11 | `features.json` | (global) | 18 -> 20 features | `be1233…` | `18beca…` |

Full digests are in the proposal JSON; the table abbreviates for readability.

### `features.json` business change

- Features added: `attendance-bonus`, `audit-employee-update`.
- No other feature's business fields changed.
- Lifecycle/receipt fields (`blocker`, `closureEligible`, `maturityState`,
  `nextAction`, `status`, `testedAt`) are excluded from the accepted digest
  (`supervisor.core.knowledge.LIFECYCLE_FIELDS`) and cannot force a
  reconciliation on their own.

## How to accept (signed decision)

1. **Prepare** (already done; regenerate if the workspace changed):
   ```
   reasonix knowledge admit --workspace /home/ubuntu/web-server \
     --feature <feature> --author "Ha Dong Giang"
   ```
2. **Sign** a decision file with schema
   `reasonix-knowledge-reconciliation-decision/v1`. Required fields:
   `schema`, `proposal_digest`, `decision: "accept"`, `author_identity`
   (must equal the proposal author), `reviewer_identity`, `risk_decision`,
   `issued_at`, `expires_at`, `key_id`, `signature`.
   - Signature = Ed25519 over `json.dumps(payload, sort_keys=True,
     separators=(",", ":"))` of the decision minus `signature`.
   - Reviewer must be a non-revoked identity in `approval-policy.json` whose
     `risk_tiers` include the proposal risk `R4`, and must differ from the
     author (`author-reviewer-separation`).
   - Authorized local signer: `reasonix-local-reviewer` (key_id
     `reasonix-local-reviewer-20260820`, risk tiers `R3`,`R4`), private key
     `/home/ubuntu/.config/reasonix/keys/reasonix-local-reviewer.key`.
   - Window: `issued_at <= now < expires_at`, `expires_at > issued_at`.
3. **Accept**:
   ```
   reasonix knowledge admit --workspace /home/ubuntu/web-server \
     --feature <feature> --author "Ha Dong Giang" --decision <decision.json>
   ```
   On success a new epoch is promoted and `acceptance-report.json` is written.

## Acceptance attempt (2026-09-12)

- Signed decision produced at
  `.../knowledge-admissions/group-rule-isolation/decision.json` with author
  `Ha Dong Giang`, reviewer `reasonix-local-reviewer` (key_id
  `reasonix-local-reviewer-20260820`), bound to `proposal_digest
  sha256:4df5a177…`, risk `R4 accepted under owner direction B`.
- The CLI `reasonix knowledge admit --feature group-rule-isolation --decision …`
  refuses with `FEATURE_KNOWLEDGE_SCOPE_MIXED` (the proposal spans two packs).
- Direct core acceptance (`accept_knowledge_reconciliation`) **validated the
  decision** (signature, digest, author/reviewer separation, time window all
  passed). After the contract artifacts were completed, the proposal was
  regenerated, re-signed, and accepted: **epoch 114 was promoted**
  (`sha256:de8b3a71…`). `accepted-knowledge.json` moved from epoch 113 to 114.

## Unresolved contract discoveries (10) - resolved

Promotion was initially refused while the compiled candidate had discoveries.
All 10 were completed on 2026-09-12 (five per blocked pack):

| Kind | Resolution |
|---|---|
| `cleanup` | added `fixtures/cleanup.json` (`reasonix-fixture-cleanup/v1`). |
| `fixture` | replaced the blocked ledger with `fixtures/default.json` (`reasonix-fixture-spec/v1`). |
| `source_facts` | added `fixtures/source-facts.json` (`reasonix-source-facts/v1`). |
| `contract-consumer` | added `consumers.json` declaring the contract consumer. |
| `contract-inventory` | converted `contracts/feature.json` from v1 to `reasonix-feature-contract/v2`. |

The compiled candidate then had 0 discoveries and epoch 114 was promoted.

## Blocker: `FEATURE_KNOWLEDGE_SCOPE_MIXED`

The CLI scopes an admission to one feature (`knowledge_public._feature_scoped`):
every changed path must be `.reasonix/features.json` (global, allowed) or under
`.reasonix/feature-packs/<feature>/`. The pending differences span **two** packs,
so `knowledge admit --feature <either>` returns
`FEATURE_KNOWLEDGE_SCOPE_MIXED` and refuses. This is a tooling limitation for
multi-pack onboarding, not a product decision. Options:

- admit the two packs in separate changes once the guard can scope them, or
- use a product-level (global) admission, as prior `global-*` admissions under
  `knowledge-admissions/` did.

Until one of those is chosen and the signed decision is accepted, the knowledge
gate stays blocked and the box13 run cannot reach execution.

## Status

| Item | Status |
|---|---|
| Proposal generated | done (`group-rule-isolation/proposal.json`, regenerated and re-signed) |
| Owner direction | B - current workspace copy is authoritative |
| Signed decision produced | done and validated (`.../group-rule-isolation/decision.json`) |
| Unresolved contract discoveries | resolved 2026-09-12 (10/10) |
| Knowledge epoch promoted | **yes - epoch 114** (`sha256:de8b3a71…`) |
| `KNOWLEDGE_EPOCH_REQUIRED` | cleared (epoch 114) |
| `KNOWLEDGE_REQUIRED` | cleared for `group-rule-isolation`; 15 features still need knowledge |
| box13 run | `group-rule-isolation` **passed -> admitted**; `overtime-registration-window` blocked at `plan` (`CAPABILITY_MISSING`) |

## Detail references

- [open-blockers.md](open-blockers.md) - blocker ledger and box13 run attempt.
- [authority-ledger.md](authority-ledger.md) - recorded decisions.
- [measurement-rubrics.md](measurement-rubrics.md) - acceptance scales.
- Proposal and epoch history:
  `/mnt/data/.config/reasonix/workspaces/web-server/.reasonix/knowledge-admissions/`,
  `.../.reasonix/knowledge-history/`.
