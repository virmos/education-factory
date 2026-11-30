# Implementation handoff and verification commands

This is a plan, not a request to launch implementation in this delivery. Begin with [plan.md](plan.md), [tasks.md](tasks.md), [consumer-research.md](consumer-research.md), [ai-verification.md](ai-verification.md) and parent004 handoff. Preserve all dirty/untracked work and consumed scoring corpora.

## Available now: document validation

```bash
.venv/bin/python specs/005-competitive-mvc/tools/validate_pack.py --self-test --output evidence/codex-competitive-mvc-plan-20260913/authoring.json
```

Only the authoring validator is added by this planning delivery. It checks structure and deliberate invalid-document controls, not product behavior or competitive results. Missing Spec Kit helper scripts were handled manually; `.specify/feature.json` selects this roadmap and its agent context preserves parent004 as an implementation dependency.

## Planned execution after implementation

```bash
# Proposed commands: they do not exist until their tasks implement them.
.venv/bin/python scripts/verify_competitive_mvc.py --scope LOCAL --output evidence/competitive-mvc/NEW_RUN/local.json
.venv/bin/python scripts/verify_competitive_mvc.py --scope COMPETITIVE --output evidence/competitive-mvc/NEW_RUN/comparison.json
.venv/bin/python scripts/verify_competitive_mvc.py --scope SCHOOL --output evidence/competitive-mvc/NEW_RUN/school.json
```

The implementation substitutes a unique run ID and refuses artifact overwrite. LOCAL must execute actual API/browser/workers and parsed artifacts; COMPETITIVE additionally needs actual authorized comparator access; SCHOOL needs genuine current A1–A6 evidence. An absent command returns BLOCKED and cannot be relabeled AI_VERIFIED.

Task order: baseline T001–T006; panel/preparation T079–T081; evaluator/runtime/data T007–T015; authoring and journeys T016–T075; operations T082–T084; local reconciliation T103–T108 with explicit LOCAL selection. Comparator T076–T078 and external T085–T102 execute when their dependencies exist. The tasks file is arranged in this dependency order while retaining stable IDs.

For each future run, record codex_harness_run_id before reproduction, current memory/context, impact and source hashes, fail-first/control evidence, fixes, harness updates, mapped commands and exact verification. Use disposable DBs through existing rehearsal helpers. No reset of data/demo.db; no template writes to real reviewer registries; no real learner data in synthetic fixtures.

## Agent execution schedule

Use coordinator plus three specialists maximum. Separate builder and challenger and assign disjoint files. Run source/lesson fixture design, adversarial test design and security/runtime fixture design concurrently; serialize shared migrations and final integrated runs. A software worker is started as a subprocess and identified by process/build/config receipts. AI teacher personas use fictional accounts only.

## Stop and resume

On missing weights, blocked license purpose, unavailable application runtime or missing comparator account, save exact dependency and attempted command; continue unrelated tasks. Never generate substitute observed results. Resume only dependent qualification when the missing input exists. On source/route/model/config mutation, invalidate affected receipts and recompute the manifest. No passing command changes serving flags.
