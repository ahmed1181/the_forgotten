"""The gloved hand and the pistol: magazine, reload, recoil springs, slide, muzzle flash, casings.

Everything is stepped at a fixed rate (gallery.py calls `step(dt)` with dt = 1/60), so the springs
behave the same at any frame rate. The model is built from boxes in camera space (x right, y up,
-z forward), like game/viewmodel.py.
"""
import math
import random

import numpy as np

from .. import config as C
from ..mathutil import rot_x, rot_y, rot_z, scale_matrix, translate

GLOVE = (0.13, 0.12, 0.12)
GLOVE_SEAM = (0.26, 0.25, 0.25)
SLEEVE = (0.16, 0.17, 0.2)
POLYMER = (0.08, 0.08, 0.09)
STEEL = (0.24, 0.24, 0.26)
BRASS = (1.35, 1.0, 0.45)


class Spring:
    """x'' = -k x - c x'  (semi-implicit Euler: stable for the step sizes used here)."""

    def __init__(self, k, damping=0.8):
        self.k = k
        self.c = 2.0 * math.sqrt(k) * damping
        self.x = 0.0
        self.v = 0.0

    def kick(self, impulse):
        self.v += impulse

    def step(self, dt):
        self.v += (-self.k * self.x - self.c * self.v) * dt
        self.x += self.v * dt
        if abs(self.x) < 1e-6 and abs(self.v) < 1e-5:
            self.x = self.v = 0.0
        return self.x


def _obj(model, scale, tint, material="metal", emissive=False):
    return {"model": model.astype(np.float32), "scale": tuple(float(s) for s in scale), "material": material,
            "tint": tuple(float(c) for c in tint), "emissive": emissive, "dynamic": True}


