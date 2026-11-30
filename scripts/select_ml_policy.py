"""Freeze a development-only operating policy; never admit test labels for tuning."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from ml.selection import fit_policy


def main(args):
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    predictions = json.loads(args.predictions.read_text())
    policy = fit_policy(rows, predictions)
    policy.update(id=args.id, created_at=datetime.now(timezone.utc).isoformat(),
                  data_sha256=hashlib.sha256(args.data.read_bytes()).hexdigest(),
                  predictions_sha256=hashlib.sha256(args.predictions.read_bytes()).hexdigest(),
                  checkpoint_sha256=args.checkpoint_sha256, status_scope='DEVELOPMENT_ONLY_NOT_PROMOTION')
    with args.output.open('x') as f:
        json.dump(policy, f, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({'status': policy['status'], 'policy': policy['policy']}))
    return 0 if policy['status'] == 'SELECTED' else 1


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['data', 'predictions', 'output']:
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--id', required=True)
    p.add_argument('--checkpoint-sha256', required=True)
    args = p.parse_args()
    if len(args.checkpoint_sha256) != 64 or any(c not in '0123456789abcdef' for c in args.checkpoint_sha256):
        raise SystemExit('Exact checkpoint SHA-256 required')
    raise SystemExit(main(args))
