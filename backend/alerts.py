"""
RoadAnimal Alert - Driver Warning & Alert System
------------------------------------------------
Manages visual and voice warnings when a high-risk animal event occurs.
Enforces an alert cooldown mechanism (default 5.0 seconds) to prevent
repeatedly speaking alerts on every frame.

Display format:
    🚨 ANIMAL ON ROAD
    Animal: COW
    Risk: HIGH

Audio format:
    "Warning. Animal detected on road."
"""

import time
import threading
import subprocess
import cv2

from backend.config import (
    ALERT_COOLDOWN_SECONDS,
    ALERT_VISUAL_DURATION_SECONDS,
    ENABLE_VOICE_ALERT,
    VOICE_ALERT_MESSAGE,
    RISK_LEVEL_HIGH,
)


class AlertSystem:
    """
    Alert dispatch and cooldown controller for driver warning notifications.
    """

    def __init__(
        self,
        cooldown_seconds=ALERT_COOLDOWN_SECONDS,
        visual_duration=ALERT_VISUAL_DURATION_SECONDS,
        enable_voice=ENABLE_VOICE_ALERT,
        voice_message=VOICE_ALERT_MESSAGE,
    ):
        self.cooldown_seconds = float(cooldown_seconds)
        self.visual_duration = float(visual_duration)
        self.enable_voice = enable_voice
        self.voice_message = voice_message

        self.last_alert_time = -999.0
        self.last_alert_event = None
        self.total_alerts_triggered = 0

    def check_and_trigger(self, scene_risk, detections, frame_idx=0, current_time=None):
        """
        Evaluate if a HIGH risk event warrants triggering an alert, respecting cooldown.

        Returns:
            dict or None: Alert event dict if triggered or evaluated, None if no high risk.
        """
        if current_time is None:
            current_time = time.time()

        is_high_risk = scene_risk.get("risk_level") == RISK_LEVEL_HIGH or any(
            d.get("risk_level") == RISK_LEVEL_HIGH for d in detections
        )

        if not is_high_risk:
            return None

        # Find the primary animal causing the high risk
        high_risk_animals = [
            d for d in detections if d.get("risk_level") == RISK_LEVEL_HIGH
        ]
        primary_animal = (
            high_risk_animals[0].get("class_name", "ANIMAL")
            if high_risk_animals
            else "ANIMAL"
        )

        elapsed = current_time - self.last_alert_time
        in_cooldown = elapsed < self.cooldown_seconds

        if in_cooldown:
            return {
                "triggered": False,
                "in_cooldown": True,
                "remaining_cooldown": max(0.0, self.cooldown_seconds - elapsed),
                "animal": primary_animal,
                "risk": RISK_LEVEL_HIGH,
                "frame_idx": frame_idx,
            }

        # Cooldown expired -> Trigger new alert!
        self.last_alert_time = current_time
        self.total_alerts_triggered += 1

        alert_event = {
            "triggered": True,
            "in_cooldown": False,
            "remaining_cooldown": self.cooldown_seconds,
            "animal": primary_animal,
            "risk": RISK_LEVEL_HIGH,
            "frame_idx": frame_idx,
            "timestamp": current_time,
            "message": self.voice_message,
        }
        self.last_alert_event = alert_event

        # Trigger voice warning in a background daemon thread (non-blocking)
        if self.enable_voice:
            self._speak_async(self.voice_message)

        return alert_event

    def _speak_async(self, text):
        """
        Dispatch text-to-speech asynchronously without stalling video processing.
        """
        def _worker():
            try:
                # Use Windows native PowerShell System.Speech (zero extra pip packages)
                cmd = [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f'Add-Type -AssemblyName System.Speech; $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; $synth.Speak("{text}");',
                ]
                subprocess.run(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    timeout=4.0,
                )
            except Exception:
                pass  # Graceful fallback if audio device unavailable

        threading.Thread(target=_worker, daemon=True).start()

    def is_visual_active(self, current_time=None):
        """
        Check if the visual alert banner is within its display duration.
        """
        if current_time is None:
            current_time = time.time()
        return (current_time - self.last_alert_time) <= self.visual_duration

    def draw_alert_overlay(self, frame, current_time=None):
        """
        Draw a prominent, high-visibility warning banner in the center-top of the screen.

        Format:
            🚨 ANIMAL ON ROAD
            Animal: COW
            Risk: HIGH
        """
        if not self.is_visual_active(current_time=current_time) or not self.last_alert_event:
            return frame

        h, w = frame.shape[:2]
        animal = self.last_alert_event.get("animal", "COW")
        risk = self.last_alert_event.get("risk", "HIGH")

        # Banner Dimensions
        banner_w = 460
        banner_h = 105
        bx1 = (w - banner_w) // 2
        by1 = 20
        bx2 = bx1 + banner_w
        by2 = by1 + banner_h

        # Semi-transparent high-contrast red background
        overlay = frame.copy()
        cv2.rectangle(overlay, (bx1, by1), (bx2, by2), (20, 20, 190), -1)
        cv2.addWeighted(overlay, 0.88, frame, 0.12, 0, frame)

        # Flashing double border
        cv2.rectangle(frame, (bx1, by1), (bx2, by2), (0, 0, 255), 3)
        cv2.rectangle(frame, (bx1 + 3, by1 + 3), (bx2 - 3, by2 - 3), (255, 255, 255), 1)

        # Alert Text
        font = cv2.FONT_HERSHEY_SIMPLEX
        title_text = "! ANIMAL ON ROAD !"
        animal_text = f"Animal: {animal}"
        risk_text = f"Risk: {risk}"

        # Draw Title
        cv2.putText(frame, title_text, (bx1 + 75, by1 + 34), font, 0.85, (255, 255, 255), 2, cv2.LINE_AA)
        # Draw Details
        cv2.putText(frame, animal_text, (bx1 + 50, by1 + 68), font, 0.65, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, risk_text, (bx1 + 270, by1 + 68), font, 0.65, (50, 50, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, "BRAKE / CAUTION", (bx1 + 160, by1 + 94), font, 0.45, (220, 220, 220), 1, cv2.LINE_AA)

        return frame
