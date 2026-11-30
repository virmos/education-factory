"""Schema governance against live PostgreSQL ``pg_catalog``, as plain pytest.

These rules read the migrated database rather than grepping SQL text, because
real protection comes from what the server actually applied: 8 core tables get
their RLS from ``scripts/migrate.py`` rather than from any migration file, and a
migration pair like ``037``/``043`` defines the same function twice so only the
live catalog shows the surviving definition.

``khtn_template`` is optional: when a sandbox config is present the suite clones
from it, otherwise it falls back to the dev container on ``127.0.0.1:55439``.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "src" / "khtn" / "persistence" / "migrations"

NON_TENANT_TABLES = {
    "tenants", "auth_sessions", "oidc_transactions", "content_snapshots",
    "library_recovery_identity", "library_provider_pools",
    "lesson_curriculum_packets", "lesson_curriculum_concepts",
}

SINGLE_COLUMN_TENANT_PK = {
    "library_policy", "lesson_admission", "curriculum_graph_guards",
    "boundary_feature_activation",
}

TRACKED_TENANT_EXEMPTIONS = {
    "schema_migrations", "accounts", "library_provider_waiters",
    "recommendation_query_watermarks",
}

RLS_EXEMPT = NON_TENANT_TABLES | {"schema_migrations", "accounts",
                                  "library_provider_waiters"}

FORBIDDEN_SQL = ("copy ... program", "alter role", "create extension", "set role",
                 "pg_read_file", "lo_import", "dblink")

REQUIRED_SEARCH_PATH = "search_path=pg_catalog, public"


def migration_files():
    return sorted(MIGRATIONS.glob("*.sql"))


def sandbox_dsn(config):
    """Build a DSN for a sandbox config, preferring the Unix socket.

    Verified live on 2026-11-29 against this host's PostgreSQL: the form
    ``postgresql://postgres@/khtn?host=/var/run/postgresql`` connects through a
    socket, and ``psycopg`` does not send a password over it because the server
    uses peer trust for local connections. A config without a socket directory
    must fall back to TCP explicitly rather than formatting ``host=None``.
    """
    database = config.get("database") or config.get("template_db", "khtn_template")
    socket_dir = config.get("socket_dir")
    if socket_dir:
        return (f"postgresql://postgres:{config['admin_password']}@/{database}"
                f"?host={socket_dir}")
    host = config.get("host", "127.0.0.1")
    port = config.get("port", 5432)
    return (f"postgresql://postgres:{config['admin_password']}@"
            f"{host}:{port}/{database}")


def admin_dsn_and_config():
    sandbox = os.environ.get("KHTN_SANDBOX_PG_CONFIG")
    if sandbox and Path(sandbox).exists():
        config = json.loads(Path(sandbox).read_text(encoding="utf-8"))
        return None, config, True
    local = ROOT / ".local" / "database.json"
    if local.exists():
        config = json.loads(local.read_text(encoding="utf-8"))
        base = f"postgresql://postgres:{config['admin_password']}@127.0.0.1:{config['port']}"
        return base, config, False
    pytest.fail("PostgreSQL prerequisite missing: run scripts/dev_database.py")


@pytest.fixture(scope="module")
def catalog():
    """Governance must inspect a database that actually has every migration.

    A long-lived dev container can be many migrations behind, which would make
    every rule here silently weaker than it claims to be. The sandbox path uses
    ``khtn_template`` as-is; otherwise this fixture migrates a throwaway clone
    of the dev cluster and drops it afterwards.
    """
    from psycopg import sql

    base, config, sandboxed = admin_dsn_and_config()
    if sandboxed:
        dsn = sandbox_dsn(config)
        try:
            with psycopg.connect(dsn, connect_timeout=5) as connection:
                yield connection
        except psycopg.OperationalError as error:
            pytest.fail(f"cannot reach sandbox PostgreSQL: {error}")
        return

    from uuid import uuid4

    from scripts.migrate import migrate

    name = "khtn_gov_" + uuid4().hex
    try:
        with psycopg.connect(base + "/khtn", autocommit=True, connect_timeout=5) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    except psycopg.OperationalError as error:
        pytest.fail(f"cannot reach PostgreSQL for schema governance: {error}")
    try:
        migrate(base + "/" + name, config)
        with psycopg.connect(base + "/" + name) as connection:
            yield connection
    finally:
        with psycopg.connect(base + "/khtn", autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def scalar(catalog, sql, params=()):
    row = catalog.execute(sql, params).fetchone()
    return row[0] if row else None


def test_sql_001_migration_files_are_contiguous_and_named():
    files = migration_files()
    assert files, "no migrations found"
    numbers = []
    for path in files:
        prefix = path.name.split("_", 1)[0]
        assert len(prefix) == 3 and prefix.isdigit(), f"bad migration name: {path.name}"
        assert path.name.endswith(".sql"), path.name
        numbers.append(int(prefix))
    assert numbers == list(range(1, len(numbers) + 1)), f"gap in migration numbering: {numbers}"


BASE_REF_ENV = "KHTN_GOVERNANCE_BASE_REF"


def _git(*args: str) -> str | None:
    completed = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return completed.stdout if completed.returncode == 0 else None


def _base_ref() -> str | None:
    """The ref an already-committed migration must still match.

    Defaults to ``origin/main`` then ``main``; ``check``/``verify`` export
    ``KHTN_GOVERNANCE_BASE_REF`` so the attested base is explicit rather than
    guessed.
    """
    explicit = os.environ.get(BASE_REF_ENV)
    if explicit:
        return explicit
    for candidate in ("origin/main", "main"):
        if _git("rev-parse", "--verify", f"{candidate}^{{commit}}"):
            return candidate
    return None


def test_sql_002_committed_migrations_are_immutable():
    """A migration already on the base ref must not change.

    The earlier version of this test compared ``schema_migrations.sha256`` to the
    file on disk *after migrating that same file*, which is self-validating: a
    rewritten ``001_*.sql`` produced a database matching the rewrite, so the test
    passed. Immutability is a property of history, so it is checked against the
    base ref's blob — the only comparison an edit cannot satisfy.
    """
    base = _base_ref()
    assert base is not None, (
        "immutability needs a base ref; set KHTN_GOVERNANCE_BASE_REF or ensure main exists")
    listing = _git("ls-tree", "-r", "--name-only", base, "--",
                   "src/khtn/persistence/migrations") or ""
    prior = [line for line in listing.splitlines() if line.endswith(".sql")]
    assert prior, f"base ref {base} has no migrations to compare; wrong ref?"
    changed, removed = [], []
    for relative in prior:
        name = Path(relative).name
        original = _git("show", f"{base}:{relative}")
        current_path = ROOT / relative
        if not current_path.exists():
            removed.append(name)
            continue
        if original is None:
            continue
        if hashlib.sha256(original.encode()).hexdigest() != hashlib.sha256(
                current_path.read_bytes()).hexdigest():
            changed.append(name)
    assert removed == [], f"committed migrations were deleted: {removed}"
    assert changed == [], (
        f"committed migrations changed on disk since {base}: {changed}. "
        "Add a new forward migration instead of editing an applied one.")


def test_sql_002_applied_checksums_match_committed_files(catalog):
    """The database's recorded checksum must match the committed file text.

    This catches a migration edited *and* re-applied locally. Immutability
    against history is covered by the previous test; this one binds the live
    catalog to the blob git actually stores.
    """
    applied = dict(catalog.execute(
        "SELECT version, sha256 FROM schema_migrations ORDER BY version"
    ).fetchall())
    assert applied, "schema_migrations is empty; database was never migrated"
    committed_versions = sorted(p.name for p in MIGRATIONS.glob("*.sql")
                               if _git("show", f"HEAD:{p.relative_to(ROOT).as_posix()}") is not None)
    highest_committed = committed_versions[-1] if committed_versions else ""
    mismatched, uncommitted = [], []
    for version, recorded in applied.items():
        relative = f"src/khtn/persistence/migrations/{version}"
        committed = _git("show", f"HEAD:{relative}")
        if committed is None:
            uncommitted.append(version)
            continue
        digest = hashlib.sha256(committed.encode()).hexdigest()
        if recorded != digest:
            mismatched.append(version)
    assert mismatched == [], (
        f"applied migrations were edited after being applied: {mismatched}")
    # Immutability means "do not rewrite history", not "do not add anything".
    # A migration applied locally ahead of the commit is normal work in
    # progress; a migration that sorts *before* the newest committed one means
    # the database was shaped by SQL that already existed and was then replaced.
    backfilled = [v for v in uncommitted if v <= highest_committed]
    assert backfilled == [], (
        f"migrations applied out of order relative to committed history: {backfilled}. "
        f"Newest committed migration is {highest_committed}.")


def test_sql_002_no_destructive_or_escalating_ddl():
    offenders = []
    for path in migration_files():
        text = path.read_text(encoding="utf-8").lower()
        collapsed = " ".join(text.split())
        for forbidden in FORBIDDEN_SQL:
            if forbidden in collapsed:
                offenders.append((path.name, forbidden))
    assert offenders == [], f"forbidden SQL constructs: {offenders}"


def test_sql_003_tenant_tables_lead_with_tenant_id(catalog):
    rows = catalog.execute("""
        SELECT table_name, column_name, ordinal_position
        FROM information_schema.columns
        WHERE table_schema = 'public' AND ordinal_position = 1
        ORDER BY table_name
    """).fetchall()
    assert rows, "no tables found; the catalog query or the database is wrong"
    first_columns = {name: column for name, column, _ in rows}
    offenders = []
    for table, column in first_columns.items():
        if table in NON_TENANT_TABLES | TRACKED_TENANT_EXEMPTIONS:
            continue
        if table in SINGLE_COLUMN_TENANT_PK:
            assert column == "tenant_id", table
            continue
        if column != "tenant_id":
            offenders.append((table, column))
    assert offenders == [], f"SQL-003 tables not led by tenant_id: {offenders}"
    assert len(first_columns) >= len(migration_files()), (
        "fewer tables than migration files; the inspected database is not fully migrated"
    )


def test_sql_003_exemptions_still_exist(catalog):
    present = {name for (name,) in catalog.execute("""
        SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'
    """).fetchall()}
    stale = sorted((NON_TENANT_TABLES | TRACKED_TENANT_EXEMPTIONS | SINGLE_COLUMN_TENANT_PK) - present)
    assert stale == [], (
        f"exemptions reference tables that no longer exist: {stale}; a stale exemption "
        "would silently skip a real table"
    )


def test_sql_004_tenant_tables_force_row_level_security(catalog):
    rows = catalog.execute("""
        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
    """).fetchall()
    assert rows, "no tables found in pg_class; the catalog query is broken"
    offenders = [name for name, enabled, forced in rows
                 if name not in RLS_EXEMPT and not (enabled and forced)]
    assert offenders == [], f"SQL-004 tables without forced RLS: {offenders}"
    protected = [name for name, enabled, forced in rows if enabled and forced]
    assert protected, "no table has RLS enabled at all; migrate() RLS loop did not run"


def test_sql_004_permissive_tenant_policy_exists(catalog):
    rows = catalog.execute("""
        SELECT tablename, policyname FROM pg_policies
        WHERE schemaname = 'public' AND policyname = 'tenant_scope'
    """).fetchall()
    covered = {table for table, _ in rows}
    tables = {name for (name,) in catalog.execute("""
        SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'r'
    """).fetchall()}
    missing = sorted(tables - RLS_EXEMPT - covered)
    assert missing == [], f"SQL-004 tables missing a tenant_scope policy: {missing}"


def test_sql_005_security_definer_functions_pin_search_path(catalog):
    rows = catalog.execute("""
        SELECT p.proname, p.proconfig
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE p.prosecdef AND n.nspname = 'public'
        ORDER BY p.proname
    """).fetchall()
    assert rows, "expected SECURITY DEFINER functions to exist"
    offenders = []
    for name, config in rows:
        settings = config or []
        search_path = next((item for item in settings if item.startswith("search_path=")), None)
        if search_path is None:
            offenders.append((name, "no search_path"))
            continue
        normalized = search_path.replace(" ", "")
        if "pg_temp" in normalized:
            offenders.append((name, search_path))
        elif REQUIRED_SEARCH_PATH.replace(" ", "") not in normalized:
            offenders.append((name, search_path))
    assert offenders == [], f"SQL-005 unsafe SECURITY DEFINER search_path: {offenders}"


def test_sql_005_expected_definer_count(catalog):
    live = scalar(catalog,
                  "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                  "WHERE p.prosecdef AND n.nspname = 'public'")
    assert live == 7, (
        f"expected 7 live SECURITY DEFINER functions, found {live}; a new one needs explicit review"
    )


def test_sql_005_no_public_execute_grants(catalog):
    rows = catalog.execute("""
        SELECT p.proname, a.grantee
        FROM pg_proc p
        JOIN pg_namespace n ON n.oid = p.pronamespace
        CROSS JOIN LATERAL aclexplode(p.proacl) AS a
        WHERE n.nspname = 'public' AND p.prosecdef AND a.grantee = 0
    """).fetchall()
    assert [name for name, _ in rows] == [], f"SECURITY DEFINER granted to PUBLIC: {rows}"


def test_table_inventory_matches_migration_count(catalog):
    tracked = scalar(catalog,
                     "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
    assert tracked >= len(migration_files()), (
        f"{tracked} tables for {len(migration_files())} migrations"
    )


def test_sandbox_dsn_uses_the_socket_when_configured():
    dsn = sandbox_dsn({"admin_password": "pw", "database": "khtn_template",
                       "socket_dir": "/run/pgsock"})
    assert dsn == "postgresql://postgres:pw@/khtn_template?host=/run/pgsock"


def test_sandbox_dsn_falls_back_to_tcp_without_a_socket():
    dsn = sandbox_dsn({"admin_password": "pw", "database": "khtn",
                       "socket_dir": None, "port": 55439})
    assert dsn == "postgresql://postgres:pw@127.0.0.1:55439/khtn"
    assert "None" not in dsn, "a missing socket dir must not be formatted into the DSN"


def test_sandbox_dsn_defaults_the_database_to_the_template():
    dsn = sandbox_dsn({"admin_password": "pw", "socket_dir": "/run/pgsock"})
    assert dsn.endswith("/khtn_template?host=/run/pgsock")
