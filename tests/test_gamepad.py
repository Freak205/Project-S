import sys
from types import SimpleNamespace

from project_steer.gamepad import VirtualXboxGamepad
from project_steer.models import ControlFrame, GameButton


class FakeButtons:
    XUSB_GAMEPAD_A = "A"
    XUSB_GAMEPAD_B = "B"
    XUSB_GAMEPAD_X = "X"
    XUSB_GAMEPAD_Y = "Y"
    XUSB_GAMEPAD_START = "START"
    XUSB_GAMEPAD_BACK = "BACK"
    XUSB_GAMEPAD_DPAD_UP = "UP"
    XUSB_GAMEPAD_DPAD_DOWN = "DOWN"
    XUSB_GAMEPAD_DPAD_LEFT = "LEFT"
    XUSB_GAMEPAD_DPAD_RIGHT = "RIGHT"


class FakePad:
    def __init__(self) -> None:
        self.pressed: set[str] = set()
        self.steering = 0.0
        self.throttle = 0.0
        self.brake = 0.0

    def left_joystick_float(self, *, x_value_float: float, y_value_float: float) -> None:
        self.steering = x_value_float

    def right_trigger_float(self, *, value_float: float) -> None:
        self.throttle = value_float

    def left_trigger_float(self, *, value_float: float) -> None:
        self.brake = value_float

    def press_button(self, *, button: str) -> None:
        self.pressed.add(button)

    def release_button(self, *, button: str) -> None:
        self.pressed.discard(button)

    def update(self) -> None:
        return None

    def reset(self) -> None:
        self.pressed.clear()
        self.steering = self.throttle = self.brake = 0.0


def test_virtual_gamepad_updates_axes_and_button_differences() -> None:
    original = sys.modules.get("vgamepad")
    fake_module = SimpleNamespace(VX360Gamepad=FakePad, XUSB_BUTTON=FakeButtons)
    sys.modules["vgamepad"] = fake_module
    try:
        output = VirtualXboxGamepad()
        output.apply(
            ControlFrame(
                active=True,
                steering=0.5,
                throttle=0.8,
                buttons=frozenset((GameButton.A,)),
            )
        )
        assert output._gamepad.steering == 0.5
        assert output._gamepad.throttle == 0.8
        assert output._gamepad.pressed == {"A"}

        output.apply(ControlFrame.neutral(buttons=frozenset((GameButton.B,))))
        assert output._gamepad.steering == 0.0
        assert output._gamepad.throttle == 0.0
        assert output._gamepad.pressed == {"B"}
    finally:
        if original is None:
            sys.modules.pop("vgamepad", None)
        else:
            sys.modules["vgamepad"] = original
