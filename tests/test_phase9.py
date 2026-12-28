"""
Unit tests: Flask REST APIs and Pipeline Endpoints
"""

import os
import sys
import unittest
import json

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app import app
from backend.database import DatabaseManager
from backend.config import DEFAULT_DB_PATH


class TestFlaskBackend(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.db = DatabaseManager(DEFAULT_DB_PATH)
        # Ensure at least 1 record exists in DB for testing
        self.db.insert_detection(
            animal_type="COW",
            animal_id=1,
            confidence=0.89,
            zone="ON ROAD",
            risk_level="HIGH",
            risk_reason="COW entered road zone",
        )

    def test_api_status(self):
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)

        self.assertIn("status", data)
        self.assertIn("is_running", data)
        self.assertIn("current_animals", data)
        self.assertIn("risk_level", data)
        self.assertIn("risk_reason", data)

    def test_api_detections(self):
        response = self.client.get("/api/detections?limit=10")
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)

        self.assertIn("count", data)
        self.assertIn("detections", data)
        self.assertIsInstance(data["detections"], list)
        self.assertGreater(data["count"], 0)

        # Check first detection fields
        det = data["detections"][0]
        self.assertIn("animal_type", det)
        self.assertIn("confidence", det)
        self.assertIn("risk_level", det)
        self.assertIn("zone", det)

    def test_api_statistics(self):
        response = self.client.get("/api/statistics")
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)

        self.assertIn("total_detections", data)
        self.assertIn("animal_distribution", data)
        self.assertIn("risk_distribution", data)
        self.assertIn("zone_distribution", data)
        self.assertGreaterEqual(data["total_detections"], 1)

    def test_api_start_stop(self):
        # Test stop
        res_stop = self.client.post("/api/stop")
        self.assertEqual(res_stop.status_code, 200)
        data_stop = json.loads(res_stop.data)
        self.assertTrue(data_stop["success"])

        # Check status reflects stopped state
        res_status = self.client.get("/api/status")
        data_status = json.loads(res_status.data)
        self.assertFalse(data_status["is_running"])


if __name__ == "__main__":
    unittest.main()
