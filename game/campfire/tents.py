"""THE LAST CAMPFIRE - the tents (pure NumPy, no OpenGL). Built here, not downloaded: no free tent model
from the approved sources passed the brief's bar (Poly Haven has none; the Kenney / Quaternius tents are
flat-shaded low-poly). See docs/ASSET_PLAN.md.

Two types, entrance toward +z, centred at the origin on the ground:
  * DOME (Omar's orange, your blue): two crossing poles over the fly (bent aluminium arcs), a square
    footprint whose wall panels are pulled in between the poles, tension wrinkles at the corners, a rainfly
    with a front vestibule, a pale inner tent under it, a D-shaped fly door that is a SEPARATE mesh
    (`door(kind, open)`), the zipper tape round it, guy lines and stakes;
  * RIDGE (Tessa's green canvas): two upright poles, a ridge line and roof panels that sag between them,
    short sidewalls, a closed back, two front door halves (separate mesh) that fold aside, eave pegs.
Inside both: a groundsheet, a foam mat, a quilted sleeping bag, a pack and a lantern hanging from the top.

Rows are the prop format (pos3, nrm3, kind, ao). The wind-sway weight w (0..1) of fabric rides in the
kind's fraction (kind + 0.4 w): the prop vertex shader reads it, the fragment shader rounds it away.
Door meshes come in DOOR_LEVELS open states (0 = zipped shut, about 0.3 = a slit, 1 = rolled down).
"""
import math

import numpy as np

from . import terrain as T

SWAY = 0.4
INNER, FLOOR, POLE, CORD, BAG_RED, MAT, PACK, GLASS, BAG_BLUE = 18, 19, 20, 21, 22, 23, 24, 25, 26
METAL, ZIP = 10, 13
DOOR_LEVELS = 9
KINDS = (3, 4, 6)                    # fly colours: 3 orange dome, 4 green ridge, 6 blue dome (yours)
TYPE = {3: "dome", 4: "ridge", 6: "dome"}
# the collider each type needs (half x, half z, centre offset toward the door)
FOOTPRINT = {"dome": (1.2, 1.55, 0.3), "ridge": (1.2, 1.4, 0.0)}
LANTERN_Y = {"dome": 0.84, "ridge": 1.05}      # where the lantern hangs (local y); its light goes there
LANTERN_Z = -0.38                                # toward the back: above your head when you lie inside


def code(kind, sway):
    """kind with a sway weight in its fraction."""
    return kind + SWAY * 0.999 * np.clip(sway, 0.0, 1.0)


# ------------------------------------------------------------------------------------ assembly helpers
def _rows(P, N, K, A):
    """Triangles: positions (n,3,3), normals (n,3,3), kind codes (n,3), ao (n,3) -> rows (3n, 8).
    Each triangle is wound so that its front face is the side its normals point to."""
    P = np.array(P, np.float64)
    N = np.array(N, np.float64)
    K = np.broadcast_to(np.asarray(K, np.float64), P.shape[:2]).copy()
    A = np.broadcast_to(np.asarray(A, np.float64), P.shape[:2]).copy()
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    flip = (fn * N.sum(1)).sum(1) < 0.0
    for X in (P, N, K, A):
        X[flip] = X[flip][:, ::-1]
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    return np.concatenate([P.reshape(-1, 3), N.reshape(-1, 3), K.reshape(-1, 1), A.reshape(-1, 1)],
                          1).astype(np.float32)


def _grid_tris(G):
    """A grid (nu, nv, ...) -> its cells as triangles (2 (nu-1)(nv-1), 3, ...)."""
    a, b, c, d = G[:-1, :-1], G[1:, :-1], G[1:, 1:], G[:-1, 1:]
    tail = G.shape[2:]
    t1 = np.stack([a, b, c], 2).reshape(-1, 3, *tail)
    t2 = np.stack([a, c, d], 2).reshape(-1, 3, *tail)
    return np.concatenate([t1, t2])


