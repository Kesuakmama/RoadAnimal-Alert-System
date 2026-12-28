"""
RoadAnimal Alert - Animal Tracking Module
-----------------------------------------
Maintains persistent IDs for detected animals across consecutive video frames
using ByteTrack to prevent re-counting the same animal repeatedly.

Tracks:
- Current animals: Animals currently visible in the active frame
- Tracked animals: Cumulative registry of unique individual animals observed
"""

from backend.config import TRACKER_TYPE


class AnimalTracker:
    """
    Manages multi-object animal tracking and maintains persistent animal identities.
    """

    def __init__(self, tracker_type=TRACKER_TYPE):
        self.tracker_type = tracker_type
        self.active_tracks = {}       # {track_id: detection_dict} for current frame
        self.cumulative_tracks = {}   # {track_id: track_summary_dict} across whole session
        self._next_fallback_id = 1

    def update(self, detections, frame_idx=0):
        """
        Update tracking registry with detections from the current frame.

        Args:
            detections (list): List of detection dicts (may already have 'track_id' from YOLO track)
            frame_idx (int): Current frame number

        Returns:
            tuple: (updated_detections, current_animals_count, total_unique_animals_count)
        """
        current_active = {}

        for det in detections:
            # Retrieve or generate consistent track_id
            track_id = det.get("track_id")
            if track_id is None:
                track_id = self._next_fallback_id
                self._next_fallback_id += 1
                det["track_id"] = track_id

            animal_name = det.get("class_name", "ANIMAL")
            conf = det.get("confidence", 0.0)
            risk = det.get("risk_level", "LOW")

            # Format standardized display label with ID (e.g. "COW #1")
            det["display_title"] = f"{animal_name} #{track_id}"

            # Update active set for current frame
            current_active[track_id] = det

            # Update cumulative registry of unique animals
            if track_id not in self.cumulative_tracks:
                self.cumulative_tracks[track_id] = {
                    "track_id": track_id,
                    "class_name": animal_name,
                    "first_frame": frame_idx,
                    "last_frame": frame_idx,
                    "max_confidence": conf,
                    "highest_risk": risk,
                    "frames_seen": 1,
                }
            else:
                track_meta = self.cumulative_tracks[track_id]
                track_meta["last_frame"] = frame_idx
                track_meta["frames_seen"] += 1
                if conf > track_meta["max_confidence"]:
                    track_meta["max_confidence"] = conf
                if risk == "HIGH":
                    track_meta["highest_risk"] = "HIGH"
                elif risk == "MEDIUM" and track_meta["highest_risk"] != "HIGH":
                    track_meta["highest_risk"] = "MEDIUM"

        self.active_tracks = current_active
        current_count = len(self.active_tracks)
        cumulative_count = len(self.cumulative_tracks)

        return detections, current_count, cumulative_count

    def get_summary(self):
        """
        Return summary statistics of tracked animals.
        """
        return {
            "current_animals": len(self.active_tracks),
            "total_tracked_animals": len(self.cumulative_tracks),
            "animals": list(self.cumulative_tracks.values()),
        }

    def reset(self):
        """
        Reset tracker state between video streams or sessions.
        """
        self.active_tracks.clear()
        self.cumulative_tracks.clear()
        self._next_fallback_id = 1
