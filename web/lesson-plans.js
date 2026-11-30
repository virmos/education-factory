import { $, api, boot, el, getSession, guarded } from '/assessment.js';
import '/pre_card_logic.js';

const PreCard = window.PreCardLogic;

let current = null;
let catalog = [];
let teaching = null;
let cardController = null;
let projectionHash = null;

const duration = () => Number($('#lp-duration').value);

async function apiV2(path, body, method = 'POST') {
  const headers = {};
  if (body !== undefined) {
    Object.assign(headers, {
      'Content-Type': 'application/json',
      'X-CSRF-Token': getSession()?.csrf_token || '',
      'Idempotency-Key': crypto.randomUUID(),
    });
  }
  const response = await fetch('/api/v2' + path, {
    method: body === undefined ? 'GET' : method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error?.message || 'Không thể hoàn tất yêu cầu.');
    error.code = data.error?.code || 'ERROR';
    throw error;
  }
  return data;
}

async function refreshCatalog() {
  const data = await api('/lesson-curriculum?include_synthetic=true');
  catalog = data.items;
  const select = $('#concept-select');
  select.replaceChildren();
  for (const item of catalog) {
    const option = el('option', `${item.title} (${item.status})`);
    option.value = item.concept_id;
    option.dataset.version = item.curriculum_version;
    option.dataset.title = item.title;
    select.append(option);
  }
}

async function refreshList() {
  const classId = $('#class-select').value;
  const data = await api(`/lesson-plans?class_id=${classId}&limit=25`);
  const body = $('#plan-list');
  body.replaceChildren();
  for (const item of data.items) {
    const row = el('tr');
    row.append(el('td', item.title || '(đang tạo)'), el('td', item.status),
               el('td', item.current_revision == null ? '—' : 'v' + item.current_revision),
               el('td', item.duration_minutes == null ? '—' : item.duration_minutes + ' phút'));
    row.style.cursor = 'pointer';
    row.addEventListener('click', guarded(() => loadPlan(item.id)));
    body.append(row);
  }
}

function renderActivities(detail) {
  const root = $('#plan-detail');
  root.replaceChildren();
  root.append(el('p', `${detail.content.title} · ${detail.content.concept_id} · ${detail.content.duration_minutes} phút`, 'hint'));
  for (const activity of detail.content.activities) {
    const card = el('div', '', 'activity-card');
    card.append(el('h3', `${activity.order}. ${activity.title} — ${activity.duration_minutes} phút (${activity.setting === 'IN_CLASS' ? 'trên lớp' : 'ngoài lớp'})`));
    card.append(el('p', activity.content, 'muted'));
    card.append(el('p', 'Sản phẩm: ' + activity.expected_product, 'hint'));
    for (const tier of activity.tiers) {
      card.append(el('p', `Mức ${tier.tier} [${tier.demand}]: ${tier.prompt}`, 'tier'));
    }
    root.append(card);
  }
}

function ensureController() {
  if (cardController) return cardController;
  const session = getSession();
  cardController = PreCard.createController({
    session_generation: 0, tenant: session.tenant.id, class_id: $('#class-select').value,
    concept_id: $('#concept-select').value, profile_revision: null, source_revision: null, override_digest: '',
  });
  return cardController;
}

function selectedConcept() {
  const option = $('#concept-select').selectedOptions[0];
  return option ? { id: option.value, version: option.dataset.version, title: option.dataset.title } : null;
}

async function loadRecommendation(overrides = {}) {
  const controller = ensureController();
  const concept = selectedConcept();
  if (!concept) throw new Error('Chưa có khái niệm đã duyệt.');
  const session = getSession();
  controller.bump({
    session_generation: controller.context.session_generation, tenant: session.tenant.id,
    class_id: $('#class-select').value, concept_id: concept.id,
    override_digest: PreCard.overrideDigest(overrides),
  });
  const token = controller.begin(crypto.randomUUID());
  controller.commitLoading(token);
  try {
    const record = await apiV2('/pedagogical-recommendations', {
      class_id: $('#class-select').value, concept_id: concept.id,
      curriculum_version: concept.version, overrides,
    });
    if (!controller.commitSuccess(token, record).committed) return;
  } catch (error) {
    if (!controller.commitError(token, error.code).committed) return;
  }
  renderRecommendationCard();
}

