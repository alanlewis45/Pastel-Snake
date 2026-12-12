"""Visual effects: glow sprites, animated gradient background, screen shake and flash."""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional, Tuple

import pygame

from .constants import Palette
from .utils import Color, mix_white, sample_gradient


def make_glow(radius: int, color: Color, falloff: float = 2.0) -> pygame.Surface:
    """Build a soft radial glow sprite (alpha falls from centre to edge).

    The sprite is drawn as concentric rings on a small surface and then smooth-scaled up;
    the bilinear filtering hides the ring banding, and it is far cheaper than a per-pixel loop.
    The surface is pre-filled with ``color`` at alpha 0 so scaling never creates dark fringes.
    """
    base = 48
    rings = 24
    small = pygame.Surface((base * 2, base * 2), pygame.SRCALPHA)
    small.fill((*color, 0))
    for k in range(rings):
        frac = 1.0 - k / rings                       # 1.0 (outer) -> ~0 (centre)
        alpha = int(255 * (1.0 - frac) ** falloff)   # transparent outside, opaque centre
        pygame.draw.circle(small, (*color, alpha), (base, base), max(1, int(base * frac)))
    size = max(2, radius * 2)
    return pygame.transform.smoothscale(small, (size, size))


class GlowCache:
    """Caches glow sprites by (radius, colour) so they are only ever built once."""

    def __init__(self) -> None:
        self._cache: Dict[Tuple[int, Color, float], pygame.Surface] = {}

    def get(self, radius: int, color: Color, falloff: float = 2.0) -> pygame.Surface:
        """Return a glow sprite. Callers should ``set_alpha`` before every blit."""
        radius = max(4, int(round(radius / 4.0)) * 4)    # quantise to keep the cache small
        key = (radius, color, falloff)
        sprite = self._cache.get(key)
        if sprite is None:
            sprite = make_glow(radius, color, falloff)
            self._cache[key] = sprite
        return sprite


class ScreenShake:
    """Trauma-based screen shake: add trauma on impacts; the offset decays on its own."""

    def __init__(self, max_offset: float = 16.0, decay: float = 1.8) -> None:
        self.max_offset = max_offset
        self.decay = decay
        self.trauma = 0.0

    def add(self, amount: float) -> None:
        """Add shake intensity (0..1, clamped)."""
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt: float) -> None:
        """Decay the shake over time."""
        self.trauma = max(0.0, self.trauma - self.decay * dt)

    @property
    def offset(self) -> Tuple[int, int]:
        """A fresh random pixel offset; magnitude scales with trauma squared."""
        if self.trauma <= 0.001:
            return (0, 0)
        mag = self.max_offset * self.trauma ** 2
        return (int(random.uniform(-1, 1) * mag), int(random.uniform(-1, 1) * mag))


class Flash:
    """A full-screen colour flash that fades out (death, level-up, power-up pickups)."""

    def __init__(self, size: Tuple[int, int]) -> None:
        self._overlay = pygame.Surface(size, pygame.SRCALPHA)
        self._color: Color = (255, 255, 255)
        self._alpha = 0.0
        self._rate = 0.0

    def trigger(self, color: Color = (255, 255, 255), strength: float = 0.6, duration: float = 0.35) -> None:
        """Start a flash of ``strength`` (0..1) fading out over ``duration`` seconds."""
        self._color = color
        self._alpha = 255.0 * strength
        self._rate = self._alpha / max(0.01, duration)

    def update(self, dt: float) -> None:
        """Fade the flash."""
        self._alpha = max(0.0, self._alpha - self._rate * dt)

    def draw(self, target: pygame.Surface) -> None:
        """Draw the flash over ``target`` (no-op when finished)."""
        if self._alpha < 1.0:
            return
        self._overlay.fill((*self._color, int(self._alpha)))
        target.blit(self._overlay, (0, 0))


class AnimatedBackground:
    """Slowly colour-shifting pastel gradient with drifting glow blobs and floating bokeh dots.

    The gradient is computed on a tiny 4x40 strip and smooth-scaled to the screen, so the
    per-frame cost is a few hundred colour lookups plus one scale - not a full-screen loop.
    """

    STRIP_W = 4
    STRIP_H = 40

    def __init__(self, size: Tuple[int, int], palette: Palette) -> None:
        self.size = size
        self._time = 0.0
        self._strip = pygame.Surface((self.STRIP_W, self.STRIP_H)).convert()
        self._cached: Optional[pygame.Surface] = None
        self._frame = 0
        self._glow = GlowCache()
        rng = random.Random(11)
        # (x fraction, y fraction, radius, speed multiplier, phase, alpha)
        self._blob_params: List[Tuple[float, float, int, float, float, int]] = [
            (0.20, 0.25, 260, 0.9, 0.0, 85), (0.80, 0.30, 230, 0.7, 1.7, 75),
            (0.35, 0.85, 280, 0.6, 3.1, 80), (0.85, 0.80, 220, 1.0, 4.4, 70),
        ]
        # (x, y0, radius, rise speed px/s, sway amplitude, phase, alpha)
        self._dots = [
            (rng.uniform(0, size[0]), rng.uniform(0, size[1]), rng.randint(5, 20),
             rng.uniform(8, 26), rng.uniform(10, 30), rng.uniform(0, 6.28), rng.randint(60, 130))
            for _ in range(16)
        ]
        self.palette = palette
        self._blobs: List[pygame.Surface] = []
        self.set_palette(palette)

    def set_palette(self, palette: Palette) -> None:
        """Switch colour theme (called when a level with its own palette starts)."""
        self.palette = palette
        stops = palette.bg_stops
        self._blobs = [
            self._glow.get(p[2], mix_white(stops[i % len(stops)], 0.55), 1.6)
            for i, p in enumerate(self._blob_params)
        ]

    def update(self, dt: float) -> None:
        """Advance the animation clock."""
        self._time += dt

    def draw(self, surface: pygame.Surface) -> None:
        """Render the background onto ``surface`` (must be the same size)."""
        t = self._time
        stops = self.palette.bg_stops
        strip, w, h = self._strip, self.STRIP_W, self.STRIP_H
        # The gradient drifts very slowly, so recolouring + rescaling it every 3rd frame is
        # invisible and saves most of the cost; other frames reuse the cached full-size image.
        self._frame += 1
        if self._cached is None or self._frame % 3 == 0:
            for y in range(h):
                base = y / (h - 1) * 0.55 + t * 0.02
                for x in range(w):
                    strip.set_at((x, y), sample_gradient(stops, base + x / (w - 1) * 0.30))
            if self._cached is None:
                self._cached = pygame.Surface(self.size).convert()
            pygame.transform.smoothscale(strip, self.size, self._cached)
        surface.blit(self._cached, (0, 0))

        W, H = self.size
        for blob, (fx, fy, _r, speed, phase, alpha) in zip(self._blobs, self._blob_params):
            cx = W * (fx + 0.12 * math.sin(t * 0.11 * speed + phase))
            cy = H * (fy + 0.10 * math.cos(t * 0.09 * speed + phase * 1.3))
            blob.set_alpha(alpha)
            surface.blit(blob, blob.get_rect(center=(int(cx), int(cy))))

        for x0, y0, r, rise, sway, phase, alpha in self._dots:
            x = x0 + math.sin(t * 0.6 + phase) * sway
            y = (y0 - t * rise) % (H + 60) - 30
            sprite = self._glow.get(r, (255, 255, 255), 0.9)   # radii are quantised -> few sprites
            sprite.set_alpha(alpha)
            surface.blit(sprite, sprite.get_rect(center=(int(x), int(y))))
