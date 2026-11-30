import {importFieldLabel, assessmentLabel, questionLabel, conceptTitle, conceptDescription, conceptCurriculumMeta, conceptSampleTask} from '/teacher-language.js';
let ctx;
let classId = null;
let epoch = 0;
let attempts = [];
let contentSnapshots = [];
let preview = null;
let correctionKey = null;
let correctionDrafts = new Map();
let previewPage = 0;
let canImport = true;
const PREVIEW_PAGE_SIZE = 40;

const $ = selector => document.querySelector(selector);
const command = (path, body, key = crypto.randomUUID()) => ctx.api(path, {
  method: 'POST',
  headers: {'Idempotency-Key': key},
  body: JSON.stringify(body),
});

function action(button, work, scenario = null) {
  const actionEpoch=epoch;
  button.disabled = true;
  ctx.status();
  if (scenario) ctx.startTask?.(scenario);
  return Promise.resolve().then(work).catch(error => {
    if(actionEpoch!==epoch)return;
    if (scenario) ctx.abortTask?.(scenario);
    ctx.status(error.message);
  }).finally(() => {
    button.disabled = false;
  });
}

function selectedAttempt() {
  return attempts.find(item => item.id === $('#import-attempt')?.value) || null;
}

function renderCodeGuide() {
  const node=$('#import-code-guide');if(!node)return;
  const attempt=selectedAttempt();
  const content=contentSnapshots.find(s=>s.id===attempt?.content_id)?.payload;
  if (!content) {
    node.innerHTML = '<p>Chọn lần đánh giá để xem mã câu hỏi và tiêu chí.</p>';
    return;
  }
  const questions = content.assessment?.questions || [];
  const rows = questions.map((q, idx) => {
    const title = conceptTitle(content, q.concept_id);
    const desc = conceptDescription(content, q.concept_id);
    const sample = conceptSampleTask(content, q.concept_id);
    const meta = conceptCurriculumMeta(q.concept_id);
    const samplePrompt = sample?.prompt || meta?.samplePrompt || 'Đề bài đánh giá theo tiêu chí.';
    const sampleAnswer = sample?.answer_key || meta?.sampleAnswer || 'Theo tiêu chí chuẩn.';
    const textbook = meta?.textbookRef || 'SGK KHTN 8';
    return `<tr>
      <td><strong>Câu ${idx + 1}</strong></td>
      <td><strong>${ctx.escapeHtml(title)}</strong><br><small class="muted">${ctx.escapeHtml(desc)}</small><br><small class="curriculum-ref">📖 <em>${ctx.escapeHtml(textbook)}</em></small></td>
      <td><small class="prompt-preview"><strong>Đề bài mẫu:</strong> <em>"${ctx.escapeHtml(samplePrompt)}"</em><br><strong>Đáp án chuẩn:</strong> ${ctx.escapeHtml(sampleAnswer)}</small></td>
      <td><code>${ctx.escapeHtml(q.id)}</code></td>
      <td><code>${ctx.escapeHtml(q.criterion_id)}</code><br><small class="muted">(hoặc: <em>${ctx.escapeHtml(title)}</em>)</small></td>
    </tr>`;
  }).join('');

  node.innerHTML = `<div class="import-code-guide-box">
    <div class="import-guide-header">
      <p><strong>Ý nghĩa các cột dữ liệu trong tệp CSV nhập kết quả:</strong></p>
      <p>Hệ thống theo dõi tiến độ của học sinh theo từng <em>tiêu chí năng lực cốt lõi</em>. Đề kiểm tra hiện tại theo dõi <strong>4 kỹ năng trực tiếp</strong> (Câu 1 đến Câu 4) trên tổng số <strong>8 kỹ năng trong Khung ma trận năng lực KHTN</strong>:</p>
      <p><a href="#curriculum-workspace" class="secondary-button curriculum-detail-link">☷ Xem chi tiết toàn bộ 8 kỹ năng &amp; Khung năng lực KHTN →</a></p>
    </div>
    <ul class="import-guide-bullets">
      <li><strong>Cột 'Câu hỏi':</strong> Điền mã câu trong đề (<code>${questions.map(q=>q.id).join('</code>, <code>')}</code> hoặc có thể ghi trực tiếp <em>Câu 1, Câu 2...</em>).</li>
      <li><strong>Cột 'Tiêu chí chấm':</strong> Điền mã năng lực tương ứng (<code>${questions.map(q=>q.criterion_id).join('</code>, <code>')}</code>) hoặc <strong>thầy/cô có thể điền trực tiếp tên kỹ năng tiếng Việt</strong> (ví dụ: <em>Đổi đơn vị thể tích</em>, <em>Đọc hệ số phương trình</em>). Hệ thống đều tự động nhận diện và phân loại chính xác.</li>
    </ul>
    <div class="mvc-table-scroll">
      <table class="mvc-table">
        <thead>
          <tr>
            <th scope="col">Câu trong bài</th>
            <th scope="col">Kỹ năng / Năng lực đánh giá &amp; Mô tả</th>
            <th scope="col">Ví dụ câu hỏi trong đề</th>
            <th scope="col">Mã điền 'Câu hỏi'</th>
            <th scope="col">Mã điền 'Tiêu chí chấm'</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  </div>`;
}

