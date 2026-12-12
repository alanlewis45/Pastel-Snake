"""The Snake: grid logic with smooth visual interpolation, plus its glowing renderer.

The snake *logic* moves one whole cell per tick. For rendering, every segment is slid from
its previous cell to its current cell by ``progress`` (0..1 through the current tick), which
gives perfectly smooth, frame-rate independent motion on top of classic grid rules.
"""
from __future__ import annotations

import math
from collections import deque
from typing import Deque, List, Optional, Sequence, Tuple, Union

import pygame

from .constants import Cell, Direction, INPUT_QUEUE_SIZE, Palette
from .utils import clamp, lerp_color, mix_white

Point = Tuple[float, float]


class Snake:
    """Grid-based snake state (no drawing)."""

    def __init__(self, start: Cell, direction: Direction = Direction.RIGHT, length: int = 4) -> None:
        x, y = start
        self.cells: Deque[Cell] = deque((x - direction.dx * i, y - direction.dy * i) for i in range(length))
        self.prev_cells: List[Cell] = list(self.cells)
        self.direction = direction
        self.grow_pending = 0
        self._queue: Deque[Direction] = deque()

    # ------------------------------------------------------------------ state
    @property
    def head(self) -> Cell:
        """Current head cell."""
        return self.cells[0]

    def occupies(self, cell: Cell, ignore_tail: bool = False) -> bool:
        """True if ``cell`` is part of the body (optionally ignoring the tail tip)."""
        if ignore_tail:
            return any(c == cell for c in list(self.cells)[:-1])
        return cell in self.cells

    # ------------------------------------------------------------------ input
    def queue_direction(self, new_dir: Direction) -> bool:
        """Buffer a turn. Reversals and duplicates are rejected. Returns True if accepted."""
        last = self._queue[-1] if self._queue else self.direction
        if new_dir == last or new_dir == last.opposite:
            return False
        if len(self._queue) >= INPUT_QUEUE_SIZE:
            return False
        self._queue.append(new_dir)
        return True

    def next_direction(self) -> Direction:
        """The direction the next tick will move in."""
        return self._queue[0] if self._queue else self.direction

    def peek_head(self) -> Cell:
        """Where the head will be after the next tick (no state change)."""
        d = self.next_direction()
        return (self.cells[0][0] + d.dx, self.cells[0][1] + d.dy)

    # ------------------------------------------------------------------ movement
    def advance(self) -> Cell:
        """Move one cell. The caller must have already validated ``peek_head()``."""
        if self._queue:
            self.direction = self._queue.popleft()
        self.prev_cells = list(self.cells)
        hx, hy = self.cells[0]
        new_head = (hx + self.direction.dx, hy + self.direction.dy)
        self.cells.appendleft(new_head)
        if self.grow_pending > 0:
            self.grow_pending -= 1           # keep the tail: the snake gets longer
        else:
            self.cells.pop()
        return new_head

    # ------------------------------------------------------------------ rendering helpers
    def interpolated_points(self, progress: float) -> List[Point]:
        """Segment positions in (fractional) grid units, blended from previous to current cell."""
        prev = self.prev_cells
        last = len(prev) - 1
        pts: List[Point] = []
        for i, (cx, cy) in enumerate(self.cells):
            px, py = prev[i if i <= last else last]
            if abs(cx - px) > 1 or abs(cy - py) > 1:     # teleport (portal / wrap): don't slide across
                px, py = cx, cy
            pts.append((px + (cx - px) * progress, py + (cy - py) * progress))
        return pts

    def head_point(self, progress: float) -> Point:
        """Interpolated head position in grid units (cheap alternative to the full list)."""
        (cx, cy), (px, py) = self.cells[0], self.prev_cells[0]
        if abs(cx - px) > 1 or abs(cy - py) > 1:
            px, py = cx, cy
        return (px + (cx - px) * progress, py + (cy - py) * progress)


