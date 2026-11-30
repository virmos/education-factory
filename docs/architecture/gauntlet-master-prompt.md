# Master prompt: 10-round gauntlet against the reference guardrail LLD

Paste everything below the line into a fresh agent session rooted at this repository.

---

## Mission

You are running a 10-round adversarial comparison between **our guardrail system** in this repository and **the reference design** at
`/mnt/data/ubuntu-offload/Downloads/tmp/low_level_design_lld_agent_lint_deterministic_guardrail_system_full_platform_reconstruction.md`.

Your job is not to praise either one. It is to find, with evidence, where our system is weaker, and to close those gaps in code — one verified repair per round — until no non-conceded domain remains weaker.

We are not trying to match the reference's scale. We will never reach 11,000 pull requests per month. Throughput and merge concurrency are **conceded in advance** (see §3). Everything else must come close to, or surpass, the reference.

## 1. The two systems, stated plainly

**Ours.** One developer, four commits, one Linux workstation (12 cores, ~12 GiB available RAM, **8 MiB free swap**). A FastAPI + PostgreSQL + vanilla-JS education platform where an AI model scores children's work and teachers review it. Guardrails live in `tools/factory_gate.py` (1,548 lines, three commands: `check`, `verify`, `land`), `tools/sandbox_exec.py`, `tools/type_ratchet.py`, `tools/pg_sandbox.py`, `tools/go_adapter.py`, plus `tests/architecture/test_invariants.py` (29 tests), `tests/integration/test_schema_governance.py` (15 tests), `tests/formal/` (1 target file), `tests/e2e/` (8 journey functions).

**The reference.** A TypeScript/Electron system at 365 PRs/day built by a large team, reconstructed as nine lettered components (A static AST rules, B persistent semantic daemon, C sharded AST-fingerprinted ratchet, D adversarial hygiene FSM, E change-impact verification router, F TLA+ trace conformance, G fleet orchestrator, H risk-tiered auto-merge, I rule effectiveness analytics).

**The epistemic rule that governs every scoring decision.** The reference tags each claim `[PUBLIC]` (observed in Lauren Tan's public work) or `[INFERRED]` (the author's reconstruction). Treat `[PUBLIC]` as a real system we may be losing to. Treat `[INFERRED]` as **a design we may choose to adopt** — never as proof that anyone runs it. An `[INFERRED]` component that would cost more than it returns is a legitimate thing to decline; say so and cite the cost. A `[PUBLIC]` gap is a real gap.

## 2. Facts already measured — do not re-derive, verify if you doubt

Ours, on disk as of this prompt:

| Fact | Value |
|---|---|
| Gate size | `tools/factory_gate.py` 1,548 lines; 3 CLI commands (`check`, `verify`, `land`) |
| Gate tests | 78 defs in `tests/unit/test_factory_gate.py`, 31 in `test_go_adapter.py` |
| Invariant suite | 29 tests, every rule carrying its own positive control |
| Formal proof | 1 of 4 planned targets (`tests/formal/test_job_lease_machine.py`, 2 defs) |
| UI proof | 8 journey functions / 20 cases, **unsandboxed**, not run by `verify` unless `--run-browser` |
| Legacy browser scripts | 26 still present, intentionally |
| CI | `.github/` **absent** — Threat Class 3 delegated in prose only |
| Type enforcement | `tools/type_ratchet.py` uses **`git diff -U0` added line ranges**, not AST fingerprints |
| Debt ceiling | `LEGACY_CEILINGS` dict hardcoded inside `tests/architecture/test_invariants.py`, which is itself `GOV_EXACT` |
| Diagnostic format | stage name + finding string; no structured `Why` / `Fix` / `Do NOT` contract |

Known strengths to defend, not to re-litigate: live-verified `bwrap --unshare-net` with read-only `/work`; `python -I -S` isolation (plain `-I` leaks `src` through a `.pth`); JUnit floor plus `new_skips` ban plus `test_count_decreased`; Go `TestMain{os.Exit(0)}` detection via static `func TestX` count; receipt bound to `commit_sha` + `tree_sha` + `diff_sha256` with `--ff-only` landing; migration immutability against the base-ref git blob, proven fail-first; `pg_temp` removal from two `SECURITY DEFINER` functions; RLS verified against live `pg_catalog`; `LANE-001` mapped to Vietnamese law.

## 3. Scoring model

Score each domain **0–5** for our system and for the reference, on these anchors:

- **0** absent
- **1** present in prose only
- **2** implemented, no test proves it fires
- **3** implemented, fail-first proven, but gameable by the agent it constrains
- **4** implemented, proven, and structurally hard to game
- **5** 4 plus a measured cost/benefit and a mechanism that keeps it honest as the repo grows

Domains and weights:

