from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Request
from pydantic import AwareDatetime, Field
from .auth import principal
from .evidence import Strict
from khtn.domain import vendor
from khtn.governance.authorization import authorize_processing
from khtn.persistence.commands import execute_command

router = APIRouter(prefix='/api/v1')


class SyntheticConnection(Strict):
    vendor_name: Literal['local-synthetic-receiver']
    interface_version: str = Field(min_length=1, max_length=80)
    environment: Literal['SYNTHETIC']
    capabilities: dict = Field(default_factory=dict)


class Delivery(Strict):
    export_id: UUID
    connection_id: UUID


class VendorMapping(Strict):
    entity_type: Literal['CLASS', 'STUDENT', 'ATTEMPT']
    internal_id: UUID
    external_id: str = Field(min_length=1, max_length=160)
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None
    metadata: dict = Field(default_factory=dict)


@router.get('/vendor-connections')
def connections(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c, actor, request.app.state.settings, 'vendor-test')
        return vendor.connections(c, actor)


@router.post('/vendor-connections')
def register(body: SyntheticConnection, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c, actor, request.app.state.settings, 'vendor-test')
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'VENDOR_CONNECTION_CREATE', request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: vendor.register_synthetic_connection(c, actor, payload))


@router.get('/vendor-connections/{connection_id}/mappings')
def list_mappings(connection_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c, actor, request.app.state.settings, 'vendor-test')
        return vendor.mappings(c, actor, connection_id)


@router.post('/vendor-connections/{connection_id}/mappings')
def add_mapping(connection_id: UUID, body: VendorMapping, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c, actor, request.app.state.settings, 'vendor-test')
        payload = body.model_dump(mode='python')
        payload['connection_id'] = connection_id
        return execute_command(c, actor, 'VENDOR_MAPPING_CREATE', request.headers.get('idempotency-key'),
                               {**body.model_dump(mode='json'), 'connection_id': str(connection_id)}, request.state.request_id,
                               lambda: vendor.add_mapping(c, actor, payload))


@router.post('/vendor-deliveries', status_code=202)
def enqueue(body: Delivery, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c, actor, request.app.state.settings, 'vendor-test')
        payload = body.model_dump(mode='json')
        return execute_command(c, actor, 'VENDOR_DELIVERY_CREATE', request.headers.get('idempotency-key'), payload, request.state.request_id,
                               lambda: vendor.enqueue(c, actor, body.export_id, body.connection_id, request.app.state.settings))


@router.get('/vendor-deliveries/{delivery_id}')
def get_delivery(delivery_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        row = vendor.get_delivery(c, actor, delivery_id)
        authorize_processing(c, actor, request.app.state.settings, 'vendor-test', UUID(row['class_id']))
        return row
