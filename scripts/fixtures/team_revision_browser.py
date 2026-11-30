"""Create an isolated named scenario through the loopback synthetic API, never SQL."""
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
from uuid import uuid4
import httpx
from scripts.seed_mvc import fixture_id

root=Path(__file__).resolve().parents[2]
out=root/'evidence/codex-mvc-20260905-implementation-01/team-revision-fixture.json'
if out.exists():raise SystemExit('Fixture already recorded; do not duplicate it.')
client=httpx.Client(base_url='http://127.0.0.1:8872',headers={'Origin':'http://127.0.0.1:8872'})
def login(subject):
    r=client.post('/api/v1/auth/demo',json={'subject':subject});r.raise_for_status()
    client.headers['X-CSRF-Token']=r.json()['csrf_token']
    assert client.get('/api/v1/session').json()['tenant']['synthetic'] is True

def post(path,body):
    r=client.post('/api/v1'+path,json=body,headers={'Idempotency-Key':str(uuid4())});r.raise_for_status();return r.json()

login('teacher-khtn')
cl=str(fixture_id('class-8a1'));attempt=str(fixture_id('attempt-8a1'))
# Resolve the live attempt through the existing read endpoint.
attempts=client.get('/api/v1/classes/'+cl+'/attempts');attempts.raise_for_status()
attempt=attempts.json()['items'][0]['id']
projection=client.get(f'/api/v1/classes/{cl}/concept-trends?attempt_id={attempt}');projection.raise_for_status();projection=projection.json()
group=next(g for g in projection['concepts'] if g['concept_id']=='volume');sid=group['members'][0]
task=post('/assignments',{'class_id':cl,'attempt_id':attempt,'query_hash':projection['query_hash'],'concept_id':'volume',
 'student_ids':[sid],'assignee_id':str(fixture_id('school-demo:teacher-math')),'purpose':'Kiểm thử hư cấu: đối chiếu bản nguồn phản hồi',
 'due_at':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()})
login('teacher-math');post('/assignments/'+task['id']+'/accept',{'expected_version':1})
source=post('/evidence',{'class_id':cl,'student_id':sid,'content_id':'mvc-content-draft-v1',
 'text':'Tình huống hư cấu: cần kiểm tra lại cách đổi đơn vị thể tích.','observed_at':datetime.now(timezone.utc).isoformat()})
assertion={'concept_id':'volume','direction':'DIFFICULTY','assertion_code':'not_demonstrated','task_family':'volume-basic',
 'rubric_version':'volume-v1','conditions':'independent-no-aid','teacher_confirmed':True}
approved=post('/evidence/'+source['id']+'/approve',{'expected_version':1,'assertions':[assertion]})
returned=post('/assignments/'+task['id']+'/complete',{'expected_version':2,'contributions':[{'student_id':sid,'status':'OBSERVED','evidence_ids':[source['id']],'note':'Nguồn hư cấu kiểm thử phiên bản.'}]})
read=client.get('/api/v1/assignments/'+task['id']);read.raise_for_status()
out.write_text(json.dumps({'synthetic':True,'task':task,'source':source,'approved':approved,'returned':returned,'readback':read.json()},ensure_ascii=False,indent=2)+'\n')
print(out)
