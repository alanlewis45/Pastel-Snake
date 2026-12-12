"""Core engine: window, main loop, scene manager and fade transitions."""
from __future__ import annotations

from typing import Optional

import pygame

from .constants import FADE_DURATION, MAX_FRAME_DT, PASTEL_MEADOW, Palette, Settings, TARGET_FPS, WINDOW_SIZE
from .effects import AnimatedBackground, Flash, GlowCache, ScreenShake
from .save_manager import SaveManager
from .ui import UIKit
from .utils import ease_in_out_sine, mix_white


class Scene:
    """Base class for every screen (menu, play, pause, game over, shop, ...)."""

    def __init__(self, engine: "Engine") -> None:
        self.engine = engine

    def on_enter(self) -> None:
        """Called once when the scene becomes active."""

    def on_exit(self) -> None:
        """Called once when the scene is replaced."""

    def handle_event(self, event: pygame.event.Event) -> None:
        """Receive one pygame event."""

    def update(self, dt: float) -> None:
        """Advance the scene by ``dt`` seconds."""

    def draw(self, surface: pygame.Surface) -> None:
        """Draw onto the (background-filled) canvas."""


class Engine:
    """Owns the window and shared services, and runs the fixed-rate main loop.

    Each frame is composed on an off-screen ``canvas`` and then blitted to the window with the
    screen-shake offset, followed by the flash and fade overlays. Scenes never touch the window.
    """

    def __init__(self, settings: Optional[Settings] = None, palette: Palette = PASTEL_MEADOW,
                 save: Optional[SaveManager] = None) -> None:
        pygame.init()
        pygame.display.set_caption("Pastel Snake")
        self.save = save or SaveManager()
        self.settings = settings or self.save.settings
        self.palette = palette
        self.window = self._create_window()
        self.canvas = pygame.Surface(WINDOW_SIZE).convert()
        self.clock = pygame.time.Clock()
        self.glow = GlowCache()
        self.ui = UIKit(palette, self.glow)
        self.background = AnimatedBackground(WINDOW_SIZE, palette)
        self.shake = ScreenShake()
        self.flash = Flash(WINDOW_SIZE)
        self.time = 0.0
        self.running = True
        self.session_best = 0

        self._scene: Optional[Scene] = None
        self._pending: Optional[Scene] = None
        self._fade_phase = "none"            # "none" | "out" | "in"
        self._fade_t = 0.0
        self._fade_overlay = pygame.Surface(WINDOW_SIZE)
        self.set_palette(palette)

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _create_window() -> pygame.Surface:
        """Create a vsynced, scaled window, falling back gracefully on older setups."""
        for kwargs in ({"flags": pygame.SCALED | pygame.RESIZABLE, "vsync": 1},
                       {"flags": pygame.SCALED | pygame.RESIZABLE}, {"flags": 0}):
            try:
                return pygame.display.set_mode(WINDOW_SIZE, **kwargs)
            except (pygame.error, TypeError):
                continue
        return pygame.display.set_mode(WINDOW_SIZE)

    def set_palette(self, palette: Palette) -> None:
        """Apply a colour theme to every shared service."""
        self.palette = palette
        self.ui.set_palette(palette)
        self.background.set_palette(palette)
        self._fade_overlay.fill(mix_white(palette.bg_stops[0], 0.65))

    # ------------------------------------------------------------------ scenes
    @property
    def scene(self) -> Optional[Scene]:
        """The active scene."""
        return self._scene

    def start(self, scene: Scene) -> None:
        """Activate the very first scene (fades in from the overlay colour)."""
        self._scene = scene
        scene.on_enter()
        self._fade_phase, self._fade_t = "in", 0.0

    def change_scene(self, scene: Scene) -> None:
        """Fade out, swap to ``scene``, fade back in."""
        self._pending = scene
        if self._fade_phase != "out":
            self._fade_phase, self._fade_t = "out", 0.0

    def quit(self) -> None:
        """Stop the main loop."""
        self.running = False

    # ------------------------------------------------------------------ loop
    def run(self, first_scene: Scene) -> None:
        """Run until ``quit()`` or the window is closed."""
        self.start(first_scene)
        while self.running:
            dt = min(self.clock.tick(TARGET_FPS) / 1000.0, MAX_FRAME_DT)
            for event in pygame.event.get():
                self._dispatch(event)
            self.frame(dt)
        pygame.quit()

    def _dispatch(self, event: pygame.event.Event) -> None:
        """Handle engine-level events, then forward the rest to the active scene."""
        if event.type == pygame.QUIT:
            self.quit()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
            self.settings.show_fps = not self.settings.show_fps
            self.save.save()
        elif self._scene is not None and self._fade_phase != "out":
            self._scene.handle_event(event)

    def frame(self, dt: float) -> None:
        """Update and render exactly one frame (also used by headless tests)."""
        self.time += dt
        self.background.update(dt)
        self.shake.update(dt)
        self.flash.update(dt)
        self._update_fade(dt)
        if self._scene is not None:
            self._scene.update(dt)

        self.background.draw(self.canvas)
        if self._scene is not None:
            self._scene.draw(self.canvas)

        ox, oy = self.shake.offset
        if ox or oy:
            self.window.fill(mix_white(self.palette.bg_stops[1], 0.3))
        self.window.blit(self.canvas, (ox, oy))
        self.flash.draw(self.window)
        self._draw_fade()
        if self.settings.show_fps:
            self.ui.draw_text(self.window, f"{self.clock.get_fps():.0f} FPS", 16, self.palette.text,
                              (WINDOW_SIZE[0] - 14, WINDOW_SIZE[1] - 12), anchor="bottomright")
        pygame.display.flip()

    # ------------------------------------------------------------------ transitions
    def _update_fade(self, dt: float) -> None:
        if self._fade_phase == "none":
            return
        self._fade_t += dt
        if self._fade_t < FADE_DURATION:
            return
        if self._fade_phase == "out":
            if self._scene is not None:
                self._scene.on_exit()
            self._scene, self._pending = self._pending, None
            if self._scene is not None:
                self._scene.on_enter()
            self._fade_phase, self._fade_t = "in", 0.0
        else:
            self._fade_phase, self._fade_t = "none", 0.0

    def _draw_fade(self) -> None:
        if self._fade_phase == "none":
            return
        k = ease_in_out_sine(self._fade_t / FADE_DURATION)
        alpha = k if self._fade_phase == "out" else 1.0 - k
        self._fade_overlay.set_alpha(int(255 * alpha))
        self.window.blit(self._fade_overlay, (0, 0))
