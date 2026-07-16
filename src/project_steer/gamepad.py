from __future__ import annotations

from typing import Protocol

from .models import ControlFrame, GameButton


class GamepadOutput(Protocol):
    def apply(self, controls: ControlFrame) -> None: ...

    def neutral(self) -> None: ...

    def close(self) -> None: ...


class PreviewOnlyGamepad:
    """No-op output used to calibrate and inspect gestures safely."""

    def apply(self, controls: ControlFrame) -> None:
        return None

    def neutral(self) -> None:
        return None

    def close(self) -> None:
        return None


class VirtualXboxGamepad:
    def __init__(self) -> None:
        try:
            import vgamepad as vg
        except ImportError as exc:
            raise RuntimeError(
                "vgamepad is not installed. Run setup.ps1 or use --preview-only."
            ) from exc

        try:
            self._gamepad = vg.VX360Gamepad()
        except Exception as exc:
            raise RuntimeError(
                "The virtual Xbox controller could not be created. Install or repair "
                "the ViGEmBus driver, then try again."
            ) from exc
        self._vg = vg
        self._pressed_buttons: set[GameButton] = set()
        self.neutral()

    def apply(self, controls: ControlFrame) -> None:
        self._gamepad.left_joystick_float(
            x_value_float=float(controls.steering if controls.active else 0.0),
            y_value_float=0.0,
        )
        self._gamepad.right_trigger_float(
            value_float=float(controls.throttle if controls.active else 0.0)
        )
        self._gamepad.left_trigger_float(
            value_float=float(controls.brake if controls.active else 0.0)
        )

        desired = set(controls.buttons)
        for button in self._pressed_buttons - desired:
            self._gamepad.release_button(button=self._button_value(button))
        for button in desired - self._pressed_buttons:
            self._gamepad.press_button(button=self._button_value(button))
        self._pressed_buttons = desired
        self._gamepad.update()

    def neutral(self) -> None:
        self._gamepad.reset()
        self._pressed_buttons.clear()
        self._gamepad.update()

    def close(self) -> None:
        self.neutral()

    def _button_value(self, button: GameButton):
        mapping = {
            GameButton.A: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
            GameButton.B: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
            GameButton.X: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
            GameButton.Y: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
            GameButton.START: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
            GameButton.BACK: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
            GameButton.DPAD_UP: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
            GameButton.DPAD_DOWN: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
            GameButton.DPAD_LEFT: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
            GameButton.DPAD_RIGHT: self._vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
        }
        return mapping[button]
