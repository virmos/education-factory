import { $, api, boot, el, getSession, guarded, vnd } from '/assessment.js';

function masteryBar(value) {
  const wrap = el('div');
  const bar = el('div', '', 'bar');
  bar.style.width = '100%';
  const fill = el('div');
  fill.style.width = `${Math.round(value * 100)}%`;
  fill.style.height = '10px';
  fill.style.borderRadius = '6px';
  fill.style.background = value >= 0.6 ? '#3f9d6d' : value >= 0.3 ? '#e9c46a' : '#e06c4f';
  fill.style.position = 'absolute';
  fill.style.inset = '0 auto 0 0';
  bar.append(fill);
  wrap.append(bar);
  return wrap;
}

function masteryLabel(value) {
  return Number.isFinite(value) ? vnd(value) : 'Chưa có bằng chứng';
}

async function refresh() {
  const classId = $('#class-select').value;
  if (!classId) return;
  const plan = await api(`/analytics/class/${classId}/instructional-plan`);
  const heat = $('#heatmap');
  heat.replaceChildren();
  const table = el('table');
  const head = el('thead');
  const headRow = el('tr');
  for (const title of ['Khái niệm', 'Năng lực trung bình', 'Học sinh yếu']) headRow.append(el('th', title));
  head.append(headRow);
  table.append(head);
  const body = el('tbody');
  for (const row of plan.concept_mastery_summary) {
    const tr = el('tr');
    tr.append(el('td', row.concept_name));
    const cell = el('td');
    if (Number.isFinite(row.average_mastery)) cell.append(masteryBar(row.average_mastery));
    cell.append(el('small', ` ${masteryLabel(row.average_mastery)}`));
    tr.append(cell, el('td', String(row.struggling_student_count)));
    body.append(tr);
  }
  table.append(body);
  heat.append(table);

  const deficiencies = $('#deficiencies');
  deficiencies.replaceChildren();
  for (const item of plan.top_deficiencies) {
    deficiencies.append(el('p', `${item.concept_id} · mức ${item.gap_severity} · ảnh hưởng ${Math.round(item.impacted_percentage * 100)}% học sinh${item.teacher_review_required ? ' · cần giáo viên xem xét' : ''}`));
  }
  const actions = $('#actions');
  actions.replaceChildren();
  for (const item of plan.recommended_instructional_actions || []) {
    const duration = item.suggested_duration_minutes == null ? 'chưa định thời lượng' : `${item.suggested_duration_minutes} phút`;
    actions.append(el('p', `${item.concept_id}: ${item.summary} (${duration} · ${item.intervention_type})`));
  }
}

$('#load-path').addEventListener('click', guarded(async () => {
  const studentId = $('#student-id').value.trim();
  if (!studentId) throw new Error('Nhập mã học sinh.');
  const path = await api(`/analytics/student/${studentId}/learning-path`);
  const root = $('#learning-path');
  root.replaceChildren();
  root.append(el('p', `Tiến bộ tổng thể: ${Number.isFinite(path.overall_progress)
    ? `${Math.round(path.overall_progress * 100)}%` : 'Chưa có bằng chứng'}`));
  if (!path.diagnosed_gaps.length) root.append(el('p', 'Chưa phát hiện thiếu hụt nổi bật.', 'muted'));
  for (const gap of path.diagnosed_gaps) {
    root.append(el('p', `${gap.concept_name} · ${gap.mastery_score == null ? 'Chưa có bằng chứng — cần kiểm tra' : `${Math.round(gap.mastery_score * 100)}%`} · ${gap.evidence_band}${gap.is_bottleneck ? ' · ĐIỂM NGHẼN GỐC' : ''}`));
  }
  for (const item of path.recommended_questions || []) {
    root.append(el('p', `Luyện tập: ${item.title} (${item.purpose})`, 'muted'));
  }
}));

async function ready() {
  const classes = getSession().classes;
  const select = $('#class-select');
  select.replaceChildren();
  for (const item of classes) {
    const option = el('option', item.name);
    option.value = item.id;
    select.append(option);
  }
  select.addEventListener('change', guarded(refresh));
  await refresh();
}

await boot(ready);
