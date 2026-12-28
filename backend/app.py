"""
RoadAnimal Alert - Flask Backend Application
--------------------------------------------
Provides REST API endpoints and live video streaming connected directly
to the computer vision detection pipeline and SQLite database.

Endpoints:
- GET  /api/status      : Real-time system monitoring state, active animal counts, current risk
- GET  /api/detections  : Filterable & paginated detection events from SQLite
- GET  /api/statistics  : Comprehensive analytics aggregated from SQLite
- POST /api/start       : Start detection pipeline on road video or webcam
- POST /api/stop        : Stop detection pipeline
- GET  /video_feed      : Live MJPEG stream with visual annotations, danger zone & badges
- GET  /evidence/<file> : Static file serving for captured evidence snapshots
- GET  /                : Frontend Web Dashboard
"""

import os
import sys
import time
import threading
from pathlib import Path
from flask import Flask, jsonify, request, Response, send_from_directory

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import cv2
from backend.config import (
    DEFAULT_MODEL_PATH,
    DEFAULT_VIDEO_PATH,
    DEFAULT_DB_PATH,
    EVIDENCE_DIR,
    CONFIDENCE_THRESHOLD,
    TARGET_ANIMAL_CLASSES,
    TRACKER_TYPE,
    ALERT_COOLDOWN_SECONDS,
    ENABLE_VOICE_ALERT,
    EVIDENCE_CAPTURE_COOLDOWN_SECONDS,
    RISK_LEVEL_LOW,
    AVAILABLE_CAMERAS,
)
from backend.detector import AnimalDetector
from backend.road_zone import RoadDangerZone
from backend.risk_engine import RiskEngine
from backend.tracker import AnimalTracker
from backend.alerts import AlertSystem
from backend.evidence import EvidenceCapture
from backend.database import DatabaseManager

app = Flask(
    __name__,
    static_folder=os.path.join(BASE_DIR, "frontend"),
    static_url_path="",
)

