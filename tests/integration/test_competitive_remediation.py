from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CASES


def _register(rm: str, cases: dict) -> None:
    @pytest.mark.parametrize('child', sorted(cases))
    def _test(child: str) -> None:
        cases[child]()

    _test.__name__ = f'test_{rm}'
    _test.__qualname__ = _test.__name__
    globals()[_test.__name__] = _test


for _path in sorted(HERE.glob('_remediation_rm*.py')):
    _match = re.fullmatch(r'_remediation_(rm\d+)', _path.stem)
    if _match:
        _register(_match.group(1), _load(_path.stem))