function renderRecommendationCard() {
  const root = $('#recommendation');
  root.replaceChildren();
  const controller = ensureController();
  if (controller.state === PreCard.CARD_STATES.NO_FEASIBLE) {
    root.append(el('p', 'Không có chiến lược khả thi cho bối cảnh và nội dung này.', 'warn'));
    return;
  }
  if (controller.state === PreCard.CARD_STATES.ERROR) {
    root.append(el('p', 'Không tải được thẻ gợi ý.', 'warn'));
    return;
  }
  if (controller.state !== PreCard.CARD_STATES.READY || !controller.card) return;
  const card = controller.card;
  root.append(el('h3', `Chiến lược chính: ${card.primary.strategy} (${card.primary.candidate_id})`));
  for (const reason of card.primary.first_two_reasons) {
    root.append(el('p', `Lý do: ${reason.text_vi}`, 'hint'));
  }
  for (const item of card.pruned) {
    root.append(el('p', `Đã loại ${item.candidate_id}: ${item.reason_codes.join(', ')}`, 'tier'));
  }
  const planB = el('div', '', 'plan-b');
  planB.append(el('h4', 'Phương án B'));
  const button = el('button', planB.plan_b.control.label);
  button.disabled = planB.plan_b.control.disabled;
  if (!planB.plan_b.control.disabled) {
    button.addEventListener('click', guarded(() => selectStrategy('FALLBACK')));
  } else {
    planB.append(el('p', planB.plan_b.control.explanation, 'hint'));
  }
  planB.append(button);
  root.append(planB);
  if (card.chips.length) {
    const chips = el('div', '', 'chips');
    for (const chip of card.chips) {
      const item = el('span', `${chip.field}=${chip.value}`, 'chip');
      const clear = el('button', 'Bỏ ghi đè');
      clear.addEventListener('click', guarded(() => clearOverride()));
      item.append(clear);
      chips.append(item);
    }
    root.append(chips);
  }
  const primary = el('button', 'Chọn chiến lược chính', 'primary');
  primary.addEventListener('click', guarded(() => selectStrategy('PRIMARY')));
  root.append(primary);
}

function clearOverride() {
  const request = PreCard.clearOverrideRequest();
  ensureController().clearOverride();
  return loadRecommendation(request.overrides);
}

function selectStrategy(choice) {
  const controller = ensureController();
  const card = controller.card;
  if (!card) return;
  const selection = controller.select(card.recommendation_id, card.recommendation_sha256, choice);
  if (!selection) {
    $('#notice').textContent = 'Lựa chọn chiến lược không khả dụng.';
    return;
  }
  $('#notice').textContent = `Đã chọn ${choice}.`;
  $('#generate').disabled = false;
}

function renderReview(detail) {
  const root = $('#review');
  root.replaceChildren();
  const controller = ensureController();
  if (detail.status !== 'IN_REVIEW') return;
  controller.initReview(detail.current_revision, detail.content_sha256);
  root.append(el('h3', 'Năm tiêu chí duyệt độc lập'));
  for (const key of PreCard.REVIEW_CHECKS) {
    const label = el('label', '');
    const box = el('input');
    box.type = 'checkbox';
    box.addEventListener('change', guarded(() => {
      if (box.checked) controller.toggleCheck(key, getSession().user.id, new Date().toISOString());
    }));
    label.append(box, el('span', key));
    root.append(label);
  }
  const submit = el('button', 'Duyệt độc lập', 'primary');
  submit.addEventListener('click', guarded(async () => {
    if (!controller.reviewComplete()) throw new Error('Cần xác nhận đủ năm tiêu chí.');
    await apiV2(`/lesson-plans/${detail.id}/review`, controller.reviewPayload());
    $('#notice').textContent = 'Đã duyệt độc lập.';
    await loadPlan(detail.id);
    await refreshList();
  }));
  root.append(submit);
}

function renderActions(detail) {
  const actions = $('#plan-actions');
  actions.replaceChildren();
  const role = getSession().user.role;
  const add = (label, handler, primary) => {
    const button = el('button', label, primary ? 'primary' : '');
    button.addEventListener('click', guarded(handler));
    actions.append(button);
  };
  if (detail.status === 'DRAFT' && detail.owner_id === getSession().user.id) {
    add('Cân bằng lại thời gian', () => rebalance(detail));
    add('Trình duyệt', () => submit(detail));
    add('Xuất DOCX', () => exportDocument(detail, 'DOCX'));
    add('Xuất PDF', () => exportDocument(detail, 'PDF'));
    add('Liên kết câu hỏi tự luận', () => linkAssessment(detail));
  }
  if (detail.status === 'IN_REVIEW' && (role === 'lead' || role === 'administrator')) {
    renderReview(detail);
  }
  if (detail.current_revision != null) add('Bắt đầu tiết dạy', () => startTeaching(detail));
}

