"""Safety-critical MedLink domain logic.

The module is deliberately framework-free so the functions can be ported to a
supported Foundry Function runtime and exercised locally with identical rules.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from math import asin, cos, radians, sin, sqrt
from typing import Iterable


class Status(str, Enum):
    DRAFT = "DRAFT"; APPROVED = "APPROVED"; RESERVED = "RESERVED"; FULFILLED = "FULFILLED"
    NEEDS_REBOOK = "NEEDS_REBOOK"; CONFIRMED = "CONFIRMED"; DISRUPTED = "DISRUPTED"
    CANCELLED = "CANCELLED"; AVAILABLE = "AVAILABLE"; QUARANTINED = "QUARANTINED"
    EXPIRED = "EXPIRED"; PROPOSED = "PROPOSED"; REPLENISHMENT_APPROVED = "APPROVED"


@dataclass(frozen=True)
class Product:
    product_id: str; name: str; requires_appointment: bool = False; cold_chain: bool = False

@dataclass
class OrderItem:
    item_id: str; product_id: str; quantity: int; requires_appointment: bool
    evidence_quote: str = ""; explicit_instructions: str = ""

@dataclass
class TreatmentOrder:
    order_id: str; patient_id: str; clinician_id: str; items: list[OrderItem]
    status: Status = Status.DRAFT; approved_by: str | None = None

@dataclass
class Patient:
    patient_id: str; latitude: float; longitude: float; max_travel_km: float
    window_start: datetime; window_end: datetime

@dataclass(frozen=True)
class Pharmacy:
    pharmacy_id: str; name: str; latitude: float; longitude: float; active: bool = True
    offers_vaccinations: bool = False

@dataclass
class InventoryLot:
    lot_id: str; pharmacy_id: str; product_id: str; on_hand: int; reserved: int
    status: Status; expires_at: datetime; updated_at: datetime; version: int = 1

@dataclass
class AppointmentSlot:
    slot_id: str; pharmacy_id: str; starts_at: datetime; ends_at: datetime
    capacity: int; booked: int; active: bool = True; version: int = 1

@dataclass
class MatchOption:
    pharmacy_id: str; distance_km: float; fulfillment_at: datetime
    lot_ids: dict[str, str]; slot_id: str | None; reasons: tuple[str, ...]

@dataclass
class Reservation:
    reservation_id: str; order_id: str; pharmacy_id: str; lot_ids: dict[str, str]
    slot_id: str | None; status: Status = Status.CONFIRMED; request_key: str = ""
    quantities: dict[str, int] = field(default_factory=dict)
    recovery_reason: str | None = None

@dataclass
class Replenishment:
    proposal_id: str; pharmacy_id: str; product_id: str; quantity: int
    supplier_id: str; supplier_free_qty: int; status: str = "PROPOSED"


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def haversine_km(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    radius = 6371.0
    dlat, dlon = radians(b_lat-a_lat), radians(b_lon-a_lon)
    h = sin(dlat/2)**2 + cos(radians(a_lat))*cos(radians(b_lat))*sin(dlon/2)**2
    return 2 * radius * asin(sqrt(h))

def validate_order(order: TreatmentOrder, catalog: dict[str, Product]) -> None:
    if not order.items or order.status not in (Status.DRAFT, Status.APPROVED):
        raise ValueError("order must contain items and be a draft or approved")
    seen: set[str] = set()
    products: set[str] = set()
    for item in order.items:
        if item.item_id in seen or item.product_id in products or item.product_id not in catalog or item.quantity <= 0 or item.quantity > 10:
            raise ValueError("invalid or duplicate order item")
        seen.add(item.item_id)
        products.add(item.product_id)

def approve_order(order: TreatmentOrder, clinician_id: str, catalog: dict[str, Product]) -> None:
    validate_order(order, catalog)
    if order.status != Status.DRAFT:
        raise ValueError("only drafts can be approved")
    order.status, order.approved_by = Status.APPROVED, clinician_id

def rank_matches(order: TreatmentOrder, patient: Patient, pharmacies: Iterable[Pharmacy],
                 lots: Iterable[InventoryLot], slots: Iterable[AppointmentSlot], now: datetime,
                 freshness_hours: int = 24) -> list[MatchOption]:
    if order.status not in (Status.APPROVED, Status.NEEDS_REBOOK):
        raise ValueError("only approved or recovery orders can be matched")
    lots_by_key: dict[tuple[str, str], list[InventoryLot]] = {}
    for lot in lots:
        if lot.status == Status.AVAILABLE and lot.expires_at > now + timedelta(hours=1) and lot.updated_at >= now - timedelta(hours=freshness_hours):
            lots_by_key.setdefault((lot.pharmacy_id, lot.product_id), []).append(lot)
    slots_by_pharmacy: dict[str, list[AppointmentSlot]] = {}
    for slot in slots:
        slots_by_pharmacy.setdefault(slot.pharmacy_id, []).append(slot)
    options: list[MatchOption] = []
    for pharmacy in pharmacies:
        if not pharmacy.active:
            continue
        distance = haversine_km(patient.latitude, patient.longitude, pharmacy.latitude, pharmacy.longitude)
        if distance > patient.max_travel_km:
            continue
        selected: dict[str, str] = {}; feasible = True
        for item in order.items:
            eligible = (l for l in lots_by_key.get((pharmacy.pharmacy_id, item.product_id), [])
                        if l.on_hand - l.reserved >= item.quantity)
            lot = min(eligible, key=lambda l: (l.expires_at, l.lot_id), default=None)
            if lot is None:
                feasible = False
                break
            selected[item.item_id] = lot.lot_id
        if not feasible:
            continue
        slot_id: str | None = None
        fulfillment = now + timedelta(hours=1)
        if any(i.requires_appointment for i in order.items):
            candidates = [s for s in slots_by_pharmacy.get(pharmacy.pharmacy_id, [])
                          if s.active and s.booked < s.capacity and patient.window_start <= s.starts_at <= patient.window_end]
            if not candidates or not pharmacy.offers_vaccinations:
                continue
            chosen = min(candidates, key=lambda s: s.starts_at); slot_id, fulfillment = chosen.slot_id, chosen.starts_at
        options.append(MatchOption(pharmacy.pharmacy_id, distance, fulfillment, selected, slot_id, ("EXACT_ITEM_MATCH",)))
    return sorted(options, key=lambda o: (o.fulfillment_at, o.distance_km, o.pharmacy_id))

def reserve_treatment(order: TreatmentOrder, option: MatchOption, lots: dict[str, InventoryLot],
                      slots: dict[str, AppointmentSlot], request_key: str,
                      existing: dict[str, Reservation]) -> Reservation:
    if request_key in existing: return existing[request_key]
    if order.status not in (Status.APPROVED, Status.NEEDS_REBOOK): raise ValueError("order is not approved or awaiting recovery")
    if any(lots[lid].status != Status.AVAILABLE for lid in option.lot_ids.values()): raise ValueError("lot unavailable")
    for item in order.items:
        lot = lots[option.lot_ids[item.item_id]]
        if lot.on_hand - lot.reserved < item.quantity: raise ValueError("insufficient inventory")
    if option.slot_id:
        slot = slots[option.slot_id]
        if slot.booked >= slot.capacity: raise ValueError("slot unavailable")
        slot.booked += 1; slot.version += 1
    for item in order.items:
        lot = lots[option.lot_ids[item.item_id]]
        lot.reserved += item.quantity; lot.version += 1
    quantities = {item.item_id: item.quantity for item in order.items}
    reservation = Reservation("RSV-" + request_key, order.order_id, option.pharmacy_id, option.lot_ids, option.slot_id, request_key=request_key, quantities=quantities)
    existing[request_key] = reservation; order.status = Status.RESERVED
    return reservation

def cancel_hold(reservation: Reservation, lots: dict[str, InventoryLot],
                slots: dict[str, AppointmentSlot], status: Status, reason: str) -> bool:
    """Release an active simulated booking exactly once, preserving its history."""
    if reservation.status != Status.CONFIRMED:
        return False
    if status not in (Status.CANCELLED, Status.DISRUPTED):
        raise ValueError("invalid hold release status")
    for item_id, lid in reservation.lot_ids.items():
        lot = lots[lid]
        lot.reserved -= min(lot.reserved, reservation.quantities.get(item_id, 1))
        lot.version += 1
    if reservation.slot_id:
        slot = slots[reservation.slot_id]
        slot.booked = max(0, slot.booked - 1)
        slot.version += 1
    reservation.status = status
    reservation.recovery_reason = reason
    return True


def quarantine_and_recover(lot: InventoryLot, reservations: list[Reservation], lots: dict[str, InventoryLot],
                           slots: dict[str, AppointmentSlot]) -> list[Reservation]:
    lot.status = Status.QUARANTINED
    affected = []
    for reservation in reservations:
        if lot.lot_id in reservation.lot_ids.values() and cancel_hold(reservation, lots, slots, Status.DISRUPTED, "LOT_QUARANTINED"):
            affected.append(reservation)
    return affected


def approve_replenishment(proposal: Replenishment) -> None:
    if proposal.status != "PROPOSED" or proposal.quantity <= 0 or proposal.quantity > proposal.supplier_free_qty:
        raise ValueError("invalid or overallocated replenishment")
    proposal.supplier_free_qty -= proposal.quantity; proposal.status = "APPROVED"

