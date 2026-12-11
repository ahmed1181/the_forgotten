"""The intro: a gas station at night, a drugged coffee, the forest road, and the man at the window.

Steps
    station   walk around: fill the tank, pay inside (the clerk pours you a coffee), get back in the car
    drive     YOU drive down a winding 2 km forest road (W gas, S brake, A/D steer) while the coffee
              kicks in: your eyes keep closing and the car drifts. A truck comes the other way, someone
              stands between the trees. At the rest area you pull over to sleep.
    sleep     you pass out (black screen)
    parked    knocking on the window. A tall figure. The car will not start. Glass breaks.
    done      -> the game starts in the house

Everything is built in its own corner of space (one extra mesh bucket) and uses the same renderer,
dialogue box and sounds as the house. The gas station is game/station.py, the road game/road.py.
"""
import math
import random
from collections import defaultdict
from types import SimpleNamespace

import numpy as np

from . import config as C
from . import people, station, story, vehicles
from .entities import Player
from .killer import Killer
from .mathutil import normalize, rot_y, scale_matrix, translate
from .meshing import merge
from .road import (DRIVE_START_S, FIGURE_S, HALF, LANE, LAYBY, LAYBY_WIDTH, TRUCK_S, Road, oriented_box,
                   text_boxes)
from .viewmodel import _obj, camera_basis

BUCKET = "intro"
CAR_HOME = (7.3, 3.0)                 # parked at pump island 2, facing north (-z)
ROAD_X = LANE                         # your lane next to the station (the road runs north at x = 0)
UP = np.array([0.0, 1.0, 0.0], np.float32)

# driving feel
MAX_SPEED = 27.0                      # m/s (about 100 km/h)
ACCEL = 5.0
BRAKE = 10.0
STEER_RATE = 4.0                      # how fast the wheel follows the keys
DRIVE_LINES = [(DRIVE_START_S + 60, 0), (DRIVE_START_S + 520, 1), (DRIVE_START_S + 1080, 2)]
LAYBY_CALL = LAYBY[0] - 330.0         # "I have to pull over"
SIGN_S = LAYBY[0] - 260.0             # REST AREA sign
FORCE_SLEEP_S = LAYBY[1] + 90.0       # drove past the rest area: you nod off anyway


class IntroWorld:
    """Just enough of World for the Player class: collision boxes and a flat floor."""

    def __init__(self):
        self._boxes = []
        self.shop = (16.0, -6.0, 25.0, 6.0)

    def add(self, centre, size):
        c, s = np.asarray(centre, float), np.asarray(size, float)
        self._boxes.append((c - s / 2, c + s / 2))

    def finalize(self):
        mn = np.array([b[0] for b in self._boxes])
        mx = np.array([b[1] for b in self._boxes])
        self.cmin, self.cmax = mn[:, [0, 2]], mx[:, [0, 2]]

    def blocked(self, x, z, radius, level=0, ignore_doors=False):
        cx = np.clip(x, self.cmin[:, 0], self.cmax[:, 0])
        cz = np.clip(z, self.cmin[:, 1], self.cmax[:, 1])
        return bool(np.any((x - cx) ** 2 + (z - cz) ** 2 < radius * radius))

    def surface(self, x, z, level=0):
        return 0.0, 0

    def on_stairs(self, x, z, level=0):
        return False

    def in_shop(self, x, z):
        x0, z0, x1, z1 = self.shop
        return x0 <= x <= x1 and z0 <= z <= z1

    def footstep_kind(self, x, z, level=0):
        return "tile" if self.in_shop(x, z) else "stone"


def person_parts(x, z, yaw, t, shirt=(1.3, 0.35, 0.3), cap=(0.3, 0.45, 1.2)):
    """A plain standing man (the night clerk), idly shifting his weight."""
    root = translate(x, 0.0, z) @ rot_y(yaw)
    sway = math.sin(t * 0.9) * 0.012
    if people.available():
        pose = dict(lean=0.03 + sway, head=0.12 + math.sin(t * 0.4) * 0.05, hip_l=-sway, hip_r=sway,
                    arm_l=-0.25, arm_r=-0.3, out_l=-0.05, out_r=-0.05)          # hands resting on the counter
        parts = people.dynamic_parts("clerk", root, pose)
        if parts:
            return parts
    jeans, skin, boots = (0.35, 0.4, 0.7), (2.6, 2.0, 1.7), (0.3, 0.25, 0.2)
    parts = []
    for c, s, tint, mat in (
        ((-0.11, 0.45, 0), (0.17, 0.9, 0.2), jeans, "carpet"), ((0.11, 0.45, 0), (0.17, 0.9, 0.2), jeans, "carpet"),
        ((-0.11, 0.05, 0.04), (0.17, 0.1, 0.28), boots, "wall"), ((0.11, 0.05, 0.04), (0.17, 0.1, 0.28), boots, "wall"),
        ((0 + sway, 1.22, 0), (0.50, 0.66, 0.28), shirt, "carpet"),
        ((-0.32 + sway, 1.20, 0.02), (0.12, 0.62, 0.13), shirt, "carpet"),
        ((0.32 + sway, 1.20, 0.02), (0.12, 0.62, 0.13), shirt, "carpet"),
        ((-0.32 + sway, 0.84, 0.03), (0.10, 0.12, 0.10), skin, "wall"),
        ((0.32 + sway, 0.84, 0.03), (0.10, 0.12, 0.10), skin, "wall"),
        ((0 + sway, 1.66, 0.02), (0.22, 0.25, 0.22), skin, "wall"),
        ((0 + sway, 1.80, 0.0), (0.24, 0.08, 0.24), cap, "carpet"),
        ((0 + sway, 1.77, 0.15), (0.20, 0.03, 0.12), cap, "carpet"),
        ((-0.05 + sway, 1.68, 0.115), (0.03, 0.02, 0.01), (0.05, 0.05, 0.05), "wall"),
        ((0.05 + sway, 1.68, 0.115), (0.03, 0.02, 0.01), (0.05, 0.05, 0.05), "wall"),
    ):
        m = root @ translate(*c) @ scale_matrix(*s)
        parts.append({"model": m.astype(np.float32), "scale": np.array(s, np.float32), "material": mat,
                      "tint": tint, "emissive": False, "dynamic": True})
    return parts


