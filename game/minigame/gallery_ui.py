"""LAST ROUND's HUD and the cabinet's screens (pure Python: builds UI quads only)."""
import math

import numpy as np

from .. import config as C
from . import art, levels
from .gallery import PAUSE_ITEMS

NEON = (1.0, 0.25, 0.75, 1.0)
CYAN = (0.35, 0.9, 1.0, 1.0)
AMBER = (1.0, 0.72, 0.2, 1.0)
WHITE = (0.95, 0.95, 0.92, 1.0)
DIM = (0.62, 0.62, 0.66, 0.9)
RED = (1.0, 0.22, 0.16, 1.0)
PANEL = (0.03, 0.02, 0.06, 0.82)

_STAR_RUNS = None


def _star_runs(n=18):
    global _STAR_RUNS
    if _STAR_RUNS is None:
        runs = []
        for j in range(n):
            v = 1.0 - (j + 0.5) / n
            row = [bool(art.star_inside((i + 0.5) / n, v)) for i in range(n)]
            i = 0
            while i < n:
                if row[i]:
                    k = i
                    while k < n and row[k]:
                        k += 1
                    runs.append((i / n, j / n, (k - i) / n, 1.0 / n))
                    i = k
                else:
                    i += 1
        _STAR_RUNS = runs
    return _STAR_RUNS


def star(ui, cx, cy, size, colour):
    for x, y, w, h in _star_runs():
        ui.rect(cx - size / 2 + x * size, cy - size / 2 + y * size, w * size + 0.5, h * size + 0.5, colour)


def ring(ui, cx, cy, r, colour, thick=2.0, segments=28, fill=1.0):
    n = max(1, int(segments * fill))
    for i in range(n):
        a = -math.pi / 2 + math.tau * i / segments
        ui.rect(cx + math.cos(a) * r - thick / 2, cy + math.sin(a) * r - thick / 2, thick, thick, colour)


def _panel(ui, x, y, w, h, edge=NEON):
    ui.rect(x - 3, y - 3, w + 6, h + 6, (edge[0] * 0.6, edge[1] * 0.6, edge[2] * 0.6, 0.9))
    ui.rect(x, y, w, h, PANEL)


def _blink(t, rate=3.0):
    return 0.55 + 0.45 * math.sin(t * rate * math.tau / 2)


def draw(ui, gal):
    s = gal.state
    if s == "off":
        return
    if s == "attract":
        _attract(ui, gal)
        return
    if s == "help":
        _help(ui, gal)
        return
    _hud(ui, gal)
    if s == "paused":
        _pause(ui, gal)
    elif s in ("results", "finished"):
        _results(ui, gal)
    elif s == "failed":
        _failed(ui, gal)


