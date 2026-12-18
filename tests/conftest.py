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
os.environ["LLM_PROVIDER"] = "gemini"
os.environ["GEMINI_API_KEY"] = ""  # environment beats .env, so the real key is never loaded in tests
os.environ["GOOGLE_API_KEY"] = ""

# Hard guard: no test may reach a model API, whatever the configuration.
import socket  # noqa: E402

_BLOCKED_HOSTS = ("googleapis.com", "anthropic.com", "generativelanguage")
_real_getaddrinfo = socket.getaddrinfo


def _guarded_getaddrinfo(host, *args, **kwargs):
    if isinstance(host, str) and any(b in host for b in _BLOCKED_HOSTS):
        raise OSError(f"network access to {host} is blocked in tests")
    return _real_getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _guarded_getaddrinfo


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
