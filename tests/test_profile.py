import json
from pathlib import Path
from tempfile import TemporaryDirectory

from project_steer.config import AppConfig
from project_steer.models import GameButton
from project_steer.profile import GameProfile


def test_profile_loads_button_mapping_and_scaling() -> None:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "profile.json"
        path.write_text(
            json.dumps(
                {
                    "name": "Test Racer",
                    "buttons": {"nitro": "X", "pause": "START", "confirm": "A", "back": "B"},
                    "scaling": {"steering": 0.8, "throttle": 0.9, "brake": 1.0},
                    "control": {
                        "steering_dead_zone_deg": 3.0,
                        "steering_full_scale_deg": 20.0,
                        "steering_smoothing": 0.7,
                        "steering_response_boost": 0.3,
                    },
                }
            ),
            encoding="utf-8",
        )

        profile = GameProfile.load(path)

    assert profile.name == "Test Racer"
    assert profile.nitro_button == GameButton.X
    assert profile.steering_multiplier == 0.8
    tuned = profile.apply_to_config(AppConfig())
    assert tuned.steering_dead_zone_deg == 3.0
    assert tuned.steering_full_scale_deg == 20.0
    assert tuned.steering_smoothing == 0.7
    assert tuned.steering_response_boost == 0.3
