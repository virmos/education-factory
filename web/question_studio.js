import { $, api, boot, el, getSession, guarded } from '/assessment.js';
import { criterionPolicy } from '/criterion_policy.js';

let editing = null;
let conceptCatalog = [];
let rubricPolicy = {};

function fillConceptPicker(select, selected = '') {
  select.replaceChildren();
  const empty = el('option', 'Chưa ánh xạ tiêu chí'); empty.value = ''; select.append(empty);
  for (const concept of conceptCatalog.filter(item => item.status !== 'RETIRED')) {
    const option = el('option', `${concept.name} · ${concept.concept_id}`);
    option.value = concept.concept_id; select.append(option);
  }
  const current = conceptCatalog.some(concept => concept.concept_id === selected && concept.status !== 'RETIRED');
  if (selected && !current) {
    const historical = el('option', `${selected} · không có trong danh mục hiện tại`);
    historical.value = selected; historical.disabled = true; select.append(historical);
  }
  select.value = selected;
}

const blueprintTotal = $('#bp-total');
if (blueprintTotal) {
  blueprintTotal.setAttribute('role', 'status');
  blueprintTotal.setAttribute('aria-live', 'polite');
}

function criterionBlock(index, value = {}) {
  const wrap = el('div', '', 'criterion');
  wrap.dataset.criterion = index;
  wrap.originalCriterion = value;
  const id = el('input');
  id.value = value.id || `crit_${index + 1}`;
  const name = el('input');
  name.value = value.name || '';
  const points = el('input');
  points.type = 'number';
  points.min = '0.5';
  points.max = '50';
  points.step = '0.5';
  points.value = value.max_points ?? 2;
  const description = el('input');
  description.value = value.description || '';
  const exemplars = el('input');
  exemplars.value = (value.benchmark_exemplars || []).join(' | ');
  const mappedConcept = el('select');
  fillConceptPicker(mappedConcept, value.concept_id || '');
  const mappingVersion = el('input');
  mappingVersion.type = 'number';
  mappingVersion.min = '1';
  const selectedCatalog = conceptCatalog.find(concept => concept.concept_id === (value.concept_id || ''));
  mappingVersion.value = value.mapping_version || selectedCatalog?.mapping_version || 1;
  mappedConcept.addEventListener('change', () => {
    const current = conceptCatalog.find(concept => concept.concept_id === mappedConcept.value);
    if (current?.mapping_version) mappingVersion.value = current.mapping_version;
  });
  const skill = el('input');
  skill.value = value.skill_id || value.id || '';
  const rows = [['Khái niệm tiêu chí', mappedConcept], ['Phiên bản ánh xạ', mappingVersion], ['Kỹ năng so sánh', skill], ['Mã', id], ['Tên tiêu chí', name], ['Điểm tối đa', points], ['Mô tả', description], ['Mẫu đạt (phân cách |)', exemplars]];
  for (const [label, field] of rows) {
    field.dataset.field = label;
    const box = el('label', label, 'field');
    box.append(field);
    wrap.append(box);
  }
  wrap.policyEditor = criterionPolicy(value);
  wrap.append(wrap.policyEditor.element);
  return wrap;
}

function addCriterion(value) {
  const root = $('#criteria');
  root.append(criterionBlock(root.children.length, value));
}

