#!/usr/bin/env python3
"""Seed isolated synthetic identities/roster without deleting or replacing user work."""
import json
import hashlib
from pathlib import Path
import tempfile
import sys
from uuid import uuid5, NAMESPACE_URL
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from khtn.domain.content import validate_content
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
import server


def fixture_id(name):
    return uuid5(NAMESPACE_URL, f"khtn-mvc-v1:{name}")


def _synthetic_lesson_concept(concept_id, title, description, claims):
    claim_list = [{'id': cid, 'text': text, 'source_id': 'src-1', 'locator': 'tr.10',
                   'sha256': 'a' * 64, 'kind': kind} for cid, text, kind in claims]
    claim = claim_list[0]['id']
    annotation = {
        'knowledge_domain': 'CONCEPTUAL',
        'misconception_severity': 'HIGH',
        'empirical_misconception': True,
        'cognitive_load_index': 3,
        'eligible_candidate_ids': ['A', 'B', 'C', 'D', 'E', 'F'],
        'candidate_resources': [
            {'candidate_id': 'A', 'requirements': [
                {'resource_id': 'student-kit', 'count': 1, 'basis': 'PER_GROUP'}]},
            {'candidate_id': 'B', 'requirements': [
                {'resource_id': 'demo-kit', 'count': 1, 'basis': 'CLASS'}]},
            {'candidate_id': 'C', 'requirements': []},
            {'candidate_id': 'D', 'requirements': []},
            {'candidate_id': 'E', 'requirements': []},
            {'candidate_id': 'F', 'requirements': []}],
        'observation_claim_ids': [claim],
        'simulation_claim_ids': [claim],
        'visual_claim_ids': [claim],
        'worked_example_claim_ids': [claim],
        'spoken_claim_ids': [claim],
        'jigsaw_segment_ids': ['segment1', 'segment2', 'segment3'],
    }
    return {'concept_id': concept_id, 'title': title, 'description': description,
            'standard_outcomes': [{'id': 'out-1', 'locator': 'GDPT2018', 'text': description}],
            'prerequisites': [], 'prerequisites_complete': True, 'claims': claim_list,
            'misconceptions': [{'id': 'mis-1', 'incorrect_claim': 'Khí sinh ra không có khối lượng',
                                'correction_claim_id': claim_list[0]['id']}],
            'equations': [],
            'units': [{'symbol': 'g', 'quantity': 'khối lượng', 'dimension': 'M',
                       'claim_id': claim_list[0]['id']}],
            'source_records': [{'id': 'src-1', 'uri': 'synthetic://khtn8', 'sha256': 'b' * 64,
                                'rights_ref': 'internal'}],
            'annotation': annotation}


