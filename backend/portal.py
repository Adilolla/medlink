"""Role-scoped, versioned workspace API. Inference runs outside the SQLite transaction."""

import os
import subprocess
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from .audio import transcribe, transcribe_call
from .call_signaling import Signal, signaling
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from packages.domain.domain import OrderItem, TreatmentOrder
from .consultation import REPLAY, segments, mention_review
from .db import DEFAULT_DB
from .fulfillment import Fulfillment
from .workspaces import WorkspaceStore, timestamp

store = WorkspaceStore(Path(os.getenv("MEDLINK_DB", DEFAULT_DB)))
router = APIRouter(prefix="/api/workspaces")
Auth = Annotated[str, Header(alias="Authorization")]
ProductId = Literal["VAC-FLU-DEMO", "MED-001"]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)


class Start(Change):
    consent: Literal[True]
    live_audio: bool = False


class Finalize(Change):
    mode: Literal["replay", "paste", "audio", "live"]
    transcript: str = Field(default="", max_length=10000)


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: ProductId
    quantity: int = Field(ge=1, le=10, strict=True)
    explicit_instructions: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]
    dose: ShortText = ""
    strength: ShortText = ""
    form: ShortText = ""


class Approval(Change):
    items: list[Item] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def validate_products(self):
        if len({i.product_id for i in self.items}) != len(self.items):
            raise ValueError("Each treatment can be approved once per order.")
        return self


class Location(Change):
    location: Literal["North district", "Central district", "Outside service area"]


class Booking(Change):
    request_key: str = Field(pattern=r"^[A-Za-z0-9_-]{3,80}$")
    pharmacy: str = Field(max_length=30)
    slot: str | None
    confirmed: Literal[True]


class Stage(Change):
    stage: Literal["Pharmacy confirmed", "Ready for pickup"]


class Lot(Change):
    lot: str = Field(max_length=40)


def token(auth):
    if not auth.startswith("Bearer "):
        raise HTTPException(403, "A role link is required.")
    return auth[7:]


def check_version(ws, version):
    if ws.data["version"] != version:
        raise HTTPException(
            409, "Workspace changed. Review the latest information and retry."
        )


def mutate(wid, auth, role, request, action, *, operation=None, allow_earlier_version=False):
    with store.open(wid, token(auth), (role,), write=True) as (ws, _):
        if operation:
            receipt = ws.data["receipts"].get(request.request_key)
            fingerprint = [operation, request.pharmacy, request.slot]
            if receipt:
                if receipt != fingerprint:
                    raise HTTPException(
                        409,
                        "This request key already belongs to a different selection.",
                    )
                return ws.view(role)
        if not allow_earlier_version or request.version > ws.data["version"]:
            check_version(ws, request.version)
        try:
            action(ws)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        if operation:
            ws.data["receipts"][request.request_key] = fingerprint
        ws.data["version"] += 1
        return ws.view(role)


@router.post("", status_code=201)
def create():
    return store.create()


@router.get("/{wid}")
def read(wid: str, authorization: Auth):
    with store.open(wid, token(authorization)) as (ws, role):
        return ws.view(role)


@router.post("/{wid}/consultation/start")
def start(wid: str, authorization: Auth, request: Start):
    def begin(ws):
        consultation = ws.data["consultation"]
        if consultation["phase"] != "scheduled":
            raise ValueError("The consultation has already started.")
        consultation.update(consent=True, live_audio=request.live_audio, phase="in session", started_at=timestamp())

    # The Patient can consent just before the Doctor starts. The session
    # phase is checked inside the write transaction regardless of poll timing.
    return mutate(wid, authorization, "clinician", request, begin, allow_earlier_version=True)


@router.post("/{wid}/consultation/finalize")
def finalize(wid: str, authorization: Auth, request: Finalize):
    with store.open(wid, token(authorization), ("clinician",)) as (ws, _):
        check_version(ws, request.version)
        session = ws.data["consultation"]
        if session["phase"] not in ("in session", "review") or not session["consent"]:
            raise HTTPException(
                409, "Start the session with recording consent before extraction."
            )
        if request.mode == "live":
            if session.get("mode") != "live":
                raise HTTPException(409, "A live transcript is required.")
            rows = session["segments"]
        else:
            rows = REPLAY if request.mode == "replay" else segments(request.transcript)
        extractor = ws.service
    return prepare_review(wid, authorization, request, extractor, rows)


