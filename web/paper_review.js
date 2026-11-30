import { $, boot, el, getSession } from '/assessment.js';

const MEDIA_TYPES = {png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp',
  tif: 'image/tiff', tiff: 'image/tiff', pdf: 'application/pdf'};
const RECOVERY = {
  TEMPLATE_UNSUPPORTED: 'Mẫu phiếu không được hỗ trợ. Chọn lại mẫu phiếu ở bước 1 rồi tải lên bản quét phù hợp.',
  PAGE_MISSING: 'Bản quét thiếu trang. Hãy quét lại đủ số trang rồi tải lên lại.',
  LEARNER_UNKNOWN: 'Chưa xác định được học sinh. Chọn học sinh ở bước 1 rồi trích xuất lại.',
  LEARNER_AMBIGUOUS: 'Bản quét khớp nhiều học sinh. Chọn đúng một học sinh rồi trích xuất lại.',
  SYMBOL_UNCERTAIN: 'Một số ô bị mờ hoặc trống. Đối chiếu ảnh, nhập lại nội dung và đánh dấu đã đối chiếu.',
  SYMBOL_AMBIGUOUS: 'Một số ô có nhiều lựa chọn. Đối chiếu ảnh, nhập lại nội dung và đánh dấu đã đối chiếu.',
  ALIGNMENT_UNCERTAIN: 'Bản quét bị lệch. Hãy quét lại thẳng góc rồi tải lên lại.',
  NONFINITE_CONFIDENCE: 'Độ tin cậy trích xuất không hợp lệ. Hãy rà soát thủ công toàn bộ câu trả lời.',
};

let currentImport = null;
let lastObject = null;
let mapping = [];

function setText(id, text) {
  const node = document.getElementById(id);
  if (node) node.textContent = text;
}

function sessionToken() {
  return getSession()?.csrf_token || '';
}

async function request(path, method = 'GET', body) {
  const headers = {};
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    headers['X-CSRF-Token'] = sessionToken();
    headers['Idempotency-Key'] = crypto.randomUUID();
  }
  const response = await fetch('/api/v1' + path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  return {ok: response.ok, status: response.status, data};
}

function mediaType(file) {
  const ext = (file.name.split('.').pop() || '').toLowerCase();
  return MEDIA_TYPES[ext] || file.type || '';
}

function base64Payload(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] || '');
    reader.onerror = () => reject(new Error('Không đọc được tệp bản quét.'));
    reader.readAsDataURL(file);
  });
}

function assignment() {
  return assignments.find(item => item.id === $('#assignment-select').value) || null;
}

function renderMapping() {
  const table = $('#mapping');
  table.replaceChildren();
  const head = el('tr');
  for (const label of ['Câu hỏi', 'Trang', 'Hàng']) {
    const th = el('th', label);
    head.append(th);
  }
  table.append(head);
  for (const item of mapping) {
    const row = el('tr');
    row.dataset.question = item.question_id;
    row.append(el('td', item.question_id.slice(0, 8)));
    const page = el('input');
    page.type = 'number';
    page.min = '1';
    page.max = '3';
    page.value = String(item.page);
    page.dataset.page = item.question_id;
    page.setAttribute('aria-label', `Trang cho câu ${item.question_id.slice(0, 8)}`);
    const pageCell = el('td');
    pageCell.append(page);
    row.append(pageCell);
    const region = el('input');
    region.type = 'number';
    region.min = '0';
    region.max = '3';
    region.value = String(item.row);
    region.dataset.row = item.question_id;
    region.setAttribute('aria-label', `Hàng cho câu ${item.question_id.slice(0, 8)}`);
    const regionCell = el('td');
    regionCell.append(region);
    row.append(regionCell);
    table.append(row);
  }
}

function buildMapping() {
  const selected = assignment();
  mapping = (selected?.question_ids || []).map((question_id, index) => ({
    question_id,
    page: Math.floor(index / 4) + 1,
    row: index % 4,
  }));
  renderMapping();
}

function readMapping() {
  return mapping.map(item => ({
    question_id: item.question_id,
    page: Number(document.querySelector(`[data-page="${item.question_id}"]`)?.value || 1),
    row: Number(document.querySelector(`[data-row="${item.question_id}"]`)?.value || 0),
  }));
}