class Weapon:
    def __init__(self, rng=None):
        self.rng = rng or random.Random(11)
        self.size = C.GALLERY["mag_size"]
        self.reset(C.GALLERY["spare_mags"])

    def reset(self, spares):
        self.mag = self.size
        self.spares = int(spares)
        self.reload_t = -1.0               # seconds into a reload, -1 = not reloading
        self.has_mag = True
        self.slide_t = 1.0                 # seconds since the slide last cycled
        self.slide_locked = False
        self.cooldown = 0.0
        self.heat = 0.0                    # rapid fire makes the gun climb more
        self.flash = 0                     # frames of muzzle flash left
        self.twitch = 0.0
        self.ads = 0.0                     # 0 = from the hip, 1 = aiming down the sights (set by the gallery)
        self.zoom_k = 1.0                  # tan(hip fov / 2) / tan(current fov / 2)
        self.kick = Spring(420.0, 0.75)    # the gun moves back along its axis (m)
        self.climb = Spring(300.0, 0.7)    # muzzle climb (rad)
        self.cam_pitch = Spring(160.0, 0.85)   # camera kick (degrees)
        self.cam_roll = Spring(200.0, 0.8)
        self.t = 0.0
        self.events = []                   # sounds / effects for the gallery: (name, value)
        self._reload_marks = set()

    # ------------------------------------------------------------------ state
    @property
    def reloading(self):
        return self.reload_t >= 0.0

    @property
    def empty(self):
        return self.mag == 0 and self.spares == 0 and not self.reloading

    def can_reload(self):
        return not self.reloading and self.spares > 0 and self.mag < self.size

    def slide_back(self):
        """0 = closed, 1 = fully back."""
        if self.slide_locked:
            return 1.0
        s = self.slide_t
        if s < 0.035:
            return s / 0.035
        if s < 0.1:
            return 1.0 - (s - 0.035) / 0.065
        return 0.0

    # ------------------------------------------------------------------ actions
    def fire(self):
        """Pull the trigger: 'shot', 'dry' (empty: a click, nothing spent) or None (can't now)."""
        if self.reloading or self.cooldown > 0.0:
            return None
        if self.mag <= 0:
            self.cooldown = 0.25
            self.twitch = 1.0
            self.events.append(("gal_dryfire", 0.8))
            return "dry"
        self.mag -= 1
        self.cooldown = C.GALLERY["fire_cooldown"]
        r = self.rng
        heat = 1.0 + 0.6 * self.heat
        self.kick.kick(1.1 * r.uniform(0.9, 1.1))
        self.climb.kick(4.8 * heat * r.uniform(0.85, 1.15))
        self.cam_pitch.kick(16.0 * heat * r.uniform(0.85, 1.15))
        self.cam_roll.kick(r.uniform(-10.0, 10.0))
        self.heat = min(1.0, self.heat + 0.3)
        self.slide_t = 0.0
        self.flash = 2
        self.events.append(("gal_shot", 1.0))
        self.events.append(("casing", 0.0))
        if self.mag == 0:
            self.slide_locked = True                     # the slide stays back on the last round
            self.events.append(("gal_slide_back", 0.5))
        return "shot"

    def reload(self):
        if not self.can_reload():
            return False
        self.reload_t = 0.0
        self._reload_marks = set()
        return True

    # ------------------------------------------------------------------ fixed step
    def step(self, dt):
        self.t += dt
        self.cooldown = max(0.0, self.cooldown - dt)
        self.heat = max(0.0, self.heat - dt * 1.4)
        self.slide_t += dt
        self.twitch = max(0.0, self.twitch - dt * 6.0)
        if self.flash > 0:
            self.flash -= 1
        for s in (self.kick, self.climb, self.cam_pitch, self.cam_roll):
            s.step(dt)
        if self.reloading:
            self.reload_t += dt
            R = C.GALLERY["reload_time"]
            f = self.reload_t / R
            marks = self._reload_marks
            if f >= 0.12 and "out" not in marks:
                marks.add("out")
                self.has_mag = False
                self.events.append(("gal_mag_out", 0.8))
                self.events.append(("drop_mag", 0.0))
            if f >= 0.55 and "in" not in marks:
                marks.add("in")
                self.has_mag = True
                self.mag = self.size
                self.spares -= 1
                self.events.append(("gal_mag_in", 0.85))
            if f >= 0.78 and "slide" not in marks:
                marks.add("slide")
                if self.slide_locked:
                    self.slide_locked = False
                    self.slide_t = 0.04
                    self.events.append(("gal_slide_forward", 0.8))
            if f >= 1.0:
                self.reload_t = -1.0

    def take_events(self):
        ev, self.events = self.events, []
        return ev

    # ------------------------------------------------------------------ drawing
    def reload_pose(self):
        """0..1: how far the gun is tipped in for the reload."""
        if not self.reloading:
            return 0.0
        f = self.reload_t / C.GALLERY["reload_time"]
        return math.sin(min(1.0, f) * math.pi) ** 0.7

    def gun_matrix(self, cam, sway=(0.0, 0.0), breath=0.0):
        p = self.reload_pose()
        nearly_empty = 1.0 + (1.5 if 0 < self.mag <= 2 else 0.0)
        bx = math.sin(self.t * 1.1) * 0.0025 * nearly_empty + breath * 0.0
        by = math.sin(self.t * 1.7) * 0.003 * nearly_empty
        twitch = math.sin(self.twitch * math.pi) * 0.05
        # aiming down the sights (ads 0..1): the gun slides to the middle with its sights on the eye line
        # (the dot of the front sight sits at y +0.0405 in the gun's frame). While the view zooms in, the
        # whole gun is scaled about the eye by zoom_k, so it keeps exactly the same size and place on screen.
        a = self.ads * self.ads * (3.0 - 2.0 * self.ads)
        hold = 1.0 - a * 0.85                                 # the bob calms down
        x = 0.12 * (1.0 - a) + (sway[0] + bx) * hold - p * 0.05
        y = -0.112 * (1.0 - a) - 0.0405 * a + (sway[1] + by) * hold - p * 0.06
        z = -0.36 * (1.0 - a) - 0.43 * a + self.kick.x * 0.9
        k = self.zoom_k
        return (cam @ scale_matrix(k, k, k) @ translate(x, y, z)
                @ rot_y(0.13 * (1.0 - a)) @ rot_x(self.climb.x * (1.0 - 0.3 * a) + twitch + p * 0.35)
                @ rot_z(p * 0.75))

    def ejection_point(self, cam):
        """(world position, world velocity direction) where a casing leaves the gun."""
        g = self.gun_matrix(cam)
        pos = (g @ np.array([0.02, 0.03, -0.03, 1.0], np.float32))[:3]
        vel = (g[:3, :3] @ np.array([1.0, 0.8, 0.25], np.float32)) / self.zoom_k   # (not faster when zoomed)
        return pos, vel

    def magwell_point(self, cam):
        g = self.gun_matrix(cam)
        return (g @ np.array([0.0, -0.15, 0.06, 1.0], np.float32))[:3]

    def objects(self, cam, sway=(0.0, 0.0)):
        g = self.gun_matrix(cam, sway)
        s_off = self.slide_back() * 0.045
        out = []

        def add(c, s, tint, mat="metal", em=False, base=g, extra=None):
            m = base @ translate(*c)
            if extra is not None:
                m = m @ extra
            out.append(_obj(m @ scale_matrix(*s), s, tint, mat, em))

        # --- the pistol (muzzle toward -z)
        add((0, -0.018, -0.005), (0.034, 0.03, 0.17), POLYMER)                           # frame
        add((0, 0.014, -0.012 + s_off), (0.036, 0.034, 0.19), STEEL)                     # slide
        for k in range(4):                                                               # serrations
            add((0, 0.016, 0.055 + k * 0.009 + s_off), (0.0372, 0.026, 0.003), (0.1, 0.1, 0.11))
        add((0.0185, 0.02, -0.03 + s_off), (0.004, 0.014, 0.04), (0.04, 0.04, 0.045))   # ejection port
        add((0, 0.013, -0.1), (0.017, 0.017, 0.04), (0.1, 0.1, 0.11))                    # barrel
        add((0, 0.013, -0.1045 + s_off * 0.0), (0.008, 0.008, 0.004), (0.0, 0.0, 0.0), "wall", True)  # bore
        add((0, 0.035, -0.096 + s_off), (0.006, 0.01, 0.008), STEEL)                     # front sight
        add((0, 0.039, -0.096 + s_off), (0.003, 0.003, 0.009), (1.6, 1.6, 1.4), "wall", True)   # its dot
        for x in (-0.011, 0.011):                                                        # rear sight
            add((x, 0.036, 0.074 + s_off), (0.008, 0.012, 0.008), STEEL)
        add((0, -0.056, -0.022), (0.01, 0.008, 0.055), POLYMER)                          # trigger guard
        add((0, -0.042, -0.048), (0.01, 0.03, 0.008), POLYMER)
        add((0, -0.04, -0.012), (0.006, 0.024, 0.008), STEEL)                            # trigger
        grip = rot_x(-0.25)
        add((0, -0.075, 0.05), (0.032, 0.105, 0.05), POLYMER, extra=grip)                # grip
        if self.has_mag:
            add((0, -0.128, 0.064), (0.03, 0.012, 0.046), STEEL, extra=grip)             # magazine base
        if self.slide_locked:                                                            # the empty chamber
            add((0, 0.03, -0.035), (0.02, 0.006, 0.03), (0.02, 0.02, 0.02), "wall", True)

        # --- the gloved right hand
        add((0.006, -0.083, 0.062), (0.064, 0.08, 0.07), GLOVE, "leather", extra=grip)  # palm round the grip
        for k in range(3):                                                               # fingers in front
            add((-0.004, -0.06 - k * 0.022, 0.02), (0.05, 0.019, 0.02), GLOVE, "leather", extra=grip)
            add((-0.026, -0.06 - k * 0.022, 0.03), (0.012, 0.017, 0.022), GLOVE_SEAM, "leather", extra=grip)  # knuckles
        add((-0.008, -0.044, -0.018), (0.012, 0.014, 0.04), GLOVE, "leather")            # trigger finger
        add((-0.024, -0.02, 0.0), (0.014, 0.017, 0.065), GLOVE, "leather")               # thumb along the frame
        add((0.012, -0.135, 0.12), (0.075, 0.07, 0.06), GLOVE_SEAM, "leather", extra=grip)   # wrist cuff
        add((0.02, -0.17, 0.24), (0.09, 0.09, 0.2), SLEEVE, "cloth", extra=grip)          # jacket sleeve

        # --- the left hand comes up to slap a new magazine in
        if self.reloading:
            f = self.reload_t / C.GALLERY["reload_time"]
            reach = math.sin(min(1.0, max(0.0, (f - 0.2) / 0.6)) * math.pi)
            if reach > 0.01:
                lift = -0.35 + reach * 0.22
                hand = g @ translate(-0.02, lift, 0.08) @ rot_x(-0.25)
                if not self.has_mag:                                                     # the new magazine
                    add((0, 0.05, 0.0), (0.028, 0.1, 0.042), STEEL, base=hand)
                    add((0, 0.1, -0.012), (0.012, 0.006, 0.01), BRASS, base=hand)        # the top round
                add((0, -0.02, 0.0), (0.07, 0.06, 0.08), GLOVE, "leather", base=hand)
                add((0, -0.06, 0.06), (0.08, 0.07, 0.14), SLEEVE, "cloth", base=hand)

        # --- muzzle flash (two frames)
        if self.flash > 0:
            flare = 0.9 + 0.3 * self.rng.random()
            add((0, 0.013, -0.15), (0.09 * flare, 0.022, 0.1), (2.2, 1.6, 0.6), "wall", True)
            add((0, 0.013, -0.15), (0.022, 0.09 * flare, 0.1), (2.2, 1.6, 0.6), "wall", True)
            add((0, 0.013, -0.14), (0.04, 0.04, 0.07), (2.4, 2.2, 1.6), "wall", True)
        return out


