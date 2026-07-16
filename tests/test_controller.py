from project_steer.calibration import CalibrationSnapshot
from project_steer.config import AppConfig
from project_steer.controller import GestureDriveController
from project_steer.models import DriveStatus, HandObservation, Point3D


def make_hand(x: float, y: float, *, extended_fingers: int = 0) -> HandObservation:
    return HandObservation(
        landmarks=tuple(Point3D(x, y) for _ in range(21)),
        extended_fingers=extended_fingers,
    )


def controller() -> GestureDriveController:
    config = AppConfig(
        calibration_frames=2,
        steering_dead_zone_deg=5.0,
        steering_full_scale_deg=30.0,
        steering_smoothing=1.0,
        vertical_dead_zone=0.02,
        vertical_full_scale=0.10,
        pedal_smoothing=1.0,
    )
    return GestureDriveController(config)


def calibrate(subject: GestureDriveController) -> None:
    hands = (make_hand(0.3, 0.5), make_hand(0.7, 0.5))
    first = subject.update(hands)
    second = subject.update(hands)
    assert first.status == DriveStatus.CALIBRATING
    assert second.calibration_progress == 1.0
    assert subject.calibrated


def test_calibration_then_active_neutral_drive() -> None:
    subject = controller()
    calibrate(subject)

    result = subject.update((make_hand(0.3, 0.5), make_hand(0.7, 0.5)))

    assert result.active
    assert result.status == DriveStatus.ACTIVE
    assert result.steering == 0.0
    assert result.throttle == 0.0
    assert result.brake == 0.0


def test_clockwise_tilt_steers_right() -> None:
    subject = controller()
    calibrate(subject)

    result = subject.update((make_hand(0.3, 0.4), make_hand(0.7, 0.6)))

    assert result.steering > 0.0


def test_upward_motion_accelerates_but_downward_motion_coasts() -> None:
    subject = controller()
    calibrate(subject)

    throttle = subject.update((make_hand(0.3, 0.4), make_hand(0.7, 0.4)))
    coast = subject.update((make_hand(0.3, 0.6), make_hand(0.7, 0.6)))

    assert throttle.throttle > 0.0
    assert throttle.brake == 0.0
    assert coast.brake == 0.0
    assert coast.throttle == 0.0


def test_two_open_palms_apply_full_brake_and_preserve_steering() -> None:
    subject = controller()
    calibrate(subject)
    open_palms = (
        make_hand(0.3, 0.4, extended_fingers=4),
        make_hand(0.7, 0.6, extended_fingers=4),
    )

    result = subject.update(open_palms, brake_active=True)

    assert result.active
    assert result.steering > 0.0
    assert result.throttle == 0.0
    assert result.brake == 1.0


def test_missing_hand_immediately_neutralizes_controls() -> None:
    subject = controller()
    calibrate(subject)
    subject.update((make_hand(0.3, 0.4), make_hand(0.7, 0.6)))

    result = subject.update((make_hand(0.3, 0.5),))

    assert not result.active
    assert result.steering == 0.0
    assert result.throttle == 0.0
    assert result.brake == 0.0


def test_open_grip_immediately_neutralizes_controls() -> None:
    subject = controller()
    calibrate(subject)

    result = subject.update(
        (make_hand(0.3, 0.5, extended_fingers=4), make_hand(0.7, 0.5))
    )

    assert not result.active
    assert result.steering == 0.0


def test_matching_saved_calibration_uses_short_live_verification() -> None:
    config = AppConfig(
        calibration_frames=4,
        calibration_validation_frames=2,
        calibration_max_angle_std_deg=2.0,
        calibration_max_vertical_std=0.02,
    )
    subject = GestureDriveController(config)
    subject.set_calibration_hint(CalibrationSnapshot(0.0, 0.5, "now"))
    hands = (make_hand(0.3, 0.5), make_hand(0.7, 0.5))

    subject.update(hands)
    result = subject.update(hands)

    assert subject.calibrated
    assert "Fast calibration verified" in result.message


def test_mismatched_saved_calibration_falls_back_to_full_calibration() -> None:
    config = AppConfig(
        calibration_frames=4,
        calibration_validation_frames=2,
        calibration_max_angle_std_deg=2.0,
        calibration_max_vertical_std=0.02,
        calibration_hint_max_vertical_delta=0.03,
    )
    subject = GestureDriveController(config)
    subject.set_calibration_hint(CalibrationSnapshot(0.0, 0.2, "now"))
    hands = (make_hand(0.3, 0.5), make_hand(0.7, 0.5))

    subject.update(hands)
    mismatch = subject.update(hands)

    assert not subject.calibrated
    assert "Saved pose changed" in mismatch.message

    subject.update(hands)
    subject.update(hands)
    assert subject.calibrated


def test_adaptive_smoothing_reacts_faster_to_large_changes() -> None:
    large = GestureDriveController._adaptive_ema(0.0, 1.0, 0.2, 0.6)
    small = GestureDriveController._adaptive_ema(0.0, 0.1, 0.2, 0.6)

    assert large == 0.8
    assert small < 0.03
