from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True, slots=True)
class Point3D:
    x: float
    y: float
    z: float = 0.0


class DriveStatus(str, Enum):
    WAITING = "waiting"
    CALIBRATING = "calibrating"
    ACTIVE = "active"
    RELEASED = "released"


class InteractionMode(str, Enum):
    DRIVE = "drive"
    MENU = "menu"


class GameButton(str, Enum):
    A = "A"
    B = "B"
    X = "X"
    Y = "Y"
    START = "START"
    BACK = "BACK"
    DPAD_UP = "DPAD_UP"
    DPAD_DOWN = "DPAD_DOWN"
    DPAD_LEFT = "DPAD_LEFT"
    DPAD_RIGHT = "DPAD_RIGHT"


PALM_LANDMARKS = (0, 5, 9, 13, 17)


@dataclass(frozen=True, slots=True)
class HandObservation:
    landmarks: tuple[Point3D, ...]
    handedness: str = "Unknown"
    confidence: float = 0.0
    extended_fingers: int = 0
    thumb_raised: bool = False

    def __post_init__(self) -> None:
        if len(self.landmarks) != 21:
            raise ValueError("A hand observation must contain exactly 21 landmarks")

    @property
    def palm_center(self) -> Point3D:
        points = [self.landmarks[index] for index in PALM_LANDMARKS]
        count = float(len(points))
        return Point3D(
            x=sum(point.x for point in points) / count,
            y=sum(point.y for point in points) / count,
            z=sum(point.z for point in points) / count,
        )

    @property
    def is_grip(self) -> bool:
        return self.extended_fingers == 0

    @property
    def is_point(self) -> bool:
        return self.extended_fingers == 1

    @property
    def is_v_sign(self) -> bool:
        return self.extended_fingers == 2

    @property
    def is_drive_pose(self) -> bool:
        return self.extended_fingers <= 1

    @property
    def is_open_palm(self) -> bool:
        return self.extended_fingers >= 4


@dataclass(frozen=True, slots=True)
class ControlFrame:
    steering: float = 0.0
    throttle: float = 0.0
    brake: float = 0.0
    active: bool = False
    status: DriveStatus = DriveStatus.WAITING
    raw_angle_deg: float = 0.0
    relative_angle_deg: float = 0.0
    calibration_progress: float = 0.0
    message: str = "Show two hands"
    buttons: frozenset[GameButton] = frozenset()
    interaction_mode: InteractionMode = InteractionMode.DRIVE

    @classmethod
    def neutral(
        cls,
        *,
        status: DriveStatus = DriveStatus.RELEASED,
        message: str = "Controls released",
        calibration_progress: float = 0.0,
        buttons: frozenset[GameButton] = frozenset(),
        interaction_mode: InteractionMode = InteractionMode.DRIVE,
    ) -> "ControlFrame":
        return cls(
            status=status,
            message=message,
            calibration_progress=calibration_progress,
            buttons=buttons,
            interaction_mode=interaction_mode,
        )
