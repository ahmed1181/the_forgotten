"""The cinematic demo: a hands-free tour of the game, made to be filmed.

F10 in the menu, or `py main.py --demo`. F10 or ESC stops it. Nothing the demo does is saved: progress and settings
go to a temporary folder while it runs and the player's own come back afterwards.

How it works: the real game keeps running (Game.update / Game.render), with scripted input instead of the keyboard.
Each Shot sets a scene up, then moves the camera every frame; this class adds the fades, title cards and captions.
To change the film, edit `script()` at the bottom.
"""
import math
import os
import shutil
import tempfile

import glfw
import numpy as np

from . import config as C
from . import saves
from .hud import UIBatch

FADE = 0.45                      # seconds a shot takes to fade in, and out again
WARM = 3                         # frames drawn under the black while a new scene settles
RED = (0.82, 0.10, 0.07)
PALE = (0.93, 0.91, 0.86)
DIM = (0.62, 0.61, 0.58)


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def mix(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def glide(points, u):
    """A smooth path through `points` (u from 0 to 1), slow at both ends."""
    if len(points) == 1:
        return points[0]
    p = np.asarray(points, float)
    s = ease(u) * (len(p) - 1)
    i = min(int(s), len(p) - 2)
    t = s - i
    a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]      # (Catmull-Rom)
    return tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))


class DemoInput:
    """Stands in for game.Input: the demo presses the keys; the real keyboard can only stop it."""

    def __init__(self, real):
        self.real = real
        self.just = {name: False for name in real.just}
        self.held = set()
        self.aim_held = False

    def update(self):
        self.real.update()
        for name in self.just:
            self.just[name] = False
        for name in ("fullscreen", "mute"):
            self.just[name] = self.real.just[name]

    def down(self, *keys):
        return any(k in self.held for k in keys)

    def stop_pressed(self):
        return self.real.just["demo"] or self.real.down(glfw.KEY_ESCAPE)


class Shot:
    """setup(demo) once, under black; frame(demo, u, dt) every frame after the game's own update (u = 0..1);
    keys = [(seconds, name)] pressed once each; hud: show the game's own HUD; end(demo) cleans up."""

    def __init__(self, seconds, setup=None, frame=None, caption="", keys=(), hud=False, end=None, title=None, sub="",
                 cut=False):
        self.seconds, self.setup, self.frame, self.caption = float(seconds), setup, frame, caption
        self.keys, self.hud, self.end, self.title, self.sub, self.cut = list(keys), hud, end, title, sub, cut


