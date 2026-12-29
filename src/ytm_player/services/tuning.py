"""Playback speed and pitch: the setting itself, and its storage.

Two modes:

- **Linked**: pitch follows speed, like slowing down a record.
- **Independent**: pitch is shifted on its own, in semitones.
"""

from __future__ import annotations

import json
import logging
import math
from collections import OrderedDict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

MIN_SPEED, MAX_SPEED = 0.25, 4.0
# The pitch range covers what linked mode reaches at the speed limits, so
# unlinking never changes the sound.
MIN_PITCH, MAX_PITCH = -24.0, 24.0

SPEED_STEP = 0.05
PITCH_STEP = 0.5

_MAX_ENTRIES = 5000


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass(frozen=True)
class Tuning:
    """A speed factor and a pitch shift. ``pitch`` is ignored while linked."""

    speed: float = 1.0
    pitch: float = 0.0
    linked: bool = True

    @property
    def semitones(self) -> float:
        """The pitch shift actually heard."""
        return 12 * math.log2(self.speed) if self.linked else self.pitch

    @property
    def is_normal(self) -> bool:
        return self.speed == 1.0 and self.semitones == 0.0

    def change_speed(self, steps: int) -> Tuning:
        speed = round(_clamp(self.speed + steps * SPEED_STEP, MIN_SPEED, MAX_SPEED), 2)
        return Tuning(speed, self.pitch, self.linked)

    def change_pitch(self, steps: int) -> Tuning:
        """Shift pitch alone, which unlinks it from speed.

        Lands on whole multiples of PITCH_STEP, so a step from -2.81 gives
        -3 or -2.5 rather than another odd value.
        """
        position = round(self.semitones / PITCH_STEP, 2)
        start = math.floor(position) if steps > 0 else math.ceil(position)
        pitch = _clamp((start + steps) * PITCH_STEP, MIN_PITCH, MAX_PITCH)
        return Tuning(self.speed, pitch, linked=False)

    def toggle_linked(self) -> Tuning:
        """Unlinking keeps the current sound; linking makes pitch follow speed."""
        if self.linked:
            return Tuning(self.speed, round(self.semitones, 2), linked=False)
        return Tuning(self.speed)

    def label(self) -> str:
        """Short text for the playback bar, e.g. ``0.85x`` or ``0.85x -2st``."""
        text = f"{self.speed:.2f}x"
        return text if self.linked else f"{text} {self.pitch:+.3g}st"

    @classmethod
    def from_dict(cls, data: Any) -> Tuning:
        """Build from stored JSON. Raises ValueError/TypeError/KeyError if malformed."""
        speed, pitch = float(data["speed"]), float(data["pitch"])
        if not (math.isfinite(speed) and math.isfinite(pitch)):
            raise ValueError("speed and pitch must be finite")
        return cls(
            _clamp(speed, MIN_SPEED, MAX_SPEED),
            _clamp(pitch, MIN_PITCH, MAX_PITCH),
            bool(data["linked"]),
        )


NORMAL = Tuning()


class TuningPreferences:
    """Persistent tuning for all songs, plus songs that keep their own."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._default = NORMAL
        self._songs: OrderedDict[str, Tuning] = OrderedDict()
        self._load()

    def get(self, video_id: str | None) -> Tuning:
        return self._songs.get(video_id or "", self._default)

    def has_own(self, video_id: str | None) -> bool:
        return video_id in self._songs

    def update(self, video_id: str | None, tuning: Tuning) -> None:
        """Store *tuning* for the song if it keeps its own, else for all songs."""
        if video_id is not None and video_id in self._songs:
            self._songs[video_id] = tuning
        else:
            self._default = tuning
        self._save()

    def keep(self, video_id: str) -> None:
        """Give the song its own tuning, starting from the current one."""
        self._songs[video_id] = self.get(video_id)
        while len(self._songs) > _MAX_ENTRIES:
            self._songs.popitem(last=False)
        self._save()

    def forget(self, video_id: str) -> None:
        """Make the song follow the setting for all songs again."""
        self._songs.pop(video_id, None)
        self._save()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            default = Tuning.from_dict(data["default"])
            songs = OrderedDict((k, Tuning.from_dict(v)) for k, v in data["songs"].items())
        except Exception:
            logger.exception("Failed to load tuning prefs from %s", self._path)
            return
        self._default, self._songs = default, songs

    def _save(self) -> None:
        data = {
            "default": asdict(self._default),
            "songs": {k: asdict(v) for k, v in self._songs.items()},
        }
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(self._path.suffix + ".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self._path)
        except Exception:
            logger.exception("Failed to save tuning prefs to %s", self._path)
