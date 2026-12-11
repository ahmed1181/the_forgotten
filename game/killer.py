"""The killer: a tall man in a coat. Pure NumPy / Python (no OpenGL) so it is unit-testable.

States
    dormant      not in the game yet
    patrol       walks between rooms, pausing in each to look around
    pause        looking around a room (he may open hiding spots here)
    investigate  heard a noise: goes to where it came from
    chase        has seen you: runs at you
    attack       swings (windup, impact, recovery)
    search       lost you: checks where he last saw you, then nearby rooms
    check_hide   walks to a hiding spot and opens it
    stunned      briefly out of action

update() returns a list of events for the game: ("step", loudness), ("door", door),
("spotted",), ("lost",), ("hit",), ("found", spot), ("growl",)
"""
import math
import time
import random
from types import SimpleNamespace

import numpy as np

from . import config as C
from . import people
from .mathutil import rot_x, rot_y, scale_matrix, translate

SEARCH_SLICE = 600                   # A* node expansions per frame (a few ms of Python)
KILLER_SCALE = 1.16                  # the human model is 1.82 m; he is over two metres tall
ARM_LENGTH = 1.16                    # and his arms are too long: his hands hang at his knees


class Killer:
    EYE = 1.75

    def __init__(self, world, nav, spawn=None, seed=None):
        self.world, self.nav = world, nav
        self.rng = random.Random(seed)
        self.spawn = tuple(spawn or C.KILLER_SPAWN)
        self.patrol_points = self._patrol_points()
        self.reset()

    def reset(self):
        self.x, self.z, self.level = self.spawn
        self.foot_y = C.LEVEL_Y[self.level]
        self.yaw = 0.0                       # radians; forward = (sin yaw, cos yaw)
        self.state = "dormant"
        self.after = "patrol"                # what to do when a pause ends
        self.path = []
        self.search = None                   # incremental A* in progress
        self.goal = None
        self.awareness = 0.0
        self.last_known = None
        self.lost_timer = 0.0
        self.timer = 0.0
        self.repath = 0.0
        self.spot_queue = []
        self._spot_clock = 0.0
        self._pause_total = 1.0
        self._resume_pause = False
        self._stuck_count = 0
        self.checking = None
        self.checked = set()
        self.search_budget = 0.0
        self.saw_enter = None
        self.pressure = 0.0
        self.anim = 0.0
        self.moving = False
        self.door_wait = 0.0
        self.stun = 0.0
        self.knocked = False                 # True while down from a bullet (not just a short pause)
        self.times_shot = 0
        self.down_t = 0.0
        self.attack_t = 0.0
        self.attack_hit = False
        self._stuck_t = 0.0
        self._stuck_pos = (self.x, self.z)
        self._step_half = 0
        self.room = self.world.room_at(self.x, self.z, self.level)
        self.clock = 0.0
        self.visited = {}                    # room -> when he was last in it (he patrols the stalest ones)
        self.banned = {}                     # room -> until when he will not try it (it could not be reached)
        self.partial = False                 # the path he is on stops short of the goal
        self.target_room = None
        self.heading = (0.0, 0.0)            # which way you were running when he last saw you
        self.chase_t = 0.0

    # ------------------------------------------------------------------ setup
    def _patrol_points(self):
        pts = {}
        for r in self.world.room_list:
            cx, cz = r.center
            cell = self.nav.nearest_walkable(cx, cz, r.level, max_ring=24)
            if cell:
                x, z = self.nav.pos_of(cell[1], cell[2])
                pts[r.id] = (x, z, r.level)
        return pts

    def wake(self):
        if self.state == "dormant":
            self.state = "patrol"
            self.goal = None

    @property
    def active(self):
        return self.state != "dormant"

    @property
    def eye(self):
        return np.array([self.x, self.foot_y + self.EYE, self.z])

    @property
    def forward(self):
        return math.sin(self.yaw), math.cos(self.yaw)

    SPEED_DEFAULTS = {"patrol": "KILLER_PATROL_SPEED", "investigate": "KILLER_INVESTIGATE_SPEED",
                      "search": "KILLER_SEARCH_SPEED", "chase": "KILLER_CHASE_SPEED"}

    def _speed(self, kind):
        """Walking speed for a behaviour: a subclass may set speeds = {kind: m/s} (Mr. Hale)."""
        sp = getattr(self, "speeds", None)
        if sp and kind in sp:
            return sp[kind]
        return getattr(C, self.SPEED_DEFAULTS[kind])

    def distance_to(self, x, z, level):
        """Walking-ish distance used for sound and fear (a floor in between counts as 4 m)."""
        return math.hypot(self.x - x, self.z - z) + 4.0 * abs(self.level - level)

    # ------------------------------------------------------------------ perception
    def can_see(self, p):
        if p.hidden is not None or p.level != self.level:
            return False
        dx, dz = p.x - self.x, p.z - self.z
        d = math.hypot(dx, dz)
        if d > (getattr(self, "sight_range", None) or C.KILLER_SIGHT_RANGE):
            return False
        if d > C.KILLER_NEAR_SENSE:
            fx, fz = self.forward
            if (fx * dx + fz * dz) / max(d, 1e-6) < math.cos(math.radians(C.KILLER_FOV_DEG / 2)):
                return False
        return self.world.has_sight(self.eye, p.eye, self.level)

    def _awareness(self, dt, p, sees, events):
        if sees:
            d = math.hypot(p.x - self.x, p.z - self.z)
            rate = 2.6 / (0.5 + 0.35 * d)
            if p.flashlight_on and d > 3.0:
                rate *= 1.5
            if p.sprinting:
                rate *= 1.4
            if p.crouching:
                rate *= 0.6
            self.awareness = min(1.0, self.awareness + rate * dt)
            old = self.last_known
            if old is not None and old[2] == p.level and dt > 0:
                k = min(1.0, 6.0 * dt)                     # (a smoothed velocity: where you are running to)
                vx, vz = (p.x - old[0]) / dt, (p.z - old[1]) / dt
                if math.hypot(vx, vz) < 9.0:
                    self.heading = (self.heading[0] + (vx - self.heading[0]) * k, self.heading[1] + (vz - self.heading[1]) * k)
            self.last_known = (p.x, p.z, p.level)
        else:
            self.awareness = max(0.0, self.awareness - 0.3 * dt)

    def hear(self, x, z, level, radius):
        """A noise at (x, z). Returns True if he reacted."""
        if self.state in ("dormant", "chase", "attack", "stunned", "check_hide"):
            return False
        if self.distance_to(x, z, level) > radius:
            return False
        cur = self.goal if self.state == "investigate" else None
        if cur is not None and math.hypot(cur[0] - self.x, cur[1] - self.z) < math.hypot(x - self.x, z - self.z):
            return True                                  # already heading somewhere closer
        self.state = "investigate"
        self._set_goal((x, z, level), immediate=True)
        return True

    # ------------------------------------------------------------------ the gun
    def hit_box(self):
        """Axis-aligned box around his body for bullets: (min xyz, max xyz)."""
        h = 1.0 if self.knocked else 2.2
        return (np.array([self.x - 0.36, self.foot_y, self.z - 0.36]),
                np.array([self.x + 0.36, self.foot_y + h, self.z + 0.36]))

    def stun_duration(self):
        times = getattr(self, "stun_times", None) or C.GUN_STUN_TIMES
        return times[min(self.times_shot, len(times) - 1)]

    def shot(self, from_x, from_z, level):
        """Hit by a bullet: he drops for a while (shorter every time). Returns the stun seconds."""
        if not self.active:
            return 0.0
        dur = self.stun_duration()
        self.times_shot += 1
        if self.state == "stunned" and self.knocked:
            self.stun = max(self.stun, dur)          # shooting him while he is down only keeps him down
        else:
            self.state, self.stun, self.knocked, self.down_t = "stunned", dur, True, 0.0
        self.checking = None
        self.path, self.search, self.goal = [], None, None
        self.awareness = 1.0
        self.last_known = (from_x, from_z, level)                    # he knows where the shot came from
        return dur

    def on_player_hide(self, spot, seen):
        """The player just entered a hiding spot. If he was watching, he will come for it."""
        if seen and self.state in ("chase", "attack", "search", "patrol", "investigate", "pause"):
            self.saw_enter = spot
            self.awareness = 1.0
            if self.state not in ("attack",):
                self._begin_check(spot)

    # ------------------------------------------------------------------ main update
    def update(self, dt, p):
        """Advance the killer. `p` has x, z, level, eye, hidden, holding_breath, crouching,
        sprinting, flashlight_on, room. Returns a list of events."""
        ev = []
        if self.state == "dormant":
            return ev
        self.room = self.world.room_at(self.x, self.z, self.level)
        self.clock += dt
        if self.room is not None:
            self.visited[self.room] = self.clock
        self.moving = False
        sees = self.can_see(p)
        self._awareness(dt, p, sees, ev)

        st = self.state
        if st == "stunned":
            self.stun -= dt
            self.down_t += dt
            if self.stun <= 0:
                was_knocked, self.knocked = self.knocked, False
                if self.awareness >= 1.0 and sees:
                    self.state, self.lost_timer, self.repath = "chase", 0.0, 0.0
                elif was_knocked:
                    self._begin_search(ev)                        # back on his feet and furious
                    ev.append(("growl",))
                else:
                    self.state = "chase" if self.awareness >= 1.0 else "patrol"
                if was_knocked:
                    ev.append(("recovered",))
            return ev
        if st in ("patrol", "pause", "investigate", "search") and self.awareness >= 1.0:
            self._begin_chase(ev)
            st = self.state

        if st == "patrol":
            self._do_patrol(dt, p, ev)
        elif st == "investigate":
            self._do_travel(dt, self._speed("investigate"), ev, on_arrive=lambda: self._begin_pause("patrol"))
        elif st == "pause":
            self._do_pause(dt, p, ev)
        elif st == "chase":
            self._do_chase(dt, p, sees, ev)
        elif st == "attack":
            self._do_attack(dt, p, ev)
        elif st == "search":
            self._do_travel(dt, self._speed("search"), ev, on_arrive=lambda: self._begin_pause("search"))
        elif st == "check_hide":
            self._do_check_hide(dt, p, ev)
        self._unstick(dt)
        return ev

    # ------------------------------------------------------------------ behaviours
    def _begin_chase(self, ev):
        self.state = "chase"
        self.lost_timer = 0.0
        self.repath = 0.0
        self.chase_t = 0.0
        self.search = None
        ev.append(("spotted",))
        ev.append(("growl",))

    def _do_chase(self, dt, p, sees, ev):
        if sees:
            self.lost_timer = 0.0
        else:
            self.lost_timer += dt
            near = p.level == self.level and math.hypot(p.x - self.x, p.z - self.z) < 7.0
            if p.hidden is None and (self.lost_timer < 0.6 or (p.sprinting and near and self.lost_timer < 1.5)):
                self.last_known = (p.x, p.z, p.level)          # round the corner after you (he hears you run)
            if self.lost_timer > C.KILLER_LOSE_TIME:
                self._begin_search(ev)
                return
        if sees and p.level == self.level and math.hypot(p.x - self.x, p.z - self.z) < C.KILLER_ATTACK_RANGE:
            self.state, self.attack_t, self.attack_hit = "attack", 0.0, False
            return
        self.repath -= dt
        self.chase_t += dt
        if sees and p.level == self.level and self._clear_line(p.x, p.z):
            self.goal, self.search, self.path = self.last_known, None, [(p.x, p.z, p.level)]     # straight at you
            self.repath, self.partial = 0.2, False
        elif self.last_known and self.repath <= 0:
            # (a search in progress is left to finish, unless you have moved well away from where it leads)
            g = self.goal
            moved = g is None or g[2] != self.last_known[2] or \
                math.hypot(g[0] - self.last_known[0], g[1] - self.last_known[1]) > 2.0
            if self.search is None or (moved and self.repath < -0.8):
                self.repath = 0.4
                self._set_goal(self.last_known)
        # he runs out of breath now and then: your chance to get away
        puffed = 0.85 if self.chase_t % 14.0 > 10.0 else 1.0
        self._follow(dt, self._speed("chase") * puffed, ev)

    def _do_attack(self, dt, p, ev):
        self.attack_t += dt
        self._face(p.x - self.x, p.z - self.z, dt, 14.0)
        if not self.attack_hit and self.attack_t >= C.KILLER_WINDUP:
            self.attack_hit = True
            if (p.hidden is None and p.level == self.level
                    and math.hypot(p.x - self.x, p.z - self.z) < C.KILLER_ATTACK_RANGE + 0.35):
                ev.append(("hit",))
        if self.attack_t >= C.KILLER_WINDUP + C.KILLER_RECOVER:
            self.state, self.lost_timer = "chase", 0.0

    def _begin_search(self, ev):
        self.state = "search"
        self.search_budget = 14.0
        self.search = None
        ev.append(("lost",))
        if self.last_known:
            self._set_goal(self.last_known, immediate=True)

    def _do_patrol(self, dt, p, ev):
        if self.goal is None:
            self._pick_patrol(p)
        if self.partial and self.search is None and self.target_room is not None:
            self.banned[self.target_room] = self.clock + 60.0      # locked away: no use standing at a wall
            self.partial = False
            self._pick_patrol(p)
            return
        self._do_travel(dt, self._speed("patrol"), ev, on_arrive=lambda: self._begin_pause("patrol"))

    def _pick_patrol(self, p):
        rooms = [r for r in self.patrol_points if r != self.room and self.banned.get(r, 0.0) <= self.clock]
        if not rooms:
            rooms = [r for r in self.patrol_points if r != self.room]
        self.target_room = None
        target = None
        if p.room in self.patrol_points and p.room != self.room \
                and self.rng.random() < 0.15 + 0.35 * self.pressure:
            self.target_room = p.room                             # he hunts where you are
            target = self.patrol_points[p.room]
        if target is None and rooms:
            # one of the rooms he has not looked into for longest, rather one close by
            rooms.sort(key=lambda r: (self.visited.get(r, -1.0), r))
            pool = rooms[:4]
            self.target_room = min(pool, key=lambda r: self.distance_to(*self.patrol_points[r]) + self.rng.uniform(0.0, 10.0))
            target = self.patrol_points[self.target_room]
        if target is not None:
            self._set_goal(target, immediate=True)

    def _begin_pause(self, after):
        self.state, self.after = "pause", after
        self.timer = self.rng.uniform(*C.KILLER_PAUSE)
        self._pause_total = self.timer
        self.goal, self.path, self.search = None, [], None
        self.spot_queue = [s for s in self.world.hide_spots if s.room == self.room and s.level == self.level]
        self.rng.shuffle(self.spot_queue)
        self._spot_clock = 0.8

    def _do_pause(self, dt, p, ev):
        self.timer -= dt
        self.yaw += math.sin(self.timer * 1.4) * dt * 0.9           # slowly looks around
        self._spot_clock -= dt
        if self.spot_queue and self._spot_clock <= 0:
            spot = self.spot_queue.pop()
            self._spot_clock = 1.4
            if self._wants_to_check(spot, p):
                self._begin_check(spot, resume=True)
                return
        if self.timer <= 0:
            if self.after == "search":
                self.search_budget -= self._pause_total
                if self.search_budget > 0:
                    self._search_next_room()
                    return
            self.state, self.goal = "patrol", None

    def _search_next_room(self):
        """Lost the player: sweep nearby rooms."""
        near = [r for r in self.world.links(self.room) if r in self.patrol_points] if self.room else []
        if not near:
            near = list(self.patrol_points)
        self.state = "search"
        pick = self.rng.choice(near)
        if self.last_known is not None and self.rng.random() < 0.7:
            # the way you were running, if he has not just looked there
            hx = self.last_known[0] + self.heading[0] * 1.5
            hz = self.last_known[1] + self.heading[1] * 1.5
            fresh = [r for r in near if self.clock - self.visited.get(r, -99.0) > 8.0] or near
            pick = min(fresh, key=lambda r: math.hypot(self.patrol_points[r][0] - hx, self.patrol_points[r][1] - hz)
                       + 4.0 * abs(self.patrol_points[r][2] - self.last_known[2]))
        self._set_goal(self.patrol_points[pick], immediate=True)

    def _wants_to_check(self, spot, p):
        if p.hidden is spot:
            if self.saw_enter is spot:
                return True
            chance = C.KILLER_CHECK_CHANCE * (C.KILLER_BREATH_FACTOR if p.holding_breath else 1.0)
        else:
            chance = C.KILLER_CHECK_CHANCE
        return self.rng.random() < chance

    def _begin_check(self, spot, resume=False):
        self.checking = spot
        self.state = "check_hide"
        self.timer = -1.0                                           # < 0: still walking there
        self._resume_pause = resume
        self._set_goal((spot.enter[0], spot.enter[1], spot.level), immediate=True)

    def _do_check_hide(self, dt, p, ev):
        spot = self.checking
        if spot is None:
            self.state = "patrol"
            return
        if self.timer < 0:
            arrived = self._follow(dt, self._speed("investigate"), ev)
            near = math.hypot(self.x - spot.enter[0], self.z - spot.enter[1]) < 0.5 and self.level == spot.level
            if arrived or near:
                self.timer = 1.2                                    # reaching for the door / blanket
                self.path = []
            return
        self._face(spot.inside[0] - self.x, spot.inside[1] - self.z, dt, 8.0)
        self.timer -= dt
        if self.timer <= 0:
            self.checked.add(spot.id)
            if p.hidden is spot:
                ev.append(("found", spot))
                self.awareness, self.lost_timer = 1.0, 0.0
                self.last_known = (p.x, p.z, p.level)
                self.state, self.stun = "stunned", 0.7            # a moment to run before the swing
                self.checking = None
                self.saw_enter = None
                return
            self.checking = None
            if self._resume_pause:
                self.state = "pause"
                self.timer = 1.0
                self._spot_clock = 0.8
            else:
                self._begin_pause("search")

    # ------------------------------------------------------------------ movement
    def _set_goal(self, goal, immediate=False):
        self.goal = goal
        self.partial = False
        self.search = self.nav.begin_search((self.x, self.z, self.level), goal,
                                            self.nav.locked_cells(), partial=True)
        if immediate:
            self.repath = 0.5

    def _do_travel(self, dt, speed, ev, on_arrive):
        if self.goal is None:
            on_arrive()
            return
        arrived = self._follow(dt, speed, ev)
        if arrived:
            on_arrive()

    def _follow(self, dt, speed, ev):
        """Run the pending path search a little, then walk the path. True when the path is finished."""
        if self.search is not None and self.search.run(SEARCH_SLICE):
            if self.search.path is not None:
                self.path = list(self.search.path)[1:] if len(self.search.path) > 1 else []
                self.partial = not getattr(self.search, "reached", True)
                skip = 0                                           # (he walked on while thinking: do not turn back)
                for i, (wx, wz, wl) in enumerate(self.path[:6]):
                    if wl != self.level or not self._clear_line(wx, wz):
                        break
                    skip = i
                self.path = self.path[skip:]
            else:
                self.path = []
            self.search = None
        if self.search is not None and not self.path:
            self.moving = False
            return False                                           # still thinking
        if self.door_wait > 0:
            self.door_wait -= dt
            return False
        while self.path:                                           # (cut a corner only when the way on is clear)
            d = math.hypot(self.path[0][0] - self.x, self.path[0][1] - self.z)
            last = len(self.path) == 1
            if d < 0.1 or (last and d < 0.3) or (not last and d < 0.45 and self.path[1][2] == self.level
                                                 and self._clear_line(self.path[1][0], self.path[1][1])):
                self.path.pop(0)
            else:
                break
        if not self.path:
            return self.search is None
        wx, wz, _ = self.path[0]
        dx, dz = wx - self.x, wz - self.z
        d = math.hypot(dx, dz)
        step = min(speed * dt, d)
        mx, mz = dx / d * step, dz / d * step
        radius = C.KILLER_RADIUS - 0.03                            # (a little slimmer than his map of the house)
        if self.world.blocked(self.x + mx, self.z + mz, radius, self.level):
            if self._try_open_door(ev, dx / d, dz / d):                            # a closed door is in the way
                return False
        moved = False
        for tx, tz in ((self.x + mx, self.z + mz), (self.x + mx, self.z), (self.x, self.z + mz)):
            if not self.world.blocked(tx, tz, radius, self.level):
                self.x, self.z, moved = tx, tz, True
                break
        if not moved:                                              # slide round whatever it is
            for a in (0.6, -0.6, 1.2, -1.2, 1.9, -1.9):
                c, s = math.cos(a), math.sin(a)
                tx, tz = self.x + mx * c - mz * s, self.z + mx * s + mz * c
                if not self.world.blocked(tx, tz, radius, self.level):
                    self.x, self.z, moved = tx, tz, True
                    break
        if moved:
            self.moving = True
            self._face(dx, dz, dt, 9.0)
            self.anim += dt * speed * 2.3
            half = int(self.anim // math.pi)
            if half != self._step_half:
                self._step_half = half
                ev.append(("step", 1.0 if speed > 3 else 0.7))
        ny, nl = self.world.surface(self.x, self.z, self.level)
        self.level = nl
        self.foot_y += (ny - self.foot_y) * min(1.0, 14.0 * dt)
        return False

    def _clear_line(self, x, z):
        """Can he simply walk straight there (same floor, nothing in the way, no stairs; doors he opens)?"""
        n = int(math.hypot(x - self.x, z - self.z) / 0.4) + 1
        for i in range(n + 1):
            t = i / n
            if self.world.on_stairs(self.x + (x - self.x) * t, self.z + (z - self.z) * t, self.level):
                return False
        return bool(self.world.segments_clear(self.level, (self.x, self.z), [(x, z)], C.KILLER_RADIUS)[0])

    def _try_open_door(self, ev, ux=0.0, uz=0.0):
        """Open the closed, unlocked door he is walking into. True if one was opened/is opening."""
        best, best_d = None, 1.6
        for d in self.world.doors_by_level[self.level]:
            if d.blocking and not d.locked:
                x0, z0, x1, z1 = d.rect()
                ax, az = self.x + ux * 0.3, self.z + uz * 0.3
                if math.hypot(ax - min(max(ax, x0), x1), az - min(max(az, z0), z1)) > 0.45:
                    continue                                       # (that one is not in his way)
                dist = math.hypot(d.x - self.x, d.z - self.z)
                if dist < best_d:
                    best, best_d = d, dist
        if best is None:
            return False
        if best.target <= 0:
            best.target = math.pi / 2
            best.fast = False
            ev.append(("door", best))
        self.door_wait = 0.5
        return True

    def _face(self, dx, dz, dt, rate):
        if abs(dx) + abs(dz) < 1e-6:
            return
        want = math.atan2(dx, dz)
        diff = (want - self.yaw + math.pi) % (2 * math.pi) - math.pi
        self.yaw += diff * min(1.0, rate * dt)

    def _unstick(self, dt):
        """If he wants to walk but is not getting anywhere, re-plan; if that fails, snap to a clear cell."""
        wants = bool(self.path) and self.door_wait <= 0 and self.state not in ("pause", "attack", "stunned")
        if not wants:
            self._stuck_t = 0.0
            self._stuck_pos = (self.x, self.z)
            return
        self._stuck_t += dt
        if self._stuck_t < 0.7:
            return
        moved = math.hypot(self.x - self._stuck_pos[0], self.z - self._stuck_pos[1])
        self._stuck_t = 0.0
        self._stuck_pos = (self.x, self.z)
        if moved < 0.2:
            self._stuck_count = getattr(self, "_stuck_count", 0) + 1
            cell = self.nav.nearest_walkable(self.x, self.z, self.level, max_ring=4)
            if cell and self._stuck_count >= 2:
                self.x, self.z = self.nav.pos_of(cell[1], cell[2])
            if self._stuck_count >= 4 and self.state in ("patrol", "investigate", "search", "check_hide"):
                self._stuck_count = 0                              # give that place up and go somewhere else
                self.checking = None
                self._begin_pause("patrol")
                self.timer = 0.6
                return
            if self.goal:
                self._set_goal(self.goal, immediate=True)
        else:
            self._stuck_count = 0

    # ------------------------------------------------------------------ model
    def render_parts(self):
        """A tall man in a long coat, a sack mask and a hat, carrying a cleaver.
        Uses the human model (assets/models/person.obj) when it is there, boxes otherwise."""
        # called as Killer.render_parts(obj) for the intro's stand-in figure too, so no self.method()
        if people.available():
            parts = Killer._model_parts(self)
            if parts:
                return parts
        return Killer._box_parts(self)

    def _pose(self):
        """Shared animation numbers: (root matrix, people pose dict, right-arm angle)."""
        run = self.state in ("chase", "attack")
        bob = 0.04 * abs(math.sin(self.anim)) if self.moving else 0.0
        root = translate(self.x, self.foot_y + bob, self.z) @ rot_y(self.yaw)
        lean = 0.10 + (0.22 if run else 0.0)
        if self.state == "check_hide":
            lean = 0.12
        lean += getattr(self, "peer", 0.0)
        amount = (0.75 if run else 0.5) if self.moving else 0.03
        pose = people.walk_pose(self.anim, amount, lean)
        if self.knocked:                                   # down on his knees, slumped forward
            sink = min(1.0, self.down_t * 4.0) * min(1.0, max(0.0, self.stun) / 0.6)
            root = root @ translate(0, -0.40 * sink, 0)
            pose.update(lean=0.10 + 0.65 * sink, head=0.3 * sink,
                        hip_l=-0.25 * sink, hip_r=-0.15 * sink, knee_l=1.45 * sink, knee_r=1.5 * sink,
                        arm_l=-0.3 * sink, arm_r=-0.3 * sink)
        swing = math.sin(self.anim) * ((0.9 if run else 0.6) if self.moving else 0.04)
        pose["arm_l"] = pose.get("arm_l", 0.0) - 0.25 + (-0.9 if self.state == "check_hide" else 0.0)
        if self.state == "attack":
            t = min(1.0, self.attack_t / C.KILLER_WINDUP)
            ra = -2.6 * t if not self.attack_hit else -0.3
        elif self.knocked:
            ra = pose["arm_r"]
        else:
            ra = -0.7 - swing * 0.4
        pose["arm_r"] = ra
        pose["out_r"] = 0.12
        # the head hangs to one side and jerks now and then; the shoulders are hunched forward
        clock = time.monotonic() + (self.x * 3.7 + self.z * 1.3)
        twitch = max(0.0, math.sin(clock * 0.9)) ** 24 * math.sin(clock * 37.0) * 0.25
        pose["tilt"] = 0.22 + 0.05 * math.sin(clock * 0.7) + twitch
        pose["head"] = pose.get("head", 0.0) + 0.12 + twitch * 0.4
        pose["lean"] = pose.get("lean", 0.0) + 0.08
        pose["arm_len"] = ARM_LENGTH
        return root, pose

    def _model_parts(self):
        root, pose = Killer._pose(self)
        root = root @ scale_matrix(KILLER_SCALE, KILLER_SCALE, KILLER_SCALE)
        parts = people.dynamic_parts("killer", root, pose, owner="killer")
        if not parts:
            return None
        m = people.transforms(root, pose)
        head, arm, body = m["head"], m["arm_r"], m["torso"]

        def box(base, centre, size, tint, material, yaw=0.0):
            mm = base @ translate(*centre) @ rot_y(yaw) @ scale_matrix(*size)
            parts.append({"model": mm.astype(np.float32), "scale": np.array(size, np.float32) * KILLER_SCALE,
                          "material": material, "tint": tint, "emissive": False, "dynamic": True,
                          "owner": "killer"})

        coat, sack, rope = (0.17, 0.15, 0.15), (0.78, 0.62, 0.46), (0.5, 0.4, 0.28)
        dark, blood, apron = (0.02, 0.015, 0.015), (0.32, 0.03, 0.02), (0.42, 0.36, 0.30)
        legs = (m["thigh_l"], m["thigh_r"])
        # the sack: a lumpy burlap bag over the head, bunched and tied on top, roped at the neck
        box(head, (0.0, 1.68, 0.005), (0.25, 0.30, 0.20), sack, "burlap")
        box(head, (0.0, 1.675, 0.005), (0.20, 0.29, 0.25), sack, "burlap")          # (a cross shape rounds it off)
        box(head, (-0.03, 1.79, 0.01), (0.2, 0.05, 0.2), sack, "burlap", yaw=0.3)
        box(head, (0.02, 1.85, 0.0), (0.15, 0.07, 0.14), sack, "burlap")
        box(head, (0.03, 1.91, -0.01), (0.06, 0.08, 0.06), sack, "burlap")
        box(head, (0.03, 1.875, 0.0), (0.08, 0.025, 0.08), rope, "carpet")
        box(head, (0.0, 1.535, 0.0), (0.29, 0.06, 0.28), sack, "burlap")             # the sack's frayed hem
        box(body, (0.0, 1.56, 0.0), (0.21, 0.035, 0.21), rope, "carpet")             # noose
        box(body, (0.07, 1.44, 0.11), (0.025, 0.22, 0.025), rope, "carpet")          # its loose end
        # uneven eye holes with a wet glint inside, a mouth sewn shut, blood run down the cloth
        box(head, (-0.055, 1.715, 0.132), (0.06, 0.045, 0.01), dark, "carpet")
        box(head, (0.06, 1.700, 0.132), (0.04, 0.03, 0.01), dark, "carpet")
        box(head, (0.0, 1.605, 0.132), (0.10, 0.012, 0.01), dark, "carpet")
        for k in range(5):
            box(head, (-0.04 + k * 0.02, 1.605, 0.135), (0.005, 0.035, 0.006), (0.1, 0.07, 0.05), "carpet")
        for c, s in (((-0.06, 1.66, 0.134), (0.012, 0.075, 0.008)), ((0.065, 1.665, 0.134), (0.01, 0.05, 0.008)),
                     ((0.01, 1.565, 0.134), (0.02, 0.06, 0.008)), ((-0.08, 1.75, 0.134), (0.05, 0.03, 0.008))):
            box(head, c, s, blood, "carpet")
        for sx, size in ((-1, 0.014), (1, 0.010)):
            parts.append({"model": (head @ translate(sx * 0.055 + (0.005 if sx > 0 else 0), 1.712 - (0.012 if sx > 0 else 0),
                                    0.133) @ scale_matrix(size, size * 0.7, 0.004)).astype(np.float32),
                          "scale": np.array((size, size, 0.004), np.float32), "material": "glow",
                          "tint": (0.30, 0.26, 0.20), "emissive": True, "dynamic": True, "owner": "killer"})
        # long coat: flaps that swing with each leg, a back panel; a filthy butcher's apron over it
        for leg, sx in zip(legs, (-1, 1)):
            box(leg, (sx * 0.12, 0.66, -0.02), (0.22, 0.56, 0.30), coat, "carpet")
            box(leg, (sx * 0.10, 0.70, 0.165), (0.19, 0.50, 0.02), apron, "carpet")
            box(leg, (sx * 0.09, 0.62, 0.177), (0.08, 0.22, 0.01), blood, "carpet")
        box(body, (0.0, 1.15, 0.155), (0.34, 0.42, 0.03), apron, "carpet")
        box(body, (0.05, 1.08, 0.172), (0.15, 0.12, 0.01), blood, "carpet")
        box(body, (-0.08, 1.25, 0.172), (0.06, 0.18, 0.01), blood, "carpet")
        box(body, (0.0, 0.96, 0.0), (0.40, 0.06, 0.29), (0.08, 0.06, 0.05), "wall")  # belt
        for sx in (-1, 1):                                                           # meat hooks on chains
            box(body, (sx * 0.19, 0.84, 0.06), (0.012, 0.2, 0.012), (0.6, 0.6, 0.6), "metal")
            box(body, (sx * 0.19, 0.73, 0.085), (0.012, 0.012, 0.06), (0.6, 0.55, 0.5), "metal")
            box(body, (sx * 0.19, 0.75, 0.115), (0.012, 0.05, 0.012), (0.6, 0.55, 0.5), "metal")
        # the cleaver in his right hand (hand at about (0.36, 0.80) in model space): big, chipped, bloody
        box(arm, (0.37, 0.76, 0.04), (0.045, 0.22, 0.045), (0.3, 0.2, 0.13), "wood")
        box(arm, (0.37, 0.55, 0.13), (0.02, 0.24, 0.27), (1.5, 1.5, 1.6), "metal")
        box(arm, (0.37, 0.46, 0.15), (0.024, 0.07, 0.23), blood, "carpet")
        box(arm, (0.37, 0.56, 0.255), (0.024, 0.2, 0.03), blood, "carpet")
        return parts
    def _box_parts(self):
        run = self.state in ("chase", "attack")
        bob = 0.04 * abs(math.sin(self.anim)) if self.moving else 0.0
        root = translate(self.x, self.foot_y + bob, self.z) @ rot_y(self.yaw)
        lean = 0.16 + (0.26 if run else 0.0)
        if self.state == "check_hide":
            lean = 0.12
        lean += getattr(self, "peer", 0.0)                 # bending down to look into something
        if self.knocked:                                   # down on his knees, slumped forward
            sink = min(1.0, self.down_t * 4.0) * min(1.0, max(0.0, self.stun) / 0.6)
            root = root @ translate(0, -0.48 * sink, 0)
            lean = 0.16 + 0.75 * sink
        body = root @ translate(0, 0.95, 0) @ rot_x(lean) @ translate(0, -0.95, 0)
        swing = math.sin(self.anim) * ((0.9 if run else 0.6) if self.moving else 0.04)
        parts = []
        # a black figure: long dark coat, dark trousers and hat, a stained burlap sack over his head
        coat, trouser, boot = (0.20, 0.18, 0.18), (0.15, 0.15, 0.17), (0.07, 0.065, 0.06)
        mask, hat, hand = (1.25, 1.0, 0.68), (0.11, 0.10, 0.10), (1.9, 1.5, 1.3)
        cloth = {coat: "carpet", trouser: "carpet", boot: "wall", mask: "carpet", hat: "carpet", hand: "skin"}

        def add(base, centre, scale, tint, material=None, emissive=False, pivot=None, angle=0.0):
            material = material or cloth.get(tint, "skin")
            m = base
            if pivot is None:
                m = m @ translate(*centre)
            else:
                m = (m @ translate(*pivot) @ rot_x(angle)
                     @ translate(centre[0] - pivot[0], centre[1] - pivot[1], centre[2] - pivot[2]))
            m = m @ scale_matrix(*scale)
            parts.append({"model": m.astype(np.float32), "scale": np.array(scale, np.float32),
                          "material": material, "tint": tint, "emissive": emissive, "dynamic": True,
                          "owner": "killer"})

        for sx, sgn in ((-1, 1), (1, -1)):                          # legs + boots
            hip = (sx * 0.14, 0.95, 0)
            add(root, (sx * 0.14, 0.50, 0), (0.19, 0.90, 0.22), trouser, pivot=hip, angle=sgn * swing)
            add(root, (sx * 0.14, 0.07, 0.05), (0.19, 0.14, 0.32), boot, pivot=hip, angle=sgn * swing)
        add(body, (0, 0.78, 0), (0.66, 0.60, 0.40), coat)           # coat skirt
        add(body, (0, 1.35, 0), (0.62, 0.72, 0.36), coat)           # torso
        add(body, (0, 1.88, 0.06), (0.26, 0.30, 0.28), mask)        # sack mask
        for sx in (-1, 1):
            add(body, (sx * 0.06, 1.92, 0.205), (0.05, 0.045, 0.02), (0.02, 0.02, 0.02), "wall")   # eye holes
        add(body, (0, 1.80, 0.205), (0.09, 0.02, 0.02), (0.25, 0.04, 0.03), "wall")                  # stitched mouth
        add(body, (0, 1.71, 0.06), (0.24, 0.05, 0.26), (0.45, 0.35, 0.25), "carpet")                 # rope at the neck
        add(body, (0, 2.05, 0.06), (0.44, 0.03, 0.44), hat)         # hat brim
        add(body, (0, 2.13, 0.06), (0.28, 0.14, 0.28), hat)         # hat crown
        # left arm
        la = -0.35 + (-0.9 if self.state == "check_hide" else 0.0) + swing * 0.7
        add(body, (-0.40, 1.27, 0), (0.14, 0.72, 0.14), coat, pivot=(-0.40, 1.62, 0), angle=la)
        add(body, (-0.40, 0.88, 0), (0.12, 0.14, 0.14), hand, pivot=(-0.40, 1.62, 0), angle=la)
        # right arm + cleaver (raised during the windup, slammed down on impact)
        if self.state == "attack":
            t = min(1.0, self.attack_t / C.KILLER_WINDUP)
            ra = -2.6 * t if not self.attack_hit else -0.3
        else:
            ra = -0.9 - swing * 0.5
        piv = (0.40, 1.62, 0)
        add(body, (0.40, 1.27, 0), (0.14, 0.72, 0.14), coat, pivot=piv, angle=ra)
        add(body, (0.40, 0.88, 0), (0.12, 0.14, 0.14), hand, pivot=piv, angle=ra)
        add(body, (0.40, 0.72, 0.02), (0.05, 0.34, 0.05), (0.45, 0.3, 0.2), "wood", pivot=piv, angle=ra)  # handle
        add(body, (0.40, 0.50, 0.10), (0.03, 0.22, 0.22), (1.6, 1.6, 1.7), material="metal",
            pivot=piv, angle=ra)                                                                  # blade
        return parts


def player_view(x, z, level, eye, hidden=None, holding_breath=False, crouching=False,
                sprinting=False, flashlight_on=True, room=None):
    """Small struct describing the player for the killer's senses (also handy in tests)."""
    return SimpleNamespace(x=x, z=z, level=level, eye=np.asarray(eye, float), hidden=hidden,
                           holding_breath=holding_breath, crouching=crouching,
                           sprinting=sprinting, flashlight_on=flashlight_on, room=room)
