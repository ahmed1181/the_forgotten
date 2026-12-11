"""THE LAST CAMPFIRE - the outdoor level's ground and plants (pure NumPy, no OpenGL).

Forked from the Phase 0 benchmark (tools/bench/bench_scene.py, kept frozen as the measured
prototype) and extended with the campground: flattened pads for the landmarks, the road and
footpaths as gaps in the forest, and a surface lookup (gravel, needles, grass, mud, rock) that the
footsteps and the hunter's hearing use.

Everything is deterministic (fixed seeds). Units are metres, y is up. The playable square is
[-HALF, HALF]; the outer ring runs to OUTER and only gives a far horizon of hills.
"""
import math

import numpy as np

from . import layout as L

HALF = L.HALF                       # playable area: 600 x 600 m
CELL = 2.0                          # inner terrain grid spacing
OUTER = 1600.0                      # far ring radius (horizon hills)
OUTER_CELL = 32.0
WATER_Y = 0.0
LAKE_C = L.LAKE_C
LAKE_R = L.LAKE_R
CAMP = L.CAMP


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


def _raw_height(x, z):
    hills = fbm(x / 170.0, z / 170.0, 5, 1) * 30.0 - 9.0
    ridge = (1.0 - np.abs(2.0 * fbm(x / 400.0, z / 400.0, 3, 7) - 1.0)) * 14.0
    return 4.0 + hills + ridge * 0.6


def seg_dist(x, z, x0, z0, x1, z1):
    """Distance from points to a segment (vectorised)."""
    dx, dz = x1 - x0, z1 - z0
    t = np.clip(((x - x0) * dx + (z - z0) * dz) / max(dx * dx + dz * dz, 1e-9), 0.0, 1.0)
    return np.hypot(x - (x0 + t * dx), z - (z0 + t * dz))


def road_dist(x, z):
    """Distance to the gravel road's centre line (approximate: vertical offset, fine for this gentle curve)."""
    return np.abs(np.asarray(z, np.float64) - L.road_z(np.asarray(x, np.float64)))


def path_dist(x, z):
    """Distance to the nearest footpath segment, minus its half width (<= 0 on the path)."""
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    out = np.full(np.broadcast(x, z).shape, 1e9)
    for x0, z0, x1, z1, hw in L.PATHS:
        out = np.minimum(out, seg_dist(x, z, x0, z0, x1, z1) - hw)
    return out


def height(x, z):
    """Terrain height at (x, z) - vectorised."""
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    r = np.sqrt(x * x + z * z)
    rim = smoothstep(280.0, 700.0, r) * (45.0 + 70.0 * fbm(x / 260.0, z / 260.0, 4, 3))
    h = _raw_height(x, z) + rim
    h = h + (fbm(x / 15.0, z / 15.0, 2, 51) - 0.5) * 0.9                   # hummocks: forest ground is never flat
    h = np.maximum(h, 1.2 + 0.6 * value_noise(x / 9.0, z / 9.0, 5))      # dry land never dips under water
    lake, d = lake_mask(x, z)
    bed = -1.5 - 7.0 * smoothstep(0.95, 0.2, d)
    h = h * (1.0 - lake) + bed * lake
    # Wren Island: a low dome that rises out of the lake
    di = np.hypot(x - L.ISLAND[0], (z - L.ISLAND[1]) * 1.15) / L.ISLAND_R
    isle = 2.3 * (1.0 - di * di) + 0.5 * (value_noise(x / 4.0, z / 4.0, 77) - 0.5)
    h = np.where(di < 2.2, np.maximum(h, np.maximum(isle, -9.0)), h)
    # the creek under the low bridge: a channel across the road
    ck = np.abs(x - (L.BRIDGE_X + 3.0 * np.sin(z / 25.0)))
    h = h - 2.1 * (1.0 - smoothstep(1.6, 5.0, ck)) * (1.0 - smoothstep(30.0, 60.0, np.abs(z - L.road_z(x))))
    # the road and the footpaths are graded: a gentle cut that follows the hills, slightly sunken
    rd = road_dist(x, z)
    on_road = (1.0 - smoothstep(L.ROAD_HALF, L.ROAD_HALF + 3.0, rd)) * (np.abs(x) < HALF)
    h = h - on_road * 0.12
    for x0, z0, y0, x1, z1, y1, hw in L.RAMPS:
        if y1 is None:
            y1 = float(_raw_height(np.array([x1]), np.array([z1]))[0])
        dx, dz = x1 - x0, z1 - z0
        t = np.clip(((x - x0) * dx + (z - z0) * dz) / (dx * dx + dz * dz), 0.0, 1.0)
        flat = smoothstep(hw + 4.0, hw, np.hypot(x - (x0 + t * dx), z - (z0 + t * dz)))
        h = h * (1.0 - flat) + (y0 + (y1 - y0) * t) * flat
    for px, pz, r0, r1 in L.PADS:                    # levelled ground for every landmark
        flat = smoothstep(r1, r0, np.hypot(x - px, z - pz))
        h = h * (1.0 - flat) + pad_height(px, pz) * flat
    return h


_PAD_H = {}


def pad_height(px, pz):
    """The level a pad is graded to: the natural ground at its centre (never below 2 m)."""
    key = (round(px, 2), round(pz, 2))
    if (px, pz) in L.PAD_Y:
        return L.PAD_Y[(px, pz)]
    if key not in _PAD_H:
        _PAD_H[key] = float(max(2.0, _raw_height(np.array([px]), np.array([pz]))[0]))
    return _PAD_H[key]


def camp_height():
    return pad_height(CAMP[0], CAMP[1])


# ------------------------------------------------------------------------------------------ surfaces
# The ground layers, in the terrain shader's order (texture array layers, splat channels).
SURFACES = ("grass", "needles", "mud", "rock", "gravel", "dirt")
# how loud each surface is underfoot (1 = normal walking on grass); the hunter hears by this
SURFACE_NOISE = {"grass": 0.7, "needles": 1.15, "leaves": 1.5, "mud": 0.55, "rock": 1.0, "gravel": 1.35, "wood": 1.1,
                 "dirt": 0.85, "water": 1.3, "metal": 1.4}
