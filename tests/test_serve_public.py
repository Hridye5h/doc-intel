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
    # cloudflared logs its own request address first; that is not the public link
    assert serve_public.find_tunnel_url('ERR Error unmarshaling QuickTunnel response url=https://api.trycloudflare.com') is None


def test_refuses_without_access_code(monkeypatch):
    import app.config as config

    s = config.get_settings().model_copy(update={"api_key": None})
    monkeypatch.setattr(config, "get_settings", lambda: s)
    assert "access code" in serve_public.check_settings().lower()


def test_unreachable_proxy_is_bypassed(monkeypatch):
    monkeypatch.setattr(serve_public.urllib.request, "getproxies",
                        lambda: {"http": "http://10.255.255.1:8080", "https": "http://10.255.255.1:8080"})
    monkeypatch.setattr(serve_public, "proxy_reachable", lambda url, timeout_s=3.0: False)
    monkeypatch.setenv("HTTPS_PROXY", "http://10.255.255.1:8080")
    env = serve_public.child_env()
    assert "HTTPS_PROXY" not in env and env["NO_PROXY"] == "*"


def test_reachable_proxy_is_kept(monkeypatch):
    monkeypatch.setattr(serve_public.urllib.request, "getproxies", lambda: {"https": "http://proxy.example:8080"})
    monkeypatch.setattr(serve_public, "proxy_reachable", lambda url, timeout_s=3.0: True)
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:8080")
    assert serve_public.child_env()["HTTPS_PROXY"] == "http://proxy.example:8080"
