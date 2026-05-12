#!/usr/bin/env python3
"""
Run the HAR to JMX Converter web application.

Usage:
    python run.py [--port PORT]

Opens a browser to the UI at http://localhost:5000
"""

import sys
import webbrowser
import threading
from backend.app import app


def open_browser(port):
    """Open browser after a short delay to let the server start."""
    import time
    time.sleep(1.5)
    webbrowser.open(f"http://localhost:{port}")


def main():
    port = 5000
    if "--port" in sys.argv:
        idx = sys.argv.index("--port")
        if idx + 1 < len(sys.argv):
            port = int(sys.argv[idx + 1])

    print(f"[*] Starting HAR to JMX Converter...")
    print(f"[*] UI available at: http://localhost:{port}")
    print(f"[*] Press Ctrl+C to stop\n")

    # Open browser in background
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()

    app.run(host="0.0.0.0", port=port, debug=False)


if __name__ == "__main__":
    main()
