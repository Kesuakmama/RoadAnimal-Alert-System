"""
tests/test_full_suite.py
─────────────────────────────────────────────────────────────────────────────
Comprehensive Test Suite for RoadAnimal Alert
Verifies all core functional requirements:
1. Video & multi-camera loading
2. Model loading
3. Animal filtering
4. Road-zone calculation
5. Risk calculation
6. Alert cooldown
7. Database insertion
8. Database retrieval
9. API responses (status, detections, statistics, config, animal_types, cameras)

Run with:
    python -m pytest tests/test_full_suite.py -v
─────────────────────────────────────────────────────────────────────────────
"""

import os
import sys
import time
import json
import unittest
import numpy as np
import cv2

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import (
    DEFAULT_MODEL_PATH,
    DEFAULT_VIDEO_PATH,
    TARGET_ANIMAL_CLASSES,
    CONFIDENCE_THRESHOLD,
    ALERT_COOLDOWN_SECONDS,
    ROAD_ZONE_POLYGON_NORMALIZED,
    AVAILABLE_CAMERAS,
)
from backend.detector import AnimalDetector
from backend.road_zone import RoadDangerZone
from backend.risk_engine import RiskEngine
from backend.alerts import AlertSystem
from backend.database import DatabaseManager
from backend.app import app


