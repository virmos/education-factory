#!/usr/bin/env python3
"""Read a worker-produced proposal on the real teacher page; synthetic only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.integration._data_harness import pg, serve  # noqa: E402
from tests.integration._assessment import create_question, create_assignment, question_body, submit  # noqa: E402
from tests.integration.conftest import login  # noqa: E402
from tests.integration.test_ai_upgrade_receipts import TENANT, POLICY  # noqa: E402
from tests.unit.test_ai_upgrade_authoring import semantic_rubric  # noqa: E402
from tests.unit.test_ai_upgrade_proposals import proposed  # noqa: E402
from khtn.worker import run_scoring_once  # noqa: E402
from khtn.application.scoring_worker import run_proposal_once  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir', required=True, type=Path)
    out = parser.parse_args().evidence_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    session = 'ai-review-' + uuid4().hex[:10]

    def browser(*args):
        result = subprocess.run(['agent-browser', '--session', session, *args], capture_output=True, text=True, timeout=40)
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)
        return result.stdout.strip()

    with pg() as (client, app, _):
        app.state.settings = app.state.settings.model_copy(update={
            'assessment_proposal_scoring_enabled': True, 'assessment_model_scoring_enabled': True,
            'library_provider_url': 'https://fixture.invalid', 'library_provider_model': POLICY['model_id']})
        login(client)
        body = question_body()
        body['rubric'] = semantic_rubric()
        manual = body['rubric']['criteria'][1]
        manual['evaluator_kind'] = 'HUMAN_ONLY'
        manual.pop('score_basis')
        manual.pop('score_levels')
        q = create_question(client, body)
        assignment = create_assignment(client, q['id'])
        login(client, 'student-stu-001')
        response = submit(client, assignment['id'], q['id'], 'Khối lượng được bảo toàn trong bình kín.')
        assert response.status_code == 201
        queued = run_scoring_once(app.state.db, app.state.settings, TENANT)
        assert queued['state'] == 'PROPOSAL_QUEUED'

        def provider(request):
            return httpx.Response(200, json={'model': POLICY['model_id'], 'choices': [{
                'finish_reason': 'stop', 'message': {'content': json.dumps({'proposals': [proposed('crit_law')]})}}]})

        assert run_proposal_once(app.state.db, app.state.settings, TENANT, transport=httpx.MockTransport(provider))['state'] == 'READY'
        with serve(app) as origin:
            try:
                browser('open', origin + '/teacher_review.html')
                browser('select', '#account', 'teacher-khtn')
                browser('focus', '#login-button')
                browser('press', 'Enter')
                browser('wait', '--text', 'Xem đề xuất và bằng chứng')
                browser('eval', '''window.__trace=[];const f=window.fetch;window.fetch=async(...a)=>{
                  const r=await f(...a);if(String(a[0]).includes('assessment-proposal-runs'))window.__trace.push({
                    path:String(a[0]),status:r.status,body:await r.clone().json()});return r;};true''')
                browser('focus', '#proposal-queue article button')
                browser('press', 'Enter')
                browser('wait', '--text', 'Tổng điểm: chưa chấm đủ')
                text = browser('get', 'text', '#proposal-queue')
                assert 'Điểm đề xuất: 5 / 5' in text, text
                assert 'Chưa chấm · cần giáo viên xem xét' in text, text
                assert 'Khối lượng được bảo toàn trong bình kín.' in text
                browser('screenshot', '--full', str(out / 'review.png'))
                trace = json.loads(browser('eval', 'window.__trace'))
                assert trace[0]['status'] == 200
                assert trace[0]['body']['total_ticks'] is None
                assert [c['proposed_ticks'] for c in trace[0]['body']['criteria']] == [500, None]
                for cid, points, explanation in [
                    ('crit_law', '5', 'Đã giải thích bảo toàn khối lượng trong bình kín.'),
                    ('crit_apply', '0', 'Chưa có nội dung vận dụng trong bài làm.'),
                ]:
                    prefix = f'[data-decision-criterion="{cid}"] '
                    browser('fill', prefix + '[data-decision-points]', points)
                    browser('fill', prefix + '[data-decision-reasoning]', explanation)
                    if cid == 'crit_law':
                        browser('fill', prefix + '[data-decision-quote]', 'Khối lượng được bảo toàn trong bình kín.')
                    else:
                        browser('select', prefix + '[data-decision-evidence]', 'UNAVAILABLE')
                browser('fill', '[data-decision-feedback]', 'Giải thích đúng; cần bổ sung vận dụng.')
                browser('fill', '[data-decision-reason]', 'Đã kiểm tra bài làm theo từng tiêu chí.')
                browser('focus', '[data-proposal-decision] button[type="submit"]')
                browser('press', 'Enter')
                browser('wait', '--text', 'Đã công bố điểm 5. Phiên bản quyết định 1.')
                browser('screenshot', '--full', str(out / 'published.png'))
                trace = json.loads(browser('eval', 'window.__trace'))
                published = [r for r in trace if r['path'].endswith('/decision')]
                assert len(published) == 1 and published[0]['status'] == 200
                assert published[0]['body']['evidence_revision'] == 1
                learner = client.get('/api/v1/submissions/' + response.json()['submission_id'])
                assert learner.status_code == 200, learner.text
                assert learner.json()['evaluation']['total_score'] == 5
                browser('focus', '#proposal-queue article > button')
                browser('press', 'Enter')
                browser('wait', '--text', 'Điểm đã công bố: 5')
                assert 'phiên bản 1' in browser('get', 'text', '[data-current-decision]')
                browser('screenshot', '--full', str(out / 'reopened-decision.png'))
                (out / 'learner.json').write_text(json.dumps(learner.json(), ensure_ascii=False, indent=2))
                # A class transition must clear the prior learner answer/card.
                options = json.loads(browser('eval', 'Array.from(document.querySelector("#class-select").options).map(o=>o.value)'))
                if len(options) > 1:
                    browser('select', '#class-select', options[1])
                    browser('wait', '--text', 'Chưa có lượt đề xuất trong lớp này.')
                    assert 'Khối lượng được bảo toàn trong bình kín.' not in browser('get', 'text', '#proposal-queue')
                errors = browser('errors')
                assert not errors, errors
                (out / 'readback.json').write_text(json.dumps({'text': text, 'trace': trace, 'errors': errors,
                    'console': browser('console'), 'environment': 'ISOLATED_SYNTHETIC'}, ensure_ascii=False, indent=2))
            finally:
                browser('close')
    print('Teacher proposal browser readback passed.')


if __name__ == '__main__':
    main()
