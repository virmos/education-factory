from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation

from . import pedagogy_advisor
from .errors import require

POLICY_ID = "pre-policy-v2"
V1_POLICY_ID = "pre-policy-v1"
UNCALIBRATED_LABEL = "UNCALIBRATED"
REAL_REGISTRY_PROVENANCE = "IDENTIFIED_QUALIFIED_EXPERTS"
RI_TABLE_VERSION = "saaty-ri-1987-v1"
RI_TABLE = {
    1: "0", 2: "0", 3: "0.58", 4: "0.90", 5: "1.12", 6: "1.24",
    7: "1.32", 8: "1.41", 9: "1.45", 10: "1.49",
}
CR_THRESHOLD = Decimal("0.10")
RECIPROCAL_TOLERANCE = Decimal("0.000001")
WEIGHT_TOTAL = 100
APPORTIONMENT_VERSION = "largest_remainder_factor_id_v1"
AGGREGATION_METHOD = "geometric_mean_of_reciprocal_matrices_v1"
FACTOR_ORDER = tuple(pedagogy_advisor.WEIGHTS)
DEFAULT_INSTRUCTIONS = (
    "So sanh tung cap yeu to theo thang Saaty 1-9; ma tran doi xung nghich dao; "
    "muc tieu la trong so chinh sach, khong phai xep hang giao vien."
)
LIMITATIONS = {
    "establishes_pedagogy": False,
    "establishes_superior_results": False,
    "evidence_class": "ARITHMETIC_CONSISTENCY_ONLY",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def _decimal(value, field):
    require(not isinstance(value, bool), "POLICY_MATRIX_INVALID", "Ma tran khong hop le.", 422,
            [{"field": field, "code": "number"}])
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        require(False, "POLICY_MATRIX_INVALID", "Ma tran khong hop le.", 422,
                [{"field": field, "code": "number"}])
    require(result.is_finite(), "POLICY_MATRIX_INVALID", "Ma tran phai huu han.", 422,
            [{"field": field, "code": "finite"}])
    return result


def validate_matrix(matrix, size):
    require(isinstance(matrix, (list, tuple)) and len(matrix) == size, "POLICY_MATRIX_INVALID",
            "Ma tran phai vuong theo so yeu to.", 422,
            [{"field": "matrix", "code": "shape"}])
    rows = []
    for i in range(size):
        row = matrix[i]
        require(isinstance(row, (list, tuple)) and len(row) == size, "POLICY_MATRIX_INVALID",
                "Ma tran phai vuong theo so yeu to.", 422,
                [{"field": f"matrix[{i}]", "code": "shape"}])
        rows.append([_decimal(row[j], f"matrix[{i}][{j}]") for j in range(size)])
    for i in range(size):
        require(rows[i][i] == 1, "POLICY_MATRIX_INVALID", "Duong cheo ma tran phai bang 1.", 422,
                [{"field": f"matrix[{i}][{i}]", "code": "diagonal"}])
        for j in range(size):
            require(rows[i][j] > 0, "POLICY_MATRIX_INVALID", "Ma tran phai duong.", 422,
                    [{"field": f"matrix[{i}][{j}]", "code": "positive"}])
            product = rows[i][j] * rows[j][i]
            require(abs(product - 1) <= RECIPROCAL_TOLERANCE, "POLICY_RECIPROCAL",
                    "Ma tran phai doi xung nghich dao.", 422,
                    [{"field": f"matrix[{i}][{j}]", "code": "reciprocal"}])
    return rows


def principal_eigenvector(rows, iterations=2000, tolerance=Decimal("1e-14")):
    size = len(rows)
    vector = [Decimal(1) / Decimal(size)] * size
    for _ in range(iterations):
        updated = [sum(rows[i][j] * vector[j] for j in range(size)) for i in range(size)]
        total = sum(updated)
        updated = [value / total for value in updated]
        delta = max(abs(updated[i] - vector[i]) for i in range(size))
        vector = updated
        if delta <= tolerance:
            break
    return vector


def _ri(size):
    value = RI_TABLE.get(size)
    require(value is not None, "POLICY_RI_MISSING", "Bang RI chua ho tro so yeu to nay.", 422,
            [{"field": "factor_order", "code": "ri"}])
    return Decimal(value)


def consistency(rows):
    size = len(rows)
    if size <= 2:
        return {"n": size, "lambda_max": str(Decimal(size)), "ci": "0", "ri": RI_TABLE[size],
                "cr": "0", "trivial": True}
    vector = principal_eigenvector(rows)
    weighted = [sum(rows[i][j] * vector[j] for j in range(size)) for i in range(size)]
    lambda_max = sum(weighted[i] / vector[i] for i in range(size)) / Decimal(size)
    ci = (lambda_max - Decimal(size)) / Decimal(size - 1)
    ri = _ri(size)
    cr = ci / ri if ri > 0 else Decimal(0)
    return {"n": size, "lambda_max": str(lambda_max), "ci": str(ci), "ri": RI_TABLE[size],
            "cr": str(cr), "trivial": False}


def geometric_mean(matrices):
    count = len(matrices)
    size = len(matrices[0])
    combined = []
    for i in range(size):
        row = []
        for j in range(size):
            product = 1.0
            for matrix in matrices:
                product *= float(matrix[i][j])
            row.append(product ** (1.0 / count))
        combined.append(row)
    return [[Decimal(str(value)) for value in row] for row in combined]


def apportion(vector, factor_order, total=WEIGHT_TOTAL):
    scaled = [Decimal(str(value)) * total for value in vector]
    floors = [int(value) for value in scaled]
    remainders = [scaled[i] - floors[i] for i in range(len(scaled))]
    remaining = total - sum(floors)
    order = sorted(range(len(floors)), key=lambda i: (-remainders[i], factor_order[i]))
    result = list(floors)
    for index in order[:remaining]:
        result[index] += 1
    return {factor_order[index]: result[index] for index in range(len(result))}


def v1_replay_receipt():
    return {
        "policy_version": pedagogy_advisor.POLICY_VERSION,
        "policy_sha256": pedagogy_advisor.policy_sha256(),
        "science_status": pedagogy_advisor.POLICY["science_status"],
        "label": pedagogy_advisor.POLICY["science_status"],
    }


def _registry_experts(registry):
    require(isinstance(registry, dict), "POLICY_UNCALIBRATED",
            "Thieu dang ky chuyen gia da dinh danh.", 422,
            [{"field": "experts_registry", "code": UNCALIBRATED_LABEL}])
    require(registry.get("provenance_class") == REAL_REGISTRY_PROVENANCE, "POLICY_UNCALIBRATED",
            "Dang ky chua chung minh chuyen gia that va doc lap.", 422,
            [{"field": "experts_registry.provenance_class", "code": UNCALIBRATED_LABEL}])
    revision = registry.get("revision")
    require(isinstance(revision, int) and not isinstance(revision, bool) and revision > 0,
            "POLICY_UNCALIBRATED", "Phien ban dang ky chuyen gia khong hop le.", 422,
            [{"field": "experts_registry.revision", "code": UNCALIBRATED_LABEL}])
    experts = registry.get("experts")
    require(isinstance(experts, list) and experts, "POLICY_UNCALIBRATED",
            "Dang ky chuyen gia rong.", 422,
            [{"field": "experts_registry.experts", "code": UNCALIBRATED_LABEL}])
    identifiers = []
    for index, expert in enumerate(experts):
        require(isinstance(expert, dict), "POLICY_UNCALIBRATED", "Chuyen gia khong hop le.", 422,
                [{"field": f"experts_registry.experts[{index}]", "code": UNCALIBRATED_LABEL}])
        expert_id = expert.get("expert_id")
        authority = expert.get("authority")
        provenance = expert.get("provenance")
        require(isinstance(expert_id, str) and expert_id.strip(), "POLICY_UNCALIBRATED",
                "Chuyen gia thieu dinh danh.", 422,
                [{"field": f"experts_registry.experts[{index}].expert_id", "code": UNCALIBRATED_LABEL}])
        require(isinstance(authority, str) and authority.strip(), "POLICY_UNCALIBRATED",
                "Chuyen gia thieu tham quyen.", 422,
                [{"field": f"experts_registry.experts[{index}].authority", "code": UNCALIBRATED_LABEL}])
        require(provenance not in (None, "", [], {}), "POLICY_UNCALIBRATED",
                "Chuyen gia thieu nguon goc.", 422,
                [{"field": f"experts_registry.experts[{index}].provenance", "code": UNCALIBRATED_LABEL}])
        require(expert.get("qualified") is True, "POLICY_UNCALIBRATED",
                "Chuyen gia chua dat chuan.", 422,
                [{"field": f"experts_registry.experts[{index}].qualified", "code": UNCALIBRATED_LABEL}])
        require(expert.get("independent") is True, "POLICY_UNCALIBRATED",
                "Chuyen gia khong doc lap.", 422,
                [{"field": f"experts_registry.experts[{index}].independent", "code": UNCALIBRATED_LABEL}])
        identifiers.append(expert_id)
    require(len(set(identifiers)) == len(identifiers), "POLICY_UNCALIBRATED",
            "Dinh danh chuyen gia bi trung.", 422,
            [{"field": "experts_registry.experts", "code": UNCALIBRATED_LABEL}])
    return experts, revision


def admit_experts(registry, judgments, factor_order=None, factor_definitions=None, instructions=None,
                  oracle_receipt=None, evaluation_manifest=None, approval_receipt=None):
    factor_order = tuple(factor_order or FACTOR_ORDER)
    size = len(factor_order)
    require(size >= 1 and size in RI_TABLE, "POLICY_FACTOR_INVALID", "So yeu to khong hop le.", 422,
            [{"field": "factor_order", "code": "range"}])
    require(len(set(factor_order)) == size, "POLICY_FACTOR_INVALID", "Ma yeu to bi trung.", 422,
            [{"field": "factor_order", "code": "duplicate"}])
    experts, revision = _registry_experts(registry)
    require(isinstance(judgments, list) and len(judgments) == len(experts), "POLICY_JUDGMENT_MISSING",
            "Thieu phan doan cua chuyen gia.", 422, [{"field": "judgments", "code": "required"}])
    by_expert = {}
    for judgment in judgments:
        require(isinstance(judgment, dict), "POLICY_JUDGMENT_MISSING", "Phan doan khong hop le.", 422)
        expert_id = judgment.get("expert_id")
        require(expert_id not in by_expert, "POLICY_JUDGMENT_MISSING", "Phan doan bi trung.", 422,
                [{"field": "judgments", "code": "duplicate"}])
        by_expert[expert_id] = judgment
    require(set(by_expert) == {expert["expert_id"] for expert in experts}, "POLICY_JUDGMENT_MISSING",
            "Phan doan khong khop dang ky chuyen gia.", 422, [{"field": "judgments", "code": "mismatch"}])
    definitions = factor_definitions or {
        factor_id: pedagogy_advisor.POLICY["catalog"].get(factor_id, factor_id) for factor_id in factor_order
    }
    matrices = []
    panel = []
    consistency_results = []
    original = {}
    for expert in experts:
        expert_id = expert["expert_id"]
        judgment = by_expert[expert_id]
        rows = validate_matrix(judgment.get("matrix"), size)
        matrices.append(rows)
        original[expert_id] = [[str(value) for value in row] for row in rows]
        matrix_sha = digest(original[expert_id])
        result = consistency(rows)
        cr = Decimal(result["cr"])
        require(cr < CR_THRESHOLD, "POLICY_CONSISTENCY_REJECTED",
                "Chuyen gia co ty so nhat quan CR khong dat.", 422,
                [{"field": f"matrix_records.{expert_id}.cr", "code": "CR_THRESHOLD"}])
        consistency_results.append({"expert_id": expert_id, **result, "matrix_sha256": matrix_sha,
                                    "threshold": str(CR_THRESHOLD), "passed": True})
        panel.append({"expert_id": expert_id, "authority": expert["authority"],
                      "provenance": expert["provenance"], "dissent": judgment.get("dissent"),
                      "matrix_sha256": matrix_sha, "cr": result["cr"], "trivial": result["trivial"]})
    combined = geometric_mean(matrices)
    combined_result = consistency(combined)
    combined_cr = Decimal(combined_result["cr"])
    require(combined_cr < CR_THRESHOLD, "POLICY_CONSISTENCY_REJECTED",
            "Ma tran ket hop co ty so nhat quan CR khong dat.", 422,
            [{"field": "consistency_results.combined.cr", "code": "CR_THRESHOLD"}])
    vector = principal_eigenvector(combined)
    normalized = [value / sum(vector) for value in vector]
    weights = apportion(normalized, factor_order)
    record = {
        "schema_version": "policy-admission-v2",
        "policy_id": POLICY_ID,
        "release_label": POLICY_ID,
        "factor_order": list(factor_order),
        "factor_definitions": definitions,
        "factor_definitions_hash": digest(definitions),
        "experts_registry_revision": revision,
        "panel": panel,
        "instructions": instructions or DEFAULT_INSTRUCTIONS,
        "original_judgments": original,
        "aggregation_method": AGGREGATION_METHOD,
        "ri_table_version": RI_TABLE_VERSION,
        "ri_table": {str(key): value for key, value in RI_TABLE.items()},
        "ri_table_hash": digest(RI_TABLE),
        "consistency_results": consistency_results,
        "combined_consistency": {"matrix_sha256": digest([[str(value) for value in row] for row in combined]),
                                 **combined_result, "threshold": str(CR_THRESHOLD), "passed": True},
        "weight_vector": [str(value) for value in normalized],
        "weights": weights,
        "integer_apportionment_version": APPORTIONMENT_VERSION,
        "limitations": dict(LIMITATIONS),
        "oracle_receipt": oracle_receipt,
        "evaluation_manifest": evaluation_manifest,
        "approval_receipt": approval_receipt,
        "v1_replay": v1_replay_receipt(),
    }
    record["policy_sha256"] = digest({key: value for key, value in record.items() if key != "policy_sha256"})
    return record
