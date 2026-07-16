from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

from .config import AppConfig
from .controller import GestureDriveController
from .interaction import GestureInteractionEngine
from .models import ControlFrame, HandObservation
from .profile import GameProfile
from .vision import HandTracker


@dataclass(slots=True)
class TimelineRecorder:
    entries: list[dict] = field(default_factory=list)
    _last_signature: str | None = None

    def observe(
        self,
        at_seconds: float,
        hands: tuple[HandObservation, ...],
        controls: ControlFrame,
    ) -> None:
        payload = {
            "hands": len(hands),
            "fingers": [hand.extended_fingers for hand in hands],
            "thumbs": [hand.thumb_raised for hand in hands],
            "status": controls.status.value,
            "mode": controls.interaction_mode.value,
            "active": controls.active,
            "braking": controls.brake >= 0.5,
            "buttons": sorted(button.value for button in controls.buttons),
        }
        signature = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        if signature != self._last_signature:
            self.entries.append({"at_seconds": round(at_seconds, 3), **payload})
            self._last_signature = signature


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Analyze a webcam recording without creating a virtual controller"
    )
    parser.add_argument("recording", type=Path, help="Video file to analyze")
    parser.add_argument("--profile", type=Path, default=None, help="Optional game profile JSON")
    parser.add_argument("--model", type=Path, default=None, help="Hand landmarker model path")
    parser.add_argument("--output", type=Path, default=None, help="Output JSON report path")
    parser.add_argument(
        "--calibration-frames",
        type=int,
        default=1,
        help="Closed-grip frames required for recording calibration (default: 1)",
    )
    parser.add_argument("--no-mirror", action="store_true", help="Do not mirror video frames")
    return parser


def analyze_recording(
    recording: Path,
    output_path: Path,
    config: AppConfig,
    profile: GameProfile,
    model_path: Path,
) -> dict:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV is not installed. Run setup.ps1 first.") from exc

    capture = cv2.VideoCapture(str(recording))
    if not capture.isOpened():
        raise RuntimeError(f"Could not open recording: {recording}")

    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 0.0:
        fps = 30.0
    tracker = HandTracker(config, model_path)
    controller = GestureDriveController(config)
    interaction = GestureInteractionEngine(controller, config, profile)
    timeline = TimelineRecorder()
    frame_count = 0
    brake_frames = 0
    button_frames = 0
    menu_frames = 0
    active_frames = 0
    max_steering = 0.0
    max_throttle = 0.0

    try:
        while True:
            ok, frame = capture.read()
            if not ok or frame is None:
                break
            at_seconds = frame_count / fps
            if config.mirror_camera:
                frame = cv2.flip(frame, 1)
            hands = tracker.process(frame, int(at_seconds * 1000.0))
            controls = interaction.update(hands, at_seconds).controls
            timeline.observe(at_seconds, hands, controls)
            brake_frames += int(controls.brake >= 0.5)
            button_frames += int(bool(controls.buttons))
            menu_frames += int(controls.interaction_mode.value == "menu")
            active_frames += int(controls.active)
            max_steering = max(max_steering, abs(controls.steering))
            max_throttle = max(max_throttle, controls.throttle)
            frame_count += 1
    finally:
        tracker.close()
        capture.release()

    report = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "recording": str(recording.resolve()),
        "profile": profile.name,
        "privacy": "No video frames or hand landmark coordinates are stored in this report.",
        "summary": {
            "frames": frame_count,
            "source_fps": round(fps, 3),
            "duration_seconds": round(frame_count / fps, 3),
            "brake_frames": brake_frames,
            "button_frames": button_frames,
            "menu_frames": menu_frames,
            "active_frames": active_frames,
            "calibrated": controller.calibrated,
            "max_absolute_steering": round(max_steering, 4),
            "max_throttle": round(max_throttle, 4),
        },
        "timeline": timeline.entries,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = Path(__file__).resolve().parents[2]
    recording = args.recording.resolve()
    if not recording.is_file():
        print(f"[Project Steer] Recording not found: {recording}")
        return 1

    profile = GameProfile()
    if args.profile is not None:
        profile_path = args.profile if args.profile.is_absolute() else Path.cwd() / args.profile
        try:
            profile = GameProfile.load(profile_path)
        except (FileNotFoundError, ValueError) as exc:
            print(f"[Project Steer] {exc}")
            return 1

    config = profile.apply_to_config(
        replace(
            AppConfig(),
            mirror_camera=not args.no_mirror,
            calibration_frames=max(1, args.calibration_frames),
        )
    )
    model_path = args.model or config.model_path
    if not model_path.is_absolute():
        model_path = project_root / model_path
    output_path = args.output or recording.with_suffix(".project-steer.json")
    try:
        report = analyze_recording(recording, output_path, config, profile, model_path)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"[Project Steer] {exc}")
        return 1
    print(f"Analyzed {report['summary']['frames']} frames -> {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
