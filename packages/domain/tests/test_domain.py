import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from domain import *
from extraction import validate_extraction

NOW = datetime(2026, 1, 15, 13, tzinfo=timezone.utc)
CATALOG = {"VAC-FLU-DEMO": Product("VAC-FLU-DEMO", "Demo influenza vaccine", True, True), "MED-001": Product("MED-001", "Demo Medication A")}

def fixture():
    patient = Patient("P-001", 37.0, -122.0, 20, NOW, NOW + timedelta(hours=5))
    pharmacies = [Pharmacy("NORTH", "North Pharmacy", 37.01, -122.0, True, True), Pharmacy("CENTRAL", "Central Pharmacy", 37.03, -122.0, True, True)]
    lots = [InventoryLot("L-N-FLU", "NORTH", "VAC-FLU-DEMO", 2, 0, Status.AVAILABLE, NOW+timedelta(days=30), NOW), InventoryLot("L-N-MED", "NORTH", "MED-001", 2, 0, Status.AVAILABLE, NOW+timedelta(days=30), NOW), InventoryLot("L-C-FLU", "CENTRAL", "VAC-FLU-DEMO", 2, 0, Status.AVAILABLE, NOW+timedelta(days=30), NOW), InventoryLot("L-C-MED", "CENTRAL", "MED-001", 2, 0, Status.AVAILABLE, NOW+timedelta(days=30), NOW)]
    slots = [AppointmentSlot("S-N-14", "NORTH", NOW+timedelta(hours=1), NOW+timedelta(hours=1, minutes=15), 2, 0), AppointmentSlot("S-C-15", "CENTRAL", NOW+timedelta(hours=2), NOW+timedelta(hours=2, minutes=15), 2, 0)]
    order = TreatmentOrder("O-001", "P-001", "CL-001", [OrderItem("I-FLU", "VAC-FLU-DEMO", 1, True), OrderItem("I-MED", "MED-001", 1, False)])
    approve_order(order, "CL-001", CATALOG)
    return patient, pharmacies, lots, slots, order

class DomainTests(unittest.TestCase):
    def test_rank_exact_match_and_stable_nearest(self):
        patient, pharmacies, lots, slots, order = fixture()
        matches = rank_matches(order, patient, pharmacies, lots, slots, NOW)
        self.assertEqual([m.pharmacy_id for m in matches], ["NORTH", "CENTRAL"])
        self.assertEqual(matches[0].slot_id, "S-N-14")

    def test_medication_only_needs_no_slot(self):
        patient, pharmacies, lots, slots, _ = fixture()
        order = TreatmentOrder("O-002", "P-001", "CL-001", [OrderItem("I-MED", "MED-001", 1, False)])
        approve_order(order, "CL-001", CATALOG)
        self.assertTrue(all(m.slot_id is None for m in rank_matches(order, patient, pharmacies, lots, [], NOW)))

    def test_quarantine_marks_and_releases_once(self):
        patient, pharmacies, lots_list, slots_list, order = fixture(); lots, slots = {x.lot_id:x for x in lots_list}, {x.slot_id:x for x in slots_list}
        matches = rank_matches(order, patient, pharmacies, lots_list, slots_list, NOW); reservations = {}
        reservation = reserve_treatment(order, matches[0], lots, slots, "K1", reservations)
        affected = quarantine_and_recover(lots["L-N-FLU"], list(reservations.values()), lots, slots)
        self.assertEqual(len(affected), 1); self.assertEqual(reservation.status, Status.DISRUPTED); self.assertEqual(slots["S-N-14"].booked, 0)
        self.assertEqual(quarantine_and_recover(lots["L-N-FLU"], list(reservations.values()), lots, slots), [])

    def test_idempotency_does_not_double_hold(self):
        patient, pharmacies, lots_list, slots_list, order = fixture(); lots, slots = {x.lot_id:x for x in lots_list}, {x.slot_id:x for x in slots_list}; existing = {}
        option = rank_matches(order, patient, pharmacies, lots_list, slots_list, NOW)[0]
        first = reserve_treatment(order, option, lots, slots, "K1", existing); second = reserve_treatment(order, option, lots, slots, "K1", existing)
        self.assertIs(first, second); self.assertEqual(lots["L-N-FLU"].reserved, 1); self.assertEqual(slots["S-N-14"].booked, 1)

    def test_quarantined_and_expired_are_excluded(self):
        patient, pharmacies, lots, slots, order = fixture(); lots[0].status = Status.QUARANTINED; lots[2].expires_at = NOW
        self.assertEqual(rank_matches(order, patient, pharmacies, lots, slots, NOW), [])

    def test_supplier_cannot_overallocate_or_create_on_hand(self):
        proposal = Replenishment("RP-1", "NORTH", "VAC-FLU-DEMO", 3, "SUP-1", 2)
        with self.assertRaises(ValueError): approve_replenishment(proposal)
        proposal.quantity = 2; approve_replenishment(proposal); self.assertEqual(proposal.status, "APPROVED")

    def test_extraction_fails_closed(self):
        valid = {"items":[{"productId":"MED-001","quantity":1,"evidenceQuote":"I order Demo Medication A."}],"ambiguities":[],"status":"DRAFT_REVIEW_REQUIRED"}
        self.assertEqual(validate_extraction(valid, "Clinician: I order Demo Medication A.", set(CATALOG)), valid)
        valid["items"][0]["evidenceQuote"] = "invented"
        with self.assertRaises(ValueError): validate_extraction(valid, "Clinician: I order Demo Medication A.", set(CATALOG))

if __name__ == "__main__": unittest.main()
