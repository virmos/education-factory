"""Remote storage must fail closed on content or configuration mismatch."""

import hashlib
from io import BytesIO
import pytest
from khtn.library import objects
from khtn.domain.errors import DomainError


def test_remote_read_checks_bytes_not_metadata(monkeypatch):
    raw = b"correct source"
    target = {
        "endpoint": "https://objects.example.test",
        "bucket": "private-library",
        "region": "us-east-1",
        "key": "installation/tenant/document/version",
    }

    class Client:
        def get_object(self, **kw):
            return {"Body": BytesIO(b"tampered source"), "ContentLength": len(b"tampered source")}

    monkeypatch.setattr(objects, "client", lambda *args: Client())
    with pytest.raises(DomainError) as caught:
        objects.remote_read(target, None, hashlib.sha256(raw).hexdigest(), len(raw))
    assert caught.value.code == "CONTENT_HASH_MISMATCH"
