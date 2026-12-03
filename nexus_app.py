"""NEXUS desktop launcher: the entry point of NEXUS.exe.

Double-click NEXUS.exe: the server starts, the browser opens on NEXUS, and the data
(database, keys) is kept in a "nexus-data" folder next to the exe. Close the window to stop.
"""

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path


def here():
    """Folder of the exe (or of this file when run from source)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def free_port(start=5001, tries=20):
    for port in range(start, start + tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def main():
    if getattr(sys, "frozen", False):  # keep the data next to the exe, not in the temporary unpack folder
        os.environ.setdefault("NEXUS_DATA", str(here() / "nexus-data"))
    from nexus import create

    port = int(os.environ.get("NEXUS_PORT") or free_port())
    url = f"http://127.0.0.1:{port}"
    app = create()
    print("=" * 60)
    print("  NEXUS - Unified Crisis Command")
    print(f"  Running at {url}")
    print(f"  Data folder: {os.environ.get('NEXUS_DATA', here() / 'instance')}")
    print("  Close this window to stop NEXUS.")
    print("=" * 60)
    threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
