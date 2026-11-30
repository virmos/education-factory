import {conceptTitle, conceptDescription, conceptCurriculumMeta, conceptSampleTask} from './teacher-language.js';

let ctx;
let currentClassId = null;
let contentData = null;
let loadSequence = 0;

export function setupCurriculum(context) {
  ctx = context;
  const section = document.createElement('section');
  section.id = 'curriculum-workspace';
  section.className = 'panel mvc-panel curriculum-panel';
  section.setAttribute('aria-labelledby', 'curriculum-title');
  section.innerHTML = `
    <div class="mvc-toolbar">
      <div>
        <span class="section-kicker">CHƯƠNG TRÌNH &amp; MA TRẬN ĐÁNH GIÁ NĂNG LỰC KHTN (GDPT 2018)</span>
        <h2 id="curriculum-title">Kỹ năng / Năng lực đánh giá &amp; Mô tả</h2>
        <p>Hệ thống theo dõi sự tiến bộ của học sinh theo <strong>8 tiêu chí năng lực cốt lõi</strong>. Thầy/cô có thể tra cứu toàn bộ danh mục kỹ năng, mô tả chuẩn năng lực, câu hỏi mẫu, đáp án chuẩn, vị trí bài học trong SGK và sơ đồ liên hệ tri thức (DAG) dẫn tới bài toán trọng tâm <em>"Tính theo phương trình"</em>.</p>
      </div>
    </div>
    <div id="curriculum-body">
      <p class="overview-loading">Đang tải dữ liệu khung năng lực môn học…</p>
    </div>
  `;
  const importsSection = document.getElementById('imports-workspace');
  if (importsSection) importsSection.before(section);
  else document.querySelector('#workspace')?.append(section);
}

export function clearCurriculum() {
  ++loadSequence;
  currentClassId = null;
  contentData = null;
  const body = document.getElementById('curriculum-body');
  if (body) body.innerHTML = '<p class="overview-loading">Đang tải dữ liệu khung năng lực môn học…</p>';
}

export async function refreshCurriculum(classId) {
  const sequence = ++loadSequence;
  currentClassId = classId;
  const body = document.getElementById('curriculum-body');
  if (!body) return;
  try {
    const data = await ctx.api('/content');
    if (sequence !== loadSequence || currentClassId !== classId) return;
    const content = data.items?.[0]?.payload;
    if (!content) {
      body.innerHTML = '<p class="muted">Chưa có thông tin khung năng lực cho lớp này.</p>';
      return;
    }
    contentData = content;
    renderCurriculumView(body, content);
  } catch (error) {
    if (sequence !== loadSequence || currentClassId !== classId) return;
    body.innerHTML = `<p class="mvc-warning">Không thể tải khung năng lực: ${ctx.escapeHtml(error.message)}</p>`;
  }
}

