"""
Unit tests: Road Danger Zone evaluation and states
"""

import os
import sys
import unittest
import numpy as np

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import (
    ZONE_STATUS_SAFE,
    ZONE_STATUS_NEAR,
    ZONE_STATUS_ON_ROAD,
)
from backend.road_zone import RoadDangerZone


class TestRoadDangerZone(unittest.TestCase):
    def setUp(self):
        self.road_zone = RoadDangerZone(buffer_pixels=50)
        self.frame_w = 960
        self.frame_h = 720

    def test_pixel_polygon_conversion(self):
        poly = self.road_zone.get_pixel_polygon(self.frame_w, self.frame_h)
        self.assertEqual(len(poly), 4)
        # Verify vertices are within frame boundaries
        for pt in poly:
            self.assertGreaterEqual(pt[0], 0)
            self.assertLessEqual(pt[0], self.frame_w)
            self.assertGreaterEqual(pt[1], 0)
            self.assertLessEqual(pt[1], self.frame_h)

    def test_point_on_road(self):
        # A point in the lower-middle of the frame should be ON ROAD
        center_road_point = (480, 550)
        status, dist = self.road_zone.evaluate_position(
            center_road_point, self.frame_w, self.frame_h
        )
        self.assertEqual(status, ZONE_STATUS_ON_ROAD)
        self.assertGreaterEqual(dist, 0)

    def test_point_near_road(self):
        # Find a point just outside the polygon boundary within the 50px buffer
        poly = self.road_zone.get_pixel_polygon(self.frame_w, self.frame_h)
        left_edge_x = poly[0][0]  # Bottom-left X
        near_point = (max(0, left_edge_x - 25), 680)
        status, dist = self.road_zone.evaluate_position(
            near_point, self.frame_w, self.frame_h
        )
        self.assertIn(status, [ZONE_STATUS_NEAR, ZONE_STATUS_ON_ROAD])

    def test_point_safe(self):
        # Top-left sky/trees corner should be completely SAFE
        safe_point = (50, 50)
        status, dist = self.road_zone.evaluate_position(
            safe_point, self.frame_w, self.frame_h
        )
        self.assertEqual(status, ZONE_STATUS_SAFE)
        self.assertLess(dist, 0)

    def test_draw_zone_overlay(self):
        frame = np.zeros((self.frame_h, self.frame_w, 3), dtype=np.uint8)
        rendered = self.road_zone.draw_zone(frame, any_animal_on_road=False)
        self.assertEqual(rendered.shape, (self.frame_h, self.frame_w, 3))


if __name__ == "__main__":
    unittest.main()
