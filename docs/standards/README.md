# Documentation Standards Hub

Status: routing index, 2026-09-12. Owner: product/domain maintainer and harness
maintainer. Authority: general document. This hub is the single entry point for
the documentation and AI-workflow system; it routes to the canonical checklist,
feature pack, harness document or release receipt. It never replaces one.

## Purpose

Answer four questions in order before any change:

| Axis | Question | Owner document |
|---|---|---|
| 1. Domain | Which product domain does this touch, and what else must be reviewed? | [domains.md](domains.md) |
| 2. When to use which | What kind of change is it, and which path/gate/artifacts does it require? | [change-taxonomy.md](change-taxonomy.md) |
| 3. Checklist | Which checklist or gate applies? | [checklist-index.md](checklist-index.md) |
| 4. Measurement | How is acceptance measured (scales, closure conjunction)? | [measurement-rubrics.md](measurement-rubrics.md) |

Supporting standards: [authoring-pipeline.md](authoring-pipeline.md) (the single
process home: one section per pipeline stage, stage → artifact → gate routing,
obligation co-location and back-edge rules), [consumer-matrix.md](consumer-matrix.md) (consumer families
a value must reach), [impact-matrix.md](impact-matrix.md) (blast radius and
`runWhenChanged`), [requirements-taxonomy.md](requirements-taxonomy.md) (FR/NFR
requirement catalog and per-field contract patterns), [spec-tightness-parity.md](spec-tightness-parity.md)
(the eight status/ID/obligation/consumer/authority/field/receipt/index parities
required before admission), [spec-lint.md](spec-lint.md) (the deterministic
machine specification linter: rule catalog, manifest schema, stages, exit codes
and repair workflow; comprehensive guide hub in [docs/spec-lint/README.md](../spec-lint/README.md)),
[scenario-generation.md](scenario-generation.md) (derive
scenarios; each obligation cell carries its failure case), [escape-register.md](escape-register.md) (known escapes and replay),
[authority-ledger.md](authority-ledger.md) (recorded decisions),
[open-blockers.md](open-blockers.md), [knowledge-updates.md](knowledge-updates.md)
(pending knowledge-epoch updates), [glossary.md](glossary.md) (shared
vocabulary).

## Axis 1 — Domain

[domains.md](domains.md) decomposes the product into domains, names the code
areas, the canonical feature pack(s), the mapped harness doc and the primary
business/architecture doc, and lists the cross-domain dependency edges. Route a
change through the entry that matches its surface; a change spanning two rows
reviews every listed domain and pack.

Domain detail documents under `docs/ddd/`, `docs/memory/`, `docs/harness/` and
`docs/feature-packs/` own the business rules themselves. The gate-access
(Ra Vào Cổng) direction invariants, for example, live in
[docs/harness/gate-access.md](../harness/gate-access.md), routed from the
entry-ingestion row; they are deliberately not restated in the global router.

## Axis 2 — When to use which

Classify the change, then read the required startup sources and gates.
[change-taxonomy.md](change-taxonomy.md) owns the full change-type table
(CT-01 new feature … CT-11 harness change) and the artifact matrix.

| Change | Classify with | Minimum gate |
|---|---|---|
| New feature / feature pack | `change-taxonomy.md` CT-01 | Knowledge-first authoring + admission + `.specify/memory/constitution.md` |
| Feature extension | CT-02 | Extend the existing pack; same gates for the changed surface |
| Domain / business rule | CT-03 | Domain-Change Feature-Pack Synchronization Rule |
| Bugfix / escaped bug | CT-04 | Bug Escape Contract + escape analysis in the harness doc |
| API / contract / payload | CT-05 | Admission contract-fidelity gate + API payload conventions |
| UI-only | CT-06 | Browser-required classification + UI interaction contract |
| Async / worker / task | CT-07 | Worker provenance + parsed-artifact closure |
| Authorization / RBAC | CT-08 | RBAC enforcement ledger; one consumer obligation per Jira comment |
| Data migration / backfill | CT-09 | Source-data repair proof; idempotent, generation-safe rerun |
| Documentation-only | CT-10 | Document-writing checklist; preserve all content |
| Harness / runner | CT-11 | New-feature-pack K/L + capability/adapter checklist |

If two types apply, the stricter blocking condition governs. The detail table,
the artifact matrix and the request-to-admitted-change flow are in
[change-taxonomy.md](change-taxonomy.md).

For the authoring process itself — stage order, per-stage artifact/template,
owner role, gate and anti-pattern — route to
[authoring-pipeline.md](authoring-pipeline.md). It is the single process home;
every process document named below is a catalog, a log, a template or a thin
router to it.

## Axis 3 — Checklist

[checklist-index.md](checklist-index.md) is the inventory of every checklist,
gate and validator, with its trigger, output and authority. Start there when the
question is "which checklist do I run for this?" and follow the canonical source
it names; the repo mirror of the universal baseline must stay byte-identical to
the installed canonical copy.

## Axis 4 — Measurement

[measurement-rubrics.md](measurement-rubrics.md) owns the ordinal scales an
independent reviewer applies: feature/pack status, harness risk classification,
blast radius, evidence strength, per-obligation coverage, enforcement level, and
the definition of green/closure conjunction. Counts (scenarios, tests, files,
consumers) are not scales and never quality metrics. A claim is green only when
every condition in the closure conjunction holds; HTTP 200, a task id, a toast,
file existence and API/UI agreement on the same wrong contract are not green.

## Layer model