# ---------------------------------------------------------------------------
# Global Pipeline State & Worker Thread Controller
# ---------------------------------------------------------------------------
class PipelineWorker:
    """
    Background worker that runs the computer vision detection pipeline
    and feeds live frames to MJPEG clients and runtime state to REST APIs.
    """

    def __init__(self):
        self.is_running = False
        self.thread = None
        self.stop_signal = threading.Event()
        self.lock = threading.Lock()

        self.active_camera_id = "cam1"
        self.source_type = "video"  # "video" or "webcam"
        self.source_path = DEFAULT_VIDEO_PATH
        self.model_path = DEFAULT_MODEL_PATH
        self.conf_threshold = CONFIDENCE_THRESHOLD
        self.error_message = None

        self.latest_jpeg = None
        self.current_fps = 0.0
        self.current_animals = 0
        self.unique_animals = 0
        self.current_risk = RISK_LEVEL_LOW
        self.current_reason = "System initialized"
        self.active_alert = None
        self.latest_detection_summary = None

        self.db = DatabaseManager(DEFAULT_DB_PATH)
        self.detector = None
        self.road_zone = None
        self.risk_engine = None
        self.tracker = None
        self.alert_system = None
        self.evidence_collector = None

    def start(self, source_type="video", source_path=None, model_path=None, conf_threshold=None, camera_id=None):
        with self.lock:
            if self.is_running:
                self.stop()

            self.error_message = None

            # Resolve camera channel if specified
            if camera_id and camera_id in AVAILABLE_CAMERAS:
                cam = AVAILABLE_CAMERAS[camera_id]
                source_type = cam["type"]
                source_path = cam["path"]
                self.active_camera_id = camera_id
            elif camera_id:
                self.active_camera_id = camera_id

            # 1. Validate & configure model path
            if model_path:
                self.model_path = model_path
            if not os.path.isfile(self.model_path):
                err = f"ERROR: Animal model not found. Expected: {self.model_path}"
                self.error_message = err
                self.current_reason = err
                return False, err

            # 2. Configure confidence threshold
            if conf_threshold is not None:
                try:
                    self.conf_threshold = max(0.05, min(0.99, float(conf_threshold)))
                except (ValueError, TypeError):
                    pass

            # 3. Validate video or camera input source
            self.source_type = source_type
            if source_type == "webcam":
                cam_idx = int(source_path) if source_path is not None and str(source_path).isdigit() else 0
                self.source_path = cam_idx
                # Test opening camera
                test_cap = cv2.VideoCapture(cam_idx)
                if not test_cap.isOpened():
                    test_cap.release()
                    err = f"ERROR: Camera {cam_idx} is unavailable or in use by another application."
                    self.error_message = err
                    self.current_reason = err
                    return False, err
                test_cap.release()
            else:
                self.source_path = source_path or DEFAULT_VIDEO_PATH
                if not os.path.isfile(self.source_path):
                    err = f"ERROR: Video file not found: {self.source_path}"
                    self.error_message = err
                    self.current_reason = err
                    return False, err

            self.stop_signal.clear()
            self.is_running = True
            self.thread = threading.Thread(target=self._run_loop, daemon=True)
            self.thread.start()
            return True, "Pipeline started successfully"

    def stop(self):
        self.stop_signal.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        self.is_running = False
        self.current_animals = 0
        self.current_risk = RISK_LEVEL_LOW
        self.current_reason = "Pipeline stopped"
        return True

    def _run_loop(self):
        """
        Continuous loop processing video/camera frames.
        """
        cap = None
        try:
            # Initialize vision modules with configurable model & confidence
            self.detector = AnimalDetector(
                model_path=self.model_path,
                conf_threshold=self.conf_threshold,
                target_classes=TARGET_ANIMAL_CLASSES,
            )
            self.road_zone = RoadDangerZone()
            self.risk_engine = RiskEngine()
            self.tracker = AnimalTracker(tracker_type=TRACKER_TYPE)
            self.alert_system = AlertSystem(cooldown_seconds=ALERT_COOLDOWN_SECONDS, enable_voice=ENABLE_VOICE_ALERT)
            self.evidence_collector = EvidenceCapture(cooldown_seconds=EVIDENCE_CAPTURE_COOLDOWN_SECONDS)

            cap = cv2.VideoCapture(self.source_path)
            if not cap.isOpened():
                err = f"ERROR: Could not open media source: {self.source_path}"
                print(f"[Worker Error] {err}")
                self.error_message = err
                self.current_reason = err
                self.is_running = False
                return

            frame_idx = 0
            last_time = time.time()

            while not self.stop_signal.is_set():
                ret, frame = cap.read()
                if not ret:
                    if self.source_type == "video":
                        # Loop video for continuous monitoring
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    else:
                        break

                frame_idx += 1
                now = time.time()
                dt = now - last_time
                if dt >= 0.5:
                    self.current_fps = 1.0 / max(1e-4, dt)
                    last_time = now

                h, w = frame.shape[:2]

                # 1. Detect & Track
                detections = self.detector.detect(frame, track=True, tracker_type=TRACKER_TYPE)

                # 2. Zone & Risk Evaluation
                for det in detections:
                    status, dist = self.road_zone.evaluate_position(det["center"], w, h)
                    det["zone_status"] = status
                    det["dist_to_zone"] = dist

                    r_info = self.risk_engine.evaluate_detection(det)
                    det["risk_level"] = r_info["risk_level"]
                    det["risk_reason"] = r_info["risk_reason"]

                # 3. Multi-object tracker
                detections, current_count, cumulative_unique = self.tracker.update(detections, frame_idx=frame_idx)

                # 4. Scene Risk
                scene_risk = self.risk_engine.evaluate_scene(detections)
                any_on_road = scene_risk["on_road_count"] > 0

                # 5. Alert System
                alert_event = self.alert_system.check_and_trigger(scene_risk, detections, frame_idx=frame_idx, current_time=now)

                # 6. Evidence & DB Insertion
                annotated = frame.copy()
                self.road_zone.draw_zone(annotated, any_animal_on_road=any_on_road)
                self.detector.draw_detections(annotated, detections)
                self.alert_system.draw_alert_overlay(annotated, current_time=now)

                for det in detections:
                    if det.get("risk_level") == "HIGH":
                        rec = self.evidence_collector.capture_if_eligible(annotated, det, frame_idx=frame_idx, current_time=now)
                        if rec:
                            self.db.insert_detection(
                                animal_type=rec["animal_type"],
                                animal_id=rec["animal_id"],
                                confidence=rec["confidence"],
                                zone=rec["zone"],
                                risk_level=rec["risk_level"],
                                risk_reason=rec["risk_reason"],
                                timestamp=rec["timestamp"],
                                image_path=rec["image_path"],
                            )

                # 7. Update Live State
                self.current_animals = current_count
                self.unique_animals = cumulative_unique
                self.current_risk = scene_risk["risk_level"]
                self.current_reason = scene_risk["risk_reason"]
                self.active_alert = alert_event

                if detections:
                    first = detections[0]
                    self.latest_detection_summary = {
                        "animal_type": first["class_name"],
                        "confidence": first["confidence"],
                        "zone": first.get("zone_status", "SAFE"),
                        "risk_level": first.get("risk_level", "LOW"),
                        "track_id": first.get("track_id", 1),
                    }

                # 8. Encode frame for MJPEG streaming
                ret_enc, buffer = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ret_enc:
                    self.latest_jpeg = buffer.tobytes()

                # Pace video playback slightly
                time.sleep(0.015)

            cap.release()
        except Exception as e:
            print(f"[Worker Exception] {e}")
        finally:
            self.is_running = False


