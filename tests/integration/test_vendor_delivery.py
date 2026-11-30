"""Durable vendor outbox/readback contract for the synthetic development receiver.

The receiver is deliberately local and synthetic. These tests prove the
outbox, lease, receipt and readback behavior without claiming an A3 production
vendor integration.
"""
import json
from pathlib import Path
from uuid import uuid4

import psycopg

from .conftest import login
from .test_evidence import post
from .test_reporting import evidence, draft, approve, export
from scripts.seed_mvc import fixture_id
from khtn.domain import vendor
from khtn.worker import run_vendor_once


TENANT = fixture_id("school-demo")


def ready_export(client):
    login(client)
    evidence(client)
    comment = approve(client, draft(client)[0])
    assert comment.status_code == 200, comment.text
    manifest = export(client, [comment.json()])
    assert manifest.status_code == 200, manifest.text
    return manifest.json()


def register(client, key="vendor-connection-once"):
    response = post(client, "/vendor-connections", {
        "vendor_name": "local-synthetic-receiver",
        "interface_version": "synthetic-v1",
        "environment": "SYNTHETIC",
        "capabilities": {"receipt_readback": True, "row_level_ack": True},
    }, key)
    assert response.status_code == 200, response.text
    return response


def test_durable_vendor_receipt_readback_and_scope_control(pg_app):
    client, app, dsn = pg_app
    manifest = ready_export(client)
    connection = register(client).json()
    # The command is replayable with the same payload and rejects a reused key
    # when the payload changes.
    replay = register(client).json()
    assert replay == connection
    conflict = post(client, "/vendor-connections", {
        "vendor_name": "local-synthetic-receiver",
        "interface_version": "synthetic-v2",
        "environment": "SYNTHETIC",
    }, "vendor-connection-once")
    assert conflict.status_code == 409
    assert post(client, "/vendor-connections", {
        "vendor_name": "remote-school-vendor",
        "interface_version": "v1",
        "environment": "PRODUCTION",
    }).status_code == 422

    queued = post(client, "/vendor-deliveries", {
        "export_id": manifest["id"],
        "connection_id": connection["id"],
    }, "delivery-once")
    assert queued.status_code == 202, queued.text
    delivery_id = queued.json()["id"]
    before = client.get(f"/api/v1/vendor-deliveries/{delivery_id}")
    assert before.status_code == 200 and before.json()["state"] == "QUEUED"
    assert before.json()["receipt_path"] is None

    received = run_vendor_once(app.state.db, app.state.settings, TENANT)
    assert received and received["state"] == "RECEIVED"
    assert run_vendor_once(app.state.db, app.state.settings, TENANT) is None

    after = client.get(f"/api/v1/vendor-deliveries/{delivery_id}")
    assert after.status_code == 200, after.text
    detail = after.json()
    assert detail["state"] == "RECEIVED"
    assert detail["received_count"] == len(manifest["rows"])
    assert detail["rejected_count"] == 0
    assert detail["receipt_id"] == received["receipt_id"]
    assert [event["phase"] for event in detail["events"]] == ["RECEIVE"]

    receipt_path = Path(detail["receipt_path"])
    assert receipt_path.is_file()
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["receipt_id"] == detail["receipt_id"]
    assert receipt["request_hash"] == detail["request_hash"]
    assert receipt["accepted_count"] == len(manifest["rows"])
    assert receipt["rejected_count"] == 0
    assert {row["comment_id"] for row in receipt["rows"]} == {row["comment_id"] for row in manifest["rows"]}

    # A different synthetic tenant cannot read the delivery through RLS and
    # class authorization, even when it knows the opaque identifier.
    login(client, "control-teacher")
    assert client.get(f"/api/v1/vendor-deliveries/{delivery_id}").status_code == 404


