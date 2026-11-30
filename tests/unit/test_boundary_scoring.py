from khtn.domain.scoring_quality import propose_criterion
from khtn.domain.semantic_evaluator import deterministic_infer

CRITERION = {'id': 'crit_mass', 'name': 'Product mass', 'description': 'Calculate product mass',
             'max_points': 1, 'evaluator_kind': 'NUMERIC_WITH_UNIT', 'target_value': 16,
             'target_unit': 'g', 'target_quantity': 'product'}


def test_incidental_number_is_not_answer():
    result = propose_criterion(CRITERION, 'Container 16 g; product 160 g.')
    assert result['awarded_points'] == 0
    assert result['evidence_quote'] == 'product 160 g.'


def test_numeric_evidence_quote_stops_before_sibling_criterion():
    answer = 'product 160 g. Khối lượng các chất được bảo toàn.'
    result = propose_criterion(CRITERION, answer)
    assert result['awarded_points'] == 0
    assert result['evidence_quote'] == 'product 160 g.'
    assert 'Khối lượng các chất' not in result['evidence_quote']


def test_quantity_quote_preserves_decomposed_unicode_boundaries():
    import unicodedata

    quantity = unicodedata.normalize('NFD', 'sản phẩm')
    answer = '🧪 ' + quantity + ' 16 g.'
    criterion = dict(CRITERION, target_quantity=quantity)
    result = propose_criterion(criterion, answer)
    assert result['evidence_quote'] == quantity + ' 16 g.'


def test_correct_target_and_control():
    assert propose_criterion(CRITERION, 'Container 160 g; product 16 g.')['awarded_points'] == 1
    assert propose_criterion(CRITERION, 'Worked example: product 16 g.')['awarded_points'] == 0


def test_unicode_zero_score_anchor():
    answer = '🧪 Sản phẩm: 0.5 × 32 = 160 g.'
    criterion = dict(CRITERION, target_quantity='Sản phẩm')
    result = deterministic_infer({}, {'criteria': [criterion], 'total_max_score': 1}, answer)
    item = result['criteria_scores'][0]
    assert item['awarded_points'] == 0
    quote = item['evidence_quote']
    assert '0.5 × 32 = 160' in quote
    anchor = item['evidence_anchor']
    # Storage offsets are Unicode codepoints, independent of UTF-8 byte length.
    assert answer[anchor['start']:anchor['end']] == quote
    assert len(quote.encode()) > anchor['end'] - anchor['start']


def test_mcq_exact_choice_scoring():
    criterion = {'id': 'crit_choice', 'max_points': 1, 'item_type': 'MCQ', 'target': 'A',
                 'evaluator_kind': 'EXACT_MATCH', 'choices': [{'id':'A','text':'16 g'},{'id':'B','text':'160 g'}]}
    assert propose_criterion(criterion, 'A')['awarded_points'] == 1
    assert propose_criterion(criterion, 'B')['awarded_points'] == 0


def test_true_false_uses_boolean_contract_without_authored_choices():
    criterion = {'id': 'crit_truth', 'max_points': 1, 'item_type': 'TRUE_FALSE',
                 'target': 'true', 'evaluator_kind': 'EXACT_MATCH'}
    assert propose_criterion(criterion, 'true')['awarded_points'] == 1
    assert propose_criterion(criterion, 'false')['awarded_points'] == 0