def _grid_normals(P, ref):
    """Normals of a point grid (nu, nv, 3) by central differences, turned to agree with `ref`."""
    du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    n = np.cross(du, dv)
    ln = np.linalg.norm(n, axis=2, keepdims=True)
    n = np.where(ln > 1e-12, n / np.maximum(ln, 1e-12), ref)
    n *= np.where((n * ref).sum(2, keepdims=True) < 0.0, -1.0, 1.0)
    return n


def _rot(yaw=0.0, pitch=0.0, roll=0.0):
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return Ry @ Rx @ Rz


def _box(center, size, kind, yaw=0.0, pitch=0.0, roll=0.0, ao=1.0):
    rows = T.box_tris((0.0, 0.0, 0.0), size, kind, ao)
    R = _rot(yaw, pitch, roll)
    rows[:, 0:3] = rows[:, 0:3] @ R.T + np.asarray(center, np.float64)
    rows[:, 3:6] = rows[:, 3:6] @ R.T
    return rows.astype(np.float32)


def _tube(path, r, kind, sides=6, ao=1.0):
    """A tube along a polyline (n, 3) - poles, guy lines, the lantern's cord."""
    path = np.asarray(path, np.float64)
    tang = np.gradient(path, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    up = np.where(np.abs(tang[:, 1:2]) > 0.9, [[1.0, 0.0, 0.0]], [[0.0, 1.0, 0.0]])
    s1 = np.cross(tang, up)
    s1 /= np.maximum(np.linalg.norm(s1, axis=1, keepdims=True), 1e-9)
    s2 = np.cross(tang, s1)
    a = np.linspace(0.0, 2 * math.pi, sides + 1)
    ring = np.cos(a)[None, :, None] * s1[:, None] + np.sin(a)[None, :, None] * s2[:, None]   # (n, sides+1, 3)
    P = path[:, None] + ring * r
    tri_p = _grid_tris(P)
    tri_n = _grid_tris(ring)
    return _rows(tri_p, tri_n, kind, ao)


def _cord(a, b, r=0.0035, kind=CORD, sag=0.0, n=6):
    """A guy line from a to b (3 sides is enough for a cord), sagging a little in the middle."""
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    s = np.linspace(0.0, 1.0, n)[:, None]
    path = a + (b - a) * s
    path[:, 1] -= sag * np.sin(math.pi * s[:, 0])
    return _tube(path, r, kind, sides=3)


def _stake(x, z, toward_x, toward_z):
    """A bent aluminium stake driven in at an angle, leaning away from the tent."""
    yaw = math.atan2(x - toward_x, z - toward_z)
    rows = [_box((x, 0.03, z), (0.012, 0.16, 0.012), METAL, yaw=yaw, pitch=-0.45),
            _box((x + 0.02 * math.sin(yaw), 0.095, z + 0.02 * math.cos(yaw)), (0.012, 0.012, 0.05), METAL,
                 yaw=yaw)]
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ clipping
def _half_ellipse(w, t0, h, n=28):
    """A convex polygon (counter-clockwise in (theta, t)): a half ellipse standing on t0, extended
    straight down below the grid so that it only cuts the door hole."""
    pts = [(w, -1.0)]
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((w * math.cos(a), t0 + h * math.sin(a)))
    pts.append((-w, -1.0))
    return pts


def _clip(poly, a, b, keep_left):
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        sq = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
        if not keep_left:
            sp, sq = -sp, -sq
        if sp >= 0.0:
            out.append(p)
        if (sp >= 0.0) != (sq >= 0.0):
            f = sp / (sp - sq)
            out.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
    return out


def _cut_hole(tris, poly):
    """Parameter-space triangles (n, 3, 2) minus a convex polygon: exact pieces, fan-triangulated."""
    if poly is None:
        return tris
    E = np.array([(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))])   # (m, 2, 2)
    a, b = E[:, 0], E[:, 1]
    # side[n, m, k] >= 0: vertex k of triangle n is left of (inside) edge m
    side = ((b[None, :, None, 0] - a[None, :, None, 0]) * (tris[:, None, :, 1] - a[None, :, None, 1])
            - (b[None, :, None, 1] - a[None, :, None, 1]) * (tris[:, None, :, 0] - a[None, :, None, 0]))
    outside = (side < 0.0).all(2).any(1)
    inside = (side >= 0.0).all((1, 2))
    keep = [tris[outside]]
    edges = [(tuple(e[0]), tuple(e[1])) for e in E]
    pieces = []
    for tri in tris[~outside & ~inside]:
        for i, (p, q) in enumerate(edges):
            piece = _clip([tuple(v) for v in tri], p, q, keep_left=False)
            for (c, d) in edges[:i]:
                if len(piece) < 3:
                    break
                piece = _clip(piece, c, d, keep_left=True)
            for j in range(1, len(piece) - 1):
                pieces.append((piece[0], piece[j], piece[j + 1]))
    if pieces:
        keep.append(np.array(pieces, np.float64))
    return np.concatenate(keep)


