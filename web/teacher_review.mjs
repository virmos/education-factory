const TEACHER_ROLES = new Set(['teacher', 'lead', 'administrator']);
const PENDING_STATES = new Set(['MODEL_DRAFT', 'PENDING_REVIEW', 'FLAGGED']);

function rejection(status, code, field) {
  return { ok: false, status, code, field };
}

export function authorityLabel(item) {
  const source = item || {};
  const state = String(source.state || 'MODEL_DRAFT');
  const pending = PENDING_STATES.has(state) || source.needs_review === true || source.authoritative === false;
  if (pending) {
    const draft = state === 'MODEL_DRAFT';
    return {
      state,
      pending: true,
      confirmed: false,
      code: draft ? 'MODEL_DRAFT_PENDING' : 'PENDING_REVIEW',
      label: draft ? 'BẢN NHÁP AI · CHỜ GIÁO VIÊN DUYỆT' : 'CHỜ GIÁO VIÊN XÁC NHẬN',
      ariaLabel: 'Kết quả chấm chưa được giáo viên xác nhận',
      role: 'status',
      live: 'polite',
    };
  }
  return {
    state,
    pending: false,
    confirmed: true,
    code: 'TEACHER_CONFIRMED',
    label: 'GIÁO VIÊN ĐÃ XÁC NHẬN',
    ariaLabel: 'Kết quả chấm đã được giáo viên xác nhận',
    role: 'status',
    live: 'polite',
  };
}

export function reviewAuthority(actor, target) {
  const person = actor || {};
  const scope = target || {};
  const roleAllowed = TEACHER_ROLES.has(String(person.role || ''));
  const tenantAllowed = person.tenant_id != null && person.tenant_id === scope.tenant_id;
  const classAllowed = Array.isArray(person.class_ids) && person.class_ids.includes(scope.class_id);
  if (!roleAllowed || !tenantAllowed || !classAllowed) {
    return rejection(403, 'FORBIDDEN', 'actor');
  }
  return { ok: true, status: 200 };
}

export function buildCriterionOverride(criteria, awarded, reason) {
  const rows = (criteria || []).map((item) => ({
    criterion_id: String(item.criterion_id),
    max_points: Number(item.max_points),
  }));
  const ids = rows.map((row) => row.criterion_id);
  if (new Set(ids).size !== ids.length) return rejection(422, 'REVIEW_CRITERIA', 'criteria_overrides');
  const cleanReason = typeof reason === 'string' ? reason.trim() : '';
  if (cleanReason.length < 5 || cleanReason.length > 500) return rejection(422, 'REVIEW_REASON', 'reason');
  const values = awarded || {};
  if (Object.keys(values).some((key) => !ids.includes(key))) {
    return rejection(422, 'REVIEW_CRITERIA', 'criteria_overrides');
  }
  const overrides = [];
  let total = 0;
  for (const row of rows) {
    const raw = values[row.criterion_id];
    if (typeof raw !== 'number' || !Number.isFinite(raw) || raw < 0) {
      return rejection(422, 'REVIEW_VALUE', 'criteria_overrides.awarded_points');
    }
    if (raw > row.max_points) return rejection(422, 'REVIEW_BOUNDS', 'criteria_overrides.awarded_points');
    overrides.push({ criterion_id: row.criterion_id, awarded_points: raw });
    total += raw;
  }
  const rounded = Math.round(total * 1000) / 1000;
  return {
    ok: true,
    payload: { override_total_score: rounded, criteria_overrides: overrides, reason: cleanReason },
    total: rounded,
  };
}

export function detectTotalDivergence(criteria_overrides, claimed_total) {
  const overrides = criteria_overrides || [];
  if (!overrides.length) return { divergent: false, status: 200 };
  const summed = overrides.reduce((sum, item) => sum + Number(item.awarded_points || 0), 0);
  const rounded = Math.round(summed * 1000) / 1000;
  const claimed = Number(claimed_total);
  if (!Number.isFinite(claimed) || claimed !== rounded) {
    return { divergent: true, status: 422, code: 'REVIEW_SUM', field: 'override_total_score' };
  }
  return { divergent: false, status: 200 };
}

export function createResponseFence() {
  let latest = 0;
  return {
    begin() {
      latest += 1;
      return latest;
    },
    isCurrent(token) {
      return token === latest;
    },
    commit(token, value) {
      if (token !== latest) return { applied: false, reason: 'LATE_RESPONSE_CANCELLED' };
      return { applied: true, value };
    },
  };
}
