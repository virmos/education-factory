"""Synthetic RRF scaling and exact reference parity; not encoder/server capacity."""
import argparse
import hashlib
import json
import platform
import random
import statistics
import time
from pathlib import Path

from ml.retrieval import weighted_reciprocal_rank_fusion


def reference(sources):
    fused = dict.fromkeys(sources[0], 0.)
    for source in sources:
        values = sorted(source.values(), reverse=True)
        ranks = {value: values.index(value) + 1 for value in set(values)}
        for cid, value in source.items():
            fused[cid] += 1 / (60 + ranks[value])
    return fused


def run(output):
    rng = random.Random(9021)
    results = []
    for count in [43, 1000, 10000]:
        sources = [{str(i): rng.random() for i in range(count)} for _ in range(2)]
        timings = {}
        outputs = {}
        for name, function in [('reference', reference), ('optimized', lambda s: weighted_reciprocal_rank_fusion(*s))]:
            samples = []
            for _ in range(5):
                start = time.perf_counter()
                outputs[name] = function(sources)
                samples.append((time.perf_counter() - start) * 1000)
            timings[name + '_median_ms'] = statistics.median(samples)
        if outputs['reference'] != outputs['optimized']:
            raise AssertionError('RRF score parity failed')
        results.append({'concepts': count, 'exact_parity': True, **timings,
                        'speedup': timings['reference_median_ms'] / timings['optimized_median_ms']})
    report = {'status': 'LOCAL_SYNTHETIC_BENCHMARK', 'promotion_allowed': False,
              'python': platform.python_version(), 'platform': platform.platform(),
              'seed': 9021, 'replicates': 5, 'results': results,
              'implementation_sha256': hashlib.sha256(Path('ml/retrieval.py').read_bytes()).hexdigest(),
              'scope': 'Rank fusion only; excludes model encoding, HTTP, concurrency and teacher hardware'}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