def _chaikin(points: Sequence[Point], ts: Sequence[float]) -> Tuple[List[Point], List[float]]:
    """One round of Chaikin corner-cutting: turns the grid polyline into a smooth curve.

    Each segment (P, Q) is replaced by the points 25% and 75% along it; the interpolated
    parameter ``ts`` (0 = head, 1 = tail) is carried along for colour and thickness.
    """
    if len(points) < 3:
        return list(points), list(ts)
    out: List[Point] = [points[0]]
    out_t: List[float] = [ts[0]]
    for i in range(len(points) - 1):
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        t0, t1 = ts[i], ts[i + 1]
        out.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
        out_t.append(0.75 * t0 + 0.25 * t1)
        out.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        out_t.append(0.25 * t0 + 0.75 * t1)
    out.append(points[-1])
    out_t.append(ts[-1])
    return out, out_t


ColorSpec = Union[Tuple[int, ...], Sequence[Tuple[int, ...]]]


class SnakeRenderer:
    """Draws the snake as a smooth glowing gradient tube with a soft shadow, eyes and a tongue.

    Every layer is allocated once and reused, and each frame only the snake's *bounding box*
    is cleared, drawn, scaled and blitted - so a short snake costs far less than a full board:

      * shadow + glow - the tube drawn at 1/5 scale (a fat translucent gradient tube for the
                        bloom, a dark offset silhouette for the shadow), composited at that
                        tiny size and bilinear-upscaled once: a nearly free blur
      * main          - the crisp tube, optionally supersampled 2x and smooth-scaled down for
                        anti-aliased edges (``supersample=1`` is the fast low-quality path)
    """

    HEAD_R = 0.47      # radii as a fraction of one cell
    TAIL_R = 0.30
    HEAD_BUMP = 0.53
    DIV = 5            # scale divisor for the shadow / glow layers

    def __init__(self, board_px: Tuple[int, int], cell: int, palette: Palette, supersample: int = 2) -> None:
        self.cell = cell
        self.palette = palette
        self.ss = max(1, int(supersample))
        self.size = board_px
        w, h = board_px
        d = self.DIV
        self._main = pygame.Surface((w * self.ss, h * self.ss), pygame.SRCALPHA)
        small = (max(2, w // d), max(2, h // d))
        self._sh_small = pygame.Surface(small, pygame.SRCALPHA)
        self._gl_small = pygame.Surface(small, pygame.SRCALPHA)
        self._fx_small = pygame.Surface(small, pygame.SRCALPHA)

    # ------------------------------------------------------------------ low-level tube
    @staticmethod
    def _tube(surface: pygame.Surface, pts: Sequence[Point], radii: Sequence[float], colors: ColorSpec,
              scale: float, offset: Point = (0.0, 0.0), radius_mul: float = 1.0,
              rel_offset: Point = (0.0, 0.0)) -> None:
        """Draw a variable-width tube from tail to head as overlapping circles joined by lines.

        ``rel_offset`` shifts each circle by a fraction of its own radius (used for the
        highlight so it always stays inside the body, even where the tail tapers).
        """
        single = isinstance(colors[0], int)
        ox, oy = offset
        circle, line = pygame.draw.circle, pygame.draw.line
        prev: Optional[Tuple[int, int, float]] = None
        for i in range(len(pts) - 1, -1, -1):
            r = max(1.0, radii[i] * scale * radius_mul)
            x = int(pts[i][0] * scale + ox + rel_offset[0] * r)
            y = int(pts[i][1] * scale + oy + rel_offset[1] * r)
            col = colors if single else colors[i]
            if prev is not None:
                line(surface, col, (prev[0], prev[1]), (x, y), max(1, int(2 * min(r, prev[2]))))
            circle(surface, col, (x, y), int(r))
            prev = (x, y, r)

    # ------------------------------------------------------------------ main draw
    def draw(self, target: pygame.Surface, origin: Tuple[int, int], snake: Snake, progress: float,
             time: float, alpha: float = 1.0, look_at: Optional[Point] = None) -> None:
        """Draw the snake onto ``target``; ``origin`` is the board's top-left pixel on ``target``."""
        if alpha <= 0.01:
            return
        pal, cell, ss, D = self.palette, self.cell, self.ss, self.DIV
        raw = snake.interpolated_points(progress)
        n = len(raw)
        px = [((x + 0.5) * cell, (y + 0.5) * cell) for x, y in raw]
        denom = max(1, n - 1)
        pts, tt = _chaikin(px, [i / denom for i in range(n)])

        wave = time * 5.0
        radii = [cell * (self.HEAD_R + (self.TAIL_R - self.HEAD_R) * (t ** 0.7))
                 * (1.0 + 0.035 * math.sin(wave - t * n * 0.8)) for t in tt]
        colors = [lerp_color(pal.snake_head, pal.snake_tail, t) for t in tt]
        a255 = int(255 * clamp(alpha, 0.0, 1.0))

        # Bounding box of everything we draw, aligned to the shadow/glow scale divisor.
        w, h = self.size
        margin = cell * 1.35
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0 = max(0, int(min(xs) - margin) // D * D)
        y0 = max(0, int(min(ys) - margin) // D * D)
        x1 = min((w // D) * D, -(-int(max(xs) + margin) // D) * D)
        y1 = min((h // D) * D, -(-int(max(ys) + margin) // D) * D)
        bw, bh = x1 - x0, y1 - y0
        if bw <= 0 or bh <= 0:
            return
        rect = pygame.Rect(x0, y0, bw, bh)
        srect = pygame.Rect(x0 // D, y0 // D, bw // D, bh // D)
        dest = (origin[0] + x0, origin[1] + y0)

        # 1) shadow + glow, composited small then upscaled once ------------------
        k = 1.0 / D
        sh = self._sh_small.subsurface(srect)
        sh.fill((*pal.shadow, 0))
        self._tube(sh, pts, radii, (*pal.shadow, 120), k,
                   offset=(-x0 * k + cell * 0.08 * k, -y0 * k + cell * 0.24 * k))
        gl = self._gl_small.subsurface(srect)
        gl.fill((*pal.snake_head, 0))
        self._tube(gl, pts, radii, [(*c, 96) for c in colors], k, offset=(-x0 * k, -y0 * k), radius_mul=1.9)
        fx = self._fx_small.subsurface(srect)
        fx.fill((*pal.shadow, 0))
        fx.blit(sh, (0, 0))
        fx.blit(gl, (0, 0))
        # Cheap blur: shrink then re-grow at the tiny size to soften the hard stair-stepped edges.
        tiny = pygame.transform.smoothscale(fx, (max(1, fx.get_width() // 2), max(1, fx.get_height() // 2)))
        fx = pygame.transform.smoothscale(tiny, (fx.get_width(), fx.get_height()))
        halo = pygame.transform.smoothscale(fx, (bw, bh))   # small bbox -> cheap allocation
        halo.set_alpha(a255)
        target.blit(halo, dest)

        # 2) crisp body ----------------------------------------------------------
        main = self._main
        mrect = pygame.Rect(x0 * ss, y0 * ss, bw * ss, bh * ss)
        main.fill((*pal.snake_head, 0), mrect)
        off = (0.0, 0.0)          # `main` is board-sized, so it uses board coordinates directly
        hx, hy = px[0]
        d = snake.direction
        self._draw_tongue(main, hx, hy, d, time, off)
        self._tube(main, pts, radii, colors, ss, offset=off)
        pygame.draw.circle(main, colors[0], (int(hx * ss + off[0]), int(hy * ss + off[1])),
                           int(cell * self.HEAD_BUMP * ss))
        # glossy highlight stripe + pastel spots
        self._tube(main, pts, radii, [mix_white(c, 0.42) for c in colors], ss, offset=off,
                   radius_mul=0.38, rel_offset=(-0.22, -0.34))
        for i in range(2, n - 1, 2):
            t = i / denom
            r = cell * (self.HEAD_R + (self.TAIL_R - self.HEAD_R) * (t ** 0.7))
            c = lerp_color(pal.snake_head, pal.snake_tail, t)
            pygame.draw.circle(main, mix_white(c, 0.55),
                               (int(px[i][0] * ss + off[0]), int(px[i][1] * ss + off[1])),
                               max(1, int(r * 0.2 * ss)))
        self._draw_eyes(main, hx, hy, d, time, look_at, origin, off)

        body = pygame.transform.smoothscale(main.subsurface(mrect), (bw, bh)) if ss > 1 \
            else main.subsurface(mrect)
        body.set_alpha(a255)
        target.blit(body, dest)

    # ------------------------------------------------------------------ face
    def _draw_tongue(self, surf: pygame.Surface, hx: float, hy: float, d: Direction, time: float,
                     off: Point) -> None:
        """A tiny forked tongue that flicks out for a moment every few seconds."""
        phase = time % 3.2
        if phase > 0.4:
            return
        ext = math.sin(phase / 0.4 * math.pi)
        cell, ss = self.cell, self.ss
        base = (hx + d.dx * cell * 0.38, hy + d.dy * cell * 0.38)
        length = cell * 0.62 * ext
        tip = (base[0] + d.dx * length, base[1] + d.dy * length)
        col = (255, 120, 156)
        width = max(2, int(cell * 0.07 * ss))

        def P(p: Point) -> Tuple[int, int]:
            return (int(p[0] * ss + off[0]), int(p[1] * ss + off[1]))

        pygame.draw.line(surf, col, P(base), P(tip), width)
        for sign in (-1, 1):
            ang = math.atan2(d.dy, d.dx) + sign * 0.55
            fork = (tip[0] + math.cos(ang) * length * 0.35, tip[1] + math.sin(ang) * length * 0.35)
            pygame.draw.line(surf, col, P(tip), P(fork), width)

    def _draw_eyes(self, surf: pygame.Surface, hx: float, hy: float, d: Direction, time: float,
                   look_at: Optional[Point], origin: Tuple[int, int], off: Point) -> None:
        """Two big friendly eyes that glance towards the food and blink now and then."""
        cell, ss = self.cell, self.ss
        perp = (-d.dy, d.dx)
        eye_r = cell * 0.155
        blink = (time % 4.2) < 0.12
        look = (0.0, 0.0)
        if look_at is not None:
            lx, ly = look_at[0] - origin[0] - hx, look_at[1] - origin[1] - hy
            dist = math.hypot(lx, ly)
            if dist > 1.0:
                look = (lx / dist, ly / dist)

        def P(x: float, y: float) -> Tuple[int, int]:
            return (int(x * ss + off[0]), int(y * ss + off[1]))

        for side in (-1, 1):
            ex = hx + d.dx * cell * 0.13 + perp[0] * cell * 0.21 * side
            ey = hy + d.dy * cell * 0.13 + perp[1] * cell * 0.21 * side
            if blink:
                pygame.draw.line(surf, (74, 60, 100), P(ex - perp[0] * eye_r, ey - perp[1] * eye_r),
                                 P(ex + perp[0] * eye_r, ey + perp[1] * eye_r), max(2, int(cell * 0.05 * ss)))
                continue
            pygame.draw.circle(surf, (255, 255, 255), P(ex, ey), int(eye_r * ss))
            shift = eye_r * 0.32
            pxp = ex + (look[0] * 0.8 + d.dx * 0.35) * shift
            pyp = ey + (look[1] * 0.8 + d.dy * 0.35) * shift
            pygame.draw.circle(surf, (74, 60, 100), P(pxp, pyp), int(eye_r * 0.6 * ss))
            pygame.draw.circle(surf, (255, 255, 255), P(pxp - eye_r * 0.2, pyp - eye_r * 0.22),
                               max(1, int(eye_r * 0.2 * ss)))
