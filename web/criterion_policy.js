import { el } from '/assessment.js';

function labeled(root, title, field) {
  const label = el('label', title, 'field'); label.append(field); root.append(label);
  return field;
}

function exactPolicy(root, value, selectedKind) {
  const fields = {};
  for (const [key, title] of [
    ['target', 'Đáp án hoặc biểu thức đích'], ['target_value', 'Giá trị đích'],
    ['target_unit', 'Đơn vị đích'], ['unit_dimension', 'Loại đại lượng'],
    ['abs_tolerance', 'Sai số tuyệt đối cho phép'], ['rel_tolerance', 'Sai số tương đối cho phép'],
  ]) {
    const field = el('input'); field.value = value[key] ?? ''; field.dataset.exactField = key;
    labeled(root, title, field); fields[key] = field;
  }
  return {
    update() {
      const numeric = selectedKind() === 'NUMERIC_WITH_UNIT';
      for (const [key, field] of Object.entries(fields)) {
        const active = numeric ? key !== 'target' : key === 'target';
        field.parentElement.hidden = !active;
        field.disabled = !active || root.hidden;
        field.required = active && !key.endsWith('tolerance');
      }
    },
    read() {
      return Object.fromEntries(Object.entries(fields).filter(([, field]) => !field.disabled && field.value.trim())
        .map(([key, field]) => [key, field.value.trim()]));
    },
  };
}

