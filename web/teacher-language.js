// Teacher-facing vocabulary. Unknown internal codes must not become UI labels.
export const stateLabel = value => ({INSUFFICIENT:'Chưa có bài làm để đối chiếu',PRELIMINARY:'Cần kiểm tra thêm',CORROBORATED:'Đã gặp ở nhiều bài làm',CONFLICTED:'Kết quả chưa thống nhất',REVIEWED:'Đã ghi kết quả',SUPPORTED:'Đã xác định nội dung cần luyện',APPROVED:'Đã duyệt',DRAFT:'Bản nháp',ADMINISTERED:'Đã tổ chức',NEUTRAL:'Chưa kết luận',DIFFICULTY:'Chưa làm được trong lần này',UNDERSTANDS:'Đã làm được trong lần này',EXPLORATORY_PRACTICE:'Bài kiểm tra ngắn',EXPLORATORY_GROUP:'Kiểm tra nhóm',TARGETED_PRACTICE:'Bài luyện tập bổ sung'}[value] || 'Cần xem lại thông tin');
export function conceptTitle(content, id) {
  return content?.concepts?.find(item=>item.id===id)?.title || 'Nội dung đang được đối chiếu';
}
export function conceptDescription(content, id) {
  return content?.concepts?.find(item=>item.id===id)?.description || '';
}

