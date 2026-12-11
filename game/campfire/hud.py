"""THE LAST CAMPFIRE - the HUD: a dot and one prompt, the objective, subtitles, the dialogue box, choices,
papers, the notebook (TAB), the F6 segment menu, pause, the ending card, F3 / F4 overlays."""
from ..episodes import campfire_dialogue as S
from ..hud import UIBatch, dialogue_box

WHITE = (0.93, 0.92, 0.88, 1.0)
DIM = (0.62, 0.62, 0.6, 0.85)
AMBER = (1.0, 0.78, 0.42, 1.0)


def draw(ui, ep, w, h):
    if getattr(ep, "photo", False):                    # tools/campfire_shot.py views: picture only
        return
    if ep.mode == "end":
        _end_card(ui, ep, w, h)
        return
    p = ep.player
    play = ep.mode == "play"
    if play and ep.grab is None and ep.activity is None or play and ep.focus is not None:
        _crosshair(ui, ep, w, h)
    if play:
        _objective(ui, ep, w, h)
        if ep.hint_t > 0.0:
            a = min(1.0, ep.hint_t)
            ui.text(ep.hint, w / 2, h - 46, 2, (0.75, 0.75, 0.72, 0.7 * a), "center", upper=False)
        if p.stamina < 6.95:
            k = p.stamina / 7.0
            col = (0.85, 0.4, 0.3, 0.7) if p.winded else (0.8, 0.8, 0.75, 0.45)
            ui.rect(w / 2 - 60, h - 22, 120, 4, (0, 0, 0, 0.4))
            ui.rect(w / 2 - 60, h - 22, 120 * k, 4, col)
    if ep.clock and play:
        ui.text(ep.clock, w - 34, 30, 2, (0.8, 0.78, 0.7, 0.7), "right")
    if ep.hidden and play:
        _breath(ui, ep, w, h)
    if ep.grab is not None:
        ui.rect(w / 2 - 110, h * 0.62, 220, 10, (0, 0, 0, 0.6))
        ui.rect(w / 2 - 110, h * 0.62, 220 * min(1.0, ep.grab), 10, AMBER)
        ui.text("E", w / 2, h * 0.62 - 34, 3, WHITE, "center")
    if ep.bark is not None and play:
        _subtitle(ui, ep.bark, w, h)
    elif ep.caption_t > 0.0 and ep.caption and play:
        _subtitle(ui, ("", ep.caption), w, h, min(1.0, ep.caption_t * 1.5))
    if ep.mode == "dialogue":
        dialogue_box(ui, ep.g.dialogue)
    if ep.mode == "choice" and ep.choice:
        _choice(ui, ep, w, h)
    if ep.mode == "page" and ep.page:
        _page(ui, ep, w, h)
    if ep.show_debug:
        _debug(ui, ep, w, h)
    if ep.show_ai:
        _ai(ui, ep, w, h)
    # fades and the scare's white flash (over everything but the menus)
    if ep.fade > 0.003:
        ui.rect(0, 0, w, h, (0, 0, 0, min(1.0, ep.fade)))
    if ep.flash_white > 0.0:
        ui.rect(0, 0, w, h, (1.0, 0.97, 0.92, min(0.85, ep.flash_white)))
    if ep.dying > 0.9 and ep.card:
        ui.text(ep.card[0], w / 2, h * 0.46, 3, (0.75, 0.8, 0.82, min(1.0, ep.dying - 0.9)), "center", upper=False)
    if ep.mode == "dialogue" and ep.fade > 0.5:
        dialogue_box(ui, ep.g.dialogue)                # narration over black stays readable
    if ep.mode == "notebook":
        _notebook(ui, ep, w, h)
    if ep.mode == "jump":
        _jump(ui, ep, w, h)
    if ep.mode == "paused":
        _pause(ui, ep, w, h)


