from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppConfig:
    camera_index: int = 0
    frame_width: int = 960
    frame_height: int = 540
    target_fps: int = 60
    mirror_camera: bool = True
    min_hand_detection_confidence: float = 0.65
    min_hand_presence_confidence: float = 0.65
    min_tracking_confidence: float = 0.60
    calibration_frames: int = 36
    calibration_validation_frames: int = 12
    calibration_max_angle_std_deg: float = 2.2
    calibration_max_vertical_std: float = 0.012
    calibration_hint_max_angle_delta_deg: float = 8.0
    calibration_hint_max_vertical_delta: float = 0.08
    steering_dead_zone_deg: float = 7.0
    steering_full_scale_deg: float = 38.0
    steering_smoothing: float = 0.36
    steering_response_boost: float = 0.35
    vertical_dead_zone: float = 0.035
    vertical_full_scale: float = 0.16
    pedal_smoothing: float = 0.30
    pedal_response_boost: float = 0.35
    brake_release_grace_seconds: float = 0.18
    nitro_activation_seconds: float = 0.08
    menu_hold_seconds: float = 0.70
    resume_hold_seconds: float = 0.80
    recalibrate_hold_seconds: float = 1.00
    menu_navigation_dead_zone: float = 0.075
    menu_navigation_initial_repeat: float = 0.45
    menu_navigation_repeat: float = 0.18
    button_pulse_seconds: float = 0.12
    exit_hold_seconds: float = 3.0
    camera_scan_limit: int = 4
    camera_reconnect_after_failures: int = 8
    max_camera_reconnects: int = 3
    model_path: Path = Path("models/hand_landmarker.task")