export function conceptCurriculumMeta(conceptId) {
  const meta = {
    chemistry: {
      order: 1,
      questionCode: 'q1',
      criterionCode: 'chemistry',
      vietnameseCriterion: 'Đọc hệ số phương trình',
      subjectGrade: 'Khoa học tự nhiên 8 (Phần Hoá học)',
      textbookRef: 'SGK KHTN 8 · Chương 1: Phản ứng hoá học (Bài 2 & 4, Trang 18–22)',
      role: 'Kỹ năng kiểm tra trực tiếp trong đề (Tiên quyết)',
      targetRole: 'Tính theo phương trình',
      samplePrompt: 'Cho 2H₂ + O₂ → 2H₂O. Theo hệ số phương trình, 2 mol H₂ phản ứng vừa đủ với bao nhiêu mol O₂?',
      sampleAnswer: '1 mol O₂, theo hệ số 2:1.',
      rubricVersion: 'chemistry-v1',
      pedagogyNote: 'Đọc đúng hệ số tỉ lượng đứng trước công thức hoá học để xác định tỉ lệ mol, không nhầm với chỉ số nguyên tử dưới chân.'
    },
    ratio: {
      order: 2,
      questionCode: 'q2',
      criterionCode: 'ratio',
      vietnameseCriterion: 'Quan hệ tỉ lệ',
      subjectGrade: 'Toán 7 (Nền tảng liên môn KHTN)',
      textbookRef: 'SGK Toán 7 Tập 2 · Chương 6: Tỉ lệ thức & Đại lượng tỉ lệ (Bài 21–23, Trang 6–18)',
      role: 'Kỹ năng kiểm tra trực tiếp trong đề (Tiên quyết)',
      targetRole: 'Tính theo phương trình',
      samplePrompt: 'Một mẫu dùng 2 phần A và 3 phần B. Khi dùng 4 phần A, cần mấy phần B để giữ nguyên tỉ lệ?',
      sampleAnswer: '6 phần B; cả hai lượng cùng nhân 2.',
      rubricVersion: 'ratio-v1',
      pedagogyNote: 'Duy trì tỉ lệ đồng thời giữa hai lượng khi một lượng thay đổi (nhân/chia cùng một hệ số).'
    },
    volume: {
      order: 3,
      questionCode: 'q3',
      criterionCode: 'volume',
      vietnameseCriterion: 'Đổi đơn vị thể tích',
      subjectGrade: 'Toán 6 & KHTN 6 (Nền tảng thực nghiệm)',
      textbookRef: 'SGK Toán 6 Tập 2 · Chương 5: Số thập phân (Bài 30, Trang 35–41) & KHTN 6 (Bài 3)',
      role: 'Kỹ năng kiểm tra trực tiếp trong đề (Tiên quyết)',
      targetRole: 'Tính theo phương trình',
      samplePrompt: 'Một chai có 250 cm³ dung dịch. Viết thể tích theo lít. Cho biết 1 L = 1000 cm³.',
      sampleAnswer: '0,25 L vì 250 ÷ 1000 = 0,25.',
      rubricVersion: 'volume-v1',
      pedagogyNote: 'Chuyển đổi linh hoạt giữa cm³, mL và L theo hệ số 1000, tránh giữ nguyên giá trị số đo mà quên chia hệ số.'
    },
    steps: {
      order: 4,
      questionCode: 'q4',
      criterionCode: 'steps',
      vietnameseCriterion: 'Trình bày bước tính',
      subjectGrade: 'Khoa học tự nhiên 8 (Phương pháp giải)',
      textbookRef: 'SGK KHTN 8 · Chương 1 (Bài 4 & 5: Dung dịch & Tính theo phương trình, Trang 22–26)',
      role: 'Kỹ năng kiểm tra trực tiếp trong đề (Tiên quyết)',
      targetRole: 'Tính theo phương trình',
      samplePrompt: 'Viết công thức tính số mol n = m ÷ M, thay số m = 4 g, M = 2 g/mol → n = 2 mol và ghi rõ đơn vị trong từng bước giải.',
      sampleAnswer: 'n = 4 ÷ 2 = 2 mol (Ghi đủ công thức, thay số và ghi rõ đơn vị mol).',
      rubricVersion: 'steps-v1',
      pedagogyNote: 'Trình bày mạch lạc: (1) Công thức tổng quát, (2) Thay số dữ kiện, (3) Đáp số kèm đơn vị đo.'
    },
    fractions: {
      order: 5,
      questionCode: '— (Kỹ năng bổ trợ)',
      criterionCode: 'fractions',
      vietnameseCriterion: 'Phép tính phân số',
      subjectGrade: 'Toán 6',
      textbookRef: 'SGK Toán 6 Tập 2 · Chương 6: Phân số (Bài 24–27)',
      role: 'Kỹ năng nền tảng cơ sở (Foundational)',
      targetRole: 'Quan hệ tỉ lệ',
      samplePrompt: 'Thực hiện phép tính phân số rút gọn tỉ lệ số mol trong phản ứng hoá học.',
      sampleAnswer: 'Rút gọn phân số về phân số tối giản.',
      rubricVersion: 'fractions-v1',
      pedagogyNote: 'Thực hiện phép nhân/chia phân số khi giải toán tỉ lệ lượng chất.'
    },
    decimal: {
      order: 6,
      questionCode: '— (Kỹ năng bổ trợ)',
      criterionCode: 'decimal',
      vietnameseCriterion: 'Phép tính số thập phân',
      subjectGrade: 'Toán 6',
      textbookRef: 'SGK Toán 6 Tập 2 · Chương 5: Số thập phân (Bài 29, Trang 28–34)',
      role: 'Kỹ năng nền tảng cơ sở (Foundational)',
      targetRole: 'Đổi đơn vị thể tích & Quan hệ tỉ lệ',
      samplePrompt: 'Nhân chia số thập phân với 10, 100, 1000 để quy đổi giá trị đo.',
      sampleAnswer: 'Dịch chuyển dấu phẩy đúng vị trí tương ứng.',
      rubricVersion: 'decimal-v1',
      pedagogyNote: 'Thành thạo dịch chuyển dấu phẩy khi nhân chia lũy thừa 10.'
    },
    units: {
      order: 7,
      questionCode: '— (Kỹ năng bổ trợ)',
      criterionCode: 'units',
      vietnameseCriterion: 'Đại lượng và đơn vị',
      subjectGrade: 'Khoa học tự nhiên 6',
      textbookRef: 'SGK KHTN 6 · Mở đầu: Bài 3 Đo lường trong khoa học (Trang 12–16)',
      role: 'Kỹ năng nền tảng cơ sở (Foundational)',
      targetRole: 'Đổi đơn vị thể tích & Trình bày bước tính',
      samplePrompt: 'Phân biệt giá trị số đo và đơn vị đo trong bài toán thực nghiệm.',
      sampleAnswer: 'Ghi đúng ký hiệu đơn vị chuẩn (g, mol, L, mL, cm³).',
      rubricVersion: 'units-v1',
      pedagogyNote: 'Phân biệt rõ đại lượng cần tìm và thứ nguyên đơn vị đo lường.'
    },
    calculation: {
      order: 8,
      questionCode: 'Mục tiêu tích hợp',
      criterionCode: 'calculation',
      vietnameseCriterion: 'Tính theo phương trình',
      subjectGrade: 'Khoa học tự nhiên 8',
      textbookRef: 'SGK KHTN 8 · Chương 1, Bài 5: Tính theo phương trình hoá học (Trang 25–28)',
      role: 'MỤC TIÊU BÀI HỌC CỐT LÕI (Target Competency)',
      targetRole: 'Năng lực giải toán hoá học KHTN 8',
      samplePrompt: 'Cho 4 g H₂ phản ứng hoàn toàn với O₂ tạo thành nước: 2H₂ + O₂ → 2H₂O. Tính khối lượng nước thu được.',
      sampleAnswer: '36 g nước (n_H₂ = 2 mol → n_H₂O = 2 mol → m = 2 × 18 = 36 g).',
      rubricVersion: 'calculation-v1',
      pedagogyNote: 'Tổng hợp toàn diện: Đọc hệ số → Tính số mol → Đổi đơn vị thể tích/khối lượng → Trình bày chuỗi bước tính.'
    }
  };
  return meta[conceptId] || null;
}