class Demo:
    def __init__(self, game):
        g = self.g = game
        self.ui = UIBatch()
        self.mem = {}                                  # a shot's own notes
        self._tmp = tempfile.mkdtemp(prefix="forgotten_demo_")
        self._env = {k: os.environ.get(k) for k in ("FORGOTTEN_SAVE_DIR", "FORGOTTEN_NO_DRIVE")}
        self._settings = dict(g.settings)
        os.environ["FORGOTTEN_SAVE_DIR"] = self._tmp
        os.environ.pop("FORGOTTEN_NO_DRIVE", None)
        if g.arcade is not None:
            g.arcade.data = saves.load_arcade()
        self.settings(retro=False, quality="medium", brightness=1.0, scare="full", highlight="subtle", ep3_retro=False,
                      shake=True, captions=False, mic=False, volume=max(0.8, float(g.settings.get("volume", 1.0))))
        self.input = DemoInput(g.input)
        g.input = self.input
        self.loads = [self._load_house, self._load_camp, self._load_camp, self._load_camp, self._load_arcade]
        self.loaded = 0
        self.shots = script()
        self.i, self.t, self.warm, self.done = -1, 0.0, 0, False
        self.shot = None

    # ------------------------------------------------------------------ settings
    def settings(self, **kw):
        """Change settings for the film, without touching the saved ones."""
        g = self.g
        g.settings.update(kw)
        C.MASTER_VOLUME = g._base_volume * g.settings["volume"]
        g.renderer.post_enabled = bool(g.settings["retro"])
        g._apply_graphics()

    @property
    def length(self):
        return sum(s.seconds for s in self.shots)

    @property
    def hide_hud(self):
        return self.shot is None or not self.shot.hud

    # ------------------------------------------------------------------ loading (under a black card)
    def _load_house(self):
        self.g.start_episode("house_sitter", 1)

    def _load_camp(self):
        g = self.g
        if g.state != "campfire":
            g.start_campfire(1)
        g.campfire.fade = 0.0                          # (the first frames build its renderer)

    def _load_arcade(self):
        g = self.g
        g.start_episode("house_sitter", 1)
        g.open_arcade()
        g.arcade.ensure_theme(g.arcade.theme)
        g.arcade.state, g.state = "off", "playing"

    # ------------------------------------------------------------------ the game calls these
    def before(self, dt):
        """Before Game's update: next shot, scripted keys. False = the demo is over."""
        if self.input.stop_pressed():
            return False
        if self.loaded < len(self.loads):
            if self.loaded >= 0 and self.warm > 1:     # (two frames of "Loading" first, so it is on screen)
                self.loads[self.loaded]()
                self.loaded += 1
            self.warm += 1
            return True
        if self.shot is None or self.t >= self.shot.seconds:
            if not self._next():
                return False
        if self.warm > 0:
            self.warm -= 1
            return True
        for at, name in list(self.shot.keys):
            if self.t >= at:
                self.shot.keys.remove((at, name))
                self.input.just[name] = True
        return True

    def after(self, dt):
        """After Game's update: the camera."""
        s = self.shot
        if s is None:
            return
        if s.frame is not None:
            s.frame(self, min(1.0, self.t / s.seconds), dt)
        if self.warm == 0:
            self.t += dt

    def _next(self):
        self._end_shot()
        self.i += 1
        if self.i >= len(self.shots):
            return False
        s = self.shot = self.shots[self.i]
        self.t, self.warm, self.mem = 0.0, WARM, {}
        if s.setup is not None:
            s.setup(self)
        if s.title:
            self.g.audio.play("stinger_low", 0.45)
        return True

    def _end_shot(self):
        s, self.shot = self.shot, None
        self.input.held.clear()
        self.input.aim_held = False
        if s is not None and s.end is not None:
            s.end(self)
        ep = self.g.campfire
        if ep is not None:
            ep.__dict__.pop("eye", None)
            ep.photo = False
        k = self.g.killer
        if k.__dict__.pop("update", None) is not None:
            k.reset()

    def finish(self):
        """Hand the game back exactly as it was."""
        if self.done:
            return
        self.done = True
        g = self.g
        self._end_shot()
        g.demo = None
        g.input = self.input.real
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self._tmp, ignore_errors=True)
        full = g.fullscreen
        g.settings.clear()
        g.settings.update(self._settings, fullscreen=full)
        C.MASTER_VOLUME = g._base_volume * g.settings["volume"]
        g.renderer.post_enabled = bool(g.settings["retro"])
        g._apply_graphics()
        if g.arcade is not None:
            g.arcade.data = saves.load_arcade()
        g.hiding = None
        g.use_episode("house_sitter")
        g.slots["house_sitter"].episode = None         # a fresh controller: no trace of the demo's nights
        g.use_episode("house_sitter")
        g.dialogue.reset()
        g.mouse_prev = None
        g.to_menu()

    # ------------------------------------------------------------------ drawn over the game's own frame
    def overlay(self):
        g = self.g
        fb_w, fb_h = glfw.get_framebuffer_size(g.window)
        if fb_w == 0 or fb_h == 0:
            return
        ui, h = self.ui, C.UI_HEIGHT
        w = fb_w * h / fb_h
        ui.begin(w, h)
        s = self.shot
        if s is None:
            ui.rect(0, 0, w, h, (0, 0, 0, 1.0))
            if self.loaded < len(self.loads):
                ui.text("Loading the demo...", w / 2, h / 2 - 10, 2, (*DIM, 0.9), "center", upper=False)
        elif s.title:
            self._card(ui, s, w, h)
        else:
            if not s.hud and g.state != "menu":        # cinema bars
                ui.rect(0, 0, w, 44, (0, 0, 0, 1.0))
                ui.rect(0, h - 44, w, 44, (0, 0, 0, 1.0))
            left = s.seconds - self.t
            if s.caption:
                a = max(0.0, min(1.0, (self.t - 0.35) / 0.4, left / 0.4))
                y = h - 33 if not s.hud and g.state != "menu" else 26
                tw = ui.text_width(s.caption, 2)
                if y < 100:                            # (over the picture: a dark box behind it)
                    ui.rect(w / 2 - tw / 2 - 16, y - 8, tw + 32, 36, (0, 0, 0, 0.66 * a))
                ui.text(s.caption, w / 2, y, 2, (*PALE, a), "center", upper=False)
            black = 1.0 if self.warm > 0 else max(0.0, 1.0 - self.t / FADE, 0.0 if s.cut else 1.0 - left / FADE)
            if black > 0.003:
                ui.rect(0, 0, w, h, (0, 0, 0, min(1.0, black)))
        if not ui.verts:
            return
        r = g.renderer
        saved = (r.scene_size, r.brightness)
        r.scene_size, r.brightness = (0, 0), 1.0
        try:
            r.draw_overlay(w, h, fb_w, fb_h, ui.array(), 0.0, 0.0, 0.0, g.time, None)
        finally:
            r.scene_size, r.brightness = saved

    def _card(self, ui, s, w, h):
        ui.rect(0, 0, w, h, (0, 0, 0, 1.0))
        a = max(0.0, min(1.0, self.t / 0.5, (s.seconds - self.t) / 0.5)) if self.warm == 0 else 0.0
        size = 7 if ui.text_width(s.title, 7) < w - 120 else 5
        ui.text(s.title, w / 2, h * 0.41, size, (*RED, a), "center")
        line = 340.0 * ease(self.t / max(0.1, s.seconds))
        ui.rect(w / 2 - line / 2, h * 0.41 + size * 11 + 10, line, 2, (*DIM, 0.7 * a))
        ui.text(s.sub, w / 2, h * 0.41 + size * 11 + 32, 2, (*PALE, a), "center", upper=False)

    # ------------------------------------------------------------------ Episode 1 helpers
    def house(self, night, station=False, lights=True, torch=False):
        """Start a night of Episode 1 with nothing going on. lights: True = all, or a set of rooms."""
        g = self.g
        g.start_episode("house_sitter", night)
        ep = g.episode
        if not station:
            ep.skip_drive()
        ep.card, ep.subs, ep.popup, ep.talk = None, [], None, None
        ep.timers.clear()
        ep.texts.clear()
        ep.pending = None
        ep.sight.cooldown = 1e9                        # the man in the woods only comes when the film wants him
        ep.power = True
        ep.lit_rooms = {r.id for r in g.world.room_list} if lights is True else set(lights or ())
        ep._apply_lights()
        g.flashlight_on = torch
        g.fade = g.fade_target = g.message_left = g.title_left = 0.0
        return ep

    def cam(self, eye, target):
        """Put the Episode 1 camera at `eye`, looking at `target`."""
        g, p = self.g, self.g.player
        x, y, z = eye
        dx, dy, dz = (b - a for a, b in zip(eye, target))
        p.position[:] = (x, y, z)
        p.level = -1 if y < -0.2 else 0 if y < 3.3 else 1 if y < 6.3 else 2
        if not (0.0 < x < 28.0 and 0.0 < z < 16.0):    # outside: a camera can fly
            p.level = 0
        p.foot_y = y - p.eye_h
        p.bob_amp, p.moving = 0.0, False
        p.yaw, p.pitch = math.degrees(math.atan2(dz, dx)), math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        p.refresh_direction()
        g.current_room = g.world.room_at(x, z, p.level)

    # ------------------------------------------------------------------ Episode 3 helpers
    def camp(self, sky="night", fire=1.0, light="off", friends=True, hud=False):
        """Lake Wren with nothing going on: no script, no objective."""
        from .campfire import layout as L
        g = self.g
        if g.state != "campfire":
            g.start_campfire(1)
        ep = g.campfire
        ep.reset_scene()
        ep.seg, ep.script, ep.wait = "demo", None, None
        ep.flags |= {"LANTERN"}
        ep.t = max(ep.t, 1.0)
        ep.set_sky(sky)
        ep.fade = ep.fade_target = 0.0
        ep.light, ep.photo = light, not hud
        if fire > 0.0:
            ep.light_fire(fire)
            ep.fire_logs = 3
        if friends:
            ep.stand_by_fire(ep.omar, L.SEAT_W)
            ep.stand_by_fire(ep.tessa, L.SEAT_E)
        return ep

    def fly(self, eye, target):
        """Put the Episode 3 camera at `eye`, looking at `target`."""
        ep = self.g.campfire
        p = ep.player
        e = np.array(eye, float)
        p.x, p.y, p.z = float(e[0]), float(e[1]) - 1.6, float(e[2])
        ep.eye = lambda: e
        dx, dy, dz = (b - a for a, b in zip(eye, target))
        p.yaw = math.degrees(math.atan2(dx, -dz)) % 360.0
        p.pitch = math.degrees(math.atan2(dy, max(1e-3, math.hypot(dx, dz))))
        p.speed = 0.0

    def ground(self, x, z):
        return self.g.campfire.world.ground_y(x, z)


