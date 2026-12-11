"""Phase 0 benchmark scene data (pure NumPy, no OpenGL): terrain, lake, vegetation, meshes, culling.

Everything here is deterministic (fixed seeds) so every benchmark run draws exactly the same world.
Units are metres. y is up. The playable square is [-HALF, HALF] on x and z; the outer ring runs to
OUTER and only exists to give a far horizon of hills.
"""
import math

import numpy as np

HALF = 300.0                        # playable area: 600 x 600 m
CELL = 2.0                          # inner terrain grid spacing
OUTER = 1600.0                      # far ring radius (horizon hills)
OUTER_CELL = 32.0
WATER_Y = 0.0
LAKE_C = (70.0, 90.0)               # lake centre and radii (an ellipse with a wobbly shore)
LAKE_R = (150.0, 95.0)
CAMP = (-95.0, -20.0)               # campsite centre (fire)


# ---------------------------------------------------------------------------------------------- noise
def _hash(ix, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iz.astype(np.int64) * 668265263 + seed * 1442695) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float64) / 65535.0


def value_noise(x, z, seed=0):
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    ix, iz = np.floor(x), np.floor(z)
    fx, fz = x - ix, z - iz
    ux, uz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    ix, iz = ix.astype(np.int64), iz.astype(np.int64)
    a, b = _hash(ix, iz, seed), _hash(ix + 1, iz, seed)
    c, d = _hash(ix, iz + 1, seed), _hash(ix + 1, iz + 1, seed)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uz


def fbm(x, z, octaves=4, seed=0):
    total, amp, freq, norm = 0.0, 0.5, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * value_noise(x * freq, z * freq, seed + o * 17)
        norm += amp
        amp *= 0.5
        freq *= 2.03
    return total / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# -------------------------------------------------------------------------------------------- terrain
def lake_mask(x, z):
    """1 inside the lake, 0 on land (soft shore)."""
    lx, lz = (x - LAKE_C[0]) / LAKE_R[0], (z - LAKE_C[1]) / LAKE_R[1]
    d = np.sqrt(lx * lx + lz * lz) + 0.22 * (fbm(x / 55.0, z / 55.0, 3, 9) - 0.5)
    return smoothstep(1.08, 0.78, d), d


def height(x, z):
    """Terrain height at (x, z) - vectorised."""
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    hills = fbm(x / 170.0, z / 170.0, 5, 1) * 30.0 - 9.0
    ridge = (1.0 - np.abs(2.0 * fbm(x / 400.0, z / 400.0, 3, 7) - 1.0)) * 14.0
    r = np.sqrt(x * x + z * z)
    rim = smoothstep(280.0, 700.0, r) * (45.0 + 70.0 * fbm(x / 260.0, z / 260.0, 4, 3))
    h = 4.0 + hills + ridge * 0.6 + rim
    h = np.maximum(h, 1.2 + 0.6 * value_noise(x / 9.0, z / 9.0, 5))      # dry land never dips under water
    lake, d = lake_mask(x, z)
    bed = -1.5 - 7.0 * smoothstep(0.95, 0.2, d)
    h = h * (1.0 - lake) + bed * lake
    cd = np.hypot(x - CAMP[0], z - CAMP[1])
    flat = smoothstep(24.0, 9.0, cd)
    h = h * (1.0 - flat) + camp_height() * flat
    return h


_CAMP_H = None


def camp_height():
    global _CAMP_H
    if _CAMP_H is None:
        _CAMP_H = 0.0
        x, z = np.array([CAMP[0]]), np.array([CAMP[1]])
        hills = fbm(x / 170.0, z / 170.0, 5, 1) * 30.0 - 9.0
        ridge = (1.0 - np.abs(2.0 * fbm(x / 400.0, z / 400.0, 3, 7) - 1.0)) * 14.0
        _CAMP_H = float(max(2.0, (4.0 + hills + ridge * 0.6)[0]))
    return _CAMP_H


