from __future__ import annotations

from .geometry import distance
from .models import Point3D


FINGER_JOINTS = (
    (6, 8),
    (10, 12),
    (14, 16),
    (18, 20),
)


def count_extended_fingers(landmarks: tuple[Point3D, ...]) -> int:
    """Count the four non-thumb fingers using wrist-relative joint distances.

    The thumb is intentionally excluded because its apparent direction changes strongly
    with hand rotation. This classifier is used for grip/open-palm gating, not for sign
    language recognition.
    """
    if len(landmarks) != 21:
        raise ValueError("Expected 21 hand landmarks")

    wrist = landmarks[0]
    extended = 0
    for pip_index, tip_index in FINGER_JOINTS:
        pip_distance = distance(wrist, landmarks[pip_index])
        tip_distance = distance(wrist, landmarks[tip_index])
        if tip_distance > pip_distance * 1.08:
            extended += 1
    return extended


def is_thumb_raised(landmarks: tuple[Point3D, ...]) -> bool:
    """Detect an intentional upward thumbs-up pose.

    The thumb must be extended beyond its IP joint and its tip must be visibly above
    both the thumb IP joint and index-finger MCP joint. Requiring upward direction
    prevents a normal sideways steering-wheel thumb from activating nitro.
    """
    if len(landmarks) != 21:
        raise ValueError("Expected 21 hand landmarks")

    thumb_mcp = landmarks[2]
    thumb_ip = landmarks[3]
    thumb_tip = landmarks[4]
    index_mcp = landmarks[5]
    wrist = landmarks[0]
    middle_mcp = landmarks[9]
    pinky_mcp = landmarks[17]

    proximal_length = distance(thumb_mcp, thumb_ip)
    extended_length = distance(thumb_mcp, thumb_tip)
    palm_length = max(distance(wrist, middle_mcp), 0.04)
    palm_width = max(distance(index_mcp, pinky_mcp), 0.04)
    extended = (
        extended_length > max(0.015, proximal_length * 1.55)
        and extended_length > palm_length * 0.72
        and extended_length > palm_width * 0.60
    )
    vertical_rise = thumb_ip.y - thumb_tip.y
    vertical_direction = vertical_rise > abs(thumb_tip.x - thumb_ip.x) * 0.75
    points_up = (
        thumb_tip.y < thumb_ip.y - 0.018
        and thumb_tip.y < index_mcp.y - 0.025
    )
    return extended and vertical_direction and points_up