def prepare_review(wid, authorization, request, extractor, rows):
    source = "\n".join(f"{row['speaker']}: {row['text']}" for row in rows)
    if not rows or len(source) > 10_000 or any(row["speaker"] == "Unattributed" for row in rows):
        raise HTTPException(422, "Enter a synthetic transcript with speaker labels (up to 10,000 characters).")
    if request.mode != "live" and len(source.strip()) < 20:
        raise HTTPException(422, "Enter a synthetic transcript with speaker labels.")
    output, provider = extractor.extract(source)

    def finish(ws):
        ws.data["consultation"].update(
            phase="review",
            mode=request.mode,
            segments=rows,
            draft=output["items"],
            mentions=mention_review(source),
            provider=provider,
            model=os.getenv("MEDLINK_OLLAMA_MODEL", "qwen2.5:3b")
            if provider == "ollama"
            else None,
            ended_at=timestamp(),
        )

    return mutate(wid, authorization, "clinician", request, finish)


@router.post("/{wid}/orders/{oid}/approve")
def approve(wid: str, oid: str, authorization: Auth, request: Approval):
    def commit(ws):
        consult = ws.data["consultation"]
        if oid != "O-001" or consult["phase"] != "review" or ws.service.order:
            raise ValueError(
                "Review the finalized consultation before approving this order."
            )
        evidence = {
            item["productId"]: item["evidenceQuote"] for item in consult["draft"]
        }
        items = [
            OrderItem(
                f"{oid}-I-{index}",
                item.product_id,
                item.quantity,
                ws.service.workflow.catalog[item.product_id].requires_appointment,
                evidence.get(item.product_id, ""),
                item.explicit_instructions,
            )
            for index, item in enumerate(request.items, start=1)
        ]
        ws.service.workflow.orders[oid] = TreatmentOrder(oid, "P-001", "CL-001", items)
        ws.service.workflow.approve_treatment(oid, "CL-001")
        ws.data["fields"] = {
            i.product_id: {"dose": i.dose, "strength": i.strength, "form": i.form}
            for i in request.items
        }
        consult["phase"] = "approved"
        ws.data["approval"] = {
            "at": timestamp(),
            "by": "Dr. Morgan Lee",
            "version": request.version + 1,
        }
        ws.notify("approved", "Dr. Morgan Lee approved your treatment.")
        ws.trace("approved_order", "Clinician-approved treatment received.")

    return mutate(wid, authorization, "clinician", request, commit)


@router.post("/{wid}/location")
def location(wid: str, authorization: Auth, request: Location):
    def choose(ws):
        if not ws.service.order or ws.service.order.status not in (
            "APPROVED",
            "NEEDS_REBOOK",
        ):
            raise ValueError(
                "Location selection opens when an approved order needs a pickup."
            )
        ws.set_location(request.location)
        options = ws.service.workflow.pharmacy_options(ws.service.order.order_id)
        ws.trace("search_pharmacies", f"Found {len(options)} eligible pharmacy option(s).", request.location)
        if (
            ws.service.order.status == "NEEDS_REBOOK"
            and not ws.service.workflow.pharmacy_options(ws.service.order.order_id)
        ):
            ws.notify(
                "escalated",
                "No eligible alternative at this location. Clinician and pharmacist review requested.",
            )

    return mutate(wid, authorization, "patient", request, choose)


def book(wid, oid, auth, request, recovery):
    def execute(ws):
        if not ws.service.order or ws.service.order.order_id != oid:
            raise ValueError("Order not found.")
        Fulfillment(ws).reserve(
            request.pharmacy, request.slot, request.request_key, recovery
        )

    return mutate(
        wid,
        auth,
        "patient",
        request,
        execute,
        operation=f"{oid}/{'recover' if recovery else 'reserve'}",
    )


@router.post("/{wid}/orders/{oid}/reserve")
def reserve(wid: str, oid: str, authorization: Auth, request: Booking):
    return book(wid, oid, authorization, request, False)


@router.post("/{wid}/orders/{oid}/recover")
def recover(wid: str, oid: str, authorization: Auth, request: Booking):
    return book(wid, oid, authorization, request, True)


