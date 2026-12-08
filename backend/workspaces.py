"""Isolated demo workspaces. Each mutation reloads authoritative state under a write lock."""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import HTTPException

from .consultation import REPLAY, candidates
from .db import DEFAULT_DB
from .service import MedLinkService

Role = Literal["clinician", "patient", "pharmacy", "operations"]
ROLES = ("clinician", "patient", "pharmacy", "operations")
LOCATIONS = {
    "North district": (37.0, -122.0),
    "Central district": (37.03, -122.0),
    "Outside service area": (38.0, -122.0),
}


# Explicit fixture prices in USD per unit, supplied by the simulated gateway.
PRICES = {
    "NORTH": {"MED-001": 6, "VAC-FLU-DEMO": 12},
    "CENTRAL": {"MED-001": 5, "VAC-FLU-DEMO": 10},
}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Snapshot:
    """Request-scoped domain adapter; WorkspaceStore owns the transaction."""

    def __init__(self, data):
        self.data = data

    def get(self, key):
        return self.data.get(key)

    def put(self, key, value):
        self.data[key] = value


class Workspace:
    def __init__(self, data: dict):
        self.data = data
        self.data.setdefault("agent_trace", [])
        self.service = MedLinkService(Snapshot(data))
        self.set_location(data.get("location"))

    def set_location(self, location):
        self.data["location"] = location
        if location:
            (
                self.service.workflow.patient.latitude,
                self.service.workflow.patient.longitude,
            ) = LOCATIONS[location]

    def notify(self, kind: str, message: str) -> None:
        self.data["timeline"].append(
            {"kind": kind, "message": message, "at": timestamp()}
        )

    def trace(self, step: str, message: str, detail: str = "") -> None:
        self.data["agent_trace"].append({
            "step": step, "message": message, "detail": detail, "at": timestamp()
        })

    def view(self, role: Role) -> dict:
        state = self.service._snapshot()
        order = state["order"]
        public_order = order and order["status"] != "DRAFT"
        if order:
            order["items"] = [
                dict(i, **self.data["fields"].get(i["product_id"], {}))
                for i in order["items"]
            ]
        base = {
            "version": self.data["version"],
            "location": self.data["location"],
            "timeline": self.data["timeline"],
            "approval": self.data.get("approval"),
            "booking": self.data.get("booking"),
            "order": order if public_order or role == "clinician" else None,
        }
        if role == "patient":
            # Share progress only, never the consultation transcript or draft.
            base["visit_phase"] = self.data["consultation"]["phase"]
            base["patient_recording_consent"] = bool(self.data["consultation"].get("patient_recording_consent_at"))
            base["camera_ended"] = self.data["consultation"].get("camera_ended", False)
            base["agent_trace"] = [
                {k: entry[k] for k in ("step", "message", "at")}
                for entry in self.data["agent_trace"]
                if entry["step"] not in ("quarantine_lot", "propose_replenishment", "approve_replenishment")
            ]
        elif role in ("pharmacy", "operations"):
            base["agent_trace"] = self.data["agent_trace"]
        if role == "clinician":
            base.update(
                consultation=self.data["consultation"],
                catalog=self.catalog(),
                replay=REPLAY,
                provisional=[
                    {
                        "after": REPLAY[i + 1]["at"] if i + 1 < len(REPLAY) else 23.68,
                        "product": product,
                    }
                    for i, row in enumerate(REPLAY)
                    for product in candidates(row["speaker"] + ": " + row["text"])
                ],
            )
        if role != "clinician" and public_order:
            for item in order["items"]:
                item.pop("evidence_quote", None)
        if role == "patient":
            options = state["options"] if self.data["location"] else []
            for option in options:
                lots = [
                    self.service.workflow.lots[lid]
                    for lid in option["lot_ids"].values()
                ]
                option["checked_at"] = min(l.updated_at for l in lots).isoformat()
                prices = PRICES.get(option["pharmacy_id"], {})
                option["estimate"] = (
                    sum(prices[i["product_id"]] * i["quantity"] for i in order["items"])
                    if all(i["product_id"] in prices for i in order["items"])
                    else None
                )
                option["name"] = next(
                    p["name"]
                    for p in state["pharmacies"]
                    if p["pharmacy_id"] == option["pharmacy_id"]
                )
                option["window_end"] = next(
                    (
                        s["ends_at"]
                        for s in state["slots"]
                        if s["slot_id"] == option["slot_id"]
                    ),
                    None,
                )
                option.pop("lot_ids")
            base.update(
                options=options,
                locations=list(LOCATIONS),
                catalog=self.catalog(),
                unavailable=[
                    p["name"]
                    for p in state["pharmacies"]
                    if p["pharmacy_id"] not in {o["pharmacy_id"] for o in options}
                ]
                if self.data["location"]
                and public_order
                and order["status"] != "RESERVED"
                else [],
            )
        if role in ("pharmacy", "operations"):
            base.update(
                {
                    key: state[key]
                    for key in (
                        "inventory",
                        "slots",
                        "pharmacies",
                        "reservations",
                        "events",
                        "replenishment",
                    )
                }
            )
            base.update(
                proposals=self.data["proposals"],
                catalog=self.catalog(),
                alternatives=[
                    {"pharmacy": o["pharmacy_id"], "pickup": o["fulfillment_at"]}
                    for o in state["options"]
                ]
                if order and order["status"] == "NEEDS_REBOOK"
                else [],
            )
        return base

    def catalog(self):
        return {p.product_id: p.name for p in self.service.workflow.catalog.values()}


def fresh():
    return {
        "version": 1,
        "location": None,
        "consultation": {
            "phase": "scheduled",
            "consent": False,
            "segments": [],
            "draft": [],
            "provider": None,
        },
        "fields": {},
        "proposals": {},
        "timeline": [],
        "agent_trace": [],
        "receipts": {},
    }


def digest(token: str):
    return hashlib.sha256(token.encode()).hexdigest()


class WorkspaceStore:
    def __init__(self, path: Path = DEFAULT_DB):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                "CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY, data TEXT NOT NULL)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS workspace_roles(
                workspace TEXT NOT NULL, role TEXT NOT NULL, token TEXT NOT NULL,
                PRIMARY KEY(workspace,role), FOREIGN KEY(workspace) REFERENCES workspaces(id))""")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self):
        wid = secrets.token_urlsafe(12)
        tokens = {role: secrets.token_urlsafe(32) for role in ROLES}
        with self.connection() as db:
            db.execute(
                "INSERT INTO workspaces VALUES (?,?)", (wid, json.dumps(fresh()))
            )
            db.executemany(
                "INSERT INTO workspace_roles VALUES (?,?,?)",
                [(wid, role, digest(token)) for role, token in tokens.items()],
            )
        return {"id": wid, "roles": tokens}

    @contextmanager
    def open(self, wid, token, roles=ROLES, write=False):
        with self.connection() as db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                """SELECT r.role,w.data FROM workspaces w JOIN workspace_roles r
                ON w.id=r.workspace WHERE w.id=? AND r.token=?""",
                (wid, digest(token)),
            ).fetchone()
            if not row or row[0] not in roles:
                raise HTTPException(
                    403, "This workspace requires a matching role link."
                )
            session = Workspace(json.loads(row[1]))
            yield session, row[0]
            if write:
                session.service.persist()
                db.execute(
                    "UPDATE workspaces SET data=? WHERE id=?",
                    (json.dumps(session.data), wid),
                )
