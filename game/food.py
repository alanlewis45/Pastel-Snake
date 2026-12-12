"""Food: spawning helpers and an animated (breathing, wobbling, sparkling) renderer."""
from __future__ import annotations

import math
import random
from enum import Enum
from typing import Optional, Set, Tuple

import pygame

from .constants import Cell, Palette
from .effects import GlowCache
from .utils import ease_out_back, mix_white


class FoodKind(Enum):
    """Kinds of collectible food. Power-ups and treasure food arrive in Stage 3."""

    NORMAL = "normal"


class Food:
    """A piece of food sitting on a grid cell."""

    def __init__(self, cell: Cell, spawn_time: float, kind: FoodKind = FoodKind.NORMAL) -> None:
        self.cell = cell
        self.spawn_time = spawn_time
        self.kind = kind


def pick_free_cell(cols: int, rows: int, occupied: Set[Cell]) -> Optional[Cell]:
    """Choose a random unoccupied cell, or ``None`` if the board is completely full."""
    total = cols * rows
    if len(occupied) >= total:
        return None
    if len(occupied) < total * 0.6:                      # cheap rejection sampling while sparse
        for _ in range(40):
            cell = (random.randrange(cols), random.randrange(rows))
            if cell not in occupied:
                return cell
    free = [(x, y) for x in range(cols) for y in range(rows) if (x, y) not in occupied]
    return random.choice(free) if free else None


class FoodRenderer:
    """Renders food with a pop-in spawn, breathing scale, gentle wobble, halo and sparkles."""

    def __init__(self, cell: int, palette: Palette, glow: GlowCache) -> None:
        self.cell = cell
        self.palette = palette
        self.glow = glow
        self.sprite = self._build_sprite()

    def _build_sprite(self) -> pygame.Surface:
        """Pre-render a cute berry with a stem and leaf (4x supersampled, then scaled down)."""
        pal = self.palette
        size = int(self.cell * 1.3)
        ss = 4
        big = size * ss
        s = pygame.Surface((big, big), pygame.SRCALPHA)
        s.fill((*pal.food, 0))
        cx, cy = big / 2.0, big / 2.0 + 0.05 * big
        R = 0.27 * big
        circle = pygame.draw.circle
        circle(s, pal.food_dark, (int(cx), int(cy)), int(R))
        circle(s, pal.food, (int(cx - 0.02 * R), int(cy - 0.05 * R)), int(R * 0.94))
        circle(s, mix_white(pal.food, 0.25), (int(cx - 0.10 * R), int(cy - 0.14 * R)), int(R * 0.62))
        pygame.draw.ellipse(s, (255, 255, 255, 190),
                            pygame.Rect(int(cx - 0.58 * R), int(cy - 0.66 * R), int(0.5 * R), int(0.3 * R)))
        pygame.draw.line(s, (150, 104, 120), (int(cx), int(cy - 0.9 * R)),
                         (int(cx + 0.08 * R), int(cy - 1.35 * R)), max(2, int(0.14 * R)))
        leaf = [(cx + 0.08 * R, cy - 1.15 * R), (cx + 0.45 * R, cy - 1.58 * R),
                (cx + 0.98 * R, cy - 1.36 * R), (cx + 0.62 * R, cy - 0.98 * R)]
        pygame.draw.polygon(s, pal.food_leaf, [(int(x), int(y)) for x, y in leaf])
        pygame.draw.line(s, mix_white(pal.food_leaf, -0.0), (int(leaf[0][0]), int(leaf[0][1])),
                         (int(leaf[2][0]), int(leaf[2][1])), max(1, int(0.04 * R)))
        return pygame.transform.smoothscale(s, (size, size))

    def draw(self, target: pygame.Surface, origin: Tuple[int, int], food: Food, time: float) -> None:
        """Draw ``food``; ``origin`` is the board's top-left pixel on ``target``."""
        cell = self.cell
        cx = origin[0] + (food.cell[0] + 0.5) * cell
        cy = origin[1] + (food.cell[1] + 0.5) * cell
        age = time - food.spawn_time
        appear = ease_out_back(age / 0.45)
        fade = min(1.0, age / 0.25)
        breathe = 1.0 + 0.07 * math.sin(time * 4.0)

        # contact shadow + pulsing halo
        shadow = self.glow.get(int(cell * 0.55), self.palette.shadow, 1.4)
        shadow.set_alpha(int(70 * fade))
        target.blit(shadow, shadow.get_rect(center=(int(cx), int(cy + cell * 0.30))))
        halo = self.glow.get(int(cell * (1.15 + 0.15 * math.sin(time * 4.0))), self.palette.food, 2.0)
        halo.set_alpha(int(120 * fade))
        target.blit(halo, halo.get_rect(center=(int(cx), int(cy))))

        # wobbling, breathing berry
        img = pygame.transform.rotozoom(self.sprite, 9.0 * math.sin(time * 2.3), max(0.01, appear * breathe))
        target.blit(img, img.get_rect(center=(int(cx), int(cy))))

        # orbiting sparkles
        if age > 0.3:
            for k in range(3):
                ang = time * 1.7 + k * (math.tau / 3.0)
                px = cx + math.cos(ang) * cell * 0.82
                py = cy + math.sin(ang) * cell * 0.82 * 0.9
                r = cell * 0.12 * (0.5 + 0.5 * math.sin(time * 5.0 + k * 2.0))
                if r > 0.8:
                    self._sparkle(target, px, py, r)

    @staticmethod
    def _sparkle(target: pygame.Surface, x: float, y: float, r: float) -> None:
        """A four-pointed star."""
        pts = [(x, y - r * 1.6), (x + r * 0.45, y - r * 0.45), (x + r * 1.6, y), (x + r * 0.45, y + r * 0.45),
               (x, y + r * 1.6), (x - r * 0.45, y + r * 0.45), (x - r * 1.6, y), (x - r * 0.45, y - r * 0.45)]
        pygame.draw.polygon(target, (255, 200, 84), [(int(a), int(b)) for a, b in pts])