class Heightfield:
    """The inner terrain as a regular grid, with fast bilinear lookups."""

    def __init__(self, half=HALF, cell=CELL):
        self.half, self.cell = half, cell
        self.n = int(round(2 * half / cell)) + 1
        xs = np.linspace(-half, half, self.n)
        self.xs = xs
        gx, gz = np.meshgrid(xs, xs)                       # [row=z, col=x]
        self.h = height(gx, gz).astype(np.float32)

    def sample(self, x, z):
        x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
        fx = np.clip((x + self.half) / self.cell, 0, self.n - 1.001)
        fz = np.clip((z + self.half) / self.cell, 0, self.n - 1.001)
        ix, iz = np.floor(fx).astype(np.int64), np.floor(fz).astype(np.int64)
        tx, tz = fx - ix, fz - iz
        h = self.h
        a, b = h[iz, ix], h[iz, ix + 1]
        c, d = h[iz + 1, ix], h[iz + 1, ix + 1]
        return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz

    def normals(self):
        h = self.h.astype(np.float64)
        dx = np.gradient(h, self.cell, axis=1)
        dz = np.gradient(h, self.cell, axis=0)
        n = np.stack([-dx, np.ones_like(h), -dz], axis=-1)
        return (n / np.linalg.norm(n, axis=-1, keepdims=True)).astype(np.float32)


def grid_mesh(xs, heights, normals, skip_inside=None, drop=0.0):
    """Indexed triangle grid. Vertex = position(3) + normal(3). skip_inside: drop cells fully inside
    the square [-s, s] (the inner terrain covers them)."""
    n = len(xs)
    gx, gz = np.meshgrid(xs, xs)
    verts = np.concatenate([np.stack([gx, heights - drop, gz], -1), normals], -1).reshape(-1, 6).astype(np.float32)
    i = np.arange(n - 1)
    r, c = np.meshgrid(i, i, indexing="ij")
    r, c = r.ravel(), c.ravel()
    if skip_inside is not None:
        x0, x1 = xs[c], xs[c + 1]
        z0, z1 = xs[r], xs[r + 1]
        keep = ~((x0 >= -skip_inside) & (x1 <= skip_inside) & (z0 >= -skip_inside) & (z1 <= skip_inside))
        r, c = r[keep], c[keep]
    a = r * n + c
    b, cc, d = a + 1, a + n, a + n + 1
    idx = np.stack([a, cc, b, b, cc, d], -1).ravel().astype(np.uint32)
    return verts, idx


def terrain_meshes(hf):
    inner = grid_mesh(hf.xs, hf.h, hf.normals())
    xs = np.arange(-OUTER, OUTER + 0.1, OUTER_CELL)
    gx, gz = np.meshgrid(xs, xs)
    h = height(gx, gz).astype(np.float32)
    dx = np.gradient(h.astype(np.float64), OUTER_CELL, axis=1)
    dz = np.gradient(h.astype(np.float64), OUTER_CELL, axis=0)
    nrm = np.stack([-dx, np.ones_like(dx), -dz], -1)
    nrm = (nrm / np.linalg.norm(nrm, axis=-1, keepdims=True)).astype(np.float32)
    outer = grid_mesh(xs, h, nrm, skip_inside=HALF - OUTER_CELL, drop=0.6)
    return inner, outer


