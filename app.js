const app = {
  state: null,
  currentView: "overview",
  preview: null,
  lastIntervention: null,
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

async function api(path, options = {}) {
  const response = await fetch(path, { headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({ error: "Request failed" }));
    throw new Error(payload.error || `HTTP ${response.status}`);
  }
  return response.json();
}

function escapeHtml(value = "") {
  return String(value).replace(/[&<>'"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[character]);
}

function initials(name = "") {
  return name.split(/\s+/).slice(-2).map((part) => part[0]).join("").toUpperCase();
}

function shortDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit" }).format(date);
}

function shortTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  return new Intl.DateTimeFormat("vi-VN", { hour: "2-digit", minute: "2-digit" }).format(date);
}

function sourceLabel(kind) {
  return ({ TEXT_OBSERVATION: "Teacher note", STRUCTURED_RESULT: "Scored result", VERIFICATION_CHECK: "Verification", EXIT_TICKET: "Exit ticket" })[kind] || kind;
}

function directionLabel(direction) {
  return ({ DIFFICULTY: "Cần kiểm tra", UNDERSTANDS: "Đã thể hiện hiểu", NEUTRAL: "Trung tính" })[direction] || direction;
}

function toast(message, type = "success") {
  const region = $("#toast-region");
  const item = document.createElement("div");
  item.className = `toast ${type}`;
  item.textContent = message;
  region.appendChild(item);
  setTimeout(() => item.remove(), 4200);
}

function showModal(content) {
  $("#modal-content").innerHTML = content;
  const modal = $("#modal");
  modal.classList.add("open");
  modal.setAttribute("aria-hidden", "false");
  $(".modal-close").focus();
}

function closeModal() {
  const modal = $("#modal");
  modal.classList.remove("open");
  modal.setAttribute("aria-hidden", "true");
  $("#modal-content").innerHTML = "";
}

function navigate(view) {
  app.currentView = view;
  $$(".view").forEach((item) => item.classList.toggle("active", item.id === `view-${view}`));
  $$(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === view));
  const labels = { overview: "Tổng quan", evidence: "Minh chứng", students: "Học sinh", team: "Góc tổ bộ môn", interventions: "Hoạt động bổ trợ", comments: "Nhận xét", export: "Xuất & quản trị" };
  $("#page-label").textContent = labels[view] || "Tổng quan";
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function loadState() {
  app.state = await api("/api/state");
  renderState();
}

function renderState() {
  if (!app.state) return;
  const { metrics, selected_student: selected, workflow, heatmap } = app.state;
  $("#kpi-evidence").textContent = metrics.approved_evidence;
  $("#kpi-evidence-meta").textContent = `${metrics.approved_evidence} đã được giáo viên xác nhận`;
  $("#nav-evidence-count").textContent = metrics.approved_evidence;
  $("#approved-count-side").textContent = metrics.approved_evidence;
  $("#pending-count-side").textContent = metrics.pending_review;
  $("#signal-number").textContent = heatmap.find((row) => row.outcome_code === "MISSED_UNIT_CONVERSION")?.count || 0;
  $("#heatmap-total").textContent = heatmap.reduce((sum, row) => sum + row.count, 0) || 0;
  $("#team-total").textContent = heatmap.reduce((sum, row) => sum + row.count, 0) || 0;
  renderHeatmap(heatmap, "#heatmap-chart", false);
  renderHeatmap(heatmap, "#large-heatmap", true);
  renderActivity();
  renderTimeline(selected.timeline);
  renderStudents(app.state.students);
  renderInterventions();
  renderComments();
  renderAudit();
  updateWorkflow(workflow);
}

function renderHeatmap(rows, selector, large) {
  const element = $(selector);
  if (!element) return;
  if (!rows.length) {
    element.innerHTML = `<div class="empty-chart">Chưa có result import · nạp case demo để xem pattern</div>`;
    return;
  }
  const max = Math.max(...rows.map((row) => row.count), 1);
  const visible = large ? rows : rows.slice(0, 3);
  if (!large) {
    element.innerHTML = `<div class="chart-axis"><span>0</span><span>5</span><span>10</span><span>15</span><span>20</span><span>25</span></div>` + visible.map((row) => `<div class="bar-row"><span class="bar-label">${escapeHtml(row.label)}</span><span class="bar-track"><span class="bar-fill ${row.tone === "rose" ? "rose" : ""}" style="width:${Math.max(5, row.count / max * 100)}%"></span></span><span class="bar-count">${row.count}</span></div>`).join("");
  } else {
    element.innerHTML = visible.map((row) => `<div class="large-bar-row"><span class="large-bar-label">${escapeHtml(row.label)}</span><span class="large-bar-track"><span class="large-bar-fill ${row.tone === "rose" ? "rose" : "blue"}" style="width:${Math.max(5, row.count / max * 100)}%"></span></span><span class="large-bar-count">${row.count}</span></div>`).join("");
  }
}

function renderActivity() {
  const element = $("#activity-list");
  const icons = { RESULT_IMPORT_COMMIT: ["teal", "↙", "Đã nhập kết quả"], EVIDENCE_APPROVE: ["teal", "✓", "Đã xác nhận minh chứng"], HYPOTHESIS_RUN: ["violet", "✦", "Đã chạy hypothesis"], VERIFICATION_REVIEW: ["violet", "◎", "Đã xem kết quả xác minh"], INTERVENTION_DRAFT: ["coral", "✎", "Đã tạo hoạt động"], COMMENT_APPROVE: ["teal", "▤", "Đã duyệt nhận xét"], EXPORT: ["teal", "↗", "Đã xuất file"] };
  const items = (app.state.activity || []).slice(0, 4);
  element.innerHTML = items.length ? items.map((item) => {
    const icon = icons[item.action] || ["violet", "·", item.action];
    const detail = item.detail?.committed ? `${item.detail.committed} rows · ${item.detail.rejected || 0} rejected` : item.detail?.decision || item.detail?.result || item.detail?.format || "teacher action";
    return `<div class="activity-item"><div class="activity-icon ${icon[0]}">${icon[1]}</div><div class="activity-copy"><strong>${icon[2]}</strong><span>${escapeHtml(detail)}</span></div><span class="activity-time">${shortTime(item.created_at)}</span></div>`;
  }).join("") : `<div class="empty-chart">Chưa có hoạt động mới</div>`;
}

function renderTimeline(events) {
  const element = $("#timeline");
  if (!element) return;
  element.innerHTML = (events || []).map((event) => `<div class="timeline-item ${event.status === "NEEDS_REVIEW" ? "pending" : ""}"><div class="timeline-date">${shortDate(event.observed_at)}<br />${shortTime(event.observed_at)}</div><div class="timeline-marker"></div><div class="timeline-card"><strong>${escapeHtml(event.concepts?.[0]?.title || "Chưa gắn concept")}</strong><p>${escapeHtml(event.normalized_text)}</p><div class="timeline-meta"><span class="source-tag">${escapeHtml(sourceLabel(event.source_kind))}</span><span class="direction-tag ${event.direction === "DIFFICULTY" ? "difficulty" : ""}">${escapeHtml(directionLabel(event.direction))}</span><span class="source-tag">${event.status === "APPROVED" ? "✓ approved" : "needs review"}</span></div></div></div>`).join("") || `<div class="empty-chart">Chưa có minh chứng cho Minh</div>`;
}

function renderStudents(students) {
  const element = $("#student-table-body");
  if (!element) return;
  const search = ($(":scope #student-search")?.value || "").toLowerCase();
  const filtered = students.filter((student) => `${student.display_name} ${student.external_id}`.toLowerCase().includes(search)).slice(0, 16);
  element.innerHTML = filtered.map((student) => `<tr><td><div class="student-cell"><div class="table-avatar">${escapeHtml(initials(student.display_name))}</div><div><strong>${escapeHtml(student.display_name)}</strong><small>${escapeHtml(student.external_id)}</small></div></div></td><td>${escapeHtml(student.class_name)}</td><td><span class="table-status ${student.evidence_count ? "good" : "warn"}">${student.evidence_count || 0} events</span></td><td><span class="table-status ${student.evidence_count ? "warn" : "good"}">${student.evidence_count ? "reviewed signal" : "no evidence yet"}</span></td><td><button class="table-arrow" data-student="${student.id}">→</button></td></tr>`).join("");
  $$("[data-student]", element).forEach((button) => button.addEventListener("click", openStudent));
}

function updateWorkflow(workflow) {
  const mapping = { imported: "import", observation: "evidence", hypothesis: "hypothesis", verification: "hypothesis", intervention: "action", comment: "action", exported: "action" };
  const completed = new Set(Object.entries(workflow).filter(([, value]) => value).map(([key]) => mapping[key]).filter(Boolean));
  $$(".flow-step").forEach((step) => {
    const flow = step.dataset.flow;
    const done = completed.has(flow) || (flow === "import" && workflow.imported) || (flow === "evidence" && workflow.observation);
    step.classList.toggle("done", done);
    step.classList.toggle("current", !done && (flow === "hypothesis" || flow === "action"));
    const state = $(".flow-state", step);
    state.textContent = done ? "✓" : step.classList.contains("current") ? "→" : "○";
  });
}

function renderInterventions() {
  const element = $("#interventions-content");
  const intervention = app.state.interventions?.[0];
  if (!element) return;
  if (!intervention) {
    element.innerHTML = `<div class="empty-state"><div class="empty-icon">✦</div><h3>Chưa tạo hoạt động cho Minh</h3><p>Chạy một hypothesis từ hồ sơ học sinh để tạo phiếu 5 phút có answer key.</p><button class="primary-button" id="start-hypothesis">Mở hồ sơ Minh <span>→</span></button></div>`;
    $("#start-hypothesis")?.addEventListener("click", openStudent);
    $("#intervention-state").textContent = "Chưa có hoạt động";
    return;
  }
  $("#intervention-state").textContent = intervention.state;
  element.innerHTML = `<div class="intervention-card"><section class="panel worksheet-preview"><div class="worksheet-kicker">5 PHÚT · PHIẾU BỔ TRỢ</div><h2>Đổi đơn vị trước khi tính</h2><p>Hoạt động template-based · ${escapeHtml(intervention.template_version)}</p><ol><li>Đổi <strong>250 cm³</strong> sang L.</li><li>Hoàn thành tỉ lệ <strong>1/2 : 3/4</strong>.</li><li>Đánh dấu dữ liệu cần lấy từ phương trình.</li></ol><div class="worksheet-note">Mục tiêu: Đổi đơn vị thể tích</div></section><section class="panel answer-preview"><div class="worksheet-kicker">ĐÁP ÁN · TEACHER-REVIEWED</div><h3>Answer key</h3><ol><li>0,25 L</li><li>2 : 3</li><li>Đối chiếu phương trình</li></ol><p>Hệ thống không tự chấm. Teacher reviews outcome code sau khi dùng.</p><div class="intervention-actions">${intervention.state === "DRAFT" ? `<button class="primary-button" id="approve-intervention">Duyệt phiếu <span>→</span></button>` : intervention.state === "APPROVED" ? `<button class="primary-button" id="administer-intervention">Đã dùng phiếu <span>→</span></button>` : intervention.state === "ADMINISTERED" ? `<button class="primary-button" id="close-intervention">Ghi exit ticket <span>→</span></button>` : `<button class="secondary-button full-button" id="draft-comment-after">Tạo nhận xét từ loop <span>→</span></button>`}</div></section></div>`;
  $("#approve-intervention")?.addEventListener("click", async () => { await mutate(`/api/interventions/${intervention.id}/approve`, {}, "Phiếu đã được teacher approve"); });
  $("#administer-intervention")?.addEventListener("click", async () => { await mutate(`/api/interventions/${intervention.id}/administer`, {}, "Đã ghi nhận hoạt động được sử dụng"); });
  $("#close-intervention")?.addEventListener("click", () => openExitTicket(intervention.id));
  $("#draft-comment-after")?.addEventListener("click", async () => { await draftComment(); });
}

function renderComments() {
  const element = $("#comments-content");
  const comment = app.state.comments?.[0];
  if (!element) return;
  if (!comment) {
    element.innerHTML = `<div class="comment-empty panel"><div class="empty-icon">▤</div><h3>Chưa có draft trong kỳ này</h3><p>Hoàn tất exit ticket hoặc nạp case demo để tạo một nhận xét có evidence chips.</p></div>`;
    return;
  }
  const claims = comment.claims?.claims || [];
  const coverage = comment.claims?.coverage || "LOW";
  const chips = claims.flatMap((claim) => claim.evidence_ids.map((id) => `<span class="claim-chip"><strong>${escapeHtml(id)}</strong> · ${claim.predicate === "improved" ? "supports progress" : "supports next step"}</span>`)).join("");
  const approved = comment.status === "APPROVED";
  element.innerHTML = `<section class="panel comment-card"><div class="comment-card-head"><div class="comment-student"><div class="table-avatar">MN</div><div><strong>Minh Nguyễn</strong><span>8A1 · 01/08/2026 — 30/09/2026</span></div></div><span class="coverage ${coverage === "LOW" ? "low" : ""}">${coverage === "LOW" ? "LOW EVIDENCE" : `GROUNDED · ${claims.length} claim${claims.length === 1 ? "" : "s"}`}</span></div><div class="comment-body"><span class="section-kicker">DRAFT · BOUNDED TEMPLATE V1</span><div id="comment-text" class="comment-text" ${approved ? "" : "contenteditable=\"false\""}>${escapeHtml(comment.approved_text || comment.rendered_text)}</div>${coverage === "LOW" ? `<div class="modal-warning" style="margin-top:16px"><span>!</span><div><strong>Chưa đủ evidence</strong><br />Draft trung tính không thể export như một nhận xét cụ thể.</div></div>` : `<div class="claim-list">${chips}<span class="claim-chip">✓ semantic validator passed</span></div>`}</div><div class="comment-footer"><span class="comment-proof"><span>⌁</span> ${approved ? "Teacher approved · audit recorded" : "Mỗi claim mở tới evidence được duyệt"}</span>${!approved && coverage !== "LOW" ? `<button class="primary-button" id="approve-comment">Approve & export-ready <span>✓</span></button>` : approved ? `<span class="status-pill amber">APPROVED</span>` : `<span class="status-pill amber">REVIEW MORE EVIDENCE</span>`}</div></section>`;
  $("#approve-comment")?.addEventListener("click", async () => { await mutate(`/api/comments/${comment.id}/approve`, { text: $("#comment-text").innerText }, "Nhận xét đã được phê duyệt · claim validator passed"); });
}

function renderAudit() {
  const element = $("#audit-table");
  if (!element) return;
  element.innerHTML = (app.state.activity || []).map((item) => `<div class="audit-row"><strong>${escapeHtml(item.action.replaceAll("_", " "))}</strong><span>${escapeHtml(item.actor_name || "teacher")}</span><span class="audit-success">${escapeHtml(item.outcome)}</span><code>${shortDate(item.created_at)} ${shortTime(item.created_at)}</code></div>`).join("");
}

async function mutate(path, body, successMessage, view = app.currentView) {
  try {
    await api(path, { method: "POST", body: JSON.stringify(body) });
    await loadState();
    toast(successMessage);
    navigate(view);
  } catch (error) {
    toast(error.message, "error");
  }
}

function openStudent(event) {
  const studentId = event?.currentTarget?.dataset?.student || "stu-001";
  const student = app.state.students.find((candidate) => candidate.id === studentId) || app.state.students[0];
  const selected = app.state.selected_student;
  const hypothesis = app.state.latest_hypothesis;
  const timeline = student.id === selected.id ? selected.timeline : [];
  const evidenceCount = student.evidence_count || timeline.length;
  showModal(`<div class="modal-inner"><span class="modal-kicker">STUDENT EVIDENCE PROFILE · SYNTHETIC</span><div class="profile-hero"><div class="profile-big-avatar">${escapeHtml(initials(student.display_name))}</div><div><strong>${escapeHtml(student.display_name)}</strong><span>${escapeHtml(student.class_name)} · ${escapeHtml(student.external_id)} · teacher scope only</span></div></div><div class="profile-stats"><div class="profile-stat"><strong>${evidenceCount}</strong><span>approved events</span></div><div class="profile-stat"><strong>${hypothesis ? hypothesis.confidence : "—"}</strong><span>current confidence</span></div><div class="profile-stat"><strong>${app.state.workflow?.verification ? "1" : "0"}</strong><span>verification checks</span></div></div>${hypothesis ? hypothesisMarkup(hypothesis) : `<div class="modal-section"><h3>Chọn target concept để bắt đầu</h3><p class="modal-intro">Teacher xác nhận target trước. Hệ thống chỉ đi qua prerequisite edges đã được curriculum lead review.</p><div class="field"><label>TARGET CONCEPT</label><select id="target-node">${app.state.curriculum.filter((node) => node.id === "node-khtn-calc" || node.subject === "KHTN").map((node) => `<option value="${node.id}" ${node.id === "node-khtn-calc" ? "selected" : ""}>${escapeHtml(node.title)}</option>`).join("")}</select></div><div class="modal-actions"><button class="secondary-button" id="close-profile">Để sau</button><button class="primary-button" id="run-hypothesis">Chạy evidence check <span>✦</span></button></div></div>`}</div>`);
  $("#close-profile")?.addEventListener("click", closeModal);
  $("#run-hypothesis")?.addEventListener("click", async () => {
    try {
      await api("/api/hypotheses", { method: "POST", body: JSON.stringify({ student_id: student.id, target_node_id: $("#target-node").value }) });
      await loadState();
      toast("Hypothesis đã sẵn sàng để teacher review");
      openStudent({ currentTarget: { dataset: { student: student.id } } });
    } catch (error) { toast(error.message, "error"); }
  });
  bindHypothesisActions(hypothesis);
}

function hypothesisMarkup(hypothesis) {
  const best = hypothesis.summary?.best_candidate;
  if (!best) return `<div class="modal-warning"><span>!</span><div><strong>INSUFFICIENT EVIDENCE</strong><br />${escapeHtml(hypothesis.summary?.summary || "Chưa đủ minh chứng.")}</div></div>`;
  const support = best.supporting || [];
  const conflicts = best.conflicting || [];
  const check = hypothesis.verification_checks?.[0];
  const intervention = hypothesis.interventions?.[0];
  const confidenceClass = hypothesis.confidence === "MEDIUM" ? "teal-chip" : "muted-chip";
  return `<div class="modal-insight"><span class="section-kicker">INSTRUCTIONAL HYPOTHESIS · ${escapeHtml(hypothesis.status)}</span><h3>${escapeHtml(best.title)}</h3><p>${escapeHtml(hypothesis.summary?.summary || "")}</p><div class="insight-evidence"><span class="evidence-chip ${confidenceClass}">${escapeHtml(hypothesis.confidence)} confidence</span><span class="evidence-chip teal-chip">${support.length} supporting</span><span class="evidence-chip ${conflicts.length ? "violet-chip" : "muted-chip"}">${conflicts.length} conflicting</span></div></div><div class="modal-section"><h3>Evidence path · max depth 3</h3><div class="evidence-stack">${best.path.map((item) => `<span class="evidence-chip muted-chip">${escapeHtml(item.title)}</span>`).join("")}<span class="evidence-chip violet-chip">${escapeHtml(best.title)}</span></div><div class="claim-list">${support.map((item) => `<span class="claim-chip"><strong>${escapeHtml(item.id)}</strong> · ${escapeHtml(item.text)}</span>`).join("")}${conflicts.map((item) => `<span class="claim-chip"><strong>${escapeHtml(item.id)}</strong> · contradictory positive signal</span>`).join("")}</div></div><div class="modal-warning"><span>!</span><div><strong>Missing check</strong><br />${escapeHtml(best.missing_check)}<br /><small>Không được gọi là root cause · teacher quyết định.</small></div></div>${check ? verificationMarkup(check) : `<div class="modal-actions"><button class="secondary-button" id="dismiss-hypothesis">Dismiss</button><button class="secondary-button" id="keep-provisional">Keep provisional</button><button class="primary-button" id="draft-verification">Tạo phiếu xác minh <span>→</span></button></div>`}${intervention ? interventionActionsMarkup(intervention) : ""}`;
}

function verificationMarkup(check) {
  const items = check.items || [];
  if (check.state === "DRAFT") return `<div class="modal-section"><h3>Verification probe · cần teacher approve</h3><div class="check-list">${items.map((item) => `<div class="check-item"><strong>${escapeHtml(item.skill)}</strong><p>${escapeHtml(item.prompt)}</p><small>Answer key · ${escapeHtml(item.answer_key)}</small></div>`).join("")}</div><div class="modal-actions"><button class="secondary-button" id="close-verification">Để sau</button><button class="primary-button" id="approve-verification">Duyệt probe <span>✓</span></button></div></div>`;
  if (check.state === "APPROVED" || check.state === "ADMINISTERED") return `<div class="modal-section"><h3>Verification probe · ${check.state}</h3><div class="modal-warning"><span>◎</span><div><strong>Teacher reviews the learner response</strong><br />Hệ thống không tự chấm. Hãy ghi kết quả sau khi xem bài.</div></div><div class="decision-grid" style="margin-top:12px"><button class="decision-button" data-verification-result="SUPPORTED">Supported · cần củng cố</button><button class="decision-button" data-verification-result="UNRESOLVED">Unresolved · cần thêm</button><button class="decision-button" data-verification-result="DISMISSED">Dismissed</button></div></div>`;
  return `<div class="modal-section"><h3>Verification reviewed · ${escapeHtml(check.result_code || "")}</h3><div class="modal-warning" style="background:#effcf9;border-color:#d8f5ed;color:#5a9087"><span>✓</span><div><strong>Teacher decision recorded</strong><br />Kết quả đã trở thành một evidence event mới; không tự gắn mastery.</div></div><div class="modal-actions"><button class="primary-button" id="draft-intervention">Tạo hoạt động 5 phút <span>→</span></button></div></div>`;
}

function interventionActionsMarkup(intervention) {
  if (intervention.state === "CLOSED") return `<div class="modal-section"><div class="modal-warning" style="background:#effcf9;border-color:#d8f5ed;color:#5a9087"><span>✓</span><div><strong>Loop closed · exit ticket reviewed</strong><br />Sẵn sàng tạo nhận xét với before/after evidence.</div></div><div class="modal-actions"><button class="primary-button" id="draft-comment-inline">Tạo nhận xét <span>→</span></button></div></div>`;
  return `<div class="modal-section"><h3>Intervention status · ${escapeHtml(intervention.state)}</h3><p class="modal-intro">Hoạt động template-based, answer key deterministic, teacher approve trước khi dùng.</p><div class="modal-actions"><button class="primary-button" id="open-intervention">Mở hoạt động <span>→</span></button></div></div>`;
}

function bindHypothesisActions(hypothesis) {
  if (!hypothesis) return;
  $("#dismiss-hypothesis")?.addEventListener("click", async () => { await mutate(`/api/hypotheses/${hypothesis.id}/decision`, { decision: "DISMISSED" }, "Hypothesis đã được dismiss"); closeModal(); });
  $("#keep-provisional")?.addEventListener("click", async () => { await mutate(`/api/hypotheses/${hypothesis.id}/decision`, { decision: "PROVISIONAL" }, "Đã giữ hypothesis ở trạng thái provisional"); closeModal(); });
  $("#draft-verification")?.addEventListener("click", async () => { try { await api("/api/verification/draft", { method: "POST", body: JSON.stringify({ hypothesis_id: hypothesis.id }) }); await loadState(); toast("Probe 3 câu đã được tạo · chưa approved"); openStudent({ currentTarget: { dataset: { student: hypothesis.student_id } } }); } catch (error) { toast(error.message, "error"); } });
  $("#approve-verification")?.addEventListener("click", async () => { const check = hypothesis.verification_checks?.[0]; try { await api(`/api/verification/${check.id}/approve`, { method: "POST", body: "{}" }); await loadState(); toast("Probe đã được teacher approve"); openStudent({ currentTarget: { dataset: { student: hypothesis.student_id } } }); } catch (error) { toast(error.message, "error"); } });
  $("[data-verification-result]")?.parentElement && $$('[data-verification-result]').forEach((button) => button.addEventListener("click", async () => { try { await api(`/api/verification/${hypothesis.verification_checks[0].id}/review`, { method: "POST", body: JSON.stringify({ result_code: button.dataset.verificationResult, note: "Teacher reviewed synthetic response" }) }); await loadState(); toast("Teacher decision đã được ghi vào audit trail"); openStudent({ currentTarget: { dataset: { student: hypothesis.student_id } } }); } catch (error) { toast(error.message, "error"); } }));
  $("#draft-intervention")?.addEventListener("click", async () => { try { const result = await api("/api/interventions/draft", { method: "POST", body: JSON.stringify({ hypothesis_id: hypothesis.id }) }); app.lastIntervention = result.intervention_id; await loadState(); toast("Phiếu 5 phút đã sẵn sàng để review"); navigate("interventions"); closeModal(); } catch (error) { toast(error.message, "error"); } });
  $("#open-intervention")?.addEventListener("click", () => { navigate("interventions"); closeModal(); });
  $("#draft-comment-inline")?.addEventListener("click", async () => { closeModal(); await draftComment(); });
}

async function openImportModal() {
  showModal(`<div class="modal-inner"><span class="modal-kicker">STRUCTURED RESULT IMPORT · ATOMIC + IDEMPOTENT</span><h2>Nạp kết quả quiz</h2><p class="modal-intro">Chọn phiên đánh giá đã được teacher/school chấm. Hệ thống chỉ kiểm tra schema, identity, vocabulary và reconciliation — không tự suy ra đúng/sai.</p><div class="modal-section"><div class="field"><label>CSV FILE · KHTN8-CHEM-2026-08-V1</label><input type="file" id="result-file" accept=".csv,text/csv" /></div><button class="secondary-button" id="load-fixture" style="margin-top:11px">Dùng file case demo <span>↙</span></button></div><div id="import-preview"></div></div>`);
  $("#result-file").addEventListener("change", (event) => previewImport(event.target.files[0]));
  $("#load-fixture").addEventListener("click", async () => { const response = await fetch("/demo/quiz_results.csv"); const content = await response.text(); await previewImport(new File([content], "quiz_results.csv", { type: "text/csv" })); });
}

async function previewImport(file) {
  if (!file) return;
  const content = await file.text();
  try {
    const preview = await api("/api/imports/results/preview", { method: "POST", body: JSON.stringify({ filename: file.name, content }) });
    app.preview = preview;
    const errorMarkup = preview.error_count ? `<div class="import-errors"><strong>1 review needed before commit</strong>${preview.errors.slice(0, 3).map((error) => `<code>Row ${error.line} · ${escapeHtml(error.issues.map((issue) => issue.message).join(" · "))}</code>`).join("")}</div>` : `<div class="modal-warning" style="background:#effcf9;border-color:#d8f5ed;color:#5a9087"><span>✓</span><div><strong>All rows pass validation</strong><br />Ready for atomic commit.</div></div>`;
    $("#import-preview").innerHTML = `<div class="modal-section"><h3>Import preview · ${escapeHtml(preview.filename)}</h3><div class="import-summary"><div class="import-stat"><strong>${preview.valid_count}</strong><span>valid rows</span></div><div class="import-stat error"><strong>${preview.error_count}</strong><span>rejected rows</span></div><div class="import-stat"><strong>1×</strong><span>checksum-bound batch</span></div></div>${errorMarkup}<table class="preview-table"><thead><tr><th>line</th><th>student</th><th>question</th><th>outcome</th></tr></thead><tbody>${preview.sample_rows.map((row) => `<tr><td>${row.line}</td><td>${escapeHtml(row.external_student_id)}</td><td>${escapeHtml(row.question_id)}</td><td>${escapeHtml(row.outcome_code)}</td></tr>`).join("")}</tbody></table><div class="modal-warning" style="margin-top:13px"><span>⌁</span><div><strong>Teacher confirmation</strong><br />Commit sẽ ghi source checksum, scoring source, line number và audit event. Các row lỗi bị loại có lý do.</div></div><div class="modal-actions"><button class="secondary-button" id="cancel-import">Huỷ</button><button class="primary-button" id="commit-import">${preview.error_count ? "Commit 42 valid rows" : "Commit import"} <span>→</span></button></div></div>`;
    $("#cancel-import").addEventListener("click", closeModal);
    $("#commit-import").addEventListener("click", commitImport);
  } catch (error) { toast(error.message, "error"); }
}

async function commitImport() {
  if (!app.preview) return;
  try {
    const result = await api("/api/imports/results/commit", { method: "POST", body: JSON.stringify({ preview_id: app.preview.preview_id, idempotency_key: `demo-${app.preview.checksum}` }) });
    await loadState();
    closeModal();
    toast(`${result.committed_rows} rows đã commit · ${result.rejected_rows} row bị loại có lý do`);
    navigate("overview");
  } catch (error) { toast(error.message, "error"); }
}

function openObservationModal() {
  showModal(`<div class="modal-inner"><span class="modal-kicker">FAST CAPTURE · TEXT OBSERVATION</span><h2>Ghi nhận một quan sát</h2><p class="modal-intro">Một note ngắn, một concept được teacher xác nhận. Chưa approve thì không được dùng downstream.</p><div class="form-grid"><div class="field"><label>HỌC SINH</label><select id="observation-student"><option value="stu-001">Minh Nguyễn · 8A1</option></select></div><div class="field"><label>DIRECTION</label><select id="observation-direction"><option value="DIFFICULTY">shows difficulty</option><option value="UNDERSTANDS">shows understanding</option><option value="NEUTRAL">neutral / context</option></select></div><div class="field full-field"><label>OBSERVATION · teacher wording</label><textarea id="observation-text" placeholder="Ví dụ: Minh vẫn nhầm cm³ và L khi làm bài..."></textarea></div></div><div class="modal-actions"><button class="secondary-button" id="cancel-observation">Huỷ</button><button class="primary-button" id="save-observation">Lưu để review <span>→</span></button></div></div>`);
  $("#cancel-observation").addEventListener("click", closeModal);
  $("#save-observation").addEventListener("click", saveObservation);
}

async function saveObservation() {
  const text = $("#observation-text").value;
  if (!text.trim()) { toast("Hãy nhập một quan sát ngắn", "error"); return; }
  try {
    const result = await api("/api/evidence", { method: "POST", body: JSON.stringify({ student_id: $("#observation-student").value, text, direction: $("#observation-direction").value }) });
    await loadState();
    showObservationReview(result.evidence_id, result.text);
  } catch (error) { toast(error.message, "error"); }
}

function showObservationReview(evidenceId, text) {
  const options = app.state.curriculum.filter((node) => ["node-math-volume", "node-math-ratio", "node-khtn-calc"].includes(node.id));
  showModal(`<div class="modal-inner"><span class="modal-kicker">NEEDS REVIEW · ${escapeHtml(evidenceId)}</span><h2>Confirm the meaning</h2><p class="modal-intro">Text đã lưu, nhưng chưa downstream. Chọn concept mà note này thực sự nói tới.</p><div class="modal-insight" style="background:#fff8e9;border-color:#f7e6c0"><span class="section-kicker" style="color:#b7893f">TEACHER NOTE</span><p style="color:#856b43;margin-top:8px">“${escapeHtml(text)}”</p></div><div class="modal-section"><h3>CURRICULUM NODE · tối đa 3</h3><div class="check-list">${options.map((node) => `<label class="check-item" style="display:flex;gap:9px;align-items:flex-start"><input type="checkbox" class="observation-node" value="${node.id}" ${node.id === "node-math-volume" ? "checked" : ""} style="margin-top:2px" /><span><strong>${escapeHtml(node.title)}</strong><p>${escapeHtml(node.description)}</p></span></label>`).join("")}</div></div><div class="modal-actions"><button class="secondary-button" id="discard-observation">Xem lại sau</button><button class="primary-button" id="approve-observation">Approve evidence <span>✓</span></button></div></div>`);
  $("#discard-observation").addEventListener("click", closeModal);
  $("#approve-observation").addEventListener("click", async () => { const nodeIds = $$(".observation-node:checked").map((input) => input.value); try { await api(`/api/evidence/${evidenceId}/approve`, { method: "POST", body: JSON.stringify({ node_ids: nodeIds }) }); await loadState(); closeModal(); toast("Minh chứng đã approved · có thể dùng downstream"); } catch (error) { toast(error.message, "error"); } });
}

function openExitTicket(interventionId) {
  showModal(`<div class="modal-inner"><span class="modal-kicker">FOLLOW-UP · TEACHER REVIEWED</span><h2>Đóng vòng can thiệp</h2><p class="modal-intro">Chọn outcome code sau khi giáo viên xem exit ticket. Hệ thống không tự chấm bài.</p><div class="decision-grid"><button class="decision-button selected" data-exit-result="IMPROVED">IMPROVED<br /><small>đã thể hiện hiểu</small></button><button class="decision-button" data-exit-result="NEEDS_PRACTICE">NEEDS_PRACTICE<br /><small>cần luyện thêm</small></button></div><div class="field" style="margin-top:16px"><label>TEACHER NOTE · optional</label><textarea id="exit-note">Teacher reviewed synthetic response.</textarea></div><div class="modal-actions"><button class="secondary-button" id="cancel-exit">Huỷ</button><button class="primary-button" id="save-exit">Ghi exit ticket <span>✓</span></button></div></div>`);
  let resultCode = "IMPROVED";
  $$('[data-exit-result]').forEach((button) => button.addEventListener("click", () => { resultCode = button.dataset.exitResult; $$('[data-exit-result]').forEach((candidate) => candidate.classList.toggle("selected", candidate === button)); }));
  $("#cancel-exit").addEventListener("click", closeModal);
  $("#save-exit").addEventListener("click", async () => { try { await api(`/api/interventions/${interventionId}/exit`, { method: "POST", body: JSON.stringify({ result_code: resultCode, note: $("#exit-note").value }) }); await loadState(); closeModal(); toast("Exit ticket đã được teacher review · loop closed"); navigate("comments"); await draftComment(); } catch (error) { toast(error.message, "error"); } });
}

async function draftComment() {
  try {
    await api("/api/comments/draft", { method: "POST", body: JSON.stringify({ student_id: "stu-001", period_start: "2026-08-01", period_end: "2026-09-30" }) });
    await loadState();
    navigate("comments");
    toast("Comment draft đã tạo · mở evidence chips để review");
  } catch (error) { toast(error.message, "error"); }
}

async function resetDemo() {
  if (!window.confirm("Reset toàn bộ demo state về case synthetic ban đầu?")) return;
  try { await api("/api/reset", { method: "POST", body: "{}" }); await loadState(); navigate("overview"); toast("Demo đã reset về synthetic seed"); } catch (error) { toast(error.message, "error"); }
}

function bindEvents() {
  $$(".nav-item").forEach((item) => item.addEventListener("click", () => navigate(item.dataset.view)));
  $$("[data-view]").forEach((item) => { if (!item.classList.contains("nav-item")) item.addEventListener("click", () => navigate(item.dataset.view)); });
  $("#modal-close").addEventListener("click", closeModal);
  $("#modal").addEventListener("click", (event) => { if (event.target.id === "modal") closeModal(); });
  $("#open-student").addEventListener("click", openStudent);
  $("#view-minh").addEventListener("click", openStudent);
  $("#load-demo").addEventListener("click", openImportModal);
  $("#load-demo-2").addEventListener("click", openImportModal);
  $("#add-observation").addEventListener("click", openObservationModal);
  $("#draft-comment").addEventListener("click", draftComment);
  const downloadExport = (format, label) => { window.location.href = `/api/export.${format}`; setTimeout(() => { loadState(); toast(`${label} export đã tạo · audit event recorded`); }, 400); };
  $("#download-export").addEventListener("click", () => downloadExport("csv", "CSV"));
  $("#download-export-xlsx").addEventListener("click", () => downloadExport("xlsx", "XLSX"));
  $("#reset-demo").addEventListener("click", resetDemo);
  $("#open-team-action").addEventListener("click", () => navigate("team"));
  $("#create-team-intervention").addEventListener("click", openStudent);
  $("#student-search").addEventListener("input", () => renderStudents(app.state.students));
  $("[data-flow=import]").addEventListener("click", openImportModal);
  $("[data-flow=evidence]").addEventListener("click", () => navigate("evidence"));
  $("[data-flow=hypothesis]").addEventListener("click", openStudent);
  $("[data-flow=action]").addEventListener("click", () => navigate("interventions"));
}

document.addEventListener("DOMContentLoaded", async () => {
  bindEvents();
  try { await loadState(); } catch (error) { toast(error.message, "error"); }
});
