"""
RoadAnimal Alert - Global Configuration
---------------------------------------
Central configuration file for detector settings, paths, thresholds, and animal classes.
All values can be customized without modifying core algorithms.
"""

import os
from pathlib import Path

# Base project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Path Configurations
# ---------------------------------------------------------------------------
MODELS_DIR = os.path.join(BASE_DIR, "models")
VIDEOS_DIR = os.path.join(BASE_DIR, "videos")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
EVIDENCE_DIR = os.path.join(BASE_DIR, "evidence")
DATABASE_DIR = os.path.join(BASE_DIR, "database")

DEFAULT_MODEL_PATH = os.path.join(MODELS_DIR, "animal_model.pt")
DEFAULT_VIDEO_PATH = os.path.join(VIDEOS_DIR, "road.mp4")
DEFAULT_OUTPUT_PATH = os.path.join(OUTPUT_DIR, "road_animal_output.mp4")
DEFAULT_DB_PATH = os.path.join(DATABASE_DIR, "road_animal.db")

# ---------------------------------------------------------------------------
# Multi-Camera Channels Configuration
# ---------------------------------------------------------------------------
AVAILABLE_CAMERAS = {
    "cam1": {
        "id": "cam1",
        "name": "Camera 1: Highway Corridor (Cattle Crossing)",
        "path": os.path.join(VIDEOS_DIR, "road.mp4"),
        "type": "video",
        "location": "Sector A - Highway 101"
    },
    "cam2": {
        "id": "cam2",
        "name": "Camera 2: National Park Sector (Bison & Wildlife)",
        "path": os.path.join(VIDEOS_DIR, "road_cam2_wildlife.mp4"),
        "type": "video",
        "location": "Sector B - Forest Reserve"
    },
    "cam3": {
        "id": "cam3",
        "name": "Camera 3: Rural Junction (Bulls & Livestock)",
        "path": os.path.join(VIDEOS_DIR, "road_cam3_bulls.mp4"),
        "type": "video",
        "location": "Sector C - Rural Junction"
    },
    "cam4": {
        "id": "cam4",
        "name": "Camera 4: Mountain Pass (Sheep Herd)",
        "path": os.path.join(VIDEOS_DIR, "road_cam4_sheep.mp4"),
        "type": "video",
        "location": "Sector D - Mountain Corridor"
    },
    "webcam": {
        "id": "webcam",
        "name": "Live Camera Feed (Webcam 0)",
        "path": 0,
        "type": "webcam",
        "location": "Vehicle Dashcam"
    }
}

# ---------------------------------------------------------------------------
# Animal Classes Filter
# ---------------------------------------------------------------------------
# Standard COCO animals detectable by standard YOLOv8 models:
# 'cow', 'dog', 'horse', 'sheep', 'cat', 'elephant', 'bear', 'zebra', 'giraffe'
#
# Custom / Wildlife animals that will be detected once a custom model is loaded:
# 'deer', 'goat', 'camel', 'wild_boar'
TARGET_ANIMAL_CLASSES = [
    "cow",
    "dog",
    "horse",
    "sheep",
    "cat",
    "elephant",
    "bear",
    "deer",      # Custom model ready
    "goat",      # Custom model ready
    "zebra",
    "giraffe",
]

# Set of lowercase class names for O(1) membership check
TARGET_ANIMAL_SET = set(cls.lower() for cls in TARGET_ANIMAL_CLASSES)

# ---------------------------------------------------------------------------
# Detection Parameters
# ---------------------------------------------------------------------------
CONFIDENCE_THRESHOLD = 0.35  # Minimum confidence score (0.0 to 1.0)
IOU_THRESHOLD = 0.45         # Non-max suppression IoU threshold

# ---------------------------------------------------------------------------
# Visual & Display Settings
# ---------------------------------------------------------------------------
DISPLAY_SHOW_FPS = True
DISPLAY_BOX_THICKNESS = 2
DISPLAY_FONT_SCALE = 0.55
# BGR Color for animal bounding boxes (Cyan-Yellow: B=0, G=215, R=255)
ANIMAL_BOX_COLOR = (0, 215, 255)

# ---------------------------------------------------------------------------
# Virtual Road Danger Zone Configuration
# ---------------------------------------------------------------------------
# Configurable virtual road zone using normalized coordinates (0.0 to 1.0)
# representing the trapezoidal road perspective in the lower/middle frame.
# (Bottom-Left, Top-Left, Top-Right, Bottom-Right)
ROAD_ZONE_POLYGON_NORMALIZED = [
    (0.12, 0.96),  # Bottom-Left
    (0.32, 0.42),  # Top-Left
    (0.68, 0.42),  # Top-Right
    (0.88, 0.96),  # Bottom-Right
]

# Buffer distance in pixels to qualify as "NEAR ROAD"
NEAR_ROAD_BUFFER_PIXELS = 60

# Zone State Identifiers
ZONE_STATUS_SAFE = "SAFE"
ZONE_STATUS_NEAR = "NEAR ROAD"
ZONE_STATUS_ON_ROAD = "ON ROAD"

# Status Color Mapping (BGR)
STATUS_COLORS = {
    ZONE_STATUS_SAFE: (0, 200, 0),        # Vibrant Green
    ZONE_STATUS_NEAR: (0, 215, 255),      # Warning Amber/Yellow
    ZONE_STATUS_ON_ROAD: (30, 30, 240),   # Critical Red
}

# ---------------------------------------------------------------------------
# Risk Engine Configuration
# ---------------------------------------------------------------------------
RISK_LEVEL_LOW = "LOW"
RISK_LEVEL_MEDIUM = "MEDIUM"
RISK_LEVEL_HIGH = "HIGH"

RISK_COLORS = {
    RISK_LEVEL_LOW: (0, 200, 0),         # Green
    RISK_LEVEL_MEDIUM: (0, 215, 255),    # Yellow/Amber
    RISK_LEVEL_HIGH: (30, 30, 240),      # Red
}

# ---------------------------------------------------------------------------
# Animal Tracking Configuration
# ---------------------------------------------------------------------------
TRACKER_TYPE = "bytetrack.yaml"       # ByteTrack configuration for YOLO
TRACK_PERSIST = True                 # Maintain track IDs across sequential frames

# ---------------------------------------------------------------------------
# Alert System Configuration
# ---------------------------------------------------------------------------
ALERT_COOLDOWN_SECONDS = 5.0          # Minimum delay between consecutive audible warnings
ALERT_VISUAL_DURATION_SECONDS = 2.5   # How long visual alert banner stays on screen
ENABLE_VOICE_ALERT = True             # Enable asynchronous text-to-speech audio alert
VOICE_ALERT_MESSAGE = "Warning. Animal detected on road."

# ---------------------------------------------------------------------------
# Evidence Capture Configuration
# ---------------------------------------------------------------------------
EVIDENCE_CAPTURE_COOLDOWN_SECONDS = 5.0  # Cooldown between evidence photos for the same animal
