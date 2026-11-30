from __future__ import annotations

import contextlib
import hashlib
from collections.abc import Callable
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from scripts.seed_mvc import fixture_id
from tests.integration import conftest
from tests.integration._assessment import TENANT, create_assignment, create_question, submit
from tests.integration.conftest import login

CONTROL_TENANT = fixture_id("school-control")
OWNER = fixture_id("school-demo:teacher-khtn")
MATH = fixture_id("school-demo:teacher-math")
UNASSIGNED = fixture_id("school-demo:unassigned")
CONTROL_OWNER = fixture_id("school-control:control-teacher")
SOURCE_SHA = "a" * 64
PASSAGES = ("Khối lượng được bảo toàn trong bình kín.", "Định luật áp dụng cho mọi phản ứng.")


@contextlib.contextmanager
def _pg():
    generator = conftest.pg_app.__wrapped__()
    value = next(generator)
    try:
        yield value
    finally:
        with contextlib.suppress(StopIteration):
            next(generator)


def _seed(dsn, tenant, owner, title, metadata, state="ACTIVE", passages=PASSAGES):
    document_id, version_id = uuid4(), uuid4()
    with psycopg.connect(dsn) as connection:
        connection.execute(
            "INSERT INTO library_documents(tenant_id,id,owner_id,title,metadata,visibility,state,current_version) "
            "VALUES(%s,%s,%s,%s,%s,'PRIVATE',%s,%s)",
            (tenant, document_id, owner, title, Jsonb(metadata), state, version_id),
        )
        connection.execute(
            "INSERT INTO library_versions(tenant_id,id,document_id,number,filename,media_type,sha256,byte_size,"
            "object_key,state,passage_count) VALUES(%s,%s,%s,1,%s,'txt',%s,4,%s,'READY',%s)",
            (tenant, version_id, document_id, title + ".txt", SOURCE_SHA, f"{document_id}/{version_id}/{SOURCE_SHA}",
             len(passages)),
        )
        for ordinal, text in enumerate(passages, start=1):
            connection.execute(
                "INSERT INTO library_passages(tenant_id,id,version_id,ordinal,location,text,sha256) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s)",
                (tenant, uuid4(), version_id, ordinal, Jsonb({"paragraph": ordinal}), text,
                 hashlib.sha256(text.encode()).hexdigest()),
            )
    return document_id


def _detail(client, document_id):
    response = client.get(f"/api/v1/library/documents/{document_id}")
    return response.status_code, response.json() if response.headers.get("content-type", "").startswith("application/json") else None


def _share(client, path, recipient, key, visibility="TEACHERS"):
    detail = client.get(path).json()
    body = {
        "expected_revision": detail["document"]["revision"],
        "title": detail["document"]["title"],
        "metadata": detail["document"]["metadata"],
        "visibility": visibility,
        "shared_with": [str(recipient)],
        "state": "ACTIVE",
    }
    return client.patch(path, json=body, headers={"Idempotency-Key": key})


def _resources(client):
    response = client.get("/api/v1/library/resources", params={"limit": 100})
    assert response.status_code == 200, response.text
    return response.json()


def _share_case():
    with _pg() as (client, app, dsn):
        document_id = _seed(dsn, TENANT, OWNER, "Nguồn chia sẻ", {"subject": "Hoa", "grade": "8"})
        path = f"/api/v1/library/documents/{document_id}"
        login(client, "teacher-khtn")
        original = client.get(path).json()
        assert _share(client, path, MATH, "cm18-share").status_code == 200
        login(client, "teacher-math")
        status, shared = _detail(client, document_id)
        assert status == 200
        assert set(shared) == {"document", "version", "versions", "passages", "next_offset"}
        assert shared["document"]["owner_id"] == str(OWNER)
        assert shared["document"]["current_version"] == original["document"]["current_version"]
        assert shared["version"]["sha256"] == SOURCE_SHA
        assert [passage["text"] for passage in shared["passages"]] == list(PASSAGES)
        assert str(document_id) in {item["id"] for item in _resources(client)["items"]}
        login(client, "control-teacher")
        assert client.get(path).status_code == 404
        login(client, "teacher-khtn")
        assert client.get(path).status_code == 200


