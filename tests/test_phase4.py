"""
Unit tests: Risk Calculation Engine
"""

import os
import sys
import unittest

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import (
    ZONE_STATUS_SAFE,
    ZONE_STATUS_NEAR,
    ZONE_STATUS_ON_ROAD,
    RISK_LEVEL_LOW,
    RISK_LEVEL_MEDIUM,
    RISK_LEVEL_HIGH,
)
from backend.risk_engine import RiskEngine


class TestRiskEngine(unittest.TestCase):
    def setUp(self):
        self.engine = RiskEngine()

    def test_individual_on_road_high_risk(self):
        detection = {"class_name": "COW", "zone_status": ZONE_STATUS_ON_ROAD}
        res = self.engine.evaluate_detection(detection)
        self.assertEqual(res["risk_level"], RISK_LEVEL_HIGH)
        self.assertIn("entered road zone", res["risk_reason"])

    def test_individual_near_road_medium_risk(self):
        detection = {"class_name": "DOG", "zone_status": ZONE_STATUS_NEAR}
        res = self.engine.evaluate_detection(detection)
        self.assertEqual(res["risk_level"], RISK_LEVEL_MEDIUM)
        self.assertIn("approaching road boundary", res["risk_reason"])

    def test_individual_safe_low_risk(self):
        detection = {"class_name": "SHEEP", "zone_status": ZONE_STATUS_SAFE}
        res = self.engine.evaluate_detection(detection)
        self.assertEqual(res["risk_level"], RISK_LEVEL_LOW)
        self.assertIn("outside road zone", res["risk_reason"])

    def test_scene_multiple_animals_high_risk(self):
        detections = [
            {"class_name": "COW", "zone_status": ZONE_STATUS_ON_ROAD},
            {"class_name": "HORSE", "zone_status": ZONE_STATUS_ON_ROAD},
            {"class_name": "DOG", "zone_status": ZONE_STATUS_NEAR},
        ]
        scene = self.engine.evaluate_scene(detections)
        self.assertEqual(scene["risk_level"], RISK_LEVEL_HIGH)
        self.assertIn("Multiple animals (2) inside road zone", scene["risk_reason"])
        self.assertEqual(scene["on_road_count"], 2)

    def test_scene_empty_low_risk(self):
        scene = self.engine.evaluate_scene([])
        self.assertEqual(scene["risk_level"], RISK_LEVEL_LOW)
        self.assertEqual(scene["risk_reason"], "No animals detected")
        self.assertEqual(scene["total_animals"], 0)


if __name__ == "__main__":
    unittest.main()