def test_vendor_readback_mismatch_retries_then_recovers(pg_app, monkeypatch):
    client, app, dsn = pg_app
    manifest = ready_export(client)
    connection = register(client, "vendor-connection-mismatch").json()
    queued = post(client, "/vendor-deliveries", {
        "export_id": manifest["id"],
        "connection_id": connection["id"],
    }, "delivery-mismatch")
    assert queued.status_code == 202, queued.text
    delivery_id = queued.json()["id"]

    original = vendor._synthetic_send

    def mismatched(job):
        receipt = original(job)
        receipt["accepted_count"] = max(0, receipt["accepted_count"] - 1)
        return receipt

    monkeypatch.setattr(vendor, "_synthetic_send", mismatched)
    failed = run_vendor_once(app.state.db, app.state.settings, TENANT)
    assert failed["state"] == "RETRY" and failed["error_code"] == "VENDOR_READBACK"
    detail = client.get(f"/api/v1/vendor-deliveries/{delivery_id}").json()
    assert detail["state"] == "RETRY" and detail["error_code"] == "VENDOR_READBACK"
    assert detail["events"][-1]["phase"] == "ERROR"

    # Make the bounded retry available, then run the real adapter and verify
    # that the same outbox row reaches a single RECEIVED terminal state.
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE vendor_deliveries SET available_at=now() WHERE id=%s", (delivery_id,))
    monkeypatch.setattr(vendor, "_synthetic_send", original)
    recovered = run_vendor_once(app.state.db, app.state.settings, TENANT)
    assert recovered["state"] == "RECEIVED"
    final = client.get(f"/api/v1/vendor-deliveries/{delivery_id}").json()
    assert final["state"] == "RECEIVED"
    assert [event["outcome"] for event in final["events"]] == ["VENDOR_READBACK", "RECEIVED"]


def test_expired_final_vendor_lease_is_terminalized(pg_app):
    client, app, dsn = pg_app
    manifest = ready_export(client)
    connection = register(client, "vendor-connection-lease").json()
    queued = post(client, "/vendor-deliveries", {
        "export_id": manifest["id"],
        "connection_id": connection["id"],
    }, "delivery-lease")
    assert queued.status_code == 202, queued.text
    delivery_id = queued.json()["id"]
    with psycopg.connect(dsn) as db:
        db.execute("""UPDATE vendor_deliveries SET state='SENDING', attempts=5,
            lease_token=%s, lease_until=now()-interval '1 second' WHERE id=%s""",
                   (uuid4(), delivery_id))
    assert run_vendor_once(app.state.db, app.state.settings, TENANT) is None
    detail = client.get(f"/api/v1/vendor-deliveries/{delivery_id}").json()
    assert detail["state"] == "FAILED" and detail["error_code"] == "LEASE_EXHAUSTED"


def test_vendor_external_id_mapping_is_temporal_and_scoped(pg_app):
    client, app, dsn = pg_app
    manifest = ready_export(client)
    connection = register(client, "vendor-connection-mapping").json()
    payload = {
        "entity_type": "STUDENT",
        "internal_id": str(fixture_id("stu-001")),
        "external_id": "VN-8A1-0001",
        "valid_from": "2026-09-01T00:00:00+07:00",
        "valid_to": "2027-08-01T00:00:00+07:00",
        "metadata": {"source": "school-test-roster"},
    }
    first = post(client, f"/vendor-connections/{connection['id']}/mappings", payload, "mapping-once")
    assert first.status_code == 200, first.text
    assert post(client, f"/vendor-connections/{connection['id']}/mappings", payload, "mapping-once").json() == first.json()
    changed = {**payload, "external_id": "VN-8A1-9999"}
    assert post(client, f"/vendor-connections/{connection['id']}/mappings", changed, "mapping-once").status_code == 409
    listed = client.get(f"/api/v1/vendor-connections/{connection['id']}/mappings")
    assert listed.status_code == 200 and listed.json()["items"][0]["external_id"] == "VN-8A1-0001"
    foreign = {**payload, "entity_type": "CLASS", "internal_id": str(fixture_id("class-control"))}
    assert post(client, f"/vendor-connections/{connection['id']}/mappings", foreign, "mapping-foreign").status_code == 404
    delivery = post(client, "/vendor-deliveries", {"export_id": manifest["id"], "connection_id": connection["id"]}, "mapping-delivery")
    assert delivery.status_code == 202, delivery.text
    assert run_vendor_once(app.state.db, app.state.settings, TENANT)["state"] == "RECEIVED"
    receipt = client.get(f"/api/v1/vendor-deliveries/{delivery.json()['id']}").json()
    receipt_rows = json.loads(Path(receipt["receipt_path"]).read_text(encoding="utf-8"))["rows"]
    assert receipt_rows[0]["student_external_id"] == "VN-8A1-0001"
