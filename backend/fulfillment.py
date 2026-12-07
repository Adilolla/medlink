"""Bounded local gateway. All simulated inventory and booking effects share one SQLite commit."""
from __future__ import annotations

from .workspaces import Workspace


class Fulfillment:
    def __init__(self, workspace: Workspace):
        self.ws = workspace
        self.service = workspace.service

    def reserve(self, pharmacy: str, slot: str | None, key: str, recovery: bool):
        order = self.service.order
        required = "NEEDS_REBOOK" if recovery else "APPROVED"
        if not order or order.status.value != required or not self.ws.data["location"]:
            raise ValueError("Choose a location and confirm an available option for the current order.")
        option = self.service._canonical_option(order.order_id, {"pharmacy_id": pharmacy})
        if option.slot_id != slot:
            raise ValueError("Pickup availability changed. Review the new window.")
        selection = {"pharmacy_id": pharmacy}
        if recovery:
            self.service.recover(order.order_id, selection, key, True)
        else:
            self.service.reserve(order.order_id, selection, key)
        reference = self.service.workflow.reservations[key].reservation_id
        self.ws.data["booking"] = {"reference": reference, "pharmacy": pharmacy, "stage": "Reserved",
                                   "pickup": option.fulfillment_at.isoformat()}
        self.ws.notify("requested", "Patient confirmed the pickup request.")
        self.ws.notify("reserved", f"{pharmacy.title()} Pharmacy reserved the exact items and pickup window.")

    def advance(self, stage: str):
        booking = self.ws.data.get("booking")
        transitions = {"Reserved": "Pharmacy confirmed", "Pharmacy confirmed": "Ready for pickup"}
        if not booking or transitions.get(booking["stage"]) != stage:
            raise ValueError("The booking has changed. Check its current stage.")
        booking["stage"] = stage
        self.ws.notify("pharmacy", f"{booking['pharmacy'].title()} Pharmacy marked the booking {stage.lower()}.")

    def quarantine(self, lot_id: str):
        lot = self.service.workflow.lots.get(lot_id)
        if not lot or not self.service.workflow.catalog[lot.product_id].cold_chain or lot.status == "QUARANTINED":
            raise ValueError("Select an available cold-chain lot.")
        self.service.disrupt(lot_id)
        self.ws.data["proposals"][lot_id] = {"lot": lot_id, "pharmacy": lot.pharmacy_id, "product": lot.product_id,
                                            "quantity": 1, "status": "Proposed"}
        booking = self.ws.data.get("booking")
        if booking and booking["pharmacy"] == lot.pharmacy_id and self.service.order.status == "NEEDS_REBOOK":
            booking["stage"] = "Disrupted"
            self.ws.notify("disrupted", f"{lot.pharmacy_id.title()} Pharmacy released your hold after a refrigeration incident.")
        if self.service.order and self.service.order.status == "NEEDS_REBOOK":
            if not self.service.workflow.pharmacy_options(self.service.order.order_id):
                self.ws.notify("escalated", "No eligible alternative. Clinician and pharmacist review requested.")

    def replenish(self, lot_id: str):
        from packages.domain.domain import Replenishment
        proposal = self.ws.data["proposals"].get(lot_id)
        if not proposal or proposal["status"] != "Proposed":
            raise ValueError("An open replenishment proposal is required.")
        free = 5 - sum(p["quantity"] for p in self.ws.data["proposals"].values() if p["status"] == "Approved")
        record = Replenishment("RP-" + lot_id, proposal["pharmacy"], proposal["product"], proposal["quantity"], "SUP-001", free)
        self.service.workflow.propose_replenishment(record)
        self.service.replenishment = record
        proposal["status"] = "Approved"