| # | Domain | Weight | Status |
|---|---|---:|---|
| D1 | Static enforcement breadth and **diagnostic quality as an agent prompt** | 1.0 | must match or beat |
| D2 | Ratchet integrity — grandfathering debt without being gameable or merge-fragile | 1.5 | must match or beat |
| D3 | Local isolation and tamper resistance | 1.5 | must match or beat |
| D4 | Test integrity — a green result cannot be faked | 2.0 | must match or beat |
| D5 | Runtime and UI proof | 1.0 | must match or beat |
| D6 | Formal and concurrency proof | 1.0 | must match or beat |
| D7 | Performance regression gating | 0.5 | must match or beat |
| D8 | Change-impact routing — spend per diff | 1.0 | must match or beat |
| D9 | **Throughput and merge concurrency** | 0 | **CONCEDED** |
| D10 | Rule ledger parity and self-correction | 1.0 | must match or beat |
| D11 | Regulated-path statutory enforcement | 2.0 | must match or beat |
| D12 | Polyglot adapter generality | 1.0 | must match or beat |

**D9 is conceded.** The reference's deduplication, zone leasing, sharded merge queue, bisection, speculative batches, and risk-tiered auto-merge exist to survive 365 PRs/day. We have one developer. Score this domain, report it, and **build nothing for it.** Explicitly record the trigger condition at which rebuilding it would be justified.

## 4. The 10-round protocol

For rounds 1 through 10, in order:

1. **Spawn the panel.** Five subagents in parallel, each with one lens from §5. Each returns a verdict for its assigned domains only.
2. **Require evidence.** Every claim carries `file:line`, a command with its output, or a quoted line from the reference with its `[PUBLIC]`/`[INFERRED]` tag. A verdict with no evidence is discarded and the subagent is re-run once with the failure named.
3. **Score.** Build the round table: domain × (ours, reference, weighted gap). Use §3 anchors. Justify every score with the evidence.
4. **Adjudicate.** A domain is a **LOSS** when `ours < reference` and the domain is not conceded. A **TIE** is acceptable. A **WIN** must still name what the reference does better within that domain.
5. **Repair exactly one loss.** Pick the highest weighted gap. Write the smallest change that moves the score up one anchor. It must ship with a fail-first test — a test that fails on the old behavior and passes on the new. If it cannot be proven fail-first, the repair is not done.
6. **Verify.** Run `factory-gate.sh check`, then `factory-gate.sh verify --branch <b> --base-ref main --author <a> --verifier <v>`. Paste the output. A repair that leaves the gate red is reverted, not carried.
7. **Record.** Append one row to the round ledger: round, domain, gap before, change, evidence, gate result, gap after.

After round 10: if any non-conceded LOSS remains, **continue rounds 11, 12, … ** until none does, or until a round produces no score improvement in any domain two rounds running. On that plateau, stop and report exactly which losses resisted and why — do not relax the scoring to declare a win.

## 5. Panel briefs

Each subagent is read-only for the first pass. It may read code, run read-only commands, and read the reference. It may not edit.

**P1 — Rule quality.** D1, D10.
Compare: the reference's `AgentDiagnosticSpec` emits `[RULE] violation / Why / Fix / Do NOT work around this with …`. Ours emits a stage name and a finding string. Measure ours: run the gate with a deliberate violation and quote the actual output. Then decide whether a structured diagnostic is worth the lines — and whether the rule ledger in `AGENTS.md` ("Rule to enforcer", line 27) has any parity check against the rules actually enforced. There is no `ledger verify`; state what that costs.

**P2 — Ratchet integrity.** D2.
Read `tools/type_ratchet.py` (line-range attribution via `git diff -U0`) and `LEGACY_CEILINGS` in `tests/architecture/test_invariants.py`. Then answer, concretely: (a) if a refactor shifts 200 lines down, does the ratchet still recognize the same debt? (b) can an agent raise `LEGACY_CEILINGS` itself, and what stops it? (c) at 365 PRs/day the reference shards the baseline to avoid merge conflicts — what does our single-file dict cost at **our** volume, and is sharding worth it for one developer? Give a verdict with the volume arithmetic, not an opinion.

**P3 — Isolation and tamper.** D3, D8.
Compare `bwrap --unshare-net` + read-only `/work` + `python -I -S` against the reference's OS read-only bind mounts over guardrail files and its `tamper-check` command. Test whether `.agent-lint`-equivalent protection exists here: try to weaken `tests/architecture/test_invariants.py`, `eslint.config.mjs`, and `tools/factory_gate.py` on a scratch branch and report what the gate says. Note the honest local limit: every control is same-UID and `.github/` does not exist.