def _copy_lineage():
    with _pg() as (client, app, dsn):
        document_id = _seed(dsn, TENANT, OWNER, "Nguồn mẫu", {"subject": "Hoa", "grade": "8"})
        path = f"/api/v1/library/documents/{document_id}"
        login(client, "teacher-khtn")
        assert _share(client, path, MATH, "cm18-copy-share").status_code == 200
        login(client, "teacher-math")
        source = client.get(path).json()
        source_revision = source["document"]["revision"]
        source_version_id = source["document"]["current_version"]

        stale = client.post(f"{path}/copy", json={"expected_source_revision": source_revision + 5},
                            headers={"Idempotency-Key": "cm18-copy-stale"})
        assert stale.status_code == 409, stale.text
        created = client.post(f"{path}/copy", json={"expected_source_revision": source_revision},
                              headers={"Idempotency-Key": "cm18-copy"})
        assert created.status_code == 201, created.text
        receipt = created.json()
        assert receipt["lineage"] == {
            "source_document_id": str(document_id),
            "source_version_id": source_version_id,
            "source_owner_id": str(OWNER),
            "source_sha256": SOURCE_SHA,
        }
        replay = client.post(f"{path}/copy", json={"expected_source_revision": source_revision},
                             headers={"Idempotency-Key": "cm18-copy"})
        assert replay.json() == receipt
        copy_id = receipt["id"]
        status, copied = _detail(client, copy_id)
        assert status == 200
        assert copied["document"]["owner_id"] == str(MATH)
        assert copied["document"]["metadata"]["resource_lineage"] == receipt["lineage"]
        assert copied["version"]["sha256"] == SOURCE_SHA
        assert [passage["text"] for passage in copied["passages"]] == list(PASSAGES)

        login(client, "unassigned")
        denied = client.post(f"{path}/copy", json={"expected_source_revision": source_revision},
                             headers={"Idempotency-Key": "cm18-copy-denied"})
        assert denied.status_code == 404, denied.text
        login(client, "control-teacher")
        assert client.post(f"{path}/copy", json={"expected_source_revision": source_revision},
                           headers={"Idempotency-Key": "cm18-copy-foreign"}).status_code == 404


def _revoke():
    with _pg() as (client, app, dsn):
        document_id = _seed(dsn, TENANT, OWNER, "Nguồn thu hồi", {"subject": "Hoa", "grade": "8"})
        path = f"/api/v1/library/documents/{document_id}"
        login(client, "teacher-khtn")
        assert _share(client, path, MATH, "cm18-revoke-share").status_code == 200
        login(client, "teacher-math")
        assert client.get(path).status_code == 200
        login(client, "teacher-khtn")
        detail = client.get(path).json()
        revoked = client.patch(path, json={
            "expected_revision": detail["document"]["revision"],
            "title": detail["document"]["title"],
            "metadata": detail["document"]["metadata"],
            "visibility": "PRIVATE",
            "shared_with": [],
            "state": "ACTIVE",
        }, headers={"Idempotency-Key": "cm18-revoke"})
        assert revoked.status_code == 200, revoked.text
        login(client, "teacher-math")
        assert client.get(path).status_code == 404
        assert str(document_id) not in {item["id"] for item in _resources(client)["items"]}
        login(client, "teacher-khtn")
        assert client.get(path).status_code == 200
        assert _share(client, path, MATH, "cm18-revoke-reshare").status_code == 200
        login(client, "teacher-math")
        assert client.get(path).status_code == 200


def _foreign_tenant():
    with _pg() as (client, app, dsn):
        local_id = _seed(dsn, TENANT, OWNER, "Nguồn chung", {"subject": "Hoa", "grade": "8"})
        foreign_id = _seed(dsn, CONTROL_TENANT, CONTROL_OWNER, "Nguồn chung", {"subject": "Hoa", "grade": "8"})
        login(client, "teacher-khtn")
        assert client.get(f"/api/v1/library/documents/{local_id}").status_code == 200
        assert client.get(f"/api/v1/library/documents/{foreign_id}").status_code == 404
        assert str(foreign_id) not in {item["id"] for item in _resources(client)["items"]}
        login(client, "control-teacher")
        assert client.get(f"/api/v1/library/documents/{foreign_id}").status_code == 200
        assert client.get(f"/api/v1/library/documents/{local_id}").status_code == 404


def _learner_denial():
    with _pg() as (client, app, dsn):
        login(client, "teacher-khtn")
        question = create_question(client, key="cm18-question")
        assignment = create_assignment(client, question["id"], key="cm18-assignment")
        login(client, "student-stu-001")
        receipt = submit(client, assignment["id"], question["id"], "Khối lượng được bảo toàn.", key="cm18-submit")
        assert receipt.status_code == 201, receipt.text
        submission_id = receipt.json()["submission_id"]
        document_id = _seed(dsn, TENANT, OWNER, "Nguồn học liệu", {"subject": "Hoa", "grade": "8"})
        path = f"/api/v1/library/documents/{document_id}"
        login(client, "teacher-khtn")
        assert _share(client, path, UNASSIGNED, "cm18-learner-share").status_code == 200
        login(client, "unassigned")
        assert client.get(path).status_code == 200
        assert client.get(f"/api/v1/submissions/{submission_id}").status_code == 404
        login(client, "teacher-khtn")
        assert client.get(f"/api/v1/submissions/{submission_id}").status_code == 200
        login(client, "student-stu-001")
        documents = client.get("/api/v1/library/documents")
        assert documents.status_code == 403 and documents.json()["error"]["code"] == "TEACHER_REQUIRED"
        resources = client.get("/api/v1/library/resources")
        assert resources.status_code == 403 and resources.json()["error"]["code"] == "TEACHER_REQUIRED"
        copied = client.post(f"{path}/copy", json={"expected_source_revision": 1},
                             headers={"Idempotency-Key": "cm18-learner-copy"})
        assert copied.status_code == 403 and copied.json()["error"]["code"] == "TEACHER_REQUIRED"


CASES: dict[str, Callable[[], None]] = {
    "share": _share_case,
    "copy_lineage": _copy_lineage,
    "revoke": _revoke,
    "foreign_tenant": _foreign_tenant,
    "learner_denial": _learner_denial,
}
