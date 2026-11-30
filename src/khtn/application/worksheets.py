"""Read-only printable materials for a scoped, approved instructional check."""
from uuid import UUID

from khtn.domain import content, instruction
from khtn.domain.errors import require
from khtn.governance.authorization import authorize_processing
from khtn.rendering.worksheet import render_worksheet


def prepare_worksheet(c, actor, check_id, expected_version, settings):
    row = instruction._check_row(c, actor, check_id)
    authorize_processing(c, actor, settings, 'school-instruction', row['class_id'])
    require(row['state'] in {'APPROVED', 'ADMINISTERED', 'REVIEWED'},
            'CHECK_NOT_APPROVED', 'Duyệt bản kiểm tra trước khi tải phiếu học tập.', 409)
    require(row['version'] == expected_version,
            'VERSION_CONFLICT', 'Hoạt động đã thay đổi; mở lại trước khi tải phiếu.', 409)
    # Use the check's pinned snapshot, never whichever assessment is now selected.
    snapshot = content.snapshot(c, row['content_id'], settings.mode == 'synthetic')
    instruction._template(snapshot, row['template_id'], row['concept_id'])
    candidate = c.execute('SELECT state,reasons FROM candidate_items WHERE tenant_id=%s AND id=%s',
                          (actor.tenant_id, row['candidate_id'])).fetchone()
    require(candidate and candidate['state'] in {'SELECTED', 'SUPPORTED'},
            'STALE_CHECK', 'Quyết định ứng viên đã thay đổi; cần đối chiếu lại.', 409)
    for source in candidate['reasons']['direct_evidence'] + candidate['reasons']['positive_evidence']:
        current = c.execute('''SELECT e.current_revision_id,r.status FROM evidence_events e
            JOIN evidence_revisions r ON r.tenant_id=e.tenant_id AND r.id=e.current_revision_id
            WHERE e.tenant_id=%s AND e.id=%s AND e.student_id=%s AND e.class_id=%s''',
            (actor.tenant_id, UUID(source['evidence_id']), row['student_id'], row['class_id'])).fetchone()
        require(current and str(current['current_revision_id']) == source['revision_id']
                and current['status'] == 'APPROVED', 'STALE_CHECK',
                'Minh chứng của hoạt động đã thay đổi; đối chiếu lại trước khi in.', 409)
    return snapshot, row['template_id']


def render_material(snapshot, template_id, audience, *, synthetic):
    html = render_worksheet(snapshot, template_id, include_key=audience == 'teacher')
    if synthetic:
        html = html.replace('<header>', '<header><p>Dữ liệu hư cấu · Phiếu minh họa, chưa được thẩm định chuyên môn.</p>', 1)
    return html.encode('utf-8')
