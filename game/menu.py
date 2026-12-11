"""The title menu: Continue, Episodes, Settings, Quit - drawn over a slow shot of the house at night.

    menu.update(dt, just)  -> None | ("play", episode_id, night) | ("quit",)
    menu.draw(ui, t)
"""
import math

from . import saves

EPISODES = [
    dict(id="house_sitter", number=1, title="THE HOUSE-SITTER", ready=True, endings=5,
         blurb="A family asks you to watch their house in the woods for a week. "
               "Water the plants. Feed the cat. Take out the trash. Nobody else has a key."),
    dict(id="campfire", number=3, title="THE LAST CAMPFIRE", ready=True, endings=5,
         blurb="The last weekend at Lake Wren before it closes for good. Three friends, two tents, one campfire. "
               "Sign the register. Keep the fire lit. Nobody goes in the lake after dark."),
]
EP1_NOTES = {"easy": "more room for noise while you hide, a calmer cat, more hints",
             "normal": "the intended experience",
             "hard": "he hears you sooner; fewer warnings"}
QUALITY_NOTES = {"low": "for weak graphics chips: softer image, no light shafts or mist",
                 "medium": "the default: light shafts, mist, soft shadows",
                 "high": "full resolution, dust in the air and a soft glow around lights (slower)",
                 "ultra": "episode 3 only: sharper shadows and a longer view (the slowest; others use high)"}
HIGHLIGHT_NOTES = {"off": "nothing glows; the [E] prompt still shows what you can use",
                   "subtle": "the default: what you look at glows softly at its edges",
                   "strong": "a brighter glow, easier to spot in the dark"}
SCARE_NOTES = {"full": "the intended experience: loud stings and a short white flash at the big scares",
               "reduced": "quieter stings, no flashes",
               "off": "no stings or flashes; the scares still happen, quietly"}
MIC_PRIVACY = ["Optional. Off by default. Your microphone makes the noise bar rise when you talk or cough.",
               "Privacy: the sound is never saved, recorded, uploaded or shown. Only one loudness number",
               "is used, and each sound block is thrown away immediately.",
               "Needs: py -m pip install -r requirements-mic.txt  (and Windows microphone access allowed)."]


def story_module(episode_id):
    if episode_id == "campfire":
        from .episodes import campfire_dialogue as S
    else:
        from .episodes import house_sitter_story as S
    return S

RED = (0.78, 0.07, 0.05, 1.0)
WHITE = (0.93, 0.92, 0.88, 1.0)
DIM = (0.58, 0.58, 0.56, 0.9)
AMBER = (1.0, 0.78, 0.4, 1.0)


