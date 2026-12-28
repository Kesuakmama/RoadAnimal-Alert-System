"""
RoadAnimal Alert - Computer Vision Detection & Driver Warning
-------------------------------------------------------------
Autonomous road animal detection, multi-object tracking, danger zone evaluation,
audible/visual alerts, evidence capture, and SQLite telemetry persistence.
"""

import os
import sys
import time
import argparse
import cv2

# Import project configuration and core modules
from backend.config import (
    DEFAULT_MODEL_PATH,
    DEFAULT_VIDEO_PATH,
    DEFAULT_OUTPUT_PATH,
    DEFAULT_DB_PATH,
    CONFIDENCE_THRESHOLD,
    TARGET_ANIMAL_CLASSES,
    TRACKER_TYPE,
    ALERT_COOLDOWN_SECONDS,
    ENABLE_VOICE_ALERT,
    EVIDENCE_CAPTURE_COOLDOWN_SECONDS,
    RISK_COLORS,
)
from backend.detector import AnimalDetector
from backend.road_zone import RoadDangerZone
from backend.risk_engine import RiskEngine
from backend.tracker import AnimalTracker
from backend.alerts import AlertSystem
from backend.evidence import EvidenceCapture
from backend.database import DatabaseManager


def draw_hud(frame, frame_idx, total_frames, scene_risk, current_count, total_unique, alert_status, evidence_count, db_count, fps):
    """
    Draw informational Heads-Up Display (HUD) on the top-left of the frame.
    """
    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (450, 210), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)
    cv2.rectangle(frame, (10, 10), (450, 210), (80, 80, 80), 1)

    r_level = scene_risk["risk_level"]
    r_color = RISK_COLORS.get(r_level, (200, 200, 200))

    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(frame, "RoadAnimal Alert - SQLite Storage", (20, 32), font, 0.52, (0, 255, 200), 2, cv2.LINE_AA)
    cv2.putText(frame, f"Frame: {frame_idx} / {total_frames}", (20, 54), font, 0.44, (220, 220, 220), 1, cv2.LINE_AA)
    
    # Tracking HUD metrics
    cv2.putText(frame, f"Current in View: {current_count}  |  Unique Tracked: {total_unique}", (20, 76), font, 0.44, (0, 255, 255), 1, cv2.LINE_AA)
    
    # Scene Risk
    cv2.putText(frame, f"Risk: {r_level} - {scene_risk['risk_reason']}", (20, 98), font, 0.44, r_color, 1, cv2.LINE_AA)
    
    # Alert Status & Storage
    status_text = alert_status["text"]
    status_color = alert_status["color"]
    cv2.putText(frame, f"Alert Status: {status_text}", (20, 122), font, 0.46, status_color, 1, cv2.LINE_AA)
    cv2.putText(frame, f"Evidence Saved: {evidence_count} photos", (20, 144), font, 0.46, (0, 255, 180), 1, cv2.LINE_AA)
    cv2.putText(frame, f"SQLite DB Records: {db_count} rows", (20, 166), font, 0.46, (255, 180, 50), 1, cv2.LINE_AA)
    cv2.putText(frame, f"Alerts: {alert_status['total_alerts']}  |  Speed: {fps:.1f} FPS", (20, 190), font, 0.40, (160, 160, 160), 1, cv2.LINE_AA)


