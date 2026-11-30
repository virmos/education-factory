import { $, api, boot, el, guarded } from '/assessment.js';

let roundId = null;

function setStatus(text) {
  $('#status').textContent = text;
}

function labelValue(item) {
  return item.draft && item.draft.label && typeof item.draft.label.value === 'string'
    ? item.draft.label.value : '';
}

function revision(item) {
  return item.draft && Number.isInteger(item.draft.revision) ? item.draft.revision : 0;
}

function renderSealed(item) {
  const box = el('section', '', 'card');
  box.dataset.sealed = item.id;
  box.append(el('h3', 'Thông tin đã công bố'));
  if (item.model_label) {
    box.append(el('p', `Nhãn gợi ý: ${item.model_label.value ?? JSON.stringify(item.model_label)}`, 'hint'));
  }
  for (const vote of item.other_votes || []) {
    box.append(el('p', `Người duyệt khác: ${vote.label?.value ?? JSON.stringify(vote.label)}`, 'muted'));
  }
  return box;
}

function renderItem(item) {
  const card = el('article', '', 'card');
  card.dataset.item = item.id;
  card.append(el('h2', `Mục ${item.index}`));
  card.append(el('p', item.content.question));
  card.append(el('blockquote', item.content.answer, 'muted'));
  const field = el('label', 'Nhãn của bạn', 'field');
  const area = el('textarea');
  area.dataset.label = item.id;
  area.dataset.revision = String(revision(item));
  area.value = labelValue(item);
  area.setAttribute('aria-label', `Nhãn cho mục ${item.index}`);
  field.append(area);
  const save = el('button', 'Lưu nháp');
  const commit = el('button', 'Cam kết', 'primary');
  if (item.own_vote) {
    commit.disabled = true;
    card.append(el('p', 'Bạn đã cam kết phiếu này.', 'hint'));
  }
  save.addEventListener('click', guarded(async () => {
    const result = await api(`/data-reviews/rounds/${roundId}/labels`, {
      item_id: item.id, label: { value: area.value },
      expected_revision: Number(area.dataset.revision || 0),
    });
    area.dataset.revision = String(result.revision);
    setStatus('Đã lưu nháp');
  }));
  commit.addEventListener('click', guarded(async () => {
    await api(`/data-reviews/rounds/${roundId}/commit`, {
      item_id: item.id, label: { value: area.value },
      expected_revision: Number(area.dataset.revision || 0),
      idempotency_key: crypto.randomUUID(),
    });
    setStatus('Đã cam kết');
    await loadItems();
  }));
  card.append(field, save, commit);
  if (item.model_label || (item.other_votes && item.other_votes.length)) card.append(renderSealed(item));
  return card;
}

async function loadItems() {
  const container = $('#items');
  if (!roundId) {
    container.replaceChildren(el('p', 'Chưa có đợt duyệt được phân.', 'muted'));
    return;
  }
  const data = await api(`/data-reviews/rounds/${roundId}/items`);
  container.replaceChildren();
  if (!data.items.length) container.append(el('p', 'Không có mục cần duyệt.', 'muted'));
  for (const item of data.items) container.append(renderItem(item));
}

async function ready() {
  const data = await api('/data-reviews/rounds');
  const select = $('#round-select');
  select.replaceChildren();
  for (const round of data.rounds) {
    const option = el('option', round.title);
    option.value = round.id;
    select.append(option);
  }
  select.addEventListener('change', guarded(async () => {
    roundId = select.value;
    setStatus('');
    await loadItems();
  }));
  roundId = data.rounds.length ? data.rounds[0].id : null;
  await loadItems();
}

await boot(ready);
