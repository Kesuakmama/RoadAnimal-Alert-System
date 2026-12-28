"""
RoadAnimal Alert - Animal Detector Module
------------------------------------------
Modular YOLO animal detector with configurable class filtering and professional visualization.
Filters out non-animal objects (vehicles, humans, obstacles) to ensure driver alert relevance.
"""

import os
import cv2
from ultralytics import YOLO

from backend.config import (
    DEFAULT_MODEL_PATH,
    CONFIDENCE_THRESHOLD,
    TARGET_ANIMAL_SET,
    ANIMAL_BOX_COLOR,
)


class AnimalDetector:
    """
    YOLO-based detector filtered specifically for animals.
    """

    def __init__(
        self,
        model_path=DEFAULT_MODEL_PATH,
        conf_threshold=CONFIDENCE_THRESHOLD,
        target_classes=None,
    ):
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self.target_classes = (
            set(c.lower() for c in target_classes)
            if target_classes is not None
            else TARGET_ANIMAL_SET
        )

        # Validate and load model
        if not os.path.isfile(self.model_path):
            raise FileNotFoundError(
                f"[ERROR] Animal model not found at '{self.model_path}'.\n"
                f"Expected: models/animal_model.pt"
            )

        print(f"[*] AnimalDetector initializing model: {self.model_path}")
        self.model = YOLO(self.model_path)
        self.available_classes = self.model.names
        print(f"[+] Loaded model with {len(self.available_classes)} total classes.")
        
        # Verify which target animal classes this model currently recognizes
        recognized = [
            name for name in self.available_classes.values()
            if name.lower() in self.target_classes
        ]
        print(f"[+] Model active animal filter ({len(recognized)} classes): {', '.join(sorted(recognized))}")

    def detect(self, frame, track=True, tracker_type="bytetrack.yaml"):
        """
        Run inference/tracking on a single frame and return filtered animal detections.
        
        Args:
            frame: OpenCV BGR image
            track (bool): Whether to enable ByteTrack object tracking
            tracker_type (str): Tracker config file (default: bytetrack.yaml)

        Returns:
            list of dicts with 'class_name', 'confidence', 'box', 'center', and optional 'track_id'.
        """
        if track:
            results = self.model.track(
                frame,
                persist=True,
                tracker=tracker_type,
                conf=self.conf_threshold,
                verbose=False,
            )
        else:
            results = self.model(frame, conf=self.conf_threshold, verbose=False)

        first_res = results[0]
        animal_detections = []

        for box in first_res.boxes:
            cls_id = int(box.cls[0])
            raw_class_name = self.available_classes[cls_id]
            class_name_lower = raw_class_name.lower()
            conf = float(box.conf[0])

            # Filter: only process target animal classes
            if class_name_lower in self.target_classes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                cx = (x1 + x2) / 2.0
                cy = (y1 + y2) / 2.0

                det_dict = {
                    "class_name": raw_class_name.upper(),
                    "confidence": conf,
                    "box": [float(x1), float(y1), float(x2), float(y2)],
                    "center": (float(cx), float(cy)),
                }

                # Attach tracking ID if provided by YOLO tracker
                if hasattr(box, "id") and box.id is not None:
                    det_dict["track_id"] = int(box.id[0])

                animal_detections.append(det_dict)

        return animal_detections

    def draw_detections(self, frame, detections):
        """
        Draw bounding boxes, center points, and formatted badges:
            COW #1
            Confidence: 93%
            Risk: HIGH
            Reason: Inside road zone
        """
        from backend.config import RISK_COLORS, RISK_LEVEL_LOW, ZONE_STATUS_SAFE

        for det in detections:
            x1, y1, x2, y2 = map(int, det["box"])
            animal_name = det["class_name"]
            track_id = det.get("track_id")
            title = det.get("display_title", f"{animal_name} #{track_id}" if track_id else animal_name)
            
            conf_pct = int(det["confidence"] * 100)
            status = det.get("zone_status", ZONE_STATUS_SAFE)
            risk = det.get("risk_level", RISK_LEVEL_LOW)
            reason = det.get("risk_reason", f"{status}")
            box_color = RISK_COLORS.get(risk, (0, 215, 255))

            # Draw outer bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)

            # Draw animal center reference point
            cx, cy = map(int, det["center"])
            cv2.circle(frame, (cx, cy), 4, (0, 255, 255), -1)
            cv2.circle(frame, (cx, cy), 6, box_color, 1)

            # Formatted multi-line badge display
            line1 = f"{title}"
            line2 = f"Confidence: {conf_pct}%"
            line3 = f"Risk: {risk} ({status})"

            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.46
            thickness = 1
            line_spacing = 3

            # Measure text dimensions
            (w1, h1), _ = cv2.getTextSize(line1, font, font_scale, thickness)
            (w2, h2), _ = cv2.getTextSize(line2, font, font_scale, thickness)
            (w3, h3), _ = cv2.getTextSize(line3, font, font_scale, thickness)
            max_w = max(w1, w2, w3)
            total_h = h1 + h2 + h3 + (line_spacing * 2) + 10

            badge_y1 = max(0, y1 - total_h - 4)
            badge_y2 = y1
            badge_x2 = x1 + max_w + 14

            # Badge background
            cv2.rectangle(frame, (x1, badge_y1), (badge_x2, badge_y2), box_color, -1)

            # High-contrast text on badge background
            text_color = (0, 0, 0)
            y_cursor = badge_y1 + h1 + 4
            cv2.putText(frame, line1, (x1 + 6, y_cursor), font, font_scale, text_color, thickness, cv2.LINE_AA)
            y_cursor += h2 + line_spacing
            cv2.putText(frame, line2, (x1 + 6, y_cursor), font, font_scale, text_color, thickness, cv2.LINE_AA)
            y_cursor += h3 + line_spacing
            cv2.putText(frame, line3, (x1 + 6, y_cursor), font, font_scale, text_color, thickness, cv2.LINE_AA)

        return frame
