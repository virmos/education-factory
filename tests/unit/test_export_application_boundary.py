"""Background jobs and export use cases must not depend on HTTP handlers."""

import ast
from pathlib import Path


def test_export_application_and_worker_do_not_import_transport():
    files = [Path("src/khtn/worker.py"), *Path("src/khtn/application").glob("*.py")]
    assert Path("src/khtn/application/exports.py").is_file()
    for path in files:
        for node in ast.walk(ast.parse(path.read_text())):
            names = (
                [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else []
            )
            assert not any(name.startswith(("khtn.api", "fastapi")) for name in names), str(path)
