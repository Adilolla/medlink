import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend import main
from backend.db import SQLiteState
from backend.service import MedLinkService


class ApiWorkflowTest(unittest.TestCase):
    def setUp(self):
        fd, path = tempfile.mkstemp(suffix=".sqlite3"); os.close(fd)
        main.service = MedLinkService(SQLiteState(Path(path)))
        self.client = TestClient(main.app)

    def test_workflow_end_to_end(self):
        transcript = "Clinician: I am ordering the influenza vaccine for you. I am also prescribing one package of Demo Medication A."
        state = self.client.post("/api/extract", json={"transcript": transcript}).json()
        self.assertEqual(state["order"]["status"], "DRAFT")
        state = self.client.post("/api/orders/O-001/approve", json={"clinician_id":"CL-001","corrections":[]}).json()
        north = next(option for option in state["options"] if option["pharmacy_id"] == "NORTH")
        state = self.client.post("/api/orders/O-001/reserve", json={"option":north,"request_key":"api-initial"}).json()
        self.assertEqual(state["order"]["status"], "RESERVED")
        state = self.client.post("/api/disruptions/refrigeration?lot_id=L-N-FLU").json()
        self.assertEqual(state["order"]["status"], "NEEDS_REBOOK")
        central = next(option for option in state["options"] if option["pharmacy_id"] == "CENTRAL")
        state = self.client.post("/api/orders/O-001/recover", json={"option":central,"request_key":"api-recovery","patient_confirmed":True}).json()
        self.assertEqual(state["order"]["status"], "RESERVED")
        state = self.client.post("/api/replenishment/approve", json={"quantity":1,"supplier_id":"SUP-001"}).json()
        self.assertEqual(state["replenishment"]["status"], "APPROVED")

    def test_sqlite_snapshot_rehydrates_after_service_restart(self):
        transcript = "Clinician: I am ordering the influenza vaccine for you."
        self.client.post("/api/extract", json={"transcript": transcript})
        database = main.service.db
        restarted = MedLinkService(database)
        self.assertEqual(restarted.order.status.value, "DRAFT")
        self.assertEqual(restarted.order.items[0].product_id, "VAC-FLU-DEMO")

    def test_mutations_reject_wrong_order_id_and_tampered_option(self):
        transcript = "Clinician: I am ordering the influenza vaccine for you."
        self.client.post("/api/extract", json={"transcript": transcript})
        wrong = self.client.post("/api/orders/not-the-order/approve", json={"clinician_id":"CL-001","corrections":[]})
        self.assertEqual(wrong.status_code, 422)

        approved = self.client.post("/api/orders/O-001/approve", json={"clinician_id":"CL-001","corrections":[]}).json()
        north = next(option for option in approved["options"] if option["pharmacy_id"] == "NORTH")
        north["lot_ids"] = {"O-001-I-1": "L-C-FLU"}
        tampered = self.client.post("/api/orders/O-001/reserve", json={"option":north,"request_key":"tampered"})
        self.assertEqual(tampered.status_code, 200)
        reservation = tampered.json()["reservations"][0]
        self.assertEqual(reservation["pharmacy_id"], "NORTH")
        self.assertEqual(reservation["lot_ids"]["O-001-I-1"], "L-N-FLU")

    def test_approve_before_extract_is_a_client_error(self):
        response = self.client.post("/api/orders/O-001/approve", json={"clinician_id":"CL-001","corrections":[]})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__": unittest.main()