function readCriteria() {
  return [...$('#criteria').querySelectorAll('.criterion')].map((wrap) => {
    const field = (label) => wrap.querySelector(`[data-field="${label}"]`).value;
    const preserved = {...wrap.originalCriterion};
    delete preserved.mapping_reviewed_by;
    const policy = wrap.policyEditor.read(Number(field('Điểm tối đa')));
    if (policy.evaluator_kind !== preserved.evaluator_kind || policy.score_basis) {
      for (const key of ['score_basis', 'score_levels', 'components', 'allowed_tick_values']) delete preserved[key];
    }
    if (policy.evaluator_kind !== preserved.evaluator_kind || ['EXACT_MATCH', 'NUMERIC_WITH_UNIT', 'SYMBOLIC_RESTRICTED'].includes(policy.evaluator_kind)) {
      for (const key of ['target', 'target_value', 'target_unit', 'unit_dimension', 'abs_tolerance', 'rel_tolerance']) delete preserved[key];
    }
    return {
      ...preserved,
      ...policy,
      concept_id: field('Khái niệm tiêu chí').trim() || null,
      mapping_version: field('Khái niệm tiêu chí').trim() ? Number(field('Phiên bản ánh xạ')) : null,
      skill_id: field('Kỹ năng so sánh').trim() || null,
      id: field('Mã').trim(),
      name: field('Tên tiêu chí').trim(),
      max_points: Number(field('Điểm tối đa')),
      description: field('Mô tả').trim(),
      benchmark_exemplars: field('Mẫu đạt (phân cách |)').split('|').map((s) => s.trim()).filter(Boolean),
    };
  });
}

function payload() {
  const criteria = readCriteria();
  const semantic = criteria.some(c => ['SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'].includes(c.evaluator_kind));
  let policy = {};
  if (semantic) {
    const scale = rubricPolicy.tick_scale || criteria.find(c => c.evaluator_kind === 'SEMANTIC_RUBRIC')?.tick_scale || 100;
    for (const criterion of criteria) {
      if (criterion.tick_scale && criterion.tick_scale !== scale) throw new Error('Các tiêu chí phải dùng cùng bước điểm.');
      criterion.tick_scale = scale;
      criterion.maximum_ticks = Math.round(criterion.max_points * scale);
    }
    policy = { tick_scale: scale, maximum_ticks: criteria.reduce((sum, c) => sum + c.maximum_ticks, 0),
      credit_allocation_policy: $('#credit-allocation').value };
  }
  return {
    concept_id: $('#concept').value.trim(),
    title: $('#title').value.trim(),
    prompt: $('#prompt').value.trim(),
    expected_outcome: $('#outcome').value.trim(),
    difficulty_level: $('#difficulty').value,
    rubric: { ...policy, criteria },
  };
}

function resetForm() {
  editing = null;
  rubricPolicy = {};
  $('#credit-allocation').value = 'EXCLUSIVE_EVIDENCE';
  $('#form-title').textContent = 'Câu hỏi mới';
  $('#criteria').replaceChildren();
  addCriterion();
}

const ITEM_TYPE_LABELS = { MCQ: 'Trắc nghiệm', TRUE_FALSE: 'Đúng/Sai', SHORT_ANSWER: 'Tự luận' };
const BLUEPRINT_CONCEPT = 'KHTN8.CHEM.MASS_CONSERVATION';
const DEFAULT_CELLS = [
  { item_type: 'MCQ', concept_id: BLUEPRINT_CONCEPT, count: 5 },
  { item_type: 'TRUE_FALSE', concept_id: BLUEPRINT_CONCEPT, count: 5 },
  { item_type: 'SHORT_ANSWER', concept_id: BLUEPRINT_CONCEPT, count: 10 },
];
let blueprint = null;

function blueprintCell(index, value = {}) {
  const wrap = el('div', '', 'criterion');
  wrap.dataset.cell = index;
  const itemType = el('select');
  itemType.dataset.field = 'item_type';
  for (const type of ['MCQ', 'TRUE_FALSE', 'SHORT_ANSWER']) {
    const option = el('option', ITEM_TYPE_LABELS[type]);
    option.value = type;
    itemType.append(option);
  }
  itemType.value = value.item_type || 'SHORT_ANSWER';
  const concept = el('input');
  concept.dataset.field = 'concept_id';
  concept.value = value.concept_id || BLUEPRINT_CONCEPT;
  const count = el('input');
  count.type = 'number';
  count.min = '1';
  count.max = '200';
  count.dataset.field = 'count';
  count.value = value.count ?? 1;
  for (const [label, field] of [['Định dạng', itemType], ['Mã khái niệm', concept], ['Số câu', count]]) {
    const box = el('label', label, 'field');
    box.append(field);
    wrap.append(box);
  }
  count.addEventListener('input', updateBlueprintTotal);
  return wrap;
}

