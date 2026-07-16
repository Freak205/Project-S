from project_steer.geometry import (
    apply_dead_zone,
    ordered_palm_centers,
    signed_angle_difference_deg,
    wheel_angle_deg,
)
from project_steer.models import HandObservation, Point3D


def make_hand(x: float, y: float, handedness: str) -> HandObservation:
    return HandObservation(
        landmarks=tuple(Point3D(x, y) for _ in range(21)),
        handedness=handedness,
        extended_fingers=0,
    )


def test_ordering_uses_screen_position_not_handedness() -> None:
    screen_right_but_labeled_left = make_hand(0.8, 0.5, "Left")
    screen_left_but_labeled_right = make_hand(0.2, 0.5, "Right")

    left, right = ordered_palm_centers(
        screen_right_but_labeled_left, screen_left_but_labeled_right
    )

    assert left.x == 0.2
    assert right.x == 0.8
    assert wheel_angle_deg(left, right) == 0.0


def test_clockwise_screen_angle_is_positive() -> None:
    assert wheel_angle_deg(Point3D(0.2, 0.4), Point3D(0.8, 0.6)) > 0.0


def test_angle_difference_wraps_at_180_degrees() -> None:
    assert signed_angle_difference_deg(-179.0, 179.0) == 2.0


def test_dead_zone_rescales_remaining_range() -> None:
    assert apply_dead_zone(5.0, 7.0, 35.0) == 0.0
    assert apply_dead_zone(35.0, 7.0, 35.0) == 1.0
    assert apply_dead_zone(-35.0, 7.0, 35.0) == -1.0
