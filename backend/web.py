"""Serve the compiled local React application alongside the existing API."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles


def attach_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if not index.is_file() or not (dist / "assets").is_dir():
        raise RuntimeError("Frontend is not built. Run npm ci and npm run build in frontend/.")

    # Explicit routes keep nonexistent API URLs from returning SPA HTML.
    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/demo")

    def spa():
        return FileResponse(index, headers={"Cache-Control": "no-store"})

    for page in ("demo", "clinician", "patient", "pharmacy", "operations"):
        app.add_api_route("/" + page, spa, methods=["GET"], include_in_schema=False)

    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="frontend_assets")
    def public_file(path: Path, media_type: str):
        def serve():
            return FileResponse(path, media_type=media_type)
        return serve

    for file, media_type in (
        ("consultation.mp3", "audio/mpeg"),
        ("call-pcm.js", "text/javascript"),
        ("doctor-demo.png", "image/png"),
        ("patient-demo.png", "image/png"),
    ):
        if (dist / file).is_file():
            app.add_api_route(
                "/" + file, public_file(dist / file, media_type),
                methods=["GET"], include_in_schema=False,
            )
