"""Fresh development diagnostics only: frozen encoders, BM25 and hybrid controls.

This runner cannot evaluate test/challenge records or promote any artifact.
"""
import argparse
import gc
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
import torch
from khtn.ai.relevance_model import checkpoint_hash, file_hash, RelevanceModel
from ml.embedding_retriever import EmbeddingRetriever
from ml.evaluate import lexical, select_device, synchronize
from ml.metrics import summarize
from ml.retrieval import BM25, reciprocal_rank_fusion
from ml.selection import fit_policy
from khtn.ai.scope_gate import scope_decisions


def run(args):
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    if not rows or any(r.get('split') != 'dev' for r in rows):
        raise ValueError('This runner accepts development-only input')
    content = json.loads(args.content.read_text())
    concepts = {c['id']: c['title'] + '. ' + c['description'] for c in content['concepts']}
    dense_concepts = concepts
    catalog_id = "content-title-description-v1"
    catalog_sha256 = file_hash(args.content)
    if args.prototypes:
        catalog = json.loads(args.prototypes.read_text())
        if catalog.get("content_id") != content["id"]:
            raise ValueError("Prototype/content version mismatch")
        dense_concepts = {concept_id: item.get("fields", [item["text"]])
                          for concept_id, item in catalog["prototypes"].items()}
        concepts = {concept_id: "; ".join(fields) for concept_id, fields in dense_concepts.items()}
        if set(concepts) != set(c["id"] for c in content["concepts"]):
            raise ValueError("Prototype concept vocabulary mismatch")
        catalog_id = catalog["id"]
        catalog_sha256 = file_hash(args.prototypes)
    device = select_device(args.device)
    torch.set_num_threads(2)
    args.output.mkdir(parents=True, exist_ok=False)
    base_hash = checkpoint_hash(args.base)[0]
    e5_hash = checkpoint_hash(args.e5)[0]
    protocol = dict(status=args.corpus_kind.upper()+'_DEVELOPMENT_DIAGNOSTIC_ONLY',
                    independent_held_out=False, promotion_allowed=False,
                    data_sha256=file_hash(args.data), content_sha256=file_hash(args.content),
                    model_hashes={'minilm': base_hash, 'e5': e5_hash},
                    catalog_id=catalog_id, catalog_sha256=catalog_sha256,
                    thresholds=dict(min_coverage=.7, min_accuracy=.85, max_oos=.05),
                    candidates=['lexical', 'bm25', 'minilm', 'e5', 'bm25_minilm_rrf', 'bm25_e5_rrf'],
                    parameters=dict(bm25_k1=1.2, bm25_b=.75, rrf_k=60,
                                   dense_prototype_aggregation=args.aggregation,
                                   scope_gate='scope-gate-v1'),
                    frozen_at=datetime.now(timezone.utc).isoformat(),
                    source_code_sha256={p:file_hash(Path(p)) for p in
                                        [__file__, 'ml/embedding_retriever.py', 'ml/selection.py',
                                         'ml/retrieval.py', 'ml/scope_gate.py',
                                         'src/khtn/ai/scope_gate.py']})
    (args.output/'protocol.json').write_text(json.dumps(protocol, indent=2)+'\n')
    index = BM25(concepts)
    predictions = {'lexical': {r['id']: lexical(r['text'], concepts) for r in rows},
                   'bm25': {r['id']: index.score(r['text']) for r in rows}}
    operation = {}
    for recipe, path in [('minilm', args.base), ('e5', args.e5)]:
        if device.type == 'cuda':
            torch.cuda.reset_peak_memory_stats(device)
        started = time.perf_counter()
        model = EmbeddingRetriever(path, dense_concepts, recipe=recipe, device=device,
                                    aggregation=args.aggregation)
        synchronize(device)
        load_ms = (time.perf_counter()-started)*1000
        model.score(rows[0]['text'])
        predictions[recipe] = {}
        latency = []
        for row in rows:
            synchronize(device)
            started = time.perf_counter()
            predictions[recipe][row['id']] = model.score(row['text'])
            synchronize(device)
            latency.append((time.perf_counter()-started)*1000)
        operation[recipe] = dict(load_and_index_ms=load_ms,
                                 p95_ms=sorted(latency)[math.ceil(.95*len(latency))-1],
                                 observations=len(rows), device=str(device), torch=torch.__version__,
                                 gpu=torch.cuda.get_device_name(device) if device.type == 'cuda' else None,
                                 peak_allocated_bytes=torch.cuda.max_memory_allocated(device) if device.type == 'cuda' else None,
                                 method='synchronized sequential queries; cached concepts; warmup/load excluded')
        del model
        gc.collect()
        if device.type == 'cuda':
            torch.cuda.empty_cache()
        reloaded = EmbeddingRetriever(path, dense_concepts, recipe=recipe, device=device,
                                       aggregation=args.aggregation)
        differences = [abs(score-predictions[recipe][row['id']][cid]) for row in rows[:10]
                       for cid, score in reloaded.score(row['text']).items()]
        operation[recipe]['reload_max_abs_delta'] = max(differences)
        if max(differences) > 1e-5:
            raise ValueError('Reload exceeded declared score tolerance')
        del reloaded
        gc.collect()
    # Verify the reference implementation and cached implementation agree.
    if not args.prototypes:
        reference = RelevanceModel(args.base).to(device)
        delta = max(abs(score-predictions['minilm'][row['id']][cid]) for row in rows[:10]
                    for cid, score in reference.baseline(row['text'], concepts).items())
        if delta > 1e-5:
            raise ValueError('Cached baseline deviates from original cosine scorer')
        operation['minilm']['reference_max_abs_delta'] = delta
        del reference
    else:
        operation['minilm']['reference_max_abs_delta'] = None
    for recipe in ['minilm', 'e5']:
        predictions['bm25_'+recipe+'_rrf'] = {
            row['id']: reciprocal_rank_fusion(predictions['bm25'][row['id']], predictions[recipe][row['id']])
            for row in rows}
    frozen = json.loads(args.frozen_policies.read_text()) if args.frozen_policies else None
    if frozen and (frozen['protocol']['model_hashes'] != protocol['model_hashes'] or
                   frozen['protocol']['content_sha256'] != protocol['content_sha256'] or
                   frozen['protocol'].get('catalog_sha256') != protocol.get('catalog_sha256')):
        raise ValueError('Frozen policy model/catalog mismatch')
    decisions = scope_decisions(rows)
    reports = {}
    for name, scores in predictions.items():
        policy = frozen['reports'][name]['policy'] if frozen else fit_policy(rows, scores)
        threshold = policy['policy']['threshold'] if policy['policy'] is not None else None
        reports[name] = dict(raw_ranking=summarize(rows, scores, -2), policy=policy,
                             selected=summarize(rows, scores, threshold) if threshold is not None else None,
                             scope_gated=dict(
                                 raw_ranking=summarize(rows, scores, -2, scope_decisions=decisions),
                                 selected=(summarize(rows, scores, threshold, scope_decisions=decisions)
                                           if threshold is not None else None)))
    result = dict(protocol=protocol, operation=operation, observations=len(rows), reports=reports,
                  policy_source_sha256=file_hash(args.frozen_policies) if frozen else None,
                  thresholds_retuned=not bool(frozen),
                  scope_decisions=decisions,
                  predictions=predictions, finished_at=datetime.now(timezone.utc).isoformat())
    (args.output/'result.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({n:dict(top1=r['raw_ranking']['raw_top1']['estimate'],
                            top3=r['raw_ranking']['raw_top3']['estimate'],
                            policy=r['policy']['policy'], status=r['policy']['status'])
                      for n,r in reports.items()}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['data', 'content', 'base', 'e5', 'output']:
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--corpus-kind', choices=['retired-corpus','synthetic-stress'], default='retired-corpus')
    p.add_argument('--frozen-policies', type=Path)
    p.add_argument('--prototypes', type=Path)
    p.add_argument('--aggregation', choices=['max', 'mean'], default='max')
    p.add_argument('--device', choices=['cpu', 'cuda', 'mps'], default='cpu')
    run(p.parse_args())
