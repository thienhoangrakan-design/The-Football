"""The Football — Desktop Launcher (PyWebView or native Windows Edge/Chrome App Window)."""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.api.server import app


def find_free_port(preferred: int = 8765) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    return 8765


def find_chromium_app_binary() -> str | None:
    """Locate Microsoft Edge or Google Chrome on Windows for native --app desktop mode."""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return shutil.which("msedge") or shutil.which("chrome")


def start_server(port: int) -> uvicorn.Server:
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    # Wait until listening
    for _ in range(40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch The Football Desktop App")
    parser.add_argument("--web", action="store_true", help="Run server only (open in normal browser)")
    parser.add_argument("--port", type=int, default=8765, help="Local port (default 8765)")
    args = parser.parse_args()

    port = find_free_port(args.port)
    url = f"http://127.0.0.1:{port}"
    print(f"[The Football] Python Core running at {url}")

    if args.web:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
        return

    server = start_server(port)

    # 1. Prefer embedded PyWebView (Edge WebView2) when installed
    try:
        import webview  # type: ignore

        webview.create_window(
            "The Football — Football Management Simulation",
            url=url,
            width=1440,
            height=900,
            min_size=(1120, 720),
            background_color="#0b1120",
        )
        webview.start()
        server.should_exit = True
        return
    except ImportError:
        pass

    # 2. Native frameless Windows App Window via Edge/Chrome --app mode
    # Use a dedicated --user-data-dir so Edge/Chrome stays an independent process
    # instead of handing off to an existing background Edge process and exiting immediately!
    browser_bin = find_chromium_app_binary()
    if browser_bin:
        profile_dir = ROOT / ".desktop_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)
        print(f"[The Football] Opening native desktop window via {Path(browser_bin).name} (--app mode)...")
        print("[The Football] Keep this window open while playing (close the game window to exit).")
        t0 = time.monotonic()
        proc = subprocess.Popen(
            [
                browser_bin,
                f"--app={url}",
                f"--user-data-dir={profile_dir}",
                "--window-size=1440,900",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-features=Translate",
            ]
        )
        try:
            proc.wait()
            # Safety net: if browser still delegated to an existing instance and returned immediately,
            # keep Python Core alive until the user closes the console / presses Ctrl+C.
            if time.monotonic() - t0 < 2.5:
                print(f"[The Football] Game opened at {url}. Server stays active — press Ctrl+C or close console to quit.")
                while True:
                    time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            server.should_exit = True
    else:
        webbrowser.open(url)
        print("[The Football] Press Ctrl+C to quit.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            server.should_exit = True


if __name__ == "__main__":
    main()
