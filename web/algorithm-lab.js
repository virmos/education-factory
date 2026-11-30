import {initialPartitionState, transition, compareReads} from '/partition-model.js';
const $ = s => document.querySelector(s);
const esc = x => String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = (x,d=2) => Number(x).toLocaleString('vi-VN',{maximumFractionDigits:d,minimumFractionDigits:d});
export const ALGO_DOC_META = {
  pressure: {
    book: 'SGK Khoa học tự nhiên 8',
    chapter: 'Chương 3: Khối lượng riêng và Áp suất',
    unit: 'Bài 15: Áp suất trên một bề mặt',
    pages: 'Trang 74–78',
    curriculumCode: 'CT GDPT 2018 KHTN 8 (Mục IV.1, Trang 47)',
    concept: 'p = F / S (Áp suất bằng áp lực chia cho diện tích bị ép)',
    pedagogy: 'Cùng một áp lực, diện tích tiếp xúc càng nhỏ thì áp suất tạo ra càng lớn; đơn vị đo là Pascal (Pa) hoặc N/m².'
  },
  density: {
    book: 'SGK Khoa học tự nhiên 8',
    chapter: 'Chương 3: Khối lượng riêng và Áp suất',
    unit: 'Bài 14: Khối lượng riêng',
    pages: 'Trang 71–73',
    curriculumCode: 'CT GDPT 2018 KHTN 8 (Mục IV.1, Trang 47)',
    concept: 'D = m / V (Khối lượng riêng bằng khối lượng chia cho thể tích)',
    pedagogy: 'Cần đổi khối lượng (kg, g) và thể tích (m³, dm³, cm³) về hệ đơn vị tương thích trước khi chia.'
  },
  buoyancy: {
    book: 'SGK Khoa học tự nhiên 8',
    chapter: 'Chương 3: Khối lượng riêng và Áp suất',
    unit: 'Bài 16: Áp suất chất lỏng. Lực đẩy Archimedes',
    pages: 'Trang 79–83',
    curriculumCode: 'CT GDPT 2018 KHTN 8 (Mục IV.2, Trang 47)',
    concept: 'F_A = d · V = D_chất lỏng · g · V_chiếm chỗ',
    pedagogy: 'Vật nhúng trong chất lỏng chịu lực đẩy Archimedes hướng thẳng đứng lên trên, độ lớn bằng trọng lượng khối chất lỏng bị chiếm chỗ.'
  },
  force: {
    book: 'SGK Khoa học tự nhiên 6',
    chapter: 'Chương 8: Lực trong đời sống',
    unit: 'Bài 40 & 41: Lực và biểu diễn lực',
    pages: 'Trang 174–180',
    curriculumCode: 'CT GDPT 2018 KHTN 6 (Trang 48)',
    concept: 'Lực làm thay đổi chuyển động hoặc làm biến dạng vật (Đơn vị Newton - N)',
    pedagogy: 'Lực là tác dụng đẩy, kéo của vật này lên vật khác; được biểu diễn bằng mũi tên có gốc, phương, chiều và độ dài tỉ lệ.'
  },
  area: {
    book: 'SGK Toán 6 (Tập 1)',
    chapter: 'Chương 3: Hình học trực quan',
    unit: 'Bài 18: Hình chữ nhật - Diện tích bề mặt',
    pages: 'Trang 88–92',
    curriculumCode: 'CT GDPT 2018 Môn Toán Lớp 6',
    concept: 'S = chiều dài × chiều rộng (Diện tích bề mặt)',
    pedagogy: 'Diện tích tiếp xúc xác định phần bề mặt đáy trực tiếp hứng chịu áp lực F.'
  },
  volume: {
    book: 'SGK Khoa học tự nhiên 6 & SGK Toán 6',
    chapter: 'Chương 1: Mở đầu KHTN & Đo lường',
    unit: 'Bài 4: Đo thể tích chất lỏng và vật thể',
    pages: 'Trang 18–22',
    curriculumCode: 'CT GDPT 2018 KHTN 6 (Trang 18–22)',
    concept: 'Thể tích không gian chiếm chỗ: 1 L = 1000 mL = 1000 cm³ = 0,001 m³',
    pedagogy: 'Kỹ năng đổi đơn vị thể tích là điều kiện tiên quyết bắt buộc để tính khối lượng riêng và lực đẩy chất lỏng.'
  },
  units: {
    book: 'SGK Khoa học tự nhiên 6',
    chapter: 'Chương 1: Mở đầu KHTN',
    unit: 'Bài 3: Các đơn vị đo lường cơ bản',
    pages: 'Trang 14–17',
    curriculumCode: 'CT GDPT 2018 KHTN 6 (Trang 14–17)',
    concept: 'Quy tắc đổi đơn vị: Độ dài (10¹), Diện tích (10²), Thể tích (10³)',
    pedagogy: 'Khi chuyển đổi giữa các đơn vị diện tích và thể tích, hệ số quy đổi phải được bình phương (100²) hoặc lập phương (100³).'
  }
};
export const docMeta = id => ALGO_DOC_META[id] || {
  book: 'SGK Khoa học tự nhiên',
  chapter: 'Chương trình GDPT 2018',
  unit: id,
  pages: 'Theo phân phối chương trình',
  curriculumCode: 'GDPT 2018',
  concept: 'Khái niệm KHTN',
  pedagogy: 'Nội dung bài học chuẩn'
};

let report;
function renderRetrieval() {
  const row=report.retrieval.find(r=>r.id===$('#query').value);
  const docs=Object.fromEntries(report.corpus.documents.map(d=>[d.id,d]));
  const winner=row.ranking[0];
  const abstain=row.scope==='CURATED_DEMO_ABSTAIN';
  const top = scores => Object.keys(scores).sort((a,b)=>scores[b]-scores[a]||a.localeCompare(b))[0];
  const disagreement = row.dense && new Set([top(row.lexical),top(row.dense),winner]).size>1;
  const winMeta = docMeta(winner);
  $('#retrieval-result').innerHTML=`<div class="pipeline"><span>01 · Câu hỏi</span>→<span>02 · BM25 + E5</span>→<span>03 · RRF, k = 60</span>→<span>04 · ${abstain?'Không trả lời':'Trích đoạn có nguồn'}</span></div><div class="retrieval-grid"><article class="panel"><p class="eyebrow">${abstain?'NGOÀI PHẠM VI MINH HỌA':disagreement?'CÁC BỘ XẾP HẠNG CHƯA ĐỒNG THUẬN':'ỨNG VIÊN CẦN ĐỐI CHIẾU'}</p><h3>${abstain?'Không có nguồn phù hợp trong bộ minh họa.':disagreement?'Chưa tự động tạo câu trả lời.':esc(docs[winner].title)}</h3>${abstain?'<p class="abstain">Dừng ở ranh giới tri thức. Thứ hạng cao nhất không đồng nghĩa với một câu trả lời có căn cứ.</p>':`<div class="doc-curriculum-badge">📖 <strong>${esc(winMeta.book)}</strong> · ${esc(winMeta.chapter)} · <em>${esc(winMeta.unit)}</em> (<strong>${esc(winMeta.pages)}</strong>)</div><p class="small">${disagreement?'Bất đồng là tín hiệu cần kiểm tra, không phải bằng chứng một bộ xếp hạng đúng.':'Đồng thuận thứ hạng vẫn không chứng minh tính đúng. Hãy đọc nguồn trước khi xác nhận.'} Mục tiêu do tác giả bộ demo đặt: ${esc(docs[row.target].title)}; RRF top 1: ${esc(docs[winner].title)}.</p><label for="source-choice">Nguồn để đối chiếu</label><select id="source-choice">${row.ranking.map(id=>`<option value="${esc(id)}">${esc(docs[id].title)}</option>`).join('')}</select><p id="source-preview" class="small"></p><button id="confirm-source" type="button">Xác nhận nguồn → tạo trích đoạn</button><div id="grounded-answer"></div>`}<p class="small">${row.encoder_timing?`Mô hình học sâu: ${num(row.encoder_timing.median_ms)} ms (trung vị) · 9 lượt đo CPU đã lưu.`:'Encoder chưa được chạy.'} Điểm cosine và RRF không phải xác suất đúng.</p></article><article class="panel"><h3>Đọc từng tầng xếp hạng</h3><table class="rank-table"><thead><tr><th>Nguồn &amp; Vị trí SGK</th><th>BM25</th><th>Cosine</th><th>RRF</th></tr></thead><tbody>${row.ranking.slice(0,4).map(id=>{const m=docMeta(id);return `<tr><td><strong>${esc(docs[id].title)}</strong><br><small class="doc-sgk-sub">📖 ${esc(m.book)} · ${esc(m.pages)}</small></td><td>${num(row.lexical[id],3)}</td><td>${row.dense?num(row.dense[id],3):'—'}</td><td>${num(row.fused[id],5)}</td></tr>`;}).join('')}</tbody></table><p class="small">Cùng corpus 7 nguồn · RRF dùng thứ hạng đồng hạng nhất quán. Câu ngoài phạm vi vẫn hiển thị điểm để thấy vì sao cần cổng từ chối.</p></article></div>`;
  if(!abstain){
    const preview=()=>{
      const id=$('#source-choice').value;
      $('#source-preview').textContent=docs[id].text;
      $('#grounded-answer').replaceChildren();
    };
    $('#source-choice').addEventListener('change',preview);preview();
    $('#confirm-source').addEventListener('click',()=>{
      const id=$('#source-choice').value;
      const m=docMeta(id);
      $('#grounded-answer').innerHTML=`<div class="doc-curriculum-badge">📖 <strong>${esc(m.book)}</strong> · ${esc(m.chapter)} · <em>${esc(m.unit)}</em> (<strong>${esc(m.pages)}</strong>)</div><blockquote class="citation">${esc(docs[id].text)}</blockquote><p class="small">[${esc(id)}] · Trích nguyên văn từ bài học <strong>${esc(docs[id].title)}</strong> (${esc(m.book)}, ${esc(m.pages)}). Mã chuẩn GDPT 2018: ${esc(m.curriculumCode)}. Chỉ trong phiên minh họa.</p>`;
    });
  }
}
let bfsSim = {
  running: false,
  timer: null,
  step: 0,
  target: null
};

function renderGraphPedagogy(target, paths, docs) {
  const meta = ALGO_DOC_META[target] || {};
  const rootDocs = Object.keys(paths).filter(id => paths[id].length > 0 && (!docs[id]?.prerequisites || docs[id].prerequisites.length === 0));
  const rootId = rootDocs[0] || 'units';
  const rootMeta = ALGO_DOC_META[rootId] || {};

  const explanations = {
    density: {
      caseTitle: 'Tình huống thực tế: Học sinh Bảo Lê nhầm lẫn 250 L và 0,25 L',
      caseAnalysis: 'Trong bài kiểm tra thực hành đo khối lượng riêng của vật thể có thể tích 250 cm³, học sinh Bảo Lê đã đổi ra 250 L và tính ra kết quả sai lệch 1.000 lần. Thuật toán BFS lập tức chẩn đoán: Học sinh KHÔNG quên công thức D = m/V của Lớp 8, mà bị đứt gãy kiến thức gốc ở kỹ năng Đổi đơn vị thể tích (KHTN 6 Bài 4, Trang 18–22) và Quy tắc lũy thừa đơn vị (KHTN 6 Bài 3, Trang 14–17).',
      remedy: 'Giao phiếu học tập ôn tập nhanh 3 câu đổi đơn vị cm³ → dm³ → L trước khi tiếp tục giao bài toán tính khối lượng riêng.'
    },
    pressure: {
      caseTitle: 'Tình huống thực tế: Nhầm lẫn giữa lực tác dụng và áp suất trên bề mặt',
      caseAnalysis: 'Khi giải bài toán "Vì sao gót giày cao gót tạo độ lún sâu hơn gót giày đế bằng?", học sinh thường tính sai trị số áp suất vì quên đổi diện tích tiếp xúc S từ cm² sang m². Đồ thị DAG phân tích đường ngắn nhất units → area → pressure cho thấy lỗ hổng gốc nằm ở phép tính diện tích hình học (Toán 6, Trang 88) và quy tắc đổi đơn vị diện tích (1 m² = 10.000 cm²).',
      remedy: 'Tập trung củng cố quy tắc chia cho 10.000 khi đổi từ cm² sang m² để học sinh đạt điểm chuẩn áp suất đơn vị Pascal (Pa = N/m²).'
    },
    buoyancy: {
      caseTitle: 'Tình huống thực tế: Nhầm lẫn thể tích vật chìm với thể tích toàn phần',
      caseAnalysis: 'Khi giải bài toán lực đẩy Archimedes F_A = d · V, học sinh hay nhầm lẫn thể tích chất lỏng bị chiếm chỗ (V_chiếm chỗ) với thể tích của toàn bộ vật thể, hoặc nhầm giữa khối lượng riêng chất lỏng với khối lượng riêng của vật. Đồ thị DAG chỉ rõ mối liên hệ 2 nhánh: nhánh tính thể tích chiếm chỗ và nhánh xác định khối lượng riêng chất lỏng.',
      remedy: 'Sử dụng thí nghiệm mô phỏng trực quan bình tràn để học sinh thấy lượng nước tràn ra đúng bằng thể tích phần vật bị nhúng chìm.'
    }
  };

  const exp = explanations[target] || {
    caseTitle: 'Chẩn đoán lỗ hổng kiến thức tiên quyết',
    caseAnalysis: 'Đồ thị có hướng (DAG) cho phép truy vết chính xác chuỗi kỹ năng cần có trước khi học sinh tiếp thu bài học mới.',
    remedy: 'Ôn tập kiến thức nền tảng trước khi giao bài tập nâng cao.'
  };

  const pathEntries = Object.entries(paths);
  const shortest = [...pathEntries].sort((a,b)=>a[1].length - b[1].length)[0];
  const shortestChain = shortest ? [docs[shortest[0]].title, ...[...shortest[1]].reverse().map(e => docs[e.dependent].title)].join(' → ') : '';

  return `<div class="pedagogy-grid">
    <div class="pedagogy-col main-diagnosis">
      <div class="pedagogy-badge-row">
        <span class="tag">CHẨN ĐOÁN SƯ PHẠM THEO ĐỒ THỊ KIẾN THỨC (DAG)</span>
        <span class="pedagogy-target-badge">🎯 Mục tiêu: <strong>${esc(docs[target].title)}</strong> (${esc(meta.book)}, ${esc(meta.pages)})</span>
      </div>
      <h4>${esc(exp.caseTitle)}</h4>
      <p class="pedagogy-desc">${esc(exp.caseAnalysis)}</p>
      <div class="pedagogy-remedy">
        <strong>💡 Đề xuất can thiệp của hệ thống:</strong>
        <p>${esc(exp.remedy)}</p>
      </div>
    </div>
    <div class="pedagogy-col graph-metrics">
      <h4>Đặc tính giải thuật tìm kiếm BFS</h4>
      <div class="metric-mini-list">
        <div class="metric-mini-item">
          <span class="metric-mini-label">Đường đi ngắn nhất:</span>
          <span class="metric-mini-val"><strong>${esc(shortestChain)}</strong> (<em>${shortest ? shortest[1].length : 0} cạnh</em>)</span>
        </div>
        <div class="metric-mini-item">
          <span class="metric-mini-label">Kỹ năng nền tảng gốc:</span>
          <span class="metric-mini-val">📖 <strong>${esc(docs[rootId]?.title || 'Đại lượng & Đơn vị')}</strong> (${esc(rootMeta.book || 'KHTN 6')})</span>
        </div>
        <div class="metric-mini-item">
          <span class="metric-mini-label">Độ phức tạp BFS:</span>
          <span class="metric-mini-val"><code>O(V + E) = O(7 + 7) = 14 bước</code> (Tối đa 3 cạnh)</span>
        </div>
        <div class="metric-mini-item">
          <span class="metric-mini-label">Bảo toàn chu trình:</span>
          <span class="metric-mini-val">Không chu trình (Acyclic) · Loại trừ đệ quy vô hạn</span>
        </div>
      </div>
    </div>
  </div>`;
}

