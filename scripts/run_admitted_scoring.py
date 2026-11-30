#!/usr/bin/env python3
"""Score only source-authorized in-memory evaluation rows; publish after fencing."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ml.data_custody import execute_admitted_scoring_data
from khtn.governance.scoring_execution import atomic_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows',type=Path,required=True)
    parser.add_argument('--sources',type=Path,required=True)
    parser.add_argument('--repo-root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    def score(rows):
        # Import and inference occur only after admission, including rights checks.
        from khtn.domain.semantic_evaluator import deterministic_infer
        from khtn.domain.scoring_validator import validate_scoring_output
        results=[]
        for row in rows:
            raw=deterministic_infer(row['question'],row['rubric'],row['answer'])
            normalized=validate_scoring_output(raw,row['rubric'],answer=row['answer'])
            results.append({'source_content':row,'proposal':normalized,'authoritative':False})
        return results
    try:
        result=execute_admitted_scoring_data(args.rows,args.sources,args.repo_root,
                                             purpose='evaluation',operation=score)
        result.update(schema_version='scoring-admitted-results-v2',path='deterministic',
                      qualification='DIAGNOSTIC_ONLY')
        args.output.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(args.output,result)
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(json.dumps({'status':'REJECTED','reason':str(exc)}));return 2
    print(json.dumps({'status':'SCORED','count':len(result['result']),'serving_authorized':False}));return 0


if __name__=='__main__':raise SystemExit(main())
