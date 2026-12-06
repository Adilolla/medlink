import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from domain import *
from workflow import LocalMedLinkWorkflow

NOW = datetime(2026, 1, 15, 13, tzinfo=timezone.utc)


class EndToEndWorkflowTest(unittest.TestCase):
    def setUp(self):
        catalog = {
            "VAC-FLU-DEMO": Product("VAC-FLU-DEMO", "Demo influenza vaccine", True, True),
            "MED-001": Product("MED-001", "Demo Medication A"),
        }
        patient = Patient("P-001", 37, -122, 20, NOW, NOW + timedelta(hours=5))
        pharmacies = [
            Pharmacy("NORTH", "North Pharmacy", 37.01, -122, True, True),
            Pharmacy("CENTRAL", "Central Pharmacy", 37.03, -122, True, True),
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
        self.workflow = LocalMedLinkWorkflow(NOW, catalog, patient, pharmacies, lots, slots)

    def test_signature_lifecycle(self):
        transcript = "Clinician: I am ordering the influenza vaccine for you. I am also prescribing one package of Demo Medication A."
        output = {"items": [
            {"productId": "VAC-FLU-DEMO", "quantity": 1, "requiresAppointment": True, "explicitInstructions": "Order influenza vaccine", "evidenceQuote": "I am ordering the influenza vaccine for you.", "reviewRequired": True},
            {"productId": "MED-001", "quantity": 1, "requiresAppointment": False, "explicitInstructions": "One package of Demo Medication A", "evidenceQuote": "I am also prescribing one package of Demo Medication A.", "reviewRequired": True},
        ], "ambiguities": [], "status": "DRAFT_REVIEW_REQUIRED"}
        order = self.workflow.submit_extraction("O-001", "P-001", "CL-001", transcript, output)
        self.assertEqual(order.status, Status.DRAFT)
        self.workflow.approve_treatment("O-001", "CL-001")
        initial = self.workflow.pharmacy_options("O-001")
        self.assertEqual(initial[0].pharmacy_id, "NORTH")
        first = self.workflow.reserve_treatment("O-001", initial[0], "initial-001")
        self.assertEqual(first.status, Status.CONFIRMED)
        affected = self.workflow.simulate_refrigerator_failure("L-N-FLU")
        self.assertEqual(len(affected), 1)
        self.assertEqual(order.status, Status.NEEDS_REBOOK)
        recovery_options = self.workflow.pharmacy_options("O-001")
        self.assertEqual([o.pharmacy_id for o in recovery_options], ["CENTRAL"])
        recovered = self.workflow.approve_recovery("O-001", recovery_options[0], "recovery-001")
        self.assertEqual(recovered.recovery_reason, "PATIENT_CONFIRMED_ALTERNATIVE")
        self.assertEqual(order.status, Status.RESERVED)
        proposal = Replenishment("RP-001", "NORTH", "VAC-FLU-DEMO", 1, "SUP-001", 5)
        self.workflow.propose_replenishment(proposal)
        self.assertEqual(proposal.status, "APPROVED")
        self.assertEqual(self.workflow.lots["L-N-FLU"].on_hand, 2)  # approval is not receipt
        self.assertEqual(len(self.workflow.events), 7)


if __name__ == "__main__":
    unittest.main()