# ------------------------------------------------------------------------------------ the dome
class Dome:
    """The shape of a dome tent's skin as a function of (theta, t): theta round the centre (0 = the
    door, +z; +pi/2 = +x), t from the ground (0) to the apex (1). The poles run along the corners."""

    def __init__(self, half=1.05, H=1.2, vest=0.0, sag=0.06, wrinkle=0.006, lift=0.0):
        self.half, self.H, self.vest, self.sag, self.wrinkle, self.lift = half, H, vest, sag, wrinkle, lift

    def pos(self, th, t):
        th, t = np.broadcast_arrays(np.asarray(th, np.float64), np.asarray(t, np.float64))
        c, s = np.cos(th), np.sin(th)
        sq = 1.0 / np.maximum(np.abs(c), np.abs(s))                  # square footprint, poles at the corners
        r = self.half * sq * np.cos(t * math.pi / 2)
        r = r * (1.0 - self.sag * np.sin(math.pi * t) * np.cos(2 * th) ** 2)   # pulled in between the poles
        r = r + self.wrinkle * np.sin(th * 46.0) * (1.0 - t) ** 2 * np.abs(np.sin(2 * th))   # stake tension
        y = self.lift + (self.H - self.lift) * np.sin(t * math.pi / 2)
        x, z = r * s, r * c
        if self.vest:                                                # the fly pulled out over the door
            w = np.where(np.abs(th) < math.pi / 4, np.cos(2 * th) ** 2, 0.0)
            z = z + self.vest * w * (1.0 - t) ** 1.5
        return np.stack([x, y, z], -1)

    def normal(self, th, t):
        e = 1e-4
        du = self.pos(th + e, t) - self.pos(th - e, t)
        dv = self.pos(th, np.minimum(t + e, 1.0)) - self.pos(th, np.maximum(t - e, 0.0))
        n = np.cross(du, dv)
        P = self.pos(th, t)
        ref = P - np.array([0.0, 0.35, 0.0])
        ref[..., 1] += 0.2
        ln = np.linalg.norm(n, axis=-1, keepdims=True)
        n = np.where(ln > 1e-12, n / np.maximum(ln, 1e-12), ref / np.linalg.norm(ref, axis=-1, keepdims=True))
        return n * np.where((n * ref).sum(-1, keepdims=True) < 0.0, -1.0, 1.0)

    def skin(self, kind, t0, t1, nth, nt, hole=None, sway=1.0, ao_floor=0.55):
        th = np.linspace(-math.pi, math.pi, nth + 1)
        tt = np.linspace(t0, t1, nt + 1)
        U, V = np.meshgrid(th, tt, indexing="ij")
        tris = _grid_tris(np.stack([U, V], -1))                       # (n, 3, 2)
        tris = _cut_hole(tris, hole)
        P = self.pos(tris[..., 0], tris[..., 1])
        N = self.normal(tris[..., 0], np.clip(tris[..., 1], 1e-3, 0.999))
        t = tris[..., 1]
        ao = ao_floor + (1.0 - ao_floor) * np.clip(t / 0.35, 0.0, 1.0) ** 0.7
        sw = code(kind, sway * np.sin(np.clip(t, 0.0, 1.0) * math.pi) ** 0.8)
        return _rows(P, N, sw, ao)


