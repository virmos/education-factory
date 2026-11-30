let ctx, classId, epoch = 0, queue = [], selected = new Set(), detailEpoch = 0;
let fbPreview = null, fbBundle = null, fbTimer = null;
const $ = s => document.querySelector(s);
const labels = {DRAFT:'Chờ duyệt',APPROVED:'Đã duyệt',INSUFFICIENT:'Chưa có đủ bài làm để viết nhận xét'};
const predicates = {demonstrated:'Đã thể hiện được', 'needs-practice':'Cần kiểm tra lại', improved:'Thay đổi qua hai lần kiểm tra cùng dạng'};
const today = () => new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Ho_Chi_Minh',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const period = () => ({period_start:$('#report-start').value,period_end:$('#report-end').value});
const command = (path,body,key=crypto.randomUUID()) => ctx.api(path,{method:'POST',headers:{'Idempotency-Key':key},body:JSON.stringify(body)});
async function action(button,work,scenario=null) {button.disabled=true;ctx.status();if(scenario)ctx.startTask?.(scenario);try{await work();}catch(e){if(scenario)ctx.abortTask?.(scenario);ctx.status(e.message);}finally{button.disabled=false;}}
export function setupReporting(context) {
  ctx=context;const section=document.createElement('section');section.id='reporting-workspace';section.className='panel mvc-panel';
  section.innerHTML=`<h2>Nhận xét theo kỳ</h2><p>Chọn học sinh để tạo bản chờ duyệt. Nhận xét được soạn từ bài làm và ghi chép của từng em trong khoảng thời gian đã chọn. Giáo viên đọc và duyệt trước khi xuất.</p><div class="mvc-toolbar"><div><label for="report-start">Từ ngày (giờ Việt Nam)</label><input id="report-start" type="date" required></div><div><label for="report-end">Đến ngày (giờ Việt Nam)</label><input id="report-end" type="date" required></div></div><div class="mvc-actions"><button id="report-load" class="secondary-button">Tải kỳ báo cáo</button><button id="report-draft" class="primary-button">Chọn học sinh tạo nhận xét</button><button id="report-export" class="secondary-button" disabled>Xuất các bản đã chọn</button></div><div id="report-queue"></div><div id="export-jobs"></div><div id="export-result" role="status"></div><div id="feedback-export"></div>`;
  $('#workspace').append(section);$('#report-start').value=today().slice(0,8)+'01';$('#report-end').value=today();
  const dialog=document.createElement('dialog');dialog.id='report-dialog';dialog.setAttribute('aria-labelledby','report-title');
  dialog.innerHTML='<div class="mvc-dialog-head"><h2 id="report-title"></h2><button id="report-close" class="secondary-button">Đóng nhận xét</button></div><div id="report-body"></div><p id="report-message" role="status"></p>';
  document.body.append(dialog);$('#report-close').onclick=()=>dialog.close();dialog.addEventListener('close',()=>{detailEpoch++;for(const scenario of ['comment-drafting-v1','comment-review-v1'])ctx.abortTask?.(scenario,'dialog_closed');});
  $('#report-load').onclick=e=>action(e.target,()=>refreshReporting(classId));
  for(const id of ['report-start','report-end'])$( '#'+id).onchange=()=>{epoch++;queue=[];selected.clear();renderQueue();$('#export-result').replaceChildren();};
  $('#report-draft').onclick=e=>action(e.target,openDraft,'comment-drafting-v1');
  $('#report-export').onclick=e=>action(e.target,exportSelected,'export-v1');
  $('#feedback-export').addEventListener('click',e=>{
    const id=e.target.id;
    if(id==='fb-preview')void action(e.target,previewFeedback,'export-v1');
    else if(id==='fb-create')void action(e.target,createFeedback,'export-v1');
    else if(id==='fb-poll')void action(e.target,pollFeedback,'export-v1');
    else if(id==='fb-retry')void action(e.target,retryFeedback,'export-v1');
  });
  $('#feedback-export').addEventListener('change',e=>{if(e.target.dataset.fbEvaluation){fbPreview=null;const status=$('#fb-status');if(status)status.textContent='';}});
}
export function clearReporting() {epoch++;classId=null;queue=[];selected.clear();resetFeedback();$('#report-dialog').close();$('#report-body').replaceChildren();$('#report-queue').replaceChildren();$('#export-result').replaceChildren();$('#export-jobs').replaceChildren();$('#report-export').disabled=true;}
function modal(title,html) {$('#report-title').textContent=title;$('#report-body').innerHTML=html;$('#report-message').textContent='';if(!$('#report-dialog').open)$('#report-dialog').showModal();}
function stopFbTimer(){if(fbTimer){clearTimeout(fbTimer);fbTimer=null;}}
function fbSelected(){return [...document.querySelectorAll('#feedback-export input[data-fb-evaluation]:checked')].map(i=>i.dataset.fbEvaluation);}
async function refreshFeedback(cl){
  const box=$('#feedback-export');if(!box)return;
  stopFbTimer();fbPreview=null;fbBundle=null;
  if(!cl){box.replaceChildren();return;}
  let items=[];
  try{const data=await ctx.api(`/evaluations/review-queue?${new URLSearchParams({class_id:cl,state:'TEACHER_APPROVED',limit:'100'})}`);items=data.items||[];}catch(_){items=[];}
  box.innerHTML=`<h3>Xuất phản hồi học sinh (bundle)</h3><p>Chọn kết quả đã duyệt để xem trước, tạo bản phản hồi, theo dõi tác vụ nền và tải về từng định dạng. Nếu kết quả chấm thay đổi hoặc bị thu hồi, bản cũ trở thành cũ và phải tạo lại.</p><div class="mvc-actions"><label>Định dạng <select id="fb-format"><option value="csv">CSV</option><option value="xlsx">XLSX</option><option value="pdf">PDF</option><option value="docx">DOCX</option></select></label><button id="fb-preview" class="secondary-button">Xem trước</button><button id="fb-create" class="primary-button">Tạo bản phản hồi</button><button id="fb-poll" class="secondary-button">Kiểm tra trạng thái</button><button id="fb-retry" class="secondary-button" hidden>Thử lại</button></div><div class="mvc-list">${items.map(item=>`<label><input type="checkbox" data-fb-evaluation="${item.id}"> ${ctx.escapeHtml(item.student_name)} · ${ctx.escapeHtml(item.question_title)}</label>`).join('')||'<p>Không có kết quả đã duyệt.</p>'}</div><p id="fb-status" role="status" aria-live="polite"></p><div id="fb-downloads" class="mvc-actions"></div>`;
}
async function previewFeedback(){
  const ids=fbSelected(),status=$('#fb-status');
  if(!ids.length){status.textContent='Chọn ít nhất một kết quả đã duyệt.';return;}
  const data=await command('/feedback-exports/preview',{class_id:classId,audience:'STUDENT',evaluation_ids:ids});
  fbPreview=data;fbBundle=null;$('#fb-retry').hidden=true;$('#fb-downloads').replaceChildren();
  status.textContent=`Xem trước: ${data.rows} kết quả sẽ được xuất, ${data.excluded.length} bị loại trừ.`
    +data.included.map(r=>` · ${r.student_name}`).join('')
    +data.excluded.map(r=>` · loại ${r.reason}`).join('');
}
async function createFeedback(){
  if(!fbPreview||!fbPreview.rows)await previewFeedback();
  if(!fbPreview||!fbPreview.rows){$('#fb-status').textContent='Chưa có kết quả đã duyệt để tạo.';return;}
  const created=await command('/feedback-exports',{class_id:classId,assignment_id:fbPreview.assignment_id,format:$('#fb-format').value,audience:'STUDENT',selections:fbPreview.included.map(r=>({evaluation_id:r.evaluation_id,authority_revision:r.authority_revision}))});
  fbBundle=created.id;$('#fb-status').textContent=`Đã tạo ${created.id} (${created.rows} kết quả). Đang chờ tác vụ nền.`;
  scheduleFbPoll();
}
async function pollFeedback(){
  if(!fbBundle)return;
  try{
    const data=await ctx.api(`/feedback-exports/${fbBundle}`);
    if(data.state==='READY'){
      stopFbTimer();$('#fb-status').textContent=`Sẵn sàng · ${data.format}`;
      const box=$('#fb-downloads');box.replaceChildren();
      for(const fmt of ['csv','xlsx','pdf','docx']){const a=document.createElement('a');a.className='secondary-button';a.textContent=`Tải ${fmt.toUpperCase()}`;a.href=`/api/v1/feedback-exports/${fbBundle}/download?format=${fmt}`;a.setAttribute('download','');a.dataset.format=fmt;box.append(a);}
      const key=document.createElement('a');key.className='secondary-button';key.textContent='Tải đáp án (CSV)';key.href=`/api/v1/feedback-exports/${fbBundle}/answer-key?format=csv`;key.setAttribute('download','');box.append(key);
    }else if(data.state==='STALE'){staleFeedback();}
    else{$('#fb-status').textContent=`Đang xử lý (${data.state}).`;scheduleFbPoll();}
  }catch(error){stopFbTimer();if(error.code==='EXPORT_STALE')staleFeedback();else{$('#fb-status').textContent=`Không thể kiểm tra: ${error.message}`;$('#fb-retry').hidden=false;}}
}
function staleFeedback(){stopFbTimer();$('#fb-status').textContent='Bản phản hồi đã cũ vì kết quả chấm thay đổi hoặc bị thu hồi. Chọn lại kết quả hiện hành rồi tạo bản mới.';$('#fb-downloads').replaceChildren();$('#fb-retry').hidden=false;}
function scheduleFbPoll(){stopFbTimer();fbTimer=setTimeout(()=>{fbTimer=null;void pollFeedback();},900);}
async function retryFeedback(){stopFbTimer();fbBundle=null;$('#fb-retry').hidden=true;$('#fb-downloads').replaceChildren();await previewFeedback();await createFeedback();}
function resetFeedback(){stopFbTimer();fbPreview=null;fbBundle=null;const s=$('#fb-status');if(s)s.textContent='';const d=$('#fb-downloads');if(d)d.replaceChildren();const r=$('#fb-retry');if(r)r.hidden=true;}
export async function refreshReporting(cl) {
  classId=cl;const mine=++epoch;selected.clear();$('#export-result').replaceChildren();
  if(!cl){clearReporting();return;}
  const p=period();if(!p.period_start||!p.period_end||p.period_start>p.period_end)throw new Error('Chọn ngày bắt đầu và kết thúc hợp lệ.');
  const [data,jobs]=await Promise.all([ctx.api(`/comments?${new URLSearchParams({class_id:cl,...p,limit:100})}`),ctx.api(`/exports?class_id=${cl}`)]);
  if(mine!==epoch||cl!==ctx.state.classId)return;queue=data.items;renderQueue();renderJobs(jobs.items);void refreshFeedback(cl);
}
function renderQueue() {
  $('#report-export').disabled=selected.size===0;
  $('#report-queue').innerHTML=queue.length?`<div class="mvc-list">${queue.map(r=>`<article><strong>${ctx.escapeHtml(r.display_name)} · ${ctx.escapeHtml(r.external_id)}</strong><span>${r.stale?'Dữ liệu bài làm đã cập nhật — cần tạo lại':labels[r.status]} · Bản ${r.version}</span><p>${ctx.escapeHtml(r.rendered_text)||'Chưa có đủ bài làm để nhận xét.'}</p><button class="secondary-button" data-comment="${r.id}">Xem và đối chiếu</button>${r.status==='APPROVED'&&!r.stale?`<label><input type="checkbox" data-export="${r.id}" ${selected.has(r.id)?'checked':''}> Chọn bản đã duyệt của ${ctx.escapeHtml(r.display_name)}</label>`:''}</article>`).join('')}</div>`:'<p>Chưa có nhận xét trong kỳ này.</p>';
  document.querySelectorAll('[data-comment]').forEach(b=>b.onclick=()=>openComment(b.dataset.comment));
  document.querySelectorAll('[data-export]').forEach(b=>b.onchange=()=>{if(b.checked)selected.add(b.dataset.export);else selected.delete(b.dataset.export);$('#report-export').disabled=!selected.size;});
}
async function openDraft() {
  void ctx.track?.('TASK_STARTED','comment-drafting-v1');
  const cl=classId,mine=epoch,p=period();const roster=await ctx.api(`/classes/${cl}/students?limit=100`);
  if(mine!==epoch)return;
  modal('Chọn học sinh · tạo bản chờ duyệt',`<p>Kỳ ${ctx.escapeHtml(p.period_start)} đến ${ctx.escapeHtml(p.period_end)}. Bản mới thay thế bản đang hiển thị; cần duyệt lại trước khi xuất.</p><form id="draft-form"><div class="mvc-list">${roster.items.map(s=>`<label><input type="checkbox" name="student" value="${s.id}"> ${ctx.escapeHtml(s.display_name)} · ${ctx.escapeHtml(s.external_id)}</label>`).join('')}</div><button type="submit" class="primary-button">Tạo cho học sinh đã chọn</button></form>`);
  const key=crypto.randomUUID();$('#draft-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{
    const student_ids=[...$('#draft-form').querySelectorAll('input:checked')].map(i=>i.value);if(!student_ids.length)throw new Error('Chọn ít nhất một học sinh.');
    await command('/comments/batches',{class_id:cl,student_ids,...p},key);void ctx.track?.('TASK_SAVED','comment-drafting-v1',{metadata:{selected_count:String(student_ids.length)}});if(mine!==epoch)return;
    $('#report-dialog').close();await refreshReporting(cl);
  },'comment-drafting-v1');};
}
async function openComment(id) {
  const mine=epoch, detailMine=++detailEpoch;try {
    const data=await ctx.api(`/comments/${id}`);if(mine!==epoch||detailMine!==detailEpoch)return;const c=data.comment,r=data.current;
    const learner=queue.find(x=>x.id===id);let clauses=structuredClone(r.clauses);
    modal(`Nhận xét · ${learner?.display_name||''}`,`<p>${data.stale?'Dữ liệu bài làm đã cập nhật; tạo lại nhận xét sau khi kiểm tra.':labels[r.status]} · Bản ${c.version}</p><blockquote id="rendered-comment">${ctx.escapeHtml(r.rendered_text)||'Chưa có đủ bài làm để viết nhận xét.'}</blockquote><div id="clause-list"></div><button id="save-clauses" class="secondary-button" disabled>Lưu thay đổi để duyệt lại</button><label><input id="confirm-comment" type="checkbox"> Tôi đã đối chiếu từng nhận xét với bài làm thực tế của học sinh.</label><button id="approve-comment" class="primary-button" ${r.status!=='DRAFT'||data.stale?'disabled':''}>Duyệt đúng bản đang xem</button>`);
    function renderClauses() {
      $('#clause-list').innerHTML=clauses.map((clause,i)=>`<article><h3>Ý ${i+1} · ${ctx.escapeHtml(predicates[clause.predicate])}</h3><div class="mvc-actions">${clause.references.map((ref,j)=>`<button class="secondary-button" data-report-source="${ref.event_id}">Xem bài làm ${j+1}</button>`).join('')}<button class="secondary-button" data-remove-clause="${i}">Bỏ ý ${i+1}</button></div></article>`).join('');
      document.querySelectorAll('[data-report-source]').forEach(b=>b.onclick=()=>ctx.openEvidence(b.dataset.reportSource));
      document.querySelectorAll('[data-remove-clause]').forEach(b=>b.onclick=()=>{clauses.splice(Number(b.dataset.removeClause),1);renderClauses();$('#save-clauses').disabled=false;$('#approve-comment').disabled=true;$('#report-message').textContent='Có thay đổi chưa lưu. Lưu rồi đọc lại nội dung trước khi duyệt.';});
    }
    renderClauses();
    $('#save-clauses').onclick=e=>action(e.target,async()=>{await command(`/comments/${id}/revisions`,{expected_version:c.version,clauses});void ctx.track?.('TASK_SAVED','comment-review-v1');if(mine!==epoch)return;await refreshReporting(classId);await openComment(id);},'comment-review-v1');
    const key=crypto.randomUUID();$('#approve-comment').onclick=e=>action(e.target,async()=>{
      if(!$('#confirm-comment').checked)throw new Error('Vui lòng xác nhận đã đối chiếu nhận xét với bài làm thực tế trước khi duyệt.');
      await command(`/comments/${id}/approve`,{expected_version:c.version,rendered_hash:r.rendered_hash},key);void ctx.track?.('TASK_APPROVED','comment-review-v1');if(mine!==epoch)return;
      await refreshReporting(classId);await openComment(id);
    },'comment-review-v1');
  }catch(e){ctx.status(e.message);}
}
async function exportSelected() {
  const cl=classId,mine=epoch,p=period();const selections=queue.filter(r=>selected.has(r.id)).map(r=>({comment_id:r.id,revision_id:r.revision_id}));
  if(!selections.length)throw new Error('Vui lòng chọn học sinh có nhận xét đã duyệt trước khi xuất.');
  const created=await command('/exports',{class_id:cl,...p,selections,allow_exclusions:false});
  if(mine!==epoch)return;await followExport(created.id,mine);
}
function renderManifest(manifest) {
  $('#export-result').innerHTML=`<h3>Bản xuất đã kiểm tra</h3><p>${manifest.rows.length} dòng · ${manifest.exclusions.length} loại trừ. Tệp đã sẵn sàng để tải về máy tính.</p><div class="mvc-actions"><a class="secondary-button" href="/api/v1/exports/${manifest.id}/download?format=csv" download>Tải CSV</a><a class="secondary-button" href="/api/v1/exports/${manifest.id}/download?format=xlsx" download>Tải XLSX</a></div>`;
}

