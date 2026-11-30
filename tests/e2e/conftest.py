"""E2E journeys reuse the integration database and server harness.

``tests/e2e`` sits outside ``tests/integration``, so pytest does not collect that
package's conftest. Importing the fixtures explicitly keeps the journeys from
silently skipping for want of a database.
"""
from tests.integration.conftest import (  # noqa: F401
    RedactedDSN,
    build_template,
    login,
    pg_app,
    pg_template,
)