DOME_HALF, DOME_H, DOME_VEST = 1.05, 1.22, 0.62
FLY_T0 = 0.07                     # the fly stops a hand above the ground (the inner tent shows below it)
DOOR_W, DOOR_H = 0.46, 0.74       # the fly door: half-width in theta (rad) and height in t
INNER_DOOR_W, INNER_DOOR_H = 0.38, 0.62


def _fly():
    return Dome(DOME_HALF * 1.04, DOME_H, vest=DOME_VEST)


def _inner():
    return Dome(DOME_HALF * 0.97, DOME_H - 0.1, sag=0.03, wrinkle=0.0)


def _dome_body(kind):
    fly, inner = _fly(), _inner()
    rows = [fly.skin(code(kind, 0), FLY_T0, 1.0, 96, 22, hole=_half_ellipse(DOOR_W, FLY_T0, DOOR_H))]
    rows.append(inner.skin(INNER, 0.0, 0.985, 64, 16, hole=_half_ellipse(INNER_DOOR_W, 0.0, INNER_DOOR_H),
                           sway=0.3, ao_floor=0.7))
    # the poles: two bent aluminium arcs crossing at the top, a finger's width over the fly
    t = np.linspace(0.0, 1.0, 26)
    for thc in (math.pi / 4, 3 * math.pi / 4):
        for sgn in (1.0, -1.0):
            a = thc if sgn > 0 else thc - math.pi
            P = fly.pos(np.full_like(t, a), t) + fly.normal(np.full_like(t, a), np.clip(t, 1e-3, 0.999)) * 0.014
            P[0, 1] = 0.0
            rows.append(_tube(P, 0.0065, POLE, sides=6))
    # the fly's hem a little darker, its seams are in the shader; zipper tape round the door
    rows.append(_zip_tape(fly))
    # rolled-up inner door at the bottom of the inner doorway
    w = np.linspace(-INNER_DOOR_W, INNER_DOOR_W, 12)
    P = inner.pos(w, np.full_like(w, 0.04)) + np.array([0.0, 0.0, 0.03])
    rows.append(_tube(P, 0.035, INNER, sides=7, ao=0.75))
    # guy lines from each pole's middle to a stake out on the diagonal; stakes at the four corners
    for thc in (math.pi / 4, 3 * math.pi / 4, -math.pi / 4, -3 * math.pi / 4):
        top = fly.pos(thc, 0.5) + fly.normal(thc, 0.5) * 0.02
        foot = fly.pos(thc, 0.0)
        out = foot / np.linalg.norm(foot[[0, 2]]) * (np.linalg.norm(foot[[0, 2]]) + 0.95)
        out[1] = 0.03
        rows.append(_cord(top, out, sag=0.02))
        rows.append(_stake(out[0], out[2], 0.0, 0.0))
        rows.append(_stake(foot[0] * 1.03, foot[2] * 1.03, 0.0, 0.0))
    vz = fly.pos(0.0, FLY_T0)
    rows.append(_cord(vz, (0.0, 0.03, vz[2] + 0.35)))
    rows.append(_stake(0.0, vz[2] + 0.35, 0.0, 0.0))
    for side in (1.0, -1.0):                                        # side guy lines at mid-wall
        p = fly.pos(side * math.pi / 2, 0.45) + fly.normal(side * math.pi / 2, 0.45) * 0.01
        rows.append(_cord(p, (side * 2.05, 0.03, 0.0), sag=0.02))
        rows.append(_stake(side * 2.05, 0.0, 0.0, 0.0))
    # the fly door, rolled up, is the separate door mesh; its toggles hang above it
    rows.append(_box(fly.pos(0.0, FLY_T0 + DOOR_H + 0.05) + [0, 0, 0.02], (0.05, 0.02, 0.012), ZIP))
    rows.append(_box((0.0, 0.012, 0.0), (DOME_HALF * 1.92, 0.012, DOME_HALF * 1.92), FLOOR, ao=0.6))
    rows.append(_interior("dome", kind))
    return np.concatenate(rows)


