# Measurement Rubrics

Status: standards (2026-09-12). Owner: product/domain maintainer and harness
maintainer.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

This hub defines the project **measurement scale**: the ordinal
rubrics an independent reviewer applies to a feature-pack status, a harness risk
classification, a blast radius, an evidence bundle, a per-obligation coverage
claim, an enforcement level, and a completion claim. A scale is ordinal: the
higher level implies the lower ones. Counts (scenarios, tests, files, consumers)
are not scales and are never quality metrics (`KFP1106`).

## 1. Feature / pack status scale

Four distinct vocabularies are in play and must not be conflated:

1. **`feature_list.json` registered status** — the value an entry in the routing
   registry actually carries. Observed on 2026-09-12: `pass` (4), `active` (5),
   `review-required` (8), `runtime-certified` (1), `blocked` (2) = 20 features.
   The registered value is the routing registry's field; the semantic source is
   the canonical authoring checklist
   `knowledge-first-feature-pack-authoring-checklist.md` ("Lifecycle" state
   table, lines 412-423).
2. **Pack-doc maturity token** — a non-registered label carried in a feature-pack
   document (`docs/feature-packs/*.md`), such as `contract-review` or
   `runtime-certified`. It is not a `feature_list.json` status and cannot
   substitute for one. Since 2026-09-12 the repo pack docs carry the registry
   value plus this explicit non-registered maturity.
3. **External human source `status`** — the `status:` field inside
   `.reasonix/source/features/<id>/feature.yaml`. As of 2026-09-12 all 20
   directories carry `status: active`; this is a different field from the
   `feature_list.json` registered value and it does not track review/closure
   state.
4. **External pack-descriptor `status`** — the `status:` field inside
   `.reasonix/feature-packs/<id>/feature.json`: `closure-ready` (10) or
   `review-required` (10) on 2026-09-12. `reasonix feature audit` reports it as
   `descriptor_status`; it is not registry acceptance.

The table below scores the registered `feature_list.json` value only.

| Registered value | Meaning | Exit criteria / next gate | Source ref |
|---|---|---|---|
| `pass` | All mandatory admission predicates currently hold for the named surface and manifest. | `feature audit` exit 0, fresh receipt, admitted manifest = deployed manifest; maps to `verified-for-manifest-digest`. | Checklist "Universal pass contract"; `api-payload-conventions.md:166` |
| `runtime-certified` | Historical maturity label asserting a prior admitted run; it is not an alias for `verified` and is auto-demoted on drift. | Re-verify freshness or accept demotion; never promote on the label alone. | Checklist `demoted` state; `legacy/harness/evidence/codex-rbac-escape-review-20260905/independent-review/findings.md` |
| `active` | Feature is in normal development/verification; evidence may be incomplete. | Complete every selected obligation in one window before claiming `pass`. | `impact-matrix.md` pack table |
| `review-required` | Authoring/execution happened but review, compile, plan, worker, browser, parsed-artifact or current-window closure is incomplete. | Close the missing stage or keep the pack non-green. | `report-export.md:1296`; `KFP1006`, `KFP1010` |
| `blocked` | A named external condition prevents a mandatory gate. | Record owner, failure response and exact rerun condition; never convert to green. | Checklist line 420; `docs/standards/change-taxonomy.md` CT-03 |

### Pack-descriptor and maturity tokens (not registered values)

| Token | Meaning | Exit criteria / next gate | Source ref |
|---|---|---|---|
| `contract-review` | Pack contract is still being reviewed; explicitly not runtime-certified. | Bind contract + execute before runtime claims. | `docs/feature-packs/partner-sync.md:3,49` |
| `closure-ready` | External pack-descriptor status (`feature-packs/<id>/feature.json`); the audit reports it as `descriptor_status`. It is **not** a registry status and not acceptance by itself. Do not read it as green while any required evaluator, escape replay, blocker or `pending` consumer row remains open. | Only after the §7 green/closure conjunction and a fresh manifest-bound receipt. | `feature-packs/<id>/feature.json`; §7 above; `docs/standards/consumer-matrix.md` consumer-family trace table |

## 2. Harness risk-classification scale

Source: `docs/general_harness/harness.md` "Risk Classification" (lines 198-206).