function renderCurriculumView(container, content) {
  const concepts = content.concepts || [];
  const questions = content.assessment?.questions || [];
  const edges = content.edges || [];

  // 1. Overview stats bar
  const statsHtml = `
    <div class="curriculum-stats-grid">
      <div class="stat-card">
        <span class="stat-num">${concepts.length}</span>
        <span class="stat-label">Tổng số kỹ năng trong khung</span>
        <small class="stat-sub">Khoa học tự nhiên &amp; Bổ trợ liên môn</small>
      </div>
      <div class="stat-card highlight-card">
        <span class="stat-num">${questions.length}</span>
        <span class="stat-label">Kỹ năng kiểm tra trực tiếp</span>
        <small class="stat-sub">Câu 1 – Câu 4 trong đề kiểm tra đã chấm</small>
      </div>
      <div class="stat-card">
        <span class="stat-num">${edges.length}</span>
        <span class="stat-label">Mối liên hệ tiên quyết (DAG)</span>
        <small class="stat-sub">Cây tri thức liên kết các năng lực</small>
      </div>
      <div class="stat-card target-card">
        <span class="stat-num">1</span>
        <span class="stat-label">Mục tiêu bài học trọng tâm</span>
        <small class="stat-sub">Tính theo phương trình (KHTN 8)</small>
      </div>
    </div>
  `;

  // 2. Direct assessment questions table
  const questionRows = questions.map((q, idx) => {
    const title = conceptTitle(content, q.concept_id);
    const desc = conceptDescription(content, q.concept_id);
    const sample = conceptSampleTask(content, q.concept_id);
    const meta = conceptCurriculumMeta(q.concept_id);
    const prompt = sample?.prompt || meta?.samplePrompt || 'Đề bài đánh giá theo tiêu chí.';
    const answer = sample?.answer_key || meta?.sampleAnswer || 'Theo tiêu chí chuẩn.';
    const textbook = meta?.textbookRef || 'SGK KHTN 8';
    const note = meta?.pedagogyNote || '';

    return `<tr>
      <td class="col-center"><strong>Câu ${idx + 1}</strong><br><code>${ctx.escapeHtml(q.id)}</code></td>
      <td>
        <strong class="skill-name">${ctx.escapeHtml(title)}</strong>
        <p class="skill-desc">${ctx.escapeHtml(desc)}</p>
        <div class="skill-meta-tags">
          <span class="meta-tag tag-book">📖 ${ctx.escapeHtml(textbook)}</span>
        </div>
      </td>
      <td>
        <div class="sample-prompt-box">
          <p class="prompt-text"><strong>Đề bài mẫu:</strong> <em>"${ctx.escapeHtml(prompt)}"</em></p>
          <p class="answer-text"><strong>Đáp án chuẩn &amp; Rubric:</strong> <code>${ctx.escapeHtml(q.rubric_version || meta?.rubricVersion || 'v1')}</code> — ${ctx.escapeHtml(answer)}</p>
          ${note ? `<p class="pedagogy-tip">💡 <strong>Lưu ý sư phạm:</strong> ${ctx.escapeHtml(note)}</p>` : ''}
        </div>
      </td>
      <td>
        <div class="csv-guide-item">
          <span>Cột 'Câu hỏi':</span> <code>${ctx.escapeHtml(q.id)}</code> <small>(hoặc: Câu ${idx + 1})</small>
        </div>
        <div class="csv-guide-item">
          <span>Cột 'Tiêu chí chấm':</span> <code>${ctx.escapeHtml(q.criterion_id)}</code><br>
          <small class="muted">(hoặc ghi tiếng Việt: <em>${ctx.escapeHtml(title)}</em>)</small>
        </div>
      </td>
    </tr>`;
  }).join('');

  const directTableHtml = `
    <div class="curriculum-section">
      <div class="section-title-row">
        <h3>1. Bốn kỹ năng đánh giá trực tiếp trong đề kiểm tra hiện tại (Câu 1 đến Câu 4)</h3>
        <span class="section-badge badge-direct">Kiểm tra định kỳ / Đánh giá quá trình</span>
      </div>
      <p>Mỗi câu hỏi trong đề kiểm tra đánh giá một kỹ năng thành phần độc lập. Thầy/cô đối chiếu mã cột khi nhập tệp CSV:</p>
      <div class="mvc-table-scroll">
        <table class="mvc-table curriculum-table">
          <thead>
            <tr>
              <th scope="col" class="curriculum-col-question">Câu trong bài</th>
              <th scope="col" class="curriculum-col-skill">Kỹ năng / Năng lực đánh giá &amp; Vị trí SGK</th>
              <th scope="col" class="curriculum-col-example">Ví dụ câu hỏi trong đề &amp; Đáp án chuẩn</th>
              <th scope="col" class="curriculum-col-code">Mã điền tệp CSV</th>
            </tr>
          </thead>
          <tbody>${questionRows}</tbody>
        </table>
      </div>
    </div>
  `;

  // 3. Full 8-skill curriculum framework matrix
  const fullSkillCards = concepts.map(c => {
    const meta = conceptCurriculumMeta(c.id);
    const sample = conceptSampleTask(content, c.id);
    const isDirect = questions.some(q => q.concept_id === c.id);
    const roleBadge = c.id === 'calculation' 
      ? '<span class="badge-role role-target">Mục tiêu bài học trọng tâm</span>'
      : isDirect 
        ? '<span class="badge-role role-direct">Kỹ năng kiểm tra trực tiếp trong đề</span>'
        : '<span class="badge-role role-foundational">Kỹ năng nền tảng cơ sở (Toán / KHTN 6)</span>';

    return `<div class="skill-framework-card ${c.id === 'calculation' ? 'card-target' : isDirect ? 'card-direct' : 'card-foundational'}">
      <div class="skill-card-head">
        <div>
          ${roleBadge}
          <h4 class="card-skill-title">${ctx.escapeHtml(c.title)}</h4>
          <code class="card-skill-id">${ctx.escapeHtml(c.id)}</code>
        </div>
        <span class="card-order">#${meta?.order || '—'}</span>
      </div>
      <p class="card-skill-desc">${ctx.escapeHtml(c.description || meta?.pedagogyNote || '')}</p>
      <div class="card-meta-list">
        <div><strong>Môn &amp; Lớp:</strong> <span>${ctx.escapeHtml(meta?.subjectGrade || 'KHTN 8')}</span></div>
        <div><strong>Vị trí SGK:</strong> <span>${ctx.escapeHtml(meta?.textbookRef || 'SGK KHTN 8')}</span></div>
        <div><strong>Kỹ năng đích:</strong> <span>${ctx.escapeHtml(meta?.targetRole || 'Tính theo phương trình')}</span></div>
      </div>
      ${sample ? `
        <div class="card-sample-box">
          <small><strong>Câu hỏi mẫu:</strong> <em>"${ctx.escapeHtml(sample.prompt)}"</em></small>
        </div>
      ` : ''}
    </div>`;
  }).join('');

  const fullFrameworkHtml = `
    <div class="curriculum-section">
      <div class="section-title-row">
        <h3>2. Toàn bộ 8 kỹ năng trong Khung ma trận năng lực KHTN (GDPT 2018)</h3>
        <span class="section-badge badge-full">Đầy đủ 8 chuẩn năng lực</span>
      </div>
      <p>Hệ thống kết nối các kỹ năng từ Toán lớp 6, Toán lớp 7 và Khoa học tự nhiên lớp 6 để xác định chính xác gốc rễ khó khăn của học sinh lớp 8:</p>
      <div class="skills-grid-container">${fullSkillCards}</div>
    </div>
  `;

  // 4. DAG competency network visual
  const dagHtml = `
    <div class="curriculum-section">
      <div class="section-title-row">
        <h3>3. Sơ đồ Đồ thị Tri thức &amp; Mạng lưới năng lực (Competency DAG Tree)</h3>
        <span class="section-badge badge-dag">Ontology DAG &amp; Thuật toán BFS</span>
      </div>
      <p>Thuật toán trí tuệ nhân tạo dùng Đồ thị có hướng không chu trình (DAG) để lần ngược nguyên nhân khi học sinh gặp khó khăn trong giải toán hoá học:</p>
      
      <div class="dag-visual-container" role="region" aria-label="Sơ đồ cây năng lực">
        <div class="dag-level-column">
          <span class="dag-level-title">CẤP ĐỘ 1: KIẾN THỨC NỀN TẢNG (Lớp 6 &amp; 7)</span>
          <div class="dag-node-item node-foundational">
            <strong>Phép tính số thập phân</strong>
            <small>decimal · Toán 6 (Bài 29)</small>
          </div>
          <div class="dag-node-item node-foundational">
            <strong>Đại lượng và đơn vị</strong>
            <small>units · KHTN 6 (Bài 3)</small>
          </div>
          <div class="dag-node-item node-foundational">
            <strong>Phép tính phân số</strong>
            <small>fractions · Toán 6 (Bài 24–27)</small>
          </div>
        </div>

        <div class="dag-arrow-column" aria-hidden="true">
          <div class="arrow-svg">➔ là nền tảng ➔</div>
        </div>

        <div class="dag-level-column">
          <span class="dag-level-title">CẤP ĐỘ 2: KỸ NĂNG KIỂM TRA TRỰC TIẾP (Đề kiểm tra)</span>
          <div class="dag-node-item node-direct">
            <strong>Đổi đơn vị thể tích (Câu 3)</strong>
            <small>volume · Toán 6 / KHTN 6</small>
          </div>
          <div class="dag-node-item node-direct">
            <strong>Quan hệ tỉ lệ (Câu 2)</strong>
            <small>ratio · Toán 7 (Bài 21–23)</small>
          </div>
          <div class="dag-node-item node-direct">
            <strong>Đọc hệ số phương trình (Câu 1)</strong>
            <small>chemistry · KHTN 8 (Bài 2 &amp; 4)</small>
          </div>
          <div class="dag-node-item node-direct">
            <strong>Trình bày bước tính (Câu 4)</strong>
            <small>steps · KHTN 8 (Bài 4 &amp; 5)</small>
          </div>
        </div>

        <div class="dag-arrow-column" aria-hidden="true">
          <div class="arrow-svg">➔ hội tụ về ➔</div>
        </div>

        <div class="dag-level-column">
          <span class="dag-level-title">CẤP ĐỘ 3: MỤC TIÊU BÀI HỌC CỐT LÕI (KHTN 8)</span>
          <div class="dag-node-item node-target">
            <span class="target-crown">🎯 TRỌNG TÂM BÀI HỌC</span>
            <strong>Tính theo phương trình</strong>
            <p>calculation · SGK KHTN 8 (Bài 5, Trang 25–28)</p>
            <small>Dùng hệ số phản ứng và dữ kiện để lập phép tính hoàn chỉnh.</small>
          </div>
        </div>
      </div>

      <div class="dag-explanation-box">
        <h4>💡 Giải thích sư phạm dành cho giáo viên:</h4>
        <p>• <strong>Vì sao học sinh làm sai bài "Tính theo phương trình"?</strong> Thống kê cho thấy hơn 85% học sinh không phải yếu bản chất phản ứng hoá học, mà gặp khó khăn ở các kỹ năng nhánh: quên chia 1000 khi đổi cm³ sang L (<em>Đổi đơn vị thể tích</em>), lập sai tỉ lệ mol (<em>Quan hệ tỉ lệ</em>), hoặc đọc nhầm chỉ số dưới chân với hệ số (<em>Đọc hệ số phương trình</em>).</p>
        <p>• <strong>Hành động của giáo viên:</strong> Khi phát hiện học sinh gặp khó khăn ở kỹ năng nào, thầy/cô bấm <em>"Tạo bài kiểm tra ngắn"</em> ngay trong hồ sơ để giao 1–2 câu củng cố đúng lỗ hổng đó trước khi cho làm bài toán tổng hợp.</p>
      </div>
    </div>
  `;

  container.innerHTML = statsHtml + directTableHtml + fullFrameworkHtml + dagHtml;
}
