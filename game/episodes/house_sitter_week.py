"""Episode 1 - THE HOUSE-SITTER: the seven-night week. Mixed into HouseSitter (house_sitter.py).

Nights 1-2 and the finale (night 7) live in house_sitter.py; this file adds nights 3-6 and the systems
that run on every night:

    Biscuit the cat (game/pet.py)            wrong details (game/wrong_details.py)
    the man in the woods (game/stalker.py)   cameras + the phone's camera feed (game/cameras.py)
    listening, hold V (game/listening.py)    the noise bar while hiding (game/noise_bar.py, game/mic.py)
    talks with choices (the neighbour, the sheriff, the twist call, the deputy)
    the run's state (saved each night) and the stats screen, the storm, atmosphere, captions.
"""
import math
import random
from types import SimpleNamespace

import glfw
import numpy as np

from .. import atmosphere, characters, gas_station, saves, homekit
from .. import config as C
from ..cameras import Cameras
from ..listening import Listener, direction_word, distance_word
from ..mathutil import rot_y, scale_matrix, translate
from ..noise_bar import NoiseBar, look_noise
from ..pet import Cat
from ..stalker import Stalker
from ..wrong_details import Details
from ..world import YARD_ID
from . import house_sitter_nights as N
from . import house_sitter_story as S

FINALE = N.FINALE
EPISODE_ID = "house_sitter"
WALL_SPOT = (10.0, 4.95, 2)            # the boarded-up end of the attic (x, z, level)
STORAGE_SPOT = (10.0, 13.6, 1)          # something in the storage room (night 4's listening task)
LEAK = (11.6, 9.6, 1)
TABS = ("MESSAGES", "CAMERAS", "NOTES")
CLUES = ("guestbook", "neighbor", "wall")
WHITE = (0.93, 0.92, 0.88, 1.0)
DIM = (0.62, 0.62, 0.6, 0.9)
AMBER = (1.0, 0.78, 0.4, 1.0)
GRADE = {1: ((1.0, 0.98, 0.94), 1.0), 2: ((1.0, 0.97, 0.92), 1.0), 3: ((0.95, 0.97, 1.0), 1.02),
         4: ((0.84, 0.92, 1.06), 1.06), 5: ((0.94, 1.0, 0.95), 1.03), 6: ((1.02, 0.93, 0.9), 1.06),
         7: ((0.86, 0.9, 1.02), 1.1)}
CUE_SOUND = {"steps": "far_steps", "creak": "creak", "breath": "vent_breath", "scrape": "scratch",
             "air": "vent_breath", "taps": "scratch", "purr": "purr", "drip": "creak", "house": "creak"}


def _box(c, size, tint, material="wood", emissive=False):
    return {"model": (translate(*c) @ scale_matrix(*size)).astype(np.float32), "scale": tuple(size),
            "material": material, "tint": tint, "emissive": emissive, "dynamic": True}