# -------------------------------------------------------------------------------------- vegetation data
def scatter_trees(hf, count, seed=11, spacing=5.0):
    """Tree instances (count, 8): x, y, z, height, yaw, width, colour variation, kind (0 pine 1 dead)."""
    rng = np.random.default_rng(seed)
    g = np.arange(-HALF + spacing / 2, HALF, spacing)
    gx, gz = np.meshgrid(g, g)
    x = (gx + rng.uniform(-0.45, 0.45, gx.shape) * spacing).ravel()
    z = (gz + rng.uniform(-0.45, 0.45, gz.shape) * spacing).ravel()
    lake, _ = lake_mask(x, z)
    camp = np.hypot(x - CAMP[0], z - CAMP[1])
    road = np.abs(z - (-20.0 + 25.0 * np.sin(x / 90.0))) if True else 0       # the access road (a gap)
    density = fbm(x / 90.0, z / 90.0, 3, 21)
    ok = (lake < 0.02) & (camp > 17.0) & (road > 5.0) & (np.abs(x) < HALF - 2) & (np.abs(z) < HALF - 2)
    score = density + rng.uniform(0, 0.55, len(x))
    score[~ok] = -1
    order = np.argsort(-score)[:count]
    order = order[score[order] > 0]
    x, z = x[order], z[order]
    y = hf.sample(x, z)
    h = rng.uniform(13.0, 25.0, len(x))
    out = np.zeros((len(x), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2], out[:, 3] = x, y - 0.15, z, h
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(x))
    out[:, 5] = rng.uniform(0.8, 1.2, len(x))
    out[:, 6] = rng.uniform(0, 1, len(x))
    out[:, 7] = (rng.uniform(0, 1, len(x)) < 0.06).astype(np.float32)      # a few dead, bare trees
    return out


def scatter_far_trees(count, seed=12):
    """Impostor-only trees on the horizon hills (outside the playable square)."""
    rng = np.random.default_rng(seed)
    out = []
    while sum(len(o) for o in out) < count:
        x = rng.uniform(-900, 900, count)
        z = rng.uniform(-900, 900, count)
        keep = (np.maximum(np.abs(x), np.abs(z)) > HALF + 4)
        x, z = x[keep], z[keep]
        y = height(x, z) - 0.6
        o = np.zeros((len(x), 8), np.float32)
        o[:, 0], o[:, 1], o[:, 2] = x, y, z
        o[:, 3] = rng.uniform(15, 26, len(x))
        o[:, 4] = rng.uniform(0, 6.28, len(x))
        o[:, 5] = rng.uniform(0.8, 1.2, len(x))
        o[:, 6] = rng.uniform(0, 1, len(x))
        out.append(o)
    return np.concatenate(out)[:count]


def scatter_ground(hf, trees, count, seed=13, size=(0.6, 1.4), near_trees=True):
    """Small instances (ferns / bushes): (count, 8) x, y, z, size, yaw, variant, tint, unused."""
    rng = np.random.default_rng(seed)
    if near_trees and len(trees):
        pick = rng.integers(0, len(trees), count)
        ang = rng.uniform(0, 2 * math.pi, count)
        rad = rng.uniform(1.2, 9.0, count)
        x = trees[pick, 0] + np.cos(ang) * rad
        z = trees[pick, 2] + np.sin(ang) * rad
    else:
        x = rng.uniform(-HALF, HALF, count)
        z = rng.uniform(-HALF, HALF, count)
    lake, _ = lake_mask(x, z)
    camp = np.hypot(x - CAMP[0], z - CAMP[1])
    ok = (lake < 0.01) & (camp > 6.0) & (np.abs(x) < HALF) & (np.abs(z) < HALF)
    x, z = x[ok], z[ok]
    out = np.zeros((len(x), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2] = x, hf.sample(x, z) - 0.05, z
    out[:, 3] = rng.uniform(size[0], size[1], len(x))
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(x))
    out[:, 5] = rng.integers(0, 4, len(x))
    out[:, 6] = rng.uniform(0, 1, len(x))
    return out


def scatter_reeds(hf, count, seed=14):
    """Reed clumps in the shallow water along the shore."""
    rng = np.random.default_rng(seed)
    ang = rng.uniform(0, 2 * math.pi, count * 6)
    k = rng.uniform(0.85, 1.05, count * 6)
    x = LAKE_C[0] + np.cos(ang) * LAKE_R[0] * k
    z = LAKE_C[1] + np.sin(ang) * LAKE_R[1] * k
    y = hf.sample(x, z)
    ok = (y < -0.05) & (y > -0.9)
    x, z, y = x[ok][:count], z[ok][:count], y[ok][:count]
    out = np.zeros((len(x), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2] = x, y, z
    out[:, 3] = rng.uniform(1.4, 2.2, len(x)) - y      # stick out of the water
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(x))
    out[:, 5] = 4                                       # the reed variant of the card texture
    out[:, 6] = rng.uniform(0, 1, len(x))
    return out


