"""The man in the woods (Episode 1): ONE real figure who watches you from cover.

He always has a real place in the world (x, z, level), a facing, an animation and a state. He hides
behind real things - pine trunks, the corners of the house, the shed, the parked car, door frames,
window frames, the top of the stairs - so that only a sliver of him shows. The trunk (or wall) is real
geometry, so the depth buffer hides the rest of him: no special shader, no cut-out.

COVER  (build_covers) a list of Cover(x, z, r, kind, level, name):
    trunk     every pine (world.trees: position, trunk radius, height)
    corner    the outside corners of the house, the garage and the shed
    car       the parked car
    jamb      both sides of every doorway (indoors and out)
    window    both sides of every window (he stands inside, you look in from outside)
    stairtop  the top of each staircase (the floor edge hides his legs)
    dark      the inside corners of every room (no cover at all: only darkness)

HIDING  for a viewer, the hiding position is on the far side of the cover:
    cover + away_from_viewer * (radius + depth) + sideways * offset
and the offset is searched so the number of body sample points you can really see (line of sight
through the world's walls, doors and furniture, and past every trunk's real radius) matches the pose:
    peek 1-2 points (a shoulder, a hand)   half 3-5   stand 6-8 (in the open)
The fully hidden position (0 points) is where he ducks to.

STATES   away -> approach -> watch -> duck -> hidden -> (relocate: away, cooldown, another cover)
         any state -> leave (you came too close, or something else is going on) -> away
He never pops: he only appears where no part of him can be seen, he only steps out while you look
somewhere else (more than ~50 degrees away), and he only vanishes while no part of him is in view.

SEEN   a sighting counts when, for SEEN_TIME seconds in a row: a body sample point is inside your view
(SEEN_DOT), within range, with clear line of sight, and his room's draw bucket was really drawn.

OPPORTUNITIES (house_sitter_nights.SIGHTINGS) are data:
    dict(id, night, viewer="player"|"camera"|"mark", rooms=(...) or region=(x0, z0, x1, z1), level,
         cover=(kinds...), names=(name prefixes...), dist=(near, far), pose="peek"|"half"|"stand",
         when="storm"|"tv_on"|"driving"|..., near=retreat distance, cone=degrees, max=appearances,
         cooldown=(lo, hi), keep=(rooms that must be drawn for him), mark=dict(...) for the handprint)
"""
import math
import random
from collections import namedtuple

import numpy as np

from . import config as C

YARD = "yard"
SEEN_TIME = 0.6                                  # seconds of real visibility for a sighting to count
SEEN_DOT = 0.80                                  # "in view": within ~37 degrees of where you look
AWARE_DOT = math.cos(math.radians(50.0))         # inside this cone he does not move into view
CAM_DOT = math.cos(math.radians(72.0 * 0.62))    # the home cameras' cone (= Cameras.sees)
CAM_RANGE = 12.0
PER_NIGHT = 3                                    # at most this many appearances in one night
TICK = 0.1                                       # visibility is measured 10 times a second
HEIGHT = 1.86
WALK, RUN, STEP = 1.25, 3.4, 0.55                # m/s: walking, running away, stepping out from cover

# body sample points of a man facing the viewer: (name, sideways, height); sideways + = viewer's right
SAMPLES = (("head", 0.0, 1.70), ("shoulder_l", -0.21, 1.46), ("shoulder_r", 0.21, 1.46),
           ("hand_l", -0.28, 0.88), ("hand_r", 0.28, 0.88), ("hips", 0.0, 1.02),
           ("foot_l", -0.11, 0.12), ("foot_r", 0.11, 0.12))
NAMES = tuple(s[0] for s in SAMPLES)
POSES = {"peek": (1, 2), "half": (3, 5), "stand": (6, 8)}
OFFSETS = (0.0, 0.05, -0.05, 0.1, -0.1, 0.15, -0.15, 0.2, -0.2, 0.26, -0.26, 0.32, -0.32, 0.4, -0.4,
           0.5, -0.5, 0.62, -0.62, 0.75, -0.75)

Cover = namedtuple("Cover", "x z r kind level name h")


# ====================================================================== geometry: what can be seen
def _ray_aabb_many(o, d, mn, mx):
    """o, d: (K, 3) ray origins and unit directions; mn, mx: (B, 3) boxes -> (K, B) entry distances."""
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    inv = 1.0 / d
    t1 = (mn[None, :, :] - o[:, None, :]) * inv[:, None, :]
    t2 = (mx[None, :, :] - o[:, None, :]) * inv[:, None, :]
    tmin = np.max(np.minimum(t1, t2), axis=-1)
    tmax = np.min(np.maximum(t1, t2), axis=-1)
    hit = tmax >= np.maximum(tmin, 0.0)
    return np.where(hit, np.maximum(tmin, 0.0), np.inf)