function readBlueprintCells() {
  return [...$('#bp-cells').querySelectorAll('[data-cell]')].map((wrap) => ({
    item_type: wrap.querySelector('[data-field="item_type"]').value,
    concept_id: wrap.querySelector('[data-field="concept_id"]').value.trim(),
    count: Number(wrap.querySelector('[data-field="count"]').value),
  }));
}

function updateBlueprintTotal() {
  const total = readBlueprintCells().reduce((sum, cell) => sum + (Number.isFinite(cell.count) ? cell.count : 0), 0);
  $('#bp-total').textContent = String(total);
  return total;
}

function addBlueprintCell(value) {
  const root = $('#bp-cells');
  root.append(blueprintCell(root.children.length, value));
  updateBlueprintTotal();
}

function populateBlueprintClasses() {
  const select = $('#bp-class');
  if (!select) return;
  const classes = getSession()?.classes || [];
  select.replaceChildren();
  for (const item of classes) {
    const option = el('option', `${item.name} (${String(item.id).slice(0, 8)})`);
    option.value = item.id;
    select.append(option);
  }
}

function missingExplanation(missing) {
  return (missing || []).map((entry) => `${ITEM_TYPE_LABELS[entry.item_type] || entry.item_type} / ` +
    `${entry.concept_id}: còn thiếu ${entry.missing} câu`).join('; ');
}

function renderBlueprint(body) {
  blueprint = body;
  const missing = body.missing || [];
  const notice = $('#bp-notice');
  if (body.ready) {
    notice.textContent = `Ma trận đã đủ ${body.total} câu và sẵn sàng phát hành.`;
  } else {
    const shortfall = missing.reduce((sum, entry) => sum + entry.missing, 0);
    notice.textContent = `Chưa thể phát hành: thiếu ${shortfall} câu. ${missingExplanation(missing)}`;
  }
  const preview = $('#bp-preview');
  preview.replaceChildren();
  preview.dataset.blueprintId = body.id;
  preview.dataset.blueprintStatus = body.status;
  preview.dataset.blueprintTotal = String(body.total);
  preview.append(el('p', `Tổng: ${body.total} câu · trạng thái ${body.status}`));
  const table = el('table');
  const head = el('tr');
  for (const label of ['Ô', 'Định dạng', 'Mã câu hỏi', 'Phiên bản', 'Mã nội dung']) head.append(el('th', label));
  table.append(head);
  for (const item of body.items || []) {
    const row = el('tr');
    row.dataset.blueprintItem = item.question_id;
    row.dataset.cellIndex = String(item.cell_index);
    row.append(el('td', String(item.cell_index)), el('td', ITEM_TYPE_LABELS[item.item_type] || item.item_type),
               el('td', item.question_id), el('td', `v${item.rubric_version}`),
               el('td', String(item.content_sha256).slice(0, 12)));
    table.append(row);
  }
  preview.append(table);
  $('#bp-actions').hidden = false;
  $('#bp-publish').disabled = !body.ready;
  return body;
}

async function createBlueprint() {
  const body = await api('/assessment-blueprints', {
    class_id: $('#bp-class').value,
    title: $('#bp-title').value.trim(),
    cells: readBlueprintCells(),
  });
  renderBlueprint(body);
  return body;
}

async function publishBlueprint() {
  const body = await api(`/assessment-blueprints/${blueprint.id}/publish`,
    { expected_revision: blueprint.revision });
  renderBlueprint(body);
  $('#bp-notice').textContent = `Đã phát hành bài tập ${body.assignment_id} với ${body.total} câu đã ghim.`;
  return body;
}

async function cloneBlueprint() {
  const sourceId = blueprint.id;
  const body = await api(`/assessment-blueprints/${sourceId}/clone`, {});
  renderBlueprint(body);
  $('#bp-notice').textContent = `Đã nhân bản thành ma trận ${body.id}; bản gốc ${sourceId} giữ nguyên.`;
  return body;
}

