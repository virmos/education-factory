"""Explicit model configuration controls at the artifact loading boundary."""
import copy
import json
from pathlib import Path

import pytest

from ml import scoring_model

ROOT=Path(__file__).resolve().parents[2]


def effective_config(mode='hybrid'):
    from ml.ordinal_calibration import DEFAULT_ORDINAL
    return {'schema_version':'scoring-effective-config-v2','mode':mode,'seed':0,'device':'cpu',
            'dtype':'torch.float32','max_length':256,'truncation':'longest_first',
            'scoring':dict(scoring_model.DEFAULT_CONFIG),'ordinal':dict(DEFAULT_ORDINAL)}


def test_effective_configuration(tmp_path):
    validate=getattr(scoring_model,'validate_effective_configuration',None)
    assert callable(validate), 'strict effective configuration is absent'
    config=effective_config()
    assert validate(config)==config
    mutants=[]
    for key in config:
        bad=copy.deepcopy(config);del bad[key];mutants.append(bad)
    for section in ('scoring','ordinal'):
        for key in config[section]:
            bad=copy.deepcopy(config);del bad[section][key];mutants.append(bad)
    for bad_value in (True,False,'0.5',None,float('nan'),float('inf'),-0.1,1.1):
        bad=copy.deepcopy(config);bad['scoring']['veto_threshold']=bad_value;mutants.append(bad)
    for key,value in [('max_length',True),('max_length',0),('seed',True),('dtype','float16'),
                      ('mode','unknown'),('truncation','only_first'),('device','unknown')]:
        bad=copy.deepcopy(config);bad[key]=value;mutants.append(bad)
    bad=copy.deepcopy(config);bad['scoring']['bidirectional']=0.5;mutants.append(bad)
    bad=copy.deepcopy(config);bad['scoring']['entailment_partial']=0.9;mutants.append(bad)
    bad=copy.deepcopy(config);bad['ordinal']['enabled']=1;mutants.append(bad)
    for bad in mutants:
        with pytest.raises(ValueError,match='CONFIG_INVALID'):validate(bad)
    # Malformed artifact rejects before any transformer/tokenizer is loaded.
    loader=getattr(scoring_model.RubricSemanticScorer,'load_v2',None)
    assert callable(loader), 'strict artifact loader is absent'
    with pytest.raises(ValueError,match='CONFIG_INVALID'):loader(tmp_path,mode='hybrid')
    artifact=tmp_path/'effective_configuration.json'
    artifact.write_text('{"schema_version":"scoring-effective-config-v2","paths":{},"paths":{}}')
    with pytest.raises(ValueError,match='CONFIG_INVALID'):loader(tmp_path,mode='hybrid')
    document={'schema_version':'scoring-effective-config-v2','paths':{
        'semantic':effective_config(),'semantic_pure':effective_config('pure')}}
    del document['paths']['semantic']['scoring']['bidirectional']
    artifact.write_text(json.dumps(document))
    with pytest.raises(ValueError,match='CONFIG_INVALID'):loader(tmp_path,mode='hybrid')


def test_configuration_restart(tmp_path):
    import os
    import subprocess
    import sys
    model=tmp_path/'model'
    model.mkdir()
    for source in scoring_model.DEFAULT_MODEL_DIR.rglob('*'):
        if source.is_file() and '.git' not in source.parts:
            target=model/source.relative_to(scoring_model.DEFAULT_MODEL_DIR)
            target.parent.mkdir(parents=True,exist_ok=True)
            os.link(source,target)
    configs={path:effective_config(mode) for path,mode in [('semantic','hybrid'),('semantic_pure','pure')]}
    (model/'effective_configuration.json').write_text(json.dumps({
        'schema_version':'scoring-effective-config-v2','paths':configs}))
    code="""
import json,sys
from ml.scoring_model import RubricSemanticScorer
scorer=RubricSemanticScorer.load_v2(sys.argv[1],mode='hybrid')
print(json.dumps({'config':scorer.config,'ordinal':scorer.ordinal,'max_length':scorer.max_length,
                 'mode':scorer.mode,'dtype':str(next(scorer.model.parameters()).dtype)}))
"""
    observed=[]
    for index in range(2):
        process=subprocess.run([sys.executable,'-c',code,str(model)],capture_output=True,text=True,timeout=90)
        (tmp_path/f'restart-{index}.log').write_text(process.stdout+process.stderr)
        assert process.returncode==0,process.stderr
        observed.append(json.loads(process.stdout))
    expected={'config':configs['semantic']['scoring'],'ordinal':configs['semantic']['ordinal'],
              'max_length':256,'mode':'hybrid','dtype':'torch.float32'}
    assert observed==[expected,expected]


