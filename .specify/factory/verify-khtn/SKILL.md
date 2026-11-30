# Verify: KHTN product changes

Use when a diff touches `src/khtn/`, `ml/`, `ai/`, `web/`, `app.js`, `index.html`, or `styles.css` and you need behavioural proof, not only static checks.

## What "verified" means here

`factory-gate.sh check` proves a diff is statically clean and its unit/integration/schema/formal suites pass. It does not prove the changed behaviour is what a user sees. Verification means all four:

1. The branch's own test fails before the change and passes after it.
2. The gate ran every suite in an isolated sandbox, not on the host.
3. The receipt records the exact `commit_sha`, `tree_sha`, `diff_sha256`, `base_sha`, and which adapters ran.
4. A consumer outside the changed module observed the new behaviour.

## Launch

```bash
.specify/scripts/bash/factory-gate.sh verify \
  --branch <branch> --author <you> --verifier <other-vendor> --base-ref main
```

`--verifier` must differ from `--author`; the gate refuses `SELF_APPROVAL`. Add `--isolated-db` to run against a disposable PostgreSQL instead of the dev cluster, `--repro-script <path>` for a differential reproduction, and `--run-browser` for the ARIA journeys.

## Doctor: what the run must have proved

Read `.agent-factory/receipts/<commit_sha>.json`, not just the exit code. It must show:

- `verdict: "APPROVED"`.
- `stages.pytest.isolation.sandbox == "bwrap"` with `worktree: "read-only"`. `sandbox: "none"` means bwrap was missing and the run was not isolated; a green result there is unproven.
- `stages.pytest.junit.tests > 0`, `failures == 0`, `errors == 0`.
- `static_failures: []`.
- `new_skips: []`.
- `languages` covers what the diff touched, and `interrogate_repros_verified` is non-zero if you claimed a reproduced defect.
- `lane: 2` means regulated paths; `land` will require `--human-approved`.

## Drive the real flow

The ARIA journeys in `tests/e2e/test_browser_journeys.py` check structure: a page renders, has a title, a page-naming heading, and is reachable. They do **not** exercise a write path. For a change that mutates state, drive it yourself against the running server:

1. Start the app on a synthetic database (`scripts/dev_database.py`, then `scripts/seed_mvc.py`).
2. Perform the changed write through the UI or the API, not by calling the domain function.
3. Read the result back from a second request and from the database.
4. Repeat for every entry point the change adds: single create, file/bulk import, update, and delete all count separately.

## Evidence

Attach the receipt path, the command output that shows the behaviour, and the failing-before/passing-after pair. A screenshot or a captured response beats a description.

## Cleanup

Stop the server, drop any temporary database, and confirm no `.agent-factory/worktrees/` directory is left behind (`factory-gate.sh land --cleanup-worktree` prunes them).

## Maintenance

When this skill drifts from the code, fix the step that changed, not the surrounding prose. The specific things that go stale first are the receipt field names, the suite list, and the journey inventory.

## What this does not cover

Browser journeys run unsandboxed today; their Stage-3 bwrap profile is design-only. Treat a browser result as a structural check unless you also drove the flow by hand.
