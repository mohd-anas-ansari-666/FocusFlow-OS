#!/usr/bin/env python3
"""
FocusFlow — Main Entry Point
Initializes DB, starts tracker + scheduler, launches web dashboard.
"""
import os
import sys
import logging
import webbrowser
import threading
import time

# Ensure local modules are importable regardless of CWD
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(ROOT, "data", "focusflow.log"), encoding="utf-8"),
    ]
)

from data.models import init_db

logger = logging.getLogger("focusflow")

HOST = "127.0.0.1"
PORT = 5000


def open_browser():
    time.sleep(1.5)
    webbrowser.open(f"http://{HOST}:{PORT}")


def main():
    logger.info("=" * 50)
    logger.info("  FocusFlow starting up...")
    logger.info("=" * 50)

    # Initialize DB
    init_db()
    logger.info("Database initialized")

    # Import app (this starts tracker + scheduler as side effects)
    from ui.app import app, socketio

    # Open browser automatically
    threading.Thread(target=open_browser, daemon=True).start()

    logger.info(f"Dashboard: http://{HOST}:{PORT}")
    logger.info("Press Ctrl+C to stop\n")

    socketio.run(
        app,
        host=HOST,
        port=PORT,
        debug=False,
        use_reloader=False,
        log_output=False,
    )


if __name__ == "__main__":
    main()
