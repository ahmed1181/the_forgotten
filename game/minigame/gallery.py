"""LAST ROUND: the arcade cabinet's game.

States:  attract (the cabinet's title screen) -> help (first play only) -> playing <-> paused
         playing -> results -> playing (next level) ... -> finished (level 30 beaten)
         playing -> failed (out of ammo / out of time) -> playing (retry) or attract
Esc on the attract screen walks away from the cabinet (back to the gas station).

The game runs on a fixed 60 Hz step (`_step`), with input read once per frame. While it runs the
rest of THE FORGOTTEN is frozen: Game.state is "arcade", so the episode's clock, timers and phone
messages do not move (see Game._update_episode_states).
"""
import math
import random
from types import SimpleNamespace

import numpy as np

from .. import config as C
from .. import saves
from ..mathutil import look_at, normalize, perspective, scale_matrix, translate
from ..viewmodel import camera_basis
from . import art, levels, scenery, targets
from .scoring import Score
from .weapon import Debris, Weapon

G = C.GALLERY
UP = np.array([0.0, 1.0, 0.0], np.float32)
FOV = 62.0
ADS_FOV = 38.0                               # right mouse held: aiming down the sights (about 1.7x zoom)
ADS_SPEED = 9.0                              # how fast the gun comes up / goes down (1/s)
PAUSE_ITEMS = ("resume", "restart", "crt", "shake", "music", "quit")


