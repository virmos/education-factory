import { $, api, boot, el, getSession, guarded } from '/assessment.js';
import { renderHighlightedText } from '/unicode_anchor.mjs';
import { proposalReview } from '/proposal_review.js';
import {
  authorityLabel,
  buildCriterionOverride,
  createResponseFence,
  detectTotalDivergence,
  reviewAuthority,
} from '/teacher_review.mjs';

const responseFence = createResponseFence();
const proposals = proposalReview($('#proposal-queue'));
const PAGE_SIZE = 50;
const STATE_OPTIONS = [
  ['', 'Tất cả'],
  ['PENDING_REVIEW', 'Chờ duyệt'],
  ['AUTO_VERIFIED', 'Tự động xác nhận'],
  ['TEACHER_APPROVED', 'Đã duyệt'],
  ['FLAGGED', 'Cần lưu ý'],
  ['RETRACTED', 'Đã thu hồi'],
];
const REVIEW_MESSAGES = {
  REVIEW_CRITERIA: 'Danh sách tiêu chí không hợp lệ. Tải lại hàng chờ rồi thử lại.',
  REVIEW_REASON: 'Lý do chỉnh điểm phải từ 5 đến 500 ký tự.',
  REVIEW_VALUE: 'Điểm từng tiêu chí phải là số không âm.',
  REVIEW_BOUNDS: 'Điểm tiêu chí vượt quá điểm tối đa.',
  REVIEW_SUM: 'Tổng điểm không khớp các tiêu chí đã nhập.',
  REVIEW_TICKS: 'Điểm phải thuộc thang điểm và tập điểm cho phép của rubric đã phát hành.',
};

function reviewMessage(code) {
  return REVIEW_MESSAGES[code] || 'Không thể lưu thay đổi. Kiểm tra lại rồi thử lại.';
}

function reloadQueueButton() {
  const button = el('button', 'Tải lại hàng chờ');
  button.type = 'button';
  button.dataset.recovery = 'review-reload';
  button.addEventListener('click', guarded(refresh));
  return button;
}

let classId = '';
let offset = 0;
let stateFilter = '';
let selected = new Set();
let feedbackPreview = null;
let feedbackBundleId = null;
let feedbackTimer = null;

function evidenceAnchors(criteriaScores) {
  return (criteriaScores || [])
    .map((criterion) => criterion.evidence_anchor)
    .filter((anchor) => anchor && Number.isInteger(anchor.start) && Number.isInteger(anchor.end));
}

function criterionInputs(item) {
  const values = {};
  const rows = [];
  const explanations = new Map();
  for (const criterion of item.criteria_scores) {
    const field = el('label', `${criterion.criterion_id} / ${criterion.max_points}`, 'field');
    const input = el('input');
    input.type = 'number';
    input.step = 'any';
    input.min = '0';
    input.max = String(criterion.max_points);
    input.value = criterion.awarded_points;
    input.dataset.criterion = criterion.criterion_id;
    input.setAttribute('aria-label', `Điểm tiêu chí ${criterion.criterion_id}`);
    field.append(input);
    values[criterion.criterion_id] = Number(criterion.awarded_points);
    rows.push(field);
    const evidence = el('label', `Bằng chứng tiêu chí ${criterion.criterion_id}`, 'field');
    const action = el('select');
    for (const [value, text] of [['', 'Chỉ chỉnh điểm'], ['PRESERVE', 'Đã kiểm tra: giữ trích dẫn và giải thích'],
      ['REPLACE', 'Thay trích dẫn và giải thích'], ['UNAVAILABLE', 'Không có trích dẫn; ghi rõ giải thích']]) {
      const option = el('option', text); option.value = value; action.append(option);
    }
    const quote = el('textarea');
    quote.setAttribute('aria-label', `Trích dẫn mới ${criterion.criterion_id}`);
    quote.maxLength = 20000;
    const reasoning = el('textarea');
    reasoning.setAttribute('aria-label', `Giải thích mới ${criterion.criterion_id}`);
    reasoning.maxLength = 5000;
    evidence.append(action, quote, reasoning);
    rows.push(evidence);
    explanations.set(criterion.criterion_id, { action, quote, reasoning });
  }
  return { rows, values, explanations };
}