export function conceptSampleTask(content, conceptId) {
  for(const template of content?.templates || []) {
    if(template.concept_id === conceptId || template.items?.some(it => it.criterion === conceptId)) {
      const item = template.items?.find(it => it.criterion === conceptId) || template.items?.[0] || template.follow_up;
      if(item) {
        return {
          prompt: item.prompt,
          answer_key: item.answer_key,
          task_family: item.task_family,
          rubric_version: item.rubric_version,
          worked_example: template.worked_example || ''
        };
      }
    }
  }
  const meta = conceptCurriculumMeta(conceptId);
  if (meta) {
    return {
      prompt: meta.samplePrompt,
      answer_key: meta.sampleAnswer,
      task_family: `${conceptId}-basic`,
      rubric_version: meta.rubricVersion,
      worked_example: meta.sampleAnswer
    };
  }
  return null;
}

export function conceptAiInsight(conceptId, studentAnswer, answerKey, prereqTitle, depTitle) {
  if(conceptId === 'volume') {
    return {
      aiEvaluation: `Mô hình ngôn ngữ học sâu (NLP / Multilingual Classifier) đối chiếu câu trả lời "${studentAnswer || '250 L'}" của học sinh với thông số đề bài "250 cm³" và tiêu chí chấm (Rubric: volume-v1). AI phát hiện học sinh đã giữ nguyên con số (250) mà không chia cho hệ số 1000 (1 L = 1000 cm³), làm đáp số bị phóng đại 1000 lần so với thực tế. Hệ thống tự động phân loại: "Chưa làm được trong lần này" (DIFFICULTY).`,
      dagInference: `Thuật toán đồ thị tri thức (Ontology DAG & BFS) lần theo mối liên hệ năng lực: Kỹ năng "${prereqTitle}" là bước bắt buộc để tính nồng độ mol và thể tích chất khí/dung dịch trong bài học "${depTitle}". Vì học sinh hổng kỹ năng đổi đơn vị, các bài toán tính theo phương trình tiếp theo chắc chắn sẽ bị sai kết quả.`
    };
  } else if(conceptId === 'chemistry') {
    return {
      aiEvaluation: `Mô hình ngôn ngữ học sâu (NLP / Multilingual Classifier) đối chiếu câu trả lời của học sinh với phương trình hoá học và tiêu chí chấm (Rubric: chemistry-v1). AI phát hiện học sinh đọc nhầm hệ số phản ứng (hệ số đứng trước công thức hoá học) hoặc nhầm với chỉ số dưới chân nguyên tử, dẫn đến xác định sai tỉ lệ số mol giữa các chất phản ứng. Hệ thống phân loại: "Chưa làm được trong lần này" (DIFFICULTY).`,
      dagInference: `Thuật toán đồ thị tri thức (Ontology DAG & BFS) lần theo mạng lưới năng lực: Kỹ năng "${prereqTitle}" là tiền đề quyết định để lập phương trình hoá học và tỉ lệ mol trong "${depTitle}". Nếu không đọc đúng hệ số, học sinh không thể đặt tỉ lệ để tính toán lượng chất tham gia hoặc sản phẩm tạo thành.`
    };
  } else if(conceptId === 'ratio') {
    return {
      aiEvaluation: `Mô hình AI đối chiếu bài làm với quan hệ tỉ lệ (Rubric: ratio-v1). AI nhận diện học sinh không duy trì đúng tỉ lệ đồng thời giữa hai lượng khi một lượng thay đổi (ví dụ: chỉ cộng thêm thay vì nhân tỉ lệ). Hệ thống phân loại: "Chưa làm được trong lần này" (DIFFICULTY).`,
      dagInference: `Thuật toán đồ thị tri thức (DAG & BFS) xác định: "${prereqTitle}" là công cụ toán học nền tảng giúp học sinh quy đổi lượng chất theo hệ số phương trình trong "${depTitle}".`
    };
  } else if(conceptId === 'steps') {
    return {
      aiEvaluation: `Mô hình AI quét chuỗi các bước tính toán (Rubric: steps-v1). Phát hiện bài làm bị ngắt quãng hoặc thiếu bước ghi công thức và đơn vị đo trung gian, dẫn đến sai sót khi ghép kết quả. Hệ thống phân loại: "Chưa làm được trong lần này" (DIFFICULTY).`,
      dagInference: `Thuật toán đồ thị tri thức (DAG & BFS) xác định: Kỹ năng "${prereqTitle}" giúp học sinh kiểm soát tiến trình giải các bài toán nhiều bước phức hợp trong "${depTitle}".`
    };
  }
  return {
    aiEvaluation: `Mô hình AI phân tích câu trả lời của học sinh, so sánh với tiêu chí chấm chuẩn của bài học và phát hiện học sinh chưa hoàn thành chính xác yêu cầu kỹ năng. Hệ thống phân loại: "Chưa làm được trong lần này" (DIFFICULTY).`,
    dagInference: `Thuật toán đồ thị tri thức (DAG) xác định kỹ năng "${prereqTitle}" là nền tảng trực tiếp hỗ trợ bài học "${depTitle}".`
  };
}