async function loadProjection(planId, revision) {
  const controller = ensureController();
  const token = controller.capture(crypto.randomUUID());
  const suffix = revision == null ? '' : `?revision=${revision}`;
  const data = await apiV2(`/lesson-plans/${planId}/projection${suffix}`, undefined, 'GET');
  if (!controller.matches(token)) return null;
  projectionHash = data.projection_sha256;
  const box = $('#projection-hash');
  if (box) box.textContent = `Bản chiếu: ${data.projection_sha256.slice(0, 12)}…`;
  return data;
}

async function loadPlan(planId) {
  const controller = ensureController();
  const token = controller.capture(crypto.randomUUID());
  const detail = await api(`/lesson-plans/${planId}`);
  if (!controller.matches(token)) return;
  current = detail;
  $('#plan-status').textContent = `${detail.status} · v${detail.current_revision ?? '—'}`;
  $('#plan-status').className = 'badge' + (detail.status === 'FAILED' ? ' warn' : '');
  renderActivities(detail);
  renderActions(detail);
  await loadExports(detail);
  if (detail.current_revision != null) await loadProjection(detail.id, detail.current_revision);
}

function rebalancedContent(detail) {
  const content = JSON.parse(JSON.stringify(detail.content));
  const fixed = content.activities.filter(a => a.setting === 'IN_CLASS' && a.duration_locked)
    .reduce((sum, a) => sum + a.duration_minutes, 0);
  const unlocked = content.activities.filter(a => a.setting === 'IN_CLASS' && !a.duration_locked);
  const remaining = content.duration_minutes - fixed;
  const base = Math.floor(remaining / unlocked.length);
  let extra = remaining - base * unlocked.length;
  for (const activity of unlocked) {
    activity.duration_minutes = base + (extra > 0 ? 1 : 0);
    if (extra > 0) extra -= 1;
  }
  return content;
}

async function rebalance(detail) {
  const content = rebalancedContent(detail);
  await api(`/lesson-plans/${detail.id}`, { expected_revision: detail.current_revision, content }, 'PUT');
  ensureController().initReview(detail.current_revision, detail.content_sha256);
  $('#notice').textContent = 'Đã cân bằng lại thời gian và lưu phiên bản mới.';
  await loadPlan(detail.id);
  await refreshList();
}

async function submit(detail) {
  await api(`/lesson-plans/${detail.id}/submit?expected_revision=${detail.current_revision}`, {});
  $('#notice').textContent = 'Đã gửi tổ duyệt.';
  await loadPlan(detail.id);
  await refreshList();
}

async function exportDocument(detail, format) {
  const receipt = await api(`/lesson-plans/${detail.id}/exports`, { revision: detail.current_revision, format });
  $('#notice').textContent = `Đã xếp hàng xuất ${format}. Bản chiếu ${receipt.projection_sha256.slice(0, 12)}…`;
  await loadExports(detail);
}

async function loadExports(detail) {
  const data = await api(`/lesson-plans/${detail.id}/exports`);
  const root = $('#exports');
  root.replaceChildren();
  if (!data.items.length) return;
  root.append(el('h3', 'Tệp đã xuất'));
  for (const item of data.items) {
    const row = el('div', '', 'row');
    row.append(el('span', `v${item.revision} · ${item.format} · ${item.artifact_sha256.slice(0, 12)}…`));
    const link = el('a', 'Tải');
    link.href = `/api/v1/lesson-plans/${detail.id}/exports/${item.id}/download`;
    row.append(link);
    root.append(row);
  }
}

async function linkAssessment(detail) {
  const data = await api(`/lesson-plans/${detail.id}/assessment-candidates`);
  if (!data.items.length) {
    $('#notice').textContent = 'Chưa có câu hỏi tự luận cùng khái niệm.';
    return;
  }
  const activity = detail.content.activities.find(a => a.setting === 'IN_CLASS');
  const candidate = data.items[0];
  await api(`/lesson-plans/${detail.id}/assessment-links`, {
    activity_id: activity.id, question_id: candidate.question_id, rubric_id: candidate.rubric_id,
    rubric_version: candidate.rubric_version, snapshot_sha256: candidate.snapshot_sha256,
  });
  $('#notice').textContent = 'Đã liên kết câu hỏi và tạo phiên bản mới.';
  await loadPlan(detail.id);
}

function startTeaching(detail) {
  const activities = detail.content.activities.filter(a => a.setting === 'IN_CLASS')
    .sort((a, b) => a.order - b.order);
  teaching = { activities, index: 0, elapsed: 0, startedAt: null, paused: true, projection_sha256: projectionHash };
  renderTeaching();
}

