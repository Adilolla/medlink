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
            return client.post(
                self.prefix + "/" + action, headers=self.headers(role), json=body
            )

        def draft(self):
            assert self.post("clinician", "consultation/start", consent=True).is_success
            return self.post("clinician", "consultation/finalize", mode="replay").json()

        def approved(self):
            self.draft()
            r = self.post(
                "clinician",
                "orders/O-001/approve",
                items=[
                    {
                        "product_id": "VAC-FLU-DEMO",
                        "quantity": 2,
                        "explicit_instructions": "Two demo units for appointment.",
                    }
                ],
            )
            assert r.is_success
            return self.post("patient", "location", location="North district").json()

        def book(self, key="first", recovery=False, **kwargs):
            option = ("CENTRAL", "S-C-15") if recovery else ("NORTH", "S-N-14")
            return self.post(
                "patient",
                "orders/O-001/" + ("recover" if recovery else "reserve"),
                request_key=key,
                pharmacy=option[0],
                slot=option[1],
                confirmed=True,
                **kwargs,
            )

    return Demo()


def test_consent_scope_version_and_isolation(demo):
    assert (
        demo.post("clinician", "consultation/finalize", mode="replay").status_code
        == 409
    )
    assert (
        demo.post("clinician", "consultation/start", consent=False).status_code == 422
    )
    assert demo.post("patient", "consultation/start", consent=True).status_code == 403
    draft = demo.draft()
    assert len(draft["consultation"]["draft"]) == 2
    patient = demo.get("patient")
    assert (
        patient["order"] is None
        and "consultation" not in patient
        and "inventory" not in patient
    )
    other = TestClient(main.app).post("/api/workspaces").json()
    assert (
        TestClient(main.app)
        .get("/api/workspaces/" + other["id"], headers=demo.headers("patient"))
        .status_code
        == 403
    )
    assert (
        demo.post(
            "patient",
            "orders/O-001/approve",
            items=[
                {
                    "product_id": "MED-001",
                    "quantity": 1,
                    "explicit_instructions": "synthetic",
                }
            ],
        ).status_code
        == 403
    )
    assert (
        demo.post(
            "clinician", "consultation/finalize", mode="replay", version=1
        ).status_code
        == 409
    )


def test_evidence_unknown_quantity_and_strength():
    text = (
        "Patient: I order Demo Medication A.\nClinician: I am not ordering the flu vaccine. "
        "We discussed Demo Medication A yesterday."
    )
    assert not candidates(text)
    assert set(m["label"] for m in mention_review(text)) == {
        "Discussed / unclear",
        "Negated",
        "Historical",
    }
    affirmative = "Clinician: I order Demo Medication A."
    drug = candidates(affirmative)["MED-001"]
    assert drug["quantity"] is None and drug["strength"] == drug["form"] == ""
    assert ground([], affirmative) is None
    assert ground({"items": [{}]}, affirmative) is None
    assert (
        ground({"items": [{"productId": "MED-001", "quantity": 50}]}, text)["items"]
        == []
    )


def test_timeout_and_malformed_response_fallback(monkeypatch):
    monkeypatch.setenv("MEDLINK_AI_PROVIDER", "ollama")
    service = object.__new__(MedLinkService)
    with patch("urllib.request.urlopen", side_effect=TimeoutError):
        _, provider = service.extract("Clinician: I order Demo Medication A.")
    assert provider == "synthetic-fallback"
    with patch("urllib.request.urlopen") as url:
        url.return_value.__enter__.return_value.read.return_value = (
            b'{"response":"not json"}'
        )
        assert (
            service.extract("Clinician: I order Demo Medication A.")[1]
            == "synthetic-fallback"
        )


