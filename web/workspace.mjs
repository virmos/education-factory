function effectiveWidth(viewportWidth, zoom) {
  const width = Number(viewportWidth);
  const factor = Number(zoom);
  if (!Number.isFinite(width) || width <= 0) return 0;
  if (!Number.isFinite(factor) || factor <= 0) return width;
  return width / factor;
}

export function responsivePlan(view) {
  const source = view || {};
  const width = effectiveWidth(source.viewportWidth, source.zoom);
  const controls = source.controls || [];
  const missed = controls
    .filter((control) => control && control.required)
    .filter((control) => Number(control.minWidth || 0) > width)
    .map((control) => control.id);
  return {
    effectiveWidth: Math.round(width),
    compact: width <= 420,
    minTouchPx: 44,
    horizontalScroll: false,
    missed,
    reachable: missed.length === 0,
  };
}

export function keyboardPlan(controls) {
  const list = (controls || []).slice().sort((left, right) => Number(left.order || 0) - Number(right.order || 0));
  const ids = list.map((control) => control.id);
  const duplicates = ids.filter((id, index) => ids.indexOf(id) !== index);
  if (duplicates.length) return { ok: false, status: 409, code: 'DUPLICATE_CONTROL', field: 'controls' };
  const missing = list.filter((control) => control.required && (!control.focusable || !control.activation));
  if (missing.length) {
    return { ok: false, status: 422, code: 'UNREACHABLE_CONTROL', field: 'controls', missing: missing.map((item) => item.id) };
  }
  return {
    ok: true,
    sequence: ids,
    activations: list.filter((control) => control.focusable).map((control) => ({ id: control.id, activation: control.activation })),
  };
}

export function focusPlan(view) {
  const source = view || {};
  const focusables = (source.focusables || []).slice();
  if (!source.triggerId || !source.dialogId || !focusables.length) {
    return { ok: false, status: 422, code: 'FOCUS_RETURN_MISSING', field: 'triggerId' };
  }
  return {
    ok: true,
    open: { focus: focusables[0], trap: source.dialogId },
    close: { focus: source.triggerId },
    restore: source.triggerId,
  };
}

export function createSelectionFence() {
  let generation = 0;
  let scopeKey = null;
  return {
    begin(nextScope) {
      generation += 1;
      scopeKey = nextScope == null ? scopeKey : nextScope;
      return { generation, key: scopeKey };
    },
    clear() {
      generation += 1;
      scopeKey = null;
      return generation;
    },
    isCurrent(token) {
      return Boolean(token) && token.generation === generation && token.key === scopeKey;
    },
    commit(token, value) {
      if (!(Boolean(token) && token.generation === generation && token.key === scopeKey)) {
        return { applied: false, reason: 'LATE_RESPONSE_CANCELLED' };
      }
      return { applied: true, value };
    },
  };
}

const FAILURE_COPY = Object.freeze({
  FORBIDDEN: 'Bạn không có quyền thực hiện thao tác này.',
  UNAUTHENTICATED: 'Phiên đăng nhập đã kết thúc. Vui lòng đăng nhập lại.',
  SESSION_EXPIRED: 'Phiên đăng nhập đã kết thúc. Vui lòng đăng nhập lại.',
  NOT_FOUND: 'Không tìm thấy dữ liệu trong phạm vi được phép.',
  CONFLICT: 'Dữ liệu đã thay đổi. Hãy tải lại trước khi tiếp tục.',
  IDEMPOTENCY_CONFLICT: 'Yêu cầu trước đã được ghi nhận với nội dung khác.',
  REVIEW_SUM: 'Tổng điểm không khớp các tiêu chí. Chưa có thay đổi nào được lưu.',
  REVIEW_BOUNDS: 'Điểm vượt quá giới hạn cho phép. Chưa có thay đổi nào được lưu.',
});

export function failureMessage(error) {
  const source = error || {};
  const status = Number(source.status || 0);
  const code = String(source.code || 'UNKNOWN');
  const isNetwork = status === 0;
  let text = FAILURE_COPY[code];
  if (!text && status === 403) text = FAILURE_COPY.FORBIDDEN;
  if (!text) text = 'Không thể hoàn tất yêu cầu. Chưa có thay đổi nào được lưu.';
  return {
    role: 'alert',
    live: 'assertive',
    status,
    code,
    network: isNetwork,
    retryable: isNetwork || status >= 500,
    text,
    pending: false,
  };
}

export function pendingLabel(active) {
  return {
    role: 'status',
    live: 'polite',
    pending: Boolean(active),
    success: false,
    text: active ? 'Đang tải dữ liệu…' : '',
  };
}