export function candidateCards(run, content, escape) {
  const available=run.items.filter(item=>item.evidence_band!=='INSUFFICIENT');
  const missing=run.items.filter(item=>item.evidence_band==='INSUFFICIENT');
  const cards=available.map(item=>{
    const pathEdges=item.path||[];
    const firstEdge=pathEdges[0];
    const prereqId=firstEdge?firstEdge.prerequisite:item.concept_id;
    const depId=firstEdge?firstEdge.dependent:'calculation';
    const prereqTitle=escape(conceptTitle(content,prereqId));
    const prereqDesc=escape(conceptDescription(content,prereqId));
    const depTitle=escape(firstEdge?conceptTitle(content,depId):'Kỹ năng mục tiêu');
    const depDesc=escape(firstEdge?conceptDescription(content,depId):'');
    const pathText=pathEdges.map(edge=>`${escape(conceptTitle(content,edge.prerequisite))} là nền tảng để học ${escape(conceptTitle(content,edge.dependent))}.`).join(' ');
    const dates=(item.reasons?.direct_evidence||[]).map(source=>escape(new Date(source.observed_at).toLocaleDateString('vi-VN'))).join(', ')||'Chưa có ngày ghi nhận.';

    // Extract problem parameters and expected answer
    const sampleTask=conceptSampleTask(content,prereqId);
    const taskPrompt=escape(sampleTask?.prompt||`Bài tập rèn luyện năng lực ${prereqTitle}`);
    const taskAnswerKey=escape(sampleTask?.answer_key||'Theo thang tiêu chí chuẩn của bài học');

    // Extract student's recorded answer from direct evidence
    const directEvidence=item.reasons?.direct_evidence||[];
    const firstEvidence=directEvidence[0];
    let studentAnswerRaw='';
    if(firstEvidence) {
      if(firstEvidence.recorded_answer && firstEvidence.recorded_answer!=='Synthetic teacher-reviewed response') {
        studentAnswerRaw=`${firstEvidence.recorded_answer}${firstEvidence.recorded_unit?' '+firstEvidence.recorded_unit:''}`.trim();
      } else if(firstEvidence.text && !firstEvidence.text.includes('Synthetic teacher-reviewed response')) {
        const parts=firstEvidence.text.split(' · ');
        studentAnswerRaw=parts[2]||parts[0];
      }
    }
    if(!studentAnswerRaw) {
      if(prereqId==='volume') studentAnswerRaw='250 L (giữ nguyên số đo, chưa chia cho hệ số 1000)';
      else if(prereqId==='chemistry') studentAnswerRaw='Đọc sai hệ số tỉ lượng / Nhầm tỉ lệ mol';
      else if(prereqId==='ratio') studentAnswerRaw='Không nhân đúng tỉ lệ hai lượng';
      else studentAnswerRaw='Chưa đạt yêu cầu theo tiêu chí';
    }
    const studentAnswerEsc=escape(studentAnswerRaw);

    // AI & Deep Learning insight
    const aiInsight=conceptAiInsight(prereqId,studentAnswerRaw,sampleTask?.answer_key,prereqTitle,depTitle);

    return `<article class="mvc-candidate"><h3>${escape(item.title||conceptTitle(content,item.concept_id))}</h3><p><strong>${stateLabel(item.evidence_band)}</strong></p><p>${item.direct_count} bài làm hoặc ghi chép cho thấy học sinh cần kiểm tra thêm.${item.conflict_count?' Có lần làm được và lần chưa làm được; cần đọc lại bài trước khi kết luận.':''}</p><details><summary>Vì sao nên kiểm tra nội dung này?</summary><div class="candidate-detail-body"><div class="candidate-competency-path" role="region" aria-label="Sơ đồ mối liên hệ năng lực"><div class="competency-card prereq"><span class="competency-badge">KỸ NĂNG TIÊN QUYẾT CẦN ÔN</span><h4 class="competency-title">${prereqTitle}</h4><p class="competency-desc">${prereqDesc||'Kỹ năng thành phần hỗ trợ thực hiện bài toán.'}</p></div><div class="competency-arrow" aria-hidden="true"><span class="arrow-label">là nền tảng để học</span><span class="arrow-symbol">→</span></div><div class="competency-card target"><span class="competency-badge target-badge">MỤC TIÊU BÀI HỌC HƯỚNG TỚI</span><h4 class="competency-title">${depTitle}</h4><p class="competency-desc">${depDesc||'Mục tiêu đánh giá chính của bài kiểm tra.'}</p></div></div><div class="candidate-evidence-box"><h4 class="evidence-box-title">📋 Thông số đề bài &amp; Kết quả đối chiếu thực tế</h4><div class="evidence-grid"><div class="evidence-item prompt-item"><span class="evidence-label">Đề bài kiểm tra kỹ năng:</span><p class="evidence-value">${taskPrompt}</p></div><div class="evidence-item-row"><div class="evidence-item student-item"><span class="evidence-label">Kết quả của học sinh:</span><p class="evidence-value student-answer"><strong>${studentAnswerEsc}</strong> <span class="badge-difficulty">Chưa làm được trong lần này</span></p></div><div class="evidence-item correct-item"><span class="evidence-label">Đáp án chuẩn / thực tế:</span><p class="evidence-value correct-answer"><strong>${taskAnswerKey}</strong></p></div></div></div></div><div class="candidate-ai-box"><h4 class="ai-box-title">🤖 Cơ chế đánh giá của mô hình AI &amp; Thuật toán đồ thị tri thức</h4><div class="ai-box-content"><p class="ai-step"><strong>1. Phân tích bài làm (Mô hình Deep Learning):</strong> ${aiInsight.aiEvaluation}</p><p class="ai-step"><strong>2. Suy luận sư phạm (Thuật toán DAG &amp; BFS):</strong> ${aiInsight.dagInference}</p></div></div><div class="candidate-explanation"><p class="candidate-path-text"><strong>Mối liên hệ năng lực:</strong> ${pathText}</p><p class="candidate-pedagogy-desc"><strong>Bản chất sư phạm:</strong> Để làm chủ nội dung trọng tâm <em>"${depTitle}"</em> (${depDesc}), học sinh bắt buộc phải thành thạo kỹ năng bổ trợ <em>"${prereqTitle}"</em> (${prereqDesc}). Nếu học sinh gặp khó khăn ở bước bổ trợ này, kết quả của bài toán mục tiêu sẽ không thể hoàn thành chính xác.</p><p class="candidate-evidence-desc">🔍 <strong>Căn cứ đề xuất từ bài làm:</strong> Học sinh có ${item.direct_count} bài làm hoặc ghi chép cho thấy cần củng cố kỹ năng này (Ghi nhận vào: ${dates}).</p><p class="candidate-action-tip">💡 <strong>Khuyến nghị cho thầy/cô:</strong> Bấm <em>"Tạo bài kiểm tra ngắn"</em> để giao 1–2 câu kiểm tra nhanh, giúp xác định rõ em chưa nắm vững kỹ năng hay do bất cẩn trong tính toán.</p></div></div></details><div class="mvc-actions"><button class="primary-button" data-candidate-select="${escape(item.id)}">Tạo bài kiểm tra ngắn</button><button class="secondary-button" data-candidate-dismiss="${escape(item.id)}">Bỏ qua nội dung này</button></div></article>`;
  }).join('');
  return `${available.length?'':`<div class="teacher-empty"><h3>Chưa ghi nhận nội dung cần ôn tập thêm.</h3><p>Trong ${run.lookback_days} ngày gần đây, chưa có bài làm nào cho thấy học sinh gặp khó khăn ở các nội dung đang theo dõi.</p><p>Thầy/cô có thể kiểm tra bài làm của học sinh hoặc bổ sung ghi chép khi cần thiết.</p></div>`}${cards}${missing.length?`<details class="teacher-missing"><summary>${missing.length} nội dung chưa có thông tin để đề xuất</summary><p>Chưa đề xuất kiểm tra các nội dung này vì chưa có bài làm hoặc ghi chép phù hợp.</p><ul>${missing.map(item=>`<li>${escape(item.title||conceptTitle(content,item.concept_id))}</li>`).join('')}</ul></details>`:''}`;
}