def test_no_match_stale_booking_idempotency_and_reroute(demo):
    assert demo.approved()["order"]["items"][0]["quantity"] == 2
    none = demo.post("patient", "location", location="Outside service area").json()
    assert none["options"] == []
    assert demo.book().status_code == 409
    demo.post("patient", "location", location="North district")
    version = demo.get("patient")["version"]
    with ThreadPoolExecutor(2) as pool:
        responses = list(
            pool.map(lambda key: demo.book(key, version=version), ["book-a", "book-b"])
        )
    assert sorted(r.status_code for r in responses) == [200, 409]
    key = ["book-a", "book-b"][next(i for i, r in enumerate(responses) if r.is_success)]
    assert demo.book(key, version=version).is_success
    assert (
        demo.post("pharmacy", "booking/stage", stage="Ready for pickup").status_code
        == 409
    )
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
    assert (
        demo.post("operations", "replenishments/approve", lot="L-N-FLU").status_code
        == 409
    )
    assert [(r["status"], r["pharmacy_id"]) for r in state["reservations"]] == [
        ("DISRUPTED", "NORTH"),
        ("CONFIRMED", "CENTRAL"),
    ]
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
    assert not state["reservations"] and all(
        lot["reserved"] == 0 for lot in state["inventory"]
    )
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
        assert (
            client.post(
                path, headers={"Origin": "https://unrelated.example"}
            ).status_code
            == 403
        )
        assert client.post(path, headers={"Host": "public.example"}).status_code == 403


def test_audio_requires_consent_and_returns_actual_adapter_text(demo):
    client = TestClient(main.app)
    url = demo.prefix + "/consultation/audio"
    assert (
        client.post(url, headers=demo.headers("clinician"), content=b"wav").status_code
        == 409
    )
    demo.post("clinician", "consultation/start", consent=True)
    with patch(
        "backend.portal.transcribe", return_value="Synthetic transcription"
    ) as adapter:
        response = client.post(
            url, headers=demo.headers("clinician"), content=b"synthetic audio"
        )
    assert response.json() == {
        "transcript": "Synthetic transcription",
        "provider": "whisper.cpp",
    }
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


def test_unattributed_transcript_requires_speaker_review(demo):
    demo.post("clinician", "consultation/start", consent=True)
    result = demo.post("clinician", "consultation/finalize", mode="audio",
                       transcript="I am ordering one dose of the demo influenza vaccine.")
    assert result.status_code == 422
    assert demo.get("clinician")["consultation"]["phase"] == "in session"
    result = demo.post("clinician", "consultation/finalize", mode="audio",
                       transcript="Clinician: I am ordering one dose of the demo influenza vaccine.")
    assert result.is_success
    assert len(result.json()["consultation"]["draft"]) == 1


def test_malformed_origin_rejected():
    response = TestClient(main.app).post("/api/workspaces", headers={"Origin": "http://[invalid"})
    assert response.status_code == 403


def test_workspace_creates_database_parent(tmp_path):
    path = tmp_path / "new" / "nested" / "demo.db"
    assert WorkspaceStore(path).create()["id"]
    assert path.is_file()


def test_truncated_wav_rejected_before_transcription(tmp_path, monkeypatch):
    import io
    import wave
    from backend.audio import transcribe

    model = tmp_path / "demo.bin"
    model.touch()
    monkeypatch.setenv("MEDLINK_WHISPER_MODEL", str(model))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\0\0" * 160)
    with patch("backend.audio.shutil.which", return_value="/fake/whisper-cli"):
        with patch("backend.audio.subprocess.run") as run:
            with pytest.raises(ValueError, match="truncated"):
                transcribe(buf.getvalue()[:-10])
            run.assert_not_called()


def test_agent_trace_is_persisted_scoped_and_transactional(demo):
    demo.approved()
    assert [e["step"] for e in demo.get("patient")["agent_trace"]] == [
        "approved_order", "search_pharmacies"
    ]
    assert demo.book().is_success
    before = demo.get("patient")["agent_trace"]
    assert [e["step"] for e in before[-4:]] == [
        "select_option", "hold_inventory", "schedule_pickup", "notify_patient"
    ]
    assert all("detail" not in e for e in before)
    assert "agent_trace" not in demo.get("clinician")
    assert demo.post("pharmacy", "incidents", lot="L-N-FLU").is_success
    assert "propose_replenishment" not in [e["step"] for e in demo.get("patient")["agent_trace"]]
    assert "propose_replenishment" in [e["step"] for e in demo.get("operations")["agent_trace"]]
    assert demo.book("second", recovery=True).is_success
    with patch.object(portal, "store", WorkspaceStore(portal.store.path)):
        assert demo.get("patient")["agent_trace"][-1]["step"] == "notify_patient"