function authorityBadge(item) {
  const authority = authorityLabel(item);
  let label = authority.label;
  let code = authority.code;
  let pending = authority.pending;
  if (item.state === 'RETRACTED') {
    label = 'ĐÃ THU HỒI · KHÔNG TÍNH ĐIỂM';
    code = 'RETRACTED';
    pending = false;
  }
  if (item.state === 'TEACHER_APPROVED') {
    label = 'GIÁO VIÊN ĐÃ XÁC NHẬN';
    code = 'TEACHER_CONFIRMED';
    pending = false;
  }
  const badge = el('span', label, pending ? 'badge warn' : 'badge');
  badge.dataset.authority = code;
  badge.setAttribute('role', authority.role);
  badge.setAttribute('aria-live', authority.live);
  badge.setAttribute('aria-label', item.state === 'RETRACTED'
    ? 'Kết quả chấm đã bị thu hồi và không được tính điểm'
    : authority.ariaLabel);
  return badge;
}

function selectionBox(item) {
  const box = el('input');
  box.type = 'checkbox';
  box.dataset.select = item.id;
  box.checked = selected.has(item.id);
  box.setAttribute('aria-label', `Chọn kết quả của ${item.student_name}`);
  box.addEventListener('change', () => {
    if (box.checked) selected.add(item.id);
    else selected.delete(item.id);
    invalidateFeedbackPreview();
    updateSelection();
  });
  return box;
}

