import { el, getSession } from '/assessment.js';

function decisionForm(view, isCurrent, onSaved) {
  const form = el('form'); form.dataset.proposalDecision = '';
  form.append(el('h4', 'Quyết định của giáo viên'), el('p', `Phiên bản quyết định hiện tại: ${view.decision_revision}. Điền điểm và giải thích cho tất cả tiêu chí.`));
  const inputs = [];
  function field(root, label, tag = 'textarea') {
    const input = el(tag); input.required = true;
    const wrap = el('label', label, 'field'); wrap.append(input); root.append(wrap); return input;
  }
  for (const criterion of view.criteria) {
    const section = el('fieldset'); section.append(el('legend', criterion.name || criterion.criterion_id));
    section.dataset.decisionCriterion = criterion.criterion_id;
    const points = field(section, 'Điểm giáo viên quyết định', 'input');
    points.type = 'number'; points.min = '0'; points.max = String(criterion.maximum_ticks / view.tick_scale);
    points.step = String(1 / view.tick_scale); points.dataset.decisionPoints = '';
    const action = field(section, 'Minh chứng', 'select'); action.dataset.decisionEvidence = '';
    for (const [id, label] of [['GROUNDED', 'Trích dẫn từ bài làm'], ['UNAVAILABLE', 'Không có trích dẫn phù hợp']]) {
      const option = el('option', label); option.value = id; action.append(option);
    }
    const quote = field(section, 'Trích dẫn đã kiểm tra'); quote.dataset.decisionQuote = '';
    action.addEventListener('change', () => { quote.required = action.value === 'GROUNDED'; quote.disabled = !quote.required; });
    const reasoning = field(section, 'Giải thích quyết định'); reasoning.minLength = 5; reasoning.dataset.decisionReasoning = '';
    inputs.push({ criterion, points, action, quote, reasoning }); form.append(section);
  }
  const feedback = field(form, 'Nhận xét gửi học sinh'); feedback.minLength = 5; feedback.dataset.decisionFeedback = '';
  const reason = field(form, 'Lý do xác nhận hoặc sửa quyết định'); reason.minLength = 5; reason.maxLength = 500; reason.dataset.decisionReason = '';
  const submit = el('button', 'Xác nhận và công bố điểm'); submit.type = 'submit'; form.append(submit);
  const notice = el('p'); notice.setAttribute('role', 'status'); form.append(notice);
  let pending = null;
  form.addEventListener('submit', async event => {
    event.preventDefault(); if (!isCurrent()) return;
    const body = { expected_packet_sha256: view.packet_sha256, expected_revision: view.decision_revision,
      criteria: inputs.map(({ criterion, points, action, quote, reasoning }) => ({
        criterion_id: criterion.criterion_id, score_ticks: Math.round(Number(points.value) * view.tick_scale),
        evidence_action: action.value, evidence_quote: action.value === 'GROUNDED' ? quote.value : '', reasoning: reasoning.value,
      })), feedback: feedback.value, reason: reason.value };
    const serialized = JSON.stringify(body);
    if (!pending || pending.body !== serialized) pending = {body: serialized, key: crypto.randomUUID()};
    submit.disabled = true;
    try {
      const response = await fetch('/api/v2/assessment-proposal-runs/' + encodeURIComponent(view.run_id) + '/decision', {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': getSession()?.csrf_token || '', 'Idempotency-Key': pending.key}, body: pending.body,
      });
      const result = await response.json(); if (!isCurrent()) return;
      if (!response.ok) throw new Error(result.error?.message || 'Không thể công bố điểm.');
      form.replaceChildren(el('p', `Đã công bố điểm ${result.total_score}. Phiên bản quyết định ${result.evidence_revision}.`));
      onSaved(result);
    } catch (error) { if (isCurrent()) { notice.textContent = error.message; submit.disabled = false; } }
  });
  return form;
}

const STATES = { QUEUED: 'Đang chờ', RUNNING: 'Đang xử lý', RETRY: 'Đang thử lại', READY: 'Có đề xuất',
  REVIEWABLE: 'Cần giáo viên xem xét', INCOMPLETE: 'Chưa chấm đủ', BLOCKED: 'Cần xử lý', FAILED: 'Xử lý không thành công', CANCELLED: 'Đã hủy' };

async function read(path) {
  const response = await fetch('/api/v2/assessment-proposal-runs' + path);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error?.message || 'Không tải được đề xuất.');
  return body;
}

