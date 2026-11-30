import { $, api, boot, el, getSession, guarded } from '/assessment.js';
import { renderHighlightedText } from '/unicode_anchor.mjs';

function evidenceAnchors(criteriaScores) {
  return (criteriaScores || [])
    .map((criterion) => criterion.evidence_anchor)
    .filter((anchor) => anchor && Number.isInteger(anchor.start) && Number.isInteger(anchor.end));
}

const AUTOSAVE_MS = 15000;
let currentAssignment = null;
let loadSequence = 0;
const dirty = new Map();
const keys = new Map();

const saveState = $('#save-state');
if (saveState) {
  saveState.setAttribute('role', 'status');
  saveState.setAttribute('aria-live', 'polite');
}

const actorId = () => getSession()?.user?.id || 'anonymous';
const storageKey = (assignmentId, questionId) => `khtn-draft-${actorId()}-${assignmentId}:${questionId}`;
const draftKey = (assignmentId, questionId) => `${assignmentId}:${questionId}`;

function clearOtherActorDrafts() {
  const prefix = `khtn-draft-${actorId()}-`;
  for (const key of Object.keys(localStorage)) {
    if (key.startsWith('khtn-draft-') && !key.startsWith(prefix)) localStorage.removeItem(key);
  }
}

function idempotencyKey(assignmentId, questionId) {
  const id = `${assignmentId}:${questionId}`;
  if (!keys.has(id)) keys.set(id, crypto.randomUUID());
  return keys.get(id);
}

function formulaPreview(text) {
  const escaped = text
    .replace(/[&<>]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[ch]))
    .replace(/\$\$?([^$]+)\$\$?/g, '<em>$1</em>')
    .replace(/_([A-Za-z0-9]+)/g, '<sub>$1</sub>')
    .replace(/\^([A-Za-z0-9+-]+)/g, '<sup>$1</sup>');
  return escaped;
}

function renderQuestion(question) {
  const assignmentId = currentAssignment.id;
  const card = el('article', '', 'card');
  card.dataset.question = question.id;
  card.append(el('h2', question.title), el('p', question.prompt));
  card.append(el('span', `${question.concept_id} · ${question.difficulty_level}`, 'badge'));
  const label = el('label', 'Câu trả lời của em', 'field');
  const area = el('textarea');
  const startedAt = Date.now();
  area.maxLength = 20000;
  area.value = currentAssignment.drafts?.[question.id]
    || localStorage.getItem(storageKey(assignmentId, question.id)) || '';
  area.addEventListener('input', () => {
    dirty.set(draftKey(assignmentId, question.id), area.value);
    $('#save-state').textContent = 'Đang có thay đổi chưa lưu…';
    $('#save-state').className = 'badge warn';
  });
  if (['MCQ', 'TRUE_FALSE'].includes(question.question_type)) {
    const choices = el('fieldset');
    choices.append(el('legend', 'Chọn câu trả lời'));
    for (const choice of question.choices || []) {
      const option = el('label', '', 'row');
      const radio = el('input');
      radio.type = 'radio';
      radio.name = `choice-${question.id}`;
      radio.value = choice.id;
      radio.checked = area.value === choice.id;
      radio.addEventListener('change', () => {
        area.value = choice.id;
        area.dispatchEvent(new Event('input'));
      });
      option.append(radio, el('span', choice.text));
      choices.append(option);
    }
    card.append(choices);
  } else {
    label.append(area);
    card.append(label);
  }
  const preview = el('div', '', 'muted');
  preview.innerHTML = formulaPreview(area.value);
  area.addEventListener('input', () => { preview.innerHTML = formulaPreview(area.value); });
  card.append(el('p', 'Xem trước công thức:', 'hint'), preview);
  const row = el('div', '', 'row');
  const save = el('button', 'Lưu nháp ngay');
  save.addEventListener('click', guarded(() => saveDraft(assignmentId, question.id, area.value)));
  const submit = el('button', 'Nộp bài', 'primary');
  submit.dataset.action = 'submit';
  submit.addEventListener('click', guarded(async () => {
    await saveDraft(assignmentId, question.id, area.value);
    const response = await api(`/assignments/${assignmentId}/submit`, {
      question_id: question.id,
      answer_text: area.value,
      idempotency_key: idempotencyKey(assignmentId, question.id),
      response_duration_seconds: Math.max(0, Math.round((Date.now() - startedAt) / 1000)),
    });
    if (currentAssignment?.id !== assignmentId) return;
    $('#notice').textContent = response.replayed ? 'Bài đã được nộp trước đó. Hệ thống trả lại đúng phiếu cũ.' : 'Đã nộp bài. Đang chờ chấm điểm.';
    submit.disabled = true;
    await pollStatus(question.id);
  }));
  row.append(save, submit);
  card.append(row);
  const status = el('div', '', 'status-box');
  card.append(status);
  return card;
}