@router.post("/{wid}/booking/stage")
def advance(wid: str, authorization: Auth, request: Stage):
    return mutate(
        wid,
        authorization,
        "pharmacy",
        request,
        lambda ws: Fulfillment(ws).advance(request.stage),
    )


@router.post("/{wid}/incidents")
def incident(wid: str, authorization: Auth, request: Lot):
    return mutate(
        wid,
        authorization,
        "pharmacy",
        request,
        lambda ws: Fulfillment(ws).quarantine(request.lot),
    )


@router.post("/{wid}/replenishments/approve")
def replenish(wid: str, authorization: Auth, request: Lot):
    return mutate(
        wid,
        authorization,
        "operations",
        request,
        lambda ws: Fulfillment(ws).replenish(request.lot),
    )


@router.post("/{wid}/consultation/audio")
async def audio(wid: str, authorization: Auth, request: Request):
    with store.open(wid, token(authorization), ("clinician",)) as (ws, _):
        session = ws.data["consultation"]
        if not session["consent"] or session["phase"] != "in session":
            raise HTTPException(
                409, "Start the session with consent before uploading audio."
            )
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 4_000_000:
            raise HTTPException(413, "Use a synthetic WAV of at most two minutes.")
        data.extend(chunk)
    try:
        text = await run_in_threadpool(transcribe, bytes(data))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        raise HTTPException(
            503,
            "Local Whisper unavailable or timed out. Retry or paste the transcript.",
        ) from error
    return {"provider": "whisper.cpp", "transcript": text}


@router.post("/{wid}/consultation/recording-consent")
def recording_consent(wid: str, authorization: Auth, request: Change):
    def allow(ws):
        session = ws.data["consultation"]
        if session["phase"] not in ("scheduled", "in session") or session.get("camera_ended"):
            raise ValueError("This call has ended.")
        session.setdefault("patient_recording_consent_at", timestamp())

    return mutate(wid, authorization, "patient", request, allow, allow_earlier_version=True)


@router.post("/{wid}/consultation/live-audio")
async def live_audio(wid: str, authorization: Auth, request: Request):
    with store.open(wid, token(authorization), ("clinician",)) as (ws, _):
        session = ws.data["consultation"]
        if not (
            session["phase"] == "in session" and session["consent"]
            and session.get("live_audio") and session.get("patient_recording_consent_at")
            and session.get("camera_ended")
        ):
            raise HTTPException(409, "End a live call with recording consent from both roles before transcription.")
        version, extractor = ws.data["version"], ws.service
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 7_680_128:
            raise HTTPException(413, "Live transcription accepts up to two minutes of audio.")
        data.extend(chunk)
    try:
        rows = await run_in_threadpool(transcribe_call, bytes(data))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except (RuntimeError, subprocess.TimeoutExpired, OSError, KeyError) as error:
        raise HTTPException(503, "Local Whisper unavailable or timed out. Retry or paste the transcript.") from error
    return await run_in_threadpool(
        prepare_review, wid, authorization, Finalize(version=version, mode="live"), extractor, rows
    )


# Media is exchanged directly by the browsers; this API only negotiates the call.
CallClient = Annotated[str, Query(pattern=r"^[a-f0-9-]{36}$")]


@router.post("/{wid}/call/end")
def call_end(wid: str, authorization: Auth, request: Change):
    def end(ws):
        consultation = ws.data["consultation"]
        if consultation["phase"] != "in session":
            raise ValueError("Only an in-session call can be ended.")
        consultation["camera_ended"] = True

    return mutate(wid, authorization, "clinician", request, end)


def call_role(wid, authorization):
    with store.open(wid, token(authorization), ("clinician", "patient")) as (ws, role):
        consultation = ws.data["consultation"]
        if consultation.get("camera_ended") or consultation["phase"] not in ("scheduled", "in session"):
            raise HTTPException(409, "This consultation has ended.")
        return role


@router.get("/{wid}/call/signals")
def call_poll(wid: str, authorization: Auth, client: CallClient):
    return signaling.exchange(wid, call_role(wid, authorization), client)


@router.post("/{wid}/call/signals")
def call_send(wid: str, authorization: Auth, client: CallClient, request: Signal):
    return signaling.exchange(wid, call_role(wid, authorization), client, request)