def sight_many(world, a, b, level):
    """Vectorised World.has_sight: rays a[k] -> b[k] (both (K, 3)) on one level -> bool (K,).
    Blocked by walls, tall furniture and closed doors, exactly like has_sight."""
    a = np.asarray(a, float).reshape(-1, 3)
    b = np.asarray(b, float).reshape(-1, 3)
    if len(a) == 1 and len(b) > 1:
        a = np.repeat(a, len(b), axis=0)
    d = b - a
    dist = np.linalg.norm(d, axis=1)
    ok = np.ones(len(b), bool)
    tiny = dist < 1e-6
    dn = d / np.maximum(dist, 1e-6)[:, None]
    lo = np.minimum(a.min(axis=0), b.min(axis=0)) - 0.01
    hi = np.maximum(a.max(axis=0), b.max(axis=0)) + 0.01
    mn, mx = world.cmin3[level], world.cmax3[level]
    near = np.all(mx >= lo, axis=1) & np.all(mn <= hi, axis=1)
    if near.any():
        t = _ray_aabb_many(a, dn, mn[near], mx[near]).min(axis=1)
        ok &= t >= dist - 0.05
    for door in world.doors_by_level[level]:
        if door.kind == "door" and door.angle < 0.35:
            x0, z0, x1, z1 = door.rect()
            dmn = np.array([[x0, door.y0, z0]])
            dmx = np.array([[x1, door.y0 + door.height, z1]])
            if np.any(dmx[0] < lo) or np.any(dmn[0] > hi):
                continue
            t = _ray_aabb_many(a, dn, dmn, dmx)[:, 0]
            ok &= t >= dist - 0.05
    return ok | tiny


class Seer:
    """Line of sight in the real world, for many points at once (walls, closed doors, furniture, the
    floor between storeys, and the real radius of every pine trunk)."""

    def __init__(self, world, covers):
        self.w = world
        tr = [c for c in covers if c.kind == "trunk"]
        self.tx = np.array([[c.x, c.z] for c in tr], float).reshape(-1, 2)
        self.tr = np.array([c.r for c in tr], float)
        self.th = np.array([c.h for c in tr], float)
        self.holes = {}                                    # level -> stair openings in that floor
        for st in world.stairs:
            self.holes.setdefault(st.upper, []).append(st.rect)
        self.floors = {}                                   # level -> room rects that have a floor
        for r in world.room_list:
            self.floors.setdefault(r.level, []).append(r.rect)

    def trunk_clear(self, a, b):
        """(K,) rays a -> b not passing through any trunk (a cone of 7 sides, radius at that height)."""
        if not len(self.tx):
            return np.ones(len(b), bool)
        a2, b2 = a[:, [0, 2]], b[:, [0, 2]]
        lo = np.minimum(a2.min(axis=0), b2.min(axis=0)) - 1.0
        hi = np.maximum(a2.max(axis=0), b2.max(axis=0)) + 1.0
        sel = np.all((self.tx >= lo) & (self.tx <= hi), axis=1)
        if not sel.any():
            return np.ones(len(b), bool)
        T, R, H = self.tx[sel], self.tr[sel], self.th[sel]
        d = b2 - a2                                                       # (K, 2)
        L2 = np.maximum(np.sum(d * d, axis=1), 1e-9)
        t = np.sum((T[None, :, :] - a2[:, None, :]) * d[:, None, :], axis=2) / L2[:, None]   # (K, M)
        t = np.clip(t, 0.0, 1.0)
        cx = a2[:, None, :] + d[:, None, :] * t[:, :, None]
        dist = np.linalg.norm(T[None, :, :] - cx, axis=2)
        y = a[:, None, 1] + (b[:, None, 1] - a[:, None, 1]) * t
        r = 0.9 * R[None, :] * np.clip(1.0 - 0.75 * (y + 0.2) / (0.92 * H[None, :]), 0.0, 1.0)
        hit = (dist < r) & (t > 0.0) & (t < 1.0) & (y < 0.92 * H[None, :])
        return ~hit.any(axis=1)

    def _floor_blocks(self, x, z, level):
        """Is there a floor slab at (x, z) on `level` (not over a stair opening)?"""
        for x0, z0, x1, z1 in self.holes.get(level, ()):
            if x0 <= x <= x1 and z0 <= z <= z1:
                return False
        for x0, z0, x1, z1 in self.floors.get(level, ()):
            if x0 <= x <= x1 and z0 <= z <= z1:
                return True
        return False

    def clear(self, eye, eye_level, pts, pt_level):
        """Line of sight from one eye to many points (K, 3) on `pt_level` -> bool (K,)."""
        pts = np.asarray(pts, float).reshape(-1, 3)
        eye = np.asarray(eye, float).reshape(1, 3)
        a = np.repeat(eye, len(pts), axis=0)
        if eye_level == pt_level or eye_level is None or pt_level is None:
            lvl = pt_level if pt_level is not None else (eye_level or 0)
            return sight_many(self.w, a, pts, lvl) & self.trunk_clear(a, pts)
        # between storeys: split each ray where it crosses a floor, test each piece on its own level
        lo, hi = sorted((eye_level, pt_level))
        ok = self.trunk_clear(a, pts)
        start = a.copy()
        cur = eye_level
        step = 1 if pt_level > eye_level else -1
        for lv in range(eye_level, pt_level, step):
            boundary = C.LEVEL_Y[max(lv, lv + step)]
            dy = pts[:, 1] - a[:, 1]
            t = np.where(np.abs(dy) > 1e-6, (boundary - a[:, 1]) / np.where(np.abs(dy) > 1e-6, dy, 1.0), -1.0)
            bad = (t <= 0.0) | (t >= 1.0)
            cross = a + (pts - a) * np.clip(t, 0.0, 1.0)[:, None]
            ok &= ~bad
            ok &= sight_many(self.w, start, cross, cur)
            upper = max(lv, lv + step)
            for k in np.nonzero(ok)[0]:
                if self._floor_blocks(cross[k, 0], cross[k, 2], upper):
                    ok[k] = False
            start, cur = cross, lv + step
        ok &= sight_many(self.w, start, pts, pt_level)
        return ok