# -------------------------------------------------------------------------------------------- meshes
def _ring(n, r, y, jag=0.0, phase=0.0):
    a = np.arange(n) * 2 * math.pi / n + phase
    rr = r * (1.0 - jag * (np.arange(n) % 2))
    return np.stack([np.cos(a) * rr, np.full(n, y), np.sin(a) * rr], -1)


def _tri_list(tris, normals, kind, ao):
    """tris (T, 3, 3), normals (T, 3, 3), kind/ao (T, 3) -> (T*3, 8) vertex rows."""
    v = np.concatenate([tris.reshape(-1, 3), normals.reshape(-1, 3),
                        kind.reshape(-1, 1), ao.reshape(-1, 1)], 1)
    return v.astype(np.float32)


def _cylinder(n, r0, r1, y0, y1):
    b, t = _ring(n, r0, y0), _ring(n, r1, y1)
    tris, nrm = [], []
    for i in range(n):
        j = (i + 1) % n
        q = [b[i], t[i], b[j], b[j], t[i], t[j]]
        nn = [b[i] * [1, 0, 1], t[i] * [1, 0, 1], b[j] * [1, 0, 1], b[j] * [1, 0, 1], t[i] * [1, 0, 1], t[j] * [1, 0, 1]]
        tris += [q[:3], q[3:]]
        nrm += [nn[:3], nn[3:]]
    tris = np.array(tris)
    nrm = np.array(nrm, np.float64)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-6)
    return tris, nrm


def pine_mesh(layers=8, segs=20, trunk_segs=8, mid=True):
    """A unit-height pine (scaled per instance by its height). Rows: pos3 nrm3 kind ao.
    kind 0 = bark, 1 = needles. Star-shaped skirts give a branchy silhouette; vertex AO darkens the
    inside and the lower layers."""
    parts = []
    tt, tn = _cylinder(trunk_segs, 0.017, 0.004, -0.05, 0.92)
    parts.append(_tri_list(tt, tn, np.zeros(tt.shape[:2]), np.full(tt.shape[:2], 0.55)))
    for i in range(layers):
        t = i / max(1, layers - 1)
        yb = 0.16 + t * 0.70
        lh = 0.20 - 0.07 * t
        r = 0.235 * (1.0 - t) ** 0.85 + 0.035
        phase = i * 0.7
        outer = _ring(segs, r, yb - 0.035 - 0.03 * (1 - t), jag=0.30, phase=phase)
        apex = np.array([0.0, yb + lh, 0.0])
        under = np.array([0.0, yb + 0.02, 0.0])
        ao_layer = 0.45 + 0.55 * t
        tris, nrm, aos = [], [], []
        if mid:
            midr = _ring(segs, r * 0.5, yb + lh * 0.42, jag=0.12, phase=phase)
        for k in range(segs):
            j = (k + 1) % segs
            o0, o1 = outer[k], outer[j]
            if mid:
                m0, m1 = midr[k], midr[j]
                face = [[apex, m0, m1], [m0, o0, o1], [m0, o1, m1]]
                ao = [[0.55, 0.8, 0.8], [0.8, 1.0, 1.0], [0.8, 1.0, 0.8]]
            else:
                face = [[apex, o0, o1]]
                ao = [[0.6, 1.0, 1.0]]
            for f, a in zip(face, ao):
                tris.append([f[0], f[2], f[1]])
                aos.append([a[0], a[2], a[1]])
                nn = []
                for p in (f[0], f[2], f[1]):
                    rad = np.array([p[0], 0.0, p[2]])
                    ln = np.linalg.norm(rad)
                    rad = rad / ln if ln > 1e-6 else np.zeros(3)
                    v = rad * 0.75 + np.array([0, 0.75, 0])
                    nn.append(v / np.linalg.norm(v))
                nrm.append(nn)
            tris.append([o0, under, o1])                     # underside (dark)
            aos.append([0.35, 0.2, 0.35])
            nrm.append([[0, -1, 0]] * 3)
        tris = np.array(tris, np.float64)
        nrm = np.array(nrm, np.float64)
        a = np.array(aos) * ao_layer
        parts.append(_tri_list(tris, nrm, np.ones(a.shape), a))
    return np.concatenate(parts)