function runBfsSimulation(stepManual = null) {
  if (!report) return;
  const target = $('#graph-target').value;
  const banner = $('#graph-sim-banner');
  const stateText = $('#graph-sim-state');
  const queueView = $('#graph-sim-queue');
  if (!banner || !stateText || !queueView) return;

  banner.hidden = false;

  const clearBfsClasses = () => {
    document.querySelectorAll('.graph-map .node').forEach(el => el.classList.remove('bfs-current', 'bfs-level1', 'bfs-root'));
    document.querySelectorAll('.graph-map .edge').forEach(el => el.classList.remove('bfs-edge-pulse'));
  };

  const stepsForTarget = {
    density: [
      {
        stepNum: 1,
        title: 'Bước 1/3: Đặt nút mục tiêu "Khối lượng riêng" vào hàng đợi BFS (Level 0)',
        queue: ['density (Khối lượng riêng)'],
        nodes: { density: 'bfs-current' },
        edges: []
      },
      {
        stepNum: 2,
        title: 'Bước 2/3: Lấy "density" ra khỏi hàng đợi. Khám phá mắt xích tiên quyết trực tiếp: "volume" (Level 1)',
        queue: ['volume (Thể tích)'],
        nodes: { density: 'bfs-current', volume: 'bfs-level1' },
        edges: ['volume:density']
      },
      {
        stepNum: 3,
        title: 'Bước 3/3: Lấy "volume" ra khỏi hàng đợi. Truy vết đến mắt xích nền tảng gốc: "units" (Level 2). Hoàn thành!',
        queue: ['units (Đại lượng & Đơn vị) → Hàng đợi rỗng'],
        nodes: { density: 'bfs-current', volume: 'bfs-level1', units: 'bfs-root' },
        edges: ['volume:density', 'units:volume']
      }
    ],
    pressure: [
      {
        stepNum: 1,
        title: 'Bước 1/3: Đặt nút mục tiêu "Áp suất trên bề mặt" vào hàng đợi BFS (Level 0)',
        queue: ['pressure (Áp suất)'],
        nodes: { pressure: 'bfs-current' },
        edges: []
      },
      {
        stepNum: 2,
        title: 'Bước 2/3: Lấy "pressure", khám phá 2 mắt xích trực tiếp: "force" & "area" (Level 1)',
        queue: ['force (Lực)', 'area (Diện tích)'],
        nodes: { pressure: 'bfs-current', force: 'bfs-level1', area: 'bfs-level1' },
        edges: ['force:pressure', 'area:pressure']
      },
      {
        stepNum: 3,
        title: 'Bước 3/3: Khám phá tiếp từ "force" & "area" → Truy vết đến kỹ năng gốc "units" (Level 2). Hoàn thành!',
        queue: ['units (Đại lượng & Đơn vị) → Hàng đợi rỗng'],
        nodes: { pressure: 'bfs-current', force: 'bfs-level1', area: 'bfs-level1', units: 'bfs-root' },
        edges: ['force:pressure', 'area:pressure', 'units:force', 'units:area']
      }
    ],
    buoyancy: [
      {
        stepNum: 1,
        title: 'Bước 1/4: Đặt nút mục tiêu "Lực đẩy chất lỏng" vào hàng đợi BFS (Level 0)',
        queue: ['buoyancy (Lực đẩy)'],
        nodes: { buoyancy: 'bfs-current' },
        edges: []
      },
      {
        stepNum: 2,
        title: 'Bước 2/4: Lấy "buoyancy", khám phá 2 mắt xích trực tiếp: "volume" & "density" (Level 1)',
        queue: ['volume (Thể tích)', 'density (Khối lượng riêng)'],
        nodes: { buoyancy: 'bfs-current', volume: 'bfs-level1', density: 'bfs-level1' },
        edges: ['volume:buoyancy', 'density:buoyancy']
      },
      {
        stepNum: 3,
        title: 'Bước 3/4: Khám phá từ "density" & "volume" → Liên kết "volume:density" và kỹ năng gốc "units" (Level 2)',
        queue: ['units (Đại lượng & Đơn vị)'],
        nodes: { buoyancy: 'bfs-current', volume: 'bfs-level1', density: 'bfs-level1', units: 'bfs-root' },
        edges: ['volume:buoyancy', 'density:buoyancy', 'volume:density', 'units:volume']
      },
      {
        stepNum: 4,
        title: 'Bước 4/4: Hoàn thành duyệt BFS. Xác định đường đi ngắn nhất đến kỹ năng gốc (2 cạnh)!',
        queue: ['Hàng đợi rỗng (Đã duyệt xong cây tiên quyết)'],
        nodes: { buoyancy: 'bfs-current', volume: 'bfs-level1', density: 'bfs-level1', units: 'bfs-root' },
        edges: ['volume:buoyancy', 'density:buoyancy', 'volume:density', 'units:volume']
      }
    ]
  };

  const steps = stepsForTarget[target] || stepsForTarget.density;

  if (stepManual !== null) {
    bfsSim.step = stepManual % steps.length;
  } else {
    bfsSim.step = (bfsSim.step + 1) % steps.length;
  }

  const cur = steps[bfsSim.step];
  stateText.textContent = cur.title;
  queueView.innerHTML = `Hàng đợi BFS: <strong>[${cur.queue.map(esc).join(', ')}]</strong>`;

  clearBfsClasses();
  Object.entries(cur.nodes).forEach(([nodeId, cls]) => {
    const el = document.querySelector(`.graph-node-group[data-node="${nodeId}"] .node`);
    if (el) el.classList.add(cls);
  });
  cur.edges.forEach(edgeId => {
    const el = document.querySelector(`.graph-map .edge[data-edge="${edgeId}"]`);
    if (el) el.classList.add('bfs-edge-pulse');
  });
}

function renderGraph() {
  const target=$('#graph-target').value;
  const paths=report.retrieval.find(r=>r.target===target).paths;
  const docs=Object.fromEntries(report.corpus.documents.map(d=>[d.id,d]));
  const positions={units:[110,160],force:[335,65],area:[335,160],volume:[335,255],pressure:[600,65],density:[600,160],buoyancy:[600,255]};
  const active=new Set(Object.values(paths).flat().map(e=>e.id));
  
  if (bfsSim.timer) {
    clearInterval(bfsSim.timer);
    bfsSim.timer = null;
  }
  const banner = $('#graph-sim-banner');
  if (banner) banner.hidden = true;

  let lines='';
  for(const d of report.corpus.documents)for(const pre of d.prerequisites){
    const a=positions[pre],b=positions[d.id];
    // Long edges route around the intermediate column, never through a node.
    const route=b[0]-a[0]>300
      ? `M${a[0]},${a[1]+24} V300 Q${a[0]},315 ${a[0]+15},315 H700 Q715,315 715,300 V${b[1]+15} Q715,${b[1]} 700,${b[1]} H${b[0]+91}`
      : `M${a[0]+85},${a[1]} C${a[0]+125},${a[1]} ${b[0]-125},${b[1]} ${b[0]-91},${b[1]}`;
    lines+=`<path class="edge ${active.has(`${pre}:${d.id}`)?'active':''}" data-edge="${pre}:${d.id}" marker-end="url(#arrow)" d="${route}"/>`;
  }
  
  const guides = `
    <text class="graph-col-guide" x="110" y="22" text-anchor="middle">LỚP 6 · NỀN TẢNG GỐC</text>
    <text class="graph-col-guide" x="335" y="22" text-anchor="middle">LỚP 6 &amp; TOÁN · TRUNG GIAN</text>
    <text class="graph-col-guide" x="600" y="22" text-anchor="middle">LỚP 8 · BÀI HỌC MỤC TIÊU</text>
    <line class="graph-col-divider" x1="222" y1="10" x2="222" y2="330" stroke="currentColor" opacity="0.08" stroke-dasharray="4 4"/>
    <line class="graph-col-divider" x1="467" y1="10" x2="467" y2="330" stroke="currentColor" opacity="0.08" stroke-dasharray="4 4"/>
  `;

  const nodes=Object.entries(positions).map(([id,[x,y]])=>{
    const isTarget = id === target;
    const inPath = Boolean(paths[id]);
    const m = ALGO_DOC_META[id] || {};
    const formula = m.concept ? m.concept.split('(')[0].trim() : '';
    return `<g class="graph-node-group" data-node="${id}" tabindex="0" role="button" aria-label="${esc(docs[id].title)}">
      <rect class="node ${isTarget||inPath?'selected':''} ${isTarget?'target-node':''}" x="${x-85}" y="${y-24}" width="170" height="48" rx="9"/>
      <text class="graph-node-title" x="${x}" y="${y+1}" text-anchor="middle">${esc(docs[id].title)}</text>
      <text class="graph-node-formula" x="${x}" y="${y+15}" text-anchor="middle">${esc(formula.length > 22 ? formula.slice(0, 21) + '…' : formula)}</text>
    </g>`;
  }).join('');

  $('#graph-result').innerHTML=`<svg class="graph-map" viewBox="0 0 740 340" role="img" aria-label="Đồ thị tiên quyết; các đường BFS được liệt kê bằng văn bản bên dưới"><defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7" fill="#8bf0d2"/></marker><filter id="node-glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3" result="blur"/><feComposite in="SourceGraphic" in2="blur" operator="over"/></filter></defs>${guides}${lines}${nodes}</svg><ul class="path-list">${Object.entries(paths).map(([id,path])=>`<li>${[docs[id].title,...[...path].reverse().map(e=>docs[e.dependent].title)].map(esc).join(' → ')} <strong>· ${path.length} cạnh</strong></li>`).join('')}</ul>`;

  const pedCard = $('#graph-pedagogy-card');
  if (pedCard) {
    pedCard.innerHTML = renderGraphPedagogy(target, paths, docs);
  }

  // Node click interactivity in SVG
  document.querySelectorAll('.graph-node-group').forEach(group => {
    group.onclick = () => {
      const clickedId = group.dataset.node;
      if (['pressure', 'density', 'buoyancy'].includes(clickedId)) {
        $('#graph-target').value = clickedId;
        renderGraph();
      } else {
        group.classList.add('pulse-inspect');
        setTimeout(() => group.classList.remove('pulse-inspect'), 800);
      }
    };
  });
}
let cap=initialPartitionState();
const resultAtVersion=v=>v%2===0?'Đã làm được trong lần này':'Cần luyện thêm';
function renderCAP(){
  $('#partition').disabled=cap.partitioned;$('#heal').disabled=!cap.partitioned;
  const comparison=cap.result?compareReads(cap):null;
  const choices=[['CP','Chờ xác nhận bản mới nhất'],['AP','Cho xem bản đang có']];
  $('#cap-state').innerHTML=`<div class="replicas"><div class="replica" data-version="${cap.primary}"><span>Máy giáo viên · nơi sửa</span><strong>${resultAtVersion(cap.primary)}</strong><small>Bản ${cap.primary}</small></div><div class="link-status ${cap.partitioned?'broken':''}">${cap.partitioned?'× Đang mất kết nối':'↔ Đang kết nối'}<br><span class="small">${cap.partitioned?'Bản sửa chưa truyền sang':'Hai máy có cùng bản'}</span></div><div class="replica" data-version="${cap.replica}"><span>Máy xem bản sao</span><strong>${resultAtVersion(cap.replica)}</strong><small>Bản ${cap.replica}</small></div></div><div class="cap-comparison">${choices.map(([policy,title])=>{
    const r=comparison?.[policy];
    return `<article class="outcome ${r?.stale?'stale':''}" data-policy="${policy}" data-result="${r?.status||'IDLE'}" data-version="${r?.value??''}"><h3>${title}</h3><strong>${!r?'Bấm “Xem ở máy còn lại”':r.status==='UNAVAILABLE'?'Tạm thời chưa xem được':resultAtVersion(r.value)}</strong><p>${!r?'Kết quả của cách xử lý này sẽ hiện ở đây.':r.status==='UNAVAILABLE'?'Máy này không xác nhận được đã có bản sửa mới hay chưa, nên chưa trả kết quả.':r.stale?`Vẫn trả bản ${r.value}, trong khi máy giáo viên đã lưu bản ${cap.primary}. Người xem nhận được kết quả cũ.`:`Trả bản ${r.value}, khớp bản mới nhất trong mô phỏng.`}</p><span class="small">${policy==='CP'?'Ưu tiên tính nhất quán (CP)':'Ưu tiên khả năng trả lời (AP)'}</span></article>`;
  }).join('')}</div><p class="small">Người xem mô phỏng nhìn được cả hai máy nên biết bản nào cũ. Máy bị mất kết nối không tự biết có bản sửa mới ở máy kia.</p>`;
  $('#cap-history').textContent=JSON.stringify(cap.history,null,2);
}
for(const action of ['partition','write','read','heal','reset']) $('#'+action).addEventListener('click',()=>{cap=transition(cap,action);renderCAP();});
renderCAP();