| Classification | Use when | Required evidence | Not acceptable |
|---|---|---|---|
| `browser-required` | Correctness depends on visible controls, frontend-built params/body, route state, dropdown/search, upload/download, async polling, stale cache, cross-page refresh or transformed output. | Browser action + network request/response + rendered/downloaded assertion. | Screenshot without request; `partial-controls-not-found`. |
| `api-contract-required` | UI depends on exact response shape, filters, pagination, enum names, validation errors or task fields, but not one visible control. | API contract or browser network assertion of request/response semantics. | HTTP 200 or "truthy" body. |
| `backend-gate-ok` | Pure calculation/projection/source-precedence where a representative browser journey already covers the UI. | Unit/integration/scenario evidence + pointer to the representative browser contract. | Bare unit pass with no representative journey. |
| `manual/blocked` | Missing account, fixture, control, environment or third-party dependency. | Blocker evidence and next repair step under `.assets/`. | Silence or `not-applicable` without a reason. |

## 3. Risk / blast-radius scale

Source: `AGENTS.md` GitNexus rule (run `impact({target, direction:"upstream"})`
before editing any symbol; warn HIGH/CRITICAL) and `impact-matrix.md` escalation.
Run GitNexus first; the reviewer action scales with the reported callers.

| Level | Trigger | Required reviewer action | Fail behavior |
|---|---|---|---|
| `LOW` | Local symbol; no route/consumer/contract/DB reach; 0-1 packages. | Author + peer inspect the caller list; run nearest unit tests. | Record callers. |
| `MEDIUM` | One app/layer or 1-2 overlapping packs; bounded consumers. | Peer review of node impact; run mapped tests and scenario YAML. | Block if a sibling consumer is untraced. |
| `HIGH` | Multi-app, shared helper used by >=2 consumer families, migration, or permission/scope rule; GitNexus warns HIGH. | Independent review + adversarial challenge + every overlapping pack updated in the same change. | Stop and warn before edit. |
| `CRITICAL` | Tenant/scope/authorization boundary, HRE/HRA separation, recompute/publication ordering, live-data repair, or unbounded callers. | Independent review, escalation, explicit blast-radius bound, fail-closed rollout. | Do not edit until bounded. |

## 4. Evidence-strength scale

Sources: `harness.md` "Non-Negotiable Rules" and "Validation Domains";
`AGENTS.md` "Non-negotiable process"; checklist "Universal pass contract".

| Level | Evidence | Counts as proof for | Does not count for |
|---|---|---|---|
| 0. Inspection-only | Read code/paths; claim from inspection. | Triage only. | Any obligation. |
| 1. Static / narrative | Prose analysis, path list, document-validator pass. | Worklist creation. | Behavior; `AGENTS.md` forbids claiming fixed from inspection. |
| 2. Unit / integration | Mocked/isolated tests, direct ORM/service calls. | `backend-gate-ok` when a representative browser journey exists. | Browser/worker/artifact user surfaces; control evidence only. |
| 3. Same-consumer runtime | Live route/page + browser-captured request; live trigger -> task id -> poll -> parsed artifact; repeated dashboard reads. | The exact failing consumer path. | Release coherence across components. |
| 4. Fresh deployed runtime + negative control | Level 3 in one window on admitted = deployed manifest, plus nearest negative/control row and recovery/cleanup. | Closure. | Unknown future defects. |

## 5. Coverage-confidence scale per obligation

Sources: `feature-knowledge-index.md` (planned evaluator vs. observed results);
checklist Gate 10 (`KFP1000`-`KFP1006`) and Gate 11 (`KFP1100`-`KFP1103`).

| Level | Obligation state | Required artifact |
|---|---|---|
| `missing` | No owner, evaluator or scenario. | Assign owner, oracle, negative control. |
| `planned` | Draft evaluator recorded, explicitly unexecuted. | Binding task; not coverage. |
| `written` | Checked-in evaluator, not run in the current window. | Execute in the same manifest. |
| `executed` | Ran in the current window with fresh evidence. | Reconcile selected = collected = completed = evidenced. |
| `independently challenged` | Independent semantic + adversarial review passed (`KFP1006`). | Reviewer identity and findings. |
| `escaped-and-replayed` | Known escape/regression incl. applicable escape replay (`KFP1000`, `KFP1100`-`KFP1103`). | Fail-first assertion + negative control. |