# ------------------------------------------------------------------------------------------- HUD
def _hud(ui, gal):
    w, h, cx = ui.width, ui.height, ui.width / 2
    t, wpn, sc = gal.t, gal.weapon, gal.score
    if gal.decoy_flash > 0:
        ui.rect(0, 0, w, h, (0.8, 0.05, 0.03, gal.decoy_flash * 0.6))
    # pause button (top left)
    ring(ui, 46, 46, 22, (1, 1, 1, 0.8), 3.0, 36)
    ui.rect(38, 35, 6, 22, (1, 1, 1, 0.85))
    ui.rect(49, 35, 6, 22, (1, 1, 1, 0.85))
    ui.text("ESC", 46, 76, 1, DIM, "center")
    # level plate (top right), the bonus counter, targets left
    label = f"LEVEL {gal.level_n}"
    lw = ui.text_width(label, 2) + 28
    _panel(ui, w - lw - 24, 22, lw, 34, CYAN)
    ui.text(label, w - 24 - lw / 2, 31, 2, WHITE, "center")
    ui.text(levels.THEME_NAMES[gal.theme], w - 24 - lw / 2, 64, 1, DIM, "center")
    star(ui, w - 44, 96, 18, AMBER if gal.bonus_count else (0.4, 0.4, 0.4, 0.6))
    ui.text(f"{gal.bonus_count}", w - 62, 90, 2, AMBER if gal.bonus_count else DIM, "right")
    req = sum(1 for x in gal.targets if x.required)
    ui.text(f"TARGETS {req - gal.required_left()}/{req}", w - 24, 120, 2, WHITE, "right")
    # score and combo (centre top), timer under it
    total = gal.run_score + (sc.points if gal.state in ("playing", "paused", "failed") else 0)
    ui.text(f"{max(0, total):07d}", cx, 20, 4, WHITE, "center")
    mult = sc.multiplier
    if mult > 1:
        pop = 1 + int(gal.combo_flash > 0.2)
        ui.text(f"X{mult}", cx + 150, 22 - pop * 2, 3 + pop, CYAN, "left")
        ui.text("COMBO", cx + 152, 56, 1, CYAN)
    if gal.timer is not None:
        tl = gal.timer
        col = RED if tl < 10 and int(t * 4) % 2 == 0 else WHITE
        ui.text(f"{int(tl // 60)}:{int(tl % 60):02d}", cx, 64, 3, col, "center")
    if gal.lvl["wind"]:
        arrows = ">" * (1 + int(abs(gal.lvl["wind"]) / 0.08))
        txt = f"WIND {arrows}" if gal.lvl["wind"] > 0 else f"{'<' * len(arrows)} WIND"
        ui.text(txt, cx, 100 if gal.timer is not None else 66, 2, (0.9, 0.7, 0.4, 0.95), "center")
    # ammo (bottom left)
    empty = wpn.mag == 0
    col = RED if empty and int(t * 5) % 2 == 0 else WHITE
    x0, y0 = 30, h - 92
    ui.rect(x0, y0, 22, 52, (0.15, 0.15, 0.17, 0.9))                       # the magazine icon
    for k in range(C.GALLERY["mag_size"]):
        on = k < wpn.mag
        ui.rect(x0 + 4, y0 + 46 - (k + 1) * 6.4, 14, 4.4, (1.0, 0.8, 0.35, 0.95) if on else (0.3, 0.3, 0.3, 0.6))
    ui.text(f"{wpn.mag}X", x0 + 32, y0 + 8, 4, col)
    x1 = x0 + 140
    for k in range(min(wpn.spares, 6)):
        ui.rect(x1 + k * 9, y0 + 18, 7, 30, (0.75, 0.75, 0.8, 0.95))
    ui.text(f"X{wpn.spares}", x1 + min(wpn.spares, 6) * 9 + 8, y0 + 20, 3,
            RED if wpn.spares == 0 and empty else WHITE)
    if empty and wpn.spares > 0 and not wpn.reloading:
        ui.text("R  RELOAD", x0, y0 - 26, 2, AMBER)
    # reload arc (bottom centre)
    if wpn.reloading:
        f = min(1.0, wpn.reload_t / C.GALLERY["reload_time"])
        ring(ui, cx, h - 70, 24, (0.3, 0.3, 0.35, 0.6), 3.0, 40)
        ring(ui, cx, h - 70, 24, AMBER, 4.0, 40, f)
        ui.text("RELOADING", cx, h - 36, 1, AMBER, "center")
    # crosshair: a dot and a ring that opens up after a shot
    # (aiming down the sights: the gun's own sights take over, the ring fades to a faint dot)
    if gal.state == "playing":
        px_per_deg = h / gal.fov()
        r = 6 + gal.spread() * px_per_deg * 0.5
        hip = 1.0 - min(1.0, gal.ads * 1.4)
        ui.rect(cx - 2, h / 2 - 2, 4, 4, (1, 1, 1, 0.95 * hip + 0.25 * (1.0 - hip)))
        if hip > 0.02:
            ring(ui, cx, h / 2, r, (1, 1, 1, 0.7 * hip), 2.0, 24)
        if gal.hitmarker > 0:
            col = AMBER if gal.hit_bull else (1, 1, 1, 0.95)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                for k in range(3):
                    d = r + 4 + k * 3
                    ui.rect(cx + sx * d * 0.7 - 1.5, h / 2 + sy * d * 0.7 - 1.5, 3, 3, col)
    # floating score numbers
    for text, pos, age, colour in gal.popups:
        if age < 0:
            continue
        p = gal.project(pos, ui.width, ui.height)
        if p is None:
            continue
        a = max(0.0, 1.0 - age)
        ui.text(text, p[0], p[1] - age * 30, 3, (colour[0], colour[1], colour[2], a), "center")
    # level intro banner
    if gal.state == "playing" and gal.state_t < 1.8:
        a = min(1.0, (1.8 - gal.state_t) / 0.4)
        ui.rect(0, h * 0.36, w, 92, (0, 0, 0, 0.55 * a))
        ui.text(f"LEVEL {gal.level_n}", cx, h * 0.36 + 12, 5, (NEON[0], NEON[1], NEON[2], a), "center")
        sub = gal.lvl["name"] + ("" if gal.timer is None else f"   -   {int(gal.timer)} SECONDS")
        ui.text(sub, cx, h * 0.36 + 64, 2, (1, 1, 1, a), "center")