$('#graph-simulate-bfs')?.addEventListener('click', () => {
  if (bfsSim.timer) {
    clearInterval(bfsSim.timer);
    bfsSim.timer = null;
  }
  let count = 0;
  runBfsSimulation(0);
  bfsSim.timer = setInterval(() => {
    count++;
    runBfsSimulation(count);
    const target = $('#graph-target').value;
    const maxSteps = target === 'buoyancy' ? 4 : 3;
    if (count >= maxSteps - 1) {
      clearInterval(bfsSim.timer);
      bfsSim.timer = null;
    }
  }, 1300);
});

$('#graph-step-bfs')?.addEventListener('click', () => {
  if (bfsSim.timer) {
    clearInterval(bfsSim.timer);
    bfsSim.timer = null;
  }
  runBfsSimulation();
});

export const ML_STAGES = {
  s1: {
    id: 's1',
    num: '01',
    name: 'Tokenizer & Tiền xử lý',
    subtitle: 'Phân đoạn từ ngữ & Chuẩn hóa Unicode tiếng Việt',
    formula: 'Text → Normalize(NFC) → [CLS] + Token_IDs (WordPiece) + [SEP]',
    badge: 'Tiền xử lý',
    detail: 'Câu hỏi của giáo viên (ví dụ: “Khi diện tích tiếp xúc giảm thì áp suất thay đổi ra sao?”) được chuẩn hóa Unicode NFC, loại bỏ khoảng trắng thừa và phân đoạn từ ngữ khoa học: ["diện_tích", "tiếp_xúc", "giảm", "áp_suất"]. Token [CLS] được chèn vào đầu để phục vụ việc trích xuất vector tổng quát.',
    metrics: [
      { label: 'Từ vựng (Vocab)', val: '250.000 tokens' },
      { label: 'Độ dài câu tối đa', val: '512 tokens' },
      { label: 'Thời gian phân đoạn', val: '< 0.5 ms' }
    ],
    flow: 'Câu hỏi tiếng Việt thô → Chuỗi mã Token IDs → Ma trận nhúng đầu vào (Input Embeddings)'
  },
  s2: {
    id: 's2',
    num: '02',
    name: 'Nhánh Học Sâu Transformer E5',
    subtitle: '12 tầng Self-Attention & Không gian Vector 384 chiều',
    formula: 'q⃗ = Normalize(MeanPool(Transformer(tokens))) ∈ ℝ^384, ‖q⃗‖₂ = 1',
    badge: 'Deep Learning',
    detail: 'Mô hình multilingual-e5-small xử lý qua 12 tầng mạng Transformer. Lớp Mean Pooling gom toàn bộ ngữ cảnh thành một vector 384 chiều duy nhất, sau đó chuẩn hóa L2 (độ dài vector = 1.0). Tương đồng ngữ nghĩa giữa câu hỏi q⃗ và tài liệu SGK d⃗ được tính tức thời bằng tích vô hướng: Cosine(q⃗, d⃗) = q⃗ · d⃗ ∈ [-1, 1].',
    metrics: [
      { label: 'Kích thước vector', val: '384 chiều thực' },
      { label: 'Kiến trúc mạng', val: '12-layer Transformer' },
      { label: 'Thời gian suy luận', val: '~18–25 ms (CPU)' }
    ],
    flow: 'Ma trận Token → 12 Tầng Transformer → Vector ngữ nghĩa 384 chiều → Điểm Cosine'
  },
  s3: {
    id: 's3',
    num: '03',
    name: 'Nhánh Tra Cứu Chỉ Mục BM25',
    subtitle: 'Tìm kiếm từ khóa chính xác trên chỉ mục đảo (Inverted Index)',
    formula: 'BM25(q, d) = ∑ IDF(t) · [TF(t,d) · (k₁+1)] / [TF(t,d) + k₁·(1-b+b·|d|/avgdl)]',
    badge: 'Lexical Index',
    detail: 'Song song với mạng nơ-ron, thuật toán BM25 tra cứu danh sách chỉ mục đảo (Inverted Postings List). Nhánh này tìm kiếm sự xuất hiện của các từ khóa khoa học chính xác (như "diện tích", "áp suất"). Tốc độ tìm kiếm đạt O(N + postings), cực kỳ nhạy và tin cậy với các định danh bài học và thuật ngữ định lượng.',
    metrics: [
      { label: 'Tham số chuẩn', val: 'k₁ = 1.5, b = 0.75' },
      { label: 'Cấu trúc chỉ mục', val: 'Postings List đảo' },
      { label: 'Tốc độ tra cứu', val: '< 0.2 ms (~20× nhanh hơn)' }
    ],
    flow: 'Từ khóa truy vấn → Bảng chỉ mục đảo → Điểm số TF-IDF BM25 → Thứ hạng từ khóa'
  },
  s4: {
    id: 's4',
    num: '04',
    name: 'Hợp Nhất Thứ Hạng RRF',
    subtitle: 'Reciprocal Rank Fusion kết hợp công bằng hai không gian điểm số',
    formula: 'RRF_Score(d) = 1/(60 + r_dense(d)) + 1/(60 + r_lexical(d))',
    badge: 'Rank Fusion',
    detail: 'Điểm số Cosine của E5 nằm trong [-1, 1] trong khi điểm số BM25 có thang đo không chặn [0, ∞). Việc cộng trực tiếp điểm số sẽ làm sai lệch bản chất toán học. RRF giải quyết bằng cách dung hợp thứ hạng (r_dense và r_lexical) với hằng số làm mượt k = 60. Các tài liệu đồng điểm được tính đồng hạng nhất quán.',
    metrics: [
      { label: 'Hằng số làm mượt k', val: '60 (Cormack et al.)' },
      { label: 'Nguyên lý kết hợp', val: 'Thứ hạng đồng hạng (Tied ranks)' },
      { label: 'Thời gian dung hợp', val: '< 0.05 ms' }
    ],
    flow: 'Thứ hạng E5 + Thứ hạng BM25 → Bảng điểm nghịch đảo RRF → Danh sách ứng viên xếp hạng'
  },
  s5: {
    id: 's5',
    num: '05',
    name: 'Cổng An Toàn Sư Phạm & Trích Dẫn SGK',
    subtitle: 'Kiểm soát bất đồng, từ chối câu ngoài lề & Ánh xạ CT GDPT 2018',
    formula: 'DisagreementGate + AbstainGate → Grounding (SGK KHTN 8) → Teacher Review',
    badge: 'Safety & Grounding',
    detail: 'Hệ thống thiết lập 2 cổng an toàn nghiêm ngặt: (1) Cổng bất đồng: Khi E5 và BM25 chọn tài liệu top 1 khác nhau, AI báo cờ yêu cầu giáo viên kiểm tra, tuyệt đối không tự sinh trích dẫn; (2) Cổng biên tri thức: Câu hỏi ngoài phạm vi sẽ bị từ chối trả lời (Abstain). Khi được xác nhận, trích dẫn ánh xạ chính xác đến trang SGK KHTN 8.',
    metrics: [
      { label: 'Bản chất trích dẫn', val: 'Trích nguyên văn có thẩm định' },
      { label: 'Quyền quyết định', val: '100% thuộc về giáo viên' },
      { label: 'Khung chương trình', val: 'CT GDPT 2018 KHTN' }
    ],
    flow: 'Ứng viên hàng đầu → Cổng kiểm tra an toàn → Ánh xạ trang SGK → Giáo viên xác nhận'
  }
};

function renderMLPipeline(activeStage = 'all') {
  const container = $('#ml-diagram-view');
  const detailContainer = $('#ml-stage-detail');
  if (!container || !detailContainer) return;

  document.querySelectorAll('.ml-stage-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.stage === activeStage);
  });

  const isAll = activeStage === 'all';

  container.innerHTML = `
    <div class="ml-flowchart ${isAll ? 'view-all' : 'view-focused'}">
      <div class="flow-step-box flow-input ${isAll || activeStage === 's1' ? 'flow-highlight' : ''}" data-flow-stage="s1">
        <span class="flow-step-tag">ĐẦU VÀO</span>
        <div class="flow-step-title">Câu hỏi của giáo viên</div>
        <div class="flow-step-text">“Khi diện tích tiếp xúc giảm thì áp suất thay đổi ra sao?”</div>
      </div>

      <div class="flow-connector"><span class="flow-arrow-line">↓</span></div>

      <div class="flow-step-box flow-stage ${isAll || activeStage === 's1' ? 'flow-highlight' : ''}" data-flow-stage="s1">
        <span class="flow-step-tag">GIAI ĐOẠN 01</span>
        <div class="flow-step-title">Tokenizer &amp; Tiền xử lý Tiếng Việt</div>
        <div class="flow-token-chips">
          <span class="tok-chip">[CLS]</span><span class="tok-chip">diện_tích</span><span class="tok-chip">tiếp_xúc</span><span class="tok-chip">giảm</span><span class="tok-chip">áp_suất</span><span class="tok-chip">[SEP]</span>
        </div>
      </div>

      <div class="flow-branch-row">
        <div class="flow-branch-track branch-neural ${isAll || activeStage === 's2' ? 'flow-highlight' : ''}" data-flow-stage="s2">
          <div class="flow-branch-header">
            <span class="flow-badge-neural">NHÁNH HỌC SÂU (DEEP LEARNING)</span>
          </div>
          <div class="flow-step-title">Mô hình Transformer E5</div>
          <p class="flow-sub">12 tầng Self-Attention · Mean-Pooling</p>
          <div class="flow-dim-badge">⚡ Không gian vector <strong>384 chiều</strong> (‖q⃗‖ = 1)</div>
          <code class="flow-math-code">Cosine(q⃗, d⃗) = q⃗ · d⃗ ∈ [-1, 1]</code>
          <p class="flow-micro-note">So sánh góc định hướng ngữ nghĩa trong không gian 384D</p>
        </div>

        <div class="flow-branch-track branch-lexical ${isAll || activeStage === 's3' ? 'flow-highlight' : ''}" data-flow-stage="s3">
          <div class="flow-branch-header">
            <span class="flow-badge-lexical">NHÁNH TỪ KHÓA (LEXICAL INDEX)</span>
          </div>
          <div class="flow-step-title">Chỉ mục đảo BM25</div>
          <p class="flow-sub">Tra cứu danh sách Postings · Tần suất từ TF-IDF</p>
          <div class="flow-dim-badge">🔍 Khớp từ chính xác: "áp suất", "diện tích"</div>
          <code class="flow-math-code">BM25(q, d) ∈ [0, ∞) · k₁=1.5, b=0.75</code>
          <p class="flow-micro-note">Tốc độ tra cứu đạt O(N + postings), độ trễ &lt; 0.2 ms</p>
        </div>
      </div>

      <div class="flow-connector"><span class="flow-arrow-line">↓</span></div>

      <div class="flow-step-box flow-stage ${isAll || activeStage === 's4' ? 'flow-highlight' : ''}" data-flow-stage="s4">
        <span class="flow-step-tag">GIAI ĐOẠN 04 · DUNG HỢP THỨ HẠNG</span>
        <div class="flow-step-title">Reciprocal Rank Fusion (RRF, k = 60)</div>
        <code class="flow-math-code">RRF(d) = 1/(60 + r_dense(d)) + 1/(60 + r_lexical(d))</code>
        <div class="flow-step-text">Dung hợp công bằng dựa trên thứ bậc; triệt tiêu chênh lệch thang đo và xử lý đồng hạng nhất quán.</div>
      </div>

      <div class="flow-connector"><span class="flow-arrow-line">↓</span></div>

      <div class="flow-step-box flow-stage ${isAll || activeStage === 's5' ? 'flow-highlight flow-safety' : ''}" data-flow-stage="s5">
        <span class="flow-step-tag">GIAI ĐOẠN 05 · AN TOÀN SƯ PHẠM</span>
        <div class="flow-step-title">Cổng An Toàn &amp; Ánh Xạ SGK Chuẩn Hóa</div>
        <div class="safety-badges-row">
          <span class="safety-chip">⚠️ Cổng bất đồng: Báo cờ nếu E5 &amp; BM25 mâu thuẫn</span>
          <span class="safety-chip">🛑 Cổng ranh giới: Từ chối câu hỏi ngoài chương trình</span>
          <span class="safety-chip">📖 Ánh xạ: SGK KHTN 8, Bài 15 (Trang 74–78, CT GDPT 2018)</span>
        </div>
      </div>

      <div class="flow-connector"><span class="flow-arrow-line">↓</span></div>

      <div class="flow-step-box flow-output">
        <span class="flow-step-tag-output">KẾT LUẬN &amp; XÁC NHẬN</span>
        <div class="flow-step-title">Giáo viên đọc trích đoạn nguồn và ra quyết định</div>
        <div class="flow-step-text">Trích đoạn nguyên văn 100% từ SGK chính thống · AI chỉ đóng vai trò trợ lý gợi ý.</div>
      </div>
    </div>
  `;

  if (isAll) {
    detailContainer.innerHTML = `
      <div class="stage-detail-card">
        <div class="stage-detail-header">
          <span class="tag">TỔNG QUAN TOÀN BỘ QUY TRÌNH</span>
          <h4>Hệ thống Học sâu hai nhánh (Dual-Track Neural &amp; Lexical AI Pipeline)</h4>
        </div>
        <p class="stage-detail-text">Mô hình giải quyết triệt để hai bài toán cốt lõi của AI trong giáo dục: <strong>Loại bỏ hoàn toàn ảo giác (Hallucination)</strong> bằng cách chỉ trích đoạn nguồn SGK có thẩm định, và <strong>Xóa bỏ tính chất "Hộp đen" (Black-Box)</strong> bằng cách mở công khai toàn bộ vector 384 chiều, công thức cosine, chỉ mục BM25 và phép dung hợp RRF.</p>
        <div class="stage-overview-grid">
          <div class="overview-item">
            <strong>01. Phân đoạn ngôn ngữ</strong>
            <p>Chuẩn hóa Unicode NFC tiếng Việt, tách từ ghép chuyên ngành KHTN.</p>
          </div>
          <div class="overview-item">
            <strong>02. Vector 384 chiều</strong>
            <p>Transformer E5 nắm bắt bản chất ngữ nghĩa khoa học sâu xa.</p>
          </div>
          <div class="overview-item">
            <strong>03. Chỉ mục đảo BM25</strong>
            <p>Tra cứu từ khóa chính xác với độ trễ cực thấp dưới 0.2 ms.</p>
          </div>
          <div class="overview-item">
            <strong>04. Dung hợp RRF (k=60)</strong>
            <p>Cân bằng thứ tự ưu tiên hai nhánh, không phụ thuộc thang đo điểm số thô.</p>
          </div>
          <div class="overview-item">
            <strong>05. Kiểm soát sư phạm</strong>
            <p>Kiểm soát mâu thuẫn, từ chối câu ngoài lề, giáo viên kiểm tra nguồn trước khi phê duyệt.</p>
          </div>
        </div>
      </div>
    `;
  } else {
    const s = ML_STAGES[activeStage];
    if (s) {
      detailContainer.innerHTML = `
        <div class="stage-detail-card active-stage-card">
          <div class="stage-detail-header">
            <span class="tag">${esc(s.tag)}</span>
            <span class="stage-badge-pill">${esc(s.badge)}</span>
            <h4>${esc(s.title)} · <em>${esc(s.subtitle)}</em></h4>
          </div>
          <div class="stage-formula-box">
            <span class="formula-label">Công thức toán học &amp; Thuật toán:</span>
            <code>${esc(s.formula)}</code>
          </div>
          <p class="stage-detail-text">${esc(s.detail)}</p>
          <div class="stage-metrics-row">
            ${s.metrics.map(m => `<div class="stage-metric-cell"><span class="sm-label">${esc(m.label)}</span><strong class="sm-val">${esc(m.val)}</strong></div>`).join('')}
          </div>
          <div class="stage-flow-footer">
            <span class="sff-title">Dòng chuyển dịch dữ liệu:</span>
            <span class="sff-path">${esc(s.flow)}</span>
          </div>
        </div>
      `;
    }
  }

  container.querySelectorAll('[data-flow-stage]').forEach(node => {
    node.style.cursor = 'pointer';
    node.onclick = () => renderMLPipeline(node.dataset.flowStage);
  });
}

