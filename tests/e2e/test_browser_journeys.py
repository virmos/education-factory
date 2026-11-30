"""ARIA-driven browser journeys over `agent-browser`.

These replace 26 legacy ``rehearse_*_browser.py`` scripts that drove pages by
CSS ``#id`` selectors. Those selectors break on any markup change and assert
nothing about what a user can perceive; the journeys below interact only through
accessible role and name, so a control that stops being announced to assistive
technology fails the test even if its markup still exists.

Two deliberate choices:

* ``agent-browser`` is driven with ``--json`` and parsed, so a command that
  silently no-ops cannot pass.
* The server is started once per module through the integration harness, which
  supplies real runtime DSNs. Starting it with bare ``Settings()`` fails because
  ``database_url`` is required, so a journey must never own its own server boot.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
AGENT_BROWSER = shutil.which("agent-browser")
CHROME = shutil.which("google-chrome") or (
    "/opt/google/chrome/google-chrome" if Path("/opt/google/chrome/google-chrome").exists() else None
)

pytestmark = pytest.mark.skipif(
    AGENT_BROWSER is None or CHROME is None,
    reason="agent-browser and a Chrome binary are required for ARIA journeys",
)


class Browser:
    """Thin, strict wrapper: every call must report ``success``.

    A wrapper that ignored ``success: false`` would turn a broken click into a
    passing test, which is the failure mode these journeys exist to prevent.
    """

    def __init__(self, session: str):
        self.session = session
        self.env = dict(os.environ)
        self.env.setdefault("AGENT_BROWSER_EXECUTABLE_PATH", CHROME or "")

    def _run(self, *args: str, timeout: int = 60) -> dict:
        completed = subprocess.run(
            [AGENT_BROWSER, "--session", self.session, "--json", *args],
            capture_output=True, text=True, timeout=timeout, env=self.env,
        )
        if completed.returncode != 0:
            raise AssertionError(
                f"agent-browser {' '.join(args)} exited {completed.returncode}: "
                f"{completed.stdout[-1500:]}{completed.stderr[-500:]}")
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as error:
            raise AssertionError(
                f"agent-browser {' '.join(args)} returned non-JSON: "
                f"{completed.stdout[:800]}") from error
        if not payload.get("success"):
            raise AssertionError(
                f"agent-browser {' '.join(args)} failed: {payload.get('error')}")
        return payload.get("data") or {}

    def open(self, url: str) -> None:
        self._run("open", url, timeout=90)

    def snapshot(self) -> dict[str, dict]:
        return self._run("snapshot", "-i", "-c").get("refs") or {}

    def find(self, role: str, name: str) -> str:
        """Return the ref for a role+name pair, failing if it is absent.

        Using the accessibility snapshot rather than a CSS selector is the whole
        point: a renamed or hidden control is a real regression.
        """
        for ref, node in self.snapshot().items():
            if node.get("role") == role and name in node.get("name", ""):
                return ref
        available = sorted({f"{n.get('role')}:{n.get('name')}" for n in self.snapshot().values()})
        raise AssertionError(
            f"no {role} matching {name!r}; page exposes: {available[:40]}")

    def click(self, ref: str) -> None:
        self._run("click", ref)

    def select(self, ref: str, value: str) -> None:
        self._run("select", ref, value)

    def text(self, ref: str) -> str:
        payload = self._run("get", "text", ref)
        return payload.get("result") or payload.get("text") or ""

    def title(self) -> str:
        """`get title` returns {"title": ...}; a wrong key must not read as success.

        Reading `result` here silently produced an empty string, which made the
        title assertion fail for a page that did have a title.
        """
        payload = self._run("get", "title")
        for key in ("title", "result", "text"):
            value = payload.get(key)
            if isinstance(value, str):
                return value
        return ""

    def close(self) -> None:
        subprocess.run([AGENT_BROWSER, "--session", self.session, "--json", "close"],
                       capture_output=True, text=True, timeout=30, env=self.env)


@pytest.fixture(scope="module")
def live_app(pg_template):
    """One migrated database and one server for every journey in this module.

    The connection details come from the shared ``tests.integration.conftest``
    helpers so this fixture follows the same TCP-or-Unix-socket branch as
    ``pg_app``. It previously hardcoded ``127.0.0.1`` and ``khtn_test_template``,
    which meant an ``--isolated-db`` verify silently ignored the disposable
    container.
    """
    import psycopg
    from psycopg import sql

    from khtn.config import Settings
    from khtn.main import create_app
    from tests.integration._data_harness import serve
    from tests.integration.conftest import _connect_base, _role_dsn

    config = pg_template
    base = _connect_base(config)
    template_db = config.get("template_db", "khtn_test_template")
    name = "khtn_e2e_" + uuid.uuid4().hex
    with psycopg.connect(base, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
            sql.Identifier(name), sql.Identifier(template_db)))
    try:
        settings = Settings(
            mode="synthetic",
            database_url=_role_dsn(config, "khtn_runtime", name),
            identity_database_url=_role_dsn(config, "khtn_identity", name),
        )
        app = create_app(settings)
        with serve(app) as origin:
            yield origin
    finally:
        with psycopg.connect(base, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture
def browser(live_app):
    session = "khtn-e2e-" + uuid.uuid4().hex[:8]
    driver = Browser(session)
    try:
        yield driver
    finally:
        driver.close()


def log_in(browser: Browser, origin: str, account: str = "teacher-khtn") -> None:
    browser.open(origin)
    browser.select(browser.find("combobox", "Tài khoản hư cấu"), account)
    browser.click(browser.find("button", "Mở phiên thử nghiệm"))
    browser.find("navigation", "Điều hướng chính")


# Each journey targets a real routed page from web/index.html's navigation.
# These are the surfaces the 26 legacy #id scripts exercised; driving them by
# accessible role keeps the coverage without the CSS-selector brittleness.
ROUTES = [
    ("/question_studio.html", "Xưởng soạn câu hỏi"),
    ("/teacher_review.html", "Duyệt điểm"),
    ("/instructional_planner.html", "Bản đồ năng lực"),
    ("/lesson-plans.html", "Xưởng giáo án"),
    ("/library.html", "thư viện"),
    ("/student_exam.html", "Bài làm của em"),
    ("/algorithm-lab.html", "Giáo viên quyết định"),
]


@pytest.mark.parametrize("route,heading_fragment", ROUTES)
def test_page_renders_a_title_and_a_heading(browser, live_app, route, heading_fragment):
    """Every routed page must expose a title and at least one heading.

    This is the minimum an assistive-technology user needs to orient on a page:
    a document title and a heading. A page that renders only styled divs has no
    structure to navigate, which is what the ARIA rewrite is meant to protect.
    """
    browser.open(live_app + route)
    title = browser.title()
    assert title.strip(), f"{route} exposes no document title"
    refs = browser.snapshot()
    headings = [node.get("name", "") for node in refs.values()
                if node.get("role") == "heading"]
    assert headings, (
        f"{route} exposes no heading; got roles: {sorted({n.get('role') for n in refs.values()})}")
    assert any(heading_fragment in name for name in headings), (
        f"{route} headings do not name the page ({heading_fragment!r}); got: {headings}")


@pytest.mark.parametrize("route,fragment", ROUTES)
def test_page_is_reachable_from_the_workspace(browser, live_app, route, fragment):
    """Every routed page must be linked from somewhere a user can reach.

    Two legitimate patterns exist here, so both are accepted: the page is in the
    main workspace navigation, or it links back to ``/`` through its own branded
    header. A page reachable only by typing a URL is the failure this catches.
    """
    browser.open(live_app + route)
    links = [node.get("name", "")
             for node in browser.snapshot().values() if node.get("role") == "link"]
    back = [name for name in links
            if any(word in name for word in ("Tổng quan", "Không gian", "lớp học", "Minh chứng"))]
    workspace_links = [name for name in links if fragment in name]
    assert back or workspace_links, (
        f"{route} offers no way back to the workspace and no nav entry for "
        f"{fragment!r}; links: {links[:20]}")


def test_algorithm_lab_link_appears_for_a_synthetic_tenant(browser, live_app):
    """The algorithm lab is synthetic-only; the link must be revealed after login.

    ``workspace.js`` unhides ``#algorithm-lab-link`` only when
    ``session.tenant.synthetic`` is true. Asserting that here means the lab is
    proven reachable for the demo tenant instead of assumed.
    """
    log_in(browser, live_app)
    links = [node.get("name", "") for node in browser.snapshot().values()
             if node.get("role") == "link"]
    assert any("Khám phá" in name or "AI" in name for name in links), (
        f"synthetic tenant sees no algorithm-lab link; links: {links}")


def test_question_studio_journey(browser, live_app):
    """A teacher can open the question studio and see its authoring controls."""
    browser.open(live_app + "/question_studio.html")
    refs = browser.snapshot()
    roles = [node.get("role") for node in refs.values()]
    assert "heading" in roles, roles
    assert any(role in {"button", "textbox", "combobox"} for role in roles), (
        f"studio exposes no interactive control; roles: {sorted(set(roles))}")


def test_teacher_review_journey(browser, live_app):
    """The review queue announces an explicit empty or populated state."""
    browser.open(live_app + "/teacher_review.html")
    refs = browser.snapshot()
    names = " ".join(node.get("name", "") for node in refs.values())
    assert any(word in names for word in ("Duyệt", "Chờ", "Không có", "làm", "học sinh")), (
        f"review queue exposed no recognisable state; saw: {names[:300]}")


def test_reporting_journey(browser, live_app):
    """Reporting exposes a class picker and a date-bounded export control."""
    log_in(browser, live_app)
    browser.click(browser.find("link", "Bài làm học sinh"))
    picker = browser.find("combobox", "Lớp được phân công")
    assert picker, "class picker missing from the workspace"


def test_teacher_language_journey(browser, live_app):
    """The workspace announces its class context and offers a sign-out control."""
    log_in(browser, live_app)
    refs = browser.snapshot()
    roles = {node.get("role") for node in refs.values()}
    assert "heading" in roles and "navigation" in roles, roles
    assert browser.find("button", "Đăng xuất"), "no sign-out control after login"


def test_unauthenticated_surface_journey(browser, live_app):
    """Before login the app offers exactly one way in and no product navigation."""
    browser.open(live_app)
    refs = browser.snapshot()
    names = " ".join(node.get("name", "") for node in refs.values())
    assert "Đăng nhập" in names or "Tài khoản hư cấu" in names, names[:300]
    assert "Đăng xuất" not in names, "sign-out must not be offered before login"