def body_points(x, foot_y, z, eye, scale=HEIGHT / 1.83):
    """World positions (8, 3) of the body sample points of a man at (x, z) facing `eye`."""
    fx, fz = float(eye[0]) - x, float(eye[2]) - z
    n = math.hypot(fx, fz) or 1.0
    fx, fz = fx / n, fz / n
    rx, rz = -fz, fx                                   # the viewer's right, seen from the viewer
    out = np.empty((len(SAMPLES), 3))
    for i, (_, s, h) in enumerate(SAMPLES):
        out[i] = (x + rx * s, foot_y + h * scale, z + rz * s)
    return out


# ====================================================================== cover
def build_covers(world):
    """Everything he can hide behind, from the real world."""
    out = []
    for i, (x, z, r, h) in enumerate(getattr(world, "trees", ())):
        out.append(Cover(float(x), float(z), float(r) * 0.85, "trunk", 0, f"trunk:{i}", float(h)))

    def inside(x, z, level):
        return any(r.level == level and r.contains(x, z) for r in world.room_list)

    seen = set()
    for r in world.room_list:
        if r.level != 0:
            continue
        x0, z0, x1, z1 = r.rect
        for cx, cz in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
            if (cx, cz) in seen:
                continue
            seen.add((cx, cz))
            quads = sum(inside(cx + dx, cz + dz, 0) for dx in (-0.25, 0.25) for dz in (-0.25, 0.25))
            if quads == 1:                                  # a convex outside corner
                out.append(Cover(cx, cz, 0.0, "corner", 0, f"corner:{r.id}:{cx:g}:{cz:g}", 3.0))
    car = getattr(world, "car", None)
    if car is not None:
        hx, hz = car.home
        out.append(Cover(float(hx), float(hz), 0.95, "car", 0, "car", 1.4))
    for d in world.doors:
        if d.kind not in ("door", "arch"):
            continue
        lvl = world._level_of(d.a) if d.a in world.rooms else world._level_of(d.b)
        for s in (-1, 1):
            if d.axis == "x":
                x, z = d.x + s * d.width / 2, d.z
            else:
                x, z = d.x, d.z + s * d.width / 2
            out.append(Cover(float(x), float(z), 0.0, "jamb", lvl, f"jamb:{d.id}:{s}", 2.1))
    for win in world.windows:
        room = world.rooms.get(win.room)
        if room is None:
            continue
        x0, z0, x1, z1 = room.rect
        for s in (-1, 1):
            along = win.at + s * win.width / 2
            x, z = {"N": (along, z0), "S": (along, z1), "W": (x0, along), "E": (x1, along)}[win.side]
            out.append(Cover(float(x), float(z), 0.0, "window", room.level, f"window:{win.room}:{win.side}:{s}", 2.0))
    for st in world.stairs:
        x0, z0, x1, z1 = st.rect
        if st.axis == "z":
            x, z = (x0 + x1) / 2, st.top
        else:
            x, z = st.top, (z0 + z1) / 2
        out.append(Cover(float(x), float(z), 0.0, "stairtop", st.upper, f"stairtop:{st.id}", 2.0))
    for r in world.room_list:
        x0, z0, x1, z1 = r.rect
        for cx, cz in ((x0 + 0.45, z0 + 0.45), (x1 - 0.45, z0 + 0.45), (x0 + 0.45, z1 - 0.45), (x1 - 0.45, z1 - 0.45)):
            out.append(Cover(cx, cz, 0.0, "dark", r.level, f"dark:{r.id}:{cx:g}:{cz:g}", 2.0))
    return out