def test_failed_booking_does_not_record_successful_agent_steps(demo):
    demo.approved()
    original = Fulfillment.reserve
    before = demo.get("patient")["agent_trace"]
    def fail(self, *args):
        original(self, *args)
        raise ValueError("Injected failure before commit")
    with patch.object(Fulfillment, "reserve", fail):
        assert demo.book().status_code == 409
    assert demo.get("patient")["agent_trace"] == before


def test_patient_sees_visit_progress_without_private_draft(demo):
    assert demo.get("patient")["visit_phase"] == "scheduled"
    assert demo.post("clinician", "consultation/start", consent=True).is_success
    assert demo.get("patient")["visit_phase"] == "in session"
    assert demo.post("clinician", "consultation/finalize", mode="replay").is_success
    patient = demo.get("patient")
    assert patient["visit_phase"] == "review"
    assert patient["order"] is None and "consultation" not in patient
    assert demo.post("clinician", "orders/O-001/approve", items=[{
        "product_id": "VAC-FLU-DEMO", "quantity": 1,
        "explicit_instructions": "Synthetic demo appointment."
    }]).is_success
    patient = demo.get("patient")
    assert patient["visit_phase"] == "approved" and patient["order"]


def test_camera_signaling_is_role_scoped_and_ephemeral(demo):
    import uuid
    from backend.call_signaling import signaling
    doctor, patient = str(uuid.uuid4()), str(uuid.uuid4())
    client = TestClient(main.app)
    path = demo.prefix + "/call/signals"
    def poll(role, key):
        return client.get(path, params={"client": key}, headers=demo.headers(role))
    assert poll("pharmacy", doctor).status_code == 403
    assert poll("clinician", doctor).json()["peer"] is None
    assert poll("patient", patient).json()["peer"] == doctor
    assert poll("clinician", doctor).json()["peer"] == patient
    sent = client.post(path, params={"client": doctor}, headers=demo.headers("clinician"),
                       json={"kind":"offer", "target":patient,"payload":"test offer"})
    assert sent.is_success
    assert poll("patient", patient).json()["messages"] == [{"from": doctor,"kind":"offer","payload":"test offer"}]
    assert poll("patient", patient).json()["messages"] == []
    assert poll("clinician", doctor).json()["messages"] == []
    assert client.post(path, params={"client":doctor}, headers=demo.headers("clinician"),
                       json={"kind":"leave","target":patient}).is_success
    assert poll("patient", patient).json()["peer"] is None
    demo.draft()
    assert poll("patient", patient).status_code == 409


def test_doctor_ends_camera_before_transcript(demo):
    from uuid import uuid4

    assert demo.post("clinician", "consultation/start", consent=True).is_success
    assert demo.post("patient", "call/end").status_code == 403
    ended = demo.post("clinician", "call/end")
    assert ended.is_success
    assert ended.json()["consultation"]["camera_ended"] is True
    patient = demo.get("patient")
    assert patient["camera_ended"] is True
    assert patient["visit_phase"] == "in session" and "consultation" not in patient
    assert TestClient(main.app).get(
        demo.prefix + "/call/signals", params={"client": str(uuid4())},
        headers=demo.headers("patient"),
    ).status_code == 409
    assert demo.post(
        "clinician", "consultation/finalize", mode="paste",
        transcript="Clinician: I order one package of Demo Medication A.",
    ).is_success


def test_live_transcription_requires_both_roles_and_keeps_draft_private(demo):
    client = TestClient(main.app)
    url = demo.prefix + "/consultation/live-audio"

    def upload(role="clinician"):
        return client.post(url, headers=demo.headers(role), content=b"recorded PCM")

    assert demo.post("clinician", "consultation/start", consent=True, live_audio=True).is_success
    assert upload("patient").status_code == 403
    assert upload().status_code == 409
    assert demo.post("clinician", "consultation/recording-consent").status_code == 403
    assert demo.post("patient", "consultation/recording-consent").is_success
    assert upload().status_code == 409
    assert demo.post("clinician", "call/end").is_success
    rows = [
        {"at": 0, "speaker": "Patient", "text": "I order one dose of the flu vaccine."},
        {"at": 2, "speaker": "Clinician", "text": "I order one package of Demo Medication A."},
    ]
    with patch("backend.portal.transcribe_call", return_value=rows) as whisper:
        response = upload()
    assert response.is_success, response.text
    whisper.assert_called_once_with(b"recorded PCM")
    state = response.json()
    assert state["order"] is None
    assert state["consultation"]["phase"] == "review"
    assert state["consultation"]["segments"] == rows
    assert [item["productId"] for item in state["consultation"]["draft"]] == ["MED-001"]
    assert "consultation" not in demo.get("patient")
    assert demo.get("patient")["order"] is None


