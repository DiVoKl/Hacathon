"""Start NEXUS: python run.py  (then open http://127.0.0.1:5000)"""

import os

from nexus import create

app = create()

if __name__ == "__main__":
    host = os.environ.get("NEXUS_HOST", "127.0.0.1")
    port = int(os.environ.get("NEXUS_PORT", "5000"))
    debug = os.environ.get("NEXUS_DEBUG") == "1"
    app.run(host=host, port=port, debug=debug, threaded=True)

