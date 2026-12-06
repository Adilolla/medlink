from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ExtractionRequest(BaseModel):
    transcript: str = Field(min_length=20, max_length=10_000)


class ApproveRequest(BaseModel):
    clinician_id: str = Field(min_length=2, max_length=80)
    corrections: list[dict[str, Any]] = Field(default_factory=list)


class ReserveRequest(BaseModel):
    option: dict[str, Any]
    request_key: str = Field(min_length=3, max_length=120)


class RecoveryRequest(BaseModel):
    option: dict[str, Any]
    request_key: str = Field(min_length=3, max_length=120)
    patient_confirmed: bool


class ReplenishmentRequest(BaseModel):
    quantity: int = Field(gt=0, le=100)
    supplier_id: str = Field(min_length=2, max_length=80)


class WorkflowSnapshot(BaseModel):
    order: dict[str, Any] | None = None
    pharmacies: list[dict[str, Any]] = Field(default_factory=list)
    reservations: list[dict[str, Any]] = Field(default_factory=list)
    inventory: list[dict[str, Any]] = Field(default_factory=list)
    slots: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)
    replenishment: dict[str, Any] | None = None
    ai_provider: Literal["ollama", "synthetic-fallback"] = "synthetic-fallback"
