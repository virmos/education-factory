"""Disposable PostgreSQL for isolated verification.

`factory-gate.sh verify` must not let candidate migrations touch the persistent
dev cluster, so it starts one `--rm` container for the run and destroys it in a
`finally`. Two live-verified details drive the shape of this module:

* ``postgres -c unix_socket_directories=/pgsock`` alone exits 2, because the
  image's own entrypoint ``psql`` expects ``/var/run/postgresql``. Both
  directories must be listed.
* ``pg_isready`` reports ready before the entrypoint's temporary server has
  stopped, so readiness is two consecutive successful ``SELECT 1`` probes
  rather than a single socket check.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

IMAGE = "pgvector/pgvector@sha256:c3c84b85691a264aa3c5b8fc1d611e67d42b0cca8596e3d3d22dc2424c12c4e2"
CONTAINER_PREFIX = "khtn-verify-"
TEMPLATE_DB = "khtn_template"


def psycopg_connect(dsn: str, autocommit: bool = False):
    import psycopg

    return psycopg.connect(dsn, autocommit=autocommit)


class ContainerError(RuntimeError):
    pass


@dataclass
class DisposablePostgres:
    name: str
    socket_dir: Path
    run_dir: Path
    config: dict = field(default_factory=dict)
    started: bool = False

    @property
    def stage2_config(self) -> Path:
        return self.run_dir / "stage2.json"

    def write_config(self) -> Path:
        """Write the Stage-2 credential file outside the trusted config dir.

        Keeping it out of the read-only config mount is what stops a Stage 3
        browser run from ever being able to read the superuser password.
        """
        self.run_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.run_dir, 0o700)
        payload = {
            "socket_dir": "/pgsock",
            "admin_password": self.config["admin_password"],
            "runtime_password": self.config["runtime_password"],
            "identity_password": self.config["identity_password"],
            "template_db": TEMPLATE_DB,
            "host": str(self.socket_dir),
            "port": None,
            "database": "khtn",
        }
        self.stage2_config.write_text(json.dumps(payload), encoding="utf-8")
        os.chmod(self.stage2_config, 0o600)
        return self.stage2_config

    def dsn(self, database: str = "khtn", user: str = "postgres",
            password: str | None = None) -> str:
        password = password or self.config["admin_password"]
        return (f"postgresql://{user}:{password}@/{database}"
                f"?host={self.socket_dir}")

    def prepare(self, repo: Path) -> dict[str, object]:
        """Migrate and seed ``khtn_template``, provisioning the runtime roles.

        Without this the container served an empty ``khtn`` and the template the
        suite clones from did not exist, so ``--isolated-db`` produced a run that
        could not execute a single integration test. ``scripts/migrate.py``
        already provisions ``khtn_runtime``/``khtn_identity`` and writes
        ``schema_migrations`` when given the local config, so it is called with
        the container's DSN rather than reimplemented here.
        """
        import importlib.util as importlib_util
        import sys as _sys

        migration_path = Path(repo) / "scripts" / "migrate.py"
        if not migration_path.exists():
            raise ContainerError(f"{migration_path} is required to prepare the template")
        spec = importlib_util.spec_from_file_location("factory_migrate", migration_path)
        if spec is None or spec.loader is None:
            raise ContainerError(f"cannot load {migration_path}")
        module = importlib_util.module_from_spec(spec)
        _sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        local_config = {
            "admin_password": self.config["admin_password"],
            "runtime_password": self.config["runtime_password"],
            "identity_password": self.config["identity_password"],
        }
        module.migrate(self.dsn("khtn"), local_config)
        with psycopg_connect(self.dsn("khtn"), autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{TEMPLATE_DB}"')
            admin.execute(f'CREATE DATABASE "{TEMPLATE_DB}"')
        module.migrate(self.dsn(TEMPLATE_DB), local_config)
        self.write_config()
        return {"template_db": TEMPLATE_DB, "roles": ["khtn_runtime", "khtn_identity"]}


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    completed = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=30)
    return completed.returncode == 0


def image_present() -> bool:
    completed = subprocess.run(["docker", "image", "inspect", IMAGE],
                               capture_output=True, text=True, timeout=30)
    return completed.returncode == 0


def start(timeout_seconds: int = 90, repo: Path | None = None) -> DisposablePostgres:
    if not docker_available():
        raise ContainerError("docker is not available")
    if not image_present():
        raise ContainerError(
            f"{IMAGE} is not cached; a verify run must not pull from the network")

    name = CONTAINER_PREFIX + uuid4().hex[:10]
    base = Path("/tmp") / name
    socket_dir = base / "sock"
    run_dir = base / "run"
    socket_dir.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(base, 0o700)
    # The container runs as UID 999 and must create its socket here; the sticky
    # bit is deliberately omitted so rmtree can clean UID-999 files afterwards.
    os.chmod(socket_dir, 0o777)

    config = {
        "admin_password": uuid4().hex + uuid4().hex,
        "runtime_password": uuid4().hex + uuid4().hex,
        "identity_password": uuid4().hex + uuid4().hex,
    }
    env_file = base / "postgres.env"
    env_file.write_text(
        f"POSTGRES_PASSWORD={config['admin_password']}\n"
        "POSTGRES_DB=khtn\n"
        "POSTGRES_INITDB_ARGS=--auth=scram-sha-256\n",
        encoding="utf-8")
    os.chmod(env_file, 0o600)

    instance = DisposablePostgres(name=name, socket_dir=socket_dir,
                                  run_dir=run_dir, config=config)
    try:
        completed = subprocess.run([
            "docker", "run", "-d", "--rm", "--name", name,
            "--network", "none", "--read-only",
            "--cap-drop", "ALL",
            "--cap-add", "CHOWN", "--cap-add", "DAC_OVERRIDE", "--cap-add", "FOWNER",
            "--cap-add", "SETUID", "--cap-add", "SETGID",
            "--tmpfs", "/var/lib/postgresql/data:rw,noexec,nosuid,size=512m",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=128m",
            "--tmpfs", "/var/run/postgresql:rw,noexec,nosuid,size=8m",
            "-v", f"{socket_dir}:/pgsock",
            "--env-file", str(env_file),
            "--memory", "768m", "--cpus", "2", "--pids-limit", "128",
            IMAGE,
            "postgres", "-c", "unix_socket_directories=/var/run/postgresql,/pgsock",
        ], capture_output=True, text=True, timeout=120)
        if completed.returncode != 0:
            raise ContainerError(f"docker run failed: {completed.stderr[-800:]}")
    finally:
        env_file.unlink(missing_ok=True)

    instance.started = True
    wait_ready(instance, timeout_seconds)
    instance.write_config()
    if repo is not None:
        instance.prepare(repo)
    return instance


def wait_ready(instance: DisposablePostgres, timeout_seconds: int = 90) -> None:
    """Require two consecutive successful probes, 300 ms apart.

    A single probe can succeed against the entrypoint's temporary server just
    before it shuts down, which then fails the first real connection.
    """
    import psycopg

    deadline = time.monotonic() + timeout_seconds
    consecutive = 0
    last_error = None
    while time.monotonic() < deadline:
        try:
            with psycopg.connect(instance.dsn(), connect_timeout=3) as connection:
                connection.execute("SELECT 1")
            consecutive += 1
            if consecutive >= 2:
                return
        except Exception as error:  # noqa: BLE001 - probe until the deadline
            consecutive = 0
            last_error = error
        time.sleep(0.3)
    raise ContainerError(f"postgres did not become ready: {last_error}")


def stop(instance: DisposablePostgres | None) -> None:
    if instance is None:
        return
    subprocess.run(["docker", "rm", "-f", instance.name],
                   capture_output=True, text=True, timeout=60)
    shutil.rmtree(instance.run_dir.parent, ignore_errors=True)
    instance.started = False
