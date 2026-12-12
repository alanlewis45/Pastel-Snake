<div align="center">

# 🐍 Pastel Snake

**A polished, soft-and-dreamy take on Snake, written in Python with Pygame.**
Every pixel is generated in code. There are no image, audio or font files in the repo.

![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)
![Pygame](https://img.shields.io/badge/pygame-2.1%2B-2EA44F)
![Status](https://img.shields.io/badge/status-stage%202%20of%206-F472A6)
![Assets](https://img.shields.io/badge/external%20assets-none-9B8AE6)

<img src="./docs/images/gameplay.gif" alt="Pastel Snake gameplay" width="640">

</div>

---

## ✨ Highlights

- **Smooth, interpolated movement.** The snake slides between cells instead of snapping to the grid, and speed is frame-rate independent.
- **A snake with personality.** A mint-to-lavender gradient body with a soft glow and shadow, a glossy highlight, big eyes that follow the food and blink, and an occasional flick of the tongue.
- **Juicy feedback.** Confetti bursts and a score pop-up when you eat, a particle trail behind the head, a flash and screen shake on level-up, and a shattering burst on death.
- **Living pastel world.** A slowly colour-shifting gradient background with drifting blobs and bokeh dots, a frosted checkerboard board, and animated berries with a pulsing halo and orbiting sparkles.
- **Complete UI flow.** An animated main menu, difficulty selector, settings, pause menu and game-over screen with a score count-up, all connected by fade transitions.
- **Persistent progress.** Best scores per difficulty, your settings and your last difficulty are saved to a JSON file that survives restarts.
- **Accessibility options.** A colour-blind mode (blue snake, orange food) and an adjustable game speed.
- **Tuned for 60 FPS.** Static art is pre-rendered, particles come from a fixed pool, and glow and shadow layers are drawn small and upscaled.

## 📸 Screenshots

> **Important:** The images below are loaded from the repository's `docs/images/` folder. Make sure you upload the matching image files to GitHub with the exact filenames and letter casing shown below. GitHub cannot display images that exist only on your computer.

<table>
  <tr>
    <td align="center"><img src="./docs/images/menu.png" alt="Main menu" width="420"><br><sub><b>Main menu</b>: animated title, mascot and difficulty selector</sub></td>
    <td align="center"><img src="./docs/images/gameplay.png" alt="Gameplay" width="420"><br><sub><b>Gameplay</b>: gradient snake with glow and soft shadow</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="./docs/images/eating.png" alt="Eating food with confetti and level-up" width="420"><br><sub><b>Eating</b>: confetti, score pop-up and level-up</sub></td>
    <td align="center"><img src="./docs/images/colorblind.png" alt="Colour-blind mode" width="420"><br><sub><b>Colour-blind mode</b>: blue snake, orange food</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="./docs/images/pause.png" alt="Pause menu" width="420"><br><sub><b>Pause menu</b>: resume, restart, settings, menu, quit</sub></td>
    <td align="center"><img src="./docs/images/game_over.png" alt="Game over screen" width="420"><br><sub><b>Game over</b>: animated score reveal and new-best celebration</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="2"><img src="./docs/images/settings.png" alt="Settings screen" width="420"><br><sub><b>Settings</b>: speed, graphics quality, colour-blind mode, FPS counter</sub></td>
  </tr>
</table>

## 🚀 Quick start

**Requirements:** Python 3.9 or newer (developed and tested on 3.13) and `pygame` 2.1.3 or newer.

```bash
git clone https://github.com/<your-username>/pastel-snake.git
cd pastel-snake
pip install -r requirements.txt
python main.py
```

On Windows, use `py main.py` and `py -m pip install -r requirements.txt` if `python` is not recognised. Always run the game from inside the project folder.

## 🎮 Controls

| Where | Key | Action |
|---|---|---|
| In game | Arrow keys / `W` `A` `S` `D` | Steer (any direction key also starts the run) |
| In game | `P` / `Esc` | Pause / resume |
| In game | `R` | Restart |
| Game over | `Enter` / `Space` / `R` | Retry |
| Menu | `←` `→` (or `A` `D`) | Change difficulty |
| Menu | `Enter` / `Space` | Play |
| Menu | `S` | Open settings |
| Menu | `Esc` / `Q` | Quit |
| Settings | `↑` `↓` | Pick a setting |
| Settings | `←` `→` | Change its value |
| Settings | `Esc` / `Enter` | Back |
| Anywhere | `F11` | Toggle fullscreen |
| Anywhere | `F3` | Show / hide the FPS counter |

Every button and selector also works with the mouse.

## 🎚️ Difficulty

The snake speeds up by one step every 5 foods, up to a cap.

| Difficulty | Starting speed | Gain per level | Top speed | Points per food |
|---|---|---|---|---|
| Easy | 5.0 cells/s | +0.6 | 11 | 8 |
| Normal | 6.5 cells/s | +0.8 | 15 | 10 |
| Hard | 8.0 cells/s | +1.0 | 19 | 15 |

The **Game speed** setting (0.5x to 1.5x) scales all of these.

## ⚙️ Settings and saves

| Setting | Options | Notes |
|---|---|---|
| Game speed | 0.5x, 0.75x, 1x, 1.25x, 1.5x | Applies immediately |
| Graphics quality | High / Low | Low skips the snake's anti-aliasing for slower machines (next run) |
| Colour-blind mode | Off / On | Blue snake and orange food (next run) |
| Show FPS | Off / On | Also toggled with `F3` |

Settings, best scores (one per difficulty) and your last difficulty are stored in `savegame.json` next to `main.py`. A missing or corrupt file falls back to defaults, every value is validated on load, and writes are atomic, so a bad save can never crash the game. Delete the file to reset everything.

## 🗂️ Project structure

```
pastel-snake/
├── main.py                 # entry point
├── requirements.txt
├── docs/images/            # README screenshots and GIF
└── game/
    ├── constants.py        # enums, palettes, difficulty presets, settings, layout numbers
    ├── utils.py            # colour and easing helpers
    ├── engine.py           # window, main loop, Scene base class, fade transitions
    ├── save_manager.py     # JSON save: settings, best scores, last difficulty
    ├── effects.py          # glow cache, animated background, screen shake, flash
    ├── particles.py        # object-pooled particle system
    ├── level.py            # LevelConfig + pre-rendered Board
    ├── snake.py            # Snake (grid logic, input queue) + SnakeRenderer
    ├── food.py             # food spawning + animated renderer
    ├── ui.py               # fonts, cached panels and pills, Button, Segmented, HUD
    └── scenes/
        ├── menu.py         # main menu
        ├── settings.py     # settings screen
        └── play.py         # gameplay scene and its state machine
```

## 🔧 How it works

- **Fixed-rate logic, interpolated rendering.** The snake moves one whole cell per tick. The renderer slides every segment from its previous to its current cell using the progress through the tick, so motion is smooth at any frame rate.
- **Smooth body shape.** Grid corners are rounded with Chaikin corner-cutting, and the body is drawn as a variable-width tube of overlapping circles with a head-to-tail colour gradient.
- **Input queue.** Up to three turns are buffered and reversals are rejected, so quick taps are never lost and can never send the snake back into itself.
- **Cheap bloom.** Glow and shadow layers are drawn at one fifth scale and bilinear-upscaled once per frame, restricted to the snake's bounding box.
- **Pre-rendered UI.** Panels, pill buttons, the board and the food sprite are supersampled once, cached, and reused as single blits.
- **Object pooling.** Particles live in a fixed-size pool and are swap-removed, so nothing is allocated while playing.
- **Scene stack via factories.** Settings opened from the pause menu returns to the very same paused game object, so no progress is lost.

## 🧩 Extending it

- **New scene:** subclass `Scene` in `game/scenes/`, implement `handle_event`, `update` and `draw`, then switch with `engine.change_scene(...)`.
- **New level or theme:** create a `Palette` in `constants.py` and a `LevelConfig` (grid size, walls, palette). `PlayScene` already accepts any `LevelConfig`.
- **New setting:** add a field to `Settings`, validate it in `SaveManager.load`, and add one row to the `specs` list in `scenes/settings.py`.
- **New difficulty:** add an entry to `DIFFICULTY_CONFIGS`.

## 🛣️ Roadmap

- [x] **Stage 1:** core single-player with smooth movement and the full pastel look
- [x] **Stage 2:** main menu, difficulty selector, settings and persistent saves
- [ ] **Stage 3:** 10+ handcrafted themed levels (walls, portals, moving obstacles, a boss snake), star ratings and timed power-ups
- [ ] **Stage 4:** upgrade shop with coins and permanent upgrades
- [ ] **Stage 5:** online multiplayer for 2 to 4 players (authoritative TCP server, host/join lobby)
- [ ] **Stage 6:** local two-player mode on one keyboard

## 🩺 Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'pygame'` | Run `pip install -r requirements.txt` (or `py -m pip install -r requirements.txt` on Windows). |
| `python` is not recognised on Windows | Use `py main.py` instead. |
| `/usr/bin/env: not recognized` in VS Code | That is a Linux command. Run the game from a terminal opened in the project folder, or pick your Windows interpreter with **Python: Select Interpreter**. |
| The game feels slow | Set **Graphics quality** to Low in Settings, or press `F3` to check the frame rate. |
| Want a fresh start | Delete `savegame.json`. |