def dead_tree_mesh(segs=6):
    """A bare dead pine: trunk plus a few stubby branches (kind 0 only)."""
    parts = []
    tt, tn = _cylinder(segs, 0.02, 0.005, -0.05, 0.95)
    parts.append(_tri_list(tt, tn, np.zeros(tt.shape[:2]), np.full(tt.shape[:2], 0.6)))
    rng = np.random.default_rng(3)
    for i in range(7):
        y = 0.35 + i * 0.08
        a = rng.uniform(0, 6.28)
        L = 0.12 * (1 - i / 9)
        bt, bn = _cylinder(4, 0.005, 0.002, 0.0, L)
        # rotate the branch to point outward and up a little
        ca, sa = math.cos(a), math.sin(a)
        tilt = 1.15
        ct, st = math.cos(tilt), math.sin(tilt)
        R = np.array([[1, 0, 0], [0, ct, -st], [0, st, ct]]) @ np.eye(3)
        Ry = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
        M = Ry @ R
        bt = bt @ M.T + [0, y, 0]
        bn = bn @ M.T
        parts.append(_tri_list(bt, bn, np.zeros(bt.shape[:2]), np.full(bt.shape[:2], 0.7)))
    return np.concatenate(parts)


def impostor_quads():
    """Two crossed unit quads (x in [-0.5, 0.5] of the tree's width factor, y 0..1), both sides.
    Rows: pos3 nrm3 u v."""
    rows = []
    for ang in (0.0, math.pi / 2):
        c, s = math.cos(ang), math.sin(ang)
        p = [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 0), (0.5, 1), (-0.5, 1)]
        for side in (1, -1):
            pts = p if side == 1 else [p[0], p[2], p[1], p[3], p[5], p[4]]
            for (u, v) in pts:
                x, z = u * c, u * s
                rows.append([x, v, z, -s * side, 0.0, c * side, u + 0.5, v])
    return np.array(rows, np.float32)


def card_mesh(n=3):
    """Ferns / reeds: n crossed upright cards, pos3 nrm3 u v (u spans 0..1 across, v 0..1 up)."""
    rows = []
    for k in range(n):
        ang = k * math.pi / n
        c, s = math.cos(ang), math.sin(ang)
        for (u, v) in [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 0), (0.5, 1), (-0.5, 1)]:
            rows.append([u * c, v, u * s, -s, 0.35, c, u + 0.5, v])
    return np.array(rows, np.float32)


def rock_mesh(subdiv=1, seed=5):
    """A lumpy boulder (unit size, sits on y=0): an icosphere with noise. Rows: pos3 nrm3 kind ao."""
    t = (1 + 5 ** 0.5) / 2
    v = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t],
                  [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], np.float64)
    f = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6],
         [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10],
         [8, 6, 7], [9, 8, 1]]
    verts = [p / np.linalg.norm(p) for p in v]
    faces = f
    for _ in range(subdiv):
        cache, nf = {}, []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache:
                m = verts[a] + verts[b]
                verts.append(m / np.linalg.norm(m))
                cache[k] = len(verts) - 1
            return cache[k]
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
        faces = nf
    P = np.array(verts)
    rng = np.random.default_rng(seed)
    P *= (1.0 + 0.22 * (value_noise(P[:, 0] * 2.1 + 5, P[:, 2] * 2.1 + P[:, 1] * 1.7, seed) - 0.5)
          + rng.uniform(-0.04, 0.04, len(P)))[:, None]
    P[:, 1] = np.where(P[:, 1] < 0, P[:, 1] * 0.35, P[:, 1] * 0.75)
    P[:, 1] += 0.25
    F = np.array(faces)
    tris = P[F]
    fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    fn /= np.linalg.norm(fn, axis=1, keepdims=True)
    # smooth normals
    vn = np.zeros_like(P)
    for k in range(3):
        np.add.at(vn, F[:, k], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True)
    nrm = vn[F]
    ao = np.clip(0.45 + P[F][:, :, 1] * 0.9, 0.35, 1.0)
    return _tri_list(tris, nrm, np.full(ao.shape, 2.0), ao)


