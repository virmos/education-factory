from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def _load(stem: str):
    spec = importlib.util.spec_from_file_location(stem, HERE / f"{stem}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build(function_name: str, cases: dict):
    @pytest.mark.parametrize("child", sorted(cases))
    def _test(child: str) -> None:
        cases[child]()

    _test.__name__ = function_name
    _test.__qualname__ = function_name
    return _test


for _path in sorted(HERE.glob("_data_q*.py")):
    _match = re.fullmatch(r"_data_(q\d+)", _path.stem)
    if not _match:
        continue
    _module = _load(_path.stem)
    _function_name = getattr(_module, "FUNCTION")
    globals()[_function_name] = _build(_function_name, dict(getattr(_module, "CASES")))
