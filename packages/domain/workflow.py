"""Replayable end-to-end workflow adapter for local verification.

This is a test/development adapter, not a replacement for Foundry Ontology.
Each mutating method corresponds to a native Action described in foundry/actions.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

try:  # Package import for the FastAPI application.
    from .domain import (
        AppointmentSlot, InventoryLot, MatchOption, OrderItem, Patient, Pharmacy,
        Product, Replenishment, Reservation, Status, TreatmentOrder,
        approve_order, approve_replenishment, quarantine_and_recover, rank_matches,
        reserve_treatment,
    )
    from .extraction import validate_extraction
except ImportError:  # Direct import retained for the original standalone tests.
    from domain import (
        AppointmentSlot, InventoryLot, MatchOption, OrderItem, Patient, Pharmacy,
        Product, Replenishment, Reservation, Status, TreatmentOrder,
        approve_order, approve_replenishment, quarantine_and_recover, rank_matches,
        reserve_treatment,
    )
    from extraction import validate_extraction


@dataclass
class WorkflowEvent:
    event_type: str
    entity_id: str
    actor_id: str
    reason: str
    at: str | None = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))


@dataclass
class LocalMedLinkWorkflow:
    """Small in-memory adapter with explicit action-like boundaries."""

    now: datetime
    catalog: dict[str, Product]
    patient: Patient
    pharmacies: list[Pharmacy]
    lots: dict[str, InventoryLot]
    slots: dict[str, AppointmentSlot]
    orders: dict[str, TreatmentOrder] = field(default_factory=dict)
    reservations: dict[str, Reservation] = field(default_factory=dict)
    events: list[WorkflowEvent] = field(default_factory=list)

    def submit_extraction(self, order_id: str, patient_id: str, clinician_id: str,
                          transcript: str, aip_output: dict[str, Any]) -> TreatmentOrder:
        """Validate a native-AIP-shaped result and create a reviewable draft."""
        validate_extraction(aip_output, transcript, set(self.catalog))
        items = [OrderItem(
            item_id=f"{order_id}-I-{index}", product_id=item["productId"],
            quantity=item["quantity"], requires_appointment=item["requiresAppointment"],
            evidence_quote=item["evidenceQuote"], explicit_instructions=item["explicitInstructions"],
        ) for index, item in enumerate(aip_output["items"], start=1)]
        order = TreatmentOrder(order_id, patient_id, clinician_id, items)
        self.orders[order_id] = order
        self.events.append(WorkflowEvent("EXTRACTION_DRAFTED", order_id, "AIP", "evidence-backed draft"))
        return order

    def approve_treatment(self, order_id: str, actor_id: str) -> TreatmentOrder:
        order = self.orders[order_id]
        approve_order(order, actor_id, self.catalog)
        self.events.append(WorkflowEvent("ORDER_APPROVED", order_id, actor_id, "clinician approval"))
        return order

    def pharmacy_options(self, order_id: str) -> list[MatchOption]:
        return rank_matches(self.orders[order_id], self.patient, self.pharmacies,
                            self.lots.values(), self.slots.values(), self.now)

    def reserve_treatment(self, order_id: str, option: MatchOption, request_key: str,
                          actor_id: str = "PATIENT") -> Reservation:
        reservation = reserve_treatment(self.orders[order_id], option, self.lots,
                                        self.slots, request_key, self.reservations)
        self.events.append(WorkflowEvent("RESERVATION_CONFIRMED", reservation.reservation_id,
                                         actor_id, "exact inventory and appointment hold"))
        return reservation

    def simulate_refrigerator_failure(self, lot_id: str, actor_id: str = "PHARMACY") -> list[Reservation]:
        lot = self.lots[lot_id]
        affected = quarantine_and_recover(lot, list(self.reservations.values()), self.lots, self.slots)
        for reservation in affected:
            order = self.orders[reservation.order_id]
            order.status = Status.NEEDS_REBOOK
            self.events.append(WorkflowEvent("RESERVATION_DISRUPTED", reservation.reservation_id,
                                             actor_id, f"lot {lot_id} quarantined"))
        self.events.append(WorkflowEvent("LOT_QUARANTINED", lot_id, actor_id, "simulated refrigerator failure"))
        return affected

    def approve_recovery(self, order_id: str, option: MatchOption, request_key: str,
                         actor_id: str = "PATIENT") -> Reservation:
        order = self.orders[order_id]
        if order.status != Status.NEEDS_REBOOK:
            raise ValueError("order is not awaiting recovery")
        reservation = reserve_treatment(order, option, self.lots, self.slots,
                                        request_key, self.reservations)
        order.status = Status.RESERVED
        reservation.recovery_reason = "PATIENT_CONFIRMED_ALTERNATIVE"
        self.events.append(WorkflowEvent("RECOVERY_CONFIRMED", reservation.reservation_id,
                                         actor_id, "patient approved exact-match reroute"))
        return reservation

    def propose_replenishment(self, proposal: Replenishment, actor_id: str = "NETWORK") -> Replenishment:
        approve_replenishment(proposal)
        self.events.append(WorkflowEvent("REPLENISHMENT_APPROVED", proposal.proposal_id,
                                         actor_id, "supplier stock reserved; not received"))
        return proposal