function show(message = '') {
  const output = $('#import-message');
  if (output) output.textContent = message;
}

function renderPreview() {
  const output = $('#import-preview');
  if (!output) return;
  if (!preview) {
    output.innerHTML = '<p>Chưa có tệp xem trước.</p>';
    return;
  }
  const issuesByRow = new Map();
  for (const issue of preview.issues || []) {
    if (!issuesByRow.has(issue.row)) issuesByRow.set(issue.row, []);
    issuesByRow.get(issue.row).push(issue);
  }
  const correctionFields = new Map();
  for (const issue of preview.issues || []) {
    if (issue.row > 1 && issue.field && issue.field !== 'row' && issue.field !== 'headers') {
      const row = preview.rows.find(item => item.line === issue.row);
      if (row && !correctionFields.has(`${issue.row}:${issue.field}`)) {
        correctionFields.set(`${issue.row}:${issue.field}`, {issue, row});
      }
    }
  }
  // Keep DOM work bounded for a school-sized result file. The server retains
  // every parsed row and issue; the pager only controls the visible table.
  const allRows = preview.rows || [];
  const pageCount = Math.max(1, Math.ceil(allRows.length / PREVIEW_PAGE_SIZE));
  previewPage = Math.min(previewPage, pageCount - 1);
  const pageStart = previewPage * PREVIEW_PAGE_SIZE;
  const visibleRows = allRows.slice(pageStart, pageStart + PREVIEW_PAGE_SIZE);
  const rows = visibleRows.map(row => {
    const issues = issuesByRow.get(row.line) || [];
    const values = row.values || {};
    return `<tr${issues.length ? ' class="mvc-import-invalid"' : ''}><td>${row.line}</td><td>${ctx.escapeHtml(values.external_student_id)}</td><td>${ctx.escapeHtml(values.question_id)}</td><td>${ctx.escapeHtml(values.recorded_unit)}</td><td>${issues.map(issue => ctx.escapeHtml(issue.message)).join('<br>') || 'Hợp lệ'}</td></tr>`;
  }).join('');
  const corrections = [...correctionFields.values()].map(({issue, row}) => {
    const draft = correctionDrafts.get(`${issue.row}:${issue.field}`) || {};
    const value = draft.value ?? row.values?.[issue.field] ?? '';
    const reason = draft.reason ?? '';
    return `<fieldset class="mvc-import-correction"><legend>Dòng ${issue.row} · ${importFieldLabel(issue.field)}</legend><label>Giá trị sửa<input data-import-value="${issue.row}:${ctx.escapeHtml(issue.field)}" value="${ctx.escapeHtml(value)}" maxlength="500"></label><label>Lý do sửa<input data-import-reason="${issue.row}:${ctx.escapeHtml(issue.field)}" value="${ctx.escapeHtml(reason)}" maxlength="300" placeholder="Ví dụ: sửa đơn vị theo phiếu chấm" required></label></fieldset>`;
  }).join('');
  const canCommit = preview.state === 'VALID' && preview.invalid === 0 && preview.issues.length === 0;
  const pager = pageCount > 1 ? `<nav class="mvc-import-pager" aria-label="Phân trang bản xem trước"><button id="import-preview-prev" class="secondary-button" type="button" ${previewPage === 0 ? 'disabled' : ''}>Trang trước</button><span aria-live="polite">Dòng ${pageStart + 1}–${Math.min(pageStart + PREVIEW_PAGE_SIZE, allRows.length)} / ${allRows.length}</span><button id="import-preview-next" class="secondary-button" type="button" ${previewPage >= pageCount - 1 ? 'disabled' : ''}>Trang sau</button></nav>` : '';
  output.innerHTML = `<div class="mvc-import-summary"><strong>${ctx.escapeHtml(preview.filename)}</strong><span>${preview.supplied} dòng nhập · ${preview.valid} hợp lệ · ${preview.invalid} lỗi · ${preview.missing} ô còn thiếu</span><span>Phiên bản xem trước ${preview.version}</span></div>${preview.issues.length ? `<div class="mvc-warning" role="alert"><strong>Cần sửa trước khi xác nhận.</strong><ul>${preview.issues.slice(0, 20).map(issue => `<li>Dòng ${issue.row} · ${importFieldLabel(issue.field)}: ${ctx.escapeHtml(issue.message)}</li>`).join('')}</ul>${preview.issues.length > 20 ? `<p>Còn ${preview.issues.length - 20} lỗi khác trong tệp.</p>` : ''}</div>` : '<p class="mvc-success">Tất cả dòng đã qua kiểm tra cấu trúc và phạm vi. Đối chiếu với phiếu chấm trước khi xác nhận.</p>'}<div class="mvc-table-scroll"><table class="mvc-table"><caption>Chi tiết tệp xem trước</caption><thead><tr><th scope="col">Dòng</th><th scope="col">Mã học sinh</th><th scope="col">Câu hỏi</th><th scope="col">Đơn vị</th><th scope="col">Kiểm tra</th></tr></thead><tbody>${rows || '<tr><td colspan="5">Tệp chưa có dòng dữ liệu.</td></tr>'}</tbody></table></div>${pager}${corrections ? `<form id="import-correction-form"><h3>Sửa dòng lỗi</h3>${corrections}<button id="import-correct" class="secondary-button" type="submit">Lưu sửa và tạo bản xem trước mới</button></form>` : ''}${canCommit ? '<label class="mvc-import-confirm"><input id="import-confirm" type="checkbox"> Tôi xác nhận đây là kết quả đã được giáo viên hoặc nhà trường chấm.</label><button id="import-commit" class="primary-button" type="button">Xác nhận nhập kết quả</button>' : ''}`;
  const previousPage = $('#import-preview-prev');
  if (previousPage) previousPage.onclick = () => { previewPage -= 1; renderPreview(); };
  const nextPage = $('#import-preview-next');
  if (nextPage) nextPage.onclick = () => { previewPage += 1; renderPreview(); };
  for (const input of output.querySelectorAll('[data-import-value], [data-import-reason]')) {
    input.oninput = () => {
      const key = input.dataset.importValue || input.dataset.importReason;
      const draft = correctionDrafts.get(key) || {};
      if (input.dataset.importValue !== undefined) draft.value = input.value;
      else draft.reason = input.value;
      correctionDrafts.set(key, draft);
    };
  }
  const form = $('#import-correction-form');
  if (form) form.onsubmit = event => {
    event.preventDefault();
    action($('#import-correct'), async () => {
      const requestEpoch=epoch, original=preview;
      const corrections = [...correctionFields.values()].map(({issue}) => ({
        key: `${issue.row}:${issue.field}`,
        row: issue.row,
        field: issue.field,
        value: correctionDrafts.get(`${issue.row}:${issue.field}`)?.value ?? $(`[data-import-value="${issue.row}:${issue.field}"]`).value,
        reason: correctionDrafts.get(`${issue.row}:${issue.field}`)?.reason ?? $(`[data-import-reason="${issue.row}:${issue.field}"]`).value,
      })).filter(item => item.reason.trim()).map(({key, ...item}) => item);
      if (!corrections.length) throw new Error('Nhập lý do cho ít nhất một dòng cần sửa.');
      const next = await command(`/imports/results/previews/${original.id}/revisions`, {
        expected_version: original.version,
        corrections,
      }, correctionKey || (correctionKey = crypto.randomUUID()));
      if(requestEpoch!==epoch||preview?.id!==original.id)return;
      preview = next;
      correctionKey = null;
      correctionDrafts.clear();
      previewPage = 0;
      show('Đã tạo bản xem trước mới; kiểm tra lại các dòng trước khi xác nhận.');
      renderPreview();
      void ctx.track?.('CORRECTION_RECORDED', 'result-import-v1', {metadata: {rows: String(corrections.length)}});
    }, 'result-import-v1');
  };
  const commitButton = $('#import-commit');
  if (commitButton) commitButton.onclick = event => action(event.target, async () => {
    const requestEpoch=epoch, original=preview, originalClassId=classId;
    if (!$('#import-confirm').checked) throw new Error('Cần xác nhận kết quả đã được giáo viên hoặc nhà trường chấm.');
    const result = await command(`/imports/results/previews/${original.id}/commit`, {
      expected_version: original.version,
      source_sha256: original.source_sha256,
      teacher_confirmed: true,
    });
    document.dispatchEvent(new CustomEvent('evidence-changed', {detail: {classId:originalClassId}}));
    if(requestEpoch!==epoch||preview?.id!==original.id)return;
    preview = {...original, ...result, state: result.state};
    show(`Đã nhập ${result.created} kết quả; lần lặp lại: ${result.replayed}.`);
    renderPreview();
    void ctx.track?.('TASK_SAVED', 'result-import-v1', {metadata: {created: String(result.created), replayed: String(result.replayed)}});
  }, 'result-import-v1');
}