def _objective(ui, ep, w, h):
    obj = ep.objective()
    if not obj:
        return
    ui.text(obj, 34, 30, 2, (0.86, 0.84, 0.78, 0.8), upper=False)
    y = 56
    for label, have, need in ep.counters:
        done = have >= need
        ui.text(f"{label}  {have}/{need}", 34, y, 2, (0.95, 0.88, 0.62, 0.9) if not done else (0.7, 0.9, 0.6, 0.9), upper=False)
        y += 26
    if ep.seg in ("9", "9b") and hasattr(ep, "night"):
        k = max(0.0, min(1.0, ep.night["fuel"] / 1.35))
        col = (0.9, 0.2, 0.12, 0.9) if k < 0.2 else (1.0, 0.62, 0.22, 0.85)
        ui.text("Fire", 34, y, 2, (0.95, 0.88, 0.62, 0.9), upper=False)
        ui.rect(94, y + 4, 180, 10, (0, 0, 0, 0.5))
        ui.rect(94, y + 4, 180 * k, 10, col)
        y += 26
    for text, done in ep.todo:
        ui.text(("* " if done else "- ") + text, 34, y, 2, (0.6, 0.75, 0.55, 0.6) if done else (0.82, 0.8, 0.74, 0.8), upper=False)
        y += 24
    hl = ep.highlight
    if ep.points and ep.g.settings.get("highlight", "subtle") != "off" and (ep.counters or ep.todo):
        cd = hl.cooldown_fraction()
        ui.text("Q  hint", 34, y + 4, 2, (0.8, 0.8, 0.76, 0.7 if cd <= 0.0 else 0.35), upper=False)
        if cd > 0.0:
            ui.rect(34, y + 26, 74, 3, (0, 0, 0, 0.45))
            ui.rect(34, y + 26, 74 * (1.0 - cd), 3, (0.8, 0.82, 0.9, 0.6))


def _subtitle(ui, line, w, h, a=1.0):
    """A spoken line while you keep walking: the speaker's name, then the words (wrapped)."""
    who, text = line
    words, rows, cur = text.split(), [], ""
    limit = min(w - 160, 980)
    for word in words:
        t = (cur + " " + word).strip()
        if UIBatch.text_width(t, 2) > limit and cur:
            rows.append(cur)
            cur = word
        else:
            cur = t
    rows.append(cur)
    y = h - 96 - 28 * (len(rows) - 1)
    tw = max(UIBatch.text_width(r, 2) for r in rows) + 40
    if who:
        y -= 14
    ui.rect(w / 2 - tw / 2, y - (30 if who else 8), tw, 28 * len(rows) + (36 if who else 12), (0, 0, 0, 0.55 * a))
    if who:
        ui.text(who, w / 2, y - 24, 2, (1.0, 0.8, 0.5, a), "center")
    for i, r in enumerate(rows):
        ui.text(r, w / 2, y + 28 * i, 2, (0.95, 0.93, 0.88, a), "center", upper=False)


def _breath(ui, ep, w, h):
    on = ep.breath
    t = "holding your breath" if on else "HOLD SPACE"
    ui.text(t, w / 2, h * 0.6, 2, (0.7, 0.85, 0.95, 0.9) if on else (1.0, 0.8, 0.5, 0.9), "center", upper=False)


def _page(ui, ep, w, h):
    key, prompt = ep.page
    words = S.page_text(key)
    if words:
        _subtitle(ui, ("", words), w, h - 10)
    ui.text(f"E  {prompt}", w / 2, h - 40, 2, (0.9, 0.85, 0.75, 0.9), "center")


