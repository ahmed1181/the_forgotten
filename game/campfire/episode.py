"""THE LAST CAMPFIRE - Episode 3's controller: everything that is not the script.

The script itself is story.py: one Python generator per segment ("1", "1b", "2" ... "9b", endings "A".."E").
A generator yields what it waits for - a number (seconds), a function (until it is true) or None (a frame) -
and returns the id of the next segment. Starting a segment is a checkpoint; F6 jumps to any of them.

Modes (self.mode): play, dialogue, choice, page (a register page or a note held up), notebook, jump (F6),
paused, end. Pure game logic + UI; the 3D frame is drawn by render.CampRenderer from a View built in view().
"""
import math

import numpy as np

from .. import config as C
from .. import saves
from ..episodes import campfire_dialogue as S
from . import layout as L
from . import tents as TN
from . import terrain as T
from .activities import Canoe, Drive, Fishing
from .guest import Guest
from .pryce import Pryce
from .render import View, mix_env, sky

EP_ID = "campfire"
SEAT_EYE = 1.08                      # eye height sitting on a log
TENT_EYE = 0.42                      # propped on an elbow in the sleeping bag
FIRE_GROW = 0.07                     # fire size per second while it catches
STEP_SOUND = {"grass": "step_grass", "needles": "step_needles", "leaves": "step_leaves", "gravel": "step_gravel",
              "mud": "step_mud", "rock": "step_stone", "wood": "step_wood", "water": "step_mud", "dirt": "step_dirt",
              "metal": "step_stairs"}
TENTS = {"omar": L.TENT_OMAR, "tessa": L.TENT_TESSA, "leah": L.TENT_LEAH}


class NPC:
    """Omar or Tessa: walk a path, follow you, stand, sit, face someone."""

    def __init__(self, world, char, x, z, yaw=0.0):
        self.world, self.char = world, char
        self.x, self.z, self.yaw = x, z, yaw
        self.y = world.ground_y(x, z)
        self.path = []
        self.clip = "idle"
        self.visible = True
        self.moving = 0.0
        self.face = None
        self.blocked = 0.0                     # seconds without progress toward the current waypoint
        self.follow = None                     # (player, distance) or None
        self.speed = 1.5
        self.fixed_y = None                    # in the water, in the canoe: the height is given
        self.fx = (0.0, 0.0, 0.0)              # shader effects: wet, running, pallor
        self.flip = False                      # upside down (the snare)

    def walk(self, points, speed=1.5):
        self.path = [tuple(p) for p in points]
        self.blocked = 0.0
        self.speed = speed
        self.follow = None
        self.fixed_y = None
        self.clip = "idle"

    def place(self, x, z, yaw=None, clip="idle", y=None):
        self.x, self.z = x, z
        self.fixed_y = y
        self.y = self.world.ground_y(x, z) if y is None else y
        if yaw is not None:
            self.yaw = yaw
        self.path = []
        self.follow = None
        self.flip = False
        self.visible = True
        self.face = None
        self.clip = clip

    def _turn(self, want, dt, rate):
        da = (want - self.yaw + math.pi) % (2 * math.pi) - math.pi
        self.yaw += da * min(1.0, dt * rate)

    def _step(self, tx, tz, speed, dt):
        dx, dz = tx - self.x, tz - self.z
        d = math.hypot(dx, dz)
        if d < 1e-4:
            return d
        step = min(d, speed * dt)
        nx, nz, _ = self.world.collide(self.x + dx / d * step, self.z + dz / d * step, 0.28)
        self.moving = math.hypot(nx - self.x, nz - self.z) / max(dt, 1e-6)
        self.x, self.z = nx, nz
        self.y = self.world.ground_y(nx, nz, self.y)
        self._turn(math.atan2(dx, dz), dt, 6.0)
        self.blocked = self.blocked + dt if self.moving < 0.3 else 0.0
        return d

    def update(self, dt):
        self.moving = 0.0
        if self.path:
            d = self._step(*self.path[0], self.speed, dt)
            # a waypoint against a log, a rock or the fire pit cannot be reached: give it up rather
            # than walk on the spot forever
            if d < 0.3 or self.blocked > 1.0 or (d < 1.0 and self.blocked > 0.25):
                self.path.pop(0)
                self.blocked = 0.0
        elif self.follow is not None:
            p, dist = self.follow
            d = p.distance(self.x, self.z)
            if (d > 30.0 and p.view_angle(self.x, self.z) > 60.0) or self.blocked > 4.0:
                b = -p.flat_front                      # far behind and out of sight: catch up
                self.x, self.z, _ = self.world.collide(p.x + b[0] * dist * 1.6, p.z + b[2] * dist * 1.6, 0.3)
                self.y = self.world.ground_y(self.x, self.z)
                self.blocked = 0.0
            elif d > dist + (0.0 if self._going else 1.2):
                self._going = True
                self._step(p.x, p.z, self.speed if d < 9.0 else max(self.speed, 3.8), dt)
            else:
                self._going = False
                self._turn(math.atan2(p.x - self.x, p.z - self.z), dt, 3.0)
        elif self.face is not None:
            self._turn(math.atan2(self.face[0] - self.x, self.face[1] - self.z), dt, 3.0)
        if self.fixed_y is not None:
            self.y = self.fixed_y
        if self.char is not None and self.visible:
            self.char.update(dt, self.moving, clip=None if (self.path or self.moving > 0.3) else self.clip)

    _going = False

    def follow_player(self, p, dist=2.6, speed=2.3):
        self.path, self.face, self.fixed_y = [], None, None
        self.follow, self.speed = (p, dist), speed
        self.clip = "idle"


class Interact:
    __slots__ = ("id", "pos", "reach", "prompt", "hold", "cone", "fn", "keep", "glow")

    def __init__(self, id, pos, prompt, reach=2.6, hold=0.0, cone=None, fn=None, keep=False, glow=None):
        self.id, self.pos, self.prompt, self.reach, self.hold, self.cone = id, pos, prompt, reach, hold, cone
        self.fn, self.keep, self.glow = fn, keep, glow


