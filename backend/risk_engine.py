"""
RoadAnimal Alert - Risk Calculation Engine
------------------------------------------
Implements transparent, deterministic, and rule-based risk assessment.
Does NOT use unexplainable AI black-box risk scores.

Rules:
1. Animal outside road zone  -> Risk: LOW    | Reason: Animal outside road zone
2. Animal near road boundary -> Risk: MEDIUM | Reason: Animal approaching road boundary
3. Animal inside road zone   -> Risk: HIGH   | Reason: Animal entered road zone
4. Multiple animals on road  -> Risk: HIGH   | Reason: Multiple animals inside road zone
"""

from backend.config import (
    ZONE_STATUS_SAFE,
    ZONE_STATUS_NEAR,
    ZONE_STATUS_ON_ROAD,
    RISK_LEVEL_LOW,
    RISK_LEVEL_MEDIUM,
    RISK_LEVEL_HIGH,
)


class RiskEngine:
    """
    Transparent, rule-based risk engine evaluating spatial animal threat levels.
    """

    def evaluate_detection(self, detection):
        """
        Evaluate risk for an individual animal detection.

        Args:
            detection (dict): Detection containing 'class_name' and 'zone_status'.

        Returns:
            dict: {
                'risk_level': 'LOW' | 'MEDIUM' | 'HIGH',
                'risk_reason': str
            }
        """
        status = detection.get("zone_status", ZONE_STATUS_SAFE)
        animal_name = detection.get("class_name", "Animal")

        if status == ZONE_STATUS_ON_ROAD:
            return {
                "risk_level": RISK_LEVEL_HIGH,
                "risk_reason": f"{animal_name} entered road zone",
            }
        elif status == ZONE_STATUS_NEAR:
            return {
                "risk_level": RISK_LEVEL_MEDIUM,
                "risk_reason": f"{animal_name} approaching road boundary",
            }
        else:
            return {
                "risk_level": RISK_LEVEL_LOW,
                "risk_reason": f"{animal_name} outside road zone",
            }

    def evaluate_scene(self, detections):
        """
        Evaluate the overall scene risk level across all detections in the frame.

        Args:
            detections (list): List of detection dictionaries with 'zone_status'.

        Returns:
            dict: {
                'risk_level': 'LOW' | 'MEDIUM' | 'HIGH',
                'risk_reason': str,
                'total_animals': int,
                'on_road_count': int,
                'near_road_count': int,
                'safe_count': int
            }
        """
        total = len(detections)
        on_road = [d for d in detections if d.get("zone_status") == ZONE_STATUS_ON_ROAD]
        near_road = [d for d in detections if d.get("zone_status") == ZONE_STATUS_NEAR]
        safe = [d for d in detections if d.get("zone_status") == ZONE_STATUS_SAFE]

        on_count = len(on_road)
        near_count = len(near_road)
        safe_count = len(safe)

        # Rule 1: Multiple animals on road -> HIGH Risk
        if on_count >= 2:
            return {
                "risk_level": RISK_LEVEL_HIGH,
                "risk_reason": f"Multiple animals ({on_count}) inside road zone",
                "total_animals": total,
                "on_road_count": on_count,
                "near_road_count": near_count,
                "safe_count": safe_count,
            }

        # Rule 2: Single animal on road -> HIGH Risk
        if on_count == 1:
            first_animal = on_road[0].get("class_name", "Animal")
            return {
                "risk_level": RISK_LEVEL_HIGH,
                "risk_reason": f"{first_animal} entered road zone",
                "total_animals": total,
                "on_road_count": on_count,
                "near_road_count": near_count,
                "safe_count": safe_count,
            }

        # Rule 3: Animal near road boundary -> MEDIUM Risk
        if near_count >= 1:
            first_animal = near_road[0].get("class_name", "Animal")
            plural = f" ({near_count} approaching)" if near_count > 1 else ""
            return {
                "risk_level": RISK_LEVEL_MEDIUM,
                "risk_reason": f"{first_animal} near road boundary{plural}",
                "total_animals": total,
                "on_road_count": on_count,
                "near_road_count": near_count,
                "safe_count": safe_count,
            }

        # Rule 4: Animals outside road zone -> LOW Risk
        if safe_count >= 1:
            return {
                "risk_level": RISK_LEVEL_LOW,
                "risk_reason": "Animal outside road zone",
                "total_animals": total,
                "on_road_count": on_count,
                "near_road_count": near_count,
                "safe_count": safe_count,
            }

        # Default: No animals in view
        return {
            "risk_level": RISK_LEVEL_LOW,
            "risk_reason": "No animals detected",
            "total_animals": 0,
            "on_road_count": 0,
            "near_road_count": 0,
            "safe_count": 0,
        }