def _notebook(ui, ep, w, h):
    ui.rect(0, 0, w, h, (0, 0, 0, 0.82))
    ui.text("NOTEBOOK", 60, 50, 4, (0.85, 0.82, 0.72, 1.0))
    ui.text(f"Something about Tessa...   {len(ep.wd)}/12", 60, 110, 2, AMBER, upper=False)
    y = 144
    for n in range(1, 13):
        got = n in ep.wd
        ui.text(f"{n:2d}.  " + (S.WRONG[n] if got else "..."), 60, y, 2, WHITE if got else (0.4, 0.4, 0.4, 0.8), upper=False)
        y += 27
    y += 14
    ui.text("Papers", 60, y, 2, AMBER, upper=False)
    y += 28
    for k in [k for k in ep.notes if k in S.PAGES][-6:]:
        text = S.page_text(k)
        while UIBatch.text_width(text, 2) > w - 140:
            text = text[:-4].rstrip(". ") + "..."
        ui.text(text, 60, y, 2, (0.75, 0.74, 0.7, 0.9), upper=False)
        y += 25
    ui.text("TAB  CLOSE", w - 40, h - 40, 2, DIM, "right")


def _jump(ui, ep, w, h):
    ui.rect(0, 0, w, h, (0, 0, 0, 0.82))
    ui.text("JUMP TO SEGMENT  (F6)", w / 2, 40, 3, AMBER, "center")
    for i, (seg, label) in enumerate(S.SEGMENTS):
        on = i == ep.jump_sel
        ui.text(f"{seg:>2}   {label}", w / 2 - 260, 92 + 29 * i, 2, AMBER if on else WHITE, upper=False)
    ui.text("W / S   E: GO   F6: CLOSE", w / 2, h - 30, 2, DIM, "center")


def _crosshair(ui, ep, w, h):
    f = ep.focus
    cx, cy = w / 2, h / 2
    a = 0.85 if f is not None else 0.35
    ui.rect(cx - 2, cy - 2, 4, 4, (1, 1, 1, a))
    if f is None:
        return
    label = ("[HOLD E]  " if f.hold > 0 else "[E]  ") + f.prompt
    ui.text(label, cx, cy + 26, 2, (1.0, 0.95, 0.85, 0.9), "center", upper=False)
    if f.hold > 0 and ep.hold > 0:
        k = min(1.0, ep.hold / f.hold)
        ui.rect(cx - 50, cy + 52, 100, 5, (0, 0, 0, 0.5))
        ui.rect(cx - 50, cy + 52, 100 * k, 5, AMBER)


def _choice(ui, ep, w, h):
    q, options, sel, _ = ep.choice
    bw = min(w - 120, 900.0)
    bh = 70 + 40 * len(options)
    x, y = (w - bw) / 2, h - bh - 40
    ui.rect(x - 3, y - 3, bw + 6, bh + 6, (0.55, 0.08, 0.06, 0.5))
    ui.rect(x, y, bw, bh, (0.02, 0.015, 0.015, 0.92))
    ui.text(q, x + 28, y + 20, 2, (0.8, 0.82, 0.9, 1.0), upper=False)
    for i, label in enumerate(options):
        on = i == sel
        col = AMBER if on else WHITE
        if on:
            ui.rect(x + 18, y + 64 + 40 * i, 6, 16, AMBER)
        ui.text(f"{i + 1}.  {label}", x + 36, y + 60 + 40 * i, 2, col, upper=False)
    ui.text("W/S  1-3  E", x + bw - 20, y + bh - 26, 2, (0.6, 0.55, 0.45, 0.8), "right")


def _pause(ui, ep, w, h):
    ui.rect(0, 0, w, h, (0, 0, 0, 0.72))
    cx = w / 2
    ui.text("PAUSED", cx, 110, 5, (0.85, 0.1, 0.07, 1.0), "center")
    ui.text(ep.objective(), cx, 180, 2, (0.85, 0.82, 0.75, 0.9), "center", upper=False)
    y = 240
    for key, what in S.PAUSE_CONTROLS:
        ui.text(key, cx - 20, y, 2, AMBER, "right")
        ui.text(what, cx + 20, y, 2, WHITE, upper=False)
        y += 30
    ui.text("ESC  RESUME        Q  QUIT TO MENU", cx, h - 90, 2, DIM, "center")


