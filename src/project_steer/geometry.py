from __future__ import annotations

import math

from .models import HandObservation, Point3D


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def distance(a: Point3D, b: Point3D) -> float:
    return math.hypot(b.x - a.x, b.y - a.y)


def ordered_palm_centers(
    first: HandObservation, second: HandObservation
) -> tuple[Point3D, Point3D]:
    """Order by screen position, not MediaPipe handedness.

    This prevents mirrored-camera handedness from flipping the steering baseline.
    """
    centers = sorted((first.palm_center, second.palm_center), key=lambda point: point.x)
    return centers[0], centers[1]


def wheel_angle_deg(left_point: Point3D, right_point: Point3D) -> float:
    return math.degrees(
        math.atan2(right_point.y - left_point.y, right_point.x - left_point.x)
    )


def signed_angle_difference_deg(angle: float, baseline: float) -> float:
    return (angle - baseline + 180.0) % 360.0 - 180.0


def midpoint(a: Point3D, b: Point3D) -> Point3D:
    return Point3D(x=(a.x + b.x) / 2.0, y=(a.y + b.y) / 2.0, z=(a.z + b.z) / 2.0)


def apply_dead_zone(value: float, dead_zone: float, full_scale: float) -> float:
    magnitude = abs(value)
    if magnitude <= dead_zone:
        return 0.0
    if full_scale <= dead_zone:
        raise ValueError("full_scale must be greater than dead_zone")
    scaled = (magnitude - dead_zone) / (full_scale - dead_zone)
    return math.copysign(clamp(scaled, 0.0, 1.0), value)
