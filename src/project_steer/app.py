from __future__ import annotations

import argparse
import platform
import time
from dataclasses import replace
from pathlib import Path

from .config import AppConfig
from .controller import GestureDriveController
from .gamepad import PreviewOnlyGamepad, VirtualXboxGamepad
from .hud import draw_hud
from .interaction import GestureInteractionEngine
from .profile import GameProfile
from .vision import HandTracker


WINDOW_NAME = "Project Steer - Webcam Gesture Controller"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Drive using webcam gestures only")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index (default: 0)")
    parser.add_argument(
        "--preview-only",
        action="store_true",
        help="Track and calibrate gestures without creating a virtual controller",
    )
    parser.add_argument("--no-mirror", action="store_true", help="Do not mirror the camera preview")
    parser.add_argument(
        "--model",
        type=Path,
        default=None,
        help="Path to a MediaPipe hand_landmarker.task model",
    )
    parser.add_argument(
        "--profile",
        type=Path,
        default=None,
        help="Path to a Project Steer JSON game profile",
    )
    return parser


def run(
    config: AppConfig,
    *,
    preview_only: bool = False,
    profile: GameProfile | None = None,
) -> int:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV is not installed. Run setup.ps1 first.") from exc

    project_root = Path(__file__).resolve().parents[2]
    model_path = config.model_path
    if not model_path.is_absolute():
        model_path = project_root / model_path

    profile = profile or GameProfile()
    config = profile.apply_to_config(config)
    controller = GestureDriveController(config)
    interaction = GestureInteractionEngine(controller, config, profile)
    output = PreviewOnlyGamepad() if preview_only else VirtualXboxGamepad()
    tracker = None
    capture = None
    frame_failures = 0
    fps = 0.0
    previous_frame_time = time.monotonic()
    started_at = previous_frame_time

    try:
        tracker = HandTracker(config, model_path)
        capture = _open_camera(cv2, config)
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW_NAME, config.frame_width, config.frame_height)

        print("Project Steer is ready.")
        print(f"Game profile: {profile.name}")
        print("Hold two closed hands level to calibrate.")
        print("Move the wheel up to accelerate; open both palms toward the camera to brake.")
        print("Raise either thumb while keeping the other fingers closed to activate nitro.")
        print("Hold one open palm and one V sign to pause and control game menus.")
        print("Show two V signs for one second to recalibrate.")
        print("Keep both V signs raised for 3 seconds to exit.")

        while True:
            ok, frame = capture.read()
            if not ok or frame is None:
                output.neutral()
                frame_failures += 1
                if frame_failures >= config.max_camera_failures:
                    raise RuntimeError("Camera stopped returning frames; controls were released.")
                time.sleep(0.01)
                continue
            frame_failures = 0

            if config.mirror_camera:
                frame = cv2.flip(frame, 1)

            now = time.monotonic()
            timestamp_ms = int((now - started_at) * 1000.0)
            hands = tracker.process(frame, timestamp_ms)
            interaction_result = interaction.update(hands, now)
            controls = interaction_result.controls
            output.apply(controls)
            if interaction_result.request_exit:
                output.neutral()
                break

            elapsed = max(now - previous_frame_time, 1e-6)
            instantaneous_fps = 1.0 / elapsed
            fps = instantaneous_fps if fps == 0.0 else fps + 0.12 * (instantaneous_fps - fps)
            previous_frame_time = now

            draw_hud(
                frame,
                hands,
                controls,
                fps,
                preview_only=preview_only,
                profile_name=profile.name,
            )
            cv2.imshow(WINDOW_NAME, frame)
            cv2.waitKey(1)  # Pumps window events; keyboard input is intentionally ignored.

            try:
                if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                    break
            except cv2.error:
                break
        return 0
    finally:
        output.close()
        if tracker is not None:
            tracker.close()
        if capture is not None:
            capture.release()
        cv2.destroyAllWindows()


def _open_camera(cv2, config: AppConfig):
    backends: list[int | None] = []
    if platform.system() == "Windows":
        backends.append(cv2.CAP_DSHOW)
    backends.append(None)

    for backend in backends:
        capture = (
            cv2.VideoCapture(config.camera_index, backend)
            if backend is not None
            else cv2.VideoCapture(config.camera_index)
        )
        if capture.isOpened():
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, config.frame_width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, config.frame_height)
            capture.set(cv2.CAP_PROP_FPS, config.target_fps)
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            return capture
        capture.release()
    raise RuntimeError(f"Could not open webcam index {config.camera_index}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = AppConfig(
        camera_index=args.camera,
        mirror_camera=not args.no_mirror,
    )
    if args.model is not None:
        config = replace(config, model_path=args.model)
    profile = GameProfile()
    if args.profile is not None:
        profile_path = args.profile
        if not profile_path.is_absolute():
            profile_path = Path.cwd() / profile_path
        try:
            profile = GameProfile.load(profile_path)
        except (FileNotFoundError, ValueError) as exc:
            print(f"[Project Steer] {exc}")
            return 1
    try:
        return run(config, preview_only=args.preview_only, profile=profile)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"[Project Steer] {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