def run_pipeline(video_path, model_path, output_path, db_path, conf_threshold, cooldown, enable_voice, show_view=True, webcam_index=None, camera_channel=None):
    """
    Execute full computer vision detection & alert pipeline.
    """
    from backend.config import AVAILABLE_CAMERAS

    if camera_channel and camera_channel in AVAILABLE_CAMERAS:
        cam = AVAILABLE_CAMERAS[camera_channel]
        if cam["type"] == "webcam":
            webcam_index = int(cam["path"])
        else:
            video_path = cam["path"]
            webcam_index = None
        print(f"[*] Selected Channel: {cam['name']} ({cam['location']})")

    # Validate model weights
    if not os.path.isfile(model_path):
        print(f"\n==================================================")
        print(f"ERROR: Animal model not found.")
        print(f"\nExpected:")
        print(f"{model_path}")
        print(f"==================================================\n")
        sys.exit(1)

    # Validate video or camera stream
    if webcam_index is not None:
        source_name = f"Webcam (Device {webcam_index})"
        cap = cv2.VideoCapture(webcam_index)
        if not cap.isOpened():
            print(f"\n==================================================")
            print(f"ERROR: Camera {webcam_index} unavailable or in use.")
            print(f"==================================================\n")
            sys.exit(1)
    else:
        source_name = video_path
        if not os.path.isfile(video_path):
            print(f"\n==================================================")
            print(f"ERROR: Video file not found.")
            print(f"\nExpected:")
            print(f"{video_path}")
            print(f"==================================================\n")
            sys.exit(1)

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"\n==================================================")
            print(f"ERROR: Invalid or unreadable video file: {video_path}")
            print(f"==================================================\n")
            sys.exit(1)

    # Initialize modules
    detector = AnimalDetector(
        model_path=model_path,
        conf_threshold=conf_threshold,
        target_classes=TARGET_ANIMAL_CLASSES,
    )
    road_zone = RoadDangerZone()
    risk_engine = RiskEngine()
    tracker = AnimalTracker(tracker_type=TRACKER_TYPE)
    alert_system = AlertSystem(cooldown_seconds=cooldown, enable_voice=enable_voice)
    evidence_collector = EvidenceCapture(cooldown_seconds=EVIDENCE_CAPTURE_COOLDOWN_SECONDS)
    db = DatabaseManager(db_path=db_path)

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps_in = cap.get(cv2.CAP_PROP_FPS) or 30.0

    print(f"\n==========================================")
    print(f"    RoadAnimal Alert - Database System    ")
    print(f"==========================================")
    print(f"[*] Input Video: {video_path} ({width}x{height} @ {fps_in:.1f} FPS)")
    print(f"[*] SQLite Database: {db_path}")
    print(f"[*] Evidence Directory: evidence/")

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output_path, fourcc, fps_in, (width, height))

    print(f"[*] Output Destination: {output_path}")
    print(f"[*] Processing frames... Press 'q' in preview window to exit.\n")

    frame_idx = 0
    db_insert_count = 0
    start_time = time.time()
    last_fps_calc = time.time()
    current_fps = 0.0

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame_idx += 1
            now = time.time()
            if now - last_fps_calc >= 0.5:
                current_fps = 1.0 / max(1e-4, now - last_fps_calc)
                last_fps_calc = now

            # 1. Detect and track
            detections = detector.detect(frame, track=True, tracker_type=TRACKER_TYPE)

            # 2. Road danger zone evaluation & 3. Risk calculation
            for det in detections:
                status, dist = road_zone.evaluate_position(det["center"], width, height)
                det["zone_status"] = status
                det["dist_to_zone"] = dist

                risk_info = risk_engine.evaluate_detection(det)
                det["risk_level"] = risk_info["risk_level"]
                det["risk_reason"] = risk_info["risk_reason"]

            # 4. Multi-object tracking update
            detections, current_count, cumulative_unique = tracker.update(
                detections, frame_idx=frame_idx
            )

            # 5. Scene-level Risk
            scene_risk = risk_engine.evaluate_scene(detections)
            any_on_road = scene_risk["on_road_count"] > 0

            # 6. Check and Trigger Alert System
            alert_event = alert_system.check_and_trigger(
                scene_risk, detections, frame_idx=frame_idx, current_time=now
            )

            alert_hud = {
                "total_alerts": alert_system.total_alerts_triggered,
                "text": "READY",
                "color": (0, 220, 0),
            }

            if alert_event:
                if alert_event["triggered"]:
                    alert_hud["text"] = f"ACTIVE ({alert_event['animal']})"
                    alert_hud["color"] = (50, 50, 255)
                    print(
                        f"\n  🚨 [ALERT TRIGGERED] ANIMAL ON ROAD | Animal: {alert_event['animal']} | "
                        f"Risk: HIGH | Frame: {frame_idx}"
                    )
                elif alert_event.get("in_cooldown"):
                    rem = alert_event["remaining_cooldown"]
                    alert_hud["text"] = f"COOLDOWN ({rem:.1f}s)"
                    alert_hud["color"] = (0, 215, 255)

            # 7. Evidence Capture and SQLite Insertion
            annotated_frame = frame.copy()
            road_zone.draw_zone(annotated_frame, any_animal_on_road=any_on_road)
            detector.draw_detections(annotated_frame, detections)
            alert_system.draw_alert_overlay(annotated_frame, current_time=now)

            for det in detections:
                if det.get("risk_level") == "HIGH":
                    rec = evidence_collector.capture_if_eligible(
                        annotated_frame, det, frame_idx=frame_idx, current_time=now
                    )
                    if rec:
                        # Insert genuine event record into SQLite
                        row_id = db.insert_detection(
                            animal_type=rec["animal_type"],
                            animal_id=rec["animal_id"],
                            confidence=rec["confidence"],
                            zone=rec["zone"],
                            risk_level=rec["risk_level"],
                            risk_reason=rec["risk_reason"],
                            timestamp=rec["timestamp"],
                            image_path=rec["image_path"],
                        )
                        db_insert_count += 1
                        print(
                            f"  💾 [SQLITE SAVED] Row #{row_id} | Animal: {rec['animal_type']} #{rec['animal_id']} | "
                            f"Risk: {rec['risk_level']} | Image: {rec['image_path']}"
                        )

            # 8. Draw HUD onto frame
            evidence_count = len(evidence_collector.records)
            draw_hud(
                annotated_frame,
                frame_idx,
                total_frames,
                scene_risk,
                current_count,
                cumulative_unique,
                alert_hud,
                evidence_count,
                db_insert_count,
                current_fps,
            )

            # 9. Write output frame
            writer.write(annotated_frame)

            # 10. Live preview
            if show_view:
                try:
                    cv2.imshow("RoadAnimal Alert [Press Q to exit]", annotated_frame)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        print("\n[!] User stopped preview.")
                        break
                except cv2.error:
                    show_view = False

            if frame_idx % 30 == 0 or frame_idx == total_frames:
                pct = (frame_idx / max(1, total_frames)) * 100
                print(
                    f"Progress: [{frame_idx}/{total_frames}] {pct:.1f}% | "
                    f"Alerts: {alert_system.total_alerts_triggered} | Evidence: {evidence_count} | DB Records: {db_insert_count}"
                )

    finally:
        cap.release()
        writer.release()
        if show_view:
            try:
                cv2.destroyAllWindows()
            except Exception:
                pass

    elapsed = time.time() - start_time
    avg_fps = frame_idx / max(elapsed, 1e-4)
    db_stats = db.get_statistics()

    print(f"\n==========================================")
    print(f"       DETECTION EXECUTION SUMMARY        ")
    print(f"==========================================")
    print(f"Total frames processed: {frame_idx}")
    print(f"Total High-Risk Alert Events: {alert_system.total_alerts_triggered}")
    print(f"Total Evidence Photos: {evidence_count}")
    print(f"SQLite Records Stored (this session): {db_insert_count}")
    print(f"\n--- SQLite Live Database Analytics ---")
    print(f"Total DB Rows: {db_stats['total_detections']}")
    print(f"Animal Distribution: {db_stats['animal_distribution']}")
    print(f"Risk Distribution: {db_stats['risk_distribution']}")
    print(f"Zone Distribution: {db_stats['zone_distribution']}")
    print(f"Most Frequently Detected Animal: {db_stats['most_frequently_detected_animal']}")
    print(f"Evidence Attached: {db_stats['evidence_count']} rows")
    if db_stats["latest_detection"]:
        ld = db_stats["latest_detection"]
        print(f"Latest Detection: [{ld['timestamp']}] {ld['animal_type']} #{ld['animal_id']} (Risk: {ld['risk_level']}, Zone: {ld['zone']})")
    print(f"----------------------------------------")
    print(f"\nProcessing time: {elapsed:.2f} seconds ({avg_fps:.1f} FPS)")
    print(f"Processed video saved to: {output_path}")
    print(f"Database file location: {db_path}")
    print(f"==========================================\n")