async function saveDraft(assignmentId, questionId, text) {
  localStorage.setItem(storageKey(assignmentId, questionId), text);
  await api(`/assignments/${assignmentId}/draft`, { question_id: questionId, draft_text: text });
  const id = draftKey(assignmentId, questionId);
  if (dirty.get(id) === text) {
    dirty.delete(id);
    if (currentAssignment?.id === assignmentId) {
      const stamp = new Date().toLocaleTimeString('vi-VN');
      $('#save-state').textContent = `Đã lưu nháp lúc ${stamp}`;
      $('#save-state').className = 'badge';
    }
  }
}

async function pollStatus(questionId) {
  if (!currentAssignment) return;
  const box = document.querySelector(`[data-question="${questionId}"] .status-box`);
  if (!box) return;
  const assignmentId = currentAssignment.id;
  const sequence = loadSequence;
  const status = await api(`/assignments/${assignmentId}/status?question_id=${questionId}`);
  if (sequence !== loadSequence || assignmentId !== currentAssignment?.id) return;
  const submitButton = box.closest('[data-question]')?.querySelector('[data-action="submit"]');
  if (submitButton && status.status !== 'NOT_SUBMITTED') submitButton.disabled = true;
  box.replaceChildren();
  const text = { NOT_SUBMITTED: 'Chưa nộp', QUEUED: 'Đang chờ chấm', SCORING: 'Đang chấm điểm', SCORED: 'Đã chấm', SCORING_DELAYED: 'Chấm bị trễ — đang thử lại' }[status.status] || status.status;
  box.append(el('span', text, 'badge'));
  if (status.evaluation) {
    const evaluation = status.evaluation;
    box.append(el('p', `Điểm: ${evaluation.total_score}/${evaluation.max_score} · độ tin cậy ${evaluation.confidence_score}`));
    box.append(el('p', evaluation.feedback_text, 'muted'));
    if (evaluation.detected_misconceptions?.length) box.append(el('p', 'Cần xem lại: ' + evaluation.detected_misconceptions.join(', '), 'muted'));
    const highlighted = el('blockquote', '', 'muted');
    renderHighlightedText(highlighted, status.answer_text || '', evidenceAnchors(evaluation.criteria_scores));
    box.append(highlighted);
    for (const criterion of evaluation.criteria_scores || []) {
      if (criterion.evidence_quote) box.append(el('p', `Trích dẫn: ${criterion.evidence_quote}`, 'hint'));
    }
  }
}

async function loadVariant(assignmentId) {
  try {
    return await api(`/assessment-variants/assigned/${assignmentId}`);
  } catch (error) {
    return null;
  }
}

function variantPanel() {
  let root = $('#variant-panel');
  if (!root) {
    root = el('section', '', 'card');
    root.id = 'variant-panel';
    root.hidden = true;
    const questions = $('#questions');
    questions.parentNode.insertBefore(root, questions);
  }
  return root;
}