def _zip_tape(fly):
    """The dark zipper tape round the D-shaped door, standing a few millimetres proud of the fly."""
    a = np.linspace(0.0, math.pi, 40)
    th = DOOR_W * np.cos(a) * 1.0
    t = FLY_T0 + DOOR_H * np.sin(a)
    P = fly.pos(th, t) + fly.normal(th, np.clip(t, 1e-3, 0.999)) * 0.006
    return _tube(P, 0.009, ZIP, sides=4)


def _door_dome(kind, o):
    fly = _fly()
    nr, nph = 9, 29
    R, PH = np.meshgrid(np.linspace(0.0, 1.0, nr), np.linspace(0.0, math.pi, nph), indexing="ij")
    th = DOOR_W * R * np.cos(PH)
    t = FLY_T0 + DOOR_H * R * np.sin(PH)
    k = float(np.clip((o - 0.45) / 0.55, 0.0, 1.0))
    if k > 0.0:
        # rolled to the left side of the doorway and tied: the panel slides along the fly and bunches
        th = th + (-DOOR_W * 0.97 - th) * (0.88 * k)
    P0 = fly.pos(th, t)
    N0 = fly.normal(th, np.clip(t, 1e-3, 0.999))
    P = _open_flap(P0, N0, R, PH / math.pi, min(o, 0.45) * (1.0 - k))
    if k > 0.0:
        bunch = 0.012 + 0.028 * k * (0.6 + 0.4 * np.sin(PH * 9.0 + R * 5.0)) * np.sin(np.clip(R, 0, 1) * math.pi * 0.5)
        P = P + N0 * bunch[..., None]
    N = _grid_normals(P, N0)
    ao = 0.8 + 0.2 * np.clip((t - FLY_T0) / 0.3, 0.0, 1.0)
    sway = code(kind, 0.9 * R)
    return _rows(_grid_tris(P), _grid_tris(N), _grid_tris(sway[..., None])[..., 0], _grid_tris(ao[..., None])[..., 0])


def _open_flap(P0, N0, edge, zip_s, o):
    """Deform a door panel. `edge` 0 at the hinge / middle .. 1 at the zipped edge, `zip_s` 0..1 the
    position along the zip. o 0 = closed; up to 0.45 the zip runs and the freed edge sags in (a slit);
    (the caller rolls it away after that)."""
    P = P0.copy()
    u = min(o / 0.45, 1.0)
    detach = np.clip((u * 1.15 - zip_s) / 0.25, 0.0, 1.0)
    w = detach * edge ** 2.5
    P -= N0 * (0.11 * w)[..., None]
    P[..., 1] -= 0.04 * w
    return P


# ------------------------------------------------------------------------------------ the ridge tent
RIDGE_W, RIDGE_L, RIDGE_H, WALL_H = 2.1, 2.5, 1.38, 0.32


def _ridge_side(sgn, b, a):
    """One long side: b 0..1 along the tent (back to front), a 0..1 from the ground up to the ridge."""
    b, a = np.broadcast_arrays(np.asarray(b, np.float64), np.asarray(a, np.float64))
    ae = 0.22                                              # the sidewall's share of the panel
    z = (b - 0.5) * RIDGE_L
    sag_l = np.sin(math.pi * b)                            # between the poles everything sags a little
    ridge_y = RIDGE_H - 0.05 * sag_l
    hw = RIDGE_W / 2
    wall = a < ae
    aw = np.clip(a / ae, 0.0, 1.0)
    ar = np.clip((a - ae) / (1.0 - ae), 0.0, 1.0)
    # the sidewall leans out a little at its foot; the roof is a sagging line from the eave to the ridge
    xw = hw + 0.06 * (1.0 - aw)
    yw = WALL_H * aw
    xr = hw * (1.0 - ar)
    yr = WALL_H + (ridge_y - WALL_H) * ar
    across = np.sin(math.pi * ar) * (0.045 + 0.03 * sag_l)
    slope = math.atan2(RIDGE_H - WALL_H, hw)
    xr = xr - across * math.sin(slope)
    yr = yr - across * math.cos(slope)
    x = np.where(wall, xw, xr) - 0.025 * sag_l * np.sin(math.pi * aw) * wall
    y = np.where(wall, yw, yr)
    x = x + 0.004 * np.sin(z * 31.0 + a * 9.0) * (1.0 - np.abs(2 * b - 1.0)) * (a < 0.6)   # wrinkles
    return np.stack([sgn * x, y, z], -1)


