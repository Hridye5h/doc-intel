import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Point the app at a throwaway data dir before anything imports settings.
_TMP = Path(tempfile.mkdtemp(prefix="docintel_test_"))
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ.setdefault("LOG_LEVEL", "WARNING")
# Unit tests never call the real API.
os.environ.pop("ANTHROPIC_API_KEY", None)


@pytest.fixture(scope="session")
def tmp_data_dir() -> Path:
    return _TMP / "data"


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TMP, ignore_errors=True)
