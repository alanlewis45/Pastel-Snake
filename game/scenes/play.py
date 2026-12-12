"""Single-player play scene: the core gameplay loop plus its ready / pause / game-over overlays."""
from __future__ import annotations

import math
import random
from enum import Enum, auto
from typing import List, Optional, Tuple

import pygame

from ..constants import (BOARD_MARGIN, Cell, DEFAULT_GRID, DIFFICULTY_CONFIGS, Difficulty, Direction,
                         FOODS_PER_LEVEL, HUD_HEIGHT, POINTS_PER_FOOD, SINGLE_PLAYER_KEYS, WINDOW_SIZE,
                         resolve_palette)
from ..engine import Engine, Scene
from ..food import Food, FoodRenderer, pick_free_cell
from ..level import Board, DEFAULT_LEVEL, LevelConfig
from ..particles import ParticlePool
from ..snake import Snake, SnakeRenderer
from ..ui import Button, FloatingTexts, Hud
from ..utils import clamp, ease_in_out_sine, ease_out_back, ease_out_cubic, lerp_color, mix_white
from .settings import SettingsScene


class PlayState(Enum):
    """Phases of a play session."""

    READY = auto()       # waiting for the first key press
    PLAYING = auto()
    PAUSED = auto()
    DYING = auto()       # short death animation
    GAME_OVER = auto()


