#!/usr/bin/env python3
"""Create only the isolated loopback MVC development database. Never resets data."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
NAME = "education-mvc-postgres-dev"
IMAGE = "pgvector/pgvector@sha256:c3c84b85691a264aa3c5b8fc1d611e67d42b0cca8596e3d3d22dc2424c12c4e2"


def main():
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    config = LOCAL / "database.json"
    if config.exists():
        settings = json.loads(config.read_text())
    else:
        settings = {"admin_password": secrets.token_urlsafe(32), "runtime_password": secrets.token_urlsafe(32),
                    "identity_password": secrets.token_urlsafe(32), "port": 55439, "container": NAME}
        fd = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(settings, f)
    probe = subprocess.run(["docker", "inspect", NAME], capture_output=True)
    if probe.returncode == 0:
        existing = json.loads(probe.stdout)[0]
        if existing["Config"].get("Labels", {}).get("khtn.purpose") != "isolated-synthetic-development":
            raise SystemExit("Name belongs to another container; refusing to modify it")
        subprocess.run(["docker", "start", NAME], check=True, stdout=subprocess.DEVNULL)
    else:
        envfile = LOCAL / "postgres.env"
        fd = os.open(envfile, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(f"POSTGRES_PASSWORD={settings['admin_password']}\nPOSTGRES_DB=khtn\n")
        subprocess.run(["docker", "run", "--detach", "--name", NAME,
                        "--label", "khtn.purpose=isolated-synthetic-development",
                        "--publish", f"127.0.0.1:{settings['port']}:5432",
                        "--env-file", str(envfile), "--volume", "education-mvc-pgdata:/var/lib/postgresql/data",
                        "--memory", "512m", "--cpus", "1", IMAGE], check=True, stdout=subprocess.DEVNULL)
        envfile.unlink()
    for _ in range(30):
        ready = subprocess.run(["docker", "exec", NAME, "pg_isready", "-U", "postgres", "-d", "khtn"], capture_output=True)
        if ready.returncode == 0:
            print(f"Isolated synthetic PostgreSQL ready on loopback:{settings['port']}; credentials in .local/database.json")
            return
        time.sleep(0.5)
    raise SystemExit("PostgreSQL readiness timeout")


if __name__ == "__main__":
    main()
