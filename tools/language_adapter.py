"""The contract every toolchain adapter implements.

``factory_gate.py`` used to reach into ``go_adapter`` from five separate
functions and branch on the language inline. That worked for two languages and
would not survive a third: each new language meant editing the shared spine.
This module states the six things the spine needs from an adapter, so adding a
language is a new module plus one registration.

The protocol is deliberately structural (``typing.Protocol``) rather than a base
class: adapters are ordinary modules, and tests can pass a stub without
inheritance.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class AdapterResult:
    """What every adapter stage returns.

    ``returncode`` is the only field the verdict reads; the rest is evidence for
    a human. ``skipped`` distinguishes "there was nothing to check" from "the
    check could not run", which must never be conflated in the verdict.
    """

    skipped: bool = False
    returncode: int = 0
    findings: list[str] = field(default_factory=list)
    error: str | None = None
    seconds: float = 0.0
    detail: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.skipped or (self.returncode == 0 and not self.findings)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"skipped": self.skipped,
                                   "returncode": self.returncode,
                                   "findings": self.findings,
                                   "seconds": self.seconds}
        if self.error:
            payload["error"] = self.error
        payload.update(self.detail)
        return payload

    @classmethod
    def failed(cls, code: str, message: str) -> "AdapterResult":
        """A stage that could not run. Never a skip: absence is not a pass."""
        return cls(skipped=False, returncode=1, error=code, findings=[message])


@runtime_checkable
class LanguageAdapter(Protocol):
    """Six responsibilities the gate spine delegates to a language module."""

    name: str

    def detects(self, paths: list[str]) -> bool:
        """True when this adapter is responsible for at least one changed path."""
        ...

    def verify(self, repo: Path, paths: list[str], state_dir: Path,
               hermetic: bool = False) -> AdapterResult:
        """Run the language's static and test stages. Must fail closed."""
        ...

    def count_tests(self, source: str) -> int:
        """Count test functions in one file's text, using the toolchain's rule."""
        ...

    def count_skips(self, source: str) -> int:
        """Count skip sites that would silently remove a test from the run."""
        ...

    def scanner_roots(self, repo: Path, ref: str) -> tuple[str, ...]:
        """Directories whose test files this adapter's skip scan must cover."""
        ...

    def control_files(self) -> frozenset[str]:
        """Build/tooling filenames whose edit must require human approval."""
        ...