function renderItem(item, session) {
  const card = el('article', '', 'card');
  card.dataset.evaluation = item.id;
  const head = el('div', '', 'row');
  head.style.justifyContent = 'space-between';
  head.append(el('h2', `${item.student_name} · ${item.question_title}`));
  head.append(authorityBadge(item));
  card.append(head);
  const chooser = el('label', 'Chọn để duyệt hàng loạt', 'field');
  chooser.prepend(selectionBox(item));
  card.append(chooser);
  const answer = el('blockquote', '', 'muted');
  renderHighlightedText(answer, item.answer_text, evidenceAnchors(item.criteria_scores));
  card.append(answer);
  card.append(el('p', `AI: ${item.total_score}/${item.max_score} · tin cậy ${item.confidence_score}`, 'hint'));
  for (const criterion of item.criteria_scores) {
    card.append(el('p', `${criterion.criterion_id}: ${criterion.awarded_points}/${criterion.max_points} — ${criterion.reasoning}`, 'muted'));
    if (criterion.evidence_quote) {
      card.append(el('p', `Trích dẫn: ${criterion.evidence_quote}`, 'hint'));
    } else if (criterion.error_kind) {
      // Keep the review boundary explicit: a proposed error tag never creates
      // a citation when the scorer could not ground one in the answer.
      card.append(el('p', 'Chưa có trích dẫn minh chứng; cần giáo viên xem xét.', 'hint'));
    }
    if (criterion.error_kind) card.append(el('p', `Nhãn lỗi đề xuất: ${criterion.error_kind} · cần giáo viên xác nhận`, 'hint'));
  }
  if (item.detected_misconceptions?.length) card.append(el('p', 'Lỗi sai: ' + item.detected_misconceptions.join(', '), 'hint'));
  const form = el('form', '', 'override-form');
  const editor = criterionInputs(item);
  for (const row of editor.rows) form.append(row);
  const points = el('input');
  points.type = 'number';
  points.step = 'any';
  points.min = '0';
  points.max = String(item.max_score);
  points.value = item.total_score;
  points.setAttribute('aria-label', 'Tổng điểm ghi đè');
  const reason = el('input');
  reason.placeholder = 'Lý do chỉnh điểm (bắt buộc)';
  reason.maxLength = 500;
  reason.setAttribute('aria-label', 'Lý do chỉnh điểm');
  const override = el('button', 'Xác nhận điểm', 'primary');
  override.type = 'submit';
  const approve = el('button', 'Duyệt điểm AI');
  approve.type = 'button';
  const authorityCheck = reviewAuthority(
    { role: session.user.role, tenant_id: session.tenant.id, class_ids: session.classes.map((entry) => entry.id) },
    { tenant_id: session.tenant.id, class_id: $('#class-select').value },
  );
  const frozen = item.state === 'RETRACTED';
  if (!authorityCheck.ok || frozen) {
    override.disabled = true;
    approve.disabled = true;
    const explanation = frozen
      ? 'Kết quả đã thu hồi không thể chỉnh sửa.'
      : 'Chỉ giáo viên được phân lớp mới được xác nhận điểm.';
    override.title = explanation;
    const note = el('p', explanation, 'hint');
    note.id = `review-locked-${item.id}`;
    note.dataset.disabledReason = frozen ? 'RETRACTED' : 'FORBIDDEN';
    override.setAttribute('aria-describedby', note.id);
    approve.setAttribute('aria-describedby', note.id);
    card.append(note);
  }
  approve.addEventListener('click', guarded(async () => {
    await api(`/evaluations/${item.id}/approve`, {});
    $('#notice').textContent = 'Đã duyệt điểm AI và ghi nhật ký.';
    selected.delete(item.id);
    await refresh();
  }));
  form.append(points, reason, override, approve);
  form.addEventListener('submit', guarded(async (event) => {
    event.preventDefault();
    const awarded = {};
    for (const input of form.querySelectorAll('input[data-criterion]')) {
      awarded[input.dataset.criterion] = Number(input.value);
    }
    const built = buildCriterionOverride(item.criteria_scores, awarded, reason.value);
    if (!built.ok) {
      $('#notice').textContent = reviewMessage(built.code);
      return;
    }
    const divergence = detectTotalDivergence(built.payload.criteria_overrides, Number(points.value));
    if (divergence.divergent) {
      $('#notice').textContent = reviewMessage(divergence.code);
      return;
    }
    for (const criterion of built.payload.criteria_overrides) {
      const definition = item.criteria_scores.find(row => row.criterion_id === criterion.criterion_id);
      criterion.score_ticks = Math.round(criterion.awarded_points * (definition.tick_scale || 100));
      const fields = editor.explanations.get(criterion.criterion_id);
      if (fields.action.value) {
        criterion.evidence_action = fields.action.value;
        if (fields.quote.value) criterion.evidence_quote = fields.quote.value;
        if (fields.reasoning.value) criterion.reasoning = fields.reasoning.value;
      }
    }
    if (item.evidence_revision) built.payload.expected_evidence_revision = item.evidence_revision;
    await api(`/evaluations/${item.id}/${item.evidence_revision ? 'correct' : 'override'}`, built.payload);
    $('#notice').textContent = 'Đã ghi đè điểm theo tiêu chí và lưu nhật ký kiểm toán.';
    selected.delete(item.id);
    await refresh();
  }));
  card.append(form);
  return card;
}

function updateSelection() {
  const status = $('#review-selection');
  if (status) status.textContent = selected.size ? `Đã chọn ${selected.size}` : '';
  const batch = $('#review-batch-approve');
  if (batch) batch.disabled = selected.size === 0;
}

function feedbackRequest(path, body) {
  const headers = { 'X-CSRF-Token': getSession()?.csrf_token || '' };
  const options = { method: body === undefined ? 'GET' : 'POST', headers };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    headers['Idempotency-Key'] = crypto.randomUUID();
    options.body = JSON.stringify(body);
  }
  return fetch('/api/v1' + path, options).then(async (response) => {
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(data.error?.message || 'Không thể hoàn tất yêu cầu.');
      error.code = data.error?.code;
      throw error;
    }
    return data;
  });
}

function stopFeedbackPoll() {
  if (feedbackTimer) {
    clearTimeout(feedbackTimer);
    feedbackTimer = null;
  }
}