function renderTeaching() {
  const root = $('#teaching');
  if (!teaching) { root.replaceChildren(); return; }
  root.replaceChildren(el('h3', 'Chế độ giảng dạy'));
  root.append(el('p', `Bản chiếu: ${String(teaching.projection_sha256 || '').slice(0, 12)}…`, 'hint'));
  const activity = teaching.activities[teaching.index];
  const remaining = Math.max(activity.duration_minutes * 60 - teaching.elapsed, 0);
  root.append(el('p', `Hoạt động ${activity.order}/${teaching.activities.length}: ${activity.title}`, 'muted'));
  const timer = el('div', `${Math.floor(remaining / 60)}:${String(Math.floor(remaining % 60)).padStart(2, '0')}`, 'timer');
  root.append(timer);
  const controls = el('div', '', 'row');
  const start = el('button', teaching.paused ? 'Tiếp tục' : 'Tạm dừng', 'primary');
  start.addEventListener('click', guarded(() => toggleTeaching()));
  const next = el('button', 'Hoạt động kế tiếp');
  next.addEventListener('click', guarded(() => {
    teaching.elapsed = 0;
    teaching.index = Math.min(teaching.index + 1, teaching.activities.length - 1);
    teaching.startedAt = teaching.paused ? null : performance.now();
    renderTeaching();
  }));
  controls.append(start, next);
  root.append(controls);
}

function tickTeaching() {
  if (!teaching || teaching.paused || teaching.startedAt == null) return;
  const activity = teaching.activities[teaching.index];
  teaching.elapsed = (performance.now() - teaching.startedAt) / 1000;
  const box = document.querySelector('#teaching .timer');
  if (box) {
    const remaining = activity.duration_minutes * 60 - teaching.elapsed;
    box.textContent = remaining >= 0
      ? `${Math.floor(remaining / 60)}:${String(Math.floor(remaining % 60)).padStart(2, '0')}`
      : `Quá giờ ${Math.floor(-remaining / 60)}:${String(Math.floor(-remaining % 60)).padStart(2, '0')}`;
  }
}

function toggleTeaching() {
  if (teaching.paused) {
    teaching.startedAt = performance.now() - teaching.elapsed * 1000;
    teaching.paused = false;
  } else {
    teaching.paused = true;
    teaching.elapsed = (performance.now() - teaching.startedAt) / 1000;
  }
  renderTeaching();
}

async function generate() {
  const controller = ensureController();
  const concept = selectedConcept();
  if (!concept) throw new Error('Chưa có khái niệm đã duyệt.');
  if (!controller.selection) throw new Error('Hãy chọn một chiến lược từ thẻ gợi ý trước.');
  const body = {
    concept_id: concept.id, curriculum_version: concept.version,
    class_id: $('#class-select').value, title: $('#lp-title').value || concept.title,
    duration_minutes: duration(), class_size: Number($('#lp-size').value), pattern: 'FIVE_E', notes: '',
    selection: controller.selection,
  };
  const created = await apiV2('/lesson-plans', body);
  const token = controller.capture(crypto.randomUUID());
  $('#notice').textContent = 'Đang tạo giáo án…';
  for (let attempt = 0; attempt < 40; attempt += 1) {
    await new Promise(resolve => setTimeout(resolve, 1500));
    const detail = await api(`/lesson-plans/${created.id}`);
    if (!controller.matches(token)) return;
    if (detail.status !== 'GENERATING') {
      $('#notice').textContent = detail.status === 'FAILED' ? 'Tạo giáo án thất bại.' : 'Đã tạo bản nháp.';
      await loadPlan(created.id);
      await refreshList();
      return;
    }
  }
}

async function ready() {
  const classes = getSession().classes;
  const select = $('#class-select');
  for (const item of classes) {
    const option = el('option', item.name);
    option.value = item.id;
    select.append(option);
  }
  $('#generate').disabled = true;
  select.addEventListener('change', guarded(async () => {
    ensureController().bump({ class_id: select.value, concept_id: null, override_digest: '' });
    $('#generate').disabled = true;
    await refreshList();
    await loadRecommendation({});
  }));
  $('#concept-select').addEventListener('change', guarded(async () => {
    ensureController().bump({ concept_id: $('#concept-select').value, override_digest: '' });
    $('#generate').disabled = true;
    await loadRecommendation({});
  }));
  $('#generate').addEventListener('click', guarded(generate));
  await refreshCatalog();
  await refreshList();
  await loadRecommendation({});
}

setInterval(tickTeaching, 500);
await boot(ready);
