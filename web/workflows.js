import {candidateCards, conceptTitle, stateLabel, reviewTaskChoices, assessmentLabel, outcomeLabel, questionLabel, evidenceText} from '/teacher-language.js';
let ctx, currentClass, version = 0, trendRequest = 0, contentSnapshot, attemptId;
const $ = s => document.querySelector(s);
const labels = {NEEDS_REVIEW:'Chờ xác nhận',QUARANTINED:'Cần biên tập nội dung',APPROVED:'Đã xác nhận',DISCARDED:'Đã bỏ',REVOKED:'Đã thu hồi'};
const nowLocal = () => {const d=new Date();return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);};
function payloadTime(value) {return new Date(value).toISOString();}
async function command(path,body,key) {return ctx.api(path,{method:'POST',headers:{'Idempotency-Key':key || crypto.randomUUID()},body:JSON.stringify(body)});}
async function action(button,work,scenario=null) {button.disabled=true;ctx.status();if(scenario)ctx.startTask?.(scenario);try {await work();} catch(e) {if(scenario)ctx.abortTask?.(scenario);ctx.status(e.message);} finally {button.disabled=false;}}
function modal(title,html) {
  $('#workflow-title').textContent=title;$('#workflow-body').innerHTML=html;
  if(!$('#workflow-dialog').open) $('#workflow-dialog').showModal();
  $('#workflow-dialog').scrollTop=0;
}
export function setupWorkflows(context) {
  ctx=context;
  const section=document.createElement('section');section.id='instruction-workspace';
  section.innerHTML=`<section class="panel mvc-panel"><div class="mvc-toolbar"><div class="field"><label for="assessment-select">Lần đánh giá đã được chấm</label><select id="assessment-select"></select></div><div class="mvc-actions"><button id="open-import" class="primary-button">Nhập kết quả CSV</button><button id="capture-evidence" class="secondary-button">Ghi nhận quan sát</button></div></div><p id="content-warning"></p><div id="trend-view"></div></section><section class="panel mvc-panel"><div class="mvc-toolbar"><h2>Bài làm và ghi chép của giáo viên</h2><div class="field"><label for="evidence-filter">Trạng thái</label><select id="evidence-filter"><option value="NEEDS_REVIEW">Chờ xác nhận</option><option value="QUARANTINED">Cần biên tập nội dung</option><option value="APPROVED">Đã xác nhận</option><option value="DISCARDED">Đã bỏ</option><option value="REVOKED">Đã thu hồi</option></select></div></div><div id="evidence-inbox"></div></section>`;
  $('#workspace').append(section);
  const dialog=document.createElement('dialog');dialog.id='workflow-dialog';dialog.setAttribute('aria-labelledby','workflow-title');
  dialog.innerHTML='<div class="mvc-dialog-head"><h2 id="workflow-title"></h2><button id="workflow-close" class="secondary-button">Đóng</button></div><div id="workflow-body"></div>';
  document.body.append(dialog);$('#workflow-close').onclick=()=>dialog.close();
  dialog.addEventListener('close',()=>{
    for (const scenario of ['candidate-review-v1','check-v1','evidence-capture-v1','evidence-review-v1','evidence-suggestions-v1','worksheet-download-v1','check-administration-v1','check-review-v1','candidate-support-v1','exit-ticket-v1','targeted-practice-v1','result-correction-v1']) {
      ctx.abortTask?.(scenario,'dialog_closed');
    }
  });
  $('#open-import').onclick=()=>{
    const panel=$('#imports-workspace');
    if(panel){panel.scrollIntoView({behavior:'smooth',block:'start'});$('#import-attempt')?.focus();}
    else ctx.status('Bảng nhập kết quả chưa sẵn sàng.');
  };$('#capture-evidence').onclick=()=>openCapture();
  document.addEventListener('open-candidate',e=>openCandidates(e.detail.studentId));
  $('#assessment-select').onchange=()=>{attemptId=$('#assessment-select').value;void refreshTrends().catch(e=>ctx.status(e.message));};
  $('#evidence-filter').onchange=refreshInbox;
}

