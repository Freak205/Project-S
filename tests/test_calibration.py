import json

from project_steer.calibration import CalibrationStore


def test_calibration_store_round_trip_and_delete(tmp_path) -> None:
    store = CalibrationStore(tmp_path / "calibration.json")

    saved = store.save("Asphalt Legends", 2, True, 3.5, 0.48)
    loaded = store.load("Asphalt Legends", 2, True)

    assert loaded == saved
    assert store.load("Asphalt Legends", 0, True) is None

    store.delete("Asphalt Legends", 2, True)
    assert store.load("Asphalt Legends", 2, True) is None


def test_invalid_calibration_record_is_ignored(tmp_path) -> None:
    path = tmp_path / "calibration.json"
    key = CalibrationStore.key("Asphalt Legends", 0, True)
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "records": {
                    key: {
                        "neutral_angle_deg": 999,
                        "neutral_midpoint_y": 0.5,
                        "saved_at_utc": "invalid",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    assert CalibrationStore(path).load("Asphalt Legends", 0, True) is None
