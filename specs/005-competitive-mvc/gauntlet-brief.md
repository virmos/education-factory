# Feature 005 gauntlet brief (read before implementing any obligation)

Repo: `/home/ubuntu/Documents/education`. Python: `.venv/bin/python`, tests `.venv/bin/pytest`, lint `.venv/bin/ruff`.

## Your deliverable for one obligation CMxx

1. `tests/integration/_competitive_cm{xx}.py` exposing `CASES: dict[str, Callable[[], None]]`.
   - Keys are exactly the child suffixes (the part after `CMxx.`) listed in
     `specs/005-competitive-mvc/obligations.json` (`required_children`) and
     `specs/005-competitive-mvc/scenario-variants.json` (`variants[].id`).
   - Each value is a zero-argument function that raises `AssertionError` on failure.
   - Each function is fail-first: assert the wrong behavior is rejected with the exact
     reason AND assert the nearest control passes. Use the obligation's `oracle`,
     `wrong_behavior` and `nearest_control` fields and each child's `oracle`/
     `nearest_control` in `scenario-variants.json`.
2. The implementation in the obligation's `implementation_path`, making the smallest
   correct change that satisfies the children. Existing behavior is authoritative; do
   not rewrite working code. If the path does not exist, create it minimally.

`tests/integration/test_competitive_mvc.py` auto-discovers `_competitive_cm*.py`. Do
NOT edit it, `obligations.json`, `scenario-variants.json`,
`contracts/interfaces.md` or `contracts/ai-claim.schema.json` (their hashes bind
receipts). Do not edit files owned by another obligation unless the brief assigns them
to you.

## Hard rules

- No comments of any kind in code. Descriptive names only. `ruff check` must pass on
  files you create or change.
- Never fabricate human, teacher, learner, school, vendor, legal, security or
  competitor evidence. All claims are `LOCAL_SYNTHETIC`; `authentic_qualified`,
  `serving_authorized` and `superiority_claim` stay false.
- Do not weaken thresholds after seeing results. Missing prerequisites produce a clear
  rejection, not a silent pass.
- Deterministic tests only. If a test needs PostgreSQL use the `pg_app` fixture and
  `login` helper from `tests/integration/conftest.py`; do not use real/live data.
- Prefer testing the real named module/function. Do not write tautological tests that
  only assert a constant defined in the test.
- Keep every file under ~400 lines.

## Verify before reporting

Other agents are editing sibling case modules concurrently, so the shared test file can
momentarily fail to collect. Verify your cases by importing your module directly:

```
cd /home/ubuntu/Documents/education && .venv/bin/python -c "import importlib.util,pathlib; p=pathlib.Path('tests/integration/_competitive_cmXX.py'); s=importlib.util.spec_from_file_location('cm',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); [m.CASES[k]() for k in sorted(m.CASES)]; print('CASES OK', sorted(m.CASES))"
cd /home/ubuntu/Documents/education && .venv/bin/ruff check <files you changed>
```

Do NOT run pytest on `tests/integration/test_competitive_mvc.py`; the coordinator runs it
after all writers stop.

Report: obligation id, child suffixes, files written/changed, exact verification output,
ruff output, and any limitation. If a child cannot be satisfied without an external
input that does not exist, keep the test asserting the rejection path and say so
explicitly; never fake a pass.