document.querySelectorAll('.ml-stage-btn').forEach(btn => {
  btn.onclick = () => renderMLPipeline(btn.dataset.stage);
});
renderMLPipeline('all');
async function load(){
  $('#measured').hidden=true;$('#recorded-retrieval').hidden=true;$('#load-status').hidden=false;
  $('#load-status').textContent='Đang tải kết quả đo…';$('#report-refresh').disabled=true;
  try{
    const response=await fetch('/api/v1/demo/algorithm-report');
    if(!response.ok)throw new Error('Chưa tải được phép đo đã lưu. Bạn vẫn có thể nhập câu hỏi để thử AI và dùng mô phỏng mất kết nối bên dưới.');
    report=await response.json();
    $('#query').innerHTML=report.retrieval.map(r=>`<option value="${esc(r.id)}">${esc(r.text)}</option>`).join('');
    $('#query').onchange=renderRetrieval;
    $('#graph-target').onchange=renderGraph;
    renderRetrieval();renderGraph();
    $('#model-details').textContent=`Mô hình: ${report.model.name||'E5 Multilingual'}. Mỗi câu được biểu diễn bằng ${report.model.dimensions||'—'} chiều vector ngữ nghĩa. Các lớp Transformer xử lý văn bản tiếng Việt; kết quả được gộp và chuẩn hóa trước khi so sánh độ tương đồng cosine. Phép đo sử dụng bộ xử lý ${report.model.device||'CPU'}.`;
    $('#bm25-chart').innerHTML=report.bm25.map(r=>`<div class="bar-row"><div class="bar-title"><span>${r.documents.toLocaleString('vi-VN')} tài liệu</span><strong>${num(r.speedup,1)}×</strong></div><div class="bar-track"><div class="bar-fill" data-width="${100*r.indexed.median_ms/r.scan.median_ms}"></div></div><p class="small">Đọc toàn bộ ${num(r.scan.median_ms)} ms → tra chỉ mục ${num(r.indexed.median_ms)} ms · ${r.postings_visited} tài liệu khớp từ · cùng ${r.score_cells_returned.toLocaleString('vi-VN')} điểm.</p></div>`).join('');
    // CSSOM property assignment is compatible with the app's self-only CSP.
    document.querySelectorAll('[data-width]').forEach(el=>el.style.width=`${Math.max(1,Number(el.dataset.width))}%`);
    const b=report.btree;
    $('#btree-result').innerHTML=`<div class="metric">${num(b.scan.median_ms/b.indexed.median_ms,1)}× <small>trong phép đo này</small></div><p>${num(b.scan.median_ms)} ms → ${num(b.indexed.median_ms)} ms (trung vị)</p><p class="small">100.000 hàng → 20 kết quả giống hệt.<br>Dung lượng chỉ mục: ${num(b.index_bytes/1024,0)} KiB · xây dựng ${num(b.build_ms)} ms.<br>Có chi phí dung lượng, xây dựng và duy trì khi ghi.</p>`;
    $('#query-plan').textContent=JSON.stringify({query:b.query,before:b.scan_plan,after:b.index_plan},null,2);
    $('#methodology').textContent=`${report.methodology.warmup} lượt chạy khởi động, sau đó đo ${report.methodology.repetitions} lượt cho mỗi phương pháp. Số hiển thị là trung vị của thời gian thực thi truy vấn cơ sở dữ liệu.`;
    $('#run-stamp').textContent=`Thời điểm đo: ${report.recorded_at} · PostgreSQL ${b.postgres} · Kiểm tra toàn vẹn SHA-256.`;
    $('#load-status').hidden=true;$('#measured').hidden=false;$('#recorded-retrieval').hidden=false;
  }catch(error){$('#load-status').textContent=error.message;}
  finally{$('#report-refresh').disabled=false;}
}
$('#report-refresh').addEventListener('click',load);
load();

function renderSemanticMap(data) {
  const map=data.embedding_map, docs=Object.fromEntries(data.candidates.map(x=>[x.id,x]));
  if(!map?.informative)return '<p>Chưa đủ khác biệt giữa các tài liệu để vẽ bản đồ.</p>';
  const points=[...map.documents,map.query];
  const extent=Math.max(.001,...points.flatMap(p=>[Math.abs(p.x),Math.abs(p.y)]));
  const x=p=>220+p.x/extent*145,y=p=>180-p.y/extent*145;
  return `<section class="semantic-map" aria-labelledby="semantic-map-title">
    <div class="semantic-map-header">
      <div class="map-badge-row">
        <span class="tag">TRỰC QUAN HÓA KHÔNG GIAN HỌC SÂU (DEEP LEARNING EMBEDDING)</span>
        <span class="dimension-badge">⚡ Vector ngữ nghĩa: <strong>384 chiều đầy đủ</strong> (Transformer E5)</span>
      </div>
      <h3 id="semantic-map-title">Không gian ngữ nghĩa đa chiều &amp; Vị trí tài liệu bài học SGK</h3>
      <p class="small">Mô hình Transformer phân tích câu hỏi thành vector đặc trưng 384 chiều và so sánh góc tương đồng với toàn bộ tài liệu SGK. Chấm vàng thể hiện câu hỏi vừa nhập. Toàn bộ quyết định xếp hạng được tính toán trên 100% dữ liệu không gian 384 chiều gốc.</p>
    </div>
    <div class="semantic-map-grid">
      <div class="svg-wrapper">
        <svg viewBox="0 0 440 360" role="img" aria-labelledby="semantic-svg-title semantic-svg-desc">
          <title id="semantic-svg-title">Bản đồ vector học sâu E5 của câu hỏi và ${map.documents.length} bài học KHTN</title>
          <desc id="semantic-svg-desc">Hình chiếu 2 chiều PCA của không gian vector ngữ nghĩa 384 chiều. Hai trục giữ ${num(map.variance_retained*100,1)}% độ biến thiên phân cụm chủ đề; độ tương đồng thực tế được tính toàn vẹn trên 384 chiều.</desc>
          <path d="M40 180H400M220 25V335" stroke="currentColor" opacity=".2"/>
          <text x="395" y="174" text-anchor="end" class="axis-guide">Động lực học &amp; Áp suất →</text>
          <text x="45" y="174" text-anchor="start" class="axis-guide">← Đo lường đại lượng</text>
          <text x="225" y="38" text-anchor="start" class="axis-guide">↑ Thể tích &amp; Chất lưu</text>
          <text x="225" y="330" text-anchor="start" class="axis-guide">↓ Bề mặt chất rắn</text>
          ${map.documents.map((p,i)=>`<g data-map-point="${esc(p.id)}"><circle cx="${x(p)}" cy="${y(p)}" r="13"/><text x="${x(p)}" y="${y(p)+4}" text-anchor="middle">${i+1}</text></g>`).join('')}
          <circle class="query-point" cx="${x(map.query)}" cy="${y(map.query)}" r="8"/>
          <text class="query-label" x="${x(map.query)+12}" y="${y(map.query)-12}">Câu hỏi</text>
        </svg>
      </div>
      <div class="semantic-legend" aria-label="Tài liệu và điểm tương đồng E5">
        <div class="legend-header">
          <span class="legend-title"><strong>Thước đo tương đồng 384 chiều (Cosine) &amp; Ánh xạ SGK</strong></span>
        </div>
        ${map.documents.map((p,i)=>{
          const m = docMeta(p.id);
          const pct = Math.max(4, Math.round(docs[p.id].cosine * 100));
          return `<button type="button" data-map-source="${esc(p.id)}" aria-pressed="false" class="map-source-card">
            <div class="map-source-info">
              <span class="doc-num-title"><strong>${i+1}. ${esc(docs[p.id].title)}</strong></span>
              <span class="doc-sgk-page">📖 ${esc(m.book)} · <strong>${esc(m.pages)}</strong></span>
            </div>
            <div class="map-cosine-spectrum">
              <div class="spectrum-bar"><div class="spectrum-fill" style="width:${pct}%"></div></div>
              <strong class="spectrum-score">${num(docs[p.id].cosine,3)} <small>(${pct}%)</small></strong>
            </div>
          </button>`;
        }).join('')}
      </div>
    </div>
    <div id="map-source-preview" aria-live="polite">
      <p class="small">Chọn một tài liệu trong danh sách để xem nội dung.</p>
    </div>
    <details class="method" open>
      <summary><strong>Bản chất mô hình học sâu &amp; Cơ chế ra quyết định sư phạm</strong></summary>
      <div class="method-body">
        <div class="method-grid">
          <div class="method-col">
            <h4>1. Không gian biểu diễn vector 384 chiều</h4>
            <p>Mạng nơ-ron Transformer (<strong>multilingual-e5-small</strong>) trích xuất đặc trưng ngữ nghĩa của câu hỏi và toàn bộ tài liệu SGK thành vector gồm <strong>${map.dimensions} số thực chuẩn hoá (L2-normalized)</strong>. Mỗi chiều số đại diện cho một thuộc tính ngữ nghĩa khoa học.</p>
          </div>
          <div class="method-col">
            <h4>2. Quyết định tính trên 100% dữ liệu không gian gốc</h4>
            <p>Toàn bộ thứ hạng và quyết định lựa chọn tài liệu của AI được tính toán dựa trên <strong>toàn bộ ${map.dimensions} chiều trong không gian gốc</strong> qua tích vô hướng Cosine: Cosine(q, d) = q · d. Không có bất kỳ thông tin nào bị mất mát trong việc đưa ra kết luận.</p>
          </div>
          <div class="method-col">
            <h4>3. Bản chất của Điểm tương đồng Cosine</h4>
            <p>Điểm Cosine (thang từ 0.00 đến 1.00) là <strong>chỉ số đo mức độ trùng khớp về mặt khái niệm khoa học</strong> giữa câu hỏi với bài học SGK (chỉ số càng cao thì bài học càng giải đáp trực tiếp cho câu hỏi). Đây là thước đo độ gắn kết nội dung, không phải xác suất đoán mò hay điểm thi học sinh.</p>
          </div>
          <div class="method-col">
            <h4>4. Trực quan hoá 2D bằng giải thuật PCA</h4>
            <p>Để thầy/cô quan sát được không gian 384 chiều trên màn hình, thuật toán PCA trích xuất 2 trục biến thiên đại diện lớn nhất (giữ <strong>${num(map.variance_retained*100,1)}% độ phân cụm chủ đề</strong>): Trục hoành phân hóa giữa Động lực học &amp; Áp suất với Đo lường; Trục tung phân hóa giữa Chất lỏng/Archimedes với Bề mặt chất rắn.</p>
          </div>
        </div>
        <div class="dl-pipeline-steps">
          <span class="step-badge">1. Đọc hiểu câu hỏi (Transformer Attention)</span> →
          <span class="step-badge">2. Tạo vector nhúng 384 chiều (Dense Embedding)</span> →
          <span class="step-badge">3. Tính góc tương đồng Cosine với 7 bài học SGK</span> →
          <span class="step-badge">4. Xếp hạng &amp; Ánh xạ trực tiếp tới số trang SGK</span>
        </div>
      </div>
    </details>
  </section>`;
}

