"""Own app, database and export worker for the existing reporting browser contract."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from scripts.rehearse_handoff_isolated import _config, _dsn, isolated_runtime
from scripts.rehearse_reporting_browser import rehearse
from scripts.seed_mvc import fixture_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    out = args.evidence_dir
    out.mkdir(parents=True, exist_ok=True)
    config = _config()
    with isolated_runtime(config, import_results=True) as (origin, database):
        env = {
            **os.environ,
            "KHTN_MODE": "synthetic",
            "KHTN_DATABASE_URL": _dsn(config, database, "khtn_runtime"),
            "KHTN_IDENTITY_DATABASE_URL": _dsn(config, database, "khtn_identity"),
            "KHTN_PUBLIC_ORIGIN": origin,
        }
        with (out / "worker.log").open("w") as log:
            p = subprocess.Popen(
                [sys.executable, "-m", "khtn.worker", "--tenant", str(fixture_id("school-demo"))],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                result = rehearse(origin, out)
            finally:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
    result["isolated_runtime"] = {"database_dropped": True, "owned_export_worker": True}
    (out / "isolation.json").write_text(json.dumps(result["isolated_runtime"], indent=2) + "\n")
    print(json.dumps({"pass": result["pass"], "checks": result["checks"]}, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
