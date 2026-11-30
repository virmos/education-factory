import pytest
from khtn.domain.curriculum_graph import cycle_report, validate_graph
from khtn.domain.errors import DomainError


def test_scc_paths_are_actual_closed_edges():
    edges = [('A','C'), ('C','B'), ('B','A'), ('X','X')]
    reports = cycle_report(['A','B','C','X'], edges)
    assert reports == [{'members': ['A','B','C'], 'cycle': ['A','C','B','A']},
                       {'members': ['X'], 'cycle': ['X','X']}]
    for report in reports:
        assert all(pair in edges for pair in zip(report['cycle'], report['cycle'][1:]))


def test_long_chain_and_size_limits():
    nodes = [str(n) for n in range(10000)]
    assert validate_graph(nodes, list(zip(nodes, nodes[1:]))) == []
    with pytest.raises(DomainError) as error:
        validate_graph(nodes + ['extra'], [])
    assert error.value.code == 'GRAPH_LIMIT_EXCEEDED'


def test_content_cycle_reports_path():
    import json
    from pathlib import Path
    from khtn.domain.content import validate_content
    content = json.loads(Path('demo/mvc-v1/content.json').read_text())
    first = content['edges'][0]
    content['edges'][-1] = dict(content['edges'][-1], prerequisite=first['dependent'], dependent=first['prerequisite'])
    with pytest.raises(DomainError) as error:
        validate_content(content)
    assert error.value.code == 'CONTENT_CYCLE'
    assert error.value.fields[0]['cycle'][0] == error.value.fields[0]['cycle'][-1]
