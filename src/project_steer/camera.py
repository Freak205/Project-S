from __future__ import annotations

import platform
from dataclasses import dataclass

from .config import AppConfig


@dataclass(slots=True)
class CameraSession:
    capture: object
    index: int
    backend: str

    def release(self) -> None:
        self.capture.release()


def camera_candidates(preferred_index: int, scan_limit: int) -> tuple[int, ...]:
    candidates = [preferred_index]
    candidates.extend(range(max(0, scan_limit)))
    return tuple(dict.fromkeys(index for index in candidates if index >= 0))


def open_camera(
    cv2,
    config: AppConfig,
    *,
    preferred_index: int | None = None,
) -> CameraSession:
    preferred = config.camera_index if preferred_index is None else preferred_index
    backend_candidates: list[tuple[str, int | None]] = []
    if platform.system() == "Windows" and hasattr(cv2, "CAP_DSHOW"):
        backend_candidates.append(("DirectShow", cv2.CAP_DSHOW))
    backend_candidates.append(("Auto", None))

    attempted: list[int] = []
    for index in camera_candidates(preferred, config.camera_scan_limit):
        attempted.append(index)
        for backend_name, backend in backend_candidates:
            capture = (
                cv2.VideoCapture(index, backend)
                if backend is not None
                else cv2.VideoCapture(index)
            )
            if capture.isOpened():
                _configure_capture(cv2, capture, config)
                ok, frame = capture.read()
                if ok and frame is not None:
                    return CameraSession(capture, index, backend_name)
            capture.release()
    attempted_text = ", ".join(str(index) for index in attempted)
    raise RuntimeError(f"Could not read from webcam indexes: {attempted_text}")


def _configure_capture(cv2, capture, config: AppConfig) -> None:
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, config.frame_width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, config.frame_height)
    capture.set(cv2.CAP_PROP_FPS, config.target_fps)
    if hasattr(cv2, "CAP_PROP_BUFFERSIZE"):
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