def _figure(**kw):
    """A stand-in object the killer's renderer can pose (it is not the house's Killer)."""
    d = dict(x=0.0, z=0.0, foot_y=0.0, yaw=0.0, state="pause", anim=0.0, moving=False, knocked=False,
             down_t=0.0, stun=0.0, attack_t=0.0, attack_hit=False, peer=0.0)
    d.update(kw)
    return SimpleNamespace(**d)


class Intro:
    def __init__(self, game):
        self.g = game
        self.world = IntroWorld()
        self.road = Road()
        self._boxes = defaultdict(list)
        self._tris = defaultdict(list)
        self.lights = []
        self._build()
        self.world.finalize()
        meshes = {}
        for m in set(self._boxes) | set(self._tris):
            parts = ([merge(self._boxes[m])] if self._boxes[m] else []) + self._tris[m]
            meshes[m] = np.concatenate(parts).astype(np.float32)
        game.renderer.build_batches({BUCKET: meshes}, replace=False)
        self.figure = _figure()
        self.roadman = _figure(state="pause")
        self.begin()

    # ------------------------------------------------------------------ building
    def box(self, material, c, s, tint=(1.0, 1.0, 1.0), solid=False):
        self._boxes[material].append((tuple(c), tuple(s), tuple(tint)))
        if solid:
            self.world.add(c, s)

    def glow(self, c, s, tint):
        """An unlit, always-bright box (lamps, signs, screens) that still fades into the fog."""
        self._boxes["glow"].append((tuple(c), tuple(s), tuple(tint)))

    def tris(self, material, verts):
        """Ready-made (N, 9) world triangles (the road surface, signs that face the road)."""
        self._tris[material].append(np.asarray(verts, np.float32))

    def _build(self):
        rng = random.Random(23)
        road = self.road
        lo, hi = road.pts.min(0) - 70, road.pts.max(0) + 70
        self.box("dirt", ((lo[0] + hi[0]) / 2, -0.16, (lo[1] + hi[1]) / 2), (hi[0] - lo[0], 0.2, hi[1] - lo[1]))
        self._build_road(rng)
        station.build(self)
        # the car at pump 2 (collision only: it is drawn as a moving object)
        self.world.add((CAR_HOME[0], 0.7, CAR_HOME[1]), (1.8, 1.4, 4.3))
        # keep the player on the station grounds
        for c, s in (((2.9, 1, 0), (0.4, 2, 34)), ((27.6, 1, 0), (0.4, 2, 34)),
                     ((15, 1, -15.5), (26, 2, 0.4)), ((15, 1, 15.5), (26, 2, 0.4))):
            self.world.add(c, s)
        self._build_forest(rng)

    def _build_road(self, rng):
        road = self.road
        self.tris("asphalt", road.strip(-HALF, HALF, 0.0, (0.8, 0.8, 0.82)))
        self.tris("gravel", road.strip(HALF, HALF + 1.5, -0.01, (0.75, 0.72, 0.68)))
        self.tris("gravel", road.strip(-HALF - 1.5, -HALF, -0.01, (0.75, 0.72, 0.68)))
        a, b = LAYBY                                                # the rest area: a gravel strip on the right
        self.tris("gravel", road.strip(HALF + 1.5, LAYBY_WIDTH + 0.5, -0.005, (0.8, 0.78, 0.72), a - 6, b + 6))
        # paint: dashed yellow centre line, white edge lines (glow a little in the headlights)
        self.tris("glow", road.strip(-0.06, 0.06, 0.004, (0.42, 0.34, 0.08), dash=(3.0, 9.0)))
        for d in (-HALF + 0.15, HALF - 0.15):
            self.tris("glow", road.strip(d - 0.05, d + 0.05, 0.004, (0.16, 0.16, 0.15)))
        # reflector posts
        s = 30.0
        while s < road.length:
            for side in (-1, 1):
                if side > 0 and LAYBY[0] - 8 < s < LAYBY[1] + 8:
                    continue
                x, z = road.point(s, side * (HALF + 1.8))
                self.box("wood", (x, 0.5, z), (0.1, 1.0, 0.1), (1.4, 1.4, 1.4))
                self.glow((x, 0.92, z), (0.09, 0.1, 0.09), (0.9, 0.35, 0.05))
            s += 25.0
        # road signs (they face the driver coming up the road)
        self._sign(SIGN_S, ["REST AREA", "1/4 MILE"], (0.12, 0.45, 0.22))
        self._sign(LAYBY[0] - 6, ["P"], (0.15, 0.3, 0.8), width=0.9)
        self._sign(DRIVE_START_S + 40, ["SPEED", "LIMIT 55"], (1.5, 1.5, 1.45), width=1.2, letters=(0.03, 0.03, 0.03))
        self._sign(DRIVE_START_S + 470, ["DEER", "CROSSING"], (1.7, 1.3, 0.2), width=1.5, letters=(0.03, 0.03, 0.03))
        # an old wreck in the lay-by, half sunk into the leaves
        self.wreck_pose = self._pose_at(LAYBY[1] - 14.0, 7.2)

    def _pose_at(self, s, d):
        (x, z), yaw = self.road.point(s, d), self.road.frame(s)[3]
        return float(x), float(z), float(yaw)

    def _sign(self, s, lines, colour, width=2.4, letters=(1.9, 1.9, 1.85)):
        road = self.road
        x, z = road.point(s, HALF + 2.2)
        facing = road.frame(s)[3] + math.pi                        # toward the oncoming driver
        fwd = np.array([math.sin(facing), math.cos(facing)])
        h = 0.55 * len(lines) + 0.25
        y = 2.0 + h / 2
        self.box("metal", (x - fwd[0] * 0.06, 1.2, z - fwd[1] * 0.06), (0.08, 2.4, 0.08), (0.5, 0.5, 0.52))
        self.tris("wall", oriented_box((x, y, z), (width, h, 0.04), facing, tuple(c * 0.5 for c in colour)))
        px = min(0.07, (width - 0.25) / (6 * max(len(t) for t in lines)))
        for k, text in enumerate(lines):
            ly = y + h / 2 - 0.4 - k * 0.55
            cs, sn = math.cos(facing), math.sin(facing)
            for (bx, by, _), (w, hh, dd) in text_boxes(text, px, 0.02):
                c = (x + cs * bx + fwd[0] * 0.03, ly + by, z - sn * bx + fwd[1] * 0.03)
                self.tris("glow" if letters[0] > 1.0 else "wall", oriented_box(c, (w, hh, dd), facing, letters))

    def _build_forest(self, rng):
        road = self.road
        trees = []
        s = 0.0
        while s < road.length:
            for side in (-1, 1):
                near = (11.5 if side > 0 and LAYBY[0] - 12 < s < LAYBY[1] + 12 else 6.3)
                for _ in range(rng.choice((1, 1, 2))):
                    trees.append(road.point(s + rng.uniform(-1.5, 1.5), side * rng.uniform(near, near + 9)))
                if rng.random() < 0.8:
                    trees.append(road.point(s + rng.uniform(-1.5, 1.5), side * rng.uniform(near + 9, 45)))
            s += 3.2
        for _ in range(500):                                       # around the gas station
            trees.append((rng.uniform(-60, 60), rng.uniform(-40, 75)))
        for tx, tz in trees:
            if 1.5 < tx < 30 and -18 < tz < 18:                     # not on the station grounds
                continue
            if tz > -60:
                ts, td = road.locate(tx, tz)
                if abs(td) < 6.0:
                    continue
            th, tw = rng.uniform(7.0, 12.0), rng.uniform(0.35, 0.7)
            self.box("bark", (tx, th / 2, tz), (tw, th, tw))
            if rng.random() < 0.35:
                self.box("dirt", (tx + 0.6, 0.35, tz + 0.3), (1.1, 0.7, 1.1), (0.4, 1.3, 0.35))

    # ------------------------------------------------------------------ state
    def begin(self):
        self.step = "station"
        self.task = "refuel"
        self.t = 0.0
        self.step_t = 0.0
        self.p = Player((9.0, 6.5))
        self.p.yaw = -100.0
        self.p.refresh_direction()
        self.mouse_prev = None
        self.prompt = None
        self.focus = None
        self.fuel = 0.0
        self.fueling = False
        self.has_coffee = False
        self.talking = False
        self.car = SimpleNamespace(x=CAR_HOME[0], z=CAR_HOME[1], yaw=math.pi, speed=0.0, lights=False,
                                   steer=0.0, s=0.0, d=0.0)
        self.look_yaw = self.look_pitch = 0.0
        self.drive_line = 0
        self.events = set()                    # one-off things that already happened on the road
        self.truck = None
        self.roadman_gone = False
        self.offroad = False
        self.shake = 0.0
        self.awake_t = 0.0                     # a jolt keeps your eyes open for a while
        self.forced = False                    # nodding off at the wheel: the car steers itself to the side
        self.knocks = 0
        self.knock_t = 0.0
        self.crank = 0
        self.crank_t = 0.0
        self.flash = 0.0
        self.caption = ""
        self.figure.state, self.figure.attack_t, self.figure.attack_hit = "pause", 0.0, False
        self.g.fade, self.g.fade_target = 1.0, 0.0
        self._say_scene("intro_station")

    def _say_scene(self, scene, then=None):
        self.g.dialogue.start(story.SCENES[scene], on_done=then, scene=scene)

    def outdoors(self):
        return not (self.step == "station" and self.world.in_shop(float(self.p.position[0]), float(self.p.position[2])))

    def loops(self):
        out = {}
        if self.fueling:
            out["fuel_pump"] = 0.6
        if self.step == "drive":
            rev = min(1.0, self.car.speed / 16.0)
            out["engine_loop"] = 0.5 * (1.0 - rev) + 0.15
            out["engine_drive"] = 0.6 * rev
            if self.offroad and self.car.speed > 1.5:
                out["tires_gravel"] = min(0.9, 0.3 + self.car.speed / 20.0)
        return out

    def vignette(self, t):
        if self.step == "drive":
            drowsy = self.drowsiness()
            return 0.8 + 0.6 * drowsy + 0.2 * drowsy * math.sin(t * 1.7)
        if self.step == "parked":
            return 1.05
        return 0.78

    def drowsiness(self):
        """0 at the station .. 1 near the rest area: the coffee is working."""
        return min(1.0, max(0.0, (self.car.s - DRIVE_START_S) / (LAYBY[0] - DRIVE_START_S - 150)))

    # ------------------------------------------------------------------ update
    def update(self, dt, inp):
        """Advance the intro. Returns True when it is over and the house should start."""
        self.t += dt
        self.step_t += dt
        self.flash = max(0.0, self.flash - dt * 2.0)
        d = self.g.dialogue
        self.talking = d.active                    # this frame's key press belongs to the dialogue box
        if d.active and inp.just["advance"] and self.step != "drive":
            d.advance()
        if self.step == "station":
            self._station(dt, inp)
        elif self.step == "drive":
            self._drive(dt, inp)
        elif self.step == "sleep":
            if self.step_t > 4.5:
                self._park()
        elif self.step == "parked":
            self._parked(dt, inp)
        elif self.step == "smash":
            if self.step_t > 1.2 and not d.active and self.g.fade >= 0.99:
                self.step = "done"
        return self.step == "done"

    def _mouse(self):
        g = self.g
        if self.mouse_prev is None:
            self.mouse_prev = g.cursor
        dx = g.cursor[0] - self.mouse_prev[0]
        dy = self.mouse_prev[1] - g.cursor[1]
        self.mouse_prev = g.cursor
        return dx * g.sensitivity, dy * g.sensitivity

    def _station(self, dt, inp):
        g, p = self.g, self.p
        if g.dialogue.active or self.talking:
            self.mouse_prev = None
            return
        dx, dy = self._mouse()
        if dx or dy:
            p.yaw += dx
            p.pitch = max(-80.0, min(80.0, p.pitch + dy))
            p.refresh_direction()
        if self.fueling:
            self.fuel = min(1.0, self.fuel + dt / 4.0)
            if self.fuel >= 1.0:
                self.fueling = False
                self.task = "pay"
                g.audio.play("door_close", 0.4)
                self._say_scene("intro_pumped")
            return
        forward = int(inp.down(*_keys(g, "W", "UP"))) - int(inp.down(*_keys(g, "S", "DOWN")))
        strafe = int(inp.down(*_keys(g, "D", "RIGHT"))) - int(inp.down(*_keys(g, "A", "LEFT")))
        sprint = inp.down(*_keys(g, "LEFT_SHIFT", "RIGHT_SHIFT"))
        if p.update(dt, forward, strafe, sprint, self.world):
            kind = self.world.footstep_kind(float(p.position[0]), float(p.position[2]))
            g.audio.play_step(kind, 0.8 if p.sprinting else 0.45)
        self.focus = self._hotspot()
        self.prompt = self.focus[1] if self.focus else None
        if inp.just["use"] and self.focus:
            self._act(self.focus[0])

    def _hotspots(self):
        if self.task == "refuel":
            return [("pump", (10.0, 1.1, 3.0), "E  FILL THE TANK")]
        if self.task == "pay":
            return [("clerk", (22.3, 1.5, 0.5), "E  PAY AT THE COUNTER")]
        if self.task == "leave":
            return [("car", (CAR_HOME[0] - 0.9, 1.0, CAR_HOME[1] + 0.3), "E  GET IN THE CAR")]
        return []

    def _hotspot(self):
        p = self.p
        eye = p.eye_position(self.t)
        for name, pos, label in self._hotspots():
            to = np.asarray(pos, np.float32) - eye
            dist = float(np.linalg.norm(to))
            if dist < 2.6 and float(np.dot(to / max(dist, 1e-6), p.front)) > 0.86:
                return name, label
        return None

    def _act(self, name):
        g = self.g
        if name == "pump":
            self.fueling = True
            g.audio.play("car_door", 0.4)
        elif name == "clerk":
            self.task = "talking"
            self._say_scene("intro_clerk", then=self._got_coffee)
        elif name == "car":
            g.audio.play("car_door", 0.9)
            self.task = "gone"
            self.step, self.step_t = "drive", 0.0
            g.fade, g.fade_target = 1.0, 0.0
            car = self.car
            car.s, car.d = DRIVE_START_S, LANE
            car.x, car.z, car.yaw = self._pose_at(car.s, car.d)
            car.speed, car.lights, car.steer = 0.0, True, 0.0
            self.look_yaw = self.look_pitch = 0.0
            g.audio.play("engine_start", 0.8)
            self.drive_line = 0
            self.mouse_prev = None

    def _got_coffee(self):
        self.has_coffee = True
        self.g.audio.play("pour", 0.8)
        self.task = "leave"
        self._say_scene("intro_coffee")

    def _look(self, dx, dy, yaw_limit, pitch_limit):
        self.look_yaw = max(-yaw_limit, min(yaw_limit, self.look_yaw + dx))
        self.look_pitch = max(-pitch_limit, min(pitch_limit, self.look_pitch + dy))

    # ------------------------------------------------------------------ driving
    def lane_assist(self, target_d=LANE):
        """The steering (-1 left .. +1 right) that would bring the car back to `target_d` (used to
        nudge a car left alone, by the auto-pilot when you nod off, and by tests)."""
        car, road = self.car, self.road
        _, _, _, ryaw = road.frame(car.s + 4.0 + car.speed * 0.6)
        err_yaw = (car.yaw - ryaw + math.pi) % (2 * math.pi) - math.pi        # + = pointing left of the road
        return float(np.clip(err_yaw * 2.2 + (target_d - car.d) * 0.35, -1.0, 1.0))

    def _say_line(self, scene, index=None):
        lines = story.SCENES[scene]
        self.g.dialogue.start(lines if index is None else [lines[index]], scene=f"{scene}_{index}")

    def _drive(self, dt, inp):
        g, car, road = self.g, self.car, self.road
        dx, dy = self._mouse()
        self._look(dx, dy, 70.0, 30.0)
        if g.dialogue.active and not g.dialogue.typing and g.dialogue.age > 3.2:
            g.dialogue.advance()                              # lines pass by while you keep driving
        gas = inp.down(*_keys(g, "W", "UP"))
        brake = inp.down(*_keys(g, "S", "DOWN"))
        steer_in = int(inp.down(*_keys(g, "D", "RIGHT"))) - int(inp.down(*_keys(g, "A", "LEFT")))
        drowsy = self.drowsiness()
        self.awake_t = max(0.0, self.awake_t - dt)
        if self.forced or car.s > FORCE_SLEEP_S or self.step_t > 240.0:
            self.forced = True                                # you nod off; the car rolls onto the shoulder
            gas, brake = False, car.speed > 4.0
            steer_in = self.lane_assist(HALF + 1.0)
            g.fade_target = 1.0
        elif steer_in == 0:
            steer_in = self.lane_assist() * 0.35              # a car left alone keeps roughly straight
        car.steer += (steer_in - car.steer) * min(1.0, dt * STEER_RATE)
        # speed
        if gas:
            car.speed += ACCEL * (1.0 - car.speed / MAX_SPEED) * dt
        drag = 0.5 + 0.0015 * car.speed * car.speed + (2.5 if self.offroad else 0.0) + (BRAKE if brake else 0.0)
        car.speed = max(0.0, car.speed - drag * dt)
        # steering: the faster you go, the less the wheel turns you; the coffee pulls you off line
        k = 0.16 / (1.0 + car.speed / 7.0)
        drift = drowsy * 0.09 * math.sin(self.step_t * 0.21 + 1.6 * math.sin(self.step_t * 0.067))
        car.yaw -= (car.steer * k * car.speed + drift * min(1.0, car.speed / 8.0)) * dt
        car.x += math.sin(car.yaw) * car.speed * dt
        car.z += math.cos(car.yaw) * car.speed * dt
        car.s, car.d = road.locate(car.x, car.z, car.s)
        self._road_contact(dt)
        self._road_events(dt, drowsy)
        # heavy eyelids: blinks that get longer and closer together
        thr = 1.0 - drowsy * 0.5
        s = math.sin(self.step_t * (0.6 + drowsy * 0.9))
        lid = max(0.0, (s - thr) / max(1.0 - thr, 1e-3)) if drowsy > 0.15 and self.awake_t <= 0 else 0.0
        if self.step_t > 1.5 and not self.forced:            # (the first second fades in from the car door)
            g.fade = g.fade_target = min(0.97, lid ** 0.6)
        self.shake = max(0.0, self.shake - dt * 2.5)
        # parked in the rest area (or rolled to a stop after nodding off): sleep
        stopped = car.speed < 0.6
        if stopped and (road.in_layby(car.s, car.d) or self.forced):
            self._stop_and_sleep()

    def _road_contact(self, dt):
        car, road, g = self.car, self.road, self.g
        edge = road.edge(car.s)
        was = self.offroad
        self.offroad = abs(car.d) > HALF + 0.2
        if self.offroad:
            self.shake = max(self.shake, min(0.35, car.speed / 40.0))
            if not was and car.speed > 6.0:                   # the rumble jolts you awake
                self.awake_t = max(self.awake_t, 4.0)
        limit = edge if car.d > 0 else -(HALF + 1.5)
        if (car.d > 0 and car.d > edge - 0.9) or (car.d < 0 and car.d < limit + 0.9):
            # scraping the trees / ditch: slow right down and get pushed back onto the gravel
            hard = car.speed > 7.0
            car.speed *= 0.3 if hard else 0.8
            back = (edge - 0.95) if car.d > 0 else (limit + 0.95)
            car.x, car.z = road.point(car.s, back)
            car.d = back
            ryaw = road.frame(car.s)[3]
            car.yaw = ryaw + ((car.yaw - ryaw + math.pi) % (2 * math.pi) - math.pi) * 0.3
            if hard:
                g.audio.play("car_part", 0.8)
                g.audio.play("thump", 0.9)
                self.shake = 1.0
                self.awake_t = 6.0
                g.damage_flash = 0.4
                if "crash" not in self.events:
                    self.events.add("crash")
                    self._say_line("intro_swerve")
        if road.in_layby(car.s, car.d):                       # the old wreck is in the way at the far end
            ws = road.locate(self.wreck_pose[0], self.wreck_pose[1])[0]
            if car.s > ws - 4.6 and abs(car.d - 7.2) < 1.9:
                car.speed = 0.0
                car.x, car.z = road.point(ws - 4.6, car.d)
                car.s = ws - 4.6

    def _road_events(self, dt, drowsy):
        g, car = self.g, self.car
        while self.drive_line < len(DRIVE_LINES) and car.s >= DRIVE_LINES[self.drive_line][0]:
            self._say_line("intro_drive", DRIVE_LINES[self.drive_line][1])
            self.drive_line += 1
        if car.s >= LAYBY_CALL and "layby" not in self.events:
            self.events.add("layby")
            self._say_line("intro_drive", 3)
        # the truck: headlights in the distance, a horn, a wall of wind as it passes
        if self.truck is None and car.s > TRUCK_S - 200 and "truck" not in self.events:
            self.events.add("truck")
            self.truck = SimpleNamespace(s=car.s + 200.0, d=-LANE - 0.15, speed=17.0, honked=0, passed=False)
        tr = self.truck
        if tr is not None:
            tr.s -= tr.speed * dt
            gap = tr.s - car.s
            want = -LANE - 0.15
            if car.d < 0.4:                                   # you're in his lane: he swerves (and leans on the horn)
                want = LANE + 0.4 if car.d < -HALF + 0.6 else -HALF - 0.6
            tr.d += float(np.clip(want - tr.d, -3.5 * dt, 3.5 * dt))
            if gap < 90 and tr.honked == 0:
                tr.honked = 1
                g.audio.play("horn", 0.7)
            if gap < 45 and car.d < 0.4 and tr.honked == 1:
                tr.honked = 2
                g.audio.play("horn", 1.0)
                self.awake_t = max(self.awake_t, 5.0)
            if not tr.passed and gap < 0:
                tr.passed = True
                g.audio.play("swing", 1.0)
                self.shake = max(self.shake, 0.6)
                self._say_line("intro_truck", 1 if tr.honked == 2 else 0)
            if gap < -90:
                self.truck = None
        # someone standing between the trees, there and gone
        gap = FIGURE_S - car.s
        if not self.roadman_gone and gap < 55 and "roadman_seen" not in self.events:
            self.events.add("roadman_seen")
            g.audio.play("jumpscare", 0.45)
            g.audio.play("heartbeat", 0.8)
        if not self.roadman_gone and "roadman_seen" in self.events and (gap < 12 or (gap < 24 and g.fade > 0.55)):
            self.roadman_gone = True
        if self.roadman_gone and "roadman_line" not in self.events and gap < -25:
            self.events.add("roadman_line")
            self._say_line("intro_roadman")

    def _stop_and_sleep(self):
        g, car = self.g, self.car
        car.speed = 0.0
        g.dialogue.reset()
        self.step, self.step_t = "sleep", 0.0
        g.fade_target = 1.0
        car.lights = False
        self.offroad = False

    def skip_drive(self):
        """Jump to the rest area, parked (tests and impatient players)."""
        car = self.car
        car.s, car.d = LAYBY[0] + 30.0, 6.0
        car.x, car.z, car.yaw = self._pose_at(car.s, car.d)
        self._stop_and_sleep()

    def _park(self):
        g, car, fig = self.g, self.car, self.figure
        self.step, self.step_t = "parked", 0.0
        g.fade, g.fade_target = 1.0, 0.0
        self.caption = ""
        self.truck = None
        # he stands at the driver's window (the driver sits on the car's left side)
        fwd = np.array([math.sin(car.yaw), math.cos(car.yaw)])
        left = np.array([fwd[1], -fwd[0]])
        fig.x, fig.z = car.x + left[0] * 1.9 + fwd[0] * 0.25, car.z + left[1] * 1.9 + fwd[1] * 0.25
        fig.yaw = math.atan2(-left[0], -left[1])
        fig.state, fig.attack_t, fig.attack_hit, fig.peer = "pause", 0.0, False, 0.0
        self.knocks, self.knock_t = 0, 1.2
        self.crank, self.crank_t = 0, 0.0
        self.sub = "waking"
        self.mouse_prev = None
        self.look_yaw, self.look_pitch = 0.0, -4.0

    def _parked(self, dt, inp):
        g, fig = self.g, self.figure
        dx, dy = self._mouse()
        self._look(dx, dy, 120.0, 40.0)
        self.knock_t -= dt
        if self.sub in ("waking", "looking") and self.knock_t <= 0.0:
            self.knocks += 1
            g.audio.play("knock", 0.9)
            self.knock_t = 2.6
            if self.knocks == 1:
                self._say_scene("intro_knock")
        if self.sub == "waking" and self.knocks >= 1 and not g.dialogue.active:
            self.sub, self.sub_t = "looking", 0.0
        if self.sub == "looking":
            self.sub_t += dt
            if self._looking_at_figure() or self.sub_t > 7.0:
                self.sub = "figure"
                g.audio.play("jumpscare", 0.8)
                self._say_scene("intro_figure", then=lambda: setattr(self, "sub", "crank"))
        if self.sub in ("figure", "crank", "windup"):
            fig.peer = min(0.75, fig.peer + dt * 0.5)       # he bends down to look in at you
            if self.sub == "figure":                         # and your eyes are pulled to his face
                eye, _ = self._car_camera()
                head = self._figure_head()
                d = head - eye
                want_yaw = -math.degrees(math.atan2(d[0], d[2]) - self.car.yaw)
                want_yaw = (want_yaw + 180.0) % 360.0 - 180.0
                want_pitch = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
                k = min(1.0, dt * 2.5)
                self.look_yaw += ((want_yaw - self.look_yaw + 180.0) % 360.0 - 180.0) * k
                self.look_pitch += (want_pitch - self.look_pitch) * k
        if self.sub == "crank":
            self.prompt = "E  START THE CAR"
            if g.dialogue.active or self.talking:
                return
            self.crank_t += dt
            if inp.just["use"] or self.crank_t > 9.0:
                self.crank += 1
                self.crank_t = 0.0
                g.audio.play("engine_fail", 0.9)
                if self.crank == 1:
                    self._say_scene("intro_nostart")
                if self.crank >= 2:
                    self.sub, self.sub_t = "windup", 0.0
                    self.prompt = None
                    fig.state, fig.attack_t, fig.attack_hit = "attack", 0.0, False
        elif self.sub == "windup":
            self.sub_t += dt
            fig.attack_t = min(C.KILLER_WINDUP, self.sub_t * 0.4)
            if self.sub_t > 1.6:
                fig.attack_hit = True
                g.audio.play("glass_break", 1.0)
                g.audio.play("hit", 0.8)
                self.flash = 1.0
                g.damage_flash = 1.0
                g.fade, g.fade_target = 1.0, 1.0
                self.step, self.step_t = "smash", 0.0
                self._say_scene("intro_smash")

    def _figure_head(self):
        fig = self.figure
        lean = 0.16 + fig.peer
        fx, fz = math.sin(fig.yaw), math.cos(fig.yaw)
        reach = (1.88 - 0.95) * math.sin(lean)
        return np.array([fig.x + fx * reach, 0.95 + (1.88 - 0.95) * math.cos(lean), fig.z + fz * reach], np.float32)

    def _looking_at_figure(self):
        eye, front = self._car_camera()
        to = np.array([self.figure.x, 1.8, self.figure.z], np.float32) - eye
        to /= max(float(np.linalg.norm(to)), 1e-6)
        return float(np.dot(to, front)) > 0.9

    # ------------------------------------------------------------------ camera
    def _car_camera(self):
        car = self.car
        s, c = math.sin(car.yaw), math.cos(car.yaw)
        lx, ly, lz = 0.38, 1.18, -0.20
        eye = np.array([car.x + lx * c + lz * s, ly, car.z - lx * s + lz * c], np.float32)
        if self.step == "parked":
            eye[1] -= 0.08                                   # slumped in the seat
        if self.shake > 0:
            eye[1] += math.sin(self.t * 47.0) * 0.025 * self.shake
            eye[0] += math.sin(self.t * 31.0) * 0.015 * self.shake
        yaw = car.yaw - math.radians(self.look_yaw) + car.steer * 0.08
        pitch = math.radians(self.look_pitch)
        front = np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)], np.float32)
        return eye, normalize(front)

    def _truck_parts(self):
        tr = self.truck
        x, z = self.road.point(tr.s, tr.d)
        yaw = self.road.frame(tr.s)[3] + math.pi
        base = translate(float(x), 0.0, float(z)) @ rot_y(yaw)
        parts = vehicles.objects("truck", base) or vehicles.box_objects(base, [
            dict(c=(0, 1.5, 0), s=(2.4, 2.6, 6.6), m="metal", t=(1.4, 1.4, 1.4))])
        lamps = [dict(c=(sx * 0.85, 0.85, 3.32), s=(0.32, 0.22, 0.04), m="sky", t=(1.6, 1.55, 1.3)) for sx in (-1, 1)]
        lamps += [dict(c=(sx * 1.0, 2.95, 3.0), s=(0.12, 0.08, 0.05), m="sky", t=(1.6, 0.8, 0.1)) for sx in (-1, 0, 1)]
        parts += vehicles.box_objects(base, lamps, emissive=True)
        fwd = np.array([math.sin(yaw), math.cos(yaw)])
        light = (np.array([x + fwd[0] * 7.0, 1.2, z + fwd[1] * 7.0], np.float32), np.array((2.6, 2.5, 2.1), np.float32))
        return parts, light

    def scene(self, fb_w, fb_h, t):
        g = self.g
        if self.step == "station":
            p = self.p
            eye, front = p.eye_position(t), p.front.copy()
        else:
            eye, front = self._car_camera()
        lights = list(self.lights)
        car = self.car
        dyn = []
        if self.step == "station":
            k = station.FLICKER                                # one buzzing canopy tube
            on = (math.sin(t * 23.0) + math.sin(t * 7.3) * 0.8 + math.sin(t * 1.3) * 0.6) > -0.4
            lx, lz = station.CANOPY_LIGHTS[k]
            idx = k                                            # canopy lights are the first ones added
            lights[idx] = (lights[idx][0], lights[idx][1] * (1.0 if on else 0.12))
            dyn += vehicles.box_objects(np.identity(4, np.float32), [dict(c=(lx, 4.345, lz), s=(1.4, 0.02, 0.36),
                                        m="glow", t=(1.25, 1.25, 1.18) if on else (0.18, 0.18, 0.17))], emissive=True)
        if self.truck is not None:
            parts, light = self._truck_parts()
            dyn += parts
            lights.append(light)
        if self.step == "drive" and not self.roadman_gone and FIGURE_S - car.s < 110:
            rm = self.roadman
            (rm.x, rm.z), ryaw = self.road.point(FIGURE_S, 5.0), self.road.frame(FIGURE_S)[3]
            rm.yaw = ryaw + math.pi / 2 + 0.6                  # at the edge of the trees, facing you
            dyn += Killer.render_parts(rm)
            lights.append((np.array([rm.x, 2.6, rm.z], np.float32) + 1.2 * np.array(
                [math.sin(rm.yaw), 0.0, math.cos(rm.yaw)], np.float32), np.array((0.9, 0.95, 1.3), np.float32)))
        lights = sorted(lights, key=lambda l: float(np.sum((l[0] - eye) ** 2)))[:C.NUM_LIGHTS]
        if self.step in ("parked", "smash"):                # dashboard glow + cold moonlight on him
            fig = self.figure
            lights = lights[:C.NUM_LIGHTS - 2] + [
                (np.array([car.x, 1.05, car.z - 0.5], np.float32), np.array((0.10, 0.30, 0.22), np.float32)),
                (np.array([(fig.x + car.x) / 2, 2.9, fig.z + 0.6], np.float32),
                 np.array((0.9, 1.0, 1.6), np.float32))]
        light_pos = np.full((C.NUM_LIGHTS, 3), 1000.0, dtype=np.float32)
        light_col = np.zeros((C.NUM_LIGHTS, 3), dtype=np.float32)
        for i, (pos, col) in enumerate(lights):
            light_pos[i], light_col[i] = pos, col
        base = translate(car.x, 0.0, car.z) @ rot_y(car.yaw)
        dyn += vehicles.car_objects(base, lights=car.lights and self.step == "station")   # (lamp glow: outside only)
        wx, wz, wyaw = self.wreck_pose
        dyn += vehicles.objects("wreck", translate(wx, -0.06, wz) @ rot_y(wyaw + 0.12), (0.7, 0.68, 0.66)) or []
        if self.step == "station":
            dyn += person_parts(22.4, 0.5, -math.pi / 2, t)
        if self.step in ("parked", "smash"):
            dyn += Killer.render_parts(self.figure)
        mx, my, mz = eye[0] - 40.0, 92.0, eye[2] - 92.0                  # the moon follows you
        for size in ((9.0, 5.4, 0.6), (5.4, 9.0, 0.6), (7.2, 7.2, 0.6)):
            dyn.append({"model": (translate(mx, my, mz) @ scale_matrix(*size)).astype(np.float32),
                        "scale": np.array(size, np.float32), "material": "sky", "tint": (0.8, 0.86, 1.0),
                        "emissive": True, "dynamic": True})
        ambient = {"station": 3.0, "drive": 4.5, "sleep": 4.5}.get(self.step, 5.0)
        draw = SimpleNamespace(bucket=BUCKET, y_origin=0.0, mask=(1 << C.NUM_LIGHTS) - 1,
                               ambient=ambient, dynamic=dyn, decals=[])
        # the car's headlights use the flashlight slot
        if car.lights:
            fwd = np.array([math.sin(car.yaw), 0.0, math.cos(car.yaw)], np.float32)
            flash_pos = np.array([car.x, 1.1, car.z], np.float32) + fwd * 2.3
            flash_dir = normalize(fwd + np.array([0.0, -0.055, 0.0], np.float32))
            inner, outer, intensity = math.cos(math.radians(16.0)), math.cos(math.radians(34.0)), 11.0
        else:
            flash_pos, flash_dir = eye, front
            inner, outer, intensity = 0.99, 0.98, 0.0
        vm, view_room = None, None
        if self.step == "station" and self.has_coffee:
            vm = self._cup(eye, front, t)
            view_room = SimpleNamespace(y_origin=0.0, mask=draw.mask, ambient=3.0)
        fog = 0.045 if self.step == "station" else (0.024 if self.step == "drive" else 0.038)
        return SimpleNamespace(
            width=fb_w, height=fb_h, eye=eye, target=eye + front, fov=72.0, draws=[draw],
            light_pos=light_pos, light_col=light_col, fog=fog,
            flash_pos=flash_pos, flash_dir=flash_dir, inner=inner, outer=outer, flash_intensity=intensity,
            viewmodel=vm, view_room=view_room)

    def _cup(self, eye, front, t):
        cam = camera_basis(eye, front)
        bob = abs(math.sin(self.p.bob_phase)) * self.p.bob_amp * 0.3
        base = cam @ translate(0.2, -0.19 + bob, -0.38)
        out = []
        for c, s, tint, mat in (((0, 0, 0), (0.075, 0.11, 0.075), (2.4, 2.3, 2.1), "wall"),
                                ((0, 0.06, 0), (0.08, 0.015, 0.08), (0.35, 0.22, 0.12), "wall"),
                                ((0, -0.005, 0), (0.078, 0.04, 0.078), (1.4, 0.3, 0.2), "wall"),
                                ((0.02, -0.02, 0.05), (0.07, 0.09, 0.06), (1.5, 1.15, 0.95), "wall")):
            out.append(_obj(base @ translate(*c) @ scale_matrix(*s), s, tint, mat))
        return out

    # ------------------------------------------------------------------ UI
    def draw_ui(self, ui):
        from .hud import DIM, GOLD
        cx = ui.width / 2
        g = self.g
        if self.step == "station":
            goal = {"refuel": "FILL UP THE CAR AT PUMP 2", "pay": "PAY INSIDE",
                    "talking": "PAY INSIDE", "leave": "GET BACK IN THE CAR"}.get(self.task, "")
            ui.text(goal, cx, 24, 2, DIM, "center")
            ui.rect(cx - 1.5, ui.height / 2 - 1.5, 3, 3, (1, 1, 1, 0.5))
            if self.fueling:
                w = 260.0
                ui.text("FILLING THE TANK...", cx, ui.height / 2 + 40, 2, DIM, "center")
                ui.rect(cx - w / 2 - 2, ui.height / 2 + 66, w + 4, 12, (0, 0, 0, 0.6))
                ui.rect(cx - w / 2, ui.height / 2 + 68, w * self.fuel, 8, (0.9, 0.8, 0.4, 0.9))
            elif self.prompt and not g.dialogue.active:
                ui.text(self.prompt, cx, ui.height / 2 + 46, 3, GOLD, "center")
        elif self.step == "drive":
            if self.step_t < 9.0:
                a = min(1.0, self.step_t / 1.5, (9.0 - self.step_t) / 1.5)
                ui.text("W  GAS     S  BRAKE     A D  STEER", cx, ui.height - 90, 2, (0.85, 0.85, 0.85, 0.8 * a),
                        "center")
            if "layby" in self.events and not self.forced:
                ui.text("PULL OVER AT THE REST AREA AND STOP", cx, 24, 2, DIM, "center")
        elif self.step == "parked" and self.prompt and not g.dialogue.active:
            ui.text(self.prompt, cx, ui.height / 2 + 46, 3, GOLD, "center")
        if self.step == "sleep" and self.step_t > 1.2:
            a = min(1.0, (self.step_t - 1.2) / 0.8) * min(1.0, max(0.0, 4.3 - self.step_t))
            ui.text("some time later", cx, ui.height / 2 - 10, 3, (0.8, 0.8, 0.85, a), "center", upper=False)
        if self.flash > 0:
            ui.rect(0, 0, ui.width, ui.height, (1, 1, 1, self.flash * 0.8))
        ui.text("TAB  SKIP INTRO", 24, ui.height - 34, 2, (0.6, 0.6, 0.6, 0.6))

    def debug(self):
        return dict(s=round(self.car.s, 1), d=round(self.car.d, 2), v=round(self.car.speed, 1),
                    autosteer=self.lane_assist(6.5 if self.car.s > LAYBY[0] - 40 else LANE))


def _keys(game, *names):
    import glfw
    return tuple(getattr(glfw, "KEY_" + n) for n in names)
