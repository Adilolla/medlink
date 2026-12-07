from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend import main, portal
from backend.consultation import candidates, ground, mention_review
from backend.fulfillment import Fulfillment
from backend.service import MedLinkService
from backend.workspaces import WorkspaceStore


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDLINK_AI_PROVIDER", "fixture")
    monkeypatch.setattr(portal, "store", WorkspaceStore(tmp_path / "isolated.db"))
    client = TestClient(main.app)
    bundle = client.post("/api/workspaces").json()

    class Demo:
        prefix = "/api/workspaces/" + bundle["id"]

        def headers(self, role):
            return {"Authorization": "Bearer " + bundle["roles"][role]}

        def get(self, role):
            return client.get(self.prefix, headers=self.headers(role)).json()

        def post(self, role, action, **body):
            body.setdefault("version", self.get(role)["version"])
            return client.post(self.prefix + "/" + action, headers=self.headers(role), json=body)

        def draft(self):
            assert self.post("clinician", "consultation/start", consent=True).is_success
            return self.post("clinician", "consultation/finalize", mode="replay").json()

        def approved(self):
            self.draft()
            r = self.post("clinician", "orders/O-001/approve", items=[{
                "product_id": "VAC-FLU-DEMO", "quantity": 2, "explicit_instructions": "Two demo units for appointment."}])
            assert r.is_success
            return self.post("patient", "location", location="North district").json()

        def book(self, key="first", recovery=False, **kwargs):
            option = ("CENTRAL", "S-C-15") if recovery else ("NORTH", "S-N-14")
            return self.post("patient", "orders/O-001/" + ("recover" if recovery else "reserve"),
                             request_key=key, pharmacy=option[0], slot=option[1], confirmed=True, **kwargs)

    return Demo()


def test_consent_scope_version_and_isolation(demo):
    assert demo.post("clinician", "consultation/finalize", mode="replay").status_code == 409
    assert demo.post("clinician", "consultation/start", consent=False).status_code == 422
    assert demo.post("patient", "consultation/start", consent=True).status_code == 403
    draft = demo.draft()
    assert len(draft["consultation"]["draft"]) == 2
    patient = demo.get("patient")
    assert patient["order"] is None and "consultation" not in patient and "inventory" not in patient
    other = TestClient(main.app).post("/api/workspaces").json()
    assert TestClient(main.app).get("/api/workspaces/" + other["id"], headers=demo.headers("patient")).status_code == 403
    assert demo.post("patient", "orders/O-001/approve", items=[{"product_id": "MED-001", "quantity": 1,
                    "explicit_instructions": "synthetic"}]).status_code == 403
    assert demo.post("clinician", "consultation/finalize", mode="replay", version=1).status_code == 409


def test_evidence_unknown_quantity_and_strength():
    text = ("Patient: I order Demo Medication A.\nClinician: I am not ordering the flu vaccine. "
            "We discussed Demo Medication A yesterday.")
    assert not candidates(text)
    assert set(m["label"] for m in mention_review(text)) == {"Discussed / unclear", "Negated", "Historical"}
    affirmative = "Clinician: I order Demo Medication A."
    drug = candidates(affirmative)["MED-001"]
    assert drug["quantity"] is None and drug["strength"] == drug["form"] == ""
    assert ground([], affirmative) is None
    assert ground({"items": [{}]}, affirmative) is None
    assert ground({"items": [{"productId": "MED-001", "quantity": 50}]}, text)["items"] == []


def test_timeout_and_malformed_response_fallback(monkeypatch):
    monkeypatch.setenv("MEDLINK_AI_PROVIDER", "ollama")
    service = object.__new__(MedLinkService)
    with patch("urllib.request.urlopen", side_effect=TimeoutError):
        _, provider = service.extract("Clinician: I order Demo Medication A.")
    assert provider == "synthetic-fallback"
    with patch("urllib.request.urlopen") as url:
        url.return_value.__enter__.return_value.read.return_value = b'{"response":"not json"}'
        assert service.extract("Clinician: I order Demo Medication A.")[1] == "synthetic-fallback"


