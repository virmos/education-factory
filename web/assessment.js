export const $ = (selector, root = document) => root.querySelector(selector);
export const el = (tag, text = '', cls = '') => {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
let session = null;
export const getSession = () => session;

export async function api(path, body, method = 'POST') {
  const headers = {};
  if (body !== undefined) {
    Object.assign(headers, {
      'Content-Type': 'application/json',
      'X-CSRF-Token': session?.csrf_token || '',
      'Idempotency-Key': crypto.randomUUID(),
    });
  }
  const response = await fetch('/api/v1' + path, {
    method: body === undefined ? 'GET' : method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error?.message || 'Không thể hoàn tất yêu cầu.');
  return data;
}

export function guarded(fn) {
  return async (event) => {
    try {
      await fn(event);
    } catch (error) {
      const box = $('#notice');
      if (box) {
        box.setAttribute('role', 'alert');
        box.setAttribute('aria-live', 'assertive');
        box.textContent = error.message;
      }
    }
  };
}

export function focusFirst(root = '#workspace') {
  const scope = document.querySelector(root);
  if (!scope) return null;
  const target = scope.querySelector('button:not([disabled]), select, input, textarea, a[href], [tabindex]');
  if (!target) return null;
  target.focus();
  return target;
}

export function renderIdentity() {
  const target = $('#identity');
  if (!target || !session) return;
  target.replaceChildren(el('span', `${session.user.display_name} · ${session.tenant.name}`, 'muted'));
  const logout = el('button', 'Đăng xuất');
  logout.addEventListener('click', guarded(async () => {
    await api('/auth/logout', {});
    location.reload();
  }));
  target.append(logout);
}

export async function boot(onReady) {
  try {
    session = await api('/session');
    $('#login').hidden = true;
    $('#workspace').hidden = false;
    renderIdentity();
    await onReady();
    focusFirst();
  } catch (error) {
    session = null;
    $('#login').hidden = false;
    $('#workspace').hidden = true;
    const methods = await api('/auth/methods').catch(() => ({ subjects: [] }));
    const account = $('#account');
    account.replaceChildren();
    for (const subject of methods.subjects) {
      const option = el('option', subject);
      option.value = subject;
      account.append(option);
    }
    const button = $('#login-button');
    if (button) button.onclick = guarded(async () => {
      await api('/auth/demo', { subject: account.value });
      await boot(onReady);
    });
  }
}

export function vnd(n) {
  return Number(n).toLocaleString('vi-VN', { maximumFractionDigits: 2 });
}
