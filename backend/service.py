"""Application service: SQLite snapshot + existing deterministic domain logic."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from packages.domain.domain import AppointmentSlot, InventoryLot, OrderItem, Patient, Pharmacy, Product, Replenishment, Reservation, Status, TreatmentOrder, parse_time
from packages.domain.workflow import LocalMedLinkWorkflow, WorkflowEvent
from .db import SQLiteState

NOW = datetime(2026, 1, 15, 13, tzinfo=timezone.utc)
CATALOG = {
    "VAC-FLU-DEMO": Product("VAC-FLU-DEMO", "Demo influenza vaccine", True, True),
    "MED-001": Product("MED-001", "Demo Medication A", False, False),
}


def iso(value: Any) -> Any:
    return value.isoformat().replace("+00:00", "Z") if isinstance(value, datetime) else value


def build_workflow() -> LocalMedLinkWorkflow:
    patient = Patient("P-001", 37.0, -122.0, 20, NOW, NOW + timedelta(hours=5))
    pharmacies = [
        Pharmacy("NORTH", "North Pharmacy", 37.01, -122.0, True, True),
        Pharmacy("CENTRAL", "Central Pharmacy", 37.03, -122.0, True, True),
        Pharmacy("WEST", "West Pharmacy", 37.05, -122.0, True, True),
    ]
    lots = {
        "L-N-FLU": InventoryLot("L-N-FLU", "NORTH", "VAC-FLU-DEMO", 2, 0, Status.AVAILABLE, NOW + timedelta(days=30), NOW),
        "L-N-MED": InventoryLot("L-N-MED", "NORTH", "MED-001", 2, 0, Status.AVAILABLE, NOW + timedelta(days=30), NOW),
        "L-C-FLU": InventoryLot("L-C-FLU", "CENTRAL", "VAC-FLU-DEMO", 2, 0, Status.AVAILABLE, NOW + timedelta(days=30), NOW),
        "L-C-MED": InventoryLot("L-C-MED", "CENTRAL", "MED-001", 2, 0, Status.AVAILABLE, NOW + timedelta(days=30), NOW),
    }
    slots = {
        "S-N-14": AppointmentSlot("S-N-14", "NORTH", NOW + timedelta(hours=1), NOW + timedelta(hours=1, minutes=15), 2, 0),
        "S-C-15": AppointmentSlot("S-C-15", "CENTRAL", NOW + timedelta(hours=2), NOW + timedelta(hours=2, minutes=15), 2, 0),
    }
    return LocalMedLinkWorkflow(NOW, CATALOG, patient, pharmacies, lots, slots)


class MedLinkService:
    def __init__(self, db: SQLiteState | None = None) -> None:
        self.db = db or SQLiteState()
        self.workflow = build_workflow()
        self.replenishment: Replenishment | None = None
        self._restore(self.db.get("workflow"))

    def _restore(self, snapshot: dict[str, Any] | None) -> None:
        if not snapshot:
            return
        for item in snapshot.get("inventory", []):
            lot = self.workflow.lots.get(item["lot_id"])
            if lot:
                lot.on_hand, lot.reserved, lot.status = item["on_hand"], item["reserved"], Status(item["status"])
                lot.version = item.get("version", lot.version)
                lot.expires_at, lot.updated_at = parse_time(item["expires_at"]), parse_time(item["updated_at"])
        for item in snapshot.get("slots", []):
            slot = self.workflow.slots.get(item["slot_id"])
            if slot:
                slot.booked, slot.capacity, slot.version = item["booked"], item["capacity"], item.get("version", slot.version)
        order_data = snapshot.get("order")
        if order_data:
            items = [OrderItem(item["item_id"], item["product_id"], item["quantity"], item["requires_appointment"], item.get("evidence_quote", ""), item.get("explicit_instructions", "")) for item in order_data["items"]]
            self.workflow.orders[order_data["order_id"]] = TreatmentOrder(order_data["order_id"], order_data["patient_id"], order_data["clinician_id"], items, Status(order_data["status"]), order_data.get("approved_by"))
        for item in snapshot.get("reservations", []):
            self.workflow.reservations[item["request_key"]] = Reservation(item["reservation_id"], item["order_id"], item["pharmacy_id"], item["lot_ids"], item.get("slot_id"), Status(item["status"]), item.get("request_key", ""), item.get("quantities", {}), item.get("recovery_reason"))
        self.workflow.events = [WorkflowEvent(item["event_type"], item["entity_id"], item["actor_id"], item["reason"]) for item in snapshot.get("events", [])]
        replenishment = snapshot.get("replenishment")
        if replenishment:
            self.replenishment = Replenishment(replenishment["proposal_id"], replenishment["pharmacy_id"], replenishment["product_id"], replenishment["quantity"], replenishment["supplier_id"], replenishment["supplier_free_qty"], replenishment["status"])

    @property
    def order(self):
        return next(iter(self.workflow.orders.values()), None)

    def _snapshot(self) -> dict[str, Any]:
        order = self.order
        options = self.workflow.pharmacy_options(order.order_id) if order and order.status in (Status.APPROVED, Status.NEEDS_REBOOK) else []
        return {
            "order": self._order(order),
            "pharmacies": [asdict(p) for p in self.workflow.pharmacies],
            "options": [self._option(option) for option in options],
            "reservations": [self._reservation(r) for r in self.workflow.reservations.values()],
            "inventory": [self._lot(lot) for lot in self.workflow.lots.values()],
            "slots": [self._slot(slot) for slot in self.workflow.slots.values()],
            "events": [asdict(event) for event in self.workflow.events],
            "replenishment": asdict(self.replenishment) if self.replenishment else None,
        }

    def persist(self) -> dict[str, Any]:
        snapshot = self._snapshot()
        self.db.put("workflow", snapshot)
        return snapshot

    def reset(self) -> dict[str, Any]:
        self.workflow = build_workflow(); self.replenishment = None
        return self.persist()

    def _order(self, order):
        if not order: return None
        value = asdict(order); value["status"] = order.status.value
        return value

    def _option(self, option):
        value = asdict(option); value["fulfillment_at"] = iso(option.fulfillment_at)
        return value

    def _reservation(self, reservation):
        value = asdict(reservation); value["status"] = reservation.status.value
        return value

    def _lot(self, lot):
        value = asdict(lot); value["status"] = lot.status.value; value["expires_at"] = iso(lot.expires_at); value["updated_at"] = iso(lot.updated_at)
        return value

    def _slot(self, slot):
        value = asdict(slot); value["starts_at"] = iso(slot.starts_at); value["ends_at"] = iso(slot.ends_at)
        return value

    def extract(self, transcript: str) -> tuple[dict[str, Any], str]:
        output = self._ollama_extract(transcript)
        if output:
            return output, "ollama"
        lower = transcript.lower()
        items = []
        if "influenza vaccine" in lower or "flu vaccine" in lower:
            quote = "I am ordering the influenza vaccine for you."
            items.append({"productId":"VAC-FLU-DEMO","quantity":1,"requiresAppointment":True,"explicitInstructions":"Arrange influenza vaccination","evidenceQuote":quote,"reviewRequired":True})
        if "demo medication a" in lower:
            quote = "I am also prescribing one package of Demo Medication A."
            items.append({"productId":"MED-001","quantity":1,"requiresAppointment":False,"explicitInstructions":"One package of Demo Medication A","evidenceQuote":quote,"reviewRequired":True})
        return {"items":items,"ambiguities":[] if items else ["No unambiguous catalog item found"],"status":"DRAFT_REVIEW_REQUIRED"}, "synthetic-fallback"

    def _ollama_extract(self, transcript: str) -> dict[str, Any] | None:
        if os.getenv("MEDLINK_AI_PROVIDER", "ollama") != "ollama": return None
        model = os.getenv("MEDLINK_OLLAMA_MODEL", "qwen2.5:3b")
        prompt = (
            "You are a clinical operations extraction service. Return JSON only, with this exact shape: "
            '{"items":[{"productId":"VAC-FLU-DEMO","quantity":1,"requiresAppointment":true,'
            '"explicitInstructions":"","evidenceQuote":"","reviewRequired":true}],'
            '"ambiguities":[],"status":"DRAFT_REVIEW_REQUIRED"}. '
            "Extract only explicit current clinician orders from this synthetic transcript. "
            "Allowed productId values are VAC-FLU-DEMO for an influenza/flu vaccine and MED-001 for Demo Medication A. "
            "For every item, evidenceQuote MUST be copied character-for-character from the transcript, including punctuation; "
            "never paraphrase, translate, or invent a quote. If no allowed order is explicit, return an empty items array. "
            "Always include every field shown, use integer quantity, boolean requiresAppointment and reviewRequired=true. "
            f"\nTRANSCRIPT START\n{transcript}\nTRANSCRIPT END"
        )
        payload = {"model": model, "prompt": prompt, "format": "json", "stream": False,
                   "options": {"temperature": 0}}
        request = urllib.request.Request(os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434") + "/api/generate", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        try:
            # Small local models can take a few seconds to load on first use;
            # fail closed only after a bounded, user-visible inference window.
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = json.loads(response.read().decode()).get("response", "")
                return self._ground_ollama_output(json.loads(raw), transcript)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
            return None

    @staticmethod
    def _ground_ollama_output(output: dict[str, Any], transcript: str) -> dict[str, Any] | None:
        """Validate model structure and ground evidence to the source transcript.

        The model is responsible for identifying catalog items. Evidence is a
        safety-critical audit field, so it is deterministically selected from
        the transcript when the model paraphrases it.
        """
        if not isinstance(output, dict) or not isinstance(output.get("items"), list):
            return None
        grounded: list[dict[str, Any]] = []
        lower = transcript.lower()
        for item in output["items"]:
            if not isinstance(item, dict) or item.get("productId") not in {"VAC-FLU-DEMO", "MED-001"}:
                return None
            product_id = item["productId"]
            try:
                quantity = int(item.get("quantity", 0))
            except (TypeError, ValueError):
                return None
            if quantity < 1 or quantity > 10:
                return None
            quote = str(item.get("evidenceQuote", ""))
            if quote not in transcript:
                phrases = ("influenza vaccine", "flu vaccine") if product_id == "VAC-FLU-DEMO" else ("Demo Medication A",)
                match = next((transcript[lower.index(phrase.lower()):lower.index(phrase.lower()) + len(phrase)]
                              for phrase in phrases if phrase.lower() in lower), None)
                if match is None:
                    return None
                quote = match
            grounded.append({
                "productId": product_id,
                "quantity": quantity,
                "requiresAppointment": bool(item.get("requiresAppointment", product_id == "VAC-FLU-DEMO")),
                "explicitInstructions": str(item.get("explicitInstructions", "")).strip(),
                "evidenceQuote": quote,
                "reviewRequired": True,
            })
        return {
            "items": grounded,
            "ambiguities": output.get("ambiguities", []),
            "status": "DRAFT_REVIEW_REQUIRED",
        }

    def create_draft(self, transcript: str) -> dict[str, Any]:
        output, provider = self.extract(transcript)
        self.workflow.submit_extraction("O-001", "P-001", "CL-001", transcript, output)
        snapshot = self.persist(); snapshot["ai_provider"] = provider; return snapshot

    def _require_order(self, order_id: str):
        order = self.workflow.orders.get(order_id)
        if order is None:
            raise ValueError("order not found")
        return order

    def _canonical_option(self, order_id: str, supplied: dict[str, Any]):
        """Resolve a client selection against current server-ranked options.

        The browser may select an option, but it cannot choose inventory lots,
        distance, or appointment capacity by editing the request payload.
        """
        options = self.workflow.pharmacy_options(order_id)
        pharmacy_id = supplied.get("pharmacy_id")
        for option in options:
            if option.pharmacy_id == pharmacy_id:
                return option
        raise ValueError("selected pharmacy option is no longer eligible")

    def approve(self, order_id: str, clinician_id: str, corrections: list[dict[str, Any]]) -> dict[str, Any]:
        order = self._require_order(order_id)
        if corrections:
            current = {item.item_id: item for item in order.items}
            for correction in corrections:
                item = current.get(correction.get("item_id"))
                if item is None:
                    raise ValueError("correction references an unknown item")
                if "explicit_instructions" in correction:
                    item.explicit_instructions = str(correction["explicit_instructions"]).strip()
                    if not item.explicit_instructions:
                        raise ValueError("correction cannot be empty")
        self.workflow.approve_treatment(order.order_id, clinician_id)
        return self.persist()

    def reserve(self, order_id: str, option: dict[str, Any], request_key: str) -> dict[str, Any]:
        self._require_order(order_id)
        parsed = self._canonical_option(order_id, option)
        self.workflow.reserve_treatment(order_id, parsed, request_key)
        return self.persist()

    def disrupt(self, lot_id: str) -> dict[str, Any]:
        self.workflow.simulate_refrigerator_failure(lot_id)
        return self.persist()

    def recover(self, order_id: str, option: dict[str, Any], request_key: str, patient_confirmed: bool) -> dict[str, Any]:
        if not patient_confirmed: raise ValueError("patient confirmation is required")
        self._require_order(order_id)
        parsed = self._canonical_option(order_id, option)
        self.workflow.approve_recovery(order_id, parsed, request_key)
        return self.persist()

    def approve_replenishment(self, quantity: int, supplier_id: str) -> dict[str, Any]:
        self.replenishment = Replenishment("RP-001", "NORTH", "VAC-FLU-DEMO", quantity, supplier_id, 5)
        self.workflow.propose_replenishment(self.replenishment)
        return self.persist()