function resetPreview(message = '') {
  preview = null;
  correctionKey = null;
  correctionDrafts.clear();
  previewPage = 0;
  show(message);
  renderPreview();
}

export function setupImports(context) {
  ctx = context;
  const section = document.createElement('section');
  section.id = 'imports-workspace';
  section.className = 'panel mvc-panel';
  section.innerHTML = '<h2>Nhập kết quả đã chấm</h2><p>Kiểm tra tệp theo đúng lớp và lần đánh giá. Bản xem trước phải hết lỗi và cần xác nhận của giáo viên trước khi ghi kết quả.</p><p><a id="import-template" href="/result-template.csv" download="mau-ket-qua-tieng-viet.csv">Tải mẫu CSV tiếng Việt</a></p><details><summary>Hướng dẫn điền tệp mẫu CSV</summary><p>Tệp CSV kết quả gồm 7 cột: <strong>Mã học sinh</strong>, <strong>Câu hỏi</strong>, <strong>Tiêu chí chấm</strong>, <strong>Kết quả chấm</strong> (<em>Đã làm được</em>, <em>Chưa làm được</em> hoặc <em>Chưa đủ thông tin</em>), <strong>Câu trả lời</strong> (đáp án học sinh ghi trên bài), <strong>Đơn vị</strong>, <strong>Nguồn chấm</strong> (<em>Giáo viên</em> hoặc <em>Nhà trường</em>). Thầy/cô xem bảng tra cứu bên dưới để nắm rõ mã câu hỏi, năng lực đánh giá và bài học tương ứng trong SGK.</p><div id="import-code-guide"></div></details><form id="import-form"><div class="mvc-toolbar"><div><label for="import-attempt">Lần đánh giá</label><select id="import-attempt" required><option value="">Đang tải…</option></select></div><div><label for="import-file">Tệp CSV kết quả</label><div class="teacher-file-picker"><span aria-hidden="true">Chọn tệp CSV</span><input id="import-file" type="file" accept=".csv,text/csv" aria-describedby="import-file-name" required></div><span id="import-file-name" class="teacher-file-name" role="status">Chưa chọn tệp</span></div></div><button id="import-preview-button" class="primary-button" type="submit">Kiểm tra tệp</button></form><p id="import-message" role="status"></p><div id="import-preview" role="region" aria-live="polite" aria-label="Kết quả xem trước tệp"><p>Chưa có tệp xem trước.</p></div>';
  const metrics = $('#evaluation-title')?.closest('section');
  if (metrics) metrics.before(section); else $('#workspace').append(section);
  $('#import-attempt').onchange=()=>{epoch++;resetPreview();renderCodeGuide();};
  $('#import-file').onchange=()=>{epoch++;resetPreview();$("#import-file-name").textContent=$("#import-file").files?.[0]?.name||'Chưa chọn tệp';};
  $('#import-form').onsubmit = event => {
    event.preventDefault();
    epoch++;
    action($('#import-preview-button'), async () => {
      const requestEpoch=epoch;
      const attempt = selectedAttempt();
      const file = $('#import-file').files?.[0];
      if (!attempt || !file) throw new Error('Chọn lần đánh giá và tệp CSV.');
      if (file.size > 5 * 1024 * 1024) throw new Error('Tệp vượt quá 5 MiB.');
      const source = await file.text();
      const response = await command('/imports/results/previews', {attempt_id: attempt.id, filename: file.name, content: source});
      if(requestEpoch!==epoch||selectedAttempt()?.id!==attempt.id)return;
      preview=response;
      correctionKey = null;
      correctionDrafts.clear();
      previewPage = 0;
      show('Đã kiểm tra tệp; xem lỗi và sửa ngay trên bản xem trước.');
      renderPreview();
      void ctx.track?.('SOURCE_PREPARED', 'result-import-v1', {metadata: {rows: String(preview.supplied)}});
    }, 'result-import-v1');
  };
}

