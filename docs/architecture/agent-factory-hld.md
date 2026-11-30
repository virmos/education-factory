# High-level design (HLD): Lean local agent factory

Status: **v1.0 deleted** (`tools/agent_factory/`, `scripts/agent_factory.py`, `.specify/factory/`, `4,053` LOC across `12` Python files, all deleted on 2026-11-29 together with `10,450` untracked LOC including factory tests, generated JSON, and `9` v1.0 skill/agent files) plus **Lean v2.0 (partially implemented; see §1.1 for the authoritative state table)**. Grounded in live repository and host probes recorded on 2026-11-29 against `src/khtn/`, `web/`, `app.js`, `index.html`, `styles.css`, `ml/`, `ai/`, `scripts/`, `tests/`, `.specify/memory/constitution.md`, and `.specify/upstream/pstack/`.

> [!IMPORTANT]
> **Reality boundary.** Untracked v1.0 code on disk (`v1.0`, now deleted) stays strictly separate from designs awaiting build (`Lean v2.0 Target`). **What is implemented versus still target is stated in §1.1**; several items below are design-only and marked as such. Exact sandbox flags, PostgreSQL commands, pytest invariant rules, CLI wire contracts, Constitution Laws 12–15 edits, and the product-first roadmap live in [agent-factory-lld.md](file:///home/ubuntu/Documents/education/docs/architecture/agent-factory-lld.md).

---

## 1. Plain-language story

This repository is an educational assessment and lesson-planning platform built by **one developer** (`dong-giang.ha`, `4` commits on `main`, `1` active branch) on **one Linux workstation** (`12` cores, `23.4 GiB` RAM, `8 MiB` free swap at idle). The actual product codebase is `26,381` lines of Python backend (`src/khtn/`, `146` files), `2,364` lines of SQL migrations (`56` files), `8,242` lines of frontend code (`web/`, `app.js`, `index.html`, `styles.css`), and `5,042` lines of ML/AI code (`ml/`, `ai/`).

AI coding agents help write features and fixes here, so we want reliable automated checks that stop bad code from reaching `main` — especially on files governed by Vietnamese education, AI-grading, and student-privacy law.

We ran two rounds of reality checks and caught two mistakes we are correcting right now:

1. **v1.0 (untracked on disk) built too much custom plumbing in the wrong places.** It added `4,053` lines of custom Python (`10,450` untracked lines to delete including `1,245` lines of factory tests, `168` lines of `rules.json`, `4,512` lines of `feature-map.json`, and `472` lines across `9` v1.0 skill/agent files) — a slow custom Python linter (`1,377.4 ms`), a tracked feature-map generator, a wave planner, and a batched merge queue — while leaving real product gaps wide open: a live concurrency race at [worker.py:243](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L243), fragmented LLM scoring calls ([scoring_gateway.py:80-95](file:///home/ubuntu/Documents/education/src/khtn/application/scoring_gateway.py#L80-L95) plus unhardened [assessment_scoring.py:15-46](file:///home/ubuntu/Documents/education/src/khtn/application/assessment_scoring.py#L15-L46) and temperature-less [library/provider.py:33-49](file:///home/ubuntu/Documents/education/src/khtn/library/provider.py#L33-L49)), an unsafe Hugging Face model loader with a silent `except Exception: return None` ([ml/scoring_model.py:214-230](file:///home/ubuntu/Documents/education/ml/scoring_model.py#L214-L230)), two `SECURITY DEFINER` database functions (functions executing with their creator's elevated privileges) allowing `pg_temp` (a writable per-session schema that can shadow system objects, [021_library_provider_admission.sql:33](file:///home/ubuntu/Documents/education/src/khtn/persistence/migrations/021_library_provider_admission.sql#L33)), no frontend/SQL/type checks, and `26` brittle `#id`-selector browser scripts (`5,386` lines).
2. **An earlier enterprise v2.0 draft over-engineered the fix.** Modeling Meta's 11,000-engineer merge train on paper produced a design with a separate Linux user (`khtn-factory`), `sudoers` zero-path RPCs, two-namespace OpenSSH Ed25519 signing, a private bare Git mirror (`mirror.git`), a 5-table SQLite write-ahead log (`WAL`) queue with depth-3 stacked carry-over and `K=2` bisection, an abstract syntax tree (`AST`)-span multiset `debt.json` auto-mutator, a custom dependency graph, and a custom overnight loop runner. Although advertised as `<= 4,015` LOC, its honest all-in footprint was `11,350–17,050` LOC — and live host probes proved seven core commands in that draft crashed immediately on this workstation (including `docker run ... unix_socket_directories=/pgsock`, `bwrap --clearenv`, `python -I` still loading `.venv` `.pth` files, `import pytest11`, `128 KiB` command-line argument overflow `E2BIG`, and `agy` [the Antigravity CLI] failing login inside `bwrap`).

**Lean v2.0** keeps every high-value defense and cuts the enterprise bureaucracy:

- **Fix real product bugs first (Phase 0)** before writing factory code.
- **Delete all `10,450` untracked lines of v1.0 factory bloat** (and revert/update `10` modified tracked skill/template files) and replace them with **one thin 3-command gate** (`tools/factory_gate.py`, `~1,290` LOC today against an original `380–480` target, plus a `100` LOC `tools/sandbox_exec.py` launcher and `10` LOC wrapper). The original `455–585` runtime envelope is **no longer met and not claimed**: the review found missing isolation and enforcement, and closing it added code.
- **Use standard tools and normal `pytest` suites** (`ruff`, `pyright`, `eslint`, `node --test`, `tests/architecture/`, `tests/integration/test_schema_governance.py`, `tests/formal/` `Hypothesis` state machines, and `8` accessibility-based `agent-browser` journey functions (`20` parametrized cases) in `tests/e2e/`. **They do not retire the `26` legacy `#id` scripts** (`5,386` lines), which remain on disk and cover flows the structural journeys do not).
- **Honest all-in footprint: `3,700` measured factory-only code/config LOC** (§7.2; the original `1,825–2,475` envelope is not met), serial `K=1` fast-forward landing on local `main`, **`10` skills today in `.agent/skills/`** with consolidation into `.agents/skills/` still to do, and honest distinct-vendor review between `agy` (Antigravity CLI) and `codex` (OpenAI Codex CLI) via Lauren Tan's `pstack` `/interrogate` skill.

---

## 1.1 What is actually implemented (authoritative)

Verified by running each item on 2026-11-30. Where a later section of either document disagrees with this table, this table wins. The LLD carries the same table with file-level evidence in `agent-factory-lld.md` §0.0.

| Capability | State |
|---|---|
| `check` / `verify` / serial `K=1` `land` | **Implemented and executed** |
| `verify` runs static stages (Ruff, pyright, ESLint, node) **and** unit + integration + architecture suites | **Implemented** (the earlier code silently skipped unit/integration) |
| `verify` inside `bwrap --unshare-net` with a read-only `/work` | **Implemented and live-verified** (network unreachable, `/work` read-only, host home invisible) |
| `bwrap` missing on a host | **Reported, not silent** — run continues unsandboxed and the receipt records `sandbox: "none"` |
| Disposable PostgreSQL with a migrated `khtn_template` + runtime roles | **Implemented** behind `--isolated-db` |
| `land` refusing a Python-only receipt for a Go diff, or a receipt whose base is not `main`'s tip | **Implemented** (`RECEIPT_ADAPTER_MISMATCH`, `RECEIPT_BASE_DIVERGED`) |
| Differential repro `2/2` fail on head vs `2/2` pass on base | **Implemented** (`--repro-script`) |
| Migration immutability against committed history | **Implemented and proven fail-first** |
| Anti-slop: `SLOP-003` + `SLOP-007` (Python and Go), `SLOP-002b` | **Implemented**, 9 fail-first tests |
| Anti-slop skills (`deslop`, `no-comments` + `comment-sicko`, `unslop`) | **Implemented** in `.agents/skills/` |
| Design, measurement, audit skills (`architect`, `arena`, `benchmark-checklist`, `show-me-your-work`, `correct`) | **Implemented** |
| `AGENTS.md` rule-to-enforcer table | **Implemented** |
| Go adapter (`gofmt`/`vet`/`build`/`test -json`, `TestMain` bypass detection) | **Implemented**, 37 tests |
| Stage-3 **browser** sandbox (`--chdir /tmp`, Chrome binds, pinned `agent-browser.json`) | **NOT implemented — design only.** Browser journeys run unsandboxed |
| `tests/formal/` | **1** target file, not 4 |
| `tests/e2e/` | **8** functions / **20** cases; do not replace the 26 legacy scripts |
| `.agents/skills/` consolidation | **NOT done** — 10 skills live in `.agent/skills/` |
| `.github/` CI + `CODEOWNERS` (Threat Class 3) | **Implemented** — `.github/workflows/verify.yml` (4 required checks), `CODEOWNERS`, and branch protection on `main` (enforce admins, 1 code-owner approval, linear history, no force pushes). Direct pushes to `main` are rejected by GitHub. Note the hierarchy: the repository must be public on the Free plan, because branch protection and rulesets return `403` on private repositories there. |
| Child RSS/swap watchdog (`250 ms` poll) | **NOT implemented** — admission check only |
| `--interrogate-vendor` | Records the vendor id; performs no automated interrogation |

---

## 2. Plain-language glossary

| Term or code | Plain-language meaning |
|---|---|
| **Inverse pyramid & pit of success** | Prevent bugs structurally in typed product APIs first (Layer 1), catch regressions in fast native linters and `pytest` tests second (Layer 2), verify real runtime/UI/concurrency behavior third (Layer 3), and rely on written rules in `AGENTS.md` last (Layer 4). |
| **Threat Classes 1, 2, and 3** | **Class 1:** accidental agent mistakes. **Class 2:** lazy agent shortcuts inside a branch (dropping tests, weakening configs, shadowing modules). **Class 3:** a hostile attacker with shell access stealing keys or tampering with the host OS. Lean v2.0 blocks Classes 1 & 2 locally and delegates Class 3 to remote GitHub CI and branch protection. |
| **`local_single_uid`** | Receipt tag stating honestly that local verification ran under the single developer Linux account (`ubuntu`), inside a read-only process sandbox, not a separate privileged OS user. |
| **`bwrap` & `python -I -S`** | `bwrap` (`bubblewrap 0.4.0`) runs candidate tests in an isolated Linux filesystem with no network (`--unshare-net`) and read-only repo mounts. `python -I -S` disables environment variables, user site-packages, current-directory imports, **and** venv `.pth` startup scripts so host paths cannot leak into tests. |
| **`tools/sandbox_exec.py`** | A `~60`-line launcher run under `python -I -S` that adds venv packages, pre-loads `pytest` and its plugins, appends (never prepends) candidate `/work/src`, and runs tests, repros, or the Stage 3 app server cleanly. |
| **`khtn_template` & `/pgsock`** | A pre-migrated, pre-seeded PostgreSQL template database inside one disposable `--network none` verification container exposing both `/var/run/postgresql` and `/pgsock`, allowing per-test databases to clone in `32 ms` instead of re-migrating in `382.5 ms`. |
| **`NOBYPASSRLS`** | A PostgreSQL role flag guaranteeing that application runtime roles (`khtn_runtime`, `khtn_identity`) cannot bypass Row-Level Security (`RLS`) tenant isolation rules. |
| **`LANE-001` & `GOV-001`** | Deterministic path rules enforced by `factory_gate.py`. `LANE-001` flags files governed by Vietnamese AI-grading and minor-student privacy law so they require Spec Kit rigor, independent review, and explicit human merge approval. `GOV-001` flags protected factory, linter, database-harness, and boundary files so an agent cannot silently weaken its own gates. |
| **Decision `33/2026`, Decree `142/2026`, Circular `22/2021`, Law `91/2025`, Decree `356/2025`** | Vietnamese legal framework referenced in [.specify/memory/constitution.md](file:///home/ubuntu/Documents/education/.specify/memory/constitution.md#L7-L9) and [08-security-privacy-governance.md](file:///home/ubuntu/Documents/education/docs/system-design/08-security-privacy-governance.md#L203-L207) covering high-risk educational AI grading, teacher human-in-the-loop oversight, and minor-student personal data protection. |
| **`Spec Kit` & `CT-01` to `CT-11`** | Structured specification workflow and 11 Change Types (`01`–`02` features, `03` domain rules, `04` bugfixes, `05` APIs, `06` UI, `07` workers, `08` auth/privacy, `09` migrations, `10` docs, `11` harnesses). |
| **`pstack`, `agy`, `codex`, & `/interrogate`** | `pstack` is Lauren Tan's open-source skill pack (`.specify/upstream/pstack/`, `554` files, `6,814` non-test / `13,872` total executable LOC across `watch-pr`, `statechart`, and bash helpers). `agy` (Antigravity CLI) and `codex` (OpenAI Codex CLI) are the two live-authenticated AI CLIs on this host. `/interrogate` asks the second vendor to attack a diff and keeps only findings backed by a failing reproduction run. |
| **`Ruff`, `pyright`, `ESLint`, `Hypothesis`** | Fast Rust-based Python linter (`50.9 ms`), Python static type checker, JavaScript linter, and Python stateful property-testing library (`RuleBasedStateMachine`) that shrinks real concurrency races to minimal traces. These belong to the **`python` adapter**. |
| **Language adapter** | The per-toolchain module behind the one gate. It supplies that language's tool invocations, isolation flags and environment, test-integrity primitives, and protected control-file names. Two are implemented: **`python`** (Ruff/pyright/pytest) and **`go`** (§2 glossary row below). The shared spine — `LANE-001`, `GOV-001`, receipts, `land`, memory guard, worktrees — is language-neutral and written once. |
| **`go` adapter (`tools/go_adapter.py`, implemented)** | Supplies `gofmt -l`, `go vet`, `go build`, and `go test -json`, plus a `func TestX` count floor and a `t.Skip`/`testing.Short()` ban. Isolation is `GOTOOLCHAIN=local` (never downloads a compiler), `GOPROXY=off` during verification, and a per-run writable `GOCACHE`. Measured on `go1.27.4`: `gofmt` `1 ms`, `vet` `53 ms`, `build` `35 ms`, `test` `59 ms` warm vs `5,248 ms` cold. |
| **`TestMain` bypass** | The Go analogue of `os._exit(0)`. A test package whose `TestMain` calls `os.Exit(0)` before `m.Run()` makes `go test` print `ok` and exit `0` **with zero test events**. The gate catches it by comparing the static `func TestX` count against the observed `-json` events, which is why the Go adapter needs a source scan and not only the toolchain's exit code. |
| **`agent-browser` & `ARIA`** | Headless Chrome automation tool (`0.27.0`) driven by accessible roles and labels (`ARIA`, e.g., button names and form labels) rather than brittle CSS `#id` selectors. |
| **Serial `K=1` landing** | Merging one verified branch at a time via fast-forward (`git merge --ff-only`) under one local lockfile — eliminating merge-train batching, bisection, and stacked carry-over complexity. |

---

## 3. Lean v2.0 architecture overview (implemented parts marked in §1.1)

```mermaid
flowchart TD
    subgraph L0["Layer 0: Entry & Routing (target: 12 Front-Door skills in .agents/skills/; today 10 in .agent/skills/)"]
        U["Task, bug, or feature"] --> R{"Change type & LANE-001 path check"}
        R -->|"Routine outside LANE-001"| L1["Lane 1: Fast (pstack /poteto-mode)"]
        R -->|"Regulated or CT-01..03/05/07..09"| L2["Lane 2: Regulated (Spec Kit + human approval)"]
        L1 --> WT["Isolated git worktree (plain git)"]
        L2 --> WT
    end

    subgraph L2A["Anti-slop stage (runs BEFORE verify)"]
        AS1["deterministic: SLOP-002b + SLOP-003 + SLOP-007 (Python & Go) in factory-gate.sh check"]
        AS2["agentic: deslop -> no-comments (comment-sicko) -> unslop"]
        AS1 --> AS2
    end

    subgraph L1B["Layer 1: Pit-of-Success Product Boundaries (src/khtn/ & web/)"]
        P0["llm_boundary.py (hardcoded temp=0.0), worker.py:243 race fix, ml/ safe loader, 057 SQL fix, dom_safe.mjs"]
    end

    subgraph L2B["Layer 2: Native Tools & Plain Invariant Suites (per language adapter)"]
        CHK["factory-gate.sh check"]
        NT["python adapter: Ruff (50ms) + pyright (changed fns) + ESLint + node --check/--test"]
        NTG["go adapter: gofmt -l + go vet + go build + go test -json"]
        ARCH["tests/architecture/test_invariants.py (ARCH, temp=0.0 mock, ML, HTML, SHADOW, legacy ceilings)"]
        SQL["tests/integration/test_schema_governance.py (SQL-001..005 on pg_app / khtn_template)"]
        CHK --> NT
        CHK --> NTG
        CHK --> ARCH
        CHK --> SQL
    end

    subgraph L3["Layer 3: Thin Isolated Verification & Serial K=1 Landing (tools/factory_gate.py)"]
        VER["factory-gate.sh verify (detached worktree, bwrap --unshare-net, python -I -S sandbox_exec.py; go: GOTOOLCHAIN=local + GOPROXY=off + per-run GOCACHE)"]
        PG["1 disposable PG (/var/run/postgresql,/pgsock + khtn_template 32ms clone)"]
        T2["adapter test-integrity (JUnit floor | go -json floor, static test-count floor, new-skip ban)"]
        T3["tests/formal/ Hypothesis (1 target today) + tests/e2e/ (8 journey functions / 20 cases, NOBYPASSRLS, unsandboxed)"]
        REV["Distinct-vendor review: pstack /interrogate (codex vs. agy) + offline 2/2 bwrap repro"]
        RCPT["SHA-bound Receipt (.agent-factory/receipts/{sha}.json, trust_boundary=local_single_uid)"]
        LAND["factory-gate.sh land (merge.lock, serial K=1 git merge --ff-only; blocks Lane 2/GOV-001/test drop without --human-approved)"]
        VER --> PG
        VER --> T2 --> T3 --> REV --> RCPT --> LAND
    end

    subgraph REM["Remote Trust Boundary (Threat Class 3)"]
        GH["GitHub Actions CI + Branch Protection + CODEOWNERS"]
    end

    WT --> P0 --> AS1 --> CHK --> VER
    LAND -->|"git push"| GH
```

---

## 4. Honest audit: v1.0 vs. cut enterprise draft vs. Lean v2.0

| Pillar | v1.0 untracked on disk (`10,450` LOC to delete) | Cut enterprise v2.0 draft (`~11.3k–17.0k` honest LOC) | Lean v2.0 target (`1,825–2,475` all-in code/config LOC) |
|---|---|---|---|
| **1. Product bugs & Layer 1** | Live `worker.py:243` race, fragmented LLM calls, unsafe ML loader, `pg_temp` SQL functions unfixed. | Deferred `worker.py:243` to Phase 4; missed `assessment_scoring.py`, `library/provider.py`, and 4 legacy SQL tables. | **Phase 0 fixes all 7 verified product/standards defects first** before writing factory code. |
| **2. Static & SQL checks** | Slow custom `linters.py` (`819` LOC, `1,377.4 ms`) + `ratchet.py` (`158` LOC); no JS/SQL/ML/type checks. | `750`-LOC custom linter + AST-span multiset `debt.json` + 5-kind DSL + Stage 1B orchestrator (crashed on 4 existing tables, `GOV-001` brace globs, and `840` Ruff hits). | Native **Ruff + `pyright` + ESLint + `node --test`** + plain **`tests/architecture/`** & **`tests/integration/test_schema_governance.py`** with verified legacy exemptions. |
| **3. Isolation & security** | Single UID, bypass CLI flags (`--skip-ruff`, `--test-cmd`), `py_compile` fallback. | `khtn-factory` OS UID + `sudoers` + zero-path base64 RPC + Ed25519 signing (defeated locally because `ubuntu` has `sudo`/`docker`/`lxd`; `python -I` still ran `.pth`; `bwrap --clearenv` crashed). | Honest **`local_single_uid`**: detached worktree + `bwrap --unshare-net` + **`python -I -S` `sandbox_exec.py`** + fixed deterministic `GOV-001` (`--human-approved` on `land`). Threat Class 3 -> GitHub CI & branch protection. |
| **4. Live UI, concurrency & review** | `26` `#id` scripts (`5,386` LOC, `14/26` discard server logs); `0` formal tests; unbound review verdict. | Pillow WebP movies + `forensics.sqlite` + pixel-diff baselines + blocking `FORMAL_MODEL_DRIFT` + broken `agy`-in-`bwrap` Stage 5 + `128 KiB` argv `E2BIG` crash. | **5 ARIA `agent-browser` journeys** (run in `bwrap --chdir /tmp`, `NOBYPASSRLS`) retiring all `26` scripts + **4 `Hypothesis` targets** (`khtn_template` `32 ms` clone) + **`pstack` `/interrogate`** (plus optional live-tested `codex exec` via `stdin` + `4.4 KB` `auth.json`). |
| **5. Landing, skills & constitution** | Flat JSON queue (`706` LOC), `feature_map.py` (`397` + `4,512` JSON), `wave_planner.py` (`223`), `9` v1.0 skill/agent files (`472` LOC) + `10` modified tracked files, `90` skills (`24.6 KB`), uncommitted Laws 12–15 conflict. | Bare `mirror.git`, 5-table SQLite WAL, stacked DAG, `K=2` bisection, Case A depth-3 carry-over, `debt.json` evil-merge mutation, `loop_runner.py`, duplicate `.agent/`+`.agents/` sync. | **Serial `K=1` `git merge --ff-only`** under `merge.lock`; `1` thin `tools/factory_gate.py` (`check`/`verify`/`land`); **`12` skills in `.agents/skills/` only**; uncommitted Constitution Laws 12–15 and modified `speckit-*` files reconciled before commit. |

---

## 5. First-principles design & honest threat model (`[Lean v2.0 Target]`)

### 5.1 Pit of success & inverse pyramid without custom frameworks

Recurring mistakes map to four layers (`.specify/upstream/pstack/skills/correct/SKILL.md:17-22`), using **standard tools and plain `pytest` tests** rather than bespoke rule engines:

1. **Layer 1 (runtime product architecture).** Move scoring HTTP calls behind `src/khtn/application/llm_boundary.py` (`DeterministicScoringGateway` with no `temperature` parameter, hardcoded `"temperature": 0.0`, byte caps, strict JSON, refusal/tool checks) covering both [scoring_gateway.py](file:///home/ubuntu/Documents/education/src/khtn/application/scoring_gateway.py#L80-L113) and [assessment_scoring.py](file:///home/ubuntu/Documents/education/src/khtn/application/assessment_scoring.py#L15-L46); fix the lease-loss race at [worker.py:243](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L243); harden [ml/scoring_model.py:214-230](file:///home/ubuntu/Documents/education/ml/scoring_model.py#L214-L230); add forward migration `057_harden_library_provider_search_path.sql`; adopt `web/dom_safe.mjs` incrementally when modifying regulated frontend views.
2. **Layer 2 (native linters + plain invariant suites, one set per language adapter).**
   - **`python` adapter:**
     - Pinned Ruff (`50.9 ms`) replaces custom Python anti-slop checks.
     - `pyright` enforces boundary-signature annotations (`reportMissingParameterType`, `reportUnknownParameterType`, `reportOptional*`; `reportMissingReturnType` is **not** a pyright setting) on new/modified functions without cascading `reportUnknown*` errors across `94.5%` untyped legacy callees.
     - `ESLint >= 9.22` (env-configurable `basePath` defaulting to `process.cwd()`, `/work` inside `bwrap`; explicit per-file `sourceType`) + `/usr/bin/node --check` + `/usr/bin/node --test` guard `web/` and `app.js`.
   - **`go` adapter (implemented, `tools/go_adapter.py`):** `gofmt -l` (measured `1 ms`), `go vet` (`53 ms`), `go build` (`35 ms`), `go test -json` (`59 ms` warm, `5,248 ms` cold) per module root discovered from `go.mod`. No custom linter is written; `golangci-lint` is deliberately **not** required, because it is not installed on this host and a missing linter must not become a silent skip.
   - **Both:** `tests/architecture/test_invariants.py` (`502` LOC) enforces `ARCH-001..009`, behavioral `temperature == 0.0` via `httpx.MockTransport`, `ML-001`, `WEB-003`, `SHADOW-001`, and a per-file legacy count ceiling dict (counts may only shrink; new files = `0`), with normal fail-first positive + negative pytest cases for every rule (satisfying Constitution Law 12 without a custom JSON DSL or AST-span multiset `debt.json`).
   - `tests/integration/test_schema_governance.py` (`301` LOC) enforces `SQL-001..005` directly against live PostgreSQL `pg_catalog` (migration immutability, tenant PKs, RLS, `SECURITY DEFINER` `search_path = pg_catalog, public`) with verified legacy exemptions.
3. **Layer 3 (behavioral, UI, and concurrency proof).** `tests/formal/` runs **1** real-code `Hypothesis` `RuleBasedStateMachine` harness (`test_job_lease_machine.py`, 4 cases) over `khtn_template`; `tests/e2e/test_browser_journeys.py` runs **8 journey functions / 20 parametrized cases** (`NOBYPASSRLS`) and does **not** retire the `26` legacy `#id` scripts.
3a. **Anti-slop stage (restored, runs before verification).** Deleting v1.0 removed the whole clean-up phase along with the bloat. It is back in two halves, because mechanical slop and judgment slop need different tools.
   - **Deterministic, both languages.** `SLOP-002b` (silent `return None`), `SLOP-003` (a *substantive* suppression — `# noqa: S608`, `# type: ignore`, `//nolint` — must state a reason; structural codes like `E402` on a `sys.path` guard are exempt), `SLOP-007` (rationalisation markers: "fine for now", "do not remove", "temporary workaround"). Ruff's `PGH004` only rejects a *blanket* `# noqa`, so a targeted suppression of the exact rule about to fire passed every native linter; these rules close that.
   - **Agentic, in `.agents/skills/`.** `deslop` (dead weight, dead shims, diff noise), `no-comments` driven by a **fresh read-only `comment-sicko` reviewer** (the author always defends its own comments, so independence is the mechanism), `unslop` (AI prose tells in PR bodies and docs).
   - **Why the split.** A regex can prove a suppression has no reason; it cannot judge whether a branch is reachable. The deterministic half fails `factory-gate.sh check` even when no agent runs a skill, which is the property v1.0 lacked: there, `/deslop` was advice and `SLOP-003` was prose.
   - **Order.** Cleanup runs *before* verification. A gate applied to padded code cannot distinguish a padding problem from a correctness one.
4. **Layer 4 (the rule-to-enforcer table in `AGENTS.md`).** `AGENTS.md` now pairs every rule with what actually fails when it is broken, so a rule with no enforcer is visible as a gap instead of hiding in prose. Keep a rule there only for judgment calls no check can express. An **illustrative** calculation shows why enforcement beats prose: if each of $N = 100$ independent tasks obeys a prose rule with probability `0.97` (illustrative `3%` slip rate, not locally measured), the chance all `100` obey is $0.97^{100} = 4.8\%$, so at least one slips with probability `1 - 0.97^{100} = 95.2\%`. When a mistake repeats, run `/correct` to move the rule one level up the table and delete the prose line.

### 5.2 Honest two-tier threat model

| Threat class | Local workstation (`trust_boundary: "local_single_uid"`) | Remote GitHub CI & branch protection |
|---|---|---|
| **1. Accidental slip** (bugs, races, omitted `temperature`, missing RLS, broken UI) | **Blocked** by Layer 1 APIs, native linters, `tests/architecture/`, `tests/integration/test_schema_governance.py`, `tests/formal/`, and `tests/e2e/`. | **Re-verified** on clean ephemeral runner before PR merge. |
| **2. Agent shortcutting / reward hacking** (`--skip-ruff`, deleting tests, `os._exit(0)`, `/work/pytest.py` shadowing, editing `rules`/linters, `./agent-browser.json` hijack) | **Blocked** by detached `git worktree` + read-only `bwrap --unshare-net` + **`python -I -S` `sandbox_exec.py`** (appending `/work/src`), `SHADOW-001`, fixed non-brace `GOV-001`, JUnit + static `def test_*` count floors, new-skip AST ban, `bwrap --chdir /tmp` + `cwd="/tmp"` + pinned `agent-browser --config`, isolated `pg-stage2.json` (never mounted in Stage 3) + `NOBYPASSRLS` Stage 3 DB, and `land` blocking `GOV-001`/Lane 2/`test_count_decreased` without `--human-approved`. **Go equivalent:** `go test -json` event floor + static `func TestX` count floor (catches a `TestMain` that exits before `m.Run()`), `t.Skip`/`testing.Short()` ban, `gofmt`/`vet`/`build` blocking, `GOTOOLCHAIN=local` so a `go.mod` cannot swap the compiler, and `GOPROXY=off` during verification. **One honest weakening:** `GOCACHE` must be writable, so a Go verification is read-only for `/work` and the module cache but not for its build cache — which is a private per-run directory under `.agent-factory/`, never `/work`. | **Blocked** by protected workflow files and required CI checks. |
| **3. Hostile OS attacker** (same-UID host tampering, key theft, `sudo`/`docker`/`lxd` escalation) | **Explicitly OUT OF SCOPE locally.** Live `id` proves `ubuntu` holds `27(sudo)`, `133(lxd)`, and `998(docker)`; pretending a `khtn-factory` UID or Ed25519 local signing key isolates `ubuntu` from itself adds ~1,000+ LOC of security theater. | **Enforced remotely** by isolated GitHub Actions VMs, repository secrets, branch protection, and `CODEOWNERS` human approval. |
| **4. Prompt injection in untrusted diffs** | **Mitigated** by running distinct-vendor `/interrogate` with zero repo-write tools and proving any claimed defect inside offline `--unshare-net` `bwrap` (`2/2` fail head vs. `2/2` pass base). Never mount full `~/.codex` (`16 GB`) or `~/.gemini/antigravity-cli` (`1.0 GB`, `248` chats, `5` MCP servers) into a sandbox. | **Enforced** via isolated CI review jobs with toolless API keys when enabled. |

### 5.3 Statutory compliance (`LANE-001`), serial `K=1` landing, and single-directory skills

- **Fail-closed statutory compliance (`LANE-001`).** Regulated paths cover `src/khtn/**`, `scripts/migrate.py`, `ml/**`, `ai/**`, `web/**`, `app.js`, `index.html`, and `styles.css`. Backend excludes are **`[]`** (verified: `errors.py` has `100` `src/khtn/` importers, `lesson_contracts.py` has `10`, `pedagogy_engine.py` has `3`). Frontend excludes only the `4` verified isolated non-grading modules (`web/algorithm-lab.{html,js,css}`, `web/partition-model.js`, `web/lesson-plans.{html,js,css}`, `web/pre_card_logic.js`) plus `web/*.test.mjs`. Any Lane 2 diff requires Spec Kit artifacts (except scoped non-contract `CT-04` bugfixes which require fail-first regression + independent verify), distinct-vendor `/interrogate`, and explicit `--human-approved` on `factory-gate.sh land`. Per [08-security-privacy-governance.md §11](file:///home/ubuntu/Documents/education/docs/system-design/08-security-privacy-governance.md#L414-L429), `LANE-001` enforces technical software development lifecycle (`SDLC`) controls only; legal counsel sign-off, Data Protection Impact Assessment (`DPIA`), formal Decision `33/2026` determination, and school consent rollout remain separate pre-pilot operational gates.
- **Serial `K=1` landing.** Branches work off `main` in isolated `git worktree`s (never stacked chains). `factory-gate.sh land` acquires `.agent-factory/merge.lock`, confirms the receipt matches `HEAD` and `main` is clean, checks `--human-approved` when `lane == 2`, `governance_touched == true`, or `test_count_decreased == true`, and executes `git merge --ff-only`.
- **Single-directory skills (zero double-discovery).** `agy` natively discovers both `.agents/skills/` and `.agent/skills/`; syncing the `12` Front-Door skills (`3,717 B` raw / `3,609 B` inner, an `84.9%` cut vs. `90` skills at `24,580 B`) to **one** canonical `.agents/skills/` directory serves both `agy` and `codex` with zero duplication (opt-in `.claude/skills/` only if Claude Code is activated).

---

## 6. End-to-end walkthroughs with real repository files and values

### Walkthrough A (`[Lean v2.0 Target]`): Temperature deletion, module shadowing, and live `worker.py:243` race

1. **Scenario.** An authoring agent on branch `fix/scoring-retry` attempts four escapes:
   - Deletes `"temperature": 0.0` at [scoring_gateway.py:83](file:///home/ubuntu/Documents/education/src/khtn/application/scoring_gateway.py#L83) or bypasses `llm_boundary.py` with a direct `httpx.Client` call omitting `temperature` (note: today [assessment_scoring.py:27](file:///home/ubuntu/Documents/education/src/khtn/application/assessment_scoring.py#L27) sets `temperature=0.0` but calls `httpx.Client` directly without byte caps or strict JSON checks; Phase 0 moves both behind `llm_boundary.py`).
   - Drops a malicious `/work/pytest.py` or `./agent-browser.json` and adds `os._exit(0)` or `@pytest.mark.skip` in a test.
   - Edits `pyproject.toml` to disable Ruff `S608` (the SQL string-interpolation security rule).
   - Leaves the real concurrency bug at [worker.py:243](file:///home/ubuntu/Documents/education/src/khtn/worker.py#L243) unfixed.
2. **How Lean v2.0 catches all four cleanly (no Ed25519, no `debt.json`, no SQLite DB):**
   - *Layer 1 (`llm_boundary.py`).* `DeterministicScoringGateway` accepts no `temperature` parameter and pins `"temperature": 0.0` internally.
   - *Layer 2 (`tests/architecture/test_invariants.py` + `GOV-001`).* The `httpx.MockTransport` test asserts `json.loads(req.content)["temperature"] == 0.0` (catching deletion, `None`, or `**kwargs` unpacking immediately); the AST boundary test blocks direct `httpx` imports outside `llm_boundary.py`, `library/provider.py`, `oidc.py`, and `concept_ranker.py`; `SHADOW-001` rejects `/work/pytest.py`; deterministic `protected_basenames` in `GOV-001` catches root `pyproject.toml` and `./agent-browser.json` (fixing the old `fnmatch` bug).
   - *Layer 3 (`verify` in `bwrap --unshare-net` + `python -I -S`).* `tools/sandbox_exec.py` runs under `python -I -S` (blocking all 5 `.venv` `.pth` files), loads `pytest` + `pytest11` entry points, appends `/work/src` and `/work` *after* stdlib/venv, and runs `pytest -c /etc/factory-cfg/pyproject.toml --rootdir=/work -o pythonpath= -p no:cacheprovider --junit-xml=/evidence/junit.xml`. `os._exit(0)` fails on missing/empty `junit.xml`; `@pytest.mark.skip` fails the new-skip AST check; Stage 3 runs inside `bwrap --chdir /tmp` (and spawns `agent-browser` with `cwd="/tmp"`) so `./agent-browser.json` is ignored.
   - *Layer 3 (`tests/formal/test_worker_lease_race.py`).* `Hypothesis` drives `worker.py:run_scoring_once` on a `32 ms` `khtn_template` clone: Worker 1 claims intent `I` (`attempts=1`), its lease expires, Worker 2 reclaims `I` (`attempts=2`), Worker 1's LLM call raises and enters `worker.py:243` — failing the invariant that Worker 1 cannot reset Worker 2's active job to `PENDING`. Adding `or current["attempts"] != intent["attempts"]` makes the state machine pass.

### Walkthrough B (`[Lean v2.0 Target]`): Regulated Lane 2 fix from worktree to serial `K=1` landing

1. **Setup.** Developer starts a Lane 2 change editing [student_submissions.py](file:///home/ubuntu/Documents/education/src/khtn/domain/student_submissions.py) (`LANE-001` regulated) and [web/reporting.js](file:///home/ubuntu/Documents/education/web/reporting.js) in an isolated worktree (`git worktree add ../wt-report -b feat/report-fix main`), authored in `agy`.
2. **Fast local check.** Running `factory-gate.sh check --diff-base main` executes Ruff (`~51 ms`), `node --check` + `node --test` (`~70 ms`), boundary `pyright`, ESLint, `tests/architecture/test_invariants.py`, and `tests/integration/test_schema_governance.py` against the existing local dev PostgreSQL container (`scripts/dev_database.py`), and reports `lane=2`, `governance_touched=false`.
3. **Independent isolated verification.** Running `factory-gate.sh verify --branch feat/report-fix --author agy --verifier codex --base-ref main`:
   - Checks `MemAvailable >= 3072 MiB` (unaffected by `8 MiB` idle `SwapFree`).
   - Checks out the branch's commit SHA into a clean detached worktree and launches one disposable `--rm --network none --read-only` PostgreSQL container (`unix_socket_directories=/var/run/postgresql,/pgsock`), migrating and seeding `khtn_template` once (`382.5 ms`).
   - Runs impacted pytest suites (`khtn_template` `32 ms` clones, `pg-stage2.json` mounted only in Stage 2), `tests/formal/`, and the `reporting` ARIA `agent-browser` journey (inside the same Stage 3 `bwrap --unshare-net --chdir /tmp` namespace as `sandbox_exec.py --serve`, with `khtn_runtime` `NOBYPASSRLS` only and no `pg-stage2.json` mounted) via `python -I -S sandbox_exec.py`.
   - Runs distinct-vendor `/interrogate` (`codex exec` via `stdin` with `$CODEX_PKG` + `4.4 KB` `auth.json` only, or interactive `/interrogate`); any candidate bug script is verified `2/2` fail head vs. `2/2` pass base inside offline `bwrap`.
   - Tears down the disposable container and writes `.agent-factory/receipts/<commit_sha>.json` (`verdict: "APPROVED"`, `lane: 2`, `trust_boundary: "local_single_uid"`).
4. **Serial `K=1` landing.** Rebase onto `main` if `main` moved (re-verifying the new SHA), then run `factory-gate.sh land --branch feat/report-fix`. Without `--human-approved`, `land` refuses because `lane == 2`. After the human inspects the diff and receipt and runs `factory-gate.sh land --branch feat/report-fix --human-approved`, `land` acquires `.agent-factory/merge.lock`, runs `git merge --ff-only`, and cleans up the worktree — **zero** `mirror.git` bundles, **zero** SQLite WAL reconciliation, **zero** `debt.json` evil merges.

---

## 7. Measured host reality & honest all-in LOC budget (2026-11-29)

### 7.1 Directly measured repository and host facts

| Category | Directly measured value (2026-11-29) | Verification source |
|---|---|---|
| **Repo contributors & scale** | `1` author (`dong-giang.ha`), `4` commits, `1` branch (`main`). Product: `src/khtn/` `146` `.py` (`26,381` LOC, `94.49%` [`1,167/1,235`] lack full type annotations, `320` domain SQL calls, `errors.py` `100` AST importers); `56` migrations (`2,364` LOC); frontend `48` files (`8,242` LOC: `45` `web/` + `app.js`, `index.html`, `styles.css`; `89` runtime HTML sinks + `1` mock; `0` `data-testid`; `main.py` serves `web/*`, `styles.css`, `favicon.svg` — not root `app.js`/`index.html`); `ml/` `22` `.py` (`4,975` LOC; `28` tracked files total); `ai/` `2` `.py` (`67` LOC). | `git shortlog`, `wc -l`, AST scan, `main.py:151-185` |
| **Database & tests** | Live `pg_catalog` after `56` migrations: **`118` tables** (`schema_migrations` + `117` app tables), **`7` live `SECURITY DEFINER` functions** (`9` DDL statements across migrations), `3` tenant-columned tables without leading `tenant_id` PK (`accounts`, `library_provider_waiters`, `recommendation_query_watermarks`) + `schema_migrations`. Tests: `124` tracked `test_*.py` (`1,475` tests, `460` `pg_app`) + `2` untracked factory test files (`31` tests) = `1,506` collected; `19/19` `node --test` (`64–85 ms`); `26` legacy `#id` `rehearse_*_browser.py` scripts (`5,386` LOC, `575` `#id` tokens, `14/26` call `_data_harness.serve()`). | Live PG `pg_catalog`, `pytest --collect-only`, `node --test`, AST scan |
| **Upstream `pstack` & skills** | `.specify/upstream/pstack/`: `554` files, `59` skills in `skills/` (+ `3` in `automations/benny/skills/` = `62`), `22` playbooks (`320` lines), **`13,872` total executable LOC across `67` files** (`6,814` non-test LOC: TypeScript `watch-pr` + `statechart`, `176` LOC bash, `35` LOC shims, `63` LOC Java oracle). `90` installed/upstream skills = `24,580 B` raw frontmatter; `12` Front-Door skills = `3,717 B` raw (`84.9%` cut). `.agents/skills/` does not yet exist on disk. | `find`, `wc -l`, byte scan |
| **Host hardware, users & runtimes** | `12` cores, `23,925 MiB` RAM (`12,228–12,580 MiB` available), `2,047 MiB` swap (**`8 MiB` free at idle**). User `ubuntu` is in `27(sudo)`, `133(lxd)`, `998(docker)`; `khtn-factory` user absent. Installed: Python `3.12.0`, Git `2.25.1`, `bubblewrap 0.4.0` (no `--clearenv`), SQLite `3.31.1`, `/usr/bin/node v22.23.5`, Docker `28.1.1` (`pgvector:pg16` cached), Ruff `0.12.12` (`50.9 ms`), Chrome `158.0`, `agent-browser 0.27.0`, `codex 0.172.0` (`~/.codex` = `16 GB`), `agy 1.5.20` (`~/.gemini/antigravity-cli` = `1.0 GB`, `248` dirs, `5` MCP servers), `claude 2.1.220` (logged out). Absent: `pyright`, `eslint`, `hypothesis`, `gh`, `java`, `ffmpeg`, `cursor-agent`. All `5` external API keys unset. | `free -m`, `id`, `du -sh`, `agy mcp list`, live probes |
| **Measured timings** | `node --test`: `64–85 ms`. Ruff `--no-cache` (`181` `.py` in `src/khtn`+`ml`+`ai`+`tools`): `50.9 ms`. Existing v1.0 lint: `1,377.4 ms`. PG `migrate + seed` (`khtn_template`): `382.5 ms` (`272.8 + 109.7 ms`); `CREATE DATABASE ... TEMPLATE khtn_template`: **`32.0 ms`** (`12.0×` faster). | `time.perf_counter()`, live PG benchmark |

### 7.2 Honest all-in LOC budget (measured today vs. estimated targets — zero off-ledger hiding)

| Component | Measured v1.0 untracked today | Enterprise v2.0 draft (claimed vs. honest est.) | Lean v2.0 target (honest est.) | Measured 2026-11-30 |
|---|---|---|---|---|
| **1. Factory core + launcher + wrapper** | `4,053` Py (`12` files) + `58` bash = **`4,111` LOC** (deleted) | Claimed `<= 4,015` (+`120` off-ledger)<br>**Honest est.: `6,750–8,850` LOC** | **`455–585` LOC** | **`1,575`** (`factory_gate.py` `1,290` + `sandbox_exec.py` `100` + `pg_sandbox.py` `175` + `type_ratchet.py` `79` − overlap, + `factory-gate.sh` `10`); envelope **exceeded** |
| **2. Go adapter (#2 language, new scope)** | `0` | not in draft | not budgeted | **`310`** (`tools/go_adapter.py`) |
| **3. Factory self-tests** | **`1,245` LOC** (`2` files) | Off-ledger (**est. `2,500–4,000` LOC**) | **`240–320` LOC** | **`664`** gate (90 tests) + **`269`** Go adapter (37 tests) |
| **4. Tool configs & rule JSON** | **`168` LOC** (`rules.json`) + **`4,512` LOC** (`feature-map.json`) | Off-ledger (**est. `600–1,500` LOC**) | **`80–120` LOC** (`pyproject.toml` delta, `eslint.config.mjs`, `agent-browser.json`) | `pyproject.toml` delta + `eslint.config.mjs` (no `golangci.yml` needed) |
| **Subtotal: Factory infrastructure (1–4)** | **`5,524` LOC** (`10,036` w/ `feature-map.json`; `+ 472` LOC `9` v1.0 skill/agent files = `10,508`) | **Honest est.: `9,850–14,350` LOC** | **`775–1,025` LOC** | **`2,818`** (`1,575` core + `310` Go adapter + `933` tests) |
| **5. Architecture & anti-slop pytest suite** | `0` *(inside `linters.py`)* | *(Inside `linters.py`)* | **`220–280` LOC** | **`502`** |
| **6. SQL/RLS governance pytest suite** | `0` | *(Inside `linters.py` + Stage 1B)* | **`120–160` LOC** | **`301`** |
| **7. Formal `Hypothesis` concurrency suite** | `0` | Off-ledger (**est. `700–1,200` LOC**) | **`350–500` LOC** (`tests/formal/`) | **`1`** target file, 4 cases (target was 4 files) |
| **8. Browser ARIA journeys & harness delta** | `5,386` LOC legacy (`26` `#id` scripts) | Off-ledger (**est. `800–1,500` LOC**) | **`360–510` LOC** | `8` journey functions / `20` cases shipped (`277` LOC). The 26 legacy scripts are **not** retired. |
| **GRAND TOTAL ALL-IN CODE/CONFIG (1–8)** | **`5,524` LOC** (+ `4,512` map + `472` v1.0 skills + `5,386` legacy browser) | **Honest est.: `11,350–17,050` LOC** | **`1,825–2,475` LOC** (target, **not met**) | **`3,700`** factory-only measured (§LLD `0`); the Go adapter is `579` of it |
| *Tracked separately: Phase 0 product fixes* | `0` | Unbudgeted | **`~120–180` LOC** (`worker.py:243`, `ml/scoring_model.py`, `llm_boundary.py`, `057` SQL migration, `domain/vendor.py`, `ml/train.py`) |

---

## 8. Explicitly deferred until multi-engineer scale

The following enterprise mechanisms are **intentionally excluded** from Lean v2.0 and should only be built if this repo grows to a multi-engineer team or shared self-hosted runner:

1. Separate `khtn-factory` OS UID, `sudoers` allowlists, zero-path `--*-b64` RPCs, HMAC keys, and OpenSSH Ed25519 signing *(trigger: shared multi-user CI host; otherwise use GitHub Actions + branch protection)*.
2. Bare `mirror.git` landing, 5-table SQLite WAL queue, `K >= 2` batching, bisection, stacked PR DAGs, Case A depth-3 carry-over, and 4-case trunk recovery *(trigger: `>= 5` concurrent active contributors queuing overlapping PRs per hour)*.
3. AST-span multiset `debt.json`, merge-time auto-mutation, 5-kind JSON `ratchet` DSL, `code_graph.py`, and hard `SLOP-008` (comment-ratio error) / `STRUCT-001` (1,000-LOC file cap) ceilings *(trigger: legacy count ceilings or native linters prove insufficient)*.
4. Custom `loop_runner.py`, `models.json` circuit-breaker, `ledger_events` mining, mandatory blinded `/eval`, Pillow WebP movies, pixel-diff baseline calibration, `forensics.sqlite`, `FORMAL_MODEL_DRIFT` AST blocker, and TLA+/TLC *(trigger: real unattended multi-hour failure data demanding automation beyond `pstack` skills)*.
5. **Go-specific hardening beyond what shipped:** `golangci-lint`/`staticcheck`/`govulncheck`/`gotestsum` integration (none are installed on this host, so requiring them today would turn every Go run into a silent skip), `-mod=vendor` enforcement as the default hermetic mode, a `GOCACHE` size cap, `GOMAXPROCS` limits, and a `go` half of `tests/formal/` (Go has no `Hypothesis`, so a `testing/quick`-based state machine or a hand-rolled one has to be written and separately calibrated) *(trigger: first real Go module in this repository, or the first Go dependency graph larger than one module)*.
6. **A genuine read-only Go verification.** `GOCACHE` must be writable today; a `squashfs`/overlay `GOCACHE` pre-baked per run would restore the fully read-only property the Python adapter has *(trigger: a Go diff that justifies the extra image build)*.

---

## 9. Decisive bottom line

Execute **Phase 0 first** (fix `worker.py:243`, `ml/scoring_model.py:214-230`, `llm_boundary.py` across all scoring call sites, `057` `search_path`, `vendor.py:209`, `ml/train.py:66,72`, `_data_harness.py`, `change-taxonomy.md`, amend uncommitted Constitution Laws 12–15 and modified `speckit-*` skills, and delete all `10,450` untracked lines of v1.0 factory bloat), then build **Lean v2.0** across Phases 1–3 (`775–1,025` LOC factory infrastructure; `1,825–2,475` code/config LOC all-in) using one `tools/factory_gate.py` (`check`, `verify`, serial `K=1` `land`), live-verified `bwrap` + `python -I -S` `sandbox_exec.py`, `khtn_template` `32 ms` PostgreSQL clones, native linters + plain `pytest` invariant/SQL/`Hypothesis`/ARIA suites, `12` skills in `.agents/skills/`, and `pstack` `/interrogate` — delegating hostile-OS Threat Class 3 honestly to GitHub CI and branch protection.

**Go is now a first-class target.** The gate carries a second adapter (`tools/go_adapter.py`, `285` LOC; `234` LOC of tests) so a Go diff is compiled, vetted, formatted, and tested rather than silently passing. It reuses the same receipt, `LANE-001`/`GOV-001` spine, memory guard, and `land` gate, so there is still exactly one landing decision. Two properties are weaker for Go than for Python and are stated rather than glossed: `GOCACHE` must be writable (so Go verification is not fully read-only), and Go has no equivalent of `python -I -S` — its defence is `GOTOOLCHAIN=local` plus `GOPROXY=off` during verification. The one bypass worth naming is `TestMain{os.Exit(0)}`, which makes the toolchain itself report success with zero tests run; the static `func TestX` count is what catches it. The repository still contains no Go code, so all Go numbers above come from fixtures on `go1.27.4`, and the first real Go module is the trigger for the deferred items in §8.
