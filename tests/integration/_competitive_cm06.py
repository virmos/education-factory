from __future__ import annotations

import contextlib
from collections.abc import Callable
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import TENANT
from tests.integration.conftest import login

CONTROL_TENANT = fixture_id("school-control")
OWNER = fixture_id("school-demo:teacher-khtn")
CONTROL_OWNER = fixture_id("school-control:control-teacher")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _seed(dsn, tenant, owner, title, metadata, state="ACTIVE"):
    document_id, version_id = uuid4(), uuid4()
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO library_documents(tenant_id,id,owner_id,title,metadata,visibility,state,current_version) "
            "VALUES(%s,%s,%s,%s,%s,'PRIVATE',%s,%s)",
            (tenant, document_id, owner, title, Jsonb(metadata), state, version_id),
        )
        connection.execute(
            "INSERT INTO library_versions(tenant_id,id,document_id,number,filename,media_type,sha256,byte_size,"
            "object_key,state) VALUES(%s,%s,%s,1,%s,'txt',%s,4,%s,'READY')",
            (tenant, version_id, document_id, title + ".txt", "a" * 64, f"{document_id}/{version_id}/{'a' * 64}"),
        )
    return document_id


def _items(client, **params):
    response = client.get("/api/v1/library/resources", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _search():
    with _pg() as (client, app, dsn):
        _seed(dsn, TENANT, OWNER, "Định luật bảo toàn khối lượng", {"subject": "Hoa", "grade": "8"})
        _seed(dsn, TENANT, OWNER, "Quang hợp ở thực vật", {"subject": "Sinh", "grade": "8"})
        _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Định luật bảo toàn khối lượng", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        folded = _items(client, q="dinh luat bao toan")
        assert folded["total"] == 1
        assert [item["title"] for item in folded["items"]] == ["Định luật bảo toàn khối lượng"]
        accented = _items(client, q="quang hợp")
        assert accented["total"] == 1
        missing = _items(client, q="phản ứng hạt nhân")
        assert missing["total"] == 0 and missing["items"] == []
        assert client.get("/api/v1/library/resources", params={"q": "x" * 201}).status_code == 422


def _filter():
    with _pg() as (client, app, dsn):
        _seed(dsn, TENANT, OWNER, "Nguồn Hoa 8", {"subject": "Hoa", "grade": "8"})
        _seed(dsn, TENANT, OWNER, "Nguồn Hoa 9", {"subject": "Hoa", "grade": "9"})
        _seed(dsn, TENANT, OWNER, "Nguồn Toán 8", {"subject": "Toán", "grade": "8"})
        _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Nguồn Hoa 8", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        assert _items(client)["total"] == 3
        hoa = _items(client, subject="Hoa")
        assert hoa["total"] == 2
        assert all(item["metadata"]["subject"] == "Hoa" for item in hoa["items"])
        assert _items(client, grade="9")["total"] == 1
        assert _items(client, subject="Hoa", grade="8")["total"] == 1
        assert _items(client, subject="Không tồn tại")["total"] == 0
        _seed(dsn, TENANT, OWNER, "Nguồn lưu trữ", {"subject": "Hoa", "grade": "8"}, state="ARCHIVED")
        assert _items(client)["total"] == 3
        archived = _items(client, status="ARCHIVED")
        assert archived["total"] == 1 and archived["items"][0]["state"] == "ARCHIVED"
        assert _items(client, status="ALL")["total"] == 4
        assert client.get("/api/v1/library/resources", params={"status": "BROKEN"}).status_code == 422


def _sort():
    with _pg() as (client, app, dsn):
        _seed(dsn, TENANT, OWNER, "Gamma", {"subject": "Hoa", "grade": "8"})
        _seed(dsn, TENANT, OWNER, "Alpha", {"subject": "Hoa", "grade": "8"})
        _seed(dsn, TENANT, OWNER, "beta", {"subject": "Hoa", "grade": "8"})
        foreign_id = _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Alpha", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        ascending = [item["title"] for item in _items(client, sort="title")["items"]]
        assert ascending == ["Alpha", "beta", "Gamma"], ascending
        descending = [item["title"] for item in _items(client, sort="title_desc")["items"]]
        assert descending == ["Gamma", "beta", "Alpha"], descending
        default = _items(client)
        assert default["total"] == 3
        assert str(foreign_id) not in {item["id"] for item in default["items"]}
        assert client.get("/api/v1/library/resources", params={"sort": "nonsense"}).status_code == 422


def _count():
    with _pg() as (client, app, dsn):
        for index in range(41):
            _seed(dsn, TENANT, OWNER, f"Nguồn Hoa {index:02d}", {"subject": "Hoa", "grade": "8"})
        _seed(dsn, TENANT, OWNER, "Nguồn Toán", {"subject": "Toán", "grade": "8"})
        _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Nguồn Hoa đối chứng", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        page = _items(client)
        assert page["total"] == 42
        assert len(page["items"]) == 40
        assert page["total"] > len(page["items"])
        hoa = _items(client, subject="Hoa")
        assert hoa["total"] == 41
        assert len(hoa["items"]) == 40


def _pagination():
    with _pg() as (client, app, dsn):
        for index in range(41):
            _seed(dsn, TENANT, OWNER, f"Nguồn Hoa {index:02d}", {"subject": "Hoa", "grade": "8"})
        foreign_id = _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Nguồn Hoa ngoài", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        first = _items(client, limit=40)
        assert first["total"] == 41 and len(first["items"]) == 40
        second = _items(client, limit=40, offset=40)
        assert second["total"] == 41 and len(second["items"]) == 1
        identities = {item["id"] for item in first["items"]} | {item["id"] for item in second["items"]}
        assert len(identities) == 41
        assert str(foreign_id) not in identities
        assert client.get("/api/v1/library/resources", params={"limit": 0}).status_code == 422
        assert client.get("/api/v1/library/resources", params={"limit": 101}).status_code == 422
        assert client.get("/api/v1/library/resources", params={"offset": -1}).status_code == 422


def _metadata_reset():
    with _pg() as (client, app, dsn):
        document_id = _seed(dsn, TENANT, OWNER, "Nguồn A", {"subject": "Hoa", "grade": "8"})
        _seed(dsn, TENANT, OWNER, "Nguồn B", {"subject": "Toán", "grade": "8"})
        foreign_id = _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Nguồn A", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        first = _items(client, subject="Hoa")
        assert first["total"] == 1
        assert str(foreign_id) not in {item["id"] for item in first["items"]}
        assert _items(client)["total"] == 2
        detail = client.get(f"/api/v1/library/documents/{document_id}").json()
        body = {
            "expected_revision": detail["document"]["revision"],
            "title": "Nguồn A",
            "metadata": {"subject": "Toán", "grade": "8"},
            "visibility": "PRIVATE",
            "shared_with": [],
            "state": "ACTIVE",
        }
        changed = client.patch(
            f"/api/v1/library/documents/{document_id}", json=body, headers={"Idempotency-Key": "cm06-reset"}
        )
        assert changed.status_code == 200, changed.text
        assert _items(client, subject="Hoa")["total"] == 0
        moved = _items(client, subject="Toán")
        assert moved["total"] == 2
        reset = _items(client, subject="Hoa")
        assert reset["total"] == 0 and reset["items"] == []


CASES: dict[str, Callable[[], None]] = {
    "search": _search,
    "filter": _filter,
    "sort": _sort,
    "count": _count,
    "pagination": _pagination,
    "metadata_reset": _metadata_reset,
}
