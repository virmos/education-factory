"""Print materials must come from a scoped, current, approved check."""
import hashlib
from html.parser import HTMLParser
from uuid import uuid4

import psycopg
import pytest

from .conftest import login
from .test_evidence import post
from .test_import_transactions import preview, commit
from .test_instructional_workflows import create_run


class SheetParser(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.meta = {}
        self.text = []
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'meta':
            self.meta[attrs.get('name')] = attrs.get('content')
    def handle_data(self, text):
        self.text.append(text)


def check_fixture(client):
    login(client)
    commit(client, preview(client))
    run, _ = create_run(client)
    candidate = next(i for i in run['items'] if i['concept_id'] == 'volume')
    assert post(client, f"/candidate-runs/{run['id']}/candidates/{candidate['id']}/decision",
                {'expected_version': 1, 'decision': 'SELECT'}).status_code == 200
    response = post(client, '/instructional-checks', {
        'run_id': run['id'], 'candidate_id': candidate['id'],
        'purpose': 'EXPLORATORY_PRACTICE', 'template_id': 'volume-check-v1'})
    assert response.status_code == 200
    return response.json(), candidate


def test_approved_print_pair_has_pinned_content_and_no_student_answers(pg_app):
    client, app, dsn = pg_app
    check, _ = check_fixture(client)
    path = f"/api/v1/instructional-checks/{check['id']}/worksheet"
    draft = client.get(path, params={'version':1})
    assert draft.status_code == 409 and draft.json()['error']['code'] == 'CHECK_NOT_APPROVED'
    assert post(client, f"/instructional-checks/{check['id']}/approve", {'expected_version':1}).status_code == 200
    student = client.get(path, params={'version':2})
    teacher = client.get(path, params={'version':2,'audience':'teacher'})
    assert student.status_code == teacher.status_code == 200
    a,b = SheetParser(student.text), SheetParser(teacher.text)
    assert a.meta['mvc-content-sha256'] == b.meta['mvc-content-sha256']
    assert a.meta['mvc-template-id'] == b.meta['mvc-template-id'] == 'volume-check-v1'
    answers = [i['answer_key'] for i in [*check['items'],check['follow_up']]]
    assert all(x not in ''.join(a.text) for x in answers)
    assert all(x in ''.join(b.text) for x in answers)
    assert 'hư cấu' in student.text and 'hư cấu' in teacher.text
    assert 'attachment;' in student.headers['content-disposition']
    assert student.headers['x-artifact-sha256'] == hashlib.sha256(student.content).hexdigest()
    assert client.get(path, params={'version':2}).content == student.content
    assert client.get(path, params={'version':1}).status_code == 409
    assert client.get(path, params={'version':2,'audience':'both'}).status_code == 422
    assert client.get(f'/api/v1/instructional-checks/{uuid4()}/worksheet',params={'version':2}).status_code == 404
    before = client.get(f"/api/v1/instructional-checks/{check['id']}").json()
    assert before['state']=='APPROVED' and before['version']==2 and before['attendance']==[]
    login(client,'unassigned')
    assert client.get(path,params={'version':2}).status_code == 404
    login(client,'control-teacher')
    assert client.get(path,params={'version':2}).status_code == 404


@pytest.mark.parametrize('changed', ['evidence','content'])
def test_stale_source_and_revoked_content_block_print_materials(pg_app, changed):
    client, app, dsn = pg_app
    check, candidate = check_fixture(client)
    assert post(client, f"/instructional-checks/{check['id']}/approve", {'expected_version':1}).status_code == 200
    path=f"/api/v1/instructional-checks/{check['id']}/worksheet?version=2"
    assert client.get(path).status_code == 200
    evidence_id=candidate['reasons']['direct_evidence'][0]['evidence_id']
    if changed == 'evidence':
        revoked=post(client, f'/evidence/{evidence_id}/revoke',
                     {'expected_version':1,'reason':'Thu hồi minh chứng hư cấu để kiểm thử.'})
        assert revoked.status_code == 200
    else:
        content_id=client.get(f"/api/v1/instructional-checks/{check['id']}").json()['content_id']
        with psycopg.connect(dsn) as c:
            c.execute("UPDATE content_snapshots SET status='REVOKED' WHERE id=%s",(content_id,))
    stale=client.get(path)
    assert stale.status_code == 409
    assert stale.json()['error']['code'] == ('STALE_CHECK' if changed=='evidence' else 'CONTENT_UNAVAILABLE')