def _ridge_end_halfwidth(y):
    return np.where(y < WALL_H, RIDGE_W / 2 + 0.06 * (1.0 - y / WALL_H),
                    RIDGE_W / 2 * (1.0 - (y - WALL_H) / (RIDGE_H - WALL_H)))


def _ridge_end(front, u, v):
    """An end panel: u -1..1 across, v 0..1 up. The ends bow in a little."""
    u, v = np.broadcast_arrays(np.asarray(u, np.float64), np.asarray(v, np.float64))
    y = v * RIDGE_H
    x = u * _ridge_end_halfwidth(y)
    z = (0.5 if front else -0.5) * RIDGE_L - (1 if front else -1) * 0.035 * (1 - u * u) * np.sin(math.pi * v)
    return np.stack([x, y, z], -1)


def _ridge_body(kind):
    rows = []
    for sgn in (1.0, -1.0):
        B, A = np.meshgrid(np.linspace(0.0, 1.0, 34), np.linspace(0.0, 1.0, 18), indexing="ij")
        P = _ridge_side(sgn, B, A)
        N = _grid_normals(P, np.stack([np.full_like(B, sgn), np.full_like(B, 0.6), np.zeros_like(B)], -1))
        ao = 0.55 + 0.45 * np.clip(A / 0.3, 0.0, 1.0) ** 0.7
        sw = code(kind, np.sin(math.pi * B) * np.sin(math.pi * np.clip(A, 0, 1)) ** 0.7)
        rows.append(_rows(_grid_tris(P), _grid_tris(N), _grid_tris(sw[..., None])[..., 0],
                          _grid_tris(ao[..., None])[..., 0]))
    U, V = np.meshgrid(np.linspace(-1.0, 1.0, 17), np.linspace(0.0, 1.0, 14), indexing="ij")
    P = _ridge_end(False, U, V)
    N = _grid_normals(P, np.broadcast_to([0.0, 0.0, -1.0], P.shape))
    ao = 0.6 + 0.4 * np.clip(V / 0.25, 0.0, 1.0)
    rows.append(_rows(_grid_tris(P), _grid_tris(N), code(kind, 0.3), _grid_tris(ao[..., None])[..., 0]))
    for zs in (1.0, -1.0):                                  # upright poles, spikes through the grommets
        z = zs * (RIDGE_L / 2 + 0.015)
        rows.append(_tube([(0.0, 0.0, z), (0.0, RIDGE_H + 0.07, z)], 0.011, POLE, sides=6))
        stake_z = zs * (RIDGE_L / 2 + 1.35)
        rows.append(_cord((0.0, RIDGE_H + 0.04, z), (0.0, 0.03, stake_z), sag=0.03))
        rows.append(_stake(0.0, stake_z, 0.0, 0.0))
        for sgn in (1.0, -1.0):                             # corner pegs
            rows.append(_stake(sgn * (RIDGE_W / 2 + 0.08), zs * RIDGE_L / 2, 0.0, 0.0))
    for sgn in (1.0, -1.0):                                 # eave guy lines with pegs
        for z in (-0.8, 0.0, 0.8):
            e = (sgn * (RIDGE_W / 2), WALL_H + 0.01, z)
            sx = sgn * (RIDGE_W / 2 + 0.6)
            rows.append(_cord(e, (sx, 0.03, z), sag=0.01))
            rows.append(_stake(sx, z, 0.0, z))
    # a ridge seam strip, the door's centre zip and toggles
    zz = np.linspace(-RIDGE_L / 2, RIDGE_L / 2, 24)
    ridge = np.stack([np.zeros_like(zz), RIDGE_H - 0.05 * np.sin(math.pi * (zz / RIDGE_L + 0.5)) + 0.004, zz], -1)
    rows.append(_tube(ridge, 0.012, code(kind, 0.0), sides=4, ao=0.8))
    rows.append(_box((0.0, 0.012, 0.0), (RIDGE_W - 0.06, 0.012, RIDGE_L - 0.04), FLOOR, ao=0.6))
    rows.append(_interior("ridge", kind))
    return np.concatenate(rows)