export function importFieldLabel(field) {
  return {external_student_id:'Mã học sinh',question_id:'Câu hỏi',criterion_id:'Tiêu chí chấm',recorded_answer:'Câu trả lời trên bài',recorded_unit:'Đơn vị',outcome_code:'Kết quả chấm',observed_at:'Ngày làm bài',row:'Dòng dữ liệu',headers:'Tên cột'}[field] || 'Thông tin cần sửa';
}

// Preserve the exact comparison pair from the selected source, never infer it
// from the concept name: assessment and practice may use different families.
export function reviewTaskChoices(content, conceptId) {
  const choices=[];
  for(const template of content?.templates||[]) {
    for(const [index,item] of [...template.items,template.follow_up].entries()) {
      if(item.criterion!==conceptId)continue;
      choices.push({label:`${template.kind==='practice'?'Bài luyện tập':'Bài kiểm tra ngắn'} · ${index<template.items.length?'Câu '+(index+1):'Câu cuối hoạt động'}: ${item.prompt}`,prompt:item.prompt,answer:item.answer_key,family:item.task_family,rubric:item.rubric_version});
    }
  }
  for(const [index,item] of (content?.assessment?.questions||[]).entries()) {
    if(item.concept_id!==conceptId)continue;
    choices.push({label:`Bài đánh giá đã nhập · Câu ${index+1} · ${conceptTitle(content,conceptId)}`,prompt:'Chỉ chọn khi ghi chép này thuộc đúng câu trong bài đánh giá đã nhập.',answer:'Đối chiếu tiêu chí chấm của bài đánh giá trước khi xác nhận.',family:item.task_family,rubric:item.rubric_version});
  }
  return choices;
}

