import os
import sys
import unittest
import numpy as np

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import (
    DEFAULT_MODEL_PATH,
    TARGET_ANIMAL_CLASSES,
    TARGET_ANIMAL_SET,
)
from backend.detector import AnimalDetector


class TestAnimalFiltering(unittest.TestCase):
    def setUp(self):
        self.detector = AnimalDetector(
            model_path=DEFAULT_MODEL_PATH,
            conf_threshold=0.25,
            target_classes=TARGET_ANIMAL_CLASSES,
        )

    def test_model_loaded(self):
        self.assertIsNotNone(self.detector.model)
        self.assertGreater(len(self.detector.available_classes), 0)

    def test_target_classes_configured(self):
        self.assertIn("cow", TARGET_ANIMAL_SET)
        self.assertIn("dog", TARGET_ANIMAL_SET)
        self.assertIn("sheep", TARGET_ANIMAL_SET)
        self.assertIn("horse", TARGET_ANIMAL_SET)
        # Vehicles and humans should NOT be in the animal filter
        self.assertNotIn("car", TARGET_ANIMAL_SET)
        self.assertNotIn("person", TARGET_ANIMAL_SET)
        self.assertNotIn("truck", TARGET_ANIMAL_SET)
        self.assertNotIn("bus", TARGET_ANIMAL_SET)

    def test_blank_frame_no_false_positives(self):
        blank_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        detections = self.detector.detect(blank_frame)
        self.assertEqual(len(detections), 0)

    def test_filtering_mechanism(self):
        # Even if a custom target class list is provided, only those classes should be returned
        custom_detector = AnimalDetector(
            model_path=DEFAULT_MODEL_PATH,
            conf_threshold=0.25,
            target_classes=["dog"],
        )
        self.assertEqual(custom_detector.target_classes, {"dog"})


if __name__ == "__main__":
    unittest.main()
