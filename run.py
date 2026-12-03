"""Start NEXUS: python run.py  (then open http://127.0.0.1:5000)"""

import os
import socket
import sys

from nexus import create


def taken(host, port):
    """True when another server already answers on this port.

    On Windows two servers can both bind the same port; the browser then keeps reaching the old one,
    so an older NEXUS left running would hide every update. Refuse to start instead.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1" if host in ("0.0.0.0", "") else host, port)) == 0


app = create()

if __name__ == "__main__":
    host = os.environ.get("NEXUS_HOST", "127.0.0.1")
    port = int(os.environ.get("NEXUS_PORT", "5001"))
    debug = os.environ.get("NEXUS_DEBUG") == "1"
    if taken(host, port) and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        print(f"\nPort {port} is already used by another server - probably an older NEXUS that is still running.")
        print("Your browser would keep showing that old version. Stop it first:")
        print(f"  PowerShell:  Get-NetTCPConnection -LocalPort {port} -State Listen | % {{ Stop-Process -Id $_.OwningProcess -Force }}")
        print(f"  or:          netstat -ano | findstr :{port}   then   taskkill /PID <number> /F")
        print(f"Or start on another port:  $env:NEXUS_PORT={port + 1}; python run.py\n")
        sys.exit(1)
    app.run(host=host, port=port, debug=debug, threaded=True)