export function clearImports() {
  epoch += 1;
  classId = null;
  attempts = [];
  contentSnapshots=[];
  renderCodeGuide();
  canImport = true;
  resetPreview();
  const select = $('#import-attempt');
  if (select) select.replaceChildren(new Option('Chưa chọn lớp', ''));
  const file = $('#import-file');
  if (file) file.value = '';
  const filename=$('#import-file-name');if(filename)filename.textContent='Chưa chọn tệp';
}

export async function refreshImports(nextClassId) {
  classId = nextClassId;
  const mine = ++epoch;
  contentSnapshots=[];renderCodeGuide();
  resetPreview();
  if (!nextClassId) {
    const select = $('#import-attempt');
    if (select) select.replaceChildren(new Option('Chưa chọn lớp', ''));
    return;
  }
  const [data,content] = await Promise.all([ctx.api(`/classes/${nextClassId}/attempts`),ctx.api('/content')]);
  if (mine !== epoch || nextClassId !== ctx.state.classId) return;
  attempts = data.items || [];
  contentSnapshots=content.items||[];
  canImport = data.can_import !== false;
  const select = $('#import-attempt');
  select.replaceChildren(...attempts.map((item,index) => new Option(assessmentLabel(item,index), item.id)));
  if (!attempts.length) select.append(new Option('Chưa có lần đánh giá', ''));
  renderCodeGuide();
  const file = $('#import-file');
  const button = $('#import-preview-button');
  if (file) file.disabled = !canImport;
  if (button) button.disabled = !canImport;
  show(!canImport ? 'Tài khoản này chỉ được xem lớp; cần quyền nhập kết quả của giáo viên.' : attempts.length ? '' : 'Lớp này chưa có lần đánh giá để nhập.');
}