SPLAT_CELL = 1.0                     # splat map resolution (m per texel)
# the road's two wheel ruts and the grass strip between them (terrain shader: same numbers)
ROAD_STRIP = (0.15, 0.42)            # grass strip fades out between these distances from the centre line
ROAD_STRIP_NOISE = (0.09, 0.32, 0.6)  # patchiness: noise texture scale (per m), smoothstep edges
ROAD_RUT = (1.05, 0.18, 0.42)        # rut centre distance, core half width, outer half width
_NOISE = None


def noise_sample(u, v):
    """The renderer's noise texture (glkit.tile_noise(256), 8-bit, repeat, bilinear) sampled on the CPU at
    texture coordinates (u, v) - exactly what the shader reads at full resolution."""
    global _NOISE
    if _NOISE is None:
        from .glkit import tile_noise
        _NOISE = (tile_noise(256) * 255).astype(np.uint8).astype(np.float64) / 255.0
    n = _NOISE.shape[0]
    tx, ty = np.asarray(u, np.float64) * n - 0.5, np.asarray(v, np.float64) * n - 0.5
    ix, iy = np.floor(tx).astype(np.int64), np.floor(ty).astype(np.int64)
    fx, fy = tx - ix, ty - iy
    x0, x1, y0, y1 = ix % n, (ix + 1) % n, iy % n, (iy + 1) % n
    g = _NOISE                                           # row = v (t), column = u (s)
    return (g[y0, x0] * (1 - fx) + g[y0, x1] * fx) * (1 - fy) + (g[y1, x0] * (1 - fx) + g[y1, x1] * fx) * fy


def road_detail(x, z):
    """(strip, rut) 0..1 across the road: the patchy grass crown in the middle and the two wheel ruts."""
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    sd = np.abs(z - L.road_z(x))
    s, e0, e1 = ROAD_STRIP_NOISE
    strip = (1.0 - smoothstep(ROAD_STRIP[0], ROAD_STRIP[1], sd)) * smoothstep(e0, e1, noise_sample(x * s, z * s))
    rut = 1.0 - smoothstep(ROAD_RUT[1], ROAD_RUT[2], np.abs(sd - ROAD_RUT[0]))
    return strip, rut