class Campfire:
    """The episode controller (Game.state == "campfire" while it runs)."""

    def __init__(self, game):
        from .world import CampWorld
        self.g = game
        self.world = CampWorld()
        self.renderer = None
        self.loading_shown = False
        self.chars = {}
        try:
            from .. import characters
            if characters.available():
                self.chars = {"pryce": characters.Character("pryce", 1.86), "omar": characters.Character("omar", 1.80),
                              "tessa": characters.Character("tessa", 1.68)}
            # real character models where they exist (assets/models/characters/<name>/), else the mannequin
            for name, height in (("omar", 1.80), ("tessa", 1.68), ("pryce", 1.86)):
                if characters.ModelCharacter.available(name):
                    self.chars[name] = characters.ModelCharacter(name, height)
        except Exception as exc:                          # no character model: the story still plays
            print(f"[campfire] characters unavailable: {exc}")
        self.show_debug = False
        self.show_ai = False
        from .level import _have_model
        self.branches_model = _have_model("dry_branches_medium_01")
        self.rifle_model = _have_model("bolt_action_rifle_7_62")
        self.radio_model = _have_model("vintage_radio_transceiver")
        self.torch_model = _have_model("small_plastic_torch")
        self.seg = None                        # begin() starts a run (Game.start_campfire calls it)

    # ------------------------------------------------------------------ setup / checkpoints
    def begin(self, night=1):
        from .highlight import Highlight
        from .player import Player
        self.t = 0.0
        self.mode = "play"
        self.highlight = Highlight()           # the interaction highlight (focus glow, Q hint pulse)
        self.flags = set()
        self.wd = set()                        # wrong details found (1..12)
        self.notes = []                        # pages in the notebook
        self.stats = {"time": 0.0, "caught": 0}
        self.player = Player(self.world, L.START[0], L.START[1])
        self.mouse_prev = None
        self.jump_sel = 0
        self.guest = Guest(self.world)
        self.pryce = Pryce(self.world, self.chars.get("pryce"))
        self.omar = NPC(self.world, self.chars.get("omar"), *L.OMAR_ARRIVE)
        self.tessa = NPC(self.world, self.chars.get("tessa"), *L.TESSA_ARRIVE)
        self._paused_from = "play"
        self.ending = None
        self.end_t = 0.0
        seg = "1"
        if night >= 2:
            state = saves.load_state(EP_ID) or {}
            from . import story
            if state.get("seg") in story.SEGMENTS:
                seg = state["seg"]
                self.flags = set(state.get("flags", []))
                self.wd = set(int(i) for i in state.get("wd", []))
                self.notes = [k for k in state.get("notes", []) if isinstance(k, str)]
                self.stats["caught"] = int(state.get("caught", 0))
        self.start_segment(seg, save=False)

    def reset_scene(self):
        """Everything a segment sets up, back to nothing."""
        W = self.world
        self.dialog_queue = []
        self.g.dialogue.reset()
        self.mode = "play"
        self.choice, self.answer = None, None
        self.points = {}                       # id -> Interact
        self.used = set()
        self.page = None                       # (picture key, prompt) while mode == "page"
        self.obj = None                        # objective key (dialogue.OBJ)
        self.counters = []                     # [(label, have, need)]
        self.todo = []                         # extra objective lines [(text, done)]
        self.goal = None                       # (x, z, radius) the script waits for you to reach
        self.hold, self.hold_id, self.focus = 0.0, None, None
        self.control = "walk"                  # walk, seat, lie, none (+ an activity)
        self.activity = None
        self.seat = None
        self.tick = None                       # the script's per-frame function
        self.bark_q, self.bark, self.bark_t = [], None, 0.0
        self.caption, self.caption_t = "", 0.0
        self.hint, self.hint_t = "", 0.0
        self.clock = ""
        self.light = "off"                     # off, flash, lantern
        self.light_dead = 0.0                  # seconds the flashlight refuses to work
        self.flash_dir = None
        self.fire_lit = False
        self.fire_size = self.fire_target = 0.0
        self.fire_logs = 0                     # logs stacked on the fire (drawn)
        self.tent_up = {"omar": 1.0, "tessa": 1.0, "leah": 1.0}
        self.tent_doors = {"omar": 1.0, "tessa": 1.0, "leah": 1.0}     # 0 zipped .. 1 rolled down (tents.py)
        self.tent_lamps = {"omar": 0.0, "tessa": 0.0}
        self.sticks, self.wet_sticks = [], []
        self.carrying = 0
        self.props = {}                        # id -> model tuple (asset, x, y, z, yaw, scale[, emit, pitch])
        self.held = None                       # a thing in your hands: asset name
        self.figures = []                      # guests in the treeline: (x, z, strength)
        self.car_at = (L.CAR[0], W.ground_y(L.CAR[0], L.CAR[1]), L.CAR[1], L.CAR[2])
        self.canoe_at = (L.CANOE_SPOT[0], L.CANOE_SPOT[1], math.pi / 2)
        self.truck = True
        self.door_open = 0.0                   # the cabin door, eased
        self.door_target = 0.0
        self.door_locked = False
        W.extra_boxes.clear()
        self.flood = False
        self.hide_eye = (0.0, 0.0, 0.0)        # where you look out from
        self.hidden = False                    # in a hiding place
        self.breath = False
        self.grab = None                       # the hand at your ankle: progress 0..1
        self.env = sky("night")
        self.env_from, self.env_to, self.env_k, self.env_rate = self.env, self.env, 1.0, 1.0
        self.fov_kick = self.flash_white = 0.0
        self.shake = 0.0
        self.fade, self.fade_target = 1.0, 0.0
        self.dying = -1.0
        self.card = None                       # text over black: [lines]
        self.capture = None                    # ask render() for a photograph
        self.rifle = False
        self.music = None                      # a quiet loop: mus_cozy, mus_unease, mus_dawn
        self.eyes = False                      # the Guest's eyes shine
        self.p_hand = None
        self.run_t = 0.0
        self.guest.stop()
        self.player.frozen = self.player.allow_water = False
        for n in (self.omar, self.tessa):
            n.visible, n.fx, n.flip, n.fixed_y, n.follow, n.path, n.face = False, (0.0, 0.0, 0.0), False, None, None, [], None
            n.clip = "idle"
        self.pryce.hide()
        if hasattr(self.g.audio, "stop_loops"):
            self.g.audio.stop_loops()

    def start_segment(self, seg, save=True):
        from . import story
        self.seg = seg
        self.reset_scene()
        self.wait = None
        self.script = story.SEGMENTS[seg](self)
        if save and seg not in story.ENDINGS:
            saves.save_state(EP_ID, {"seg": seg, "flags": sorted(self.flags), "wd": sorted(self.wd), "notes": self.notes,
                                     "caught": self.stats["caught"]})
            saves.save_progress(EP_ID, 2)

    def checkpoint(self, seg):
        """Move the restart point on without restarting (the last hour of night 5)."""
        self.seg = seg
        saves.save_state(EP_ID, {"seg": seg, "flags": sorted(self.flags), "wd": sorted(self.wd), "notes": self.notes,
                                 "caught": self.stats["caught"]})

    def restart(self, message):
        """Caught: to black, then the segment again."""
        if self.dying >= 0.0:
            return
        self.dying = 0.0
        self.stats["caught"] += 1
        self.card = [message]
        self.guest.active = False
        self.sound("splash", 0.9)
        if self.g.settings.get("scare", "full") != "off":
            self.sound("stinger_low", 0.8)

    def finish(self, ending):
        self.ending = ending
        self.mode = "end"
        self.end_t = 0.0
        saves.mark_finished(EP_ID, ending)
        saves.clear_state(EP_ID)

    # ------------------------------------------------------------------ what the script calls
    def dialog(self, lines):
        d = self.g.dialogue
        if d.active or self.mode != "play":
            self.dialog_queue.append(lines)
            return
        self.mode = "dialogue"
        self.bark_q, self.bark = [], None

        def done():
            self.mode = "play"
            if self.dialog_queue:
                self.dialog(self.dialog_queue.pop(0))
        d.start(lines, on_done=done)

    @property
    def quiet(self):
        return self.mode == "play" and not self.g.dialogue.active and not self.dialog_queue

    def ask(self, key):
        q, options = S.CHOICES[key]
        self.mode = "choice"
        self.choice = [q, options, 0, key]
        self.answer = None

    def barks(self, key):
        self.bark_q += list(S.BARKS[key])

    def bark_lines(self, lines):
        self.bark_q += list(lines)

    def say(self, text, seconds=4.0):
        self.caption, self.caption_t = text, seconds

    def cap(self, key, seconds=3.0):
        """A sound caption (only with SOUND CAPTIONS on)."""
        if self.g.settings.get("captions"):
            self.say(S.CAPTIONS[key], seconds)

    def tip(self, key, seconds=8.0):
        self.hint, self.hint_t = S.HINTS[key], seconds

    def sound(self, name, vol=1.0, pan=None):
        if pan is None:
            self.g.audio.play(name, vol)
        else:
            self.g.audio.play_at(name, vol, max(-1.0, min(1.0, pan)))

    def sound_from(self, name, x, z, vol=1.0, reach=30.0):
        d = self.player.distance(x, z)
        self.sound(name, vol * max(0.05, 1.0 - d / reach), self.player.side_of(x, z))

    def add(self, id, pos, fn=None, prompt=None, reach=2.6, hold=0.0, cone=30.0, keep=False, glow=None):
        self.used.discard(id)
        if prompt is None:
            prompt = (L.interactable(id) or {}).get("prompt", id)
        self.points[id] = Interact(id, pos, prompt, reach, hold, cone, fn, keep, glow)

    def remove(self, *ids):
        for i in ids:
            self.points.pop(i, None)

    def wrong(self, n):
        """A wrong detail about Tessa goes into the notebook."""
        if n not in self.wd:
            self.wd.add(n)
            self.sound("pen_scratch", 0.5)
            self.say("Something about Tessa...  " + S.WRONG[n], 5.0)

    def keep_page(self, key):
        if key not in self.notes:
            self.notes.append(key)

    def show_page(self, key, prompt="Close"):
        self.page = (key, prompt)
        self.mode = "page"
        self.keep_page(key)
        self.sound("paper", 0.6)

    def set_sky(self, name, seconds=0.0):
        self.env_from, self.env_to, self.env_k = self.env, sky(name), 0.0
        self.env_rate = 1e9 if seconds <= 0.0 else 1.0 / seconds
        if seconds <= 0.0:
            self.env = self.env_to
            self.env_k = 1.0

    def light_fire(self, size=1.0, start=None):
        self.fire_lit = True
        self.fire_target = size
        self.fire_size = size if start is None else start

    def sit(self, yaw_to=None):
        x, z, _ = L.SEAT_N
        self.control = "seat"
        self.player.place(x, z)
        self.player.frozen = True
        fx, fz = yaw_to or L.FIRE
        self.player.face(fx, fz, self.world.fire[1] + 0.2)

    def stand(self):
        self.control = "walk"
        self.player.frozen = False

    def scare(self, sting=True):
        """The jolt: sound, a jerk of the view. SCARES reduced = no stinger, no jerk; off = nothing."""
        level = self.g.settings.get("scare", "full")
        if level == "full":
            if sting:
                self.sound("jumpscare", 0.9)
                self.sound("stinger_low", 1.0)
            self.fov_kick = 1.0
            self.shake = 1.0
        elif level == "reduced":
            self.fov_kick = 0.25
        self.sound("gasp", 0.5)

    @property
    def scare_hold(self):
        """How long a reveal stays on screen (longer when scares are reduced: dread, not a jolt)."""
        return 2.4 if self.g.settings.get("scare", "full") != "full" else 1.2

    def trail(self, name, points, shape="bare", stride=0.62, old=False):
        """Footprints along a path, pressed into the ground, as one model."""
        from . import kitparts as K
        src = K.parts(f"print_{shape}" + ("_old" if old else ""))
        tris, img, rough = src[0]
        rows, side = [], 1.0
        for (x0, z0), (x1, z1) in zip(points[:-1], points[1:]):
            d = math.hypot(x1 - x0, z1 - z0)
            n = max(1, int(d / stride))
            yaw = math.atan2(x1 - x0, z1 - z0)
            c, s = math.cos(yaw), math.sin(yaw)
            for i in range(n):
                t = i / n
                x = x0 + (x1 - x0) * t + c * 0.11 * side
                z = z0 + (z1 - z0) * t - s * 0.11 * side
                nrm = self.world.hf.normal_at(x, z)[0]
                y = self.world.ground_y(x, z) + 0.022
                q = tris.copy()
                lx, lz = tris[:, 0] * 1.15 * (1.0 if side > 0 else -1.0), tris[:, 2] * 1.15
                q[:, 0], q[:, 2] = c * lx + s * lz + x, -s * lx + c * lz + z
                q[:, 1] = y - ((q[:, 0] - x) * nrm[0] + (q[:, 2] - z) * nrm[2]) / max(nrm[1], 0.3)
                q[:, 3:6] = nrm
                rows.append(q)
                side = -side
        key = f"trail_{name}"
        K._parts[key] = [(np.concatenate(rows).astype(np.float32), img, rough)]
        if self.renderer is not None:
            self.renderer._model_cache.pop("kit:" + key, None)
        self.props[key] = ("kit:" + key, 0.0, 0.0, 0.0, 0.0, 1.0)

    def stand_by_fire(self, npc, seat=L.SEAT_W, clip="sit"):
        x, z, _ = seat
        fx, fz = L.FIRE
        npc.place(x, z, math.atan2(fx - x, fz - z), clip=clip)

    # ------------------------------------------------------------------ objectives and interactions
    def objective(self):
        return S.OBJ.get(self.obj, "") if self.obj else ""

    def interactables(self):
        return list(self.points.values())

    def counter(self):
        return self.counters[0] if self.counters else None

    def _find_focus(self):
        p = self.player
        e = self.eye()
        f = p.front
        best, best_score = None, 1e9
        for it in self.points.values():
            pos = it.pos() if callable(it.pos) else it.pos
            d = np.asarray(pos, float) - e
            dist = float(np.linalg.norm(d))
            if dist > it.reach or dist < 1e-6:
                continue
            ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(d / dist, f))))))
            if ang > it.cone:
                continue
            score = ang + dist * 2.0
            if score < best_score:
                best, best_score = it, score
        return best

    def use(self, iid):
        """An interaction happened (E, or a held E that ran out)."""
        it = self.points.get(iid)
        if it is None:
            return
        if not it.keep:
            self.points.pop(iid, None)
        self.used.add(iid)
        if it.fn is not None:
            it.fn()

    # ------------------------------------------------------------------ per frame
    def pause(self):
        if self.mode != "end":
            self._paused_from = self.mode if self.mode != "paused" else self._paused_from
            self.mode = "paused"

    def update(self, dt, inp):
        """Returns {loop: level} for the audio, or "menu" to leave the episode."""
        g = self.g
        self.t += dt
        if inp.get("fps"):
            self.show_debug = not self.show_debug
            g.show_fps = False
        if inp.get("stalker_debug"):
            self.show_ai = not self.show_ai
        if self.mode == "paused":
            if inp["pause"] or inp["back"]:
                self.mode = self._paused_from
                self.mouse_prev = None
            elif inp["quit_menu"]:
                return "menu"
            return {}
        if self.mode == "end":
            self.end_t += dt
            if self.end_t > 3.0 and (inp["confirm"] or inp["back"] or inp["use"]):
                return "menu"
            return {}
        if self.mode == "jump":
            self._jump_menu(inp)
            return {}
        if inp.get("jump"):
            self.mode, self.jump_sel = "jump", 0
            return {}
        if (inp["pause"] or inp["back"]) and self.mode in ("play", "dialogue", "choice"):
            self.pause()
            return {}
        self.stats["time"] += dt
        self._mouse()
        was = self.mode                              # the key that closes a box must not also use something
        if self.mode == "dialogue":
            g.dialogue.update(dt)
            if inp["advance"]:
                g.dialogue.advance()
        elif self.mode == "choice":
            self._update_choice(inp)
        elif self.mode == "page":
            if inp["use"] or inp["confirm"] or inp["back"]:
                self.mode, self.page = "play", None
                self.sound("paper", 0.4)
        elif self.mode == "notebook":
            if inp["phone"] or inp["back"] or inp["use"]:
                self.mode = "play"
        elif inp.get("phone"):
            self.mode = "notebook"
            self.sound("paper", 0.4)
        playing = self.mode == "play" and was == "play"
        if self.dying >= 0.0:
            self.dying += dt
            self.fade_target = 1.0
            if self.dying > 3.2:
                self.start_segment(self.seg, save=False)
                return {}
            playing = False
        self._move(dt, playing, inp)
        self._interact(dt, playing, inp)
        self._run_script(dt)
        if self.mode == "end":
            return {}
        if self.tick is not None and self.mode == "play" and self.dying < 0.0:
            self.tick(dt)
        self._people(dt)
        self._ease(dt)
        return self.loops()

    def _update_choice(self, inp):
        q, options, sel, key = self.choice
        pick = None
        if inp["up"]:
            self.choice[2] = (sel - 1) % len(options)
        if inp["down"]:
            self.choice[2] = (sel + 1) % len(options)
        for i, k in enumerate(("reply1", "reply2", "reply3")):
            if inp.get(k) and i < len(options):
                pick = i
        if pick is None and (inp["use"] or inp["confirm"]):
            pick = self.choice[2]
        if pick is not None:
            self.answer, self.choice, self.mode = pick, None, "play"

    def _jump_menu(self, inp):
        n = len(S.SEGMENTS)
        if inp["up"]:
            self.jump_sel = (self.jump_sel - 1) % n
        if inp["down"]:
            self.jump_sel = (self.jump_sel + 1) % n
        if inp.get("jump") or inp["back"]:
            self.mode = "play"
        elif inp["use"] or inp["confirm"]:
            self.start_segment(S.SEGMENTS[self.jump_sel][0])

    def _run_script(self, dt):
        """Advance the story generator past everything it is waiting for."""
        if self.script is None or self.mode in ("choice", "page", "notebook") or self.dying >= 0.0:
            return
        for _ in range(40):
            w = self.wait
            if isinstance(w, (int, float)) and not isinstance(w, bool):
                if self.mode == "play":
                    self.wait = w - dt
                    dt = 0.0
                if self.wait > 0.0:
                    return
            elif callable(w) and not w():
                return
            script = self.script
            try:
                self.wait = next(script)
            except StopIteration as stop:
                if self.script is script:
                    self.script = None
                    if stop.value:
                        self.start_segment(stop.value)
                return
            if self.script is not script or self.wait is None or self.mode in ("choice", "page"):
                return

    def _move(self, dt, playing, inp):
        g, p, keys = self.g, self.player, self.g.input
        fwd = side = 0.0
        if playing:
            fwd = (1.0 if keys.down(_key("W")) else 0.0) - (1.0 if keys.down(_key("S")) else 0.0)
            side = (1.0 if keys.down(_key("D")) else 0.0) - (1.0 if keys.down(_key("A")) else 0.0)
        self.breath = playing and keys.down(_key("SPACE"))
        a = self.activity
        if a is not None and a.kind in ("drive", "canoe"):
            if self.mode == "play" and not a.done:
                a.update(dt, fwd, side)
            p.speed = p.noise = 0.0
            p.events = []
            return
        if isinstance(a, Fishing) and self.mode == "play":
            a.update(dt)
        can = playing and self.control == "walk" and not p.frozen and self.grab is None
        run = can and keys.down(_key("LEFT_SHIFT"))
        crouch = can and (keys.down(_key("C")) or keys.down(_key("LEFT_CONTROL")))
        p.update(dt, fwd if can else 0.0, side if can else 0.0, run, crouch)
        for ev in p.events:
            if ev[0] == "step":
                dock = ev[1] == "wood" and p.y < 2.0               # hollow boards over the water
                g.audio.play("step_dock" if dock else STEP_SOUND.get(ev[1], "step_dirt"), 0.8 if p.mode != "crouch" else 0.4)
        if playing and inp["flash"] and a is None:
            order = ["off", "flash"] + (["lantern"] if "LANTERN" in self.flags else [])
            self.light = order[(order.index(self.light) + 1) % len(order)] if self.light in order else "off"
            self.sound("flashlight_click", 0.7)

    def _interact(self, dt, playing, inp):
        g = self.g
        if self.grab is not None:                        # the hand through the boards
            if self.mode == "play":
                if inp["use"]:
                    self.grab += 0.16
                if g.input.down(_key("E")):
                    self.grab += dt / 1.8
            return
        self.focus = self._find_focus() if playing else None
        self.highlight.update(dt, self.focus.id if self.focus is not None else None)
        if playing and inp.get("quit_menu") and self.obj:
            if self.highlight.pulse():                   # Q: the hint pulse
                self.sound("notice_tick", 0.25)
        if self.focus is not None and self.focus.hold > 0.0:
            if g.input.down(_key("E")):
                if self.hold_id != self.focus.id:
                    self.hold_id, self.hold = self.focus.id, 0.0
                self.hold += dt
                if self.hold >= self.focus.hold:
                    iid = self.focus.id
                    self.hold, self.hold_id = 0.0, None
                    self.use(iid)
            else:
                self.hold, self.hold_id = 0.0, None
        else:
            self.hold, self.hold_id = 0.0, None
            if self.focus is not None and inp["use"]:
                self.use(self.focus.id)

    def _people(self, dt):
        p = self.player
        self.pryce.update(dt, p, self.light == "flash", self.fire_size)
        self.omar.update(dt)
        self.tessa.update(dt)
        a = self.activity
        if isinstance(a, Canoe) and self.tessa.fixed_y is not None:
            x, z = a.seat()
            self.tessa.x, self.tessa.z, self.tessa.yaw = x, z, a.yaw
        if self.mode != "play" or self.dying >= 0.0:
            return
        gs = self.guest
        gs.update(dt, p, self.fire_size if self.fire_lit else 0.0, self.lantern_lit, self.hidden)
        for ev in gs.events:
            if ev[0] == "drip" and ev[1] > 0.02:
                self.sound("drip", ev[1], p.side_of(gs.x, gs.z))
                self.cap("drip_near" if ev[1] > 0.7 else "drip", 1.5)
            elif ev[0] == "chase":
                self.sound("stinger_low", 0.7)
            elif ev[0] == "caught":
                self.restart("The water is warm.")

    @property
    def lantern_lit(self):
        return self.light == "lantern"

    def _ease(self, dt):
        if self.fire_lit:
            k = FIRE_GROW if self.fire_target > self.fire_size else 0.05
            self.fire_size += max(-k * dt, min(k * dt, self.fire_target - self.fire_size))
        else:
            self.fire_size = 0.0
        if self.env_k < 1.0:
            self.env_k = min(1.0, self.env_k + dt * self.env_rate)
            self.env = mix_env(self.env_from, self.env_to, self.env_k)
        self.door_open += max(-1.6 * dt, min(1.6 * dt, self.door_target - self.door_open))
        x, y, z, w = self.world.level.cabin_door
        if self.door_open < 0.5:
            self.world.extra_boxes["door"] = (x + w / 2, z, w / 2, 0.06, 0.0)
        else:
            self.world.extra_boxes.pop("door", None)
        if self.flood:
            self.world.extra_boxes["flood"] = (L.BRIDGE_C + 2.0, L.road_z(L.BRIDGE_C), 6.0, 30.0, 0.0)
        self.light_dead = max(0.0, self.light_dead - dt)
        self.caption_t = max(0.0, self.caption_t - dt)
        self.hint_t = max(0.0, self.hint_t - dt)
        self.flash_white = max(0.0, self.flash_white - dt * 1.6)
        self.fov_kick = max(0.0, self.fov_kick - dt * 1.8)
        self.shake = max(0.0, self.shake - dt * 1.5)
        rate = 1.4 if self.fade_target > self.fade else 0.9
        self.fade += max(-rate * dt, min(rate * dt, self.fade_target - self.fade))
        if self.mode == "play":
            self.bark_t -= dt
            if self.bark_t <= 0.0:
                self.bark = self.bark_q.pop(0) if self.bark_q else None
                if self.bark is not None:
                    self.bark_t = 1.3 + 0.052 * len(self.bark[1])
                    if "walkie" in self.bark[0]:
                        self.sound("radio_static", 0.35)

    def _mouse(self):
        g = self.g
        if self.mouse_prev is None or g.mouse_prev is None:
            self.mouse_prev = g.cursor
            g.mouse_prev = g.cursor
        dx = g.cursor[0] - self.mouse_prev[0]
        dy = self.mouse_prev[1] - g.cursor[1]
        self.mouse_prev = g.cursor
        if self.mode in ("play", "dialogue", "choice") and (dx or dy):
            self.player.look(dx * g.sensitivity, dy * g.sensitivity)

    # ------------------------------------------------------------------ audio
    def loops(self):
        p = self.player
        d = p.distance(*L.FIRE)
        e = self.env
        day, rain = e.get("day", 0.0), e.get("rain", 0.0)
        out = {}
        if self.fire_lit and self.fire_size > 0.02:
            fire = min(1.0, self.fire_size) / (1.0 + max(0.0, d - 2.0) / 5.0)
            out["fire_crackle"] = fire
            if self.fire_size > 1.2:
                out["fire_big"] = fire * 0.6
        quiet = 0.35 if self.guest.state in ("hunt", "chase") or self.hidden else 1.0     # the insects stop
        drive = isinstance(self.activity, Drive)
        amb = (0.4 if self.control == "lie" or drive else 1.0) * quiet
        out["camp_amb"] = amb * (1.0 - day) * 0.9
        out["insects_night"] = amb * (1.0 - day) * (1.0 - e.get("dusk", 0.0)) * 0.7
        out["dusk_amb"] = amb * max(e.get("dusk", 0.0), day * (1.0 - rain) * (0.4 if e.get("wet", 0.0) > 0.2 else 1.0))
        if rain > 0.02:
            out["amb_rain"] = rain * 0.8
        elif day > 0.4:
            out["birds_day"] = amb * 0.8
        if self.grab is not None:
            out["underwater"] = 0.8
        music = self.music if self.guest.state not in ("hunt", "chase") and not self.hidden else None
        if music:
            out[music] = 0.55
        if drive:
            out.update(self.activity.loops())
        if self.control == "lie":
            out["tent_flap"] = 0.7
        if self.guest.state == "chase":
            out["heartbeat"] = 0.9
        elif self.hidden:
            out["heartbeat"] = 0.6
        lake = math.hypot((p.x - L.LAKE_C[0]) / L.LAKE_R[0], (p.z - L.LAKE_C[1]) / L.LAKE_R[1])
        if lake < 1.35:
            out["lake_lap"] = max(0.0, min(1.0, (1.35 - lake) * 3.0))
        if self.lantern_lit:
            out["lantern_hiss"] = 0.4
        if p.y > 25.0:
            out["wind"] = 0.8
        return out

    # ------------------------------------------------------------------ the frame
    def eye(self):
        p = self.player
        if self.activity is not None and hasattr(self.activity, "eye"):
            return self.activity.eye()
        if self.control == "seat":
            return np.array([p.x, p.y + SEAT_EYE, p.z])
        if self.control == "hide":
            return np.array(self.hide_eye, float)
        if self.control == "lie":
            return np.array([p.x, p.y + TENT_EYE, p.z])
        return p.eye

    def _hold(self, v, asset, right, down, ahead, scale=1.0, emit=None, yaw=0.0, pitch=0.0):
        """Something in your hands: (right, down, ahead) metres from the eye."""
        p = self.player
        d = p.front
        up = np.cross(p.right, d)
        c = v.eye + p.right * right - up * down + d * ahead
        a = math.atan2(d[0], d[2]) + yaw
        tilt = math.asin(max(-1.0, min(1.0, float(d[1]))))
        v.models.append((asset, float(c[0]), float(c[1]), float(c[2]), a, scale, emit,
                         (tilt if abs(yaw) > 2.5 else -tilt) + pitch))

    def view(self, fb_w, fb_h):
        p = self.player
        lv = self.world.level
        v = View()
        v.time = self.t
        v.eye = np.array(self.eye(), float)
        if self.shake > 0.0 and self.g.settings.get("shake", True):
            v.eye += np.array([math.sin(self.t * 61.0), math.sin(self.t * 53.0), 0.0]) * 0.02 * self.shake
        front = p.front
        v.target = v.eye + front
        v.fov = 60.0 + (4.0 if p.mode == "run" and p.speed > 3.0 else 0.0) - 6.0 * self.fov_kick
        e = v.env = self.env
        day = e.get("day", 0.0)
        v.porch_lantern = e.get("porch", 1.0)
        v.fire_size = self.fire_size if self.fire_lit else 0.0
        self._lights(v, p, lv, front, day)
        self._cast(v)
        self._scenery(v, lv, day)
        self._hands(v)
        v.glow = self._glow(v)
        a = self.activity
        cx, cz = L.CABIN
        v.indoors = isinstance(a, Drive) or (abs(p.x - cx) < 3.6 and abs(p.z - cz) < 2.9) or self.control == "lie" \
            or p.y > lv.tower_top - 1.0
        v.brightness = max(0.5, min(1.8, float(self.g.settings.get("brightness", 1.0))))
        v.exposure = e.get("exposure", 1.55) * (1.9 if self.control == "hide" else 1.0)     # eyes get used to the dark
        v.vignette = 0.55 - 0.3 * day
        v.grain = 0.035 - 0.015 * day
        v.aberration = 0.6 * self.fov_kick
        return v

    def _lights(self, v, p, lv, front, day):
        if self.flash_dir is None:
            self.flash_dir = front.copy()
        self.flash_dir += (front - self.flash_dir) * min(1.0, self.g.dt * 10.0)
        self.flash_dir /= max(np.linalg.norm(self.flash_dir), 1e-6)
        a = self.activity
        if isinstance(a, Drive):
            x, y, z = a.pos
            d = np.array([math.sin(a.yaw), -0.07, math.cos(a.yaw)])
            v.flash = (np.array([x, y + 0.75, z]) + d * 2.2, d / np.linalg.norm(d), 2.2)
        elif self.light == "flash" and self.light_dead <= 0.0 and self.control != "lie":
            v.flash = (v.eye + p.right * 0.16 - np.array([0.0, 0.14, 0.0]), self.flash_dir, 2.6)
            if self.torch_model:
                d = self.flash_dir
                c = v.eye + p.right * 0.17 + d * 0.3 - np.array([0.0, 0.2, 0.0])
                pitch = -math.asin(max(-1.0, min(1.0, float(d[1]))))
                yaw = math.atan2(d[0], d[2])
                v.models.append(("small_plastic_torch", float(c[0]), float(c[1]), float(c[2]), yaw, 1.0, None, pitch))
        lights = []
        pr = self.pryce
        if pr.visible and pr.lantern_level > 0.01:
            self.p_hand = pr.hand()
            lights.append((self.p_hand + np.array([0.0, -0.12, 0.0]), np.array([2.4, 1.35, 0.5]) * pr.lantern_level, 14.0))
        if self.lantern_lit:
            c = v.eye + p.right * 0.3 + p.flat_front * 0.45 - np.array([0.0, 0.45, 0.0])
            flick = 0.9 + 0.1 * math.sin(self.t * 9.0) * math.sin(self.t * 5.3)
            lights.append((c, np.array([2.6, 1.5, 0.6]) * flick, 12.0))
        for (tx, ty, tz, tyaw, kind), name in zip(lv.tents, ("omar", "tessa")):
            lamp = self.tent_lamps[name]                   # a friend reading by lantern
            if lamp > 0.01:
                lx, ly, lz = TN.lantern_local(kind)
                pos = (tx + math.sin(tyaw) * lz + math.cos(tyaw) * lx, ty + ly, tz + math.cos(tyaw) * lz - math.sin(tyaw) * lx)
                lights.append((np.array(pos), np.array([1.2, 0.72, 0.3]) * lamp, 7.0))
        k = 1.0 - 0.75 * day
        inside = 0.5 + 0.5 * (1.0 - day)
        cab = [(lv.lights["cabin_in"], (1.5 * inside, 0.95 * inside, 0.5 * inside), 7.0),
               (lv.lights["porch"], (1.5 * k, 0.85 * k, 0.35 * k), 9.0), (lv.lights["window"], (0.9 * k, 0.5 * k, 0.2 * k), 7.0)]
        cab.sort(key=lambda l: p.distance(l[0][0], l[0][2]))
        lights += [(np.asarray(pos), np.asarray(col), r) for pos, col, r in cab if p.distance(pos[0], pos[2]) < 70.0]
        v.lights = lights[:4]

    def _cast(self, v):
        """The people, the Guest, the figures in the trees."""
        pr = self.pryce
        if pr.visible and pr.char is not None:
            v.people.append((pr.char, pr.x, pr.y, pr.z, pr.yaw, {}))
        if pr.visible and pr.lantern_level > 0.01 and self.p_hand is not None:
            h, k = self.p_hand, pr.lantern_level
            v.models.append(("Lantern_01", h[0], h[1] - 0.33, h[2], pr.yaw, 1.35, (k, 0.6 * k, 0.25 * k)))
        if pr.visible and self.rifle and pr.char is not None:
            h = pr.hand() if pr.lantern_level < 0.01 else self.p_hand
            if self.rifle_model:
                v.models.append(("bolt_action_rifle_7_62", h[0], h[1] - 0.05, h[2], pr.yaw + math.pi / 2, 1.0, None))
            else:
                v.models.append(("kit:rifle", h[0], h[1], h[2], pr.yaw, 1.0, None, -0.1))
        for npc in (self.omar, self.tessa):
            if npc.visible and npc.char is not None:
                y = npc.y + (1.95 if npc.flip else 0.0)
                extra = {"fx": npc.fx}
                if npc.flip:
                    extra["flip"] = True
                v.people.append((npc.char, npc.x, y, npc.z, npc.yaw, extra))
                if npc is self.tessa and self.eyes:
                    c, s = math.cos(npc.yaw), math.sin(npc.yaw)
                    v.models.append(("kit:eyes", npc.x + s * 0.13, npc.y + 1.555, npc.z + c * 0.13, npc.yaw, 1.0, (0.9, 1.0, 0.6)))
        gs = self.guest
        if gs.visible:
            self._figure(v, gs.x, gs.y, gs.z, 1.0)
        for x, z, k in self.figures:
            self._figure(v, x, max(self.world.ground_y(x, z), -0.5), z, k)

    def _figure(self, v, x, y, z, k):
        yaw = math.atan2(v.eye[0] - x, v.eye[2] - z)
        v.models.append(("kit:guest", x, y - 0.05, z, yaw, 1.0, None))
        lit = 0.5 + 0.5 * (self.light == "flash" and self.player.view_angle(x, z) < 22.0)
        s, c = math.sin(yaw), math.cos(yaw)
        e = k * lit
        v.models.append(("kit:eyes", x + s * 0.1, y + 1.6, z + c * 0.1, yaw, 1.0, (0.7 * e, 0.8 * e, 0.5 * e)))

    def _scenery(self, v, lv, day):
        cy = lv.camp_y
        for name, (tx, ty, tz, tyaw, kind) in zip(("omar", "tessa"), lv.tents):
            v.tents.append((tx, ty, tz, tyaw, kind, self.tent_up[name], self.tent_doors[name], self.tent_lamps[name]))
        x, z, yaw = L.TENT_LEAH
        v.tents.append((x, cy - 0.02, z, yaw, 6, self.tent_up["leah"], self.tent_doors["leah"], 0.0))
        for sx, sz in self.sticks + self.wet_sticks:
            gy = self.world.ground_y(sx, sz)
            if self.branches_model:
                v.models.append(("dry_branches_medium_01", sx, gy - 0.02, sz, (sx * 7.1) % 3.1, 0.45, None))
            else:
                v.logs.append((sx, gy - 0.02, sz, 0.05, (sx * 7.1) % 3.1, 16.0))
        fx, fz = L.FIRE
        if self.fire_lit or self.fire_logs:
            for i in range(4):
                a = i * math.pi / 2 + 0.4
                v.logs.append((fx + math.cos(a) * 0.18, cy + 0.07, fz + math.sin(a) * 0.18, 0.09, a, 7.0))
            for i in range(min(5, self.fire_logs)):
                a = i * 1.3 + 1.0
                v.logs.append((fx + math.cos(a) * 0.22, cy + 0.19 + 0.05 * i, fz + math.sin(a) * 0.22, 0.1, a + 1.57, 6.0))
        # the cabin door, the register on its desk, the car, the pickup, the canoe, the radio
        dx, dy, dz, _ = lv.cabin_door
        v.models.append(("kit:cabin_door", dx, dy, dz, self.door_open * 1.75, 1.0, None))
        rx, ry, rz = lv.spots["register"]
        glow = 0.04 * (1.0 - day)
        v.models.append(("kit:register", rx, ry - 0.02, rz, -math.pi / 2, 0.85, (glow, glow * 0.8, glow * 0.6)))
        wx, wy, wz = lv.spots["tower_radio"]
        broken = "RADIO_SMASHED" in self.flags
        good = "vintage_radio_transceiver" if self.radio_model else "kit:radio_ok"
        v.models.append(("kit:radio_smashed" if broken else good, wx - 0.1, wy - 0.2, wz, math.pi / 2, 1.0, None))
        a = self.activity
        if isinstance(a, Drive):
            x, y, z = a.pos
            v.models.append(("kit:dash", x, y, z, a.yaw, 1.0, None))
        elif self.car_at is not None:
            v.car = self.car_at
        if self.truck and hasattr(lv, "truck"):
            tx, ty, tz, tyaw = lv.truck
            v.models.append(("truck", tx, ty, tz, tyaw, 0.82, None))
        if isinstance(a, Canoe):
            v.models.append(("kit:canoe", a.x, 0.02, a.z, a.yaw, 1.0, None))
        elif self.canoe_at is not None:
            x, z, yaw = self.canoe_at
            v.models.append(("kit:canoe", x, 0.03 + 0.02 * math.sin(self.t * 1.3), z, yaw, 1.0, None))
        if isinstance(a, Fishing) and a.state != "idle":
            x, z = a.float
            y = (-0.09 if a.state == "bite" else 0.0) + 0.012 * math.sin(self.t * 3.0)
            v.models.append(("kit:float", x, y, z, 0.0, 1.6, None))
        if self.flood:
            v.models.append(("kit:flood", L.BRIDGE_C, lv.bridge_y + 0.55 + 0.05 * math.sin(self.t), L.road_z(L.BRIDGE_C), 0.0, 1.0, None))
        v.models += [m if len(m) > 6 else (*m, None) for m in self.props.values()]
        if self.canoe_at is not None and "cooler" not in self.props:
            x, y, z = lv.spots["cooler"]
            v.models.append(("kit:cooler", x, y - 0.35, z, 0.6, 1.0, None))

    def _hands(self, v):
        a = self.activity
        day = self.env.get("day", 0.0)
        if self.lantern_lit:
            self._hold(v, "Lantern_01", 0.36, 0.55, 0.75, 1.1, (0.45, 0.26, 0.1))
        if isinstance(a, Fishing):
            self._hold(v, "kit:rod", 0.28, 0.75, 0.45, 1.0, None, pitch=0.75 - (0.15 if a.state == "bite" else 0.0))
        elif isinstance(a, Canoe):
            k = math.sin(a.stroke * math.pi * 2.0)
            self._hold(v, "kit:paddle", 0.42 * (1 if int(a.stroke) % 2 else -1), 0.75, 0.7, 1.0, None, pitch=0.55 + 0.35 * k)
        elif self.held:
            self._hold(v, *self.held)
        elif self.bark is not None and "walkie" in self.bark[0]:
            self._hold(v, "kit:walkie", -0.17, 0.13, 0.36, 1.0, (0.06, 0.06, 0.06), yaw=math.pi + 0.35)
        for i in range(self.carrying):
            f, r = self.player.flat_front, self.player.right
            c = v.eye + f * 0.42 + r * (0.05 * (i - 1)) + np.array([0.0, -0.62 + 0.07 * i, 0.0])
            v.logs.append((c[0], c[1], c[2], 0.09, math.radians(self.player.yaw) + 0.1 * i, 5.5))
        if self.mode == "page" and self.page:
            k = 0.10 + 0.05 * (1.0 - day)
            self._hold(v, "kit:page:" + self.page[0], 0.0, 0.0, 0.36, 1.0, (k, k, k), yaw=math.pi)

    def _glow(self, v):
        """What glows this frame (render._highlight): the focus and, during a hint pulse, every point in reach."""
        if self.mode != "play" or self.control == "lie":
            return []
        items = {}
        for iid, it in self.points.items():
            pos = it.pos() if callable(it.pos) else it.pos
            items[iid] = (*pos, True)
        out = []
        for iid, (k, xray) in self.highlight.strengths(items, tuple(v.eye), self.g.settings).items():
            d = self._glow_shape(iid, v)
            if d is not None:
                gain = float((L.interactable(iid) or {}).get("gain", 1.0))
                d.update(k=float(k) * gain, xray=bool(xray))
                out.append(d)
        return out

    def _glow_shape(self, iid, v):
        it = self.points.get(iid)
        if it is None:
            return None
        if it.glow is not None:                          # ("model", asset, x, y, z, yaw, scale) or ("kit", id)
            if it.glow[0] == "model":
                return {"kind": "model", "asset": it.glow[1], "m": (*it.glow[2:], 0.0)}
            return {"kind": "kit", "id": it.glow[1]}
        people = {"pryce": self.pryce.char, "omar": self.omar.char, "tessa": self.tessa.char}
        if iid in people:
            for i, person in enumerate(v.people):
                if person[0] is people[iid] and not person[5].get("flip"):
                    return {"kind": "person", "index": i}
            return None
        if iid.startswith("stick") or iid.startswith("wet"):
            x, y, z = it.pos
            sx, sz, gy = x, z, self.world.ground_y(x, z)
            yaw = (sx * 7.1) % 3.1
            if self.branches_model:
                return {"kind": "model", "asset": "dry_branches_medium_01", "m": (sx, gy - 0.02, sz, yaw, 0.45, 0.0)}
            return {"kind": "logs", "inst": [(sx, gy - 0.02, sz, 0.05, -yaw, 16.0, 0.0, 0.0)]}
        name = {"tentA": "leah", "tent": "leah", "tentB": "omar"}.get(iid)
        if name:
            x, z, yaw = TENTS[name]
            kind = 6 if name == "leah" else self.world.level.tents[0][4]
            return {"kind": "tent", "tent_kind": kind,
                    "inst": (x, self.world.level.camp_y - 0.02, z, 1.0, -yaw, 1.0, 0.0, max(0.05, self.tent_up[name]))}
        if iid == "register":
            x, y, z = self.world.level.spots["register"]
            return {"kind": "model", "asset": "kit:register", "m": (x, y - 0.02, z, -math.pi / 2, 0.85, 0.0)}
        if iid == "feed":
            iid = "fire"
        if iid in self.world.level.glow_boxes:
            return {"kind": "kit", "id": iid}
        if iid in self.props:
            m = self.props[iid]
            return {"kind": "model", "asset": m[0], "m": (m[1], m[2], m[3], m[4], m[5], 0.0)}
        return None

    def render(self, fb_w, fb_h):
        g = self.g
        from .render import CampRenderer
        tier = g.settings.get("quality", "medium")
        retro = bool(g.settings.get("ep3_retro", False))
        if self.renderer is None and not self.loading_shown:
            self.loading_shown = True                    # one frame of "Loading", then the slow part
            self._overlay(fb_w, fb_h, loading=True)
            return
        if self.renderer is None:
            self.renderer = CampRenderer(self.world, tier, retro)
            self.renderer.preload(self.chars.values())
        r = self.renderer
        r.configure(tier, retro, (fb_w, fb_h))
        if self.mode != "end" and self.fade < 0.999:
            v = self.view(fb_w, fb_h)
            r.render(v, fb_w, fb_h)
            if self.capture is not None:
                self._photograph(v, fb_w, fb_h)
        else:
            self._black(fb_w, fb_h)
        self._overlay(fb_w, fb_h)

    @staticmethod
    def _black(fb_w, fb_h):
        from OpenGL import GL as gl
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, fb_w, fb_h)
        gl.glClearColor(0.0, 0.0, 0.0, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

    def _overlay(self, fb_w, fb_h, loading=False):
        g = self.g
        if loading:
            self._black(fb_w, fb_h)
        ui_scale = fb_h / C.UI_HEIGHT
        ui_w = fb_w / ui_scale
        g.ui.begin(ui_w, C.UI_HEIGHT)
        from . import hud
        if loading:
            g.ui.text("Loading...", ui_w / 2 - 70, C.UI_HEIGHT / 2, 2, (0.8, 0.78, 0.7, 0.9), upper=False)
        else:
            hud.draw(g.ui, self, ui_w, C.UI_HEIGHT)
        old = g.renderer
        saved = (old.scene_size, old.brightness)
        old.scene_size, old.brightness = (0, 0), 1.0
        try:
            old.draw_overlay(ui_w, C.UI_HEIGHT, fb_w, fb_h, g.ui.array(), 0.0, 0.0, 0.0, self.t, None)
        finally:
            old.scene_size, old.brightness = saved

    def _photograph(self, v, w, h):
        """The instant camera: a square of the frame just drawn becomes a picture, Tessa's face smeared."""
        key, self.capture = self.capture, None
        try:
            from OpenGL import GL as gl
            from PIL import Image
            from . import kitparts as K
            data = gl.glReadPixels(0, 0, w, h, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
            img = np.frombuffer(bytes(data), np.uint8).reshape(h, w, 3)[::-1]
            s = int(min(w, h) * 0.72)
            x0, y0 = (w - s) // 2, (h - s) // 2
            shot = img[y0:y0 + s, x0:x0 + s].astype(np.float32)
            from .glkit import look_at, perspective
            vp = perspective(v.fov, w / h, 0.08, 500.0) @ look_at(v.eye, v.target)
            t = self.tessa
            q = vp @ np.array([t.x, t.y + 1.56, t.z, 1.0])
            if q[3] > 0.1:                                # drag a wet thumb across where her face is
                px = int((q[0] / q[3] * 0.5 + 0.5) * w) - x0
                py = int((0.5 - q[1] / q[3] * 0.5) * h) - y0
                r = max(6, int(0.17 / q[3] * h * 0.9))
                for _ in range(3):
                    for yy in range(max(0, py - r), min(s, py + r)):
                        a = max(0, px - r)
                        b = min(s, px + 2 * r)
                        if b - a > 4:
                            row = shot[yy, a:b].copy()
                            k = np.linspace(0.0, 1.0, b - a)[:, None]
                            blur = np.cumsum(row, 0) / np.arange(1, b - a + 1)[:, None]
                            shot[yy, a:b] = row * (1 - 0.85 * np.sin(k * np.pi)) + blur * 0.85 * np.sin(k * np.pi)
            shot = np.clip(shot * [1.08, 1.0, 0.86] + [10, 6, 2], 0, 255).astype(np.uint8)
            frame = Image.new("RGB", (352, 428), (236, 234, 226))
            frame.paste(Image.fromarray(shot).resize((304, 306)), (24, 24))
            K.set_picture(key, np.asarray(frame))
            K._parts.pop("page:" + key, None)
            if self.renderer is not None:
                self.renderer._model_cache.pop("kit:page:" + key, None)
        except Exception as exc:                          # no Pillow: a blank photo, the story goes on
            print(f"[campfire] photograph: {exc}")


def _key(name):
    import glfw
    return getattr(glfw, "KEY_" + name)


__all__ = ["Campfire", "NPC", "Interact", "Drive", "Canoe", "Fishing", "T"]
