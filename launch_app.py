"""
Launch Furry Friend web app and automatically open it in the default browser
(or Edge/Chrome app mode when available for a native desktop app feel).
"""

import os
import shutil
import subprocess
import threading
import time
import webbrowser

from server import run_server


def open_app_window(url: str) -> None:
    time.sleep(0.8)
    for browser in ("msedge", "chrome", "google-chrome"):
        exe = shutil.which(browser)
        if exe:
            try:
                subprocess.Popen([exe, f"--app={url}"])
                return
            except Exception:
                pass
    webbrowser.open(url)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    url = f"http://127.0.0.1:{port}"
    threading.Thread(target=open_app_window, args=(url,), daemon=True).start()
    run_server(port=port)
