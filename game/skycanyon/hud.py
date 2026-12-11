"""2D overlay: score panel, hearts, debug text, flash and end screens."""
import math

import pygame
from OpenGL.GL import *

import config as C


class TextRenderer:
    """Renders strings with pygame fonts into cached OpenGL textures."""

    MAX_CACHE = 400

    def __init__(self):
        self.fonts = {}
        self.cache = {}

    def _font(self, size):
        if size not in self.fonts:
            self.fonts[size] = pygame.font.SysFont("segoeui,arial,helvetica,dejavusans", size, bold=True)
        return self.fonts[size]

    def get(self, text, size, color=C.HUD_TEXT_COLOR):
        key = (text, size, color)
        entry = self.cache.get(key)
        if entry is None:
            if len(self.cache) > self.MAX_CACHE:
                self.clear()
            surf = self._font(size).render(text, True, color).convert_alpha()
            w, h = surf.get_size()
            data = pygame.image.tostring(surf, "RGBA", False)
            tex = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, tex)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
            glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
            entry = (tex, w, h)
            self.cache[key] = entry
        return entry

    def size(self, text, size):
        _, w, h = self.get(text, size)
        return w, h

    def draw(self, text, x, y, size, color=C.HUD_TEXT_COLOR, align="left", alpha=1.0):
        """Draw text with its top at y. align: left / center / right. Returns width."""
        tex, w, h = self.get(text, size, color)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, tex)
        glColor4f(1, 1, 1, alpha)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0); glVertex2f(x, y)
        glTexCoord2f(1, 0); glVertex2f(x + w, y)
        glTexCoord2f(1, 1); glVertex2f(x + w, y + h)
        glTexCoord2f(0, 1); glVertex2f(x, y + h)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        return w

    def clear(self):
        if self.cache:
            glDeleteTextures([e[0] for e in self.cache.values()])
        self.cache = {}


def rounded_rect(x, y, w, h, r, color):
    r = min(r, w / 2, h / 2)
    glColor4f(*color)
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(x + w / 2, y + h / 2)
    corners = ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180))
    for cx, cy, start in corners:
        for i in range(9):
            a = math.radians(start + i * 90 / 8)
            glVertex2f(cx + math.cos(a) * r, cy + math.sin(a) * r)
    glVertex2f(x + w - r, y)       # close the fan
    glEnd()


def heart(cx, cy, size, color):
    """Classic parametric heart, centred on (cx, cy), roughly size px wide."""
    s = size / 34.0
    glColor3f(*color)
    glBegin(GL_TRIANGLE_FAN)
    glVertex2f(cx, cy)
    for i in range(41):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        glVertex2f(cx + x * s, cy - y * s - 2 * s)
    glEnd()


def fmt_time(seconds, tenths=False):
    m, s = divmod(seconds, 60)
    if tenths:
        return f"{int(m)}:{s:04.1f}"
    return f"{int(m)}:{int(s):02d}"


