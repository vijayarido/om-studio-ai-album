"""Desktop entry point.

Run modes:
  * Normal (double-click the .exe): starts the local server and opens the UI in
    an Edge/Chrome app window (a clean desktop window without browser chrome).
  * `--server`: runs the local web server only (development / preview).

The UI is served from 127.0.0.1 only in desktop mode.
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from .config import APP_NAME, APP_VERSION, data_dir


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def serve(host: str = "127.0.0.1", port: int = 3002) -> None:
    import uvicorn
    from .api.server import create_app
    uvicorn.run(
        create_app(), host=host, port=port, log_level="warning",
        loop="asyncio", http="h11", access_log=False,
    )


def _wait_ready(url: str, seconds: float = 30.0) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "api/health", timeout=1) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def find_app_browser() -> str | None:
    """Find Edge or Chrome on Windows to open a clean app window."""
    if sys.platform != "win32":
        return None
    candidates: list[Path] = []
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if not base:
            continue
        candidates += [
            Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe",
        ]
    for c in candidates:
        if c.exists():
            return str(c)
    return None


def main(argv: list[str] | None = None) -> None:
    # Windowed PyInstaller builds have no console: give uvicorn real streams.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    parser = argparse.ArgumentParser(prog="OmStudioAIAlbum", description=APP_NAME)
    parser.add_argument("--server", action="store_true", help="Run the local web server only.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=0, help="Port (0 = choose a free port).")
    parser.add_argument("--no-window", action="store_true", help="Do not open the app window.")
    args = parser.parse_args(argv)

    if args.server:
        port = args.port or int(os.environ.get("PORT", "3002"))
        print(f"{APP_NAME} {APP_VERSION} server on http://{args.host}:{port}/")
        serve(args.host, port)
        return

    from .api.server import SHUTDOWN_EVENT

    port = args.port or _free_port()
    threading.Thread(target=serve, args=("127.0.0.1", port), daemon=True, name="om-studio-server").start()
    url = f"http://127.0.0.1:{port}/"
    if not _wait_ready(url):
        print("The local server did not start. Try running with --server to see errors.", file=sys.stderr)
        sys.exit(1)

    browser = find_app_browser()
    if browser and not args.no_window and not args.server:
        profile = data_dir() / "window-profile"
        profile.mkdir(parents=True, exist_ok=True)
        try:
            proc = subprocess.Popen([
                browser, f"--app={url}", f"--user-data-dir={profile}",
                "--window-size=1500,960", "--no-first-run", "--no-default-browser-check",
            ])
        except Exception:
            proc = None
        if proc is not None:
            while proc.poll() is None and not SHUTDOWN_EVENT.is_set():
                time.sleep(0.4)
            if SHUTDOWN_EVENT.is_set():
                try:
                    proc.terminate()
                except Exception:
                    pass
            return

    if not args.no_window:
        webbrowser.open(url)
    print(f"{APP_NAME} is running at {url}  (Ctrl+C to stop)")
    try:
        while not SHUTDOWN_EVENT.is_set():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
