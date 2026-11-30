from uuid import UUID
from .errors import require
from .scope import authorize_class
from .content import snapshot
from khtn.governance.acceptance import digest


def project(c,actor,class_id,attempt_id,synthetic):
    authorize_class(c,actor,class_id)
    assessment=c.execute('SELECT * FROM assessment_attempts WHERE tenant_id=%s AND id=%s AND class_id=%s',
                         (actor.tenant_id,attempt_id,class_id)).fetchone()
    require(bool(assessment),'NOT_FOUND','Không tìm thấy lần đánh giá trong lớp này.',404)
    content=snapshot(c,assessment['content_id'],synthetic)
    roster=c.execute('''SELECT s.id,s.display_name,s.external_id,e.seat FROM students s JOIN enrollments e
        ON e.tenant_id=s.tenant_id AND e.student_id=s.id WHERE s.tenant_id=%s AND e.class_id=%s
        AND e.starts_at<=%s AND %s<e.ends_at ORDER BY e.seat,s.id''',
        (actor.tenant_id,class_id,assessment['administered_at'],assessment['administered_at'])).fetchall()
    results=c.execute('''SELECT k.student_id,k.question_id,k.criterion_id,r.id AS result_revision_id,
        e.id AS evidence_id,er.id AS evidence_revision_id,er.assertions,er.status
        FROM result_keys k JOIN result_revisions r ON r.tenant_id=k.tenant_id AND r.id=k.current_revision_id
        JOIN evidence_events e ON e.tenant_id=r.tenant_id AND e.id=r.evidence_id
        JOIN evidence_revisions er ON er.tenant_id=e.tenant_id AND er.id=e.current_revision_id
        WHERE k.tenant_id=%s AND k.class_id=%s AND k.attempt_id=%s''',(actor.tenant_id,class_id,attempt_id)).fetchall()
    concepts={n['id']:n for n in content['concepts']};projections=[];union=set()
    for question in content['assessment']['questions']:
        observed=set();difficulty=set();neutral=set();cells=[]
        for r in results:
            if r['question_id']!=question['id'] or r['status']!='APPROVED':continue
            for a in r['assertions']:
                if a['concept_id']!=question['concept_id']:continue
                sid=str(r['student_id'])
                if a['direction']=='NEUTRAL':neutral.add(sid)
                else:observed.add(sid)
                if a['direction']=='DIFFICULTY':difficulty.add(sid)
                cells.append({'student_id':sid,'direction':a['direction'],'evidence_id':str(r['evidence_id']),
                              'revision_id':str(r['evidence_revision_id']),'result_revision_id':str(r['result_revision_id'])})
        union |= difficulty
        projections.append({'question_id':question['id'],'concept_id':question['concept_id'],'title':concepts[question['concept_id']]['title'],
            'eligible':len(roster),'observed':len(observed),'difficulty':len(difficulty),'missing':len(roster)-len(observed),
            'unreviewed':len(neutral),'result_count':len(cells),'members':sorted(difficulty),'cells':cells})
    fingerprint=digest({'class_id':str(class_id),'attempt_id':str(attempt_id),'results':sorted([(str(r['result_revision_id']),str(r['evidence_revision_id'])) for r in results]),'policy':'trends-v1'})
    return {'class_id':str(class_id),'attempt_id':str(attempt_id),'query_hash':fingerprint,'concepts':projections,
            'distinct_difficulty_union':len(union),'union_members':sorted(union),
            'roster':[dict(r,id=str(r['id'])) for r in roster],'assessment_observed_at':assessment['administered_at'].isoformat()}
