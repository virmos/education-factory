from __future__ import annotations

import json
import os
from pathlib import Path

SIDECAR_ENV = "KHTN_REMEDIATION_SIDECAR"
NONCE_ENV = "KHTN_REMEDIATION_NONCE"


def pytest_collection_modifyitems(session, config, items):
    target = os.environ.get(SIDECAR_ENV)
    if not target:
        return
    payload = {
        "nodeids": [item.nodeid for item in items],
        "nodeid": items[0].nodeid if len(items) == 1 else None,
        "run_nonce": os.environ.get(NONCE_ENV),
    }
    Path(target).write_text(json.dumps(payload), encoding="utf-8")
