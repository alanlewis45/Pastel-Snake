# Pastel Snake

A polished Snake game in Python + Pygame. **Every visual is generated in code** - no image, audio or font files.

> **Status: Stage 2 of 6** - core single-player plus main menu, difficulty selector, settings and persistent saves.
> Levels/power-ups, upgrade shop, online and local multiplayer follow in later stages.

## Setup

```
pip install -r requirements.txt
python main.py
```

On Windows, if `python` is not found use `py main.py` and `py -m pip install -r requirements.txt`.
Run it from inside the `pastel_snake` folder.

## Controls

| Key | Action |
|---|---|
| Arrow keys / WASD | Steer (any direction key also starts the run) |
| Left / Right (menu) | Change difficulty |
| Enter / Space (menu) | Play |
| S (menu) | Settings |
| Up / Down, Left / Right (settings) | Pick a row, change its value |
| P / Esc | Pause / resume |
| R | Restart |
| Enter / Space | Retry on the game-over screen |
| Esc (menu / settings) | Quit / go back |
| F11 | Toggle fullscreen |
| F3 | Show FPS |

Mouse works on the pause and game-over buttons.

## What it looks like (in words)

- A slowly colour-shifting pastel gradient (pink, lavender, sky, mint, peach) with drifting soft blobs and floating bokeh dots.
- A frosted, rounded checkerboard playfield with a soft drop shadow, under a row of rounded HUD cards (score, level + progress bar, best, hearts).
- A mint-to-lavender gradient snake that slides smoothly between cells, with a glossy highlight, spots, a soft glow and shadow, big eyes that follow the food and blink, and an occasional flicking tongue.
- A breathing, wobbling berry with a pulsing halo and orbiting sparkles.
- Confetti bursts and a "+10" pop-up when you eat, a particle trail behind the head, a flash and screen shake on level-up, and a burst of confetti plus a stronger shake on death.
- A main menu with a title whose letters drop in and bob, a wiggling mascot snake chasing a berry, and a sliding Easy / Normal / Hard selector that shows your best score for that difficulty.
- A settings screen (game speed, graphics quality, colour-blind mode, FPS counter) reachable from the menu or mid-game from the pause menu; going back resumes the paused run.
- Scenes fade in and out; the pause and game-over panels are frosted cards with glossy pill buttons, an animated score count-up and a "NEW BEST!" celebration.

## Architecture

```
main.py                 entry point
game/
  constants.py          enums, palettes, difficulty presets, settings, layout numbers
  utils.py              colour + easing helpers
  engine.py             window, main loop, Scene base class, fade transitions
  save_manager.py       JSON save: settings, per-difficulty best scores, last difficulty
  effects.py            glow cache, animated background, screen shake, flash
  particles.py          object-pooled particle system (fixed capacity, no allocation)
  level.py              LevelConfig + pre-rendered Board (rounded tiles, walls, shadow)
  snake.py              Snake (grid logic, input queue) + SnakeRenderer (smooth tube)
  food.py               food spawning + animated renderer
  ui.py                 fonts, cached panels/pills, Button, HUD, floating text
  scenes/menu.py        main menu (animated title, mascot, difficulty selector)
  scenes/settings.py    settings screen (data-driven rows of Segmented selectors)
  scenes/play.py        the single-player scene and its state machine
```

Key ideas:

- **Fixed-rate logic, interpolated rendering.** The snake moves one cell per tick; the renderer slides every segment between its previous and current cell using the progress through the tick, so motion is smooth at any frame rate and fully delta-time based.
- **Input queue.** Up to three buffered turns, with reversals rejected, so quick taps are never lost and never kill you.
- **Pre-rendered everything static.** The board, food sprite, panels and buttons are drawn once (supersampled for smooth edges) and cached; the glow and shadow layers are drawn tiny and upscaled for a cheap blur.
- **Object pooling.** Particles live in a fixed-size pool and are swap-removed, so nothing is allocated while playing.

## Saving

Settings, best scores (one per difficulty) and the last difficulty are stored in `savegame.json`
next to `main.py`. A missing or corrupt file just falls back to defaults, every value is
validated on load, and writes are atomic, so the game never crashes on a bad save. Delete the
file to reset everything.

Colour-blind mode swaps in a blue snake and orange food (`COLORBLIND_MEADOW` in `constants.py`).

## Extending it

- **New scene** (menu, shop, ...): subclass `Scene` in `game/scenes/`, implement `handle_event / update / draw`, and switch with `engine.change_scene(...)`.
- **New level / theme**: create a `Palette` in `constants.py` and a `LevelConfig` (grid size, walls, palette). `PlayScene` already accepts any `LevelConfig`.
- **New setting**: add a field to `Settings`, validate it in `SaveManager.load`, and add one row to the `specs` list in `scenes/settings.py`.
- **New difficulty**: add an entry to `DIFFICULTY_CONFIGS`.
- **Slow machine**: set `Settings.quality = "low"` to draw the snake without supersampling.

## Roadmap

1. Core single-player (done)
2. Menus, settings and saves (done)
3. Levels and power-ups
4. Upgrade shop (coins, permanent upgrades)
5. Online multiplayer (up to 4 players, authoritative TCP server) - chosen to come first
6. Local multiplayer (2 players, same keyboard)