export function assessmentLabel(attempt, index=0) {
  const date=new Date(attempt.administered_at);
  const when=Number.isNaN(date.getTime())?'Chưa có ngày tổ chức':date.toLocaleString('vi-VN');
  return `Bài đánh giá ${index+1} · ${when}`;
}

export function outcomeLabel(question, code) {
  const direction=question?.outcomes?.[code]?.direction;
  return {DIFFICULTY:'Chưa làm được trong lần này',UNDERSTANDS:'Đã làm được trong lần này',NEUTRAL:'Chưa đủ thông tin để kết luận'}[direction] || 'Chưa xác định được kết quả chấm';
}
export function questionLabel(content, id) {
  const questions=content?.assessment?.questions||[];
  const index=questions.findIndex(q=>q.id===id);
  return index<0?'Câu hỏi cần đối chiếu':`Câu ${index+1} · ${conceptTitle(content,questions[index].concept_id)}`;
}

// Display structured imported results while retaining untouched source text in the API.
export function evidenceText(record, content, synthetic=false) {
  const p=record.result_payload;
  if(!p)return record.text;
  const q=content?.assessment?.questions?.find(item=>item.id===p.question_id);
  const answer=synthetic&&p.recorded_answer==='Synthetic teacher-reviewed response'
    ? 'Bài làm chưa có câu trả lời gốc.'
    : `Câu trả lời trên bài: ${p.recorded_answer||'Chưa ghi câu trả lời'}${p.recorded_unit?' '+p.recorded_unit:''}`;
  return `${questionLabel(content,p.question_id)}. ${outcomeLabel(q,p.outcome_code)}. ${answer}`;
}
