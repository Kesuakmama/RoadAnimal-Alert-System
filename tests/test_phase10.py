"""
tests/test_dashboard.py
─────────────────────────────────────────────────────────────────────────────
Web Dashboard Tests
Tests that the Flask app correctly serves the frontend HTML and that all
API endpoints used by the dashboard return the right structure.

Run with:
    python -m pytest tests/ -v
─────────────────────────────────────────────────────────────────────────────
"""
import sys, os, unittest, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# We import the Flask app and use its built-in test client (no live server).
from backend.app import app


class TestDashboardEndpoints(unittest.TestCase):
    """Tests for the web dashboard-facing endpoints."""

    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    # ── Test 1: Root path serves dashboard HTML ─────────────────────────
    def test_root_serves_html(self):
        """GET / must return the index.html with 'RoadAnimal Alert' in body."""
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        body = res.data.decode()
        self.assertIn("RoadAnimal Alert", body,
                      "Dashboard title not found in index.html")
        # Must include navigation tabs
        self.assertIn("Live Monitor", body)
        self.assertIn("Detection History", body)
        self.assertIn("Analytics", body)

    # ── Test 2: /api/detections returns 'total' for pagination ──────────
    def test_detections_has_total_field(self):
        """GET /api/detections must return a 'total' count for pagination."""
        res  = self.client.get("/api/detections?limit=5&offset=0")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("total", data,
                      "'total' field missing from /api/detections response")
        self.assertIn("detections", data)
        self.assertIn("limit", data)
        self.assertIn("offset", data)
        # total must be a non-negative integer
        self.assertGreaterEqual(data["total"], 0)

    # ── Test 3: Pagination limit is respected ────────────────────────────
    def test_detections_pagination_limit(self):
        """GET /api/detections?limit=3 must return at most 3 records."""
        res  = self.client.get("/api/detections?limit=3")
        data = json.loads(res.data)
        self.assertLessEqual(len(data["detections"]), 3)

    # ── Test 4: /api/statistics returns all required keys ────────────────
    def test_statistics_response_shape(self):
        """GET /api/statistics must return all keys needed by the Analytics page."""
        res  = self.client.get("/api/statistics")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        required_keys = [
            "total_detections",
            "animal_distribution",
            "risk_distribution",
            "zone_distribution",
            "most_frequently_detected_animal",
            "evidence_count",
        ]
        for key in required_keys:
            self.assertIn(key, data,
                          f"Missing key '{key}' in /api/statistics response")

    # ── Test 5: /api/status returns is_running and other monitor fields ──
    def test_status_has_monitor_fields(self):
        """GET /api/status must include fields used by the Live Monitor sidebar."""
        res  = self.client.get("/api/status")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        for key in ["is_running", "current_animals", "risk_level", "fps", "total_alerts"]:
            self.assertIn(key, data,
                          f"Missing key '{key}' in /api/status response")

    # ── Test 6: Filtering by risk works ─────────────────────────────────
    def test_detections_risk_filter(self):
        """GET /api/detections?risk=HIGH should return only HIGH-risk records."""
        res  = self.client.get("/api/detections?risk=HIGH&limit=50")
        data = json.loads(res.data)
        for record in data["detections"]:
            self.assertEqual(record["risk_level"], "HIGH",
                             "Non-HIGH record returned when filtering by HIGH")

    # ── Test 7: Static frontend files are accessible ─────────────────────
    def test_css_file_served(self):
        """GET /style.css must return the stylesheet (200, text/css)."""
        res = self.client.get("/style.css")
        self.assertEqual(res.status_code, 200)
        ct = res.content_type
        self.assertIn("css", ct,
                      f"Expected CSS content-type, got: {ct}")

    def test_js_file_served(self):
        """GET /script.js must return the JavaScript file."""
        res = self.client.get("/script.js")
        self.assertEqual(res.status_code, 200)
        ct = res.content_type
        self.assertIn("javascript", ct,
                      f"Expected JS content-type, got: {ct}")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("  Web Dashboard Tests")
    print("="*60 + "\n")
    unittest.main(verbosity=2)