def lineage_fixture(tmp_path):
    from khtn.governance.scoring_execution import sha
    model=tmp_path/'artifact';model.mkdir()
    for name in ('model.safetensors','config.json','tokenizer.json','tokenizer_config.json',
                 'scoring_config.json','ordinal_calibration.json','training_receipt.json'):
        (model/name).write_text('{}')
    (model/'effective_configuration.json').write_text(json.dumps({'schema_version':'scoring-effective-config-v2',
        'paths':{'semantic':effective_config(),'semantic_pure':effective_config('pure')}}))
    (tmp_path/'upstream.bin').write_text('upstream')
    (tmp_path/'training.json').write_text('{"origin":"TEST_FIXTURE_ONLY"}')
    (tmp_path/'data.json').write_text('{"origin":"SYNTHETIC"}')
    def binding(path):return {'path':path,'sha256':sha(tmp_path/path)}
    lineage={'schema_version':'scoring-artifact-v2','upstream':{
        'repository':'TEST_FIXTURE_ONLY','revision':'a'*40,'weights':[binding('upstream.bin')]},
        'transformations':[{'id':'training','kind':'training','inputs':[binding('upstream.bin')],
             'output':binding('artifact/model.safetensors'),'receipt':binding('training.json'),
             'data':[binding('data.json')]}],
        'calibration':[{'receipt':binding('artifact/ordinal_calibration.json'),'data':[binding('data.json')]}],
        'historical_receipts':[binding('artifact/training_receipt.json')],
        'effective_configuration_sha256':sha(model/'effective_configuration.json'),
        'parameter_origins':{path:{name:'inherited_fixed_policy' for name in
            [*(f'scoring.{k}' for k in effective_config()['scoring']),
             *(f'ordinal.{k}' for k in effective_config()['ordinal'])]}
             for path in ('semantic','semantic_pure')},
        'files':{p.name:sha(p) for p in model.iterdir()}}
    (model/'artifact_lineage.json').write_text(json.dumps(lineage))
    return model,lineage


def test_artifact_lineage(tmp_path):
    from scripts import freeze_scoring_candidate
    check=getattr(freeze_scoring_candidate,'validate_artifact_lineage',None)
    assert callable(check),'full artifact lineage is absent'
    model,lineage=lineage_fixture(tmp_path)
    original=(model/'training_receipt.json').read_bytes()
    frozen=check(model,tmp_path)
    assert frozen['files']['training_receipt.json']==lineage['files']['training_receipt.json']
    for mutate in ('tokenizer','config','missing_revision','missing_stage','data','origins'):
        bad=copy.deepcopy(lineage)
        if mutate=='tokenizer':(model/'tokenizer.json').write_text('changed')
        elif mutate=='config':bad['effective_configuration_sha256']='0'*64
        elif mutate=='missing_revision':del bad['upstream']['revision']
        elif mutate=='missing_stage':bad['transformations']=[]
        elif mutate=='data':bad['transformations'][0]['data'][0]['sha256']='0'*64
        elif mutate=='origins':del bad['parameter_origins']['semantic']['scoring.bidirectional']
        (model/'artifact_lineage.json').write_text(json.dumps(bad))
        with pytest.raises(ValueError,match='ARTIFACT_INVALID'):check(model,tmp_path)
        (model/'tokenizer.json').write_text('{}')
    assert (model/'training_receipt.json').read_bytes()==original
    import subprocess
    import sys
    (model/'artifact_lineage.json').write_text(json.dumps(lineage))
    command=[sys.executable,str(ROOT/'scripts/freeze_scoring_candidate.py'),'--format','artifact-v2',
             '--model',str(model),'--repo-root',str(tmp_path),'--output',str(tmp_path/'frozen.json')]
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==0,process.stdout+process.stderr
    assert json.loads((tmp_path/'frozen.json').read_text())['serving_authorized'] is False
    (model/'tokenizer.json').write_text('substituted')
    command[-1]=str(tmp_path/'invalid-freeze.json')
    process=subprocess.run(command,capture_output=True,text=True)
    assert process.returncode==3
    assert json.loads(process.stdout)['reason_codes']==['ARTIFACT_INVALID']
    assert not (tmp_path/'invalid-freeze.json').exists()