# ====================================================================== the shots
def house_cam(eyes, targets):
    return lambda d, u, dt: d.cam(glide(eyes, u), glide(targets, u))


def camp_cam(eyes, targets):
    return lambda d, u, dt: d.fly(glide(eyes, u), glide(targets, u))


# ---- the menu
def menu(page="root"):
    def setup(d):
        saves._write("progress.json", {})              # (a clean menu: no CONTINUE row from the film itself)
        d.g.to_menu()
        d.g.fade = d.g.fade_target = 0.0
        d.g.menu.open(page)
    return setup


# ---- Episode 1
def station(d):
    d.house(1, station=True)


def drive_setup(d):
    ep = d.house(1, station=True, lights={"entrance", "kitchen", "living"})
    car, road = ep.w.car, float(ep.w.style.get("road_z", 46.0))
    car.park(-78.0, road + 1.45, math.pi / 2)
    ep._start_drive("arrive")
    ep.subs = []
    ep.drive.speed = 9.0


def drive_frame(d, u, dt):
    """Hold W and keep to the lane."""
    ep = d.g.episode
    car = ep.w.car
    off = (float(ep.w.style.get("road_z", 46.0)) + 1.45 - car.z) * 0.25 - math.cos(car.yaw) * 1.6
    d.input.held = {glfw.KEY_W} | ({glfw.KEY_D} if off > 0.06 else {glfw.KEY_A} if off < -0.06 else set())


