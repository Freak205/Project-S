from __future__ import annotations

from dataclasses import dataclass, replace

from .config import AppConfig
from .controller import GestureDriveController
from .geometry import clamp, midpoint, ordered_palm_centers
from .models import (
    ControlFrame,
    DriveStatus,
    GameButton,
    HandObservation,
    InteractionMode,
    Point3D,
)
from .profile import GameProfile


@dataclass(frozen=True, slots=True)
class InteractionResult:
    controls: ControlFrame
    request_exit: bool = False


@dataclass(slots=True)
class GestureInteractionEngine:
    drive: GestureDriveController
    config: AppConfig
    profile: GameProfile
    mode: InteractionMode = InteractionMode.DRIVE
    _menu_since: float | None = None
    _v_since: float | None = None
    _resume_since: float | None = None
    _recalibration_triggered: bool = False
    _brake_active: bool = False
    _brake_seen_at: float | None = None
    _nitro_since: float | None = None
    _menu_anchor: Point3D | None = None
    _nav_direction: GameButton | None = None
    _nav_started: float = 0.0
    _nav_last_emit: float = 0.0
    _menu_pose_signature: str | None = None
    _pulse_button: GameButton | None = None
    _pulse_until: float = 0.0

    def update(
        self, hands: tuple[HandObservation, ...], now: float
    ) -> InteractionResult:
        both_open = len(hands) == 2 and all(hand.is_open_palm for hand in hands)
        both_v = len(hands) == 2 and all(hand.is_v_sign for hand in hands)
        menu_pose = self._is_menu_pose(hands)

        if menu_pose:
            if self._menu_since is None:
                self._menu_since = now
        else:
            self._menu_since = None

        if both_v:
            if self._v_since is None:
                self._v_since = now
            if now - self._v_since >= self.config.exit_hold_seconds:
                return InteractionResult(
                    controls=self._neutral(now, "Two-V-sign exit requested", mode=self.mode),
                    request_exit=True,
                )
            if (
                now - self._v_since >= self.config.recalibrate_hold_seconds
                and not self._recalibration_triggered
            ):
                self.drive.reset_calibration()
                self.mode = InteractionMode.DRIVE
                self._recalibration_triggered = True
                self._reset_menu_state()
                self._reset_drive_gestures()
                return InteractionResult(
                    self._neutral(now, "Calibration reset - close both hands")
                )
        else:
            self._v_since = None
            self._recalibration_triggered = False

        if self.mode == InteractionMode.MENU:
            return InteractionResult(self._update_menu(hands, now, both_open))
        return InteractionResult(
            self._update_drive(hands, now, both_open, menu_pose)
        )

    def _update_drive(
        self,
        hands: tuple[HandObservation, ...],
        now: float,
        both_open: bool,
        menu_pose: bool,
    ) -> ControlFrame:
        brake_active = self._update_brake_state(hands, now, both_open)
        if menu_pose and not brake_active:
            self._reset_drive_gestures()
            started_at = self._menu_since if self._menu_since is not None else now
            if now - started_at >= self.config.menu_hold_seconds:
                self.mode = InteractionMode.MENU
                self._menu_anchor = self._hands_midpoint(hands)
                self._pulse(self.profile.pause_button, now)
                return self._neutral(
                    now,
                    "MENU MODE - move open palms to navigate",
                    mode=InteractionMode.MENU,
                )
            return self._neutral(
                now,
                "Hold one open palm + one V sign to enter menu mode",
            )
        if menu_pose:
            # A transient 4+2 finger classification is common while closing two
            # open palms. Let the short brake grace win instead of dropping output.
            self._menu_since = None

        controls = self.drive.update(hands, brake_active=brake_active)
        buttons = set(self._active_pulse(now))
        nitro_candidate = (
            controls.active
            and not brake_active
            and any(hand.is_grip and hand.thumb_raised for hand in hands)
        )
        if nitro_candidate:
            if self._nitro_since is None:
                self._nitro_since = now
        else:
            self._nitro_since = None
        nitro_active = (
            nitro_candidate
            and self._nitro_since is not None
            and now - self._nitro_since >= self.config.nitro_activation_seconds
        )
        if nitro_active:
            buttons.add(self.profile.nitro_button)

        return replace(
            controls,
            steering=clamp(
                controls.steering * self.profile.steering_multiplier, -1.0, 1.0
            ),
            throttle=clamp(
                controls.throttle * self.profile.throttle_multiplier, 0.0, 1.0
            ),
            brake=clamp(controls.brake * self.profile.brake_multiplier, 0.0, 1.0),
            buttons=frozenset(buttons),
            interaction_mode=InteractionMode.DRIVE,
            message=(
                "BRAKE ACTIVE - close both hands to release"
                if brake_active
                else "NITRO ACTIVE - lower your thumb to release"
                if nitro_active
                else controls.message
            ),
        )

    def _update_brake_state(
        self,
        hands: tuple[HandObservation, ...],
        now: float,
        both_open: bool,
    ) -> bool:
        both_drive = len(hands) == 2 and all(hand.is_drive_pose for hand in hands)
        if both_open:
            self._brake_active = True
            self._brake_seen_at = now
        elif len(hands) != 2 or both_drive:
            # Missing-hand safety and an intentional return to the wheel release
            # braking immediately. The grace period only bridges classifier flicker.
            self._brake_active = False
            self._brake_seen_at = None
        elif (
            self._brake_active
            and self._brake_seen_at is not None
            and now - self._brake_seen_at <= self.config.brake_release_grace_seconds
        ):
            pass
        else:
            self._brake_active = False
            self._brake_seen_at = None
        return self._brake_active

    def _update_menu(
        self,
        hands: tuple[HandObservation, ...],
        now: float,
        both_open: bool,
    ) -> ControlFrame:
        if both_open:
            self._resume_since = None
            self._menu_pose_signature = None
            center = self._hands_midpoint(hands)
            if self._menu_anchor is None:
                self._menu_anchor = center
            direction = self._navigation_direction(center)
            if direction is None:
                self._nav_direction = None
            elif direction != self._nav_direction:
                self._nav_direction = direction
                self._nav_started = now
                self._nav_last_emit = now
                self._pulse(direction, now)
            elif (
                now - self._nav_started >= self.config.menu_navigation_initial_repeat
                and now - self._nav_last_emit >= self.config.menu_navigation_repeat
            ):
                self._nav_last_emit = now
                self._pulse(direction, now)
            return self._neutral(
                now,
                "MENU: move palms | screen-left fist=A | screen-right fist=B",
                mode=InteractionMode.MENU,
            )

        self._nav_direction = None
        if len(hands) == 2 and all(hand.is_grip for hand in hands):
            self._menu_pose_signature = None
            if self._resume_since is None:
                self._resume_since = now
            if now - self._resume_since >= self.config.resume_hold_seconds:
                self.mode = InteractionMode.DRIVE
                self._pulse(self.profile.pause_button, now)
                self._reset_menu_state(keep_pulse=True)
                self._reset_drive_gestures()
                return self._neutral(
                    now,
                    "DRIVE MODE resumed",
                    mode=InteractionMode.DRIVE,
                )
            return self._neutral(
                now,
                "Hold both closed hands to resume driving",
                mode=InteractionMode.MENU,
            )
        self._resume_since = None

        action = self._menu_action(hands)
        if action is not None:
            signature, button, message = action
            if signature != self._menu_pose_signature:
                self._pulse(button, now)
                self._menu_pose_signature = signature
            return self._neutral(now, message, mode=InteractionMode.MENU)

        self._menu_pose_signature = None
        return self._neutral(
            now,
            "MENU MODE - show both open palms",
            mode=InteractionMode.MENU,
        )

    def _menu_action(
        self, hands: tuple[HandObservation, ...]
    ) -> tuple[str, GameButton, str] | None:
        if len(hands) != 2:
            return None
        ordered = sorted(hands, key=lambda hand: hand.palm_center.x)
        screen_left, screen_right = ordered
        if screen_left.is_grip and screen_right.is_open_palm:
            return ("confirm", self.profile.confirm_button, "MENU CONFIRM (A)")
        if screen_left.is_open_palm and screen_right.is_grip:
            return ("back", self.profile.back_button, "MENU BACK (B)")
        return None

    @staticmethod
    def _is_menu_pose(hands: tuple[HandObservation, ...]) -> bool:
        if len(hands) != 2:
            return False
        first, second = hands
        return (first.is_open_palm and second.is_v_sign) or (
            first.is_v_sign and second.is_open_palm
        )

    def _navigation_direction(self, center: Point3D) -> GameButton | None:
        if self._menu_anchor is None:
            return None
        dx = center.x - self._menu_anchor.x
        dy = center.y - self._menu_anchor.y
        dead_zone = self.config.menu_navigation_dead_zone
        if max(abs(dx), abs(dy)) <= dead_zone:
            return None
        if abs(dx) > abs(dy):
            return GameButton.DPAD_RIGHT if dx > 0.0 else GameButton.DPAD_LEFT
        return GameButton.DPAD_DOWN if dy > 0.0 else GameButton.DPAD_UP

    def _neutral(
        self,
        now: float,
        message: str,
        *,
        mode: InteractionMode = InteractionMode.DRIVE,
    ) -> ControlFrame:
        return ControlFrame.neutral(
            status=DriveStatus.RELEASED,
            message=message,
            buttons=self._active_pulse(now),
            interaction_mode=mode,
        )

    def _pulse(self, button: GameButton, now: float) -> None:
        self._pulse_button = button
        self._pulse_until = now + self.config.button_pulse_seconds

    def _active_pulse(self, now: float) -> frozenset[GameButton]:
        if self._pulse_button is not None and now < self._pulse_until:
            return frozenset((self._pulse_button,))
        self._pulse_button = None
        return frozenset()

    @staticmethod
    def _hands_midpoint(hands: tuple[HandObservation, ...]) -> Point3D:
        left, right = ordered_palm_centers(hands[0], hands[1])
        return midpoint(left, right)

    def _reset_menu_state(self, *, keep_pulse: bool = False) -> None:
        self._menu_since = None
        self._menu_anchor = None
        self._nav_direction = None
        self._resume_since = None
        self._menu_pose_signature = None
        if not keep_pulse:
            self._pulse_button = None
            self._pulse_until = 0.0

    def _reset_drive_gestures(self) -> None:
        self._brake_active = False
        self._brake_seen_at = None
        self._nitro_since = None
