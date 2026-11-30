"""Supervised adaptation on locally authorized data; experimental results never promote."""
import argparse,json,random,time,platform
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import torch
from torch import nn
from ml.data_contract import validate_dataset,expand_pairs
from ml.objectives import observation_listwise_loss, observation_ranking_loss
from khtn.ai.relevance_model import RelevanceModel,checkpoint_hash,file_hash
from ml.release_controls import verify_training_handoff
from ml.training_admission import dataset_admission, published_content_admission
from ml.training_fit import training_fit


def select_device(requested):
    if requested=='auto':
        return torch.device('mps' if torch.backends.mps.is_available() else 'cpu')
    device=torch.device(requested)
    if device.type=='mps' and not torch.backends.mps.is_available():
        raise ValueError('MPS requested but unavailable on this host')
    if device.type=='cuda' and not torch.cuda.is_available():
        raise ValueError('CUDA requested but unavailable on this host')
    return device


def run(args):
    device=select_device(args.device)
    if device.type=='cpu':torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    data=[json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    if any(row.get('split') in {'test', 'sealed_test', 'challenge', 'calibration'} for row in data):
        raise ValueError('Training input must contain only train/development records; keep sealed data separate')
    partition_path = getattr(args, 'partition_manifest', None)
    if not args.experimental and partition_path is None:
        raise ValueError('Reviewed training requires a partition manifest excluding calibration and test')
    partition_sha256 = verify_training_handoff(data, partition_path) if partition_path else None
    content=json.loads(args.content.read_text());concepts={c['id']:c['title']+'. '+c['description'] for c in content['concepts']}
    published_content_admission(content, experimental=args.experimental)
    rights=json.loads(args.rights.read_text()) if args.rights else {}
    reviewers=json.loads(args.reviewers.read_text()) if args.reviewers else {}
    report,records=validate_dataset(data,concepts,content['id'],rights,reviewers,experimental=args.experimental,generated_cap=args.generated_cap,required_splits=('train','dev'))
    dataset_admission(report, experimental=args.experimental, ignored_codes=('SPLIT_EMPTY',))
    pairs=expand_pairs(records,concepts,'train');dev=expand_pairs(records,concepts,'dev')
    if not pairs:raise ValueError('No training pairs')
    if not args.experimental and not dev:raise ValueError('Reviewed training requires a development set')
    ranking = args.objective in {'ranknet', 'listnet'}
    if ranking:
        pairs = [r for r in records if r.split == 'train']
        dev = [r for r in records if r.split == 'dev']
    expanded = expand_pairs(records, concepts, 'train')
    positive_pairs=sum(p['label'] for p in expanded);negative_pairs=len(expanded)-positive_pairs
    if args.objective=='balanced_bce' and not positive_pairs:raise ValueError('Balanced BCE requires positive training pairs')
    pos_weight=negative_pairs/positive_pairs if args.objective=='balanced_bce' else 1.0
    args.output.mkdir(parents=True,exist_ok=False)
    (args.output/'dataset-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    started=datetime.now(timezone.utc).isoformat();base_hash,_=checkpoint_hash(args.base);runs=[]
    for seed in args.seeds:
        random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
        model=RelevanceModel(args.base).to(device);model.trainable_tail(2)
        optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=args.learning_rate,weight_decay=.01)
        loss_fn=nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight,dtype=torch.float32,device=device));curve=[];best=float('inf');best_state=None
        def batch_loss(batch: list[dict[str, object]], model: RelevanceModel = model) -> torch.Tensor:
            if ranking:
                ids = sorted(concepts)
                logits = model([r.text for r in batch for _ in ids],
                               [concepts[c] for _ in batch for c in ids]).reshape(len(batch), len(ids))
                labels = torch.tensor([[r.labels[c] for c in ids] for r in batch],
                                      dtype=torch.float32, device=device)
                objective = observation_listwise_loss if args.objective == 'listnet' else observation_ranking_loss
                return objective(logits, labels)
            logits = model([p['text'] for p in batch], [p['description'] for p in batch])
            labels = torch.tensor([p['label'] for p in batch], dtype=torch.float32, device=device)
            return loss_fn(logits, labels)
        rng=random.Random(seed);start=time.perf_counter()
        for epoch in range(args.epochs):
            order=list(range(len(pairs)));rng.shuffle(order);total=0;model.train()
            for i in range(0,len(order),args.batch_size):
                batch=[pairs[j] for j in order[i:i+args.batch_size]];optimizer.zero_grad(set_to_none=True)
                loss=batch_loss(batch);loss.backward();torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1);optimizer.step();total+=loss.item()*len(batch)
            dev_loss=None
            if dev:
                model.eval();value=0
                with torch.inference_mode():
                    for i in range(0,len(dev),args.batch_size):
                        b=dev[i:i+args.batch_size];value+=batch_loss(b).item()*len(b)
                dev_loss=value/len(dev)
                if dev_loss<best:
                    best=dev_loss;best_state={k:v.detach().clone() for k,v in model.state_dict().items()}
            curve.append({'epoch':epoch+1,'training_objective_loss':total/len(pairs),'development_objective_loss':dev_loss})
            print(json.dumps({'seed':seed,**curve[-1]}),flush=True)
        if best_state:model.load_state_dict(best_state)
        fit_rows=[{'id':r.id,'split':r.split,'labels':r.labels} for r in records if r.split=='train']
        fit_predictions={r.id:model.score(r.text,concepts) for r in records if r.split=='train'}
        fit=training_fit(fit_rows,fit_predictions)
        path=args.output/f'seed-{seed}';model.save(path);checkpoint,files=checkpoint_hash(path)
        manifest={'schema_version':1,'status':'EXPERIMENTAL_NOT_PROMOTED' if args.experimental else 'TRAINED_AWAITING_SEALED_EVALUATION',
            'acceptance_eligible':False,'seed':seed,'base_checkpoint_sha256':base_hash,'checkpoint_sha256':checkpoint,'files':files,
            'dataset_hash':report['dataset_hash'],'data_file_sha256':file_hash(args.data),'content_id':content['id'],'concepts':concepts,
            'started_at':started,'finished_at':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':time.perf_counter()-start,
            'training_fit':fit,'training_fit_code_sha256':file_hash(Path('ml/training_fit.py')),
            'learning_curve':curve,'train_observations':sum(r.split=='train' for r in records),'train_pairs':len(expanded),
            'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),'encoder_tail_layers_adapted':2,
            'selection':'lowest development objective; never reads test labels' if dev else 'last epoch; no held-out selection or quality claim',
            'epochs':args.epochs,'batch_size':args.batch_size,'learning_rate':args.learning_rate,'max_length':model.max_length,
            'objective':args.objective,'batch_unit':'observations' if ranking else 'pairs',
            'ranking_anchor_weight':1.0 if ranking else None,'positive_pair_weight':pos_weight,
            'torch':torch.__version__,'python':platform.python_version(),'hardware':f'{device.type}; deterministic algorithms; CPU tokenizer',
            'device':str(device),
            'training_code_sha256':file_hash(Path(__file__)),
            'partition_manifest_sha256':partition_sha256,
            'objective_code_sha256':file_hash(Path('ml/objectives.py')),'dependencies_sha256':file_hash(Path('uv.lock'))}
        (path/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n');runs.append(manifest)
        del model,optimizer,best_state
    (args.output/'training-summary.json').write_text(json.dumps({'runs':runs,'mvc_acceptance':'UNMET','experimental':args.experimental},ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['data','content','base','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--partition-manifest', type=Path)
    p.add_argument('--rights',type=Path);p.add_argument('--reviewers',type=Path);p.add_argument('--experimental',action='store_true')
    p.add_argument('--generated-cap',type=float,default=0);p.add_argument('--seeds',type=int,nargs='+',default=[17,29,43])
    p.add_argument('--epochs',type=int,default=3);p.add_argument('--batch-size',type=int,default=8);p.add_argument('--learning-rate',type=float,default=2e-5)
    p.add_argument('--objective',choices=['bce','balanced_bce','ranknet','listnet'],default='bce')
    p.add_argument('--device',choices=['auto','cpu','cuda','mps'],default='cpu')
    args=p.parse_args()
    if not 1<=args.epochs<=30 or not 1<=args.batch_size<=256:raise SystemExit('Bounded local epochs/batch required')
    run(args)