def attic_frame(d, u, dt):
    """The house at night; then, for a few seconds, a light in the attic."""
    d.cam(glide([(15.5, 1.7, 35.0), (12.5, 1.65, 29.0)], u), glide([(10.0, 3.2, 16.0), (10.0, 5.6, 16.0)], u))
    ep = d.g.episode
    if u > 0.42 and "lit" not in d.mem:
        d.mem["lit"] = True
        ep.attic_glow = 60.0
        ep._apply_lights()
        d.g.audio.play("switch", 0.5)


def phone_setup(d):
    ep = d.house(2)
    d.cam((5.9, 1.65, 7.6), (2.6, 1.2, 4.2))
    ep._text("diane_hi")
    ep._text("mom")
    ep.pending = None


def phone_frame(d, u, dt):
    d.cam(glide([(5.9, 1.65, 7.6), (5.4, 1.65, 7.0)], u), (2.6, 1.2, 4.2))


def feed_setup(d):
    """The phone's CAMERAS tab: you, walking down the hall, on your own camera."""
    ep = d.house(5)
    c = ep.cams
    c.carrying = 3
    for m in ("hall", "kitchen", "upstairs"):
        if m not in c.placed:
            c.mount(m)
    c.view = c.placed_ids().index("hall")
    ep.phone_open, ep.tab, ep.feed_tex = True, 1, None
    ep.cat.place(3.2, 5.4, 0)


def feed_frame(d, u, dt):
    x, z = 10.0, 9.6 - 4.6 * u
    d.cam((x, 1.7, z), (x - 0.4, 1.55, z - 3.0))


def cat_setup(d):
    d.house(2).cat.place(10.0, 7.6, 0)


def cat_frame(d, u, dt):
    c = d.g.episode.cat
    c.timer = 5.0                                      # (she sits still for the camera)
    c.yaw = 0.9
    d.cam(glide([(10.9, 1.3, 10.4), (10.5, 0.7, 9.1)], u), (c.x, 0.25, c.z))


def storm_setup(d):
    ep = d.house(4, lights={"living", "entrance", "guest"})
    ep.storm = True


