---
name: benchmark-checklist
description: Vet a performance or size claim before reporting it. Use for /benchmark-checklist, "is this actually faster", or before putting a number in a PR body.
disable-model-invocation: true
---

# Benchmark checklist

Answer each question with evidence from a run, not a guess about the code.

First write the claim you intend to ship, in one sentence, with its unit and condition. The questions test that sentence.

## The seven questions

1. **Why not double?** Name the limiter. Profile in a run you do not report, because profilers slow the work down. Watch the load generator too: if it saturates first, you measured the loader.
2. **Was it tuned?** Both sides run as production does: release flags, batching and transaction settings, connection pools, cache temperature, same versions and data. If one side runs on defaults you compared configurations, not implementations, and you cannot pick a winner from that run.
3. **Did it break limits?** Do the arithmetic. Removing a piece that takes 10% of a run can make the run at most about 11% faster. A result past that bound measured something else: a cache, a no-op, or a bug.
4. **Did it error?** Count failures and non-success responses, and check the output is correct rather than merely present. Rejections are fast; timeouts and retries are slow.
5. **Does it reproduce?** Run each side at least 5 times, alternating. Report the median and the range. A gap smaller than the run-to-run variation is no measurable difference.
6. **Does it matter?** Measure the end-to-end path a user waits on, next to any micro result. A helper that is 1% of a request can make the request at most 1% faster.
7. **Did it even happen?** Confirm the work ran inside the timed region: the request reached the server, the rows were written, the bytes were read, and the code used the result. Lazy code that nobody iterates is not a measurement.

## Report contract

Lead with the verdict: faster, slower, no measurable difference, or inconclusive.

Give the number with its unit, the run count, the range, and the limiter. For example: `p50 41 ms -> 33 ms, median of 7 runs per side, range 32-35 ms after, bound by JSON parsing on one core`.

Force `inconclusive` when you claim a difference but cannot name the limiter, when a side ran untuned, or when you could not check questions 4 and 7.

Keep a PR body to one primary number.

## Why this exists here

The factory's own LOC and timing tables drifted three times because numbers were reported from a single run without a limiter. Every number in `docs/architecture/agent-factory-lld.md` states whether it is measured or authored for the same reason.
