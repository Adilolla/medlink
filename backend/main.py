from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .models import ApproveRequest, ExtractionRequest, RecoveryRequest, ReplenishmentRequest, ReserveRequest
from .service import MedLinkService

app = FastAPI(title="MedLink Operations API", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
service = MedLinkService()

@app.get("/api/health")
def health(): return {"status":"ok","application":"medlink","synthetic_data_only":True}

@app.get("/api/state")
def state(): return service._snapshot()

@app.post("/api/reset")
def reset(): return service.reset()

@app.post("/api/extract")
def extract(request: ExtractionRequest):
    try: return service.create_draft(request.transcript)
    except ValueError as error: raise HTTPException(422, str(error)) from error

@app.post("/api/orders/{order_id}/approve")
def approve(order_id: str, request: ApproveRequest):
    try: return service.approve(order_id, request.clinician_id, request.corrections)
    except (ValueError, KeyError) as error: raise HTTPException(422, str(error)) from error

@app.post("/api/orders/{order_id}/reserve")
def reserve(order_id: str, request: ReserveRequest):
    try: return service.reserve(order_id, request.option, request.request_key)
    except (ValueError, KeyError) as error: raise HTTPException(409, str(error)) from error

@app.post("/api/disruptions/refrigeration")
def disruption(lot_id: str = "L-N-FLU"):
    try: return service.disrupt(lot_id)
    except KeyError as error: raise HTTPException(404, str(error)) from error

@app.post("/api/orders/{order_id}/recover")
def recover(order_id: str, request: RecoveryRequest):
    try: return service.recover(order_id, request.option, request.request_key, request.patient_confirmed)
    except (ValueError, KeyError) as error: raise HTTPException(409, str(error)) from error

@app.post("/api/replenishment/approve")
def replenishment(request: ReplenishmentRequest):
    try: return service.approve_replenishment(request.quantity, request.supplier_id)
    except ValueError as error: raise HTTPException(422, str(error)) from error
