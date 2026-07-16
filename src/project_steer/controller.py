from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median, pstdev

from .config import AppConfig
from .geometry import (
    apply_dead_zone,
    midpoint,
    ordered_palm_centers,
    signed_angle_difference_deg,
    wheel_angle_deg,
)
from .models import ControlFrame, DriveStatus, HandObservation


@dataclass(slots=True)
class GestureDriveController:
    config: AppConfig
    neutral_angle_deg: float | None = None
    neutral_midpoint_y: float | None = None
    _angle_samples: list[float] = field(default_factory=list)
    _midpoint_samples: list[float] = field(default_factory=list)
    _steering: float = 0.0
    _throttle: float = 0.0
    _brake: float = 0.0

    @property
    def calibrated(self) -> bool:
        return self.neutral_angle_deg is not None and self.neutral_midpoint_y is not None

    def reset_calibration(self) -> None:
        self.neutral_angle_deg = None
        self.neutral_midpoint_y = None
        self._angle_samples.clear()
        self._midpoint_samples.clear()
        self._reset_smoothing()

    def release(self, message: str = "Controls released") -> ControlFrame:
        self._reset_smoothing()
        status = DriveStatus.RELEASED if self.calibrated else DriveStatus.WAITING
        return ControlFrame.neutral(status=status, message=message)

    def update(
        self,
        hands: tuple[HandObservation, ...],
        *,
        brake_active: bool = False,
    ) -> ControlFrame:
        if len(hands) != 2:
            self._angle_samples.clear()
            self._midpoint_samples.clear()
            return self.release("Show exactly two hands")

        first, second = hands
        drive_pose = first.is_drive_pose and second.is_drive_pose
        valid_pose = (
            first.is_grip and second.is_grip
            if not self.calibrated
            else drive_pose or brake_active
        )
        if not valid_pose:
            self._angle_samples.clear()
            self._midpoint_samples.clear()
            return self.release("Close both hands around the virtual wheel")

        left_point, right_point = ordered_palm_centers(first, second)
        angle = wheel_angle_deg(left_point, right_point)
        center = midpoint(left_point, right_point)

        if not self.calibrated:
            return self._calibrate(angle, center.y)

        relative_angle = signed_angle_difference_deg(angle, self.neutral_angle_deg or 0.0)
        steering_target = apply_dead_zone(
            relative_angle,
            self.config.steering_dead_zone_deg,
            self.config.steering_full_scale_deg,
        )
        vertical_delta = (self.neutral_midpoint_y or 0.0) - center.y
        pedal = apply_dead_zone(
            vertical_delta,
            self.config.vertical_dead_zone,
            self.config.vertical_full_scale,
        )
        throttle_target = 0.0 if brake_active else max(0.0, pedal)

        self._steering = self._ema(
            self._steering, steering_target, self.config.steering_smoothing
        )
        if brake_active:
            # Braking has priority over acceleration and must respond immediately.
            self._throttle = 0.0
            self._brake = 1.0
        else:
            self._throttle = self._ema(
                self._throttle, throttle_target, self.config.pedal_smoothing
            )
            self._brake = 0.0

        return ControlFrame(
            steering=self._steering,
            throttle=self._throttle,
            brake=self._brake,
            active=True,
            status=DriveStatus.ACTIVE,
            raw_angle_deg=angle,
            relative_angle_deg=relative_angle,
            calibration_progress=1.0,
            message=(
                "BRAKE ACTIVE - close both hands to release"
                if brake_active
                else "Gesture control active"
            ),
        )

    def _calibrate(self, angle: float, midpoint_y: float) -> ControlFrame:
        self._angle_samples.append(angle)
        self._midpoint_samples.append(midpoint_y)
        required = max(1, self.config.calibration_frames)
        progress = min(1.0, len(self._angle_samples) / required)

        if len(self._angle_samples) >= required:
            angle_std = pstdev(self._angle_samples)
            vertical_std = pstdev(self._midpoint_samples)
            if (
                angle_std > self.config.calibration_max_angle_std_deg
                or vertical_std > self.config.calibration_max_vertical_std
            ):
                keep = max(1, required // 3)
                self._angle_samples[:] = self._angle_samples[-keep:]
                self._midpoint_samples[:] = self._midpoint_samples[-keep:]
                return ControlFrame.neutral(
                    status=DriveStatus.CALIBRATING,
                    message="Hold steadier - calibration motion detected",
                    calibration_progress=len(self._angle_samples) / required,
                )
            self.neutral_angle_deg = median(self._angle_samples)
            self.neutral_midpoint_y = median(self._midpoint_samples)
            self._angle_samples.clear()
            self._midpoint_samples.clear()
            self._reset_smoothing()
            return ControlFrame.neutral(
                status=DriveStatus.ACTIVE,
                message="Calibrated - keep both hands closed",
                calibration_progress=1.0,
            )

        return ControlFrame.neutral(
            status=DriveStatus.CALIBRATING,
            message="Hold both closed hands level and steady",
            calibration_progress=progress,
        )

    def _reset_smoothing(self) -> None:
        self._steering = 0.0
        self._throttle = 0.0
        self._brake = 0.0

    @staticmethod
    def _ema(previous: float, target: float, alpha: float) -> float:
        alpha = min(1.0, max(0.0, alpha))
        return previous + alpha * (target - previous)