async function upload() {
  const file = $('#scan-file').files?.[0];
  if (!file) {
    setText('upload-status', 'Hãy chọn một tệp bản quét.');
    return;
  }
  setText('upload-guidance', '');
  setText('upload-status', 'Đang tải bản quét lên…');
  let payload;
  try {
    payload = await base64Payload(file);
  } catch (error) {
    setText('upload-status', error.message);
    return;
  }
  const {ok, status, data} = await request('/paper-imports/uploads', 'POST',
    {media_type: mediaType(file), content_b64: payload, filename: file.name});
  if (!ok) {
    const code = data.error?.code || `HTTP_${status}`;
    lastObject = null;
    $('#admit-button').disabled = true;
    setText('upload-status', `${data.error?.message || 'Không tải được bản quét.'} (${code})`);
    if (code === 'PAPER_MEDIA_TYPE') {
      setText('upload-guidance', 'Định dạng chưa được hỗ trợ. Chọn tệp PNG, JPEG, WEBP, TIFF hoặc PDF rồi tải lại.');
    } else if (code === 'PAPER_UPLOAD_SIZE') {
      setText('upload-guidance', 'Bản quét vượt quá 4 MiB. Hãy thu nhỏ hoặc chụp lại rồi tải lại tệp khác.');
    } else {
      setText('upload-guidance', 'Hãy chọn tệp khác và tải lại.');
    }
    return;
  }
  lastObject = data;
  $('#admit-button').disabled = false;
  setText('upload-status', 'Đã tải bản quét lên.');
  $('#upload-meta').textContent =
    `sha256=${data.sha256} · ${data.byte_size} byte · ${data.media_type}`;
}

async function admit() {
  if (!lastObject) {
    setText('admit-status', 'Cần tải bản quét lên trước.');
    return;
  }
  const expected = readMapping();
  const pageCount = Math.max(...expected.map(item => item.page), 1);
  const {ok, data} = await request('/paper-imports', 'POST', {
    object_id: lastObject.object_id,
    class_id: $('#class-select').value,
    assignment_id: $('#assignment-select').value,
    template_id: $('#template-select').value,
    page_count: pageCount,
    learner_id: $('#learner-select').value || null,
    expected_items: expected,
    idempotency_key: crypto.randomUUID(),
  });
  if (!ok) {
    setText('admit-status', `${data.error?.message || 'Không thể bắt đầu trích xuất.'} (${data.error?.code || ''})`);
    return;
  }
  currentImport = data.id;
  setText('admit-status', 'Đã xếp hàng trích xuất. Chờ xử lý rồi bấm kiểm tra trạng thái.');
  $('#review').hidden = false;
  await refresh();
}

function regionFor(questionId) {
  for (const page of currentImportDetail?.pages || []) {
    for (const region of page.regions || []) {
      if (String(region.question_id) === String(questionId)) return {...region, page_index: page.page_index};
    }
  }
  return null;
}

function confirmedFor(questionId) {
  const items = currentImportDetail?.transcription?.items || [];
  const found = items.find(item => String(item.question_id) === String(questionId));
  return found?.corrected_text || '';
}

function updateUnresolved() {
  const total = (currentImportDetail?.expected_items || []).length;
  const resolved = [...document.querySelectorAll('[data-confirm]')].filter(node => node.checked).length;
  setText('unresolved-count', `Còn ${total - resolved}/${total} vùng chưa được đối chiếu.`);
}

