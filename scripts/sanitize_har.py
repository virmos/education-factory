"""Remove authentication material from our local synthetic browser evidence."""
import argparse,json
from pathlib import Path
SECRET_KEYS={'csrf_token','access_token','refresh_token','id_token','session_token','authorization','cookie','set-cookie','x-csrf-token'}
def clean(value):
    if isinstance(value,dict):
        result={k:('[REDACTED]' if k.lower() in SECRET_KEYS else clean(v)) for k,v in value.items()}
        if str(value.get('name','')).lower() in SECRET_KEYS:result['value']='[REDACTED]'
        if 'cookies' in result:result['cookies']=[]
        if isinstance(value.get('text'),str):
            try:result['text']=json.dumps(clean(json.loads(value['text'])),ensure_ascii=False)
            except (ValueError,TypeError):pass
        return result
    if isinstance(value,list):return [clean(x) for x in value]
    return value
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('destination',type=Path);a=p.parse_args()
    if a.destination.exists():raise SystemExit('Refuse to overwrite evidence')
    a.destination.write_text(json.dumps(clean(json.loads(a.source.read_text())),ensure_ascii=False,indent=2)+'\n')