| Tier | Location | Role | Mutability |
|---|---|---|---|
| 0. Entry hubs | `AGENTS.md`, `CLAUDE.md`, `.claude/skills/*/SKILL.md`, `.kilo/`, `.agent/` | Agent/startup routing. Thin; link down. | Optimized, additive |
| 1. General standards | `docs/standards/*.md` (this directory) | Cross-cutting domains, matrices, taxonomies, rubrics. Stable, concise, reference detail. | Owned by this layer |
| 2. Detail product docs | `docs/harness/*.md`, `docs/memory/*.md`, `docs/ddd/*.md`, `docs/architecture/*.md`, `docs/agent-memory/*.md`, `feature_list.json`, `.specify/*` | Canonical per-feature behavior, evidence and contracts. Domain business rules live here, not in Tier 1. | Only their owners; never destructive |
| 3. External canonical | `/home/ubuntu/.config/reasonix/**`, workspace `.reasonix/**` | Installed canonical checklists, packs, contracts, fixtures, run evidence. | External authority; outranks prose |

The byte-identical mirror rule still applies: the web-server copy of
`docs/harness/knowledge-first-feature-pack-authoring-checklist.md` must stay
byte-identical to the installed canonical copy. Do not restructure it; route to
it.

## General-vs-detail contract

- A **general document** states the rule, the decision table or the scale, then
  links the **detail document** that carries the authoritative full text,
  commands, fixtures and evidence.
- Domain business rules belong to Tier 2. A general document may summarize, but
  it must not become the only home of a domain rule, and it must not restate one
  in full. Duplication drifts; link instead.
- Do not lose content when optimizing: summary is allowed, silent deletion is
  not. If a general document replaces prose from a hub, the removed detail must
  already exist in a referenced detail document, or be moved there in the same
  change.
- Mark unreadable or not-yet-created sources explicitly as `missing` or
  `planned`. A path list is not behavior proof.

## Canonical header for general documents

Every Tier 1 document starts with:

```markdown
# <Title>

Status: <routing index | standards> (YYYY-MM-DD). Owner: <role>.
Authority: general document. Details and acceptance remain in the referenced
canonical sources.

## <sections...>

## Detail references
```

## Detail references

- Universal authoring baseline: `docs/harness/knowledge-first-feature-pack-authoring-checklist.md`
  (byte-identical mirror of the installed canonical copy).
- Installed canonical guides: `/home/ubuntu/.config/reasonix/docs/knowledge-first-feature-pack-authoring-checklist.md`,
  `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-feature-pack-admission-checklist.md`,
  `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-domain-scenario-authoring-checklist.md`,
  `/home/ubuntu/.config/reasonix/docs/guides/reasonix-ai-capability-and-adapter-generation-checklist.md`.
- Product overlay: `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/docs/feature-pack-contract-authoring-guide.md`,
  `/home/ubuntu/.config/reasonix/workspaces/web-server/.reasonix/docs/new-feature-pack-contract-checklist.md`.
- Spec Kit: `.specify/memory/constitution.md` (11 Authoring Laws),
  `.specify/templates/*`.
- Authority and blockers: `docs/standards/authority-ledger.md`,
  `docs/standards/open-blockers.md`.
- Pre-admission artifact parity: `docs/standards/spec-tightness-parity.md`
  (status, requirement IDs, obligation evaluators, consumers, authority, field
  contract, receipt, index freshness).
- Machine specification linter: `docs/standards/spec-lint.md`,
  `docs/standards/spec-lint-rules.json`, `docs/standards/spec-lint.schema.json`,
  `docs/standards/spec-lint-engine.lock.json`, `docs/standards/spec-lint-requirements.lock`;
  documentation hub: `docs/spec-lint/README.md` (guides 01–05); run `python3.12 scripts/lint_spec.py`.
  Planning & escape repair package: `specs/006-spec-lint-enforcement/README.md`.
- Harness: `docs/general_harness/harness.md`, `docs/harness/*.md`,
  `docs/harness/ui-interaction-contracts*.json`.
- Business/architecture: `docs/memory/feature-requirements.md`,
  `docs/agent-memory/memory.md`, `docs/ddd/01-architecture-overview.md`,
  `docs/architecture/developer-quickstart.md`.
- Agent skills (load on demand): `.claude/skills/gitnexus/*` (code intelligence:
  impact, debugging, refactoring, CLI), `.claude/skills/speckit-*` (spec workflow:
  specify, clarify, plan, tasks, analyze, implement, checklist, constitution,
  taskstoissues), and `.claude/skills/documentation-routing/SKILL.md` (this hub).
  Frontend work in `/home/ubuntu/aitimelog-front-end` uses that repo's
  `.claude/skills/aitimelog-frontend-design/SKILL.md`.

## Maintenance

- Update the affected general document in the same change as any domain rule,
  classification, matrix or scale it states.
- After adding/removing a feature pack or harness document, re-check
  [domains.md](domains.md), [impact-matrix.md](impact-matrix.md) and
  `docs/feature-packs/README.md` for count/ID divergence.
- A new escape must update [escape-register.md](escape-register.md) and the
  evaluator that should have caught it (Authoring Law 10).
- **Known workflow-tracking gap.** Tier 0 tool config (`.claude/`, `.cursor/`,
  `.agent/`, `.kilo/`, `.opencode/`) is ignored by `.gitignore` (`.*`), so skill
  and rule edits are local-only and drift per machine. The tracked canonical
  routing is `AGENTS.md` + `docs/standards/`; to share a skill or rule, force-add
  it (`git add -f`) or add an explicit `.gitignore` negation. Do not rely on an
  untracked skill as the only copy of a rule.
