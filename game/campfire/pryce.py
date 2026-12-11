"""THE LAST CAMPFIRE - Mr. Pryce: the host by day, the hunter by night.

In the vertical slice he never attacks. Two layers:
  * scripted: walk to a point, stand, face someone, talk (the story drives these);
  * stalk: silent shadowing in the trees while you carry wood back from his pile. Fair and readable:
    - he keeps 18-30 m away, behind tree trunks, out of the centre of your view;
    - his lantern is lit (you can always see him coming: the brief's "a cue before danger");
    - looked at (in your view, line of sight clear) he FREEZES - the lantern hangs still in the trees;
    - lit by your flashlight he DUCKS: the lantern goes out and he steps behind the nearest trunk;
    - walk at him and he backs off into the dark; a twig snaps now and then when you are not looking;
    - when you reach the fire he LEAVES (fire = safety).
Every state change records a reason for the F4 overlay.
"""
import math

import numpy as np

from . import layout as L

WALK_SPEED = 1.35
STALK_SPEED = 1.7
HURRY_SPEED = 3.0
BAND = (18.0, 30.0)                 # distance he keeps while stalking
SEEN_TIME = 0.5                     # seconds in your view (with a clear line) before he counts as "seen"
DUCK_TIME = 5.0
SAFE_FIRE = 11.0                    # he will not come closer than this to a burning fire
RADIUS = 0.3