function renderReview() {
  const detail = currentImportDetail;
  $('#recovery').textContent = detail.failure_reason ? (RECOVERY[detail.failure_reason] || '') : '';
  const container = $('#transcription');
  container.replaceChildren();
  for (const item of detail.expected_items || []) {
    const questionId = item.question_id;
    const region = regionFor(questionId);
    const card = el('article', '', 'card');
    card.dataset.item = questionId;
    card.append(el('h3', `Câu ${questionId.slice(0, 8)} · trang ${item.page} hàng ${item.row}`));
    if (region) {
      const crop = el('img');
      crop.src = `/api/v1/paper-imports/${detail.id}/regions/${questionId}/crop`;
      crop.alt = `Vùng trả lời câu ${questionId.slice(0, 8)}`;
      crop.width = 140;
      crop.dataset.crop = questionId;
      card.append(crop);
      const raw = region.raw_text
        ? `“${region.raw_text}”`
        : '(không xác định)';
      card.append(el('p', `Bản trích xuất thô: ${raw} · độ tin cậy ${region.confidence}`, 'hint'));
    } else {
      card.append(el('p', 'Chưa có vùng trích xuất cho câu này.', 'hint'));
    }
    const field = el('label', 'Nội dung đã xác nhận', 'field');
    const input = el('input');
    input.dataset.corrected = questionId;
    input.value = confirmedFor(questionId) || region?.raw_text || '';
    input.maxLength = 500;
    input.setAttribute('aria-label', `Nội dung đã xác nhận cho câu ${questionId.slice(0, 8)}`);
    field.append(input);
    card.append(field);
    const confirmField = el('label', '', 'field');
    const box = el('input');
    box.type = 'checkbox';
    box.dataset.confirm = questionId;
    box.checked = Boolean(confirmedFor(questionId));
    box.addEventListener('change', updateUnresolved);
    confirmField.append(box, el('span', ' Đã đối chiếu vùng này'));
    card.append(confirmField);
    container.append(card);
  }
  const pageImages = el('div');
  for (const page of detail.pages || []) {
    const img = el('img');
    img.src = `/api/v1/paper-imports/${detail.id}/pages/${page.page_index}/image`;
    img.alt = `Trang bản quét ${page.page_index}`;
    img.width = 260;
    img.dataset.rawPage = String(page.page_index);
    pageImages.append(img);
  }
  $('#raw-pages').replaceChildren(pageImages);
  updateUnresolved();
}

async function refresh() {
  if (!currentImport) return;
  const {ok, data} = await request(`/paper-imports/${currentImport}`);
  if (!ok) return;
  currentImportDetail = data;
  $('#conflict').hidden = true;
  $('#reload-button').hidden = true;
  const reason = data.failure_reason ? ` · ${data.failure_reason}` : '';
  setText('review-status', `Trạng thái trích xuất: ${data.status}${reason} · bản hiệu chỉnh ${data.review_revision}`);
  renderReview();
}

async function saveRevision() {
  const detail = currentImportDetail;
  if (!detail) return;
  const items = [];
  for (const item of detail.expected_items || []) {
    const text = (document.querySelector(`[data-corrected="${item.question_id}"]`)?.value || '').trim();
    if (text.length < 2) {
      setText('save-status', `Câu ${item.question_id.slice(0, 8)} cần nội dung đã xác nhận tối thiểu 2 ký tự.`);
      return;
    }
    items.push({question_id: item.question_id, source_region_id: item.question_id, corrected_text: text});
  }
  const learnerId = $('#learner-select').value;
  if (!learnerId) {
    setText('save-status', 'Cần chọn học sinh trước khi lưu bản hiệu chỉnh.');
    return;
  }
  const {ok, status, data} = await request(`/paper-imports/${detail.id}/transcription`, 'PATCH',
    {expected_revision: detail.review_revision, learner_id: learnerId, corrected: true, items});
  if (status === 409) {
    $('#conflict').textContent =
      `Xung đột bản hiệu chỉnh: ${data.error?.message || 'bản nhập đã thay đổi.'} Hãy tải lại rồi lưu lại.`;
    $('#conflict').hidden = false;
    $('#reload-button').hidden = false;
    return;
  }
  if (!ok) {
    setText('save-status', `${data.error?.message || 'Không lưu được bản hiệu chỉnh.'} (${data.error?.code || ''})`);
    return;
  }
  setText('save-status', `Đã lưu bản hiệu chỉnh số ${data.revision}.`);
  await refresh();
}