worker = PipelineWorker()


# ---------------------------------------------------------------------------
# API Endpoints
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """Serve frontend dashboard."""
    frontend_dir = os.path.join(BASE_DIR, "frontend")
    index_file = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_file):
        return send_from_directory(frontend_dir, "index.html")
    return jsonify({
        "project": "RoadAnimal Alert",
        "status": "Backend running",
        "api_docs": ["/api/status", "/api/detections", "/api/statistics", "/video_feed"],
    })


@app.route("/api/status", methods=["GET"])
def get_status():
    """
    System status, live risk assessment, active animal counts, and detection info.
    """
    cam_name = AVAILABLE_CAMERAS.get(worker.active_camera_id, {}).get("name", "Custom Media Stream")
    return jsonify({
        "status": "ONLINE" if worker.is_running else "IDLE",
        "is_running": worker.is_running,
        "active_camera_id": worker.active_camera_id,
        "camera_name": cam_name,
        "source_type": worker.source_type,
        "source_path": str(worker.source_path),
        "model_path": worker.model_path,
        "conf_threshold": worker.conf_threshold,
        "error_message": worker.error_message,
        "current_animals": worker.current_animals,
        "total_unique_animals": worker.unique_animals,
        "risk_level": worker.current_risk,
        "risk_reason": worker.current_reason,
        "total_alerts": worker.alert_system.total_alerts_triggered if worker.alert_system else 0,
        "fps": round(worker.current_fps, 1),
        "latest_detection": worker.latest_detection_summary,
        "active_alert": worker.active_alert,
    })