async function openCandidates(studentId) {
  if(!currentClass||!attemptId){ctx.status('Chưa có lần đánh giá được chọn.');return;}
  try {
    // Do not leave the learner profile modal underneath the workflow modal;
    // native dialog stacks otherwise expose two active focus contexts.
    document.querySelector('#student-dialog')?.close();
    void ctx.track?.('TASK_STARTED','candidate-review-v1',{metadata:{surface:'candidate'}});
    const run=await command('/candidate-runs',{class_id:currentClass,student_id:studentId,attempt_id:attemptId,target_concept:'calculation',lookback_days:60});
    renderCandidates(run);
  } catch(e){ctx.abortTask?.('candidate-review-v1','request_failed');ctx.status(e.message);}
}
function renderCandidates(run) {
  modal('Nên kiểm tra thêm phần nào?',`<p>Dựa trên bài làm và ghi chép trong ${run.lookback_days} ngày gần đây. Giáo viên chọn nội dung phù hợp trước khi tạo bài kiểm tra.</p><div id="candidate-list"></div>`);
  $('#candidate-list').innerHTML=candidateCards(run,contentSnapshot?.payload,ctx.escapeHtml);
  $('#candidate-list').insertAdjacentHTML('beforeend','<div class="mvc-actions"><button id="candidate-back-student" class="secondary-button">Xem lại bài làm của học sinh</button><button id="candidate-add-note" class="secondary-button">Thêm ghi chép về bài làm</button></div>');
  $('#candidate-back-student').onclick=()=>{$('#workflow-dialog').close();ctx.openStudent(run.student_id);};
  $('#candidate-add-note').onclick=()=>openCapture(run.student_id);
  document.querySelectorAll('[data-candidate-select]').forEach(b=>b.onclick=()=>candidateDecision(run,b.dataset.candidateSelect,'SELECT'));
  document.querySelectorAll('[data-candidate-dismiss]').forEach(b=>b.onclick=()=>candidateDecision(run,b.dataset.candidateDismiss,'DISMISS'));
}
async function candidateDecision(run,id,decision) {
  try {await command(`/candidate-runs/${run.id}/candidates/${id}/decision`,{expected_version:1,decision,reason:decision==='DISMISS'?'Không phù hợp với lần đối chiếu này.':''});
    void ctx.track?.('TASK_REVIEWED','candidate-review-v1',{metadata:{decision:decision.toLowerCase()}});
    const updated=await ctx.api(`/candidate-runs/${run.id}`);renderCandidates(updated);
    if(decision==='SELECT'){
      const chosen=updated.items.find(item=>item.id===id);$('#candidate-list').insertAdjacentHTML('afterbegin',`<form id="candidate-check-form"><p>Đã chọn <strong>${ctx.escapeHtml(chosen.title)}</strong>. Mục đích của hoạt động và mẫu phải phù hợp.</p><label for="candidate-purpose">Mục đích</label><select id="candidate-purpose"><option value="EXPLORATORY_PRACTICE">Bài kiểm tra ngắn</option><option value="EXPLORATORY_GROUP">Kiểm tra nhóm</option></select><button class="primary-button" type="submit">Tạo bản kiểm tra nháp</button></form>`);
      $('#candidate-check-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{const check=await command('/instructional-checks',{run_id:run.id,candidate_id:id,purpose:$('#candidate-purpose').value});void ctx.track?.('TASK_SAVED','check-v1',{metadata:{purpose:$('#candidate-purpose').value}});renderCheck(check);},'check-v1');};
    }
  }catch(e){ctx.abortTask?.('candidate-review-v1','request_failed');ctx.status(e.message);}
}
function renderCheck(check) {
  modal('Bản kiểm tra nháp',`<p>${ctx.escapeHtml(conceptTitle(contentSnapshot?.payload,check.concept_id))} · ${stateLabel(check.purpose)}</p><p>Kiểm tra đáp án và mục tiêu trước khi duyệt; hệ thống không tự chấm bài.</p><div class="mvc-list">${check.items.map(item=>`<article><strong>${ctx.escapeHtml(item.prompt)}</strong><p>Đáp án giáo viên: ${ctx.escapeHtml(item.answer_key)}</p><p>Tiêu chí: ${ctx.escapeHtml(conceptTitle(contentSnapshot?.payload,item.criterion))}</p></article>`).join('')}</div><div id="check-actions"><button class="primary-button" id="approve-check">Duyệt bản nháp sau khi đối chiếu</button></div>`);
  $('#approve-check').onclick=e=>action(e.target,async()=>{
    await command(`/instructional-checks/${check.id}/approve`,{expected_version:check.version});
    // Approval returns a transition receipt. Read the authoritative check before
    // rendering administration so learner identity and the new version cannot be
    // lost at the command/read boundary.
    const current=await ctx.api(`/instructional-checks/${check.id}`);
    void ctx.track?.('TASK_APPROVED','check-v1');
    renderAdministered(current);
  },'check-v1');
}
function worksheetActions(check) {
  return `<section aria-label="Phiếu in"><p>Tải riêng phiếu học sinh và đáp án giáo viên. Mở tệp HTML đã tải rồi chọn In trong trình duyệt. Tải phiếu không ghi nhận đã tổ chức.</p><div class="mvc-actions"><button type="button" class="secondary-button" data-check-path="/api/v1/instructional-checks/${check.id}" data-worksheet="student">Tải phiếu học sinh</button><button type="button" class="secondary-button" data-worksheet="teacher">Tải đáp án giáo viên</button></div></section>`;
}
function bindWorksheets(check) {
  for (const button of document.querySelectorAll('[data-worksheet]')) {
    button.onclick = e => action(e.target, async () => {
      const mine = version;
      const audience = button.dataset.worksheet;
      const response = await fetch(`/api/v1/instructional-checks/${check.id}/worksheet?version=${check.version}&audience=${audience}`);
      if (!response.ok) {
        const failure = await response.json();
        throw new Error(failure.error?.message || 'Không thể tải phiếu học tập.');
      }
      const blob = await response.blob();
      if (mine !== version || !$('#workflow-dialog').open) return;
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url; link.download = `khtn-${check.id}-${audience}.html`;
      document.body.append(link); link.click(); link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      // The telemetry contract rejects identity-like words. Keep the
      // artifact audience as a short content-free code while the visible UI
      // retains the precise teacher/pupil label.
      void ctx.track?.('TASK_SAVED','worksheet-download-v1',{metadata:{audience:audience === 'student' ? 'pupil' : 'teacher'}});
      ctx.status(audience === 'student' ? 'Đã tải phiếu học sinh; chưa ghi nhận tổ chức.' : 'Đã tải đáp án riêng cho giáo viên.');
    },'worksheet-download-v1');
  }
}
function renderAdministered(check) {
  modal('Ghi nhận đã tổ chức',`<p>Bản kiểm tra đã duyệt. Chọn trạng thái có mặt trước khi ghi kết quả.</p>${worksheetActions(check)}<form id="administer-check"><label for="attendance-status">Tham dự</label><select id="attendance-status"><option value="PRESENT">Có mặt</option><option value="ABSENT">Vắng</option><option value="NOT_ADMINISTERED">Chưa tổ chức</option></select><button class="primary-button" type="submit">Ghi nhận và mở chấm</button></form>`);
  bindWorksheets(check);
  $('#administer-check').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{const status=$('#attendance-status').value;const admin=await command(`/instructional-checks/${check.id}/administer`,{expected_version:check.version,attendance:[{student_id:check.student_id,status}]});void ctx.track?.('TASK_SAVED','check-administration-v1',{metadata:{attendance:status.toLowerCase()}});renderReview(check.id,admin);},'check-administration-v1');};
}
async function renderReview(id,admin) {
  const check=await ctx.api(`/instructional-checks/${id}`);const attendance=check.attendance[0]?.status;
  modal('Chấm bản kiểm tra',`<p>${attendance==='PRESENT'?'Ghi một nhận định giáo viên cho từng câu.':'Học sinh vắng hoặc chưa tổ chức; không ghi kết quả câu hỏi.'}</p><form id="review-check">${attendance==='PRESENT'?check.template.items.map((item,i)=>`<fieldset><legend>${ctx.escapeHtml(item.prompt)}</legend><label for="review-outcome-${i}">Nhận định</label><select id="review-outcome-${i}"><option value="NEUTRAL">Chưa đối chiếu</option><option value="DIFFICULTY">Chưa thể hiện được</option><option value="UNDERSTANDS">Đã thể hiện được</option></select><label for="review-answer-${i}">Câu trả lời ghi trên bài</label><input id="review-answer-${i}" maxlength="500"></fieldset>`).join(''):''}<button class="primary-button" type="submit">Lưu chấm và xem xét</button></form>`);
  $('#review-check').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{const item_reviews=attendance==='PRESENT'?check.template.items.map((item,i)=>({item_id:item.id,outcome:$(`#review-outcome-${i}`).value,recorded_answer:$(`#review-answer-${i}`).value,note:''})):[];const reviewed=await command(`/instructional-checks/${id}/review`,{expected_version:check.version,item_reviews});void ctx.track?.('TASK_REVIEWED','check-review-v1',{metadata:{attendance:(attendance||'unknown').toLowerCase()}});renderSupport(id,reviewed);},'check-review-v1');};
}
async function renderSupport(id,reviewed) {
  const check=await ctx.api(`/instructional-checks/${id}`);
  const targeted=check.purpose==='TARGETED_PRACTICE';
  modal(targeted?'Xem xét luyện tập bổ sung':'Xem xét kết quả',`<p>Trạng thái đã ghi: ${stateLabel(check.state)}. ${targeted?'Đối chiếu bài làm rồi ghi bài kiểm tra cuối hoạt động riêng cho hoạt động này.':'Đọc kết quả từng câu trước khi chọn nội dung cần luyện thêm.'}</p><div id="support-actions"></div>`);
  const actions=$('#support-actions');
  if(!targeted){
    actions.insertAdjacentHTML('beforeend','<button class="primary-button" id="support-check">Xác nhận nội dung cần luyện</button>');
    $('#support-check').onclick=e=>action(e.target,async()=>{
      await command(`/instructional-checks/${id}/support`,{expected_version:check.version,reason:'Đã đối chiếu bản kiểm tra trong phiên giáo viên.'});
      const current=await ctx.api(`/instructional-checks/${id}`);
      void ctx.track?.('TASK_APPROVED','candidate-support-v1');
      renderSupportedCandidate(current);
    },'candidate-support-v1');
  }
  actions.insertAdjacentHTML('beforeend','<button class="secondary-button" id="exit-check">Ghi bài kiểm tra cuối hoạt động</button>');
  $('#exit-check').onclick=e=>action(e.target,async()=>{
    const current=await ctx.api(`/instructional-checks/${id}`);
    const result=await command(`/instructional-checks/${id}/exit`,{expected_version:current.version,outcome:'NEUTRAL',recorded_answer:''});
    void ctx.track?.('TASK_SAVED','exit-ticket-v1',{metadata:{outcome:result.outcome.toLowerCase()}});
    const after=await ctx.api(`/instructional-checks/${id}`);
    modal('Bài kiểm tra cuối hoạt động đã ghi',`<p role="status">Kết quả bài kiểm tra cuối hoạt động: <strong>${stateLabel(result.outcome)}</strong>. Bản ghi được đọc lại từ máy chủ.</p><p>${stateLabel(after.purpose)} · ${stateLabel(after.state)}</p>`);
  },'exit-ticket-v1');
}

