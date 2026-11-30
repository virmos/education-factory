from datetime import datetime,timezone
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
from .errors import require
from .scope import authorize_class,authorize_student
from .claims import compile_clauses,propose,period


def append(c,actor,comment,clauses,version,status,synthetic):
    compiled=compile_clauses(c,actor,comment['student_id'],comment['class_id'],comment['period_start'],comment['period_end'],clauses,synthetic)
    revision=uuid4()
    c.execute('''INSERT INTO comment_revisions(tenant_id,id,comment_id,version,clauses,rendered_text,rendered_hash,
       evidence_hash,status,author_id,reviewer_id,approved_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
       (actor.tenant_id,revision,comment['id'],version,Jsonb(clauses),compiled['rendered_text'],compiled['rendered_hash'],
        compiled['evidence_hash'],status,actor.user_id,actor.user_id if status=='APPROVED' else None,
        datetime.now(timezone.utc) if status=='APPROVED' else None))
    for ref in compiled['references']:
        c.execute('''INSERT INTO evidence_dependencies(tenant_id,revision_id,dependent_kind,dependent_id)
            VALUES(%s,%s,'comment',%s) ON CONFLICT DO NOTHING''',(actor.tenant_id,UUID(ref['revision_id']),revision))
    c.execute('UPDATE comments SET current_revision_id=%s,version=%s WHERE tenant_id=%s AND id=%s',
              (revision,version,actor.tenant_id,comment['id']))
    return {'id':str(comment['id']),'revision_id':str(revision),'version':version,'status':status,
            'rendered_text':compiled['rendered_text'],'rendered_hash':compiled['rendered_hash']}


def draft(c,actor,class_id,student_id,start,end,synthetic):
    authorize_student(c,actor,student_id,class_id,'comment')
    comment={'id':uuid4(),'student_id':student_id,'class_id':class_id,'period_start':start,'period_end':end}
    c.execute('INSERT INTO comments(tenant_id,id,student_id,class_id,period_start,period_end) VALUES(%s,%s,%s,%s,%s,%s)',
              (actor.tenant_id,comment['id'],student_id,class_id,start,end))
    clauses=propose(c,actor,student_id,class_id,start,end,synthetic)
    return append(c,actor,comment,clauses,1,'DRAFT' if clauses else 'INSUFFICIENT',synthetic)


def get(c,actor,comment_id,lock=False):
    comment=c.execute('SELECT * FROM comments WHERE tenant_id=%s AND id=%s'+(' FOR UPDATE' if lock else ''),
                      (actor.tenant_id,comment_id)).fetchone()
    require(bool(comment),'NOT_FOUND','Không tìm thấy nhận xét.',404)
    authorize_student(c,actor,comment['student_id'],comment['class_id'],'comment')
    revision=c.execute('SELECT * FROM comment_revisions WHERE tenant_id=%s AND id=%s',(actor.tenant_id,comment['current_revision_id'])).fetchone()
    stale=bool(c.execute("SELECT 1 FROM evidence_dependencies WHERE tenant_id=%s AND dependent_id=%s AND stale",(actor.tenant_id,revision['id'])).fetchone())
    return comment,revision,stale


def revise(c,actor,comment_id,expected,clauses,synthetic):
    comment,old,_=get(c,actor,comment_id,True)
    require(comment['version']==expected,'VERSION_CONFLICT','Nhận xét đã thay đổi. Hãy tải lại.',409)
    return append(c,actor,comment,clauses,expected+1,'DRAFT' if clauses else 'INSUFFICIENT',synthetic)


def approve(c,actor,comment_id,expected,rendered_hash,synthetic):
    comment,old,stale=get(c,actor,comment_id,True)
    require(comment['version']==expected and old['rendered_hash']==rendered_hash,'VERSION_CONFLICT','Bản nhận xét đã thay đổi.',409)
    require(not stale and old['status']=='DRAFT' and bool(old['clauses']),'COMMENT_NOT_READY','Nhận xét thiếu nguồn, đã cũ hoặc chưa sẵn sàng.',409)
    return append(c,actor,comment,old['clauses'],expected+1,'APPROVED',synthetic)
