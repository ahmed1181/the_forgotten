"""2D interface: HUD, menu and end screens. Pure Python - builds vertex data only."""
import math

import numpy as np

from . import config as C
from . import font

RED = (0.85, 0.08, 0.06, 1.0)
GOLD = (1.0, 0.70, 0.12, 1.0)
WHITE = (0.92, 0.92, 0.88, 1.0)
DIM = (0.60, 0.60, 0.58, 0.85)


class UIBatch:
    """Collects quads (rects and glyphs) as [x, y, u, v, r, g, b, a] vertices."""

    def __init__(self):
        self.verts = []
        self.width = 1280.0
        self.height = 720.0

    def begin(self, width, height):
        self.verts = []
        self.width, self.height = float(width), float(height)

    def _quad(self, x, y, w, h, uv, color):
        u0, v0, u1, v1 = uv
        r, g, b, a = color
        x2, y2 = x + w, y + h
        self.verts.extend((
            x, y, u0, v0, r, g, b, a,
            x2, y, u1, v0, r, g, b, a,
            x2, y2, u1, v1, r, g, b, a,
            x, y, u0, v0, r, g, b, a,
            x2, y2, u1, v1, r, g, b, a,
            x, y2, u0, v1, r, g, b, a,
        ))

    def rect(self, x, y, w, h, color):
        u, v = font.solid_uv()
        self._quad(x, y, w, h, (u, v, u, v), color)

    @staticmethod
    def text_width(s, scale):
        return len(s) * font.ADVANCE * scale - scale if s else 0

    def text(self, s, x, y, scale=2, color=WHITE, align="left", shadow=True, upper=True):
        if upper:
            s = s.upper()
        width = self.text_width(s, scale)
        if align == "center":
            x -= width / 2
        elif align == "right":
            x -= width
        if shadow:
            self._glyphs(s, x + scale, y + scale, scale, (0, 0, 0, color[3] * 0.75))
        self._glyphs(s, x, y, scale, color)

    def _glyphs(self, s, x, y, scale, color):
        for i, ch in enumerate(s):
            if ch == " ":
                continue
            self._quad(x + i * font.ADVANCE * scale - scale, y,
                       font.CELL_W * scale, font.CELL_H * scale, font.glyph_uv(ch), color)

    def paragraph(self, s, x, y, width, scale=2, color=WHITE, line_gap=None, shadow=True, max_lines=None):
        """Word-wrapped mixed-case text. Returns the y below the last line."""
        step = (line_gap or font.LINE_H) * scale
        lines = font.wrap(s, width, scale)
        if max_lines is not None:
            lines = lines[:max_lines]
        for line in lines:
            self.text(line, x, y, scale, color, shadow=shadow, upper=False)
            y += step
        return y

    def array(self):
        return np.array(self.verts, dtype=np.float32)


def fmt_time(seconds):
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"


def _blink(t, rate=4.0):
    return 0.55 + 0.45 * math.sin(t * rate)


def _have(g, key_id):
    return key_id in g.inventory or g._used_key(key_id)


def objectives(g):
    """Two lines: the escape on foot and the escape by car."""
    keys = sum(1 for k in C.ESCAPE_KEYS if _have(g, k))
    foot = f"ON FOOT: KEYS {keys}/{len(C.ESCAPE_KEYS)}"
    if keys == len(C.ESCAPE_KEYS):
        foot += " - GET TO THE GATE"
    elif keys == 0 and _have(g, "pantry_key"):
        foot += " - THE PANTRY IS OPEN NOW"
    car = g.world.car
    parts = len(car.installed) + sum(1 for p in car.parts if p in g.inventory)
    drive = f"BY CAR: PARTS {parts}/{len(car.parts)}"
    if car.ready:
        drive = "BY CAR: READY - " + ("DRIVE!" if g._garage_open() else "OPEN THE GARAGE DOOR")
    elif parts and len(car.installed) < parts:
        drive += " - PUT THEM IN THE CAR"
    return foot, drive


def _hiding_overlay(ui, g):
    """What you see from inside a wardrobe (door slats) or under a bed (a thin gap)."""
    w, h = ui.width, ui.height
    dark = (0.01, 0.008, 0.006, 0.97)
    if g.hiding.kind == "bed":
        ui.rect(0, 0, w, h * 0.47, dark)
        ui.rect(0, h * 0.80, w, h * 0.20, dark)
        ui.rect(0, 0, w * 0.10, h, dark)
        ui.rect(w * 0.90, 0, w * 0.10, h, dark)
    else:
        bars, bar_h = 8, 58.0
        gap = (h - bars * bar_h) / (bars + 1)
        for i in range(bars):
            ui.rect(0, gap * (i + 0.5) + i * bar_h + 4, w, bar_h, dark)
        ui.rect(0, 0, w * 0.12, h, dark)
        ui.rect(w * 0.88, 0, w * 0.12, h, dark)


