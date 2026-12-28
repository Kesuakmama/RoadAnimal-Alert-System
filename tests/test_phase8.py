"""
Unit tests: SQLite Database Storage and Statistics
"""

import os
import sys
import unittest

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import DatabaseManager


class TestDatabaseManager(unittest.TestCase):
    def setUp(self):
        self.test_db_path = os.path.join(os.path.dirname(__file__), "test_road_animal.db")
        self.db = DatabaseManager(db_path=self.test_db_path)
        self.db.clear_all()

    def tearDown(self):
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except OSError:
                pass

    def test_insert_and_retrieve_detection(self):
        row_id = self.db.insert_detection(
            animal_type="COW",
            animal_id=1,
            confidence=0.88,
            zone="ON ROAD",
            risk_level="HIGH",
            risk_reason="COW entered road zone",
            timestamp="2026-10-02 10:00:00",
            image_path="evidence/animal_20261002_100000.jpg",
        )
        self.assertIsInstance(row_id, int)
        self.assertGreater(row_id, 0)

        # Retrieve records
        records = self.db.get_detections()
        self.assertEqual(len(records), 1)
        r = records[0]
        self.assertEqual(r["id"], row_id)
        self.assertEqual(r["animal_type"], "COW")
        self.assertEqual(r["animal_id"], 1)
        self.assertAlmostEqual(r["confidence"], 0.88, places=2)
        self.assertEqual(r["zone"], "ON ROAD")
        self.assertEqual(r["risk_level"], "HIGH")
        self.assertEqual(r["risk_reason"], "COW entered road zone")
        self.assertEqual(r["timestamp"], "2026-10-02 10:00:00")
        self.assertEqual(r["image_path"], "evidence/animal_20261002_100000.jpg")

    def test_recent_detections_ordering(self):
        # Insert 3 records
        self.db.insert_detection("COW", 1, 0.70, "ON ROAD", "HIGH", timestamp="2026-10-02 10:01:00")
        self.db.insert_detection("DOG", 2, 0.85, "NEAR ROAD", "MEDIUM", timestamp="2026-10-02 10:02:00")
        self.db.insert_detection("SHEEP", 3, 0.90, "SAFE", "LOW", timestamp="2026-10-02 10:03:00")

        recent = self.db.get_recent_detections(limit=2)
        self.assertEqual(len(recent), 2)
        # Most recent should be SHEEP then DOG
        self.assertEqual(recent[0]["animal_type"], "SHEEP")
        self.assertEqual(recent[1]["animal_type"], "DOG")

    def test_statistics_calculation(self):
        # Insert test data: 2 COWs (HIGH), 1 DOG (MEDIUM)
        self.db.insert_detection("COW", 1, 0.75, "ON ROAD", "HIGH", image_path="img1.jpg")
        self.db.insert_detection("COW", 1, 0.85, "ON ROAD", "HIGH")
        self.db.insert_detection("DOG", 2, 0.65, "NEAR ROAD", "MEDIUM", image_path="img2.jpg")

        stats = self.db.get_statistics()
        self.assertEqual(stats["total_detections"], 3)
        self.assertEqual(stats["animal_distribution"]["COW"], 2)
        self.assertEqual(stats["animal_distribution"]["DOG"], 1)
        self.assertEqual(stats["risk_distribution"]["HIGH"], 2)
        self.assertEqual(stats["risk_distribution"]["MEDIUM"], 1)
        self.assertEqual(stats["zone_distribution"]["ON ROAD"], 2)
        self.assertEqual(stats["zone_distribution"]["NEAR ROAD"], 1)
        self.assertEqual(stats["most_frequently_detected_animal"], "COW")
        self.assertEqual(stats["evidence_count"], 2)
        self.assertEqual(stats["latest_detection"]["animal_type"], "DOG")

    def test_filtering(self):
        self.db.insert_detection("COW", 1, 0.80, "ON ROAD", "HIGH")
        self.db.insert_detection("HORSE", 2, 0.90, "SAFE", "LOW")

        cow_only = self.db.get_detections(animal_filter="COW")
        self.assertEqual(len(cow_only), 1)
        self.assertEqual(cow_only[0]["animal_type"], "COW")

        high_only = self.db.get_detections(risk_filter="HIGH")
        self.assertEqual(len(high_only), 1)
        self.assertEqual(high_only[0]["risk_level"], "HIGH")


if __name__ == "__main__":
    unittest.main()
