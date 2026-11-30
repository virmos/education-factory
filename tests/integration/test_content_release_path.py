import json
import psycopg
from psycopg.types.json import Jsonb
import pytest
from .conftest import login
from tests.unit.test_content_contract import draft
from tests.unit.test_content_publication import records
from khtn.domain.content_publication import digest


def test_published_content_requires_live_review_and_cannot_be_rewritten(pg_app):
    client,app,dsn=pg_app;login(client)
    content=draft();content['id']='fixture-publication-only';reviews=records(content)
    with psycopg.connect(dsn) as c:
        c.execute("INSERT INTO content_snapshots(id,checksum,payload,status,reviewer_records) VALUES(%s,%s,%s,'PUBLISHED',%s)",
                  (content['id'],digest(content),Jsonb(content),Jsonb(reviews)))
        invalid={**content,'id':'fixture-no-review'}
        c.execute("INSERT INTO content_snapshots(id,checksum,payload,status) VALUES(%s,%s,%s,'PUBLISHED')",
                  (invalid['id'],digest(invalid),Jsonb(invalid)))
    listed=client.get('/api/v1/content').json()
    assert {c['id'] for c in listed['items']}=={'mvc-content-draft-v1','fixture-publication-only'}
    assert listed['unavailable']==[{'id':'fixture-no-review','reason':'CONTENT_REVIEW_REQUIRED'}]
    for sql in ["UPDATE content_snapshots SET payload='{}' WHERE id='fixture-publication-only'",
                "UPDATE content_snapshots SET reviewer_records='[]' WHERE id='fixture-publication-only'",
                "DELETE FROM content_snapshots WHERE id='fixture-publication-only'"]:
        with pytest.raises(psycopg.errors.RaiseException):
            with psycopg.connect(dsn) as c:c.execute(sql)
    with psycopg.connect(dsn) as c:c.execute("UPDATE content_snapshots SET status='REVOKED' WHERE id='fixture-publication-only'")
    listed=client.get('/api/v1/content').json();assert [c['id'] for c in listed['items']]==['mvc-content-draft-v1']