class Gallery:
    def __init__(self, game, on_exit=None):
        self.g = game
        self.on_exit = on_exit
        self.data = saves.load_arcade()
        self.rng = random.Random(5)
        self.weapon = Weapon(random.Random(9))
        self.batches = {}                    # "gal_<theme>" -> GPU batches (built on first use)
        self.theme_lights = {}
        self.state = "off"
        self.t = 0.0
        self.acc = 0.0
        self.sel = 0
        self.start_choice = 1
        self.level_n = 1
        self.lvl = levels.level(1)
        self.targets = []
        self.bonus = None
        self.debris, self.puffs, self.popups = [], [], []
        self.score = Score()
        self.run_score = 0
        self.rewards = []                    # what happened this visit (for the story): "coffee", "record"...
        self.view_proj = np.identity(4, np.float32)
        self._reset_play()

    # ------------------------------------------------------------------ setup
    def _reset_play(self):
        self.aim = [0.0, 0.0]                # yaw (right +), pitch (up +), degrees
        self.aim_speed = 0.0
        self.ads = 0.0                       # 0 = from the hip, 1 = looking down the sights
        self.mouse_prev = None
        self.timer = None
        self.elapsed = 0.0
        self.state_t = 0.0
        self.end_wait = -1.0
        self.fail_wait = -1.0
        self.auto_reload = -1.0
        self.hitmarker = 0.0
        self.hit_bull = False
        self.decoy_flash = 0.0
        self.shake = 0.0
        self.bonus_count = 0
        self.results = None
        self.delayed = []                    # [seconds, sound, volume]
        self.combo_flash = 0.0

    @property
    def theme(self):
        return self.lvl["theme"]

    def ensure_theme(self, theme):
        """Build a theme's static meshes on the GPU the first time it is needed."""
        if theme in self.theme_lights:
            return
        meshes, lights = scenery.build(theme)
        self.theme_lights[theme] = lights
        r = getattr(self.g, "renderer", None)
        if r is None:
            return
        saved = getattr(r, "batches", None)
        r.batches = self.batches
        try:
            r.build_batches({"gal_" + theme: meshes}, replace=False)
        finally:
            r.batches = saved if saved is not None else {}

    def setting(self, key):
        return bool(self.g.settings.get(key, True))

    def sound(self, name, volume=1.0):
        self.g.audio.play(name, volume)

    # ------------------------------------------------------------------ the cabinet
    def enter(self):
        """Start the cabinet (the coin is already paid). The rest of the game stops."""
        g = self.g
        self.prev_state = g.state
        g.state = "arcade"
        self.state = "attract"
        self.state_t = 0.0
        self.sel = 0
        self.rewards = []
        self.run_score = 0
        self.data["plays"] += 1
        self.start_choice = max(1, min(self.data["checkpoint"], 26))
        self._load_level(self.start_choice)
        self.mouse_prev = None
        self.sound("gal_coin", 0.9)
        self.sound("gal_start", 0.7)
        saves.save_arcade(self.data)

    def leave(self):
        """Walk away from the cabinet: everything else carries on where it stopped."""
        g = self.g
        self._bank_run()
        self.state = "off"
        g.state = "playing"
        g.mouse_prev = None
        saves.save_arcade(self.data)
        self.sound("gal_click", 0.6)
        if self.on_exit:
            self.on_exit(list(self.rewards))

    def _bank_run(self):
        if self.run_score > self.data["high_score"]:
            self.data["high_score"] = self.run_score
            if "record" not in self.rewards:
                self.rewards.append("record")
            self.data["record_poster"] = True

    # ------------------------------------------------------------------ levels
    def _load_level(self, n):
        self.level_n = n
        self.lvl = levels.level(n)
        self.ensure_theme(self.theme)
        self.targets = targets.make(self.lvl["targets"])
        self.bonus = None
        self.debris, self.puffs, self.popups = [], [], []
        self.weapon.reset(self.lvl["spare"])
        self.score = Score()
        self._reset_play()
        self.timer = self.lvl["timer"]

    def start_level(self, n):
        self._load_level(n)
        self.state = "playing"
        self.state_t = 0.0
        self.data["last_level"] = n
        self.sound("gal_start", 0.6)

    def required_left(self):
        return sum(1 for t in self.targets if t.required and not t.cleared)

    def _level_cleared(self):
        sc = self.score
        speed, acc = sc.end_bonuses(self.elapsed, self.lvl["par"])
        total = sc.points + speed + acc
        before = self.run_score
        self.run_score = max(0, self.run_score + total)
        stars = sc.stars()
        n = self.level_n
        self.results = dict(points=sc.points, speed=speed, accuracy=acc, total=total, stars=stars,
                            acc_pct=int(round(sc.accuracy * 100)), streak=sc.best_streak, decoys=sc.decoys,
                            record=False, token=False, shown=0)
        d = self.data
        d["best_level"] = max(d["best_level"], n)
        if n < levels.COUNT:
            d["checkpoint"] = max(d["checkpoint"], levels.checkpoint_of(n + 1))
        key = str(n)
        d["stars"][key] = max(int(d["stars"].get(key, 0)), stars)
        if self.run_score > d["high_score"]:
            d["high_score"] = self.run_score
            d["record_poster"] = True
            self.results["record"] = True
            if "record" not in self.rewards:
                self.rewards.append("record")
        step = G["token_points"]
        if self.run_score // step > before // step:               # every 5,000 points: a free token
            d["tokens"] += self.run_score // step - before // step
            self.results["token"] = True
            self.rewards.append("token")
        if n >= G["coffee_level"] and not d["coffee"]:
            d["coffee"] = True
            self.rewards.append("coffee")
        saves.save_arcade(d)
        self.state = "finished" if n >= levels.COUNT else "results"
        self.state_t = 0.0
        self.sound("gal_level_complete", 0.8)

    def _level_failed(self, why):
        self.state = "failed"
        self.state_t = 0.0
        self.fail_reason = why
        self.sound("gal_level_fail", 0.8)
        self._bank_run()
        saves.save_arcade(self.data)

    # ------------------------------------------------------------------ per frame
    def update(self, dt):
        """One frame: input, then fixed steps. Returns the audio loops {name: level}."""
        g = self.g
        just = g.input.just
        self.state_t += dt
        s = self.state
        if s == "attract":
            self._attract_input(just)
        elif s == "help":
            if self.state_t > 0.4 and (just["start"] or just["use"]):
                self.data["seen_help"] = True
                saves.save_arcade(self.data)
                self.start_level(self.level_n)
            elif just["back"]:
                self.state = "attract"
        elif s == "playing":
            if just["pause"] or just["back"]:
                self.state = "paused"
                self.sel = 0
                self.sound("gal_pause", 0.6)
            else:
                self._play_input(dt, just)
        elif s == "paused":
            self._pause_input(just)
        elif s in ("results", "finished"):
            r = self.results
            want = 1 + 3                                         # (counting up, then the stars)
            if r and r["shown"] < want and self.state_t > 0.6 + r["shown"] * 0.35:
                r["shown"] += 1
                if r["shown"] >= 2 and r["shown"] - 1 <= r["stars"]:
                    self.sound("gal_star", 0.7)
            if self.state_t > 1.0 and (just["start"] or just["use"]):
                if s == "finished":
                    self.state = "attract"
                    self.state_t = 0.0
                    self._load_level(self.start_choice)
                else:
                    self.start_level(self.level_n + 1)
            elif just["back"]:
                self.state = "attract"
                self.state_t = 0.0
                self._load_level(levels.checkpoint_of(min(levels.COUNT, self.level_n + 1)))
        elif s == "failed":
            if self.state_t > 0.8 and (just["start"] or just["use"] or just["restart"]):
                self.start_level(self.level_n)
            elif just["back"]:
                self.state = "attract"
                self.state_t = 0.0
                self.run_score = 0
                self._load_level(levels.checkpoint_of(self.level_n))
        if self.state == "off":
            return {}
        # fixed-rate simulation
        self.acc = min(self.acc + dt, 0.25)
        step = G["step"]
        while self.acc >= step:
            self.acc -= step
            self._step(step)
        return self.loops()

    def _attract_input(self, just):
        g = self.g
        if just["back"]:
            self.leave()
            return
        cps = levels.checkpoints_up_to(self.data["checkpoint"])
        if just["left"] or just["right"] or just["up"] or just["down"]:
            i = cps.index(self.start_choice) if self.start_choice in cps else 0
            i = (i + (1 if (just["right"] or just["down"]) else -1)) % len(cps)
            self.start_choice = cps[i]
            self._load_level(self.start_choice)
            self.sound("gal_click", 0.6)
        if self.state_t > 0.5 and (just["start"] or just["use"]):
            self.run_score = 0
            if not self.data["seen_help"]:
                self.state = "help"
                self.state_t = 0.0
            else:
                self.start_level(self.start_choice)
        g.mouse_prev = None

    def _pause_input(self, just):
        if just["pause"] or just["back"]:
            self.state = "playing"
            self.mouse_prev = None
            return
        if just["up"]:
            self.sel = (self.sel - 1) % len(PAUSE_ITEMS)
            self.sound("gal_click", 0.5)
        if just["down"]:
            self.sel = (self.sel + 1) % len(PAUSE_ITEMS)
            self.sound("gal_click", 0.5)
        if not (just["start"] or just["use"] or just["left"] or just["right"]):
            return
        item = PAUSE_ITEMS[self.sel]
        s = self.g.settings
        if item == "resume":
            self.state = "playing"
            self.mouse_prev = None
        elif item == "restart":
            self.start_level(self.level_n)
        elif item in ("crt", "shake", "music"):
            key = {"crt": "arcade_crt", "shake": "arcade_shake", "music": "arcade_music"}[item]
            s[key] = not s.get(key, True)
            saves.save_settings(s)
            self.sound("gal_click", 0.6)
        elif item == "quit":
            self.leave()

    def _mouse(self):
        g = self.g
        cur = g.cursor
        if self.mouse_prev is None:
            self.mouse_prev = cur
        dx, dy = cur[0] - self.mouse_prev[0], self.mouse_prev[1] - cur[1]
        self.mouse_prev = cur
        return dx, dy

    def _play_input(self, dt, just):
        g = self.g
        dx, dy = self._mouse()
        sens = g.sensitivity * 0.8 * self.fov() / FOV           # slower when zoomed in
        lim_y, lim_p = G["aim_limit"]
        before = tuple(self.aim)
        self.aim[0] = max(-lim_y, min(lim_y, self.aim[0] + dx * sens))
        self.aim[1] = max(-lim_p, min(lim_p, self.aim[1] + dy * sens))
        moved = math.hypot(self.aim[0] - before[0], self.aim[1] - before[1])
        self.aim_speed += (moved / max(dt, 1e-3) - self.aim_speed) * min(1.0, dt * 10.0)
        if just["fire"]:
            self._fire()
        if just["restart"]:                                   # R: reload
            if self.weapon.reload():
                self.auto_reload = -1.0

    # ------------------------------------------------------------------ shooting
    def camera(self):
        """(eye, front) including the recoil kick and the screen shake."""
        w = self.weapon
        yaw = math.radians(self.aim[0])
        pitch = math.radians(self.aim[1] + w.cam_pitch.x)
        front = np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch)],
                         np.float32)
        eye = np.array(G["eye"], np.float32)
        if self.shake > 0 and self.setting("arcade_shake"):
            a = self.shake * 0.012
            eye = eye + np.array([math.sin(self.t * 91) * a, math.sin(self.t * 77) * a, 0.0], np.float32)
        return eye, normalize(front)

    def aim_held(self):
        """Right mouse button down (Game.Input.aim_held; tests may set it on a stub)."""
        return bool(getattr(self.g.input, "aim_held", False))

    def fov(self):
        """Field of view now: eases from FOV (hip) to ADS_FOV (down the sights)."""
        a = self.ads * self.ads * (3.0 - 2.0 * self.ads)
        return FOV + (ADS_FOV - FOV) * a

    def spread(self):
        """Current random spread of a shot, degrees (the crosshair shows it). Much tighter down the sights."""
        base = 0.12 + self.weapon.heat * 0.9 + min(1.2, self.aim_speed * 0.012)
        return base * (1.0 - 0.75 * self.ads)

    def _fire(self):
        w = self.weapon
        res = w.fire()
        if res is None:
            return
        if res == "dry":
            if w.spares > 0:
                self.auto_reload = 0.3                       # click... then reload by itself
            return
        self.score.shot()
        self.shake = 1.0
        eye, front = self.camera()
        sp = math.radians(self.spread()) * 0.5
        right = normalize(np.cross(front, UP))
        up = np.cross(right, front)
        a, r = self.rng.uniform(0, math.tau), sp * math.sqrt(self.rng.random())
        d = normalize(front + right * math.cos(a) * r + up * math.sin(a) * r)
        self._resolve_shot(eye, d)

    def drift(self, z):
        """Sideways wind push on a bullet that has flown to z (metres, + = right)."""
        return self.lvl["wind"] * (abs(z) / 10.0) ** 2

    def _resolve_shot(self, eye, d):
        best = None                                           # (distance, kind, target, hit)
        for t in self.targets:
            hit = t.ray_hit(eye, d, self.drift(t.z))
            if hit and (best is None or hit[0] < best[0]):
                best = (hit[0], "target", t, hit)
            c = t.cover_hit(eye, d)
            if c is not None and (best is None or c < best[0]):
                best = (c, "cover", t, None)
        if self.bonus is not None:
            hit = self.bonus.ray_hit(eye, d, self.drift(self.bonus.z))
            if hit and (best is None or hit[0] < best[0]):
                best = (hit[0], "bonus", self.bonus, hit)
        sc = self.score
        if best is None or best[1] == "cover":
            sc.miss()
            p = eye + d * best[0] if best else scenery.miss_point(self.theme, eye, d)
            if p is not None:
                self._puff(p)
                self.delayed.append([0.06, "gal_miss_ricochet", 0.5])
            return
        dist, kind, t, (_, zone, local, front) = best
        point = eye + d * dist
        if kind == "bonus":
            sc.bonus_hit()
            self.bonus_count += 1
            if self.timer is not None:
                self.timer += 8.0
                label = "+8 SEC"
            else:
                self.weapon.spares += 1
                label = "+1 MAG"
            self._popup(label, point, (1.0, 0.85, 0.2, 1.0))
            self.sound("gal_bonus", 0.8)
            t.gone = True
            self.hitmarker, self.hit_bull = 0.15, True
            return
        res = t.register_hit(zone, local, front)
        if res == "decoy":
            pts = sc.decoy()
            self._popup(f"{pts}", point, (1.0, 0.2, 0.15, 1.0))
            self.sound("gal_decoy_hit", 0.8)
            self.decoy_flash = 0.35
            return
        if res == "back":
            sc.miss()
            self._popup("BACK", point, (0.7, 0.7, 0.7, 1.0))
            self.sound("gal_hit_metal", 0.35)
            return
        gained, mult, up = sc.hit(zone)
        bull = zone == art.BULL
        label = f"+{gained}"
        col = (1.0, 0.85, 0.2, 1.0) if bull else (0.95, 0.95, 0.9, 1.0)
        self._popup(label, point, col)
        if mult > 1:
            self._popup(f"X{mult}", point + np.array([0.0, 0.35, 0.0]), (0.4, 0.9, 1.0, 1.0), delay=0.12)
        self.sound("gal_hit_bullseye" if bull else "gal_hit_metal", 0.75 if bull else 0.6)
        if up:
            self.combo_flash = 0.4
            self.delayed.append([0.08, "gal_combo_up", 0.5])
        if res == "cleared":
            self.delayed.append([0.18, "gal_target_fall", 0.55])
        self.hitmarker, self.hit_bull = 0.15, bull

    def _popup(self, text, pos, colour, delay=0.0):
        self.popups.append([text, np.array(pos, np.float32), -delay, colour])

    def _puff(self, p):
        for k in range(5):
            v = np.array([self.rng.uniform(-0.4, 0.4), self.rng.uniform(0.3, 1.0), self.rng.uniform(-0.2, 0.4)])
            self.puffs.append([np.array(p, np.float64) + v * 0.05, v, 0.0])

    # ------------------------------------------------------------------ fixed step
    def _step(self, dt):
        self.t += dt
        w = self.weapon
        playing = self.state == "playing"
        if self.state == "paused":
            return                                           # nothing moves or fires
        # right mouse: aim down the sights (not while the hands are busy with a reload)
        want = 1.0 if (playing and self.aim_held() and not w.reloading) else 0.0
        if want > self.ads:
            self.ads = min(want, self.ads + dt * ADS_SPEED)
        else:
            self.ads = max(want, self.ads - dt * ADS_SPEED * 1.3)
        w.ads = self.ads
        w.zoom_k = math.tan(math.radians(FOV) / 2) / math.tan(math.radians(self.fov()) / 2)
        w.step(dt)
        cam = camera_basis(*self.camera())
        for name, vol in w.take_events():
            if name == "casing":
                pos, vel = w.ejection_point(cam)
                vel = normalize(vel) * self.rng.uniform(1.6, 2.2) + np.array([0, 0.6, 0])
                self.debris.append(Debris(pos, vel, "casing", self.rng))
            elif name == "drop_mag":
                self.debris.append(Debris(w.magwell_point(cam), (0.0, -0.4, 0.15), "mag", self.rng))
            else:
                self.sound(name, vol)
        for t in self.targets:
            before = t.up
            t.update(dt if playing or self.state == "attract" else 0.0)
            if playing and t.popup and before < 0.5 <= t.up:
                self.sound("gal_target_pop", 0.35 * max(0.3, 1.0 - abs(t.z) / 30.0))
        if self.bonus is not None:
            self.bonus.update(dt)
            if self.bonus.gone:
                self.bonus = None
        for d in self.debris:
            if d.step(dt):
                self.sound("gal_casing" if d.kind == "casing" else "gal_target_fall", 0.4 if d.kind == "casing" else 0.25)
        self.debris = [d for d in self.debris if d.age < 6.0][-24:]
        for p in self.puffs:
            p[0] += p[1] * dt
            p[1] *= 0.92
            p[2] += dt
        self.puffs = [p for p in self.puffs if p[2] < 0.55]
        for p in self.popups:
            p[2] += dt
            if p[2] > 0:
                p[1][1] += dt * 0.5
        self.popups = [p for p in self.popups if p[2] < 1.0]
        for item in self.delayed:
            item[0] -= dt
            if item[0] <= 0:
                self.sound(item[1], item[2])
        self.delayed = [d for d in self.delayed if d[0] > 0]
        self.hitmarker = max(0.0, self.hitmarker - dt)
        self.decoy_flash = max(0.0, self.decoy_flash - dt)
        self.combo_flash = max(0.0, self.combo_flash - dt)
        self.shake = max(0.0, self.shake - dt * 7.0)
        if not playing:
            return
        self.elapsed += dt
        if self.auto_reload >= 0.0:
            self.auto_reload -= dt
            if self.auto_reload < 0.0:
                w.reload()
        if self.lvl["bonus"] is not None and self.bonus is None and self.bonus_count == 0 \
                and self.elapsed - dt < self.lvl["bonus"] <= self.elapsed:
            self.bonus = targets.bonus_target(direction=self.rng.choice((-1.0, 1.0)))
        if self.timer is not None and self.end_wait < 0.0:
            self.timer -= dt
            if self.timer <= 0.0:
                self.timer = 0.0
                self._level_failed("time")
                return
        if self.end_wait < 0.0 and self.required_left() == 0:
            self.end_wait = 0.0
        if self.end_wait >= 0.0:
            self.end_wait += dt
            if self.end_wait > 0.9:
                self._level_cleared()
            return
        if w.empty:
            self.fail_wait = self.fail_wait + dt if self.fail_wait >= 0 else 0.0
            if self.fail_wait > 0.7:
                self._level_failed("ammo")
        else:
            self.fail_wait = -1.0

    # ------------------------------------------------------------------ audio
    def loops(self):
        out = {"gal_crt_hum": 0.25}
        amb = {"range": "gal_amb_range", "junkyard": "gal_amb_junkyard", "forest": "gal_amb_forest"}[self.theme]
        out[amb] = 0.55 if self.state in ("playing", "paused") else 0.3
        if self.setting("arcade_music"):
            duck = 0.35 if self.state in ("results", "failed", "finished", "paused") else 1.0
            out["gal_music_loop"] = 0.8 * duck
        return out

    # ------------------------------------------------------------------ the scene
    def _light_level(self, spec, k):
        f = spec.get("flicker")
        t = self.t
        if f == "pulse":
            return 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 3.2))
        if isinstance(f, int):                                 # a neon tube with a bad starter now and then
            s = math.sin(t * 2.1 + f * 1.7) * math.sin(t * 0.73 + f)
            if s > 0.93 - 0.02 * f:
                return 0.25 + 0.5 * abs(math.sin(t * 60.0 + f))
        return 1.0

    def scene(self, fb_w, fb_h):
        eye, front = self.camera()
        look = scenery.LOOK[self.theme]
        n = C.NUM_LIGHTS
        lp = np.zeros((n, 3), np.float32)
        lc = np.zeros((n, 3), np.float32)
        lights = self.theme_lights.get(self.theme, [])
        k = 0
        for i, spec in enumerate(lights[:n - 1]):
            lp[k], lc[k] = spec["pos"], spec["color"] * self._light_level(spec, i)
            k += 1
        cam = camera_basis(eye, front)
        w = self.weapon
        if w.flash > 0:                                       # the muzzle flash lights up the range
            lp[k] = (cam @ np.array([0.15, -0.1, -0.7, 1.0], np.float32))[:3]
            lc[k] = (2.6, 1.9, 0.9)
            k += 1
        dyn = []
        for t in self.targets:
            dyn += t.objects()
        if self.bonus is not None:
            dyn += self.bonus.objects()
        for d in self.debris:
            dyn += d.objects()
        for pos, _, age in self.puffs:
            s = 0.04 + age * 0.25
            dyn.append({"model": (translate(*pos) @ scale_matrix(s, s, s)).astype(np.float32), "scale": (s, s, s),
                        "material": "wall", "tint": (0.55, 0.5, 0.44), "emissive": False, "dynamic": True})
        dyn += self._wind_flag()
        dyn += self._motes()
        fog = look["fog"] + self.lvl["fog"]
        draw = SimpleNamespace(bucket="gal_" + self.theme, y_origin=0.0, mask=(1 << n) - 1, ambient=look["ambient"],
                               dynamic=dyn, decals=[], moon=1.0 if look["outdoor"] else 0.0)
        view_room = SimpleNamespace(y_origin=0.0, mask=(1 << n) - 1, ambient=2.6)
        viewmodel = w.objects(cam, self._sway()) if self.state in ("playing", "paused", "help", "results",
                                                                  "failed", "finished") else None
        scene = SimpleNamespace(
            width=fb_w, height=fb_h, eye=eye, target=eye + front, fov=self.fov(), draws=[draw],
            light_pos=lp, light_col=lc, fog=fog, fog_color=look["fog_color"], moon_color=look["moon"],
            flash_pos=eye, flash_dir=front, inner=0.99, outer=0.98, flash_intensity=0.0,
            viewmodel=viewmodel, view_room=view_room)
        roll = math.radians(w.cam_roll.x) if self.setting("arcade_shake") else 0.0
        if abs(roll) > 1e-5:                                  # the camera's little random roll on a shot
            right = normalize(np.cross(front, UP))
            up = np.cross(right, front)
            scene.up = normalize(up * math.cos(roll) + right * math.sin(roll))
        view = look_at(eye, eye + front, UP)
        self.view_proj = perspective(self.fov(), fb_w / max(fb_h, 1), 0.06, 170.0) @ view
        return scene

    def _sway(self):
        """The gun lags a little behind fast aiming."""
        return (0.0, -min(1.0, self.aim_speed / 120.0) * 0.008 * (1.0 - 0.8 * self.ads))

    def _wind_flag(self):
        wind = self.lvl["wind"]
        if not wind:
            return []
        out = []
        x, z = -4.3, -9.0
        pole = (0.05, 3.2, 0.05)
        out.append({"model": (translate(x, 1.6, z) @ scale_matrix(*pole)).astype(np.float32), "scale": pole,
                    "material": "metal", "tint": (0.5, 0.5, 0.52), "emissive": False, "dynamic": True})
        strength = min(1.0, abs(wind) / 0.3)
        for i in range(5):
            seg = (0.22, 0.32, 0.02)
            wave = math.sin(self.t * (6 + 6 * strength) - i * 0.9) * 0.06 * (i + 1) * 0.4
            sx = x + math.copysign(0.13 + i * 0.22, wind)
            droop = (1.0 - strength) * i * 0.09
            m = translate(sx, 3.0 - droop, z + wave) @ scale_matrix(*seg)
            col = (1.7, 0.6, 0.1) if i % 2 == 0 else (1.6, 1.6, 1.5)
            out.append({"model": m.astype(np.float32), "scale": seg, "material": "cloth", "tint": col,
                        "emissive": False, "dynamic": True})
        return out

    def _motes(self):
        """Dust motes in the low sun (junkyard) or in the neon light (range)."""
        if self.theme == "forest":
            return []
        out = []
        col = (1.6, 1.1, 0.6) if self.theme == "junkyard" else (0.8, 0.8, 0.9)
        for i in range(24):
            ph = i * 2.399
            x = ((i * 1.37) % 9.0) - 4.5 + math.sin(self.t * 0.3 + ph) * 0.4
            y = 0.6 + (i * 0.71) % 2.8 + math.sin(self.t * 0.2 + ph * 1.3) * 0.25
            z = -3.0 - (i * 2.13) % 18.0
            s = 0.018
            out.append({"model": (translate(x, y, z) @ scale_matrix(s, s, s)).astype(np.float32),
                        "scale": (s, s, s), "material": "wall", "tint": col, "emissive": True, "dynamic": True})
        return out

    def project(self, pos, ui_w, ui_h):
        """World position -> UI pixel (x, y), or None behind the camera."""
        p = self.view_proj @ np.array([pos[0], pos[1], pos[2], 1.0], np.float32)
        if p[3] <= 0.05:
            return None
        x, y = p[0] / p[3], p[1] / p[3]
        return (x * 0.5 + 0.5) * ui_w, (1.0 - (y * 0.5 + 0.5)) * ui_h
