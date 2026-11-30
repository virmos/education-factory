import pytest

from khtn.domain.book_graph import validate_book_graph
from khtn.domain.errors import DomainError


def edge(prerequisite, dependent, *, relation_type='LEARNING_PREREQUISITE', confidence='HIGH'):
    return {
        'prerequisite': prerequisite,
        'dependent': dependent,
        'relation_type': relation_type,
        'direction_confidence': confidence,
        'source_ref': {'page': 12, 'region': 'body'},
    }


def proposal(edges):
    return {'schema_version': 'book-graph-v1', 'nodes': ['mass', 'volume', 'density'], 'edges': edges}


def test_formula_and_uncertain_relations_never_enter_activation_edges():
    result = validate_book_graph(proposal([
        edge('mass', 'density', relation_type='EQUATION_ASSOCIATION'),
        edge('volume', 'density', confidence='UNCERTAIN'),
    ]))
    assert result['proposed_edges'] == []
    assert result['activation_edges'] == []
    assert len(result['blocked_edges']) == 2


def test_high_confidence_batch_is_checked_against_existing_graph():
    with pytest.raises(DomainError) as error:
        validate_book_graph(proposal([edge('mass', 'density')]), [('mass', 'volume'), ('volume', 'density')])
    assert error.value.code == 'CURRICULUM_CYCLE_DETECTED'


def test_source_locator_and_asymmetric_orientation_are_preserved():
    result = validate_book_graph(proposal([edge('volume', 'density')]))
    assert result['proposed_edges'] == [('density', 'volume')]
    assert result['edges'][0]['source_ref']['page'] == 12


def test_source_locator_rejects_null_or_non_positive_markers():
    invalid = edge('volume', 'density')
    invalid['source_ref'] = {'page': None, 'locator': ''}
    with pytest.raises(DomainError) as error:
        validate_book_graph(proposal([invalid]))
    assert error.value.code == 'GRAPH_IMPORT_SOURCE_REQUIRED'

    invalid['source_ref'] = {'page': 0}
    with pytest.raises(DomainError) as error:
        validate_book_graph(proposal([invalid]))
    assert error.value.code == 'GRAPH_IMPORT_SOURCE_INVALID'
