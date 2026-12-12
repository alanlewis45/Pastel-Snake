"""Main menu: animated title, a wiggling mascot snake chasing a berry, difficulty selector."""
from __future__ import annotations

import math
from typing import List

import pygame

from ..constants import DEFAULT_GRID, Difficulty, PASTEL_MEADOW, WINDOW_SIZE
from ..engine import Engine, Scene
from ..food import Food, FoodRenderer
from ..level import DEFAULT_LEVEL
from ..snake import SnakeRenderer
from ..ui import Button, Segmented
from ..utils import clamp, ease_out_back, ease_out_cubic, lerp_color, mix_white
from .play import PlayScene
from .settings import SettingsScene

TITLE = "Pastel Snake"
DIFFICULTIES: List[Difficulty] = [Difficulty.EASY, Difficulty.NORMAL, Difficulty.HARD]


class MenuScene(Scene):
    """The title screen."""

    DECO_W, DECO_H, DECO_SS = 560, 140, 2
    SEGMENTS = 16

    def __init__(self, engine: Engine) -> None:
        super().__init__(engine)
        ui = engine.ui
        W, H = WINDOW_SIZE
        cx = W // 2
        self.t = 0.0
        self.panel = pygame.Rect(cx - 260, 312, 520, 392)

        idx = DIFFICULTIES.index(engine.save.last_difficulty)
        seg = pygame.Rect(0, 0, 420, 52)
        seg.center = (cx, 383)
        self.difficulty = Segmented(ui, seg, [d.value for d in DIFFICULTIES], idx, self._on_difficulty, 22)

        self.buttons = [
            Button(ui, pygame.Rect(cx - 150, 458, 300, 62), "Play", self._play, True, 32),
            Button(ui, pygame.Rect(cx - 150, 536, 300, 58), "Settings", self._settings, False, 26),
            Button(ui, pygame.Rect(cx - 150, 610, 300, 58), "Quit", engine.quit, False, 26),
        ]

        # Mascot snake is drawn 2x on a scratch surface and smooth-scaled down (anti-aliasing).
        self._deco_big = pygame.Surface((self.DECO_W * self.DECO_SS, self.DECO_H * self.DECO_SS), pygame.SRCALPHA)
        self._berry_renderer = FoodRenderer(44, PASTEL_MEADOW, engine.glow)
        self._berry = Food((0, 0), -10.0)             # spawned "long ago" so it is fully grown

    # ------------------------------------------------------------------ actions
    @property
    def selected(self) -> Difficulty:
        """The currently highlighted difficulty."""
        return DIFFICULTIES[self.difficulty.index]

    def _on_difficulty(self, _index: int) -> None:
        self.engine.save.set_last_difficulty(self.selected)

    def _play(self) -> None:
        self.engine.change_scene(PlayScene(self.engine, DEFAULT_LEVEL, self.selected))

    def _settings(self) -> None:
        self.engine.change_scene(SettingsScene(self.engine, lambda: MenuScene(self.engine)))

    # ------------------------------------------------------------------ scene API
    def on_enter(self) -> None:
        """Menus always use the default theme."""
        self.engine.set_palette(PASTEL_MEADOW)

    def handle_event(self, event: pygame.event.Event) -> None:
        """Mouse and keyboard input."""
        self.difficulty.handle_event(event)
        for b in self.buttons:
            b.handle_event(event)
        if event.type != pygame.KEYDOWN:
            return
        k = event.key
        if k in (pygame.K_RETURN, pygame.K_SPACE):
            self._play()
        elif k in (pygame.K_LEFT, pygame.K_a):
            self.difficulty.step(-1)
        elif k in (pygame.K_RIGHT, pygame.K_d):
            self.difficulty.step(1)
        elif k == pygame.K_s:
            self._settings()
        elif k in (pygame.K_ESCAPE, pygame.K_q):
            self.engine.quit()

    def update(self, dt: float) -> None:
        """Advance animations."""
        self.t += dt
        self.difficulty.update(dt)
        for b in self.buttons:
            b.update(dt)

    # ------------------------------------------------------------------ drawing
    def draw(self, surface: pygame.Surface) -> None:
        """Draw title, mascot, selector and buttons."""
        ui, pal = self.engine.ui, self.engine.palette
        W, H = WINDOW_SIZE
        cx, t = W // 2, self.t

        self._draw_title(surface, cx, 128)
        sub = clamp((t - 0.9) / 0.5, 0.0, 1.0)
        ui.draw_text(surface, "a cosy little snake game", 22, pal.text_dim, (cx, 196), alpha=int(255 * sub))
        self._draw_mascot(surface, cx - self.DECO_W // 2, 268 - self.DECO_H // 2, clamp((t - 0.5) / 0.5, 0, 1))

        a = int(255 * clamp((t - 0.35) / 0.45, 0.0, 1.0))
        rise = int((1.0 - ease_out_cubic((t - 0.35) / 0.6)) * 36)
        ui.draw_panel(surface, self.panel.move(0, rise), radius=36, alpha=a)
        ui.draw_text(surface, "DIFFICULTY", 15, pal.text_dim, (cx, 345 + rise), alpha=a)
        self.difficulty.rect.centery = 383 + rise
        self.difficulty.draw(surface, alpha=a)
        best = self.engine.save.get_best(self.selected)
        ui.draw_text(surface, f"Best score   {best:,}", 20, pal.text, (cx, 428 + rise), alpha=a)
        for i, b in enumerate(self.buttons):
            delay = 0.5 + i * 0.1
            ba = int(255 * clamp((t - delay) / 0.35, 0.0, 1.0))
            b.draw(surface, alpha=ba, dy=rise)

        ui.draw_text(surface, "Arrow keys / WASD to steer   -   P to pause   -   F11 fullscreen", 16,
                     pal.text_dim, (cx, 738), alpha=a)

    def _draw_title(self, surface: pygame.Surface, cx: int, cy: int) -> None:
        """Letters drop in one by one, then bob gently and slowly cycle colour."""
        ui, pal = self.engine.ui, self.engine.palette
        size = 96
        widths = [ui.text(ch, size, pal.text).get_width() for ch in TITLE]
        x = cx - sum(widths) // 2
        for i, ch in enumerate(TITLE):
            p = ease_out_back((self.t - i * 0.06) / 0.55)
            a = int(255 * clamp((self.t - i * 0.06) / 0.25, 0.0, 1.0))
            bob = math.sin(self.t * 2.2 + i * 0.55) * 7.0
            base = pal.confetti[i % len(pal.confetti)]
            color = lerp_color(base, pal.accent_dark, 0.35 + 0.25 * math.sin(self.t * 1.4 + i))
            if ch != " ":
                ui.draw_text(surface, ch, size, color, (x, int(cy + bob + (1.0 - p) * -70)),
                             anchor="midleft", alpha=a, shadow=True)
            x += widths[i]

    def _draw_mascot(self, surface: pygame.Surface, left: int, top: int, appear: float) -> None:
        """A cute snake wiggling towards a berry; drawn as a smooth tube with eyes."""
        if appear <= 0.01:
            return
        pal, ss, t, n = PASTEL_MEADOW, self.DECO_SS, self.t, self.SEGMENTS
        big = self._deco_big
        big.fill((*pal.snake_head, 0))

        head_x, mid_y = self.DECO_W - 92, self.DECO_H / 2
        pts, radii, colors = [], [], []
        for i in range(n):
            u = i / (n - 1)
            amp = 7 + 17 * u                                  # the tail swings wider than the head
            x = head_x - i * 25 + math.sin(t * 2.0) * 3
            y = mid_y + math.sin(t * 3.4 - i * 0.62) * amp
            pts.append((x, y))
            radii.append(21 - 12 * u ** 0.8)
            colors.append(lerp_color(pal.snake_head, pal.snake_tail, u))

        tube = SnakeRenderer._tube
        tube(big, pts, radii, colors, ss)
        tube(big, pts, radii, [mix_white(c, 0.42) for c in colors], ss, radius_mul=0.38, rel_offset=(-0.22, -0.34))
        hx, hy = pts[0]
        dx, dy = pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]
        ang = math.atan2(dy, dx)
        for side in (-1, 1):
            ex = hx + math.cos(ang) * 5 + math.cos(ang + math.pi / 2) * 8 * side
            ey = hy + math.sin(ang) * 5 + math.sin(ang + math.pi / 2) * 8 * side
            pygame.draw.circle(big, (255, 255, 255), (int(ex * ss), int(ey * ss)), 6 * ss)
            pygame.draw.circle(big, (74, 60, 100), (int((ex + math.cos(ang) * 2) * ss),
                                                    int((ey + math.sin(ang) * 2) * ss)), int(3.4 * ss))

        small = pygame.transform.smoothscale(big, (self.DECO_W, self.DECO_H))
        small.set_alpha(int(255 * appear))
        surface.blit(small, (left, top))

        # The berry hovers just in front of the snake's mouth.
        bx = left + head_x + 58
        by = top + mid_y + math.sin(t * 2.6) * 5
        self._berry_renderer.draw(surface, (int(bx) - 22, int(by) - 22), self._berry, t)
