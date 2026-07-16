from __future__ import annotations

from pathlib import Path

from .config import AppConfig
from .gestures import count_extended_fingers, is_thumb_raised
from .models import HandObservation, Point3D


class HandTracker:
    """MediaPipe Tasks hand tracker in synchronous video mode."""

    def __init__(self, config: AppConfig, model_path: Path) -> None:
        if not model_path.is_file():
            raise FileNotFoundError(
                f"Hand tracking model not found at {model_path}. Run setup.ps1 first."
            )

        try:
            import mediapipe as mp
        except ImportError as exc:
            raise RuntimeError("MediaPipe is not installed. Run setup.ps1 first.") from exc

        self._mp = mp
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=config.min_hand_detection_confidence,
            min_hand_presence_confidence=config.min_hand_presence_confidence,
            min_tracking_confidence=config.min_tracking_confidence,
        )
        self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
        self._last_timestamp_ms = -1

    def process(self, frame_bgr, timestamp_ms: int) -> tuple[HandObservation, ...]:
        import cv2

        timestamp_ms = max(self._last_timestamp_ms + 1, int(timestamp_ms))
        self._last_timestamp_ms = timestamp_ms

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=frame_rgb)
        result = self._landmarker.detect_for_video(image, timestamp_ms)

        observations: list[HandObservation] = []
        for index, raw_landmarks in enumerate(result.hand_landmarks):
            landmarks = tuple(
                Point3D(x=float(point.x), y=float(point.y), z=float(point.z))
                for point in raw_landmarks
            )
            handedness = "Unknown"
            confidence = 0.0
            if index < len(result.handedness) and result.handedness[index]:
                category = result.handedness[index][0]
                handedness = category.category_name or "Unknown"
                confidence = float(category.score or 0.0)
            observations.append(
                HandObservation(
                    landmarks=landmarks,
                    handedness=handedness,
                    confidence=confidence,
                    extended_fingers=count_extended_fingers(landmarks),
                    thumb_raised=is_thumb_raised(landmarks),
                )
            )
        return tuple(observations)

    def close(self) -> None:
        self._landmarker.close()
