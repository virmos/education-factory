"""Registry of toolchain adapters, so the gate spine holds no language names."""
from __future__ import annotations

from pathlib import Path

import go_adapter
import language_adapter

ADAPTERS: tuple[language_adapter.LanguageAdapter, ...] = (
    go_adapter.GoAdapter(),
)


def adapters_for(paths: list[str]) -> list[language_adapter.LanguageAdapter]:
    return [adapter for adapter in ADAPTERS if adapter.detects(paths)]


def requires_any(paths: list[str]) -> bool:
    return bool(adapters_for(paths))


def control_files() -> frozenset[str]:
    names: frozenset[str] = frozenset()
    for adapter in ADAPTERS:
        names = names | adapter.control_files()
    return names


def scanner_roots(repo: Path, ref: str) -> tuple[str, ...]:
    roots = ("tests/",)
    for adapter in ADAPTERS:
        roots = roots + adapter.scanner_roots(repo, ref)
    return tuple(dict.fromkeys(roots))