let variantPreviewBody = null;
let variantBody = null;
const selectedLearners = new Set();

function variantClasses() {
  const select = $('#variant-class');
  if (!select) return;
  const classes = getSession()?.classes || [];
  select.replaceChildren();
  for (const item of classes) {
    const option = el('option', `${item.name} (${String(item.id).slice(0, 8)})`);
    option.value = item.id;
    select.append(option);
  }
}

function renderVariantPreview(body) {
  variantPreviewBody = body;
  const root = $('#variant-preview');
  root.replaceChildren();
  root.dataset.sourceSha = body.source_sha256;
  root.dataset.objectiveId = body.objective_id;
  const table = el('table');
  const head = el('tr');
  head.append(el('th', 'Trường'));
  for (const item of body.variants) head.append(el('th', item.level));
  table.append(head);
  const rows = [
    ['Mục tiêu', 'objective_text'],
    ['Văn bản hướng dẫn', 'scaffold_text'],
    ['Số gợi ý', 'hints'],
    ['Gợi ý', (item) => (item.hint_texts || []).join(' | ')],
    ['Số câu luyện', 'practice_items'],
    ['Câu luyện', (item) => (item.practice_texts || []).join(' | ')],
    ['Thời lượng', 'time_allowance_minutes'],
    ['Chế độ đọc', 'reading'],
  ];
  for (const [label, key] of rows) {
    const row = el('tr');
    row.append(el('td', label));
    for (const item of body.variants) {
      const value = typeof key === 'function' ? key(item) : item[key];
      row.append(el('td', String(value)));
    }
    table.append(row);
  }
  root.append(table);
  for (const item of body.variants) {
    const box = el('div', '', 'card');
    box.dataset.variantLevel = item.level;
    box.dataset.objectiveText = item.objective_text;
    box.dataset.scaffoldText = item.scaffold_text;
    box.dataset.hints = String(item.hints);
    box.dataset.practiceItems = String(item.practice_items);
    box.dataset.hintTexts = JSON.stringify(item.hint_texts || []);
    box.dataset.practiceTexts = JSON.stringify(item.practice_texts || []);
    box.dataset.timeAllowance = String(item.time_allowance_minutes);
    box.dataset.reading = item.reading;
    box.append(el('h3', `${item.level} · ${item.scaffold}`), el('p', item.objective_text),
               el('p', item.scaffold_text));
    root.append(box);
  }
  $('#variant-actions').hidden = false;
  return body;
}

function renderVariantContent(body) {
  variantBody = body;
  const root = $('#variant-content');
  root.replaceChildren();
  root.dataset.variantId = body.id;
  root.dataset.variantRevision = String(body.revision);
  root.dataset.objectiveText = body.content.objective_text;
  root.dataset.scaffoldText = body.content.scaffold_text;
  root.dataset.hints = String(body.content.hints);
  root.dataset.practiceItems = String(body.content.practice_items);
  root.dataset.hintTexts = JSON.stringify(body.content.hint_texts || []);
  root.dataset.practiceTexts = JSON.stringify(body.content.practice_texts || []);
  root.dataset.timeAllowance = String(body.content.time_allowance_minutes);
  root.dataset.reading = body.content.reading;
  root.append(el('p', `Mục tiêu: ${body.content.objective_text}`),
             el('p', `Hướng dẫn: ${body.content.scaffold_text}`),
             el('p', `Gợi ý: ${(body.content.hint_texts || []).join(' | ')}`),
             el('p', `Luyện tập: ${(body.content.practice_texts || []).join(' | ')}`),
             el('p', `Thời lượng: ${body.content.time_allowance_minutes} phút · đọc ${body.content.reading}`));
  return body;
}

function renderVariantSelected() {
  const box = $('#variant-selected');
  if (box) box.textContent = String(selectedLearners.size);
}

