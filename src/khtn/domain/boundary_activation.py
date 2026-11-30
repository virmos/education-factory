"""Tenant-scoped Feature 008 activation and rollback checks."""
from __future__ import annotations

from uuid import UUID

from .errors import require

FEATURE_COLUMNS = {
    "diagnostics": "diagnostics_enabled",
    "recommendations": "recommendation_enabled",
    "graph_imports": "graph_imports_enabled",
}


def state(c, tenant_id: UUID):
    row = c.execute(
        "SELECT tenant_id,diagnostics_enabled,recommendation_enabled,graph_imports_enabled,"
        "release_manifest_sha256,activated_at,deactivated_at,updated_at "
        "FROM boundary_feature_activation WHERE tenant_id=%s",
        (tenant_id,),
    ).fetchone()
    require(row is not None, "BOUNDARY_ACTIVATION_MISSING",
            "Chưa có trạng thái phát hành cho trường này.", 503)
    return row


def require_enabled(c, tenant_id: UUID, feature: str):
    column = FEATURE_COLUMNS.get(feature)
    require(column is not None, "BOUNDARY_FEATURE_INVALID", "Tính năng biên không hợp lệ.", 500)
    row = state(c, tenant_id)
    require(row[column] is True, "BOUNDARY_FEATURE_DISABLED",
            "Tính năng biên đang tạm dừng trong thời gian triển khai.", 503)
    return row


def update(c, tenant_id: UUID, *, diagnostics=None, recommendations=None,
           graph_imports=None, release_manifest_sha256=None, deactivated=False):
    """Update a tenant switch inside the caller's maintenance transaction.

    Application runtime roles receive read access only. Release tooling uses a
    maintenance connection and records the manifest hash when enabling; a
    rollback clears every serving switch while retaining all source tables.
    """
    values = {
        "diagnostics_enabled": diagnostics,
        "recommendation_enabled": recommendations,
        "graph_imports_enabled": graph_imports,
    }
    supplied = {name: value for name, value in values.items() if value is not None}
    require(supplied or deactivated, "BOUNDARY_ACTIVATION_EMPTY",
            "Cần nêu thay đổi trạng thái phát hành.", 422)
    require(all(type(value) is bool for value in supplied.values()),
            "BOUNDARY_ACTIVATION_INVALID", "Trạng thái phát hành phải là boolean.", 422)
    if any(value is True for value in supplied.values()):
        require(isinstance(release_manifest_sha256, str) and len(release_manifest_sha256) == 64,
                "BOUNDARY_MANIFEST_REQUIRED", "Bật tính năng cần hash manifest.", 422)
    if deactivated:
        supplied = {name: False for name in values}
    assignments = [f"{name}=%s" for name in supplied]
    params = list(supplied.values())
    if any(value is True for value in supplied.values()):
        assignments.extend(["release_manifest_sha256=%s", "activated_at=now()", "deactivated_at=NULL"])
        params.append(release_manifest_sha256)
    elif deactivated:
        assignments.extend(["release_manifest_sha256=NULL", "deactivated_at=now()"])
    assignments.append("updated_at=now()")
    params.append(tenant_id)
    return c.execute(
        f"UPDATE boundary_feature_activation SET {', '.join(assignments)} "
        "WHERE tenant_id=%s RETURNING *",
        tuple(params),
    ).fetchone()
