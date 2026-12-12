"""Settings screen: game speed, graphics quality, colour-blind mode and FPS counter."""
from __future__ import annotations

from typing import Callable, List, Optional

import pygame

from ..constants import WINDOW_SIZE
from ..engine import Engine, Scene
from ..ui import Button, Segmented
from ..utils import clamp, ease_out_cubic


class _Row:
    """One settings row: a label, a hint, and a Segmented control."""

    def __init__(self, label: str, hint: str, control: Segmented) -> None:
        self.label, self.hint, self.control = label, hint, control


class SettingsScene(Scene):
    """Edit and persist user settings.

    ``back`` is a factory returning the scene to return to; the pause menu passes one that
    returns the paused game itself, so opening settings mid-run never loses progress.
    """

    SPEEDS = [0.5, 0.75, 1.0, 1.25, 1.5]
    SPEED_LABELS = ["0.5x", "0.75x", "1x", "1.25x", "1.5x"]

    def __init__(self, engine: Engine, back: Callable[[], Scene], from_game: bool = False) -> None:
        super().__init__(engine)
        self.back = back
        self.from_game = from_game
        self.t = 0.0
        self.focus = 0
        W, H = WINDOW_SIZE
        self.panel = pygame.Rect(0, 0, 760, 378)
        self.panel.center = (W // 2, 340)
        s, ui = engine.settings, engine.ui

        def nearest(values: List[float], v: float) -> int:
            return min(range(len(values)), key=lambda i: abs(values[i] - v))

        specs = [
            ("Game speed", "Scales how fast the snake moves", self.SPEED_LABELS, nearest(self.SPEEDS, s.speed_scale),
             self._set_speed),
            ("Graphics quality", "Low skips the snake's anti-aliasing (applies next run)", ["High", "Low"],
             0 if s.quality == "high" else 1, self._set_quality),
            ("Colour-blind mode", "Blue snake and orange food (applies next run)", ["Off", "On"],
             1 if s.colorblind else 0, self._set_colorblind),
            ("Show FPS", "Frame-rate counter (also F3)", ["Off", "On"], 1 if s.show_fps else 0, self._set_fps),
        ]
        self.rows: List[_Row] = []
        top = self.panel.y + 78
        for i, (label, hint, options, idx, cb) in enumerate(specs):
            seg_w = 78 if len(options) > 2 else 110
            rect = pygame.Rect(0, 0, seg_w * len(options), 46)
            rect.midright = (self.panel.right - 44, top + i * 72)
            self.rows.append(_Row(label, hint, Segmented(ui, rect, options, idx, cb, 18)))

        self.back_button = Button(ui, pygame.Rect(W // 2 - 150, 560, 300, 58), "Back", self._go_back, True, 28)

    # ------------------------------------------------------------------ setting callbacks
    def _persist(self) -> None:
        self.engine.save.save()

    def _set_speed(self, i: int) -> None:
        self.engine.settings.speed_scale = self.SPEEDS[i]
        self._persist()

    def _set_quality(self, i: int) -> None:
        self.engine.settings.quality = "high" if i == 0 else "low"
        self._persist()

    def _set_colorblind(self, i: int) -> None:
        self.engine.settings.colorblind = bool(i)
        self._persist()

    def _set_fps(self, i: int) -> None:
        self.engine.settings.show_fps = bool(i)
        self._persist()

    def _go_back(self) -> None:
        self.engine.change_scene(self.back())

    # ------------------------------------------------------------------ scene API
    def on_enter(self) -> None:
        """Use the default theme while in settings."""
        from ..constants import PASTEL_MEADOW
        self.engine.set_palette(PASTEL_MEADOW)

    def handle_event(self, event: pygame.event.Event) -> None:
        """Mouse clicks and keyboard navigation."""
        self.back_button.handle_event(event)
        for row in self.rows:
            row.control.handle_event(event)
        if event.type != pygame.KEYDOWN:
            return
        k = event.key
        if k in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN):
            self._go_back()
        elif k in (pygame.K_UP, pygame.K_w):
            self.focus = (self.focus - 1) % len(self.rows)
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.focus = (self.focus + 1) % len(self.rows)
        elif k in (pygame.K_LEFT, pygame.K_a):
            self.rows[self.focus].control.step(-1)
        elif k in (pygame.K_RIGHT, pygame.K_d):
            self.rows[self.focus].control.step(1)

    def update(self, dt: float) -> None:
        """Animate controls."""
        self.t += dt
        self.back_button.update(dt)
        for row in self.rows:
            row.control.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw the title, panel, rows and back button."""
        ui, pal = self.engine.ui, self.engine.palette
        W, _ = WINDOW_SIZE
        a = int(255 * clamp(self.t / 0.35, 0.0, 1.0))
        slide = int((1.0 - ease_out_cubic(self.t / 0.45)) * 30)

        ui.draw_text(surface, "Settings", 58, pal.text, (W // 2, 78 + slide), alpha=a, shadow=True)
        panel = self.panel.move(0, slide)
        ui.draw_panel(surface, panel, radius=34, alpha=a)

        for i, row in enumerate(self.rows):
            y = row.control.rect.centery
            row.control.rect.centery = y + slide
            focused = i == self.focus
            if focused:
                pygame.draw.circle(surface, pal.accent, (panel.x + 26, row.control.rect.centery), 5)
            ui.draw_text(surface, row.label, 26, pal.accent_dark if focused else pal.text,
                         (panel.x + 44, row.control.rect.centery - 11), anchor="midleft", alpha=a)
            ui.draw_text(surface, row.hint, 15, pal.text_dim,
                         (panel.x + 44, row.control.rect.centery + 16), anchor="midleft", alpha=a)
            row.control.draw(surface, alpha=a, focused=focused)
            row.control.rect.centery = y

        self.back_button.draw(surface, alpha=a)
        ui.draw_text(surface, "Up / Down select   -   Left / Right change   -   Esc back", 16, pal.text_dim,
                     (W // 2, 650), alpha=a)
        if self.from_game:
            ui.draw_text(surface, "Your game is paused and will resume when you go back", 16, pal.text_dim,
                         (W // 2, 676), alpha=a)