function scheduleFeedbackPoll() {
  stopFeedbackPoll();
  feedbackTimer = setTimeout(() => {
    feedbackTimer = null;
    void pollFeedback();
  }, 900);
}

function invalidateFeedbackPreview() {
  feedbackPreview = null;
  const status = $('#feedback-status');
  if (status) status.textContent = '';
}

function renderFeedbackSummary(data) {
  const lines = [`Xem trước: ${data.rows} kết quả sẽ được xuất, ${data.excluded.length} bị loại trừ.`];
  for (const item of data.included) {
    lines.push(`• ${item.student_name} · ${item.question_id} · bản ${item.authority_revision} · ${item.awarded_ticks}/${item.tick_scale}`);
  }
  for (const item of data.excluded) {
    lines.push(`• Loại ${item.evaluation_id}: ${item.reason}`);
  }
  $('#feedback-status').textContent = lines.join('\n');
}

function renderFeedbackDownloads() {
  if (!feedbackBundleId) return;
  const box = $('#feedback-downloads');
  box.replaceChildren();
  for (const fmt of ['csv', 'xlsx', 'pdf', 'docx']) {
    const link = el('a', `Tải ${fmt.toUpperCase()}`, 'secondary-button');
    link.href = `/api/v1/feedback-exports/${feedbackBundleId}/download?format=${fmt}`;
    link.setAttribute('download', '');
    link.dataset.format = fmt;
    box.append(link);
  }
  const key = el('a', 'Tải đáp án (CSV)', 'secondary-button');
  key.id = 'feedback-answer-key';
  key.href = `/api/v1/feedback-exports/${feedbackBundleId}/answer-key?format=csv`;
  key.setAttribute('download', '');
  box.append(key);
}

function staleFeedback() {
  stopFeedbackPoll();
  $('#feedback-status').textContent = 'Bản phản hồi đã cũ vì kết quả chấm đã thay đổi hoặc bị thu hồi. Chọn lại kết quả hiện hành rồi tạo bản mới.';
  $('#feedback-downloads').replaceChildren();
  $('#feedback-retry').hidden = false;
}

async function previewFeedback() {
  const ids = [...selected];
  if (!ids.length) {
    $('#feedback-status').textContent = 'Chọn ít nhất một kết quả đã duyệt để xem trước.';
    return null;
  }
  const data = await feedbackRequest('/feedback-exports/preview',
    { class_id: $('#class-select').value, audience: 'STUDENT', evaluation_ids: ids });
  feedbackPreview = data;
  feedbackBundleId = null;
  $('#feedback-retry').hidden = true;
  $('#feedback-downloads').replaceChildren();
  renderFeedbackSummary(data);
  return data;
}

async function createFeedback() {
  if (!feedbackPreview || !feedbackPreview.rows) feedbackPreview = await previewFeedback();
  if (!feedbackPreview || !feedbackPreview.rows) {
    $('#feedback-status').textContent = 'Chưa có kết quả đã duyệt nào để tạo bản phản hồi.';
    return null;
  }
  const format = $('#feedback-format').value;
  const selections = feedbackPreview.included.map((item) => ({
    evaluation_id: item.evaluation_id, authority_revision: item.authority_revision }));
  const created = await feedbackRequest('/feedback-exports', {
    class_id: $('#class-select').value, assignment_id: feedbackPreview.assignment_id,
    format, audience: 'STUDENT', selections });
  feedbackBundleId = created.id;
  $('#feedback-retry').hidden = true;
  $('#feedback-downloads').replaceChildren();
  $('#feedback-status').textContent = `Đã tạo bản phản hồi ${created.id} (${created.rows} kết quả, ${format}). Đang chờ tác vụ nền.`;
  scheduleFeedbackPoll();
  return created;
}

