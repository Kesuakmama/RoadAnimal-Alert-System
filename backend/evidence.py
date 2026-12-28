"""
RoadAnimal Alert - Evidence Capture Module
------------------------------------------
Automatically captures and archives high-risk animal road incidents.
Saves high-resolution image snapshots to evidence/ and stores metadata:
- animal type
- confidence
- risk level
- timestamp
- image path

Implements cooldown / track-ID de-duplication to prevent flooding the disk.
"""

import os
import time
from datetime import datetime
import cv2

from backend.config import (
    BASE_DIR,
    EVIDENCE_DIR,
    EVIDENCE_CAPTURE_COOLDOWN_SECONDS,
    RISK_LEVEL_HIGH,
)


class EvidenceCapture:
    """
    Captures snapshot evidence of high-risk roadway events with anti-spam cooldown.
    """

    def __init__(
        self,
        evidence_dir=EVIDENCE_DIR,
        cooldown_seconds=EVIDENCE_CAPTURE_COOLDOWN_SECONDS,
    ):
        self.evidence_dir = evidence_dir
        self.cooldown_seconds = float(cooldown_seconds)
        os.makedirs(self.evidence_dir, exist_ok=True)

        self.last_capture_by_track = {}  # {track_id: timestamp}
        self.records = []                # List of saved event metadata
        self._capture_counter = 0

    def capture_if_eligible(self, frame, detection, frame_idx=0, current_time=None):
        """
        Capture the current frame if the detection is HIGH risk and not within cooldown.

        Args:
            frame: OpenCV BGR frame image
            detection (dict): Detection metadata dict with 'risk_level', 'class_name', etc.
            frame_idx (int): Current video frame number
            current_time (float): Optional simulated or real epoch timestamp

        Returns:
            dict or None: Evidence metadata record if captured, None if skipped/in cooldown.
        """
        if current_time is None:
            current_time = time.time()

        risk = detection.get("risk_level")
        if risk != RISK_LEVEL_HIGH:
            return None

        track_id = detection.get("track_id", 1)
        last_time = self.last_capture_by_track.get(track_id, -999.0)
        elapsed = current_time - last_time

        # Enforce cooldown per animal ID to prevent duplicate image saves
        if elapsed < self.cooldown_seconds:
            return None

        # Build standardized filename: evidence/animal_YYYYMMDD_HHMMSS.jpg
        dt = datetime.now()
        timestamp_slug = dt.strftime("%Y%m%d_%H%M%S")
        self._capture_counter += 1
        
        # Suffix if multiple captures occur within the same calendar second
        filename = f"animal_{timestamp_slug}.jpg"
        filepath = os.path.join(self.evidence_dir, filename)
        if os.path.exists(filepath):
            filename = f"animal_{timestamp_slug}_{self._capture_counter}.jpg"
            filepath = os.path.join(self.evidence_dir, filename)

        # Save snapshot to disk
        success = cv2.imwrite(filepath, frame)
        if not success:
            return None

        # Update last capture timestamp for this animal identity
        self.last_capture_by_track[track_id] = current_time

        # Relative path for portable storage (compatible with SQLite & Flask)
        relative_path = os.path.relpath(filepath, BASE_DIR).replace("\\", "/")

        record = {
            "animal_type": detection.get("class_name", "COW"),
            "animal_id": track_id,
            "confidence": float(detection.get("confidence", 0.0)),
            "zone": detection.get("zone_status", "ON ROAD"),
            "risk_level": RISK_LEVEL_HIGH,
            "risk_reason": detection.get("risk_reason", "Animal entered road zone"),
            "timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "image_path": relative_path,
            "absolute_path": filepath,
            "frame_idx": frame_idx,
        }
        self.records.append(record)

        return record

    def get_records(self):
        """
        Return all evidence records collected during this session.
        """
        return list(self.records)

    def reset(self):
        """
        Reset evidence tracking state.
        """
        self.last_capture_by_track.clear()
        self.records.clear()
        self._capture_counter = 0