def _blur(img, sigma, pad=16):
    """Gaussian blur (sigma in cells) by FFT, padded so the far edge does not leak in."""
    a = np.pad(img, pad, mode="edge")
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.rfftfreq(a.shape[1])[None, :]
    g = np.exp(-2.0 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
    out = np.fft.irfft2(np.fft.rfft2(a) * g, s=a.shape)
    return out[pad:-pad, pad:-pad]


def _up2(a):
    """Bilinear 2x upsample of an (n, n) grid to (2n - 1, 2n - 1) (the 2 m height grid -> the 1 m splat)."""
    n = a.shape[0]
    r = np.empty((2 * n - 1, n))
    r[0::2], r[1::2] = a, (a[:-1] + a[1:]) * 0.5
    out = np.empty((2 * n - 1, 2 * n - 1))
    out[:, 0::2], out[:, 1::2] = r, (r[:, :-1] + r[:, 1:]) * 0.5
    return out


def _splat_points(n, half, cell, x, z, weight):
    """Add point weights into an (n, n) grid [row = z, col = x]."""
    grid = np.zeros((n, n))
    ix = np.clip(np.rint((x + half) / cell).astype(np.int64), 0, n - 1)
    iz = np.clip(np.rint((z + half) / cell).astype(np.int64), 0, n - 1)
    np.add.at(grid, (iz, ix), weight)
    return grid


class Splat:
    """Ground layer weights baked once at load from rules - needles under the trees, grass in the
    clearings, gravel on the road and the lot, trampled dirt on the paths and round the fires, mud at the
    shore and in wet hollows, rock on steep ground - plus a canopy-shade map and a trunk-contact AO map.
    The terrain shader samples the same arrays (as two RGBA textures), so what you hear underfoot
    (`weights_at`, `surface_at`) is what you see."""

    def __init__(self, hf, trees, half=HALF, cell=SPLAT_CELL):
        self.half, self.cell = half, cell
        self.n = n = int(round(2 * half / cell)) + 1
        xs = np.linspace(-half, half, n)
        gx, gz = np.meshgrid(xs, xs)
        y = hf.sample(gx, gz)
        dy_dx = np.gradient(y, cell, axis=1)
        dy_dz = np.gradient(y, cell, axis=0)
        slope = 1.0 - 1.0 / np.sqrt(1.0 + dy_dx * dy_dx + dy_dz * dy_dz)
        # canopy: every crown's area spread over its footprint (1 - exp: overlapping crowns saturate)
        big = trees[trees[:, 3] >= 3.0] if len(trees) else trees
        if len(big):
            radii = np.array([CROWNS[v]["r"] for v in range(TREE_VARIANTS)])
            crown_r = np.where(big[:, 7] < 0.5, radii[np.clip(big[:, 6].astype(np.int64), 0, TREE_VARIANTS - 1)], 0.06)
            area = math.pi * (crown_r * big[:, 3] * big[:, 5]) ** 2
            cov = _blur(_splat_points(n, half, cell, big[:, 0], big[:, 2], area), 3.2 / cell)
            trunk = _blur(_splat_points(n, half, cell, big[:, 0], big[:, 2], 1.0), 0.9 / cell)
        else:
            cov = trunk = np.zeros((n, n))
        self.canopy = 1.0 - np.exp(-np.maximum(cov, 0.0) * 0.9)
        self.trunk_ao = np.clip(trunk * 2.0 * math.pi * (0.9 / cell) ** 2 * 0.8, 0.0, 1.0)
        # smooth noise fields on the 2 m grid, upsampled (4x fewer points to evaluate)
        coarse = hf.n * 2 - 1 == n and abs(hf.cell - 2 * cell) < 1e-9
        if coarse:
            cx, cz = np.meshgrid(hf.xs, hf.xs)
            n1 = _up2(fbm(cx / 31.0, cz / 31.0, 3, 61))
            n2 = _up2(fbm(cx / 6.5, cz / 6.5, 2, 62))
            hollow_n = _up2(fbm(cx / 23.0, cz / 23.0, 3, 63))
        else:
            n1 = fbm(gx / 31.0, gz / 31.0, 3, 61)
            n2 = fbm(gx / 6.5, gz / 6.5, 2, 62)
            hollow_n = fbm(gx / 23.0, gz / 23.0, 3, 63)
        rd = road_dist(gx, gz)
        inside = (np.abs(gx) < half) & (np.abs(gz) < half)
        gravel = (1.0 - smoothstep(L.ROAD_HALF - 1.0, L.ROAD_HALF + 0.6 + (n2 - 0.5) * 1.4, rd)) * inside
        dirt = np.zeros_like(gx)

        def window(xa, xb, za, zb):
            """Grid slices covering a box (each path / camp only touches the cells near it)."""
            c0 = int(np.clip(math.floor((xa + half) / cell), 0, n))
            c1 = int(np.clip(math.ceil((xb + half) / cell) + 1, 0, n))
            r0 = int(np.clip(math.floor((za + half) / cell), 0, n))
            r1 = int(np.clip(math.ceil((zb + half) / cell) + 1, 0, n))
            return slice(r0, r1), slice(c0, c1)
        for x0, z0, x1, z1, hw in L.PATHS:
            m = hw + 1.6                                         # beyond this the edge noise cannot reach
            S = window(min(x0, x1) - m, max(x0, x1) + m, min(z0, z1) - m, max(z0, z1) + m)
            d = seg_dist(gx[S], gz[S], x0, z0, x1, z1) - hw + (n2[S] - 0.5) * 0.8
            if hw >= 3.0:                                        # the parking area is gravel
                gravel[S] = np.maximum(gravel[S], 1.0 - smoothstep(-0.6, 0.8, d))
            else:
                dirt[S] = np.maximum(dirt[S], 1.0 - smoothstep(-0.3, 0.7, d))
        for cx, cz, r in ((L.CAMP[0], L.CAMP[1], 7.5), (L.SITE3[0], L.SITE3[1], 4.5),
                          (L.SITE4[0], L.SITE4[1], 4.5), (L.SNARE[0], L.SNARE[1], 3.0),
                          (L.BOATHOUSE[0], L.BOATHOUSE[1], 4.0), (L.TOWER[0], L.TOWER[1], 3.5),
                          (L.CABIN[0], L.CABIN[1] + 4.5, 3.0), (L.REGISTER[0], L.REGISTER[1], 1.8),
                          (L.OUTHOUSE[0], L.OUTHOUSE[1], 1.8), (L.WOODPILE[0], L.WOODPILE[1], 2.0)):
            m = r + 3.2                                          # 1.0 + the noise's reach (1.5 + 0.6)
            S = window(cx - m, cx + m, cz - m, cz + m)
            d = np.hypot(gx[S] - cx, gz[S] - cz) - r + (n1[S] - 0.5) * 3.0 + (n2[S] - 0.5) * 1.2
            dirt[S] = np.maximum(dirt[S], 1.0 - smoothstep(-1.5, 1.0, d))      # trampled campsites
        shore = 1.0 - smoothstep(0.3, 1.8, y - WATER_Y + (n2 - 0.5) * 0.7)
        hollow = smoothstep(0.70, 0.78, hollow_n) * (1.0 - self.canopy * 0.6)
        rock = smoothstep(0.13, 0.22, slope + (n2 - 0.5) * 0.08)
        needles = smoothstep(0.14, 0.5, self.canopy + (n1 - 0.5) * 0.35)
        w = np.zeros((n, n, 6), np.float32)
        w[..., 4] = gravel
        w[..., 5] = dirt * (1.0 - gravel)
        rest = np.clip(1.0 - w[..., 4] - w[..., 5], 0.0, 1.0)
        w[..., 3] = rock * rest
        rest = rest - w[..., 3]
        w[..., 2] = np.maximum(shore, hollow) * rest
        rest = rest - w[..., 2]
        w[..., 1] = needles * rest
        w[..., 0] = rest - w[..., 1]
        self.w = np.clip(w, 0.0, 1.0)

    def _bilinear(self, grid, x, z):
        fx = np.clip((x + self.half) / self.cell, 0, self.n - 1.001)
        fz = np.clip((z + self.half) / self.cell, 0, self.n - 1.001)
        ix, iz = np.floor(fx).astype(np.int64), np.floor(fz).astype(np.int64)
        tx, tz = fx - ix, fz - iz
        if grid.ndim == 3:
            tx, tz = tx[:, None], tz[:, None]
        a, b = grid[iz, ix], grid[iz, ix + 1]
        c, d = grid[iz + 1, ix], grid[iz + 1, ix + 1]
        return (a * (1 - tx) + b * tx) * (1 - tz) + (c * (1 - tx) + d * tx) * tz

    def weights_at(self, x, z):
        """(N, 6) layer weights at points, road ruts and grass strip included (order: SURFACES).
        Uses the 8-bit values the shader gets, so both round the same way."""
        x, z = np.atleast_1d(np.asarray(x, np.float64)), np.atleast_1d(np.asarray(z, np.float64))
        w = self._bilinear(self.quantised(), x, z)
        strip, rut = road_detail(x, z)
        g = w[:, 4].copy()
        w[:, 0] += g * strip * 0.85
        w[:, 2] += g * rut * 0.35
        w[:, 4] = g * (1.0 - strip * 0.85 - rut * 0.35)
        return w

    def canopy_at(self, x, z):
        x, z = np.atleast_1d(np.asarray(x, np.float64)), np.atleast_1d(np.asarray(z, np.float64))
        return self._bilinear(self.canopy, x, z)

    def quantised(self):
        if getattr(self, "_q", None) is None:
            self._q = (np.rint(self.w * 255.0) / 255.0).astype(np.float32)
        return self._q

    def textures(self):
        """Two (n, n, 4) uint8 images for the shader: A = grass needles mud rock, B = gravel dirt canopy trunk-AO."""
        q = np.clip(np.rint(self.w * 255.0), 0, 255).astype(np.uint8)
        a = q[..., 0:4]
        b = np.concatenate([q[..., 4:6], (np.clip(self.canopy, 0, 1) * 255).astype(np.uint8)[..., None],
                            (np.clip(self.trunk_ao, 0, 1) * 255).astype(np.uint8)[..., None]], -1)
        return np.ascontiguousarray(a), np.ascontiguousarray(b)


def surface_at(hf, x, z, splat):
    """The surface name under one point: the strongest ground layer ('water' in the lake)."""
    if float(hf.sample(np.array([x]), np.array([z]))[0]) < WATER_Y - 0.05:
        return "water"
    return SURFACES[int(np.argmax(splat.weights_at(x, z)[0]))]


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
        if getattr(self, "_normals", None) is None:
            h = self.h.astype(np.float64)
            dx = np.gradient(h, self.cell, axis=1)
            dz = np.gradient(h, self.cell, axis=0)
            n = np.stack([-dx, np.ones_like(h), -dz], axis=-1)
            self._normals = (n / np.linalg.norm(n, axis=-1, keepdims=True)).astype(np.float32)
        return self._normals

    def normal_at(self, x, z):
        """(N, 3) ground normals at points (nearest grid vertex)."""
        n = self.normals()
        x, z = np.atleast_1d(np.asarray(x, np.float64)), np.atleast_1d(np.asarray(z, np.float64))
        ix = np.clip(np.rint((x + self.half) / self.cell).astype(np.int64), 0, self.n - 1)
        iz = np.clip(np.rint((z + self.half) / self.cell).astype(np.int64), 0, self.n - 1)
        return n[iz, ix]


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
def clear_of_landmarks(x, z, shrink=1.0):
    """True where nothing grows into a landmark's clearing (shrink < 1 lets ferns creep closer)."""
    ok = np.ones(np.broadcast(x, z).shape, bool)
    for cx, cz, r in L.CLEARINGS:
        ok &= np.hypot(x - cx, z - cz) > r * shrink
    return ok


# Live conifer shapes (unit height; scaled per instance). r = widest crown radius as a fraction of the
# height, base = where the crown starts, whorls/per = branch whorls and branches per whorl for (lod0, lod1),
# droop = how far a branch sags, tip = how much its tip lifts again, tex = needle spray texture
# (0 spruce, 1 fir, 2 pine tufts), core = radius of the dark inner crown (stops see-through).
CROWNS = {
    0: dict(name="young spruce", base=0.05, r=0.27, whorls=(13, 7), per=(6, 5), droop=0.30, tip=0.30, tex=0,
            shape="cone", trunk=0.020, core=0.5),
    1: dict(name="spruce", base=0.16, r=0.19, whorls=(19, 10), per=(6, 5), droop=0.50, tip=0.36, tex=0,
            shape="cone", trunk=0.017, core=0.5),
    2: dict(name="fir", base=0.12, r=0.21, whorls=(15, 9), per=(7, 5), droop=0.14, tip=0.18, tex=1,
            shape="cone", trunk=0.017, core=0.45),
    3: dict(name="old pine", base=0.52, r=0.17, whorls=(11, 7), per=(6, 4), droop=0.06, tip=0.42, tex=2,
            shape="round", trunk=0.019, core=0.4),
}
TREE_VARIANTS = len(CROWNS)
SAPLING_H = 3.0                     # trees below this are undergrowth: no trunk collider, no sight blocker


def forest_density(x, z):
    """0 = open meadow, 1 = closed spruce forest. Large stands, glades inside them, thinner edges along
    the road, the clearings and the lake shore (a forest edge, not a wall)."""
    x, z = np.asarray(x, np.float64), np.asarray(z, np.float64)
    big = fbm(x / 125.0, z / 125.0, 4, 21)
    glade = fbm(x / 36.0, z / 36.0, 3, 23)
    d = smoothstep(0.34, 0.54, big) * (0.45 + 0.55 * smoothstep(0.28, 0.5, glade))
    d = d * (0.35 + 0.65 * smoothstep(5.5, 18.0, road_dist(x, z)))
    for cx, cz, r in L.CLEARINGS:
        d = d * (0.35 + 0.65 * smoothstep(r, r + 12.0, np.hypot(x - cx, z - cz)))
    _, ld = lake_mask(x, z)
    return d * (0.3 + 0.7 * smoothstep(1.1, 1.45, ld))


def scatter_trees(hf, count, seed=11, spacing=2.6, avoid=()):
    """Tree instances (N <= count, 8): x, y, z, height, yaw, width, variant + colour (integer part = the
    CROWNS variant, fraction = hue), kind (0 live, 1 dead). An age mix: saplings, young, mature spruce
    and fir, old pines, standing dead. avoid = (x, z, radius) spots nothing may grow on."""
    rng = np.random.default_rng(seed)
    g = np.arange(-HALF + spacing / 2, HALF, spacing)
    gx, gz = np.meshgrid(g, g)
    x = (gx + rng.uniform(-0.45, 0.45, gx.shape) * spacing).ravel()
    z = (gz + rng.uniform(-0.45, 0.45, gz.shape) * spacing).ravel()
    lake, _ = lake_mask(x, z)
    ok = (lake < 0.02) & (road_dist(x, z) > 5.5) & (path_dist(x, z) > 1.8) & clear_of_landmarks(x, z) \
        & (np.abs(x) < HALF - 2) & (np.abs(z) < HALF - 2)
    for ax, az, r in avoid:
        ok &= np.hypot(x - ax, z - az) > r
    dens = forest_density(x, z)
    p = (0.015 + 0.42 * dens) * ok
    keep = rng.uniform(0, 1, len(x)) < p
    x, z, dens = x[keep], z[keep], dens[keep]
    if len(x) > count:
        sel = np.sort(rng.choice(len(x), count, replace=False))
        x, z, dens = x[sel], z[sel], dens[sel]
    n = len(x)
    age = rng.uniform(0, 1, n)
    h = np.empty(n)
    var = np.ones(n, np.int64)
    dead = np.zeros(n, bool)
    sap, young = age < 0.10, (age >= 0.10) & (age < 0.33)
    mature, old, dd = (age >= 0.33) & (age < 0.86), (age >= 0.86) & (age < 0.94), age >= 0.94
    h[sap] = rng.uniform(1.0, 2.9, sap.sum())
    h[young] = rng.uniform(4.0, 10.0, young.sum())
    h[mature] = rng.uniform(13.0, 24.0, mature.sum())
    h[old] = rng.uniform(19.0, 28.0, old.sum())
    h[dd] = rng.uniform(8.0, 19.0, dd.sum())
    var[sap | young] = 0
    var[mature] = np.where(rng.uniform(0, 1, mature.sum()) < 0.6, 1, 2)
    var[old] = 3
    lone = mature & (dens < 0.25) & (rng.uniform(0, 1, n) < 0.35)       # pines like the open ground
    var[lone] = 3
    dead[dd] = True
    out = np.zeros((n, 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2], out[:, 3] = x, hf.sample(x, z) - 0.15, z, h
    out[:, 4] = rng.uniform(0, 2 * math.pi, n)
    out[:, 5] = rng.uniform(0.82, 1.18, n)
    out[:, 6] = var + rng.uniform(0.0, 0.999, n)
    out[:, 7] = dead
    return out


def island_trees(hf):
    """The handful of pines on Wren Island (placed by hand: the scatter keeps out of the lake)."""
    ix, iz = L.ISLAND
    spots = [(-3.0, -5.0, 14.0), (4.5, -4.5, 16.0), (7.0, 1.0, 12.0), (-5.5, 3.5, 11.0), (0.5, 7.0, 13.0), (6.0, 5.5, 9.0),
             (3.0, 2.5, 18.0)]                                  # the last one is the carved tree
    out = np.zeros((len(spots), 8), np.float32)
    for i, (dx, dz, h) in enumerate(spots):
        y = float(hf.sample(np.array([ix + dx]), np.array([iz + dz]))[0])
        out[i] = (ix + dx, y - 0.15, iz + dz, h, i * 1.3, 1.1, 3.3 if i % 2 == 0 else 2.4, 0.0)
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
        o[:, 6] = rng.choice([1, 1, 2, 3], len(x)) + rng.uniform(0, 0.999, len(x))
        out.append(o)
    return np.concatenate(out)[:count]


def spots_to_avoid(level):
    """(x, z, radius) of every interaction spot and kindling stick: nothing grows on them."""
    out = [(x, z, 1.6) for x, _, z in level.spots.values()]
    out += [(x, z, 1.6) for x, z in L.STICKS + L.WET_STICKS]
    for cx, cz, hx, hz, *_ in level.platforms:            # nothing grows through a floor
        out.append((cx, cz, max(hx, hz) if max(hx, hz) < 6.0 else min(hx, hz) + 0.5))
    return out


# ground cover card layers in the card texture array (see glkit.card_images)
FERN, FERN_DARK, BUSH, BRACKEN, REED, TUFT, TUFT_DRY, DEBRIS = range(8)


def scatter_cover(hf, splat, count, seed=13, avoid=()):
    """Upright ground cards (N, 8): x, y, z, size, yaw, layer, tint, rank. Grass tufts where the splat
    says grass (a few on the road's middle strip), ferns in the half shade under the trees, dry bracken
    and low bushes at the edges; nothing on gravel, trampled dirt or an interaction spot. rank (0..1,
    random) lets a quality tier keep a fraction of them."""
    rng = np.random.default_rng(seed)
    m = count * 3
    x = rng.uniform(-HALF + 1, HALF - 1, m)
    z = rng.uniform(-HALF + 1, HALF - 1, m)
    roll = rng.uniform(0, 1, m)
    w = splat.weights_at(x, z)
    can = splat.canopy_at(x, z)
    shade = smoothstep(0.15, 0.45, can) * (1.0 - smoothstep(0.75, 0.98, can))
    p_tuft = w[:, 0] * 0.95
    p_fern = w[:, 1] * (0.04 + 0.3 * shade)
    p_brack = w[:, 0] * 0.07 + w[:, 1] * 0.03
    p_bush = w[:, 1] * 0.02 + w[:, 0] * 0.015
    tot = p_tuft + p_fern + p_brack + p_bush
    cand = np.nonzero((roll < tot) & (w[:, 5] < 0.3))[0]       # the cheap tests first, then the costly ones
    cx, cz = x[cand], z[cand]
    lake, _ = lake_mask(cx, cz)
    strip, _ = road_detail(cx, cz)
    ok = (lake < 0.01) & (path_dist(cx, cz) > 0.4) & ((w[cand, 4] < 0.25) | (strip > 0.6))
    for ax, az, r in avoid:
        ok &= np.hypot(cx - ax, cz - az) > r
    idx = cand[ok][:count]
    x, z, can = x[idx], z[idx], can[idx]
    cum = np.stack([p_tuft, p_fern, p_brack, p_bush], 1)[idx]
    cum = np.cumsum(cum / np.maximum(cum.sum(1, keepdims=True), 1e-9), 1)
    kind = (rng.uniform(0, 1, len(idx))[:, None] > cum).sum(1)
    out = np.zeros((len(idx), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2] = x, hf.sample(x, z) - 0.04, z
    layer = np.empty(len(idx))
    size = np.empty(len(idx))
    t = kind == 0
    layer[t] = np.where(rng.uniform(0, 1, t.sum()) < 0.55, TUFT, TUFT_DRY)
    size[t] = rng.uniform(0.3, 0.72, t.sum())
    on_road = t & (road_dist(x, z) < 1.0)
    size[on_road] *= 0.6
    f = kind == 1
    layer[f] = np.where(can[f] > 0.55, FERN_DARK, FERN)
    size[f] = rng.uniform(0.55, 1.25, f.sum())
    b = kind == 2
    layer[b] = BRACKEN
    size[b] = rng.uniform(0.5, 1.0, b.sum())
    s = kind == 3
    layer[s] = BUSH
    size[s] = rng.uniform(0.7, 1.4, s.sum())
    out[:, 3] = size
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(idx))
    out[:, 5] = layer
    out[:, 6] = rng.uniform(0, 1, len(idx))
    out[:, 7] = rng.uniform(0, 1, len(idx))
    return out


def scatter_debris(hf, splat, count, seed=15, avoid=()):
    """Flat ground cards (N, 8) under the trees: twigs, cones, needle clumps. Same row layout as cover."""
    rng = np.random.default_rng(seed)
    m = count * 3
    x = rng.uniform(-HALF + 1, HALF - 1, m)
    z = rng.uniform(-HALF + 1, HALF - 1, m)
    w = splat.weights_at(x, z)
    p = w[:, 1] * 0.9 + w[:, 5] * 0.25 + w[:, 0] * 0.08
    ok = (w[:, 4] < 0.2) & (rng.uniform(0, 1, m) < p)
    for ax, az, r in avoid:
        ok &= np.hypot(x - ax, z - az) > r * 0.6
    idx = np.nonzero(ok)[0][:count]
    x, z = x[idx], z[idx]
    out = np.zeros((len(idx), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2] = x, hf.sample(x, z) + 0.025, z
    out[:, 3] = rng.uniform(0.7, 1.5, len(idx))
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(idx))
    out[:, 5] = DEBRIS
    out[:, 6] = rng.uniform(0, 1, len(idx))
    out[:, 7] = rng.uniform(0, 1, len(idx))
    return out


def scatter_branches(hf, splat, count, seed=16, avoid=()):
    """Fallen branches (thin logs, no collision): (N, 8) like `logs` - x, y, z, radius, yaw,
    length/radius stretch, 0, 0."""
    rng = np.random.default_rng(seed)
    m = count * 4
    x = rng.uniform(-HALF + 2, HALF - 2, m)
    z = rng.uniform(-HALF + 2, HALF - 2, m)
    w = splat.weights_at(x, z)
    ok = (w[:, 1] > 0.5) & (rng.uniform(0, 1, m) < 0.7)
    for ax, az, r in avoid:
        ok &= np.hypot(x - ax, z - az) > r + 1.0
    idx = np.nonzero(ok)[0][:count]
    x, z = x[idx], z[idx]
    r = rng.uniform(0.025, 0.07, len(idx))
    out = np.zeros((len(idx), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2] = x, hf.sample(x, z) - r * 0.6, z
    out[:, 3] = r * 2.0
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(idx))
    out[:, 5] = rng.uniform(1.0, 3.2, len(idx)) / out[:, 3]
    return out


def scatter_pebbles(hf, splat, count, seed=17):
    """Small stones (no collision) on the road verges, the paths and the shore: rock instances."""
    rng = np.random.default_rng(seed)
    m = count * 30                       # the verges are a thin strip: many candidates for a few stones
    x = rng.uniform(-HALF + 1, HALF - 1, m)
    z = rng.uniform(-HALF + 1, HALF - 1, m)
    w = splat.weights_at(x, z)
    rd = road_dist(x, z)
    verge = (rd > L.ROAD_HALF - 0.6) & (rd < L.ROAD_HALF + 1.6)
    p = verge * 0.8 + w[:, 5] * 0.2 + w[:, 2] * 0.15 + w[:, 3] * 0.3
    idx = np.nonzero(rng.uniform(0, 1, m) < p)[0][:count]
    x, z = x[idx], z[idx]
    s = rng.uniform(0.07, 0.28, len(idx))
    out = np.zeros((len(idx), 8), np.float32)
    out[:, 0], out[:, 1], out[:, 2], out[:, 3] = x, hf.sample(x, z) - s * 0.25, z, s
    out[:, 4] = rng.uniform(0, 2 * math.pi, len(idx))
    out[:, 5] = rng.uniform(0.8, 1.4, len(idx))
    out[:, 6] = rng.uniform(0, 1, len(idx))
    out[:, 7] = rng.uniform(0.5, 0.9, len(idx))
    return out


class CellIndex:
    """Instances bucketed into square cells so a frame can fetch the ones near the eye without touching
    the rest (tens of thousands of grass tufts)."""

    def __init__(self, inst, cell=24.0, half=HALF):
        self.cell, self.half = cell, half
        self.nc = int(math.ceil(2 * half / cell)) + 1
        cx = np.clip(((inst[:, 0] + half) // cell).astype(np.int64), 0, self.nc - 1)
        cz = np.clip(((inst[:, 2] + half) // cell).astype(np.int64), 0, self.nc - 1)
        key = cz * self.nc + cx
        order = np.argsort(key, kind="stable")
        self.inst = np.ascontiguousarray(inst[order])
        key = key[order]
        cells = np.arange(self.nc * self.nc)
        self.start = np.searchsorted(key, cells, "left")
        self.end = np.searchsorted(key, cells, "right")

    def near(self, x, z, radius, frac=1.0):
        c, h = self.cell, self.half
        i0 = max(0, int((x - radius + h) // c))
        i1 = min(self.nc - 1, int((x + radius + h) // c))
        j0 = max(0, int((z - radius + h) // c))
        j1 = min(self.nc - 1, int((z + radius + h) // c))
        parts = []
        for j in range(j0, j1 + 1):
            a, b = self.start[j * self.nc + i0], self.end[j * self.nc + i1]
            if b > a:
                parts.append(self.inst[a:b])        # cells i0..i1 of one row are contiguous
        if not parts:
            return self.inst[:0]
        rows = np.concatenate(parts)
        d = np.hypot(rows[:, 0] - x, rows[:, 2] - z)
        return rows[(d < radius) & (rows[:, 7] < frac)]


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
    ok = (lake < 0.01) & (road_dist(x, z) > L.ROAD_HALF + 0.8) & (path_dist(x, z) > 0.6) \
        & clear_of_landmarks(x, z, shrink=0.55) & (np.abs(x) < HALF) & (np.abs(z) < HALF)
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


def crown_radius(c, t):
    """Crown radius (fraction of the height) at crown fraction t (0 = crown base, 1 = the top)."""
    t = np.clip(t, 0.0, 1.0)
    if c["shape"] == "round":                                   # an old pine: a high, ragged dome
        return c["r"] * np.sin(math.pi * (0.1 + 0.9 * t)) ** 0.55 * (1.0 - 0.45 * t ** 2)
    return c["r"] * (1.0 - t) ** 0.95 * (0.75 + 0.25 * smoothstep(0.0, 0.14, t))


def _foliage_normal(p, lift):
    """A crown-shaped normal (out from the trunk and up): cards light like one soft volume."""
    rad = np.array([p[0], 0.0, p[2]])
    ln = np.linalg.norm(rad)
    rad = rad / ln if ln > 1e-6 else np.zeros(3)
    v = rad * 0.8 + np.array([0.0, lift, 0.0])
    return v / np.linalg.norm(v)


def conifer_bark(variant, lod=0, core=None):
    """Trunk (with a root flare) and the dark inner crown of one conifer variant, unit height.
    Rows: pos3 nrm3 kind ao (kind 0 bark, 1 needles)."""
    c = CROWNS[variant]
    core = c["core"] if core is None else core
    segs = 8 if lod == 0 else 5
    tr = c["trunk"]
    parts = []
    tt, tn = _cylinder(segs, tr, tr * 0.18, 0.07, 0.97)
    parts.append(_tri_list(tt, tn, np.zeros(tt.shape[:2]), np.full(tt.shape[:2], 0.6)))
    # root flare: three short rings easing out into the ground (no visible step to the trunk)
    for y0, y1, r0, r1 in ((-0.05, 0.01, 1.75, 1.32), (0.01, 0.04, 1.32, 1.1), (0.04, 0.07, 1.1, 1.0)):
        ft, fn = _cylinder(segs, tr * r0, tr * r1, y0, y1)
        parts.append(_tri_list(ft, fn, np.zeros(ft.shape[:2]), np.full(ft.shape[:2], 0.5 + 0.1 * (y1 > 0.03))))
    rings = 7 if lod == 0 else 4
    cs = 7 if lod == 0 else 5
    base, top = c["base"] + 0.03, 0.97
    ys = np.linspace(base, top, rings)
    ring = [_ring(cs, float(crown_radius(c, (y - c["base"]) / (top - c["base"]))) * core, y, jag=0.25,
                  phase=k * 0.9) for k, y in enumerate(ys)]
    ring[-1] = np.tile([0.0, top + 0.01, 0.0], (cs, 1))
    tris, nrm, ao = [], [], []
    for k in range(rings - 1):
        a, b = ring[k], ring[k + 1]
        t0, t1 = k / (rings - 1), (k + 1) / (rings - 1)
        for i in range(cs):
            j = (i + 1) % cs
            for f, ts in (([a[i], b[i], a[j]], (t0, t1, t0)), ([a[j], b[i], b[j]], (t0, t1, t1))):
                tris.append(f)
                nrm.append([_foliage_normal(p, 0.7) for p in f])
                ao.append([0.28 + 0.32 * t for t in ts])
    tris, nrm, ao = np.array(tris), np.array(nrm), np.array(ao)
    parts.append(_tri_list(tris, nrm, np.ones(ao.shape), ao))
    return np.concatenate(parts)


def conifer_cards(variant, lod=0):
    """The branch whorls of one conifer variant: alpha-tested needle-spray cards. Rows: pos3,
    normal3 * ao (the normal's length is the ambient occlusion), u v (u along the branch)."""
    c = CROWNS[variant]
    rng = np.random.default_rng(200 + 13 * variant + lod)
    nw, per = c["whorls"][lod], c["per"][lod]
    seg = 2 if lod == 0 else 1
    base, top = c["base"], 0.97
    rows = []

    def strip(points, wdirs, widths, us, t_crown, ao_u=None):
        n = len(points)
        verts = []
        ao_u = us if ao_u is None else ao_u
        for k in range(n):
            p, wd, w, u = points[k], wdirs[k], widths[k], us[k]
            for side, v in ((-0.5, 0.0), (0.5, 1.0)):
                q = p + wd * w * side
                ao = (0.36 + 0.64 * ao_u[k]) * (0.55 + 0.45 * t_crown)
                nn = _foliage_normal(q, 0.55 + 0.35 * t_crown) * ao
                verts.append([*q, *nn, u, v])
        for k in range(n - 1):
            l0, r0, l1, r1 = verts[2 * k], verts[2 * k + 1], verts[2 * k + 2], verts[2 * k + 3]
            rows.extend([l0, l1, r0, r0, l1, r1])

    for i in range(nw):
        t = (i + rng.uniform(0.15, 0.85)) / nw
        y = base + t * (top - base)
        R = float(crown_radius(c, t))
        if R < 0.012:
            continue
        a0 = rng.uniform(0, 2 * math.pi)
        nb = per if t < 0.85 else max(3, per - 2)
        for b in range(nb):
            if c["shape"] == "round" and rng.uniform() < 0.22:          # gaps in an old pine's crown
                continue
            a = a0 + b * 2 * math.pi / nb + rng.uniform(-0.35, 0.35)
            Lb = R * rng.uniform(0.82, 1.12)
            radial = np.array([math.cos(a), 0.0, math.sin(a)])
            side = np.array([-math.sin(a), 0.0, math.cos(a)])
            up = np.array([0.0, 1.0, 0.0])
            droop = c["droop"] * (1.25 - 0.5 * t)

            def at(u):
                return radial * (Lb * (0.06 + 0.94 * u)) + up * (
                    y + Lb * (-droop * u * (1 - 0.5 * u) + c["tip"] * 0.5 * u * u))
            # near trees: each branch is a few overlapping sprays (more needle detail per metre);
            # far trees: one long spray per branch. Always two crossed cards, so no side goes thin.
            nsub = 3 if lod == 0 else 1
            for k in range(nsub):
                u0 = k / nsub
                u1 = min(1.0, (k + 1) / nsub + (0.15 if nsub > 1 else 0.0))
                us = np.linspace(u0, u1, seg + 1) if nsub == 1 else np.array([u0, u1])
                pts = [at(u) for u in us]
                width = Lb * (0.62 if lod == 0 else 0.8) * (1.0 - 0.25 * u0)
                for roll in (-0.55, 0.55):
                    roll += rng.uniform(-0.25, 0.25)
                    wd = side * math.cos(roll) + up * math.sin(roll)
                    uv = np.linspace(0.0, 1.0, len(us))
                    strip(pts, [wd] * len(pts), [width * (0.75 + 0.25 * u) for u in uv], uv, t,
                          ao_u=us)
    # the leader: a short upright tuft on the very top, two crossed cards
    for ang in (0.0, math.pi / 2):
        wd = np.array([math.cos(ang), 0.0, math.sin(ang)])
        pts = [np.array([0.0, y, 0.0]) for y in (top - 0.075, top + 0.02)]
        strip(pts, [wd, wd], [0.05, 0.03], [0.0, 1.0], 1.0)
    return np.array(rows, np.float32)


def flat_card_mesh():
    """A unit quad lying on the ground (debris): pos3 nrm3 u v, both sides wound up."""
    p = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
    return np.array([[x, 0.0, z, 0.0, 1.0, 0.0, x + 0.5, z + 0.5] for x, z in p], np.float32)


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
    # sawn ends (light end grain, kind 16), so the log is not an open tube
    caps, cap_n = [], []
    for r, y, sgn in ((0.5, -0.5, -1.0), (0.45, 0.5, 1.0)):
        ring = _ring(segs, r, y)
        c = np.array([0.0, y, 0.0])
        for i in range(segs):
            j = (i + 1) % segs
            caps.append([c, ring[j], ring[i]] if sgn > 0 else [c, ring[i], ring[j]])
            cap_n.append([[0.0, sgn, 0.0]] * 3)
    caps, cap_n = np.array(caps, np.float64), np.array(cap_n, np.float64)
    kinds = np.concatenate([np.zeros(tt.shape[:2]), np.full(caps.shape[:2], 16.0)])
    tt, tn = np.concatenate([tt, caps]), np.concatenate([tn, cap_n])
    R = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], np.float64)       # y-axis cylinder -> x axis
    tt = tt @ R.T + [0, 0.45, 0]
    tn = tn @ R.T
    return _tri_list(tt, tn, kinds, np.full(tt.shape[:2], 0.8))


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
    # the groundsheet, a hand's width above the ground (seen from inside the tent)
    g = 0.03
    ga, gb, gc, gd = (a[0], g, a[2]), (b[0], g, b[2]), (c[0], g, c[2]), (d[0], g, d[2])
    rows += tri(ga, gc, gb, (0.5, 0.5, 0.5)) + tri(gb, gc, gd, (0.5, 0.5, 0.5))
    return np.array(rows, np.float32)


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


def tree_spheres(inst):
    """Bounding spheres (centres, radii) of tree instances - compute once, pass to split_lods."""
    c = inst[:, 0:3].astype(np.float32).copy()
    c[:, 1] += inst[:, 3] * 0.5
    return c, (inst[:, 3] * 0.6).astype(np.float32)


def split_lods(inst, eye, planes, lod_dist, far, band=(0.0, 0.0), spheres=None):
    """Cull tree instances and split them by distance into (lod0, lod1, impostor) arrays, near ones
    first (fewer hidden pixels shaded). band = half widths of the cross-fade zones round the two LOD
    distances: a tree inside one is in both neighbouring lists (the shaders dither between them).
    spheres = tree_spheres(inst), precomputed (saves most of the cost on a per-frame call)."""
    c, r = spheres if spheres is not None else tree_spheres(inst)
    d = np.hypot(c[:, 0] - np.float32(eye[0]), c[:, 2] - np.float32(eye[2]))
    vis = d < far + r                                   # distance first: it removes most trees cheaply
    idx = np.nonzero(vis)[0]
    p = planes[:4].astype(np.float32)                   # left/right/bottom/top (the far test is above)
    ok = np.all(c[idx] @ p[:, :3].T + p[:, 3] > -r[idx, None], axis=1)
    vis[idx[~ok]] = False
    e0, e1 = lod_dist
    b0, b1 = band
    masks = (vis & (d < e0 + b0), vis & (d >= e0 - b0) & (d < e1 + b1), vis & (d >= e1 - b1))
    out = []
    for i, m in enumerate(masks):
        idx = np.nonzero(m)[0]
        if i < 2 and len(idx) > 1:
            idx = idx[np.argsort(d[idx])]
        out.append(inst[idx])
    return out