class Pryce:
    def __init__(self, world, char=None):
        self.world = world
        self.char = char                         # characters.Character or None (no model: invisible)
        self.x, self.z = L.PRYCE_PORCH
        self.y = world.ground_y(self.x, self.z)
        self.yaw = math.pi                       # facing the road (+z)
        self.state = "porch"                     # porch, walk, stand, stalk, freeze, duck, retreat, leave, gone
        self.reason = "start"
        self.visible = True
        self.lantern = False
        self.lantern_level = 0.0                 # smoothed 0..1 (the light fades in/out)
        self.target = None
        self.path = []
        self.speed = 0.0
        self.on_arrive = None
        self.face_target = None
        self.clip = None
        self.timer = 0.0
        self.seen_t = 0.0
        self.times_seen = 0
        self.times_lit = 0
        self.twig_cd = 6.0
        self.retarget_t = 0.0
        self.events = []                         # ("seen",) ("lit",) ("twig", x, z) ("left",) this frame
        self.log = []                            # (time, state, reason) - the F4 history
        self.t = 0.0

    # ------------------------------------------------------------------ helpers
    def place(self, x, z, yaw=None, clip="idle"):
        """Stand him at a spot (same call as the friends' NPC.place; used by probes and tests)."""
        self.stand(x, z, clip=clip)
        self.y = self.world.ground_y(x, z)
        self.visible = True
        if yaw is not None:
            self.yaw = yaw

    def set_state(self, state, reason):
        if state != self.state:
            self.state, self.reason = state, reason
            self.log.append((round(self.t, 1), state, reason))
            self.log = self.log[-8:]

    def walk_to(self, points, speed=WALK_SPEED, on_arrive=None, state="walk"):
        """Follow a list of (x, z) points (scripted)."""
        self.path = [tuple(p) for p in points]
        self.speed = speed
        self.on_arrive = on_arrive
        self.visible = True
        self.set_state(state, "script")

    def stand(self, x=None, z=None, face=None, clip=None):
        if x is not None:
            self.x, self.z = x, z
            self.y = self.world.ground_y(x, z)
        self.path = []
        self.face_target = face
        self.clip = clip
        self.visible = True
        self.set_state("stand", "script")

    def hide(self):
        self.visible = False
        self.lantern = False
        self.path = []
        self.set_state("gone", "script")

    def hand(self):
        """World position of his right hand (the lantern), or a guess without the model."""
        if self.char is not None and self.char.keys is not None:
            try:
                return np.asarray(self.char.point("DEF-hand.R", self.x, self.y, self.z, self.yaw), float)
            except Exception:
                pass
        return np.array([self.x + 0.35 * math.cos(self.yaw), self.y + 0.85, self.z - 0.35 * math.sin(self.yaw)])

    def _move_toward(self, tx, tz, speed, dt):
        dx, dz = tx - self.x, tz - self.z
        d = math.hypot(dx, dz)
        if d < 0.05:
            return True
        step = min(d, speed * dt)
        nx, nz = self.x + dx / d * step, self.z + dz / d * step
        nx, nz, hit = self.world.collide(nx, nz, RADIUS)
        if hit and math.hypot(nx - self.x, nz - self.z) < step * 0.3:      # stuck on a trunk: sidestep
            px, pz = -dz / d, dx / d
            nx, nz, _ = self.world.collide(self.x + px * step, self.z + pz * step, RADIUS)
        self.x, self.z = nx, nz
        self.y = self.world.ground_y(nx, nz)
        want = math.atan2(dx, dz)                                           # model faces +z
        da = (want - self.yaw + math.pi) % (2 * math.pi) - math.pi
        self.yaw += da * min(1.0, dt * 6.0)
        self.moving = step / max(dt, 1e-6)
        return d < 0.35

    def _face(self, x, z, dt):
        want = math.atan2(x - self.x, z - self.z)
        da = (want - self.yaw + math.pi) % (2 * math.pi) - math.pi
        self.yaw += da * min(1.0, dt * 4.0)

    # ------------------------------------------------------------------ per frame
    def update(self, dt, player, flash_on, fire_size):
        """player: campfire.player.Player. Returns nothing; read .events."""
        self.t += dt
        self.events = []
        self.moving = 0.0
        if self.state in ("walk", "leave", "retreat") and self.path:
            sp = self.speed if self.state == "walk" else (HURRY_SPEED if self.state == "leave" else STALK_SPEED)
            if self._move_toward(self.path[0][0], self.path[0][1], sp, dt):
                self.path.pop(0)
                if not self.path:
                    cb, self.on_arrive = self.on_arrive, None
                    if self.state == "leave":
                        self.hide()
                        self.events.append(("left",))
                    elif self.state == "retreat":
                        self.lantern = True
                        self.set_state("stalk", "backed off far enough")
                    else:
                        self.set_state("stand", "arrived")
                    if cb:
                        cb()
        elif self.state == "stand" and self.face_target is not None:
            self._face(self.face_target[0], self.face_target[1], dt)
        elif self.state in ("stalk", "freeze", "duck"):
            self._stalk(dt, player, flash_on, fire_size)
        on = self.lantern and self.visible
        self.lantern_level += ((1.0 if on else 0.0) - self.lantern_level) * min(1.0, dt * (6.0 if on else 9.0))
        if self.char is not None:
            if self.state == "stand":
                clip = self.clip or "idle"
            elif self.moving > 0.2:
                clip = "walk_formal" if self.moving < 2.2 else "walk"
            else:
                clip = "idle"
            self.char.update(dt, self.moving, clip=clip)

    # ------------------------------------------------------------------ the stalk
    def start_stalk(self, player):
        """Appear in the trees behind you, lantern lit, ~25 m away."""
        spot = self._cover_spot(player, prefer_behind=True)
        if spot is None:
            back = -player.flat_front
            spot = (player.x + back[0] * 26.0, player.z + back[2] * 26.0)
        self.x, self.z = self.world.collide(spot[0], spot[1], RADIUS)[:2]
        self.y = self.world.ground_y(self.x, self.z)
        self.visible = True
        self.lantern = True
        self.lantern_level = 0.0
        self.seen_t = 0.0
        self.retarget_t = 0.0
        self.set_state("stalk", "you left the fire's light")

    def stop_stalk(self, reason="you reached the fire"):
        """Walk off into the dark and vanish (away from the player)."""
        if self.state in ("gone", "leave"):
            return
        away = np.array([self.x - L.FIRE[0], self.z - L.FIRE[1]])
        n = np.linalg.norm(away)
        away = away / n if n > 1e-6 else np.array([1.0, 0.0])
        self.lantern = False
        self.path = [(self.x + away[0] * 30.0, self.z + away[1] * 30.0)]
        self.set_state("leave", reason)

    def in_view(self, player, cone=32.0):
        """You are looking his way (within `cone` degrees) with a clear line between you."""
        d = player.distance(self.x, self.z)
        if d > 60.0 or player.view_angle(self.x, self.z) > cone:
            return False
        return not self.world.sight_blocked(player.x, player.z, self.x, self.z)

    def lit_by_flash(self, player, flash_on):
        if not flash_on:
            return False
        d = player.distance(self.x, self.z)
        if d > 32.0:
            return False
        e = player.eye
        to = np.array([self.x, self.y + 1.3, self.z]) - e
        to /= max(np.linalg.norm(to), 1e-6)
        return float(np.dot(to, player.front)) > math.cos(math.radians(16.0)) and \
            not self.world.sight_blocked(player.x, player.z, self.x, self.z)

    def _cover_spot(self, player, prefer_behind=False, hide=False):
        """A point just behind a tree trunk (from the player's side) in the distance band."""
        W = self.world
        lv = W.level
        idx = W.nearest_trees(player.x, player.z, BAND[1] + 4.0)
        if len(idx) == 0:
            return None
        tx, tz = lv.tree_xz[idx, 0], lv.tree_xz[idx, 1]
        r = lv.tree_r[idx]
        dx, dz = tx - player.x, tz - player.z
        d = np.hypot(dx, dz)
        ok = (d > BAND[0]) & (d < BAND[1]) & (r > 0.16)
        fx, fz = L.FIRE
        ok &= np.hypot(tx - fx, tz - fz) > SAFE_FIRE + 4.0
        if not ok.any():
            return None
        f = player.flat_front
        facing = (dx * f[0] + dz * f[2]) / np.maximum(d, 1e-6)              # 1 = straight ahead of you
        score = np.abs(d - 23.0) * 0.25 + np.hypot(tx - self.x, tz - self.z) * 0.05
        score += np.where(facing > 0.5, 6.0, 0.0)                           # never in the middle of your view
        if prefer_behind:
            score += facing * 3.0
        score = np.where(ok, score, 1e9)
        i = int(np.argmin(score))
        # stand just behind the trunk and to one side: peeking round it, his lantern visible (fair play:
        # the brief's "always a cue before danger"), his body half hidden
        ux, uz = dx[i] / d[i], dz[i] / d[i]
        back = r[i] + RADIUS + 0.2
        side = 0.0 if hide else (r[i] + 0.5) * (1.0 if (i % 2) else -1.0)
        return (tx[i] + ux * back - uz * side, tz[i] + uz * back + ux * side)

    def _stalk(self, dt, player, flash_on, fire_size):
        d = player.distance(self.x, self.z)
        fx, fz = L.FIRE
        if fire_size > 0.2 and player.distance(fx, fz) < SAFE_FIRE + 2.0:
            self.stop_stalk("you reached the fire")
            return
        seen = self.in_view(player)
        self.seen_t = self.seen_t + dt if seen else max(0.0, self.seen_t - dt * 2.0)
        if self.state != "duck" and self.lit_by_flash(player, flash_on) and self.lantern_level > 0.05:
            self.times_lit += 1
            self.lantern = False
            self.timer = DUCK_TIME
            spot = self._cover_spot(player, hide=True) or (self.x, self.z)
            self.path = [spot]
            self.events.append(("lit",))
            self.set_state("duck", "your flashlight found him")
            return
        if self.state == "duck":
            self.timer -= dt
            if self.path:
                if self._move_toward(self.path[0][0], self.path[0][1], STALK_SPEED, dt):
                    self.path = []
            if self.timer <= 0.0:
                if self.times_lit >= 2:
                    self.stop_stalk("lit twice: he gives up for tonight")
                else:
                    self.lantern = True
                    self.set_state("stalk", "you looked away")
            return
        if self.seen_t >= SEEN_TIME:
            if self.state != "freeze":
                self.times_seen += 1
                self.events.append(("seen",))
                self.set_state("freeze", "you are looking at him")
            self._face(player.x, player.z, dt)
            if d < 12.0:                                                    # you walk at him: he backs off
                self._retreat(player, "you came toward him")
            return
        if self.state == "freeze":
            self.set_state("stalk", "you looked away")
        if d < 13.0:
            self._retreat(player, "too close")
            return
        self.retarget_t -= dt
        if self.retarget_t <= 0.0 or not self.path:
            self.retarget_t = 1.5
            spot = self._cover_spot(player)
            self.path = [spot] if spot is not None else []
        if self.path:
            speed = HURRY_SPEED if d > BAND[1] + 6.0 else STALK_SPEED
            if self._move_toward(self.path[0][0], self.path[0][1], speed, dt):
                self.path = []
                self._face(player.x, player.z, dt)
        else:
            self._face(player.x, player.z, dt)
        # a twig snaps under his boot: only while he moves, you are not looking, and not too often
        self.twig_cd -= dt
        if self.twig_cd <= 0.0 and self.moving > 0.5 and not seen and d < 26.0:
            self.twig_cd = 9.0 + 5.0 * (math.sin(self.t * 1.7) * 0.5 + 0.5)
            self.events.append(("twig", self.x, self.z))

    def _retreat(self, player, reason):
        away = np.array([self.x - player.x, self.z - player.z])
        n = np.linalg.norm(away)
        away = away / n if n > 1e-6 else np.array([0.0, 1.0])
        self.lantern = False
        self.path = [(self.x + away[0] * 14.0, self.z + away[1] * 14.0)]
        self.set_state("retreat", reason)