def _end_card(ui, ep, w, h):
    ui.rect(0, 0, w, h, (0, 0, 0, 1.0))
    t = ep.end_t
    a = max(0.0, min(1.0, (t - 0.5) / 1.5))
    name, lines = S.ENDINGS[ep.ending]
    if ep.ending == "dawn" and len(ep.wd) >= 12:
        lines = S.DAWN_ALL
    for i, line in enumerate(lines):
        ui.text(line, w / 2, h * 0.34 + i * 40, 3, (0.85, 0.83, 0.77, a), "center", upper=False)
    b = max(0.0, min(1.0, (t - 2.0) / 1.0))
    ui.text(f"ENDING  -  {name}", w / 2, h * 0.58, 3, (0.8, 0.16, 0.1, b), "center")
    m, s = divmod(int(ep.stats["time"]), 60)
    for i, line in enumerate((f"time  {m}:{s:02d}", f"wrong details about Tessa  {len(ep.wd)}/12", f"times the lake took you  {ep.stats['caught']}")):
        ui.text(line, w / 2, h * 0.68 + i * 26, 2, (0.6, 0.6, 0.58, b), "center", upper=False)
    if t > 3.0:
        ui.text("ENTER  MENU", w - 30, h - 40, 2, (0.5, 0.5, 0.5, 0.8), "right")


def _debug(ui, ep, w, h):
    from .glkit import STATS
    r = ep.renderer
    p = ep.player
    lines = [f"{ep.g.fps:.0f} FPS   {1000.0 / max(ep.g.fps, 1e-3):.1f} ms",
             f"tier {r.tier_name if r else '-'}{'  retro' if r and r.retro else ''}   "
             f"scene {r.sw if r else 0}x{r.sh if r else 0}",
             f"draw calls {STATS.draws}",
             f"pos {p.x:.1f} {p.y:.1f} {p.z:.1f}  yaw {p.yaw:.0f}",
             f"surface {p.surface}   noise {p.noise:.1f} m   stamina {p.stamina:.1f}",
             f"segment {ep.seg}  mode {ep.mode}  points {' '.join(list(ep.points)[:6])}  fire {ep.fire_size:.2f}"]
    ui.rect(10, h - 30 - 24 * len(lines) - 10, 520, 24 * len(lines) + 16, (0, 0, 0, 0.55))
    for i, line in enumerate(lines):
        ui.text(line, 20, h - 30 - 24 * (len(lines) - i), 2, (0.6, 1.0, 0.6, 0.95), upper=False)


def _ai(ui, ep, w, h):
    gs, p = ep.guest, ep.player
    d = p.distance(gs.x, gs.z) if gs.visible else 0.0
    lines = [f"GUEST  {gs.state}  ({gs.reason})", f"distance {d:.1f} m   comes in {max(0.0, gs.wait):.1f} s",
             f"your noise {p.noise:.1f} m   hidden {ep.hidden}   lantern {ep.lantern_lit}"]
    x = w - 560
    ui.rect(x - 10, 70, 550, 24 * len(lines) + 16, (0, 0, 0, 0.55))
    for i, line in enumerate(lines):
        ui.text(line, x, 80 + 24 * i, 2, (1.0, 0.8, 0.5, 0.95), upper=False)
    if gs.visible:
        mx, my, ms = w - 140, h - 150, 2.2
        ui.rect(mx - 110, my - 110, 220, 220, (0, 0, 0, 0.45))
        ui.rect(mx - 3, my - 3, 6, 6, (1, 1, 1, 0.9))
        rx, rz = (gs.x - p.x) * ms, (gs.z - p.z) * ms
        if abs(rx) < 105 and abs(rz) < 105:
            ui.rect(mx + rx - 4, my + rz - 4, 8, 8, (1.0, 0.55, 0.2, 0.95))