def _door_ridge(kind, o):
    """The two front door halves; they meet on the zip down the middle and fold aside when open."""
    out = []
    for side in (1.0, -1.0):
        U, V = np.meshgrid(np.linspace(0.0, 1.0, 9), np.linspace(0.0, 1.0, 14), indexing="ij")
        P0 = _ridge_end(True, side * U, V)
        N0 = _grid_normals(P0, np.broadcast_to([0.0, 0.0, 1.0], P0.shape))
        edge = 1.0 - U                                         # 1 at the zip in the middle
        zip_s = V                                              # the zip runs bottom to top... from the top down:
        P = _open_flap(P0, N0, edge, 1.0 - zip_s, min(o, 0.45))
        k = float(np.clip((o - 0.45) / 0.55, 0.0, 1.0))
        if k > 0.0:                                            # fold toward the side and tie back
            hw = _ridge_end_halfwidth(P0[..., 1])
            x_tied = side * hw * (0.82 + 0.18 * U)
            P[..., 0] = P[..., 0] + (x_tied - P[..., 0]) * k
            P[..., 2] += 0.07 * k * np.sin(math.pi * U) * (1.0 - V * 0.5)
        N = _grid_normals(P, N0)
        ao = 0.75 + 0.25 * np.clip(V / 0.3, 0.0, 1.0)
        sw = code(kind, 0.8 * edge * np.sin(math.pi * np.clip(V, 0, 1)) ** 0.5)
        out.append(_rows(_grid_tris(P), _grid_tris(N), _grid_tris(sw[..., None])[..., 0],
                         _grid_tris(ao[..., None])[..., 0]))
    return np.concatenate(out)


# ------------------------------------------------------------------------------------ inside
def _bag(x, z, yaw, kind, length=1.95):
    """A quilted mummy bag lying on its mat: wide at the shoulders, a hood at the head end (+z local)."""
    s = np.linspace(0.0, 1.0, 30)
    ph = np.linspace(0.0, math.pi, 12)
    S, PH = np.meshgrid(s, ph, indexing="ij")
    w = 0.22 + 0.12 * np.sin(np.clip(S, 0, 0.85) / 0.85 * math.pi / 2) - 0.06 * np.clip((S - 0.88) / 0.12, 0, 1)
    h = (0.1 + 0.05 * np.sin(S * math.pi)) * (1.0 + 0.08 * np.cos(S * 2 * math.pi * 8) ** 2)   # baffles
    h = h + 0.05 * np.exp(-((S - 0.95) / 0.05) ** 2)                                           # the hood
    lx = w * np.cos(PH)
    ly = 0.035 + h * np.sin(PH)
    lz = (S - 0.5) * length
    P = np.stack([lx, ly, lz], -1)
    N0 = np.stack([np.cos(PH), np.sin(PH) * 1.5, np.zeros_like(S)], -1)
    N = _grid_normals(P, N0)
    R = _rot(yaw)
    P = P @ R.T + (x, 0.0, z)
    N = N @ R.T
    ao = 0.6 + 0.4 * np.sin(PH)
    return _rows(_grid_tris(P), _grid_tris(N), kind, _grid_tris(ao[..., None])[..., 0])


def _pack(x, z, yaw):
    rows = [_box((0.0, 0.27, 0.0), (0.34, 0.5, 0.22), PACK, ao=0.85),
            _box((0.0, 0.52, -0.01), (0.33, 0.08, 0.24), PACK, ao=0.9),              # the lid
            _box((0.0, 0.22, 0.12), (0.26, 0.22, 0.05), PACK, ao=0.8),               # front pocket
            _box((0.09, 0.3, -0.12), (0.04, 0.42, 0.02), ZIP), _box((-0.09, 0.3, -0.12), (0.04, 0.42, 0.02), ZIP)]
    out = np.concatenate(rows)
    R = _rot(yaw, 0.0, 0.12)
    out[:, 0:3] = out[:, 0:3] @ R.T + (x, 0.0, z)
    out[:, 3:6] = out[:, 3:6] @ R.T
    return out