def log_mesh(segs=8):
    """A fallen log along x (length 1, radius 0.5 before scaling), kind 0 (bark)."""
    tt, tn = _cylinder(segs, 0.5, 0.45, -0.5, 0.5)
    R = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], np.float64)       # y-axis cylinder -> x axis
    tt = tt @ R.T + [0, 0.45, 0]
    tn = tn @ R.T
    return _tri_list(tt, tn, np.zeros(tt.shape[:2]), np.full(tt.shape[:2], 0.8))


def box_tris(c, size, kind, ao=1.0):
    """An axis box as triangle rows (pos3 nrm3 kind ao)."""
    cx, cy, cz = c
    sx, sy, sz = (s / 2 for s in size)
    faces = [((1, 0, 0), [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]),
             ((-1, 0, 0), [(-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1)]),
             ((0, 1, 0), [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)]),
             ((0, -1, 0), [(-1, -1, 1), (-1, -1, -1), (1, -1, -1), (1, -1, 1)]),
             ((0, 0, 1), [(1, -1, 1), (1, 1, 1), (-1, 1, 1), (-1, -1, 1)]),
             ((0, 0, -1), [(-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)])]
    rows = []
    for n, q in faces:
        p = [(cx + a * sx, cy + b * sy, cz + d * sz) for a, b, d in q]
        for i in (0, 1, 2, 0, 2, 3):
            rows.append([*p[i], *n, kind, ao])
    return np.array(rows, np.float32)


def tent_mesh(w=2.2, h=1.3, L=2.6, kind=3.0):
    """An A-frame tent (closed ends) centred at the origin, entrance toward +z."""
    a, b = (-w / 2, 0, -L / 2), (w / 2, 0, -L / 2)
    c, d = (-w / 2, 0, L / 2), (w / 2, 0, L / 2)
    top0, top1 = (0, h, -L / 2), (0, h, L / 2)
    def tri(p, q, r, ao=(1, 1, 1)):
        n = np.cross(np.subtract(q, p), np.subtract(r, p))
        n = n / np.linalg.norm(n)
        return [[*p, *n, kind, ao[0]], [*q, *n, kind, ao[1]], [*r, *n, kind, ao[2]]]
    rows = []
    rows += tri(a, top0, c, (0.7, 1, 0.7)) + tri(c, top0, top1, (0.7, 1, 1))          # left slope
    rows += tri(b, d, top0, (0.7, 0.7, 1)) + tri(d, top1, top0, (0.7, 1, 1))          # right slope
    rows += tri(a, b, top0, (0.8, 0.8, 1))                                            # back
    rows += tri(c, top1, (0, 0, L / 2), (0.8, 1, 0.5)) + tri((0, 0, L / 2), top1, d, (0.5, 1, 0.8))
    return np.array(rows, np.float32)


