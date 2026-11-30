# Low-level design (LLD): Lean local agent factory (v1.0 retirement and Lean v2.0 target)

Status: **v1.0 Deleted** (all `10,450` untracked LOC of v1.0 factory bloat removed on 2026-11-29). **Lean v2.0: Phases 0, 1, 1a, 2 and 3 implemented; several Phase 3 items are explicitly partial** — see §0.0 for the authoritative current-state table. Two toolchain adapters are live (`python`, `go`). Read [agent-factory-hld.md](file:///home/ubuntu/Documents/education/docs/architecture/agent-factory-hld.md) for the plain-language story, glossary, honest threat model, walkthroughs, measured host facts, and deferred-until-scale list.

> [!IMPORTANT]
> **Read §0.0 first.** This document was patched across several sessions, so individual sections still carry claims from earlier phases (notably "NOT YET IMPLEMENTED" tags on things that now run, and design-only descriptions of the Stage-3 browser sandbox). §0.0 is the single reconciled statement of what exists today; where any later section disagrees with §0.0, §0.0 wins.
>
> **Host facts** re-verified by live probe on 2026-11-30 (`bubblewrap 0.4.0`, `Python 3.12.0`, `Git 2.25.1`, `Docker 28.1.1`, `Ruff 0.12.12`, `agent-browser 0.27.0`, `codex 0.172.0`, `agy 1.5.20`, **`go 1.27.4`**, `gcc 9.4`).
>
> **Stack scope.** The product under test is Python 3.12 (backend), ES modules (frontend), and PostgreSQL 16. New development may target **Go**, so the gate carries a second adapter. Measured numbers are tagged by the adapter that produced them: a `python` timing does not transfer to `go`. The repository still contains no Go product code, so the Go adapter is proven against fixtures.

---

## 0.0 Current state — the authoritative table

Verified by running each item on this host on 2026-11-30. "Implemented" means the code path exists **and** was executed during this session; "Partial" means it exists but a stated guarantee is missing.

| Area | State | Evidence / what is missing |
|---|---|---|
| `check` (static stages + invariants + schema + go) | **Implemented** | `factory-gate.sh check` → `ok: True` on this repo |
| `verify` runs **static stages** (ruff, pyright, eslint, node) | **Implemented** | `run_static_stages` is shared by `check` and `verify`; `static_failures` participates in the verdict |
| `verify` runs **unit + integration + architecture** | **Implemented** | `tests/unit`, `tests/integration`, `tests/architecture` all added to `targets`; previously `targets or ["tests/unit"]` silently dropped them |
| `verify` inside **bwrap** (`--unshare-net`, read-only `/work`) | **Implemented** | `bwrap_profile` + `run_sandboxed`; live-verified: write to `/work` → *Read-only file system*, `connect("1.1.1.1")` → *Network is unreachable*, `/home/ubuntu` invisible |
| bwrap **absent** on a host | **Implemented, reported** | Falls back to a bare `python -I -S` run and records `sandbox: "none"` in the receipt — never silent |
| **Stage-3 browser** bwrap profile (`--chdir /tmp`, Chrome binds) | **NOT implemented** | Design-only (§2.2). Browser journeys currently run unsandboxed and are `skipif`-gated when `agent-browser` is absent |
| `land` guards: receipt/SHA/diff/stale/tree/approval | **Implemented** | `RECEIPT_MISSING`, `RECEIPT_NOT_APPROVED`, `RECEIPT_STALE`, `NOT_ON_MAIN`, `DIRTY_TREE`, `HUMAN_APPROVAL_REQUIRED` |
| `land` → `RECEIPT_ADAPTER_MISMATCH`, `RECEIPT_BASE_DIVERGED` | **Implemented** | Refuses a Python-only receipt for a Go diff, and a receipt whose `base_sha` is not `main`'s tip |
| `--repro-script` differential repro (2/2 head vs 2/2 base) | **Implemented** | `run_repro_against` runs the script twice per side in the sandbox; a confirmed repro blocks the receipt |
| `--interrogate-vendor` | **Recorded only** | The vendor id is stored; no automated interrogation is performed |
| `--isolated-db` disposable PostgreSQL **with a migrated `khtn_template` and provisioned roles** | **Implemented** | `pg_sandbox.prepare()` migrates `khtn` and `khtn_template`, provisions `khtn_runtime`/`khtn_identity` |
| `conftest.pg_app` honours `KHTN_SANDBOX_PG_CONFIG` | **Implemented** | Unix-socket DSN branch; previously silently fell back to the dev cluster |
| SQL-002 migration immutability | **Implemented, fail-first proven** | Compares against the **base-ref git blob**; tampering `001_foundation.sql` fails both checks, restoring it passes |
| `SLOP-003` (unjustified suppressions) and `SLOP-007` (rationalisation markers) | **Implemented, Python + Go, fail-first proven** | Ruff `PGH004` only catches a blanket `# noqa`; these catch a targeted `# noqa: S608`, `# type: ignore`, `//nolint` with no stated reason |
| Anti-slop **skills** (`deslop`, `no-comments` + `comment-sicko`, `unslop`) | **Implemented in `.agents/skills/`** | Mechanical half enforced by `check`; agentic half is a routine |
| `benchmark-checklist`, `show-me-your-work`, `correct`, `architect`, `arena` skills | **Implemented in `.agents/skills/`** | `AGENTS.md` now carries the rule-to-enforcer table |
| Go adapter (`gofmt`/`vet`/`build`/`test -json`) | **Implemented** | 38 tests; `TestMain{os.Exit(0)}` → `GO_NO_TESTS_RAN` |
| Go `-json` parsing | **Implemented** | Parses the full stream (not a 4 KB tail) and separates subtests from top-level tests |
| `tests/formal/` Hypothesis | **Partial: 1 target file** | `test_job_lease_machine.py` (4 cases). The other 3 targets are not written |
| `tests/e2e/` ARIA journeys | **Partial: 8 functions / 20 cases** | Structural only (title, heading, reachability). Not sandboxed, not run by `verify` unless `--run-browser`, and they do **not** replace the 26 legacy scripts |
| 26 legacy `#id` browser scripts | **Present, intentionally** | Not deleted; the structural journeys do not cover their flows |
| `.agents/skills/` single canonical directory | **Started: 8 anti-slop and design skills** | `deslop`, `no-comments`, `unslop`, `architect`, `arena`, `benchmark-checklist`, `show-me-your-work`, `correct` + `agents/comment-sicko.md`. `.agent/skills/` still holds the 10 `speckit-*` skills; consolidation is unfinished |
| `.specify/factory/agent-browser.json` | **Absent** | Never created; the pinned-config claim in §2.2 is design-only |
| `.github/` CI + CODEOWNERS | **Absent** | Threat Class 3 is delegated to it in prose but no workflow exists |
| Child RSS/swap watchdog (`250 ms` poll) | **NOT implemented** | `guard_memory` is an admission check only |

---

## 0.1 Build result: what was measured after implementation

| File | Code LOC (non-blank, non-comment, non-docstring) | LLD budget | Note |
|---|---:|---|---|
| `tools/factory_gate.py` | 1,290 | 380–480 | over budget: static stages shared with `verify`, bwrap profile, differential repro, adapter/base guards, fail-closed tool policy |
| `tools/go_adapter.py` | 310 | new, not budgeted | `go` adapter: discovery, `GOTOOLCHAIN=local`/`GOPROXY=off`, `gofmt`/`vet`/`build`/`test -json`, full-stream integrity parser |
| `tools/pg_sandbox.py` | 175 | not budgeted | disposable container plus `prepare()`: migrates `khtn` and `khtn_template`, provisions runtime roles |
| `tools/type_ratchet.py` | 79 | not budgeted | pyright diagnostics attributed to added line ranges |
| `tools/sandbox_exec.py` | 100 | 50–70 | over budget: adds `--path-report` and repro/exec paths |
| `.specify/scripts/bash/factory-gate.sh` | 10 | 25–35 | under budget: no action parsing, one `exec` |
| `tests/unit/test_factory_gate.py` | 664 | 240–320 | over budget: every bypass has a named regression test (**90** tests) |
| `tests/unit/test_go_adapter.py` | 269 | new, not budgeted | **37** tests: naming rule, skip idioms, JSON shape, subtests, truncation, integrity, discovery, verdict wiring |
| `tests/architecture/test_invariants.py` | 502 | 220–280 | over budget: every rule carries its own fail-first control |
| `tests/integration/test_schema_governance.py` | 301 | 120–160 | over budget: base-ref immutability plus a migrated throwaway DB |
| *Factory-only subtotal* | **3,700** | python envelope `1,825–2,475` | `+1,225`; the Go adapter is `579` (`310` + `269`), the rest is the sandbox/repro/isolation work the review found missing |
| `web/dom_safe.mjs` + `web/dom_safe.test.mjs` | 105 | not budgeted | product code (Phase 0 item 7), excluded from the factory subtotal |

**Honest total factory-only: `3,700` code LOC.** The `python`-adapter envelope of `1,825–2,475` no longer holds and is not claimed to: closing the P0 gaps (bwrap, `verify` completeness, base-ref immutability, differential repro, template preparation) added code that the original budget did not include. Reporting a smaller number here would require deleting working enforcement.

**Measurement correction.** Earlier revisions of this table reported `712`, `91`, `334`, `508`, `243` and totals of `1,503`, `1,793`, `2,833` and `2,880`. None reconciled with their own rows, and the LOC column moved on every pass because the code was still being fixed between measurements. The table above is a single re-measured pass with the counting rule in the header, so every row and the subtotal reconcile at this commit. Treat the budget column as the stable commitment and the LOC column as a dated measurement.

**Second correction: a duplicated block had shipped.** `tools/factory_gate.py` carried a **byte-identical copy of nine definitions** (`run_pytest`, `check_command`, `stage_failed`, `assess_check`, `parse_junit`, `find_python`, `EXCLUDED_PREFIXES`, `owned_path`, `pyright_command`) at lines `383-487` and `642-746`. The later copy shadowed the earlier one, so behaviour was unchanged, but the file was `1,163` lines for `1,058` of content and any fix applied to the first copy would have silently done nothing. The duplicate is removed.

**Measured behaviour on 2026-11-30:**

- `factory-gate.sh check` → exit `0`; Ruff clean on the changed Python files; T201 and S608 gates pass with the pyproject baseline as the only exemption source; `node --check`/`node --test` pass; `go` stage reports `skipped` when the diff contains no Go.
- **`factory-gate.sh verify` runs the static stages and every test tree** (`tests/architecture`, `tests/unit`, `tests/integration`, `tests/formal`, and `tests/e2e` with `--run-browser`) inside bwrap; a static failure now blocks the receipt via `static_failures`.
- `factory-gate.sh verify --branch main --base-ref HEAD~1 --author agy --verifier codex` → `verdict=APPROVED`, `457` tests inside `python -I -S`, `failures=0`, `errors=0`, `new_skips=[]`, receipt at `.agent-factory/receipts/<sha>.json`.
- `factory-gate.sh land` in an isolated test repo → fast-forwards `main`; refuses on `RECEIPT_MISSING`, `RECEIPT_NOT_APPROVED`, `RECEIPT_STALE` (tampered diff hash), `DIRTY_TREE`, and `HUMAN_APPROVAL_REQUIRED` for Lane 2.
- `python -I` still leaks `/home/ubuntu/Documents/education/src` through a `.pth`; `python -I -S` leaks nothing. Confirmed by direct probe.
- Fresh fully migrated DB: `56` migrations, `118` tables, exactly `7` live `SECURITY DEFINER` functions, of which `2` carried `pg_temp` before migration `057`.
- **bwrap isolation re-verified live (`2026-11-30`):** writing `/work` → `Read-only file system`; `socket.connect(('1.1.1.1',443))` → `Network is unreachable`; `ls /home/ubuntu` → `No such file or directory`.
- **Migration immutability proven fail-first:** appending one line to `001_foundation.sql` fails both SQL-002 tests; restoring it passes.
- **Go adapter, measured on `go1.27.4` (`2026-11-30`) over a two-package fixture module:** `gofmt -l` `1 ms`, `go vet` `53 ms`, `go build` `35 ms`, `go test` `59 ms` warm, `go test -race` `63 ms` warm, `go test -count=1` `175 ms` warm and `5,248 ms` cold. `GOCACHE` `130 MB`, `GOROOT` `283 MB`, one-module `GOMODCACHE` `324 KB`. `go test -json` emits one JSON object per line; a skipped test is `{"Action":"skip","Test":…}`.
- **Go adapter, end to end through `factory-gate.sh check`** on a scratch repo (`svc/svc.go` + `svc/svc_test.go`): `ok: True lane: 1`, `go rc: 0`, `modules: ['svc']`, all four stages `returncode: 0`. Adding `require golang.org/x/sync` to `svc/go.mod` flips `governance_touched: True` with `paths: ['svc/go.mod']`.

**Attacks exercised and blocked during implementation:**

| Attack | Result |
|---|---|
| Ruff violation in a changed file | `check` exits `1` |
| A failing test on the branch | `verdict=VERIFIED_BLOCKING`, exit `1` |
| `os._exit(0)` in a test | rc `0` but no JUnit file → `VERIFIED_BLOCKING` |
| Deleting a test | `test_count_decreased=true` → `land` requires `--human-approved` |
| Adding `pytest.skip` | `new_skips` non-empty → `VERIFIED_BLOCKING` |
| Editing `tools/factory_gate.py` | `governance_touched=true` → `--human-approved` required |
| Amending the branch after verify | new SHA → `RECEIPT_MISSING` |
| Editing the receipt's `diff_sha256` | `RECEIPT_STALE` |
| Two concurrent `land` runs | one lands, the other fails fast; lock released, worktrees reaped |
| A commit containing `.local` → `/etc` symlink | link replaced with the trusted repo copy before tests run |
| `--branch` naming a tag, not a branch | `REF_NOT_A_BRANCH` |
| Empty `tool_calls: []` from the provider | `INVALID_OUTPUT` (a truthiness check used to accept it) |
| **Go: `TestMain` exits `os.Exit(0)` before `m.Run()`** | toolchain prints `ok` and exits `0` with **zero** test events → `GO_NO_TESTS_RAN` + `GO_TEST_COUNT_MISMATCH` |
| **Go: deleting every `_test.go`** | static count drops → `test_count_decreased=true` |
| **Go: build failure** | `FailedBuild` event, no test events → `GO_BUILD_FAILED` |
| **Go: failing test** | `GO_TEST_FAILED`, exit `1` |
| **Go: unformatted source** | `gofmt -l` names the file → stage exits `1` |
| **Go: `t.Skip` / `testing.Short()`** | counted by the Go skip scanner, so a new one trips `new_skips` |
| **Go: `go.mod`/`go.sum`/`Makefile` edit** | `GOV_BASENAMES` → `governance_touched=true` |
| **Go: no toolchain on the host** | `GO_TOOLCHAIN_MISSING`, stage fails closed — never `skipped` |

**Phase 2 status: implemented.** `hypothesis 6.140.3`, `pyright 1.1.407`, and
`eslint 9.39.1` are installed as pinned dev dependencies. `factory-gate.sh check`
now runs **ten** stages (ruff, ruff-t201, ruff-s608, pyright, eslint, node,
node-test, invariants, schema, go) and `verify` runs the formal suite too.

| Phase 2 item | State | Evidence |
|---|---|---|
| `pyright` boundary signatures | **per-function ratchet** | whole tree reports `7,435` errors (`94.5%` of legacy callees are untyped); diagnostics are attributed to *added line ranges*, so untouched debt is ignored and an unannotated signature written by the change fails. Verified: adding `def helper(a, b)` to the 228-line `src/khtn/domain/vendor.py` fails the gate; a comment-only edit to the same file does not. `0` errors on `llm_boundary.py`, `factory_gate.py`, `sandbox_exec.py`, `type_ratchet.py` |
| `eslint >= 9.22` | **clean, pinned** | `eslint 9.39.1` pinned in `package.json` + `package-lock.json` with `node_modules/` gitignored; `eslint.config.mjs` sets per-file `sourceType` and env `basePath`; rules `no-eval`, `no-script-url`, `no-implied-eval`, `no-new-func`, `eqeqeq`, `no-console`; injecting `eval`/`==`/`javascript:`/`console.log` yields 4 errors |
| `tests/formal/` Hypothesis | **1 target file (4 cases)** | state machine over the real `jobs.claim/cancel/fence/finish` plus a deterministic fencing property; `attempts` never exceeds the cap, a finished job is never `RUNNING` |
| Disposable PG + `khtn_template` | **partial** | template clone implemented and self-invalidating; the disposable *container* per verify is implemented behind `--isolated-db` (opt-in, see §0.0) |

**Honest correction about the formal test.** The state machine alone is a weak
oracle: with `fence` sabotage-disabled (`lease_token` comparison removed) it
caught the bug in only **1 of 3** seeds, and with `derandomize=True` it missed it
entirely — a fixed seed never took the reclaim branch. The deterministic
`test_fencing_is_monotonic` property catches the same sabotage **5 / 5** runs.
Useful lesson: a property test that sometimes passes on broken code is worse
than no property test, because it reads as proof.

**Phase 3 status: implemented.**

| Phase 3 item | State | Evidence |
|---|---|---|
| `tests/e2e/test_browser_journeys.py` | **20 ARIA journeys, green** | `agent-browser 0.27.0` + Chrome 158; drives role+name only, never `#id`; all 7 routed pages covered for title+heading, reachability, and synthetic-tenant lab access; 20/20 pass in ~24 s |
| Journey sensitivity | **proven twice** | blanking one `aria-label` fails **4** journeys; replacing a page `<h1>` with a `<div>` fails the heading journey (it must name the page, not just any heading) |
| Disposable PostgreSQL | **implemented, `--isolated-db`, verified** | one `--rm` container per verify on the pinned `pgvector` digest, `--network none`, `--read-only`, `/var/run/postgresql` + `/pgsock`, two consecutive `SELECT 1` probes; verified: started, served 457 tests, stopped, no leftover container or socket dir |
| Stage-2 credentials | **outside the config mount** | `stage2.json` written `0600` in a `0700` dir, mounted only for Stage 2; Stage 3 browser runs never receive the superuser password |

**Honest note on the 26 legacy scripts: they are not deleted, and should not
be yet.** The 20 journeys establish structure and reachability on all 7 routed
pages — that a page renders, has a title and a page-naming heading, and can be
navigated back from. They do **not** exercise the deep interaction flows the
legacy scripts cover: form submission, export polling, paper import, library
search, scoring review with overrides. Deleting 5,386 LOC of working coverage in
favour of 20 structural assertions would be a coverage regression described as
cleanup. The claim in earlier drafts that five journeys "retire all 26 scripts"
was wrong; this section records the correction.

**Remaining known gaps:** the disposable container is opt-in (`--isolated-db`)
rather than the default, because the pinned image must already be cached and a
verify run must not pull from the network. `pyright` attribution is line-range
based, now including the **signature span** of a wrapped `def` (so editing a
parameter list split across lines is attributed). Two deliberate limitations
remain: a **body-only** edit does not re-check the signature — demanding
annotations there would block every edit to legacy code — and the Stage-3
browser sandbox is design-only (§0.0).

**Two configuration bugs the ratchet exposed, both fixed:**

1. `reportMissingReturnType` is not a pyright setting; pyright silently warns
   `Config contains unrecognized setting` and continues, so the rule did nothing.
   Return types are covered by `reportUnknownParameterType`.
2. pyright without `--project` reports **zero** diagnostics for these rules,
   because they are opt-in rather than defaults. The gate now requires a
   `pyproject.toml` and passes it explicitly; without it, every change would
   have passed silently.

**Implemented since the first measurement pass:**

| Item | Measured on 2026-11-29 |
|---|---|
| `web/dom_safe.mjs` + registration in `main.py` | shipped; `el()`, `renderHighlightedText()`, `safeUrl()`, `escapeHtml()`; 3/3 node tests pass |
| WEB-004 rewritten | now detects free text reaching an `innerHTML` sink without an escaper, instead of counting sinks; injecting one unescaped `student_name` fails the suite |
| `khtn_test_template` clone | `CREATE DATABASE ... TEMPLATE` measured at **56.7 ms** vs **556.4 ms** migrate+seed (**9.8x**); 13 integration tests ran **3.46 s** with the template vs **4.23 s** without (**18%** end-to-end, not 9.8x, because fixture overhead and app startup dominate) |
| Unix-socket DSN | `postgresql://postgres@/khtn?host=/var/run/postgresql` verified live inside the dev container |
| Evidence retention | `prune_evidence()` drops evidence older than 24 h; receipts are permanent |
| Ref resolution | a tag-only `--branch` is rejected; a base ref may be any rev; diff and receipt always use resolved SHAs |
| `.local` provisioning | a hostile `.local` symlink or directory in a candidate worktree is replaced with the trusted copy |

---

## 1. Repository map: v1.0 untracked inventory to delete vs. Lean v2.0 layout

### 1.1 `[v1.0 UNTRACKED ON DISK]` Inventory to delete (`10,450` untracked LOC) and verified defects

All files below are currently untracked (`??`) in Git and will be deleted in Phase 0 (keeping only a slimmed `.specify/scripts/bash/factory-gate.sh`, plus updating `10` tracked files with `496` uncommitted v1.0 insertions in `.specify/templates/tasks-template.md`, `.agent/skills/speckit-{analyze,implement,plan,tasks}/SKILL.md`, `.claude/skills/speckit-{analyze,implement,plan,tasks}/SKILL.md`, and `.claude/agents/speckit-implement.md`):

| File(s) | Measured LOC | Verified defects (`file:line`) | Lean v2.0 disposition |
|---|---:|---|---|
| `tools/agent_factory/__init__.py` | 11 | None. | Delete (`tools/agent_factory/`). |
| `tools/agent_factory/models.py` | 200 | Unkeyed SHA-256; boilerplate schemas for cut queue/worktree DB. | Delete; simple dict/dataclass in `tools/factory_gate.py`. |
| `tools/agent_factory/state.py` | 212 | `AGENT_FACTORY_STATE_DIR` override (`L20-21`), $O(N^2)$ ledger (`L113-127`), unlocked reads (`L104-110`), `0600` tmp. | Delete; plain `.agent-factory/receipts/<sha>.json` + `merge.lock`. |
| `tools/agent_factory/linters.py` | 819 | ~`300` LOC Ruff overlap (`1,377.4` vs `50.9 ms`), no `--config` (`L648-655`), skips `ml/`/`ai/`/`scripts/` (`L763`), JS, SQL; `RATCHET-001` misses dicts/omissions; `4` swallows (`L193,309,416,608`); partial `_SUPPRESSION_RE` (`L23`); warning `SLOP-008` (`L364,811`); broken `fnmatch` brace/`**/` globs (`L71`). | Delete; replace with native Ruff/`pyright`/ESLint + `tests/architecture/test_invariants.py` + `tests/integration/test_schema_governance.py`. |
| `tools/agent_factory/feature_map.py` + `.specify/factory/feature-map.json` | 397 + 4,512 | Python AST only; `0600` (`L309`); 4,512-line JSON churn. | Delete both completely. |
| `tools/agent_factory/ratchet.py` + `.specify/factory/rules.json` | 158 + 168 | Unlocked writes (`L128-158`), `0600` (`L97`), rogue `ratchet-registry.json` (`L16,138-157`), custom JSON DSL. | Delete both; rules live as normal pytest tests in `tests/architecture/test_invariants.py`. |
| `tools/agent_factory/worktree.py` + `wave_planner.py` | 270 + 223 | `branch -D` drops work (`L241`); `wave_planner.py` single caller (`cli.py:14,331`), misses nested overlaps (`L152`). | Delete both; plain `git worktree` + `~30`-LOC cleanup helper in `factory_gate.py`. |
| `tools/agent_factory/verifier.py` | 573 | Unbound `_run_adversarial_verdict` (`L220-308`), working-tree configs (`L89`), exit-only pytest (`L146-156`), `py_compile` fallback (`L172-218`), `PATH` mutation (`L46-64`). | Replace with `tools/factory_gate.py verify` + `tools/sandbox_exec.py`. |
| `tools/agent_factory/merge_queue.py` | 706 | `attempts` resets (`L166-190`), coarse lock (`L587`), `_advance_target_branch` corrupts checked-out `main` (`L332-355`), duplicated helpers (`L43-91`), unnecessary batch bisection. | Delete; replace with serial `K=1` `tools/factory_gate.py land`. |
| `tools/agent_factory/cli.py` + `scripts/agent_factory.py` | 464 + 20 | Bypass flags (`--allow-governance-edits`, `--skip-ruff`, `--test-cmd`, `cli.py:359-413`), spoofable flags, `AGENT_FACTORY_PYTHON` (`factory-gate.sh:47-58`). | Replace with 3-command `tools/factory_gate.py` + slim `factory-gate.sh`. |
| `tests/{unit/test_agent_factory_linters.py,integration/test_agent_factory_e2e.py}` | 535 + 710 | Tests deleted v1.0 modules. | Replace with `tests/unit/test_factory_gate.py` (`240–320` LOC). |
| `.agent/skills/speckit-{merge,ratchet,verify}/SKILL.md`, `.claude/skills/speckit-{merge,ratchet,verify}/SKILL.md`, `.claude/agents/speckit-{merge,ratchet,verify}.md` (`9` files) | 472 | Hardcode deleted v1.0 `queue`, `ratchet`, and `verify` commands. | Delete all `9` files before Phase 1 copies Front-Door skills to `.agents/skills/`. |

### 1.2 `[LEAN v2.0 TARGET]` File layout & honest all-in LOC budget (`1,825–2,475` code/config LOC)

Every code and config file is counted on-ledger (`1,825–2,475` LOC total for the `python` adapter; the `go` adapter adds `519` LOC and is tracked separately; excludes `~240` lines of Markdown verification skills):

```text
tools/
├── factory_gate.py                         # shared spine: check, verify, land; LANE-001, GOV-001, RAM guard, receipts
├── go_adapter.py                           # 285 LOC: go adapter (gofmt/vet/build/test -json, integrity, GOTOOLCHAIN=local)
├── sandbox_exec.py                         #  50–70  LOC: python adapter launcher (pytest, --serve, --repro)
├── pg_sandbox.py                           # disposable PostgreSQL container
└── type_ratchet.py                         # pyright diagnostics attributed to added line ranges
.specify/scripts/bash/factory-gate.sh       #  25–35  LOC: thin wrapper: exec "$repo_root/.venv/bin/python" -I "$repo_root/tools/factory_gate.py" --repo-root "$repo_root" "$@"
.specify/factory/
├── (agent-browser.json)                    #  NOT CREATED; the pinned browser config is design-only (see §0.0)
├── verify-khtn/SKILL.md                    #  ~120   lines MD (tracked separately from code LOC; via pstack /create-verification-skill)
└── verify-formal/SKILL.md                  #  ~120   lines MD (tracked separately from code LOC; via pstack /create-formal-verification-skill)
.agents/skills/<8 skills>/                  #  deslop, no-comments, unslop, architect, arena, benchmark-checklist, show-me-your-work, correct
.agents/agents/comment-sicko.md             #  read-only reviewer spawned by no-comments
.agent-factory/                             #  Gitignored local runtime state (0700)
├── merge.lock                              #  fcntl.flock serial K=1 landing lock
├── receipts/<commit_sha>.json              #  SHA-bound verification receipts (trust_boundary=local_single_uid, languages[])
├── worktrees/                              #  Temporary detached verification checkouts (reaped on finally)
├── gocache/                                #  Writable per-run Go build cache (must NOT be read-only)
└── evidence/<verify_id>/                   #  junit.xml, server.log, repro logs (TTL 24h)
tests/
├── unit/test_factory_gate.py               # 240–320 LOC: gate, GOV-001 matchers, sandbox_exec, serial land tests
├── unit/test_go_adapter.py                 # 234 LOC: go naming rule, skip idioms, -json parsing, integrity, discovery
├── architecture/test_invariants.py         # 220–280 LOC: ARCH-001..009, temp=0.0 mock, ML-001, WEB-003, SHADOW, ceilings + pos/neg tests
├── integration/test_schema_governance.py   # 120–160 LOC: SQL-001..005 against live pg_catalog on pg_app / khtn_template
├── integration/{_data_harness,conftest}.py #  ~60    LOC delta: log/readiness capture, sandbox_exec --serve, KHTN_SANDBOX_PG_CONFIG + khtn_template
├── formal/                                 # 350–500 LOC: Hypothesis RuleBasedStateMachine targets (worker, jobs, projection, results)
└── e2e/test_browser_journeys.py            # 300–450 LOC: ARIA agent-browser journeys (legacy #id scripts NOT yet retired)
pyproject.toml + eslint.config.mjs          #  65–105 LOC delta: Ruff rules, Pyright config, ESLint >= 9.22 flat config
go.mod / go.sum / .golangci.yml             #  created by the first real Go module; not required by the adapter today
```

*Separate product Phase 0 code (`~120–180` LOC, not factory overhead):* `src/khtn/worker.py:243`, `ml/scoring_model.py:214-230`, `src/khtn/application/llm_boundary.py` + callers, `src/khtn/persistence/migrations/057_harden_library_provider_search_path.sql`, `src/khtn/domain/vendor.py:209`, `ml/train.py:66,72`, `tests/conftest.py:7`, `scripts/seed_mvc.py:14`, `docs/standards/change-taxonomy.md`.

---

## 2. `[LEAN v2.0 TARGET]` Live-verified sandbox, PostgreSQL, and resource specs

### 2.0 Two toolchain adapters, one gate

The gate is one binary-shaped entry point (`factory-gate.sh`) over a shared spine — routing (`LANE-001`, `GOV-001`), receipts, `land`, memory guard, worktrees, evidence — and a per-language adapter that supplies four things:

| Adapter responsibility | `python` (implemented) | `go` (implemented, §2.1a) |
|---|---|---|
| **Tool invocations** | `ruff`, `pyright`, `pytest`, `node`, `eslint` | `gofmt -l`, `go vet`, `go build`, `go test -json` |
| **Isolation flags + env** | `python -I -S sandbox_exec.py`, `.venv` → `/opt/venv`, `PYTHONDONTWRITEBYTECODE` | `GOTOOLCHAIN=local`, `GOPROXY=off`, writable `GOCACHE`, `GOROOT` bind |
| **Test-integrity primitives** | JUnit XML floor, `def test_*` AST count, `pytest.skip`/`xfail` ban | `-json` event floor, `func TestX` count, `t.Skip`/`testing.Short()` ban |
| **Protected control files** | `pyproject.toml`, `conftest.py`, `.pth`, `pytest.ini`, `tox.ini` | `go.mod`, `go.sum`, `go.work`, `Makefile`, `golangci.yml` |

Both adapters write into the **same** receipt, so `land` has one decision to make. The receipt records which adapters ran (`languages`, `adapters`, §3.4), so a Python-only receipt cannot silently authorize a Go diff.

A critical asymmetry: **the Python adapter's isolation rests on `-S` skipping `site.py`; the Go adapter has no equivalent because Go has no import-time hook to suppress.** What replaces it is `GOTOOLCHAIN=local` (no mid-run toolchain swap) and `GOPROXY=off` (no network fetch during verification). `GOCACHE` must be writable, so a Go verification is *not* fully read-only — see §2.2's correction.

### 2.1 Python isolation (`tools/sandbox_exec.py`, `50–70` LOC)

Live host probes on 2026-11-29 disproved three assumptions from the old draft:
1. `.venv/bin/python -I` **still executes all 5 `.venv/lib/python3.12/site-packages/*.pth` files** (`_editable_impl_khtn_evidence_assistant.pth` injects host `/home/ubuntu/Documents/education/src`; `a1_coverage.pth` and `pytest-cov.pth` run `exec(...)`).
2. `import pytest11` raises `ModuleNotFoundError` (`pytest11` is an `importlib.metadata` entry-point group `['anyio', 'pytest_cov']`, not a module).
3. `pytest -c /etc/factory-cfg/pyproject.toml` resolves `rootdir` and `pythonpath = ["src", "."]` relative to `/etc/factory-cfg`, breaking `khtn` imports and hitting read-only `/work/.pytest_cache`.

**Live-verified resolution:**
- Invoke `/opt/venv/bin/python -I -S /opt/factory-bin/sandbox_exec.py ...` (`-I -S` skips `site.py` completely -> zero `.pth` execution, zero host-path leakage, zero duplicate venv to drift from `uv.lock`).
- `sandbox_exec.py` executes in strict order:
  1. Append `/opt/venv/lib/python3.12/site-packages` to `sys.path`.
  2. Pre-import `pytest`, load all `importlib.metadata.entry_points(group="pytest11")` plugins via `ep.load()`, and pre-import `uvicorn` (for `--serve`) or `hypothesis` (for formal runs).
  3. **Append** (never prepend) `/work/src` and `/work` *after* stdlib and venv so candidate `/work/*.py` cannot shadow lazy stdlib/venv imports. (Phase 0 also changes `sys.path.insert(0, str(ROOT))` to `sys.path.append(str(ROOT))` in [tests/conftest.py:7](file:///home/ubuntu/Documents/education/tests/conftest.py#L7) and [scripts/seed_mvc.py:14](file:///home/ubuntu/Documents/education/scripts/seed_mvc.py#L14).)
  4. Dispatch by mode:
     - **Default (pytest):** `pytest.main(["-c", "/etc/factory-cfg/pyproject.toml", "--rootdir=/work", "-o", "pythonpath=", "-p", "no:cacheprovider", "--junit-xml=/evidence/junit.xml", *explicit_test_paths])`. Never omit `explicit_test_paths` when passing `-c`.
     - **`--serve` (Stage 3 server):** Imports `khtn.config.Settings` + `khtn.main.create_app`, injects `KHTN_BUILD_VERSION`, redirects stdout/stderr to `/evidence/server.log`, and runs `uvicorn.run(...)` on `127.0.0.1:<port>` with `NOBYPASSRLS` DSNs only.
     - **`--repro` (Stage 5 differential repro):** Executes a candidate reproduction script inside offline `--unshare-net` `bwrap` against `/work` (read-only) and compares `2/2` fail head vs. `2/2` pass base.

### 2.1a `go` adapter isolation (`tools/go_adapter.py`, `285` LOC) — implemented, measured on `go1.27.4`

There is no `site.py` to skip and no `.pth` to leak, so the Go adapter defends different escapes. Each row below is a live measurement, not a design intention.

| Concern | `python` adapter | `go` adapter (measured `2026-11-30`) |
|---|---|---|
| **Host-path leakage** | `python -I -S` skips `site.py`, so zero `.pth` execution; `sandbox_exec.py` re-appends site-packages then `/work/src` then `/work` | No import-time hook exists. Leakage is bounded instead by pinning `GOTOOLCHAIN=local` and giving each run its own `GOCACHE` under `.agent-factory/gocache`, so no host-wide build cache is inherited |
| **Toolchain substitution** | venv is fixed and read-only (`/opt/venv`) | `GOTOOLCHAIN=local` **required**: the default `auto` lets a `go.mod` naming a newer release download a compiler mid-verification. Verified with `go.mod` requiring `go 1.99.0` under `go1.27.4`: `GOTOOLCHAIN=local` fails fast with `go.mod requires go >= 1.99.0 (running go 1.27.4; GOTOOLCHAIN=local)` instead of fetching |
| **Network during verification** | `bwrap --unshare-net` plus a warm venv | `GOPROXY=off` for `verify`, alongside `--unshare-net`. Host `check` keeps the developer's proxy, because adding a dependency legitimately needs a fetch |
| **Dependency integrity** | `uv.lock` | `go.sum`; a missing entry fails with `missing go.sum entry for module providing package …` (verified) |
| **Writable paths** | none: `.venv` and `/work` are read-only | **`GOCACHE` must be writable.** A read-only `GOMODCACHE` is fine (verified: `build rc=0`, `test rc=0` with the module cache `chmod -R a-w`), but the build cache is written on every invocation |
| **Cold vs warm cost** | n/a | `go test -count=1`: **`175 ms` warm** vs **`5,248 ms` cold**, so a cold cache is a `30×` tax. `GOCACHE` measures `130 MB`; `GOROOT` `283 MB`; a one-module `GOMODCACHE` `324 KB` |
| **`-race` support** | n/a | Requires cgo. `gcc 9.4` is present and `go test -race` measured `1,222 ms` cold, `63 ms` warm. Under `--unshare-net` this needs `/usr`, `/lib`, `/lib64` and `ld.so.cache` reachable — the same binds the Python profile already uses |
| **Hermetic mode proven** | `python -I -S` | `GOPROXY=off GOFLAGS=-mod=readonly GOTOOLCHAIN=local` builds and tests a module whose cache is pre-populated; `-mod=vendor` also works and removes `GOMODCACHE` from the critical path entirely |

**Why the duplicate-block finding mattered here.** The gate had two copies of `check_command`; wiring the Go stage into one copy would have left `check` and `verify` disagreeing about whether Go code had been tested. The duplicate is removed before the adapter is wired, so there is one stage list.

**Toolchain discovery is fail-closed.** `find_go` probes `PATH`, then `$HOME/toolchains/go/bin/go`, then `/usr/local/go/bin/go`, then `<repo>/.go/bin/go`. If none exists and the diff contains Go, the stage returns `GO_TOOLCHAIN_MISSING` with `skipped: False` and exit `1`. A skip would let an unaware host report success for Go code it never compiled, which is the same class of bug as the `os._exit(0)` case. Verified: `{'skipped': False, 'returncode': 1, 'error': 'GO_TOOLCHAIN_MISSING'}` with `go` removed from `PATH`.

**Minimum version `go1.21`.** Below that, the toolchain is reported as `GO_TOOLCHAIN_OLD` rather than partially working, because `go test -json` event shapes and `GOTOOLCHAIN` semantics are not stable across older releases.

### 2.2 Live-verified `bwrap 0.4.0` profiles (no `--clearenv`)

Host `bubblewrap 0.4.0` rejects `--clearenv` (`Unknown option --clearenv`; added in `0.5.0`). `factory_gate.py` builds a minimal `clean_env` dictionary in Python and passes `subprocess.run(..., env=clean_env, start_new_session=True)`.

1. **Verification profile (tests, formal, repro):**
   ```text
   bwrap --unshare-net --unshare-pid --unshare-ipc --unshare-uts --new-session --die-with-parent --cap-drop ALL \
     --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib64 --symlink usr/bin /bin --symlink usr/sbin /sbin \
     --ro-bind /etc/ssl /etc/ssl --ro-bind /etc/ld.so.cache /etc/ld.so.cache --ro-bind /etc/nsswitch.conf /etc/nsswitch.conf --ro-bind /etc/hosts /etc/hosts \
     --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home/sandbox \
     --ro-bind <repo>/.venv /opt/venv --ro-bind <repo>/tools/sandbox_exec.py /opt/factory-bin/sandbox_exec.py \
     --ro-bind <trusted_base_cfg_dir> /etc/factory-cfg --ro-bind <detached_wt> /work \
     --bind <evidence_dir> /evidence [--ro-bind <pg_sock_dir> /run/pgsock] \
     [--ro-bind <pg_stage2_file_0600> /run/factory-pg/stage2.json] --chdir /work \
     /opt/venv/bin/python -I -S /opt/factory-bin/sandbox_exec.py ...
   ```
   `clean_env` sets only `HOME=/home/sandbox`, `PATH=/opt/venv/bin:/usr/bin:/bin`, `PYTHONDONTWRITEBYTECODE=1`, `OMP_NUM_THREADS=2`, `TORCH_NUM_THREADS=2`, `OPENBLAS_NUM_THREADS=2`, and (Stage 2/4 DB runs only) `KHTN_SANDBOX_PG_CONFIG=/run/factory-pg/stage2.json`. Keeping `<pg_stage2_file_0600>` strictly **outside** `<trusted_base_cfg_dir>` ensures Stage 3 can never read `admin_password` from `/etc/factory-cfg/`.

2. **Browser E2E profile (extends verification profile, omitting `<pg_stage2_file_0600>`):**
   Adds `--ro-bind /etc/alternatives /etc/alternatives --ro-bind /etc/fonts /etc/fonts --ro-bind /opt/google/chrome /opt/google/chrome --tmpfs /dev/shm --ro-bind <realpath_agent_browser_bin> /opt/factory-tools/bin/agent-browser` (resolved via `os.path.realpath(shutil.which("agent-browser"))` -> `agent-browser-linux-x64`) and switches `bwrap` to **`--chdir /tmp`** (passing `--rootdir=/work` to `pytest` inside `sandbox_exec.py`).
   - **Live-verified cwd & namespace fixes:**
     - `agent-browser --config pinned.json doctor --offline --quick --json` still fails (`rc=1`) if a broken `./agent-browser.json` exists in `cwd`, and `agent-browser` itself has **no `--chdir` CLI flag**. Running Stage 3 `bwrap` with `--chdir /tmp` AND calling `subprocess.run(["agent-browser", "--config", "/etc/factory-cfg/agent-browser.json", "--json", ...], cwd="/tmp")` eliminates cwd config hijacks cleanly.
     - `_data_harness.serve()` spawns `/opt/venv/bin/python -I -S /opt/factory-bin/sandbox_exec.py --serve` as a child inside the **same** Stage 3 `bwrap --unshare-net` container so loopback `127.0.0.1:<port>` is shared with `agent-browser`.
   - `clean_env` sets `PATH=/opt/venv/bin:/opt/factory-tools/bin:/usr/bin:/bin`, `XDG_RUNTIME_DIR=/tmp`, `TZ=Asia/Ho_Chi_Minh`, `AGENT_BROWSER_EXECUTABLE_PATH=/opt/google/chrome/google-chrome`, `AGENT_BROWSER_CONFIG=/etc/factory-cfg/agent-browser.json`, `AGENT_BROWSER_ARGS="--no-sandbox,--disable-dev-shm-usage,--disable-gpu,--font-render-hinting=none,--disable-lcd-text,--force-device-scale-factor=1"`, `AGENT_BROWSER_SOCKET_DIR=/tmp/ab`, `AGENT_BROWSER_ALLOWED_DOMAINS=127.0.0.1`, `AGENT_BROWSER_MAX_OUTPUT=32768`, `AGENT_BROWSER_NO_AUTO_DIALOG=1`, `AGENT_BROWSER_CONTENT_BOUNDARIES=1`, and **ONLY** `KHTN_DATABASE_URL` (`khtn_runtime`) + `KHTN_IDENTITY_DATABASE_URL` (`khtn_identity`) — never mounting `/run/factory-pg/stage2.json` or exposing the `postgres` superuser password.

### 2.3 Unified PostgreSQL & `khtn_template` cloning (`32.0 ms` per DB)

- **Manual dev & `factory-gate.sh check`:** Reuses the existing `512m` local dev container managed by [scripts/dev_database.py](file:///home/ubuntu/Documents/education/scripts/dev_database.py#L1-L54) (`.local/database.json`, port `55439`) with zero extra RAM.
- **Isolated `factory-gate.sh verify`:** Starts **one** disposable container for the run so candidate migrations never mutate the persistent dev volume. **Live-verified crash fix:** the old `-c unix_socket_directories=/pgsock` exited `2` 100% of the time because `docker-entrypoint.sh`'s internal `psql` expects `/var/run/postgresql`. Keep **both** directories:
  ```bash
  # envfile is 0600 (POSTGRES_PASSWORD=<ephemeral>\nPOSTGRES_DB=khtn\nPOSTGRES_INITDB_ARGS=--auth=scram-sha-256), unlinked right after docker run
  # sock_dir lives inside a 0700 parent and has os.chmod(sock_dir, 0o777) (no sticky bit -> shutil.rmtree cleans UID-999 sockets cleanly)
  docker run -d --rm --network none --read-only \
    --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add FOWNER --cap-add SETUID --cap-add SETGID \
    --tmpfs /var/lib/postgresql/data:rw,noexec,nosuid,size=512m \
    --tmpfs /tmp:rw,noexec,nosuid,size=128m \
    --tmpfs /var/run/postgresql:rw,noexec,nosuid,size=8m \
    -v <run_sock_dir>:/pgsock --env-file <envfile_0600> \
    --memory 768m --cpus 2 --pids-limit 128 \
    pgvector/pgvector@sha256:c3c84b85691a264aa3c5b8fc1d611e67d42b0cca8596e3d3d22dc2424c12c4e2 \
    postgres -c unix_socket_directories=/var/run/postgresql,/pgsock
  ```
- **Readiness probe (avoids `docker_temp_server_stop` race):** Require **two consecutive** `SELECT 1` successes on `dbname=khtn` (`scram-sha-256`) `300 ms` apart (not `pg_isready`).
- **`khtn_template` & [tests/integration/conftest.py](file:///home/ubuntu/Documents/education/tests/integration/conftest.py#L22-L44) update:**
  1. `factory_gate.py verify` runs `scripts/migrate.py:migrate()` + `scripts/seed_mvc.py:seed()` **once** into `khtn_template` (measured `272.8 + 109.7 = 382.5 ms`) and writes a separate `0600` temp file (outside `<trusted_base_cfg_dir>`) mounted only in Stage 2/4 at `/run/factory-pg/stage2.json` (`{socket_dir: "/run/pgsock", admin_password, runtime_password, identity_password, template_db: "khtn_template"}`).
  2. `conftest.py:pg_app` reads `KHTN_SANDBOX_PG_CONFIG` first — formatting live-verified Unix-socket DSNs as `postgresql://<role>:<pw>@/<db>?host=/run/pgsock` (compatible with `scripts/migrate.py:29` `make_conninfo` and `src/khtn/config.py:148` `Settings`) — and falls back to `.local/database.json` on `127.0.0.1:55439` for manual dev. It clones per-test DBs via `CREATE DATABASE <name> TEMPLATE khtn_template` (measured **`32.0 ms`** — `12.0×` faster across `460` `pg_app` tests, cutting ~`176 s` setup to ~`15 s` while preserving full `admin` `dsn` for `test_boundary_008.py:1800,4444` `ALTER TABLE` tests).
  3. For Stage 3 browser runs, `factory_gate.py` clones a seeded DB *before* starting `bwrap`, omits `/run/factory-pg/stage2.json`, and passes **only** `khtn_runtime` and `khtn_identity` Unix-socket DSNs (`postgresql://<role>:<pw>@/<db>?host=/run/pgsock`, `rolsuper=False, rolbypassrls=False`, already enforced by `src/khtn/persistence/db.py:19-23`).

### 2.4 Non-hair-trigger RAM & swap guard (`SwapFree = 8 MiB` at idle)

Because Linux leaves cold pages in swap indefinitely (`free -m` measures `MemAvailable = 12,228–12,580 MiB` and `SwapFree = 8 MiB` at idle), static `SwapFree` thresholds permanently throttle the workstation and hair-trigger kills. Use dynamic pressure signals instead:

- **Admission floor (browser / formal runs):** Require `MemAvailable >= 3072 MiB`; warn below `5120 MiB`.
- **Throttle condition:** Active only when `MemAvailable < 5120 MiB` **OR** host `/proc/vmstat` swap-out rate `pswpout > 16 MiB/s` averaged over `2 s` (idle box with `12+ GiB` available RAM and `0` swap-out stays unthrottled).
- **Child watchdog (`250 ms` poll over `bwrap` process group):** Send `SIGTERM`, wait `2 s`, then `SIGKILL` (`OOM_WATCHDOG_KILLED`) only when:
  1. Child-tree `VmRSS + VmSwap > stage_cap_mib` (`pytest: 2048 MiB`, `browser/formal: 4096 MiB`, `codex review: 1536 MiB`), **OR**
  2. Host `MemAvailable < 1536 MiB`, **OR**
  3. Host `MemAvailable < 2560 MiB` **AND** `child_vm_swap_mib > 256 MiB`.

---

## 3. `[LEAN v2.0 TARGET]` Subsystem specifications

### 3.1 Phase 0 product & statutory burn-down (fix before building the factory)

1. **Scoring-worker lease-loss race ([src/khtn/worker.py:243](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L243)):** Change `if current is None or current["status"] != "PROCESSING":` to `if current is None or current["status"] != "PROCESSING" or current["attempts"] != intent["attempts"]:` and add a 2-worker lease-expiry regression test.
2. **ML loader & silent failure swallow ([ml/scoring_model.py:214-230](file:///home/ubuntu/Documents/education/ml/scoring_model.py#L214-L230)):** Pass `trust_remote_code=False` on `AutoTokenizer.from_pretrained` (`L214`) and `trust_remote_code=False, use_safetensors=True` on `AutoModelForSequenceClassification.from_pretrained` (`L215-216`); replace `except Exception: return None` (`L229-230`) with structured error logging or fail-closed error propagation plus unit tests.
3. **Unified Layer 1 LLM boundary (`src/khtn/application/llm_boundary.py`, `~80` LOC):** Extract `DeterministicScoringGateway` (exposes no `temperature` parameter, hardcodes `"temperature": 0.0`, enforces `64 KB`/`256 KB` caps, `_strict_json`, refusal/`tool_calls`/model checks) and route **both** [scoring_gateway.py:80-113](file:///home/ubuntu/Documents/education/src/khtn/application/scoring_gateway.py#L80-L113) and [assessment_scoring.py:15-46](file:///home/ubuntu/Documents/education/src/khtn/application/assessment_scoring.py#L15-L46) (`provider_infer`) through it. Explicitly pin determinism policy in [library/provider.py:33-49,169-188](file:///home/ubuntu/Documents/education/src/khtn/library/provider.py#L33-L49) and [library/responses.py:71-92](file:///home/ubuntu/Documents/education/src/khtn/library/responses.py#L71-L92) (which currently omit `"temperature"`).
4. **`SECURITY DEFINER` hardening (`057_harden_library_provider_search_path.sql`) & static bugs:** Never edit checksummed `021`; add migration `057` running `ALTER FUNCTION ... SET search_path = pg_catalog, public` on `admit_library_provider` and `release_library_provider` ([021_library_provider_admission.sql:33,90-91](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/021_library_provider_admission.sql#L33)). Also fix live Ruff `S110` (`try-except-pass`) at [src/khtn/domain/vendor.py:209](file:///home/ubuntu/Documents/education/src/khtn/domain/vendor.py#L209) and undefined-name `F821` (`model`) at [ml/train.py:66,72](file:///home/ubuntu/Documents/education/ml/train.py#L66) so Phase 1 Ruff passes on `main` with zero errors.
5. **Harness & path fixes:** Update [tests/integration/_data_harness.py:55-94](file:///home/ubuntu/Documents/education/tests/integration/_data_harness.py#L55-L94) (capture stdout/stderr to log artifact, check DB/seed/auth readiness, route sandbox server launch via `sandbox_exec.py --serve`), [tests/integration/conftest.py:22-44](file:///home/ubuntu/Documents/education/tests/integration/conftest.py#L22-L44) (`KHTN_SANDBOX_PG_CONFIG` + `khtn_template`), and `sys.path.append` in [tests/conftest.py:7](file:///home/ubuntu/Documents/education/tests/conftest.py#L7) & [scripts/seed_mvc.py:14](file:///home/ubuntu/Documents/education/scripts/seed_mvc.py#L14).
6. **Taxonomy & v1.0 skill cleanup:** Rewrite [docs/standards/change-taxonomy.md](file:///home/ubuntu/Documents/education/docs/standards/change-taxonomy.md) to purge all `10` `reasonix` / foreign overlay lines (`L29,95,96,123-129`), foreign attendance identifiers (`entries_attendance` `L37`, `factory-scoped-authorization` `L52`, `AITIMELOG-1753` `L87`), and `8` broken file links, replacing them with KHTN Taxonomy v2 (`CT-01..11` -> real repo paths and Lanes 1–2). Delete the `9` untracked v1.0 skill/agent files (`472` LOC) and reconcile uncommitted v1.0 edits in `.specify/templates/tasks-template.md`, `.agent/skills/speckit-{analyze,implement,plan,tasks}/SKILL.md`, `.claude/skills/speckit-{analyze,implement,plan,tasks}/SKILL.md`, and `.claude/agents/speckit-implement.md`.
7. **Incremental frontend safety (`web/dom_safe.mjs`):** Ship `el()`, `renderHighlightedText()`, and `safeUrl()`, register `/dom_safe.mjs` in the strict static-file allowlist in [src/khtn/main.py:150-185](file:///home/ubuntu/Documents/education/src/khtn/main.py#L150-L185) (otherwise it returns HTTP 404), and migrate the `89` runtime HTML sinks (`workflows.js` `17`, `reporting.js` `8`, `imports.js`/`team.js`/`workspace.js`/`curriculum.js` `5` each) incrementally as views are touched.

### 3.1a The anti-slop stage (implemented)

Deleting v1.0 removed the whole anti-slop phase along with the bloat. It is restored in two halves, because mechanical slop and judgment slop need different tools.

**Half 1: deterministic, in `tests/architecture/test_invariants.py`, both languages.**

| Rule | What fails | Scope |
|---|---|---|
| `SLOP-002b` | `except Exception: return None` | Python |
| `SLOP-003` | A **substantive** suppression with no stated reason: `# noqa: S608`, `# type: ignore`, `//nolint:errcheck`, `//lint:ignore`. A reason is a `because`/`reason` clause, a `CVE`/`GHSA`/`issue #N` id, or a trailing `- explanation` clause. **Structural** codes are exempt on purpose (`E402` on a `sys.path` guard, `F401` in a re-export), because demanding prose for a documented pattern trains authors to add noise | Python **and** Go |
| `SLOP-007` | Rationalisation markers in any comment: "fine for now", "do not remove", "temporary workaround", "should be fine", "we will fix later" | Python, Go, JS |

Ruff's `PGH004` catches only a *blanket* `# noqa`; a targeted `# noqa: S608` passes every native linter while suppressing the exact rule about to fire, which is why `SLOP-003` exists as a separate rule. `SLOP-008` (comment-ratio ceiling) stays deferred (§HLD 8): the deterministic rules above catch the comments that matter, and a ratio ceiling penalises well-explained code.

**Half 2: agentic, run before `verify`, in `.agents/skills/`.**

| Skill | What it removes | Why it is not a lint rule |
|---|---|---|
| `deslop` | narrating comments, defensive dead weight, dead compatibility shims, unrelated diff noise | Judging "is this branch reachable" needs the caller graph |
| `no-comments` → `comment-sicko` | comments and suppressions, via a **fresh read-only reviewer** that did not write the code | The author always defends its own comments; independence is the mechanism |
| `unslop` | AI prose tells in PR bodies, commit messages, and docs | Prose quality is not machine-checkable without false positives |
| `benchmark-checklist` | unvetted performance or size claims | Requires reading the measurement script and naming the limiter |
| `show-me-your-work` | an unauditable long run | Produces `decisions.tsv`, which is evidence rather than a check |

The mechanical half is enforced even when no agent runs a skill, which is the property the v1.0 phase lacked: `/deslop` was advice, and `SLOP-003` was prose. Now a suppression without a reason fails `factory-gate.sh check` regardless of whether anyone remembered to invoke the clean-up.

**Order matters.** Cleanup runs *before* verification, not after review: a gate applied to padded code cannot tell a padding problem from a correctness one. `AGENTS.md` carries the rule-to-enforcer table so each rule names what fails, and `/correct` is the routine that moves a repeating mistake one level up that table.

**Honest limits.** These rules catch shape, not design. An agent that picks a workaround shape and explains it convincingly passes every rule above; that is what `architect` and `arena` are for. And `SLOP-003` cannot tell a genuinely necessary suppression from a lazily-justified one: it only requires that the author state a reason, which makes the reason reviewable rather than proving it good.

### 3.2 Native tools & plain `pytest` invariant suites (replaces `linters.py`, `ratchet.py`, `rules.json`, `debt.json`)

- **Ruff (`pyproject.toml`, `50.9 ms`):** `factory_gate.py` runs `ruff check --no-cache --config <pyproject>` (`<repo>/pyproject.toml` in host `check`; `/etc/factory-cfg/pyproject.toml` inside `bwrap` `verify`) targeting `src/khtn/`, `ml/`, `ai/`, `tools/` (plus `scripts/` for security rules). Selected rules: `E722` (bare `except`), `S110` (`try-except-pass`), `PGH004` (blanket `# noqa`), `T100` (`breakpoint`/`pdb`), `F821` (undefined name), `T201` (`print`), and `S608` (SQL string interpolation) — avoiding `PLC0415` (import outside top-level, `347` legacy hits) and `E702` (multi-statement lines, `194` legacy hits):
  - Scope `T201` strictly to `src/khtn/` and `tools/`, with `per-file-ignores` (or `sys.stdout.write`) for the `3` existing CLI/worker files with `10` `print()` lines (`src/khtn/worker.py`, `src/khtn/library/worker.py`, `src/khtn/library/extraction.py`), and ignore `S110` on `scripts/rehearse_library_browser.py` only until Phase 3 retires it.
  - For `S608` (`44` hits in `src/khtn/` + `2` in `scripts/` = `46`, plus `5` in `tests/`): convert or pin `per-file-ignores` in `pyproject.toml` for those legacy files (and exclude `tests/` from `S608` or baseline its `5` hits) while enforcing zero `S608` on all other and newly added files so `main` passes cleanly on Day 1.
- **`pyright` (Phase 2 dev install):** Configure relative `extraPaths = ["src"]` in `pyproject.toml` and pass `--pythonpath <venv_python>` (`<repo>/.venv/bin/python` in host `check`; `/opt/venv/bin/python` inside `bwrap` `verify`), enforcing **boundary-signature strictness** (`reportMissingParameterType`, `reportUnknownParameterType`, `reportOptional*` — note `reportMissingReturnType` is not a pyright setting, §0) on new files and modified functions rather than cascading `reportUnknown*` errors over `94.5%`-untyped legacy callees.
- **`ESLint >= 9.22` & Node (Phase 2 dev install + out-of-box Node):** Always run `/usr/bin/node --check` on JS files and `/usr/bin/node --test web/*.test.mjs tests/node/test_pre_card_logic.cjs` (`19/19`, `64–85 ms`). Phase 2 adds `eslint --no-config-lookup --config <eslint_cfg>` with **`basePath: process.env.KHTN_ESLINT_BASE_PATH || process.cwd()`** (`KHTN_ESLINT_BASE_PATH=/work` inside `bwrap`; `process.cwd()` during host `check`), explicit per-file `sourceType` (`script` for `app.js` and UMD `web/pre_card_logic.js`, `module` for ESM `web/*.{js,mjs}`, `commonjs` for `tests/node/*.cjs`), `eqeqeq: ["error", "always", {"null": "ignore"}]` (preserving `web/pre_card_logic.js:15-21`), and frontend safety rules (`WEB-004` DOM XSS sinks, `WEB-005` `eval`/`==`/`console.log`, `WEB-006` unsafe URL assignment).
- **`tests/architecture/test_invariants.py` (`220–280` LOC, plain pytest):**
  - Enforces all `9` architectural layer rules (`ARCH-001..009`, replacing deleted `.specify/factory/rules.json`):
    - `ARCH-001` (`src/khtn/domain/`): bans `khtn.api`, `fastapi`, `uvicorn`, `httpx`, `boto3`, `torch`, `transformers`, `ml`.
    - `ARCH-002` (`src/khtn/governance/`): bans `khtn.api`, `khtn.application`, `khtn.persistence`, `fastapi`, `uvicorn`, `psycopg`, `httpx`, `boto3`.
    - `ARCH-003` (`src/khtn/rendering/`): same pure-formatter bans as `ARCH-002`.
    - `ARCH-004` (`src/khtn/application/`) & `ARCH-007` (`src/khtn/library/`): ban `khtn.api`, `fastapi`, `uvicorn`.
    - `ARCH-005` (`src/khtn/persistence/`): bans `khtn.api`, `khtn.application`, `fastapi`, `uvicorn`, `httpx`, `boto3`.
    - `ARCH-006` (`src/khtn/ai/`): bans `khtn.api`, `fastapi`, `uvicorn`, `psycopg`, `boto3`.
    - `ARCH-008`: restricts `httpx`/socket/dynamic HTTP clients inside `src/khtn/` strictly to `llm_boundary.py`, `library/provider.py`, `oidc.py`, and `concept_ranker.py`.
    - `ARCH-009`: caps `.execute`/`.cursor` calls in `src/khtn/domain/` (`320` legacy ceiling, `0` in new files) and bans DB/HTTP imports in `ml/`.
  - Behavioral `temperature == 0.0` test driving `scoring_gateway` and `assessment_scoring` through `httpx.MockTransport` (asserting `json.loads(req.content)["temperature"] == 0.0` — catching dict deletions, `None`, or `**kwargs` unpacking without a custom AST multiset engine).
  - `ML-001` (`trust_remote_code=False`, `use_safetensors=True`, banning `pickle`/`joblib`/`torch.load`), `SLOP-002b` (banning `except Exception: return None`), `SLOP-003` (a **substantive** suppression — a security, type, or error-handling rule — must state a reason on the same line; structural codes such as `E402` on a `sys.path` guard are deliberately exempt), `SLOP-007` (banning rationalization markers such as "fine for now", "do not remove", "temporary workaround"), `WEB-003` (`html.parser` banning inline `<script>`/`on*=`/`javascript:`/`srcdoc`), and `SHADOW-001` (banning root and `tests/` top-level modules that shadow stdlib or venv packages). `SLOP-003` and `SLOP-007` scan both Python and Go (`//nolint`, `//lint:ignore`), so the same rule applies language-agnostically.
  - **Simple legacy ceiling dict (~20 LOC):** Maps existing files with legacy debt (e.g., `student_submissions.py: 17` domain `.execute()` calls, `web/workflows.js: 17` HTML sinks) to integer caps; counts may only shrink and any unlisted/new file defaults to `0`.
  - **Built-in Law 12 self-tests:** Every invariant includes a fail-first positive sample and clean negative control right inside `test_invariants.py` — no separate `ratchet.py` or JSON DSL.
- **`tests/integration/test_schema_governance.py` (`120–160` LOC, plain pytest on `pg_app` / `khtn_template`):**
  - `SQL-001`/`002`: SHA-256 immutability of migrations `001`–`057` (and every migration already committed on `base_ref`/`main`), monotonic `NNN_<slug>.sql`, ban on `COPY ... PROGRAM`, `ALTER ROLE`, `CREATE EXTENSION`, `SET ROLE`, `pg_read_file`, `lo_import`, `dblink`.
  - `SQL-003` (leading `tenant_id uuid NOT NULL` PK): Explicitly exempts the verified `8` `non_tenant_tables` (`tenants`, `auth_sessions`, `oidc_transactions`, `content_snapshots`, `library_recovery_identity`, `library_provider_pools`, `lesson_curriculum_packets`, `lesson_curriculum_concepts`), `4` `single_col_tenant_pk_tables` (`library_policy`, `lesson_admission`, `curriculum_graph_guards`, `boundary_feature_activation`), **`schema_migrations`**, **`accounts`**, **`library_provider_waiters`**, and tracked legacy exemption **`recommendation_query_watermarks`** (all newly added tables must comply).
  - `SQL-004` (RLS enabled, `FORCE ROW LEVEL SECURITY`, permissive tenant policy, zero `PUBLIC` grants): Explicitly exempts the `8` non-tenant tables + **`schema_migrations`**, **`accounts`**, and **`library_provider_waiters`** (all other and newly added tables must comply).
  - `SQL-005`: Verifies all **`7` live `SECURITY DEFINER`** functions (`pg_proc.prosecdef`) set `search_path = pg_catalog, public` (after Phase 0 migration `057`) and flags any new `SECURITY DEFINER` function without explicit review.

### 3.3 `LANE-001` statutory routing & deterministic `GOV-001` matchers

Both live as plain Python constants in `tools/factory_gate.py` (no external JSON DSL):

- **`LANE-001` regulated paths** (enforcing Decision `33/2026/QĐ-TTg`, Decree `142/2026/NĐ-CP`, Circular `22/2021/TT-BGDĐT`, Law `91/2025/QH15`, Decree `356/2025/NĐ-CP`):
  - Includes: `src/khtn/`, `scripts/migrate.py`, `ml/`, `ai/`, `web/`, `app.js`, `index.html`, `styles.css`.
  - Backend excludes: **`[]`** (verified: `errors.py` `100` importers, `lesson_contracts.py` `10`, `pedagogy_engine.py` `3`).
  - Frontend excludes: `web/algorithm-lab.{html,js,css}`, `web/partition-model.js`, `web/lesson-plans.{html,js,css}`, `web/pre_card_logic.js`, and `web/*.test.mjs` (verified zero regulated JS files import any of these).
  - *Lane routing:* Touching any non-excluded `LANE-001` path (or `CT-01..03/05/07..09`) activates **Lane 2** (Spec Kit closure — except scoped non-contract `CT-04` bugfixes which require fail-first regression + independent verify — distinct-vendor `/interrogate`, and mandatory `--human-approved` on `land`). Outside `LANE-001` (`CT-04/06/10/11`) runs **Lane 1** (`pstack` `/poteto-mode`).
- **Fixed deterministic `GOV-001` matchers (fixing the `fnmatch` brace/`**/` bug):** Never use `{a,b}` or `**/` in `fnmatch`. Match every changed repo-relative path against four explicit collections (unit-tested on both root and nested paths):
  1. `exact_paths`: `pyproject.toml`, `uv.lock`, `.specify/memory/constitution.md`, `.specify/scripts/bash/factory-gate.sh`, `scripts/migrate.py`, `scripts/dev_database.py`, `scripts/seed_mvc.py`, `src/khtn/application/llm_boundary.py`, `src/khtn/persistence/db.py`, `tests/integration/_data_harness.py`, `tests/architecture/test_invariants.py`, `tests/integration/test_schema_governance.py`, `tests/unit/test_factory_gate.py`.
  2. `prefix_dirs`: `tools/`, `tests/formal/`, `tests/e2e/`, `.specify/factory/verify-khtn/`, `.specify/factory/verify-formal/`, `.agents/skills/`, `.github/`. Both `.agents/skills/` and `.github/` are **prospective**: neither directory exists yet, so they protect a path an agent would have to create first.
  3. `protected_basenames`: `agent-browser.json`, `conftest.py`, `pyproject.toml`, `ruff.toml`, `.ruff.toml`, `pyrightconfig.json`, `pytest.ini`, `.pytest.ini`, `tox.ini`, `setup.cfg`, `package.json`, `package-lock.json`, `eslint.config.mjs`, `eslint.config.js`, `eslint.config.cjs`, `.eslintrc`, `.eslintrc.json`, `.eslintrc.cjs`, `.eslintrc.yml`, `.eslintrc.yaml`, `.eslintignore`, `sitecustomize.py`, `usercustomize.py`, **`go.mod`, `go.sum`, `go.work`, `go.work.sum`, `Makefile`, `GNUmakefile`, `golangci.yml`, `golangci.yaml`, `staticcheck.conf`, `tools.go`**. The Go entries close a real hole: before them an agent could add or edit a Go build manifest with `governance_touched=false` and land it without review.
  4. `protected_suffixes`: `.pth` only. A blanket `.go` suffix is **deliberately rejected**: it would make every Go source file Lane 2 and force Spec Kit on ordinary Go work. Go product directories enter `LANE-001` by path when they host grading or privacy logic, not by file extension.

### 3.4 Single thin gate (`tools/factory_gate.py`, `380–480` LOC, 3 commands)

```mermaid
sequenceDiagram
    participant Dev as Agent / Human
    participant FG as tools/factory_gate.py
    participant SB as bwrap (python -I -S sandbox_exec.py)
    participant PG as Disposable PG (/pgsock + khtn_template)
    participant Git as Local Git (main)

    Dev->>FG: check --diff-base main
    FG->>FG: Classify LANE-001 & GOV-001 + run Ruff, pyright, ESLint, node, arch/schema pytest
    Dev->>FG: verify --branch B --author A --verifier V --base-ref main
    FG->>FG: Enforce A != V, check MemAvailable, checkout commit SHA to detached worktree
    opt Run touches Python/SQL/UI needing DB
        FG->>PG: Start 1 disposable PG (/var/run/postgresql,/pgsock) + migrate/seed khtn_template (382ms)
    end
    FG->>SB: Run static + pytest (pg-stage2.json mounted in Stage 2 only; JUnit & def test_* floors)
    opt Formal or UI/API paths touched
        FG->>SB: Run tests/formal/ (Hypothesis) and/or tests/e2e/ (bwrap --chdir /tmp, no pg-stage2.json, NOBYPASSRLS)
    end
    FG->>PG: finally: kill bwrap + docker rm -f PG + rmtree /pgsock + remove detached worktree
    FG->>Dev: Write .agent-factory/receipts/{commit_sha}.json (trust_boundary=local_single_uid)
    Dev->>FG: land --branch B [--human-approved]
    FG->>Git: flock merge.lock -> verify SHA receipt + Lane 2/GOV-001/test-drop approval -> git merge --ff-only
```

- **Stage 2 test integrity checks (`verify`), supplied per adapter:**
  1. No compile-only fallback. Skip the test runner **only** on pure `CT-10` docs-only diffs (`docs/**`, `*.md`); on any code, HTML, JS, CSS, SQL, or Go diff, always run `tests/architecture/test_invariants.py` (enforcing `WEB-003` and HTML sink ceilings) plus any matched unit/integration/`tests/e2e/` suites and the Go stages, failing on exit code `5` or `junit.tests == 0` for Python and on a zero-event `-json` stream for Go.
  2. Assert the framework reported no failures. Python: `junit.failures == 0` and `junit.errors == 0`, which also catches `os._exit(0)` via missing/corrupt XML. Go: no `Action=fail` on a test or package, and no `FailedBuild` event.
  3. Compare the **static test count** `head >= base_ref` across `tests/` plus every `go.mod` root (~`150 ms`, zero duplicate run). Python counts `def test_*` / `async def test_*`; Go counts `func TestX`/`func FuzzX` using the toolchain's own naming rule. If `head < base_ref`, do **not** accept `--human-approved` on `verify`; instead set `test_count_decreased: true` in the receipt so `land` enforces explicit `--human-approved`.
  4. Count tests **observed running** and compare with the static count. Python: `junit.tests > 0`. Go: parse `go test -json` and require `observed >= static`. This is the only check that catches a `TestMain` which returns before `m.Run()`: the toolchain prints `ok`, exits `0`, and emits no per-test events, so a naive "did it pass?" gate records a green run over zero executed tests (verified: `GO_NO_TESTS_RAN` + `GO_TEST_COUNT_MISMATCH`).
  5. Ban *new* skip sites while baselining existing ones. Python: `pytest.skip`/`xfail`/`importorskip` and `@pytest.mark.skip|skipif|xfail`, with the `6` verified existing optional-ML-artifact skips baselined ([test_rg_scoring_model.py:69,72,237,393,562](file:///home/ubuntu/Documents/education/tests/integration/test_rg_scoring_model.py#L69), [test_scoring_evaluation.py:1160](file:///home/ubuntu/Documents/education/tests/integration/test_scoring_evaluation.py#L1160)). Go: `t.Skip`, `t.Skipf`, `t.SkipNow`, and `testing.Short()` — Go has no marks, so scanning for `@pytest` patterns would report zero and make a Go skip invisible.
- **Receipt JSON (`.agent-factory/receipts/<commit_sha>.json`, `schema_version: 3`):** Stores `{schema_version, trust_boundary: "local_single_uid", branch, base_sha, commit_sha, tree_sha, diff_sha256, languages: ["python"|"go"], adapters: {python: "pytest+junit", go: {path, version, minimum}}, author_agent_id, verifier_agent_id, lane, governance_touched, test_count_decreased, interrogate_vendor, interrogate_repros_verified, stages, verdict, created_at}`. `languages` is what stops a Python-only receipt from authorizing a diff that also changed Go: `land` must refuse a receipt whose `languages` does not cover the diff's languages (`RECEIPT_ADAPTER_MISMATCH`). A `schema_version: 2` receipt predates the field and is therefore Python-only by construction.
- **Binding Stage 5 review & repros into receipts:** Passing `--repro-script <path>` with `--interrogate-vendor <V>` (`V != author`) runs the candidate reproduction script `2/2` on `head` vs. `2/2` on `base_ref` inside offline `bwrap` (`sandbox_exec.py --repro`), rejecting the receipt (`VERIFIED_BLOCKING`) on confirmed reproduction or recording `{interrogate_vendor: V, interrogate_repros_verified: <N>}` on the commit's receipt. Passing `--interrogate-vendor <V>` after a clean interactive `/interrogate` pass records the reviewing vendor on the same SHA-bound receipt.
- **Serial `K=1` `land`:** Acquires `.agent-factory/merge.lock`, asserts working tree is clean on `main`, asserts `branch` tip matches an `APPROVED` receipt whose `commit_sha`, `tree_sha`, and `diff_sha256` match live Git, refuses if `(lane == 2 or governance_touched or test_count_decreased) and not --human-approved`, and executes `git merge --ff-only <commit_sha>`. If `main` moved since verification, `land` fails fast and tells the owner to rebase and re-verify (no merge-train bisection, no bare `mirror.git`, no `debt.json` auto-mutation).
- **Lightweight worktree cleanup (~30 LOC helper in `factory_gate.py`):** Lists `git worktree list --porcelain` joined with `git branch --merged main` and `.agent-factory/receipts/` (replaces `pstack`'s `worktree-audit.sh`, which fails to detect squash-merged branches when `gh` is absent and hardcodes `~/.cursor/`).

### 3.5 Real-code `Hypothesis` suite, ARIA browser journeys, and honest distinct-vendor review

- **`tests/formal/` (`350–500` LOC, Phase 2 `hypothesis` install):**
  - Four real-code `RuleBasedStateMachine` targets (`derandomize=True`, `deadline=None`):
    1. [src/khtn/worker.py](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L241-L257) (`run_scoring_once` lease-expiry & retry fencing).
    2. [src/khtn/persistence/jobs.py](file:///home/ubuntu/Documents/education/src/khtn/persistence/jobs.py) (`claim`/`cancel`/`fence`/`finish` driven across **two pooled DB connections** so `FOR UPDATE` / `SKIP LOCKED` contention actually runs).
    3. [src/khtn/domain/evidence_events.py:291-314](file:///home/ubuntu/Documents/education/src/khtn/domain/evidence_events.py#L291-L314) (**`run_projection_once`**, where lease claim/fencing/retry actually live — fixing the old spec's wrong target `publish_projection`).
    4. [src/khtn/domain/results.py](file:///home/ubuntu/Documents/education/src/khtn/domain/results.py) (`correct` driven across **two pooled DB connections**).
  - **Setup speed fix:** Never use function-scoped `pg_app` inside Hypothesis (`FailedHealthCheck` + `382.5 ms × 200 × 4 = 306 s` overhead). Clone `khtn_template` once per machine (`32.0 ms`) and `TRUNCATE` mutable tables in `teardown()`. Maintain `.specify/factory/verify-formal/SKILL.md` manually via `pstack` `/maintain-formal-verification-skill`.
- **`tests/e2e/test_browser_journeys.py` (`300–450` LOC, Phase 3):**
  - **Status: 8 journey functions / 20 parametrized cases shipped, and they run UNSANDBOXED.** The sandboxed design below is a target, not the current code. Target design: ARIA-role `agent-browser` journeys over the 7 routes in `ROUTES` (`question_studio`, `teacher_review`, `instructional_planner`, `lesson-plans`, `library`, `student_exam`, `algorithm-lab`) using `snapshot -i --json` `@ref` and `find role`/`label` selectors inside one Stage 3 `bwrap --unshare-net --chdir /tmp` container (`subprocess.run(["agent-browser", "--config", "/etc/factory-cfg/agent-browser.json", "--json", ...], cwd="/tmp")`, `_data_harness.serve()` spawning `sandbox_exec.py --serve` in the same namespace, `NOBYPASSRLS` DSNs only, zero `/run/factory-pg/stage2.json` mount).
  - Retires all `26` legacy `#id` `rehearse_*_browser.py` scripts (`5,386` LOC). No Pillow WebP movies, no pixel-diff baseline calibration/`freeze-clock.js`, no `forensics.sqlite`.
- **Honest distinct-vendor review (`codex` ↔ `agy`, zero broken `agy`-in-`bwrap` claims):**
  - **Default workflow:** Invoke `pstack` `/interrogate` (`31` lines of skill prose) on the other vendor; run any emitted bug reproduction script through `factory-gate.sh verify`'s offline `--unshare-net` `bwrap` (`sandbox_exec.py --repro`, blocking only on `2/2` fail head vs. `2/2` pass base).
  - **Optional live-tested headless `codex exec` helper (for `agy`-authored PRs):** Acquire `.agent-factory/auth-codex.lock`, copy **only** `~/.codex/auth.json` (`4,445 B`, `0600` — never `16 GB` `~/.codex`) into an ephemeral `0700` dir bound at `/home/sandbox/.codex`, `--ro-bind "$CODEX_PKG"` (`/home/ubuntu/.codex/packages/standalone/releases/0.172.0-x86_64-unknown-linux-musl`) at `/opt/factory-tools/codex`, pass minimal Python `env=` (no `--clearenv`), pass explicit **`-m <slug>`**, and pipe the prompt on **`stdin`** (`codex exec ... -`, eliminating the `128 KiB` Linux `E2BIG` crash). Atomically write back valid refreshed `auth.json` under lock. *Honest disclosure:* `-s read-only` still lets `codex` read `/home/sandbox/.codex/auth.json`; only a dedicated toolless API key closes token echo completely.
  - **For `codex`-authored PRs:** Do **not** run `agy` inside `bwrap` (live-proven to fail auth 100% of the time because `agy` depends on host session keyring/D-Bus, and mounting `~/.gemini/antigravity-cli` exposes `1.0 GB`, `248` conversations, and `5` enabled MCP servers). Use interactive `/interrogate` in your authenticated `agy` session, or a dedicated toolless API key (`ANTHROPIC_API_KEY` with `claude --bare --tools "" --strict-mcp-config --no-session-persistence`, or direct HTTPS `GEMINI_API_KEY` call).

### 3.6 Single-directory skill sync & Constitution Laws 12–15 reconciliation

- **Single canonical skill directory:** `agy` natively scans both `.agents/skills/` and `.agent/skills/`. **Current state: `.agent/skills/` holds 10 skills (`orchestrator` + `speckit-{analyze,checklist,clarify,constitution,implement,plan,specify,tasks,taskstoissues}`); no pstack skills are installed and `.agents/` does not exist.** Target: place the `12` Front-Door skills (`5` `pstack`: `poteto-mode`, `correct`, `reflect`, `blast-radius`, `interrogate`; `7` `speckit-*`: `specify`, `clarify`, `plan`, `tasks`, `checklist`, `analyze`, `implement` — `3,717 B` raw / `3,609 B` inner, `<= 4,000 B` pytest cap) in **`.agents/skills/` only**, removing duplicates from `.agent/skills/` so `agy` and `codex` share one copy with zero double-discovery. Keep `.claude/skills/` opt-in only if Claude Code is activated.
- **Amending uncommitted [.specify/memory/constitution.md:49-56](file:///home/ubuntu/Documents/education/.specify/memory/constitution.md#L49-L56) (Laws 12–15) before committing to `main`:**

| Uncommitted Law | Conflict with Lean v2.0 | Required amendment in Phase 0 |
|---|---|---|
| **Law 12** (`L53`) | Hardcodes `.specify/factory/rules.json` and `factory-gate.sh ratchet promote`. | Mandate promoting recurring mistakes into Layer 1 APIs, native tool configs (`pyproject.toml`/`eslint.config.mjs`), or `tests/architecture/test_invariants.py` with fail-first positive + negative tests via `/correct`. Retire `speckit-ratchet` skill. |
| **Law 13** (`L54`) | References "admitted to the merge queue". | Change to "merged to `main` via `factory-gate.sh land`" with SHA-bound receipt and `author_agent_id != verifier_agent_id`. |
| **Law 14** (`L55`) | Hardcodes `worktree create` leases, `queue enqueue`/`drain`, **batch validation**, and **binary-search bisection**. | Mandate isolated `git worktree` execution, disjoint task file ownership, and **serial `K=1` verify-then-merge** (`factory-gate.sh land`); defer batching/bisection until multi-contributor scale. Retire `speckit-merge` queue-drain references. |
| **Law 15** (`L56`) | Hardcodes deleted v1.0 paths (`tools/agent_factory/*`, `rules.json`) and deleted `--allow-governance-edits`. | Point protected paths to Lean v2.0 `GOV-001` files (§3.3) and replace `--allow-governance-edits` with explicit human `--human-approved` merge confirmation on `factory-gate.sh land`. |

---

## 4. Target CLI contract (`v1.0` 8 commands vs. `Lean v2.0` 3 commands)

**Deleted (`cli.py:350-434`):** `init`, `feature-map`, `worktree`, `queue`, `ratchet`, `wave-plan`, `scripts/agent_factory.py`, `--test-cmd`, `--skip-ruff`, `--allow-governance-edits`, `AGENT_FACTORY_PYTHON`, `AGENT_FACTORY_STATE_DIR`.

```bash
# [v1.0 UNTRACKED: 8 commands, 4,053 LOC Python]
factory-gate.sh {init|feature-map|lint|worktree|verify|queue|ratchet|wave-plan} ... --json

# [LEAN v2.0 TARGET (NOT YET IMPLEMENTED): 3 commands, ~455–585 LOC total]
# 1. Fast local check (native linters + node + architecture/schema pytest + LANE-001/GOV-001 report)
factory-gate.sh check [--diff-base main] [--json]

# 2. Isolated verification (detached worktree, bwrap --unshare-net, python -I -S, disposable PG + khtn_template)
#    Cannot downgrade LANE-001 (only --force-lane-2 escalates); test_count_decreased is recorded for land --human-approved
#    A Go diff additionally runs gofmt/vet/build/test -json with GOTOOLCHAIN=local and GOPROXY=off.
factory-gate.sh verify --branch <B> --author <A> --verifier <V> [--base-ref main] \
    [--force-lane-2] [--run-browser] [--interrogate-vendor <V2>] [--repro-script <path>] [--json]

# 3. Serial K=1 fast-forward landing (flock merge.lock; blocks Lane 2, GOV-001 & test_count_decreased without --human-approved)
factory-gate.sh land --branch <B> [--human-approved] [--cleanup-worktree] [--json]
```

---

## 5. Canonical thresholds, defaults, and calibration plan

Every value below is tagged as **Measured** (from live host/repo probes; `2026-11-29` for Python/host, `2026-11-30` for Go) or **Authored** (initial heuristic to calibrate after `>= 30` runs), and scoped to the adapter that produced it so a Go budget is never inferred from a Python timing:

| Parameter | Value | Applies to | Basis |
|---|---|---|---|
| Factory runtime / All-in Lean v2.0 LOC | `455–585` LOC runtime (`775–1,025` w/ tests & configs) / `1,825–2,475` all-in code/config | python | **Estimated target** (vs. **Measured** `4,111` runtime / `10,036` code+JSON / `10,508` total untracked v1.0; `10,450` deleted) |
| Go adapter LOC | `285` adapter + `234` tests = `519` | go | **Measured 2026-11-30** (non-blank, non-comment, non-docstring) |
| Go per-stage timings | `gofmt -l` `1 ms`; `vet` `53 ms`; `build` `35 ms`; `test` `59 ms` warm / `5,248 ms` cold; `test -race` `63 ms` warm / `1,222 ms` cold | go | **Measured** on `go1.27.4`, one-module fixture; warm-vs-cold is a `30×` spread, so a cold `GOCACHE` governs the budget |
| Go disk footprint | `GOROOT` `283 MB`; `GOCACHE` `130 MB`; one-module `GOMODCACHE` `324 KB` | go | **Measured**; `GOMODCACHE` grows with the dependency graph, `GOCACHE` is reusable across runs |
| Go minimum version | `go >= 1.21`; below that `GO_TOOLCHAIN_OLD` | go | **Authored** from `-json`/`GOTOOLCHAIN` semantics; this host runs `1.27.4` |
| Front-Door skill frontmatter cap | `<= 4,000 B` per skill's frontmatter, enforced by `tests/architecture/test_skills.py` | both | **Authored** cap; **Measured** on 8 skills in `.agents/skills/` |
| Disposable PG container & `khtn_template` | `--memory 768m --cpus 2 --pids-limit 128`; readiness `2× SELECT 1` (`300 ms` apart) | both | **Authored** caps; **Measured** `382.5 ms` build, `32.0 ms` clone |
| Dynamic RAM & swap guard | Admit `>= 3072 MiB`; throttle `< 5120 MiB` or `pswpout > 16 MiB/s`; kill child cap (`2048`/`4096`/`1536 MiB`), `MemAvailable < 1536 MiB`, or (`< 2560 MiB` & `child_swap > 256 MiB`) | both | **Authored** from **Measured** `12,228–12,580 MiB` available RAM & `8 MiB` idle `SwapFree` |
| `Hypothesis` formal budgets | `50` examples / `15` steps standard; `200` examples / `25` steps concurrency (`derandomize=True`, `deadline=None`) | python | **Authored**; `khtn_template` + `TRUNCATE` keeps runtime tractable. Go has no `Hypothesis`; a Go formal suite would need `testing/quick` or a hand-rolled machine and its own calibration |
| Stage 5 repro confirmation & prompt | `2/2` fail head vs. `2/2` pass base (`60 s` timeout, `64 KiB` output); prompt via `stdin` (or `<= 96 KiB` argv cap) | both | **Authored** (`stdin` fixes **Measured** `131,072 B` Linux `E2BIG`) |
| Receipt / evidence retention | Receipts kept per commit SHA; `evidence/<verify_id>/` pruned after `24 h`; `.agent-factory/gocache/` is evidence-class and may be pruned | both | **Authored** |

---

## 6. Product-first implementation roadmap (four crisp phases)

| Phase | Scope & exact exit gate | Install prerequisites |
|---|---|---|
| **Phase 0: Product & Statutory Burn-Down** *(before factory build)* | 1. Fix [worker.py:243](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L243) `attempts` guard + 2-worker race test.<br>2. Fix [ml/scoring_model.py:214-230](file:///home/ubuntu/Documents/education/ml/scoring_model.py#L214-L230) (`trust_remote_code=False`, `use_safetensors=True`, remove silent `return None`) + unit tests.<br>3. Add `src/khtn/application/llm_boundary.py` unifying `scoring_gateway.py` + `assessment_scoring.py:provider_infer`; pin determinism in `library/provider.py` + `responses.py`.<br>4. Add `057_harden_library_provider_search_path.sql` (drop `pg_temp`) and fix `domain/vendor.py:209` (`S110`) + `ml/train.py:66,72` (`F821`).<br>5. Fix `_data_harness.py` logging/readiness, `conftest.py` (`KHTN_SANDBOX_PG_CONFIG` + `khtn_template`), `tests/conftest.py:7` & `scripts/seed_mvc.py:14` `sys.path.append`, and rewrite `docs/standards/change-taxonomy.md` (0 `reasonix` refs, 0 broken links).<br>6. Amend uncommitted Constitution Laws 12–15 (`constitution.md:49-56`), reconcile `10` modified tracked skill/template files, and delete all `10,450` untracked LOC of v1.0 factory bloat (`9,978` code/tests/JSON + `472` across `9` skill/agent files).<br>**Exit gate:** All `1,475` tracked pytest + new race/ML/LLM tests + `19/19` `node --test` green; `0` `pg_temp` `SECURITY DEFINER` functions in fresh DB; `0` Ruff errors on `main`. | **Zero new installs** (Out-of-Box + Docker PG). |
| **Phase 1: Lean Core Gate & Native/Pytest Invariants** | Build `tools/sandbox_exec.py` (`python -I -S`), `tools/factory_gate.py` (`check`, `verify`, serial `K=1` `land`, deterministic `GOV-001`, `LANE-001`, dynamic RAM guard, disposable `/var/run/postgresql,/pgsock` PG, Stage-2-only `/run/factory-pg/stage2.json`), slim `factory-gate.sh` (`python -I tools/factory_gate.py`), `pyproject.toml` Ruff config (`T201` scoped + `3`-file CLI ignore, `S608` cleaned/baselined), `tests/architecture/test_invariants.py` (`ARCH-001..009`), `tests/integration/test_schema_governance.py` (`001`–`057` + verified 4-table exemptions), `tests/unit/test_factory_gate.py`, and `12` Front-Door skills in `.agents/skills/` only.<br>**Exit gate:** `factory-gate.sh check` and `verify` pass cleanly on `main` (`0` false positives); negative tests prove `GOV-001` root/nested matchers, `SHADOW-001`, `python -I -S` `.pth` isolation, temperature deletion, `ML-001`, `SQL-003..005`, `os._exit(0)`, `test_count_decreased`, and Lane 2 `--human-approved` enforcement all fail closed. | **Zero new installs** (Out-of-Box + Docker PG). |
| **Phase 1a: Go adapter (implemented)** | `tools/go_adapter.py` + wiring into `check`/`verify` + `tests/unit/test_go_adapter.py`. **Exit gate:** `gofmt`/`vet`/`build`/`test -json` all run per `go.mod` root; `TestMain{os.Exit(0)}` fails `GO_NO_TESTS_RAN`; a deleted Go test fails the shared count floor; a `go.mod`/`go.sum`/`Makefile` edit raises `governance_touched`; a host without Go fails `GO_TOOLCHAIN_MISSING` rather than skipping. **Measured 2026-11-30: all six gates green, `111` tests pass** (`81` gate + `30` adapter). | **`go >= 1.21`** on the host (this workstation: `go1.27.4` at `~/toolchains/go`). No `golangci-lint` required. |
| **Phase 2: Formal Concurrency & Strict Typing/JS** | Install `hypothesis`, `pyright`, and pinned `eslint >= 9.22`. Add `tests/formal/` (`4` `RuleBasedStateMachine` targets: `worker.py`, `jobs.py`, `evidence_events.py:run_projection_once`, `results.py`) + `verify-formal/SKILL.md`. Wire boundary-signature `pyright` (relative `extraPaths = ["src"]`) and `eslint.config.mjs` (`KHTN_ESLINT_BASE_PATH || process.cwd()`, per-file `sourceType`) into `factory-gate.sh check` and `verify`. Add optional live-tested `codex exec` `stdin` helper (`$CODEX_PKG` + `4.4 KB` `auth.json` + `-m <slug>`).<br>**Exit gate:** All `4` `Hypothesis` targets pass on `khtn_template`; `pyright` and `eslint` pass on `main` in both host `check` and `bwrap` `verify`, and reject new untyped signatures / DOM XSS sinks. | **Dev installs:** `hypothesis`, `pyright`, `eslint >= 9.22`. |
| **Phase 3: Live ARIA Journeys & Legacy Browser Retirement** | Author `.specify/factory/verify-khtn/SKILL.md`, build `tests/e2e/test_browser_journeys.py` (ARIA journeys running in one Stage 3 `bwrap --unshare-net --chdir /tmp` namespace with `sandbox_exec.py --serve`, `/opt/factory-tools/bin` on `PATH`, `NOBYPASSRLS` DSNs, and no `/run/factory-pg/stage2.json` mount), ship `web/dom_safe.mjs` (registered in `src/khtn/main.py:150-185`) for regulated views, and delete all `26` legacy `#id` `rehearse_*_browser.py` scripts (`5,386` LOC).<br>**Exit gate:** ARIA journeys pass inside `bwrap` with `0` lingering Chrome processes and `0` superuser credentials exposed; `26` legacy scripts removed. **Honest status:** `8` journey functions shipped, and the legacy scripts are **not** deleted — the structural journeys do not yet cover form submission, export polling, paper import, library search, or scoring overrides, so deleting `5,386` LOC of working coverage would be a regression described as cleanup. | **Zero new installs** (`agent-browser 0.27.0` + Chrome on disk). |

> [!NOTE]
> **Explicitly deferred until multi-engineer scale (HLD §8):** Separate `khtn-factory` OS UID / `sudoers` / Ed25519 signing, bare `mirror.git` / SQLite WAL / `K >= 2` bisection / stacked carry-over, AST-span multiset `debt.json` / `code_graph.py`, `loop_runner.py` / `models.json` circuit-breaker, Pillow WebP movies / pixel-diff baselines / `forensics.sqlite`, `FORMAL_MODEL_DRIFT` AST blocker, and TLA+/TLC.

---

## 7. Decisive bottom line

Start immediately with **Phase 0** to close every verified product bug, schema-gate mismatch, Ruff Day-1 failure, and v1.0 skill/constitution conflict before writing a single line of factory code; then implement **Phases 1–3** (`455–585` LOC factory runtime; `1,825–2,475` code/config LOC all-in) so every local command (`factory-gate.sh`, `bwrap`, `python -I -S`, `/var/run/postgresql,/pgsock`, `khtn_template`, Ruff/`pyright`/ESLint, `Hypothesis`, and `agent-browser`) boots cleanly on Day 1 without enterprise bureaucracy.

**For Go.** Phase 1a adds `tools/go_adapter.py` (`285` LOC + `234` LOC of tests) behind the existing spine, so a Go diff runs `gofmt -l`, `go vet`, `go build`, and `go test -json` per `go.mod` root under `GOTOOLCHAIN=local`. It does not add a second gate, a second receipt format, or a second landing path: `languages` in the v3 receipt is the only new fact `land` consults. The demonstrated value is narrow and real — a `TestMain` that exits before `m.Run()` makes the toolchain report success over zero executed tests, and only the static `func TestX` count catches it. The demonstrated gaps are equally real: no `golangci-lint`, no Go formal suite, no `-mod=vendor` default, and a writable `GOCACHE` that weakens the fully read-only property the Python adapter has. All Go measurements come from fixtures on `go1.27.4`, because this repository still contains no Go code.