# ------------------------------------------------------------------------------------------- screens
def _attract(ui, gal):
    w, h, cx, t = ui.width, ui.height, ui.width / 2, gal.t
    d = gal.data
    ui.rect(0, 0, w, h, (0.02, 0.0, 0.05, 0.45))
    flick = 0.8 + 0.2 * math.sin(t * 9.0) * math.sin(t * 2.7)
    ui.text("LAST ROUND", cx + 4, 104, 9, (0.3, 0.0, 0.2, 0.8), "center", shadow=False)
    ui.text("LAST ROUND", cx, 100, 9, (NEON[0] * flick, NEON[1], NEON[2] * flick, 1.0), "center")
    ui.text("- AN ARCADE SHOOTING GALLERY -", cx, 196, 2, CYAN, "center")
    _panel(ui, cx - 230, 250, 460, 170, CYAN)
    ui.text("HIGH SCORE", cx, 266, 2, AMBER, "center")
    ui.text(f"{d['high_score']:07d}", cx, 292, 5, WHITE, "center")
    ui.text(f"CREDITS {d['tokens']}", cx - 210, 362, 2, WHITE)
    ui.text(f"LAST LEVEL {d['last_level'] or '-'}", cx + 210, 362, 2, WHITE, "right")
    total_stars = sum(int(v) for v in d["stars"].values())
    star(ui, cx - 16, 400, 16, AMBER)
    ui.text(f"{total_stars}/{levels.COUNT * 3}", cx - 4, 393, 2, AMBER)
    cps = levels.checkpoints_up_to(d["checkpoint"])
    if len(cps) > 1:
        ui.text(f"START AT  <  LEVEL {gal.start_choice}  >   {levels.THEME_NAMES[levels.theme_of(gal.start_choice)]}",
                cx, 450, 2, WHITE, "center")
    ui.text("PRESS E TO START", cx, 500, 4, (1, 1, 1, _blink(t)), "center")
    ui.text("ESC  WALK AWAY", cx, h - 60, 2, DIM, "center")


def _help(ui, gal):
    w, h, cx = ui.width, ui.height, ui.width / 2
    ui.rect(0, 0, w, h, (0.02, 0.0, 0.05, 0.75))
    _panel(ui, cx - 390, 70, 780, 560, NEON)
    ui.text("HOW TO PLAY", cx, 92, 4, NEON, "center")
    lines = [("MOUSE", "AIM"), ("LEFT CLICK", "FIRE"), ("RIGHT CLICK", "HOLD: AIM DOWN THE SIGHTS"),
             ("R", "RELOAD (7 ROUNDS A MAGAZINE)"), ("ESC / P", "PAUSE")]
    y = 150
    for k, v in lines:
        ui.text(k, cx - 40, y, 2, AMBER, "right")
        ui.text(v, cx - 10, y, 2, WHITE)
        y += 30
    y += 16
    rules = ["Shoot every target before your ammo or the clock runs out.",
             "Bullseye 100   inner ring 50   outer ring 25   body 10.",
             "Hits in a row build a combo: x2, x3, x4. A miss ends it.",
             "White targets with a red cross: DO NOT SHOOT.",
             "Spinning targets only count on the painted side.",
             "Hit the gold star for a spare magazine or more time.",
             "Watch the flag: wind pushes your bullets."]
    for line in rules:
        ui.text(line, cx - 355, y, 2, WHITE, upper=False)
        y += 28
    ui.text("PRESS E TO PLAY", cx, h - 120, 3, (1, 1, 1, _blink(gal.t)), "center")


