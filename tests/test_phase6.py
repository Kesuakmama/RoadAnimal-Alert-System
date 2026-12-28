"""
Unit tests: Alert System and Cooldown Mechanism
"""

import os
import sys
import unittest

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.alerts import AlertSystem


class TestAlertSystem(unittest.TestCase):
    def setUp(self):
        # Disable voice during automated unit tests to avoid hardware audio calls
        self.alert_system = AlertSystem(cooldown_seconds=5.0, visual_duration=2.0, enable_voice=False)

    def test_low_and_medium_risk_do_not_trigger(self):
        scene_low = {"risk_level": "LOW", "risk_reason": "No animals"}
        res = self.alert_system.check_and_trigger(scene_low, [], frame_idx=1, current_time=100.0)
        self.assertIsNone(res)

        scene_med = {"risk_level": "MEDIUM", "risk_reason": "Animal near road"}
        res2 = self.alert_system.check_and_trigger(scene_med, [], frame_idx=2, current_time=101.0)
        self.assertIsNone(res2)

    def test_high_risk_triggers_alert(self):
        scene_high = {"risk_level": "HIGH", "risk_reason": "COW entered road zone"}
        dets = [{"class_name": "COW", "risk_level": "HIGH"}]
        res = self.alert_system.check_and_trigger(scene_high, dets, frame_idx=10, current_time=100.0)

        self.assertIsNotNone(res)
        self.assertTrue(res["triggered"])
        self.assertFalse(res["in_cooldown"])
        self.assertEqual(res["animal"], "COW")
        self.assertEqual(self.alert_system.total_alerts_triggered, 1)

    def test_cooldown_enforcement(self):
        scene_high = {"risk_level": "HIGH", "risk_reason": "COW entered road zone"}
        dets = [{"class_name": "COW", "risk_level": "HIGH"}]

        # 1. Trigger initial alert at t=100.0
        r1 = self.alert_system.check_and_trigger(scene_high, dets, frame_idx=1, current_time=100.0)
        self.assertTrue(r1["triggered"])

        # 2. Immediate next frame at t=101.0 (1 second later, within 5s cooldown)
        r2 = self.alert_system.check_and_trigger(scene_high, dets, frame_idx=2, current_time=101.0)
        self.assertFalse(r2["triggered"])
        self.assertTrue(r2["in_cooldown"])
        self.assertAlmostEqual(r2["remaining_cooldown"], 4.0, places=1)
        # Total alerts triggered count must remain 1
        self.assertEqual(self.alert_system.total_alerts_triggered, 1)

        # 3. Frame at t=104.9 (still in cooldown)
        r3 = self.alert_system.check_and_trigger(scene_high, dets, frame_idx=5, current_time=104.9)
        self.assertFalse(r3["triggered"])

        # 4. Frame at t=105.1 (cooldown expired -> should trigger second alert!)
        r4 = self.alert_system.check_and_trigger(scene_high, dets, frame_idx=6, current_time=105.1)
        self.assertTrue(r4["triggered"])
        self.assertEqual(self.alert_system.total_alerts_triggered, 2)

    def test_visual_banner_duration(self):
        scene_high = {"risk_level": "HIGH", "risk_reason": "COW on road"}
        dets = [{"class_name": "COW", "risk_level": "HIGH"}]

        self.alert_system.check_and_trigger(scene_high, dets, frame_idx=1, current_time=200.0)
        # Active at t=201.0 (within visual duration 2.0s)
        self.assertTrue(self.alert_system.is_visual_active(current_time=201.0))
        # Inactive at t=203.0 (past 2.0s)
        self.assertFalse(self.alert_system.is_visual_active(current_time=203.0))


if __name__ == "__main__":
    unittest.main()
