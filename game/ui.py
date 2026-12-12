"""UI toolkit: fonts, cached text, soft panels, buttons, the HUD and floating score text.

Everything is drawn with shapes and system fonts - no image or font files. Rounded panels and
buttons are built once at 2x resolution, smooth-scaled down (anti-aliased corners) and cached.
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

import pygame

from .constants import BOARD_MARGIN, Palette, RGBA
from .effects import GlowCache
from .utils import Color, clamp, ease_out_cubic, lerp_color, mix_white

# The first installed font wins; pygame falls back to its built-in font if none exist.
FONT_NAMES = "nunito,quicksand,poppins,comfortaa,segoeui,helveticaneue,verdana,arial"


def _rgba(color: Tuple[int, ...]) -> RGBA:
    """Normalise an RGB or RGBA tuple to RGBA."""
    return (color[0], color[1], color[2], color[3] if len(color) > 3 else 255)  # type: ignore[return-value]


class UIKit:
    """Shared UI resources: cached fonts, text surfaces, panels, pills and icons."""

    PANEL_MARGIN = 18      # transparent border around cached panels, holds the soft shadow

    def __init__(self, palette: Palette, glow: GlowCache) -> None:
        self.palette = palette
        self.glow = glow
        self._fonts: Dict[Tuple[int, bool], pygame.font.Font] = {}
        self._text_cache: Dict[Tuple[str, int, Tuple[int, ...], bool], pygame.Surface] = {}
        self._panel_cache: Dict[tuple, pygame.Surface] = {}
        self._pill_cache: Dict[tuple, pygame.Surface] = {}
        self._heart_cache: Dict[tuple, pygame.Surface] = {}

    def set_palette(self, palette: Palette) -> None:
        """Switch theme colours (cached surfaces are keyed by colour, so they stay valid)."""
        self.palette = palette

    # ------------------------------------------------------------------ text
    def font(self, size: int, bold: bool = True) -> pygame.font.Font:
        """Return a cached system font, or pygame's default font if none is available."""
        key = (size, bold)
        font = self._fonts.get(key)
        if font is None:
            try:
                font = pygame.font.SysFont(FONT_NAMES, size, bold=bold)
            except Exception:                                   # pragma: no cover - platform specific
                font = pygame.font.Font(None, int(size * 1.25))
            self._fonts[key] = font
        return font

    def text(self, text: str, size: int, color: Color, bold: bool = True) -> pygame.Surface:
        """Return a cached rendered text surface."""
        key = (text, size, tuple(color), bold)
        img = self._text_cache.get(key)
        if img is None:
            if len(self._text_cache) > 600:
                self._text_cache.clear()
            img = self.font(size, bold).render(text, True, color)
            self._text_cache[key] = img
        return img

    def draw_text(self, surface: pygame.Surface, text: str, size: int, color: Color,
                  pos: Tuple[int, int], anchor: str = "center", alpha: int = 255,
                  shadow: bool = False, bold: bool = True) -> pygame.Rect:
        """Draw text anchored at ``pos`` (``anchor`` is any pygame.Rect attribute, e.g. "midleft")."""
        img = self.text(text, size, color, bold)
        rect = img.get_rect(**{anchor: pos})
        if shadow:
            sh = self.text(text, size, self.palette.shadow, bold)
            sh.set_alpha(int(60 * alpha / 255))
            surface.blit(sh, rect.move(0, 3))
            sh.set_alpha(255)
        if alpha < 255:
            img.set_alpha(alpha)
        surface.blit(img, rect)
        if alpha < 255:
            img.set_alpha(255)
        return rect

    # ------------------------------------------------------------------ panels & pills
    def _shadow_layer(self, w: int, h: int, rect: pygame.Rect, radius: int, alpha: int) -> pygame.Surface:
        """A blurred rounded-rect shadow of size (w, h), made by drawing small and upscaling."""
        k = 4
        small = pygame.Surface((max(2, w // k), max(2, h // k)), pygame.SRCALPHA)
        small.fill((*self.palette.shadow, 0))
        pygame.draw.rect(small, (*self.palette.shadow, alpha),
                         pygame.Rect(rect.x // k, rect.y // k, max(1, rect.w // k), max(1, rect.h // k)),
                         border_radius=max(1, radius // k))
        return pygame.transform.smoothscale(small, (w, h))

    def panel_surface(self, w: int, h: int, color: Tuple[int, ...], radius: int, shadow: bool = True) -> pygame.Surface:
        """A cached rounded, translucent, softly shadowed panel (includes ``PANEL_MARGIN`` padding)."""
        color = _rgba(color)
        key = (w, h, color, radius, shadow)
        surf = self._panel_cache.get(key)
        if surf is not None:
            return surf
        m, ss = self.PANEL_MARGIN, 2
        W, H = w + 2 * m, h + 2 * m
        big = pygame.Surface((W * ss, H * ss), pygame.SRCALPHA)
        big.fill((*color[:3], 0))
        if shadow:
            big.blit(self._shadow_layer(W * ss, H * ss, pygame.Rect(m * ss, (m + 6) * ss, w * ss, h * ss),
                                        radius * ss, 62), (0, 0))
        body = pygame.Rect(m * ss, m * ss, w * ss, h * ss)
        pygame.draw.rect(big, color, body, border_radius=radius * ss)
        pygame.draw.rect(big, (255, 255, 255, 230), body, width=2 * ss, border_radius=radius * ss)
        surf = pygame.transform.smoothscale(big, (W, H))
        self._panel_cache[key] = surf
        return surf

    def draw_panel(self, surface: pygame.Surface, rect: pygame.Rect, color: Optional[Tuple[int, ...]] = None,
                   radius: int = 22, shadow: bool = True, alpha: int = 255) -> None:
        """Draw a soft rounded panel exactly covering ``rect``."""
        surf = self.panel_surface(rect.w, rect.h, color or self.palette.panel, radius, shadow)
        if alpha < 255:
            surf.set_alpha(alpha)
        surface.blit(surf, (rect.x - self.PANEL_MARGIN, rect.y - self.PANEL_MARGIN))
        if alpha < 255:
            surf.set_alpha(255)

    def pill_surface(self, w: int, h: int, top: Color, bottom: Color) -> pygame.Surface:
        """A cached glossy pill-shaped button body with a vertical gradient and soft shadow."""
        key = (w, h, top, bottom)
        surf = self._pill_cache.get(key)
        if surf is not None:
            return surf
        m, ss = self.PANEL_MARGIN, 2
        W, H = w + 2 * m, h + 2 * m
        big = pygame.Surface((W * ss, H * ss), pygame.SRCALPHA)
        big.fill((*bottom, 0))
        big.blit(self._shadow_layer(W * ss, H * ss, pygame.Rect(m * ss, (m + 5) * ss, w * ss, h * ss),
                                    h * ss // 2, 80), (0, 0))
        body = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        for y in range(h * ss):
            pygame.draw.line(body, (*lerp_color(top, bottom, y / max(1, h * ss - 1)), 255), (0, y), (w * ss, y))
        mask = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        mask.fill((255, 255, 255, 0))
        pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=h * ss // 2)
        body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        big.blit(body, (m * ss, m * ss))
        # pygame.draw does not alpha-blend, so draw the sheen on its own layer and blit it.
        sheen = pygame.Rect(h * ss // 4, 3 * ss, w * ss - h * ss // 2, h * ss // 2 - 4 * ss)
        layer = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        pygame.draw.rect(layer, (255, 255, 255, 70), sheen, border_radius=sheen.h // 2)
        big.blit(layer, (m * ss, m * ss))
        pygame.draw.rect(big, (255, 255, 255, 210), pygame.Rect(m * ss, m * ss, w * ss, h * ss),
                         width=3 * ss, border_radius=h * ss // 2)
        surf = pygame.transform.smoothscale(big, (W, H))
        self._pill_cache[key] = surf
        return surf

    # ------------------------------------------------------------------ icons
    def heart(self, size: int, color: Color) -> pygame.Surface:
        """A cached heart icon drawn from circles and a triangle."""
        key = (size, color)
        surf = self._heart_cache.get(key)
        if surf is not None:
            return surf
        ss = 4
        big = size * ss
        s = pygame.Surface((big, big), pygame.SRCALPHA)
        s.fill((*color, 0))
        cx, cy, r = big / 2.0, 0.37 * big, 0.22 * big
        pygame.draw.circle(s, color, (int(cx - r), int(cy)), int(r))
        pygame.draw.circle(s, color, (int(cx + r), int(cy)), int(r))
        pygame.draw.polygon(s, color, [(int(cx - 1.9 * r), int(cy + 0.3 * r)),
                                       (int(cx + 1.9 * r), int(cy + 0.3 * r)), (int(cx), int(cy + 2.6 * r))])
        pygame.draw.circle(s, mix_white(color, 0.7), (int(cx - 1.05 * r), int(cy - 0.35 * r)), max(1, int(0.28 * r)))
        surf = pygame.transform.smoothscale(s, (size, size))
        self._heart_cache[key] = surf
        return surf


class Button:
    """A glowing pill button with hover and press animation."""

    def __init__(self, ui: UIKit, rect: pygame.Rect, label: str, callback: Callable[[], None],
                 primary: bool = True, font_size: int = 28) -> None:
        self.ui = ui
        self.rect = pygame.Rect(rect)
        self.label = label
        self.callback = callback
        self.primary = primary
        self.font_size = font_size
        self.enabled = True
        self._hover = 0.0
        self._press = 0.0
        self._hot = False
        self._down = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process a mouse event. Returns True when the button was clicked."""
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEMOTION:
            self._hot = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._down = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            clicked = self._down and self.rect.collidepoint(event.pos)
            self._down = False
            if clicked:
                self.callback()
                return True
        return False

    def update(self, dt: float) -> None:
        """Animate hover/press easing."""
        self._hot = self._hot or self.rect.collidepoint(pygame.mouse.get_pos())
        target = 1.0 if self._hot else 0.0
        self._hover += (target - self._hover) * min(1.0, dt * 14.0)
        self._press += ((1.0 if self._down else 0.0) - self._press) * min(1.0, dt * 22.0)
        self._hot = False

    def draw(self, surface: pygame.Surface, alpha: int = 255, dy: int = 0) -> None:
        """Draw the button; ``alpha``/``dy`` let a parent fade and slide it in."""
        pal = self.ui.palette
        grow = int(7 * self._hover) - int(4 * self._press)
        r = self.rect.inflate(grow * 2, grow).move(0, dy)
        if self.primary:
            top, bottom, text_col = mix_white(pal.accent, 0.3), pal.accent_dark, (255, 255, 255)
        else:
            top, bottom, text_col = (255, 255, 255), (238, 230, 250), pal.accent_dark
        if self._hover > 0.03:
            glow = self.ui.glow.get(int(max(r.w, r.h) * 0.62), pal.accent, 2.0)
            glow.set_alpha(int(150 * self._hover * alpha / 255))
            surface.blit(glow, glow.get_rect(center=r.center))
        pill = self.ui.pill_surface(r.w, r.h, top, bottom)
        if alpha < 255:
            pill.set_alpha(alpha)
        surface.blit(pill, (r.x - self.ui.PANEL_MARGIN, r.y - self.ui.PANEL_MARGIN))
        if alpha < 255:
            pill.set_alpha(255)
        self.ui.draw_text(surface, self.label, self.font_size, text_col, r.center, alpha=alpha, shadow=self.primary)


class Segmented:
    """A pill-shaped multiple-choice selector with an animated sliding highlight.

    Used for the difficulty picker and every row of the settings screen. Click a segment, or
    call :meth:`step` from the keyboard handler.
    """

    def __init__(self, ui: UIKit, rect: pygame.Rect, options: List[str], index: int,
                 on_change: Optional[Callable[[int], None]] = None, font_size: int = 20) -> None:
        self.ui = ui
        self.options = list(options)
        self.index = max(0, min(len(self.options) - 1, index))
        self.on_change = on_change
        self.font_size = font_size
        self.seg_w = max(1, rect.w // len(self.options))
        self.rect = pygame.Rect(rect.x, rect.y, self.seg_w * len(self.options), rect.h)
        self._pos = float(self.index)

    def set_index(self, index: int) -> None:
        """Select ``index`` (clamped) and notify the callback if it changed."""
        index = max(0, min(len(self.options) - 1, index))
        if index != self.index:
            self.index = index
            if self.on_change is not None:
                self.on_change(index)

    def step(self, delta: int) -> None:
        """Move the selection by ``delta`` segments (no wrap-around)."""
        self.set_index(self.index + delta)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Select the clicked segment. Returns True if the click landed on this widget."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.set_index((event.pos[0] - self.rect.x) // self.seg_w)
            return True
        return False

    def update(self, dt: float) -> None:
        """Slide the highlight towards the selected segment."""
        self._pos += (self.index - self._pos) * min(1.0, dt * 16.0)

    def draw(self, surface: pygame.Surface, alpha: int = 255, focused: bool = False) -> None:
        """Draw the track, sliding highlight and labels."""
        ui, pal, r = self.ui, self.ui.palette, self.rect
        ui.draw_panel(surface, r, color=(255, 255, 255, 175), radius=r.h // 2, shadow=False, alpha=alpha)
        hl = ui.pill_surface(self.seg_w - 8, r.h - 8, mix_white(pal.accent, 0.3), pal.accent_dark)
        if alpha < 255:
            hl.set_alpha(alpha)
        x = r.x + 4 + int(self._pos * self.seg_w)
        surface.blit(hl, (x - ui.PANEL_MARGIN, r.y + 4 - ui.PANEL_MARGIN))
        if alpha < 255:
            hl.set_alpha(255)
        for i, label in enumerate(self.options):
            near = 1.0 - clamp(abs(self._pos - i), 0.0, 1.0)
            color = lerp_color(pal.text_dim, (255, 255, 255), near)
            ui.draw_text(surface, label, self.font_size, color,
                         (r.x + i * self.seg_w + self.seg_w // 2, r.centery), alpha=alpha)
        if focused:
            pygame.draw.rect(surface, pal.accent, r.inflate(8, 8), width=2, border_radius=r.h // 2 + 4)


class Hud:
    """The in-game heads-up display: score, level (with progress), best score and lives."""

    CARD_H = 68
    GAP = 16
    Y = 18

    def __init__(self, ui: UIKit) -> None:
        self.ui = ui
        x = BOARD_MARGIN
        self.cards: Dict[str, pygame.Rect] = {}
        for name, width in (("score", 280), ("level", 170), ("best", 220), ("lives", 250)):
            self.cards[name] = pygame.Rect(x, self.Y, width, self.CARD_H)
            x += width + self.GAP

    def draw(self, surface: pygame.Surface, *, score: int, level: int, level_progress: float,
             best: int, lives: int, max_lives: int) -> None:
        """Render all HUD cards."""
        ui, pal = self.ui, self.ui.palette
        for name, rect in self.cards.items():
            ui.draw_panel(surface, rect, radius=22)
            label = {"score": "SCORE", "level": "LEVEL", "best": "BEST", "lives": "LIVES"}[name]
            ui.draw_text(surface, label, 15, pal.text_dim, (rect.x + 22, rect.y + 11), anchor="topleft")

        r = self.cards["score"]
        ui.draw_text(surface, f"{score:,}", 36, pal.text, (r.x + 22, r.y + 28), anchor="topleft")

        r = self.cards["level"]
        ui.draw_text(surface, str(level), 36, pal.accent_dark, (r.x + 22, r.y + 28), anchor="topleft")
        bar = pygame.Rect(r.x + 74, r.y + 40, r.w - 74 - 22, 9)
        pygame.draw.rect(surface, (234, 226, 248), bar, border_radius=5)
        fill = bar.copy()
        fill.w = max(10, int(bar.w * clamp(level_progress, 0.0, 1.0)))
        pygame.draw.rect(surface, pal.accent, fill, border_radius=5)

        r = self.cards["best"]
        ui.draw_text(surface, f"{best:,}", 36, pal.text, (r.x + 22, r.y + 28), anchor="topleft")

        r = self.cards["lives"]
        for i in range(max_lives):
            color = pal.accent if i < lives else (226, 218, 240)
            icon = ui.heart(32, color)
            surface.blit(icon, (r.x + 22 + i * 38, r.y + 27))


class _Floater:
    """One floating text label."""

    __slots__ = ("text", "x", "y", "vy", "life", "max_life", "color", "size")

    def __init__(self, text: str, x: float, y: float, color: Color, size: int, life: float) -> None:
        self.text, self.x, self.y = text, x, y
        self.vy = -62.0
        self.life = self.max_life = life
        self.color, self.size = color, size


class FloatingTexts:
    """Short-lived labels that rise and fade (score pop-ups, "Level up!")."""

    def __init__(self, ui: UIKit, capacity: int = 24) -> None:
        self.ui = ui
        self.capacity = capacity
        self._items: List[_Floater] = []

    def spawn(self, text: str, x: float, y: float, color: Color, size: int = 28, life: float = 0.9) -> None:
        """Add a floating label (oldest is dropped when at capacity)."""
        if len(self._items) >= self.capacity:
            self._items.pop(0)
        self._items.append(_Floater(text, x, y, color, size, life))

    def update(self, dt: float) -> None:
        """Move and age all labels."""
        for f in self._items:
            f.life -= dt
            f.y += f.vy * dt
            f.vy *= max(0.0, 1.0 - 2.5 * dt)
        self._items = [f for f in self._items if f.life > 0]

    def draw(self, surface: pygame.Surface) -> None:
        """Draw all labels with a fade-out over their final 40%."""
        for f in self._items:
            a = int(255 * clamp(f.life / (f.max_life * 0.4), 0.0, 1.0))
            pop = ease_out_cubic((f.max_life - f.life) / 0.18)
            size = max(10, int(f.size * (0.7 + 0.3 * pop)))
            self.ui.draw_text(surface, f.text, size, f.color, (int(f.x), int(f.y)), alpha=a, shadow=True)