async function loadVariantLearners(classId) {
  const root = $('#variant-learners');
  root.replaceChildren();
  const data = await api(`/classes/${classId}/students?limit=100`);
  root.dataset.classId = classId;
  root.dataset.learnerCount = String(data.items.length);
  if (!data.items.length) {
    root.append(el('p', 'Lớp này chưa có học sinh. Chọn lớp khác rồi xem trước lại.', 'muted'));
    return;
  }
  for (const student of data.items) {
    const label = el('label', '', 'field');
    const check = el('input');
    check.type = 'checkbox';
    check.dataset.learner = student.id;
    check.addEventListener('change', () => {
      if (check.checked) selectedLearners.add(student.id); else selectedLearners.delete(student.id);
      renderVariantSelected();
    });
    label.append(check, el('span', ` ${student.display_name} (${student.external_id})`));
    root.append(label);
  }
}

async function previewVariants() {
  const classId = $('#variant-class').value;
  const objective = $('#variant-objective').value.trim();
  const body = await api(`/assessment-variants/preview?class_id=${encodeURIComponent(classId)}` +
    `&objective_id=${encodeURIComponent(objective)}`);
  renderVariantPreview(body);
  $('#variant-notice').textContent = `Đã xem trước ${body.variants.length} mức cho ${body.objective_id}.`;
  return body;
}

async function createVariant() {
  const body = await api('/assessment-variants', {
    class_id: $('#variant-class').value,
    objective_id: $('#variant-objective').value.trim(),
    level: $('#variant-level').value,
  });
  selectedLearners.clear();
  renderVariantContent(body);
  $('#variant-hints').value = body.content.hints;
  $('#variant-practice').value = body.content.practice_items;
  $('#variant-time').value = body.content.time_allowance_minutes;
  $('#variant-reading').value = body.content.reading;
  $('#variant-editor').hidden = false;
  $('#variant-result').replaceChildren();
  renderVariantSelected();
  await loadVariantLearners(body.class_id);
  $('#variant-notice').textContent = `Đã tạo biến thể ${body.level} (phiên bản ${body.revision}); chọn học sinh để giao.`;
  return body;
}

function syncVariantAccommodationInputs(body) {
  $('#variant-hints').value = body.content.hints;
  $('#variant-practice').value = body.content.practice_items;
  $('#variant-time').value = body.content.time_allowance_minutes;
  $('#variant-reading').value = body.content.reading;
}

async function applyVariantAccommodations() {
  const body = await api(`/assessment-variants/${variantBody.id}`, {
    expected_revision: variantBody.revision,
    accommodations: {
      hints: Number($('#variant-hints').value),
      practice_items: Number($('#variant-practice').value),
      time_allowance_minutes: Number($('#variant-time').value),
      reading: $('#variant-reading').value,
    },
  }, 'PATCH');
  renderVariantContent(body);
  syncVariantAccommodationInputs(body);
  $('#variant-notice').textContent = `Đã cập nhật hỗ trợ tiếp cận, phiên bản ${body.revision}.`;
  return body;
}

async function resetVariantAccommodations() {
  const body = await api(`/assessment-variants/${variantBody.id}`, {
    expected_revision: variantBody.revision, reset: true,
  }, 'PATCH');
  renderVariantContent(body);
  syncVariantAccommodationInputs(body);
  $('#variant-notice').textContent = `Đã đặt lại hỗ trợ mặc định, phiên bản ${body.revision}.`;
  return body;
}

async function confirmVariantAssignment() {
  const body = await api(`/assessment-variants/${variantBody.id}/assign`, {
    expected_revision: variantBody.revision,
    learner_ids: [...selectedLearners],
  });
  const root = $('#variant-result');
  root.replaceChildren();
  root.dataset.assignmentId = body.assignment_id || '';
  root.dataset.assigned = String((body.assigned || []).length);
  root.dataset.needCheck = String((body.need_for_check || []).length);
  root.dataset.variantLevel = body.level;
  root.append(el('p', body.assignment_id
    ? `Đã giao bài ${body.assignment_id} cho ${(body.assigned || []).length} học sinh mức ${body.level}.`
    : 'Chưa giao: học sinh đã chọn cần thu thập thêm bằng chứng.'));
  $('#variant-notice').textContent = body.assignment_id ? 'Đã xác nhận giao biến thể.' : 'Chưa thể giao biến thể.';
  return body;
}

