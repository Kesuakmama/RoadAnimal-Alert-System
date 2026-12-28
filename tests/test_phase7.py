"""
Unit tests: Evidence Capture and Snapshot Storage
"""

import os
import sys
import unittest
import shutil
import numpy as np

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.evidence import EvidenceCapture


class TestEvidenceCapture(unittest.TestCase):
    def setUp(self):
        self.test_dir = os.path.join(os.path.dirname(__file__), "test_evidence")
        os.makedirs(self.test_dir, exist_ok=True)
        self.collector = EvidenceCapture(evidence_dir=self.test_dir, cooldown_seconds=5.0)
        self.dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_high_risk_captures_evidence(self):
        det = {
            "class_name": "COW",
            "track_id": 1,
            "confidence": 0.88,
            "zone_status": "ON ROAD",
            "risk_level": "HIGH",
            "risk_reason": "COW entered road zone",
        }
        rec = self.collector.capture_if_eligible(self.dummy_frame, det, frame_idx=10, current_time=100.0)
        self.assertIsNotNone(rec)

        # Check required fields
        self.assertEqual(rec["animal_type"], "COW")
        self.assertEqual(rec["animal_id"], 1)
        self.assertEqual(rec["risk_level"], "HIGH")
        self.assertIn("timestamp", rec)
        self.assertIn("image_path", rec)

        # Check file exists on disk
        self.assertTrue(os.path.exists(rec["absolute_path"]))

    def test_low_and_medium_risk_do_not_capture(self):
        det_low = {"class_name": "COW", "track_id": 1, "risk_level": "LOW"}
        self.assertIsNone(self.collector.capture_if_eligible(self.dummy_frame, det_low, frame_idx=1, current_time=100.0))

        det_med = {"class_name": "COW", "track_id": 1, "risk_level": "MEDIUM"}
        self.assertIsNone(self.collector.capture_if_eligible(self.dummy_frame, det_med, frame_idx=2, current_time=101.0))

    def test_duplicate_prevention_within_cooldown(self):
        det = {
            "class_name": "COW",
            "track_id": 1,
            "confidence": 0.90,
            "risk_level": "HIGH",
        }
        # First capture at t=100.0
        r1 = self.collector.capture_if_eligible(self.dummy_frame, det, frame_idx=1, current_time=100.0)
        self.assertIsNotNone(r1)

        # Duplicate attempt at t=102.0 (2 seconds later, within 5s cooldown)
        r2 = self.collector.capture_if_eligible(self.dummy_frame, det, frame_idx=2, current_time=102.0)
        self.assertIsNone(r2)

        # Different animal (track_id = 2) at t=102.0 should be allowed
        det2 = {
            "class_name": "DOG",
            "track_id": 2,
            "confidence": 0.85,
            "risk_level": "HIGH",
        }
        r3 = self.collector.capture_if_eligible(self.dummy_frame, det2, frame_idx=2, current_time=102.0)
        self.assertIsNotNone(r3)

        # Original animal after cooldown at t=106.0 should be allowed
        r4 = self.collector.capture_if_eligible(self.dummy_frame, det, frame_idx=6, current_time=106.0)
        self.assertIsNotNone(r4)

        self.assertEqual(len(self.collector.records), 3)


if __name__ == "__main__":
    unittest.main()
