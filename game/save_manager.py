"""JSON persistence for settings and high scores.

Loading never raises: a missing, unreadable or corrupt save file simply yields defaults, and
every value is validated so a hand-edited file cannot crash the game. Saving is best-effort
(atomic write via a temp file) and reports success with its return value.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from .constants import Difficulty, Settings

DEFAULT_SAVE_PATH = Path(__file__).resolve().parent.parent / "savegame.json"
SAVE_VERSION = 1


def _number(value: Any, lo: float, hi: float, default: float) -> float:
    """Return ``value`` clamped to ``[lo, hi]`` if it is a real number, else ``default``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return max(lo, min(hi, float(value)))


class SaveManager:
    """Owns the persistent :class:`Settings`, per-difficulty best scores and last difficulty."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else DEFAULT_SAVE_PATH
        self.settings = Settings()
        self.best: Dict[str, int] = {d.name: 0 for d in Difficulty}
        self.last_difficulty = Difficulty.NORMAL
        self.load()

    # ------------------------------------------------------------------ loading
    def load(self) -> None:
        """Read the save file, keeping defaults for anything missing or invalid."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return

        raw = data.get("settings")
        if isinstance(raw, dict):
            s = self.settings
            if raw.get("quality") in ("high", "low"):
                s.quality = raw["quality"]
            s.speed_scale = round(_number(raw.get("speed_scale"), 0.5, 1.5, s.speed_scale), 2)
            if isinstance(raw.get("show_fps"), bool):
                s.show_fps = raw["show_fps"]
            if isinstance(raw.get("colorblind"), bool):
                s.colorblind = raw["colorblind"]

        raw_best = data.get("best")
        if isinstance(raw_best, dict):
            for diff in Difficulty:
                self.best[diff.name] = int(_number(raw_best.get(diff.name), 0, 10 ** 9, 0))

        name = data.get("last_difficulty")
        if isinstance(name, str) and name in Difficulty.__members__:
            self.last_difficulty = Difficulty[name]

    # ------------------------------------------------------------------ saving
    def save(self) -> bool:
        """Write everything to disk. Returns False (and carries on) if the disk is not writable."""
        s = self.settings
        data = {
            "version": SAVE_VERSION,
            "settings": {"quality": s.quality, "speed_scale": s.speed_scale,
                         "show_fps": s.show_fps, "colorblind": s.colorblind},
            "best": self.best,
            "last_difficulty": self.last_difficulty.name,
        }
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)          # atomic: never leaves a half-written save
            return True
        except OSError:
            return False

    # ------------------------------------------------------------------ scores
    def get_best(self, difficulty: Difficulty) -> int:
        """Best score recorded for ``difficulty``."""
        return self.best.get(difficulty.name, 0)

    def submit_score(self, difficulty: Difficulty, score: int) -> bool:
        """Record ``score`` if it beats the stored best. Returns True for a new record."""
        if score > 0 and score > self.get_best(difficulty):
            self.best[difficulty.name] = int(score)
            self.save()
            return True
        return False

    def set_last_difficulty(self, difficulty: Difficulty) -> None:
        """Remember the most recently chosen difficulty."""
        if difficulty is not self.last_difficulty:
            self.last_difficulty = difficulty
            self.save()
