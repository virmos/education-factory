"""Exercise the local ranker boundary for candidate and scope-gated notes."""

import argparse
import json
from pathlib import Path

from fastapi.testclient import TestClient

from ml.serve import app_for
from khtn.ai.relevance_model import checkpoint_hash


def main(args):
    manifest = json.loads((args.checkpoint / "manifest.json").read_text())
    actual, _ = checkpoint_hash(args.checkpoint)
    token = "t" * 32
    app = app_for(args.checkpoint, token, experimental=True, policy_path=args.policy, catalog_path=args.catalog)
    headers = {"Authorization": "Bearer " + token}
    candidate_text = "Tác dụng làm quay của lực tăng khi cánh tay đòn tăng."
    ambiguous_text = "Khi đun nóng nước, em nói nhiệt truyền từ vật lạnh sang vật nóng."
    blocked_text = "Cô muốn xem thời khóa biểu tiết khoa học ngày mai."
    with TestClient(app, base_url="http://ranker.test") as client:
        candidate = client.post(
            "/rank",
            headers=headers,
            json={"text": candidate_text, "content_id": manifest["content_id"]},
        )
        ambiguous = client.post(
            "/rank",
            headers=headers,
            json={"text": ambiguous_text, "content_id": manifest["content_id"]},
        )
        blocked = client.post(
            "/rank",
            headers=headers,
            json={"text": blocked_text, "content_id": manifest["content_id"]},
        )
    candidate_body = candidate.json()
    ambiguous_body = ambiguous.json()
    blocked_body = blocked.json()
    if candidate.status_code != 200 or ambiguous.status_code != 200 or blocked.status_code != 200:
        raise SystemExit("ranker boundary did not return the bounded success schema")
    if args.policy:
        policy_document = json.loads(args.policy.read_text())
        policy = policy_document.get("policy")
        if policy is None:
            policy = policy_document["selection"]["policy"]
        if policy.get("policy_type") == "split_conformal_prediction_set":
            if candidate_body["threshold"] != policy["effective_threshold"]:
                raise SystemExit("high-confidence candidate did not use the conformal threshold")
            if ambiguous_body["threshold"] != 1.0:
                raise SystemExit("ambiguous candidate was not abstained by the conformal policy")
        else:
            if candidate_body["threshold"] != policy["threshold"]:
                raise SystemExit("high-confidence candidate did not use the selected policy")
            if ambiguous_body["threshold"] != 1.0:
                raise SystemExit("ambiguous candidate was not abstained by the margin policy")
    elif candidate_body["threshold"] != 0.5:
        raise SystemExit("candidate request did not use the model threshold")
    if blocked_body["threshold"] != 1.0 or any(blocked_body["scores"].values()):
        raise SystemExit("scope-gated request emitted a nonzero suggestion vector")
    result = {
        "checkpoint_sha256": actual,
        "content_id": manifest["content_id"],
        "catalog_id": candidate_body.get("catalog_id"),
        "catalog_sha256": candidate_body.get("catalog_sha256"),
        "candidate": {
            "status_code": candidate.status_code,
            "threshold": candidate_body["threshold"],
            "nonzero_scores": sum(value > 0 for value in candidate_body["scores"].values()),
        },
        "ambiguous_candidate": {
            "status_code": ambiguous.status_code,
            "threshold": ambiguous_body["threshold"],
            "nonzero_scores": sum(value > 0 for value in ambiguous_body["scores"].values()),
        },
        "scope_gated_administrative": {
            "status_code": blocked.status_code,
            "threshold": blocked_body["threshold"],
            "all_scores_zero": not any(blocked_body["scores"].values()),
        },
        "status": "PASS",
        "scope_gate": "scope-gate-v1",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--catalog", type=Path)
    main(parser.parse_args())