def campsite_mesh(hf):
    """The hand-placed camp: fire ring stones, two seat logs, a tent, a picnic table, a woodpile."""
    cx, cz = CAMP
    cy = float(hf.sample(np.array([cx]), np.array([cz]))[0])
    parts = []
    rock = rock_mesh(1, seed=8)
    for i in range(11):
        a = i / 11 * 2 * math.pi
        s = 0.28 + 0.06 * math.sin(i * 3.1)
        p = rock[:, :3] * s
        p[:, 0] += cx + math.cos(a) * 0.82
        p[:, 2] += cz + math.sin(a) * 0.82
        p[:, 1] += cy - 0.06
        parts.append(np.concatenate([p, rock[:, 3:]], 1))
    logm = log_mesh(10)
    for (dx, dz, ang, L, r) in ((-2.8, 0.4, 1.35, 2.6, 0.2), (2.4, 1.6, -0.6, 2.3, 0.18),
                                (0.4, -0.25, 0.4, 0.9, 0.07), (-0.3, 0.2, -0.9, 0.85, 0.06),
                                (0.1, 0.35, 2.2, 0.8, 0.065)):
        p = logm[:, :3] * [L, r * 2, r * 2]
        n = logm[:, 3:6].copy()
        ca, sa = math.cos(ang), math.sin(ang)
        R = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
        p = p @ R.T
        n = n @ R.T
        p += [cx + dx, cy - 0.04 + (0.0 if r > 0.1 else 0.05), cz + dz]
        parts.append(np.concatenate([p, n, logm[:, 6:]], 1))
    tent = tent_mesh()
    ang = 0.5
    ca, sa = math.cos(ang), math.sin(ang)
    R = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
    p = tent[:, :3] @ R.T + [cx - 5.5, cy - 0.02, cz - 4.0]
    parts.append(np.concatenate([p, tent[:, 3:6] @ R.T, tent[:, 6:]], 1))
    tent2 = tent_mesh(kind=4.0)
    ang = -0.7
    ca, sa = math.cos(ang), math.sin(ang)
    R = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
    p = tent2[:, :3] @ R.T + [cx + 5.8, cy - 0.02, cz - 3.2]
    parts.append(np.concatenate([p, tent2[:, 3:6] @ R.T, tent2[:, 6:]], 1))
    tx, tz = cx - 1.5, cz + 6.0                                               # picnic table (planks)
    for b in (box_tris((tx, cy + 0.74, tz), (1.9, 0.06, 0.8), 5),
              box_tris((tx, cy + 0.44, tz - 0.62), (1.9, 0.05, 0.28), 5),
              box_tris((tx, cy + 0.44, tz + 0.62), (1.9, 0.05, 0.28), 5),
              box_tris((tx - 0.75, cy + 0.37, tz), (0.08, 0.74, 1.4), 5, 0.7),
              box_tris((tx + 0.75, cy + 0.37, tz), (0.08, 0.74, 1.4), 5, 0.7)):
        parts.append(b)
    for i in range(6):                                                         # a small woodpile
        p = logm[:, :3] * [0.7, 0.16, 0.16]
        p += [cx + 3.6, cy + 0.0 + 0.14 * (i // 3), cz - 1.6 + 0.17 * (i % 3) + 0.08 * (i // 3)]
        parts.append(np.concatenate([p, logm[:, 3:]], 1))
    return np.concatenate(parts).astype(np.float32)


# ------------------------------------------------------------------------------------------ culling
def frustum_planes(view_proj):
    """Six planes (a, b, c, d) from a row-major view-projection matrix (clip = M @ p)."""
    m = np.asarray(view_proj, np.float64)
    planes = np.array([m[3] + m[0], m[3] - m[0], m[3] + m[1], m[3] - m[1], m[3] + m[2], m[3] - m[2]])
    planes /= np.linalg.norm(planes[:, :3], axis=1, keepdims=True)
    return planes


def sphere_visible(planes, centers, radii):
    """Boolean mask: which spheres touch the frustum."""
    d = centers @ planes[:, :3].T + planes[:, 3]
    return np.all(d > -radii[:, None], axis=1)


def split_lods(inst, eye, planes, lod_dist, far):
    """Cull tree instances and split them by distance into (lod0, lod1, impostor) arrays."""
    c = inst[:, 0:3].astype(np.float64).copy()
    c[:, 1] += inst[:, 3] * 0.5
    r = inst[:, 3].astype(np.float64) * 0.6
    vis = sphere_visible(planes, c, r)
    d = np.hypot(c[:, 0] - eye[0], c[:, 2] - eye[2])
    vis &= d < far + r
    out = []
    edges = [0.0, lod_dist[0], lod_dist[1], far + 1e9]
    for i in range(3):
        m = vis & (d >= edges[i]) & (d < edges[i + 1])
        out.append(inst[m])
    return out
