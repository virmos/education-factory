let ctx,epoch=0,cl=null;
const $=s=>document.querySelector(s);
const names={OPEN:'Chờ phản hồi',ACCEPTED:'Đã nhận',DECLINED:'Đã từ chối',COMPLETED:'Đã trả kết quả',CANCELLED:'Đã hủy'};
const command=(path,body,key=crypto.randomUUID())=>ctx.api(path,{method:'POST',headers:{'Idempotency-Key':key},body:JSON.stringify(body)});
async function action(button,work,scenario=null){button.disabled=true;ctx.status();if(scenario)ctx.startTask?.(scenario);try{await work();}catch(e){if(scenario)ctx.abortTask?.(scenario);ctx.status(e.message);}finally{button.disabled=false;}}
function modal(title,html){$('#team-title').textContent=title;$('#team-body').innerHTML=html;if(!$('#team-dialog').open)$('#team-dialog').showModal();}
export function setupTeam(context){
 ctx=context;const section=document.createElement('section');section.className='panel mvc-panel';section.id='team-workspace';
 section.innerHTML='<h2>Phối hợp kiểm tra lại</h2><p>Phân công trong ứng dụng; không gửi tin nhắn ra ngoài. Trả trạng thái từng học sinh, kể cả vắng hoặc chưa quan sát.</p><button id="team-refresh" class="secondary-button">Tải phản hồi mới</button><div id="team-inbox"></div>';
 $('#workspace').append(section);const dialog=document.createElement('dialog');dialog.id='team-dialog';dialog.setAttribute('aria-labelledby','team-title');
 dialog.innerHTML='<div class="mvc-dialog-head"><h2 id="team-title"></h2><button id="team-close" class="secondary-button">Đóng phân công</button></div><div id="team-body"></div>';document.body.append(dialog);
 $('#team-close').onclick=()=>dialog.close();dialog.addEventListener('close',()=>{for(const scenario of ['handoff-v1','handoff-followup-v1'])ctx.abortTask?.(scenario,'dialog_closed');});$('#team-refresh').onclick=e=>action(e.target,()=>refreshTeam(cl));
 document.addEventListener('assign-group',e=>openAssignment(e.detail));
}
export function clearTeam(){epoch++;cl=null;$('#team-dialog').close();$('#team-body').replaceChildren();$('#team-inbox').replaceChildren();}
export async function refreshTeam(classId){cl=classId;const mine=++epoch;if(!cl)return;const data=await ctx.api(`/assignments?class_id=${cl}`);if(mine!==epoch)return;
 $('#team-inbox').innerHTML=data.items.length?`<div class="mvc-list">${data.items.map(t=>`<article><strong>${ctx.escapeHtml(t.purpose)}</strong><span>${names[t.state]} · ${t.member_snapshot.length} học sinh</span><p>${ctx.escapeHtml(t.requester_name)} → ${ctx.escapeHtml(t.assignee_name)} · hạn ${new Date(t.due_at).toLocaleString('vi-VN')}</p><button data-team-task="${t.id}" class="secondary-button">Mở phân công</button></article>`).join('')}</div>`:'<p>Chưa có phân công gửi hoặc nhận trong lớp này.</p>';
 document.querySelectorAll('[data-team-task]').forEach(b=>b.onclick=()=>openTask(b.dataset.teamTask));
}
async function openAssignment({projection,group}){
 const mine=epoch;try{
  const people=await ctx.api(`/classes/${projection.class_id}/assignees`);if(mine!==epoch||projection.class_id!==ctx.state.classId)return;
  modal('Giao nhóm kiểm tra lại',`<form id="assign-form"><p>${ctx.escapeHtml(group.title)} · ${group.members.length} học sinh cần hỗ trợ củng cố kiến thức. Dữ liệu bài làm sẽ được đính kèm để giáo viên phụ trách tiện theo dõi.</p><div class="mvc-list">${group.members.map(id=>{const s=projection.roster.find(x=>x.id===id);return `<label><input type="checkbox" name="member" value="${id}" checked> ${ctx.escapeHtml(s.display_name)} · ${ctx.escapeHtml(s.external_id)}</label>`;}).join('')}</div><label for="assign-person">Giáo viên nhận trong phạm vi lớp</label><select id="assign-person" required><option value="">Chọn người nhận…</option>${people.items.map(u=>`<option value="${u.id}">${ctx.escapeHtml(u.display_name)}</option>`).join('')}</select><label for="assign-purpose">Mục đích và yêu cầu kiểm tra</label><input id="assign-purpose" maxlength="300" required><label for="assign-due">Hạn trả kết quả (giờ trên thiết bị)</label><input id="assign-due" type="datetime-local" required><button type="submit" class="primary-button">Giao nhóm trong ứng dụng</button></form>`);
  const key=crypto.randomUUID();$('#assign-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{
   const student_ids=[...$('#assign-form').querySelectorAll('[name=member]:checked')].map(x=>x.value);if(!student_ids.length)throw new Error('Chọn ít nhất một học sinh.');
   const result=await command('/assignments',{class_id:projection.class_id,attempt_id:projection.attempt_id,concept_id:group.concept_id,query_hash:projection.query_hash,student_ids,assignee_id:$('#assign-person').value,purpose:$('#assign-purpose').value,due_at:new Date($('#assign-due').value).toISOString()},key);
   void ctx.track?.('TASK_SAVED','handoff-v1',{metadata:{members:String(student_ids.length)}});
   if(mine!==epoch)return;await refreshTeam(cl);await openTask(result.id);
  },'handoff-v1');};
 }catch(e){ctx.status(e.message);}
}
async function openTask(id){const mine=epoch;try{
 const task=await ctx.api(`/assignments/${id}`);if(mine!==epoch)return;
 const actor=ctx.state.session.user.id,isAssignee=task.assignee_id===actor,isRequester=task.requester_id===actor;
 modal('Phân công kiểm tra lại',`${task.source_stale?'<p role="status" class="mvc-warning">Dữ liệu bài làm đã có cập nhật mới. Lịch sử vẫn lưu nguyên trạng phản hồi trước đó; thầy/cô nên xem bài làm mới nhất trước khi sử dụng kết quả.</p>':''}<p>${ctx.escapeHtml(task.purpose)}</p><p>${names[task.state]} · bản ${task.version} · hạn ${new Date(task.due_at).toLocaleString('vi-VN')}</p><p>${ctx.escapeHtml(task.response_reason)}</p><details><summary>${task.member_snapshot.length} học sinh và bài làm đính kèm</summary>${task.member_snapshot.map(m=>`<article><strong>${ctx.escapeHtml(m.external_id)}</strong>${m.sources.map(s=>`<button class="secondary-button" data-team-source="${s.evidence_id}">Xem bài làm thực tế</button>`).join('')}</article>`).join('')}</details>${task.contributions.length?`<h3>Phản hồi từng thành viên</h3>${task.contributions.map(r=>`<p>${ctx.escapeHtml(task.member_snapshot.find(m=>m.student_id===r.student_id)?.external_id)} · ${ctx.escapeHtml({OBSERVED:'Đã có kết quả kiểm tra',ABSENT:'Vắng',NOT_OBSERVED:'Chưa quan sát'}[r.status])} · ${ctx.escapeHtml(r.note)} ${(r.sources||[]).map(s=>`<button type="button" class="secondary-button" data-team-source="${s.evidence_id}">Xem bài làm đính kèm</button>`).join('')}</p>`).join('')}`:''}<div id="task-actions"></div>`);
 document.querySelectorAll('[data-team-source]').forEach(b=>b.onclick=()=>ctx.openEvidence(b.dataset.teamSource));
 const commands=[];if(isAssignee&&task.state==='OPEN')commands.push(['accept','Nhận phân công'],['decline','Từ chối có lý do']);if(isRequester&&['OPEN','ACCEPTED'].includes(task.state))commands.push(['cancel','Hủy phân công']);
 $('#task-actions').innerHTML=`${commands.length?'<label for="task-reason">Lý do phản hồi (bắt buộc khi từ chối/hủy)</label><input id="task-reason" maxlength="300">':''}<div class="mvc-actions">${commands.map(([code,label])=>`<button class="secondary-button" data-team-command="${code}">${label}</button>`).join('')}</div>${isAssignee&&task.state==='ACCEPTED'?'<button id="complete-task" class="primary-button">Ghi trạng thái từng thành viên</button>':''}`;
 document.querySelectorAll('[data-team-command]').forEach(b=>b.onclick=e=>action(e.target,async()=>{await command(`/assignments/${id}/${b.dataset.teamCommand}`,{expected_version:task.version,reason:$('#task-reason').value});if(b.dataset.teamCommand==='accept')void ctx.track?.('HANDOFF_ACCEPTED','handoff-v1');await refreshTeam(cl);await openTask(id);},'handoff-v1'));
 if($('#complete-task'))$('#complete-task').onclick=e=>action(e.target,()=>completionForm(task),'handoff-followup-v1');
 }catch(e){ctx.status(e.message);}}