def seed(dsn):
    # Reuse the existing fictional roster through its application runtime, in a
    # fresh temporary legacy DB. The user's database is never opened or reset.
    with tempfile.TemporaryDirectory(prefix="khtn-roster-migration-") as td:
        old = server.DB_PATH
        try:
            server.DB_PATH = Path(td)/"source.db"
            server.initialize()
            source = server.db_connect()
            roster = [dict(r) for r in source.execute("SELECT * FROM students ORDER BY id")]
            source.close()
        finally:
            server.DB_PATH = old
    inserted = []
    def add(c, table, values):
        columns = list(values)
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT DO NOTHING").format(
            sql.Identifier(table), sql.SQL(',').join(map(sql.Identifier,columns)),
            sql.SQL(',').join(sql.Placeholder() for _ in columns))
        c.execute(query, list(values.values()))
    with psycopg.connect(dsn) as c, c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
        content_path=ROOT/'demo/mvc-v1/content.json'
        content=validate_content(json.loads(content_path.read_text()))
        checksum=hashlib.sha256(content_path.read_bytes()).hexdigest()
        prior=c.execute('SELECT checksum FROM content_snapshots WHERE id=%s',(content['id'],)).fetchone()
        if prior and prior[0]!=checksum:
            raise RuntimeError('Content version changed; publish a new immutable content ID')
        add(c,'content_snapshots',{'id':content['id'],'checksum':checksum,'payload':Jsonb(content),'status':'INTERNAL_DRAFT'})
        for tenant_name in ["school-demo", "school-control"]:
            tenant = fixture_id(tenant_name)
            existing = c.execute("SELECT synthetic FROM tenants WHERE id=%s",(tenant,)).fetchone()
            if existing and existing[0] is not True:
                raise RuntimeError("Refusing to seed a non-synthetic tenant")
            add(c, "tenants", {"id":tenant,"name":"Trường THCS Minh Đức" if tenant_name=='school-demo' else 'Trường THCS Đối chứng',"synthetic":True})
            # Synthetic fixtures opt into the mechanics under test. Shared and
            # production tenants remain disabled until the release gate writes
            # an observed manifest hash through maintenance tooling.
            c.execute("UPDATE boundary_feature_activation SET diagnostics_enabled=true, "
                      "recommendation_enabled=true, graph_imports_enabled=true, updated_at=now() "
                      "WHERE tenant_id=%s", (tenant,))
            people = [("teacher-khtn","Giáo viên KHTN","teacher"),
                      ("teacher-math","Giáo viên Toán","teacher"),
                      ("unassigned","Giáo viên chưa phân lớp","teacher"),
                      ("lead","Tổ trưởng chuyên môn","lead"), ("admin","Quản trị viên","administrator")]
            if tenant_name == "school-control":
                people = [("control-teacher","Giáo viên trường đối chứng","teacher")]
            for subject, name, role in people:
                user = fixture_id(f"{tenant_name}:{subject}")
                add(c,'users',{'tenant_id':tenant,'id':user,'legacy_id':subject,'display_name':name,'role':role})
                add(c,'accounts',{'id':fixture_id(f'account:{subject}'),'issuer':'local-synthetic','subject':subject,
                                 'tenant_id':tenant,'user_id':user,'synthetic':True})
            classes=['class-8a1','class-8a2'] if tenant_name=='school-demo' else ['class-control']
            for cl in classes:
                class_id=fixture_id(cl)
                add(c,'classes',{'tenant_id':tenant,'id':class_id,'legacy_id':cl,'name':cl.replace('class-','').upper(),'school_year':'2026–27','grade':8})
                allowed=['teacher-khtn','teacher-math','lead','admin'] if cl=='class-8a1' else ['teacher-khtn'] if cl=='class-8a2' else ['control-teacher']
                for subject in allowed:
                    user=fixture_id(f'{tenant_name}:{subject}')
                    if subject=='lead':
                        actions=['read','lesson_review','classroom_profile_manage']
                    elif subject=='admin':
                        actions=['classroom_profile_manage']
                    elif subject=='teacher-khtn':
                        actions=['read','evidence','import','assign','instruct','comment','export','lesson_author']
                    else:
                        actions=['read','evidence','import','assign','instruct','comment','export']
                    add(c,'memberships',{'tenant_id':tenant,'id':fixture_id(f'grant:{cl}:{subject}'),'user_id':user,'class_id':class_id,
                        'subject':'Math' if subject=='teacher-math' else 'KHTN',                        'actions':actions,
                        'starts_at':'2026-08-01T00:00:00+07:00','ends_at':'2027-08-01T00:00:00+07:00','granted_by':user})
                subject=allowed[0]
                add(c,'assessment_attempts',{'tenant_id':tenant,'id':fixture_id('attempt:'+cl),'class_id':class_id,
                    'content_id':content['id'],'assessment_version':'mvc-assessment-v1','administered_at':'2026-09-03T08:00:00+07:00',
                    'created_by':fixture_id(f'{tenant_name}:{subject}')})
            for concept_id, name, subject_name, grade in [
                    ('KHTN8.CHEM.UNIT_CONVERSION','Đổi đơn vị đo lường','Hoa',8),
                    ('KHTN8.CHEM.MASS_CONSERVATION','Định luật bảo toàn khối lượng','Hoa',8),
                    ('KHTN8.CHEM.EQUATION_BALANCING','Cân bằng phương trình hóa học','Hoa',8),
                    ('KHTN8.CHEM.MOLE_CONCEPT','Mol và khối lượng mol','Hoa',8),
                    ('KHTN8.CHEM.STOICH','Tính theo phương trình hóa học','Hoa',8),
                    ('KHTN8.CHEM.LIMITING_REACTANT','Chất phản ứng hết','Hoa',8),
                    ('KHTN8.PHYS.FORCE','Lực và biểu diễn lực','Lý',8),
                    ('KHTN8.BIO.PHOTOSYNTHESIS','Quang hợp','Sinh',8)]:
                add(c,'curriculum_concepts',{'tenant_id':tenant,'concept_id':concept_id,'name':name,'subject':subject_name,'grade':grade})
            # The synthetic catalog has an explicit canonical crosswalk so the
            # same reviewed target can be consumed by legacy lesson packets and
            # criterion-level authoring.  Production imports must create and
            # approve their own source-namespace rows.
            reviewer = fixture_id(f'{tenant_name}:{"lead" if tenant_name == "school-demo" else "control-teacher"}')
            c.execute('''INSERT INTO curriculum_taxonomy_crosswalks(
                    tenant_id,source_namespace,source_concept_id,crosswalk_version,
                    concept_id,mapping_version,status,reviewed_by,review_reason,reviewed_at)
                SELECT cc.tenant_id,'canonical',cc.concept_id,1,cc.concept_id,1,'ACTIVE',%s,
                       'Synthetic canonical catalog review',now()
                FROM curriculum_concepts cc
                WHERE cc.tenant_id=%s
                ON CONFLICT(tenant_id,source_namespace,source_concept_id,crosswalk_version) DO NOTHING''',
                (reviewer, tenant))
            for concept_id, prerequisite in [
                    ('KHTN8.CHEM.MASS_CONSERVATION','KHTN8.CHEM.UNIT_CONVERSION'),
                    ('KHTN8.CHEM.EQUATION_BALANCING','KHTN8.CHEM.MASS_CONSERVATION'),
                    ('KHTN8.CHEM.MOLE_CONCEPT','KHTN8.CHEM.UNIT_CONVERSION'),
                    ('KHTN8.CHEM.STOICH','KHTN8.CHEM.MOLE_CONCEPT'),
                    ('KHTN8.CHEM.STOICH','KHTN8.CHEM.EQUATION_BALANCING'),
                    ('KHTN8.CHEM.LIMITING_REACTANT','KHTN8.CHEM.STOICH')]:
                add(c,'curriculum_prerequisites',{'tenant_id':tenant,'concept_id':concept_id,'prerequisite_id':prerequisite})
            packet = {'concepts': [
                _synthetic_lesson_concept('KHTN8.CHEM.MASS_CONSERVATION', 'Định luật bảo toàn khối lượng',
                    'Trong phản ứng kín, tổng khối lượng các chất được bảo toàn.',
                    [('claim-mass', 'Khối lượng các chất phản ứng bằng khối lượng sản phẩm.', 'FACT')]),
                _synthetic_lesson_concept('KHTN8.CHEM.STOICH', 'Tính theo phương trình hóa học',
                    'Dùng tỉ lệ mol để tính khối lượng hoặc thể tích chất trong phản ứng.',
                    [('claim-stoich', 'Tỉ lệ số mol theo phương trình quyết định lượng chất.', 'FACT')]),
            ]}
            c.execute('''INSERT INTO lesson_curriculum_packets(version,sha256,payload,status,reviewer_records,
                valid_from,valid_until) VALUES(%s,%s,%s,'INTERNAL_DRAFT',%s,%s,%s) ON CONFLICT(version) DO NOTHING''',
                ('synthetic-khtn8-v1', hashlib.sha256(json.dumps(packet,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                 Jsonb(packet), Jsonb([{'reviewer':'synthetic-a'},{'reviewer':'synthetic-b'}]),
                 '2026-01-01T00:00:00+07:00','2027-01-01T00:00:00+07:00'))
            for concept in packet['concepts']:
                c.execute('''INSERT INTO lesson_curriculum_concepts(version,concept_id,title,packet)
                    VALUES('synthetic-khtn8-v1',%s,%s,%s) ON CONFLICT(version,concept_id) DO NOTHING''',
                    (concept['concept_id'], concept['title'], Jsonb(concept)))
            rows=roster if tenant_name=='school-demo' else [dict(id=f'ctrl-{i}',external_id=f'CONTROL-00{i}',display_name=f'Học sinh đối chứng {i}',class_id='class-control',seat=i) for i in (1,2)]
            for row in rows:
                student=fixture_id(row['id'])
                student_user=fixture_id(f'{tenant_name}:student:{row["id"]}')
                add(c,'users',{'tenant_id':tenant,'id':student_user,'legacy_id':f'student-{row["id"]}',
                    'display_name':row['display_name'],'role':'student'})
                add(c,'accounts',{'id':fixture_id(f'account:student:{tenant_name}:{row["id"]}'),'issuer':'local-synthetic',
                    'subject':f'student-{row["id"]}','tenant_id':tenant,'user_id':student_user,'synthetic':True})
                add(c,'students',{'tenant_id':tenant,'id':student,'legacy_id':row['id'],'external_id':row['external_id'],
                    'display_name':row['display_name'],'user_id':student_user})
                c.execute('UPDATE students SET user_id=%s WHERE tenant_id=%s AND id=%s AND user_id IS NULL',
                          (student_user,tenant,student))
                add(c,'enrollments',{'tenant_id':tenant,'id':fixture_id('enrollment:'+row['id']),'student_id':student,'class_id':fixture_id(row['class_id']),
                    'seat':row['seat'],'starts_at':'2026-08-01T00:00:00+07:00','ends_at':'2027-08-01T00:00:00+07:00'})
            inserted.append({'tenant':str(tenant),'expected_students':len(rows),'synthetic':True})
    return inserted


if __name__ == '__main__':
    config=json.loads((ROOT/'.local/database.json').read_text())
    dsn=f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}/khtn"
    print(json.dumps({'seed':seed(dsn),'review_status':'No actual curriculum or school approval'}))
