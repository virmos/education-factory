from __future__ import annotations

import json
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from decimal import Decimal
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class ProviderRates(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_per_million: Decimal = Field(ge=0, le=100000, allow_inf_nan=False)
    output_per_million: Decimal = Field(ge=0, le=100000, allow_inf_nan=False)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    version: str = Field(min_length=1, max_length=100)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KHTN_", extra="forbid")
    mode: Literal["synthetic", "production"] = "production"
    database_url: SecretStr
    identity_database_url: SecretStr
    assessment_model_scoring_enabled: bool = False
    assessment_proposal_scoring_enabled: bool = False
    assessment_semantic_scoring_enabled: bool = False
    assessment_semantic_scoring_model_path: str = ""
    assessment_semantic_scoring_device: str = "cpu"
    assessment_auto_approval_enabled: bool = False
    public_origin: str = "http://127.0.0.1:8872"
    build_version: str = "development-unaccepted"
    deployment_id: str = "local-development"
    config_version: str = "development-unaccepted"
    model_version: str = "unavailable"
    ranker_url: str = ""
    ranker_token: SecretStr = SecretStr("")
    model_checkpoint_hash: str = ""
    model_catalog_id: str | None = None
    model_catalog_hash: str | None = None
    content_version: str = "unreviewed"
    region: str = "unselected"
    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: SecretStr = SecretStr("")
    oidc_privileged_acr: list[str] = []
    session_seconds: int = 3600
    max_body_bytes: int = 6 * 1024 * 1024
    library_provider_protocol: Literal["custom", "openai_responses"] = "custom"
    library_provider_url: str = ""
    library_provider_key: SecretStr = SecretStr("")
    library_provider_model: str = "unconfigured"
    library_verifier_model: str = ""
    library_provider_pool: str = Field(default="default", min_length=1, max_length=100)
    library_provider_rates: dict[str, ProviderRates] = Field(default_factory=dict)
    library_provider_timeout_seconds: int = 45
    library_max_context_chars: int = 24000
    library_object_backend: Literal["postgres", "s3"] = "postgres"
    library_s3_endpoint: str = ""
    library_s3_bucket: str = ""
    library_s3_region: str = "us-east-1"
    library_s3_access_key: SecretStr = SecretStr("")
    library_s3_secret_key: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def validate_mode(self):
        origin = urlparse(self.public_origin)
        if origin.path not in {"", "/"} or origin.query or origin.fragment or origin.username:
            raise ValueError("public_origin must be an origin, not a path or credential URL")
        if not 300 <= self.session_seconds <= 8 * 3600:
            raise ValueError("session_seconds outside supported range")
        if self.mode == "synthetic":
            if origin.hostname not in {"127.0.0.1", "localhost", "::1"}:
                raise ValueError("synthetic identities require a loopback origin")
        elif (
            origin.scheme != "https" or not self.oidc_issuer.startswith("https://") or not self.oidc_client_id
        ):
            raise ValueError("production requires HTTPS and explicit OIDC configuration")
        if self.model_catalog_id is not None or self.model_catalog_hash is not None:
            if not (
                self.model_catalog_id
                and len(self.model_catalog_id) <= 100
                and self.model_catalog_hash
                and len(self.model_catalog_hash) == 64
                and all(c in "0123456789abcdef" for c in self.model_catalog_hash)
            ):
                raise ValueError("model catalog requires an explicit ID and SHA-256 pair")
        if self.ranker_url:
            target = urlparse(self.ranker_url)
            if target.username or target.query or target.fragment or target.path not in {"", "/"}:
                raise ValueError("ranker_url must be an explicit private service origin")
            if target.scheme != "https" and not (
                target.scheme == "http" and target.hostname in {"127.0.0.1", "localhost", "::1"}
            ):
                raise ValueError("ranker requires TLS or loopback")
            if (
                len(self.ranker_token.get_secret_value()) < 32
                or len(self.model_checkpoint_hash) != 64
                or self.model_version == "unavailable"
            ):
                raise ValueError("ranker token and pinned model identity required")
        if self.library_object_backend == "s3" or self.library_s3_bucket:
            endpoint = urlparse(self.library_s3_endpoint)
            if self.library_s3_endpoint and (
                endpoint.username
                or endpoint.query
                or endpoint.fragment
                or endpoint.path not in {"", "/"}
                or not (
                    endpoint.scheme == "https"
                    or (
                        self.mode == "synthetic"
                        and endpoint.scheme == "http"
                        and endpoint.hostname in {"127.0.0.1", "localhost"}
                    )
                )
            ):
                raise ValueError("Object endpoint requires HTTPS or an isolated synthetic loopback")
            import re

            if (
                not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", self.library_s3_bucket)
                or not self.library_s3_region
            ):
                raise ValueError("Explicit object bucket and region required")
            if (
                not self.library_s3_access_key.get_secret_value()
                or not self.library_s3_secret_key.get_secret_value()
            ):
                raise ValueError("Explicit object credentials required")
        if self.library_provider_url:
            provider = urlparse(self.library_provider_url)
            if provider.scheme != "https" or provider.username or provider.query or provider.fragment:
                raise ValueError("Library external provider requires a fixed HTTPS URL without credentials")
            if (
                not self.library_provider_key.get_secret_value()
                or self.library_provider_model == "unconfigured"
            ):
                raise ValueError("Library provider requires explicit credentials and model version")
        if (
            not 1 <= self.library_provider_timeout_seconds <= 45
            or not 1000 <= self.library_max_context_chars <= 24000
        ):
            raise ValueError("Library provider limits outside supported range")
        for dsn in [self.database_url, self.identity_database_url]:
            if not dsn.get_secret_value().startswith("postgresql://"):
                raise ValueError("MVC runtime requires PostgreSQL")
        return self


def local_settings(enable_inference=False) -> Settings:
    """Explicit development helper; production never falls back to demo identity."""
    config = json.loads((ROOT / ".local/database.json").read_text())

    def dsn(role, password):
        return f"postgresql://{role}:{password}@127.0.0.1:{config['port']}/khtn"

    inference = {}
    if enable_inference:
        deployment = json.loads((ROOT / ".local/inference/deployment.json").read_text())
        token = (ROOT / ".local/inference/token").read_text().strip()
        inference = {
            "ranker_url": "http://127.0.0.1:8873",
            "ranker_token": token,
            "model_version": deployment["model_version"],
            "model_checkpoint_hash": deployment["checkpoint_sha256"],
            "model_catalog_id": deployment.get("catalog_id"),
            "model_catalog_hash": deployment.get("catalog_sha256"),
        }
    return Settings(
        **inference,
        mode="synthetic",
        database_url=dsn("khtn_runtime", config["runtime_password"]),
        identity_database_url=dsn("khtn_identity", config["identity_password"]),
    )