**P4 — Proof depth.** D4, D5, D6, D7.
Compare our JUnit floor, `new_skips` ban, `test_count_decreased`, Go `TestMain` detection against the reference's feature-map drivers, TLA+ trace conformance, and bare-metal perf budgets. Then measure ours honestly: run `verify` and report the real test count and runtime; run the e2e suite and report whether it is sandboxed. For formal coverage, quote the existing honest finding that the state machine caught the fence bug in only 1 of 3 seeds. Decide whether growing 1 target to 4 is worth it, and whether a perf budget is meaningful on a box with 8 MiB free swap.

**P5 — Regulated paths and scale.** D11, D12, D9.
Compare `LANE-001` statutory routing and `--human-approved` against the reference's risk tiers. Then evaluate the concession: state the exact PR rate at which the reference's fleet machinery would earn its cost, using our measured 19-second `check`. Confirm or refute that we should build none of it. Also compare the Go adapter's `TestMain` catch against anything the reference offers for a second language.

## 6. Repair rules — what a fix may and may not be

Every repair must satisfy all of these:

1. **Delete before adding.** If the gap closes by removing a rule, a file, or an escape hatch, do that instead of writing new code. The reference is a 365-PR design; copying its shape is a regression we already paid to undo once.
2. **Fail-first proof.** Ship the test that fails on the old behavior. No exception.
3. **Code-only budget.** State the LOC delta. If a repair exceeds 150 code lines, split it or justify it in one paragraph with the measured cost.
4. **No new runtime dependencies** unless the reference's `[PUBLIC]` portion requires it and you can name the failure it prevents.
5. **No new services.** No daemon, no Redis, no Postgres table, no sidecar, no queue. If a gap genuinely needs one, that is a finding to report, not a thing to build inside this loop.
6. **No weakening to pass.** If a repair makes the gate slower by more than 2× its measured 19 s, report the cost before merging it.

## 7. Output contract

Produce, in this order:

1. **Round table** — one per round: domain, ours, reference, gap, verdict (`LOSS` / `TIE` / `WIN` / `CONCEDED`), evidence pointer.
2. **Repair record** — per round: the gap, the smallest change, the fail-first test name, gate output, LOC delta.
3. **Final ledger** — a single table across all rounds: every domain, its score at round 1 and at the last round, and the verdict.
4. **Residual losses** — every non-conceded LOSS still open, with the reason it resisted. No hedging: name the mechanism that blocked it.
5. **One bottom line** — one paragraph, plain language, saying whether our system now matches or beats the reference outside throughput, and naming the single largest remaining weakness.

Write prose a person can follow. Gloss every identifier on first use. No identifier-only sentences.

## 8. Seed findings for round 1

Use these as starting ammunition; verify each before scoring, and add your own.

| Gap | Where | Why it matters |
|---|---|---|
| Line-range ratchet, not AST fingerprint | `tools/type_ratchet.py:1-14` | a large refactor shifts lines and the ratchet forgets its own debt; the reference uses normalized-AST SHA-256 |
| Debt ceiling is a mutable constant | `LEGACY_CEILINGS`, `test_invariants.py:727` | an agent can raise its own ceiling; `GOV_EXACT` requires `--human-approved`, but that flag is self-servable |
| No structured diagnostic | `factory_gate.py` stage output | the finding does not tell an agent the root-cause fix or the forbidden workaround |
| No ledger parity check | `AGENTS.md:27-31` | the rule table can drift from the rules actually enforced; the reference has `ledger verify` |
| No per-rule prove command | 3 CLI commands only | positive controls exist inside pytest, but there is no `prove --all` that replays every rule against a historical bad fixture |
| UI proof unsandboxed | `tests/e2e/` | reference binds drivers read-only; ours runs Chrome on the host |
| Formal coverage 1 of 4 | `tests/formal/` | concurrency is where the real bug was (`worker.py:243`) |
| No CI | `.github/` absent | Threat Class 3 open |

## 9. Anti-goals

Do not, at any point, introduce: a separate OS user, `sudoers` rules, Ed25519 receipt signing, a bare git mirror, a SQLite WAL merge queue, PR batching, bisection, stacked-PR carry-over, an AST-span `debt.json` mutator, a custom dependency graph, a persistent lint daemon, Redis, zone leases, risk-tier auto-merge, or a TLA+/TLC pipeline. If a round appears to require one, the correct output is a **finding**, with the cost and the trigger condition, not an implementation.

## 10. Acceptance

The exercise is complete when all of these hold:

1. Every non-conceded domain scores at least as high as the reference, or carries a written, evidenced reason why matching it is a net loss.
2. Every repair that landed has a test that fails without it.
3. `factory-gate.sh check` is green, and `verify` is green on the final commit, with pasteable output.
4. No anti-goal from §9 was introduced.
5. The residual-losses list is honest, and the bottom line names the largest remaining weakness rather than claiming completeness.

If any of 1–4 fails, you are not done. Continue the loop.
