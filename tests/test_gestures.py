from project_steer.gestures import count_extended_fingers, is_thumb_raised
from project_steer.models import Point3D


def hand_landmarks(*, extended: bool) -> tuple[Point3D, ...]:
    points = [Point3D(0.0, 0.0) for _ in range(21)]
    for pip_index, tip_index in ((6, 8), (10, 12), (14, 16), (18, 20)):
        points[pip_index] = Point3D(0.0, 1.0)
        points[tip_index] = Point3D(0.0, 1.3 if extended else 0.5)
    return tuple(points)


def test_open_hand_has_four_extended_non_thumb_fingers() -> None:
    assert count_extended_fingers(hand_landmarks(extended=True)) == 4


def test_closed_hand_has_no_extended_non_thumb_fingers() -> None:
    assert count_extended_fingers(hand_landmarks(extended=False)) == 0


def test_upward_extended_thumb_is_detected() -> None:
    points = list(hand_landmarks(extended=False))
    points[2] = Point3D(0.0, 0.42)
    points[3] = Point3D(0.0, 0.32)
    points[4] = Point3D(0.0, 0.10)
    points[5] = Point3D(0.10, 0.48)

    assert is_thumb_raised(tuple(points))


def test_folded_thumb_does_not_activate_nitro() -> None:
    points = list(hand_landmarks(extended=False))
    points[2] = Point3D(0.0, 0.42)
    points[3] = Point3D(0.0, 0.36)
    points[4] = Point3D(0.02, 0.40)
    points[5] = Point3D(0.10, 0.48)

    assert not is_thumb_raised(tuple(points))