@app.route("/api/detections", methods=["GET"])
def get_detections():
    """
    Retrieve real detection history from SQLite with optional filtering and pagination.

    Query parameters:
        limit     : int  — rows per page (default 50)
        offset    : int  — row offset for pagination
        animal    : str  — exact animal_type filter, e.g. "COW"
        risk      : str  — exact risk_level filter, e.g. "HIGH"
        zone      : str  — exact zone filter, e.g. "ON ROAD"
        date_from : str  — ISO date "YYYY-MM-DD" — records on/after this date
        date_to   : str  — ISO date "YYYY-MM-DD" — records on/before this date
        search    : str  — free-text substring search on animal_type
    """
    limit     = int(request.args.get("limit", 50))
    offset    = int(request.args.get("offset", 0))
    animal    = request.args.get("animal")
    risk      = request.args.get("risk")
    zone      = request.args.get("zone")
    date_from = request.args.get("date_from")
    date_to   = request.args.get("date_to")
    search    = request.args.get("search")

    db = DatabaseManager(DEFAULT_DB_PATH)
    records = db.get_detections(
        limit=limit,
        offset=offset,
        animal_filter=animal,
        risk_filter=risk,
        zone_filter=zone,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    # Total count (without LIMIT) so the frontend can compute number of pages
    total = db.get_total_count(
        animal_filter=animal,
        risk_filter=risk,
        zone_filter=zone,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    return jsonify({
        "total":      total,
        "count":      len(records),
        "offset":     offset,
        "limit":      limit,
        "detections": records,
    })


@app.route("/api/animal_types", methods=["GET"])
def get_animal_types():
    """
    Return a list of all distinct animal types in the database.
    Used by the frontend to dynamically populate the animal filter dropdown.
    """
    db = DatabaseManager(DEFAULT_DB_PATH)
    return jsonify({"animal_types": db.get_distinct_animals()})




@app.route("/api/statistics", methods=["GET"])
def get_statistics():
    """
    Retrieve real aggregate analytics from SQLite database.
    """
    db = DatabaseManager(DEFAULT_DB_PATH)
    stats = db.get_statistics()
    return jsonify(stats)


@app.route("/api/start", methods=["POST"])
def start_pipeline():
    """
    Start the detection pipeline.
    Payload: {
        "source": "video"|"webcam",
        "camera_id": "cam1|cam2|cam3|cam4|webcam",
        "source": "video"|"webcam",
        "source_path": "path/or/index",
        "model_path": "optional/model/path.pt",
        "conf_threshold": 0.50
    }
    """
    data = request.get_json(silent=True) or {}
    camera_id = data.get("camera_id")
    source_type = data.get("source", "video")
    source_path = data.get("source_path")
    model_path = data.get("model_path")
    conf_threshold = data.get("conf_threshold")

    success, message = worker.start(
        source_type=source_type,
        source_path=source_path,
        model_path=model_path,
        conf_threshold=conf_threshold,
        camera_id=camera_id,
    )
    if not success:
        return jsonify({
            "success": False,
            "error": message,
            "source_type": worker.source_type,
            "camera_id": worker.active_camera_id,
        }), 400

    return jsonify({
        "success": True,
        "message": f"Detection pipeline started on {worker.active_camera_id}",
        "source_type": worker.source_type,
        "camera_id": worker.active_camera_id,
        "camera_name": AVAILABLE_CAMERAS.get(worker.active_camera_id, {}).get("name", "Custom"),
    })


@app.route("/api/cameras", methods=["GET"])
def get_cameras():
    """
    Return all available multi-camera channels with active status.
    """
    cams = []
    for cid, info in AVAILABLE_CAMERAS.items():
        cams.append({
            "id": info["id"],
            "name": info["name"],
            "type": info["type"],
            "path": str(info["path"]),
            "location": info["location"],
            "is_active": (worker.is_running and worker.active_camera_id == cid),
        })
    return jsonify({"cameras": cams})


@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    """
    Get or update detection configuration (model path, confidence threshold, target classes).
    """
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        new_conf = data.get("conf_threshold")
        new_model = data.get("model_path")

        if new_conf is not None:
            try:
                worker.conf_threshold = max(0.05, min(0.99, float(new_conf)))
            except (ValueError, TypeError):
                return jsonify({"error": "Invalid confidence threshold. Must be between 0.05 and 0.99"}), 400

        if new_model:
            if not os.path.isfile(new_model):
                return jsonify({"error": f"Model file not found: {new_model}"}), 400
            worker.model_path = new_model

        return jsonify({
            "success": True,
            "model_path": worker.model_path,
            "conf_threshold": worker.conf_threshold,
            "message": "Configuration updated successfully",
        })

    # GET
    return jsonify({
        "model_path": worker.model_path,
        "conf_threshold": worker.conf_threshold,
        "target_classes": TARGET_ANIMAL_CLASSES,
        "tracker_type": TRACKER_TYPE,
        "alert_cooldown": ALERT_COOLDOWN_SECONDS,
        "evidence_cooldown": EVIDENCE_CAPTURE_COOLDOWN_SECONDS,
    })


@app.route("/api/stop", methods=["POST"])
def stop_pipeline():
    """
    Stop the detection pipeline.
    """
    worker.stop()
    return jsonify({
        "success": True,
        "message": "Detection pipeline stopped",
    })


@app.route("/evidence/<path:filename>")
def serve_evidence(filename):
    """
    Serve saved snapshot evidence images from evidence/ directory.
    """
    return send_from_directory(EVIDENCE_DIR, filename)


def generate_frames():
    """
    MJPEG frame generator for live video stream in browser dashboard.
    """
    while True:
        if worker.latest_jpeg is not None:
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + worker.latest_jpeg + b"\r\n"
            )
        time.sleep(0.033)


@app.route("/video_feed")
def video_feed():
    """
    MJPEG streaming route for live dashboard monitoring.
    """
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


if __name__ == "__main__":
    print(f"\n==========================================")
    print(f"     RoadAnimal Alert - Flask Backend     ")
    print(f"==========================================")
    print(f"[*] Starting local server at http://127.0.0.1:5000")
    print(f"[*] API Status: http://127.0.0.1:5000/api/status")
    print(f"[*] API Detections: http://127.0.0.1:5000/api/detections")
    print(f"[*] API Statistics: http://127.0.0.1:5000/api/statistics")
    print(f"==========================================\n")

    # Start detection worker automatically on launch
    worker.start(source_type="video", source_path=DEFAULT_VIDEO_PATH)

    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
