"""Reproducible synthetic algorithms: exact oracles, temporary PostgreSQL, optional local E5."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import statistics
import time

import psycopg
from khtn.config import ROOT, local_settings
from khtn.domain.curriculum import _paths
from ml.data_contract import normalized
from ml.retrieval import BM25, reciprocal_rank_fusion

SOURCES = ['ml/retrieval.py', 'ml/embedding_retriever.py', 'src/khtn/domain/curriculum.py',
           'demo/algorithms/corpus.json', 'scripts/benchmark_algorithm_lab.py']


def hashes():
    return {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in SOURCES}


def scan(index, query):
    terms = sorted(set(normalized(query).split()))
    return {cid: sum(index.idf[t]*doc[t]*(index.k1+1)/(doc[t]+index.k1*(1-index.b+index.b*index.lengths[cid]/index.average))
                     for t in terms if doc[t]) for cid, doc in index.documents.items()}


def measure(fn, repetitions=9):
    fn()  # explicit warmup
    samples = []
    for _ in range(repetitions):
        start = time.perf_counter_ns()
        value = fn()
        samples.append((time.perf_counter_ns()-start)/1e6)
    return value, {'median_ms': statistics.median(samples), 'samples_ms': samples}


def benchmark(output, neural=False):
    before = hashes()
    corpus = json.loads((ROOT/'demo/algorithms/corpus.json').read_text())
    documents = {d['id']: d['title']+'. '+d['text'] for d in corpus['documents']}
    edges = [{'id': f"{p}:{d['id']}", 'prerequisite': p, 'dependent': d['id']}
             for d in corpus['documents'] for p in d['prerequisites']]
    lexical = BM25(documents)
    retrieval = []
    encoder = None
    model = {'status': 'NOT_RUN', 'promotion_allowed': False}
    if neural:
        import torch
        from ml.embedding_retriever import EmbeddingRetriever
        torch.set_num_threads(2)
        model_path = ROOT/'.local/models/multilingual-e5-small'
        checkpoint_files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in sorted(model_path.iterdir()) if p.is_file()}
        start = time.perf_counter()
        encoder = EmbeddingRetriever(model_path, documents, recipe='e5', device='cpu')
        model = {'status':'RECORDED_LOCAL_INFERENCE', 'name':'multilingual-e5-small',
                 'device':'cpu', 'threads':2, 'torch':torch.__version__,
                 'dimensions':int(encoder.concept_vectors[0].shape[-1]),
                 'load_and_catalog_ms':(time.perf_counter()-start)*1000,
                 'checkpoint_files':checkpoint_files, 'promotion_allowed':False,
                 'recipe':'query/passage prefixes → transformer → masked mean → L2 normalization → exact cosine'}
    for query in corpus['queries']:
        bm = lexical.score(query['text'])
        dense, timing = measure(lambda: encoder.score(query['text'])) if encoder else (None, None)
        fused = reciprocal_rank_fusion(bm, dense) if dense else bm
        ranked = sorted(fused, key=lambda cid: (-fused[cid], cid))
        # These are curated demo queries, never a learned scope detector.
        retrieval.append({**query, 'lexical':bm, 'dense':dense, 'fused':fused,
                          'ranking':ranked, 'encoder_timing':timing,
                          'scope':'CURATED_DEMO_IN_SCOPE' if query['target'] else 'CURATED_DEMO_ABSTAIN',
                          'paths':_paths({'edges':edges}, query['target']) if query['target'] else {}})
    scaling = []
    for count in [1000, 10000, 50000]:
        index = BM25({str(i):f'common lesson topic{i%1000} evidence item{i}' for i in range(count)})
        query = 'topic617'
        expected, baseline = measure(lambda:scan(index, query))
        actual, optimized = measure(lambda:index.score(query))
        assert actual == expected, 'BM25 oracle mismatch'
        scaling.append({'documents':count, 'postings_visited':len(index.postings['topic617']),
                        'score_cells_returned':count, 'parity':True, 'scan':baseline, 'indexed':optimized,
                        'speedup':baseline['median_ms']/optimized['median_ms']})
    # Session-local table only; does not create, read or modify learner records.
    with psycopg.connect(local_settings().database_url.get_secret_value()) as c:
        c.execute("SET LOCAL statement_timeout='30s'")
        c.execute('CREATE TEMP TABLE algorithm_lab_rows (scope int, ordinal int, payload text) ON COMMIT DROP')
        c.execute("INSERT INTO algorithm_lab_rows SELECT i%100,i,repeat('fictional-',8) FROM generate_series(1,100000) i")
        c.execute('ANALYZE algorithm_lab_rows')
        sql = 'SELECT ordinal FROM algorithm_lab_rows WHERE scope=17 AND ordinal>=50000 ORDER BY ordinal LIMIT 20'
        plain = c.execute(sql).fetchall()
        def explain():
            return c.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) '+sql).fetchone()[0][0]
        _, noindex = measure(explain)
        scan_plan = explain()
        start = time.perf_counter_ns()
        c.execute('CREATE INDEX algorithm_lab_scope_ordinal ON algorithm_lab_rows USING btree(scope,ordinal)')
        build_ms = (time.perf_counter_ns()-start)/1e6
        c.execute('ANALYZE algorithm_lab_rows')
        indexed = c.execute(sql).fetchall()
        _, indexed_time = measure(explain)
        index_plan = explain()
        assert plain == indexed and len(indexed) == 20
        assert [x[0] for x in indexed] == list(range(50017, 52000, 100))
        assert 'Index' in json.dumps(index_plan['Plan']), 'Planner did not use the index'
        index_bytes = c.execute("SELECT pg_relation_size('algorithm_lab_scope_ordinal')").fetchone()[0]
        postgres = c.execute('SHOW server_version').fetchone()[0]
    report = {'schema_version':1, 'recorded_at':datetime.now(timezone.utc).isoformat(),
              'status':'LOCAL_SYNTHETIC_MEASUREMENTS', 'promotion_allowed':False,
              'python':platform.python_version(), 'platform':platform.platform(),
              'sources':before, 'corpus':corpus, 'retrieval':retrieval, 'model':model,
              'bm25':scaling, 'btree':{'rows':100000, 'result_rows':[x[0] for x in indexed],
              'parity':True, 'postgres':postgres, 'query':sql, 'scan':noindex, 'indexed':indexed_time,
              'scan_plan':scan_plan, 'index_plan':index_plan, 'build_ms':build_ms, 'index_bytes':index_bytes},
              'methodology':{'warmup':1,'repetitions':9,'statistic':'median',
              'limits':'Local warm sequential diagnostic; includes full score output allocation. SQL timing includes driver roundtrip and EXPLAIN overhead. No concurrent load, school hardware, teacher-time or accuracy claim.'}}
    assert before == hashes(), 'Source changed during benchmark'
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False, allow_nan=False)
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--local', action='store_true', required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--neural', action='store_true')
    args = p.parse_args()
    report = benchmark(args.output, args.neural)
    print(json.dumps({'status':report['status'], 'bm25':[(r['documents'],r['speedup']) for r in report['bm25']], 'model':report['model']['status']}))
