from project_steer.analyze import TimelineRecorder
from project_steer.models import ControlFrame, DriveStatus, HandObservation, Point3D


def hand(fingers: int) -> HandObservation:
    return HandObservation(
        landmarks=tuple(Point3D(0.5, 0.5) for _ in range(21)),
        extended_fingers=fingers,
    )


def test_timeline_records_only_state_changes() -> None:
    recorder = TimelineRecorder()
    hands = (hand(0), hand(0))
    active = ControlFrame(active=True, status=DriveStatus.ACTIVE)
    braking = ControlFrame(active=True, status=DriveStatus.ACTIVE, brake=1.0)

    recorder.observe(0.0, hands, active)
    recorder.observe(0.1, hands, active)
    recorder.observe(0.2, (hand(4), hand(4)), braking)

    assert len(recorder.entries) == 2
    assert recorder.entries[0]["at_seconds"] == 0.0
    assert recorder.entries[1]["braking"]
