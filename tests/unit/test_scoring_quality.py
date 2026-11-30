import inspect

import pytest

from khtn.domain.scoring_quality import (
    coverage,
    opposite_relation,
    propose_criterion,
    relation_consistent,
    relation_reversed,
)
from khtn.domain.errors import DomainError
from khtn.domain.scoring_contract import CONTRADICTED, REQUIRES_REVIEW, SUPPORTED, evaluate_numeric

CONSERVATION = {
    "id": "c1", "name": "Định luật bảo toàn khối lượng", "max_points": 1.0,
    "target": "Tổng khối lượng các chất sản phẩm bằng tổng khối lượng các chất tham gia",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}
DENSITY = {
    "id": "c1", "name": "Công thức khối lượng riêng", "max_points": 1.0,
    "target": "Khối lượng riêng bằng khối lượng chia thể tích",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
VELOCITY = {
    "id": "c1", "name": "Công thức tính vận tốc", "max_points": 1.0,
    "target": "Vận tốc bằng quãng đường chia cho thời gian",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
CHEMICAL = {
    "id": "c1", "name": "Phương trình phản ứng hiđro với oxi", "max_points": 1.0,
    "target": "Hai phân tử hiđro tác dụng với một phân tử oxi tạo thành hai phân tử nước",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
NUMERIC = {
    "id": "c1", "name": "Đổi đơn vị độ dài", "max_points": 1.0,
    "target": "2 mét bằng 200 xăng-ti-mét", "evaluator_kind": "NUMERIC_WITH_UNIT",
    "target_value": 2, "target_unit": "m", "abs_tolerance": "0.01", "rel_tolerance": "0",
    "allowed_tick_values": [0, 25, 50, 75, 100],
}
PARTIAL = {
    "id": "c1", "name": "Tính chất vật lí của oxi", "max_points": 2.0,
    "target": "Oxi là chất khí không màu, không mùi, ít tan trong nước, nặng hơn không khí",
    "evaluator_kind": "HUMAN_ONLY", "allowed_tick_values": [0, 25, 50, 75, 100, 125, 150, 175, 200],
}
ARCHIMEDES = {
    "id": "c1", "name": "Định luật Ác-si-mét", "max_points": 1.0,
    "target": "Lực đẩy Ác-si-mét bằng trọng lượng phần chất lỏng bị vật chiếm chỗ",
    "evaluator_kind": "HUMAN_ONLY", "allowed_tick_values": [0, 25, 50, 75, 100],
}


def test_negated_predicate_avoids_award():
    result = propose_criterion(CONSERVATION, "Khối lượng của các chất KHÔNG được bảo toàn trong phản ứng.")
    assert result["awarded_points"] == 0.0
    assert result["status"] == "CONTRADICTED"


def test_double_negation_resolves_to_positive():
    result = propose_criterion(CONSERVATION, "Khối lượng không thể không được bảo toàn trong phản ứng.")
    assert result["awarded_points"] > 0


def test_reversed_relation_is_rejected():
    result = propose_criterion(DENSITY, "Khối lượng riêng bằng thể tích chia cho khối lượng.")
    assert result["awarded_points"] == 0.0
    assert result["status"] == "CONTRADICTED"


def test_symbolic_formulas_receive_credit():
    assert propose_criterion(VELOCITY, "v = s / t")["awarded_points"] > 0
    assert propose_criterion(DENSITY, "D = m / V")["awarded_points"] > 0


def test_chemical_equation_equivalence():
    result = propose_criterion(CHEMICAL, "2H2 + O2 -> 2H2O")
    assert result["awarded_points"] > 0


def test_correct_but_nonoverlapping_conservation_atoms():
    result = propose_criterion(CONSERVATION, "Số nguyên tử của mỗi nguyên tố không đổi trước và sau phản ứng.")
    assert result["awarded_points"] > 0


def test_numeric_criterion_routes_through_unit_evaluator():
    assert propose_criterion(NUMERIC, "200cm")["awarded_points"] == 1.0
    assert propose_criterion(NUMERIC, "200s")["awarded_points"] == 0.0
    assert propose_criterion(NUMERIC, "2")["awarded_points"] == 0.0


def test_partial_credit_snaps_to_allowed_ticks():
    result = propose_criterion(PARTIAL, "Oxi là chất khí không màu.")
    assert 0 < result["awarded_points"] < PARTIAL["max_points"]


def test_offtopic_and_keyword_soup_are_not_awarded():
    soup = propose_criterion(ARCHIMEDES, "Lực đẩy Ác-si-mét lực đẩy chất lỏng nhúng chìm đúng sai luôn luôn.")
    assert soup["awarded_points"] == 0.0
    off = propose_criterion(CHEMICAL, "Hôm qua em đi chơi với bạn ở công viên rất vui.")
    assert off["awarded_points"] == 0.0


def test_proposals_are_never_authoritative_or_auto_approvable():
    result = propose_criterion(CONSERVATION, "Tổng khối lượng các chất sản phẩm bằng tổng khối lượng các chất tham gia.")
    assert result["authoritative"] is False
    assert result["proposed_ticks"] is None
    assert result["status"] in {"SUPPORTED", "REQUIRES_REVIEW", "CONTRADICTED", "INSUFFICIENT"}


REFRACTION = {
    "id": "c1", "name": "Khúc xạ ánh sáng", "max_points": 1.0,
    "target": "Ánh sáng bị khúc xạ khi truyền từ không khí vào nước",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}
PHOTOSYNTHESIS = {
    "id": "c1", "name": "Sản phẩm quang hợp", "max_points": 1.0,
    "target": "Quang hợp tạo ra khí oxi",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}
MASS = {
    "id": "c1", "name": "Đổi khối lượng", "max_points": 1.0,
    "target": "2 kilôgam bằng 2000 gam", "evaluator_kind": "NUMERIC_WITH_UNIT",
    "target_value": 2, "target_unit": "kg", "abs_tolerance": "0", "rel_tolerance": "0",
    "allowed_tick_values": [0, 25, 50, 75, 100],
}
MULTIPLY = {
    "id": "c1", "name": "Công thức khối lượng", "max_points": 1.0,
    "target": "Khối lượng bằng khối lượng riêng nhân thể tích",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
DRIFT = {
    "id": "c2", "name": "Điều kiện vật nổi", "max_points": 1.0,
    "target": "Vật nổi khi trọng lượng riêng của vật nhỏ hơn trọng lượng riêng của chất lỏng",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}
ARCHIMEDES_SIBLING = "Lực đẩy Ác-si-mét bằng trọng lượng phần chất lỏng bị vật chiếm chỗ"
PRESSURE = {
    "id": "c1", "name": "Công thức áp suất", "max_points": 1.0,
    "target": "Áp suất bằng áp lực chia diện tích bị ép",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
RESISTANCE_UNIT = {
    "id": "c3", "name": "Đơn vị điện trở", "max_points": 1.0,
    "target": "Đơn vị của điện trở là ôm",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}


def test_negation_ignores_fixed_compounds():
    negated = propose_criterion(REFRACTION, "Ánh sáng không bị khúc xạ khi truyền từ không khí vào nước.")
    assert negated["awarded_points"] == 0.0
    affirmed = propose_criterion(REFRACTION, "Ánh sáng bị khúc xạ khi truyền từ không khí vào nước.")
    assert affirmed["awarded_points"] > 0


def test_truth_preserving_and_double_negation_idioms():
    denied = propose_criterion(PHOTOSYNTHESIS, "Không thể phủ nhận rằng quang hợp không tạo ra khí oxi.")
    assert denied["awarded_points"] == 0.0
    double = propose_criterion(PHOTOSYNTHESIS, "Không thể nói rằng quang hợp không tạo ra khí oxi.")
    assert double["awarded_points"] > 0


def test_mass_and_volume_units_convert():
    assert evaluate_numeric("2000g", 2, "kg")["status"] == SUPPORTED
    assert evaluate_numeric("1000ml", 1, "l")["status"] == SUPPORTED
    with pytest.raises(DomainError) as error:
        evaluate_numeric("2000s", 2, "kg")
    assert error.value.code == "SCORING_DIMENSION"


def test_unknown_unit_is_review_not_zero():
    result = propose_criterion(MASS, "2000s")
    assert result["awarded_points"] == 0.0
    assert result["status"] == "REQUIRES_REVIEW"


def test_symbol_multiplication_and_rearrangement():
    assert propose_criterion(MULTIPLY, "m = D.V")["awarded_points"] > 0
    assert propose_criterion(DENSITY, "D = m / V")["awarded_points"] > 0


def test_criterion_must_cover_distinctive_terms_relative_to_siblings():
    answer = "Lực đẩy Ác-si-mét bằng trọng lượng phần chất lỏng bị vật chiếm chỗ."
    assert propose_criterion(DRIFT, answer, None, [ARCHIMEDES_SIBLING])["awarded_points"] == 0.0
    correct = "Vật nổi khi trọng lượng riêng của vật nhỏ hơn trọng lượng riêng của chất lỏng."
    assert propose_criterion(DRIFT, correct, None, [ARCHIMEDES_SIBLING])["awarded_points"] > 0


def test_missing_math_relation_is_rejected():
    soup = propose_criterion(PRESSURE, "Áp suất áp lực diện tích đúng sai luôn luôn.")
    assert soup["awarded_points"] == 0.0
    assert propose_criterion(PRESSURE, "p = F / S")["awarded_points"] > 0


def test_definition_requires_short_unit_value():
    assert propose_criterion(RESISTANCE_UNIT, "Công thức I bằng U chia R.")["awarded_points"] == 0.0
    assert propose_criterion(RESISTANCE_UNIT, "Đơn vị của điện trở là ôm.")["awarded_points"] > 0


VELOCITY = {
    "id": "c1", "name": "Công thức vận tốc", "max_points": 1.0,
    "target": "Vận tốc bằng quãng đường chia thời gian",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
BOILING = {
    "id": "c1", "name": "Nhiệt độ sôi", "max_points": 1.0,
    "target": "Nước sôi ở 100 độ C", "evaluator_kind": "EXACT_MATCH",
    "allowed_tick_values": [0, 25, 50, 75, 100],
}
DENSITY_DEFINITION = {
    "id": "c1", "name": "Định nghĩa khối lượng riêng", "max_points": 1.0,
    "target": "Khối lượng riêng của nước là một gam trên xăng-ti-mét khối",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}
DENSITY_PARAPHRASE = {
    "id": "c1", "name": "Cách tính khối lượng riêng", "max_points": 1.0,
    "target": "Khối lượng riêng bằng khối lượng chia thể tích",
    "evaluator_kind": "SYMBOLIC_RESTRICTED", "allowed_tick_values": [0, 25, 50, 75, 100],
}
MELTING_POINT = {
    "id": "c1", "name": "Điều kiện tan của nước đá", "max_points": 1.0,
    "target": "Nước đá tan ở 0 độ C", "evaluator_kind": "EXACT_MATCH",
    "allowed_tick_values": [0, 25, 50, 75, 100],
}
NEWTON3 = {
    "id": "c1", "name": "Định luật III Newton", "max_points": 1.0,
    "target": "Lực và phản lực có cùng độ lớn và ngược chiều",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}
EVAPORATION = {
    "id": "c1", "name": "Sự bay hơi", "max_points": 1.0,
    "target": "Sự chuyển từ thể lỏng sang thể khí gọi là sự bay hơi",
    "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
}


def test_symbolic_relation_reversal_is_detected():
    assert propose_criterion(VELOCITY, "v = t/s")["awarded_points"] == 0.0
    assert propose_criterion(VELOCITY, "v = s/t")["awarded_points"] > 0
    assert propose_criterion(DENSITY, "D = m / V")["awarded_points"] > 0


def test_symbol_and_word_formula_relation_reversal():
    target = "Cường độ dòng điện bằng hiệu điện thế chia cho điện trở"
    assert relation_reversed("I bằng R chia U.", target) is True
    assert relation_reversed("I bằng U chia R.", target) is False
    assert relation_consistent("I bằng U chia R.", target) is True
    assert relation_reversed("I = R / U.", target) is True
    assert relation_reversed("I = U / R.", target) is False
    ohm = {
        "id": "c1", "name": "Định luật Ôm", "max_points": 1.0, "target": target,
        "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
    }
    assert propose_criterion(ohm, "I bằng U chia R.")["awarded_points"] == 1.0
    reversed_proposal = propose_criterion(ohm, "I bằng R chia U.")
    assert reversed_proposal["awarded_points"] == 0.0
    assert reversed_proposal["status"] == CONTRADICTED


def test_oxidation_electron_antonym_is_contradicted():
    target = "Quá trình oxi hóa là quá trình nhường electron"
    answer = "Quá trình oxi hóa là quá trình nhận electron."
    assert opposite_relation(answer, target) is True
    assert opposite_relation(target, answer) is True
    oxidation = {
        "id": "c1", "name": "Quá trình oxi hóa", "max_points": 1.0, "target": target,
        "evaluator_kind": "EXACT_MATCH", "allowed_tick_values": [0, 25, 50, 75, 100],
    }
    proposal = propose_criterion(oxidation, answer)
    assert proposal["awarded_points"] == 0.0
    assert proposal["status"] == CONTRADICTED
    assert propose_criterion(oxidation, target + ".")["awarded_points"] == 1.0
    assert opposite_relation("Dùng quỳ tím nhận biết dung dịch axit.",
                             "Dùng quỳ tím nhận biết dung dịch axit.") is False


def test_single_component_requires_the_missing_value():
    assert propose_criterion(BOILING, "Nước sôi.")["awarded_points"] == 0.0
    assert propose_criterion(BOILING, "Nước sôi ở 100 độ C.")["awarded_points"] == 1.0


def test_definition_token_collision_does_not_award():
    assert propose_criterion(DENSITY_DEFINITION, "Khối lượng riêng của nước.")["awarded_points"] == 0.0
    assert propose_criterion(DENSITY_DEFINITION,
                             "Khối lượng riêng của nước là một gam trên xăng-ti-mét khối.")["awarded_points"] > 0


def test_truth_preserving_refutation_idioms_affirm():
    for phrase in ("Chẳng thể chối cãi rằng", "Không thể chối cãi rằng",
                   "Khó có thể chối cãi rằng", "Chẳng thể phủ nhận rằng"):
        proposal = propose_criterion(BOILING, f"{phrase} nước sôi ở 100 độ C.")
        assert proposal["awarded_points"] == 1.0, phrase
        assert proposal["status"] == SUPPORTED, phrase
        assert proposal.get("rule_contradiction") is None, phrase
    assert propose_criterion(BOILING, "Nước không sôi ở 100 độ C.")["status"] == CONTRADICTED


def test_hedged_frame_does_not_over_credit():
    hedges = ("Tôi nghi ngờ", "Có lẽ", "Hình như", "Dường như",
              "Người ta nói rằng", "Được cho là")
    for phrase in hedges:
        proposal = propose_criterion(BOILING, f"{phrase} nước sôi ở 100 độ C.")
        assert proposal["awarded_points"] == 0.0, phrase
        assert proposal["status"] == REQUIRES_REVIEW, phrase
    assert propose_criterion(BOILING, "Nước sôi ở 100 độ C.")["awarded_points"] == 1.0
    assert propose_criterion(BOILING, "Chẳng thể chối cãi rằng nước sôi ở 100 độ C.")["awarded_points"] == 1.0
    assert propose_criterion(BOILING, "Nước không sôi ở 100 độ C.")["status"] == CONTRADICTED
    assert propose_criterion(BOILING, "Nước sôi ở 200 độ C.")["awarded_points"] == 0.0


def test_per_unit_paraphrase_is_not_false_deducted():
    result = propose_criterion(DENSITY_PARAPHRASE, "Khối lượng riêng là khối lượng trên một đơn vị thể tích.")
    assert result["awarded_points"] > 0


def test_truth_preserving_negation_is_generalized():
    assert propose_criterion(MELTING_POINT, "Không hề sai khi nói nước đá tan ở 0 độ C.")["awarded_points"] > 0
    assert propose_criterion(MELTING_POINT, "Chẳng hề sai khi khẳng định nước đá tan ở 0 độ C.")["awarded_points"] > 0
    assert propose_criterion(MELTING_POINT, "Nước đá không tan ở 0 độ C.")["awarded_points"] == 0.0


def test_fresh_paraphrases_are_credited():
    assert propose_criterion(NEWTON3, "Phản lực mạnh bằng lực và hướng ngược lại.")["awarded_points"] > 0
    assert propose_criterion(EVAPORATION, "Bay hơi là quá trình chất lỏng biến thành hơi.")["awarded_points"] > 0


def test_coverage_has_no_dead_required_parameter():
    assert "required" not in inspect.signature(coverage).parameters
    assert coverage("Tổng khối lượng được bảo toàn", "Khối lượng được bảo toàn")[1] > 0
