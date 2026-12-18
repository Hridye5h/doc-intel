import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Point the app at a throwaway data dir before anything imports settings.
_TMP = Path(tempfile.mkdtemp(prefix="docintel_test_"))
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ.setdefault("LOG_LEVEL", "WARNING")
# Unit tests never call the real API: blank credentials and an unreachable base URL.
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:9"
os.environ["LLM_MAX_RETRIES"] = "0"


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