async function pollFeedback() {
  if (!feedbackBundleId) return null;
  try {
    const data = await feedbackRequest(`/feedback-exports/${feedbackBundleId}`);
    if (data.state === 'READY') {
      stopFeedbackPoll();
      $('#feedback-status').textContent = `Bản phản hồi đã sẵn sàng · định dạng ${data.format} · ${(data.content_sha256 || '').slice(0, 12)}`;
      renderFeedbackDownloads();
    } else if (data.state === 'STALE') {
      staleFeedback();
    } else {
      $('#feedback-status').textContent = `Đang xử lý (${data.state}). Có thể kiểm tra lại trạng thái.`;
      scheduleFeedbackPoll();
    }
    return data;
  } catch (error) {
    stopFeedbackPoll();
    if (error.code === 'EXPORT_STALE') {
      staleFeedback();
    } else {
      $('#feedback-status').textContent = `Không thể kiểm tra trạng thái: ${error.message}`;
      $('#feedback-retry').hidden = false;
    }
    return null;
  }
}

async function retryFeedback() {
  stopFeedbackPoll();
  feedbackBundleId = null;
  $('#feedback-retry').hidden = true;
  $('#feedback-downloads').replaceChildren();
  await previewFeedback();
  await createFeedback();
}

function resetFeedback() {
  stopFeedbackPoll();
  feedbackPreview = null;
  feedbackBundleId = null;
  const status = $('#feedback-status');
  if (status) status.textContent = '';
  const downloads = $('#feedback-downloads');
  if (downloads) downloads.replaceChildren();
  const retry = $('#feedback-retry');
  if (retry) retry.hidden = true;
}

function feedbackPanel() {
  const card = el('section', '', 'card');
  card.id = 'feedback-workspace';
  card.append(el('h2', 'Xuất phản hồi học sinh'));
  card.append(el('p', 'Chọn kết quả đã duyệt trong hàng chờ, xem trước phần đưa vào/loại trừ, tạo bản phản hồi, theo dõi tác vụ nền rồi tải về từng định dạng. Nếu kết quả chấm thay đổi, bản cũ trở nên cũ và cần tạo lại.', 'hint'));
  const controls = el('div', '', 'row');
  const formatLabel = el('label', 'Định dạng', 'field');
  const format = el('select');
  format.id = 'feedback-format';
  for (const value of ['csv', 'xlsx', 'pdf', 'docx']) {
    const option = el('option', value.toUpperCase());
    option.value = value;
    format.append(option);
  }
  formatLabel.append(format);
  const preview = el('button', 'Xem trước');
  preview.id = 'feedback-preview';
  preview.type = 'button';
  preview.addEventListener('click', guarded(previewFeedback));
  const create = el('button', 'Tạo bản phản hồi', 'primary');
  create.id = 'feedback-create';
  create.type = 'button';
  create.addEventListener('click', guarded(createFeedback));
  const poll = el('button', 'Kiểm tra trạng thái');
  poll.id = 'feedback-poll';
  poll.type = 'button';
  poll.addEventListener('click', guarded(pollFeedback));
  const retry = el('button', 'Thử lại');
  retry.id = 'feedback-retry';
  retry.type = 'button';
  retry.hidden = true;
  retry.addEventListener('click', guarded(retryFeedback));
  controls.append(formatLabel, preview, create, poll, retry);
  const status = el('div', '', 'muted');
  status.id = 'feedback-status';
  status.setAttribute('role', 'status');
  status.setAttribute('aria-live', 'polite');
  const downloads = el('div', '', 'mvc-actions');
  downloads.id = 'feedback-downloads';
  card.append(controls, status, downloads);
  return card;
}

