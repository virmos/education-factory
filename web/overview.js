// A projection of the scoped assessment response, never a second analytics query.
export function summarizeAssessment(data) {
  const toCount = value => {
    const number = Number(value);
    return Number.isFinite(number) && number >= 0 ? Math.floor(number) : 0;
  };
  const roster = Array.isArray(data?.roster) ? data.roster : [];
  const rawConcepts = Array.isArray(data?.concepts) ? data.concepts.filter(Boolean) : [];
  const concepts = rawConcepts.map(concept => {
    const eligible = toCount(concept.eligible);
    const observed = Math.min(toCount(concept.observed), eligible);
    return {...concept, eligible, observed, missing: Math.max(eligible - observed, 0),
      difficulty: Math.min(toCount(concept.difficulty), observed)};
  });
  const observed = concepts.reduce((n, c) => n + c.observed, 0);
  const eligible = concepts.reduce((n, c) => n + c.eligible, 0);
  return {
    concepts,
    learners: roster.length,
    needsCheck: Math.min(toCount(data?.distinct_difficulty_union), roster.length),
    observed, eligible,
    missingCells: eligible - observed,
    coverage: eligible ? Math.round(observed / eligible * 100) : null,
    priority: [...concepts].filter(c => c.difficulty > 0)
      .sort((a, b) => b.difficulty - a.difficulty || String(a.question_id ?? '').localeCompare(String(b.question_id ?? '')))[0] || null,
  };
}

export function renderOverview(data, openGroup, escapeHtml) {
  const root = document.querySelector('#assessment-overview');
  if (!data || typeof data !== 'object') {
    root.replaceChildren();
    root.setAttribute('aria-busy', 'true');
    root.innerHTML = '<p class="overview-loading">Chọn lớp và lần đánh giá để xem bức tranh học tập.</p>';
    return;
  }
  const s = summarizeAssessment(data), q = s.priority, concepts = s.concepts;
  root.setAttribute('aria-busy', 'false');
  const cls = document.querySelector('#class-select').selectedOptions[0]?.textContent || '';
  root.innerHTML = `<div class="overview-heading"><div><span class="section-kicker">BỨC TRANH LỚP HỌC</span><h2>Lớp ${escapeHtml(cls)} · Cần chú ý điều gì?</h2></div><span class="overview-readback">Tổng hợp từ bài đã chấm</span></div>
    <div class="overview-stats">
      <div><span>Học sinh trong lần đánh giá</span><strong>${s.learners}</strong><small>Học sinh của lớp đang xem</small></div>
      <div><span>Cần kiểm tra thêm</span><strong>${s.needsCheck}<small> học sinh</small></strong><small>Mỗi học sinh chỉ được tính một lần</small></div>
      <div><span>Mức độ hoàn tất chấm bài</span><strong>${s.coverage === null ? '—' : s.coverage + '%'}</strong><small>${s.observed} / ${s.eligible} câu trả lời của cả lớp</small></div>
      <div><span>Câu trả lời chưa được đánh giá</span><strong>${s.missingCells}<small> lượt</small></strong><small>Chưa đánh giá không có nghĩa là làm sai</small></div>
    </div>
    <div class="overview-focus-grid"><article class="overview-priority"><span class="focus-label">GỢI Ý BƯỚC TIẾP THEO · GIÁO VIÊN QUYẾT ĐỊNH</span>
      <h3>${q ? escapeHtml(q.title || 'Nhóm cần đối chiếu') : s.observed ? 'Tiếp tục xem bài làm của học sinh' : 'Bắt đầu từ bài làm đã chấm'}</h3>
      <p>${q ? `<strong>${q.difficulty} / ${q.observed} học sinh</strong> chưa làm được nội dung này. Hãy xem bài của nhóm này trước để biết các em cần luyện phần nào.` : 'Chưa thấy nhóm cần kiểm tra thêm trong các câu đã chấm. Xem số câu chưa chấm trước khi nhận xét về cả lớp.'}</p>
      ${q ? '<button id="overview-open-priority" class="primary-button">Xem học sinh và bài làm <span aria-hidden="true">↗</span></button>' : ''}
    </article><article class="overview-distribution"><div class="distribution-heading"><h3>Quan sát theo kỹ năng</h3><span>Cần kiểm tra / đã quan sát</span></div>
      <div class="overview-bars">${concepts.map((c, i) => `<button class="overview-bar" data-overview-index="${i}" aria-label="Đối chiếu ${escapeHtml(c.title)}: ${c.difficulty} trên ${c.observed}"><span>${escapeHtml(c.title)}</span><strong>${c.difficulty}<small> / ${c.observed}</small></strong><meter min="0" max="${Math.max(c.observed, 1)}" value="${Math.min(c.difficulty, Math.max(c.observed, 1))}" aria-label="${escapeHtml(c.title)}"></meter></button>`).join('')}</div>
      <p>Chọn một kỹ năng để xem học sinh và bài làm. Một em có thể cần luyện nhiều kỹ năng.</p>
    </article></div>
    <section class="overview-trust" aria-labelledby="overview-trust-title"><div class="overview-trust-heading"><h3 id="overview-trust-title">Cách sử dụng kết quả</h3></div><ol class="overview-help-steps"><li><strong>Xem bài làm</strong><span>Mở nhóm để đọc câu trả lời của từng em.</span></li><li><strong>Kiểm tra lại khi cần</strong><span>Giao một câu ngắn để biết em đã hiểu phần nào.</span></li><li><strong>Viết nhận xét</strong><span>Dựa vào bài làm và kết quả kiểm tra lại.</span></li></ol></section>`;
  root.querySelector('#overview-open-priority')?.addEventListener('click', () => openGroup(q));
  root.querySelectorAll('[data-overview-index]').forEach(button => {
    button.addEventListener('click', () => openGroup(concepts[Number(button.dataset.overviewIndex)]));
  });
}