export function proposalReview(root) {
  let generation = 0;
  let currentClass = '';
  let offset = 0;
  async function refresh(classId, page = 0) {
    currentClass = classId; offset = page;
    const token = ++generation;
    root.replaceChildren();
    if (!classId) return;
    root.append(el('p', 'Đang tải đề xuất…'));
    try {
      const data = await read('?' + new URLSearchParams({ class_id: classId, offset: String(page), limit: '25' }));
      if (token !== generation || data.class_id !== currentClass) return;
      root.replaceChildren();
      root.append(el('p', 'Đề xuất của mô hình và quyết định của giáo viên được hiển thị riêng. Trích dẫn đúng vị trí không có nghĩa nhận định đã đúng.', 'hint'));
      if (!data.items.length) root.append(el('p', 'Chưa có lượt đề xuất trong lớp này.'));
      for (const item of data.items) {
        const card = el('article', '', 'card');
        card.append(el('h3', item.question_title), el('p', STATES[item.state] || 'Chưa xác định trạng thái'));
        const detail = el('div');
        const open = el('button', 'Xem đề xuất và bằng chứng'); open.type = 'button';
        open.addEventListener('click', async () => {
          open.disabled = true; detail.replaceChildren(el('p', 'Đang tải…'));
          try {
            const view = await read('/' + encodeURIComponent(item.run_id));
            if (token !== generation || classId !== currentClass) return;
            detail.replaceChildren(el('p', STATES[view.state] || 'Chưa xác định trạng thái'));
            const decision = view.current_decision;
            if (decision) {
              const published = el('section'); published.dataset.currentDecision = '';
              published.append(el('h4', `Quyết định giáo viên · phiên bản ${decision.revision}`),
                el('p', decision.state === 'RETRACTED' ? 'Đã thu hồi · không dùng làm điểm hiện tại' : `Điểm đã công bố: ${decision.total_score}`),
                el('p', decision.feedback));
              for (const row of decision.criteria) {
                const name = view.criteria.find(c => c.criterion_id === row.criterion_id)?.name || row.criterion_id;
                published.append(el('p', `${name}: ${row.awarded_points}`), el('p', row.reasoning));
              }
              detail.append(published);
            }
            detail.append(el('h4', decision ? 'Đề xuất gốc của mô hình · lưu để đối chiếu' : 'Đề xuất của mô hình · chưa công bố'));
            detail.append(el('p', view.total_ticks === null ? 'Tổng điểm: chưa chấm đủ' : `Tổng điểm đề xuất: ${view.total_ticks / view.tick_scale}`));
            detail.append(el('h4', 'Bài làm đã chốt'), el('p', view.answer));
            for (const criterion of view.criteria) {
              const row = el('section'); row.dataset.proposalCriterion = criterion.criterion_id;
              row.append(el('h4', criterion.name || criterion.criterion_id), el('p', criterion.proposed_ticks === null
                ? 'Chưa chấm · cần giáo viên xem xét' : `Điểm đề xuất: ${criterion.proposed_ticks / view.tick_scale} / ${criterion.maximum_ticks / view.tick_scale}`));
              if (criterion.proposal?.justification) row.append(el('p', criterion.proposal.justification));
              for (const id of [...new Set([...(criterion.evidence_ref_ids || []), ...(criterion.proposal?.counterevidence_ref_ids || [])])]) {
                const ref = view.evidence_refs[id];
                if (ref?.kind === 'ANSWER_SPAN') row.append(el('blockquote', ref.quote));
                else if (ref?.kind === 'ANSWER_SCOPE') row.append(el('p', 'Nhận định thiếu nội dung dựa trên toàn bài làm.'));
              }
              if (criterion.findings?.length) row.append(el('p', 'Có vấn đề cần kiểm tra trước khi quyết định điểm.'));
              row.append(el('p', 'Bằng chứng và nhận định chưa được giáo viên xác nhận.', 'hint'));
              detail.append(row);
            }
            if (view.validator_version && view.criteria.length) detail.append(decisionForm(view,
              () => token === generation && classId === currentClass,
              () => { open.textContent = 'Tải quyết định vừa công bố'; }));
          } catch (error) {
            if (token === generation) detail.replaceChildren(el('p', error.message));
          } finally { if (token === generation) open.disabled = false; }
        });
        card.append(open, detail); root.append(card);
      }
      for (const [label, next, enabled] of [['Trang trước', offset - 25, offset > 0], ['Trang sau', offset + 25, data.has_more]]) {
        const button = el('button', label); button.type = 'button'; button.disabled = !enabled;
        button.addEventListener('click', () => refresh(currentClass, next)); root.append(button);
      }
      const reload = el('button', 'Tải lại đề xuất'); reload.type = 'button';
      reload.addEventListener('click', () => refresh(currentClass, 0)); root.append(reload);
    } catch (error) {
      if (token === generation) root.replaceChildren(el('p', error.message));
    }
  }
  return { refresh };
}