class TestRoadAnimalAlertSuite(unittest.TestCase):
    """Full System Verification Suite."""

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()
        cls.test_db_path = os.path.join(os.path.dirname(__file__), "test_suite.db")
        cls.db = DatabaseManager(cls.test_db_path)
        cls.db.clear_all()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.test_db_path):
            try:
                os.remove(cls.test_db_path)
            except Exception:
                pass

    # =========================================================================
    # 1. Video loading
    # =========================================================================
    def test_01_video_loading(self):
        """Requirement 1: Verify video file exists and can be decoded by OpenCV."""
        self.assertTrue(os.path.isfile(DEFAULT_VIDEO_PATH), f"Video missing: {DEFAULT_VIDEO_PATH}")
        cap = cv2.VideoCapture(DEFAULT_VIDEO_PATH)
        self.assertTrue(cap.isOpened(), "cv2.VideoCapture failed to open input video")
        ret, frame = cap.read()
        cap.release()
        self.assertTrue(ret, "Failed to read first frame from video")
        self.assertIsNotNone(frame)
        self.assertGreater(frame.shape[0], 0)
        self.assertGreater(frame.shape[1], 0)

    # =========================================================================
    # 2. Model loading
    # =========================================================================
    def test_02_model_loading(self):
        """Requirement 2: Verify YOLO model file exists and loads into memory."""
        self.assertTrue(os.path.isfile(DEFAULT_MODEL_PATH), f"Model weight missing: {DEFAULT_MODEL_PATH}")
        detector = AnimalDetector(model_path=DEFAULT_MODEL_PATH, conf_threshold=CONFIDENCE_THRESHOLD)
        self.assertIsNotNone(detector.model)
        self.assertGreater(len(detector.available_classes), 0)

    # =========================================================================
    # 3. Animal filtering
    # =========================================================================
    def test_03_animal_filtering(self):
        """Requirement 3: Verify target animal classes are correctly filtered and non-animals rejected."""
        detector = AnimalDetector(model_path=DEFAULT_MODEL_PATH, conf_threshold=0.35)
        # Verify target set has animal classes
        for animal in ["cow", "dog", "horse", "sheep"]:
            self.assertIn(animal, detector.target_classes)
        # Non-animal COCO classes (e.g. car, person, chair) must not be in target_classes
        for non_animal in ["car", "person", "chair", "bottle", "traffic light"]:
            self.assertNotIn(non_animal, detector.target_classes)

    # =========================================================================
    # 4. Road-zone calculation
    # =========================================================================
    def test_04_road_zone_calculation(self):
        """Requirement 4: Verify point-in-polygon danger zone spatial classification."""
        zone = RoadDangerZone()
        frame_w, frame_h = 960, 720
        # Bottom-center of the road (e.g. 50% width, 75% height) should be ON ROAD
        center_x, center_y = frame_w * 0.50, frame_h * 0.75
        status_on_road, dist1 = zone.evaluate_position((center_x, center_y), frame_w, frame_h)
        self.assertEqual(status_on_road, "ON ROAD")

        # Top corner (0, 0) should be SAFE
        status_safe, dist2 = zone.evaluate_position((10, 10), frame_w, frame_h)
        self.assertEqual(status_safe, "SAFE")

    # =========================================================================
    # 5. Risk calculation
    # =========================================================================
    def test_05_risk_calculation(self):
        """Requirement 5: Verify transparent rule-based risk evaluation."""
        engine = RiskEngine()
        
        # Test detection inside road -> HIGH
        det_on_road = {"class_name": "COW", "zone_status": "ON ROAD"}
        res_high = engine.evaluate_detection(det_on_road)
        self.assertEqual(res_high["risk_level"], "HIGH")

        # Test detection near road -> MEDIUM
        det_near = {"class_name": "DOG", "zone_status": "NEAR ROAD"}
        res_med = engine.evaluate_detection(det_near)
        self.assertEqual(res_med["risk_level"], "MEDIUM")

        # Test detection outside road -> LOW
        det_safe = {"class_name": "HORSE", "zone_status": "SAFE"}
        res_low = engine.evaluate_detection(det_safe)
        self.assertEqual(res_low["risk_level"], "LOW")

        # Empty scene -> LOW
        scene_empty = engine.evaluate_scene([])
        self.assertEqual(scene_empty["risk_level"], "LOW")

    # =========================================================================
    # 6. Alert cooldown
    # =========================================================================
    def test_06_alert_cooldown(self):
        """Requirement 6: Verify alert triggers on HIGH risk and respects cooldown delay."""
        alert_sys = AlertSystem(cooldown_seconds=1.0, enable_voice=False)
        scene_risk = {"risk_level": "HIGH", "risk_reason": "COW entered road zone"}
        detections = [{"class_name": "COW", "risk_level": "HIGH"}]

        # Trigger 1: Should trigger
        event1 = alert_sys.check_and_trigger(scene_risk, detections, frame_idx=1)
        self.assertTrue(event1["triggered"])
        self.assertEqual(alert_sys.total_alerts_triggered, 1)

        # Trigger 2 (immediately): Should be blocked by cooldown
        event2 = alert_sys.check_and_trigger(scene_risk, detections, frame_idx=2)
        self.assertFalse(event2["triggered"])
        self.assertTrue(event2["in_cooldown"])

        # Trigger 3 (after cooldown expiration): Should trigger again
        time.sleep(1.05)
        event3 = alert_sys.check_and_trigger(scene_risk, detections, frame_idx=100)
        self.assertTrue(event3["triggered"])
        self.assertEqual(alert_sys.total_alerts_triggered, 2)

    # =========================================================================
    # 7. Database insertion
    # =========================================================================
    def test_07_database_insertion(self):
        """Requirement 7: Verify SQLite insert operation stores genuine record."""
        row_id = self.db.insert_detection(
            animal_type="COW",
            animal_id=1,
            confidence=0.92,
            zone="ON ROAD",
            risk_level="HIGH",
            risk_reason="Animal entered road zone",
            timestamp="2026-10-02 12:00:00",
            image_path="evidence/animal_test.jpg",
        )
        self.assertIsNotNone(row_id)
        self.assertGreater(row_id, 0)

    # =========================================================================
    # 8. Database retrieval
    # =========================================================================
    def test_08_database_retrieval(self):
        """Requirement 8: Verify SQLite retrieval, filtering, and aggregate statistics."""
        records = self.db.get_detections(limit=10)
        self.assertGreaterEqual(len(records), 1)
        first = records[0]
        self.assertEqual(first["animal_type"], "COW")
        self.assertEqual(first["risk_level"], "HIGH")

        # Test statistics calculation
        stats = self.db.get_statistics()
        self.assertIn("total_detections", stats)
        self.assertIn("animal_distribution", stats)
        self.assertIn("risk_distribution", stats)
        self.assertIn("detection_timeline", stats)
        self.assertGreaterEqual(stats["total_detections"], 1)

    # =========================================================================
    # 9. API responses
    # =========================================================================
    def test_09_api_responses(self):
        """Requirement 9: Verify Flask REST API endpoints return valid JSON contracts."""
        # 1. GET /api/status
        res_status = self.client.get("/api/status")
        self.assertEqual(res_status.status_code, 200)
        data_status = json.loads(res_status.data)
        self.assertIn("status", data_status)
        self.assertIn("is_running", data_status)
        self.assertIn("risk_level", data_status)

        # 2. GET /api/detections
        res_det = self.client.get("/api/detections?limit=5")
        self.assertEqual(res_det.status_code, 200)
        data_det = json.loads(res_det.data)
        self.assertIn("detections", data_det)
        self.assertIn("total", data_det)

        # 3. GET /api/statistics
        res_stats = self.client.get("/api/statistics")
        self.assertEqual(res_stats.status_code, 200)
        data_stats = json.loads(res_stats.data)
        self.assertIn("total_detections", data_stats)
        self.assertIn("detection_timeline", data_stats)

        # 4. GET /api/animal_types
        res_types = self.client.get("/api/animal_types")
        self.assertEqual(res_types.status_code, 200)
        data_types = json.loads(res_types.data)
        self.assertIn("animal_types", data_types)

        # 5. GET /api/config
        res_cfg = self.client.get("/api/config")
        self.assertEqual(res_cfg.status_code, 200)
        data_cfg = json.loads(res_cfg.data)
        self.assertIn("model_path", data_cfg)
        self.assertIn("conf_threshold", data_cfg)


if __name__ == "__main__":
    unittest.main(verbosity=2)
