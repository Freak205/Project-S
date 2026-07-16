from project_steer.config import AppConfig
from project_steer.controller import GestureDriveController
from project_steer.interaction import GestureInteractionEngine
from project_steer.models import GameButton, HandObservation, InteractionMode, Point3D
from project_steer.profile import GameProfile


def make_hand(
    x: float, y: float, fingers: int, *, thumb_raised: bool = False
) -> HandObservation:
    return HandObservation(
        landmarks=tuple(Point3D(x, y) for _ in range(21)),
        extended_fingers=fingers,
        thumb_raised=thumb_raised,
    )


def make_engine() -> GestureInteractionEngine:
    config = AppConfig(
        calibration_frames=1,
        steering_smoothing=1.0,
        pedal_smoothing=1.0,
        menu_hold_seconds=0.5,
        resume_hold_seconds=0.5,
        recalibrate_hold_seconds=0.5,
        exit_hold_seconds=2.0,
        menu_navigation_dead_zone=0.05,
        button_pulse_seconds=0.15,
    )
    return GestureInteractionEngine(
        GestureDriveController(config),
        config,
        GameProfile(),
    )


def calibrate(engine: GestureInteractionEngine) -> None:
    grips = (make_hand(0.3, 0.5, 0), make_hand(0.7, 0.5, 0))
    engine.update(grips, 0.0)
    assert engine.drive.calibrated


def test_thumbs_up_holds_nitro_while_drive_remains_active() -> None:
    engine = make_engine()
    calibrate(engine)

    engine.update(
        (make_hand(0.3, 0.5, 0, thumb_raised=True), make_hand(0.7, 0.5, 0)),
        0.2,
    )
    result = engine.update(
        (make_hand(0.3, 0.5, 0, thumb_raised=True), make_hand(0.7, 0.5, 0)),
        0.3,
    )

    assert result.controls.active
    assert GameButton.A in result.controls.buttons
    assert "NITRO" in result.controls.message


def test_index_point_does_not_activate_nitro() -> None:
    engine = make_engine()
    calibrate(engine)

    result = engine.update(
        (make_hand(0.3, 0.5, 1), make_hand(0.7, 0.5, 0)),
        0.2,
    )

    assert result.controls.active
    assert GameButton.A not in result.controls.buttons


def test_open_palms_brake_without_entering_menu_or_nitro() -> None:
    engine = make_engine()
    calibrate(engine)
    open_centered = (make_hand(0.3, 0.5, 4), make_hand(0.7, 0.5, 4))

    braking = engine.update(open_centered, 1.0)
    still_braking = engine.update(open_centered, 2.0)

    assert braking.controls.active
    assert braking.controls.brake == 1.0
    assert braking.controls.throttle == 0.0
    assert GameButton.A not in braking.controls.buttons
    assert still_braking.controls.interaction_mode == InteractionMode.DRIVE


def test_palm_plus_v_enters_menu_and_open_palms_move_as_dpad() -> None:
    engine = make_engine()
    calibrate(engine)
    menu_pose = (make_hand(0.3, 0.5, 4), make_hand(0.7, 0.5, 2))

    engine.update(menu_pose, 1.0)
    entered = engine.update(menu_pose, 1.6)
    moved_right = engine.update(
        (make_hand(0.4, 0.5, 4), make_hand(0.8, 0.5, 4)),
        1.7,
    )

    assert entered.controls.interaction_mode == InteractionMode.MENU
    assert GameButton.START in entered.controls.buttons
    assert GameButton.DPAD_RIGHT in moved_right.controls.buttons


def test_menu_confirm_back_and_resume_are_gesture_driven() -> None:
    engine = make_engine()
    calibrate(engine)
    menu_pose = (make_hand(0.3, 0.5, 4), make_hand(0.7, 0.5, 2))
    engine.update(menu_pose, 1.0)
    engine.update(menu_pose, 1.6)

    confirm = engine.update((make_hand(0.3, 0.5, 0), make_hand(0.7, 0.5, 4)), 1.8)
    back = engine.update((make_hand(0.3, 0.5, 4), make_hand(0.7, 0.5, 0)), 2.0)
    grips = (make_hand(0.3, 0.5, 0), make_hand(0.7, 0.5, 0))
    engine.update(grips, 2.2)
    resumed = engine.update(grips, 2.8)

    assert GameButton.A in confirm.controls.buttons
    assert GameButton.B in back.controls.buttons
    assert resumed.controls.interaction_mode == InteractionMode.DRIVE
    assert GameButton.START in resumed.controls.buttons


def test_brake_flicker_is_bridged_but_closed_hands_release_immediately() -> None:
    engine = make_engine()
    calibrate(engine)
    open_hands = (make_hand(0.3, 0.5, 4), make_hand(0.7, 0.5, 4))

    engine.update(open_hands, 1.0)
    flicker = engine.update((make_hand(0.3, 0.5, 4), make_hand(0.7, 0.5, 2)), 1.1)
    released = engine.update(
        (make_hand(0.3, 0.5, 0), make_hand(0.7, 0.5, 0)),
        1.11,
    )

    assert flicker.controls.brake == 1.0
    assert released.controls.brake == 0.0


def test_two_v_signs_recalibrate_then_request_exit() -> None:
    engine = make_engine()
    calibrate(engine)
    v_signs = (make_hand(0.3, 0.5, 2), make_hand(0.7, 0.5, 2))

    engine.update(v_signs, 1.0)
    reset = engine.update(v_signs, 1.6)
    exit_result = engine.update(v_signs, 3.1)

    assert not engine.drive.calibrated
    assert "Calibration reset" in reset.controls.message
    assert exit_result.request_exit