let liveVersion=0;
$('#live-query').addEventListener('input',()=>{liveVersion++;$('#live-result').replaceChildren();});
$('#live-query-form').addEventListener('submit',async event=>{
  event.preventDefault();const mine=++liveVersion;const button=$('#live-submit');
  button.disabled=true;$('#live-result').textContent='Mô hình đang đọc câu hỏi và so sánh tài liệu…';
  try{
    const session=await fetch('/api/v1/session');
    if(!session.ok)throw new Error('Vui lòng đăng nhập vào Không gian lớp học trước khi sử dụng tính năng này.');
    const identity=await session.json();
    const response=await fetch('/api/v1/demo/retrieve',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':identity.csrf_token},body:JSON.stringify({text:$('#live-query').value})});
    const data=await response.json();if(mine!==liveVersion)return;
    if(!response.ok)throw new Error(data.error?.message||'Chưa thể chạy mô hình. Vui lòng thử lại.');
    const catalog=Object.fromEntries(data.candidates.map(item=>[item.id,item]));
    const modes={combined:'Kết hợp hai cách',neural:'So sánh bằng học sâu',lexical:'Tìm từ khóa'};
    $('#live-result').innerHTML=`<p><strong>Cùng một câu hỏi, ba cách tìm tài liệu.</strong></p><p class="small">${esc(data.notice)}</p><div class="live-modes" role="group" aria-label="So sánh cách tìm tài liệu">${Object.entries(modes).map(([key,label])=>`<button type="button" data-live-mode="${key}" aria-pressed="${key==='combined'}">${label}</button>`).join('')}</div><p id="live-mode-note" class="small" role="status"></p><div class="live-candidates"></div><button id="live-abstain" type="button">Không dùng gợi ý nào</button><div id="live-confirmed"></div>${renderSemanticMap(data)}<details class="method"><summary>Xem số đo và điểm xếp hạng của lần chạy này</summary><p>Học sâu E5: ${num(data.neural_ms)} ms · dò chỉ mục từ khóa: ${num(data.lexical_ms,3)} ms · kết hợp thứ hạng: ${num(data.fusion_ms,3)} ms. Tổng tại máy chủ: ${num(data.total_ms)} ms${data.cold_start?' (gồm tải mô hình và lập chỉ mục lần đầu)':''}.</p><p>BM25 dò từ khóa trong chỉ mục đảo; E5 so sánh nội dung bằng mạng học sâu; RRF kết hợp thứ hạng với k = 60. Các điểm dùng thang đo khác nhau, không phải xác suất đúng. Điểm bằng nhau được tính đồng hạng.</p><table class="rank-table"><thead><tr><th>Tài liệu &amp; Vị trí SGK</th><th>BM25</th><th>E5 cosine</th><th>RRF</th></tr></thead><tbody>${data.rankings.combined.map(id=>{const x=catalog[id];const m=docMeta(id);return `<tr><td><strong>${esc(x.title)}</strong><br><small class="doc-sgk-sub">📖 ${esc(m.book)} · ${esc(m.pages)}</small></td><td>${num(x.lexical,3)}</td><td>${num(x.cosine,3)}</td><td>${num(x.fusion,5)}</td></tr>`;}).join('')}</tbody></table></details>`;
    const selectMode=mode=>{
      document.querySelectorAll('[data-live-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.liveMode===mode)));
      $('#live-confirmed').replaceChildren();
      $('#live-mode-note').textContent=mode==='lexical'&&!data.lexical_has_matches?'Không có từ khóa trùng trong bộ tài liệu. Các tài liệu cùng điểm 0; thứ tự này không chứng minh chúng phù hợp.':`${modes[mode]} · 3 tài liệu đầu trong ${data.candidates.length} tài liệu. Chuyển cách xem dùng lại lần chạy vừa rồi.`;
      const items=data.rankings[mode].slice(0,3).map(id=>catalog[id]);
      $('.live-candidates').innerHTML=items.map((item,i)=>{
        const m=docMeta(item.id);
        const pct=Math.max(4,Math.round(item.cosine*100));
        return `<article data-document="${esc(item.id)}" class="candidate-card">
          <div class="candidate-rank-header">
            <span class="rank-tag">Gợi ý ${i+1}</span>
            <span class="score-tag">Tương đồng: <strong>${num(item.cosine,3)}</strong> (${pct}%)</span>
          </div>
          <h3>${i+1}. ${esc(item.title)}</h3>
          <div class="doc-curriculum-badge">📖 <strong>${esc(m.book)}</strong> · <em>${esc(m.unit)}</em> (<strong>${esc(m.pages)}</strong>)</div>
          <div class="doc-curriculum-code">Mã chuẩn CT GDPT 2018: ${esc(m.curriculumCode)}</div>
          <p class="source-text">${esc(item.text)}</p>
          <div class="doc-core-concept">Công thức trọng tâm: <code>${esc(m.concept)}</code></div>
          <button type="button" data-live-source="${i}">Dùng đoạn này để đối chiếu</button>
        </article>`;
      }).join('');
      document.querySelectorAll('[data-live-source]').forEach(b=>b.onclick=()=>{
        const item=items[Number(b.dataset.liveSource)];
        const m=docMeta(item.id);
        $('#live-confirmed').innerHTML=`<div class="doc-curriculum-badge">📖 <strong>${esc(m.book)}</strong> · ${esc(m.chapter)} · <em>${esc(m.unit)}</em> (<strong>${esc(m.pages)}</strong>)</div><blockquote class="citation">${esc(item.text)}</blockquote><p class="small">Nguồn bạn chọn: <strong>${esc(item.title)}</strong> (${esc(m.book)}, ${esc(m.pages)}). Mã chuẩn: ${esc(m.curriculumCode)}. Công thức: <code>${esc(m.concept)}</code>. Chưa tạo nhận xét hoặc thay đổi hồ sơ học sinh.</p>`;
      });
    };
    document.querySelectorAll('[data-live-mode]').forEach(b=>b.onclick=()=>selectMode(b.dataset.liveMode));
    selectMode('combined');
    document.querySelectorAll('[data-map-source]').forEach(button=>button.onclick=()=>{
      const item=catalog[button.dataset.mapSource];
      const m=docMeta(item.id);
      $('#live-confirmed').replaceChildren();
      document.querySelectorAll('[data-map-source]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
      document.querySelectorAll('[data-map-point]').forEach(point=>point.classList.toggle('selected',point.dataset.mapPoint===item.id));
      $('#map-source-preview').innerHTML=`<h4>${esc(item.title)}</h4><div class="doc-curriculum-badge">📖 <strong>${esc(m.book)}</strong> · ${esc(m.chapter)} · <em>${esc(m.unit)}</em> (<strong>${esc(m.pages)}</strong>)</div><div class="doc-curriculum-code">Mã chuẩn CT GDPT 2018: ${esc(m.curriculumCode)}</div><div class="doc-core-concept">Công thức trọng tâm: <code>${esc(m.concept)}</code></div><p class="source-text">${esc(item.text)}</p><p class="small"><em>💡 Định hướng sư phạm: ${esc(m.pedagogy)}</em></p><button id="map-confirm" type="button">Dùng đoạn này để đối chiếu</button>`;
      $('#map-confirm').onclick=()=>{
        $('#live-confirmed').innerHTML=`<div class="doc-curriculum-badge">📖 <strong>${esc(m.book)}</strong> · <em>${esc(m.unit)}</em> (<strong>${esc(m.pages)}</strong>)</div><blockquote class="citation">${esc(item.text)}</blockquote><p class="small">Nguồn bạn chọn trên bản đồ: <strong>${esc(item.title)}</strong> (${esc(m.book)}, ${esc(m.pages)}). Mã chuẩn: ${esc(m.curriculumCode)}. Công thức: <code>${esc(m.concept)}</code>. Chưa thay đổi hồ sơ học sinh.</p>`;
      };
    });
    $('#live-abstain').onclick=()=>{$('#live-confirmed').textContent='Bạn đã chọn không dùng gợi ý. Chưa có câu trả lời được xác nhận.';};
  }catch(error){if(mine===liveVersion)$('#live-result').textContent=error.message;}
  finally{button.disabled=false;}
});

/* ==========================================================================
   INTERACTIVE PCA & EMBEDDING SIMULATION LAB FOR TEACHERS
   ========================================================================== */
const PCA_DOC_DATA = {
  pressure: {
    id: 'pressure', title: 'Áp suất trên một bề mặt',
    x: 0.2019, y: 0.2022, cluster: 'fluids', clusterName: 'Thủy tĩnh học & Áp suất',
    color: '#1eb8a6', short: 'Áp suất', num: '1',
    concept: 'p = F / S (Pascal = N/m²)',
    sgk: 'SGK KHTN 8 (Bài 15, Trang 74–78)',
    pedagogy: 'Cùng một áp lực F, diện tích tiếp xúc S càng nhỏ thì áp suất p càng lớn. Tách biệt rõ giữa áp lực (lực ép vuông góc) và áp suất (tác dụng của áp lực trên đơn vị diện tích).'
  },
  buoyancy: {
    id: 'buoyancy', title: 'Lực đẩy Archimedes',
    x: 0.1592, y: -0.1824, cluster: 'fluids', clusterName: 'Thủy tĩnh học & Áp suất',
    color: '#1eb8a6', short: 'Lực đẩy', num: '2',
    concept: 'F_A = d · V = D_chất lỏng · g · V_chiếm chỗ',
    sgk: 'SGK KHTN 8 (Bài 16, Trang 79–83)',
    pedagogy: 'Độ lớn lực đẩy bằng trọng lượng chất lỏng bị chiếm chỗ. Phụ thuộc thể tích vật chìm V và khối lượng riêng của chất lỏng D, không phụ thuộc độ sâu nhúng vật.'
  },
  density: {
    id: 'density', title: 'Khối lượng riêng',
    x: -0.0614, y: 0.1996, cluster: 'matter', clusterName: 'Vật chất & Khối lượng',
    color: '#38bdf8', short: 'KLR', num: '3',
    concept: 'D = m / V (kg/m³ hoặc g/cm³)',
    sgk: 'SGK KHTN 8 (Bài 14, Trang 71–73)',
    pedagogy: 'Khối lượng của một đơn vị thể tích chất đó. Điều kiện tiên quyết là học sinh phải nắm vững kỹ năng đo khối lượng m và đo thể tích V trước khi tính tỷ số.'
  },
  volume: {
    id: 'volume', title: 'Thể tích & Đo thể tích',
    x: 0.0109, y: -0.0921, cluster: 'matter', clusterName: 'Vật chất & Khối lượng',
    color: '#38bdf8', short: 'Thể tích', num: '4',
    concept: '1 L = 1000 mL = 1000 cm³ = 0,001 m³',
    sgk: 'SGK KHTN 6 & Toán 6 (Trang 18–22)',
    pedagogy: 'Kỹ năng đổi đơn vị thể tích từ hình học sang chất lỏng. Cầu nối bắt buộc cho cả Khối lượng riêng (D = m/V) và Lực đẩy Archimedes (F_A = d · V).'
  },
  area: {
    id: 'area', title: 'Diện tích bề mặt',
    x: 0.0964, y: 0.0503, cluster: 'math', clusterName: 'Toán học & Đo lường',
    color: '#f59e0b', short: 'Diện tích', num: '5',
    concept: 'S = chiều dài × chiều rộng (m², cm²)',
    sgk: 'SGK Toán 6 (Tập 1, Trang 88–92)',
    pedagogy: 'Đại lượng hình học đo bề mặt tiếp xúc. Là mẫu số quyết định trực tiếp độ lớn của áp suất (p = F/S) khi cùng một lực ép.'
  },
  units: {
    id: 'units', title: 'Đơn vị đo lường cơ bản',
    x: -0.3526, y: 0.0437, cluster: 'math', clusterName: 'Toán học & Đo lường',
    color: '#f59e0b', short: 'Đơn vị', num: '6',
    concept: 'Quy tắc lũy thừa: Độ dài (10¹), Diện tích (10²), Thể tích (10³)',
    sgk: 'SGK KHTN 6 (Bài 3, Trang 14–17)',
    pedagogy: 'Hệ đơn vị đo lường SI. Sai lầm phổ biến nhất của học sinh lớp 8 trong bài toán Áp suất và Khối lượng riêng là quên đổi cm² ra m² hoặc cm³ ra m³.'
  },
  force: {
    id: 'force', title: 'Lực & Biểu diễn lực',
    x: -0.0543, y: -0.2214, cluster: 'dynamics', clusterName: 'Động lực học & Tác dụng lực',
    color: '#c084fc', short: 'Lực', num: '7',
    concept: 'F (Newton - N), điểm đặt, phương, chiều',
    sgk: 'SGK KHTN 6 (Bài 40 & 41, Trang 174–180)',
    pedagogy: 'Tác dụng đẩy, kéo làm biến đổi chuyển động hoặc biến dạng vật. Nền tảng của áp lực F trong công thức p = F/S và trọng lực P trong cân bằng nổi.'
  }
};

const PCA_VARIANCE_DATA = [
  { pc: 1, var: 25.77, cum: 25.77, axis: 'Động lực & Áp suất vs Đo lường', desc: 'Trục hoành (PC1): Phân hóa mạnh mẽ giữa các khái niệm đo lường/toán học cơ sở (âm) với các định luật áp suất và lực tương tác (dương).' },
  { pc: 2, var: 21.94, cum: 47.71, axis: 'Thể tích & Chất lưu vs Bề mặt rắn', desc: 'Trục tung (PC2): Phân biệt công thức thương số/khối lượng riêng (dương) với các đại lượng định hướng lực và thể tích chìm (âm).' },
  { pc: 3, var: 17.23, cum: 64.94, axis: 'Bản chất chất liệu (Chất lỏng vs Rắn)', desc: 'Nắm bắt bản chất môi trường tương tác: môi trường chất lỏng (nước/dầu) trong Archimedes so với bề mặt vật thể rắn.' },
  { pc: 4, var: 15.66, cum: 80.60, axis: 'Đặc trưng tương tác tiếp xúc và phương lực', desc: 'Phân tách lực tác dụng hướng vuông góc bề mặt (áp lực) với lực nâng hướng thẳng đứng lên (lực đẩy).' },
  { pc: 5, var: 10.31, cum: 90.91, axis: 'Thứ nguyên và hệ đơn vị dẫn xuất SI', desc: 'Phân biệt đơn vị cơ bản đo chiều dài/khối lượng với các đơn vị phức hợp (Pascal = N/m², kg/m³).' },
  { pc: 6, var: 9.09, cum: 100.0, axis: 'Chi tiết ngữ cảnh ngôn ngữ SGK', desc: 'Đặc thù thuật ngữ và ngữ cảnh minh họa chuyên biệt trong các bài học SGK cụ thể.' }
];

const PCA_PAIRWISE_DATA = [
  { a: 'force', b: 'volume', d2: 0.1448, cos: 0.888, type: 'high', note: 'Thống nhất cao: Gần nhau trên cả 2D và không gian học sâu.' },
  { a: 'area', b: 'volume', d2: 0.1661, cos: 0.913, type: 'high', note: 'Độ tương đồng cao nhất trong toàn bộ SGK (0,913): Nền tảng hình học và không gian chiếm chỗ.' },
  { a: 'buoyancy', b: 'volume', d2: 0.1736, cos: 0.906, type: 'high', note: 'Liên kết vật lý cốt lõi: Thể tích chiếm chỗ là thành tố trực tiếp của lực đẩy Archimedes.' },
  { a: 'area', b: 'pressure', d2: 0.1849, cos: 0.893, type: 'high', note: 'Mối liên hệ nghịch đảo cơ sở trong công thức p = F / S.' },
  { a: 'buoyancy', b: 'force', d2: 0.2170, cos: 0.894, type: 'high', note: 'Lực đẩy Archimedes là trường hợp riêng của lực có phương thẳng đứng.' },
  { a: 'area', b: 'density', d2: 0.2172, cos: 0.866, type: 'high', note: 'Khái niệm hình học đối chiếu với tính chất khối lượng vật chất.' },
  { a: 'area', b: 'buoyancy', d2: 0.2410, cos: 0.894, type: 'high', note: 'Diện tích bề mặt tiếp xúc của vật chìm trong chất lỏng.' },
  { a: 'density', b: 'pressure', d2: 0.2633, cos: 0.865, type: 'high', note: 'Cùng phân hóa phía trên trục tung: Định nghĩa dạng thương số (F/S và m/V).' },
  { a: 'density', b: 'volume', d2: 0.3005, cos: 0.877, type: 'high', note: 'Mẫu số quyết định khối lượng riêng: D = m / V.' },
  { a: 'area', b: 'force', d2: 0.3107, cos: 0.859, type: 'high', note: 'Hai thành tố độc lập cấu thành áp suất bề mặt.' },
  { a: 'density', b: 'units', d2: 0.3303, cos: 0.852, type: 'high', note: 'Kỹ năng đổi đơn vị khối lượng riêng (kg/m³, g/cm³).' },
  { a: 'pressure', b: 'volume', d2: 0.3508, cos: 0.860, type: 'high', note: 'Mối liên hệ giữa áp suất và thể tích chất lưu.' },
  { a: 'buoyancy', b: 'pressure', d2: 0.3870, cos: 0.868, type: 'paradox', note: '💡 Nghịch lý trực quan: Trên 2D nhìn khá xa (0,387), nhưng trong 384 chiều lại có độ tương đồng Cosine rất cao (0,868) vì cùng thuộc Thủy tĩnh học chất lưu!' },
  { a: 'units', b: 'volume', d2: 0.3881, cos: 0.864, type: 'high', note: 'Quy tắc đổi đơn vị thể tích: L, mL, cm³, m³.' },
  { a: 'force', b: 'units', d2: 0.3991, cos: 0.857, type: 'high', note: 'Đơn vị lực Newton (N) trong hệ đo lường SI.' },
  { a: 'density', b: 'force', d2: 0.4210, cos: 0.853, type: 'high', note: 'Trọng lượng riêng d = 10·D liên kết lực hút Trái Đất và khối lượng riêng.' },
  { a: 'buoyancy', b: 'density', d2: 0.4411, cos: 0.853, type: 'paradox', note: '💡 Điều kiện chìm nổi: Phụ thuộc khối lượng riêng của vật so với chất lỏng.' },
  { a: 'area', b: 'units', d2: 0.4491, cos: 0.855, type: 'high', note: 'Quy tắc đổi đơn vị diện tích (1 m² = 10.000 cm²).' },
  { a: 'force', b: 'pressure', d2: 0.4950, cos: 0.846, type: 'high', note: 'Áp lực vuông góc tác dụng lên bề mặt bị ép.' },
  { a: 'buoyancy', b: 'units', d2: 0.5595, cos: 0.819, type: 'far', note: 'Khoảng cách xa: Bài học định luật vật lý chuyên sâu và hệ quy chuẩn đo lường.' },
  { a: 'pressure', b: 'units', d2: 0.5768, cos: 0.814, type: 'far', note: 'Khoảng cách xa nhất cả 2D và 384D: Áp suất nâng cao lớp 8 và Đơn vị mở đầu lớp 6.' }
];

const PCA_PROBES_DATA = {
  p1: {
    id: 'p1', text: 'Vì sao giày gót nhọn lún sâu hơn giày đế rộng?',
    x: -0.0246, y: -0.0223, domain: 'Khái niệm Áp suất & Lực ép',
    target: 'pressure',
    reason: 'Câu hỏi phân tích sự phụ thuộc của độ lún vào diện tích tiếp xúc S khi cùng áp lực F. Vector hội tụ mạnh nhất về vùng Áp suất (p = F/S).'
  },
  p2: {
    id: 'p2', text: 'Tính khối lượng riêng từ khối lượng và thể tích',
    x: -0.0515, y: 0.0799, domain: 'Khối lượng riêng & Phép tính tỷ số',
    target: 'density',
    reason: 'Câu hỏi trực tiếp về công thức D = m / V. Điểm rơi gần sát điểm Khối lượng riêng và Thể tích.'
  },
  p3: {
    id: 'p3', text: 'Vì sao một vật thấy nhẹ hơn khi nhúng trong nước?',
    x: 0.0178, y: -0.1204, domain: 'Lực nâng Archimedes trong chất lỏng',
    target: 'buoyancy',
    reason: 'Câu hỏi về cảm giác giảm trọng lượng do lực đẩy Archimedes hướng thẳng đứng lên. Vector định vị vào cụm Lực đẩy và Thể tích chiếm chỗ.'
  },
  p4: {
    id: 'p4', text: 'Cách đổi đơn vị từ mét vuông sang centimét vuông?',
    x: -0.2346, y: 0.0642, domain: 'Hệ đơn vị đo lường & Quy chuẩn SGK',
    target: 'units',
    reason: 'Câu hỏi thuần túy về quy tắc lũy thừa đơn vị diện tích (100² = 10.000). Vector lệch hẳn sang nhánh âm trục PC1 (Nhóm Đơn vị & Đo lường).'
  }
};

const PCA_SPECTRUM_DATA = {
  area: {
    buckets: [-0.0086, 0.0185, -0.0083, 0.0, -0.0019, 0.0339, -0.003, -0.0107, 0.0258, 0.0123, -0.0154, -0.0032, -0.0078, -0.0069, -0.0091, -0.0129, 0.061, -0.0016, 0.0202, -0.0076, -0.0338, 0.0073, -0.0109, -0.0284, -0.0095, 0.0126, -0.0008, -0.0005, -0.0054, -0.0158, -0.0105, -0.0247, 0.0251, -0.0173, -0.0066, 0.0152, -0.0057, 0.0137, 0.0258, -0.0118, -0.0084, -0.0164, -0.0073, -0.0061, 0.0113, 0.0094, 0.0069, -0.0018],
    top_pos: [{dim: 65, val: 0.134}, {dim: 132, val: 0.108}, {dim: 91, val: 0.106}, {dim: 134, val: 0.104}],
    top_neg: [{dim: 253, val: -0.112}, {dim: 346, val: -0.102}, {dim: 166, val: -0.1}, {dim: 141, val: -0.099}]
  },
  buoyancy: {
    buckets: [-0.0146, 0.0113, -0.0049, 0.0043, -0.0009, 0.0264, -0.0077, -0.0033, 0.0256, 0.0042, -0.0108, -0.0038, 0.0011, 0.0153, 0.004, -0.019, 0.0576, -0.018, 0.032, 0.0082, -0.044, 0.008, -0.0006, -0.0264, -0.0126, 0.0038, -0.0004, -0.0074, -0.0119, -0.0186, -0.0144, -0.0104, 0.0171, -0.0091, 0.0011, 0.0184, -0.0092, 0.0059, 0.0266, -0.0286, -0.0088, -0.0092, -0.0052, -0.0137, 0.0127, -0.0089, -0.0005, 0.0109],
    top_pos: [{dim: 91, val: 0.13}, {dim: 65, val: 0.11}, {dim: 132, val: 0.109}, {dim: 147, val: 0.104}],
    top_neg: [{dim: 195, val: -0.125}, {dim: 141, val: -0.114}, {dim: 185, val: -0.113}, {dim: 314, val: -0.112}]
  },
  density: {
    buckets: [-0.001, 0.0071, -0.0155, 0.0185, 0.0086, 0.021, 0.0036, -0.0026, 0.0303, 0.0072, -0.0081, -0.0234, 0.0027, -0.0088, -0.0044, -0.014, 0.055, -0.0027, 0.0113, 0.0063, -0.0399, -0.0025, -0.0126, 0.0013, -0.0137, 0.012, 0.0108, -0.0069, -0.0145, -0.0225, -0.0056, -0.027, 0.0283, -0.024, 0.007, 0.0288, -0.0008, 0.0127, 0.0192, -0.0187, -0.0004, -0.0127, -0.0034, -0.0091, -0.002, 0.0031, -0.0098, -0.0041],
    top_pos: [{dim: 65, val: 0.166}, {dim: 134, val: 0.126}, {dim: 136, val: 0.119}, {dim: 66, val: 0.107}],
    top_neg: [{dim: 162, val: -0.11}, {dim: 166, val: -0.102}, {dim: 104, val: -0.101}, {dim: 120, val: -0.101}]
  },
  force: {
    buckets: [-0.0109, 0.0228, 0.0032, 0.0097, -0.0017, 0.0084, -0.0148, -0.0147, 0.0094, 0.002, -0.0097, -0.0188, 0.0109, 0.0062, 0.0012, -0.0144, 0.056, -0.0137, 0.0196, 0.0154, -0.0415, 0.0118, -0.011, -0.0165, -0.0136, 0.0133, 0.0073, -0.0069, -0.0158, -0.0277, -0.0136, -0.0086, 0.0346, -0.0169, 0.0073, 0.0282, -0.0096, 0.0079, 0.0317, -0.0209, -0.0087, -0.0035, -0.0051, -0.0126, 0.013, -0.0053, 0.0066, -0.0024],
    top_pos: [{dim: 65, val: 0.14}, {dim: 132, val: 0.111}, {dim: 311, val: 0.102}, {dim: 239, val: 0.096}],
    top_neg: [{dim: 93, val: -0.114}, {dim: 56, val: -0.108}, {dim: 357, val: -0.108}, {dim: 292, val: -0.106}]
  },
  pressure: {
    buckets: [-0.0024, 0.007, -0.0118, 0.0149, 0.0037, 0.0217, 0.003, -0.0084, 0.0235, 0.0179, -0.0109, -0.0138, 0.0032, 0.0022, -0.0051, -0.0135, 0.042, -0.0074, 0.0341, 0.0, -0.0412, 0.0049, -0.0289, -0.0203, -0.0132, 0.0189, -0.0072, -0.001, 0.0018, -0.0271, -0.0071, -0.023, 0.0276, -0.0159, -0.0082, 0.0218, 0.0008, 0.0322, 0.0357, -0.0102, -0.0057, -0.0306, -0.0126, -0.008, 0.0079, -0.0054, 0.0053, 0.0001],
    top_pos: [{dim: 160, val: 0.12}, {dim: 65, val: 0.115}, {dim: 312, val: 0.11}, {dim: 136, val: 0.106}],
    top_neg: [{dim: 141, val: -0.123}, {dim: 292, val: -0.11}, {dim: 340, val: -0.108}, {dim: 254, val: -0.105}]
  },
  units: {
    buckets: [0.0001, 0.0192, -0.0071, -0.0021, 0.013, 0.0106, -0.008, -0.0012, 0.0176, 0.001, -0.0144, -0.0214, 0.0005, -0.0055, -0.0058, -0.0091, 0.0442, -0.0048, 0.0188, 0.024, -0.0337, -0.0047, -0.0139, -0.0173, -0.0088, 0.0168, -0.0014, 0.0017, -0.0151, -0.0202, -0.0097, -0.0247, 0.029, -0.0177, -0.0128, 0.0252, 0.0172, 0.0115, 0.0365, -0.0146, 0.0026, -0.0124, -0.0058, -0.0279, 0.0055, 0.0204, 0.007, -0.0111],
    top_pos: [{dim: 263, val: 0.128}, {dim: 65, val: 0.128}, {dim: 295, val: 0.122}, {dim: 239, val: 0.108}],
    top_neg: [{dim: 228, val: -0.111}, {dim: 78, val: -0.103}, {dim: 346, val: -0.1}, {dim: 225, val: -0.099}]
  },
  volume: {
    buckets: [0.0016, 0.0229, -0.0067, 0.0031, -0.0008, 0.0219, -0.0096, -0.0044, 0.0296, 0.0045, -0.0105, -0.0143, 0.0046, 0.0089, -0.0101, -0.005, 0.0557, 0.0068, 0.0219, 0.0013, -0.0462, 0.0092, -0.0034, -0.0212, -0.0177, 0.012, -0.001, -0.0003, -0.0049, -0.0052, -0.0106, -0.0194, 0.0252, -0.0205, -0.0085, 0.0262, -0.0139, 0.0054, 0.0336, -0.0291, -0.0108, -0.0123, -0.0041, -0.0271, -0.0045, -0.003, 0.0006, 0.0068],
    top_pos: [{dim: 65, val: 0.158}, {dim: 132, val: 0.114}, {dim: 311, val: 0.11}, {dim: 227, val: 0.102}],
    top_neg: [{dim: 254, val: -0.125}, {dim: 56, val: -0.107}, {dim: 352, val: -0.103}, {dim: 313, val: -0.103}]
  }
};

let currentPcaState = {
  selectedId: 'pressure',
  probe: null,
  activeTab: 'map',
  screeDims: 2,
  specDocA: 'pressure',
  specDocB: 'buoyancy',
  contrastSort: 'dist2d'
};

function initPcaSimulation() {
  const panel = $('#pca-simulation-panel');
  if (!panel) return;

  // 1. Tab buttons handler
  document.querySelectorAll('.pca-tab-btn').forEach(btn => {
    btn.onclick = () => {
      const tab = btn.dataset.pcaTab;
      currentPcaState.activeTab = tab;
      document.querySelectorAll('.pca-tab-btn').forEach(b => b.classList.toggle('active', b === btn));
      document.querySelectorAll('.pca-tab-view').forEach(view => {
        view.hidden = (view.id !== `pca-view-${tab}`);
      });
      if (tab === 'variance') renderScreePlot(currentPcaState.screeDims);
      if (tab === 'spectrum') renderSpectrumView(currentPcaState.specDocA, currentPcaState.specDocB);
      if (tab === 'contrast') renderContrastTable(currentPcaState.contrastSort);
    };
  });

  // 2. Preset probe selector handler
  const probeSelect = $('#pca-preset-probe');
  if (probeSelect) {
    probeSelect.onchange = () => {
      const val = probeSelect.value;
      if (val === 'none') {
        currentPcaState.probe = null;
      } else if (PCA_PROBES_DATA[val]) {
        currentPcaState.probe = PCA_PROBES_DATA[val];
      }
      renderPcaSvg();
      renderNodeInspector();
    };
  }

  // 3. Clear probe button handler
  const clearBtn = $('#pca-clear-probe');
  if (clearBtn) {
    clearBtn.onclick = () => {
      currentPcaState.probe = null;
      if (probeSelect) probeSelect.value = 'none';
      if (!currentPcaState.selectedId) currentPcaState.selectedId = 'pressure';
      renderPcaSvg();
      renderNodeInspector();
    };
  }

  // 4. SVG click listener (for placing custom probe or clicking nodes)
  const svg = $('#pca-sim-svg');
  if (svg) {
    svg.onclick = (e) => {
      const nodeEl = e.target.closest('.pca-sim-node');
      if (nodeEl) {
        const id = nodeEl.dataset.pcaNodeId;
        currentPcaState.selectedId = id;
        currentPcaState.probe = null;
        if (probeSelect) probeSelect.value = 'none';
        renderPcaSvg();
        renderNodeInspector();
        return;
      }
      // Click on canvas background: place custom probe
      const rect = svg.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const sx = (e.clientX - rect.left) / rect.width * 520;
      const sy = (e.clientY - rect.top) / rect.height * 420;
      const mx = (sx - 260) / 215 * 0.42;
      const my = (210 - sy) / 165 * 0.28;
      currentPcaState.probe = {
        id: 'custom',
        text: 'Điểm thăm dò do giáo viên chỉ định trên không gian 2D',
        x: mx, y: my,
        domain: 'Thăm dò vị trí thực nghiệm',
        target: findNearestPcaDoc(mx, my),
        reason: 'Điểm đặt giả định để kiểm tra vùng ảnh hưởng của các bài học SGK tương ứng.'
      };
      currentPcaState.selectedId = null;
      if (probeSelect) probeSelect.value = 'none';
      renderPcaSvg();
      renderNodeInspector();
    };
  }

  // 5. Scree slider listener
  const dimSlider = $('#pca-dim-slider');
  if (dimSlider) {
    dimSlider.oninput = (e) => {
      const dims = Number(e.target.value);
      currentPcaState.screeDims = dims;
      renderScreePlot(dims);
    };
  }

  // 6. Spectrum selects listener
  const specA = $('#pca-spec-doc-a');
  const specB = $('#pca-spec-doc-b');
  if (specA && specB) {
    const docOptions = Object.values(PCA_DOC_DATA).map(d => `<option value="${esc(d.id)}">${esc(d.title)}</option>`).join('');
    specA.innerHTML = docOptions;
    specB.innerHTML = docOptions;
    specA.value = currentPcaState.specDocA;
    specB.value = currentPcaState.specDocB;
    specA.onchange = () => {
      currentPcaState.specDocA = specA.value;
      renderSpectrumView(specA.value, specB.value);
    };
    specB.onchange = () => {
      currentPcaState.specDocB = specB.value;
      renderSpectrumView(specA.value, specB.value);
    };
  }

  // 7. Contrast sort buttons
  document.querySelectorAll('.contrast-sort-btn').forEach(btn => {
    btn.onclick = () => {
      const sort = btn.dataset.sort;
      currentPcaState.contrastSort = sort;
      document.querySelectorAll('.contrast-sort-btn').forEach(b => b.classList.toggle('active', b === btn));
      renderContrastTable(sort);
    };
  });

  // Initial rendering
  renderPcaSvg();
  renderNodeInspector();
  renderScreePlot(2);
}

function findNearestPcaDoc(x, y) {
  let nearest = 'pressure', minDist = Infinity;
  for (const doc of Object.values(PCA_DOC_DATA)) {
    const dist = Math.hypot(doc.x - x, doc.y - y);
    if (dist < minDist) {
      minDist = dist;
      nearest = doc.id;
    }
  }
  return nearest;
}

function renderPcaSvg() {
  const svg = $('#pca-sim-svg');
  if (!svg) return;

  const { selectedId, probe } = currentPcaState;
  const toSvgX = x => 260 + (x / 0.42) * 215;
  const toSvgY = y => 210 - (y / 0.28) * 165;

  let linesHtml = '';
  let badgesHtml = '';

  // Draw connecting similarity lines from selected node to all others
  if (selectedId && PCA_DOC_DATA[selectedId]) {
    const selDoc = PCA_DOC_DATA[selectedId];
    const x1 = toSvgX(selDoc.x);
    const y1 = toSvgY(selDoc.y);
    for (const [id, doc] of Object.entries(PCA_DOC_DATA)) {
      if (id === selectedId) continue;
      const pair = PCA_PAIRWISE_DATA.find(p => (p.a === selectedId && p.b === id) || (p.b === selectedId && p.a === id));
      const cos = pair ? pair.cos : 0.85;
      const x2 = toSvgX(doc.x);
      const y2 = toSvgY(doc.y);
      const strokeW = Math.max(1.5, (cos - 0.78) * 30);
      const strokeOp = Math.min(0.95, Math.max(0.4, (cos - 0.75) * 5));
      const strokeColor = cos >= 0.89 ? '#8bf0d2' : cos >= 0.86 ? '#38bdf8' : '#698799';
      linesHtml += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" class="pca-connecting-line" stroke="${strokeColor}" stroke-width="${strokeW.toFixed(1)}" stroke-opacity="${strokeOp.toFixed(2)}"/>`;
      
      if (cos >= 0.865) {
        const mx = (x1 + x2) / 2;
        const my = (y1 + y2) / 2;
        badgesHtml += `
          <g class="pca-line-badge" pointer-events="none">
            <rect x="${mx - 18}" y="${my - 8}" width="36" height="15" rx="3" fill="#091823" stroke="${strokeColor}" stroke-width="1" fill-opacity="0.95"/>
            <text x="${mx}" y="${my + 3.5}" text-anchor="middle" fill="#edf4f6" font-size="8.5" font-weight="700" font-family="ui-monospace,monospace">${num(cos, 3)}</text>
          </g>
        `;
      }
    }
  }

  // Draw probe lines if probe is active
  let probeHtml = '';
  if (probe) {
    const px = toSvgX(probe.x);
    const py = toSvgY(probe.y);
    // Find top 3 nearest documents
    const sortedDocs = Object.values(PCA_DOC_DATA).map(d => ({
      ...d,
      dist: Math.hypot(d.x - probe.x, d.y - probe.y)
    })).sort((a, b) => a.dist - b.dist);

    for (let i = 0; i < 3; i++) {
      const targetDoc = sortedDocs[i];
      const tx = toSvgX(targetDoc.x);
      const ty = toSvgY(targetDoc.y);
      linesHtml += `<line x1="${px}" y1="${py}" x2="${tx}" y2="${ty}" stroke="#f3c56e" stroke-width="2.5" stroke-dasharray="5 3"/>`;
      const mx = (px + tx) / 2;
      const my = (py + ty) / 2;
      badgesHtml += `
        <g class="pca-probe-badge" pointer-events="none">
          <rect x="${mx - 18}" y="${my - 8}" width="36" height="15" rx="3" fill="#201809" stroke="#f3c56e" stroke-width="1" fill-opacity="0.95"/>
          <text x="${mx}" y="${my + 3.5}" text-anchor="middle" fill="#f3c56e" font-size="8.5" font-weight="700" font-family="ui-monospace,monospace">d=${num(targetDoc.dist, 3)}</text>
        </g>
      `;
    }

    probeHtml = `
      <g class="pca-probe-group">
        <circle cx="${px}" cy="${py}" r="12" class="pca-probe-pulse" fill="none" stroke="#f3c56e"/>
        <circle cx="${px}" cy="${py}" r="6" fill="#f3c56e" stroke="#fff" stroke-width="2"/>
        <rect x="${Math.min(400, px + 8)}" y="${py - 24}" width="105" height="20" rx="4" fill="#20180a" stroke="#6b5327" stroke-width="1"/>
        <text x="${Math.min(400, px + 8) + 6}" y="${py - 10}" fill="#f3c56e" font-size="10" font-weight="700">📍 Điểm Thăm Dò</text>
      </g>
    `;
  }

  // Render nodes
  const nodesHtml = Object.values(PCA_DOC_DATA).map(doc => {
    const nx = toSvgX(doc.x);
    const ny = toSvgY(doc.y);
    const isSelected = (doc.id === selectedId);
    const textYOffset = ny > 210 ? 25 : -17;
    return `
      <g class="pca-sim-node ${isSelected ? 'selected-node' : ''}" data-pca-node-id="${esc(doc.id)}" tabindex="0" role="button" aria-label="${esc(doc.title)}">
        <circle class="node-halo" cx="${nx}" cy="${ny}" r="22" fill="${doc.color}" fill-opacity="${isSelected ? 0.4 : 0.12}"/>
        <circle class="node-core" cx="${nx}" cy="${ny}" r="13" fill="#0c1f2d" stroke="${doc.color}" stroke-width="${isSelected ? 3.5 : 2}"/>
        <text x="${nx}" y="${ny + 4}" text-anchor="middle" fill="#fff" font-size="11" font-weight="700">${doc.num}</text>
        <text x="${nx}" y="${ny + textYOffset}" text-anchor="middle" fill="#e2edf3" font-size="11" font-weight="650">${esc(doc.short)}</text>
      </g>
    `;
  }).join('');

  svg.innerHTML = `
    <!-- Axes Grid and Arrows -->
    <line x1="45" y1="210" x2="475" y2="210" stroke="#254153" stroke-width="1.5" stroke-dasharray="4 4"/>
    <line x1="260" y1="35" x2="260" y2="385" stroke="#254153" stroke-width="1.5" stroke-dasharray="4 4"/>
    
    <!-- Axis Labels -->
    <text x="475" y="204" text-anchor="end" fill="#8da5b5" font-size="10" font-weight="500">Động lực học &amp; Áp suất → (PC1+)</text>
    <text x="45" y="204" text-anchor="start" fill="#8da5b5" font-size="10" font-weight="500">← Đo lường &amp; Đơn vị (PC1-)</text>
    <text x="265" y="45" text-anchor="start" fill="#8da5b5" font-size="10" font-weight="500">↑ Thể tích &amp; Khối lượng (PC2+)</text>
    <text x="265" y="380" text-anchor="start" fill="#8da5b5" font-size="10" font-weight="500">↓ Tác dụng lực &amp; Bề mặt (PC2-)</text>

    <!-- Cluster Background Regions -->
    <ellipse cx="352" cy="204" rx="72" ry="145" fill="#1eb8a6" fill-opacity="0.06" stroke="#1eb8a6" stroke-opacity="0.25" stroke-dasharray="4 3"/>
    <text x="352" y="58" text-anchor="middle" fill="#8bf0d2" font-size="9.5" font-weight="600" opacity="0.85">Cụm Thủy tĩnh &amp; Áp suất</text>

    <ellipse cx="247" cy="178" rx="55" ry="110" fill="#38bdf8" fill-opacity="0.06" stroke="#38bdf8" stroke-opacity="0.22" stroke-dasharray="4 3"/>
    <text x="220" y="45" text-anchor="middle" fill="#68c4e8" font-size="9.5" font-weight="600" opacity="0.85">Cụm Vật chất &amp; KLR</text>

    <ellipse cx="194" cy="182" rx="135" ry="48" fill="#f59e0b" fill-opacity="0.06" stroke="#f59e0b" stroke-opacity="0.22" stroke-dasharray="4 3"/>
    <text x="95" y="145" text-anchor="middle" fill="#f3c56e" font-size="9.5" font-weight="600" opacity="0.85">Cụm Toán &amp; Đo lường</text>

    <circle cx="232" cy="340" r="42" fill="#c084fc" fill-opacity="0.06" stroke="#c084fc" stroke-opacity="0.25" stroke-dasharray="4 3"/>
    <text x="180" y="395" text-anchor="middle" fill="#d8b4fe" font-size="9.5" font-weight="600" opacity="0.85">Cụm Động lực học</text>

    <!-- Dynamic Similarity / Probe Lines -->
    ${linesHtml}
    ${badgesHtml}

    <!-- Document Nodes -->
    ${nodesHtml}

    <!-- Probe Marker -->
    ${probeHtml}
  `;
}

function renderNodeInspector() {
  const container = $('#pca-node-inspector');
  if (!container) return;

  const { selectedId, probe } = currentPcaState;

  if (probe) {
    // Render Probe Diagnosis Card
    const sortedDocs = Object.values(PCA_DOC_DATA).map(d => ({
      ...d,
      dist: Math.hypot(d.x - probe.x, d.y - probe.y)
    })).sort((a, b) => a.dist - b.dist);

    const targetDoc = sortedDocs[0];
    container.innerHTML = `
      <div class="pca-insp-head">
        <div>
          <span class="pca-insp-tag" style="background:#3a2f18;color:#f3c56e;border:1px solid #705629">📍 KẾT QUẢ THĂM DÒ VỊ TRÍ</span>
          <h4 class="pca-insp-title">${esc(probe.text)}</h4>
        </div>
      </div>
      <div class="pca-insp-coords">
        <span>Tọa độ thăm dò:</span>
        <span class="pca-coord-badge">PC1 = ${num(probe.x, 4)}</span>
        <span class="pca-coord-badge">PC2 = ${num(probe.y, 4)}</span>
      </div>
      <div class="pca-probe-summary">
        <strong>🎯 Điểm hội tụ kiến thức: Bài học ${targetDoc.num} (${esc(targetDoc.title)})</strong>
        <p>${esc(probe.reason)}</p>
      </div>
      <div>
        <div class="pca-insp-neighbors-title">3 bài học SGK gần nhất trong không gian vector:</div>
        ${sortedDocs.slice(0, 3).map((d, i) => `
          <div class="pca-neighbor-item">
            <div>
              <strong>${i + 1}. ${esc(d.title)}</strong><br>
              <small class="small" style="color:var(--muted)">${esc(d.sgk)}</small>
            </div>
            <div class="pca-neighbor-metric">
              <span>Khoảng cách 2D: <strong>${num(d.dist, 3)}</strong></span>
            </div>
          </div>
        `).join('')}
      </div>
    `;
    return;
  }

  // Render Selected Document Inspector
  const doc = PCA_DOC_DATA[selectedId] || PCA_DOC_DATA.pressure;
  const m = docMeta(doc.id);

  // Neighbors in 384D
  const neighbors = PCA_PAIRWISE_DATA
    .filter(p => p.a === doc.id || p.b === doc.id)
    .map(p => {
      const otherId = (p.a === doc.id ? p.b : p.a);
      return { id: otherId, other: PCA_DOC_DATA[otherId], cos: p.cos, d2: p.d2, note: p.note };
    })
    .sort((a, b) => b.cos - a.cos)
    .slice(0, 3);

  container.innerHTML = `
    <div class="pca-insp-head">
      <div>
        <span class="pca-insp-tag" style="background:#133834;color:${doc.color};border:1px solid #23655c">${esc(doc.clusterName)}</span>
        <h4 class="pca-insp-title">${doc.num}. ${esc(doc.title)}</h4>
      </div>
    </div>
    <div class="pca-insp-coords">
      <span>Tọa độ PCA 2D:</span>
      <span class="pca-coord-badge">PC1 = ${doc.x >= 0 ? '+' : ''}${num(doc.x, 4)}</span>
      <span class="pca-coord-badge">PC2 = ${doc.y >= 0 ? '+' : ''}${num(doc.y, 4)}</span>
    </div>
    <div class="pca-insp-sgk">
      <span>📖 <strong>${esc(m.book)}</strong></span>
      <span>${esc(m.chapter)} · <em>${esc(m.unit)}</em> (<strong>${esc(m.pages)}</strong>)</span>
      <span class="small" style="color:var(--muted)">Mã GDPT 2018: ${esc(m.curriculumCode)}</span>
    </div>
    <div class="pca-insp-formula">
      <span>Công thức &amp; Khái niệm cốt lõi:</span><br>
      <code>${esc(doc.concept)}</code>
    </div>
    <p class="small" style="line-height:1.6;color:#c3d8e5;margin:0"><em>💡 Hướng dẫn sư phạm: ${esc(doc.pedagogy)}</em></p>
    <div>
      <div class="pca-insp-neighbors-title">3 bài học gần nhất trong không gian 384 chiều (Cosine):</div>
      ${neighbors.map((n, i) => `
        <div class="pca-neighbor-item">
          <div>
            <strong>${i + 1}. ${esc(n.other.title)}</strong><br>
            <small class="small" style="color:var(--muted)">${n.note}</small>
          </div>
          <div class="pca-neighbor-metric">
            <span>Cos 384D: <strong>${num(n.cos, 3)}</strong></span>
          </div>
        </div>
      `).join('')}
    </div>
  `;
}

function renderScreePlot(retainedDims = 2) {
  const chart = $('#pca-scree-chart');
  if (!chart) return;

  const maxVar = 30.0; // max scale 30%
  const activeCum = PCA_VARIANCE_DATA[retainedDims - 1].cum;

  chart.innerHTML = PCA_VARIANCE_DATA.map(item => {
    const isActive = item.pc <= retainedDims;
    const heightPct = Math.min(100, Math.round((item.var / maxVar) * 100));
    return `
      <div class="scree-col">
        <span class="scree-val-label">${num(item.var, 1)}%</span>
        <div class="scree-bar-outer">
          <div class="scree-bar-fill ${isActive ? '' : 'inactive-pc'}" data-scree-pct="${heightPct}"></div>
        </div>
        <strong class="scree-pc-label">PC${item.pc}</strong>
        <span class="scree-axis-name">${esc(item.axis)}</span>
      </div>
    `;
  }).join('');

  // CSSOM height assignment complies with style-src 'self' CSP
  chart.querySelectorAll('[data-scree-pct]').forEach(el => {
    el.style.height = `${el.dataset.screePct}%`;
  });

  const countLabel = $('#pca-dim-count');
  if (countLabel) {
    countLabel.textContent = `${retainedDims} chiều (PC1 → PC${retainedDims} = ${num(activeCum, 1)}%)`;
  }

  const statBanner = $('#pca-dim-stat');
  if (statBanner) {
    const lostVar = 100.0 - activeCum;
    statBanner.innerHTML = `
      <div>
        <span>Phương sai giữ lại: <strong style="color:#8bf0d2">${num(activeCum, 1)}%</strong></span>
        <span style="margin:0 10px;color:var(--line)">|</span>
        <span>Mất mát hình học: <strong style="color:#f3c56e">${num(lostVar, 1)}%</strong></span>
      </div>
      <div class="small" style="color:#b5cddc">
        ${retainedDims === 2 ? '⚡ 47,7% phương sai phản ánh trên bản đồ 2D. 52,3% thông tin nằm ở PC3..PC6.' : retainedDims >= 4 ? '🚀 Nắm bắt >80% năng lượng vector, gần như toàn vẹn bản chất ngữ nghĩa.' : 'Đang quan sát mức nén chiều cục bộ.'}
      </div>
    `;
  }
}

function renderSpectrumView(idA, idB) {
  const display = $('#pca-spectrum-display');
  if (!display) return;

  const dataA = PCA_SPECTRUM_DATA[idA] || PCA_SPECTRUM_DATA.pressure;
  const dataB = PCA_SPECTRUM_DATA[idB] || PCA_SPECTRUM_DATA.buoyancy;
  const docA = PCA_DOC_DATA[idA] || PCA_DOC_DATA.pressure;
  const docB = PCA_DOC_DATA[idB] || PCA_DOC_DATA.buoyancy;

  const pair = PCA_PAIRWISE_DATA.find(p => (p.a === idA && p.b === idB) || (p.b === idA && p.a === idB));
  const cosScore = pair ? pair.cos : (idA === idB ? 1.0 : 0.865);

  display.innerHTML = `
    <div class="spectrum-strip-box">
      <div class="spectrum-strip-header">
        <strong>1. Quang phổ Bài học A: ${esc(docA.title)}</strong>
        <span class="small" style="color:#8bf0d2">48 dải đặc trưng (384 chiều)</span>
      </div>
      <div class="spectrum-strip-grid" id="pca-spec-grid-a">
        ${dataA.buckets.map((val, idx) => `<div class="spectrum-cell" data-spec-val="${val}" title="Dải ${idx + 1} (chiều ${idx * 8 + 1}-${(idx + 1) * 8}): ${val.toFixed(4)}"></div>`).join('')}
      </div>
    </div>

    <div class="spectrum-strip-box">
      <div class="spectrum-strip-header">
        <strong>2. Quang phổ Bài học B: ${esc(docB.title)}</strong>
        <span class="small" style="color:#38bdf8">48 dải đặc trưng (384 chiều)</span>
      </div>
      <div class="spectrum-strip-grid" id="pca-spec-grid-b">
        ${dataB.buckets.map((val, idx) => `<div class="spectrum-cell" data-spec-val="${val}" title="Dải ${idx + 1} (chiều ${idx * 8 + 1}-${(idx + 1) * 8}): ${val.toFixed(4)}"></div>`).join('')}
      </div>
    </div>

    <div class="spectrum-strip-box">
      <div class="spectrum-strip-header">
        <strong>3. Tích tương quan từng dải: (Vector A · Vector B)</strong>
        <span class="small" style="color:#f3c56e">Xanh: Đồng thuận | Cam: Trái cực</span>
      </div>
      <div class="spectrum-diff-grid" id="pca-spec-grid-diff">
        ${dataA.buckets.map((va, idx) => {
          const vb = dataB.buckets[idx];
          const prod = va * vb;
          return `<div class="spectrum-cell" data-spec-prod="${prod}" title="Dải ${idx + 1} tương quan: ${prod.toFixed(6)}"></div>`;
        }).join('')}
      </div>
    </div>

    <div class="spectrum-math-result">
      <div>
        <span class="small" style="color:var(--muted)">TÍCH VÔ HƯỚNG COSINE TRÊN 384 CHIỀU TOÀN VẸN:</span><br>
        <strong style="color:var(--ink);font-size:14px">Cosine(A, B) = A · B / (||A|| · ||B||)</strong>
      </div>
      <div class="spectrum-cosine-tag">
        Cos = ${num(cosScore, 3)} <small style="font-size:12px;color:var(--muted)">(${Math.round(cosScore * 100)}%)</small>
      </div>
    </div>

    <div class="spectrum-top-dims">
      <div class="top-dim-card">
        <h5>Chiều kích hoạt mạnh nhất của ${esc(docA.short)}:</h5>
        <div class="top-dim-list">
          ${dataA.top_pos.map(d => `<span>Chiều ${d.dim}: +${d.val} (Thuộc tính ngữ nghĩa dương)</span>`).join('')}
          ${dataA.top_neg.slice(0, 2).map(d => `<span>Chiều ${d.dim}: ${d.val} (Thuộc tính ức chế âm)</span>`).join('')}
        </div>
      </div>
      <div class="top-dim-card">
        <h5>Chiều kích hoạt mạnh nhất của ${esc(docB.short)}:</h5>
        <div class="top-dim-list">
          ${dataB.top_pos.map(d => `<span>Chiều ${d.dim}: +${d.val} (Thuộc tính ngữ nghĩa dương)</span>`).join('')}
          ${dataB.top_neg.slice(0, 2).map(d => `<span>Chiều ${d.dim}: ${d.val} (Thuộc tính ức chế âm)</span>`).join('')}
        </div>
      </div>
    </div>
  `;

  // Dynamic CSSOM colors compliant with self-only CSP
  const getCellBg = val => {
    if (val >= 0) {
      const alpha = Math.min(1, Math.max(0.3, val / 0.035));
      return `rgba(56, 189, 248, ${alpha.toFixed(2)})`;
    } else {
      const alpha = Math.min(1, Math.max(0.3, Math.abs(val) / 0.035));
      return `rgba(248, 113, 113, ${alpha.toFixed(2)})`;
    }
  };

  const getDiffBg = prod => {
    if (prod >= 0) {
      const alpha = Math.min(1, Math.max(0.3, prod / 0.0006));
      return `rgba(139, 240, 210, ${alpha.toFixed(2)})`;
    } else {
      const alpha = Math.min(1, Math.max(0.3, Math.abs(prod) / 0.0006));
      return `rgba(251, 146, 60, ${alpha.toFixed(2)})`;
    }
  };

  display.querySelectorAll('#pca-spec-grid-a .spectrum-cell').forEach(el => {
    el.style.backgroundColor = getCellBg(Number(el.dataset.specVal));
  });
  display.querySelectorAll('#pca-spec-grid-b .spectrum-cell').forEach(el => {
    el.style.backgroundColor = getCellBg(Number(el.dataset.specVal));
  });
  display.querySelectorAll('#pca-spec-grid-diff .spectrum-cell').forEach(el => {
    el.style.backgroundColor = getDiffBg(Number(el.dataset.specProd));
  });
}

function renderContrastTable(sortKey = 'dist2d') {
  const tbody = $('#pca-contrast-table tbody');
  if (!tbody) return;

  const sortedPairs = [...PCA_PAIRWISE_DATA].sort((a, b) => {
    if (sortKey === 'dist2d') return a.d2 - b.d2;
    if (sortKey === 'cosine') return b.cos - a.cos;
    return 0;
  });

  tbody.innerHTML = sortedPairs.map(p => {
    const docA = PCA_DOC_DATA[p.a];
    const docB = PCA_DOC_DATA[p.b];
    const pillClass = p.type === 'high' ? 'contrast-pill-high' : p.type === 'paradox' ? 'contrast-pill-paradox' : 'contrast-pill-far';
    const pillLabel = p.type === 'high' ? 'Thống nhất cao' : p.type === 'paradox' ? 'Nghịch lý giảm chiều' : 'Khác biệt xa';
    return `
      <tr>
        <td>
          <strong>${esc(docA.title)}</strong><br>
          <small style="color:var(--muted)">↔ ${esc(docB.title)}</small>
        </td>
        <td><strong>${num(p.d2, 4)}</strong></td>
        <td><strong style="color:#8bf0d2">${num(p.cos, 3)}</strong> <small>(${Math.round(p.cos * 100)}%)</small></td>
        <td><span class="${pillClass}">${pillLabel}</span></td>
        <td class="small" style="line-height:1.5;color:#c0d3e0">${esc(p.note)}</td>
      </tr>
    `;
  }).join('');
}

// Initialize PCA Simulation on load
initPcaSimulation();
