"""PRE extension to the owned disposable database design rehearsal."""
import copy
import json
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
from pre_reference import digest


def verify_pre(dsn, pack, tenant, foreign, actor, class_id, plan_id, rejected, checks):
    ddl = (pack / 'contracts/pre-schema.sql').read_text()
    with psycopg.connect(dsn) as c:
        c.execute(ddl)
    checks.append('proposed026 applies independently of optional025')
    profile = json.loads((pack / 'examples/pre-context.json').read_text())
    rec = json.loads((pack / 'examples/pedagogical-recommendation.json').read_text())
    content = json.loads((pack / 'examples/lesson-pre-45.json').read_text())
    profile_id = uuid4()
    rec['class_id'] = str(class_id)
    rec['actor_id'] = str(actor)
    for resolved in [rec['resolved_context'], rec['fallback']['resolved_context']]:
        resolved['profile_id'] = str(profile_id)
    rec['recommendation_sha256'] = digest({k:v for k,v in rec.items() if k not in ['id','created_at','expires_at','recommendation_sha256']})
    def put_profile(c, revision, context):
        c.execute('INSERT INTO classroom_profile_revisions(tenant_id,profile_id,revision,context,context_sha256,verified_by,verified_at,valid_from,valid_until) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                  (tenant,profile_id,revision,Jsonb(context),'a'*64,actor,profile['verified_at'],profile['valid_from'],profile['valid_until']))
    def put_rec(c, value):
        c.execute('INSERT INTO pedagogical_recommendations(tenant_id,id,actor_id,class_id,profile_id,profile_revision,curriculum_version,concept_id,policy_version,policy_sha256,resolved_context,context_sha256,recommendation,recommendation_sha256,created_at,expires_at) VALUES(%s,%s,%s,%s,%s,1,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                  (tenant,value['id'],actor,class_id,profile_id,value['curriculum_version'],value['concept_id'],value['policy_version'],value['policy_sha256'],Jsonb(value['resolved_context']),value['resolved_context']['context_sha256'],Jsonb(value),value['recommendation_sha256'],value['created_at'],value['expires_at']))
    with psycopg.connect(dsn) as c:
        c.execute("INSERT INTO classroom_profiles VALUES(%s,%s,%s,1,'VERIFIED')",(tenant,profile_id,class_id))
        put_profile(c,1,profile['context'])
        c.execute("INSERT INTO lesson_curriculum_packets(version,sha256,payload,status,reviewer_records,valid_from,valid_until) VALUES(%s,%s,'{}','INTERNAL_DRAFT','[]',now()-interval '1 day',now()+interval '1 day')", (rec['curriculum_version'], 'e'*64))
        c.execute("INSERT INTO lesson_curriculum_concepts(version,concept_id,title,packet) VALUES(%s,%s,'PRE fixture','{}')",(rec['curriculum_version'],rec['concept_id']))
        put_rec(c,rec)
    checks.append('verified profile and bound recommendation positive commit')
    bad_context=copy.deepcopy(profile['context']);bad_context['seat_blocks']=[31]
    rejected('profile missing seat',lambda c:put_profile(c,2,bad_context),'PROFILE_SEAT_MISMATCH')
    rejected('profile revision immutable',lambda c:c.execute('UPDATE classroom_profile_revisions SET context_sha256=%s',('b'*64,)),'immutable')
    rejected('recommendation immutable',lambda c:c.execute('UPDATE pedagogical_recommendations SET policy_version=%s',('tampered',)),'immutable')
    rejected('profile head identity',lambda c:c.execute('UPDATE classroom_profiles SET id=%s',(uuid4(),)),'PROFILE_IDENTITY_IMMUTABLE')
    bad=copy.deepcopy(rec);bad['id']=str(uuid4());bad['resolved_context']['profile_id']=str(uuid4())
    rejected('recommendation foreign profile payload',lambda c:put_rec(c,bad),'check constraint')
    metadata=content['recommendation_metadata']
    metadata['recommendation_record']=rec
    metadata['context']=rec['resolved_context']
    metadata['selection']['recommendation_sha256']=rec['recommendation_sha256']
    def revision(c,value):
        c.execute('INSERT INTO lesson_plan_revisions(tenant_id,plan_id,revision,curriculum_version,concept_id,content,content_sha256,created_by,recommendation_id) VALUES(%s,%s,2,%s,%s,%s,%s,%s,%s)',
                  (tenant,plan_id,value['curriculum_version'],value['concept_id'],Jsonb(value),digest(value),actor,rec['id']))
        for a in value['activities']:
            c.execute('INSERT INTO learning_activities(tenant_id,plan_id,revision,id,ordinal,setting,period,duration_minutes,duration_locked,payload) VALUES(%s,%s,2,%s,%s,%s,%s,%s,%s,%s)',
                      (tenant,plan_id,a['id'],a['order'],a['setting'],a['period'],a['duration_minutes'],a['duration_locked'],Jsonb(a)))
    bad=copy.deepcopy(content);bad['recommendation_metadata']['candidate_id']='E'
    rejected('v2 forged selected candidate',lambda c:revision(c,bad),'RECOMMENDATION_BINDING_MISMATCH')
    bad=copy.deepcopy(content);bad['recommendation_metadata']['context']['context']['class_size']=31
    rejected('v2 forged context',lambda c:revision(c,bad),'RECOMMENDATION_BINDING_MISMATCH')
    with psycopg.connect(dsn) as c:
        revision(c,content)
    checks.append('v2 recommendation-bound45 minute revision positive; original v1 retained')
    with psycopg.connect(dsn) as c:
        c.execute('SET LOCAL ROLE khtn_runtime')
        for owner,count in [(tenant,1),(foreign,0)]:
            c.execute("SELECT set_config('app.tenant_id',%s,true)",(str(owner),))
            for table in ['classroom_profiles','classroom_profile_revisions','pedagogical_recommendations']:
                assert c.execute('SELECT count(*) FROM '+table).fetchone()[0]==count
    checks.append('all three PRE tables runtime RLS own1 foreign0')
    return ddl
