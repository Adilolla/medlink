from __future__ import annotations

import os
from contextlib import contextmanager
import json
import sqlite3
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from .db import DEFAULT_DB, SQLiteState
from .portal import router
from .workspaces import Snapshot
from fastapi.middleware.cors import CORSMiddleware

from .models import ApproveRequest, ExtractionRequest, RecoveryRequest, ReplenishmentRequest, ReserveRequest
from .service import MedLinkService

app = FastAPI(title="MedLink Operations API", version="0.3.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
app.include_router(router)
service = MedLinkService(SQLiteState(Path(os.getenv("MEDLINK_DB", DEFAULT_DB))))


def local_host(host):
    if host in {"localhost", "testclient", "testserver"}:
        return True
    try:
        return ip_address(host).is_loopback
    except (ValueError, TypeError):
        return False


@app.middleware("http")
async def local_demo_boundary(request: Request, call_next):
    # Creation and legacy routes operate only on a direct local connection.
    # A browser request from a foreign site cannot act on the local demo.
    origin = request.headers.get("origin")
    if origin:
        try:
            parsed = urlsplit(origin)
            allowed = parsed.scheme in {"http", "https"} and local_host(parsed.hostname)
        except ValueError:
            allowed = False
        if not allowed:
            return JSONResponse({"detail": "Local demo origin required."}, status_code=403)
    path = request.url.path.rstrip("/")
    if not path.startswith("/api/workspaces/") and path != "/api/health":
        if not (request.client and local_host(request.client.host) and local_host(request.url.hostname)):
            return JSONResponse({"detail": "Local demo access required."}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response

@contextmanager
def legacy(write=False):
    # The original singleton selects the legacy database. Reload state for each
    # request so older clients share the same transactional safety as a workspace.
    db = sqlite3.connect(service.db.path, timeout=10)
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT value FROM state WHERE key='workflow'").fetchone()
            data = {"workflow": json.loads(row[0])} if row else {}
            current = MedLinkService(Snapshot(data))
            yield current
            if write:
                db.execute("INSERT INTO state VALUES ('workflow',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                           (json.dumps(current._snapshot()),))
    finally:
        db.close()


@app.get("/api/health")
def health(): return {"status":"ok","application":"medlink","synthetic_data_only":True}

@app.get("/api/state")
def state():
    with legacy() as current:
        return current._snapshot()

@app.post("/api/reset")
def reset():
    with legacy(write=True) as current:
        return current.reset()

@app.post("/api/extract")
def extract(request: ExtractionRequest):
    try:
        result = service.extract(request.transcript)
        with legacy(write=True) as current:
            return current.save_draft(request.transcript, *result)
    except ValueError as error: raise HTTPException(422, str(error)) from error

@app.post("/api/orders/{order_id}/approve")
def approve(order_id: str, request: ApproveRequest):
    try:
        with legacy(write=True) as current:
            return current.approve(order_id, request.clinician_id, request.corrections)
    except (ValueError, KeyError) as error: raise HTTPException(422, str(error)) from error

@app.post("/api/orders/{order_id}/reserve")
def reserve(order_id: str, request: ReserveRequest):
    try:
        with legacy(write=True) as current:
            return current.reserve(order_id, request.option, request.request_key)
    except (ValueError, KeyError) as error: raise HTTPException(409, str(error)) from error

@app.post("/api/disruptions/refrigeration")
def disruption(lot_id: str = "L-N-FLU"):
    try:
        with legacy(write=True) as current:
            return current.disrupt(lot_id)
    except KeyError as error: raise HTTPException(404, str(error)) from error

@app.post("/api/orders/{order_id}/recover")
def recover(order_id: str, request: RecoveryRequest):
    try:
        with legacy(write=True) as current:
            return current.recover(order_id, request.option, request.request_key, request.patient_confirmed)
    except (ValueError, KeyError) as error: raise HTTPException(409, str(error)) from error

@app.post("/api/replenishment/approve")
def replenishment(request: ReplenishmentRequest):
    try:
        with legacy(write=True) as current:
            return current.approve_replenishment(request.quantity, request.supplier_id)
    except ValueError as error: raise HTTPException(422, str(error)) from error
