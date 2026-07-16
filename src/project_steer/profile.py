from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path

from .config import AppConfig
from .models import GameButton


@dataclass(frozen=True, slots=True)
class GameProfile:
    name: str = "Generic Xbox Racing"
    nitro_button: GameButton = GameButton.A
    pause_button: GameButton = GameButton.START
    confirm_button: GameButton = GameButton.A
    back_button: GameButton = GameButton.B
    steering_multiplier: float = 1.0
    throttle_multiplier: float = 1.0
    brake_multiplier: float = 1.0
    steering_dead_zone_deg: float | None = None
    steering_full_scale_deg: float | None = None
    steering_smoothing: float | None = None
    steering_response_boost: float | None = None
    vertical_dead_zone: float | None = None
    vertical_full_scale: float | None = None
    pedal_smoothing: float | None = None
    pedal_response_boost: float | None = None

    def __post_init__(self) -> None:
        if min(
            self.steering_multiplier,
            self.throttle_multiplier,
            self.brake_multiplier,
        ) <= 0.0:
            raise ValueError("Profile output multipliers must be positive")
        for name, value in (
            ("steering_smoothing", self.steering_smoothing),
            ("steering_response_boost", self.steering_response_boost),
            ("pedal_smoothing", self.pedal_smoothing),
            ("pedal_response_boost", self.pedal_response_boost),
        ):
            if value is not None and not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if (
            self.steering_dead_zone_deg is not None
            and self.steering_full_scale_deg is not None
            and self.steering_full_scale_deg <= self.steering_dead_zone_deg
        ):
            raise ValueError("steering full scale must exceed its dead zone")
        if (
            self.vertical_dead_zone is not None
            and self.vertical_full_scale is not None
            and self.vertical_full_scale <= self.vertical_dead_zone
        ):
            raise ValueError("pedal full scale must exceed its dead zone")

    @classmethod
    def load(cls, path: Path) -> "GameProfile":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise FileNotFoundError(f"Game profile not found: {path}") from None
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid game profile JSON at {path}: {exc}") from exc

        buttons = data.get("buttons", {})
        scaling = data.get("scaling", {})
        control = data.get("control", {})

        def optional_float(key: str) -> float | None:
            value = control.get(key)
            return None if value is None else float(value)

        try:
            return cls(
                name=str(data.get("name", "Generic Xbox Racing")),
                nitro_button=GameButton(buttons.get("nitro", GameButton.A.value)),
                pause_button=GameButton(buttons.get("pause", GameButton.START.value)),
                confirm_button=GameButton(buttons.get("confirm", GameButton.A.value)),
                back_button=GameButton(buttons.get("back", GameButton.B.value)),
                steering_multiplier=float(scaling.get("steering", 1.0)),
                throttle_multiplier=float(scaling.get("throttle", 1.0)),
                brake_multiplier=float(scaling.get("brake", 1.0)),
                steering_dead_zone_deg=optional_float("steering_dead_zone_deg"),
                steering_full_scale_deg=optional_float("steering_full_scale_deg"),
                steering_smoothing=optional_float("steering_smoothing"),
                steering_response_boost=optional_float("steering_response_boost"),
                vertical_dead_zone=optional_float("vertical_dead_zone"),
                vertical_full_scale=optional_float("vertical_full_scale"),
                pedal_smoothing=optional_float("pedal_smoothing"),
                pedal_response_boost=optional_float("pedal_response_boost"),
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid values in game profile: {path}") from exc

    def apply_to_config(self, config: AppConfig) -> AppConfig:
        overrides = {
            name: value
            for name, value in (
                ("steering_dead_zone_deg", self.steering_dead_zone_deg),
                ("steering_full_scale_deg", self.steering_full_scale_deg),
                ("steering_smoothing", self.steering_smoothing),
                ("steering_response_boost", self.steering_response_boost),
                ("vertical_dead_zone", self.vertical_dead_zone),
                ("vertical_full_scale", self.vertical_full_scale),
                ("pedal_smoothing", self.pedal_smoothing),
                ("pedal_response_boost", self.pedal_response_boost),
            )
            if value is not None
        }
        return replace(config, **overrides)
