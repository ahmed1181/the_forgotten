"""Driving your own car in Episode 1 (Fears-to-Fathom style: you drive yourself there).

    night 1  "arrive": from the gas station at the west end of the road to the Hallorans' gravel driveway
    night 2  "store":  from the house to the gas station (Diane's shopping list), then
             "home":   back again with the groceries
    night 3  "escape": keys in hand, the engine coughs, then you drive out while he comes for you

W gas, S brake (and reverse once stopped), A/D steer, mouse looks around inside the car, E gets out
once you have stopped in front of the house (or on the gas station's forecourt). The car bumps off trees, the house and the clearing's
edge; on the road it stays between the ditches.
"""
import math

import glfw
import numpy as np

from .. import config as C

MAX_SPEED = 15.0          # m/s (about 55 km/h: a gravel-and-forest kind of road)
MAX_REVERSE = 4.0
ACCEL = 4.2
BRAKE = 10.0
DRAG = 0.35
STEER_RATE = 3.2          # how fast the wheel follows A/D
MAX_STEER = 0.62          # front wheel angle at a crawl (radians)
WHEELBASE = 2.6
LANE_Z = 1.45             # your lane: this far toward +z from the road's centre line
CRANK_TIME = 2.6          # night 3: the engine coughs before it catches
ESCAPE_DIST = 38.0        # this far along the road from the driveway and you are gone


