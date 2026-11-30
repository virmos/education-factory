"""Fingerprint-bound training-fit diagnosis; defaults to the original teacher checkpoint."""
import argparse
import json
from pathlib import Path
import torch
from khtn.ai.relevance_model import RelevanceModel, checkpoint_hash, file_hash
from ml.training_fit import training_fit

ROOT=Path(__file__).resolve().parents[1]


def run(output, checkpoint=None, training_data=None):
    if output.exists():
        raise ValueError('Refusing to replace previous diagnostic')
    data=training_data or ROOT/'.local/ml-data/experimental-v1.jsonl'
    model_path=checkpoint or ROOT/'.local/models/experimental-relevance-v1/seed-17'
    manifest=json.loads((model_path/'manifest.json').read_text())
    if file_hash(data)!=manifest['data_file_sha256']:
        raise ValueError('Data does not match checkpoint training input')
    identity,_=checkpoint_hash(model_path)
    if identity!=manifest['checkpoint_sha256']:
        raise ValueError('Checkpoint does not match manifest')
    rows=[json.loads(line) for line in data.read_text().splitlines() if line.strip()]
    if any(row['split']!='train' for row in rows):
        raise ValueError('Training fit must not consume development/calibration/test data')
    sources=['scripts/diagnose_ranker_fit.py','ml/training_fit.py','src/khtn/ai/relevance_model.py']
    hashes={p:file_hash(ROOT/p) for p in sources}
    torch.set_num_threads(2)
    model=RelevanceModel.load(model_path)
    predictions={r['id']:model.score(r['text'],manifest['concepts']) for r in rows}
    result={'checkpoint_sha256':identity,'training_data_sha256':file_hash(data),'sources':hashes,
            'checkpoint_path':str(model_path),
            'selection':'Explicit checkpoint or original teacher default; training-only, no automatic selection or replacement',
            'limitations':['Own training rows only; no unseen-task performance estimate','Generated labels, no independent teacher review','No serving threshold or model change'],
            'metrics':training_fit(rows,predictions),'predictions':predictions}
    assert hashes=={p:file_hash(ROOT/p) for p in sources},'Diagnostic code changed during run'
    assert file_hash(data)==manifest['data_file_sha256']
    assert checkpoint_hash(model_path)[0]==identity
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--checkpoint',type=Path)
    parser.add_argument('--data',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.output,args.checkpoint,args.data)['metrics'],ensure_ascii=False,indent=2))