def _hud(ui, g):
    cx, cy = ui.width / 2, ui.height / 2
    p = g.player
    if g.hiding:
        _hiding_overlay(ui, g)
    foot, drive = objectives(g)
    ui.text(foot, cx, 18, 2, DIM, "center")
    ui.text(drive, cx, 40, 2, DIM, "center")
    k = g.killer
    if k.knocked and k.stun > 0:
        w = 180.0
        frac = max(0.0, min(1.0, k.stun / C.GUN_STUN_TIMES[0]))
        ui.text("HE IS DOWN", cx, 70, 2, (1.0, 0.55, 0.3, 0.95), "center")
        ui.rect(cx - w / 2, 92, w * frac, 4, (1.0, 0.55, 0.3, 0.8))

    # Lives
    for i in range(C.MAX_HEALTH):
        full = i < g.health
        flash = g.invuln > 0 and int(g.time * 8) % 2 == 0
        ui.text("~", 24 + i * 32, 22, 4, ((1.0, 0.3, 0.3, 1.0) if flash else (0.9, 0.1, 0.1, 1.0)) if full
                else (0.25, 0.05, 0.05, 0.8))

    # Crosshair grows when you are looking at something you can use; red while he hunts you
    hunted = g.killer.state in ("chase", "attack")
    size = 7 if g.prompt else 3
    col = (1.0, 0.15, 0.1, 0.9) if hunted else (1, 1, 1, 0.75 if g.prompt else 0.45)
    ui.rect(cx - size / 2, cy - size / 2, size, size, col)
    if g.prompt:
        ui.text(g.prompt, cx, cy + 46, 3, GOLD, "center")

    # Breath meter while hiding
    if g.hiding:
        w, h = 260.0, 10.0
        x, y = cx - w / 2, ui.height - 70
        ui.rect(x - 2, y - 2, w + 4, h + 4, (0, 0, 0, 0.6))
        locked = g.breath_lock > 0
        ui.rect(x, y, w * g.breath, h, (0.85, 0.15, 0.1, 0.95) if locked else (0.7, 0.85, 1.0, 0.95))
        ui.text("OUT OF BREATH" if locked else ("HOLDING BREATH" if g.holding else "BREATH"),
                cx, y - 24, 2, DIM, "center")

    # Stamina bar (only shown when it matters)
    if p.stamina < 0.995 or p.sprinting:
        w, h = 240.0, 8.0
        x, y = cx - w / 2, ui.height - 44
        ui.rect(x - 2, y - 2, w + 4, h + 4, (0, 0, 0, 0.55))
        color = (0.85, 0.15, 0.10, 0.95) if p.exhausted else (0.92, 0.92, 0.85, 0.9)
        ui.rect(x, y, w * p.stamina, h, color)

    ui.text("F FLASHLIGHT " + ("ON" if g.flashlight_on else "OFF"), 24, ui.height - 34, 2, DIM)
    if g.medkits:
        ui.text(f"H FIRST AID X{g.medkits}", 24, ui.height - 58, 2, (0.95, 0.5, 0.45, 0.9))

    # Weapon
    y = ui.height - 40
    if g.has_gun:
        col = WHITE if g.ammo else (0.9, 0.3, 0.25, 1.0)
        ui.text(f"PISTOL  {g.ammo}", ui.width - 24, y, 3, col if g.gun_out else DIM, "right")
        ui.text("Q " + ("PUT AWAY" if g.gun_out else "DRAW") + "   LMB SHOOT" * g.gun_out,
                ui.width - 24, y - 22, 2, DIM, "right")
        y -= 60
    elif g.ammo:
        ui.text(f"BULLETS {g.ammo}", ui.width - 24, y, 2, DIM, "right")
        y -= 36

    # Inventory: the keys and car parts you carry
    for i, (kid, name) in enumerate(g.inventory_items()):
        ui.text("`", ui.width - 40, y - 30 - i * 34, 4, GOLD, "right")
        ui.text(name, ui.width - 54, y - 26 - i * 34, 2, WHITE, "right")

    if g.message_left > 0 and not g.dialogue.active:
        alpha = min(1.0, g.message_left / 0.6)
        ui.text(g.message, cx, ui.height - 120, 3, (1, 1, 1, alpha), "center")

    # Room name card when you walk into a new room
    if g.title_left > 0:
        a = min(1.0, g.title_left / 0.7, (g.TITLE_TIME - g.title_left) / 0.4 + 0.0)
        ui.text(g.title_text, cx, ui.height * 0.30, 6, (0.92, 0.9, 0.82, max(0.0, a)), "center")

    if g.play_time < 9.0 and not g.dialogue.active:
        ui.text("WASD MOVE   SHIFT SPRINT   E INTERACT   F FLASHLIGHT   LMB SWING", cx, ui.height - 160, 2,
                (0.7, 0.7, 0.7, min(1.0, (9.0 - g.play_time))), "center")


