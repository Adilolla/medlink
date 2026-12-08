"""An isolated HTTP server for real-browser tests. Discard only its temporary database."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __name__ == "__main__":
    with TemporaryDirectory(prefix="medlink-e2e-") as directory:
        os.environ["MEDLINK_DB"] = str(Path(directory) / "browser.sqlite3")
        os.environ["MEDLINK_AI_PROVIDER"] = os.getenv("MEDLINK_E2E_PROVIDER", "fixture")
        from backend.main import app

        if os.getenv("MEDLINK_E2E_PRODUCTION") == "1":
            from backend.web import attach_frontend

            attach_frontend(app, Path(__file__).resolve().parents[1] / "frontend" / "dist")
        uvicorn.run(app, host="127.0.0.1", port=8137, access_log=False)