async function completionForm(task){
 const mine=epoch;const pages=await Promise.all(task.member_snapshot.map(m=>ctx.api(`/assignments/${task.id}/sources?student_id=${m.student_id}`)));if(mine!==epoch)return;
 modal('Trả kết quả từng thành viên',`<p>Ghi nhận tình trạng học tập của từng học sinh. Chọn bài làm hoặc quan sát thực tế trong quá trình hỗ trợ để làm căn cứ.</p><form id="complete-form">${task.member_snapshot.map((m,i)=>{const eligible=pages[i].items;return `<fieldset><legend>${ctx.escapeHtml(m.external_id)}</legend><label for="member-status-${i}">Trạng thái</label><select id="member-status-${i}" required><option value="">Chọn…</option><option value="OBSERVED">Có bài làm hoặc ghi chép đã xác nhận</option><option value="ABSENT">Vắng</option><option value="NOT_OBSERVED">Chưa quan sát</option></select><label for="member-evidence-${i}">Bài làm minh chứng</label><select id="member-evidence-${i}"><option value="">Không có bài làm mới</option>${eligible.map(e=>`<option value="${e.id}">${ctx.escapeHtml(e.text)}</option>`).join('')}</select><button type="button" class="secondary-button" id="member-more-${i}" ${pages[i].next_after?'':'hidden'}>Tải thêm bài làm của học sinh</button><label for="member-note-${i}">Ghi chú học tập</label><input id="member-note-${i}" maxlength="300"></fieldset>`;}).join('')}<button type="submit" class="primary-button">Trả đủ trạng thái của nhóm</button></form>`);
 task.member_snapshot.forEach((m,i)=>{$(`#member-more-${i}`).onclick=e=>action(e.target,async()=>{
 const page=await ctx.api(`/assignments/${task.id}/sources?student_id=${m.student_id}&after=${pages[i].next_after}`);if(mine!==epoch)return;
 const select=$(`#member-evidence-${i}`);for(const source of page.items){if(![...select.options].some(o=>o.value===source.id))select.add(new Option(source.text,source.id));}
 pages[i]=page;e.target.hidden=!page.next_after;
 });});
 const key=crypto.randomUUID();$('#complete-form').onsubmit=e=>{e.preventDefault();action(e.submitter,async()=>{
 const contributions=task.member_snapshot.map((m,i)=>({student_id:m.student_id,status:$(`#member-status-${i}`).value,evidence_ids:$(`#member-evidence-${i}`).value?[$(`#member-evidence-${i}`).value]:[],note:$(`#member-note-${i}`).value}));
 await command(`/assignments/${task.id}/complete`,{expected_version:task.version,contributions},key);void ctx.track?.('TASK_SAVED','handoff-followup-v1',{metadata:{members:String(contributions.length)}});if(mine!==epoch)return;await refreshTeam(cl);await openTask(task.id);
 },'handoff-followup-v1');};
}