def storm_frame(d, u, dt):
    d.cam(glide([(14.6, 1.7, 27.6), (12.6, 1.7, 25.4)], u), (10.0, 3.4, 16.0))
    for at in (0.25, 0.33, 0.7):
        if u > at and at not in d.mem:
            d.mem[at] = True
            d.g.episode._thunder(close=True)


def watcher_setup(d):
    """Night 3: somebody in the attic window."""
    ep = d.house(3, lights={"entrance", "attic"})
    ep._figure_cover = lambda dt, eye: None            # the film decides when he goes
    ep.figure.show(10.2, 6.5, 15.55, 0.0, room="attic")  # (raised: seen from below, over the sill)


def watcher_frame(d, u, dt):
    """Slowly up the dark house. When you look properly, the light goes out."""
    d.cam(glide([(11.5, 1.65, 28.0), (10.8, 1.65, 25.0)], u), glide([(10.0, 1.6, 16.0), (10.0, 4.2, 16.0), (10.0, 7.2, 16.0)], u * 1.25))
    d.g.fov = 60.0 - 34.0 * ease((u - 0.35) / 0.4)
    if u > 0.86 and "out" not in d.mem:
        d.mem["out"] = True
        ep = d.g.episode
        ep.lit_rooms.discard("attic")
        ep.toggle_room("entrance")
        ep.figure.hide()


def watcher_end(d):
    d.g.episode.figure.hide()
    d.g.episode.__dict__.pop("_figure_cover", None)


def under_bed(d):
    """Under the bed upstairs while he walks in and looks for you."""
    g = d.g
    ep = d.house(5, lights={"uphall", "master"})
    for door in g.world.doors:
        if door.id == "up_master":
            door.locked = False
            door.target = door.angle = 1.5
    k = g.killer
    k.wake()
    k.state, k.level, k.foot_y = "search", 1, C.LEVEL_Y[1]
    k.x, k.z, k.yaw = WALK_IN[0][0], WALK_IN[0][1], math.pi / 2
    k.update = lambda dt, view: []                     # the film walks him, not the AI
    spot = next(h for h in g.world.hide_spots if h.kind == "bed" and h.room == "master")
    g._enter_hide(spot)
    g.message_left = 0.0
    d.mem["yaw"] = spot.yaw + 24.0


WALK_IN = [(16.4, 9.2), (18.0, 8.2), (18.75, 6.6), (18.75, 4.9)]


def under_bed_frame(d, u, dt):
    g, k = d.g, d.g.killer
    was = (k.x, k.z)
    if u < 0.72:
        s = min(0.999, u / 0.72) * (len(WALK_IN) - 1)
        i = int(s)
        (x0, z0), (x1, z1) = WALK_IN[i], WALK_IN[i + 1]
        k.x, k.z = x0 + (x1 - x0) * (s - i), z0 + (z1 - z0) * (s - i)
        k.yaw = math.atan2(x1 - x0, z1 - z0)
    else:                                              # he turns to the bed
        k.yaw += ((-math.pi / 2 - k.yaw + math.pi) % (2 * math.pi) - math.pi) * min(1.0, dt * 2.5)
    k.room = g.world.room_at(k.x, k.z, 1)
    step = math.hypot(k.x - was[0], k.z - was[1])
    if getattr(k, "body", None) is not None:
        k.body.update(dt, step / max(dt, 1e-4))
    d.mem["step"] = d.mem.get("step", 0.0) + step
    if d.mem["step"] > 0.75:
        d.mem["step"] = 0.0
        g.audio.play("killer_step", 0.9)
    d.input.held = {glfw.KEY_LEFT_SHIFT} if 0.45 < u < 0.97 else set()
    p = g.player
    if g.hiding is not None:                           # your eyes follow his boots
        want = math.degrees(math.atan2(k.z - float(p.position[2]), k.x - float(p.position[0])))
        d.mem["yaw"] += (want - d.mem["yaw"]) * min(1.0, dt * 3.0)
        off = (d.mem["yaw"] - g.hiding.yaw + 180.0) % 360.0 - 180.0
        p.yaw, p.pitch = g.hiding.yaw + max(-34.0, min(34.0, off)), 1.0
        p.refresh_direction()
    if u > 0.965 and "cut" not in d.mem:
        d.mem["cut"] = True
        g.audio.play("jumpscare", 0.9)