async function submit() {
  const detail = currentImportDetail;
  if (!detail) return;
  if (!$('#learner-select').value) {
    setText('submit-status', 'Cần xác nhận học sinh trước khi nộp.');
    return;
  }
  const missing = (detail.expected_items || []).filter(item =>
    !document.querySelector(`[data-confirm="${item.question_id}"]`)?.checked);
  if (missing.length) {
    setText('submit-status', `Còn ${missing.length} vùng chưa được đối chiếu; chưa thể nộp.`);
    return;
  }
  if (!detail.transcription) {
    setText('submit-status', 'Cần lưu bản hiệu chỉnh đã xác nhận trước khi nộp.');
    return;
  }
  const {ok, data} = await request(`/paper-imports/${detail.id}/submit`, 'POST',
    {expected_revision: detail.review_revision, idempotency_key: crypto.randomUUID()});
  if (!ok) {
    setText('submit-status', `${data.error?.message || 'Không nộp được.'} (${data.error?.code || ''})`);
    return;
  }
  setText('submit-status', `Đã nộp ${data.submission_ids?.length || 0} bài. Chờ chấm rồi xem kết quả.`);
  $('#result').hidden = false;
  $('#check-result').hidden = false;
  await readResults();
}

async function readResults() {
  if (!currentImport) return;
  const {ok, data} = await request(`/paper-imports/${currentImport}/results`);
  if (!ok) return;
  const box = $('#result');
  box.replaceChildren(el('h3', 'Kết quả đã chấm'));
  if (!data.submissions.length) box.append(el('p', 'Chưa có bài nào được nộp.', 'muted'));
  for (const item of data.submissions) {
    const score = item.total_score === null ? 'chờ chấm' : `${item.total_score}/${item.max_score}`;
    box.append(el('p', `Câu ${String(item.question_id).slice(0, 8)}: ${score} · ${item.state || item.submission_status}`));
  }
}

let assignments = [];
let currentImportDetail = null;

async function loadClass() {
  const classId = $('#class-select').value;
  currentImport = null;
  currentImportDetail = null;
  lastObject = null;
  $('#review').hidden = true;
  $('#admit-button').disabled = true;
  setText('upload-status', '');
  setText('admit-status', '');
  if (!classId) {
    $('#assignment-select').replaceChildren();
    $('#learner-select').replaceChildren();
    return;
  }
  const [assignmentData, studentData] = await Promise.all([
    request(`/assessment/assignments?class_id=${classId}`),
    request(`/classes/${classId}/students?limit=100`),
  ]);
  assignments = assignmentData.data.items || [];
  const assignmentSelect = $('#assignment-select');
  assignmentSelect.replaceChildren();
  for (const item of assignments) {
    const option = el('option', item.title);
    option.value = item.id;
    assignmentSelect.append(option);
  }
  const learnerSelect = $('#learner-select');
  learnerSelect.replaceChildren();
  const placeholder = el('option', 'Chưa chọn học sinh');
  placeholder.value = '';
  learnerSelect.append(placeholder);
  for (const student of studentData.data.items || []) {
    const option = el('option', student.display_name || student.external_id || student.id);
    option.value = student.id;
    learnerSelect.append(option);
  }
  buildMapping();
}

async function ready() {
  const session = getSession();
  const classSelect = $('#class-select');
  classSelect.replaceChildren();
  for (const item of session.classes) {
    const option = el('option', item.name);
    option.value = item.id;
    classSelect.append(option);
  }
  classSelect.addEventListener('change', () => loadClass().catch(error => setText('notice', error.message)));
  $('#assignment-select').addEventListener('change', () => buildMapping());
  $('#upload-button').addEventListener('click', () => upload().catch(error => setText('notice', error.message)));
  $('#admit-button').addEventListener('click', () => admit().catch(error => setText('notice', error.message)));
  $('#refresh-button').addEventListener('click', () => refresh().catch(error => setText('notice', error.message)));
  $('#reload-button').addEventListener('click', () => refresh().catch(error => setText('notice', error.message)));
  $('#save-revision').addEventListener('click', () => saveRevision().catch(error => setText('notice', error.message)));
  $('#submit-button').addEventListener('click', () => submit().catch(error => setText('notice', error.message)));
  $('#check-result').addEventListener('click', () => readResults().catch(error => setText('notice', error.message)));
  try {
    await loadClass();
  } catch (error) {
    setText('notice', error.message);
  }
}

await boot(ready);
