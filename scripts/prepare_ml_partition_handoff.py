"""Create hash-bound train/selection and calibration artifacts from explicit assignments."""
import argparse
import json
from pathlib import Path

from ml.release_controls import build_partition_manifest


def run(data, assignments, output):
    rows = [json.loads(line) for line in data.read_text().splitlines() if line.strip()]
    roles = json.loads(assignments.read_text())
    manifest = build_partition_manifest(rows, roles)
    output.mkdir(parents=True, exist_ok=False)
    (output / 'partition-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    for name, selected in [('training', {'train', 'selection'}), ('calibration', {'calibration'})]:
        payload = ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows if roles[row['id']] in selected)
        (output / (name + '.jsonl')).write_text(payload)
    print(json.dumps({'status': manifest['status'], 'promotion_allowed': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['data', 'assignments', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.data, args.assignments, args.output)
