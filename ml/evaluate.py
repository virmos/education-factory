"""Reproducible model/baseline scoring; diagnostics cannot stand in for sealed evaluation."""
import argparse,json,math,os,time
from datetime import datetime,timezone
from pathlib import Path
import torch
from ml.data_contract import normalized
from ml.metrics import summarize,promotion_metrics
from khtn.ai.relevance_model import RelevanceModel,checkpoint_hash,file_hash


def select_device(requested):
    if requested=='auto':return torch.device('mps' if torch.backends.mps.is_available() else 'cpu')
    device=torch.device(requested)
    if device.type=='mps' and not torch.backends.mps.is_available():raise ValueError('MPS unavailable')
    if device.type=='cuda' and not torch.cuda.is_available():raise ValueError('CUDA unavailable')
    return device


def synchronize(device):
    if device.type=='cuda':torch.cuda.synchronize(device)
    elif device.type=='mps' and hasattr(torch,'mps') and hasattr(torch.mps,'synchronize'):torch.mps.synchronize()


def lexical(text,concepts):
    terms=set(normalized(text).split())
    return {cid:len(terms&set(normalized(description).split()))/max(len(set(normalized(description).split())),1) for cid,description in concepts.items()}


def run(args):
    manifest=json.loads((args.checkpoint/'manifest.json').read_text());actual,_=checkpoint_hash(args.checkpoint)
    if actual!=manifest['checkpoint_sha256']:raise ValueError('Checkpoint changed')
    base_hash,_=checkpoint_hash(args.base)
    if base_hash!=manifest['base_checkpoint_sha256']:raise ValueError('Unadapted baseline must match the exact pretrained base')
    all_rows=[json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    rows=[row for row in all_rows if args.split is None or row['split']==args.split]
    if not rows:raise ValueError('No observations for requested split')
    protocol=json.loads(args.protocol.read_text())
    required={'id','frozen_at','model_checkpoint_sha256','dataset_sha256','thresholds','evaluation_kind'}
    if set(protocol)!=required or protocol['model_checkpoint_sha256']!=actual or protocol['dataset_sha256']!=file_hash(args.data):raise ValueError('Frozen evaluation protocol mismatch')
    frozen=datetime.fromisoformat(protocol['frozen_at'])
    if frozen.tzinfo is None or frozen>datetime.now(timezone.utc):raise ValueError('Protocol time')
    thresholds=protocol['thresholds']
    if set(thresholds)!={'trained','lexical','unadapted_encoder'} or any(type(v) not in {int,float} or not math.isfinite(v) for v in thresholds.values()):raise ValueError('Explicit baseline abstention policies required')
    experimental=protocol['evaluation_kind']=='EXPERIMENTAL_TRAINING_DIAGNOSTIC'
    if not experimental:
        # A confirmatory run needs a rights/reviewer validated frozen test and
        # custodian ledger; accepting an arbitrary file here would fabricate A1.
        raise ValueError('Sealed evaluation admission not configured; diagnostic mode is not a substitute')
    args.output.mkdir(parents=True,exist_ok=False)
    # Claim before scoring. Failed evaluations retain this record; no overwrite.
    (args.output/'evaluation-started.json').write_text(json.dumps({'protocol_sha256':file_hash(args.protocol),'checkpoint_sha256':actual,
        'dataset_sha256':file_hash(args.data),'started_at':datetime.now(timezone.utc).isoformat(),'status':'RUNNING'},indent=2)+'\n')
    device=select_device(args.device)
    if device.type=='cpu':torch.set_num_threads(2)
    concepts=manifest['concepts'];predictions={'trained':{},'lexical':{},'unadapted_encoder':{}};latencies=[]
    model=RelevanceModel.load(args.checkpoint).to(device)
    for row in rows:
        synchronize(device);start=time.perf_counter();predictions['trained'][row['id']]=model.score(row['text'],concepts);synchronize(device);latencies.append((time.perf_counter()-start)*1000)
        predictions['lexical'][row['id']]=lexical(row['text'],concepts)
    del model
    baseline=RelevanceModel(args.base).to(device)
    for row in rows:predictions['unadapted_encoder'][row['id']]=baseline.baseline(row['text'],concepts)
    reports={name:summarize(rows,predictions[name],thresholds[name]) for name in predictions}
    result={'status':'EXPERIMENTAL_TRAINING_DIAGNOSTIC','independent_held_out':False,'evaluation_split':args.split or 'all','checkpoint_sha256':actual,
        'dataset_sha256':file_hash(args.data),'protocol_sha256':file_hash(args.protocol),'observations':len(rows),
        'metrics':reports,'promotion':promotion_metrics(reports['trained'],{n:reports[n] for n in ['lexical','unadapted_encoder']},False),
        'latency_ms':{'p95':sorted(latencies)[math.ceil(.95*len(latencies))-1],'count':len(latencies),'method':f'sequential {device.type}; excludes model load'},
        'predictions':predictions,'finished_at':datetime.now(timezone.utc).isoformat(),'A1':'UNMET'}
    (args.output/'evaluation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'status':result['status'],'observations':len(rows),'top1':reports['trained']['top1'],'promotion':result['promotion'],'latency_ms':result['latency_ms']},ensure_ascii=False),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['checkpoint','base','data','protocol','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--split',choices=['train','dev','test','sealed_test','challenge'])
    p.add_argument('--device',choices=['auto','cpu','cuda','mps'],default='cpu')
    run(p.parse_args())
