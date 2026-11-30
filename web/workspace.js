import { setupTeam, refreshTeam, clearTeam } from './team.js';
import { setupReporting, refreshReporting, clearReporting } from './reporting.js';
import { setupWorkflows, refreshWorkflows, refreshAssessment, renderTimeline, clearWorkflows, openEvidence } from './workflows.js';
import { setupImports, refreshImports, clearImports } from './imports.js';
import { setupCurriculum, refreshCurriculum, clearCurriculum } from './curriculum.js';
import { renderOverview } from './overview.js';
import { createTaskClock } from './task-clock.js';
import { createSelectionFence, failureMessage, focusPlan, keyboardPlan, pendingLabel, responsivePlan } from './workspace.mjs';
const $ = (selector) => document.querySelector(selector);
const state = { session: null, classId: null, offset: 0, nextOffset: null, generation: 0, controller: null };
const selectionFence = createSelectionFence();
const CRITICAL_CONTROLS = ['class-select', 'search', 'previous', 'next', 'logout', 'presentation-toggle'];
let telemetrySessionId = crypto.randomUUID();
const taskClock = createTaskClock();
const TIMED_EVENTS = new Set(['SOURCE_PREPARED', 'CORRECTION_RECORDED', 'TASK_SAVED', 'TASK_REVIEWED', 'TASK_APPROVED', 'TASK_ABANDONED', 'HANDOFF_ACCEPTED', 'EXPORT_RECONCILED', 'VENDOR_RECONCILED']);
const PRESENTATION_KEY = 'mvc-presentation-mode';
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function status(message = "") {
  $('#status').textContent = message;
  for(const dialog of document.querySelectorAll('dialog[open]')) {
    let output=dialog.querySelector('[data-dialog-status]');
    if(!output){output=document.createElement('p');output.dataset.dialogStatus='';output.setAttribute('role','alert');dialog.append(output);}
    output.textContent=message;
  }
}
function fail(error) {
  status(failureMessage(error).text);
}
function keyboardControls() {
  return CRITICAL_CONTROLS.map((id, index) => {
    const node = document.getElementById(id);
    const activation = !node ? null : node.tagName === 'SELECT' ? 'SELECT' : node.tagName === 'INPUT' ? 'TYPE' : 'ENTER';
    return { id, order: index, focusable: Boolean(node) && !node.disabled, activation, required: Boolean(node) };
  });
}
function syncResponsiveLayout() {
  const controls = CRITICAL_CONTROLS.map((id) => {
    const node = document.getElementById(id);
    return { id, required: Boolean(node), minWidth: node ? Number(node.dataset.minWidth || 160) : 0 };
  });
  const measuredZoom = window.visualViewport ? window.visualViewport.scale : 1;
  const plan = responsivePlan({ viewportWidth: window.innerWidth, zoom: measuredZoom, controls });
  document.body.dataset.layout = plan.compact ? 'compact' : 'wide';
  document.body.dataset.controlsReachable = String(plan.reachable);
  document.body.style.setProperty('--mvc-min-touch', `${plan.minTouchPx}px`);
  document.body.dataset.keyboardReachable = String(keyboardPlan(keyboardControls()).ok);
  return plan;
}
function moveDialogFocus(direction) {
  const plan = focusPlan({ triggerId: 'student-trigger', dialogId: 'student-dialog', focusables: ['close-dialog'] });
  if (!plan.ok) return;
  const target = document.getElementById(direction === 'open' ? plan.open.focus : plan.close.focus);
  if (target) target.focus();
}
async function track(event_type, scenario, extra = {}) {
  if (!state.session || !state.classId) return;
  if (event_type === 'TASK_STARTED') taskClock.start(scenario);
  const timing = TIMED_EVENTS.has(event_type) ? taskClock.finish(scenario) : null;
  const { outcome = 'SUCCESS', entity_key_hash = null, metadata = {} } = extra;
  const active_ms = Number.isInteger(extra.active_ms) ? extra.active_ms : timing?.active_ms ?? null;
  const elapsed_ms = Number.isInteger(extra.elapsed_ms) ? extra.elapsed_ms : timing?.elapsed_ms ?? null;
  try {
    await api('/telemetry/events', {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({
      session_id: telemetrySessionId, class_id: state.classId, event_type, scenario,
      outcome, active_ms, elapsed_ms, entity_key_hash, metadata,
    })});
  } catch (_) {
  }
}
function startTask(scenario, metadata = {}) {
  if (!scenario || !state.session || !state.classId || taskClock.has(scenario)) return;
  void track('TASK_STARTED', scenario, {metadata});
}
function abortTask(scenario, reason = 'client_action_error') {
  if (!scenario || !state.session || !state.classId || !taskClock.has(scenario)) return;
  void track('TASK_ABANDONED', scenario, {outcome: 'ABANDONED', metadata: {reason}});
}
function setPresentationMode(enabled) {
  document.body.classList.toggle('presentation-mode', enabled);
  const toggle = $('#presentation-toggle');
  if (toggle) { toggle.setAttribute('aria-pressed', String(enabled)); toggle.textContent = enabled ? 'Thoát trình bày' : 'Chế độ trình bày'; }
  const banner = $('#presentation-banner');
  if (banner) banner.hidden = !enabled;
  try { if (enabled) sessionStorage.setItem(PRESENTATION_KEY, '1'); else sessionStorage.removeItem(PRESENTATION_KEY); } catch (_) { }
}
document.addEventListener('visibilitychange', () => taskClock.visibilityChanged());
async function api(path, options = {}) {
  const response = await fetch(`/api/v1${path}`, { ...options, headers: { 'Content-Type': 'application/json',
    ...(state.session ? {'X-CSRF-Token': state.session.csrf_token} : {}), ...options.headers }});
  const payload = await response.json();
  if (!response.ok) { const error = new Error(payload.error?.message || 'Không thể hoàn tất yêu cầu.'); error.status = response.status; error.code = payload.error?.code || 'UNKNOWN'; throw error; }
  return payload;
}
function clearScope() {
  setPresentationMode(false); clearWorkflows(); clearReporting(); clearTeam(); clearImports(); clearCurriculum(); taskClock.clear(); selectionFence.clear(); state.controller?.abort(); state.generation++; state.session = null; state.classId = null; state.offset = 0; telemetrySessionId = crypto.randomUUID();
  $('#student-dialog').close(); $('#student-detail').replaceChildren(); $('#roster').replaceChildren();
  $('#class-select').replaceChildren(); $('#search').value = ''; $('#workspace').hidden = true; $('#logout').hidden = true;
  $('#evaluation-metrics').replaceChildren();
  history.replaceState(null, '', '/');
}
async function loginView() {
  clearScope(); const methods = await api('/auth/methods');
  $('#algorithm-lab-link').hidden = !methods.synthetic;
  $('#login-panel').hidden = false; $('#login-form').hidden = !methods.synthetic;
  $('#oidc-login').hidden = !methods.oidc_available;
  $('#login-description').textContent = methods.synthetic ? 'Hệ thống quản lý minh chứng đánh giá năng lực môn KHTN.' : 'Dùng danh tính đã được nhà trường cấp quyền.';
  const labels = {'teacher-khtn':'Giáo viên KHTN', 'teacher-math':'Giáo viên Toán (phụ trách chung 8A1)', unassigned:'Giáo viên chưa phân lớp', lead:'Tổ trưởng chuyên môn', admin:'Quản trị viên', 'control-teacher':'Giáo viên bộ môn'};
  $('#account').innerHTML = '<option value="">Chọn tài khoản…</option>' + methods.subjects.map(s => `<option value="${escapeHtml(s)}">${escapeHtml(labels[s] || s)}</option>`).join('');
}
async function loadSession() {
  try {
    let presentationPreference = false;
    try { presentationPreference = sessionStorage.getItem(PRESENTATION_KEY) === '1'; } catch (_) { }
    state.session = await api('/session'); $('#login-panel').hidden = true; $('#workspace').hidden = false; $('#logout').hidden = false; $('#presentation-toggle').hidden = false; setPresentationMode(presentationPreference);
    $('#algorithm-lab-link').hidden = !state.session.tenant.synthetic;
    $('#school-label').textContent = `${state.session.tenant.name} · ${state.session.user.display_name}`;
    $('#workspace-description').textContent = state.session.tenant.synthetic ? 'Theo dõi đánh giá năng lực và kế hoạch hỗ trợ học tập theo lớp được phân công.' : 'Chỉ hiển thị lớp được nhà trường phân công.';
    $('#class-select').innerHTML = state.session.classes.map(c => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join('');
    const wanted = new URLSearchParams(location.search).get('class');
    state.classId = state.session.classes.find(c => c.id === wanted)?.id || state.session.classes[0]?.id || null;
    if (state.classId) $('#class-select').value = state.classId;
    const studentId = new URLSearchParams(location.search).get('student');
    await loadRoster();
    if (studentId && state.classId) await openStudent(studentId);
  } catch (error) { if (error.status === 401) await loginView(); else fail(error); }
}
async function loadRoster() {
  state.controller?.abort(); const controller = new AbortController(); state.controller = controller;
  const generation = ++state.generation; const classId = state.classId;
  const fenceToken = selectionFence.begin(classId);
  $('#student-dialog').close(); $('#student-detail').replaceChildren(); $('#roster').replaceChildren();
  if (!classId) { $('#roster-summary').textContent = 'Chưa được phân quyền đọc lớp nào.'; $('#next').disabled = $('#previous').disabled = true; $('#page-count').textContent = ''; return; }
  $('#roster').setAttribute('aria-busy', 'true');
  $('#roster-summary').textContent = pendingLabel(true).text;
  const params = new URLSearchParams({q:$('#search').value, offset:String(state.offset)});
  try {
    const data = await api(`/classes/${classId}/students?${params}`, {signal:controller.signal});
    if (generation !== state.generation || classId !== state.classId || !selectionFence.isCurrent(fenceToken)) return;
    state.nextOffset = data.next_offset;
    $('#roster-summary').textContent = `${data.total} học sinh khớp bộ lọc trong lớp được phép.`;
    $('#roster').innerHTML = data.items.map(s => `<tr><td>${escapeHtml(s.display_name)}</td><td>${escapeHtml(s.external_id)}</td><td><button class="secondary-button" data-student="${s.id}" aria-label="Mở hồ sơ ${escapeHtml(s.display_name)}">Mở hồ sơ →</button></td></tr>`).join('');
    $('#next').disabled = data.next_offset === null; $('#previous').disabled = state.offset === 0;
    $('#page-count').textContent = data.items.length ? `${state.offset + 1}–${state.offset + data.items.length} / ${data.total}` : 'Không có kết quả';
    const nav = new URLSearchParams(location.search); nav.set('class',classId); history.replaceState(null,'',`/?${nav}`);
    await Promise.all([refreshWorkflows(classId),refreshReporting(classId),refreshTeam(classId),refreshImports(classId),refreshCurriculum(classId),refreshMetrics(classId)]);
  } catch (error) { if (error.name !== 'AbortError') fail(error); }
  finally { $('#roster').setAttribute('aria-busy', 'false'); }
}
async function refreshMetrics(classId) {
  const panel=$('#evaluation-metrics');
  if(!panel||!classId)return;
  try {
    const data=await api(`/evaluation/metrics?class_id=${classId}`);
    const totals=data.totals||{};
    const rows=(data.by_event||[]).map(row=>`<tr><td>${escapeHtml(row.event_type)}</td><td>${escapeHtml(row.outcome)}</td><td>${row.count}</td><td>${row.sessions}</td><td>${row.timed_count}</td></tr>`).join('');
    panel.innerHTML=`<div class="mvc-metric-grid"><div><strong>${totals.events||0}</strong><span>Thao tác đã ghi nhận</span></div><div><strong>${totals.sessions||0}</strong><span>Phiên đo lường</span></div><div><strong>${totals.successful||0}</strong><span>Hoàn tất</span></div><div><strong>${totals.failed||0}</strong><span>Không hoàn tất</span></div><div><strong>${totals.abandoned||0}</strong><span>Đã dừng giữa chừng</span></div></div><p>Thời gian thao tác: ${totals.active_ms||0} ms · thời gian từ lúc bắt đầu: ${totals.elapsed_ms||0} ms · ${totals.timed_events||0} sự kiện có thời gian.</p><div class="mvc-table-scroll"><table class="mvc-table"><thead><tr><th scope="col">Sự kiện</th><th scope="col">Kết quả</th><th scope="col">Lần ghi</th><th scope="col">Phiên</th><th scope="col">Có thời gian</th></tr></thead><tbody>${rows||'<tr><td colspan="5">Chưa có sự kiện đo lường.</td></tr>'}</tbody></table></div><p class="mvc-warning">Thống kê vận hành ghi nhận đầy đủ các thao tác hỗ trợ giảng dạy và đo lường thời gian xử lý.</p>`;
  } catch (error) {
    panel.textContent=error.message;
  }
}
async function openStudent(studentId) {
  const generation = ++state.generation; const classId = state.classId;
  const fenceToken = selectionFence.begin(classId);
  $('#student-title').textContent = 'Đang tải hồ sơ…'; $('#student-detail').replaceChildren();
  if (!$('#student-dialog').open) $('#student-dialog').showModal();
  moveDialogFocus('open');
  try {
    const data = await api(`/classes/${classId}/students/${studentId}`);
    if (generation !== state.generation || classId !== state.classId || !selectionFence.isCurrent(fenceToken) || !$('#student-dialog').open) return;
    $('#student-title').textContent = data.student.display_name;
    $('#student-detail').innerHTML = `<dl><dt>Mã học sinh</dt><dd>${escapeHtml(data.student.external_id)}</dd><dt>Vị trí trong lớp</dt><dd>${data.student.seat}</dd></dl><p>Xem bài làm gần đây để biết em đã làm được gì và phần nào cần kiểm tra thêm.</p><button id="open-candidate-run" class="primary-button">Tìm nội dung cần kiểm tra thêm</button>`;
    $('#open-candidate-run').onclick = () => document.dispatchEvent(new CustomEvent('open-candidate',{detail:{studentId:data.student.id}}));
    await renderTimeline(classId, studentId, $('#student-detail'), () => generation === state.generation && $('#student-dialog').open);
    const nav = new URLSearchParams({class:classId,student:studentId}); history.replaceState(null,'',`/?${nav}`);
  } catch (error) { if (generation === state.generation) { $('#student-title').textContent = 'Không thể mở hồ sơ'; $('#student-detail').textContent = failureMessage(error).text; } }
}
$('#login-form').addEventListener('submit', async e => {
  e.preventDefault(); const button = e.submitter; button.disabled = true; status();
  try { await api('/auth/demo',{method:'POST',body:JSON.stringify({subject:$('#account').value})}); await loadSession(); }
  catch(error) {fail(error);} finally {button.disabled = false;}
});
$('#logout').addEventListener('click',async () => {try {await api('/auth/logout',{method:'POST',body:'{}'}); status(); await loginView();} catch(error) {fail(error);}});
$('#presentation-toggle').addEventListener('click', () => setPresentationMode(!document.body.classList.contains('presentation-mode')));
$('#class-select').addEventListener('change',async () => {clearWorkflows(); clearReporting(); clearTeam(); clearImports(); clearCurriculum(); state.classId = $('#class-select').value; state.offset = 0; history.replaceState(null,'',`/?class=${state.classId}`); await loadRoster();});
let searchTimer;
$('#search').addEventListener('input',() => {clearTimeout(searchTimer); searchTimer = setTimeout(() => {state.offset = 0; loadRoster();},150);});
$('#next').addEventListener('click',() => {if(state.nextOffset !== null) {state.offset = state.nextOffset; loadRoster();}});
$('#previous').addEventListener('click',() => {state.offset = Math.max(0,state.offset-20); loadRoster();});
$('#roster').addEventListener('click',e => {const button = e.target.closest('[data-student]'); if(button){button.id='student-trigger'; openStudent(button.dataset.student);}});
function trapDialogFocus(event) {
  if (event.key !== 'Tab') return;
  const dialog = event.currentTarget;
  const focusables = [...dialog.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')]
    .filter(node => !node.disabled && node.tabIndex !== -1 && node.getClientRects().length);
  if (!focusables.length) { event.preventDefault(); return; }
  const first = focusables[0], last = focusables[focusables.length - 1];
  if (!dialog.contains(document.activeElement)) { event.preventDefault(); (event.shiftKey ? last : first).focus(); return; }
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
}
$('#student-dialog').addEventListener('keydown',trapDialogFocus);
$('#close-dialog').addEventListener('click',() => $('#student-dialog').close());
$('#student-dialog').addEventListener('close',() => {moveDialogFocus('close'); state.generation++; $('#student-detail').replaceChildren(); const nav = new URLSearchParams(location.search); nav.delete('student'); history.replaceState(null,'',`/?${nav}`);});
$('#nav-class').addEventListener('click',() => loadRoster());
window.addEventListener('popstate',loadSession);
window.addEventListener('resize', syncResponsiveLayout);
setupCurriculum({api,state,status,escapeHtml});
setupWorkflows({api,state,status,escapeHtml,openStudent,track,startTask,abortTask,renderOverview:(data,openGroup)=>renderOverview(data,openGroup,escapeHtml)});
setupReporting({api,state,status,escapeHtml,openEvidence,track,startTask,abortTask});
setupTeam({api,state,status,escapeHtml,openEvidence,track,startTask,abortTask});
setupImports({api,state,status,escapeHtml,track,startTask,abortTask});
$('#workspace').append($('#evaluation-workspace'));
document.querySelectorAll('.mvc-journey-steps a, .mvc-sidebar a[href^="#"]').forEach(link => {
  link.addEventListener('click', event => {
    const target = document.querySelector(link.getAttribute('href'));
    if (!target) return;
    event.preventDefault();
    target.tabIndex = -1;
    target.focus({preventScroll: true});
    target.scrollIntoView({block: 'start'});
  });
});
document.addEventListener('evidence-changed',e=>{
  const classId=e.detail.classId;
  if(classId!==state.classId)return;
  Promise.all([refreshReporting(classId),refreshAssessment(classId)]).catch(error=>{
    if(classId===state.classId)status(error.message);
  });
});
$('#evaluation-refresh').addEventListener('click',()=>refreshMetrics(state.classId));
syncResponsiveLayout();
loadSession();
