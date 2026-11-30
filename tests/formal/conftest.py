"""Formal suites reuse the integration database fixtures.

``tests/formal`` sits outside ``tests/integration``, so pytest does not collect
that package's conftest. Without this shim every state machine would silently
skip for want of ``pg_app``, which is exactly the failure mode these tests exist
to prevent.
"""
from tests.integration.conftest import (  # noqa: F401
    RedactedDSN,
    build_template,
    login,
    pg_app,
    pg_template,
)
