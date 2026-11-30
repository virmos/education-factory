"""Exercise the experimental ranker HTTP boundary over a frozen stress file.

This is a local contract check, not production acceptance.  It deliberately
does not write observation text or labels to its result; the stress file and
checkpoint hashes bind the run separately.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

from khtn.ai.relevance_model import checkpoint_hash
from ml.serve import app_for


def _read_rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or len({row.get("id") for row in rows}) != len(rows):
        raise ValueError("Stress file must contain distinct nonempty rows")
    return rows


def run(checkpoint: Path, data: Path, output: Path) -> dict:
    rows = _read_rows(data)
    manifest = json.loads((checkpoint / "manifest.json").read_text(encoding="utf-8"))
    actual, _ = checkpoint_hash(checkpoint)
    token = "s" * 32
    app = app_for(checkpoint, token, experimental=True)
    headers = {"Authorization": "Bearer " + token}
    blocked = 0
    in_scope = 0
    status_counts: dict[str, int] = {}
    with TestClient(app, base_url="http://ranker.test") as client:
        for row in rows:
            response = client.post(
                "/rank",
                headers=headers,
                json={"text": row["text"], "content_id": manifest["content_id"]},
            )
            if response.status_code != 200:
                raise ValueError(f"ranker returned {response.status_code} for stress row")
            body = response.json()
            if set(body) != {"mode", "model_version", "checkpoint_sha256", "content_id", "catalog_id", "catalog_sha256", "scores", "threshold"}:
                raise ValueError("ranker response schema changed")
            if body["checkpoint_sha256"] != actual or body["content_id"] != manifest["content_id"]:
                raise ValueError("ranker response binding changed")
            is_oos = not any(row.get("labels", {}).values())
            if is_oos:
                if body["threshold"] != 1.0 or any(body["scores"].values()):
                    raise ValueError("OOS stress row emitted a nonzero suggestion")
                blocked += 1
            else:
                in_scope += 1
            # The API does not expose the scope decision in its response.  The
            # zero-vector invariant is the externally visible contract.
            status_counts["oos" if is_oos else "candidate_or_supported"] = status_counts.get(
                "oos" if is_oos else "candidate_or_supported", 0
            ) + 1
    result = {
        "status": "PASS",
        "promotion_allowed": False,
        "checkpoint_sha256": actual,
        "stress_sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
        "rows": len(rows),
        "in_scope_rows": in_scope,
        "oos_rows_zero_vector": blocked,
        "status_counts": status_counts,
        "mode": "EXPERIMENTAL_TRAINED",
        "limitations": ["Local TestClient boundary only; no deployment, concurrency or teacher acceptance claim."],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.checkpoint, args.data, args.output), ensure_ascii=False))
