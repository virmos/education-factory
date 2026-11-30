"""Results and their evidence revise atomically, retaining original import provenance."""
import csv,io
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from khtn.governance.acceptance import digest
from .errors import require
from .scope import authorize_student
from . import imports,evidence
from .content import snapshot


def get(c,actor,result_id,synthetic,lock=False):
    key=c.execute('SELECT * FROM result_keys WHERE tenant_id=%s AND id=%s'+(' FOR UPDATE' if lock else ''),
                  (actor.tenant_id,result_id)).fetchone()
    require(bool(key),'NOT_FOUND','Không tìm thấy kết quả.',404)
    student=authorize_student(c,actor,key['student_id'],key['class_id'],'import')
    current=c.execute('SELECT * FROM result_revisions WHERE tenant_id=%s AND id=%s',(actor.tenant_id,key['current_revision_id'])).fetchone()
    assessment=imports.attempt(c,actor,key['attempt_id'])
    content=snapshot(c,assessment['content_id'],synthetic)
    question=next(q for q in content['assessment']['questions'] if q['id']==key['question_id'])
    return key,current,assessment,question,student


def correct(c,actor,result_id,expected,values,reason,synthetic):
    key,old,assessment,question,student=get(c,actor,result_id,synthetic,True)
    imports.attempt(c,actor,key['attempt_id'],True)
    require(old['id']==expected,'VERSION_CONFLICT','Kết quả đã thay đổi. Hãy tải lại.',409)
    require(bool(reason.strip()) and not evidence.flagged(reason),'REASON_REQUIRED','Cần lý do sửa phù hợp.')
    payload={**old['payload'],**values}
    stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=imports.HEADERS);writer.writeheader();writer.writerow(payload)
    parsed=imports.parse(c,actor,assessment,stream.getvalue(),synthetic)
    require(not parsed['issues'],'RESULT_INVALID','Đối chiếu mã kết quả, đơn vị và nội dung theo mẫu đánh giá.')
    payload=parsed['rows'][0]['values'];require(digest(payload)!=old['payload_hash'],'RESULT_UNCHANGED','Kết quả không thay đổi.')
    _,previous=evidence.get_event(c,actor,old['evidence_id'],'evidence')
    outcome=question['outcomes'][payload['outcome_code']]
    assertion={'concept_id':question['concept_id'],**outcome,'task_family':question['task_family'],
        'rubric_version':question['rubric_version'],'conditions':'teacher-scored-assessment','teacher_confirmed':True}
    changed=evidence.revise(c,actor,old['evidence_id'],{'expected_version':previous['revision'],'reason':reason,
        'text':f"{payload['question_id']} · {payload['outcome_code']} · {payload['recorded_answer']} {payload['recorded_unit']}",
        'observed_at':assessment['administered_at'].isoformat(),'assertions':[assertion]},synthetic,'correct',source_correction=True)
    revision=uuid4()
    c.execute('''INSERT INTO result_revisions(tenant_id,id,key_id,import_id,source_line,payload,payload_hash,evidence_id,
        replaces,reason,author_id,evidence_revision_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
        (actor.tenant_id,revision,result_id,old['import_id'],old['source_line'],Jsonb(payload),digest(payload),old['evidence_id'],
         old['id'],reason,actor.user_id,UUID(changed['revision_id'])))
    c.execute('UPDATE result_keys SET current_revision_id=%s WHERE tenant_id=%s AND id=%s',(revision,actor.tenant_id,result_id))
    return {'id':str(result_id),'revision_id':str(revision),'evidence_id':str(old['evidence_id']),'evidence_revision_id':changed['revision_id']}
