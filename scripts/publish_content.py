"""Verify a concrete review bundle; explicit --publish admits it to the local DB."""
import argparse,json,os
from pathlib import Path
import psycopg
from psycopg.types.json import Jsonb
from khtn.domain.content import validate_content
from khtn.domain.content_publication import digest,verify_files
from khtn.domain.errors import DomainError


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--content',type=Path,required=True);p.add_argument('--reviews',type=Path,required=True)
    p.add_argument('--registry',type=Path,required=True);p.add_argument('--evidence-root',type=Path,required=True)
    p.add_argument('--publish',action='store_true');p.add_argument('--local',action='store_true')
    args=p.parse_args()
    content=validate_content(json.loads(args.content.read_text()))
    reviews=verify_files(content,json.loads(args.reviews.read_text()),json.loads(args.registry.read_text()),args.evidence_root)
    fingerprint=digest(content)
    if args.publish:
        if not args.local:raise SystemExit('Only explicit local publication is supported by this operator command; shared deployment requires its authorized release workflow.')
        config=json.loads(Path('.local/database.json').read_text())
        with psycopg.connect(host='127.0.0.1',port=config['port'],dbname='khtn',user='postgres',password=config['admin_password']) as c:
            existing=c.execute('SELECT checksum,status FROM content_snapshots WHERE id=%s FOR UPDATE',(content['id'],)).fetchone()
            if existing:raise SystemExit('Content ID already exists. Preserve it and submit a new version; do not rewrite reviewed history.')
            c.execute("INSERT INTO content_snapshots(id,checksum,payload,status,reviewer_records) VALUES(%s,%s,%s,'PUBLISHED',%s)",
                      (content['id'],fingerprint,Jsonb(content),Jsonb(reviews)))
    print(json.dumps({'content_id':content['id'],'sha256':fingerprint,'operation':'PUBLISHED_LOCAL' if args.publish else 'VALIDATED_ONLY','mvc_acceptance':'UNMET'}))


if __name__=='__main__':
    try:main()
    except DomainError as error:raise SystemExit(error.code+': '+error.message)