async function renderSupportedCandidate(check) {
  modal('Đã xác định nội dung cần luyện',`<p>Qua bài kiểm tra, giáo viên đã xác định học sinh cần luyện thêm nội dung <strong>${ctx.escapeHtml(conceptTitle(contentSnapshot?.payload,check.concept_id))}</strong>. Tạo một hoạt động luyện tập bổ sung riêng trước khi ghi bài kiểm tra cuối hoạt động.</p><button class="primary-button" id="create-targeted-practice">Tạo luyện tập bổ sung</button>`);
  $('#create-targeted-practice').onclick=e=>action(e.target,async()=>{
    const practice=await command('/instructional-checks',{run_id:check.run_id,candidate_id:check.candidate_id,purpose:'TARGETED_PRACTICE',template_id:`${check.concept_id}-practice-v1`});
    void ctx.track?.('TASK_SAVED','targeted-practice-v1',{metadata:{concept:check.concept_id}});
    renderCheck(practice);
  },'targeted-practice-v1');
}
export function clearWorkflows() {
  trendRequest++;
  version++;currentClass=null;attemptId=null;contentSnapshot=null;
  ctx.renderOverview?.(null);
  $('#workflow-dialog').close();$('#workflow-body').replaceChildren();
  for(const id of ['assessment-select','trend-view','evidence-inbox','content-warning'])$('#'+id).replaceChildren();
}
export async function refreshWorkflows(classId) {
  currentClass=classId;const mine=++version;
  if(!classId) return;
  const [attempts,content]=await Promise.all([ctx.api(`/classes/${classId}/attempts`),ctx.api('/content')]);
  if(mine!==version||classId!==ctx.state.classId)return;
  contentSnapshot=content.items[0];const previous=attemptId;
  $('#assessment-select').innerHTML=attempts.items.map((a,i)=>`<option value="${a.id}">${ctx.escapeHtml(assessmentLabel(a,i))}</option>`).join('');
  attemptId=attempts.items.find(a=>a.id===previous)?.id||attempts.items[0]?.id;
  if(attemptId)$('#assessment-select').value=attemptId;
  $('#open-import').disabled=!attemptId;
  $('#content-warning').textContent=contentSnapshot?.status==='INTERNAL_DRAFT'?'Khung nội dung đang là bản thảo nội bộ; chưa có hai giáo viên chuyên môn phê duyệt.':'';
  await Promise.all([refreshTrends(),refreshInbox()]);
}
// Refresh only the selected assessment, preserving open work and selection.
export async function refreshAssessment(classId) {
  if(classId!==currentClass||classId!==ctx.state.classId)return;
  await refreshTrends();
}
async function refreshTrends() {
  const request=++trendRequest;
  ctx.renderOverview?.(null);
  $('#trend-view').replaceChildren();
  if(!attemptId){ctx.renderOverview?.(null);return;}const cl=currentClass,attempt=attemptId;
  const data=await ctx.api(`/classes/${cl}/concept-trends?attempt_id=${attempt}`);
  if(request!==trendRequest||cl!==currentClass||attempt!==attemptId)return;
  $('#trend-view').innerHTML=`<h2>Quan sát theo câu hỏi và khái niệm</h2><p>${data.distinct_difficulty_union} học sinh có ít nhất một kết quả cần luyện thêm; nhóm hợp nhất không cộng trùng.</p><div class="mvc-table-scroll"><table class="mvc-table"><thead><tr><th>Câu hỏi / kỹ năng</th><th>Cần luyện / đã quan sát</th><th>Đủ điều kiện</th><th>Chưa quan sát</th><th>Bài làm minh chứng</th></tr></thead><tbody>${data.concepts.map(q=>`<tr><td>${ctx.escapeHtml(questionLabel(contentSnapshot?.payload,q.question_id))}</td><td>${q.difficulty} / ${q.observed}</td><td>${q.eligible}</td><td>${q.missing}</td><td><button class="secondary-button" data-group-concept="${q.concept_id}">Xem nhóm học sinh</button></td></tr>`).join('')}</tbody></table></div>`;
  const openGroup=q=>{
    modal(`Nhóm cần kiểm tra · ${q.title}`,`<p>${q.difficulty} học sinh / ${q.observed} đã quan sát; ${q.eligible} đủ điều kiện.</p><div class="mvc-list">${q.members.map(id=>{const s=data.roster.find(x=>x.id===id);const cell=q.cells.find(x=>x.student_id===id&&x.direction==='DIFFICULTY');return `<article><strong>${ctx.escapeHtml(s.display_name)}</strong><span>${ctx.escapeHtml(s.external_id)}</span><button class="secondary-button" data-source="${cell.evidence_id}">Xem bài làm · ${ctx.escapeHtml(questionLabel(contentSnapshot?.payload,q.question_id))}</button></article>`;}).join('')||'<p>Không có thành viên trong nhóm này.</p>'}</div>`);
    const assign=document.createElement('button');assign.className='primary-button';assign.textContent='Chọn nhóm giao kiểm tra lại';assign.disabled=!q.members.length;assign.onclick=()=>document.dispatchEvent(new CustomEvent('assign-group',{detail:{projection:data,group:q}}));$('#workflow-body').append(assign);
    bindSources();
  };
  document.querySelectorAll('[data-group-concept]').forEach(button=>button.onclick=()=>openGroup(data.concepts.find(x=>x.concept_id===button.dataset.groupConcept)));
  ctx.renderOverview?.(data,openGroup);
}
async function openCapture(studentId=null) {
  try {
    void ctx.track?.('TASK_STARTED','evidence-capture-v1');
    const roster=await ctx.api(`/classes/${currentClass}/students?limit=100`);
    modal('Ghi nhận quan sát',`<form id="capture-form"><label for="capture-student">Học sinh</label><select id="capture-student" required><option value="">Chọn học sinh…</option>${roster.items.map(s=>`<option value="${s.id}">${ctx.escapeHtml(s.display_name)} · ${ctx.escapeHtml(s.external_id)}</option>`).join('')}</select><label for="capture-time">Thời điểm quan sát (giờ trên thiết bị)</label><input id="capture-time" type="datetime-local" value="${nowLocal()}" required><label for="capture-text">Quan sát về hoạt động học tập (tối đa 500 ký tự)</label><textarea id="capture-text" maxlength="500" required rows="4"></textarea><button class="primary-button" type="submit">Lưu để xem xét sau</button></form>`);
    if(studentId)$('#capture-student').value=studentId;
    const key=crypto.randomUUID();$('#capture-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{
      const result=await command('/evidence',{student_id:$('#capture-student').value,class_id:currentClass,content_id:contentSnapshot.id,text:$('#capture-text').value,observed_at:payloadTime($('#capture-time').value)},key);
      void ctx.track?.('TASK_SAVED','evidence-capture-v1',{metadata:{state:'needs_review'}});
      await openEvidence(result.id);await refreshInbox();
    },'evidence-capture-v1');};
  }catch(e){ctx.abortTask?.('evidence-capture-v1','request_failed');ctx.status(e.message);}
}
async function refreshInbox() {
  if(!currentClass)return;const cl=currentClass,status=$('#evidence-filter').value;
  try {
    const data=await ctx.api(`/evidence?class_id=${cl}&status=${status}`);
    if(cl!==currentClass||status!==$('#evidence-filter').value)return;
    $('#evidence-inbox').innerHTML=data.items.length?`<div class="mvc-list">${data.items.map(e=>`<article><strong>${ctx.escapeHtml(e.display_name)}</strong><p>${ctx.escapeHtml(evidenceText(e,contentSnapshot?.payload,ctx.state.session?.tenant.synthetic))}</p><span>${labels[e.status]} · ${new Date(e.observed_at).toLocaleString('vi-VN')}</span><button class="secondary-button" data-source="${e.id}">Mở để xem xét</button></article>`).join('')}</div>`:'<p>Chưa có bài làm hoặc ghi chép ở trạng thái này.</p>';
    bindSources();
  }catch(e){$('#evidence-inbox').textContent=e.message;}
}
function bindSources() {document.querySelectorAll('[data-source]').forEach(b=>b.onclick=()=>openEvidence(b.dataset.source));}
export async function openEvidence(id) {
  try {
    void ctx.track?.('SOURCE_OPENED','evidence-review-v1');
    const mine=version;const data=await ctx.api(`/evidence/${id}`),r=data.current,e=data.event;if(mine!==version)return;
    const learnerPath=data.student?.id?`<div class="source-continuity"><span class="section-kicker">BƯỚC TIẾP THEO</span><p>Mở hồ sơ để xem các bài làm khác của học sinh này.</p><button id="open-source-student" class="secondary-button">Mở hồ sơ ${ctx.escapeHtml(data.student.display_name||'học sinh này')}</button></div>`:'';
    modal(`Bài làm và ghi chép · ${data.student?.display_name||''} · ${labels[r.status]}`,`<p>Thời điểm quan sát: ${new Date(r.observed_at).toLocaleString('vi-VN')} · Bản ${e.version}</p><p>${ctx.escapeHtml(evidenceText(r,contentSnapshot?.payload,ctx.state.session?.tenant.synthetic))}</p>${r.assertions.map(a=>`<p>${ctx.escapeHtml(conceptTitle(contentSnapshot?.payload,a.concept_id))} · ${ctx.escapeHtml({DIFFICULTY:'Chưa thể hiện được',UNDERSTANDS:'Đã thể hiện được',NEUTRAL:'Chưa quan sát'}[a.direction])}.</p>`).join('')}<details><summary>Nguồn và lịch sử ${data.revisions.length} bản</summary>${data.revisions.map(v=>`<article><strong>Bản ${v.revision} · ${labels[v.status]}</strong><p>${ctx.escapeHtml(evidenceText(v,contentSnapshot?.payload,ctx.state.session?.tenant.synthetic))}</p><p>${ctx.escapeHtml(v.reason)}</p></article>`).join('')}</details>${learnerPath}<div id="evidence-controls"></div>`);
    if(data.student?.id) $('#open-source-student').onclick=()=>{document.querySelector('#workflow-dialog')?.close();ctx.openStudent(data.student.id);};
    if(data.result_id&&r.status==='APPROVED') {
      $('#evidence-controls').innerHTML='<button id="open-result-correction" class="secondary-button">Đối chiếu và sửa kết quả gốc</button>';
      $('#open-result-correction').onclick=()=>openResult(data.result_id);return;
    }
    const canApprove=r.status==='NEEDS_REVIEW',canCorrect=r.status==='APPROVED',canRedact=r.status==='QUARANTINED';
    if(!canApprove&&!canCorrect&&!canRedact)return;
    $('#evidence-controls').innerHTML=`${canCorrect?'<p id="observation-saved" role="status">Ghi chép đã được xác nhận. Bạn có thể xem hồ sơ học sinh hoặc sửa khi cần.</p><button id="edit-observation" type="button" class="secondary-button">Sửa ghi chép</button>':''}<form id="review-form" ${canCorrect?'hidden':''}>${canCorrect||canRedact?`<label for="review-text">Quan sát thay thế</label><textarea id="review-text" maxlength="500" required rows="4">${canRedact?'':ctx.escapeHtml(r.text)}</textarea><label for="review-reason">Lý do thay đổi</label><input id="review-reason" maxlength="300" required>`:''}${!canRedact?`<label for="review-concept">Nội dung học sinh vừa thực hiện</label><select id="review-concept" required><option value="">Chọn nội dung học tập…</option>${contentSnapshot.payload.concepts.map(n=>`<option value="${n.id}">${ctx.escapeHtml(n.title)}</option>`).join('')}</select><label for="review-direction">Nhận định do giáo viên xác nhận</label><select id="review-direction" required><option value="">Chọn nhận định…</option><option value="DIFFICULTY">Chưa thể hiện được trong lần này</option><option value="UNDERSTANDS">Đã thể hiện được trong lần này</option><option value="NEUTRAL">Chưa được quan sát/đối chiếu</option></select><label for="review-task">Ghi chép này thuộc câu nào?</label><select id="review-task" required><option value="">Chọn nội dung học tập ở trên trước…</option></select><p id="review-task-preview" class="muted" aria-live="polite"></p><div id="review-custom-context" hidden><p>Bài tự soạn: dùng cùng tên dạng bài và cùng bộ tiêu chí chỉ khi các lần làm thực sự có thể đối chiếu.</p><label for="review-family">Tên dạng bài tự soạn</label><input id="review-family" required disabled maxlength="100" placeholder="Ví dụ: Đổi thể tích chai nước sang lít"><label for="review-rubric">Tên bộ tiêu chí đang dùng</label><input id="review-rubric" required disabled maxlength="100" placeholder="Ví dụ: Tiêu chí đổi đơn vị, bản tháng 9"></div><label for="review-conditions">Học sinh làm bài với mức hỗ trợ nào?</label><input id="review-conditions" required maxlength="100" placeholder="Ví dụ: Tự làm, không có gợi ý"><label><input id="review-confirm" type="checkbox" required> Tôi đã đối chiếu nội dung và xác nhận ý nghĩa này.</label>`:''}<button class="primary-button" type="submit">${canRedact?'Lưu bản biên tập, chưa phê duyệt':canCorrect?'Xác nhận bản sửa mới':'Xác nhận ghi chép'}</button>${canCorrect?'<button id="cancel-observation-edit" type="button" class="secondary-button">Hủy sửa</button>':''}</form>`;
    if(!canRedact) {
      let taskChoices=[];
      const clearTask=()=>{
        $('#review-task-preview').textContent='';$('#review-custom-context').hidden=true;
        for(const field of ['family','rubric']) {const input=$('#review-'+field);input.value='';input.disabled=true;input.readOnly=false;}
      };
      $('#review-concept').onchange=()=>{
        clearTask();taskChoices=reviewTaskChoices(contentSnapshot.payload,$('#review-concept').value);
        const old=r.assertions.find(a=>a.concept_id===$('#review-concept').value);
        if(old)taskChoices.unshift({label:'Giữ dạng bài và bộ tiêu chí của ghi chép trước',prompt:'Chỉ chọn nếu bản sửa vẫn thuộc cùng dạng bài và tiêu chí đã xác nhận.',answer:'',family:old.task_family,rubric:old.rubric_version});
        $('#review-task').innerHTML='<option value="">Chọn câu đã quan sát…</option>'+taskChoices.map((item,i)=>`<option value="${i}">${ctx.escapeHtml(item.label)}</option>`).join('')+($('#review-concept').value?'<option value="custom">Bài tự soạn hoặc câu khác</option>':'');
      };
      $('#review-task').onchange=()=>{
        clearTask();const selected=$('#review-task').value;
        if(selected==='custom') {$('#review-custom-context').hidden=false;for(const f of ['family','rubric'])$('#review-'+f).disabled=false;return;}
        if(selected==='')return;
        const item=taskChoices[Number(selected)];
        $('#review-task-preview').textContent=`${item.prompt} ${item.answer?'Đáp án để đối chiếu: '+item.answer:''}`;
        for(const f of ['family','rubric']) {$('#review-'+f).value=item[f];$('#review-'+f).disabled=false;$('#review-'+f).readOnly=true;}
      };
    }
    if(canCorrect) {
      $('#edit-observation').onclick=()=>{
        $('#review-form').hidden=false;$('#edit-observation').hidden=true;$('#review-text').focus();
      };
      $('#cancel-observation-edit').onclick=()=>{
        if($('#review-form button[type="submit"]').disabled)return;
        $('#review-form').reset();$('#review-concept').dispatchEvent(new Event('change'));
        $('#review-form').hidden=true;$('#edit-observation').hidden=false;$('#edit-observation').focus();
      };
    }
    if(canApprove) {
      const box=document.createElement('section');box.innerHTML='<button id="suggest-concepts" class="secondary-button">Nhờ AI gợi ý nội dung cần xem lại</button><div id="concept-suggestions" role="status"></div>';
      $('#evidence-controls').prepend(box);
      $('#suggest-concepts').onclick=ev=>action(ev.target,async()=>{
        const suggestions=await ctx.api(`/evidence/${id}/suggestions`);if(!$('#concept-suggestions'))return;
        const label=suggestions.reason==='SCOPE_INSUFFICIENT_EVIDENCE'?'Chưa có đủ bài làm hoặc ghi chép cụ thể để AI gợi ý. Hãy bổ sung câu trả lời hoặc cách học sinh thực hiện':suggestions.mode==='EXPERIMENTAL_TRAINED'||suggestions.mode==='TRAINED'?'Gợi ý từ mô hình AI':'Chọn nội dung thủ công · mô hình chưa sẵn sàng';
        $('#concept-suggestions').innerHTML=`<p>${label}. Gợi ý chỉ mang tính tham khảo, không thay thế nhận định của giáo viên.</p>${suggestions.items.map(item=>`<button class="secondary-button" data-suggested-concept="${item.concept_id}">${ctx.escapeHtml(contentSnapshot.payload.concepts.find(n=>n.id===item.concept_id)?.title)} · chọn để đối chiếu</button>`).join('')}${suggestions.reason==='ABSTAINED'?'<p>Mô hình chưa đủ độ tin cậy; thầy/cô vui lòng chọn nội dung từ danh sách bên dưới.</p>':''}<details><summary>Thông tin lần chạy mô hình</summary><p>Chế độ: ${ctx.escapeHtml(suggestions.mode)} · phiên bản: ${ctx.escapeHtml(suggestions.model_version||'không có')} · ${suggestions.latency_ms??'—'} ms</p><p>Checkpoint: ${ctx.escapeHtml(suggestions.checkpoint_sha256||'không có')}</p></details>`;
        document.querySelectorAll('[data-suggested-concept]').forEach(b=>b.onclick=()=>{$('#review-concept').value=b.dataset.suggestedConcept;$('#review-concept').dispatchEvent(new Event('change'));$('#review-concept').focus();});
        void ctx.track?.('TASK_REVIEWED','evidence-suggestions-v1',{metadata:{mode:suggestions.mode}});
      },'evidence-suggestions-v1');
    }
    const key=crypto.randomUUID();$('#review-form').onsubmit=ev=>{ev.preventDefault();action(ev.submitter,async()=>{
      const body={expected_version:e.version};
      if(canCorrect||canRedact){body.text=$('#review-text').value;body.reason=$('#review-reason').value;}
      if(!canRedact){const direction=$('#review-direction').value;body.assertions=[{concept_id:$('#review-concept').value,direction,assertion_code:{DIFFICULTY:'not_demonstrated',UNDERSTANDS:'demonstrated',NEUTRAL:'not_observed'}[direction],task_family:$('#review-family').value,rubric_version:$('#review-rubric').value,conditions:$('#review-conditions').value,teacher_confirmed:$('#review-confirm').checked}];}
      await command(`/evidence/${id}/${canRedact?'revise':canCorrect?'correct':'approve'}`,body,key);void ctx.track?.(canCorrect?'CORRECTION_RECORDED':'TASK_APPROVED','evidence-review-v1',{metadata:{action:canRedact?'revise':canCorrect?'correct':'approve'}});await openEvidence(id);await Promise.all([refreshInbox(),refreshTrends()]);
    },'evidence-review-v1');};
  }catch(e){ctx.status(e.message);}
}
export async function renderTimeline(cl,student,container,isCurrent) {
  const data=await ctx.api(`/classes/${cl}/students/${student}/timeline`);
  if(!isCurrent())return;
  const section=document.createElement('section');section.innerHTML=`<h3>Bài làm và ghi chép đã xem của học sinh</h3>${data.items.map(e=>`<article><p>${ctx.escapeHtml(evidenceText(e,contentSnapshot?.payload,ctx.state.session?.tenant.synthetic))}</p><span>${new Date(e.observed_at).toLocaleString('vi-VN')}</span><button class="secondary-button" data-source="${e.id}">Xem nguồn và bản duyệt</button></article>`).join('')||'<p>Chưa có bài làm hoặc ghi chép đã được xác nhận cho học sinh này.</p>'}`;
  container.append(section);bindSources();
}

