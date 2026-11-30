"""Missing implementation and malformed inventories must never appear accepted."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.verify_scoring_contracts import select

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('arguments,code,reason', [
    (['--obligation', 'O36'], 4, 'BINDING_MISSING'),
    (['--obligation', 'O99'], 3, 'POLICY_INVALID'),
    (['--obligation', 'O01', '--obligation', 'O01'], 3, 'POLICY_INVALID'),
    (['--gate', 'unknown'], 3, 'POLICY_INVALID'),
])
def test_dispatch_cli_rejects_unbound_or_invalid(tmp_path, arguments, code, reason):
    output = tmp_path / 'receipt.json'
    command = [sys.executable, str(ROOT / 'scripts/verify_scoring_contracts.py'),
               *arguments, '--output', str(output)]
    process = subprocess.run(command, capture_output=True, text=True)
    assert process.returncode == code, process.stderr
    receipt = json.loads(output.read_text())
    assert receipt['exit_code'] == code
    assert receipt.get('reason') == reason or receipt['results'][0]['reason'] == reason
    assert receipt['serving_authorized'] is False
    original = output.read_bytes()
    replay = subprocess.run(command, capture_output=True, text=True)
    assert replay.returncode == 3
    assert json.loads(replay.stdout)['reason'] == 'RUN_EXISTS'
    assert output.read_bytes() == original


def test_gate_inherits_every_prerequisite_and_child():
    ids, entries = select(None, 'G6')
    assert set(ids) == {f'O{i:02}' for i in range(1, 37)}
    assert len(ids) == 36
    assert len(entries['O35']['required_scenario_ids']) == 7
    with pytest.raises(ValueError, match='empty'):
        select([], None)


def test_now_bound_o19_dispatches_with_complete_evidence(tmp_path, monkeypatch):
    import scripts.verify_scoring_contracts as dispatcher

    assert 'O19' in dispatcher.BINDINGS
    adapter = tmp_path / 'adapter.py'
    adapter.write_text('''import json, sys
from pathlib import Path
p = Path(sys.argv[sys.argv.index('--output') + 1])
p.write_text(json.dumps({'status':'ACCEPTED', 'exit_code':0,
    'selected_ids':['O19'], 'executed_ids':['O19'], 'evidenced_ids':['O19']}))
''')
    monkeypatch.setattr(dispatcher, 'BINDINGS', {'O19': (sys.executable, str(adapter))})
    ids, entries = select(['O19'], None)
    assert ids == ['O19']
    result = dispatcher.dispatch(ids, entries, tmp_path)
    assert result['exit_code'] == 0
    assert result['evidenced_ids'] == ['O19']


def test_bound_command_requires_complete_receipt_and_records_artifacts(tmp_path, monkeypatch):
    import scripts.verify_scoring_contracts as dispatcher

    adapter = tmp_path / 'adapter.py'
    adapter.write_text('''import json, sys
from pathlib import Path
p = Path(sys.argv[sys.argv.index('--output') + 1])
p.write_text(json.dumps({'status':'ACCEPTED', 'exit_code':0,
    'selected_ids':['O01'], 'executed_ids':['O01'], 'evidenced_ids':['O01']}))
''')
    monkeypatch.setattr(dispatcher, 'BINDINGS', {'O01': (sys.executable, str(adapter))})
    ids, entries = select(['O01'], None)
    result = dispatcher.dispatch(ids, entries, tmp_path)
    assert result['exit_code'] == 0
    child = result['results'][0]
    assert child['worker_exit'] == 0
    assert child['command'] == [sys.executable, str(adapter), '--output', str(tmp_path / 'O01.json')]
    assert len(child['artifacts']) == 2
    adapter.write_text(adapter.read_text().replace("'evidenced_ids':['O01']", "'evidenced_ids':[]"))
    result = dispatcher.dispatch(ids, entries, tmp_path)
    assert result['exit_code'] == 2
    assert result['results'][0]['reason'] == 'INCOMPLETE_EVIDENCE'
    assert result['evidenced_ids'] == []
