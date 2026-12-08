"""One local origin for the new MedLink release; no Vite proxy or second server."""
import argparse
import socket
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]


def available_socket(start: int) -> socket.socket:
    for port in range(start, min(start + 30, 65536)):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            sock.close()
            continue
        return sock
    raise RuntimeError(f"No free loopback port near {start}.")


def open_when_ready(url: str, launch_browser: bool) -> None:
    for _ in range(100):
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
                if response.status == 200:
                    print(f"\nMedLink is ready: {url}/demo\n", flush=True)
                    if launch_browser:
                        webbrowser.open(url + "/demo")
                    return
        except OSError:
            time.sleep(0.15)
    print("Could not confirm server readiness; check the terminal above.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5180)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    from backend.main import app
    from backend.web import attach_frontend

    attach_frontend(app, ROOT / "frontend" / "dist")
    sock = available_socket(args.port)
    port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    print(f"Starting call-first MedLink at {url}/demo (Ctrl+C to stop)", flush=True)
    threading.Thread(target=open_when_ready, args=(url, not args.no_browser), daemon=True).start()
    try:
        uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port)).run(sockets=[sock])
    finally:
        sock.close()


if __name__ == "__main__":
    main()