def dialogue_box(ui, d):
    """Visual-novel text box at the bottom of the screen."""
    if not d.active:
        return
    w = min(ui.width - 80, 980.0)
    h = 150.0
    x, y = (ui.width - w) / 2, ui.height - h - 30
    ui.rect(x - 3, y - 3, w + 6, h + 6, (0.55, 0.08, 0.06, 0.55))
    ui.rect(x, y, w, h, (0.02, 0.015, 0.015, 0.90))
    if d.speaker:
        tw = UIBatch.text_width(d.speaker, 2) + 28
        ui.rect(x + 18, y - 20, tw, 30, (0.45, 0.05, 0.04, 0.95))
        ui.text(d.speaker, x + 32, y - 12, 2, (1.0, 0.92, 0.85, 1.0))
    color = (0.95, 0.93, 0.88, 1.0) if d.speaker else (0.82, 0.86, 0.95, 1.0)
    ui.paragraph(d.visible, x + 28, y + 28, w - 56, 3, color, max_lines=3)
    if not d.typing:
        a = 0.5 + 0.5 * math.sin(d.age * 6.0)
        ui.text("E / CLICK", x + w - 20, y + h - 26, 2, (1.0, 0.8, 0.4, a), "right")


def note_reader(ui, it):
    """A note you are reading: a sheet of paper over a darkened screen."""
    from .story import NOTES
    title, body = NOTES[it.note]
    ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, 0.72))
    w, h = 640.0, 560.0
    x, y = (ui.width - w) / 2, (ui.height - h) / 2
    ui.rect(x + 8, y + 8, w, h, (0, 0, 0, 0.5))
    ui.rect(x, y, w, h, (0.80, 0.75, 0.62, 0.98))
    ui.rect(x + 14, y + 14, w - 28, h - 28, (0.86, 0.82, 0.70, 1.0))
    ink = (0.15, 0.10, 0.08, 1.0)
    ui.text(title, x + w / 2, y + 40, 3, (0.4, 0.06, 0.04, 1.0), "center", shadow=False)
    ui.paragraph(body, x + 44, y + 96, w - 88, 2, ink, line_gap=13, shadow=False)
    ui.text("E  CLOSE", x + w / 2, y + h - 40, 2, (0.35, 0.2, 0.15, 1.0), "center", shadow=False)


def _menu(ui, g):
    cx, t = ui.width / 2, g.time
    ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, 0.62))
    flicker = 0.75 + 0.25 * math.sin(t * 7.0) * math.sin(t * 3.1)
    ui.text("THE FORGOTTEN", cx, 110, 10, (0.8, 0.05, 0.04, flicker), "center")
    ui.text("nobody comes looking for the forgotten", cx, 210, 2, DIM, "center", upper=False)
    rows = [("W A S D", "MOVE"), ("SHIFT", "SPRINT / HOLD BREATH"), ("C OR CTRL", "CROUCH (QUIET)"),
            ("MOUSE", "LOOK   ([ ] SENSITIVITY)"), ("E", "DOORS / TAKE / HIDE / READ"),
            ("LEFT MOUSE", "SWING FLASHLIGHT / SHOOT"), ("Q", "DRAW / PUT AWAY THE PISTOL"),
            ("H", "FIRST AID"), ("F", "FLASHLIGHT"), ("P  M  F11", "PAUSE  MUTE  FULLSCREEN"), ("ESC", "QUIT")]
    for i, (k, a) in enumerate(rows):
        y = 262 + i * 26
        ui.text(k, cx - 260, y, 2, GOLD)
        ui.text(a, cx - 20, y, 2, WHITE)
    ui.text("ESCAPE ON FOOT WITH THE KEYS - OR FIX YOUR CAR AND DRIVE", cx, 560, 2, DIM, "center")
    start = "PRESS ENTER OR CLICK TO BEGIN" if g.story_enabled else "PRESS ENTER OR CLICK TO START"
    ui.text(start, cx, 610, 3, (1, 1, 1, _blink(t)), "center")
    if g.story_enabled:
        ui.text("TAB - SKIP THE INTRO", cx, 652, 2, DIM, "center")