class Week:
    """Everything the seven-night version adds. HouseSitter calls the _week_* methods."""

    # ================================================================== setup
    def _week_init(self):
        g = self.g
        self.cat = Cat(self.w, g.nav, home=N.CAT_HOME)
        self.sight = Stalker(self.w, N.SIGHTINGS, per_night=N.STALKER_PER_NIGHT)    # the one real man
        self.sight.body = characters.person("pryce", 1.86, "watcher")
        self.avatar = None                # you, as the cameras see you (made on first use)
        self.replay_body = None           # him, in the night-5 recording
        self.stalker_debug = False        # F4
        self.motion_seen = {}             # camera -> seconds something has been in its view
        self.details = Details(self.w, N.DETAILS)
        self.cams = Cameras(self.w, N.MOUNTS, N.CLIPS)
        self.listener = Listener()
        self.noise = NoiseBar(self._difficulty())
        self.mic = None
        self.mist = atmosphere.mist_patches(n=16)
        self._shafts = None
        self.neighbor = characters.Character("civilian", height=1.64) if characters.available() else None
        self.rng = random.Random(7)
        self._live_run = False
        self.new_run()
        self._week_reset()

    def _difficulty(self):
        d = self.g.settings.get("ep1_difficulty", "normal")
        return d if d in C.EP1_DIFFICULTY else "normal"

    def new_run(self):
        """A fresh week (night 1 from the menu)."""
        self.run = {"choices": {}, "clues": [], "hide_time": 0.0, "warnings": 0, "collect": [], "nights": 0,
                    "pet": "safe"}
        self.sight.load(None)
        self.details.noticed = set()
        self.cams.reset()

    def run_state(self, night):
        return {"version": saves.SAVE_VERSION, "night": int(night), "run": self.run,
                "sightings": sorted(self.sight.found), "stalker": self.sight.save_state(),
                "details": sorted(self.details.noticed), "cameras": self.cams.state()}

    def load_run(self, data):
        """Restore a saved week. Old (version 1) or missing saves start a clean week."""
        self.new_run()
        if not isinstance(data, dict) or int(data.get("version", 1) or 1) < 2:
            return False
        run = data.get("run")
        if isinstance(run, dict):
            for k in self.run:
                if k in run and isinstance(run[k], type(self.run[k])):
                    self.run[k] = run[k]
        legacy = data.get("sightings", [])                 # (saves from before the stalker: a plain list)
        self.sight.load(data.get("stalker"), legacy_found=legacy if isinstance(legacy, list) else [])
        dets = {d["id"] for d in N.DETAILS}
        self.details.noticed = {d for d in data.get("details", []) if d in dets}
        self.cams.load(data.get("cameras"))
        return True

    def _week_reset(self):
        """Per-night state (called from reset_state)."""
        self.talk = None                  # dict(lines, i, typed, key) while someone is talking
        self.tab = 0                      # the phone's tab
        self.feed_t = 0.0
        self.feed_tex = None
        self.feed_watch = 0.0
        self._feed_pass = False
        self._drawn = set()               # buckets the last real frame drew
        self._doors_saved = None
        self._motion_tick = 0.0
        self._avatar_prev = None
        self._avatar_speed = 0.0
        self.storm = False
        self.thunder_t = 9.0
        self.lightning = 0.0
        self.shutters = set()
        self.cook = None                  # [stage, seconds]
        self.bucket_down = False
        self.ringing = False
        self.deputy_t = None              # seconds the deputy's car is in the driveway
        self.deputy_here = False
        self.knock_t = 0.0
        self.pruitt_dark = False
        self.tree_down = False
        self.footprints = False
        self.bang_t = 6.0
        self.house_t = 18.0               # random house sounds (the noise bar's creaks)
        self.captions = []                # [text, seconds left]
        self.listening = False
        self.listen_result = None
        self.near_noise = 0.0
        self.motion_t = 0.0
        self.pruitt_t = 0.0               # Mrs. Pruitt stands in her doorway while > 0
        self._look_prev = None
        self.exit_hold = 0.0

    def _week_begin(self, night):
        """Set up a night (called at the end of HouseSitter.begin)."""
        g = self.g
        if night == 1:
            self.new_run()
        elif not self._live_run:
            self.load_run(saves.load_state(EPISODE_ID))
        self._live_run = True
        self.run["nights"] = max(self.run["nights"], night - 1)
        self.details.set_night(night)
        self.sight.reset_night(night)
        self.motion_seen = {}
        self.listener.reset()
        self.noise.set_difficulty(self._difficulty())
        self.noise.reset()
        s = g.settings
        if s.get("mic") and (self.mic is None or not self.mic.running):
            if self.start_mic():                            # no library / no microphone: in-game noise only
                s["mic"] = False
        if self.mic is not None:
            self.mic.sensitivity = float(s.get("mic_sensitivity", 1.0))
            self.mic.floor, self.mic.loud = float(s.get("mic_floor", 0.004)), float(s.get("mic_loud", 0.08))
        self.cams.online = True
        self.cams.clip = None
        diff = C.EP1_DIFFICULTY[self._difficulty()]
        self.cat.reset()
        self.cat.calm = diff["pet_calm"]
        self.cat.visible = True
        if night == 1:
            self.cat.place(3.2, 5.0, 0)
        for cid in S.COLLECTIBLES:
            it = self.w.item(cid)
            it.hidden = cid in self.run["collect"]
        self.w.item("guestbook").hidden = False
        self.storm = night == 4
        self.tree_down = night >= FINALE
        self.pruitt_dark = night >= FINALE
        self.lit_rooms |= self.details.lights_on()
        if night == FINALE:
            self.w.item("padlock").hidden = False
            self.cat.place(2.6, 6.4, 1)
            self.cams.online = False                        # the power is out
        self._apply_lights()
        saves.save_state(EPISODE_ID, self.run_state(night))

    def _week_night(self, night):
        """Nights 3-6 (HouseSitter.begin handles 1, 2 and the finale)."""
        g, p = self.g, self.g.player
        g.inventory.add("front_key")
        self._place(p, 2.6, 5.2, 1, 0.0)                    # waking up in the guest room
        self._say(f"start{night}")
        if night == 3:
            self._show("dish", "toolbox")
            self._text_later("n3_diane", 4.0)
            self._text_later("n3_diane2", 70.0)
            self.cat.place(3.0, 6.6, 1)
        elif night == 4:
            self._show("bucket", "fuse")
            self._text_later("n4_diane", 6.0)
            self.cat.place(3.6, 6.0, 0)
        elif night == 5:
            self._show("campack")
            self._text_later("n5_diane", 50.0)
            self.cat.place(2.0, 12.0, 0)
        elif night == 6:
            self.cat.place(3.0, 6.6, 1)
            if not self.cams.unlocked:                      # (a save from before the cameras: make one)
                self._night5_recording()

    # ================================================================== the end of a night
    def _week_sleep(self, night):
        """Called when you go to bed (before the next night begins)."""
        self.run["nights"] = max(self.run["nights"], night)
        if night == 5:
            self._night5_recording()

    def _night5_recording(self):
        """While you slept: he walked through the house at 3:12 (one route, logged at 10 Hz). Every
        camera that really saw him has a clip cut from that log; one camera ends up facing the wall."""
        c = self.cams
        if not c.placed:
            c.carrying = max(c.carrying, 1)
            c.mount("upstairs")
        placed = c.placed_ids()
        c.record()
        c._clips = None
        saw = sorted((m for m in placed if f"n5:{m}" in c.clips), key=lambda m: c.clips[f"n5:{m}"]["start"])
        if not saw:                                         # no camera saw him: the upstairs one did after all
            if c.carrying <= 0 and "upstairs" not in c.placed:
                c.unmount(placed[-1])
            c.mount("upstairs")
            placed = c.placed_ids()
            saw = ["upstairs"]
        for m in saw:
            if f"n5:{m}" not in c.unlocked:
                c.unlocked.append(f"n5:{m}")
        best = next((m for m in ("upstairs", "hall", "guest", "foyer", "kitchen", "living") if m in saw), saw[0])
        other = [m for m in placed if m != best] or placed
        c.tamper(other[-1])

    # ================================================================== prompts and use
    def _week_prompt(self, hit):
        """The new nights' prompts (None = not ours)."""
        kind, obj, _ = hit
        n, inv = self.night, self.g.inventory
        if kind == "door":
            if obj.id == "boards":
                if self._clues_done():
                    return "E  PULL THE BOARDS" if obj.locked else None
                return "BOARDED-UP WALL"
            if obj.id == "up_storage" and "padlock" in inv and n == FINALE:
                if obj.target > 0 or obj.angle > 0.05:
                    return "CLOSE THE DOOR FIRST - THEN THE PADLOCK"
                return "E  PADLOCK THE STORAGE ROOM DOOR"
            if obj.id == "front" and self.deputy_here and self._active("deputy"):
                return "E  OPEN THE DOOR FOR THE DEPUTY"
            return None
        if kind == "item" and obj.kind == "carry" and obj.id == "campack":
            return "E  TAKE THE CAMERA 3-PACK" if self._active("buy") else "CAMERA 3-PACK"
        if kind != "spot":
            return None
        i = obj.id
        if i.startswith("mount:"):
            mid = i.split(":", 1)[1]
            c = self.cams
            if mid in c.placed:
                if c.placed[mid]["tampered"]:
                    return "E  TURN THE CAMERA BACK"
                return "E  TAKE THE CAMERA DOWN" if n == 5 and not self._done_all_mounts() else "CAMERA"
            if c.carrying > 0:
                return f"E  PUT A CAMERA HERE  ({c.carrying} LEFT)"
            return None
        if i.startswith("shutter:"):
            if not self.storm:
                return None
            return "SHUTTER CLOSED" if i in self.shutters else "E  CLOSE THE SHUTTER"
        if i == "bowls":
            return "E  FEED BISCUIT" if self._active("feed") else "BISCUIT'S BOWLS"
        if i == "pruitt_door":
            if self._active("dish"):
                return "E  KNOCK" if "dish" in inv else "THE PRUITTS' DOOR - BRING THE DISH"
            return "THE PRUITTS' DOOR" if not self.pruitt_dark else "THE PRUITTS' DOOR - DARK"
        if i == "shed_latch":
            if self._active("shed"):
                return "E  FIX THE LATCH" if "toolbox" in inv else "THE LATCH IS BROKEN - NEED TOOLS"
            return None
        if i == "leak" and self._active("leak"):
            return "E  PUT THE BUCKET DOWN" if "bucket" in inv else "DRIP... NEED A BUCKET"
        if i == "stove":
            if self._active("cook"):
                if self.cook is None:
                    return "E  PUT THE SOUP ON"
                if self.cook[0] == "stir":
                    return "E  STIR THE SOUP"
                return "..."
            return "STOVE"
        if i == "breaker" and n == 4 and not self.power:
            return "E  REPLACE THE FUSE" if "fuse" in inv else "THE FUSE IS BLOWN"
        if i == "phone" and n == 6:
            if self.ringing:
                return "E  ANSWER THE PHONE"
            if self._active("sheriff"):
                return "E  CALL THE SHERIFF"
            if self._active("diane"):
                return "E  CALL DIANE"
            return "HOUSE PHONE"
        if i == "guest_bed":
            if n == 4 and self._active("cat") and "fired:cat_gone" in self.flags:
                return "E  LOOK UNDER THE BED"
            if self._active("bed") or self._active("wait"):
                return "E  GO TO SLEEP" if n != 6 else "E  LIE DOWN AND WAIT"
            if 3 <= n < FINALE:
                return "NOT YET"
        if i == "counter" and n == 5:
            if self._active("buy"):
                return "E  PAY FOR THE CAMERAS" if "campack" in inv else "THE CAMERAS ARE BY THE REGISTER"
            return "COUNTER"
        return None

    def _week_interact(self, hit):
        """True = handled."""
        kind, obj, _ = hit
        g, n, inv = self.g, self.night, self.g.inventory
        if kind == "door":
            if obj.id == "boards":
                if self._clues_done() and obj.locked:
                    obj.locked = False
                    obj.target = 1.25
                    g.audio.play("door_slam", 0.6)
                    self._say("boards_pull")
                elif "boards_seen" not in self.flags:
                    self.flags.add("boards_seen")
                    self._say("boards_seen")
                return True
            if obj.id == "up_storage" and "padlock" in inv and n == FINALE:
                if obj.target > 0 or obj.angle > 0.05:
                    g.say("CLOSE THE DOOR FIRST", 1.5)
                    return True
                k = g.killer
                if k.active and k.level >= 1 and k.room in ("storage", "attic", "crawl"):
                    obj.locked = True
                    g.audio.play("latch", 1.0)
                    self._say("confront_lock")
                    self.finish("confront")
                else:
                    self._say("padlock_no")
                return True
            if obj.id == "front" and self.deputy_here and self._active("deputy"):
                obj.locked = False
                obj.target = 1.2
                self._start_talk("deputy")
                return True
            return False
        if kind == "item" and obj.id == "campack" and not self._active("buy"):
            g.say("LATER", 1.0)
            return True
        if kind != "spot":
            return False
        i = obj.id
        if i.startswith("mount:"):
            mid = i.split(":", 1)[1]
            c = self.cams
            if mid in c.placed and c.placed[mid]["tampered"]:
                c.fix(mid)
                g.audio.play("camera_beep", 0.6)
                self.complete("fixcam")
                self._say("cam_fixed")
            elif mid in c.placed and n == 5 and not self._done_all_mounts():
                c.unmount(mid)
                g.audio.play("switch", 0.5)
            elif c.can_mount(mid):
                c.mount(mid)
                g.audio.play("camera_beep", 0.7)
                if len(c.placed) >= 3 or (c.carrying == 0 and c.placed):
                    self.complete("mount")
                    self._say("mount_done")
                else:
                    self._say("mount_one")
            return True
        if i.startswith("shutter:") and self.storm and i not in self.shutters:
            self.shutters.add(i)
            g.audio.play("latch", 0.8)
            if len(self.shutters) >= len(N.SHUTTERS):
                self.complete("shutters")
                self._say("shutters_done")
                self.timers["leak"] = 12.0
            else:
                g.say(f"SHUTTERS  {len(self.shutters)}/{len(N.SHUTTERS)}", 1.6)
            return True
        if i == "bowls" and self._active("feed"):
            self.complete("feed")
            g.audio.play("pour", 0.6)
            self.cat.feed(N.BOWLS)
            self._say("feed")
            return True
        if i == "pruitt_door" and self._active("dish") and "dish" in inv:
            g.audio.play("knock", 0.9)
            self.pruitt_t = 999.0
            self._start_talk("pruitt")
            return True
        if i == "shed_latch" and self._active("shed"):
            if "toolbox" in inv:
                inv.discard("toolbox")
                self.complete("shed")
                g.audio.play("latch", 0.9)
                self._say("shed_fixed")
            else:
                self._say("shed_need")
            return True
        if i == "leak" and self._active("leak") and "bucket" in inv:
            inv.discard("bucket")
            self.bucket_down = True
            self.complete("leak")
            g.audio.play("thump", 0.3)
            self._say("bucket")
            return True
        if i == "stove" and self._active("cook"):
            if self.cook is None:
                self.cook = ["heat", 8.0]
                g.audio.play("switch", 0.6)
                self._say("cook_start")
            elif self.cook[0] == "stir":
                self.cook = ["done", 0.0]
                g.audio.play("pour", 0.4)
                self._say("cook_done")
                self.carry_meal("SOUP")
            return True
        if i == "breaker" and n == 4 and not self.power:
            if "fuse" in inv:
                inv.discard("fuse")
                self.power = True
                self.lit_rooms |= {"basement", "kitchen", "mainhall"}
                self._apply_lights()
                g.audio.play("breaker", 1.0)
                self.complete("power")
                self._say("fuse_fixed")
                self.timers["cat_gone"] = 22.0              # a calm moment first
                self.footprints = True
            else:
                self._say("fuse_need")
            return True
        if i == "phone" and n == 6:
            if self.ringing:
                self.ringing = False
                self._start_talk("twist")
            elif self._active("sheriff"):
                self._start_talk("sheriff")
            elif self._active("diane"):
                self._start_talk("diane_call")
            else:
                g.say("HOUSE PHONE", 1.0)
            return True
        if i == "guest_bed":
            if n == 4 and self._active("cat"):
                self._found_cat()
                return True
            if n == 6 and self._active("wait") and "unknown6" in self.timers:
                for key, left in (("pruitt_dark", 1.0), ("tree", 6.0), ("unknown6", 11.0)):
                    if key in self.timers:                  # you went straight up: the night catches up
                        self.timers[key] = min(self.timers[key], left)
                self.g.say("I CAN'T SLEEP. NOT YET.", 1.6)
                return True
            if self._active("bed") or self._active("wait"):
                self.complete("bed")
                self.complete("wait")
                self._say({1: "bed1", 2: "bed2", 3: "bed3", 4: "bed4", 5: "bed5", 6: "wait6"}.get(n, "bed1"))
                self._week_sleep(n)
                self.sleep_t = 0.0
                g.audio.play("door_close", 0.3)
                return True
            if 3 <= n < FINALE:
                self.g.say("NOT YET - THERE ARE THINGS TO DO", 1.6)
                return True
        if i == "counter" and n == 5:
            if self._active("buy") and "campack" in inv:
                inv.discard("campack")
                self.cams.carrying = 3
                self.cams.bought = True
                g.audio.play("scanner_beep", 0.6)
                g.audio.play("register", 0.8)
                self.complete("buy")
                self.subs = []
                self._say("clerk5")
            else:
                g.say(self._week_prompt(hit) or "COUNTER", 1.5)
            return True
        return False

    def _week_take(self, it):
        """Items of the new nights. True = handled."""
        g = self.g
        if it.id in S.COLLECTIBLES:
            if it.id not in self.run["collect"]:
                self.run["collect"].append(it.id)
                g.audio.play("notice_tick", 0.4)
            return False                                    # (Game opens the note as usual)
        if it.id == "guestbook":
            self._clue("guestbook")
            return False
        if it.id == "campack":
            if not self._active("buy"):
                g.say("LATER", 1.0)
                return True
            it.taken = True
            g.inventory.add("campack")
            g.item_names["campack"] = it.name
            g.audio.play("item_pickup", 0.5)
            self._say("buy_pack")
            return True
        if it.id == "padlock":
            it.taken = True
            g.inventory.add("padlock")
            g.item_names["padlock"] = it.name
            g.audio.play("item_pickup", 0.5)
            self._say("padlock_take")
            return True
        if it.id == "dish":
            self._say("dish_take")
        return None

    def _found_cat(self):
        self.complete("cat")
        self.cat.place(1.6, 5.2, 1, "idle")
        self.g.audio.play("purr", 0.5)
        self._say("cat_found")
        # (the steps above lead to it too, sooner: this makes sure you are always told what to do next)
        self.timers["listen_hint"] = 6.0 if "steps_thunder" in self.flags else 16.0

    def _done_all_mounts(self):
        return "mount" in self.done

    def _clue(self, name):
        if name not in self.run["clues"]:
            self.run["clues"].append(name)

    def _clues_done(self):
        return all(c in self.run["clues"] for c in CLUES)

    # ================================================================== talks
    def _start_talk(self, key):
        self.talk = {"key": key, "lines": list(S.TALKS[key]), "i": 0, "typed": 0.0}
        self.phone_open = False
        self.g.mouse_prev = None

    def _update_talk(self, dt):
        g, t = self.g, self.talk
        entry = t["lines"][t["i"]]
        inp = g.input.just
        if entry[0] == "choice":
            for k in range(len(entry[1])):
                if inp.get(f"reply{k + 1}"):
                    self._choose(t["key"], entry[1][k][1])
                    self._next_line()
                    return
            return
        t["typed"] += dt * 45.0
        if inp.get("advance") or inp.get("use"):
            if t["typed"] < len(entry[1]):
                t["typed"] = len(entry[1]) + 1
            else:
                self._next_line()

    def _choose(self, key, value):
        self.run["choices"][key] = value
        if key == "pruitt":                                 # her answer depends on what you said
            t = self.talk
            t["lines"][t["i"] + 1:t["i"] + 1] = list(S.TALKS["pruitt_" + value])

    def _next_line(self):
        t = self.talk
        t["i"] += 1
        t["typed"] = 0.0
        if t["i"] < len(t["lines"]):
            return
        self.talk = None
        self._talk_done(t["key"])

    def _talk_done(self, key):
        g = self.g
        if key == "pruitt":
            g.inventory.discard("dish")
            self.complete("dish")
            self._clue("neighbor")
            self.pruitt_t = 4.0                              # she waves you off and shuts the door
            self.flags.add("pruitt_done")
        elif key == "sheriff":
            self.complete("sheriff")
            self._say("sheriff_done")
        elif key == "diane_call":
            self.complete("diane")
            self._text_later("n6_diane", 2.5)               # ...while "boarding a flight"
            self.timers["diane_fast"] = 9.0
            self.timers["ring"] = 28.0
        elif key == "twist":
            self.complete("answer")
            self.run["choices"]["twist"] = "heard"
            self._say("twist_after")
            self.timers["deputy_arrive"] = 22.0
        elif key == "deputy":
            self.complete("deputy")
            self.deputy_t = 6.0                              # he drives off
            self.timers["pruitt_dark"] = 20.0
            self.timers["tree"] = 40.0
            self.timers["unknown6"] = 60.0
            self._say("deputy_gone")

    def _week_fire(self, key):
        """Timers of the new nights. True = handled."""
        g = self.g
        self.flags.add("fired:" + key)
        if key == "leak":
            self._say("leak")
        elif key == "power_cut":
            self.power = False
            self._apply_lights()
            self._thunder(close=True)
            g.audio.play("power_down", 0.8)
            self._say("power_cut")
            self.cat.scared = 2.0
        elif key == "cat_gone":
            self._say("cat_gone")
            hx, hz, hl = self.cat.hide_spot
            self.cat.place(hx, hz, hl, "hide")
            self.cat.timer = 1e9
        elif key == "listen_hint":
            self._say("listen_hint")
        elif key == "diane_fast":
            self._say("diane_fast")
        elif key == "ring":
            self.ringing = True
            self.done.add("ring")
            self._say("ring")
        elif key == "deputy_arrive":
            self.deputy_here = True
            self.deputy_t = 999.0
            self.knock_t = 7.0
            g.audio.play("knock", 1.0)
            g.say("SOMEONE IS KNOCKING AT THE FRONT DOOR", 2.5)
            self._say("deputy_knock")
        elif key == "pruitt_dark":
            self.pruitt_dark = True
            g.audio.play("power_down", 0.3)
            self._say("lights_out_pruitt")
            if self.run["choices"].get("pruitt") == "tell":
                self._text_later("n6_pruitt_help", 3.0)
        elif key == "tree":
            self.tree_down = True
            g.audio.play("thunder", 0.9)
            g.audio.play("thump", 0.8)
            self._say("tree_down")
        elif key == "unknown6":
            self._text("n6_unknown")
        elif key == "pruitt_police":
            self._text("n7_pruitt")
            if self.police_t is None:
                self.police_t = C.EP1_PRUITT_POLICE
        elif key == "steps_echo":
            self._play("far_steps", 0.8)
            self._say("steps_thunder")
            if "listen" not in self.done:
                self.timers["listen_hint"] = 5.0
        elif key == "cam_turned":
            self._say("cam_turned")
        elif key == "secret":
            if self.ending is None and self.g.state == "playing":
                self.finish("secret")
        else:
            return False
        return True

    # ================================================================== per frame
    def _week_update(self, dt):
        g, p = self.g, self.g.player
        n = self.night
        room = g.current_room
        eye = p.eye_position(g.time)
        px, pz = float(p.position[0]), float(p.position[2])
        for c in self.captions:
            c[1] -= dt
        self.captions = [c for c in self.captions if c[1] > 0]
        self.pruitt_t = max(0.0, self.pruitt_t - dt)

        # the cat
        k = g.killer
        for ev in self.cat.update(dt, (px, pz, p.level), (k.x, k.z, k.level, k.active),
                                  scare=1.5 if self.lightning > 0.95 else 0.0):
            d = self.cat.distance(px, pz, p.level)
            vol = max(0.0, 0.8 - d / 14.0)
            if vol > 0.03:
                self._play({"meow": "meow", "purr": "purr", "hiss": "hiss", "growl": "hiss"}[ev[0]], vol)
        if n >= 3 and not k.active and room in ("uphall", "storage") and self.cat.room in ("uphall", "storage") \
                and "cat_stare" not in self.flags and self.cat.state in ("idle", "follow"):
            self.flags.add("cat_stare")
            self.cat.stare((10.0, 7.5, 10.0), 7.0)
            self._say("cat_stares")
        if n == 4 and self._active("cat") and "fired:cat_gone" in self.flags and self.cat.room == "guest" and p.level == 1 and \
                self.cat.distance(px, pz, p.level) < 1.8:
            self._found_cat()

        # wrong details: look at one for a moment and you notice it
        if self.details.update(dt, eye, p.front, p.level, room):
            g.audio.play("notice_tick", 0.25)

        # the man in the woods (one real figure; see game/stalker.py)
        if g.input.just.get("stalker_debug"):
            self.stalker_debug = not self.stalker_debug
        if self.sight.update(dt, self._stalker_ctx(eye)) == "seen":
            g.audio.play("notice_tick", 0.12)
        self.sight.animate(dt)
        self._animate_avatar(dt)

        # listening (hold V)
        self._update_listening(dt, eye, room)

        # the camera feed: watching it counts for the tasks (and one sighting)
        self.cams.update(dt)
        if self.phone_open and self.tab == 1 and self.cams.placed and self.cams.online:
            self.feed_watch += dt
            if self.feed_watch > 2.0 and self._active("watch"):
                self.complete("watch")
                self._say("watch_done")
            if self.cams.clip is not None and self.cams.clip[1] > 6.0 and self._active("clip"):
                self.complete("clip")
                self._say("clip_seen")
                if any(v["tampered"] for v in self.cams.placed.values()):
                    self.timers["cam_turned"] = 4.0
        else:
            self.feed_watch = 0.0
        if n == FINALE:
            self.cams.online = self.power
        if n >= 5:
            self._motion_alerts(dt, room)
        if n == FINALE:
            if self.power and "pruitt_help" not in self.flags and self.run["choices"].get("pruitt") == "tell":
                self.flags.add("pruitt_help")
                self.timers["pruitt_police"] = 20.0
            if "text:n7_diane" in self.flags and "not_diane" not in self.flags and not self.subs:
                self.flags.add("not_diane")
                self._say("not_diane")
            if room == "crawl" and "crawl" not in self.flags:
                self.flags.add("crawl")
                self._say("crawl")
                self.timers["secret"] = 25.0
            if "crawl" in self.flags and self.w.item("c_signed").read and g.reading is None \
                    and self.ending is None:
                self.finish("secret")
                return

        # night 3: the shed door bangs until you fix it; coming back from the Pruitts'
        if n == 3:
            if not ("shed" in self.done):
                self.bang_t -= dt
                if self.bang_t <= 0.0:
                    self.bang_t = self.rng.uniform(5.0, 11.0)
                    d = math.hypot(px - 22.0, pz - 5.0) + 4.0 * abs(p.level)
                    self._play("door_slam", max(0.05, 0.6 - d / 40.0))
                    if "shed_bang" not in self.flags and d < 30.0:
                        self.flags.add("shed_bang")
                        self._say("shed_bang")
            if "pruitt_done" in self.flags and "back_from_pruitts" not in self.flags and pz < 40.0 \
                    and p.level == 0:
                self.flags.add("back_from_pruitts")
                self._say("back_from_pruitts")

        # night 4: the storm, the soup
        if self.storm:
            self.thunder_t -= dt
            if self.thunder_t <= 0.0:
                self.thunder_t = self.rng.uniform(11.0, 24.0)
                self._thunder()
            if self.cook is not None and self.cook[0] == "heat":
                self.cook[1] -= dt
                if self.cook[1] <= 0.0:
                    self.cook = ["stir", 0.0]
                    self._say("cook_stir")
            if self.footprints and room == "mainhall" and "footprints" not in self.flags:
                self.flags.add("footprints")
                self._say("footprints")
        self.lightning = max(0.0, self.lightning - dt * 2.2)
        if self.deputy_t is not None and self.deputy_t < 900.0:
            self.deputy_t -= dt
            if self.deputy_t <= 0.0:
                self.deputy_t = None
                self.deputy_here = False

        if self.deputy_here and self._active("deputy") and self.talk is None:
            self.knock_t -= dt                              # he keeps knocking until you open
            if self.knock_t <= 0.0:
                self.knock_t = 8.0
                g.audio.play("knock", 0.8)
        # random house sounds: creaks you might mistake for him (and the noise bar's spikes)
        self.house_t -= dt
        if self.house_t <= 0.0:
            self.house_t = self.rng.uniform(16.0, 34.0)
            if room and room != YARD_ID:
                self._play("creak", 0.25)
                if g.hiding is not None:
                    self.noise.impulse(0.12)

        # the small noise bar when he is near (and you are not hiding)
        if g.hiding is None and k.active and k.distance_to(px, pz, p.level) < C.NEAR_BAR_RANGE:
            lvl = 0.8 if p.sprinting else (0.35 if p.moving and not p.crouching else (0.1 if p.moving else 0.0))
            self.near_noise += (lvl - self.near_noise) * min(1.0, dt * 6.0)
        else:
            self.near_noise = max(0.0, self.near_noise - dt)
        if g.hiding is not None:
            self.run["hide_time"] += dt

    def _thunder(self, close=False):
        self.lightning = 1.0
        self.g.audio.play("thunder", 0.9 if close else self.rng.uniform(0.4, 0.8))
        self._caption("thunder")
        if self.night == 4 and self.power and "cat" in self.done and "steps_thunder" not in self.flags:
            self.flags.add("steps_thunder")
            self.timers["steps_echo"] = 1.2

    # ------------------------------------------------------------------ listening
    def _sources(self):
        g, k, n = self.g, self.g.killer, self.night
        out = []

        def src(kind, x, z, level, loud, label):
            out.append(SimpleNamespace(kind=kind, x=x, y=0.0, z=z, level=level, loud=loud, label=label))

        if k.active:
            src("steps" if k.moving else "breath", k.x, k.z, k.level, 0.95 if k.moving else 0.55,
                "footsteps" if k.moving else "breathing")
        elif n == FINALE or n >= 5:
            src("breath", k.x, k.z, k.level, 0.5, "someone breathing")
        if n == 4 and "listen" not in self.done:
            src("scrape", *STORAGE_SPOT[:2], STORAGE_SPOT[2], 0.8, "something heavy, dragged")
        if n in (3, 6):
            src("creak", 10.0, 9.0, 2, 0.55, "a creak in the attic")
        src("air", WALL_SPOT[0], WALL_SPOT[1] - 0.5, WALL_SPOT[2], 0.22, "air moving behind the boards")
        if self.cat.visible and self.cat.speed < 0.05:
            src("purr", self.cat.x, self.cat.z, self.cat.level, 0.18, "the cat, purring")
        if n == 4 and "leak" in self.done and not self.bucket_down or (n == 4 and "shutters" in self.done
                                                                        and not self.bucket_down):
            src("drip", LEAK[0], LEAK[1], LEAK[2], 0.4, "dripping")
        return out

    def _update_listening(self, dt, eye, room):
        g, p = self.g, self.g.player
        holding = (g.input.down(glfw.KEY_V) and g.hiding is None and not self.phone_open
                   and self.talk is None and self.drive is None and g.reading is None)
        self.listening = holding
        fx, fz = float(p.front[0]), float(p.front[2])
        px, pz = float(p.position[0]), float(p.position[2])
        near_wall = self.w.blocked(px + fx * 0.75, pz + fz * 0.75, 0.15, p.level) or \
            any(d.blocking and math.hypot(d.x - px, d.z - pz) < 1.3 for d in self.w.doors_by_level[p.level])
        res = self.listener.update(dt, holding, px, float(eye[1]), pz, fx, fz, p.level, near_wall,
                                   self._sources())
        self.listen_result = res
        if res is None:
            return
        if res["kind"] and self.listener.want_cue(dt):
            self.g.audio.play(CUE_SOUND.get(res["kind"], "creak"), 0.15 + 0.45 * res["close"])
        src = res["src"]
        if src is not None and src.kind == "air" and room == "attic" and res["close"] > 0.2:
            if "wall" not in self.run["clues"]:
                self._clue("wall")
                self._say("wall_heard")
        if src is not None and src.kind == "scrape" and self._active("listen") and res["close"] > 0.4:
            self.complete("listen")
            self._say("listen_storm")

    # ------------------------------------------------------------------ hiding: the noise bar
    def hidden_frame(self, dt, look_deg_s, holding, gasp=False):
        """Game calls this every frame you hide. Feeds the noise bar; "heard" sends him to look."""
        g, p = self.g, self.g.player
        if gasp:
            self.noise.impulse(0.9)
        steady = {"look": look_noise(look_deg_s)}
        if not holding:
            steady["breath"] = 0.12 + 0.5 * max(0.0, 0.6 - p.stamina)      # panting after a run
        if self.cat.visible and self.cat.distance(float(p.position[0]), float(p.position[2]), p.level) < 2.5 \
                and self.cat.speed > 0.05:
            steady["cat"] = 0.35
        if self.mic is not None and self.mic.running:
            steady["mic"] = self.mic.level(dt)
        if self.noise.update(dt, steady) == "heard":
            self.run["warnings"] += 1
            self._say("noise_heard")
            k = g.killer
            if k.active and k.state not in ("chase", "attack", "check_hide", "stunned") and g.hiding is not None:
                k._begin_check(g.hiding)

    def quiet_exit(self):
        """Hold E in a hiding place: leave without a sound."""
        return True

    def start_mic(self):
        """Switch the microphone on (menu setting). Returns an error text or None."""
        from ..mic import Mic
        s = self.g.settings
        if self.mic is None:
            self.mic = Mic(s.get("mic_sensitivity", 1.0), s.get("mic_floor", 0.004), s.get("mic_loud", 0.08))
        if not self.mic.running and not self.mic.start():
            return self.mic.error
        return None

    # ------------------------------------------------------------------ sounds and captions
    def _play(self, name, vol):
        self.g.audio.play(name, vol)
        self._caption(name)

    def caption(self, name):
        self._caption(name)

    def _caption(self, name):
        if not self.g.settings.get("captions"):
            return
        text = S.CAPTIONS.get(name)
        if text and not any(c[0] == text for c in self.captions):
            self.captions.append([text, 2.6])

    def road_blocks(self):
        """Boxes the car cannot drive through: the fallen tree west of the driveway (nights 6-7)."""
        if not self.tree_down:
            return []
        x, z, ln = N.FALLEN_TREE
        return [(x - 1.0, z - ln / 2, x + 1.0, z + ln / 2)]

    # ================================================================== the camera feed (Game.render)
    def feed_request(self, dt):
        """(scene parameters) when the phone should get a new camera frame, else None."""
        if not (self.phone_open and self.tab == 1 and self.cams.online):
            self.feed_t = 0.0
            return None
        mid = self.cams.current()
        if mid is None:
            return None
        q = atmosphere.quality(self.g.settings)
        self.feed_t -= dt
        if self.feed_t > 0.0 and self.feed_tex is not None:
            return None
        self.feed_t = 1.0 / q.get("feed_fps", C.FEED_FPS)
        # a recording is seen from where the camera hung last night (before anyone turned it)
        eye, front, level, room = self.cams.pose(mid, default=self.cams.clip is not None)
        return eye, front, level, room

    def feed_infrared(self):
        """True when the camera shown is in night-vision mode (its room is dark, or it is a recording):
        the picture turns green and the camera's infrared lamp lights what is near it."""
        c = self.cams
        mid = c.current()
        if mid is None:
            return False
        return c.clip is not None or not self.lit(c.mounts[mid]["room"])

    def feed_scene_begin(self):
        """Before the feed is drawn: during a recording, the doors he opened are as they were then."""
        self._doors_saved = None
        t = self.cams.clip_time()
        if t is None:
            return
        state = self.cams.doors_at(t)
        saved = []
        for d in self.w.doors:
            if d.id in state:
                saved.append((d, d.angle, d.target))
                d.angle = d.target = state[d.id]
        self._doors_saved = saved

    def feed_scene_end(self):
        for d, a, tg in self._doors_saved or ():
            d.angle, d.target = a, tg
        self._doors_saved = None

    def keep_rooms(self):
        """Rooms the frame must draw even from far outside: the one he is standing in (the attic)."""
        s = self.sight
        if s.active and s.opp is not None and s.opp.get("keep"):
            return set(s.opp["keep"])
        return set()

    # ================================================================== the man in the woods
    def _stalker_ctx(self, eye):
        g, p, k = self.g, self.g.player, self.g.killer
        drive = self.drive
        moving = drive is not None and abs(getattr(drive, "speed", 0.0)) >= 2.0
        placing = bool(g.focus and g.focus[0] == "spot" and g.focus[1].id.startswith("mount:") and self.cams.carrying)
        busy = ((k.active and k.state in ("chase", "attack")) or self.talk is not None or self.card is not None
                or g.reading is not None or g.hiding is not None or self.listening or placing
                or self.figure.visible or g.state != "playing" or (drive is not None and not moving)
                or self.ending is not None)
        conds = {"tv_on": self.tv_on > 0, "back_from_pruitts": "back_from_pruitts" in self.flags,
                 "storm": self.storm, "driving": moving}
        watching = self.phone_open and self.tab == 1 and self.cams.online and self.cams.clip is None
        return SimpleNamespace(night=self.night, eye=np.asarray(eye, float), front=np.asarray(p.front, float),
                               level=p.level, room=g.current_room, busy=busy, phone=self.phone_open, conds=conds,
                               drawn=self._drawn, cam=self._cam_ctx() if watching else None,
                               player_xz=(float(p.position[0]), float(p.position[2])))

    def _cam_ctx(self):
        mid = self.cams.current()
        if mid is None:
            return None
        eye, front, level, room = self.cams.pose(mid)
        return {"mid": mid, "eye": np.asarray(eye, float), "front": np.asarray(front, float), "level": level,
                "room": room, "drawn": self.w.visible_rooms(room)}

    def _motion_alerts(self, dt, room):
        """Night 5 on: something really in a camera's view for over a second -> a small MOTION banner
        (not for the room you are in; at most one every 18 seconds)."""
        g, c = self.g, self.cams
        self.motion_t -= dt
        self._motion_tick -= dt
        if self._motion_tick > 0.0:
            return
        step = 0.2 - self._motion_tick
        self._motion_tick = 0.2
        if not c.online or not c.placed:
            self.motion_seen = {}
            return
        who = []
        k = g.killer
        if k.active:
            who.append((k.x, k.foot_y, k.z, k.level))
        s = self.sight
        if s.active and s.state != "mark":
            who.append((s.x, s.foot_y(), s.z, s.level))
        for mid in c.placed_ids():
            if c.placed[mid]["tampered"]:
                continue
            seen = any(c.sees(mid, x, y + 1.3, z, lvl) or c.sees(mid, x, y + 0.4, z, lvl) for x, y, z, lvl in who)
            self.motion_seen[mid] = self.motion_seen.get(mid, 0.0) + step if seen else 0.0
            if self.motion_seen[mid] > 1.0 and self.motion_t <= 0.0 and c.mounts[mid]["room"] != room:
                self.motion_t = 18.0
                name, msg = S.TEXTS["camera_motion"]
                self.popup = [name, f"{msg} - {c.mounts[mid]['name']}", 4.0]
                g.audio.play("camera_beep", 0.5)
                break

    def _avatar(self):
        if self.avatar is None:
            self.avatar = characters.person("omar", 1.78, "sitter")
        return self.avatar

    def player_in_view(self, mid):
        """Is the player (head, chest or feet) really inside a camera's view?"""
        p = self.g.player
        if mid is None or self.g.hiding is not None or self.drive is not None:
            return False
        x, z, y = float(p.position[0]), float(p.position[2]), float(p.foot_y)
        return any(self.cams.sees(mid, x, y + h, z, p.level) for h in (1.6, 1.1, 0.2))

    def _animate_avatar(self, dt):
        """Your body for the cameras: idle / walk / run / crouch from how you really move."""
        p = self.g.player
        pos = (float(p.position[0]), float(p.position[2]))
        if self._avatar_prev is not None and dt > 0.0:
            v = math.hypot(pos[0] - self._avatar_prev[0], pos[1] - self._avatar_prev[1]) / dt
            self._avatar_speed += (v - self._avatar_speed) * min(1.0, dt * 8.0)
        self._avatar_prev = pos
        av = self.avatar
        if av is not None and self.phone_open and self.tab == 1:
            # re-posed 8 times a second: the feed itself only runs at 10-15 frames a second
            self._avatar_dt = getattr(self, "_avatar_dt", 0.0) + dt
            if self._avatar_dt >= 1.0 / 8.0:
                av.update(self._avatar_dt, self._avatar_speed, crouch=p.crouching)
                self._avatar_dt = 0.0

    def _draw_avatar(self, draws):
        g, p = self.g, self.g.player
        mid = self.cams.current()
        room = g.current_room
        if room not in draws or not self.player_in_view(mid):
            return
        av = self._avatar()
        if av is None:
            return
        x, z, foot = float(p.position[0]), float(p.position[2]), float(p.foot_y)
        yaw = math.atan2(float(p.front[0]), float(p.front[2]))
        tilt = -0.35 if self.phone_open else 0.0
        draws[room].dynamic += av.render(x, foot, z, yaw, head_tilt=tilt)
        if g.flashlight_on:                                # the phone's light in your hand
            hx, hy, hz = av.point("DEF-hand.R", x, foot, z, yaw, head_tilt=tilt)
            draws[room].dynamic.append(_box((float(hx), float(hy), float(hz)), (0.05, 0.03, 0.05),
                                            (2.4, 2.3, 2.0), emissive=True))

    def _draw_recording(self, draws):
        """Night 5's recording: him from the log, you asleep in the guest bed."""
        fig = self.cams.clip_figure()
        if fig is not None:
            x, y, z, yaw, lvl, anim = fig
            rid = self.w.room_at(x, z, lvl)
            if self.replay_body is None:
                self.replay_body = characters.person("pryce", 1.86, "watcher")
            b = self.replay_body
            if b is not None and rid in draws:
                b.play(anim)
                b.fade = 0.0
                b.t = self.cams.clip_time() or 0.0
                b.rate = 1.0
                b._cache = None
                draws[rid].dynamic += b.render(x, y, z, yaw, head_tilt=0.2)
        sl = N.FOOTAGE["sleeper"]
        av = self._avatar()
        if av is not None and sl["room"] in draws:
            fx, fy, fz = sl["foot"]
            av.play("idle")
            av._cache = None
            draws[sl["room"]].dynamic += av.render(fx, fy, fz, sl["yaw"], lean=-math.pi / 2)

    def stalker_debug_lines(self):
        return self.sight.debug_lines()

    # ================================================================== drawing
    def _week_draws(self, draws, t, lights):
        g, p = self.g, self.g.player
        q = atmosphere.quality(g.settings)
        n = self.night
        for d in draws.values():
            if not hasattr(d, "decals"):
                d.decals = []
        recording = self._feed_pass and self.cams.clip is not None     # the feed shows last night, not now
        if draws and not self._feed_pass:                  # what this frame really draws (the "seen" test)
            self._drawn = set(draws)
            self.sight.drawn = self._drawn
        if self.cat.visible and not recording:
            croom = self.cat.room
            if croom in draws:
                draws[croom].dynamic += self.cat.objects()
                if q["shadows"]:
                    draws[croom].decals.append(atmosphere.blob(self.cat.x, self.cat.foot_y(), self.cat.z, 0.45, 0.6))
        for rid, d in draws.items():
            if rid in self.w.rooms or rid == YARD_ID:
                if rid != YARD_ID:
                    d.dynamic += self.details.objects(rid)
                ghost = None
                if g.focus and g.focus[0] == "spot" and g.focus[1].id.startswith("mount:") and self.cams.carrying:
                    ghost = g.focus[1].id.split(":", 1)[1]
                if self.cams.placed or ghost:
                    d.dynamic += self.cams.objects(rid, ghost)
        # him, wherever he really is (the same in your view and on every camera), and his handprints
        if draws and not recording:
            for bucket, objs in self.sight.objects(t):
                if bucket in draws and objs:
                    draws[bucket].dynamic += objs
        # the camera feed: last night's recording, or you, live
        if self._feed_pass:
            if recording:
                self._draw_recording(draws)
            else:
                self._draw_avatar(draws)
        # Mrs. Pruitt in her doorway, with the hall light behind her
        if YARD_ID in draws and (self.talk is not None and self.talk["key"].startswith("pruitt") or self.pruitt_t > 0):
            x, z, yaw = N.PRUITT
            draws[YARD_ID].dynamic.append(_box((x, 1.05, 58.02), (0.95, 2.05, 0.02), (1.4, 1.05, 0.6),
                                               emissive=True))
            if self.neighbor is not None:
                self.neighbor.update(g.dt, 0.0)
                draws[YARD_ID].dynamic += self.neighbor.render(x, 0.0, z - 0.2, yaw)
        if YARD_ID in draws and self.pruitt_dark:      # their windows and porch light go dark
            for c, s in (((20.0, 4.65, 57.93), (1.3, 1.3, 0.03)), ((19.05, 2.55, 57.88), (0.3, 0.4, 0.12)),
                         ((15.0 - 0.03, 1.6, 62.0), (0.03, 1.4, 1.6))):
                draws[YARD_ID].dynamic.append(_box(c, s, (0.01, 0.01, 0.012), "wall"))
        if "kitchen" in draws and "feed" in self.done:          # kibble in Biscuit's bowl
            draws["kitchen"].dynamic += homekit.kibble_objects(5.55, 0.03, 8.7)
        # the deputy at the door
        if self.deputy_here and YARD_ID in draws:
            if self.neighbor is not None and self._active("deputy") or (self.talk and self.talk["key"] == "deputy"):
                if self.neighbor is not None:
                    draws[YARD_ID].dynamic += self.neighbor.render(10.0, 0.0, 17.4, math.pi)
            red = int(t * 3.0) % 2 == 0
            col = (3.0, 0.25, 0.2) if red else (0.25, 0.45, 3.2)
            lights.append(SimpleNamespace(pos=np.array((10.0, 1.8, 30.0), np.float32),
                                          color=np.array(col, np.float32), room=YARD_ID, kind="flash", phase=0.0))
        # storm shutters, the bucket under the leak, wet footprints
        for sid in self.shutters:
            c, s = N.SHUTTERS[sid]
            for rid in (YARD_ID, N.SHUTTER_ROOMS[sid]):
                if rid in draws:
                    draws[rid].dynamic += homekit.shutter_objects(sid, c, s)
        if self.bucket_down and "uphall" in draws:
            draws["uphall"].dynamic += homekit.prop_objects("wooden_bucket_01", LEAK[0], 3.0, LEAK[1], 0.9)
        if self.footprints and "mainhall" in draws:
            for k in range(9):
                fx = 9.0 + (k % 2) * 0.28
                fz = 10.6 - k * 0.62
                draws["mainhall"].dynamic.append(_box((fx, 0.004, fz), (0.11, 0.006, 0.27), (0.05, 0.055, 0.06),
                                                      "wall"))
        # the fallen tree across the road
        if self.tree_down and YARD_ID in draws:
            x, z, ln = N.FALLEN_TREE
            m = translate(x, 0.45, z) @ rot_y(0.15) @ scale_matrix(0.75, 0.75, ln)
            draws[YARD_ID].dynamic.append({"model": m.astype(np.float32), "scale": (0.75, 0.75, ln),
                                           "material": "bark", "tint": (0.5, 0.42, 0.34), "emissive": False,
                                           "dynamic": True})
        # lightning lights up the yard
        if self.lightning > 0.2:
            lights.append(SimpleNamespace(pos=np.array((10.0, 22.0, 8.0), np.float32),
                                          color=np.array((2.6, 2.8, 3.4), np.float32) * self.lightning,
                                          room=YARD_ID, kind="flash", phase=0.0))
        self._atmosphere(draws, t, q)

    def _atmosphere(self, draws, t, q):
        g, p = self.g, self.g.player
        if self._feed_pass:
            return
        eye = p.eye_position(t)
        room = g.current_room
        outside = room in (None, YARD_ID)
        if outside and YARD_ID in draws:
            yd = draws[YARD_ID]
            if self.storm and q["rain"]:
                yd.decals += atmosphere.rain(eye, t)
            elif q["mist"] and self.drive is None:
                yd.decals += atmosphere.mist(self.mist, eye, t)
        elif room in draws and room in self.w.rooms:
            d = draws[room]
            if q["dust"] and (self.lit(room) or g.flashlight_on):
                d.decals += atmosphere.dust(eye, p.front, t, warm=self.lit(room), floor_y=p.foot_y)
            if q["shafts"] and not self.storm:
                if self._shafts is None:
                    self._shafts = atmosphere.window_shafts(self.w, set(self.w.rooms))
                if not self.lit(room):
                    d.decals += self._shafts.get(room, [])
        k = g.killer
        if q["shadows"] and k.active and k.room in draws:
            draws[k.room].decals.append(atmosphere.blob(k.x, k.foot_y, k.z, 0.8, 0.7))

    def grade(self):
        """Per-night colour grading for the post shader: SimpleNamespace fields tint, contrast, bloom."""
        tint, contrast = GRADE.get(self.night, ((1.0, 1.0, 1.0), 1.0))
        f = 1.0 + self.lightning * 0.9
        q = atmosphere.quality(self.g.settings)
        return (tuple(c * f for c in tint), contrast, q["bloom"])

    def _week_loops(self, out):
        g = self.g
        room = g.current_room
        inside = room not in (None, YARD_ID)
        if self.storm:
            out["amb_rain" if not inside else "rain_roof"] = 0.55 if not inside else 0.35
        if self.ringing:
            out["phone_ring"] = 0.7 if room in ("mainhall", "entrance", "kitchen", "study") else 0.25
        if self.night == 4 and "shutters" in self.done and not self.bucket_down and room == "uphall":
            out["drip"] = 0.4
        if g.hiding is not None:
            out["hide_amb"] = 0.5
        if self.listening:
            for k in list(out):
                out[k] *= 0.3

    # ================================================================== HUD
    def _week_ui(self, ui):
        g = self.g
        cx, w, h = ui.width / 2, ui.width, ui.height
        if self.listening:
            ui.rect(0, 0, w, h, (0.0, 0.0, 0.02, 0.45))
            self._draw_listen(ui)
        if g.hiding is not None:
            self._draw_noise(ui, cx, h - 132, 300.0, self.noise.level, self.noise.threshold, self.noise.checking)
            if self.exit_hold > 0.0:
                ui.text("LEAVING QUIETLY...", cx, h - 168, 2, DIM, "center")
        elif self.near_noise > 0.02:
            self._draw_noise(ui, cx, h - 26, 160.0, self.near_noise, self.noise.threshold, 0.0)
        for i, (text, left) in enumerate(self.captions[:3]):
            ui.text(text, cx, 110 + i * 24, 2, (0.85, 0.85, 0.8, min(1.0, left)), "center", upper=False)
        if self.talk is not None:
            self._draw_talk(ui)
        if self.stalker_debug:                             # F4: what the man in the woods is doing
            for i, line in enumerate(self.stalker_debug_lines()):
                ui.rect(12, 136 + i * 22, 640, 22, (0.0, 0.0, 0.0, 0.55))
                ui.text(line, 18, 140 + i * 22, 2, (0.6, 1.0, 0.65, 0.95), upper=False)

    def _draw_noise(self, ui, cx, y, bw, level, threshold, checking):
        ui.rect(cx - bw / 2 - 2, y - 2, bw + 4, 12, (0, 0, 0, 0.6))
        r = level
        col = (0.35 + 0.6 * r, 0.75 - 0.5 * r, 1.0 - 0.9 * r, 0.9) if level < threshold else (0.95, 0.15, 0.1, 0.95)
        ui.rect(cx - bw / 2, y, bw * level, 8, col)
        tx = cx - bw / 2 + bw * threshold
        ui.rect(tx - 1, y - 6, 2, 20, (1.0, 1.0, 1.0, 0.8))
        if checking > 0.0:
            ui.rect(tx + 4, y - 6, 26 * checking, 4, (0.95, 0.3, 0.2, 0.9))

    def _draw_listen(self, ui):
        cx, cy = ui.width / 2, ui.height / 2
        res = self.listen_result
        ui.text("LISTENING...", cx, cy - 120, 2, DIM, "center")
        if res is None:
            return
        if res["kind"] is None:
            ui.text("...nothing.", cx, cy + 90, 2, (0.8, 0.8, 0.78, 0.9), "center", upper=False)
            return
        a = res["angle"]
        r = 70.0
        x, y = cx + math.sin(a) * r, cy - math.cos(a) * r
        size = 6 + 10 * res["close"]
        ui.rect(x - size / 2, y - size / 2, size, size, (1.0, 0.85, 0.55, 0.5 + 0.4 * res["close"]))
        ui.text(f"{res['label']} - {direction_word(res)}, {distance_word(res['close'])}", cx, cy + 90, 2,
                (0.9, 0.88, 0.8, 0.95), "center", upper=False)

    def _draw_talk(self, ui):
        from .. import font
        t = self.talk
        entry = t["lines"][t["i"]]
        w, h = ui.width, ui.height
        bw, bh = min(1000.0, w - 120), 190.0
        x, y = (w - bw) / 2, h - bh - 40
        ui.rect(x, y, bw, bh, (0.03, 0.03, 0.04, 0.9))
        ui.rect(x, y, bw, 3, (0.6, 0.55, 0.45, 0.9))
        if entry[0] == "choice":
            ui.text("CHOOSE  (1-2)", x + 24, y + 18, 2, AMBER)
            for k, (text, _) in enumerate(entry[1]):
                ui.text(f"{k + 1}   {text}", x + 40, y + 56 + k * 34, 2, WHITE, upper=False)
            return
        who, text = entry
        ui.text(who.upper(), x + 24, y + 18, 2, AMBER if who == "You" else (0.55, 0.75, 1.0, 1.0))
        shown = text[:int(t["typed"])]
        for k, line in enumerate(font.wrap(shown, bw - 48, 2)[:5]):
            ui.text(line, x + 24, y + 56 + k * 24, 2, WHITE, upper=False)
        if t["typed"] >= len(text):
            ui.text("E  CONTINUE", x + bw - 24, y + bh - 30, 2, DIM, "right")

    def _draw_phone_tabs(self, ui, x, y, pw):
        for k, name in enumerate(TABS):
            tx = x + 16 + k * ((pw - 32) / 3)
            on = k == self.tab
            ui.rect(tx, y, (pw - 32) / 3 - 6, 22, (0.2, 0.32, 0.55, 0.95) if on else (0.12, 0.13, 0.16, 0.95))
            ui.text(name, tx + ((pw - 32) / 3 - 6) / 2, y + 4, 2, WHITE if on else DIM, "center")

    def _draw_cameras_tab(self, ui, x, y, pw, ph):
        c = self.cams
        ids = c.placed_ids()
        fw, fh = pw - 32, (pw - 32) * 0.75
        fx, fy = x + 16, y + 84
        if not ids:
            ui.rect(fx, fy, fw, fh, (0.02, 0.02, 0.02, 1.0))
            msg = "NO CAMERAS" if not c.bought and not c.carrying else "PUT THE CAMERAS UP FIRST"
            ui.text(msg, fx + fw / 2, fy + fh / 2 - 8, 2, DIM, "center")
        else:
            mid = c.current()
            noise = 0.35 if c.clip is None else 0.55
            s = self.sight
            if c.clip is None and s.active and s.cam_vis.any():   # interference only when he is really close
                eye = c.pose(mid)[0]
                d = math.hypot(s.x - float(eye[0]), s.z - float(eye[2]))
                if d < 3.5 and s.level == c.mounts_level(mid):
                    noise += (0.25 + 0.35 * (0.5 + 0.5 * math.sin(self.g.time * 23.0))) * (1.0 - d / 3.5)
            dark = 1.0 if self.feed_infrared() else 0.0                                # night vision
            self.feed_images = [(self.feed_tex, fx, fy, fw, fh, noise, c.online, dark)]
            top = self.ui_top
            name = c.mounts[mid]["name"]
            top.text(("REC  " if c.clip else "LIVE  ") + name, fx + 8, fy + 8, 2, (1.0, 0.3, 0.25, 0.95))
            if c.clip is not None:
                top.text(c.clip_clock(), fx + fw - 8, fy + fh - 22, 2, WHITE, "right")
            elif not c.online:
                top.text("NO SIGNAL", fx + fw / 2, fy + fh / 2 - 8, 2, WHITE, "center")
        yy = fy + fh + 14
        ui.text(f"{len(ids)} CAMERA{'S' if len(ids) != 1 else ''} ONLINE" if c.online and ids else
                ("OFFLINE - NO POWER" if ids else ""), x + 16, yy, 2, DIM)
        yy += 30
        if len(ids) > 1:
            ui.text("1  NEXT CAMERA", x + 16, yy, 2, AMBER)
            yy += 24
        if c.unlocked:
            ui.text("2  PLAY RECORDING", x + 16, yy, 2, AMBER)
            ui.text("(last night, 3:12 AM)" if len(c.unlocked) < 2 else
                    f"(3:12 AM - {len(c.unlocked)} cameras, 2 again: next)", x + 44, yy + 22, 2, DIM, upper=False)
            yy += 48

    def _draw_notes_tab(self, ui, x, y, pw, ph):
        from .. import font
        yy = y + 84
        ui.text(f"FOUND  {len(self.run['collect'])}", x + 16, yy, 2, AMBER)
        yy += 28
        for cid in self.run["collect"][-9:]:
            title = S.NOTES[cid][0]
            ui.text("- " + title.lower(), x + 16, yy, 2, WHITE, upper=False)
            yy += 20
        yy += 16
        clues = [c for c in CLUES if c in self.run["clues"]]
        if clues:
            ui.text("THINGS THAT DON'T ADD UP", x + 16, yy, 2, AMBER)
            yy += 26
            text = {"guestbook": "the torn guest book page: 'behind the attic wall'",
                    "neighbor": "Mrs. Pruitt: a boarded-up room at the back of the attic",
                    "wall": "air moving behind the attic's end wall"}
            for cl in clues:
                for line in font.wrap("- " + text[cl], pw - 32, 2)[:2]:
                    ui.text(line, x + 16, yy, 2, WHITE, upper=False)
                    yy += 20

    def phone_keys(self):
        """Keys while the phone is open: Q changes the tab, 1/2 on the cameras tab."""
        g = self.g
        if g.input.just.get("holster"):
            self.tab = (self.tab + 1) % len(TABS)
            g.audio.play("switch", 0.2)
            self.feed_tex = None
            return True
        if self.tab == 1:
            if g.input.just.get("reply1"):
                self.cams.next_view()
                self.cams.clip = None
                self.feed_tex = None
                return True
            if g.input.just.get("reply2") and self.cams.unlocked:
                c = self.cams
                # 2: the recording of the camera you are looking at; again: the next camera's
                if c.clip is not None and c.clip[0] in c.unlocked:
                    nxt = c.unlocked[(c.unlocked.index(c.clip[0]) + 1) % len(c.unlocked)]
                else:
                    here = f"n5:{c.current()}"
                    nxt = here if here in c.unlocked else c.unlocked[0]
                c.play(nxt)
                self.feed_tex = None
                return True
        return self.tab != 0

    # ================================================================== the end
    def pet_status(self, how):
        if how == "woods":
            return "lost"
        if how == "drive":
            car = self.w.car
            near = math.hypot(self.cat.x - car.x, self.cat.z - car.z) < 8.0 and self.cat.level == 0
            return "with you" if near or self.cat.carried else "left behind"
        return "safe"

    def stats(self):
        real = len(self.details.real)
        return [(S.STATS["nights"], f"{self.run['nights']} / {FINALE}"),
                (S.STATS["details"], f"{self.details.count()} / {real}"),
                (S.STATS["sightings"], f"{len(self.sight.found)}"),
                (S.STATS["pet"], self.run.get("pet", "safe").upper()),
                (S.STATS["hide"], f"{int(self.run['hide_time'] // 60)}:{int(self.run['hide_time'] % 60):02d}"),
                (S.STATS["warnings"], f"{self.run['warnings']}"),
                (S.STATS["collect"], f"{len(self.run['collect'])} / {len(S.COLLECTIBLES)}")]
