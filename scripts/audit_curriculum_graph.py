#!/usr/bin/env python3
"""Read-only graph audit by default; quarantine only on explicit operator request."""
import argparse
import json
import os
from pathlib import Path
from uuid import UUID, uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from khtn.domain.curriculum_graph import cycle_report, validate_graph
from khtn.domain.errors import require
from khtn.domain.taxonomy_crosswalk import audit_rows as crosswalk_audit


def audit(c, tenant_id, quarantine=False):
    nodes = [r['concept_id'] for r in c.execute('SELECT concept_id FROM curriculum_concepts WHERE tenant_id=%s', (tenant_id,))]
    edges = [(r['concept_id'],r['prerequisite_id']) for r in c.execute(
        'SELECT concept_id,prerequisite_id FROM curriculum_prerequisites WHERE tenant_id=%s ORDER BY concept_id,prerequisite_id', (tenant_id,))]
    report = cycle_report(nodes, edges)
    mappings = crosswalk_audit(c, tenant_id)
    if quarantine and report:
        c.execute("UPDATE curriculum_graph_guards SET state='QUARANTINED',audit_report=%s,updated_at=now() WHERE tenant_id=%s",
                  (Jsonb(report),tenant_id))
    return {'tenant_id':str(tenant_id),'nodes':len(nodes),'edges':len(edges),'cycles':report,
            'taxonomy_crosswalk': mappings,
            'state':'QUARANTINED' if report else 'VALID','dry_run':not quarantine}


def recover(c, tenant_id, expected_revision, reviewer, replacement, reason, apply=True):
    """Explicit maintenance action; never infer an edge repair or drop history."""
    role=c.execute('SELECT role FROM users WHERE tenant_id=%s AND id=%s AND active', (tenant_id,reviewer)).fetchone()
    require(role is not None and role['role'] in {'lead','administrator'}, 'GRAPH_OWNER_REQUIRED',
            'Cần chủ chương trình rà soát thay thế đồ thị.', 403)
    require(isinstance(reason,str) and 5 <= len(reason.strip()) <= 1000,
            'GRAPH_REVIEW_REQUIRED','Cần lý do thay thế đã rà soát.',422)
    guard=c.execute('SELECT * FROM curriculum_graph_guards WHERE tenant_id=%s FOR UPDATE',(tenant_id,)).fetchone()
    require(guard is not None and guard['state']=='QUARANTINED', 'GRAPH_NOT_QUARANTINED',
            'Đồ thị không ở trạng thái cách ly.',409)
    require(type(expected_revision) is int and guard['revision']==expected_revision,'GRAPH_REVISION_CONFLICT',
            'Phiên bản đồ thị đã thay đổi.',409)
    require(isinstance(replacement,dict) and isinstance(replacement.get('edges'),list)
            and isinstance(replacement.get('source_ref'),dict) and bool(replacement['source_ref']),
            'GRAPH_REVIEW_REQUIRED','Cần đầy đủ quan hệ và nguồn đã rà soát.',422)
    nodes=[r['concept_id'] for r in c.execute('SELECT concept_id FROM curriculum_concepts WHERE tenant_id=%s',(tenant_id,))]
    edges=replacement['edges']
    validate_graph(nodes,edges)
    if not apply:
        return {'tenant_id':str(tenant_id),'state':'QUARANTINED','revision':expected_revision,
                'replacement_valid':True,'dry_run':True}
    # One SERIALIZABLE transaction: other readers never observe the intermediate
    # VALID marker or partially replaced edges. Existing triggers stay enabled.
    c.execute("UPDATE curriculum_graph_guards SET state='VALID',audit_report='[]',updated_at=now() WHERE tenant_id=%s",(tenant_id,))
    c.execute('DELETE FROM curriculum_prerequisites WHERE tenant_id=%s',(tenant_id,))
    if edges:
        with c.cursor() as cursor:
            cursor.executemany('INSERT INTO curriculum_prerequisites VALUES(%s,%s,%s)',[(tenant_id,a,b) for a,b in edges])
    final=c.execute('SELECT revision,state FROM curriculum_graph_guards WHERE tenant_id=%s',(tenant_id,)).fetchone()
    c.execute("INSERT INTO audit_events(tenant_id,id,actor_id,request_id,action,target_id,outcome,detail) "
              "VALUES(%s,%s,%s,%s,'GRAPH_QUARANTINE_RECOVERY',%s,'SUCCESS',%s)",
              (tenant_id,uuid4(),reviewer,uuid4(),str(tenant_id),Jsonb({'reason':reason.strip(),
                'from_revision':expected_revision,'to_revision':final['revision'],
                'previous_report':guard['audit_report'],'replacement':replacement})))
    return {'tenant_id':str(tenant_id),**final,'dry_run':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tenant',type=UUID,required=True)
    parser.add_argument('--quarantine',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--replacement',type=Path)
    parser.add_argument('--reviewer',type=UUID)
    parser.add_argument('--expected-revision',type=int)
    parser.add_argument('--reason')
    parser.add_argument('--apply-replacement',action='store_true')
    args=parser.parse_args()
    if args.apply_replacement and not args.replacement:
        parser.error('--apply-replacement requires --replacement')
    if args.replacement and (args.quarantine or args.reviewer is None or args.expected_revision is None or not args.reason):
        parser.error('replacement requires reviewer, expected revision and reason; cannot combine with quarantine')
    # No credential values or DSNs enter output.
    with args.output.open('x') as target:
        with psycopg.connect(os.environ['KHTN_MIGRATION_DATABASE_URL'],row_factory=dict_row) as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL SERIALIZABLE')
            c.execute("SET LOCAL statement_timeout='30s'")
            if args.replacement:
                report=recover(c,args.tenant,args.expected_revision,args.reviewer,
                               json.loads(args.replacement.read_text()),args.reason,args.apply_replacement)
            else:
                report=audit(c,args.tenant,args.quarantine)
        json.dump(report,target,indent=2)
    print(json.dumps({'output':str(args.output),'state':report['state'],'dry_run':report['dry_run']}))


if __name__=='__main__':
    main()
