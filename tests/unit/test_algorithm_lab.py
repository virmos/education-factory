import itertools
import json
from pathlib import Path
import subprocess

import pytest
from khtn.api import algorithm_lab
from khtn.domain.errors import DomainError


def test_report_refuses_missing_and_stale_source(monkeypatch, tmp_path):
    monkeypatch.setattr(algorithm_lab, 'ROOT', tmp_path)
    with pytest.raises(DomainError) as missing:
        algorithm_lab.current_report()
    assert missing.value.code == 'DEMO_REPORT_UNAVAILABLE'
    (tmp_path/'.local').mkdir()
    for source in algorithm_lab.REPORT_SOURCES:
        path = tmp_path/source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('source')
    import hashlib
    report = {'schema_version':1, 'promotion_allowed':False,
              'sources':{s:hashlib.sha256(b'source').hexdigest() for s in algorithm_lab.REPORT_SOURCES}}
    (tmp_path/'.local/algorithm-lab.json').write_text(json.dumps(report))
    assert algorithm_lab.current_report() == report
    (tmp_path/algorithm_lab.REPORT_SOURCES[0]).write_text('changed')
    with pytest.raises(DomainError) as stale:
        algorithm_lab.current_report()
    assert stale.value.code == 'DEMO_REPORT_STALE'


def test_partition_model_all_bounded_action_sequences():
    # Exhaust all 6^5 schedules: read-after-write, reconnect, policy switches,
    # repeated cuts. Every connected replica matches; CP never returns old data.
    sequences = list(itertools.product(['partition','write','read','heal','CP','AP'], repeat=5))
    source = Path('web/partition-model.js').read_text()
    script = source + '''
    import {readFileSync} from 'node:fs';
    const sequences=JSON.parse(readFileSync(0,'utf8'));
    for(const seq of sequences){let s=initialPartitionState();
      for(const a of seq){const previous=JSON.stringify(s);const old=s;s=transition(s,a);
        if(JSON.stringify(old)!==previous)throw Error('mutated prior state');
        if(!s.partitioned&&s.primary!==s.replica)throw Error('connected divergence');
        const snapshot=JSON.stringify(s),both=compareReads(s);
        if(JSON.stringify(s)!==snapshot)throw Error('comparison mutated state');
        if(both.AP.value!==s.replica||both.AP.stale!==(s.primary!==s.replica))throw Error('AP comparison wrong');
        if(s.partitioned?(both.CP.status!=='UNAVAILABLE'||both.CP.value!==null):(both.CP.value!==s.primary))throw Error('CP comparison wrong');
        if(a==='read'){
          if(s.partitioned&&s.policy==='CP'){
            if(s.result.status!=='UNAVAILABLE'||s.result.value!==null)throw Error('CP leaked read');
          }else{
            if(s.result.status!=='AVAILABLE'||s.result.value!==s.replica)throw Error('available read lost');
            if(s.result.stale!==(s.primary!==s.replica))throw Error('staleness hidden');
          }
        }
      }
    }
    console.log(sequences.length);
    '''
    result = subprocess.run(['node','--input-type=module','-e',script], input=json.dumps(sequences), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert int(result.stdout) == 7776