ENDINGS = {
    "foot": ("YOU ESCAPED", "ON FOOT, THROUGH THE GATE"),
    "car": ("YOU DROVE AWAY", "IN YOUR OWN CAR, PUT BACK TOGETHER"),
}


def _victory(ui, g):
    if g.dialogue.active:
        ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, 0.35))
        return
    cx = ui.width / 2
    title, sub = ENDINGS.get(g.ending or "foot", ENDINGS["foot"])
    ui.rect(0, 0, ui.width, ui.height, (0.0, 0.06, 0.03, 0.80))
    ui.text(title, cx, 200, 9, (0.55, 0.95, 0.65, 1.0), "center")
    ui.text(sub, cx, 310, 3, WHITE, "center")
    ui.text(f"TIME {fmt_time(g.play_time)}    SHOTS FIRED {g.shots_fired}    RATS {g.rats.killed}",
            cx, 370, 2, DIM, "center")
    other = "THERE IS ANOTHER WAY OUT. " + ("TRY THE CAR." if g.ending == "foot" else "TRY THE KEYS.")
    ui.text(other, cx, 410, 2, DIM, "center")
    ui.text("PRESS R TO PLAY AGAIN   ESC TO QUIT", cx, 480, 2, (1, 1, 1, _blink(g.time)), "center")


def _gameover(ui, g):
    cx = ui.width / 2
    ui.rect(0, 0, ui.width, ui.height, (0.18, 0.0, 0.0, 0.72))
    ui.text("YOU DIED", cx, 230, 10, RED, "center")
    foot, drive = objectives(g)
    ui.text(f"TIME {fmt_time(g.play_time)}", cx, 360, 3, WHITE, "center")
    ui.text(foot + "    " + drive, cx, 400, 2, DIM, "center")
    if g.death_timer > 1.0:
        ui.text("PRESS R TO TRY AGAIN", cx, 470, 3, (1, 1, 1, _blink(g.time)), "center")


def draw_game_ui(ui, g):
    s = g.state
    if getattr(g, "episode", None) is not None:
        if g.fade > 0.003:                       # under the text: cards and endings stay readable
            ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, min(1.0, g.fade)))
        if s == "menu":
            g.menu.draw(ui, g.time)
        elif getattr(g, "demo", None) is None or not g.demo.hide_hud:
            g.episode.draw_ui(ui)
        return
    if s == "playing":
        _hud(ui, g)
        if g.reading is not None:
            note_reader(ui, g.reading)
    if s == "paused":
        cx = ui.width / 2
        ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, 0.7))
        ui.text("PAUSED", cx, 120, 8, WHITE, "center")
        foot, drive = objectives(g)
        ui.text(foot, cx, 220, 2, GOLD, "center")
        ui.text(drive, cx, 246, 2, GOLD, "center")
        rows = [("WASD / SHIFT / C", "MOVE / SPRINT / CROUCH"), ("E", "DOORS, TAKE, HIDE, READ"),
                ("LEFT MOUSE", "SWING FLASHLIGHT / SHOOT"), ("Q", "DRAW / PUT AWAY THE PISTOL"),
                ("H", "FIRST AID"), ("SHIFT (HIDING)", "HOLD YOUR BREATH"), ("[  ]", "MOUSE SENSITIVITY"),
                ("F11", "FULLSCREEN"), ("M", "MUTE")]
        for i, (k, a) in enumerate(rows):
            ui.text(k, cx - 250, 300 + i * 26, 2, GOLD)
            ui.text(a, cx - 10, 300 + i * 26, 2, WHITE)
        ui.text("PRESS P TO RESUME", cx, 560, 3, (1, 1, 1, _blink(g.time)), "center")
    elif s == "menu":
        _menu(ui, g)
    elif s == "victory":
        _victory(ui, g)
    elif s == "gameover":
        _gameover(ui, g)
    if g.fade > 0.003:
        ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, min(1.0, g.fade)))
    if s == "intro" and g.intro is not None:
        g.intro.draw_ui(ui)
    if s in ("playing", "intro", "victory"):
        dialogue_box(ui, g.dialogue)
    if s in ("playing", "intro", "ending") and g.message_left > 0 and g.fade > 0.5:
        alpha = min(1.0, g.message_left / 0.6)
        ui.text(g.message, ui.width / 2, ui.height - 120, 3, (1, 1, 1, alpha), "center")
