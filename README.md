# Trợ lý Minh chứng KHTN

The repository contains a preserved legacy SQLite P0 prototype (`server.py`)
and the current MVC-shaped FastAPI application under `src/khtn`. The current
application uses PostgreSQL, scoped fictional identities, immutable evidence,
teacher-reviewed instructional checks, durable export/vendor outbox mechanics,
and content-free telemetry. It is an isolated synthetic development build; it
has not been accepted for school use.

See the [current architecture and demo review](docs/implementation/supervisor-review-20260905.md) for findings, improvements, competitive positioning and remaining acceptance work.

The current ML training, data lineage, stress evaluation and fail-closed
promotion boundary are documented in
[production ML readiness](docs/implementation/production-ml-readiness-20260906.md).
The latest artifacts remain diagnostic and unpromoted; the document records
the exact school, reviewer and runtime evidence still required for release.

## Run the current local build

```bash
bash scripts/setup.sh
.venv/bin/python scripts/dev_database.py
.venv/bin/python scripts/migrate.py --local
.venv/bin/python scripts/seed_mvc.py
.venv/bin/python -m khtn --local
```

Open [http://127.0.0.1:8872](http://127.0.0.1:8872) and select a clearly marked
fictional account. The setup script keeps PostgreSQL on loopback and stores its
local credentials outside the static file allowlist. See
[`docs/implementation/local-operations.md`](docs/implementation/local-operations.md)
for the worker, experimental inference, print, vendor and study-analysis
commands.
Dependency intake templates are kept separate from runtime configuration: [vendor-intake.json](integrations/vendor-intake.json), [deployment-security-intake.json](docs/implementation/deployment-security-intake.json), [legal-operational-intake.json](docs/implementation/legal-operational-intake.json), and [evaluation-intake.json](docs/implementation/evaluation-intake.json). The [security control matrix](docs/implementation/security-control-matrix.md) identifies local evidence and the external A4 boundary.

## Verify the current build

```bash
.venv/bin/pytest -q tests/unit tests/integration
for f in app.js web/*.js scripts/browser_capture.js; do node --check "$f"; done
.venv/bin/python scripts/rehearse_recovery.py --local
.venv/bin/python scripts/verify_mvc.py --mode local \
  --environment isolated-local-synthetic --run-id UNIQUE_RUN_ID
```

The routed harness deliberately reports partial routes as blocked. A passing
synthetic suite or a local demonstration is not evidence for a trained model,
instructional effect, vendor delivery, production security, legal approval or
teacher-time savings. The current status is recorded in
[`docs/implementation/tracker.json`](docs/implementation/tracker.json).

## Scope boundary

The legacy demo and the MVC local build use fictional data only. No real learner
collection, external vendor contact, contract execution, shared production
deployment or outcome claim is authorized. The supplied Vietnamese textbooks
may be processed locally for explicitly experimental development, but no rights
or permission record has been verified. A1–A6 remain unmet until the required
rights, held-out evaluation, authorized study, vendor receipt/readback,
production assessment, legal authorization and paired teacher measurements are
available.

## Algorithm observatory

The synthetic workspace links to the [local algorithm observatory](http://127.0.0.1:8872/algorithm-lab.html):
recorded E5/BM25/RRF traces, source-confirmed excerpts, real PostgreSQL B-tree
measurements, shortest prerequisite paths and an interactive CAP simulation.
See [gauntlet loop 4](docs/implementation/demo-gauntlet-20260906.md) for the
reproducible benchmark command, source-hash checks and diagnostic boundaries.