async function openResult(id) {
  const mine=version;
  try {
    const data=await ctx.api(`/results/${id}`);if(mine!==version)return;
    const r=data.current,q=data.question,p=r.payload;
    modal(`Sửa kết quả · ${data.student.display_name}`,`<p>${ctx.escapeHtml(data.student.external_id)} · ${ctx.escapeHtml(questionLabel(contentSnapshot?.payload,q.id))}. Bản sửa được lưu cùng bài làm. Nhận xét dựa trên bản cũ sẽ cần kiểm tra lại.</p><details><summary>Lịch sử ${data.history.length} bản kết quả</summary>${data.history.map(h=>`<p>${ctx.escapeHtml(outcomeLabel(q,h.payload.outcome_code))} · ${ctx.escapeHtml(h.payload.recorded_answer)} ${ctx.escapeHtml(h.payload.recorded_unit)} · ${ctx.escapeHtml(h.reason||'Nhập tệp gốc')}</p>`).join('')}</details><form id="result-correction-form"><label for="result-outcome">Kết quả do giáo viên chấm lại</label><select id="result-outcome">${Object.entries(q.outcomes).map(([code,a])=>`<option value="${ctx.escapeHtml(code)}" ${code===p.outcome_code?'selected':''}>${ctx.escapeHtml(outcomeLabel(q,code))}</option>`).join('')}</select><label for="result-answer">Câu trả lời ghi trên bài</label><input id="result-answer" maxlength="500" value="${ctx.escapeHtml(p.recorded_answer)}"><label for="result-unit">Đơn vị</label><select id="result-unit">${q.allowed_units.map(u=>`<option value="${ctx.escapeHtml(u)}" ${u===p.recorded_unit?'selected':''}>${ctx.escapeHtml(u)||'Không có đơn vị'}</option>`).join('')}</select><label for="result-reason">Lý do sửa sau đối chiếu</label><input id="result-reason" maxlength="300" required><label><input id="result-confirm" type="checkbox" required> Tôi đã đối chiếu kết quả và xác nhận bản sửa.</label><button type="submit" class="primary-button">Lưu kết quả đã sửa</button></form>`);
    const key=crypto.randomUUID();$('#result-correction-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{
      const changed=await command(`/results/${id}/corrections`,{expected_revision_id:r.id,outcome_code:$('#result-outcome').value,
        recorded_answer:$('#result-answer').value,recorded_unit:$('#result-unit').value,reason:$('#result-reason').value,teacher_confirmed:$('#result-confirm').checked},key);
      void ctx.track?.('CORRECTION_RECORDED','result-correction-v1');
      if(mine!==version)return;await openEvidence(changed.evidence_id);await Promise.all([refreshTrends(),refreshInbox()]);
      document.dispatchEvent(new CustomEvent('evidence-changed',{detail:{classId:currentClass}}));
    },'result-correction-v1');};
  }catch(e){ctx.status(e.message);}
}