def parse_args():
    parser = argparse.ArgumentParser(
        description="RoadAnimal Alert - Computer Vision Detection System"
    )
    parser.add_argument(
        "--channel",
        choices=["cam1", "cam2", "cam3", "cam4", "webcam"],
        default=None,
        help="Select multi-camera channel (cam1=Highway Cows, cam2=Wildlife Bison, cam3=Rural Bulls, cam4=Mountain Sheep, webcam=Live Camera)",
    )
    parser.add_argument(
        "--video",
        default=DEFAULT_VIDEO_PATH,
        help=f"Path to input video (default: {DEFAULT_VIDEO_PATH})",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL_PATH,
        help=f"Path to YOLO model (default: {DEFAULT_MODEL_PATH})",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT_PATH,
        help=f"Path to output video (default: {DEFAULT_OUTPUT_PATH})",
    )
    parser.add_argument(
        "--db",
        default=DEFAULT_DB_PATH,
        help=f"Path to SQLite database (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=CONFIDENCE_THRESHOLD,
        help=f"Confidence threshold (default: {CONFIDENCE_THRESHOLD})",
    )
    parser.add_argument(
        "--cooldown",
        type=float,
        default=ALERT_COOLDOWN_SECONDS,
        help=f"Alert cooldown in seconds (default: {ALERT_COOLDOWN_SECONDS})",
    )
    parser.add_argument(
        "--webcam",
        type=int,
        default=None,
        help="Webcam device index (e.g. 0). If specified, overrides --video.",
    )
    parser.add_argument(
        "--no-voice",
        action="store_true",
        help="Disable voice audio alert",
    )
    parser.add_argument(
        "--no-view",
        action="store_true",
        help="Disable interactive cv2.imshow preview",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run_pipeline(
        video_path=args.video,
        model_path=args.model,
        output_path=args.output,
        db_path=args.db,
        conf_threshold=args.conf,
        cooldown=args.cooldown,
        enable_voice=not args.no_voice and ENABLE_VOICE_ALERT,
        show_view=not args.no_view,
        webcam_index=args.webcam,
        camera_channel=args.channel,
    )
