"""Object-pooled particle system (fixed capacity, zero allocation while running)."""
from __future__ import annotations

import math
import random
from typing import Sequence, Tuple

import pygame

from .utils import Color


class Particle:
    """One pooled particle. Instances are created once and recycled forever."""

    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "gravity", "drag")

    def __init__(self) -> None:
        self.x = self.y = self.vx = self.vy = 0.0
        self.life = self.max_life = 1.0
        self.size = 4.0
        self.color: Color = (255, 255, 255)
        self.gravity = 0.0
        self.drag = 0.0


class ParticlePool:
    """A fixed-size pool of particles drawn onto one reusable alpha layer.

    Active particles always occupy ``_items[:_count]``. Killing one swaps it with the last
    active particle, so the update loop never allocates and never shifts a list.
    """

    def __init__(self, capacity: int, layer_size: Tuple[int, int]) -> None:
        self._items = [Particle() for _ in range(capacity)]
        self._count = 0
        self._layer = pygame.Surface(layer_size, pygame.SRCALPHA)

    @property
    def count(self) -> int:
        """Number of live particles."""
        return self._count

    def clear(self) -> None:
        """Remove every particle."""
        self._count = 0

    def emit(self, x: float, y: float, vx: float, vy: float, life: float, size: float,
             color: Color, gravity: float = 0.0, drag: float = 0.0) -> None:
        """Spawn one particle. Silently dropped when the pool is full (hard cap)."""
        if self._count >= len(self._items):
            return
        p = self._items[self._count]
        self._count += 1
        p.x, p.y, p.vx, p.vy = x, y, vx, vy
        p.life = p.max_life = life
        p.size, p.color, p.gravity, p.drag = size, color, gravity, drag

    def burst(self, x: float, y: float, colors: Sequence[Color], count: int,
              speed: Tuple[float, float] = (80.0, 300.0), life: Tuple[float, float] = (0.45, 0.95),
              size: Tuple[float, float] = (3.0, 7.5), gravity: float = 260.0, drag: float = 2.2) -> None:
        """Emit ``count`` particles flying outward in random directions."""
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            spd = random.uniform(*speed)
            self.emit(x, y, math.cos(angle) * spd, math.sin(angle) * spd,
                      random.uniform(*life), random.uniform(*size), random.choice(colors), gravity, drag)

    def update(self, dt: float) -> None:
        """Integrate motion (velocity damping + gravity) and retire expired particles."""
        items = self._items
        i = 0
        while i < self._count:
            p = items[i]
            p.life -= dt
            if p.life <= 0.0:
                self._count -= 1
                items[i], items[self._count] = items[self._count], items[i]
                continue                                  # re-test the particle swapped into slot i
            damp = max(0.0, 1.0 - p.drag * dt)
            p.vx *= damp
            p.vy = p.vy * damp + p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            i += 1

    def draw(self, target: pygame.Surface) -> None:
        """Draw all live particles (a soft halo plus a solid core) onto ``target``."""
        if self._count == 0:
            return
        layer = self._layer
        layer.fill((0, 0, 0, 0))
        circle = pygame.draw.circle
        for i in range(self._count):
            p = self._items[i]
            k = p.life / p.max_life                        # 1 -> 0 over the particle's life
            alpha = int(255 * min(1.0, k * 1.6))
            radius = max(1.0, p.size * (0.35 + 0.65 * k))
            pos = (int(p.x), int(p.y))
            r, g, b = p.color
            circle(layer, (r, g, b, alpha // 2), pos, int(radius * 1.6) + 1)
            circle(layer, (r, g, b, alpha), pos, int(radius))
        target.blit(layer, (0, 0))
