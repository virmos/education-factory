"""Owned disposable S3-compatible service; never connect to an existing bucket."""

from contextlib import contextmanager
import json
import os
import subprocess
import time
from uuid import uuid4
import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

IMAGE = "minio/minio@sha256:a1ea29fa28355559ef137d71fc570e508a214ec84ff8083e39bc5428980b015e"


@contextmanager
def object_fixture():
    name = "khtn-library-objects-" + uuid4().hex[:12]
    access, secret = "synthetic-" + uuid4().hex[:12], uuid4().hex + uuid4().hex
    container = None
    try:
        # Docker inherits secrets from environment names; never put their values in argv.
        process = subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--name",
                name,
                "--label",
                "khtn.purpose=isolated-library-objects",
                "--memory",
                "256m",
                "--cpus",
                "1",
                "-p",
                "127.0.0.1::9000",
                "-e",
                "MINIO_ROOT_USER",
                "-e",
                "MINIO_ROOT_PASSWORD",
                IMAGE,
                "server",
                "/data",
            ],
            env={**os.environ, "MINIO_ROOT_USER": access, "MINIO_ROOT_PASSWORD": secret},
            capture_output=True,
            timeout=60,
            check=True,
        )
        container = process.stdout.decode().strip()
        info = json.loads(
            subprocess.run(
                ["docker", "inspect", container], capture_output=True, timeout=15, check=True
            ).stdout
        )[0]
        port = info["NetworkSettings"]["Ports"]["9000/tcp"][0]["HostPort"]
        endpoint = f"http://127.0.0.1:{port}"
        s3 = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name="us-east-1",
            aws_access_key_id=access,
            aws_secret_access_key=secret,
            config=Config(connect_timeout=1, read_timeout=3, retries={"total_max_attempts": 1}),
        )
        for _ in range(60):
            try:
                s3.list_buckets()
                break
            except (BotoCoreError, ClientError):
                time.sleep(0.25)
        else:
            raise RuntimeError("Owned object server not ready")
        bucket = "library-fixture-" + uuid4().hex[:12]
        s3.create_bucket(Bucket=bucket)
        environment = {
            "KHTN_LIBRARY_OBJECT_BACKEND": "s3",
            "KHTN_LIBRARY_S3_ENDPOINT": endpoint,
            "KHTN_LIBRARY_S3_BUCKET": bucket,
            "KHTN_LIBRARY_S3_REGION": "us-east-1",
            "KHTN_LIBRARY_S3_ACCESS_KEY": access,
            "KHTN_LIBRARY_S3_SECRET_KEY": secret,
        }
        yield {
            "client": s3,
            "bucket": bucket,
            "environment": environment,
            "container": container,
            "image": IMAGE,
        }
    finally:
        if container:
            subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=30, check=True)