# ---------------------------------------------------------------------------------- casings
class Debris:
    """A spent casing or a dropped magazine: falls, bounces on the floor, settles, then goes away."""
    GRAVITY = 9.8

    def __init__(self, pos, vel, kind="casing", rng=None):
        self.p = np.array(pos, np.float64)
        self.v = np.array(vel, np.float64)
        self.kind = kind
        r = rng or random
        self.spin = np.array([r.uniform(-25, 25), r.uniform(-25, 25), r.uniform(-25, 25)])
        self.rot = np.zeros(3)
        self.age = 0.0
        self.bounces = 0
        self.landed = False             # first touch of the floor (the tink)
        self.rest = False

    def step(self, dt, floor=0.0):
        """Returns True the moment it first lands."""
        self.age += dt
        if self.rest:
            return False
        self.v[1] -= self.GRAVITY * dt
        self.p += self.v * dt
        self.rot += self.spin * dt
        first = False
        if self.p[1] <= floor:
            self.p[1] = floor
            if not self.landed:
                self.landed = first = True
            self.bounces += 1
            self.v[1] = -self.v[1] * 0.35
            self.v[0] *= 0.6
            self.v[2] *= 0.6
            self.spin *= 0.5
            if abs(self.v[1]) < 0.3 or self.bounces > 4:
                self.rest = True
                self.v[:] = 0.0
        return first

    def objects(self):
        if self.kind == "mag":
            s = (0.028, 0.1, 0.042)
            m = translate(*self.p) @ rot_x(self.rot[0]) @ rot_z(self.rot[2])
            return [_obj(m @ scale_matrix(*s), s, STEEL)]
        s = (0.009, 0.009, 0.02)
        m = translate(*self.p) @ rot_x(self.rot[0]) @ rot_z(self.rot[2])
        return [_obj(m @ scale_matrix(*s), s, BRASS)]
