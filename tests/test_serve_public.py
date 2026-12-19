"""The public-demo launcher: link parsing and the access-code requirement (no network, no tunnel)."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "serve_public", Path(__file__).resolve().parent.parent / "deploy" / "serve_public.py")
serve_public = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(serve_public)


def test_finds_quick_tunnel_link():
    line = "2026-12-20T10:00:00Z INF |  https://quiet-river-1234.trycloudflare.com                      |"
    assert serve_public.find_tunnel_url(line) == "https://quiet-river-1234.trycloudflare.com"
    assert serve_public.find_tunnel_url("INF Starting tunnel") is None


def test_refuses_without_access_code(monkeypatch):
    import app.config as config

    s = config.get_settings().model_copy(update={"api_key": None})
    monkeypatch.setattr(config, "get_settings", lambda: s)
    assert "access code" in serve_public.check_settings().lower()