# ---- LAST ROUND
def arcade(level):
    def setup(d):
        g = d.g
        d.house(1, station=True)
        g.open_arcade()
        g.arcade.start_level(level)
    return setup


def arcade_end(d):
    g = d.g
    g.arcade.state, g.state = "off", "playing"


def arcade_frame(d, u, dt):
    """A fair player: swing to the nearest target, steady, squeeze."""
    gal = d.g.arcade
    d.input.aim_held = u > 0.3
    if gal.state != "playing":
        return
    eye, _ = gal.camera()
    best = None
    for t in gal.targets:
        if t.required and not t.cleared and t.hittable():
            dx, dy, dz = t.x - gal.drift(t.z) - eye[0], t.y - eye[1], t.z - eye[2]
            yaw, pitch = math.degrees(math.atan2(dx, -dz)), math.degrees(math.atan2(dy, math.hypot(dx, dz)))
            far = math.hypot(yaw - gal.aim[0], pitch - gal.aim[1])
            if best is None or far < best[0]:
                best = (far, yaw, pitch)
    if best is None:
        return
    k = min(1.0, dt * 7.0)
    gal.aim[0] += (best[1] - gal.aim[0]) * k
    gal.aim[1] += (best[2] - gal.aim[1]) * k
    d.mem["wait"] = d.mem.get("wait", 0.6) - dt
    if d.mem["wait"] <= 0.0 and math.hypot(best[1] - gal.aim[0], best[2] - gal.aim[1]) < 0.5:
        d.mem["wait"] = 0.5
        gal._fire()


# ---- Episode 3
def camp(sky="night", fire=1.0, **kw):
    return lambda d: d.camp(sky, fire, **kw) and None


def canoe_setup(d):
    from .campfire import layout as L
    from .campfire.activities import Canoe
    ep = d.camp("morning", 0.0, friends=False)
    cx, cz = L.CANOE_SPOT
    ep.activity = Canoe(ep, cx + 8.0, cz + 2.8, math.pi / 2, L.CANOE_LAND, 7.0)
    ep.activity.v = 2.4
    ep.tessa.place(cx, cz, 0.0, clip="sit", y=-0.12)


def canoe_frame(d, u, dt):
    d.input.held = {glfw.KEY_W}
    p = d.g.campfire.player
    p.yaw = 90.0 + 10.0 * math.sin(u * 3.0)
    p.pitch = -5.0 + 5.0 * u


def tower_frame(d, u, dt):
    from .campfire import layout as L
    tx, tz = L.TOWER
    g0 = d.ground(tx, tz)
    d.fly(glide([(tx + 12.0, g0 + 1.8, tz - 17.0), (tx + 9.0, g0 + 2.4, tz - 13.0)], u),
          glide([(tx, g0 + 2.0, tz), (tx, g0 + 9.0, tz), (tx, g0 + 15.0, tz)], u))


def tower_top_frame(d, u, dt):
    from .campfire import layout as L
    tx, tz = L.TOWER
    y = d.g.campfire.world.level.tower_top + 1.65
    d.fly((tx + 1.7, y, tz - 0.4), glide([(-70.0, 4.0, 60.0), (40.0, 6.0, 95.0)], u))


def dinner_setup(d):
    """Sitting at the fire with your friends: the visual-novel dialogue box."""
    from .episodes import campfire_dialogue as S
    ep = d.camp("night", 1.1, hud=True)
    ep.sit()
    ep.dialog(S.SCENES["1.dinner"][:3])


def branches_setup(d):
    """Looking for firewood: what you look at glows; Q makes everything useful glow for a moment."""
    from .campfire import layout as L
    ep = d.camp("dusk", 0.0, friends=True, hud=True)
    ep.sticks = list(L.STICKS)
    ep.obj = "branches"
    ep.counters = [("Dry branches", 2, 6)]
    for i, (x, z) in enumerate(ep.sticks):
        ep.add(f"stick{i}", (x, ep.world.ground_y(x, z) + 0.05, z), reach=2.5, cone=18)


def branches_frame(d, u, dt):
    from .campfire import layout as L
    sx, sz = L.STICKS[1]
    y = d.ground(sx, sz)
    k = ease(u)
    x, z = sx + 3.6 - 2.2 * k, sz + 3.4 - 2.2 * k
    d.fly((x, d.ground(x, z) + 1.55, z), (sx, y + 0.1 + 0.5 * (1.0 - k), sz))


