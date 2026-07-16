from __future__ import annotations

import argparse
import platform
import sys
from pathlib import Path

from .camera import open_camera
from .config import AppConfig
from .gamepad import VirtualXboxGamepad
from .profile import GameProfile
from .vision import HandTracker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate a Project Steer installation")
    parser.add_argument("--camera", type=int, default=None, help="Also test this webcam index")
    parser.add_argument(
        "--skip-gamepad",
        action="store_true",
        help="Skip temporary virtual-controller creation",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = Path(__file__).resolve().parents[2]
    model_path = project_root / "models" / "hand_landmarker.task"
    profile_path = project_root / "profiles" / "asphalt_legends.json"
    failures: list[str] = []

    print("Project Steer Doctor")
    print(f"  OS: {platform.platform()}")
    print(f"  Python: {platform.python_version()} ({sys.executable})")
    if not ((3, 10) <= sys.version_info[:2] < (3, 13)):
        failures.append("Python must be version 3.10, 3.11, or 3.12")

    try:
        import cv2
        import mediapipe

        print(f"  OpenCV: {cv2.__version__}")
        print(f"  MediaPipe: {mediapipe.__version__}")
    except Exception as exc:
        failures.append(f"Computer-vision import failed: {exc}")
        cv2 = None

    try:
        profile = GameProfile.load(profile_path)
        print(f"  Profile: {profile.name}")
    except Exception as exc:
        failures.append(str(exc))

    if not model_path.is_file():
        failures.append(f"Hand model is missing: {model_path}")
    else:
        try:
            tracker = HandTracker(AppConfig(), model_path)
            tracker.close()
            print(f"  Hand model: OK ({model_path.stat().st_size:,} bytes)")
        except Exception as exc:
            failures.append(f"Hand model validation failed: {exc}")

    if not args.skip_gamepad:
        try:
            output = VirtualXboxGamepad()
            output.close()
            print("  Virtual Xbox controller: OK")
        except Exception as exc:
            failures.append(f"Virtual Xbox controller failed: {exc}")

    if args.camera is not None and cv2 is not None:
        session = None
        try:
            session = open_camera(
                cv2,
                AppConfig(camera_index=args.camera, camera_scan_limit=0),
            )
            print(f"  Webcam {args.camera}: OK ({session.backend})")
        except RuntimeError as exc:
            failures.append(str(exc))
        finally:
            if session is not None:
                session.release()

    if failures:
        print("\nFAILED")
        for failure in failures:
            print(f"  - {failure}")
        return 1

    print("\nAll Project Steer checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