class Menu:
    def __init__(self, settings, apply_settings):
        self.settings = settings
        self.apply = apply_settings
        self.page = "root"
        self.sel = 0
        self.t = 0.0
        self.card = None                       # (episode, night, seconds shown)
        self.night_pick = 1
        self.notice = None                     # a one-line message on the settings page (mic errors...)
        self.mic = None                        # the calibration page's own microphone reader

    # ------------------------------------------------------------------ pages
    def root_items(self):
        items = []
        cp = saves.continue_point()
        if cp:
            if cp[0] == "campfire":
                items.append(("continue", "CONTINUE  -  THE LAST CAMPFIRE"))
            else:
                items.append(("continue", f"CONTINUE  -  NIGHT {cp[1]}"))
        items += [("episodes", "EPISODES"), ("settings", "SETTINGS"), ("quit", "QUIT")]
        return items

    def episode_items(self):
        return [(e["id"], f"EPISODE {e['number']}   {e['title']}" + ("" if e["ready"] else "   - COMING SOON"))
                for e in EPISODES] + [("back", "BACK")]

    def setting_items(self):
        s = self.settings
        return [("sensitivity", f"MOUSE SENSITIVITY   < {s['sensitivity'] * 100:.0f}% >"),
                ("volume", f"VOLUME   < {s['volume'] * 100:.0f}% >"),
                ("retro", f"RETRO VIDEO FILTER   < {'ON' if s['retro'] else 'OFF'} >"),
                ("fullscreen", f"FULLSCREEN   < {'ON' if s['fullscreen'] else 'OFF'} >"),
                ("brightness", f"BRIGHTNESS   < {s.get('brightness', 1.0) * 100:.0f}% >"),
                ("quality", f"GRAPHICS QUALITY   < {s.get('quality', 'medium').upper()} >"),
                ("ep1_difficulty", f"EPISODE 1 DIFFICULTY   < {s.get('ep1_difficulty', 'normal').upper()} >"),
                ("scare", f"SCARE INTENSITY   < {s.get('scare', 'full').upper()} >"),
                ("highlight", f"HIGHLIGHT USABLE THINGS   < {s.get('highlight', 'subtle').upper()} >"),
                ("ep3_retro", f"EPISODE 3 LOOK   < {'RETRO' if s.get('ep3_retro') else 'REALISTIC'} >"),
                ("captions", f"SOUND CAPTIONS   < {'ON' if s.get('captions') else 'OFF'} >"),
                ("shake", f"CAMERA SHAKE   < {'ON' if s.get('shake', True) else 'OFF'} >"),
                ("mic", f"USE MY MICROPHONE   < {'ON' if s.get('mic') else 'OFF'} >"),
                ("mic_sensitivity", f"MICROPHONE SENSITIVITY   < {s.get('mic_sensitivity', 1.0) * 100:.0f}% >"),
                ("calibrate", "CALIBRATE MICROPHONE..."),
                ("back", "BACK")]

    def calibrate_items(self):
        return [("back", "BACK")]

    def items(self):
        return {"root": self.root_items, "episodes": self.episode_items, "settings": self.setting_items,
                "calibrate": self.calibrate_items}[self.page]()

    def open(self, page="root"):
        if self.page == "calibrate" and page != "calibrate" and self.mic is not None:
            self.mic.stop()
        self.page, self.sel, self.card = page, 0, None
        if page != "settings":
            self.notice = None

    # ------------------------------------------------------------------ input
    def update(self, dt, just):
        self.t += dt
        if self.card is not None:
            ep, night, shown = self.card
            self.card = (ep, night, shown + dt)
            if shown + dt > 9.0 or (shown > 1.0 and (just.get("start") or just.get("back"))):
                self.card = None
                return ("play", ep, night)
            return None
        if self.page == "calibrate":
            self._update_calibration(dt)
            if just.get("back") or just.get("start"):
                self.open("settings")
            return None
        items = self.items()
        self.sel %= len(items)
        if just.get("up"):
            self.sel = (self.sel - 1) % len(items)
        if just.get("down"):
            self.sel = (self.sel + 1) % len(items)
        key = items[self.sel][0]
        if self.page == "settings" and (just.get("left") or just.get("right")):
            self._change(key, 1 if just.get("right") else -1)
            return None
        if just.get("back"):
            if self.page == "root":
                return ("quit",)
            self.open("root")
            return None
        if not just.get("start"):
            return None
        if self.page == "root":
            if key == "continue":
                ep, night = saves.continue_point()
                return ("play", ep, night)
            if key == "quit":
                return ("quit",)
            self.open(key)
        elif self.page == "episodes":
            if key == "back":
                self.open("root")
            else:
                ep = next(e for e in EPISODES if e["id"] == key)
                if ep["ready"]:
                    self.card = (key, 1, 0.0)
        elif self.page == "settings":
            if key == "back":
                saves.save_settings(self.settings)
                self.open("root")
            elif key == "calibrate":
                self._start_calibration()
            else:
                self._change(key, 1)
        return None

    def _change(self, key, step):
        s = self.settings
        if key == "sensitivity":
            s["sensitivity"] = round(max(0.25, min(3.0, s["sensitivity"] + 0.1 * step)), 2)
        elif key == "volume":
            s["volume"] = round(max(0.0, min(1.0, s["volume"] + 0.1 * step)), 2)
        elif key in ("retro", "fullscreen", "ep3_retro"):
            s[key] = not s.get(key, False)
        elif key == "brightness":
            s["brightness"] = round(max(0.5, min(1.8, s.get("brightness", 1.0) + 0.1 * step)), 2)
        elif key in ("quality", "ep1_difficulty", "scare", "highlight"):
            from . import config as C
            ids = list({"quality": C.QUALITIES, "ep1_difficulty": C.EP1_DIFFICULTIES, "scare": C.SCARE_LEVELS,
                        "highlight": C.HIGHLIGHT_LEVELS}[key])
            cur = ids.index(s.get(key)) if s.get(key) in ids else 1
            s[key] = ids[(cur + step) % len(ids)]
        elif key in ("captions", "shake", "mic"):
            s[key] = not s.get(key, key == "shake")
        elif key == "mic_sensitivity":
            s["mic_sensitivity"] = round(max(0.3, min(3.0, s.get("mic_sensitivity", 1.0) + 0.1 * step)), 2)
        elif key == "calibrate":
            return
        self.apply(key)
        saves.save_settings(s)

    # ------------------------------------------------------------------ microphone calibration
    def _start_calibration(self):
        from .mic import Mic
        s = self.settings
        self.mic = Mic(s.get("mic_sensitivity", 1.0), s.get("mic_floor", 0.004), s.get("mic_loud", 0.08))
        if not self.mic.start():
            self.notice = self.mic.error
            return
        self.mic.begin_calibration()
        self.open("calibrate")

    def _update_calibration(self, dt):
        m = self.mic
        if m is None:
            return
        if m.calib is not None and m.update_calibration(dt) == "done":
            self.settings.update(m.settings())
            saves.save_settings(self.settings)
        m.level(dt)

    # ------------------------------------------------------------------ drawing
    def draw(self, ui, t):
        w, h, cx = ui.width, ui.height, ui.width / 2
        if self.card is not None:
            self._draw_card(ui)
            return
        # dark band on the left for legibility; the house stays visible on the right
        ui.rect(0, 0, w * 0.46, h, (0, 0, 0, 0.55))
        x = 70
        flicker = 0.85 + 0.15 * math.sin(t * 7.0) * math.sin(t * 2.3)
        ui.text("THE FORGOTTEN", x, 90, 7, (0.82, 0.08, 0.05, flicker))
        ui.text("stories nobody believed", x + 4, 168, 2, DIM, upper=False)
        items = self.items()
        # the settings list is long (14 rows): tighter rows so BACK and the key hint stay on screen at 720p
        y, gap = (216, 26) if self.page == "settings" else (250, 46 if self.page == "root" else 38)
        for i, (key, label) in enumerate(items):
            on = i == self.sel
            disabled = self.page == "episodes" and key not in ("back",) and \
                not next((e["ready"] for e in EPISODES if e["id"] == key), True)
            col = AMBER if on else (DIM if disabled else WHITE)
            if on:
                ui.rect(x - 22, y + 4, 8, 14, AMBER)
            ui.text(label, x, y, 3 if self.page == "root" else 2, col)
            y += gap
        if self.page == "episodes":
            key = items[self.sel][0]
            ep = next((e for e in EPISODES if e["id"] == key), None)
            if ep:
                from . import font
                yy = y + 20
                for line in font.wrap(ep["blurb"], w * 0.46 - 120, 2):
                    ui.text(line, x, yy, 2, DIM, upper=False)
                    yy += 22
                done = saves.endings(ep["id"]) if ep["ready"] else []
                if done:
                    ui.text(f"ENDINGS FOUND: {len(done)}/{ep.get('endings', 3)}", x, yy + 12, 2,
                            (0.6, 0.8, 0.6, 0.9))
        hint = "W/S  CHOOSE    ENTER  SELECT    ESC  BACK" + ("    F10  DEMO" if self.page == "root" else "")
        if self.page == "calibrate":
            self._draw_calibration(ui, x, y)
            hint = "ENTER / ESC  BACK"
        if self.page == "settings":
            hint = "W/S  CHOOSE    A/D  CHANGE    ESC  BACK"
            key = items[self.sel][0]
            s = self.settings
            note = {"ep1_difficulty": EP1_NOTES.get(s.get("ep1_difficulty"), ""),
                    "quality": QUALITY_NOTES.get(s.get("quality"), ""),
                    "scare": SCARE_NOTES.get(s.get("scare", "full"), ""),
                    "highlight": "episode 3: " + HIGHLIGHT_NOTES.get(s.get("highlight", "subtle"), "")
                                 + ". Q makes what you are looking for glow for a moment.",
                    "ep3_retro": "realistic: the intended look. retro: low resolution, dithered colour, "
                                 "like an old console (also faster)",
                    "captions": "subtitles for important sounds ([footsteps above])",
                    "sensitivity": "while playing, [ and ] change it too",
                    "volume": "M mutes the sound at any time",
                    "retro": "an old camcorder look: grain, scanlines, a softer picture",
                    "fullscreen": "F11 switches at any time",
                    "shake": "turn it off if camera movement makes you feel unwell",
                    "brightness": "raise it if you cannot see anything, lower it if black looks grey"}.get(key)
            paras = [note] if note else []
            if key in ("mic", "mic_sensitivity", "calibrate"):         # (lines 2-3 are one sentence)
                paras += [MIC_PRIVACY[0], MIC_PRIVACY[1] + " " + MIC_PRIVACY[2], *MIC_PRIVACY[3:]]
            self._draw_side_panel(ui, paras, self.notice)
        ui.text(hint, x, h - 50, 2, DIM)

    def _draw_side_panel(self, ui, paras, notice=None):
        """Explanations for the selected setting, wrapped in a box on the right (they used to be drawn
        under the list, which ran off the bottom of the screen)."""
        from . import font
        if not paras and not notice:
            return
        w = ui.width
        px, pw = w * 0.5, min(w * 0.46, 560.0)
        lines = []
        for p in paras:
            lines += [(ln, DIM) for ln in font.wrap(p, pw - 40, 2)] + [("", DIM)]
        if notice:
            lines += [(ln, (0.95, 0.5, 0.35, 0.95)) for ln in font.wrap(notice, pw - 40, 2)]
        while lines and not lines[-1][0]:
            lines.pop()
        ph = 32 + 22 * len(lines)
        ui.rect(px, 250, pw, ph, (0, 0, 0, 0.62))
        for i, (ln, col) in enumerate(lines):
            if ln:
                ui.text(ln, px + 20, 266 + i * 22, 2, col, upper=False)

    def _draw_calibration(self, ui, x, y):
        m = self.mic
        ui.text("MICROPHONE CALIBRATION", x, y + 10, 3, WHITE)
        if m is None:
            return
        if m.calib is not None:
            phase, left, _ = m.calib
            msg = "STAY QUIET..." if phase == "quiet" else "NOW SAY SOMETHING LOUDLY!"
            ui.text(f"{msg}  {left:.0f}", x, y + 60, 2, AMBER)
        else:
            ui.text("DONE - THE NOISE BAR NOW KNOWS YOUR ROOM.", x, y + 60, 2, (0.6, 0.85, 0.6, 1.0))
        bw = 420.0
        ui.rect(x, y + 100, bw, 12, (0, 0, 0, 0.7))
        ui.rect(x, y + 100, bw * min(1.0, m.smoothed), 12, (0.9, 0.6, 0.3, 0.95))
        for i, line in enumerate(MIC_PRIVACY[1:3]):
            ui.text(line, x, y + 140 + i * 22, 2, DIM, upper=False)

    def _draw_card(self, ui):
        S = story_module(self.card[0])
        number = next((e["number"] for e in EPISODES if e["id"] == self.card[0]), 1)
        w, h, cx = ui.width, ui.height, ui.width / 2
        shown = self.card[2]
        ui.rect(0, 0, w, h, (0, 0, 0, 1.0))
        a1 = max(0.0, min(1.0, shown / 1.0, (9.0 - shown) / 0.8))
        ui.text("CONTENT WARNING", cx, h * 0.22, 2, (0.75, 0.2, 0.15, a1), "center")
        for i, line in enumerate(S.WARNING):
            ui.text(line, cx, h * 0.22 + 36 + i * 24, 2, (0.7, 0.7, 0.68, a1), "center", upper=False)
        a2 = max(0.0, min(1.0, (shown - 2.5) / 1.2, (9.0 - shown) / 0.8))
        for i, line in enumerate(S.CARD):
            ui.text(line, cx, h * 0.52 + i * 30, 3 if i == 0 else 2, (0.9, 0.88, 0.82, a2), "center", upper=False)
        a3 = max(0.0, min(1.0, (shown - 4.5) / 1.2, (9.0 - shown) / 0.8))
        ui.text(f"EPISODE {number}", cx, h * 0.70, 2, (0.6, 0.6, 0.58, a3), "center")
        ui.text(S.TITLE, cx, h * 0.70 + 28, 5, (0.85, 0.1, 0.07, a3), "center")
        if shown > 1.0:
            ui.text("ENTER  SKIP", w - 30, h - 40, 2, (0.5, 0.5, 0.5, 0.8), "right")