function renderVariantPanel(view) {
  const root = variantPanel();
  if (!view) {
    root.hidden = true;
    root.replaceChildren();
    return;
  }
  root.hidden = false;
  root.replaceChildren();
  root.dataset.variantId = view.variant_id;
  root.dataset.assignmentId = view.assignment_id;
  root.dataset.variantRevision = String(view.variant_revision);
  root.dataset.objectiveText = view.content.objective_text;
  root.dataset.scaffoldText = view.content.scaffold_text;
  root.append(el('h2', `Biến thể ${view.content.level} · ${view.content.scaffold}`),
             el('p', view.content.objective_text),
             el('p', `Hướng dẫn: ${view.content.scaffold_text}`),
             el('p', `Gợi ý: ${(view.content.hint_texts || []).join(' | ')}`),
             el('p', `Luyện tập: ${(view.content.practice_texts || []).join(' | ')}`),
             el('span', `Thời lượng ${view.content.time_allowance_minutes} phút`, 'badge'));
}

async function loadAssignment(assignmentId) {
  const token = ++loadSequence;
  currentAssignment = null;
  $('#questions').replaceChildren();
  renderVariantPanel(null);
  const assignment = await api(`/student/assignments/${assignmentId}`);
  if (token !== loadSequence) return;
  const drafts = {};
  for (const question of assignment.questions) {
    const saved = await api(`/assignments/${assignmentId}/draft?question_id=${question.id}`);
    if (token !== loadSequence) return;
    if (saved?.draft_text) drafts[question.id] = saved.draft_text;
  }
  const variant = await loadVariant(assignmentId);
  if (token !== loadSequence) return;
  currentAssignment = { ...assignment, drafts, clockStarted: performance.now(),
    remainingMs: assignment.deadline ? Math.max(0, Date.parse(assignment.deadline) - Date.parse(assignment.server_now)) : null };
  renderVariantPanel(variant);
  const root = $('#questions');
  root.replaceChildren();
  const timer = el('p', '', 'badge');
  timer.id = 'attempt-time';
  root.append(timer);
  updateTimer();
  for (const question of assignment.questions) {
    if (token !== loadSequence) return;
    root.append(renderQuestion(question));
    await pollStatus(question.id);
  }
}

function updateTimer() {
  const timer = $('#attempt-time');
  if (!timer || !currentAssignment) return;
  if (currentAssignment.remainingMs === null) {
    timer.textContent = 'Bài tập không giới hạn thời gian.';
    return;
  }
  const seconds = Math.max(0, Math.ceil((currentAssignment.remainingMs - (performance.now() - currentAssignment.clockStarted)) / 1000));
  timer.textContent = seconds ? `Thời gian còn lại: ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}` : 'Đã hết thời gian làm bài.';
  if (!seconds) {
    for (const control of document.querySelectorAll('#questions button, #questions input, #questions textarea')) control.disabled = true;
  }
}
setInterval(updateTimer, 1000);

async function refresh() {
  clearOtherActorDrafts();
  const list = await api('/student/assignments');
  const select = $('#assignment');
  select.replaceChildren();
  const root = $('#questions');
  if (!list.items.length) {
    root.replaceChildren();
    const empty = el('p', 'Chưa có bài tập nào được giao cho em.', 'muted');
    empty.dataset.empty = 'true';
    const reload = el('button', 'Tải lại danh sách bài tập');
    reload.type = 'button';
    reload.dataset.recovery = 'assignments-reload';
    reload.addEventListener('click', guarded(refresh));
    root.append(empty, reload);
    return;
  }
  for (const item of list.items) {
    const option = el('option', `${item.title} (${item.questions.length} câu)`);
    option.value = item.id;
    select.append(option);
  }
  await loadAssignment(list.items[0].id);
}

$('#assignment')?.addEventListener('change', guarded((event) => loadAssignment(event.target.value)));

setInterval(guarded(async () => {
  for (const [id, text] of [...dirty]) {
    const [assignmentId, questionId] = id.split(':');
    await saveDraft(assignmentId, questionId, text);
  }
  for (const node of document.querySelectorAll('[data-question]')) {
    await pollStatus(node.dataset.question);
  }
}), AUTOSAVE_MS);

window.addEventListener('beforeunload', () => {
  for (const [id, text] of dirty) {
    const [assignmentId, questionId] = id.split(':');
    localStorage.setItem(storageKey(assignmentId, questionId), text);
  }
});

await boot(refresh);
