"""Share a live demo from this machine: the app plus a free Cloudflare quick tunnel.

Usage (from the project folder, with cloudflared installed):

    .venv\\Scripts\\python.exe deploy\\serve_public.py          (Windows)
    .venv/bin/python deploy/serve_public.py                     (macOS/Linux)

It starts the server on 127.0.0.1, waits until it is healthy, opens a tunnel and
prints the public https://<random>.trycloudflare.com link. Ctrl+C stops both.

It refuses to start unless an access code is set (API_KEY in .env or the
environment), because a public link without one lets anyone use your Gemini quota.
The link works only while this machine is on, awake and online, and it changes
every time the tunnel starts. Quick tunnels need no Cloudflare account.
"""

from __future__ import annotations

import argparse
import os
import re
import socket
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
WINDOWS_PATHS = [Path(r"C:\Program Files (x86)\cloudflared\cloudflared.exe"),
                 Path(r"C:\Program Files\cloudflared\cloudflared.exe")]


def find_tunnel_url(line: str) -> str | None:
    """The public link cloudflared prints when a quick tunnel is ready (not its own api.trycloudflare.com)."""
    for m in URL_RE.finditer(line):
        if m.group(0) != "https://api.trycloudflare.com":
            return m.group(0)
    return None


def find_cloudflared(explicit: str | None) -> str | None:
    if explicit:
        return explicit if Path(explicit).is_file() else None
    found = shutil.which("cloudflared")
    if found:
        return found
    return next((str(p) for p in WINDOWS_PATHS if p.is_file()), None)


def check_settings() -> str | None:
    """Return a problem description, or None when the app is ready to be shared."""
    from app.config import get_settings

    s = get_settings()
    if not s.api_key:
        return ("No access code is set. Add a line API_KEY=<a code you choose> to .env, then run this again. "
                "Visitors type that code into the page.")
    if s.llm_provider == "gemini" and not (s.gemini_api_key and s.gemini_api_key.get_secret_value()):
        return "GEMINI_API_KEY is empty in .env; the app can't answer questions without it."
    return None


def proxy_reachable(proxy_url: str, timeout_s: float = 3.0) -> bool:
    """True when the proxy's host:port accepts a TCP connection."""
    parsed = urllib.parse.urlsplit(proxy_url if "://" in proxy_url else "http://" + proxy_url)
    if not parsed.hostname:
        return False
    try:
        with socket.create_connection((parsed.hostname, parsed.port or 8080), timeout=timeout_s):
            return True
    except OSError:
        return False


def child_env() -> dict[str, str]:
    """Environment for the app and the tunnel.

    A proxy configured for another network (Windows keeps it when you switch to a phone hotspot)
    makes every outgoing call fail; when the configured proxy can't be reached, go direct instead.
    """
    env = dict(os.environ)
    proxies = {k: v for k, v in urllib.request.getproxies().items() if k in ("http", "https")}
    dead = [url for url in set(proxies.values()) if not proxy_reachable(url)]
    if dead:
        print(f"The configured proxy {', '.join(sorted(dead))} can't be reached on this network; connecting directly.")
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
            env.pop(key, None)
        env["NO_PROXY"] = env["no_proxy"] = "*"
    return env


def wait_healthy(port: int, timeout_s: float) -> bool:
    # Talk to the local app directly: a system or environment proxy must not intercept 127.0.0.1
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with opener.open(f"http://127.0.0.1:{port}/health", timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:  # noqa: BLE001 - not up yet
            pass
        time.sleep(1)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve the app publicly through a Cloudflare quick tunnel.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--cloudflared", help="Path to cloudflared, if it isn't on PATH")
    args = parser.parse_args()

    problem = check_settings()
    if problem:
        print(problem)
        return 1
    cloudflared = find_cloudflared(args.cloudflared)
    if not cloudflared:
        print("cloudflared not found. Install it (Windows: winget install --id Cloudflare.cloudflared), "
              "open a new terminal, and run this again.")
        return 1

    env = child_env()
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                               "--port", str(args.port)], cwd=ROOT, env=env)
    tunnel = None
    try:
        print(f"Starting the app on http://127.0.0.1:{args.port} ...")
        if not wait_healthy(args.port, 180):
            print("The app did not become healthy within 3 minutes; stopping.")
            return 1
        tunnel = subprocess.Popen([cloudflared, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{args.port}"],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env)
        url_found = threading.Event()
        recent: list[str] = []

        def read_tunnel_output() -> None:
            for line in tunnel.stdout:  # keep draining so cloudflared never blocks on a full pipe
                recent.append(line.rstrip())
                del recent[:-20]
                url = None if url_found.is_set() else find_tunnel_url(line)
                if url:
                    url_found.set()
                    print("\n" + "=" * 70)
                    print(f"  Public link: {url}")
                    print("  Share it with the access code (API_KEY). Ctrl+C stops the app and the tunnel.")
                    print("  Keep this machine on, awake and online while people use it.")
                    print("=" * 70 + "\n", flush=True)

        threading.Thread(target=read_tunnel_output, daemon=True).start()
        if not url_found.wait(60):
            print("The tunnel did not report a link within 60 seconds. Its last messages:")
            print("\n".join("  " + line for line in recent) or "  (none)")
            return 1
        while server.poll() is None and tunnel.poll() is None:
            time.sleep(1)
        print("The app or the tunnel stopped.")
        return 1
    except KeyboardInterrupt:
        print("Stopping ...")
        return 0
    finally:
        for proc in (tunnel, server):
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    sys.exit(main())
