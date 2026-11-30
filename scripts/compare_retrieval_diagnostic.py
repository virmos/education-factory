"""Compare training-only controls from a freshly reproduced evaluation; never tune."""
import argparse
import json
from pathlib import Path
from ml.metrics import summarize
from ml.retrieval import BM25, reciprocal_rank_fusion
from khtn.ai.relevance_model import file_hash


def run(args):
    result = json.loads(args.evaluation.read_text())
    if result['dataset_sha256'] != file_hash(args.data):
        raise ValueError('Evaluation/data fingerprint mismatch')
    rows = [json.loads(line) for line in args.data.read_text().splitlines()]
    if any(r['split'] != 'train' for r in rows):
        raise ValueError('This exploratory comparison is restricted to historical training data')
    concepts = json.loads(args.manifest.read_text())['concepts']
    index = BM25(concepts)
    predictions = result['predictions']
    predictions['bm25'] = {r['id']: index.score(r['text']) for r in rows}
    predictions['bm25_dense_rrf'] = {
        r['id']: reciprocal_rank_fusion(predictions['bm25'][r['id']],
                                       predictions['unadapted_encoder'][r['id']]) for r in rows}
    reports = {name: summarize(rows, scores, float('-inf')) for name, scores in predictions.items()}
    output = dict(status='TRAINING_ONLY_EXPLORATORY_NO_PROMOTION',
                  evaluation_sha256=file_hash(args.evaluation), data_sha256=file_hash(args.data),
                  parameters=dict(bm25_k1=1.2, bm25_b=.75, rrf_k=60),
                  metrics=reports, independent_held_out=False,
                  note='All candidates forced to emit for raw-ranking comparison; no calibrated OOS claim.')
    args.output.write_text(json.dumps(output, indent=2, allow_nan=False)+'\n')
    print(json.dumps({n: {k: v[k]['estimate'] for k in ['raw_top1', 'raw_top3']} for n, v in reports.items()}))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for name in ['evaluation', 'data', 'manifest', 'output']:
        p.add_argument('--'+name, type=Path, required=True)
    run(p.parse_args())