# ====================================================================== the man himself
class Stalker:
    def __init__(self, world, table, per_night=PER_NIGHT, seed=11):
        self.w = world
        self.table = list(table)
        self.by_id = {o["id"]: o for o in self.table}
        self.per_night = per_night
        self.covers = build_covers(world)
        self.cxz = np.array([[c.x, c.z] for c in self.covers], float).reshape(-1, 2)
        self.clevel = np.array([c.level for c in self.covers])
        self.ckind = np.array([c.kind for c in self.covers])
        self.seer = Seer(world, self.covers)
        self.rng = random.Random(seed)
        self.body = None                       # a characters.Character (set by the episode)
        self.found = set()                     # opportunity ids you have really seen (saved)
        self.counts = {}                       # night -> appearances (saved)
        self.opp_counts = {}                   # (night, id) -> appearances
        self.cooldown = 0.0                    # seconds until he may appear again (saved)
        self.marks = {}                        # opportunity id -> the handprint he left (this night)
        self.drawn = set()                     # buckets the last real frame drew (set by the episode)
        self.night = 0
        self.reset_night()

    @property
    def total(self):
        return len(self.table)

    # ------------------------------------------------------------------ saves
    def save_state(self):
        return {"found": sorted(self.found), "counts": {str(k): int(v) for k, v in self.counts.items()},
                "cooldown": round(float(self.cooldown), 2)}

    def load(self, data, legacy_found=()):
        """Restore from a save (missing keys: a clean state; `legacy_found`: the old save's list)."""
        self.found = {s for s in legacy_found if isinstance(s, str) and s in self.by_id}
        self.counts, self.cooldown = {}, 0.0
        if isinstance(data, dict):
            found = data.get("found", [])
            if isinstance(found, list):
                self.found |= {s for s in found if isinstance(s, str) and s in self.by_id}
            counts = data.get("counts")
            for k, v in (counts.items() if isinstance(counts, dict) else ()):
                try:
                    self.counts[int(k)] = int(v)
                except (TypeError, ValueError):
                    pass
            try:
                self.cooldown = max(0.0, float(data.get("cooldown", 0.0)))
            except (TypeError, ValueError):
                self.cooldown = 0.0

    def reset_night(self, night=None):
        """A night starts (or is retried): he is away. Seen sightings stay seen."""
        if night is not None:
            self.night = night
            self.counts[night] = 0
            self.opp_counts = {k: v for k, v in self.opp_counts.items() if k[0] != night}
            self.cooldown = min(self.cooldown, 20.0)
        self.state = "away"
        self.opp = None
        self.cover = None
        self.last_cover = None
        self.x = self.z = 0.0
        self.level = 0
        self.yaw = 0.0
        self.goal = None                       # (x, z) he is moving to
        self.hide = None                       # (x, z) of the fully hidden spot
        self.look_t = 0.0
        self.state_t = 0.0
        self.hidden_t = 0.0
        self.duck_after = 1.0
        self.duck_from = None
        self.duck_len = 0.5
        self.speed = 0.0
        self.tick = 0.0
        self.try_t = 0.0
        self.vis = np.zeros(len(SAMPLES), bool)
        self.dots = np.full(len(SAMPLES), -1.0)
        self.cam_vis = np.zeros(len(SAMPLES), bool)
        self.exposed = False                   # some part of him in your view (50 degrees) with line of sight
        self.looked = False                    # passes the "seen" test right now
        self.aware = False                     # you are looking roughly his way
        self.dist = 0.0
        self.mark_t = 0.0
        self.mark_look = {}
        self.marks = {}
        self.events = []

    # ------------------------------------------------------------------ helpers
    @property
    def active(self):
        return self.state != "away"

    def room(self):
        return self.w.room_at(self.x, self.z, self.level)

    def foot_y(self):
        return C.LEVEL_Y.get(self.level, 0.0)

    def _count_ok(self, opp):
        n = self.night
        return self.counts.get(n, 0) < self.per_night and self.opp_counts.get((n, opp["id"]), 0) < opp.get("max", 2)

    def _area_ok(self, opp, ctx):
        if opp.get("night") != ctx.night:
            return False
        if "level" in opp and opp["level"] != ctx.level:
            return False
        if "rooms" in opp and ctx.room not in opp["rooms"]:
            return False
        if "region" in opp:
            x0, z0, x1, z1 = opp["region"]
            if not (x0 <= ctx.eye[0] <= x1 and z0 <= ctx.eye[2] <= z1):
                return False
        if opp.get("when") and not ctx.conds.get(opp["when"]):
            return False
        if opp.get("viewer") == "camera":
            return ctx.cam is not None and ctx.cam.get("room") != ctx.room
        if getattr(ctx, "phone", False):                    # the phone is open: not now
            return False
        if opp.get("viewer") == "mark":
            return ctx.room != opp["mark"]["room"]
        return True

    def _free_many(self, pts, level, radius=0.22):
        """Which (N, 2) points have room for a standing man."""
        mn, mx = self.w.cmin[level], self.w.cmax[level]
        lo, hi = pts.min(axis=0) - radius, pts.max(axis=0) + radius
        near = (mx[:, 0] >= lo[0]) & (mn[:, 0] <= hi[0]) & (mx[:, 1] >= lo[1]) & (mn[:, 1] <= hi[1])
        if not near.any():
            return np.ones(len(pts), bool)
        mn, mx = mn[near], mx[near]
        cx = np.clip(pts[:, None, 0], mn[None, :, 0], mx[None, :, 0])
        cz = np.clip(pts[:, None, 1], mn[None, :, 1], mx[None, :, 1])
        return ~np.any((pts[:, None, 0] - cx) ** 2 + (pts[:, None, 1] - cz) ** 2 < radius * radius, axis=1)

    def _on_floor(self, pts, level):
        """Indoor levels: only inside a room. Level 0: anywhere (the yard)."""
        if level == 0:
            return np.ones(len(pts), bool)
        ok = np.zeros(len(pts), bool)
        for r in self.w.room_list:
            if r.level == level:
                x0, z0, x1, z1 = r.rect
                ok |= (pts[:, 0] > x0 + 0.2) & (pts[:, 0] < x1 - 0.2) & (pts[:, 1] > z0 + 0.2) & (pts[:, 1] < z1 - 0.2)
        return ok

    def visible_from(self, eye, eye_level, x, z, level):
        """(visible (8,), dots-to-nothing) the body sample points you could see from `eye`."""
        pts = body_points(x, C.LEVEL_Y.get(level, 0.0), z, eye)
        return self.seer.clear(eye, eye_level, pts, level), pts

    def fit(self, cover, eye, eye_level, pose, need_hidden=True):
        """(P, H): where to stand behind `cover` so `pose` shows (P), and fully hidden (H); or None.
        need_hidden=False: H may be None (a dark corner has nothing to hide behind)."""
        ex, ez = float(eye[0]), float(eye[2])
        ax, az = cover.x - ex, cover.z - ez
        n = math.hypot(ax, az) or 1.0
        ax, az = ax / n, az / n
        sx, sz = -az, ax
        cands = []
        for depth in (cover.r + 0.3, cover.r + 0.5, cover.r + 0.8):
            for off in OFFSETS:
                cands.append((cover.x + ax * depth + sx * off, cover.z + az * depth + sz * off))
        cands = np.array(cands)
        ok = self._free_many(cands, cover.level) & self._on_floor(cands, cover.level)
        if not ok.any():
            return None
        cands = cands[ok]
        foot = C.LEVEL_Y.get(cover.level, 0.0)
        pts = np.concatenate([body_points(px, foot, pz, eye) for px, pz in cands])
        vis = self.seer.clear(eye, eye_level, pts, cover.level).reshape(len(cands), len(SAMPLES))
        count = vis.sum(axis=1)
        lo, hi = POSES.get(pose, (1, 2))
        want = np.nonzero((count >= lo) & (count <= hi))[0]
        hidden = np.nonzero(count == 0)[0]
        if not len(want) or (need_hidden and not len(hidden)):
            return None
        # the most that still fits the pose (a peek: a shoulder AND a hand if possible, a half: about
        # half of him), nearest to straight behind the cover
        goal = {"peek": 2, "half": 4}.get(pose, lo)
        best = min(want, key=lambda i: (abs(int(count[i]) - goal), i))
        P = cands[best]
        if not len(hidden):
            return (float(P[0]), float(P[1])), None
        H = cands[hidden[np.argmin(np.sum((cands[hidden] - P) ** 2, axis=1))]]
        return (float(P[0]), float(P[1])), (float(H[0]), float(H[1]))

    def _viewer(self, opp, ctx):
        """(eye, level, front, cone dot, drawn buckets) of whoever this opportunity is for."""
        if opp is not None and opp.get("viewer") == "camera" and ctx.cam is not None:
            c = ctx.cam
            return c["eye"], c["level"], c["front"], CAM_DOT, c["drawn"]
        return ctx.eye, ctx.level, ctx.front, SEEN_DOT, ctx.drawn

    # ------------------------------------------------------------------ choosing where to appear
    def _candidates(self, opp, eye, front, eye_level):
        kinds = opp.get("cover", ("trunk",))
        lvl = opp.get("cover_level", eye_level if eye_level is not None else 0)
        mask = np.isin(self.ckind, kinds) & (self.clevel == lvl)
        if not mask.any():
            return []
        idx = np.nonzero(mask)[0]
        names = opp.get("names")
        if names:
            idx = np.array([i for i in idx if self.covers[i].name.startswith(tuple(names))], int)
            if not len(idx):
                return []
        d = self.cxz[idx] - np.array([eye[0], eye[2]])
        dist = np.hypot(d[:, 0], d[:, 1])
        a, b = opp.get("dist", (8.0, 30.0))
        f = np.array([front[0], front[2]], float)
        f /= (np.linalg.norm(f) or 1.0)
        dot = (d @ f) / np.maximum(dist, 1e-6)
        cone = math.cos(math.radians(opp.get("cone", 75.0)))
        keep = (dist >= a) & (dist <= b) & (dot >= cone)
        if self.last_cover is not None:
            keep &= idx != self.last_cover
        idx, dot, dist = idx[keep], dot[keep], dist[keep]
        # a narrow cone (driving): the ones straight ahead first; all around: the nearer ones first (he
        # has to be readable at all in the dark), with some chance in it
        if opp.get("cone", 75.0) < 179.0:
            score = dot + np.array([self.rng.uniform(0.0, 0.25) for _ in idx])
        else:
            score = -(dist - a) / max(b - a, 1.0) + np.array([self.rng.uniform(0.0, 0.5) for _ in idx])
        order = np.argsort(-score)
        return [int(i) for i in idx[order]]

    def _ring_spawn(self, P, level, ctx, cam):
        """A spot near P, out of the camera's view and yours, with a straight clear walk to P."""
        best = None
        for radius in (2.0, 3.0, 4.5, 1.5):
            for k in range(16):
                a = k * math.pi / 8 + self.rng.uniform(-0.1, 0.1)
                q = (P[0] + math.cos(a) * radius, P[1] + math.sin(a) * radius)
                arr = np.array([q])
                if not (self._free_many(arr, level)[0] and self._on_floor(arr, level)[0]):
                    continue
                if not self.w.segment_clear(level, P, q, 0.2):
                    continue
                if self._exposed_at(q[0], q[1], level, ctx, cam):
                    continue
                best = q
                break
            if best is not None:
                break
        return best

    def _exposed_at(self, x, z, level, ctx, cam=None):
        """Would any part of a man standing here be in your view (or the watched camera's)?"""
        vis, pts = self.visible_from(ctx.eye, ctx.level, x, z, level)
        if vis.any():
            to = pts[vis] - np.asarray(ctx.eye, float)
            dots = (to @ np.asarray(ctx.front, float)) / np.maximum(np.linalg.norm(to, axis=1), 1e-6)
            if np.any(dots > AWARE_DOT):
                return True
        if cam is not None:
            vis, pts = self.visible_from(cam["eye"], cam["level"], x, z, level)
            if vis.any():
                to = pts[vis] - np.asarray(cam["eye"], float)
                d = np.maximum(np.linalg.norm(to, axis=1), 1e-6)
                dots = (to @ np.asarray(cam["front"], float)) / d
                if np.any((dots > CAM_DOT) & (d < CAM_RANGE)):
                    return True
        return False

    def _try_start(self, ctx):
        for opp in self.table:
            if opp["id"] in self.found or not self._count_ok(opp) or not self._area_ok(opp, ctx):
                continue
            if opp.get("viewer") == "mark":
                m = opp["mark"]
                if self._exposed_at(m["stand"][0], m["stand"][1], m["level"], ctx, ctx.cam):
                    continue
                self._appear(opp, None, (m["stand"][0], m["stand"][1]), m["level"], None)
                self.state = "mark"
                return True
            cam = ctx.cam if opp.get("viewer") == "camera" else None
            eye, elevel, front, _, drawn = self._viewer(opp, ctx)
            cands = self._candidates(opp, eye, front, elevel)
            if not cands:
                continue
            # one cover per try (a few ms at most), a different one each time
            self._pick_i = (getattr(self, "_pick_i", -1) + 1) % min(len(cands), 6)
            for ci in cands[self._pick_i:self._pick_i + 1]:
                cov = self.covers[ci]
                fit = self.fit(cov, eye, elevel, opp.get("pose", "peek"), need_hidden=cam is None)
                if fit is None:
                    continue
                P, H = fit
                bucket = self.w.room_at(P[0], P[1], cov.level)
                if bucket not in drawn and bucket not in opp.get("keep", ()):
                    continue
                if cam is not None:                        # the camera: he walks in from out of its view
                    start = self._ring_spawn(P, cov.level, ctx, cam)
                    if start is None:
                        continue
                else:
                    start = H
                    if self._exposed_at(H[0], H[1], cov.level, ctx):
                        continue
                self._appear(opp, ci, start, cov.level, P)
                self.hide = H if cam is None else start
                return True
        return False

    def _appear(self, opp, ci, pos, level, goal):
        n = self.night
        self.counts[n] = self.counts.get(n, 0) + 1
        self.opp_counts[(n, opp["id"])] = self.opp_counts.get((n, opp["id"]), 0) + 1
        self.opp, self.cover = opp, ci
        self.x, self.z, self.level = float(pos[0]), float(pos[1]), level
        self.goal = goal
        self.state = "approach"
        self.state_t = 0.0
        self.look_t = 0.0
        lo, hi = opp.get("duck", (0.7, 1.2))
        self.duck_after = self.rng.uniform(lo, hi)
        self.tick = 0.0
        self.events = self.events[-40:]
        self.events.append(("appear", opp["id"], self.x, self.z))

    def _vanish(self, cool=None):
        if self.opp is not None:
            lo, hi = self.opp.get("cooldown", (30.0, 90.0)) if cool is None else (cool, cool)
            self.cooldown = max(self.cooldown, self.rng.uniform(lo, hi))
        self.last_cover = self.cover
        self.events.append(("vanish", self.opp["id"] if self.opp else None, self.x, self.z))
        self.state = "away"
        self.opp = None
        self.cover = None
        self.goal = None
        self.speed = 0.0
        self.vis[:] = False
        self.cam_vis[:] = False
        self.exposed = self.looked = False

    # ------------------------------------------------------------------ per frame
    def measure(self, ctx):
        """Where is he in your view (and the watched camera's) right now?"""
        opp = self.opp
        eye = np.asarray(ctx.eye, float)
        vis, pts = self.visible_from(eye, ctx.level, self.x, self.z, self.level)
        to = pts - eye
        d = np.maximum(np.linalg.norm(to, axis=1), 1e-6)
        self.dots = (to @ np.asarray(ctx.front, float)) / d
        self.vis = vis
        self.dist = float(d[0])
        bucket = self.room()
        far = (opp or {}).get("dist", (0.0, 30.0))[1] + 12.0
        drawn = bucket in ctx.drawn
        self.aware = bool(np.max(self.dots) > AWARE_DOT) and self.dist < 60.0
        self.exposed = bool(np.any(vis & (self.dots > AWARE_DOT))) and self.dist < 60.0
        seen_p = bool(np.any(vis & (self.dots > SEEN_DOT))) and self.dist <= far and drawn
        seen_c = False
        self.cam_vis[:] = False
        cam = ctx.cam
        if cam is not None and self.level == cam["level"]:
            cv, cpts = self.visible_from(cam["eye"], cam["level"], self.x, self.z, self.level)
            to = cpts - np.asarray(cam["eye"], float)
            cd = np.maximum(np.linalg.norm(to, axis=1), 1e-6)
            inside = ((to @ np.asarray(cam["front"], float)) / cd > CAM_DOT) & (cd < CAM_RANGE)
            self.cam_vis = cv & inside
            seen_c = bool(self.cam_vis.any()) and bucket in cam["drawn"]
            self.exposed = self.exposed or seen_c
        if opp is not None and opp.get("viewer") == "camera":
            self.looked = seen_c
        else:
            self.looked = seen_p
        self.drawn_now = drawn

    def update(self, dt, ctx):
        """ctx: SimpleNamespace(night, eye, front, level, room, busy, conds, drawn, cam, player_xz).
        Returns "seen" the moment a sighting is counted, else None."""
        self.cooldown = max(0.0, self.cooldown - dt)
        ev = self._update_marks(dt, ctx)
        self.speed = 0.0
        if self.state == "away":
            self.try_t -= dt
            if self.try_t <= 0.0 and self.cooldown <= 0.0 and not ctx.busy:
                self.try_t = 0.25
                self._try_start(ctx)
            return ev
        opp = self.opp
        self.state_t += dt
        self.tick -= dt
        if self.tick <= 0.0:
            self.tick = TICK
            self.measure(ctx)
        if self.state == "mark":
            return self._update_mark_visit(dt, ctx) or ev
        px, pz = ctx.player_xz
        close = math.hypot(self.x - px, self.z - pz) < opp.get("near", 5.0) and ctx.level == self.level
        camera = opp.get("viewer") == "camera"
        busy = ctx.busy or (camera and ctx.cam is None) or (not camera and getattr(ctx, "phone", False))
        if busy or (close and self.state != "leave"):
            if not self.exposed:
                self._vanish(10.0)
                return ev
            if self.state != "leave":
                self._start_leave(run=close)
        elif self.state in ("approach", "watch") and not self._area_ok(opp, ctx) and not self.exposed:
            self._vanish(10.0)
            return ev

        if self.state == "approach":
            moving_ok = not self.aware or opp.get("lean_in_view") or opp.get("viewer") == "camera"
            if opp.get("viewer") == "camera":
                moving_ok = not self._player_exposed()
            if moving_ok and self.goal is not None:
                if self._move_to(self.goal, STEP if opp.get("viewer") != "camera" else WALK, dt):
                    self.state, self.state_t = "watch", 0.0
            elif self.goal is None:
                self.state, self.state_t = "watch", 0.0
        elif self.state == "watch":
            if self.looked:
                self.look_t += dt
            else:
                self.look_t = max(0.0, self.look_t - dt * 2.0)
            if self.look_t >= SEEN_TIME and opp["id"] not in self.found:
                self.found.add(opp["id"])
                self.events.append(("seen", opp["id"]))
                ev = "seen"
            if self.look_t >= max(self.duck_after, SEEN_TIME + 0.05):
                self._start_duck(ctx)
            elif self.state_t > opp.get("life", 75.0) and not self.exposed:
                self._vanish()
        elif self.state == "duck":
            k = min(1.0, self.state_t / self.duck_len)
            (x0, z0), (x1, z1) = self.duck_from, self.hide
            nx, nz = x0 + (x1 - x0) * k, z0 + (z1 - z0) * k
            self.speed = math.hypot(nx - self.x, nz - self.z) / max(dt, 1e-6)
            self.x, self.z = nx, nz
            if k >= 1.0:
                self.state, self.state_t, self.hidden_t = "hidden", 0.0, 0.0
                self.tick = 0.0
        elif self.state == "hidden":
            self.hidden_t = self.hidden_t + dt if not self.exposed else 0.0
            if self.hidden_t > 1.2:                         # relocate: gone while no part of him shows
                self._vanish()
        elif self.state == "leave":
            if not self.exposed and self.state_t > 0.6:
                self._vanish()
            else:
                self._walk_away(ctx, dt)
                if self.state_t > 25.0:
                    self._vanish()
        if self.state != "away" and self.state not in ("duck",):
            self._face(ctx, opp)
        return ev

    def _player_exposed(self):
        return bool(np.any(self.vis & (self.dots > AWARE_DOT))) and self.dist < 60.0

    def _face(self, ctx, opp):
        eye, _, _, _, _ = self._viewer(opp, ctx)
        if self.state in ("leave",) and self.goal is not None:
            return
        self.yaw = math.atan2(float(eye[0]) - self.x, float(eye[2]) - self.z)

    def _move_to(self, goal, speed, dt):
        dx, dz = goal[0] - self.x, goal[1] - self.z
        d = math.hypot(dx, dz)
        step = speed * dt
        if d <= step:
            self.x, self.z = goal
            self.speed = d / max(dt, 1e-6)
            return True
        self.x += dx / d * step
        self.z += dz / d * step
        self.speed = speed
        return False

    def _start_duck(self, ctx):
        opp = self.opp
        eye, elevel, _, _, _ = self._viewer(opp, ctx)
        if self.cover is not None and opp.get("viewer") != "camera":
            fit = self.fit(self.covers[self.cover], eye, elevel, opp.get("pose", "peek"))
            if fit is not None:
                self.hide = fit[1]
        if self.hide is None:
            self.hide = (self.x, self.z)
        self.duck_from = (self.x, self.z)
        far = math.hypot(self.hide[0] - self.x, self.hide[1] - self.z)
        self.duck_len = max(self.rng.uniform(0.4, 0.7), far / RUN)
        self.state, self.state_t = "duck", 0.0
        self.events.append(("duck", opp["id"]))

    def _start_leave(self, run=False):
        self.state, self.state_t = "leave", 0.0
        self._run = run
        self.goal = None

    def _walk_away(self, ctx, dt):
        px, pz = ctx.player_xz
        ax, az = self.x - px, self.z - pz
        n = math.hypot(ax, az) or 1.0
        ax, az = ax / n, az / n
        speed = RUN if getattr(self, "_run", False) else WALK
        step = speed * dt
        for turn in (0.0, 0.45, -0.45, 0.9, -0.9, 1.4, -1.4):
            c, s = math.cos(turn), math.sin(turn)
            dx, dz = ax * c - az * s, ax * s + az * c
            q = (self.x + dx * max(step, 0.3), self.z + dz * max(step, 0.3))
            arr = np.array([q])
            if self.w.segment_clear(self.level, (self.x, self.z), q, 0.2) and self._on_floor(arr, self.level)[0]:
                self.x += dx * step
                self.z += dz * step
                self.yaw = math.atan2(dx, dz)
                self.speed = speed
                self.goal = (self.x + dx, self.z + dz)
                return
        self.speed = 0.0

    # ------------------------------------------------------------------ the handprint
    def _update_mark_visit(self, dt, ctx):
        """He is at the window (only while nobody can see the spot); the print is there when he leaves."""
        opp = self.opp
        if self.exposed or ctx.busy or not self._area_ok(opp, ctx):
            self._vanish(10.0)                 # somebody could see the spot: no print this time
            return None
        if self.state_t > opp["mark"].get("stay", 3.0):
            self.marks[opp["id"]] = opp["mark"]
            self.events.append(("mark", opp["id"]))
            self._vanish(opp.get("cooldown", (30.0, 90.0))[0])
        return None

    def _update_marks(self, dt, ctx):
        ev = None
        for oid, m in self.marks.items():
            if oid in self.found:
                continue
            x, y, z = m["pos"]
            lvl = m["level"]
            p = np.array([[x, y, z]])
            eye = np.asarray(ctx.eye, float)
            to = p[0] - eye
            d = float(np.linalg.norm(to)) or 1e-6
            ok = (float(to @ np.asarray(ctx.front, float)) / d > SEEN_DOT and d < m.get("range", 4.0)
                  and m["room"] in ctx.drawn and ctx.level == lvl
                  and bool(self.seer.clear(eye, ctx.level, p, lvl)[0]))
            t = self.mark_look.get(oid, 0.0)
            t = t + dt if ok and not ctx.busy else max(0.0, t - dt * 2.0)
            self.mark_look[oid] = t
            if t >= SEEN_TIME:
                self.found.add(oid)
                self.events.append(("seen", oid))
                ev = "seen"
        return ev

    # ------------------------------------------------------------------ drawing
    def objects(self, t):
        """(bucket, objects) to draw him (and his handprints: [(bucket, objects)])."""
        out = []
        for oid, m in self.marks.items():
            out.append((m["room"], handprint(*m["pos"], m.get("yaw", 0.0))))
        if self.state in ("away", "mark") or self.body is None:
            return out
        bucket = self.room()
        if bucket is None:
            return out
        sway = 0.012 * math.sin(t * 1.3) if self.state in ("watch", "hidden") else 0.0
        # a slow head turn, in small steps (the pose is only worked out again when it changes)
        turn = round(0.22 * math.sin(t * 0.23) / 0.02) * 0.02 if self.state == "watch" else 0.0
        out.append((bucket, self.body.render(self.x, self.foot_y(), self.z, self.yaw, head_turn=turn,
                                             head_tilt=0.18, lean=sway)))
        return out

    def animate(self, dt):
        """Standing still he is re-posed 8 times a second (his breathing sway tilts the whole body,
        which costs nothing); moving, every frame."""
        if self.body is None or self.state in ("away", "mark"):
            self._anim_dt = 0.0
            return
        self._anim_dt = getattr(self, "_anim_dt", 0.0) + dt
        if self.speed > 0.1 or self._anim_dt >= 1.0 / 8.0:
            self.body.update(self._anim_dt, self.speed)
            self._anim_dt = 0.0

    def debug_lines(self):
        o = self.opp["id"] if self.opp else "-"
        cov = self.covers[self.cover].name if self.cover is not None else "-"
        vis = ",".join(n for n, v in zip(NAMES, self.vis) if v) or "none"
        return [f"STALKER  {self.state.upper()}  {o}",
                f"dist {self.dist:5.1f} m   view dot {float(np.max(self.dots)):+.2f}   LOS {'yes' if self.vis.any() else 'no'}",
                f"visible: {vis}",
                f"cover {cov}   bucket {self.room()} drawn {'yes' if self.room() in self.drawn else 'no'}",
                f"look {self.look_t:.2f}s  cooldown {self.cooldown:.0f}s  tonight {self.counts.get(self.night, 0)}/{self.per_night}",
                f"found {len(self.found)}/{self.total}  cam {int(self.cam_vis.sum())}"]


