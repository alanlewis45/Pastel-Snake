"""Game-wide constants, enums, colour palettes and user settings."""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import Dict, Tuple

import pygame

from .utils import Color

RGBA = Tuple[int, int, int, int]
Cell = Tuple[int, int]

# --- Window / timing -------------------------------------------------------
WINDOW_SIZE: Tuple[int, int] = (1024, 768)
TARGET_FPS: int = 60
MAX_FRAME_DT: float = 1.0 / 20.0     # clamp huge frame gaps (window drags, breakpoints)
FADE_DURATION: float = 0.28          # seconds for each half of a scene transition

# --- Layout ----------------------------------------------------------------
HUD_HEIGHT: int = 92
BOARD_MARGIN: int = 28
DEFAULT_GRID: Tuple[int, int] = (28, 18)

# --- Gameplay --------------------------------------------------------------
FOODS_PER_LEVEL: int = 5
POINTS_PER_FOOD: int = 10
INPUT_QUEUE_SIZE: int = 3            # buffered turns, so fast key taps are never lost


class Direction(Enum):
    """The four grid directions; the value is the ``(dx, dy)`` step."""

    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)

    @property
    def dx(self) -> int:
        """Horizontal step (-1, 0 or 1)."""
        return self.value[0]

    @property
    def dy(self) -> int:
        """Vertical step (-1, 0 or 1)."""
        return self.value[1]

    @property
    def opposite(self) -> "Direction":
        """The direction pointing the other way."""
        return Direction((-self.value[0], -self.value[1]))


# Single player accepts both control schemes at once.
SINGLE_PLAYER_KEYS: Dict[int, Direction] = {
    pygame.K_UP: Direction.UP, pygame.K_w: Direction.UP,
    pygame.K_DOWN: Direction.DOWN, pygame.K_s: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT, pygame.K_a: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT, pygame.K_d: Direction.RIGHT,
}


class Difficulty(Enum):
    """Selectable difficulty presets."""

    EASY = "Easy"
    NORMAL = "Normal"
    HARD = "Hard"


@dataclass(frozen=True)
class DifficultyConfig:
    """Speed and scoring parameters for a difficulty preset (speeds in cells/second)."""

    base_speed: float
    speed_per_level: float
    max_speed: float
    score_mult: float


DIFFICULTY_CONFIGS: Dict[Difficulty, DifficultyConfig] = {
    Difficulty.EASY: DifficultyConfig(5.0, 0.6, 11.0, 0.8),
    Difficulty.NORMAL: DifficultyConfig(6.5, 0.8, 15.0, 1.0),
    Difficulty.HARD: DifficultyConfig(8.0, 1.0, 19.0, 1.5),
}


@dataclass
class Settings:
    """Mutable user settings (a Settings menu and persistence arrive in later stages)."""

    quality: str = "high"      # "high" = 2x supersampled snake, "low" = 1x
    speed_scale: float = 1.0   # accessibility: global speed multiplier
    show_fps: bool = False
    colorblind: bool = False


@dataclass(frozen=True)
class Palette:
    """A complete colour theme. Each level can supply its own palette."""

    name: str
    bg_stops: Tuple[Color, ...]      # cyclic stops for the animated gradient background
    board_a: RGBA
    board_b: RGBA
    board_border: RGBA
    wall: Color
    snake_head: Color
    snake_tail: Color
    shadow: Color
    food: Color
    food_dark: Color
    food_leaf: Color
    accent: Color
    accent_dark: Color
    text: Color
    text_dim: Color
    panel: RGBA
    frost: RGBA                      # translucent wash behind pause / game-over panels
    confetti: Tuple[Color, ...]


PASTEL_MEADOW = Palette(
    name="Pastel Meadow",
    bg_stops=((255, 205, 222), (226, 210, 255), (196, 229, 255), (204, 246, 228), (255, 232, 200)),
    board_a=(255, 255, 255, 170),
    board_b=(255, 255, 255, 118),
    board_border=(255, 255, 255, 235),
    wall=(186, 168, 230),
    snake_head=(70, 200, 176),
    snake_tail=(178, 146, 246),
    shadow=(92, 64, 140),
    food=(255, 112, 136),
    food_dark=(226, 72, 106),
    food_leaf=(122, 214, 150),
    accent=(244, 114, 166),
    accent_dark=(214, 70, 130),
    text=(80, 66, 112),
    text_dim=(150, 138, 176),
    panel=(255, 255, 255, 200),
    frost=(252, 242, 255, 170),
    confetti=((255, 112, 136), (255, 206, 92), (110, 222, 186),
              (150, 172, 255), (255, 160, 220), (186, 150, 255)),
)


# Colour-blind friendly variant: a blue snake against orange food keeps strong luminance and
# hue contrast for red-green deficiencies (the default mint snake / pink food can blur together).
COLORBLIND_MEADOW = replace(
    PASTEL_MEADOW,
    name="Pastel Meadow (Colour-blind)",
    snake_head=(58, 142, 232),
    snake_tail=(160, 196, 255),
    food=(244, 150, 40),
    food_dark=(210, 108, 14),
    food_leaf=(110, 170, 120),
)


def resolve_palette(palette: Palette, colorblind: bool) -> Palette:
    """Return the colour-blind variant of ``palette`` when that mode is on and one exists."""
    if colorblind and palette is PASTEL_MEADOW:
        return COLORBLIND_MEADOW
    return palette