def _lantern(y_top, z=LANTERN_Z):
    """A small camping lantern hanging on a cord from the top: cap, glass (glows when lit), base."""
    rows = _lantern_at_origin(y_top)
    rows[:, 2] += z
    return rows


def _lantern_at_origin(y_top):
    y = y_top - 0.22
    rows = [_tube([(0.0, y_top, 0.0), (0.0, y + 0.1, 0.0)], 0.002, CORD, sides=3),
            _tube([(0.0, y + 0.075, 0.0), (0.0, y + 0.1, 0.0)], 0.045, METAL, sides=8),
            _tube([(0.0, y - 0.035, 0.0), (0.0, y + 0.075, 0.0)], 0.037, GLASS, sides=8),
            _tube([(0.0, y - 0.06, 0.0), (0.0, y - 0.035, 0.0)], 0.045, METAL, sides=8)]
    for r in rows[1:]:                                       # caps on the tubes
        pass
    rows.append(_box((0.0, y + 0.1, 0.0), (0.09, 0.004, 0.09), METAL))
    rows.append(_box((0.0, y - 0.06, 0.0), (0.09, 0.004, 0.09), METAL))
    return np.concatenate(rows)


def _interior(typ, kind):
    """Floor things: a mat and a bag (yours lies so you face the door), a pack in a back corner and the
    lantern hanging from the top."""
    bag_kind = BAG_BLUE if kind == 6 else BAG_RED
    if typ == "dome":
        bx, bz, yaw = -0.22, 0.0, math.pi              # the head end toward the back wall
        px, pz = 0.55, -0.6
    else:
        bx, bz, yaw = 0.35, -0.1, math.pi
        px, pz = -0.42, -0.85                          # under the slope: further out it pokes through the roof
    rows = [_box((bx, 0.03, bz), (0.56, 0.018, 1.86), MAT, yaw=yaw, ao=0.85),
            _bag(bx, bz, yaw, bag_kind, length=1.85 if typ == "dome" else 1.95),
            _pack(px, pz, 0.5 if typ == "dome" else -0.3),
            _lantern(LANTERN_Y[typ] + 0.22)]
    # a rolled jacket as a pillow and a water bottle
    rows.append(_tube([(bx - 0.18, 0.09, bz - 0.86), (bx + 0.18, 0.09, bz - 0.86)], 0.07, PACK, sides=7, ao=0.8))
    rows.append(_tube([(px - 0.35, 0.0, pz + 0.25), (px - 0.35, 0.22, pz + 0.25)], 0.035, POLE, sides=7))
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ public
_CACHE = {}


def body(kind):
    """The whole tent except its door, for fly colour `kind` (3, 4 or 6)."""
    kind = int(kind)
    if ("body", kind) not in _CACHE:
        _CACHE[("body", kind)] = (_dome_body if TYPE[kind] == "dome" else _ridge_body)(float(kind))
    return _CACHE[("body", kind)]


def door(kind, open_):
    """The door panel(s) at an open level (snapped to DOOR_LEVELS steps)."""
    kind = int(kind)
    level = door_level(open_)
    if ("door", kind, level) not in _CACHE:
        o = level / (DOOR_LEVELS - 1)
        _CACHE[("door", kind, level)] = (_door_dome if TYPE[kind] == "dome" else _door_ridge)(float(kind), o)
    return _CACHE[("door", kind, level)]


def door_level(open_):
    return int(round(float(np.clip(open_, 0.0, 1.0)) * (DOOR_LEVELS - 1)))


def lantern_local(kind):
    """Where the hanging lantern's light sits, in the tent's local space."""
    return (0.0, LANTERN_Y[TYPE[int(kind)]] - 0.05, LANTERN_Z)


def triangle_count(kind):
    return (len(body(kind)) + len(door(kind, 0.0))) // 3
