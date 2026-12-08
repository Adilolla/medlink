from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.web import attach_frontend


def test_local_web_routes(tmp_path):
    # Test routing against a minimal build fixture, not a real frontend render.
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>MedLink build fixture</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log('test')")
    (tmp_path / "consultation.mp3").write_bytes(b"fixture")
    (tmp_path / "call-pcm.js").write_text("registerProcessor('call-pcm', Test);")
    (tmp_path / "doctor-demo.png").write_bytes(b"fixture")
    (tmp_path / "patient-demo.png").write_bytes(b"fixture")
    app = FastAPI()
    @app.get("/api/health")
    def health():
        return {"status": "ok"}
    attach_frontend(app, tmp_path)
    client = TestClient(app)
    assert client.get("/", follow_redirects=False).headers["location"] == "/demo"
    for page in ("demo", "clinician", "patient", "pharmacy", "operations"):
        assert "MedLink build fixture" in client.get("/" + page).text
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/consultation.mp3").status_code == 200
    assert client.get("/call-pcm.js").headers["content-type"].startswith("text/javascript")
    assert client.get("/doctor-demo.png").headers["content-type"] == "image/png"
    assert client.get("/patient-demo.png").headers["content-type"] == "image/png"
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/not-a-route").status_code == 404
