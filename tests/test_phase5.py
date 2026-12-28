"""
Unit tests: Animal Tracking and Persistent Identity
"""

import os
import sys
import unittest

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.tracker import AnimalTracker


class TestAnimalTracker(unittest.TestCase):
    def setUp(self):
        self.tracker = AnimalTracker()

    def test_single_animal_persistence(self):
        # Frame 1: Detection of COW #1
        f1_detections = [
            {"track_id": 1, "class_name": "COW", "confidence": 0.85, "risk_level": "LOW"}
        ]
        dets, current, unique = self.tracker.update(f1_detections, frame_idx=1)
        self.assertEqual(current, 1)
        self.assertEqual(unique, 1)
        self.assertEqual(dets[0]["display_title"], "COW #1")

        # Frame 2: Same animal COW #1 with higher confidence and HIGH risk
        f2_detections = [
            {"track_id": 1, "class_name": "COW", "confidence": 0.94, "risk_level": "HIGH"}
        ]
        dets, current, unique = self.tracker.update(f2_detections, frame_idx=2)
        # Should NOT increment unique animals (avoids re-counting)
        self.assertEqual(current, 1)
        self.assertEqual(unique, 1)
        self.assertEqual(dets[0]["display_title"], "COW #1")

        # Verify summary stats
        summary = self.tracker.get_summary()
        animal_meta = summary["animals"][0]
        self.assertEqual(animal_meta["frames_seen"], 2)
        self.assertEqual(animal_meta["max_confidence"], 0.94)
        self.assertEqual(animal_meta["highest_risk"], "HIGH")

    def test_second_animal_addition(self):
        # Frame 1: Animal 1
        self.tracker.update([{"track_id": 1, "class_name": "COW", "confidence": 0.80}], frame_idx=1)
        # Frame 2: Animal 1 and Animal 2
        f2 = [
            {"track_id": 1, "class_name": "COW", "confidence": 0.82},
            {"track_id": 2, "class_name": "DOG", "confidence": 0.88},
        ]
        dets, current, unique = self.tracker.update(f2, frame_idx=2)
        self.assertEqual(current, 2)
        self.assertEqual(unique, 2)
        titles = [d["display_title"] for d in dets]
        self.assertIn("COW #1", titles)
        self.assertIn("DOG #2", titles)

    def test_reset(self):
        self.tracker.update([{"track_id": 1, "class_name": "COW", "confidence": 0.80}], frame_idx=1)
        self.assertEqual(len(self.tracker.cumulative_tracks), 1)
        self.tracker.reset()
        self.assertEqual(len(self.tracker.cumulative_tracks), 0)
        self.assertEqual(len(self.tracker.active_tracks), 0)


if __name__ == "__main__":
    unittest.main()