SKIES = [("morning", 0.0), ("rain", 0.22), ("fog", 0.45), ("sunset", 0.65), ("night", 0.83)]


def weather_frame(d, u, dt):
    ep = d.g.campfire
    for i, (name, at) in enumerate(SKIES):
        if u >= at and d.mem.get("sky", -1) < i:
            d.mem["sky"] = i
            ep.set_sky(name, 0.0 if i == 0 else 1.1)
    d.fly(glide([(-57.0, 3.4, 92.0), (-59.5, 3.1, 89.5)], u), (-72.0, 2.2, 82.0))


def tracks_setup(d):
    ep = d.camp("night", 0.0, light="flash", friends=False)
    ep.trail("demo", [(-95.0, -11.0), (-89.0, 4.0), (-83.5, 13.0)], "bare", 0.62)


def tracks_frame(d, u, dt):
    """Barefoot prints on the trail. The flashlight dies. It comes back."""
    ep = d.g.campfire
    k = ease(min(1.0, u / 0.6))
    x, z = -94.0 + 3.6 * k, -10.0 + 8.6 * k
    y = d.ground(x, z)
    fx, fz = -85.0, 11.2
    look = ease((u - 0.36) / 0.22)
    d.fly((x, y + 1.6, z), mix((x + 1.3, y + 0.1, z + 3.0), (fx, d.ground(fx, fz) + 1.3, fz), look))
    if u > 0.52:
        ep.figures = [(fx, fz, 0.8)]
    if u > 0.68 and "off" not in d.mem:
        d.mem["off"] = True
        ep.light_dead = 1.0
        ep.sound("flashlight_click", 0.8)
    if "off" in d.mem and ep.light_dead <= 0.0:
        nx, nz = x + (fx - x) * 0.22, z + (fz - z) * 0.22
        ep.figures = [(nx, nz, 1.0)]
        if "near" not in d.mem:
            d.mem["near"] = True
            ep.scare()


def pipe_setup(d):
    """Hiding in the drain pipe, holding your breath."""
    from .campfire import layout as L
    ep = d.camp("night", 0.0, friends=False, hud=True)
    x, z = L.CULVERT
    gy = d.ground(x, z)
    ep.player.place(x + 0.6, z)
    ep.player.face(x + 10.0, z)
    ep.player.pitch, ep.player.frozen = 0.0, True
    ep.control, ep.hidden, ep.obj = "hide", True, "breath"
    ep.hide_eye = (x + 0.5, gy + 0.6, z)


def pipe_frame(d, u, dt):
    ep = d.g.campfire
    d.input.held = {glfw.KEY_SPACE} if u > 0.25 else set()
    d.mem["n"] = d.mem.get("n", 0.0) + dt
    if d.mem["n"] > 0.8:
        d.mem["n"] = 0.0
        ep.sound("drip", min(1.0, 0.3 + u), 0.6 - 0.8 * u)
        ep.sound("step_gravel", 0.2 + 0.5 * u, 0.5 - 0.6 * u)


def tier(name, retro=False):
    def setup(d):
        d.settings(quality=name, ep3_retro=retro)
        d.camp("night", 1.1)
    return setup


def tier_end(d):
    d.settings(quality="medium", ep3_retro=False)


TIER_CAM = camp_cam([(-65.8, 2.7, 89.0), (-66.3, 2.6, 88.6)], [(-70.6, 2.1, 83.4)])


