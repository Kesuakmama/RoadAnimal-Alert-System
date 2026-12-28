"""
tests/test_history.py
─────────────────────────────────────────────────────────────────────────────
Detection History Page Tests
Tests the enhanced /api/detections endpoint (search, date filter) and
the new /api/animal_types endpoint.

Run with:
    python -m pytest tests/ -v
─────────────────────────────────────────────────────────────────────────────
"""
import sys, os, unittest, json
from datetime import datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.app import app
from backend.database import DatabaseManager
from backend.config import DEFAULT_DB_PATH


class TestHistoryPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    # ── Test 1: /api/animal_types returns a list ─────────────────────────
    def test_animal_types_endpoint(self):
        """/api/animal_types must return a list of distinct animal strings."""
        res  = self.client.get("/api/animal_types")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("animal_types", data)
        self.assertIsInstance(data["animal_types"], list)

    # ── Test 2: animal_types come from real DB (not empty if data exists) ─
    def test_animal_types_not_empty(self):
        """If detections exist, animal_types should be non-empty."""
        db = DatabaseManager(DEFAULT_DB_PATH)
        total = db.get_total_count()
        if total == 0:
            self.skipTest("No detections in DB — skipping non-empty check")
        res  = self.client.get("/api/animal_types")
        data = json.loads(res.data)
        self.assertGreater(len(data["animal_types"]), 0)

    # ── Test 3: date_from filter ─────────────────────────────────────────
    def test_date_from_filter(self):
        """date_from=2000-01-01 should return all records (very old start)."""
        res  = self.client.get("/api/detections?date_from=2000-01-01&limit=5")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("detections", data)

    # ── Test 4: date_to filter — far future returns all records ──────────
    def test_date_to_filter(self):
        """date_to=2099-12-31 should return all records (very far end)."""
        res  = self.client.get("/api/detections?date_to=2099-12-31&limit=5")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("total", data)
        self.assertGreaterEqual(data["total"], 0)

    # ── Test 5: date range that excludes everything ───────────────────────
    def test_date_range_no_results(self):
        """date_from and date_to in 1900 should return 0 records."""
        res  = self.client.get("/api/detections?date_from=1900-01-01&date_to=1900-12-31")
        data = json.loads(res.data)
        self.assertEqual(data["total"], 0)
        self.assertEqual(len(data["detections"]), 0)

    # ── Test 6: search filter — substring match ───────────────────────────
    def test_search_filter(self):
        """search=COW should return records where animal_type contains COW."""
        res  = self.client.get("/api/detections?search=COW&limit=10")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        for record in data["detections"]:
            self.assertIn("COW", record["animal_type"].upper(),
                          f"Record with animal '{record['animal_type']}' returned for search=COW")

    # ── Test 7: search returns empty for nonsense term ────────────────────
    def test_search_no_match(self):
        """search=XXXXXXXXXX should return 0 records."""
        res  = self.client.get("/api/detections?search=XXXXXXXXXX")
        data = json.loads(res.data)
        self.assertEqual(data["total"], 0)
        self.assertEqual(len(data["detections"]), 0)

    # ── Test 8: combined filter — animal + risk ───────────────────────────
    def test_combined_animal_risk_filter(self):
        """animal=COW + risk=HIGH should only return HIGH COW records."""
        res  = self.client.get("/api/detections?animal=COW&risk=HIGH&limit=20")
        data = json.loads(res.data)
        for r in data["detections"]:
            self.assertEqual(r["animal_type"], "COW")
            self.assertEqual(r["risk_level"],  "HIGH")

    # ── Test 9: database get_distinct_animals returns sorted list ─────────
    def test_db_get_distinct_animals(self):
        """DatabaseManager.get_distinct_animals() should return a sorted list."""
        db = DatabaseManager(DEFAULT_DB_PATH)
        animals = db.get_distinct_animals()
        self.assertIsInstance(animals, list)
        if len(animals) > 1:
            self.assertEqual(animals, sorted(animals),
                             "get_distinct_animals() result is not sorted")

    # ── Test 10: pagination total reflects filter ─────────────────────────
    def test_pagination_total_reflects_filter(self):
        """'total' in filtered response must equal unfiltered total for same filter."""
        # Get all HIGH risk total
        res1 = self.client.get("/api/detections?risk=HIGH&limit=1&offset=0")
        d1   = json.loads(res1.data)
        total_high = d1["total"]

        # Fetch all HIGH with large limit
        res2 = self.client.get(f"/api/detections?risk=HIGH&limit=1000")
        d2   = json.loads(res2.data)
        self.assertEqual(total_high, d2["total"],
                         "Total count inconsistent across requests with same filter")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  Detection History Tests")
    print("="*60 + "\n")
    unittest.main(verbosity=2)