// Teachers edit points; the persisted contract uses exact integer ticks.
export function criterionPolicy(value = {}) {
  const root = el('fieldset');
  root.append(el('legend', 'Cách đánh giá'));
  const kind = el('select');
  kind.dataset.policyKind = '';
  for (const [id, label] of [
    ['', 'Giữ cách chấm mặc định'], ['HUMAN_ONLY', 'Giáo viên chấm'],
    ['SEMANTIC_RUBRIC', 'Đề xuất theo mức đạt'],
    ['EXACT_MATCH', 'Đối chiếu đáp án'], ['NUMERIC_WITH_UNIT', 'Giá trị và đơn vị'],
    ['SYMBOLIC_RESTRICTED', 'Biểu thức'], ['HYBRID_COMPONENTS', 'Thành phần kết hợp'],
  ]) {
    const option = el('option', label); option.value = id;
    kind.append(option);
  }
  kind.value = value.evaluator_kind || '';
  const label = el('label', 'Phương thức', 'field'); label.append(kind); root.append(label);
  const panel = el('div');
  panel.append(el('p', 'Mỗi mức cần nêu điều kiện quan sát được trong bài làm. Đề xuất cần giáo viên xem xét.', 'hint'));
  const levels = el('div'); panel.append(levels);
  const scale = value.tick_scale || 100;
  let nextLevel = 0;
  const basis = el('select');
  for (const [id, title] of [['ORDINAL_LEVEL', 'Các mức đạt'], ['COMPONENTS', 'Cộng các thành phần']]) {
    const option = el('option', title); option.value = id; basis.append(option);
  }
  basis.value = value.score_basis || 'ORDINAL_LEVEL';
  basis.dataset.scoreBasis = '';
  labeled(root, 'Cách tính điểm đề xuất', basis);
  function addLevel(level = {}) {
    const row = el('div', '', 'grid2'); row.dataset.level = '';
    for (const [key, title, initial] of [
      ['id', 'Mã mức', level.id || `level_${++nextLevel}`],
      ['points', 'Điểm của mức', (level.ticks ?? 0) / scale],
      ['description', 'Điều kiện đạt mức', level.description || ''],
    ]) {
      const field = el('input'); field.dataset.levelField = key; field.value = initial;
      field.required = true;
      if (key === 'points') { field.type = 'number'; field.min = '0'; field.step = String(1 / scale); }
      const label = el('label', title, 'field'); label.append(field); row.append(label);
    }
    const condition = el('select'); condition.dataset.levelField = 'evidence_condition';
    for (const [id, title] of [['SUPPORT', 'Có bằng chứng phù hợp'], ['CONTRADICTION', 'Có bằng chứng mâu thuẫn'], ['OMISSION', 'Thiếu nội dung sau khi đọc toàn bài']]) {
      const option = el('option', title); option.value = id; condition.append(option);
    }
    condition.value = level.evidence_condition || 'SUPPORT';
    const label = el('label', 'Loại bằng chứng', 'field'); label.append(condition); row.append(label);
    const remove = el('button', 'Xóa mức'); remove.type = 'button'; remove.addEventListener('click', () => row.remove()); row.append(remove);
    levels.append(row);
  }
  (value.score_levels || []).forEach(addLevel);
  nextLevel = Math.max(nextLevel, ...(value.score_levels || []).map(level => Number(level.id.match(/^level_(\d+)$/)?.[1]) || 0));
  const add = el('button', 'Thêm mức đạt'); add.type = 'button'; add.addEventListener('click', () => addLevel()); panel.append(add);
  root.append(panel);
  const componentsPanel = el('div'); root.append(componentsPanel);
  componentsPanel.append(el('p', 'Điểm các thành phần phải cộng đúng điểm tối đa. Mỗi thành phần cần điều kiện riêng.', 'hint'));
  const components = el('div'); componentsPanel.append(components);
  let nextComponent = Math.max(0, ...(value.components || []).map(c => Number(c.id.match(/^component_(\d+)$/)?.[1]) || 0));
  function addComponent(component = {}) {
    const row = el('fieldset'); row.dataset.component = '';
    row.append(el('legend', 'Thành phần'));
    const fields = {};
    for (const [key, title, initial] of [
      ['id', 'Mã thành phần', component.id || `component_${++nextComponent}`],
      ['points', 'Điểm thành phần', (component.ticks || 0) / scale],
      ['description', 'Điều kiện đạt thành phần', component.description || ''],
    ]) {
      const field = el('input'); field.value = initial; field.required = true; field.dataset.componentField = key;
      if (key === 'points') { field.type = 'number'; field.min = String(1 / scale); field.step = String(1 / scale); }
      fields[key] = labeled(row, title, field);
    }
    const route = el('select'); route.dataset.componentField = 'evaluator_kind';
    for (const [id, title] of [['SEMANTIC_RUBRIC', 'Diễn giải theo bằng chứng'], ['EXACT_MATCH', 'Đối chiếu đáp án'], ['NUMERIC_WITH_UNIT', 'Giá trị và đơn vị'], ['SYMBOLIC_RESTRICTED', 'Biểu thức']]) {
      const option = el('option', title); option.value = id; route.append(option);
    }
    route.value = component.evaluator_kind || 'SEMANTIC_RUBRIC'; labeled(row, 'Cách đánh giá thành phần', route);
    const exact = el('div'); row.append(exact);
    const editor = exactPolicy(exact, component, () => route.value);
    row.updatePolicy = () => {
      for (const field of row.querySelectorAll('input,select,button')) field.disabled = componentsPanel.hidden;
      exact.hidden = componentsPanel.hidden || route.value === 'SEMANTIC_RUBRIC'; editor.update();
    };
    route.addEventListener('change', row.updatePolicy);
    row.readPolicy = ticks => ({ id: fields.id.value.trim(), ticks: ticks(fields.points.value),
      description: fields.description.value.trim(), evaluator_kind: route.value, ...editor.read() });
    const remove = el('button', 'Xóa thành phần'); remove.type = 'button'; remove.addEventListener('click', () => row.remove()); row.append(remove);
    components.append(row); row.updatePolicy();
  }
  (value.components || []).forEach(addComponent);
  const addComponentButton = el('button', 'Thêm thành phần'); addComponentButton.type = 'button';
  addComponentButton.addEventListener('click', () => addComponent()); componentsPanel.append(addComponentButton);
  const exactPanel = el('div'); root.append(exactPanel);
  const exact = exactPolicy(exactPanel, value, () => kind.value);
  function update() {
    const semantic = ['SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'].includes(kind.value);
    basis.parentElement.hidden = !semantic;
    if (kind.value === 'HYBRID_COMPONENTS') basis.value = 'COMPONENTS';
    basis.disabled = !semantic || kind.value === 'HYBRID_COMPONENTS';
    const enabled = semantic && basis.value === 'ORDINAL_LEVEL';
    panel.hidden = !enabled;
    for (const field of panel.querySelectorAll('input,select,button')) field.disabled = !enabled;
    componentsPanel.hidden = !semantic || basis.value !== 'COMPONENTS';
    addComponentButton.disabled = componentsPanel.hidden;
    for (const row of components.children) row.updatePolicy();
    exactPanel.hidden = !['EXACT_MATCH', 'NUMERIC_WITH_UNIT', 'SYMBOLIC_RESTRICTED'].includes(kind.value);
    exact.update();
  }
  basis.addEventListener('change', update);
  kind.addEventListener('change', update); update();
  return {
    element: root,
    read(maximumPoints) {
      if (!['SEMANTIC_RUBRIC', 'HYBRID_COMPONENTS'].includes(kind.value)) return { evaluator_kind: kind.value || null, ...exact.read() };
      const ticks = (points) => {
        const n = Number(points) * scale;
        if (!Number.isFinite(n) || Math.abs(n - Math.round(n)) > 1e-7) throw new Error('Điểm không khớp bước điểm của tiêu chí.');
        return Math.round(n);
      };
      if (basis.value === 'COMPONENTS') return { evaluator_kind: kind.value, score_basis: 'COMPONENTS',
        tick_scale: scale, maximum_ticks: ticks(maximumPoints), components: [...components.children].map(row => row.readPolicy(ticks)) };
      const score_levels = [...levels.children].map(row => {
        const field = key => row.querySelector(`[data-level-field="${key}"]`).value;
        return { id: field('id').trim(), ticks: ticks(field('points')), description: field('description').trim(), evidence_condition: field('evidence_condition') };
      });
      return { evaluator_kind: kind.value, score_basis: 'ORDINAL_LEVEL', tick_scale: scale,
        maximum_ticks: ticks(maximumPoints), allowed_tick_values: [...new Set(score_levels.map(level => level.ticks))].sort((a,b) => a-b), score_levels };
    },
  };
}