class Drive:
    def __init__(self, ep, mode):
        self.ep, self.g, self.mode = ep, ep.g, mode
        self.car = self.g.world.car
        st = self.g.world.style
        self.road_z = float(st.get("road_z", 46.0))
        self.dx0, self.dx1 = st.get("driveway_x", (8.4, 11.6))
        self.clearing = st.get("clearing", (-12.0, -12.0, 33.0, 30.0))
        self.speed = 0.0
        self.steer = 0.0
        self.look = 0.0                   # degrees the head is turned from straight ahead
        self.t = 0.0
        self.crank = CRANK_TIME if mode == "escape" else 0.0
        self.bump_t = 0.0
        self.shake = 0.0
        self.done = False
        self.g.world.set_car_collision(None)
        self.car.running = True
        self.car._cache_key = None
        self._seat_camera(reset_look=True)

    # ------------------------------------------------------------------ where the car may be
    def on_road(self, x, z):
        rx0, _, rx1, _ = getattr(self.g.world, "roam", (-1e9, 0.0, 1e9, 0.0))
        return abs(z - self.road_z) < 3.3 and rx0 < x < rx1

    def outside_bounds(self, x, z):
        """Past the edge of the world. Everything else - trees, houses, rocks - is a real obstacle,
        so you can bump off the road onto the grass like in any car."""
        rx0, rz0, rx1, rz1 = getattr(self.g.world, "roam", (-1e9, -1e9, 1e9, 1e9))
        return not (rx0 + 2.5 < x < rx1 - 2.5 and rz0 + 2.5 < z < rz1 - 2.5)

    CORNERS = [(lx, lz) for lx in (-0.82, 0.82) for lz in (-2.05, -1.0, 0.0, 1.0, 2.05)] + [(0.0, -2.1), (0.0, 2.1)]

    def pose_blocked(self, x, z, yaw):
        """Would the car hit something here? Its outline is a ring of points, each a 0.22 m circle,
        tested against the world's boxes (minus the walls that only hold back walkers)."""
        car, w = self.car, self.g.world
        pts = np.array([car.to_world(lx, lz, x, z, yaw) for lx, lz in self.CORNERS])
        if any(self.outside_bounds(px, pz) for px, pz in pts):
            return True
        extra = getattr(self.ep, "road_blocks", None)                # e.g. a tree down across the road
        if extra:
            for x0, z0, x1, z1 in extra():
                if any(x0 < px < x1 and z0 < pz < z1 for px, pz in pts):
                    return True
        mn, mx = w.cmin[0], w.cmax[0]
        near = (mn[:, 0] < x + 4.0) & (mx[:, 0] > x - 4.0) & (mn[:, 1] < z + 4.0) & (mx[:, 1] > z - 4.0)
        near[getattr(w, "walk_only", [])] = False
        if near.any():
            a, b = mn[near], mx[near]
            cx = np.clip(pts[:, None, 0], a[None, :, 0], b[None, :, 0])
            cz = np.clip(pts[:, None, 1], a[None, :, 1], b[None, :, 1])
            if np.any((pts[:, None, 0] - cx) ** 2 + (pts[:, None, 1] - cz) ** 2 < 0.22 * 0.22):
                return True
        for d in w.doors_by_level[0]:                              # (a closed garage door, say)
            if d.blocking:
                x0, z0, x1, z1 = d.rect()
                dx = pts[:, 0] - np.clip(pts[:, 0], x0, x1)
                dz = pts[:, 1] - np.clip(pts[:, 1], z0, z1)
                if np.any(dx * dx + dz * dz < 0.22 * 0.22):
                    return True
        return False

    def in_clearing(self):
        x0, z0, x1, z1 = self.clearing
        return x0 < self.car.x < x1 and z0 < self.car.z < z1 - 1.0

    def at_station(self):
        from ..gas_station import forecourt, spec
        x0, z0, x1, z1 = forecourt(spec(self.g.world.style), self.road_z)
        return x0 < self.car.x < x1 and z0 < self.car.z < z1

    def can_get_out(self):
        if abs(self.speed) >= 0.4:
            return False
        if self.mode == "store":
            return self.at_station()
        return self.mode in ("arrive", "home") and self.in_clearing()

    # ------------------------------------------------------------------ per frame
    def update(self, dt, inp):
        g, car = self.g, self.car
        self.t += dt
        if self.crank > 0.0:                                       # night 3: come on, come on...
            before = self.crank
            self.crank -= dt
            if before >= CRANK_TIME - 1e-6:
                g.audio.play("engine_fail", 0.9)
            if before > 0.9 >= self.crank:
                g.audio.play("engine_start", 0.9)
            gas = brake = False
            steer_in = 0
        else:
            gas = inp.down(glfw.KEY_W, glfw.KEY_UP)
            brake = inp.down(glfw.KEY_S, glfw.KEY_DOWN)
            steer_in = int(inp.down(glfw.KEY_D, glfw.KEY_RIGHT)) - int(inp.down(glfw.KEY_A, glfw.KEY_LEFT))
        self.steer += (steer_in - self.steer) * min(1.0, dt * STEER_RATE)

        # speed: gas forward; S brakes, and once stopped it backs up
        if gas:
            if self.speed < 0.0:
                self.speed = min(0.0, self.speed + BRAKE * dt)
            else:
                self.speed += ACCEL * (1.0 - self.speed / MAX_SPEED) * dt
        elif brake:
            if self.speed > 0.05:
                self.speed = max(0.0, self.speed - BRAKE * dt)
            else:
                self.speed = max(-MAX_REVERSE, self.speed - ACCEL * 0.6 * dt)
        else:
            self.speed -= math.copysign(min(abs(self.speed), (DRAG + 0.01 * self.speed * self.speed) * dt),
                                        self.speed)
        if not self.on_road(car.x, car.z) and abs(self.speed) > 7.0:  # gravel: you cannot race up the drive
            self.speed -= math.copysign(3.0 * dt, self.speed)

        # bicycle steering: tight at a crawl, gentle at speed
        angle = self.steer * MAX_STEER / (1.0 + abs(self.speed) / 9.0)
        yaw = car.yaw - self.speed * math.tan(angle) / WHEELBASE * dt
        nx = car.x + math.sin(yaw) * self.speed * dt
        nz = car.z + math.cos(yaw) * self.speed * dt
        if self.pose_blocked(nx, nz, yaw):
            if abs(self.speed) > 2.5 and self.bump_t <= 0.0:
                g.audio.play("thump", min(1.0, 0.3 + abs(self.speed) / 12.0))
                self.shake = min(0.4, abs(self.speed) / 25.0)
                self.bump_t = 0.5
            self.speed *= -0.15
            if not self.pose_blocked(car.x, car.z, yaw):           # you may still turn the wheel in place
                car.yaw = yaw
        else:
            car.x, car.z, car.yaw = nx, nz, yaw
        self.bump_t = max(0.0, self.bump_t - dt)
        self.shake = max(0.0, self.shake - dt * 1.5)
        car._cache_key = None
        g.current_room = g.world.room_at(car.x, car.z, 0) or g.current_room
        self._seat_camera()

        # the noise of an engine carries
        if self.mode == "escape" and self.crank <= 0.0 and int(self.t * 2) != int((self.t - dt) * 2):
            g._make_noise(C.NOISE_ENGINE, car.x, car.z)
        if self.mode == "escape" and self.on_road(car.x, car.z):
            gone = abs(car.x - (self.dx0 + self.dx1) / 2)
            if gone > ESCAPE_DIST - 14.0:
                g.fade_target = 1.0                            # the trees close in behind you
            if gone > ESCAPE_DIST and not self.done:
                self.done = True
                self.ep.drive_finished(self)
                return
        if self.mode in ("arrive", "home") and "drive_close" not in self.ep.flags and abs(car.x - self.dx0) < 20.0:
            self.ep.flags.add("drive_close")
            self.ep._say("drive1_close")
        if self.mode == "escape" and self.crank <= 0.0 and "car_go" not in self.ep.flags:
            self.ep.flags.add("car_go")
            self.ep._say("car_go")
        g.prompt = self.prompt()
        if inp.just.get("use") and self.can_get_out():
            self.done = True
            self.ep.drive_finished(self)

    def prompt(self):
        if self.crank > 0.0:
            return "COME ON... START..."
        if self.can_get_out():
            return "E  PARK AND GET OUT"
        return None

    def _seat_camera(self, reset_look=False):
        """Put the player's eyes in the driver's seat; mouse look turns the head (not the car)."""
        g, p, car = self.g, self.g.player, self.car
        ahead = 90.0 - math.degrees(car.yaw)                        # car heading in the player's yaw terms
        if reset_look:
            self.look = 0.0
            p.pitch = -4.0
        else:
            d = (p.yaw - self._last_ahead + 180.0) % 360.0 - 180.0 if hasattr(self, "_last_ahead") else 0.0
            self.look = max(-110.0, min(110.0, d))
        p.yaw = ahead + self.look
        p.pitch = max(-40.0, min(35.0, p.pitch))
        self._last_ahead = ahead
        p.refresh_direction()
        eye = car.seat()
        if self.shake > 0.0:
            eye = eye + np.array([0.0, math.sin(self.t * 40.0) * self.shake * 0.05, 0.0], np.float32)
        p.level = 0
        p.bob_amp = 0.0
        p.moving = False
        p.foot_y = float(eye[1]) - p.eye_h
        p.position[:] = (float(eye[0]), float(eye[1]), float(eye[2]))

    def loops(self):
        v = abs(self.speed)
        if self.crank > 0.9:
            return {}
        out = {"engine_loop": 0.55, "engine_drive": min(0.8, v / MAX_SPEED * 1.1)}
        if not self.on_road(self.car.x, self.car.z) and v > 0.8:
            out["tires_gravel"] = min(0.7, 0.2 + v / 12.0)
        return out