def test_live_audio_uses_channel_roles_and_preserves_leading_silence():
    import io
    import struct
    import wave

    from backend.audio import transcribe_call

    raw = io.BytesIO()
    with wave.open(raw, "wb") as recording:
        recording.setparams((2, 2, 16000, 0, "NONE", ""))
        recording.writeframes(struct.pack("<hh", 100, 0) * 16000)
        recording.writeframes(struct.pack("<hh", 0, 100) * 16000)
    with patch("backend.audio._transcribe", return_value=[
        {"offsets": {"from": 0, "to": 1000}, "text": "Synthetic speech."},
    ]):
        rows = transcribe_call(raw.getvalue())
    assert [(row["speaker"], row["at"]) for row in rows] == [
        ("Clinician", 0), ("Patient", .88),
    ]


def test_spoken_order_can_ground_but_asr_negation_cannot():
    model_output = {"items": [{"productId": "VAC-FLU-DEMO"}]}
    spoken = "Clinician: Okay, I’m ordering one dose of the influenza vaccine."
    draft = ground(model_output, spoken)
    assert [(i["productId"], i["quantity"]) for i in draft["items"]] == [
        ("VAC-FLU-DEMO", 1),
    ]
    assert draft["items"][0]["evidenceQuote"] in spoken

    for transcript in (
        "Clinician: Well, I can't do it in one dose of the influenza vaccine.",
        "Clinician: I’m ordering one dose of the influenza vaccine if needed.",
        "Clinician: I ordered one dose of the influenza vaccine.",
        "Patient: Okay, I’m ordering one dose of the influenza vaccine.",
    ):
        assert ground(model_output, transcript)["items"] == []


def test_live_whisper_prefers_cached_small_model(tmp_path, monkeypatch):
    from backend.audio import whisper_model

    monkeypatch.setattr("backend.audio.Path.home", lambda: tmp_path)
    monkeypatch.delenv("MEDLINK_WHISPER_MODEL", raising=False)
    monkeypatch.delenv("MEDLINK_WHISPER_LIVE_MODEL", raising=False)
    cache = tmp_path / ".cache" / "medlink"
    cache.mkdir(parents=True)
    assert whisper_model(live=True) == cache / "ggml-base.en.bin"
    (cache / "ggml-small.en.bin").touch()
    assert whisper_model(live=True) == cache / "ggml-small.en.bin"
    assert whisper_model(live=False) == cache / "ggml-base.en.bin"
    monkeypatch.setenv("MEDLINK_WHISPER_MODEL", str(cache / "custom.bin"))
    assert whisper_model(live=True) == cache / "custom.bin"
    monkeypatch.setenv("MEDLINK_WHISPER_LIVE_MODEL", str(cache / "live.bin"))
    assert whisper_model(live=True) == cache / "live.bin"


@pytest.mark.parametrize("patient_first", [True, False])
def test_call_start_and_patient_consent_can_use_same_view_version(demo, patient_first):
    version = demo.get("clinician")["version"]

    def start():
        return demo.post("clinician", "consultation/start", version=version, consent=True, live_audio=True)

    def consent():
        return demo.post("patient", "consultation/recording-consent", version=version)

    actions = (consent, start) if patient_first else (start, consent)
    for action in actions:
        assert action().is_success
    session = demo.get("clinician")["consultation"]
    assert session["phase"] == "in session" and session["consent"] and session["live_audio"]
    assert session["patient_recording_consent_at"]
    assert start().status_code == 409
    assert demo.post("clinician", "call/end", version=version).status_code == 409
    assert demo.post("clinician", "call/end").is_success
    assert consent().status_code == 409
