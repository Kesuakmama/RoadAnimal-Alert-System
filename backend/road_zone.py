"""
RoadAnimal Alert - Road Danger Zone Module
------------------------------------------
Implements the configurable virtual road danger zone.
Evaluates animal bounding box centers relative to the road boundary.

States:
- SAFE: Animal is outside the road danger zone and beyond the buffer margin.
- NEAR ROAD: Animal is within the near-road warning buffer.
- ON ROAD: Animal center point is inside the virtual road danger zone.

Disclaimer:
This prototype operates on 2D camera image coordinates.
It is an assistive representation and does not model complex 3D real-world geometry.
"""

import cv2
import numpy as np

from backend.config import (
    ROAD_ZONE_POLYGON_NORMALIZED,
    NEAR_ROAD_BUFFER_PIXELS,
    ZONE_STATUS_SAFE,
    ZONE_STATUS_NEAR,
    ZONE_STATUS_ON_ROAD,
    STATUS_COLORS,
)


class RoadDangerZone:
    """
    Manages the virtual road danger zone polygon and computes animal proximity states.
    """

    def __init__(
        self,
        polygon_normalized=ROAD_ZONE_POLYGON_NORMALIZED,
        buffer_pixels=NEAR_ROAD_BUFFER_PIXELS,
    ):
        self.polygon_normalized = polygon_normalized
        self.buffer_pixels = buffer_pixels
        self._cached_dims = None
        self._pixel_polygon = None

    def get_pixel_polygon(self, frame_width, frame_height):
        """
        Convert normalized [0.0 - 1.0] polygon vertices to frame pixel coordinates.
        """
        if self._cached_dims == (frame_width, frame_height) and self._pixel_polygon is not None:
            return self._pixel_polygon

        points = []
        for nx, ny in self.polygon_normalized:
            px = int(nx * frame_width)
            py = int(ny * frame_height)
            points.append([px, py])

        self._pixel_polygon = np.array(points, dtype=np.int32)
        self._cached_dims = (frame_width, frame_height)
        return self._pixel_polygon

    def evaluate_position(self, center_point, frame_width, frame_height):
        """
        Determine whether center_point (cx, cy) is SAFE, NEAR ROAD, or ON ROAD.

        Returns:
            tuple: (status_string, distance_to_boundary)
        """
        poly = self.get_pixel_polygon(frame_width, frame_height)
        cx, cy = float(center_point[0]), float(center_point[1])

        # cv2.pointPolygonTest:
        # > 0 => inside polygon
        # == 0 => on edge
        # < 0 => outside polygon (value is negative distance to closest edge)
        dist = cv2.pointPolygonTest(poly, (cx, cy), measureDist=True)

        if dist >= 0:
            return ZONE_STATUS_ON_ROAD, dist
        elif abs(dist) <= self.buffer_pixels:
            return ZONE_STATUS_NEAR, dist
        else:
            return ZONE_STATUS_SAFE, dist

    def draw_zone(self, frame, any_animal_on_road=False):
        """
        Draw virtual road danger zone overlay and boundary lines onto the frame.
        """
        h, w = frame.shape[:2]
        poly = self.get_pixel_polygon(w, h)

        # Highlight color: red tint if animal on road, otherwise amber/blue subtle tint
        overlay = frame.copy()
        fill_color = (0, 0, 180) if any_animal_on_road else (0, 160, 200)
        cv2.fillPoly(overlay, [poly], fill_color)

        # Apply subtle transparency
        alpha = 0.20 if not any_animal_on_road else 0.35
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)

        # Draw solid zone boundary lines
        border_color = (0, 0, 255) if any_animal_on_road else (0, 215, 255)
        cv2.polylines(frame, [poly], isClosed=True, color=border_color, thickness=2)

        # Draw dashed or text marker for the Danger Zone
        # Find midpoint of top edge for banner
        top_left = poly[1]
        top_right = poly[2]
        mid_x = int((top_left[0] + top_right[0]) / 2)
        mid_y = int((top_left[1] + top_right[1]) / 2) - 10

        label = "ROAD DANGER ZONE"
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = 0.60
        thick = 2
        (tw, th), _ = cv2.getTextSize(label, font, scale, thick)

        # Text banner background
        bx1 = mid_x - tw // 2 - 8
        by1 = mid_y - th - 6
        bx2 = mid_x + tw // 2 + 8
        by2 = mid_y + 4

        cv2.rectangle(frame, (bx1, by1), (bx2, by2), (20, 20, 20), -1)
        cv2.rectangle(frame, (bx1, by1), (bx2, by2), border_color, 1)
        cv2.putText(frame, label, (bx1 + 8, by2 - 6), font, scale, (255, 255, 255), thick, cv2.LINE_AA)

        return frame
