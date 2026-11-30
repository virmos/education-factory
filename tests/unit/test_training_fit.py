import pytest
from ml.training_fit import training_fit


def fixture():
    return [{'id':'one','split':'train','labels':{'a':1,'b':0}},
            {'id':'two','split':'train','labels':{'a':0,'b':1}}]


def test_constant_predictor_is_not_mistaken_for_learning():
    report=training_fit(fixture(),{'one':{'a':.5,'b':.5},'two':{'a':.5,'b':.5}})
    assert report['bce_improvement']==pytest.approx(0)
    assert not report['beats_constant_bce']
    assert report['model_ranking']==report['constant_ranking']
    assert report['score_range_by_concept']=={'a':0,'b':0}
    assert report['model_ranking']['eligible']==2


def test_fitted_training_predictions_do_not_claim_generalization():
    report=training_fit(fixture(),{'one':{'a':.99,'b':.01},'two':{'a':.01,'b':.99}})
    assert report['beats_constant_bce'] and report['model_ranking']['top1_hits']==2
    assert report['constant_ranking']['top1_hits']==1
    assert report['model_bce']==pytest.approx(-__import__('math').log(.99))
    assert report['promotion_allowed'] is False


def test_no_match_rows_count_in_loss_not_positive_retrieval_denominator():
    rows=fixture()+[{'id':'none','split':'train','labels':{'a':0,'b':0}}]
    report=training_fit(rows,{'one':{'a':.9,'b':.1},'two':{'a':.1,'b':.9},'none':{'a':.1,'b':.1}})
    assert report['pairs']==6 and report['training_rows']==3
    assert report['model_ranking']['eligible']==2
    assert report['constant_scores']=={'a':1/3,'b':1/3}


def test_rejects_held_out_data_and_nonfinite_predictions():
    rows=fixture();pred={'one':{'a':.5,'b':.5},'two':{'a':.5,'b':.5}}
    rows[0]['split']='test'
    with pytest.raises(ValueError):training_fit(rows,pred)
    pred['one']['a']=float('nan')
    with pytest.raises(ValueError):training_fit(fixture(),pred)
    with pytest.raises(ValueError):training_fit(fixture(),{})


def test_trainer_persists_fit_for_training_rows_only(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    import torch
    from ml import train
    scored=[]
    class TinyModel(torch.nn.Module):
        max_length=128
        def __init__(self,path):
            super().__init__()
            self.weight=torch.nn.Parameter(torch.tensor(0.))
        def trainable_tail(self,layers):pass
        def forward(self,texts,descriptions):return self.weight.expand(len(texts))
        def score(self,text,concepts):
            scored.append(text)
            return {c:float(torch.sigmoid(self.weight.detach())) for c in concepts}
        def save(self,path):
            path.mkdir()
            (path/'unit-weight.txt').write_text(str(float(self.weight.detach())))
    records=[SimpleNamespace(id='train',text='training text',split='train',labels={'a':1,'b':0}),
             SimpleNamespace(id='dev',text='development text',split='dev',labels={'a':0,'b':1})]
    monkeypatch.setattr(train,'RelevanceModel',TinyModel)
    monkeypatch.setattr(train,'validate_dataset',lambda *a,**k:({'errors':[],'dataset_hash':'unit'},records))
    data=tmp_path/'data.jsonl';data.write_text('{"split":"train"}\n')
    content=tmp_path/'content.json';content.write_text(json.dumps({'id':'unit','status':'INTERNAL_DRAFT','concepts':[{'id':x,'title':x,'description':x} for x in ['a','b']]}))
    args=SimpleNamespace(device='cpu',data=data,content=content,rights=None,reviewers=None,experimental=True,generated_cap=1,objective='bce',output=tmp_path/'out',base=tmp_path/'base',seeds=[17],learning_rate=.001,epochs=1,batch_size=2)
    args.base.mkdir()
    train.run(args)
    manifest=json.loads((args.output/'seed-17/manifest.json').read_text())
    assert scored==['training text']
    assert manifest['training_fit']['training_rows']==1
    assert manifest['training_fit']['pairs']==2
    assert manifest['training_fit']['promotion_allowed'] is False
    assert len(manifest['training_fit_code_sha256'])==64
    assert json.loads((args.output/'training-summary.json').read_text())['runs'][0]['training_fit']==manifest['training_fit']


def test_explicit_checkpoint_diagnostic_binds_data_before_loading(tmp_path, monkeypatch):
    import json
    from scripts import diagnose_ranker_fit as diagnostic
    model=tmp_path/'checkpoint';model.mkdir()
    data=tmp_path/'train.jsonl';data.write_text('{"split":"train"}\n')
    (model/'manifest.json').write_text(json.dumps({'data_file_sha256':'0'*64}))
    monkeypatch.setattr(diagnostic.RelevanceModel,'load',lambda path:pytest.fail('Must reject input before loading model'))
    with pytest.raises(ValueError,match='Data does not match'):
        diagnostic.run(tmp_path/'report.json',model,data)
    assert not (tmp_path/'report.json').exists()


def test_explicit_checkpoint_diagnostic_rejects_sealed_rows(tmp_path, monkeypatch):
    import json
    from scripts import diagnose_ranker_fit as diagnostic
    model=tmp_path/'checkpoint';model.mkdir()
    data=tmp_path/'test.jsonl';data.write_text('{"split":"test"}\n')
    checkpoint,_=diagnostic.checkpoint_hash(model)
    (model/'manifest.json').write_text(json.dumps({'data_file_sha256':diagnostic.file_hash(data),'checkpoint_sha256':checkpoint}))
    monkeypatch.setattr(diagnostic.RelevanceModel,'load',lambda path:pytest.fail('Must not score sealed rows'))
    with pytest.raises(ValueError,match='Training fit must not consume'):
        diagnostic.run(tmp_path/'report.json',model,data)
