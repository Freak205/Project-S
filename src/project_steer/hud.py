from __future__ import annotations

from .models import ControlFrame, DriveStatus, HandObservation, InteractionMode


HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)

COLOR_BG = (18, 18, 24)
COLOR_TEXT = (240, 240, 245)
COLOR_MUTED = (165, 170, 185)
COLOR_ACTIVE = (70, 220, 130)
COLOR_WARN = (40, 170, 255)
COLOR_STEER = (255, 190, 70)
COLOR_THROTTLE = (80, 220, 100)
COLOR_BRAKE = (80, 90, 255)


def draw_hud(
    frame,
    hands: tuple[HandObservation, ...],
    controls: ControlFrame,
    fps: float,
    *,
    preview_only: bool,
    profile_name: str = "Generic Xbox Racing",
    camera_index: int = 0,
    reconnect_count: int = 0,
) -> None:
    import cv2

    height, width = frame.shape[:2]
    _draw_hands(frame, hands)

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (width, 78), COLOR_BG, -1)
    cv2.rectangle(overlay, (0, height - 138), (width, height), COLOR_BG, -1)
    cv2.addWeighted(overlay, 0.78, frame, 0.22, 0.0, frame)

    status_color = COLOR_ACTIVE if controls.status == DriveStatus.ACTIVE else COLOR_WARN
    output_mode = "PREVIEW ONLY" if preview_only else "VIRTUAL XBOX CONTROLLER"
    mode = controls.interaction_mode.value.upper()
    cv2.putText(frame, "PROJECT STEER", (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, COLOR_TEXT, 2)
    cv2.putText(
        frame,
        f"{profile_name} | {output_mode} | {mode}",
        (18, 58),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        COLOR_MUTED,
        1,
    )
    cv2.putText(
        frame,
        controls.message,
        (max(18, width // 2 - 210), 31),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        status_color,
        2,
    )
    tracking_confidence = min((hand.confidence for hand in hands), default=0.0)
    diagnostic_color = (
        COLOR_TEXT
        if len(hands) == 2 and tracking_confidence >= 0.65 and fps >= 20.0
        else COLOR_WARN
    )
    cv2.putText(
        frame,
        (
            f"FPS {fps:3.0f} | CAM {camera_index} | "
            f"TRACK {tracking_confidence * 100:2.0f}% | R {reconnect_count}"
        ),
        (max(18, width - 315), 58),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.40,
        diagnostic_color,
        1,
    )

    if controls.status == DriveStatus.CALIBRATING:
        progress_width = int((width - 36) * controls.calibration_progress)
        cv2.rectangle(frame, (18, 65), (width - 18, 70), (55, 55, 65), -1)
        cv2.rectangle(frame, (18, 65), (18 + progress_width, 70), COLOR_WARN, -1)

    bar_y = height - 82
    center_x = width // 2
    half_width = int(width * 0.30)
    cv2.line(frame, (center_x - half_width, bar_y), (center_x + half_width, bar_y), (70, 70, 82), 12)
    cv2.line(frame, (center_x, bar_y - 13), (center_x, bar_y + 13), COLOR_TEXT, 2)
    steering_x = int(center_x + controls.steering * half_width)
    cv2.circle(frame, (steering_x, bar_y), 10, COLOR_STEER, -1)

    _draw_meter(frame, 28, height - 42, int(width * 0.28), controls.throttle, COLOR_THROTTLE, "THROTTLE")
    _draw_meter(
        frame,
        width - int(width * 0.28) - 28,
        height - 42,
        int(width * 0.28),
        controls.brake,
        COLOR_BRAKE,
        "BRAKE",
    )

    cv2.putText(
        frame,
        f"STEER {controls.steering:+.2f}   ANGLE {controls.relative_angle_deg:+.1f} deg",
        (center_x - 155, height - 108),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        COLOR_TEXT,
        1,
    )
    button_text = ", ".join(sorted(button.value for button in controls.buttons))
    if button_text:
        cv2.putText(
            frame,
            f"BUTTONS: {button_text}",
            (width - 250, 58),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            COLOR_ACTIVE,
            2,
        )

    if controls.interaction_mode == InteractionMode.MENU:
        _draw_menu_guide(frame)
    else:
        cv2.putText(
            frame,
            "Both open: BRAKE  |  Thumbs-up: NITRO  |  Open + V: MENU",
            (max(16, center_x - 285), height - 14),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.43,
            COLOR_MUTED,
            1,
        )


def _draw_hands(frame, hands: tuple[HandObservation, ...]) -> None:
    import cv2

    height, width = frame.shape[:2]
    palm_points: list[tuple[int, int]] = []
    for hand in hands:
        pixels = [
            (int(point.x * width), int(point.y * height)) for point in hand.landmarks
        ]
        color = (
            COLOR_ACTIVE
            if hand.is_grip
            else COLOR_BRAKE
            if hand.is_open_palm
            else COLOR_WARN
        )
        for start, end in HAND_CONNECTIONS:
            cv2.line(frame, pixels[start], pixels[end], (105, 110, 135), 2)
        for point in pixels:
            cv2.circle(frame, point, 3, color, -1)
        center = hand.palm_center
        palm = (int(center.x * width), int(center.y * height))
        palm_points.append(palm)
        cv2.circle(frame, palm, 10, color, 2)
        cv2.putText(
            frame,
            f"{hand.extended_fingers}{'T' if hand.thumb_raised else ''}",
            (palm[0] + 12, palm[1] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1,
        )

    if len(palm_points) == 2:
        palm_points.sort(key=lambda point: point[0])
        cv2.line(frame, palm_points[0], palm_points[1], COLOR_STEER, 4)


def _draw_meter(frame, x: int, y: int, width: int, value: float, color, label: str) -> None:
    import cv2

    cv2.rectangle(frame, (x, y), (x + width, y + 12), (55, 55, 65), -1)
    cv2.rectangle(frame, (x, y), (x + int(width * value), y + 12), color, -1)
    cv2.putText(frame, label, (x, y - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.42, COLOR_MUTED, 1)


def _draw_menu_guide(frame) -> None:
    import cv2

    height, width = frame.shape[:2]
    x1, y1 = 24, 96
    x2, y2 = min(width - 24, 460), min(height - 150, 265)
    overlay = frame.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), COLOR_BG, -1)
    cv2.addWeighted(overlay, 0.82, frame, 0.18, 0.0, frame)
    lines = (
        "GESTURE MENU CONTROL",
        "Move both open palms: D-pad",
        "Close screen-left hand: A / Confirm",
        "Close screen-right hand: B / Back",
        "Hold both fists: Resume driving",
        "Hold two V signs 3s: Exit Project Steer",
    )
    for index, line in enumerate(lines):
        color = COLOR_WARN if index == 0 else COLOR_TEXT
        scale = 0.55 if index == 0 else 0.44
        cv2.putText(
            frame,
            line,
            (x1 + 14, y1 + 28 + index * 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            scale,
            color,
            2 if index == 0 else 1,
        )
