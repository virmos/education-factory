# Verify: formal concurrency targets

Use when a diff changes lease handling, job claiming, projection running, or result computation: anywhere two workers can touch the same row.

## Status: partially implemented

`hypothesis 6.140.3` is installed and `tests/formal/` exists with one target. Three of the four planned targets are not written.

| Target | Function | State |
|---|---|---|
| Job lease | `src/khtn/persistence/jobs.py` claim/cancel/fence/finish | **implemented** (`test_job_lease_machine.py`) |
| Scoring worker | `src/khtn/worker.py` `run_scoring_once` lease expiry and retry fencing | not written |
| Projection | `src/khtn/domain/evidence_events.py` `run_projection_once` | not written |
| Results | `src/khtn/domain/results.py` `correct` | not written |

## The rule a state machine must satisfy

A property test that sometimes passes on broken code is worse than no test, because it reads as proof. Every target must be shipped with a sabotage check: disable the guard, run the machine, and confirm it fails. If it does not fail, the machine is not testing that guard.

Measured on the existing target: with `fence` sabotage-disabled, the state machine caught it in only `1 of 3` seeds, and with `derandomize=True` it missed it entirely because a fixed seed never took the reclaim branch. The deterministic `test_fencing_is_monotonic` property caught the same sabotage `5 / 5` runs. Prefer a deterministic property when it can express the invariant.

## Steps

1. Write the race as a real state machine over the production function, not a reimplementation. A hand-written claim can pass while the real one is broken.
2. Use two database connections so `FOR UPDATE` / `SKIP LOCKED` contention actually runs.
3. Set `derandomize=True` and `deadline=None`; never use function-scoped `pg_app` inside a machine, because `FailedHealthCheck` plus per-example migration turns a fast suite into minutes.
4. Clone `khtn_template` once per machine and `TRUNCATE` the mutable tables in teardown.
5. Prove fail-first with the sabotage check before calling it done.

## Maintenance

When the production function's signature or guard changes, the machine compiles but stops testing the guard. Re-run the sabotage check after any change to the target function: a machine that still passes with the guard removed is now a no-op.

## What this does not cover

A pass covers the modelled property, not the whole system. Go has no `Hypothesis`, so a Go formal target needs `testing/quick` or a hand-rolled machine and its own calibration.