class HUD:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.text = TextRenderer()

    def begin(self):
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, self.w, self.h, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glDisable(GL_DEPTH_TEST)
        glDisable(GL_FOG)
        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    def end(self):
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        glPopMatrix()
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)

    # -------------------------------------------------------------- game ---
    def draw(self, game):
        self._flash(game)
        self._panel(game)
        self._debug(game)
        self._message(game)
        if game.state == "playing" and game.plane.boosting:
            self.text.draw(">>  BOOST  <<", self.w / 2, self.h - 70, 32, C.HUD_ACCENT_COLOR, "center",
                           0.75 + 0.25 * math.sin(pygame.time.get_ticks() / 60.0))
        if game.state == "paused":
            self._overlay("PAUSED", ["Press P to resume"], C.HUD_ACCENT_COLOR)
        elif game.state == "gameover":
            r = game.rings
            self._overlay("GAME OVER", [
                f"SCORE  {r.score}",
                f"RINGS  {r.collected}/{C.RING_COUNT}      TIME  {fmt_time(game.elapsed)}",
            ], (255, 90, 90), prompt=game.end_timer > C.RESTART_DELAY_SEC)
        elif game.state == "win":
            r = game.rings
            self._overlay("YOU WIN!", [
                f"All {C.RING_COUNT} rings in  {fmt_time(game.elapsed, tenths=True)}",
                f"SCORE  {r.score}      BEST STREAK  {r.best_streak}",
            ], C.HUD_ACCENT_COLOR, prompt=game.end_timer > C.RESTART_DELAY_SEC)

    def _panel(self, game):
        r = game.rings
        size = 24
        items = [
            ("SCORE", str(r.score)),
            ("TIME", fmt_time(game.elapsed)),
            ("RINGS", f"{r.collected}/{C.RING_COUNT}"),
            ("COMBO", f"x{r.multiplier}"),
            ("LIVES", None),
        ]
        sep = "|"
        gap = 16
        heart_size, heart_gap = 24, 6
        # measure
        widths = []
        for label, value in items:
            w = self.text.size(label + " ", size)[0]
            w += self.text.size(value, size)[0] if value else C.LIVES * (heart_size + heart_gap)
            widths.append(w)
        sep_w = self.text.size(sep, size)[0]
        total = sum(widths) + (len(items) - 1) * (sep_w + 2 * gap)
        pad_x, pad_y = 26, 10
        th = self.text.size("SCORE", size)[1]
        pw, ph = total + 2 * pad_x, th + 2 * pad_y
        px, py = (self.w - pw) / 2, 14
        rounded_rect(px, py, pw, ph, 18, C.HUD_PANEL_COLOR)

        x, y = px + pad_x, py + pad_y
        for i, (label, value) in enumerate(items):
            x += self.text.draw(label + " ", x, y, size, C.HUD_DIM_COLOR)
            if value is not None:
                color = C.HUD_ACCENT_COLOR if label == "COMBO" and r.multiplier > 1 else C.HUD_TEXT_COLOR
                x += self.text.draw(value, x, y, size, color)
            else:
                for n in range(C.LIVES):
                    col = C.HEART_COLOR if n < game.lives else C.HEART_LOST_COLOR
                    heart(x + heart_size / 2, y + th / 2, heart_size, col)
                    x += heart_size + heart_gap
            if i < len(items) - 1:
                x += gap
                x += self.text.draw(sep, x, y, size, C.HUD_DIM_COLOR)
                x += gap

    def _debug(self, game):
        c = game.controller
        size = 16
        lines = [
            f"ROLL {int(round(c.roll))}°  PITCH {int(round(c.pitch))}°",
            f"RAW   roll {c.raw_roll:+6.1f}°  pitch {c.raw_pitch:+6.1f}°",
            f"OUT   roll {c.roll:+6.1f}°  pitch {c.pitch:+6.1f}°   "
            f"(vx {game.plane.vx:+5.1f}  vy {game.plane.vy:+5.1f})",
            f"BUTTON  raw '{c.button_raw}'  ->  {'PRESSED' if c.button else 'released'}",
            f"F1 SWAP_AXES {'ON' if C.SWAP_AXES else 'off'}   F2 INVERT_ROLL {'ON' if C.INVERT_ROLL else 'off'}"
            f"   F3 INVERT_PITCH {'ON' if C.INVERT_PITCH else 'off'}"
            f"   F4 BUTTON_ACTIVE_LOW {'ON' if C.BUTTON_ACTIVE_LOW else 'off'}",
            c.status_text(),
        ]
        msg = c.recent_message()
        if msg:
            lines.append(msg)
        lines.append(f"{game.fps:.0f} FPS   SPEED {game.plane.speed:.0f}"
                     f"{'  BOOST' if game.plane.boosting else ''}   "
                     "Arrows/WASD steer  SPACE boost  C calibrate  P pause  ESC quit")
        y = self.h - 12 - len(lines) * 22
        for line in lines:
            self.text.draw(line, 13, y + 1, size, (0, 0, 0), alpha=0.6)
            self.text.draw(line, 12, y, size, C.HUD_TEXT_COLOR)
            y += 22

    def _message(self, game):
        if game.message_timer <= 0 or not game.message:
            return
        alpha = min(1.0, game.message_timer / 0.4)
        y = self.h * 0.2
        self.text.draw(game.message, self.w / 2 + 2, y + 2, 40, (0, 0, 0), "center", alpha * 0.5)
        self.text.draw(game.message, self.w / 2, y, 40, game.message_color, "center", alpha)

    def _flash(self, game):
        if game.flash <= 0:
            return
        a = game.flash / C.FLASH_SEC * 0.45
        glColor4f(1.0, 0.15, 0.1, a)
        glBegin(GL_QUADS)
        glVertex2f(0, 0); glVertex2f(self.w, 0); glVertex2f(self.w, self.h); glVertex2f(0, self.h)
        glEnd()

    def _overlay(self, title, lines, title_color, prompt=False):
        glColor4f(0, 0, 0, 0.45)
        glBegin(GL_QUADS)
        glVertex2f(0, 0); glVertex2f(self.w, 0); glVertex2f(self.w, self.h); glVertex2f(0, self.h)
        glEnd()
        pw, ph = 620, 150 + 44 * len(lines) + (50 if prompt else 0)
        px, py = (self.w - pw) / 2, (self.h - ph) / 2
        rounded_rect(px, py, pw, ph, 26, C.HUD_PANEL_COLOR)
        cx = self.w / 2
        y = py + 28
        self.text.draw(title, cx, y, 72, title_color, "center")
        y += 110
        for line in lines:
            self.text.draw(line, cx, y, 28, C.HUD_TEXT_COLOR, "center")
            y += 44
        if prompt:
            blink = 0.55 + 0.45 * math.sin(pygame.time.get_ticks() / 250.0)
            self.text.draw("Press SPACE / button to restart", cx, y + 12, 24, C.HUD_ACCENT_COLOR, "center", blink)