def _pause(ui, gal):
    w, h, cx = ui.width, ui.height, ui.width / 2
    s = gal.g.settings
    ui.rect(0, 0, w, h, (0, 0, 0, 0.6))
    _panel(ui, cx - 220, 150, 440, 380, NEON)
    ui.text("PAUSED", cx, 170, 5, NEON, "center")
    labels = {"resume": "RESUME", "restart": "RESTART LEVEL",
              "crt": f"CRT FILTER  {'ON' if s.get('arcade_crt', True) else 'OFF'}",
              "shake": f"SCREEN SHAKE  {'ON' if s.get('arcade_shake', True) else 'OFF'}",
              "music": f"MUSIC  {'ON' if s.get('arcade_music', True) else 'OFF'}",
              "quit": "QUIT TO GAS STATION"}
    y = 250
    for i, key in enumerate(PAUSE_ITEMS):
        on = i == gal.sel
        if on:
            ui.rect(cx - 190, y - 6, 380, 32, (1.0, 0.25, 0.75, 0.3))
        ui.text(labels[key], cx, y, 2, WHITE if on else DIM, "center")
        y += 42
    ui.text("W S  CHOOSE    E  SELECT    ESC  RESUME", cx, 548, 1, DIM, "center")


def _results(ui, gal):
    w, h, cx = ui.width, ui.height, ui.width / 2
    r = gal.results
    if r is None:
        return
    ui.rect(0, 0, w, h, (0, 0, 0, 0.5))
    _panel(ui, cx - 260, 110, 520, 470, CYAN)
    title = "YOU BEAT LAST ROUND!" if gal.state == "finished" else f"LEVEL {gal.level_n} CLEAR"
    ui.text(title, cx, 130, 4, CYAN, "center")
    shown = r["shown"]
    rows = [("TARGETS", f"{r['points']}"), (f"SPEED BONUS", f"+{r['speed']}"),
            (f"ACCURACY {r['acc_pct']}%", f"+{r['accuracy']}"), ("BEST COMBO", f"{r['streak']} HITS")]
    y = 196
    for k, v in rows:
        ui.text(k, cx - 220, y, 2, DIM)
        ui.text(v, cx + 220, y, 2, WHITE, "right")
        y += 30
    ui.rect(cx - 220, y + 2, 440, 2, (1, 1, 1, 0.4))
    ui.text("LEVEL TOTAL", cx - 220, y + 14, 2, AMBER)
    ui.text(f"{r['total']}", cx + 220, y + 14, 3, AMBER, "right")
    ui.text("SCORE", cx - 220, y + 50, 2, DIM)
    ui.text(f"{gal.run_score:07d}", cx + 220, y + 48, 3, WHITE, "right")
    for k in range(3):                                         # the stars, one by one
        lit = shown >= k + 2 and k < r["stars"]
        star(ui, cx - 80 + k * 80, y + 130, 58 if lit else 50, AMBER if lit else (0.25, 0.25, 0.28, 0.8))
    yy = y + 176
    if r["record"]:
        ui.text("NEW HIGH SCORE!", cx, yy, 3, (NEON[0], NEON[1], NEON[2], _blink(gal.t, 4.0)), "center")
        yy += 34
    if r["token"]:
        ui.text("+1 FREE CREDIT", cx, yy, 2, CYAN, "center")
    if gal.state_t > 1.0:
        nxt = "E  MAIN SCREEN" if gal.state == "finished" else "E  NEXT LEVEL"
        ui.text(f"{nxt}     ESC  MAIN SCREEN" if gal.state != "finished" else nxt, cx, 600, 2, WHITE, "center")


def _failed(ui, gal):
    w, h, cx = ui.width, ui.height, ui.width / 2
    ui.rect(0, 0, w, h, (0.15, 0.0, 0.0, 0.5))
    _panel(ui, cx - 250, 200, 500, 250, RED)
    why = "TIME'S UP" if getattr(gal, "fail_reason", "") == "time" else "OUT OF AMMO"
    ui.text(why, cx, 230, 5, RED, "center")
    left = gal.required_left()
    ui.text(f"{left} TARGET{'S' if left != 1 else ''} STILL STANDING", cx, 300, 2, WHITE, "center")
    cp = levels.checkpoint_of(gal.level_n)
    ui.text(f"E  TRY LEVEL {gal.level_n} AGAIN", cx, 350, 2, AMBER, "center")
    ui.text(f"ESC  MAIN SCREEN  (CHECKPOINT: LEVEL {cp})", cx, 385, 2, DIM, "center")
