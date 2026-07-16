from __future__ import annotations

import argparse
import time
from dataclasses import replace
from pathlib import Path

from .calibration import CalibrationStore
from .camera import CameraSession, open_camera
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
    parser.add_argument(
        "--fresh-calibration",
        action="store_true",
        help="Ignore any saved fast-calibration hint for this run",
    )
    return parser


def run(
    config: AppConfig,
    *,
    preview_only: bool = False,
    profile: GameProfile | None = None,
    fresh_calibration: bool = False,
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
    calibration_store = CalibrationStore()
    output = PreviewOnlyGamepad() if preview_only else VirtualXboxGamepad()
    tracker = None
    camera_session: CameraSession | None = None
    frame_failures = 0
    reconnect_count = 0
    fps = 0.0
    previous_frame_time = time.monotonic()
    started_at = previous_frame_time

    try:
        tracker = HandTracker(config, model_path)
        camera_session = open_camera(cv2, config)
        if not fresh_calibration:
            hint = calibration_store.load(
                profile.name, camera_session.index, config.mirror_camera
            )
            controller.set_calibration_hint(hint)
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW_NAME, config.frame_width, config.frame_height)

        print("Project Steer is ready.")
        print(f"Game profile: {profile.name}")
        print(f"Camera: {camera_session.index} ({camera_session.backend})")
        print("Hold two closed hands level to calibrate.")
        print("Move the wheel up to accelerate; open both palms toward the camera to brake.")
        print("Raise either thumb while keeping the other fingers closed to activate nitro.")
        print("Hold one open palm and one V sign to pause and control game menus.")
        print("Show two V signs for one second to recalibrate.")
        print("Keep both V signs raised for 3 seconds to exit.")

        while True:
            ok, frame = camera_session.capture.read()
            if not ok or frame is None:
                output.neutral()
                frame_failures += 1
                if frame_failures >= config.camera_reconnect_after_failures:
                    camera_session, reconnect_count = _recover_camera(
                        cv2,
                        config,
                        camera_session,
                        reconnect_count,
                    )
                    controller.reset_calibration()
                    hint = calibration_store.load(
                        profile.name, camera_session.index, config.mirror_camera
                    )
                    controller.set_calibration_hint(hint)
                    interaction = GestureInteractionEngine(controller, config, profile)
                    frame_failures = 0
                time.sleep(0.01)
                continue
            frame_failures = 0

            if config.mirror_camera:
                frame = cv2.flip(frame, 1)

            now = time.monotonic()
            timestamp_ms = int((now - started_at) * 1000.0)
            hands = tracker.process(frame, timestamp_ms)
            was_calibrated = controller.calibrated
            interaction_result = interaction.update(hands, now)
            controls = interaction_result.controls
            if not was_calibrated and controller.calibrated:
                _save_calibration(
                    calibration_store,
                    profile.name,
                    camera_session.index,
                    config.mirror_camera,
                    controller,
                )
            elif was_calibrated and not controller.calibrated:
                _delete_calibration(
                    calibration_store,
                    profile.name, camera_session.index, config.mirror_camera
                )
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
                camera_index=camera_session.index,
                reconnect_count=reconnect_count,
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
        if camera_session is not None:
            camera_session.release()
        cv2.destroyAllWindows()


def _recover_camera(
    cv2,
    config: AppConfig,
    current: CameraSession,
    reconnect_count: int,
) -> tuple[CameraSession, int]:
    current_index = current.index
    current.release()
    last_error: RuntimeError | None = None
    while reconnect_count < config.max_camera_reconnects:
        reconnect_count += 1
        try:
            session = open_camera(cv2, config, preferred_index=current_index)
            print(
                f"[Project Steer] Camera recovered on index {session.index} "
                f"({session.backend}); recalibration required."
            )
            return session, reconnect_count
        except RuntimeError as exc:
            last_error = exc
            time.sleep(0.25)
    raise RuntimeError(
        "Camera recovery failed; all controller inputs were released. "
        f"Last error: {last_error}"
    )


def _save_calibration(
    store: CalibrationStore,
    profile_name: str,
    camera_index: int,
    mirror_camera: bool,
    controller: GestureDriveController,
) -> None:
    if controller.neutral_angle_deg is None or controller.neutral_midpoint_y is None:
        return
    try:
        store.save(
            profile_name,
            camera_index,
            mirror_camera,
            controller.neutral_angle_deg,
            controller.neutral_midpoint_y,
        )
    except OSError as exc:
        print(f"[Project Steer] Could not save calibration hint: {exc}")


def _delete_calibration(
    store: CalibrationStore,
    profile_name: str,
    camera_index: int,
    mirror_camera: bool,
) -> None:
    try:
        store.delete(profile_name, camera_index, mirror_camera)
    except OSError as exc:
        print(f"[Project Steer] Could not clear calibration hint: {exc}")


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
        return run(
            config,
            preview_only=args.preview_only,
            profile=profile,
            fresh_calibration=args.fresh_calibration,
        )
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"[Project Steer] {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