def script():
    """The whole film, in order."""
    out = [
        Shot(3.4, title="THE FORGOTTEN", sub="A first-person horror game in Python and OpenGL"),
        Shot(4.2, menu(), caption="Three stories in one: two episodes and an arcade game"),
        Shot(4.2, menu("episodes"), keys=[(1.9, "down")]),

        Shot(2.8, title="Episode 1 - The House-Sitter", sub="Seven nights. A house in the woods. Nobody else has a key."),
        Shot(5.0, station, house_cam([(-131.0, 2.6, 46.5), (-126.0, 2.2, 50.0)], [(-120.0, 1.8, 60.0)]),
             caption="The last gas station before the woods"),
        Shot(4.2, station, house_cam([(-118.2, 1.62, 63.6), (-120.0, 1.6, 64.6)], [(-123.2, 1.4, 67.6)]),
             caption="Shop, refuel, talk to the clerk"),
        Shot(6.0, drive_setup, drive_frame, caption="Drive yourself there"),
        Shot(6.0, lambda d: d.house(1, lights={"entrance"}), attic_frame, caption="You are supposed to be alone"),
        Shot(4.6, lambda d: d.house(2), house_cam([(6.3, 1.6, 10.2), (5.2, 1.5, 14.6)], [(2.0, 0.9, 9.8), (1.6, 0.9, 13.0)]),
             caption="A whole house to explore, cellar to attic"),
        Shot(3.8, cat_setup, cat_frame, caption="Biscuit the cat. Feed her. Keep her safe."),
        Shot(4.4, phone_setup, phone_frame, caption="Your phone: tasks, messages, notes", keys=[(0.7, "phone")], hud=True),
        Shot(6.0, feed_setup, feed_frame, caption="Home cameras with a live feed - that is you", hud=True),
        Shot(4.4, storm_setup, storm_frame, caption="Seven nights, and the weather turns"),
        Shot(5.6, watcher_setup, watcher_frame, caption="Sometimes he lets you see him", end=watcher_end),
        Shot(7.5, under_bed, under_bed_frame, caption="Hide. Hold your breath.", hud=True, cut=True),

        Shot(2.6, title="LAST ROUND", sub="A 30-level arcade shooter, inside the gas station"),
        Shot(3.4, station, house_cam([(-121.6, 1.55, 66.0), (-123.0, 1.5, 64.7)], [(-123.6, 1.25, 62.5)]),
             caption="Two playable cabinets: LAST ROUND and SKY CANYON"),
        Shot(5.0, arcade(3), arcade_frame, caption="While you play, the night waits", hud=True, end=arcade_end),
        Shot(5.0, arcade(14), arcade_frame, hud=True, end=arcade_end),

        Shot(2.8, title="Episode 3 - The Last Campfire", sub="Five nights at Lake Wren. Nobody goes in the lake after dark."),
        Shot(5.4, camp("dusk", 1.0), camp_cam([(-40.0, 1.9, 102.0), (-52.0, 2.7, 94.0)], [(-70.0, 2.6, 84.5)]),
             caption="Lake Wren: an open campground, built in code"),
        Shot(5.4, camp("night", 1.1), camp_cam([(-65.6, 2.9, 89.2), (-68.4, 2.8, 90.0), (-71.6, 2.7, 89.4)], [(-70.0, 2.2, 83.4)]),
             caption="Your friends, Omar and Tessa"),
        Shot(6.0, dinner_setup, keys=[(2.9, "advance")], hud=True),
        Shot(5.0, branches_setup, branches_frame, caption="What you can use glows softly", keys=[(2.6, "quit_menu")], hud=True),
        Shot(5.0, canoe_setup, canoe_frame, caption="Take the canoe to Wren Island"),
        Shot(4.4, camp("evening", 0.0, friends=False), tower_frame, caption="Climb the fire tower"),
        Shot(4.0, camp("evening", 1.0, friends=False), tower_top_frame),
        Shot(8.5, camp("morning", 0.9), weather_frame, caption="Day, rain, fog, sunset, night"),
        Shot(4.4, pipe_setup, pipe_frame, caption="It hunts by sound", hud=True),
        Shot(7.6, tracks_setup, tracks_frame, caption="Follow the footprints", cut=True),

        Shot(2.4, title="Made for your machine", sub="Four quality levels, two looks, and settings for everyone"),
        Shot(6.2, menu("settings"), keys=[(0.9, "down"), (1.3, "down"), (2.0, "right"), (3.0, "right"), (3.7, "down"),
                                          (4.0, "down"), (4.3, "down"), (4.9, "right")], end=tier_end),
    ]
    for name, label in (("low", "Low"), ("medium", "Medium"), ("high", "High"), ("ultra", "Ultra")):
        out.append(Shot(2.0, tier(name), TIER_CAM, caption=f"Graphics: {label}", end=tier_end))
    out.append(Shot(2.2, tier("medium", True), TIER_CAM, caption="Graphics: Retro", end=tier_end))
    out.append(Shot(4.5, title="THE FORGOTTEN", sub="Ten endings. Find out what they are."))
    return out
