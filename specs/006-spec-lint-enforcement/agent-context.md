# Spec Kit agent handoff — 006-spec-lint-enforcement

Status: manually prepared because `.specify/scripts/bash/update-agent-context.sh` is missing. This file is versionable feature context, not a replacement for AGENTS.md or the constitution.

- Goal: implement the plan's source completeness, graph, receipt trust, subject selection and workflow/CI gates against all recorded false passes.
- Active feature: `/home/ubuntu/web-server/specs/006-spec-lint-enforcement`; current Git checkout is develop. Do not infer a branch from Spec Kit's BRANCH field.
- Start with plan.md, knowledge-manifest.json, original review evidence, research.md dependencies, scenario-catalog.json and handoff-matrix.md. Complete OP-03 full required source reads before dependent implementation.
- Python 3.12, strict JSON Schema, existing PyYAML, bounded CJS adapters; no Django initialization. Executable harness code and fixtures remain external.
- Tasks have not been generated. Reserved T001–T192 must become actual fail-first/implementation/verification tasks; add foundation/release tasks after that range.
- No local stack/deployment, receipt mutation, arbitrary document command execution or foreign-source read is authorized by planning alone.
- OP-01 trusted controller interface and OP-02 immutable bundle/CI configuration block their integration claims; offline work may proceed within scope.
- Existing lint can produce false eligibility. A current pre-tasks pass checks only v1 planning declarations; do not use it as certification of the future engine.
