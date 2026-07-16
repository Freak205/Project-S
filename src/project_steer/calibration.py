from __future__ import annotations

import json
import math
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


STORE_VERSION = 1


@dataclass(frozen=True, slots=True)
class CalibrationSnapshot:
    neutral_angle_deg: float
    neutral_midpoint_y: float
    saved_at_utc: str

    def __post_init__(self) -> None:
        if not math.isfinite(self.neutral_angle_deg) or not -180.0 <= self.neutral_angle_deg <= 180.0:
            raise ValueError("Calibration angle must be finite and between -180 and 180")
        if not math.isfinite(self.neutral_midpoint_y) or not 0.0 <= self.neutral_midpoint_y <= 1.0:
            raise ValueError("Calibration midpoint must be finite and between 0 and 1")


class CalibrationStore:
    """Small per-user store for verified calibration hints.

    Saved values are never activated directly. The controller compares them with a
    short live closed-grip sample before accepting a fast calibration.
    """

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or self.default_path()

    @staticmethod
    def default_path() -> Path:
        base = os.environ.get("LOCALAPPDATA")
        root = Path(base) if base else Path.home() / ".project-steer"
        return root / "ProjectSteer" / "calibration.json" if base else root / "calibration.json"

    @staticmethod
    def key(profile_name: str, camera_index: int, mirror_camera: bool) -> str:
        normalized = " ".join(profile_name.strip().lower().split()) or "default"
        return f"{normalized}|camera={camera_index}|mirror={int(mirror_camera)}"

    def load(
        self, profile_name: str, camera_index: int, mirror_camera: bool
    ) -> CalibrationSnapshot | None:
        data = self._read()
        raw = data.get("records", {}).get(self.key(profile_name, camera_index, mirror_camera))
        if not isinstance(raw, dict):
            return None
        try:
            return CalibrationSnapshot(
                neutral_angle_deg=float(raw["neutral_angle_deg"]),
                neutral_midpoint_y=float(raw["neutral_midpoint_y"]),
                saved_at_utc=str(raw["saved_at_utc"]),
            )
        except (KeyError, TypeError, ValueError):
            return None

    def save(
        self,
        profile_name: str,
        camera_index: int,
        mirror_camera: bool,
        neutral_angle_deg: float,
        neutral_midpoint_y: float,
    ) -> CalibrationSnapshot:
        snapshot = CalibrationSnapshot(
            neutral_angle_deg=neutral_angle_deg,
            neutral_midpoint_y=neutral_midpoint_y,
            saved_at_utc=datetime.now(timezone.utc).isoformat(),
        )
        data = self._read()
        records = data.setdefault("records", {})
        records[self.key(profile_name, camera_index, mirror_camera)] = asdict(snapshot)
        self._write(data)
        return snapshot

    def delete(self, profile_name: str, camera_index: int, mirror_camera: bool) -> None:
        data = self._read()
        records = data.get("records", {})
        if records.pop(self.key(profile_name, camera_index, mirror_camera), None) is not None:
            self._write(data)

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return {"version": STORE_VERSION, "records": {}}
        if not isinstance(data, dict) or data.get("version") != STORE_VERSION:
            return {"version": STORE_VERSION, "records": {}}
        if not isinstance(data.get("records"), dict):
            data["records"] = {}
        return data

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.path)
