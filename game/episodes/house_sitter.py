"""Episode 1 - THE HOUSE-SITTER. The controller: nights, chores, the phone, scares, the stalker, endings.

The Game object still does the walking, looking, doors, hiding and the killer AI; this class owns the
story. Game calls (see game.py, everything guarded by `if self.episode`):

    begin(night)          set up a night (also used by Continue and by retry after being caught)
    blocking(dt)          True while a title card / sleep fade freezes the house
    update(dt)            beats and scares, once per playing frame
    prompt(hit)/interact(hit)/take(item)   the episode's own objects (hotspots, chores, the car)
    lit(room)             is a room's ceiling light on (for bulbs and lamps)
    extra_draws(...)      the stalker figure, TV glow, attic window ...
    draw_ui(ui)           HUD: tasks, phone, subtitles, cards, endings
"""
import math
import os
from types import SimpleNamespace

import glfw
import numpy as np

from .. import config as C
from .. import characters, gas_station, saves, story
from ..killer import Killer
from ..mathutil import rot_y, scale_matrix, translate
from ..world import YARD_ID
from . import house_sitter_story as S
from .house_sitter_week import FINALE, Week

story.NOTES.update(S.NOTES)

EPISODE_ID = "house_sitter"
POLICE_TIME = 240.0
WOODS_HOME = (-18.0, -18.0, 39.0, 50.0)     # the last night: the house, the clearing, the driveway, the road
WOODS_TIME = 30.0                            # seconds out in the dark woods before you are lost
PAUSE_CONTROLS = ("WASD MOVE    SHIFT RUN    C CROUCH    MOUSE LOOK",
                  "E USE    F PHONE LIGHT    TAB PHONE (Q NEXT TAB, 1-3 REPLY)",
                  "V HOLD TO LISTEN    L LOCK / UNLOCK A DOOR    SHIFT IN HIDING: HOLD BREATH",
                  "M MUTE    F11 FULLSCREEN    [ ] MOUSE SPEED    F3 FPS")
FUEL_TIME = 14.0                            # seconds the pump runs in the prologue
GUEST_BED = (1.4, 4.1)                       # the guest bed's centre (upstairs, level 1): its covers are ours
HOME_SPOT = (8.4, 21.0, 0, -100.0)           # beside the parked car in front of the house (x, z, level, yaw)
WHITE = (0.93, 0.92, 0.88, 1.0)
DIM = (0.62, 0.62, 0.6, 0.9)
AMBER = (1.0, 0.78, 0.4, 1.0)


class Stalker(Killer):
    """The man from the attic: the Killer AI with a real animated body."""

    def __init__(self, world, nav, spawn):
        super().__init__(world, nav, spawn=spawn)
        self.body = characters.person("pryce", 1.86, "stalker")
        self._last = (self.x, self.z)
        self.speed = 0.0

    def update(self, dt, p):
        ev = super().update(dt, p)
        if dt > 0:
            d = math.hypot(self.x - self._last[0], self.z - self._last[1])
            self.speed += (d / dt - self.speed) * min(1.0, 8.0 * dt)
        self._last = (self.x, self.z)
        if self.body is not None:
            if self.state == "attack" and self.body.once is None and self.attack_t < 0.1:
                self.body.play("punch", once=True)
            self.body.update(dt, self.speed if self.moving else 0.0)
        return ev

    def render_parts(self):
        if self.body is None:
            return Killer.render_parts(self)
        tilt = 0.18 if self.state not in ("chase", "attack") else 0.0
        return self.body.render(self.x, self.foot_y, self.z, self.yaw, head_tilt=tilt)


EAT_TIME = 9.0                          # seconds to finish a meal
MEAL_AT = (16.0, 0.885, 12.93)          # the plate on the dining table


class Figure:
    """A scripted, non-AI appearance of him (the tree line, the attic)."""

    def __init__(self):
        self.body = characters.person("pryce", 1.86, "stalker")
        self.visible = False
        self.x = self.z = self.y = self.yaw = 0.0
        self.room = YARD_ID
        self.seen = 0.0
        self.age = 0.0
        self.noticed = False
        self.hidden_at, self.duck, self.check_t, self.showing, self.noticed_t = None, False, 0.0, 1, 0.0

    def show(self, x, y, z, yaw, room=YARD_ID):
        self.visible, self.x, self.y, self.z, self.yaw, self.room = True, x, y, z, yaw, room
        self.seen = self.age = 0.0
        self.noticed = False

    def hide(self):
        self.visible = False

    def update(self, dt):
        if self.visible:
            self.age += dt
            if self.body is not None:
                self.body.update(dt, 0.0)

    def objects(self):
        if not self.visible:
            return []
        if self.body is None:                              # no model file: a dark silhouette
            return [{"model": (translate(self.x, self.y + 0.9, self.z) @ scale_matrix(0.45, 1.8, 0.3)).astype(np.float32),
                     "scale": (0.45, 1.8, 0.3), "material": "cloth", "tint": (0.05, 0.05, 0.05),
                     "emissive": False, "dynamic": True}]
        return self.body.render(self.x, self.y, self.z, self.yaw, head_tilt=0.22)


def _glow_box(c, size, tint):
    return {"model": (translate(*c) @ scale_matrix(*size)).astype(np.float32), "scale": tuple(size),
            "material": "wood", "tint": tint, "emissive": True, "dynamic": True}


def _tv_picture(t, static):
    """What is on the TV: a blurry old film (or snow), as 10 x 7 glowing cells on the curved screen."""
    out = []
    nx, ny, w, h = 10, 7, 0.46, 0.31
    frame = int(t * (15 if static else 5))
    for j in range(ny):
        for i in range(nx):
            n = math.sin(i * 12.9898 + j * 78.233 + frame * 37.719) * 43758.5453
            n -= math.floor(n)
            if static:
                v = 0.15 + 0.95 * n
                col = (v, v, v * 1.05)
            else:                                          # a man on a couch, a lamp, a dark window: your evening
                man = abs(i - 4.5 - 0.6 * math.sin(t * 0.7)) < 1.6 and 1 <= j <= 4
                head = abs(i - 4.5 - 0.6 * math.sin(t * 0.7)) < 0.9 and j == 5
                base = (0.75, 0.62, 0.5) if head else (0.18, 0.22, 0.34) if man else (0.42, 0.28, 0.22) if j < 3 else \
                    (0.95, 0.8, 0.45) if i == 8 and j in (4, 5) else (0.3, 0.38, 0.42)
                k = 0.75 + 0.2 * n + 0.15 * math.sin(t * 8.0 + j)
                col = tuple(c * k for c in base)
            x = 1.7 - w / 2 + (i + 0.5) * w / nx
            y = 0.66 - h / 2 + (j + 0.5) * h / ny
            out.append(_glow_box((x, y, 9.722), (w / nx, h / ny, 0.006), col))
    return out


