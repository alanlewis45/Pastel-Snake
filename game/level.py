"""Level configuration and the pre-rendered playfield (board)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet, Iterable, Optional, Tuple

import pygame

from .constants import Cell, DEFAULT_GRID, PASTEL_MEADOW, Palette
from .utils import mix_white


@dataclass(frozen=True)
class LevelConfig:
    """Static description of one level. Stage 3 will load these from ``levels_data.json``."""

    name: str
    cols: int
    rows: int
    palette: Palette
    walls: FrozenSet[Cell] = frozenset()
    target_score: Optional[int] = None


DEFAULT_LEVEL = LevelConfig("Pastel Meadow", DEFAULT_GRID[0], DEFAULT_GRID[1], PASTEL_MEADOW)


class Board:
    """The playfield: a rounded, translucent checkerboard with soft shadow and optional walls.

    Everything static is rendered exactly once in ``__init__``; drawing is a single blit.
    """

    SHADOW_MARGIN = 24
    CORNER = 26

    def __init__(self, cols: int, rows: int, cell: int, palette: Palette,
                 walls: Iterable[Cell] = ()) -> None:
        self.cols, self.rows, self.cell = cols, rows, cell
        self.palette = palette
        self.walls: FrozenSet[Cell] = frozenset(walls)
        self.pixel_size = (cols * cell, rows * cell)
        self.surface = self._render()

    # ------------------------------------------------------------------ queries
    def in_bounds(self, cell: Cell) -> bool:
        """True if ``cell`` lies inside the grid."""
        return 0 <= cell[0] < self.cols and 0 <= cell[1] < self.rows

    def is_wall(self, cell: Cell) -> bool:
        """True if ``cell`` contains a static wall."""
        return cell in self.walls

    # ------------------------------------------------------------------ drawing
    def draw(self, target: pygame.Surface, origin: Tuple[int, int]) -> None:
        """Blit the pre-rendered board with its top-left playfield pixel at ``origin``."""
        m = self.SHADOW_MARGIN
        target.blit(self.surface, (origin[0] - m, origin[1] - m))

    # ------------------------------------------------------------------ rendering
    def _render(self) -> pygame.Surface:
        pal, cell, m = self.palette, self.cell, self.SHADOW_MARGIN
        w, h = self.pixel_size
        surf = pygame.Surface((w + 2 * m, h + 2 * m), pygame.SRCALPHA)

        # Soft drop shadow: draw small, then bilinear-upscale for a free blur.
        k = 4
        small = pygame.Surface((surf.get_width() // k, surf.get_height() // k), pygame.SRCALPHA)
        small.fill((*pal.shadow, 0))
        pygame.draw.rect(small, (*pal.shadow, 74),
                         pygame.Rect(m // k, (m + 10) // k, w // k, h // k),
                         border_radius=self.CORNER // k)
        surf.blit(pygame.transform.smoothscale(small, surf.get_size()), (0, 0))
        # Clear the shadow *under* the board so it only shows around the edges; otherwise it
        # would tint the translucent tiles grey.
        surf.fill((255, 255, 255, 0), pygame.Rect(m + 6, m + 6, w - 12, h - 12), special_flags=pygame.BLEND_RGBA_MULT)

        # Checkerboard tiles, clipped to anti-aliased rounded corners with a mask.
        tiles = pygame.Surface((w, h), pygame.SRCALPHA)
        for x in range(self.cols):
            for y in range(self.rows):
                color = pal.board_a if (x + y) % 2 == 0 else pal.board_b
                tiles.fill(color, (x * cell, y * cell, cell, cell))
        mask_big = pygame.Surface((w * 2, h * 2), pygame.SRCALPHA)
        mask_big.fill((255, 255, 255, 0))
        pygame.draw.rect(mask_big, (255, 255, 255, 255), mask_big.get_rect(), border_radius=self.CORNER * 2)
        tiles.blit(pygame.transform.smoothscale(mask_big, (w, h)), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(tiles, (m, m))

        # Walls (rounded pastel blocks).
        if self.walls:
            wall = self._wall_sprite()
            for (cx, cy) in self.walls:
                surf.blit(wall, (m + cx * cell, m + cy * cell))

        # Bright rounded border.
        border_big = pygame.Surface((w * 2, h * 2), pygame.SRCALPHA)
        border_big.fill((*pal.board_border[:3], 0))
        pygame.draw.rect(border_big, pal.board_border, border_big.get_rect(), width=8,
                         border_radius=self.CORNER * 2)
        surf.blit(pygame.transform.smoothscale(border_big, (w, h)), (m, m))
        return surf

    def _wall_sprite(self) -> pygame.Surface:
        """A single rounded wall block, supersampled 4x for smooth edges."""
        cell, ss = self.cell, 4
        big = pygame.Surface((cell * ss, cell * ss), pygame.SRCALPHA)
        big.fill((*self.palette.wall, 0))
        inset = int(cell * 0.06 * ss)
        rect = pygame.Rect(inset, inset, cell * ss - 2 * inset, cell * ss - 2 * inset)
        pygame.draw.rect(big, self.palette.wall, rect, border_radius=int(cell * 0.28 * ss))
        top = pygame.Rect(rect.x + int(cell * 0.1 * ss), rect.y + int(cell * 0.08 * ss),
                          rect.w - int(cell * 0.2 * ss), int(rect.h * 0.34))
        pygame.draw.rect(big, mix_white(self.palette.wall, 0.45), top, border_radius=int(cell * 0.16 * ss))
        return pygame.transform.smoothscale(big, (cell, cell))
