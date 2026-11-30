#!/usr/bin/env python3
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.build_scoring_evaluation import consume_split_receipt, _Reject
from khtn.governance.scoring_execution import atomic_json


def main():
    parser=argparse.ArgumentParser(description='Consume a sealed split admission against a worker corpus.')
    parser.add_argument('--split-receipt',type=Path,required=True)
    parser.add_argument('--corpus',type=Path,required=True)
    parser.add_argument('--admission',type=Path,required=True)
    parser.add_argument('--access-log',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    try:
        entry=consume_split_receipt(args.split_receipt,args.corpus,args.admission,args.access_log)
        result={'schema_version':'scoring-split-consumption-v1','status':'ADMITTED','exit_code':0,
                'access':entry,'serving_authorized':False}
        code=0
    except _Reject as exc:
        result={'schema_version':'scoring-split-consumption-v1','status':{2:'REJECTED',4:'BLOCKED'}[exc.exit_code],
                'exit_code':exc.exit_code,'reason':exc.reason,'serving_authorized':False}
        code=exc.exit_code
    except (OSError,ValueError,TypeError,KeyError) as exc:
        result={'schema_version':'scoring-split-consumption-v1','status':'INVALID','exit_code':3,
                'reason':'SPLIT_ADMISSION_INVALID','detail':str(exc),'serving_authorized':False}
        code=3
    args.output.parent.mkdir(parents=True,exist_ok=True)
    atomic_json(args.output,result)
    print(json.dumps(result))
    return code


if __name__=='__main__':
    raise SystemExit(main())
