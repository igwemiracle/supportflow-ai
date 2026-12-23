from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from supportflow.api.app import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def data_file(tmp_path: Path) -> Path:
    return tmp_path / "tickets.json"