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


if __name__ == "__main__": unittest.main()
