"""
Cross-platform Furry Friend launcher (Windows, macOS, Linux).
Binds to 0.0.0.0 by default so phones, tablets, and other computers on the same
network can access Furry Friend, while automatically finding an available port
and opening the local app window.
"""

import argparse
import os
import platform
import shutil
import socket
import subprocess
import threading
import time
import webbrowser

from server import run_server


def find_available_port(preferred: int = 8080, host: str = "0.0.0.0") -> int:
    for p in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, p))
                return p
            except OSError:
                continue
    return preferred


def open_app_window(url: str, as_tab: bool = False) -> None:
    time.sleep(0.9)
    if as_tab:
        webbrowser.open_new_tab(url)
        return
    system = platform.system().lower()
    if system == "windows":
        for browser in ("msedge", "chrome"):
            exe = shutil.which(browser)
            if exe:
                try:
                    subprocess.Popen([exe, f"--app={url}"])
                    return
                except Exception:
                    pass
        webbrowser.open(url)
    elif system == "darwin":
        chrome_mac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if os.path.exists(chrome_mac):
            try:
                subprocess.Popen([chrome_mac, f"--app={url}"])
                return
            except Exception:
                pass
        subprocess.Popen(["open", url])
    else:
        for browser in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
            exe = shutil.which(browser)
            if exe:
                try:
                    subprocess.Popen([exe, f"--app={url}"])
                    return
                except Exception:
                    pass
        webbrowser.open(url)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Launch Furry Friend Pet Care App")
    parser.add_argument("--host", default=os.environ.get("HOST", "0.0.0.0"), help="Host interface to bind (default 0.0.0.0)")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")), help="Port to listen on (default 8080)")
    parser.add_argument("--no-browser", action="store_true", help="Start server without opening a browser window")
    parser.add_argument("--tab", action="store_true", help="Open directly in default browser tab instead of standalone app window")
    args = parser.parse_args()

    chosen_port = find_available_port(args.port, args.host)
    local_url = f"http://127.0.0.1:{chosen_port}"
    if not args.no_browser:
        threading.Thread(target=open_app_window, args=(local_url, args.tab), daemon=True).start()
    run_server(host=args.host, port=chosen_port)