$('#variant-class')?.addEventListener('change', () => {
  variantPreviewBody = null;
  variantBody = null;
  selectedLearners.clear();
  $('#variant-preview').replaceChildren();
  $('#variant-editor').hidden = true;
  $('#variant-actions').hidden = true;
  $('#variant-result').replaceChildren();
  $('#variant-learners').replaceChildren();
  renderVariantSelected();
  $('#variant-notice').textContent = 'Đã đổi lớp: chọn lại mục tiêu và xem trước trước khi giao.';
});

async function refresh() {
  populateBlueprintClasses();
  variantClasses();
  const catalog = await api('/curriculum-graph');
  conceptCatalog = catalog.concepts || [];
  for (const picker of document.querySelectorAll('[data-field="Khái niệm tiêu chí"]')) {
    fillConceptPicker(picker, picker.value);
  }
  const data = await api('/questions');
  const body = $('#questions');
  body.replaceChildren();
  if (!data.items.length) {
    const row = el('tr');
    const cell = el('td', 'Chưa có câu hỏi nào. Dùng biểu mẫu phía trên để tạo câu hỏi đầu tiên.');
    cell.colSpan = 5;
    cell.dataset.empty = 'true';
    row.append(cell);
    body.append(row);
    return;
  }
  for (const item of data.items) {
    const row = el('tr');
    row.append(el('td', item.title), el('td', item.concept_id), el('td', 'v' + item.rubric_version), el('td', item.status));
    const actions = el('td');
    const edit = el('button', 'Sửa → phiên bản mới');
    edit.addEventListener('click', guarded(async () => {
      const full = await api(`/questions/${item.id}`);
      editing = full.id;
      rubricPolicy = full.proposal_policy || {};
      $('#credit-allocation').value = rubricPolicy.credit_allocation_policy || 'EXCLUSIVE_EVIDENCE';
      $('#form-title').textContent = `Sửa "${full.title}" (tạo phiên bản ${full.rubric_version + 1})`;
      $('#concept').value = full.concept_id;
      $('#title').value = full.title;
      $('#prompt').value = full.prompt;
      $('#outcome').value = full.expected_outcome;
      $('#difficulty').value = full.difficulty_level;
      $('#criteria').replaceChildren();
      full.criteria.forEach((criterion, index) => addCriterion(criterion));
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }));
    actions.append(edit);
    row.append(actions);
    body.append(row);
  }
}

$('#add-criterion').addEventListener('click', () => addCriterion());
$('#reset-form').addEventListener('click', resetForm);
$('#question-form').addEventListener('submit', guarded(async (event) => {
  event.preventDefault();
  const body = payload();
  if (editing) {
    await api(`/questions/${editing}`, body, 'PUT');
  } else {
    await api('/questions', body);
  }
  $('#notice').textContent = 'Đã lưu câu hỏi. Tiêu chí cũ vẫn được giữ nguyên cho bài làm trước đó.';
  resetForm();
  await refresh();
}));

$('#bp-add-cell').addEventListener('click', () => addBlueprintCell());
$('#bp-create').addEventListener('click', guarded(createBlueprint));
$('#bp-publish').addEventListener('click', guarded(publishBlueprint));
$('#bp-clone').addEventListener('click', guarded(cloneBlueprint));

$('#variant-preview-button')?.addEventListener('click', guarded(previewVariants));
$('#variant-create')?.addEventListener('click', guarded(createVariant));
$('#variant-apply')?.addEventListener('click', guarded(applyVariantAccommodations));
$('#variant-reset')?.addEventListener('click', guarded(resetVariantAccommodations));
$('#variant-assign')?.addEventListener('click', guarded(confirmVariantAssignment));

DEFAULT_CELLS.forEach((cell) => addBlueprintCell(cell));
resetForm();
await boot(refresh);
