"""Small math and colour helpers shared across the game."""
from __future__ import annotations

import math
from typing import Sequence, Tuple

Color = Tuple[int, int, int]


def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp ``value`` into the inclusive range ``[lo, hi]``."""
    return lo if value < lo else hi if value > hi else value


def lerp(a: float, b: float, t: float) -> float:
    """Linearly interpolate between ``a`` and ``b``."""
    return a + (b - a) * t


def lerp_color(c1: Color, c2: Color, t: float) -> Color:
    """Linearly interpolate between two RGB colours (``t`` is clamped to 0..1)."""
    t = clamp(t, 0.0, 1.0)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def mix_white(color: Color, amount: float) -> Color:
    """Blend ``color`` towards white by ``amount`` (0..1)."""
    return lerp_color(color, (255, 255, 255), amount)


def mix_black(color: Color, amount: float) -> Color:
    """Blend ``color`` towards black by ``amount`` (0..1)."""
    return lerp_color(color, (0, 0, 0), amount)


def sample_gradient(stops: Sequence[Color], u: float) -> Color:
    """Sample a *cyclic* multi-stop gradient. ``u`` wraps around every 1.0."""
    n = len(stops)
    pos = (u % 1.0) * n
    i = int(pos) % n
    return lerp_color(stops[i], stops[(i + 1) % n], pos - int(pos))


def ease_out_cubic(t: float) -> float:
    """Decelerating ease (fast start, soft landing)."""
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t: float) -> float:
    """Accelerating ease."""
    t = clamp(t, 0.0, 1.0)
    return t * t * t


def ease_out_back(t: float, overshoot: float = 1.70158) -> float:
    """Ease that overshoots slightly before settling - great for pop-in effects."""
    t = clamp(t, 0.0, 1.0) - 1.0
    return t * t * ((overshoot + 1.0) * t + overshoot) + 1.0


def ease_in_out_sine(t: float) -> float:
    """Smooth S-curve."""
    t = clamp(t, 0.0, 1.0)
    return -(math.cos(math.pi * t) - 1.0) / 2.0