class HouseSitter(Week):
    id = EPISODE_ID
    title = S.TITLE

    def __init__(self, game):
        self.g = game
        self.w = game.world
        self.figure = Figure()
        self.clerk = characters.person("tessa", 1.68, "clerk")
        self.night = 1
        self.feed_images = None           # camera feeds for the phone (Game draws them)
        self.ui_top = None                # a second UI batch drawn over the feeds (set by Game)
        self.reset_state()
        self._week_init()

    # ------------------------------------------------------------------ setup
    def reset_state(self):
        self.done = set()
        self.flags = set()
        self.lit_rooms = set()
        self.power = True
        self.subs = []                    # [text, seconds left]
        self.texts = []                   # phone history [(from, text)]
        self.popup = None                 # (from, text, seconds left)
        self.phone_open = False
        self.timers = {}                  # name -> seconds until it fires
        self.card = None                  # (title, sub, seconds, total)
        self.sleep_t = -1.0
        self.night_time = 0.0
        self.tv_on = 0.0
        self.attic_glow = 0.0
        self.microwave_t = 0.0
        self.police_t = None
        self.ending = None
        self.ending_t = 0.0
        self.caught_t = 0.0
        self.carrying = None
        self.drive = None                 # a Drive while you are at the wheel
        self.pending = None               # text id waiting for your reply (S.REPLIES)
        self.woods_t = 0.0                # night 3: seconds spent out in the woods
        self.fuel_t = 0.0                 # prologue: seconds left at the pump (> 0 while it runs)
        self.basket = set()               # night 2: what you have taken off the shelves
        self.bed = "made"                 # the guest bed: "made" or "messy" (drawn by extra_draws)
        self.seat = None                  # sitting down: {"kind", "back", "t", "bites"}
        self.food = None                  # night 2: None / "hot" (in the microwave) / "carry" / "eaten"
        self.in_shop = False              # (for the bell over the shop door)
        self.siren_t = 0.0
        self.ending_key = None
        self._week_reset()

    def begin(self, night=1, drive=None):
        """Start a night. drive=False skips the drive up to the house (tests); the default is to drive
        unless FORGOTTEN_NO_DRIVE is set."""
        if drive is None:
            drive = not os.environ.get("FORGOTTEN_NO_DRIVE")
        g = self.g
        self.night = night
        g._reset_run()
        self.reset_state()
        self.w = g.world
        self.figure.hide()
        g.state = "playing"
        g.flashlight_on = False
        g.health = 1 if night == FINALE else C.MAX_HEALTH
        p = g.player
        for it in self.w.items:
            it.hidden = True
            if hasattr(it, "home_xz"):                     # put the bag and the groceries back
                it.move_to(*it.home_xz)
        car = self.w.car
        car.park_home()
        self.w.set_car_collision(car.footprint_aabb())
        door = {d.id: d for d in self.w.doors}
        st, road_z = self.w.style, float(self.w.style.get("road_z", 46.0))
        self.bed = "made" if night == 1 else "messy"
        if night == 1:
            # the prologue: the last gas station before the woods, beside your car at pump 2
            self._show("bag", "front_key", "note_diane", "watering_can", "trash", "arcade_token")
            self.w.item("front_key").hidden = True              # under the gnome
            car.park(*gas_station.car_at_pump(st, road_z))
            self.w.set_car_collision(car.footprint_aabb())
            sx, sz, syaw = gas_station.player_start(st, road_z)
            self._place(p, sx, sz, 0, syaw)
            self._say("pro_start")                      # (Diane's and Mom's texts come when you arrive)
        elif night == 2:
            # you napped all afternoon in the guest room; Diane needs a few things from the gas station
            self._show("watering_can", "arcade_token", *(i.id for i in self.w.items if i.kind == "shop"))
            self.w.item("watering_can").taken = True
            g.inventory.add("front_key")
            self._place(p, 2.6, 5.2, 1, 0.0)
            self._say("start2")
            self._text_later("diane_list", 5.0)
        elif night == FINALE:
            self._show("journal", "polaroids", "car_keys")
            g.inventory.add("front_key")
            self.power = False
            self._place(p, 2.6, 5.2, 1, 0.0)
            door["up_storage"].locked = False
            door["up_storage"].target = door["up_storage"].angle = 1.1
            self._say("start7")
            self.timers["keys_gone"] = 9.0
            self.timers["wake_anyway"] = 210.0
            g.flashlight_on = True
        else:
            self._week_night(night)
        for d in self.w.doors:                      # locked on arrival, unlocked by the spare key
            if d.id in ("front", "back"):
                d.locked = night == 1
        self._apply_lights()
        self.card = (*(S.PROLOGUE_CARD if night == 1 else S.NIGHT_CARDS[night]), 4.5, 4.5)
        g.fade, g.fade_target = 1.0, 0.0
        saves.save_progress(EPISODE_ID, night)
        self._week_begin(night)
        if night in (1, 2) and not drive:
            self.skip_drive()

    # ------------------------------------------------------------------ driving
    def _start_drive(self, mode):
        """Get in and drive: 'arrive' (gas station -> house, night 1), 'store' (house -> gas station,
        night 2), 'home' (gas station -> house, night 2). The car starts where it is parked."""
        from .drive import Drive
        self.drive = Drive(self, mode)
        self.g.audio.play("car_door", 0.9)
        self.g.audio.play("engine_start", 0.7)
        self._say({"arrive": "drive1", "store": "drive_store", "home": "drive2"}[mode])
        if mode == "store" and self.night == 2:
            self.bed = "made"                               # ...while you are out, he makes your bed

    def skip_drive(self):
        """Tests and impatient people: skip the prologue / the shopping trip (or the drive you are in)
        and stand beside the car, parked at the usual spot in front of the house."""
        g = self.g
        mode = self.drive.mode if self.drive is not None else None
        self.drive = None
        self.subs = []
        car = self.w.car
        car.park_home()
        self.w.set_car_collision(car.footprint_aabb())
        if mode == "escape":
            self.finish("drive")
            return
        if self.night not in (1, 2) or "drive" in self.done:
            return
        for tid, _, _ in S.TASKS[self.night]:                # everything before the drive to the house
            if tid == "drive":
                break
            self.done.add(tid)
        self.fuel_t = 0.0
        self.timers.pop("text:diane_list", None)
        if self.night == 2:
            self.basket = set(gas_station.SHOPPING_LIST)
            for it in self.w.items:
                if it.kind == "shop":
                    it.hidden = True
            self.bed = "made"
            self._show("groceries")
        self._place(g.player, *HOME_SPOT)
        self.complete("drive")
        self._say("start1" if self.night == 1 else "home2")
        if self.night == 1:
            self._text_later("diane_hi", 7.0)
            self._text_later("mom", 75.0)
        else:
            self._text_later("mark_cam", 35.0)

    def drive_frame(self, dt):
        """One frame at the wheel (called by Game instead of walking around)."""
        g = self.g
        self._tick(dt)
        if self.drive is None:
            return
        self.drive.update(dt, g.input)
        g.world.update(dt)
        if self.drive is not None and self.drive.mode == "escape":
            g._update_killer(dt)

    def drive_finished(self, drive):
        g, car = self.g, self.w.car
        self.drive = None
        if drive.mode == "escape":
            self.finish("drive")
            return
        # park where you stopped, get out on the driver's side (or wherever there is room)
        car.park(car.x, car.z, car.yaw)
        self.w.set_car_collision(car.footprint_aabb())
        g.audio.play("car_door", 0.9)
        p = g.player
        yaw = 90.0 - math.degrees(car.yaw)
        for lx, lz in ((1.45, -0.2), (-1.45, -0.2), (1.5, 1.4), (-1.5, 1.4), (0.0, 3.0), (0.0, -3.0)):
            x, z = car.to_world(lx, lz)
            if not self.w.blocked(x, z, C.PLAYER_RADIUS + 0.05, 0):
                self._place(p, x, z, 0, yaw + (90.0 if lx > 0 else -90.0 if lx < 0 else 0.0))
                break
        else:
            self._place(p, *HOME_SPOT)
        g.mouse_prev = None
        if drive.mode == "store":                           # night 2: at the gas station
            self.complete("to_store")
            self._say("at_store")
            return
        if self.night not in (1, 2):
            self._arrived()
            return
        # the bag (night 1) or the groceries (night 2) wait behind the car
        it = self.w.item("bag" if self.night == 1 else "groceries")
        if self.night == 2:
            it.hidden = False
        for lx, lz in ((0.6, -2.75), (-0.6, -2.75), (1.35, -1.6), (-1.35, -1.6), (1.35, 1.6)):
            x, z = car.to_world(lx, lz)
            if not self.w.blocked(x, z, 0.35, 0):
                if not hasattr(it, "home_xz"):
                    it.home_xz = (it.pos[0], it.pos[2])
                it.move_to(x, z)
                break
        self._arrived()

    def _arrived(self):
        """You are back at the house (by car, or on foot): night 1 really starts, or night 2 goes on."""
        self.complete("drive")
        if self.night == 1:
            self.card = (*S.NIGHT_CARDS[1], 4.0, 4.0)
            self.g.fade, self.g.fade_target = 1.0, 0.0
            self._say("start1")
            self._text_later("diane_hi", 7.0)               # texts that belong at the house
            self._text_later("mom", 75.0)
        elif self.night == 2:
            it = self.w.item("groceries")
            if it.hidden and "groceries" not in self.g.inventory:       # (walked home: you carried them)
                it.hidden, it.taken = False, True
                self.g.inventory.add("groceries")
                self.g.item_names["groceries"] = "GROCERIES"
            self._say("home2")
            self._text_later("mark_cam", 35.0)

    def _start_escape(self):
        from .drive import Drive
        g = self.g
        g.inventory.discard("car_keys")
        g.hiding = None
        self.drive = Drive(self, "escape")
        g.audio.play("car_door", 0.9)
        self._say("car_start")

    def _show(self, *ids):
        for i in ids:
            self.w.item(i).hidden = False

    @staticmethod
    def _place(p, x, z, level, yaw):
        p.level = level
        p.foot_y = C.LEVEL_Y[level]
        p.position[:] = (x, p.foot_y + C.PLAYER_HEIGHT, z)
        p.yaw, p.pitch = yaw, 0.0
        p.refresh_direction()

    # ------------------------------------------------------------------ lights
    def lit(self, room):
        if not self.power:
            return False
        return room == YARD_ID or room in self.lit_rooms or (room == "attic" and self.attic_glow > 0)

    def _apply_lights(self):
        for l in self.w.lights:
            if l.electric:
                l.on = self.lit(l.room)

    def toggle_room(self, room):
        if room in self.lit_rooms:
            self.lit_rooms.discard(room)
        else:
            self.lit_rooms.add(room)
        self.g.audio.play("switch", 0.7)
        if not self.power:
            self.g.say("NOTHING HAPPENS - THE POWER IS OUT", 2.0)
        self._apply_lights()

    # ------------------------------------------------------------------ messages
    def _say(self, key):
        for line in S.SAY[key]:
            self.subs.append([line, max(2.2, 0.9 + len(line) * 0.055)])

    def _text(self, key):
        who, msg = S.TEXTS[key]
        self.texts.append((who, msg))
        self.popup = [who, msg, 7.0]
        self.g.audio.play("phone_buzz", 0.8)
        self.flags.add("text:" + key)
        if key == "diane_list":
            self.flags.add("list_text")
        if key in S.REPLIES:
            self.pending = key                              # they are waiting for an answer

    def reply(self, i):
        """Send reply number i (0-based) to the message waiting for an answer."""
        if self.pending is None:
            return False
        options = S.REPLIES[self.pending]
        if not 0 <= i < len(options):
            return False
        text, answer = options[i]
        self.texts.append(("You", text))
        self.flags.add(f"replied:{self.pending}:{i}")
        self.pending = None
        self.g.audio.play("text_blip", 0.5)
        if answer:
            self._text_later(answer, 5.0 + len(text) * 0.05)
        return True

    def _text_later(self, key, seconds):
        self.timers["text:" + key] = seconds

    # ------------------------------------------------------------------ tasks
    def tasks(self):
        """[(id, text, done)] visible now."""
        out = []
        for tid, text, after in S.TASKS[self.night]:
            needs = (after,) if isinstance(after, str) else (after or ())
            if all(n in self.done for n in needs):
                if tid == "shop":
                    need = gas_station.SHOPPING_LIST
                    text = f"{text} ({len(self.basket & set(need))}/{len(need)})"
                out.append((tid, text, tid in self.done))
        return out

    # a task is only written on your list once the thing it is about has really happened
    GATES = {(2, "list"): "list_text", (2, "mail"): "text:diane_mail", (3, "dish"): "text:n3_diane",
             (3, "shed"): "shed_bang", (4, "leak"): "fired:leak", (4, "power"): "fired:power_cut",
             (4, "cat"): "fired:cat_gone", (4, "listen"): "fired:listen_hint", (6, "fixcam"): "fired:cam_turned",
             (6, "deputy"): "fired:deputy_arrive"}

    def todo(self):
        """The list you see: tasks() without the ones nobody has told you about yet, worded for where
        you are in them."""
        out = []
        for tid, text, done in self.tasks():
            gate = self.GATES.get((self.night, tid))
            if gate is not None and not done and gate not in self.flags:
                continue
            if not done:
                text = self._step_text(tid) or text
            out.append((tid, text, done))
        if self.night == 6:
            if "diane" in self.done and "ring" not in self.done:
                out.append(("w", "Nothing. Stay near the house phone", False))
            elif "answer" in self.done and "fired:deputy_arrive" not in self.flags:
                out.append(("w", "The deputy is on the way. Stay inside and wait", False))
        return out

    def _step_text(self, tid):
        if tid == "dinner":
            if self.food == "carry":
                return "Sit down in the dining room and eat"
            if self.food == "hot":
                return "Take your dinner out of the microwave"
            if self.microwave_t > 0:
                return "Wait for the microwave"
        if tid == "cook":
            if self.food == "carry":
                return "Sit down in the dining room and eat your soup"
            if self.cook is not None:
                return "Stir the soup" if self.cook[0] == "stir" else "Wait for the soup to heat up"
        if tid == "tv" and self.tv_on > 0:
            return "Sit down on the couch and watch" if self.seat is None else "Watch TV"
        return None

    # ------------------------------------------------------------------ sitting down
    SEATS = {"sofa": (1.9, 13.25, -90.0, 1.12), "dinner_seat": (16.0, 13.38, -90.0, 1.22)}

    def sit_down(self, kind):
        g, p = self.g, self.g.player
        if g.killer.active:
            g.say("NO TIME FOR THAT", 1.4)
            return
        x, z, yaw, eye = self.SEATS[kind]
        self.seat = {"kind": kind, "back": (float(p.position[0]), float(p.position[2])), "t": 0.0, "eat": 0.0}
        self._place(p, x, z, 0, yaw)
        p.eye_h = eye
        p.position[1] = p.foot_y + eye
        p.bob_amp = 0.0
        g.mouse_prev = None
        g.audio.play("bag_rustle", 0.3)

    def stand_up(self):
        if self.seat is None:
            return
        p = self.g.player
        (x, z), self.seat = self.seat["back"], None
        p.position[0], p.position[2] = x, z                 # (the eye height eases back up as you walk)

    def _update_seat(self, dt):
        s, g = self.seat, self.g
        if s is None:
            return
        s["t"] += dt
        if g.killer.active:
            self.stand_up()
            return
        if s["kind"] == "dinner_seat" and self.food == "carry":
            before = s["eat"]
            s["eat"] += dt
            if int(before / 2.0) != int(s["eat"] / 2.0):
                g.audio.play("fork", 0.6)
            if s["eat"] >= EAT_TIME:
                self.food = "eaten"
                g.inventory.discard("meal")
                if self._active("cook"):
                    self.complete("cook")
                    self._say("ate_soup")
                    self.timers["power_cut"] = 5.0
                else:
                    self.complete("dinner")
                    self._say("ate")
                    self._text_later("diane_mail", 5.0)

    def carry_meal(self, name):
        g = self.g
        self.food = "carry"
        g.inventory.add("meal")
        g.item_names["meal"] = name
        g.audio.play("item_pickup", 0.5)
        g.say(f"YOU ARE CARRYING YOUR {name}", 2.0)

    def clock(self):
        """The phone's clock: a minute for every 10 seconds since the night began."""
        h, m, ampm = S.CLOCK[self.night]
        if self.night == 1 and "drive" in self.done:
            h, m = 8, 40
        total = h * 60 + m + int(self.night_time // 10)
        h, m = (total // 60 - 1) % 12 + 1, total % 60
        return f"{h}:{m:02d} {ampm}"

    def _active(self, tid):
        return any(t == tid and not d for t, _, d in self.tasks())

    def complete(self, tid):
        if tid not in self.done and any(t == tid for t, _, _ in self.tasks()):
            self.done.add(tid)
            self.g.audio.play("text_blip", 0.35)

    # ------------------------------------------------------------------ hooks from Game
    def blocking(self, dt):
        """Title cards and the sleep fade freeze the house."""
        g = self.g
        if self.talk is not None:
            self._update_talk(dt)
            return True
        if self.card is not None:
            title, sub, left, total = self.card
            left -= dt
            self.card = None if left <= 0 else (title, sub, left, total)
            g.fade_target = 0.0
            return left > 0.6
        if self.sleep_t >= 0.0:
            self.sleep_t += dt
            g.fade_target = 1.0
            if self.sleep_t > 2.2:
                self.sleep_t = -1.0
                self.begin(self.night + 1)
            return True
        return False

    def prompt(self, hit):
        if not hit:
            return None
        kind, obj, _ = hit
        wp = self._week_prompt(hit)
        if wp is not None:
            return wp
        if kind == "spot":
            return self._spot_prompt(obj)
        if kind == "door":
            if obj.locked_by == "storage_stuck" and obj.locked:
                return "THE STORAGE ROOM DOOR - STUCK"
            if self._active("lock") and obj.id in ("front", "back") and obj.target <= 0 and not obj.locked:
                return f"E  LOCK THE {obj.name}"
            if obj.locked and obj.locked_by == "front_key" and "front_key" in self.g.inventory:
                return f"E  UNLOCK THE {obj.name}"
            if self._can_lock(obj) and not obj.locked:
                if obj.target > 0 or obj.angle > 0.05:
                    return f"E  CLOSE THE {obj.name}"
                return f"E  OPEN   L  LOCK THE {obj.name}"
        if kind == "car":
            if self.night == FINALE:
                return "E  GET IN AND DRIVE" if "car_keys" in self.g.inventory else "YOUR CAR - LOCKED"
            return "E  GET IN AND DRIVE" if self._drive_mode() else "YOUR CAR"
        if kind == "item" and obj.kind == "token":
            return "E  TAKE THE ARCADE TOKEN"
        if kind == "item" and obj.kind == "shop":
            return f"E  TAKE THE {obj.name}" if self._active("shop") else obj.name
        if kind == "item" and obj.kind == "carry":
            if self.g.inventory & {"bag", "trash", "groceries"} and obj.id in ("bag", "trash", "groceries"):
                return "YOUR HANDS ARE FULL"
            return f"E  PICK UP THE {obj.name}"
        return None

    def _can_lock(self, door):
        """Doors you can lock and unlock yourself: the outside doors, once you have the key."""
        return door.kind == "door" and door.locked_by == "front_key" and "front_key" in self.g.inventory

    def toggle_lock(self, door):
        """L at a door: lock it (only when it is shut) or unlock it."""
        g = self.g
        if not self._can_lock(door):
            if door.kind == "door" and not door.locked:
                g.say("THIS DOOR HAS NO LOCK", 1.5)
            return False
        if not door.locked and (door.target > 0 or door.angle > 0.05):
            g.say(f"CLOSE THE {door.name} FIRST", 1.5)
            return False
        door.locked = not door.locked
        g.audio.play("door_unlock", 0.8)
        g.say(f"{'LOCKED' if door.locked else 'UNLOCKED'} THE {door.name}", 1.6)
        if door.locked and self._active("lock") and \
                all(d.locked for d in self.w.doors if d.id in ("front", "back")):
            self.complete("lock")
            self._say("lock")
        return True

    def _spot_prompt(self, hs):
        i, inv, n = hs.id, self.g.inventory, self.night
        if i.startswith("switch:"):
            return "E  LIGHT SWITCH"
        table = {
            "gnome": "E  LIFT THE GNOME" if n == 1 and "key" not in self.done else None,
            "fridge": "E  PUT THE GROCERIES AWAY" if "groceries" in inv else "E  OPEN THE FRIDGE",
            "sofa": "E  SIT DOWN" if self.seat is None else None,
            "dinner_seat": (None if self.seat is not None else
                            "E  SIT DOWN AND EAT" if self.food == "carry" else "E  SIT DOWN"),
            "microwave": ("E  TAKE YOUR DINNER" if self.food == "hot" else "YOUR DINNER IS HEATED UP"
                          if self.food == "carry" else "E  HEAT UP DINNER" if self._active("dinner") else
                          ("..." if self.microwave_t > 0 else "MICROWAVE")),
            "sink": "SINK",
            "tv": "E  TURN ON THE TV" if self._active("tv") and self.tv_on <= 0 else ("E  TURN OFF THE TV" if self.tv_on > 0 else "E  TURN ON THE TV"),
            "plants": "E  WATER THE PLANTS" if "watering_can" in inv else ("PLANTS - NEED THE WATERING CAN"
                                                                             if self._active("plants") else "PLANTS"),
            "bin": "E  THROW AWAY THE TRASH" if "trash" in inv else "TRASH CAN",
            "mailbox": "E  CHECK THE MAIL" if self._active("mail") else "MAILBOX",
            "guest_bed": ("E  GO TO SLEEP" if self._active("bed") else "NOT TIRED YET" if n < FINALE else None),
            "breaker": "E  RESET THE BREAKER" if not self.power else "FUSE BOX",
            "phone": ("E  CALL 911" if n == FINALE and self.power and "call" not in self.done else
                      ("THE LINE IS DEAD" if n == FINALE and not self.power else "HOUSE PHONE")),
            "pump": ("FILLING UP..." if self.fuel_t > 0 else
                     "E  FILL UP" if self._active("fuel") else "PUMP 2"),
            "counter": self._counter_prompt(),
            "coffee": "E  GET A COFFEE" if n == 1 and "coffee" not in self.flags else "COFFEE MACHINE",
            "arcade": self._arcade_prompt(),
            "skycanyon": "E  PLAY SKY CANYON  (FREE PLAY)",
        }
        return table.get(i)

    # ------------------------------------------------------------------ LAST ROUND (the arcade cabinet)
    def _arcade_data(self):
        g = self.g
        if g.arcade is not None:
            return g.arcade.data
        if getattr(self, "_arcade_cache", None) is None:
            self._arcade_cache = saves.load_arcade()
        return self._arcade_cache

    def _arcade_prompt(self):
        d = self._arcade_data()
        if not d["free_play_used"]:
            return "E  PLAY LAST ROUND  (FREE PLAY)"
        if d["tokens"] > 0:
            return f"E  PLAY LAST ROUND  ({d['tokens']} TOKEN{'S' if d['tokens'] != 1 else ''})"
        return "LAST ROUND  -  INSERT TOKEN"

    def _play_arcade(self):
        """Put a token in (the first game is free) and sit down. While you play, the night stands
        still: no clock, no texts, nobody moves (Game.state 'arcade')."""
        g, d = self.g, self._arcade_data()
        if not d["free_play_used"]:
            d["free_play_used"] = True
            self._say("arcade_first")
        elif d["tokens"] > 0:
            d["tokens"] -= 1
        else:
            g.audio.play("gal_click", 0.6)
            self._say("arcade_no_coin")
            return
        saves.save_arcade(d)
        self._arcade_cache = None
        self.phone_open = False
        g.open_arcade(self._arcade_done)

    def _arcade_done(self, rewards):
        """Back from the cabinet: the clerk notices what you did."""
        self.subs = []
        if "coffee" in rewards:
            self.flags.add("free_coffee")
            self._say("arcade_coffee")
        if "record" in rewards:
            self._say("arcade_record")
        if "token" in rewards:
            self._say("arcade_token_won")

    def _counter_prompt(self):
        if self._active("pay"):
            paid_coffee = "coffee" in self.flags and "free_coffee" not in self.flags
            return "E  PAY FOR PUMP 2" + (" AND THE COFFEE" if paid_coffee else "")
        if self._active("pay2"):
            return f"E  PAY  ({len(self.basket)} ITEMS)"
        if self._active("shop"):
            left = len(gas_station.SHOPPING_LIST) - len(self.basket)
            return f"GET THE REST OF THE LIST FIRST ({left} LEFT)"
        if self.night == 1 and self._active("fuel"):
            return "FILL UP FIRST"
        return "COUNTER"

    def interact(self, hit):
        kind, obj, _ = hit
        g = self.g
        if self._week_interact(hit):
            return True
        if kind == "spot":
            self._use_spot(obj)
            return True
        if kind == "door":
            if obj.locked_by == "storage_stuck" and obj.locked:
                g.audio.play("door_locked", 0.8)
                if "storage" not in self.flags:
                    self.flags.add("storage")
                    self._say("storage")
                return True
            if self._active("lock") and obj.id in ("front", "back") and obj.target <= 0 and not obj.locked:
                obj.locked = True
                g.audio.play("door_unlock", 0.8)
                g.say(f"LOCKED THE {obj.name}", 1.8)
                if all(d.locked for d in self.w.doors if d.id in ("front", "back")):
                    self.complete("lock")
                    self._say("lock")
                return True
            return False
        if kind == "car":
            mode = self._drive_mode()
            if self.night == FINALE and "car_keys" in g.inventory:
                self._start_escape()
            elif self.night == FINALE:
                self._say("no_keys")
            elif mode:
                self._start_drive(mode)
            elif self.night == 1 and "drive" not in self.done:
                self._say("pro_pay_first" if "fuel" in self.done else "pro_fuel_first")
            elif self.night == 2 and "list" not in self.done:
                self._say("list_first")
            elif self.night == 2 and (self._active("shop") or self._active("pay2")):
                self._say("not_paid")
            else:
                g.say("YOUR CAR", 1.2)
            return True
        return False

    def _drive_mode(self):
        """Which drive getting into the car starts now (None: there is nowhere you need to go)."""
        if self.drive is not None or self.fuel_t > 0:
            return None
        if self.night == 1 and self._active("drive"):
            return "arrive"
        if self.night in (2, 5) and self._active("to_store"):
            return "store"
        if self.night in (2, 5) and self._active("drive"):
            return "home"
        return None

    def _use_spot(self, hs):
        g, i = self.g, hs.id
        if i.startswith("switch:"):
            self.toggle_room(i.split(":", 1)[1])
            return
        if i == "gnome" and self.night == 1 and "key" not in self.done:
            it = self.w.item("front_key")
            if not it.taken:
                # The gnome's hotspot box encloses the key, so a pick ray could never reach the
                # key itself: lifting the gnome hands it over directly.
                it.hidden = False
                g.audio.play("thump", 0.3)
                self._say("gnome")
                g._take(it)
        elif i == "fridge":
            if "groceries" in g.inventory:
                g.inventory.discard("groceries")
                self.complete("groceries")
                g.audio.play("door_close", 0.5)
                self._say("groceries")
            else:
                g.say("MILK, EGGS, A JAR OF PICKLES" if self.night == 1 else "THE CASSEROLE IS GONE", 2.0)
        elif i in self.SEATS:
            self.sit_down(i)
        elif i == "microwave" and self.food == "hot":
            g.audio.play("door_close", 0.3)
            self.carry_meal("DINNER")
        elif i == "microwave" and self._active("dinner") and self.food is None and self.microwave_t <= 0:
            self.microwave_t = 9.0
            g.audio.play("switch", 0.6)
            self._say("dinner_wait")
        elif i == "tv":
            if self._active("tv") and self.tv_on <= 0:
                self.tv_on = 14.0                              # (the clock runs while you sit and watch)
                self._say("tv")
                self._text_later("diane_2", 5.0)
            elif self.tv_on > 0:
                self.tv_on = 0.0
            else:
                self.tv_on = 30.0
            g.audio.play("switch", 0.5)
        elif i == "plants" and "watering_can" in g.inventory:
            g.inventory.discard("watering_can")
            self.complete("plants")
            g.audio.play("pour", 0.7)
            self._say("plants")
        elif i == "bin" and "trash" in g.inventory:
            g.inventory.discard("trash")
            g.audio.play("door_close", 0.6)
            self.complete("trash")
            self._say("trash")
            self.timers["attic_light"] = 30.0               # sooner if you look back at the house
        elif i == "mailbox" and self._active("mail"):
            self.complete("mail")
            letter = self.w.item("power_bill")
            letter.hidden, letter.taken, letter.read = False, True, True
            g.reading = letter
            g.audio.play("paper", 0.7)
            self.timers["figure"] = 1.0
        elif i == "guest_bed" and self._active("bed"):
            self.complete("bed")
            self._say("bed1" if self.night == 1 else "bed2")
            self.sleep_t = 0.0
            g.audio.play("door_close", 0.3)
        elif i == "breaker" and not self.power:
            self.power = True
            self.lit_rooms |= {"guest", "uphall", "mainhall", "basement"}
            self._apply_lights()
            g.audio.play("breaker", 1.0)
            self.complete("power")
            self._say("breaker")
            self._text_later("n7_diane", 4.0)          # him, on Diane's phone
            self.timers["wake_anyway"] = min(self.timers.get("wake_anyway", 999), 150.0)
        elif i == "pump" and self._active("fuel") and self.fuel_t <= 0:
            self.fuel_t = FUEL_TIME
            g.audio.play("switch", 0.7)
            self._say("pro_fuel")
        elif i == "arcade":
            self._play_arcade()
        elif i == "skycanyon":
            self.phone_open = False
            g.audio.play("gal_click", 0.6)
            g.open_sky_canyon()
        elif i == "coffee" and self.night == 1 and "coffee" not in self.flags:
            self.flags.add("coffee")
            g.audio.play("pour", 0.7)
            self._say("pro_coffee")
        elif i == "counter":
            if self._active("pay"):
                self.complete("pay")
                g.audio.play("register", 0.8)
                self.subs = []
                self._say("clerk1")
                if "coffee" in self.flags and "free_coffee" not in self.flags:
                    self.subs.insert(1, [S.SAY["clerk1_coffee"][0], 2.6])
            elif self._active("pay2"):
                self.complete("pay2")
                g.audio.play("scanner_beep", 0.6)
                g.audio.play("register", 0.8)
                self.subs = []
                self._say("clerk2")
                if self.w.car.x > float(self.w.style.get("clearing", (-12, -12, 33, 30))[0]) - 5.0:
                    # you walked here: you carry the bag home yourself
                    g.inventory.add("groceries")
                    g.item_names["groceries"] = "GROCERIES"
                    self.w.item("groceries").taken = True
            else:
                g.say(self._counter_prompt(), 1.6)
        elif i == "phone" and self.night == FINALE and self.power and "call" not in self.done:
            self.complete("call")
            self.police_t = POLICE_TIME
            self.texts.append(S.TEXTS["police"])
            self.popup = [*S.TEXTS["police"], 7.0]
            g.audio.play("text_blip", 0.6)
            self.timers["wake_anyway"] = min(self.timers.get("wake_anyway", 999), 35.0)
            self.timers["hide_tip"] = 3.0

    def take(self, it):
        """Items the episode handles itself. True = handled."""
        g = self.g
        handled = self._week_take(it)
        if handled is not None:
            return handled
        if it.kind == "token":                              # for the arcade cabinet
            it.taken = True
            d = self._arcade_data()
            d["tokens"] += 1
            saves.save_arcade(d)
            g.audio.play("gal_coin", 0.6)
            g.say(f"ARCADE TOKEN  ({d['tokens']})", 1.6)
            self._say("arcade_token")
            return True
        if it.kind == "shop":
            if not self._active("shop"):
                g.say("NOT ON THE LIST" if self.night != 2 else "LATER", 1.2)
                return True
            it.taken = True
            self.basket.add(it.spec.get("goods", it.id))
            g.audio.play("item_pickup", 0.5)
            need = gas_station.SHOPPING_LIST
            g.say(f"{it.name}  ({len(self.basket & set(need))}/{len(need)})", 1.6)
            if set(need) <= self.basket:
                self.complete("shop")
                self._say("shop_done")
            return True
        if it.kind == "carry":
            if it.id in ("bag", "trash", "groceries") and g.inventory & {"bag", "trash", "groceries"}:
                g.say("YOUR HANDS ARE FULL", 1.5)
                return True
            it.taken = True
            g.audio.play("item_pickup", 0.5)
            if it.id == "bag":
                self.complete("bag")
                g.say("YOUR BAG", 1.5)
            else:
                g.inventory.add(it.id)
                g.item_names[it.id] = it.name
                g.say(f"YOU PICKED UP THE {it.name}", 1.8)
            return True
        if it.id == "front_key":
            self.complete("key")
        if it.id == "car_keys":
            self._say("keys_found")
            self.timers["he_wakes"] = 1.2
        return False

    # ------------------------------------------------------------------ per frame
    def _tick(self, dt):
        """Clocks, subtitles, phone messages: these keep going while you drive too."""
        g = self.g
        self.night_time += dt
        for k in list(self.timers):
            self.timers[k] -= dt
            if self.timers[k] <= 0:
                del self.timers[k]
                self._fire(k)
        if self.subs:
            self.subs[0][1] -= dt
            if self.subs[0][1] <= 0:
                self.subs.pop(0)
        if self.popup:
            self.popup[2] -= dt
            if self.popup[2] <= 0:
                self.popup = None
        if g.input.just.get("phone"):
            self.phone_open = not self.phone_open
            g.audio.play("switch", 0.25)
        if self.phone_open and "list_text" in self.flags and self._active("list"):
            self.complete("list")                           # you read Diane's shopping list
            self._say("list")
        if self.fuel_t > 0:                                 # the pump keeps running while you look around
            self.fuel_t -= dt
            if self.fuel_t <= 0:
                self.fuel_t = 0.0
                g.audio.play("ding", 0.5)
                self.complete("fuel")
                self._say("pro_full")
        if self.clerk is not None:
            self.clerk.update(dt, 0.0)
        if self.phone_open and self.phone_keys():
            return
        if self.phone_open and self.pending is not None:
            for i in range(3):
                if g.input.just.get(f"reply{i + 1}"):
                    self.reply(i)
                    break

    def update(self, dt):
        g, p = self.g, self.g.player
        room = g.current_room
        self._tick(dt)

        # story beats that depend on where you are
        if room and room != YARD_ID:
            if self.night == 1 and "inside" not in self.done and "key" in self.done:
                self.complete("inside")
                self._say("inside")
            if self.night == 1 and "dark" not in self.flags and not self.lit(room) and "inside" in self.done \
                    and self.night_time > 3 and not self.subs:
                self.flags.add("dark")
                self._say("dark")
            if self.night == 2 and room == "guest" and "bed_made" not in self.flags and "drive" in self.done:
                self.flags.add("bed_made")                  # it was a mess when you left for the store
                self._say("bed_made")
        # the gas station: the bell over the shop door; on foot you may walk there and back too
        st, road_z = self.w.style, float(self.w.style.get("road_z", 46.0))
        px, pz = float(p.position[0]), float(p.position[2])
        inside = p.level == 0 and gas_station.in_shop(st, road_z, px, pz)
        if inside != self.in_shop:
            self.in_shop = inside
            g.audio.play("shop_bell", 0.55)
        if self.night in (2, 5) and self._active("to_store") and p.level == 0:
            fx0, fz0, fx1, fz1 = gas_station.forecourt(gas_station.spec(st), road_z)
            if fx0 < px < fx1 and fz0 < pz < fz1 + 10.0:
                self.complete("to_store")                   # (walked all the way)
        if self._active("drive") and self.drive is None and p.level == 0 and room == YARD_ID:
            cx0, cz0, cx1, cz1 = st.get("clearing", (-12.0, -12.0, 33.0, 30.0))
            if cx0 < px < cx1 and cz0 < pz < cz1 and math.hypot(self.w.car.x - px, self.w.car.z - pz) > 40.0:
                self._arrived()                             # walked from the gas station
        if self.night == 1 and "note" not in self.done and self.w.item("note_diane").read and g.reading is None:
            self.complete("note")
            self._say("note_read")
        if self.night == FINALE:
            if room == "attic" and "attic" not in self.flags:
                self.flags.add("attic")
                self._say("attic")
            if room == "uphall" and "storage_open" not in self.flags:
                self.flags.add("storage_open")
                self._say("storage_open")
            if self.w.item("polaroids").read and "photos" not in self.flags and g.reading is None:
                self.flags.add("photos")
                self._say("photos")
            k = g.killer
            if self.police_t is not None:
                self.police_t -= dt
                if self.police_t < 30 and "sirens" not in self.flags:
                    self.flags.add("sirens")
                    g.audio.play("siren", 0.5)
                    self._say("police_close")
                if self.police_t <= 0:
                    if k.state in ("chase", "attack") and g.hiding is None:
                        self.police_t = 5.0                 # not while he is on top of you
                    else:
                        self.finish("police")
                        return
            if g.state == "gameover" and self.caught_t == 0.0:
                self.caught_t = 0.001
            # running off into the woods: allowed, but it is a choice with an ending of its own
            px, pz = float(p.position[0]), float(p.position[2])
            x0, z0, x1, z1 = WOODS_HOME
            if p.level == 0 and not (x0 < px < x1 and z0 < pz < z1):
                self.woods_t += dt
                if "woods_edge" not in self.flags:
                    self.flags.add("woods_edge")
                    self._say("woods_edge")
                if self.woods_t > WOODS_TIME * 0.5 and "woods_far" not in self.flags:
                    self.flags.add("woods_far")
                    self._say("woods_far")
                    g.audio.play("far_steps", 0.8)
                if self.woods_t > WOODS_TIME - 3.0:
                    g.fade_target = 1.0
                if self.woods_t > WOODS_TIME:
                    self.finish("woods")
                    return
            else:
                self.woods_t = max(0.0, self.woods_t - dt * 2.0)

        self._update_seat(dt)
        # the microwave, the TV, the attic window
        if self.microwave_t > 0:
            before = self.microwave_t
            self.microwave_t -= dt
            if before > 5.0 >= self.microwave_t:
                g.audio.play("far_steps", 0.9)
                g.audio.play("thump", 0.5)
                self._say("steps_above")
            if self.microwave_t <= 0:
                g.audio.play("ding", 0.8)
                self.food = "hot"
                self._say("dinner_hot")
        if self.tv_on > 0:
            before = self.tv_on
            watching = self.seat is not None and self.seat["kind"] == "sofa"
            if watching or not self._active("tv"):
                self.tv_on -= dt
            if self.night == 2 and before > 4.0 >= self.tv_on:
                self._say("tv_off")
                self.tv_on = 0.0
                self.complete("tv")
        if self.attic_glow > 0:
            self.attic_glow -= dt
            if self.attic_glow <= 0:
                self._say("attic_light_off")
            self._apply_lights()

        # night 1: the attic window lights up when you turn back toward the house from the bin
        # (the 30 s timer set at the bin is only the fallback for a player who never looks)
        if self.night == 1 and "attic_light" in self.timers and room == YARD_ID and p.position[2] > 24.0:
            eye = p.eye_position(g.time)
            to = np.array([10.0 - eye[0], 7.25 - eye[1], 15.96 - eye[2]], np.float32)
            if float(np.dot(to / max(float(np.linalg.norm(to)), 1e-6), p.front)) > 0.93:
                del self.timers["attic_light"]
                self._fire("attic_light")

        # the figure in the trees (night 2)
        f = self.figure
        f.update(dt)
        if f.visible and g.reading is None and "snap" not in self.flags:
            self.flags.add("snap")                          # you fold the letter... a twig snaps out there
            g.audio.play("far_steps", 0.6)
        if f.visible:
            self._figure_cover(dt, p.eye_position(g.time))
        if f.visible:
            eye = p.eye_position(g.time)
            to = np.array([f.x - eye[0], f.y + 1.6 - eye[1], f.z - eye[2]], np.float32)
            dist = float(np.linalg.norm(to))
            look = float(np.dot(to / max(dist, 1e-6), p.front))
            if look > 0.98 and dist < 45 and f.showing >= 1 and not f.duck:
                f.seen += dt
                if f.seen > 0.5 and not f.noticed:
                    f.noticed = True
                    g.audio.play("jumpscare", 0.35)
                    self._say("figure")
                    f.noticed_t = f.age
            if f.noticed and not f.duck and f.age - f.noticed_t > 0.9:
                f.duck = True                              # ...and he slides back behind the trunk
            if f.age > 75.0:
                f.hide()
        if "fired:figure" in self.flags and not f.visible and "watched" not in self.flags:    # ...then he texts you
            self.flags.add("watched")
            self._text_later("unknown" if "kitchen" in self.lit_rooms else "unknown_dark", 9.0)
        if self.ending is None and self.g.state == "playing":
            self._week_update(dt)

    def _fire(self, key):
        g = self.g
        if self._week_fire(key):
            return
        if key.startswith("text:"):
            self._text(key[5:])
        elif key == "attic_light":
            self.attic_glow = 7.0
            self._apply_lights()
            self._say("attic_light")
        elif key == "figure":
            self._hide_figure()
        elif key == "keys_gone":
            self._say("keys_gone")
        elif key == "hide_tip":
            self._say("hide_tip")
        elif key in ("he_wakes", "wake_anyway"):
            self._wake(chase=key == "he_wakes")

    def _hide_figure(self):
        """Put him behind a real tree on your way back to the house, with only a sliver of him showing."""
        p, f = self.g.player, self.figure
        eye = p.eye_position(0.0)
        px, pz = float(eye[0]), float(eye[2])

        def bearing(c):                                    # how far off the line back to the front door
            a = math.atan2(c.x - px, c.z - pz) - math.atan2(10.0 - px, 16.0 - pz)
            return abs((a + math.pi) % (2 * math.pi) - math.pi)
        trees = [c for c in self.sight.covers if c.kind == "trunk" and 8.0 < math.hypot(c.x - px, c.z - pz) < 26.0
                 and bearing(c) < 1.5]
        trees.sort(key=lambda c: bearing(c) + abs(math.hypot(c.x - px, c.z - pz) - 13.0) * 0.06)
        for c in trees[:30]:
            spot = self.sight.fit(c, eye, 0, "peek")
            if spot is None:
                continue
            (x, z), hid = spot
            f.show(x, 0.0, z, math.atan2(px - x, pz - z))
            f.hidden_at, f.check_t, f.duck = hid, 0.0, False
            return True
        f.hide()
        return False

    def _figure_cover(self, dt, eye):
        """He stays behind his tree: when you walk round so that more of him would show, he is gone, and
        watches from behind another one."""
        f = self.figure
        f.check_t -= dt
        if f.duck:
            hx, hz = f.hidden_at
            d = math.hypot(hx - f.x, hz - f.z)
            step = 1.3 * dt
            if d <= step:
                f.hide()
                self._say("figure_gone")
                return
            f.x += (hx - f.x) / d * step
            f.z += (hz - f.z) / d * step
            return
        if f.check_t > 0.0 or f.noticed:
            return
        f.check_t = 0.1
        vis, _ = self.sight.visible_from(eye, self.g.player.level, f.x, f.z, 0)
        f.showing = int(np.count_nonzero(vis))
        if not 1 <= f.showing <= 3:
            age, seen = f.age, 0.0
            if self._hide_figure():
                f.age, f.seen = age, seen

    def _wake(self, chase):
        g, k, p = self.g, self.g.killer, self.g.player
        if k.active:
            return
        k.wake()
        g.audio.play("jumpscare", 0.8)
        if chase:                                          # he was behind the boxes all along
            k.awareness = 1.0
            k.last_known = (float(p.position[0]), float(p.position[2]), p.level)
            self._say("he_wakes")
        else:
            g.audio.play("door_slam", 0.6)
            g.say("A DOOR SLAMS UPSTAIRS", 2.5)

    # ------------------------------------------------------------------ endings
    def finish(self, how):
        g = self.g
        self.ending = how
        self.ending_t = 0.0
        self.run["pet"] = self.pet_status(how)
        self.run["nights"] = max(self.run["nights"], FINALE - 1)
        evidence = bool(self.cams.watched or self.cams.placed)
        self.ending_key = "police_evidence" if how == "police" and evidence else how
        saves.save_state(EPISODE_ID, self.run_state(self.night))
        g.state = "victory"
        g.ending = how
        g.hiding = None
        g.fade, g.fade_target = 1.0, 1.0
        g.audio.play({"drive": "win", "police": "siren", "confront": "latch", "secret": "vent_breath"}
                     .get(how, "far_steps"), 0.6)
        saves.mark_finished(EPISODE_ID, how)

    def retry(self):
        self.begin(FINALE)

    # ------------------------------------------------------------------ rendering hooks
    def extra_draws(self, draws, t):
        """Add the episode's own objects and lights. draws: {bucket: draw}. Returns extra lights."""
        lights = []
        objs = self.figure.objects()
        if objs and self.figure.room in draws:
            draws[self.figure.room].dynamic += objs
        if "guest" in draws:                                # the guest bed's covers: made or slept in
            from ..homekit import bedding
            m = translate(GUEST_BED[0], C.LEVEL_Y[1], GUEST_BED[1])
            draws["guest"].dynamic += bedding(self.bed).objects("bed/" + self.bed, m)
        g = self.g
        if "dining" in draws and self.food is not None and (self.food == "eaten" or self.seat is not None):
            from .. import tableware
            s = self.seat
            left = 0.0 if self.food == "eaten" else 1.0 - (s["eat"] / EAT_TIME if s["kind"] == "dinner_seat" else 0.0)
            if self.food == "eaten" or s["kind"] == "dinner_seat":
                draws["dining"].dynamic += tableware.meal("soup" if self.night == 4 else "dinner", *MEAL_AT,
                                                          yaw=0.0, left=left)
        st, road_z = self.w.style, float(self.w.style.get("road_z", 46.0))
        if self.clerk is not None and YARD_ID in draws:
            cx, cz, cyaw = gas_station.clerk_pose(st, road_z)
            eye = g.player.position
            if math.hypot(float(eye[0]) - cx, float(eye[2]) - cz) < 45.0:    # (skinned: only when near)
                look = math.atan2(float(eye[0]) - cx, float(eye[2]) - cz) - cyaw
                look = (look + math.pi) % (2 * math.pi) - math.pi
                draws[YARD_ID].dynamic += self.clerk.render(cx, 0.0, cz, cyaw,
                                                            head_turn=max(-0.9, min(0.9, look)) * 0.8)
        if YARD_ID in draws:                                  # the arcade's attract screen and the poster
            ax, az = gas_station.to_world(gas_station.spec(st), road_z, *gas_station.ARCADE)
            eye = g.player.position
            if math.hypot(float(eye[0]) - ax, float(eye[2]) - az) < 16.0:
                d = self._arcade_data()
                draws[YARD_ID].dynamic += gas_station.arcade_objects(st, road_z, t, d["high_score"],
                                                                     d["record_poster"])
        if self.police_t is not None and self.police_t < 14.0 and YARD_ID in draws:
            red = int(t * 4.0) % 2 == 0                     # the police car's light bar, down the driveway
            col = (3.2, 0.25, 0.2) if red else (0.25, 0.45, 3.4)
            lights.append(SimpleNamespace(pos=np.array((10.0, 1.8, 33.0), np.float32),
                                          color=np.array(col, np.float32), room=YARD_ID, kind="flash",
                                          phase=0.0))
        if self.attic_glow > 0 and YARD_ID in draws:       # the attic window, seen from outside
            draws[YARD_ID].dynamic.append(_glow_box((10.0, 6.0 + 1.25, 15.96), (0.62, 0.66, 0.02),
                                                    (1.3, 0.95, 0.55)))
        if self.tv_on > 0 and self.power:
            flick = 0.7 + 0.3 * math.sin(t * 13.0) * math.sin(t * 5.3)
            col = (0.5 * flick, 0.65 * flick, 1.0 * flick) if self.tv_on > 4 else (0.8 * flick,) * 3
            if "living" in draws:
                draws["living"].dynamic += _tv_picture(t, static=self.tv_on <= 4 or self.night != 2)
            lights.append(SimpleNamespace(pos=np.array((1.7, 0.9, 10.6), np.float32),
                                          color=np.array(col, np.float32) * 1.6, room="living", kind="flash",
                                          phase=0.0))
        self._week_draws(draws, t, lights)
        return lights

    def loops(self):
        g = self.g
        out = {}
        if self.tv_on > 0 and self.power and g.current_room in ("living", "dining", "entrance"):
            out["tv_static"] = 0.5 if self.tv_on <= 4 or self.night != 2 else 0.25
        if self.microwave_t > 0 and g.current_room == "kitchen":
            out["microwave"] = 0.6
        if self.power and g.current_room == "kitchen":
            out["fridge_hum"] = 0.35
        if self.drive is not None:
            out.update(self.drive.loops())
        if self.fuel_t > 0:
            out["fuel_pump"] = 0.6
        if self.in_shop:
            out["fridge_hum"] = 0.3                          # the coolers
            out["gal_crt_hum"] = 0.12                        # the arcade cabinet's tube, always on
        if self.police_t is not None and self.police_t < 14.0:
            out["siren_loop"] = 0.15 + 0.55 * (1.0 - max(0.0, self.police_t) / 14.0)
        self._week_loops(out)
        return out

    # ------------------------------------------------------------------ HUD
    def draw_ui(self, ui):
        g = self.g
        cx, w, h = ui.width / 2, ui.width, ui.height
        if g.state in ("playing", "paused", "ending"):
            if g.hiding:
                from ..hud import _hiding_overlay
                _hiding_overlay(ui, g)
            size = 7 if g.prompt else 3
            ui.rect(cx - size / 2, h / 2 - size / 2, size, size, (1, 1, 1, 0.75 if g.prompt else 0.4))
            if g.prompt and g.reading is None:
                ui.text(g.prompt, cx, h / 2 + 40, 2, AMBER, "center")
            self._draw_tasks(ui)
            if g.hiding:
                bw = 260.0
                ui.rect(cx - bw / 2 - 2, h - 72, bw + 4, 14, (0, 0, 0, 0.6))
                ui.rect(cx - bw / 2, h - 70, bw * g.breath, 10,
                        (0.85, 0.15, 0.1, 0.95) if g.breath_lock > 0 else (0.7, 0.85, 1.0, 0.9))
                ui.text("HOLD SHIFT - HOLD YOUR BREATH", cx, h - 96, 2, DIM, "center")
            if self.subs and g.reading is None:
                line = self.subs[0][0]
                tw = ui.text_width(line, 2)
                ui.rect(cx - tw / 2 - 14, h - 150, tw + 28, 34, (0, 0, 0, 0.55))
                ui.text(line, cx, h - 140, 2, (0.95, 0.95, 0.9, 1.0), "center", upper=False)
            if g.message_left > 0:
                ui.text(g.message, cx, h - 196, 2, (1, 1, 1, min(1.0, g.message_left / 0.5)), "center")
            if self.popup and not self.phone_open:
                self._draw_popup(ui)
            if self.phone_open:
                self._draw_phone(ui)
            if self.fuel_t > 0:                               # the pump's display
                f = 1.0 - self.fuel_t / FUEL_TIME
                ui.text(f"PUMP 2    {f * 11.2:5.2f} GAL    ${f * 41.2:5.2f}", cx, h - 230, 2,
                        (0.45, 1.0, 0.55, 0.95), "center")
            if self.police_t is not None and self.police_t > 0:
                ui.text(f"POLICE  {int(self.police_t // 60)}:{int(self.police_t % 60):02d}", w - 24, 24, 2,
                        (0.6, 0.75, 1.0, 0.9), "right")
            if self.drive is not None and self.drive.t < 14.0 and self.drive.crank <= 0.0:
                a = min(1.0, 14.0 - self.drive.t)
                ui.text("W GAS   S BRAKE / REVERSE   A D STEER   MOUSE LOOK AROUND", cx, h - 40, 2,
                        (0.75, 0.75, 0.72, a * 0.9), "center")
            elif g.play_time < 10.0 and self.night == 1:
                a = min(1.0, 10.0 - g.play_time)
                ui.text("WASD MOVE   E USE   F PHONE LIGHT   TAB PHONE   V LISTEN   SHIFT RUN   C CROUCH", cx, h - 40, 2,
                        (0.75, 0.75, 0.72, a * 0.9), "center")
            self._week_ui(ui)
            if g.reading is not None:
                from ..hud import note_reader
                note_reader(ui, g.reading)
        if g.state == "paused":
            ui.rect(0, 0, w, h, (0, 0, 0, 0.72))
            ui.text("PAUSED", cx, 178, 7, WHITE, "center")              # (below the to-do list)
            ui.text(S.TITLE + "  -  " + S.NIGHT_CARDS[self.night][0], cx, 262, 2, DIM, "center")
            ui.text("P / ESC  RESUME", cx, 330, 3, AMBER, "center")
            ui.text("Q  QUIT TO MENU (PROGRESS IS SAVED PER NIGHT)", cx, 378, 2, DIM, "center")
            for i, line in enumerate(PAUSE_CONTROLS):              # (the hint at the start fades after 10 s)
                ui.text(line, cx, 450 + i * 26, 2, (0.75, 0.74, 0.7, 0.9), "center")
        if self.card is not None:
            title, sub, left, total = self.card
            a = min(1.0, left / 0.6, (total - left) / 0.5 + 0.3)
            ui.rect(0, 0, w, h, (0, 0, 0, min(1.0, left / 0.6)))
            ui.text(title, cx, h * 0.40, 7, (0.9, 0.88, 0.82, a), "center")
            ui.text(sub, cx, h * 0.40 + 90, 2, (0.7, 0.68, 0.64, a), "center")
        if g.state == "gameover":
            self._draw_caught(ui)
        if g.state == "victory" and self.ending:
            self._draw_ending(ui)

    def _draw_tasks(self, ui):
        tasks = self.todo()
        if not tasks:
            return
        x, y = 26, 26
        head = S.PROLOGUE_CARD[0] if self.night == 1 and "drive" not in self.done else S.NIGHT_CARDS[self.night][0]
        ui.text(head, x, y, 2, (0.75, 0.7, 0.62, 0.9))
        y += 28
        for tid, text, done in tasks[-4:]:
            col = (0.55, 0.55, 0.52, 0.65) if done else (0.95, 0.94, 0.9, 0.95)
            ui.rect(x, y + 4, 10, 10, (0.9, 0.9, 0.85, 0.7))
            if not done:
                ui.rect(x + 2, y + 6, 6, 6, (0.05, 0.05, 0.05, 0.9))
            ui.text(text, x + 20, y, 2, col, upper=False)
            if done:
                ui.rect(x + 18, y + 9, ui.text_width(text, 2) + 4, 2, col)
            y += 24

    def _draw_popup(self, ui):
        who, msg, left = self.popup
        a = min(1.0, left / 0.5, (7.0 - left) / 0.3 + 0.2)
        bw, x, y = 430.0, ui.width - 454.0, 70.0
        lines = __import__("game.font", fromlist=["wrap"]).wrap(msg, bw - 32, 2)[:6]
        bh = 50 + 22 * len(lines)
        ui.rect(x, y, bw, bh, (0.08, 0.09, 0.11, 0.88 * a))
        ui.rect(x, y, 4, bh, (0.35, 0.6, 1.0, a))
        ui.text(who.upper(), x + 16, y + 12, 2, (0.55, 0.75, 1.0, a))
        for i, line in enumerate(lines):
            ui.text(line, x + 16, y + 38 + i * 22, 2, (0.95, 0.95, 0.95, a), upper=False)
        if self.pending is not None:
            ui.text("TAB  REPLY", x + bw - 16, y + 12, 2, (0.95, 0.75, 0.35, a), "right")

    def _draw_phone(self, ui):
        from .. import font
        pw, ph = 380.0, 560.0
        x, y = ui.width - pw - 40, (ui.height - ph) / 2
        ui.rect(x - 8, y - 8, pw + 16, ph + 16, (0.02, 0.02, 0.02, 0.97))
        ui.rect(x, y, pw, ph, (0.07, 0.08, 0.1, 0.98))
        bars = "NO SERVICE" if self.night == FINALE and not self.power else "LTE"
        ui.text(self.clock(), x + 16, y + 12, 2, WHITE)
        ui.text(bars, x + pw - 16, y + 12, 2, DIM, "right")
        self._draw_phone_tabs(ui, x, y + 40, pw)
        if self.tab == 1:
            self._draw_cameras_tab(ui, x, y, pw, ph)
            ui.text("Q  NEXT TAB    TAB  CLOSE", x + pw / 2, y + ph - 30, 2, DIM, "center")
            return
        if self.tab == 2:
            self._draw_notes_tab(ui, x, y, pw, ph)
            ui.text("Q  NEXT TAB    TAB  CLOSE", x + pw / 2, y + ph - 30, 2, DIM, "center")
            return
        yy = y + 76
        if self.night == 2 and "list_text" in self.flags and "pay2" not in self.done:
            ui.text("DIANE'S LIST", x + 16, yy, 2, AMBER)       # ticked off as you take things
            yy += 24
            for k, gid in enumerate(gas_station.SHOPPING_LIST):
                got = gid in self.basket
                col = (0.5, 0.75, 0.5, 0.9) if got else WHITE
                ui.text(("[X] " if got else "[ ] ") + gas_station.GOODS[gid][0].lower(),
                        x + 16 + (k % 2) * 170, yy + (k // 2) * 20, 2, col, upper=False)
            yy += ((len(gas_station.SHOPPING_LIST) + 1) // 2) * 20 + 14
        ui.text("TO DO", x + 16, yy, 2, AMBER)
        yy += 26
        for tid, text, done in self.todo():
            if done:
                continue                                    # (the phone only lists what is left to do)
            for line in font.wrap("[ ] " + text, pw - 32, 2)[:2]:
                ui.text(line, x + 16, yy, 2, DIM if done else WHITE, upper=False)
                yy += 20
            yy += 4
        yy += 10
        ui.text("MESSAGES", x + 16, yy, 2, AMBER)
        yy += 26
        # reply buttons at the bottom when someone is waiting for an answer
        bottom = y + ph - 40
        opts = S.REPLIES.get(self.pending, []) if self.pending else []
        opt_lines = [font.wrap(f"{i + 1}  {t}", pw - 48, 2)[:2] for i, (t, _) in enumerate(opts)]
        opt_h = sum(len(l) * 19 + 14 for l in opt_lines)
        if opts:
            oy = bottom - opt_h - 22
            ui.text("REPLY  (PRESS 1-3)", x + 16, oy, 2, AMBER)
            oy += 22
            for lines in opt_lines:
                bh = len(lines) * 19 + 8
                ui.rect(x + 16, oy, pw - 32, bh, (0.16, 0.3, 0.55, 0.9))
                for k, line in enumerate(lines):
                    ui.text(line, x + 24, oy + 5 + k * 19, 2, WHITE, upper=False)
                oy += bh + 6
            bottom -= opt_h + 30
        # chat bubbles, newest at the bottom, as many as fit
        bubbles = []
        for who, msg in reversed(self.texts):
            mine = who == "You"
            lines = font.wrap(msg, pw - 110, 2)[:8]
            h = (0 if mine else 20) + len(lines) * 19 + 12
            bubbles.append((who, lines, mine, h))
        by = bottom
        for who, lines, mine, h in bubbles:
            if by - h < yy:
                break
            by -= h + 6
            bw = max(ui.text_width(l, 2) for l in lines) + 20
            bw = max(bw, ui.text_width(who.upper(), 2) + 20) if not mine else bw
            bx = x + pw - 16 - bw if mine else x + 16
            ui.rect(bx, by, bw, h, (0.2, 0.42, 0.85, 0.95) if mine else (0.17, 0.18, 0.21, 0.95))
            ty = by + 6
            if not mine:
                ui.text(who.upper(), bx + 10, ty, 2, (0.55, 0.75, 1.0, 1.0))
                ty += 20
            for line in lines:
                ui.text(line, bx + 10, ty, 2, WHITE, upper=False)
                ty += 19
        ui.text("Q  NEXT TAB    TAB  CLOSE", x + pw / 2, y + ph - 30, 2, DIM, "center")

    def _draw_caught(self, ui):
        g = self.g
        cx = ui.width / 2
        a = min(1.0, g.death_timer / 1.2)
        ui.rect(0, 0, ui.width, ui.height, (0.0, 0.0, 0.0, 0.85 * a))
        ui.text(S.CAUGHT[0], cx, 250, 7, (0.75, 0.08, 0.06, a), "center")
        ui.text(S.CAUGHT[1], cx, 345, 2, (0.8, 0.8, 0.78, a), "center", upper=False)
        if g.death_timer > 1.5:
            ui.text(S.CAUGHT_RETRY, cx, 430, 2, AMBER, "center")

    def _draw_ending(self, ui):
        g = self.g
        self.ending_t += g.dt
        cx = ui.width / 2
        title, lines = S.ENDINGS[self.ending_key or self.ending]
        lines = list(lines) + [S.EPILOGUE_PET[self.run.get("pet", "safe")]]
        found = len(self.sight.found)
        lines.append(S.SIGHTINGS_ALL if found >= self.sight.total else S.SIGHTINGS_LINE.format(n=found))
        ui.rect(0, 0, ui.width, ui.height, (0, 0, 0, 1.0))
        t = self.ending_t
        ui.text(title, cx, 90, 6, (0.9, 0.88, 0.82, min(1.0, t / 1.5)), "center")
        y = 180
        from .. import font
        for i, line in enumerate(lines):
            a = max(0.0, min(1.0, (t - 2.0 - i * 2.2) / 1.2))
            for part in font.wrap(line, min(900, ui.width - 120), 2):
                ui.text(part, cx, y, 2, (0.85, 0.84, 0.8, a), "center", upper=False)
                y += 24
            y += 14
        if t > 4.0 + len(lines) * 2.2:
            a = min(1.0, (t - 4.0 - len(lines) * 2.2) / 1.0)
            sx = cx - 260
            for k, (name, value) in enumerate(self.stats()):           # the stats screen
                ui.text(name, sx, y + 10 + k * 24, 2, (0.6, 0.6, 0.58, a))
                ui.text(value, sx + 520, y + 10 + k * 24, 2, (0.95, 0.9, 0.8, a), "right")
            ui.text("ENTER  BACK TO THE MENU", cx, ui.height - 70, 2, AMBER, "center")
            got = saves.endings(EPISODE_ID)
            hint = {"drive": "ANOTHER ENDING: CALL FOR HELP AND HIDE.",
                    "police": "ANOTHER ENDING: FIND YOUR KEYS IN THE ATTIC.",
                    "confront": "ANOTHER ENDING: FIND YOUR KEYS IN THE ATTIC - OR CALL FOR HELP AND HIDE.",
                    "secret": "YOU FOUND THE ROOM BEHIND THE WALL.",
                    "woods": "THE GOOD ENDINGS: YOUR CAR KEYS ARE IN THE ATTIC - OR CALL FOR HELP AND HIDE."}
            ui.text(f"ENDINGS FOUND  {len(got)} / 5      " + hint.get(self.ending, ""), cx, ui.height - 110, 2,
                    DIM, "center")


# ---------------------------------------------------------------------- the episode slot (game.use_episode)
def make_killer(world, nav):
    return Stalker(world, nav, world.L.KILLER_SPAWN)


Controller = HouseSitter