def test_no_match_stale_booking_idempotency_and_reroute(demo):
    assert demo.approved()["order"]["items"][0]["quantity"] == 2
    none = demo.post("patient", "location", location="Outside service area").json()
    assert none["options"] == []
    assert demo.book().status_code == 409
    demo.post("patient", "location", location="North district")
    version = demo.get("patient")["version"]
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda key: demo.book(key, version=version), ["book-a", "book-b"]))
    assert sorted(r.status_code for r in responses) == [200, 409]
    key = ["book-a", "book-b"][next(i for i, r in enumerate(responses) if r.is_success)]
    assert demo.book(key, version=version).is_success
    assert demo.post("pharmacy", "booking/stage", stage="Ready for pickup").status_code == 409
    assert demo.post("pharmacy", "booking/stage", stage="Pharmacy confirmed").is_success
    assert demo.post("pharmacy", "booking/stage", stage="Ready for pickup").is_success
    assert demo.post("pharmacy", "incidents", lot="L-N-FLU").is_success
    patient = demo.get("patient")
    assert [o["pharmacy_id"] for o in patient["options"]] == ["CENTRAL"]
    assert patient["booking"]["stage"] == "Disrupted"
    assert demo.book().status_code == 409
    assert demo.book("rebook", recovery=True).is_success
    state = demo.post("operations", "replenishments/approve", lot="L-N-FLU").json()
    assert state["replenishment"]["status"] == "APPROVED"
    assert demo.post("operations", "replenishments/approve", lot="L-N-FLU").status_code == 409
    assert [(r["status"], r["pharmacy_id"]) for r in state["reservations"]] == [("DISRUPTED", "NORTH"), ("CONFIRMED", "CENTRAL")]
    with patch.object(portal, "store", WorkspaceStore(portal.store.path)):
        assert demo.get("patient")["booking"]["pharmacy"] == "CENTRAL"


def test_failed_gateway_rolls_back_and_escalates(demo):
    demo.approved()
    original = Fulfillment.reserve

    def fail_after_hold(self, *args):
        original(self, *args)
        raise ValueError("Simulated failure before commit")

    with patch.object(Fulfillment, "reserve", fail_after_hold):
        assert demo.book().status_code == 409
    state = demo.get("pharmacy")
    assert not state["reservations"] and all(lot["reserved"] == 0 for lot in state["inventory"])
    assert demo.book().is_success
    demo.post("pharmacy", "incidents", lot="L-C-FLU")
    demo.post("pharmacy", "incidents", lot="L-N-FLU")
    state = demo.get("patient")
    assert state["options"] == [] and state["timeline"][-1]["kind"] == "escalated"


def test_stale_selection_rechecked_even_with_current_version(demo):
    demo.approved()
    demo.post("pharmacy", "incidents", lot="L-N-FLU")
    assert demo.book().status_code == 409
    assert not demo.get("pharmacy")["reservations"]


def test_legacy_creation_and_reset_local_only():
    client = TestClient(main.app)
    for path in ("/api/workspaces", "/api/reset"):
        assert client.post(path, headers={"Origin": "https://unrelated.example"}).status_code == 403
        assert client.post(path, headers={"Host": "public.example"}).status_code == 403


def test_audio_requires_consent_and_returns_actual_adapter_text(demo):
    client = TestClient(main.app)
    url = demo.prefix + "/consultation/audio"
    assert client.post(url, headers=demo.headers("clinician"), content=b"wav").status_code == 409
    demo.post("clinician", "consultation/start", consent=True)
    with patch("backend.portal.transcribe", return_value="Synthetic transcription") as adapter:
        response = client.post(url, headers=demo.headers("clinician"), content=b"synthetic audio")
    assert response.json() == {"transcript": "Synthetic transcription", "provider": "whisper.cpp"}
    adapter.assert_called_once_with(b"synthetic audio")


def test_stale_stock_excludes_an_option(demo):
    demo.approved()
    key = demo.headers("clinician")["Authorization"].split()[1]
    wid = demo.prefix.split("/")[-1]
    from datetime import timedelta
    with portal.store.open(wid, key, write=True) as (workspace, _):
        workspace.service.workflow.lots["L-N-FLU"].updated_at -= timedelta(days=2)
    assert [o["pharmacy_id"] for o in demo.get("patient")["options"]] == ["CENTRAL"]
    assert demo.book().status_code == 409