function renderJobs(items) {
  const names={QUEUED:'Đang xếp hàng',RUNNING:'Đang tạo tệp',RETRY:'Sẽ thử lại',READY:'Đã tạo tệp',BLOCKED:'Bị chặn — đối chiếu lại nguồn và quyền',FAILED:'Không thể hoàn tất',CANCELLED:'Đã hủy'};
  $('#export-jobs').innerHTML=items.length?`<details><summary>Lịch sử tác vụ xuất của tôi (${items.length} gần nhất)</summary><div class="mvc-list">${items.map(j=>`<article><span>${new Date(j.created_at).toLocaleString('vi-VN')} · ${names[j.state]}</span><button class="secondary-button" data-job="${j.id}">Xem tình trạng tệp</button></article>`).join('')}</div></details>`:'';
  document.querySelectorAll('[data-job]').forEach(b=>b.onclick=e=>action(e.target,()=>followExport(b.dataset.job,epoch),'export-v1'));
}
async function followExport(id,mine) {
  const began=performance.now();let delay=300;
  while(mine===epoch) {
    const manifest=await ctx.api(`/exports/${id}`);if(mine!==epoch)return;
    if(manifest.state==='READY'){const jobs=await ctx.api(`/exports?class_id=${classId}`);if(mine!==epoch)return;void ctx.track?.('EXPORT_RECONCILED','export-v1',{metadata:{rows:String(manifest.rows.length)}});renderJobs(jobs.items);renderManifest(manifest);return;}
    if(['BLOCKED','FAILED','CANCELLED'].includes(manifest.state))throw new Error(`Tác vụ không thể công bố tệp (${manifest.error_code||manifest.state}). Đối chiếu nguồn/quyền và tạo yêu cầu mới sau khi xử lý.`);
    $('#export-result').textContent=`Đang chuẩn bị tệp ở nền (${manifest.state==='RETRY'?'sẽ thử lại':'đã nhận yêu cầu'}). Có thể tải lại trang rồi mở lịch sử tác vụ để tiếp tục.`;
    if(performance.now()-began>60000){const jobs=await ctx.api(`/exports?class_id=${classId}`);if(mine===epoch)renderJobs(jobs.items);ctx.abortTask?.('export-v1','poll_timeout');return;}
    await new Promise(resolve=>setTimeout(resolve,delay));delay=Math.min(delay*1.5,3000);
  }
}
