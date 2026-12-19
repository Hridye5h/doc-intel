import io

from app import prefetch_models as pm


def test_retries_then_succeeds():
    calls, waits = [], []

    def flaky(name):
        calls.append(name)
        if len(calls) < 3:
            raise ConnectionError("reset")

    out = io.StringIO()
    assert pm.fetch("embedding model", "m", flaky, out=out, sleep=waits.append, tick_s=60)
    assert len(calls) == 3 and waits == [5.0, 15.0]
    assert "attempt 3/3" in out.getvalue() and "ok:" in out.getvalue()


def test_gives_up_after_three_attempts():
    out = io.StringIO()

    def broken(name):
        raise TimeoutError("slow")

    assert not pm.fetch("embedding model", "m", broken, out=out, sleep=lambda s: None, tick_s=60)
    assert "giving up after 3 attempts" in out.getvalue()


def test_cached_model_reports_already_cached():
    out = io.StringIO()
    assert pm.fetch("embedding model", "m", lambda name: None, out=out, sleep=lambda s: None, tick_s=60)
    assert "already cached" in out.getvalue()