def handprint(x, y, z, yaw):
    """A pale handprint on the outside of a misted window: palm + five fingers."""
    from .mathutil import rot_y, scale_matrix, translate
    base = translate(x, y, z) @ rot_y(yaw)
    pale = (0.34, 0.36, 0.38)

    def obj(m, size):
        return {"model": m.astype(np.float32), "scale": tuple(size), "material": "wall", "tint": pale,
                "emissive": True, "dynamic": True}
    out = [obj(base @ scale_matrix(0.09, 0.1, 0.004), (0.09, 0.1, 0.004))]
    for i, (fx, fl) in enumerate(((-0.045, 0.07), (-0.018, 0.09), (0.01, 0.095), (0.036, 0.085), (0.062, 0.05))):
        c = (fx, 0.05 + fl / 2, 0.0) if i else (-0.07, 0.01, 0.0)
        s = (0.016, fl, 0.004) if i else (0.05, 0.02, 0.004)
        out.append(obj(base @ translate(*c) @ scale_matrix(*s), s))
    return out


# ====================================================================== night 5's recording
def record(world, footage, rate=10.0):
    """Walk him along the night-5 route (waypoints that follow the real doors and stairs) and log his
    pose `rate` times a second: [t, x, y, z, yaw, level, clip]. Also returns {door id: time opened}."""
    pts = footage["route"]
    speed = footage.get("speed", 1.1)
    log, doors = [], {}
    t = 0.0
    x, z, lvl = pts[0][0], pts[0][1], pts[0][2]
    yaw = 0.0
    dt = 1.0 / rate

    def put(clip):
        y, _ = world.surface(x, z, lvl)
        log.append([round(t, 2), round(x, 3), round(float(y), 3), round(z, 3), round(yaw, 3), lvl, clip])

    for i, wp in enumerate(pts):
        tx, tz, tl = wp[0], wp[1], wp[2]
        opts = wp[3] if len(wp) > 3 else {}
        d = math.hypot(tx - x, tz - z)
        if d > 1e-6:
            yaw = math.atan2(tx - x, tz - z)
            n = max(1, int(round(d / (speed * dt))))
            x0, z0, l0 = x, z, lvl
            for k in range(1, n + 1):
                f = k / n
                x, z = x0 + (tx - x0) * f, z0 + (tz - z0) * f
                lvl = l0 if f < 0.5 else tl                  # (on the stairs: world.surface gives the height)
                t += dt
                put("walk")
        lvl = tl
        if "open" in opts:
            doors[opts["open"]] = round(t, 2)
        if "face" in opts:
            yaw = math.radians(opts["face"])
        for _ in range(int(round(opts.get("wait", 0.0) * rate))):
            t += dt
            put("idle")
    return log, doors