function pager(data) {
  const nav = el('nav', '', 'row');
  nav.dataset.pager = 'true';
  nav.setAttribute('aria-label', 'Phân trang hàng chờ chấm');
  const previous = el('button', '← Trước');
  previous.id = 'review-previous';
  previous.type = 'button';
  previous.disabled = data.offset <= 0;
  previous.addEventListener('click', guarded(async () => {
    offset = Math.max(0, data.offset - PAGE_SIZE);
    await refresh();
  }));
  const next = el('button', 'Sau →');
  next.id = 'review-next';
  next.type = 'button';
  next.disabled = !data.has_more;
  next.addEventListener('click', guarded(async () => {
    offset = data.offset + PAGE_SIZE;
    await refresh();
  }));
  const info = el('span', '', 'muted');
  info.id = 'review-page-info';
  const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  const page = Math.floor(data.offset / PAGE_SIZE) + 1;
  info.textContent = `Trang ${page}/${pages} · ${data.total} kết quả`;
  nav.append(previous, next, info);
  return nav;
}

async function refresh() {
  const queue = $('#queue');
  const currentClass = $('#class-select').value;
  void proposals.refresh(currentClass);
  if (currentClass !== classId) {
    classId = currentClass;
    offset = 0;
    selected.clear();
    resetFeedback();
  }
  if (!classId) {
    queue.replaceChildren(el('p', 'Chưa có lớp được phân công.', 'muted'));
    queue.append(reloadQueueButton());
    updateSelection();
    return;
  }
  const token = responseFence.begin();
  const requestedClass = classId;
  const params = new URLSearchParams({ class_id: requestedClass, offset: String(offset), limit: String(PAGE_SIZE) });
  if (stateFilter) params.set('state', stateFilter);
  const data = await api(`/evaluations/review-queue?${params.toString()}`);
  if (!responseFence.isCurrent(token)) return;
  if (data.class_id !== requestedClass || $('#class-select').value !== requestedClass) return;
  offset = data.offset;
  if (!data.items.length && offset > 0) {
    offset = Math.max(0, offset - PAGE_SIZE);
    return refresh();
  }
  queue.replaceChildren();
  if (!data.items.length) {
    const empty = el('p', stateFilter ? 'Không có kết quả phù hợp bộ lọc.' : 'Không có bài cần duyệt.', 'muted');
    empty.dataset.empty = 'true';
    queue.append(empty);
    queue.append(reloadQueueButton());
  }
  for (const item of data.items) {
    queue.append(renderItem(item, getSession()));
  }
  queue.append(pager(data));
  updateSelection();
}

async function batchApprove() {
  if (!selected.size) return;
  const result = await api('/evaluations/batch-approve', { class_id: classId, evaluation_ids: [...selected] });
  $('#notice').textContent = `Đã duyệt ${result.approved} kết quả đã chọn.`;
  selected.clear();
  resetFeedback();
  await refresh();
}

function toolbar() {
  const bar = el('div', '', 'row');
  bar.id = 'review-toolbar';
  const filterLabel = el('label', 'Trạng thái', 'field');
  filterLabel.style.minWidth = '200px';
  const filter = el('select');
  filter.id = 'review-state-filter';
  for (const [value, text] of STATE_OPTIONS) {
    const option = el('option', text);
    option.value = value;
    filter.append(option);
  }
  filter.value = stateFilter;
  filter.addEventListener('change', guarded(async () => {
    stateFilter = filter.value;
    offset = 0;
    selected.clear();
    resetFeedback();
    await refresh();
  }));
  filterLabel.append(filter);
  const batch = el('button', 'Duyệt mục đã chọn', 'primary');
  batch.id = 'review-batch-approve';
  batch.type = 'button';
  batch.disabled = true;
  batch.addEventListener('click', guarded(batchApprove));
  const status = el('span', '', 'muted');
  status.id = 'review-selection';
  status.setAttribute('role', 'status');
  status.setAttribute('aria-live', 'polite');
  bar.append(filterLabel, batch, status);
  return bar;
}

async function ready() {
  const classes = getSession().classes;
  const select = $('#class-select');
  select.replaceChildren();
  for (const item of classes) {
    const option = el('option', item.name);
    option.value = item.id;
    select.append(option);
  }
  $('#queue').before(toolbar());
  $('#workspace').append(feedbackPanel());
  select.addEventListener('change', guarded(refresh));
  await refresh();
}

await boot(ready);