class PlayScene(Scene):
    """One run of Snake on one level."""

    DEATH_ANIM_TIME = 0.95
    TRAIL_INTERVAL = 0.028

    def __init__(self, engine: Engine, level: LevelConfig = DEFAULT_LEVEL,
                 difficulty: Difficulty = Difficulty.NORMAL) -> None:
        super().__init__(engine)
        self.level_cfg = level
        self.palette = resolve_palette(level.palette, engine.settings.colorblind)
        self.difficulty = difficulty
        self.best = engine.save.get_best(difficulty)
        self.cfg = DIFFICULTY_CONFIGS[difficulty]
        self.cols, self.rows = level.cols, level.rows
        self._layout()

        self.board = Board(self.cols, self.rows, self.cell, self.palette, level.walls)
        supersample = 2 if engine.settings.quality == "high" else 1
        self.snake_renderer = SnakeRenderer((self.cols * self.cell, self.rows * self.cell),
                                            self.cell, self.palette, supersample)
        self.food_renderer = FoodRenderer(self.cell, self.palette, engine.glow)
        self.trail = ParticlePool(220, WINDOW_SIZE)
        self.fx = ParticlePool(700, WINDOW_SIZE)
        self.floaters = FloatingTexts(engine.ui)
        self.hud = Hud(engine.ui)
        self._frost = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
        self._frost.fill(self.palette.frost)
        self._build_buttons()
        self._reset_world()

    # ------------------------------------------------------------------ setup
    def on_enter(self) -> None:
        """Apply this level's palette to the shared UI and background."""
        self.engine.set_palette(self.palette)

    def _layout(self) -> None:
        """Pick the largest cell size that fits the window and centre the board under the HUD."""
        W, H = WINDOW_SIZE
        top, bottom = HUD_HEIGHT + 14, 24
        avail_w, avail_h = W - 2 * BOARD_MARGIN, H - top - bottom
        self.cell = max(12, min(avail_w // self.cols, avail_h // self.rows))
        bw, bh = self.cols * self.cell, self.rows * self.cell
        self.board_origin = ((W - bw) // 2, top + (avail_h - bh) // 2)

    def _build_buttons(self) -> None:
        ui, (W, H) = self.engine.ui, WINDOW_SIZE
        cx, cy = W // 2, H // 2
        bw, bh = 300, 54
        top = cy - 84
        labels = [("Resume", self._toggle_pause, True), ("Restart", self._restart, False),
                  ("Settings", self._open_settings, False), ("Main Menu", self._to_menu, False),
                  ("Quit", self.engine.quit, False)]
        self.pause_buttons = [Button(ui, pygame.Rect(cx - bw // 2, top + i * 64, bw, bh), text, cb, primary, 26)
                              for i, (text, cb, primary) in enumerate(labels)]
        ow, gap = 160, 16
        left = cx - (3 * ow + 2 * gap) // 2
        self.over_buttons = [
            Button(ui, pygame.Rect(left, cy + 120, ow, 58), "Retry", self._restart, True, 26),
            Button(ui, pygame.Rect(left + ow + gap, cy + 120, ow, 58), "Menu", self._to_menu, False, 26),
            Button(ui, pygame.Rect(left + 2 * (ow + gap), cy + 120, ow, 58), "Quit", self.engine.quit, False, 26),
        ]

    def _reset_world(self) -> None:
        """Put the snake, food, score and timers back to a fresh run."""
        self.snake = Snake((self.cols // 4, self.rows // 2), Direction.RIGHT, 4)
        self.state = PlayState.READY
        self.score = 0
        self.display_score = 0.0
        self.foods_eaten = 0
        self.level = 1
        self.lives = 1                     # extra lives arrive with the upgrade shop (Stage 4)
        self.step_acc = 0.0
        self.progress = 1.0
        self.death_time = 0.0
        self.go_time = 0.0
        self.new_best = False
        self.cleared = False
        self._trail_acc = 0.0
        self._burst_done = False
        self.food: Optional[Food] = None
        self._spawn_food()

    # ------------------------------------------------------------------ helpers
    def _speed(self) -> float:
        """Current snake speed in cells per second."""
        c = self.cfg
        base = min(c.max_speed, c.base_speed + (self.level - 1) * c.speed_per_level)
        return max(1.0, base * self.engine.settings.speed_scale)

    def _cell_center(self, cell: Cell) -> Tuple[float, float]:
        """Screen pixel at the centre of a grid cell."""
        return (self.board_origin[0] + (cell[0] + 0.5) * self.cell,
                self.board_origin[1] + (cell[1] + 0.5) * self.cell)

    def _grid_to_screen(self, gx: float, gy: float) -> Tuple[float, float]:
        """Screen pixel for a fractional grid position (a segment's centre)."""
        return (self.board_origin[0] + (gx + 0.5) * self.cell, self.board_origin[1] + (gy + 0.5) * self.cell)

    def _spawn_food(self) -> None:
        occupied = set(self.snake.cells) | set(self.level_cfg.walls)
        cell = pick_free_cell(self.cols, self.rows, occupied)
        if cell is None:                                     # the whole board is full: a perfect game
            self.food = None
            self.cleared = True
            self._enter_game_over()
        else:
            self.food = Food(cell, self.engine.time)

    # ------------------------------------------------------------------ input
    def handle_event(self, event: pygame.event.Event) -> None:
        """Keyboard and mouse input for every state."""
        if self.state is PlayState.PAUSED:
            for b in self.pause_buttons:
                b.handle_event(event)
        elif self.state is PlayState.GAME_OVER and self.go_time > 0.5:
            for b in self.over_buttons:
                b.handle_event(event)

        focus_lost = getattr(pygame, "WINDOWFOCUSLOST", None)
        if focus_lost is not None and event.type == focus_lost and self.state is PlayState.PLAYING:
            self.state = PlayState.PAUSED
            return
        if event.type != pygame.KEYDOWN:
            return
        key = event.key

        if self.state in (PlayState.READY, PlayState.PLAYING):
            if key in SINGLE_PLAYER_KEYS:
                self.snake.queue_direction(SINGLE_PLAYER_KEYS[key])
                if self.state is PlayState.READY:       # any direction key starts the run
                    self.state = PlayState.PLAYING
            elif key == pygame.K_SPACE and self.state is PlayState.READY:
                self.state = PlayState.PLAYING
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self._toggle_pause()
            elif key == pygame.K_r:
                self._restart()
        elif self.state is PlayState.PAUSED:
            if key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                self._toggle_pause()
            elif key == pygame.K_r:
                self._restart()
        elif self.state is PlayState.GAME_OVER and self.go_time > 0.5:
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_r):
                self._restart()

    def _toggle_pause(self) -> None:
        if self.state is PlayState.PAUSED:
            self.state = PlayState.PLAYING if self._was_playing else PlayState.READY
        elif self.state in (PlayState.PLAYING, PlayState.READY):
            self._was_playing = self.state is PlayState.PLAYING
            self.state = PlayState.PAUSED

    def _restart(self) -> None:
        self.engine.change_scene(PlayScene(self.engine, self.level_cfg, self.difficulty))

    def _open_settings(self) -> None:
        """Open settings from the pause menu; going back returns to this same paused game."""
        self.engine.change_scene(SettingsScene(self.engine, lambda: self, from_game=True))

    def _to_menu(self) -> None:
        from .menu import MenuScene          # local import: the menu imports this module
        self.engine.change_scene(MenuScene(self.engine))

    # ------------------------------------------------------------------ update
    def update(self, dt: float) -> None:
        """Advance particles, UI animation and the current state."""
        self.trail.update(dt)
        self.fx.update(dt)
        self.floaters.update(dt)
        diff = self.score - self.display_score
        self.display_score = self.score if abs(diff) < 0.5 else self.display_score + diff * min(1.0, dt * 9.0)

        if self.state is PlayState.PLAYING:
            self._update_playing(dt)
        elif self.state is PlayState.PAUSED:
            for b in self.pause_buttons:
                b.update(dt)
        elif self.state is PlayState.DYING:
            self.death_time += dt
            if self.death_time >= self.DEATH_ANIM_TIME:
                self._enter_game_over()
        elif self.state is PlayState.GAME_OVER:
            self.go_time += dt
            for b in self.over_buttons:
                b.update(dt)
            if self.new_best and not self._burst_done and self.go_time > 0.9:
                self._burst_done = True
                self.engine.flash.trigger(self.palette.confetti[1], 0.35, 0.45)
                for sx in (0.3, 0.5, 0.7):
                    self.fx.burst(WINDOW_SIZE[0] * sx, WINDOW_SIZE[1] * 0.28, self.palette.confetti, 30,
                                  speed=(120, 420), gravity=360, life=(0.7, 1.3))

    def _update_playing(self, dt: float) -> None:
        # Particle trail behind the head.
        self._trail_acc += dt
        if self._trail_acc >= self.TRAIL_INTERVAL:
            self._trail_acc = 0.0
            hx, hy = self.snake.head_point(self.progress)
            sx, sy = self._grid_to_screen(hx, hy)
            col = lerp_color(self.palette.snake_head, self.palette.snake_tail, random.random() * 0.6)
            a = random.uniform(0, math.tau)
            s = random.uniform(8, 34)
            self.trail.emit(sx, sy, math.cos(a) * s, math.sin(a) * s - 6, 0.55, random.uniform(3.5, 6.0),
                            mix_white(col, 0.25), 0.0, 1.6)

        # Fixed-rate logic ticks with a time accumulator; rendering interpolates between ticks.
        self.step_acc += dt
        step_time = 1.0 / self._speed()
        while self.step_acc >= step_time and self.state is PlayState.PLAYING:
            self.step_acc -= step_time
            self._tick()
            step_time = 1.0 / self._speed()
        self.progress = clamp(self.step_acc / step_time, 0.0, 1.0) if self.state is PlayState.PLAYING else 1.0

    def _tick(self) -> None:
        """One logical move: check collisions for the next cell, then move and handle eating."""
        nxt = self.snake.peek_head()
        growing = self.snake.grow_pending > 0
        hit_wall = not (0 <= nxt[0] < self.cols and 0 <= nxt[1] < self.rows) or nxt in self.level_cfg.walls
        # The tail tip vacates its cell this tick (unless growing), so it is a legal target.
        hit_self = self.snake.occupies(nxt, ignore_tail=not growing)
        if hit_wall or hit_self:
            self._die()
            return
        self.snake.advance()
        if self.food is not None and nxt == self.food.cell:
            self._eat(nxt)

    def _eat(self, cell: Cell) -> None:
        pal, e = self.palette, self.engine
        self.snake.grow_pending += 1
        gain = max(1, round(POINTS_PER_FOOD * self.cfg.score_mult))
        self.score += gain
        self.foods_eaten += 1
        cx, cy = self._cell_center(cell)
        self.fx.burst(cx, cy, pal.confetti, 26)
        self.floaters.spawn(f"+{gain}", cx, cy - 18, pal.accent_dark)
        e.shake.add(0.10)
        new_level = 1 + self.foods_eaten // FOODS_PER_LEVEL
        if new_level != self.level:
            self.level = new_level
            e.flash.trigger((255, 255, 255), 0.35, 0.35)
            e.shake.add(0.18)
            self.floaters.spawn(f"Level {new_level}!", WINDOW_SIZE[0] / 2, WINDOW_SIZE[1] / 2 - 30,
                                pal.accent_dark, size=46, life=1.3)
            self.fx.burst(WINDOW_SIZE[0] / 2, WINDOW_SIZE[1] / 2, pal.confetti, 40, speed=(120, 380))
        self._spawn_food()

    def _die(self) -> None:
        """Start the death animation: shake, flash and burst the snake into confetti."""
        self.state = PlayState.DYING
        self.death_time = 0.0
        self.progress = 1.0
        e, pal = self.engine, self.palette
        e.shake.add(0.95)
        e.flash.trigger((255, 255, 255), 0.7, 0.5)
        pts = self.snake.interpolated_points(1.0)
        denom = max(1, len(pts) - 1)
        for i, (gx, gy) in enumerate(pts):
            col = lerp_color(pal.snake_head, pal.snake_tail, i / denom)
            sx, sy = self._grid_to_screen(gx, gy)
            self.fx.burst(sx, sy, [col, mix_white(col, 0.5)], 3, speed=(60, 330), life=(0.5, 1.0))

    def _enter_game_over(self) -> None:
        self.state = PlayState.GAME_OVER
        self.go_time = 0.0
        self.new_best = self.engine.save.submit_score(self.difficulty, self.score)
        self.best = self.engine.save.get_best(self.difficulty)
        self.display_score = float(self.score)

    # ------------------------------------------------------------------ draw
    def draw(self, surface: pygame.Surface) -> None:
        """Draw the HUD, board, food, snake, particles and any overlay."""
        eng = self.engine
        self.hud.draw(surface, score=int(self.display_score + 0.5), level=self.level,
                      level_progress=(self.foods_eaten % FOODS_PER_LEVEL) / FOODS_PER_LEVEL,
                      best=max(self.best, self.score), lives=self.lives, max_lives=max(1, self.lives))
        self.board.draw(surface, self.board_origin)
        if self.food is not None and self.state is not PlayState.GAME_OVER:
            self.food_renderer.draw(surface, self.board_origin, self.food, eng.time)
        self.trail.draw(surface)

        if self.state is not PlayState.GAME_OVER:
            alpha = 1.0
            if self.state is PlayState.DYING:
                alpha = 1.0 - ease_out_cubic(self.death_time / 0.5)
            look = self._cell_center(self.food.cell) if self.food is not None else None
            self.snake_renderer.draw(surface, self.board_origin, self.snake, self.progress, eng.time,
                                     alpha=alpha, look_at=look)
        self.fx.draw(surface)
        self.floaters.draw(surface)

        if self.state is PlayState.READY:
            self._draw_ready_hint(surface)
        elif self.state is PlayState.PAUSED:
            self._draw_pause(surface)
        elif self.state is PlayState.GAME_OVER:
            self._draw_game_over(surface)

    def _draw_ready_hint(self, surface: pygame.Surface) -> None:
        ui, pal = self.engine.ui, self.palette
        W, _ = WINDOW_SIZE
        bx, by, bw, bh = self.board_origin[0], self.board_origin[1], self.cols * self.cell, self.rows * self.cell
        pulse = 0.5 + 0.5 * math.sin(self.engine.time * 3.0)
        rect = pygame.Rect(0, 0, 500, 58)
        rect.center = (bx + bw // 2, by + bh - 70)
        ui.draw_panel(surface, rect, radius=29, alpha=int(200 + 55 * pulse))
        ui.draw_text(surface, "Press an arrow key or WASD to start", 22, pal.text, rect.center,
                     alpha=int(190 + 65 * pulse))

    def _frost_overlay(self, surface: pygame.Surface, amount: float) -> None:
        self._frost.set_alpha(int(255 * clamp(amount, 0.0, 1.0)))
        surface.blit(self._frost, (0, 0))

    def _draw_pause(self, surface: pygame.Surface) -> None:
        ui, pal = self.engine.ui, self.palette
        W, H = WINDOW_SIZE
        self._frost_overlay(surface, 1.0)
        panel = pygame.Rect(0, 0, 440, 480)
        panel.center = (W // 2, H // 2 + 20)
        ui.draw_panel(surface, panel, radius=34)
        ui.draw_text(surface, "Paused", 54, pal.text, (W // 2, panel.y + 62), shadow=True)
        ui.draw_text(surface, "P / Esc to resume  -  R to restart", 16, pal.text_dim, (W // 2, panel.y + 108))
        for b in self.pause_buttons:
            b.draw(surface)

    def _draw_game_over(self, surface: pygame.Surface) -> None:
        ui, pal = self.engine.ui, self.palette
        W, H = WINDOW_SIZE
        t = self.go_time
        self._frost_overlay(surface, t / 0.35)
        pop = ease_out_back(t / 0.55)
        slide = int((1.0 - ease_out_cubic(t / 0.55)) * 60)
        a = int(255 * clamp(t / 0.3, 0.0, 1.0))
        panel = pygame.Rect(0, 0, 560, 430)
        panel.center = (W // 2, H // 2 + 20 + slide)
        ui.draw_panel(surface, panel, radius=36, alpha=a)

        title = "Board Cleared!" if self.cleared else "Game Over"
        ui.draw_text(surface, title, int(56 * (0.85 + 0.15 * pop)), pal.accent_dark,
                     (W // 2, panel.y + 66), alpha=a, shadow=True)
        ui.draw_text(surface, "SCORE", 16, pal.text_dim, (W // 2, panel.y + 128), alpha=a)
        shown = int(self.score * ease_out_cubic((t - 0.25) / 1.2)) if t > 0.25 else 0
        ui.draw_text(surface, f"{shown:,}", 84, pal.text, (W // 2, panel.y + 190), alpha=a)

        if self.new_best and t > 1.0:
            bounce = 1.0 + 0.06 * math.sin(self.engine.time * 7.0)
            ui.draw_text(surface, "NEW BEST!", int(30 * bounce), pal.accent, (W // 2, panel.y + 252), shadow=True)
        else:
            ui.draw_text(surface, f"Best  {self.best:,}", 24, pal.text_dim,
                         (W // 2, panel.y + 252), alpha=a)
        ui.draw_text(surface, f"Level {self.level}   -   {self.difficulty.value}", 18, pal.text_dim,
                     (W // 2, panel.y + 286), alpha=a)

        if t > 0.5:
            ba = int(255 * clamp((t - 0.5) / 0.3, 0.0, 1.0))
            for b in self.over_buttons:
                b.draw(surface, alpha=ba, dy=int((1.0 - ease_out_cubic((t - 0.5) / 0.4)) * 24))
