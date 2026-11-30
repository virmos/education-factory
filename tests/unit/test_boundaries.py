import ast
from pathlib import Path
from khtn.config import Settings
import pytest


def test_domain_has_no_api_provider_or_browser_imports():
    forbidden=('khtn.api','khtn.main','khtn.ai','khtn.integrations','fastapi','httpx')
    for file in Path('src/khtn/domain').glob('*.py'):
        for node in ast.walk(ast.parse(file.read_text())):
            names = [node.module or ''] if isinstance(node,ast.ImportFrom) else [a.name for a in node.names] if isinstance(node,ast.Import) else []
            assert not any(n.startswith(forbidden) for n in names),str(file)


def test_synthetic_cannot_bind_public_identity_configuration():
    with pytest.raises(ValueError):
        Settings(mode='synthetic',database_url='postgresql://local',identity_database_url='postgresql://local',public_origin='https://school.example')
    with pytest.raises(ValueError):
        Settings(database_url='postgresql://local',identity_database_url='postgresql://local')
    with pytest.raises(ValueError):
        Settings(mode='synthetic',database_url='sqlite://local',identity_database_url='postgresql://local')
