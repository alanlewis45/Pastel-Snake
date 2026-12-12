"""Pastel Snake - entry point.

Run with:  python main.py
"""
import sys


def main() -> int:
    """Create the engine and run the game."""
    try:
        import pygame  # noqa: F401
    except ImportError:
        print("Pygame is not installed. Run:  pip install -r requirements.txt")
        return 1

    if sys.platform == "win32":
        try:                                       # crisp rendering on high-DPI Windows displays
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    from game.engine import Engine
    from game.scenes import MenuScene

    engine = Engine()
    engine.run(MenuScene(engine))
    return 0


if __name__ == "__main__":
    sys.exit(main())
