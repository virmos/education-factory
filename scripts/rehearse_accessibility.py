#!/usr/bin/env python3
"""Exercise the modular teacher workspace at desktop, zoom, mobile, and keyboard sizes.

The browser is a disposable local Playwright session. This command records
layout/focus facts and a screenshot, and accepts only the expected unauthenticated
session probe as a console error. It never writes learner data or external data.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
PWCLI = Path.home() / ".codex" / "skills" / "playwright" / "scripts" / "playwright_cli.sh"
DEFAULT_ORIGIN = "http://127.0.0.1:8872"


def _run(session: str, *args: str, timeout: float = 45.0) -> tuple[int, str]:
    command = ["bash", str(PWCLI), "--session", session, *args]
    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return completed.returncode, completed.stdout + completed.stderr


def _result(output: str):
    match = re.search(r"### Result\n(.*?)\n### Ran Playwright code", output, flags=re.S)
    if not match:
        return None
    raw = match.group(1).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _code(session: str, javascript: str, timeout: float = 45.0):
    code, output = _run(session, "run-code", javascript, timeout=timeout)
    if code:
        raise RuntimeError(output[-800:])
    return _result(output), output


def _eval(session: str, javascript: str, timeout: float = 45.0):
    code, output = _run(session, "eval", javascript, timeout=timeout)
    if code:
        raise RuntimeError(output[-800:])
    return _result(output), output


def _console_errors(session: str) -> list[str]:
    code, output = _run(session, "console")
    if code:
        raise RuntimeError(output[-800:])
    errors = []
    for line in output.splitlines():
        if "[ERROR]" in line:
            errors.append(line.strip())
    return errors


def rehearse(origin: str, evidence_dir: Path, *, screenshot: bool = True) -> dict[str, object]:
    if not PWCLI.exists():
        raise RuntimeError(f"Playwright wrapper missing: {PWCLI}")
    evidence_dir = evidence_dir.resolve()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    session = f"mvc-e12-{uuid4().hex[:10]}"
    result: dict[str, object] = {
        "environment": "isolated-local-synthetic",
        "origin": origin,
        "session": session,
        "synthetic_only": True,
        "checks": {},
        "artifacts": {},
        "limitations": [
            "This is browser/layout/focus evidence for the local synthetic workspace.",
            "The initial unauthenticated /api/v1/session 401 is an expected login probe; it is not a production security result.",
        ],
    }
    try:
        code, opened = _run(session, "open", origin)
        if code:
            raise RuntimeError(opened[-800:])
        # Capture a stable semantic snapshot before using locator-based browser actions.
        code, snapshot = _run(session, "snapshot")
        if code:
            raise RuntimeError(snapshot[-800:])
        result["artifacts"]["initial_snapshot"] = "captured"
        _, login_output = _code(session, """async () => {
          await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
          await page.getByRole('button', {name:'Mở phiên thử nghiệm'}).click();
          await page.waitForSelector('#workspace:not([hidden])');
          await page.waitForTimeout(250);
        }""")
        result["checks"]["login"] = True
        journey, _ = _code(session, """async () => {
          await page.waitForSelector('#roster tr');
          const before = await page.locator('#class-select').inputValue();
          const actions = [];
          for (const link of await page.locator('.mvc-journey-steps a').all()) {
            const target = (await link.getAttribute('href')).slice(1);
            await link.focus();
            await page.keyboard.press('Enter');
            actions.push(await page.evaluate(id => ({
              target: id, focused: document.activeElement?.id === id,
              visible: !!document.getElementById(id)?.getBoundingClientRect().height,
            }), target));
          }
          const after = await page.locator('#class-select').inputValue();
          const status = await page.evaluate(async () => {
            const response = await fetch('/api/v1/session');
            const session = await response.json();
            return {status:response.status, classes:session.classes.map(c=>c.id)};
          });
          await page.evaluate(() => window.scrollTo(0, 0));
          return {before, after, actions, readback:status};
        }""")
        result['journey_navigation'] = journey
        result['checks']['journey_navigation'] = bool(
            journey and len(journey['actions']) == 5
            and all(a['focused'] and a['visible'] for a in journey['actions'])
            and journey['before'] == journey['after']
            and journey['readback']['status'] == 200
            and journey['after'] in journey['readback']['classes'])
        # Desktop baseline keeps the complete workflow in view.
        _run(session, "resize", "1440", "900")
        desktop, _ = _eval(session, """(() => {
          document.documentElement.style.zoom='1';
          const labels=[...document.querySelectorAll('label')].map(x=>x.textContent.trim()).filter(Boolean);
          const controls=[...document.querySelectorAll('button,select,input')].filter(x=>!x.hidden).length;
          return {viewport:{width:innerWidth,height:innerHeight},documentWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,labels,visibleControls:controls};
        })()""")
        result["checks"]["desktop"] = bool(desktop and not desktop["horizontalOverflow"] and {"Lớp được phân công", "Tìm học sinh theo tên hoặc mã"}.issubset(set(desktop["labels"])))
        result["desktop"] = desktop
        zoom, _ = _eval(session, """(() => {
          document.documentElement.style.zoom='2';
          const ids=['class-select','search','previous','next','evaluation-refresh'];
          const rects=Object.fromEntries(ids.map(id=>{const r=document.getElementById(id)?.getBoundingClientRect(); return [id,r?{width:r.width,height:r.height,right:r.right,bottom:r.bottom}:null]}));
          return {zoom:getComputedStyle(document.documentElement).zoom,viewport:{width:innerWidth,height:innerHeight},documentWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,rects};
        })()""")
        rect_ok = bool(zoom and all(v and v["width"] > 0 and v["height"] > 0 for v in zoom["rects"].values()))
        result["checks"]["zoom_200"] = bool(zoom and not zoom["horizontalOverflow"] and rect_ok)
        result["zoom_200"] = zoom
        if screenshot:
            code, shot_output = _run(session, "screenshot")
            if code:
                raise RuntimeError(shot_output[-800:])
            match = re.search(r"(\.playwright-cli/[^)\s]+\.png)", shot_output)
            if match:
                source = ROOT / match.group(1)
                destination = evidence_dir / "accessibility-e12-rehearsal.png"
                if source.exists():
                    shutil.copyfile(source, destination)
                    result["artifacts"]["screenshot"] = str(destination.relative_to(ROOT))
        mobile, _ = _eval(session, """(() => {
          document.documentElement.style.zoom='1';
          return {viewport:{width:innerWidth,height:innerHeight},documentWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,labels:[...document.querySelectorAll('label')].map(x=>x.textContent.trim()).filter(Boolean)};
        })()""")
        _run(session, "resize", "390", "844")
        mobile, _ = _eval(session, """(() => ({viewport:{width:innerWidth,height:innerHeight},documentWidth:document.documentElement.scrollWidth,clientWidth:document.documentElement.clientWidth,horizontalOverflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,labels:[...document.querySelectorAll('label')].map(x=>x.textContent.trim()).filter(Boolean),visibleControls:[...document.querySelectorAll('button,select,input')].filter(x=>{const r=x.getBoundingClientRect(); return !x.hidden && r.width>0 && r.height>0}).length}))()""")
        result["checks"]["mobile_390"] = bool(mobile and not mobile["horizontalOverflow"] and {"Lớp được phân công", "Tìm học sinh theo tên hoặc mã"}.issubset(set(mobile["labels"])))
        result["mobile_390"] = mobile
        # Keyboard-only critical route: focus a visible roster action, activate
        # with Enter, keep Tab focus inside the native modal, then close with Esc.
        keyboard, _ = _code(session, """async () => {
          await page.evaluate(() => document.querySelector('button[aria-label^="Mở hồ sơ"]')?.focus());
          const trigger = await page.evaluate(() => document.activeElement?.getAttribute('aria-label') || null);
          await page.keyboard.press('Enter');
          await page.waitForTimeout(250);
          const opened = await page.evaluate(() => ({open:document.querySelector('#student-dialog')?.open,title:document.querySelector('#student-title')?.textContent||null,activeId:document.activeElement?.id||null,activeLabel:document.activeElement?.getAttribute('aria-label')||null,inside:!!document.activeElement?.closest('dialog')}));
          const trail=[];
          for (let i=0;i<4;i++) { await page.keyboard.press('Tab'); trail.push(await page.evaluate(() => ({id:document.activeElement?.id||null,label:document.activeElement?.getAttribute('aria-label')||null,inside:!!document.activeElement?.closest('dialog')}))); }
          await page.keyboard.press('Escape');
          await page.waitForTimeout(100);
          const closed = await page.evaluate(() => ({open:document.querySelector('#student-dialog')?.open,activeLabel:document.activeElement?.getAttribute('aria-label')||null,inside:!!document.activeElement?.closest('dialog')}));
          return {trigger,opened,trail,closed};
        }""")
        focus_ok = bool(keyboard and keyboard["opened"]["open"] and keyboard["opened"]["inside"] and all(item["inside"] for item in keyboard["trail"]) and not keyboard["closed"]["open"] and not keyboard["closed"]["inside"])
        result["checks"]["keyboard_dialog"] = focus_ok
        result["keyboard_dialog"] = keyboard
        cache_state, _ = _code(session, """async () => {
          await page.getByRole('button', {name:'Đăng xuất'}).click();
          await page.waitForSelector('#login-panel:not([hidden])');
          await page.reload();
          await page.waitForSelector('#login-panel:not([hidden])');
          return await page.evaluate(() => ({
            loginVisible:!document.querySelector('#login-panel')?.hidden,
            workspaceHidden:document.querySelector('#workspace')?.hidden,
            rosterRows:document.querySelectorAll('#roster tr').length,
            studentDialogOpen:document.querySelector('#student-dialog')?.open,
            studentDetail:(document.querySelector('#student-detail')?.textContent||'').trim().length,
          }));
        }""")
        result["checks"]["cache_reload"] = bool(cache_state and cache_state["loginVisible"] and cache_state["workspaceHidden"] and cache_state["rosterRows"] == 0 and not cache_state["studentDialogOpen"] and cache_state["studentDetail"] == 0)
        result["cache_reload"] = cache_state
        errors = _console_errors(session)
        unexpected = [line for line in errors if not ("/api/v1/session" in line and "401" in line)]
        result["console_errors"] = errors
        result["checks"]["console_expected_only"] = not unexpected
        result["pass"] = bool(result["checks"]) and all(result["checks"].values())
    finally:
        _run(session, "close")
    output = evidence_dir / "accessibility-e12-rehearsal.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    result["artifacts"]["json"] = str(output.relative_to(ROOT))
    # Write the final version again with its artifact path included.
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


ARTIFACT_ENV = "KHTN_REMEDIATION_ARTIFACTS"
CONTROL_IDS = ["class-select", "search", "previous", "next", "logout", "presentation-toggle"]

GEOMETRY_JS = """(() => {
  const ids = %s;
  const controls = {};
  for (const id of ids) {
    const node = document.getElementById(id);
    const rect = node ? node.getBoundingClientRect() : null;
    controls[id] = node ? {width: rect.width, height: rect.height, left: rect.left, right: rect.right,
      top: rect.top, bottom: rect.bottom, visible: !node.hidden && rect.width > 0 && rect.height > 0,
      disabled: Boolean(node.disabled), label: node.labels && node.labels[0] ? node.labels[0].textContent.trim() : null,
      ariaLabel: node.getAttribute('aria-label'), inViewport: rect.left >= 0 && rect.right <= document.documentElement.clientWidth}
      : null;
  }
  return {viewportWidth: innerWidth, viewportHeight: innerHeight,
    visualViewportWidth: window.visualViewport ? window.visualViewport.width : null,
    visualViewportScale: window.visualViewport ? window.visualViewport.scale : null,
    devicePixelRatio: window.devicePixelRatio,
    scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth,
    overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth, controls};
})()"""

WORKSPACE_LOGIN_JS = """async () => {
  await page.getByLabel('Tài khoản hư cấu').selectOption('teacher-khtn');
  await page.getByRole('button', {name:'Mở phiên thử nghiệm'}).click();
  await page.waitForSelector('#workspace:not([hidden])');
  await page.waitForSelector('#roster tr');
  return await page.evaluate(() => ({classId: document.querySelector('#class-select').value,
    classes: [...document.querySelectorAll('#class-select option')].map(o => o.value)}));
}"""

WORKSPACE_READY_JS = """async () => {
  await page.waitForSelector('#workspace:not([hidden])');
  await page.waitForSelector('#roster tr');
  return true;
}"""

NETWORK_INSTALL_JS = """async () => {
  await page.evaluate(() => {
    window.__net = [];
    window.__origFetch = window.fetch;
    window.fetch = async (...args) => {
      const started = performance.now();
      const response = await window.__origFetch(...args);
      let body = null;
      try { body = await response.clone().json(); } catch (error) { body = null; }
      window.__net.push({url: String(args[0]), method: (args[1] && args[1].method) || 'GET',
        status: response.status, body, elapsed_ms: performance.now() - started});
      return response;
    };
  });
  return true;
}"""

RIGID_MUTANT_JS = """(() => {
  const node = document.createElement('input');
  node.id = 'rm12-rigid-mutant';
  node.style.cssText = 'width:520px;min-width:520px;flex:0 0 520px;display:block;';
  document.body.appendChild(node);
  const rect = node.getBoundingClientRect();
  const clientWidth = document.documentElement.clientWidth;
  return {scrollWidth: document.documentElement.scrollWidth, clientWidth,
    overflow: document.documentElement.scrollWidth > clientWidth, right: rect.right,
    detected: document.documentElement.scrollWidth > clientWidth || rect.right > clientWidth};
})()"""


def artifact_root(explicit=None):
    root = explicit if explicit is not None else os.environ.get(ARTIFACT_ENV)
    return Path(root) if root else None


def write_artifact(kind, name, payload, *, ext="json", binary=False, root=None):
    base = artifact_root(root)
    if base is None:
        return None
    base.mkdir(parents=True, exist_ok=True)
    path = base / f"{kind}__{name}.{ext}"
    if binary:
        path.write_bytes(payload)
    else:
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    return path


def geometry_expression(ids=None):
    return GEOMETRY_JS % json.dumps(ids or CONTROL_IDS)


def inject_rigid_mutant(browser):
    return browser.eval(RIGID_MUTANT_JS)


def clear_rigid_mutant(browser):
    return browser.eval("() => { const node = document.getElementById('rm12-rigid-mutant'); "
                        "if (node) node.remove(); return true; }")


class Browser:
    def __init__(self, origin, session=None, artifact_dir=None):
        self.origin = origin
        self.session = session or f"mvc-rm12-{uuid4().hex[:10]}"
        self.artifact_dir = Path(artifact_dir) if artifact_dir else artifact_root()
        self.events = []

    def open(self, path="/"):
        code, output = _run(self.session, "open", self.origin + path)
        if code:
            raise RuntimeError(output[-800:])
        return output

    def run(self, javascript, timeout=60.0):
        return _code(self.session, javascript, timeout=timeout)[0]

    def eval(self, javascript, timeout=60.0):
        return _eval(self.session, javascript, timeout=timeout)[0]

    def resize(self, width, height):
        code, output = _run(self.session, "resize", str(width), str(height))
        if code:
            raise RuntimeError(output[-800:])

    def geometry(self, ids=None):
        return self.eval(geometry_expression(ids))

    def set_zoom(self, factor=2):
        self.run("""async () => {
          const cdp = await page.context().newCDPSession(page);
          await cdp.send('Emulation.setPageScaleFactor', {pageScaleFactor: %s});
          await page.waitForTimeout(120);
          return true;
        }""" % factor)
        return self.geometry()

    def reset_zoom(self):
        return self.set_zoom(1)

    def screenshot(self, name, ext="png"):
        code, output = _run(self.session, "screenshot")
        if code:
            raise RuntimeError(output[-800:])
        match = re.search(r"(\.playwright-cli/[^)\s]+\.png)", output)
        destination = None
        if match:
            source = ROOT / match.group(1)
            if source.exists():
                base = self.artifact_dir or (ROOT / ".playwright-cli")
                base.mkdir(parents=True, exist_ok=True)
                destination = base / f"screenshot__{name}.{ext}"
                shutil.copyfile(source, destination)
        return destination

    def login_workspace(self):
        return self.run(WORKSPACE_LOGIN_JS)

    def install_network(self):
        return self.run(NETWORK_INSTALL_JS)

    def network(self):
        return self.eval("() => window.__net || []")

    def console_errors(self):
        return _console_errors(self.session)

    def reload(self):
        code, output = _run(self.session, "reload")
        if code:
            raise RuntimeError(output[-800:])

    def emit(self, kind, name, payload, *, ext="json", binary=False):
        return write_artifact(kind, name, payload, ext=ext, binary=binary, root=self.artifact_dir)

    def close(self):
        _run(self.session, "close")

    def __enter__(self):
        self.open("/")
        return self

    def __exit__(self, *exc):
        self.close()
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="required safety flag for local synthetic runtime")
    parser.add_argument("--origin", default=DEFAULT_ORIGIN)
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence/codex-mvc-20260905-implementation-01")
    parser.add_argument("--no-screenshot", action="store_true")
    args = parser.parse_args()
    if not args.local:
        parser.error("only --local is supported; shared and production runtimes are refused")
    try:
        result = rehearse(args.origin, args.evidence_dir, screenshot=not args.no_screenshot)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"pass": False, "error_type": type(exc).__name__, "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