## 6. Compliance scale across the four enforcement levels

Source: `feature-knowledge-index.md` "Generality and enforcement" (lines 98-103).
Checklist text alone does not guarantee AI compliance; the document validator
verifies structure and parity, not statement meaning.

| Level | Question | Evidence |
|---|---|---|
| 1. Instructions discoverable | Is the rule reachable from the startup/routing path? | Pointer resolves; byte-identical mirror (`KFP1109`). |
| 2. Observed AI behavior | Did the agent actually apply it in its plan/actions? | Knowledge receipt, fact ledger, selected profiles (`KFP1100`). |
| 3. Executable rejection | Does an executable check reject the wrong behavior? | Evaluator command, fail-first assertion, mutant killed (`KFP1000`, `KFP1001`). |
| 4. Fresh release evidence | Does current deployed evidence prove it? | Fresh manifest-bound receipt, `feature audit` exit 0. |

## 7. Definition of green / closure

A claim is green only as a conjunction of all conditions below
(checklist "Verification predicate", lines 913-942; "Universal pass contract",
lines 105-128; `AGENTS.md` "Non-negotiable process"; `docs/general_harness/harness.md`):

- knowledge reviewed; material unknowns = conflicts = 0;
- behavior contract and data contract complete; exact oracles for 100% of
  declared obligations and applicable outcomes;
- requirements = scenarios = contracts = bindings = planned = completed =
  evidenced = receipted as exact ID sets;
- 100% applicable escape replay, authorization data-plane replay and browser
  action authenticity;
- evidence bound to semantic/source/schema/config/environment digests;
- admitted manifest = deployed manifest; independent challenge passed;
- cleanup and liveness closed; no retry-assisted pass; `feature audit` exit 0.

Anti-patterns that must **not** count as green: HTTP 200; a task id; a toast;
file existence; permission/menu projection alone; API/UI agreement on the same
wrong contract; a checked-in script suite without the scenario inventory; a
pass-on-retry; a historical receipt after semantic change (`KFP014`, `KFP016`,
`KFP024`, `KFP026`, `KFP031`; `harness.md` "Required Harness Output").

## 8. Reviewer scoring rubric

Score each dimension `0` / `partial` / `full`; any `0` on a required dimension
blocks. Source: checklist "Universal pass contract" rows.

| Dimension | 0 | partial | full |
|---|---|---|---|
| Knowledge (spec) | Missing/conflicted facts | Some but not all facts traced | Confirmed, no material unknowns |
| Oracle strength (spec/pack) | Status/truthy/toast proxy | Exact for happy path only | Exact per obligation + named wrong implementation |
| Consumer parity (pack) | One consumer stands for siblings | Some consumers traced | Every independent consumer has same-consumer proof |
| Execution integrity (evidence) | Zero/partial/skipped | Ran but IDs unreconciled | Selected = completed = evidenced = receipted |
| Challenge (evidence) | None | Author self-review | Independent semantic + adversarial + escape replay |
| Release coherence (evidence) | Local/stale digest | Some components bound | Knowledge/source/schema/image/env/receipt agree |

## Detail references

- `docs/harness/knowledge-first-feature-pack-authoring-checklist.md` — "Lifecycle",
  "Universal pass contract", "Global compiler/admission failures",
  "Verification predicate", Gates 10 and 11.
- `docs/general_harness/harness.md` — Risk Classification, Bug Escape Contract,
  Non-Negotiable Rules, Validation Domains, Required Harness Output.
- `AGENTS.md` — "Non-negotiable process", GitNexus rule;
  `docs/standards/checklist-index.md` for gates.
- `docs/agent-memory/feature-knowledge-index.md` — "Generality and enforcement",
  reference facts and evaluator/evidence coupling.
- `.specify/memory/constitution.md` — Authoring Laws 3, 4, 9, 10, 11.
- Siblings: [change-taxonomy.md](change-taxonomy.md),
  [impact-matrix.md](impact-matrix.md), [consumer-matrix.md](consumer-matrix.md),
  [requirements-taxonomy.md](requirements-taxonomy.md),
  [scenario-generation.md](scenario-generation.md),
  [escape-register.md](escape-register.md).
