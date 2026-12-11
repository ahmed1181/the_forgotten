"""THE LAST CAMPFIRE - the hand-built landmarks of Lake Wren campground (pure NumPy, no OpenGL).

Builds, from layout.py:
  * static "kit" meshes for the prop shader (rows: pos3 nrm3 kind ao): the host cabin with its porch,
    lit windows, gable roof and woodpile lean-to, the gate and the campground sign, the trail register
    stand, the outhouse, site 3 and our site 4 (fire ring, seat logs, the friends' tents, firewood);
  * placements of Poly Haven models (textured, see props.py): lanterns, the picnic tables, the stump
    and axe, a trash can, gear;
  * colliders (circles and turned boxes) and walkable platforms (the porch);
  * the interactable spots the story uses.

Prop "kind" numbers (glsl.PROP_FRAG reads them):
  0 bark   2 rock   3 orange tent   4 green tent   5 weathered planks   6 blue tent (yours)
  7 cabin siding   8 roof shingles   9 lit window (emissive)   10 dark metal   11 painted sign
  12 paper   13 dark doorway   14 lantern glass (emissive)   15 dark wood   16 dry kindling
  29 flowing water   30 concrete   31 rusty corrugated iron   32 rope   33 book cloth
"""
import math

import numpy as np

from . import layout as L
from . import tents as TN
from . import terrain as T

GLOW_KINDS = (9, 14)
TENT_KINDS = (3, 4, 6)


# ------------------------------------------------------------------------------------ mesh helpers
def _rot(yaw=0.0, pitch=0.0, roll=0.0):
    """Rotation matrix: roll about z, then pitch about x, then yaw about y (yaw turns +z toward +x)."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return Ry @ Rx @ Rz


def obox(center, size, kind, yaw=0.0, pitch=0.0, roll=0.0, ao=1.0):
    """A turned box as prop rows (36, 8)."""
    rows = T.box_tris((0.0, 0.0, 0.0), size, kind, ao)
    R = _rot(yaw, pitch, roll)
    rows[:, 0:3] = rows[:, 0:3] @ R.T + np.asarray(center, np.float64)
    rows[:, 3:6] = rows[:, 3:6] @ R.T
    return rows.astype(np.float32)


def tri(p, q, r, kind, ao=1.0):
    """One triangle (both sides are drawn by the prop pass: culling is off for kit meshes)."""
    n = np.cross(np.subtract(q, p), np.subtract(r, p))
    n = n / max(np.linalg.norm(n), 1e-9)
    return np.array([[*p, *n, kind, ao], [*q, *n, kind, ao], [*r, *n, kind, ao]], np.float32)


def place(rows, x, y, z, yaw=0.0):
    out = rows.copy()
    R = _rot(yaw)
    out[:, 0:3] = rows[:, 0:3] @ R.T + (x, y, z)
    out[:, 3:6] = rows[:, 3:6] @ R.T
    return out


def _have_model(asset):
    """True if a Poly Haven prop is installed (and models are not switched off)."""
    import os
    if os.environ.get("FORGOTTEN_NO_MODELS") == "1":
        return False
    from .. import props
    return os.path.exists(os.path.join(props.PROP_DIR, asset, asset + ".gltf"))


def _mesh_circles(asset, x, z, yaw, scale, min_h=0.3, cell=0.7):
    """Colliders for a scanned cluster (rocks): one circle per 0.7 m cell its mesh fills above min_h."""
    from .. import props
    parts = props.load(asset) or []
    if not parts:
        return []
    P = np.concatenate([np.asarray(t, np.float64)[:, :3] for _, _, t in parts]) * scale
    P = P[P[:, 1] > min_h]
    c, s = math.cos(yaw), math.sin(yaw)
    wx = x + c * P[:, 0] + s * P[:, 2]
    wz = z - s * P[:, 0] + c * P[:, 2]
    cells = {(int(math.floor(a / cell)), int(math.floor(b / cell))) for a, b in zip(wx, wz)}
    # no cracks or pockets: close gaps too narrow to stand in, then fill whatever is walled in (a player
    # who squeezed between these rocks was shaken about and could not get out)
    i0, j0 = min(i for i, _ in cells) - 3, min(j for _, j in cells) - 3
    g = np.zeros((max(i for i, _ in cells) - i0 + 4, max(j for _, j in cells) - j0 + 4), bool)
    for i, j in cells:
        g[i - i0, j - j0] = True

    def grow(m):
        out = m.copy()
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                out |= np.roll(np.roll(m, di, 0), dj, 1)
        return out
    g = ~grow(~grow(g))
    outside, last = np.zeros_like(g), -1
    outside[0, :] = outside[:, 0] = True
    while outside.sum() != last:
        last = outside.sum()
        outside = (outside | np.roll(outside, 1, 0) | np.roll(outside, -1, 0) | np.roll(outside, 1, 1) | np.roll(outside, -1, 1)) & ~g
    cells = {(int(i) + i0, int(j) + j0) for i, j in np.argwhere(~outside)}
    return [((i + 0.5) * cell, (j + 0.5) * cell, cell * 0.6) for i, j in sorted(cells)]


def stone_ring(x, y, z, radius=0.82, count=11, seed=8):
    rock = T.rock_mesh(1, seed=seed)
    parts = []
    for i in range(count):
        a = i / count * 2 * math.pi
        s = 0.28 + 0.06 * math.sin(i * 3.1)
        p = rock[:, :3] * s
        p[:, 0] += x + math.cos(a) * radius
        p[:, 2] += z + math.sin(a) * radius
        p[:, 1] += y - 0.06
        parts.append(np.concatenate([p, rock[:, 3:]], 1))
    return np.concatenate(parts).astype(np.float32)


def log_rows(x, y, z, yaw, length, radius, kind=0.0, segs=10):
    logm = T.log_mesh(segs)
    p = logm[:, :3] * [length, radius * 2, radius * 2]
    n = logm[:, 3:6] / np.array([length, radius * 2, radius * 2])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    R = _rot(yaw)
    out = np.concatenate([p @ R.T + (x, y, z), n @ R.T, logm[:, 6:]], 1).astype(np.float32)
    out[:, 6] = np.where(logm[:, 6] > 0.5, 16.0, kind)      # keep the sawn ends' end grain
    return out


# ------------------------------------------------------------------------------------ the level
class Level:
    """Everything hand-placed. `hf` is the terrain.Heightfield."""

    def __init__(self, hf, trees=None):
        self.hf = hf
        self.circles = []          # (x, z, r) solid
        self.boxes = []            # (cx, cz, half_x, half_z, yaw) solid, turned
        self.platforms = []        # (cx, cz, half_x, half_z, yaw, top_y) walkable tops (porch, steps)
        self.models = []           # (asset, x, y, z, yaw, scale[, pitch]) Poly Haven models
        self.glow_boxes = {}       # interaction id -> (x, y, z, half x, half y, half z, yaw, models): what glows
        self.sight_boxes = []      # like boxes, but they only block a line of sight (hollow buildings)
        self.lights = {}           # name -> (x, y, z)
        self.spots = {}            # interaction spots: name -> (x, y, z)
        self.tents = []            # (x, y, z, yaw, kind) the friends' tents (yours is pitched in the story)
        parts = []
        parts.append(self._cabin())
        parts.append(self._woodpile())
        parts.append(self._gate_and_sign())
        parts.append(self._register())
        parts.append(self._outhouse())
        parts.append(self._site3())
        parts.append(self._site4())
        parts.append(self._lot())
        parts.append(self._dressing())
        parts.append(self._ash_ring())
        parts.append(self._shore())
        from . import places
        parts.append(places.build(self))
        # a prop whose model is not installed is simply not there
        self.models = [m for m in self.models if m[0].startswith("kit:") or _have_model(m[0])]
        self.kit = np.concatenate([p for p in parts if len(p)]).astype(np.float32)
        if trees is not None:
            self.add_tree_colliders(trees)

    def gy(self, x, z):
        return float(self.hf.sample(np.array([x]), np.array([z]))[0])

    # ---------------------------------------------------------------- the host cabin (Mr. Pryce)
    def _cabin(self):
        cx, cz = L.CABIN
        W, D = L.CABIN_SIZE
        hw, hd = W / 2, D / 2
        g = T.pad_height(cx, cz)
        fy = g + 0.35                                # floor on short piers
        H = 2.6                                      # wall height
        t = 0.16
        rows = []
        rows.append(obox((cx, g + 0.17, cz), (W - 0.1, 0.34, D - 0.1), 15, ao=0.5))          # crawlspace skirt
        nz = cz + hd                                 # north wall (door + window), faces the road
        door_x, door_w, door_h = cx + 0.8, 1.0, 2.05
        win_x, win_w, sill, top = cx - 1.8, 1.1, 0.95, 1.95

        def wall_x(x0, x1, y0, y1, z, kind=7):
            rows.append(obox(((x0 + x1) / 2, fy + (y0 + y1) / 2, z), (x1 - x0, y1 - y0, t), kind))

        wall_x(cx - hw, win_x - win_w / 2, 0, H, nz)
        wall_x(win_x - win_w / 2, win_x + win_w / 2, 0, sill, nz)
        wall_x(win_x - win_w / 2, win_x + win_w / 2, top, H, nz)
        wall_x(win_x + win_w / 2, door_x - door_w / 2, 0, H, nz)
        wall_x(door_x - door_w / 2, door_x + door_w / 2, door_h, H, nz)
        wall_x(door_x + door_w / 2, cx + hw, 0, H, nz)
        bw_x, bw_w = cx - 1.0, 0.9                                                           # south: a back window
        wall_x(cx - hw, bw_x - bw_w / 2, 0, H, cz - hd)
        wall_x(bw_x + bw_w / 2, cx + hw, 0, H, cz - hd)
        wall_x(bw_x - bw_w / 2, bw_x + bw_w / 2, 0, sill, cz - hd)
        wall_x(bw_x - bw_w / 2, bw_x + bw_w / 2, top, H, cz - hd)
        for yy in (sill, (sill + top) / 2, top):
            rows.append(obox((bw_x, fy + yy, cz - hd), (bw_w + 0.1, 0.06, 0.2), 15))
        ex = cx + hw                                  # east wall with a window (seen from the woodpile)
        ewin_z, ewin_w = cz - 0.4, 1.0
        for z0, z1, y0, y1 in ((cz - hd, ewin_z - ewin_w / 2, 0, H), (ewin_z - ewin_w / 2, ewin_z + ewin_w / 2, 0, sill),
                               (ewin_z - ewin_w / 2, ewin_z + ewin_w / 2, top, H), (ewin_z + ewin_w / 2, cz + hd, 0, H)):
            rows.append(obox((ex, fy + (y0 + y1) / 2, (z0 + z1) / 2), (t, y1 - y0, z1 - z0), 7))
        rows.append(obox((cx - hw, fy + H / 2, cz), (t, H, D), 7))                           # west
        # lit windows: a warm glow behind thin curtains, a dark frame and a sill
        rows.append(obox((win_x, fy + (sill + top) / 2, nz - 0.03), (win_w, top - sill, 0.04), 9))
        rows.append(obox((ex - 0.03, fy + (sill + top) / 2, ewin_z), (0.04, top - sill, ewin_w), 9))
        for (x, z, w, d) in ((win_x, nz + 0.06, win_w + 0.16, 0.06), (ex + 0.06, ewin_z, 0.06, ewin_w + 0.16)):
            rows.append(obox((x, fy + sill - 0.04, z), (w if d < w else w, 0.07, d if d > w else d + 0.1), 15))
            rows.append(obox((x, fy + top + 0.04, z), (w, 0.07, d), 15))
        rows.append(obox((win_x, fy + (sill + top) / 2, nz + 0.05), (0.05, top - sill, 0.05), 15))   # mullion
        rows.append(obox((ex + 0.05, fy + (sill + top) / 2, ewin_z), (0.05, top - sill, 0.05), 15))
        # the door is a moving model (kit:cabin_door, hinged on its west edge); here only its frame
        for dx in (-door_w / 2 - 0.04, door_w / 2 + 0.04):
            rows.append(obox((door_x + dx, fy + door_h / 2, nz), (0.1, door_h, 0.22), 15))
        rows.append(obox((door_x, fy + door_h + 0.04, nz), (door_w + 0.18, 0.1, 0.22), 15))
        self.cabin_door = (door_x - door_w / 2, fy, nz, door_w)
        # gable ends (west and east) above the walls
        ridge = fy + H + 1.6
        for x in (cx - hw, cx + hw):
            rows.append(tri((x, fy + H, cz - hd), (x, ridge, cz), (x, fy + H, cz + hd), 7))
        # roof: two shingled slabs meeting at the ridge (along x), with an overhang
        over = 0.55
        run, rise = hd + over, 1.6 + over * 1.6 / hd
        ang = math.atan2(rise, run)
        slab = math.hypot(run, rise)
        for side in (1, -1):
            zc = cz + side * run / 2
            yc = ridge - rise / 2 + 0.07
            rows.append(obox((cx, yc, zc), (W + 0.9, 0.12, slab + 0.05), 8, pitch=side * ang))
        rows.append(obox((cx, ridge + 0.08, cz), (W + 0.9, 0.1, 0.25), 15))                  # ridge cap
        rows.append(obox((cx - 2.4, ridge - 0.2, cz - 1.2), (0.18, 2.0, 0.18), 10))         # stovepipe
        rows.append(obox((cx - 2.4, ridge + 0.85, cz - 1.2), (0.3, 0.05, 0.3), 10))
        # the porch: deck, one step, two posts, a lean roof, a rail on the west side
        px0, px1 = cx - 1.2, cx + 3.1
        pz0, pz1 = nz, nz + 1.9
        rows.append(obox(((px0 + px1) / 2, fy - 0.06, (pz0 + pz1) / 2), (px1 - px0, 0.14, pz1 - pz0), 5))
        rows.append(obox((door_x, g + 0.12, pz1 + 0.3), (1.4, 0.24, 0.5), 5))
        for x in (px0 + 0.1, px1 - 0.1):
            rows.append(obox((x, fy + 1.15, pz1 - 0.1), (0.14, 2.3, 0.14), 15))
        pr = math.atan2(0.3, pz1 - pz0)
        rows.append(obox(((px0 + px1) / 2, fy + 2.42, (pz0 + pz1) / 2 + 0.1), (px1 - px0 + 0.4, 0.08, pz1 - pz0 + 0.5),
                         8, pitch=pr))
        rows.append(obox((px0 + 0.1, fy + 0.85, (pz0 + pz1) / 2), (0.07, 0.07, pz1 - pz0), 15))   # rail
        rows.append(obox((px0 + 0.1, fy + 0.45, (pz0 + pz1) / 2), (0.05, 0.8, 0.05), 15))
        self.platforms.append(((px0 + px1) / 2, (pz0 + pz1) / 2, (px1 - px0) / 2, (pz1 - pz0) / 2, 0.0, fy + 0.01))
        self.platforms.append((door_x, pz1 + 0.3, 0.7, 0.25, 0.0, g + 0.24))
        for x0, z0, x1, z1 in ((cx - hw, nz, door_x - door_w / 2, nz), (door_x + door_w / 2, nz, cx + hw, nz),
                               (cx - hw, cz - hd, cx + hw, cz - hd), (cx - hw, cz - hd, cx - hw, nz),
                               (cx + hw, cz - hd, cx + hw, nz)):
            self.boxes.append(((x0 + x1) / 2, (z0 + z1) / 2, abs(x1 - x0) / 2 + 0.12, abs(z1 - z0) / 2 + 0.12, 0.0))
        self.sight_boxes.append((cx, cz, hw, hd, 0.0))
        self.circles += [(px0 + 0.1, pz1 - 0.1, 0.15), (px1 - 0.1, pz1 - 0.1, 0.15)]
        self.boxes.append((px0 + 0.1, (pz0 + pz1) / 2, 0.08, (pz1 - pz0) / 2, 0.0))          # the rail
        # the lantern hangs from the east porch post; the rocking chair by the window
        lx, ly, lz = px1 - 0.1, fy + 1.78, pz1 + 0.04
        self.models.append(("Lantern_01", lx, ly, lz, 0.0, 1.4))
        self.lights["porch"] = (lx, ly + 0.2, lz + 0.1)
        self.lights["window"] = (win_x, fy + 1.45, nz + 0.9)
        self.lights["window_e"] = (ex + 0.9, fy + 1.45, ewin_z)
        self.models.append(("Rockingchair_01", cx - 0.4, fy, nz + 0.75, math.pi + 0.35, 1.0))
        self.circles.append((cx - 0.4, nz + 0.75, 0.38))
        self.models.append(("small_lpg_tank", cx - hw - 0.4, g, cz + 1.4, 0.4, 1.0))
        self.circles.append((cx - hw - 0.4, cz + 1.4, 0.25))
        self.spots["cabin_door"] = (door_x, fy + 1.0, nz + 0.6)
        self.glow_boxes["door"] = (door_x, fy + 1.0, nz, 0.62, 1.15, 0.15, 0.0, ())
        self.spots["cabin_window"] = (win_x, fy + 1.4, nz + 0.2)
        self.cabin_floor = fy
        return np.concatenate(rows)

    def _woodpile(self):
        """Split firewood stacked under a lean-to on the cabin's east side; a chopping stump."""
        x, z = L.WOODPILE
        g = T.pad_height(*L.CABIN)
        rows = []
        rng = np.random.default_rng(5)
        for row in range(5):
            for i in range(9):
                yy = g + 0.12 + row * 0.2
                zz = z - 1.05 + i * 0.25 + (row % 2) * 0.12
                if zz > z + 1.1:
                    continue
                rows.append(log_rows(x + rng.uniform(-0.04, 0.04), yy, zz, math.pi / 2 + rng.uniform(-0.08, 0.08),
                                     0.62, 0.1 + rng.uniform(-0.015, 0.02)))
        rows.append(obox((x - 0.45, g + 1.3, z), (0.1, 2.6, 2.6), 5))                       # back board (cabin side)
        rows.append(obox((x + 0.15, g + 2.3, z), (1.5, 0.08, 2.9), 8, roll=-0.28))           # lean-to roof
        for zz in (z - 1.3, z + 1.3):
            rows.append(obox((x + 0.7, g + 1.0, zz), (0.1, 2.0, 0.1), 15))
        self.boxes.append((x, z, 0.55, 1.35, 0.0))
        self.models.append(("tree_stump_01", x + 2.1, g - 0.05, z + 1.8, 0.3, 0.55))
        self.models.append(("wooden_axe", x + 2.05, g + 0.28, z + 1.75, 0.9, 1.0))
        self.circles.append((x + 2.1, z + 1.8, 0.42))
        self.spots["woodpile"] = (x + 0.75, g + 0.9, z)
        self.glow_boxes["woodpile"] = (x, g + 0.55, z, 0.36, 0.55, 1.2, 0.0, ())         # the stacked logs
        return np.concatenate(rows)

    # ---------------------------------------------------------------- the entrance
    def _gate_and_sign(self):
        x = L.GATE_X
        zc = L.road_z(x)
        rows = []
        g = self.gy(x, zc)
        for side in (1, -1):
            zp = zc + side * 4.4
            gp = self.gy(x, zp)
            rows.append(obox((x, gp + 0.6, zp), (0.18, 1.3, 0.18), 10))
            self.circles.append((x, zp, 0.18))
        # the swing bar stands open, swung back along the north verge
        rows.append(obox((x + 3.6, g + 1.0, zc + 4.4), (7.2, 0.09, 0.09), 10))
        rows.append(obox((x + 3.6, g + 0.62, zc + 4.4), (7.2, 0.06, 0.06), 10))
        rows.append(obox((x + 7.1, g + 0.5, zc + 4.4), (0.08, 1.0, 0.08), 10))
        # the campground sign: a board on two posts, south verge
        sx, sz = x + 2.5, zc - 5.2
        gs = self.gy(sx, sz)
        for dx in (-1.0, 1.0):
            rows.append(obox((sx + dx, gs + 1.05, sz), (0.14, 2.1, 0.14), 15))
            self.circles.append((sx + dx, sz, 0.13))
        rows.append(obox((sx, gs + 1.65, sz), (2.6, 0.8, 0.07), 11))
        rows.append(obox((sx, gs + 2.1, sz), (2.8, 0.08, 0.2), 15))
        self.spots["sign"] = (sx, gs + 1.6, sz + 0.5)
        self.glow_boxes["sign"] = (sx, gs + 1.85, sz, 1.5, 0.4, 0.15, 0.0, ())        # the board, not the posts
        return np.concatenate(rows)

    def _register(self):
        """The notice board by the gate: a post with a slanted lectern, a little roof and the camp rules.
        (The trail register itself is inside the host cabin: places.cabin_inside.)"""
        x, z = L.REGISTER
        g = T.pad_height(x, z)
        rows = [obox((x, g + 0.55, z), (0.13, 1.1, 0.13), 15),
                obox((x, g + 1.12, z - 0.05), (0.66, 0.05, 0.46), 15, pitch=-0.35),
                obox((x, g + 1.15, z - 0.07), (0.5, 0.025, 0.34), 12, pitch=-0.35),           # the open book
                obox((x, g + 1.17, z - 0.07), (0.012, 0.03, 0.34), 15, pitch=-0.35),          # its spine
                obox((x - 0.32, g + 1.25, z + 0.2), (0.06, 0.7, 0.06), 15),
                obox((x + 0.32, g + 1.25, z + 0.2), (0.06, 0.7, 0.06), 15),
                obox((x, g + 1.66, z), (0.86, 0.06, 0.7), 8, pitch=0.25),
                obox((x, g + 1.42, z + 0.24), (0.7, 0.22, 0.04), 11)]                         # 'TRAIL REGISTER' board
        self.circles.append((x, z, 0.3))
        self.spots["notice"] = (x, g + 1.15, z - 0.05)
        self.glow_boxes["notice"] = (x, g + 1.0, z, 0.5, 0.75, 0.45, 0.0, ())
        return np.concatenate(rows)

    def _outhouse(self):
        x, z = L.OUTHOUSE
        g = T.pad_height(x, z)
        rows = [obox((x, g + 1.1, z), (1.3, 2.2, 1.3), 5),
                obox((x, g + 2.35, z + 0.05), (1.6, 0.08, 1.7), 8, pitch=-0.12),
                obox((x, g + 1.0, z + 0.66), (0.8, 1.95, 0.05), 15),
                obox((x, g + 1.8, z + 0.69), (0.14, 0.14, 0.02), 13)]                          # the vent hole
        self.boxes.append((x, z, 0.7, 0.7, 0.0))
        return np.concatenate(rows)

    def _site_post(self, x, z, number):
        g = self.gy(x, z)
        self.circles.append((x, z, 0.12))
        return [obox((x, g + 0.5, z), (0.12, 1.0, 0.12), 15), obox((x, g + 0.85, z + 0.07), (0.2, 0.2, 0.02), 11)]

    def _site3(self):
        x, z = L.SITE3
        g = T.pad_height(x, z)
        rows = [stone_ring(x, g, z, seed=11)]
        self.circles.append((x, z, 1.15))
        self.models.append(("wooden_picnic_table", x - 1.2, g, z + 4.5, math.pi / 2, 1.0))
        self.boxes.append((x - 1.2, z + 4.5, 1.5, 1.1, 0.0))
        rows += self._site_post(x + 1.4, L.road_z(x) + 4.0, 3)
        return np.concatenate(rows)

    def _site4(self):
        """Site 9, our campsite: the fire ring, two seat logs, the friends' tents, a table and our firewood."""
        cx, cz = L.CAMP
        g = T.camp_height()
        # the fire pit: Poly Haven's stone_fire_pit (1.45 m, scaled to the ring's 1.65 m); the procedural
        # ring stays as the fallback when models are missing or switched off
        if _have_model("stone_fire_pit"):
            rows = []
            self.models.append(("stone_fire_pit", cx, g - 0.03, cz, 0.4, 1.15))
        else:
            rows = [stone_ring(cx, g, cz)]
        self.circles.append((cx, cz, 1.15))
        self.models.append(("pot_enamel_01", cx + 0.95, g, cz - 0.55, 2.2, 1.1))
        for (x, z, yaw), (L_, r) in ((L.SEAT_W, (2.6, 0.2)), (L.SEAT_E, (2.3, 0.18)), (L.SEAT_N, (2.2, 0.19))):
            rows.append(log_rows(x, g - 0.04, z, yaw, L_, r))
            self.boxes.append((x, z, L_ / 2, r + 0.05, yaw))
        # the friends' tents are drawn as instances (tents.py: doors that zip, a lantern inside); here
        # only their colliders, which reach forward over the dome's vestibule
        for (x, z, yaw), kind in ((L.TENT_OMAR, 3), (L.TENT_TESSA, 4)):
            hx, hz, off = TN.FOOTPRINT[TN.TYPE[kind]]
            self.boxes.append((x + math.sin(yaw) * off, z + math.cos(yaw) * off, hx, hz, yaw))
            self.tents.append((x, g - 0.02, z, yaw, kind))
        bx, bz = L.BUNDLE
        for i in range(3):                                         # the bundle you brought from home
            rows.append(log_rows(bx, g + 0.08 + 0.15 * (i // 2), bz - 0.15 + 0.3 * (i % 2) + 0.15 * (i // 2),
                                 0.3, 0.7, 0.075))
        self.models.append(("wooden_picnic_table", L.TABLE[0], g, L.TABLE[1], math.pi / 2, 1.0))
        self.boxes.append((L.TABLE[0], L.TABLE[1], 1.5, 1.1, 0.0))
        self.models.append(("plastic_crate_01", L.TABLE[0] + 1.9, g, L.TABLE[1] - 0.6, 0.3, 1.3))
        self.models.append(("metal_jerrycan", L.TABLE[0] - 1.9, g, L.TABLE[1] + 0.4, 1.2, 1.0))
        self.models.append(("rubber_boots", L.TENT_OMAR[0] + 0.9, g, L.TENT_OMAR[1] + 1.7, 0.6, 0.55))
        sx, sz = L.SITE4                                           # the empty site 4 up by the road
        g4 = T.pad_height(sx, sz)
        rows.append(stone_ring(sx, g4, sz, seed=14))
        self.circles.append((sx, sz, 1.15))
        self.models.append(("wooden_picnic_table", sx + 3.5, g4, sz + 3.0, 0.4, 1.0))
        self.boxes.append((sx + 3.5, sz + 3.0, 1.1, 1.5, 0.4))
        self.spots["fire"] = (cx, g + 0.3, cz)
        self.glow_boxes["fire"] = (cx, g + 0.2, cz, 0.95, 0.35, 0.95, 0.0, ("stone_fire_pit",))
        x, z, yaw = L.SEAT_N
        self.glow_boxes["seat"] = (x, g + 0.15, z, 1.15, 0.3, 0.3, yaw, ())
        self.spots["tent"] = (L.TENT_LEAH[0], g + 0.4, L.TENT_LEAH[1] + 1.3)
        self.spots["bundle"] = (bx, g + 0.3, bz)
        self.camp_y = g
        return np.concatenate(rows)

    def _lot(self):
        x, z = L.LOT
        g = T.pad_height(x, z)
        self.models.append(("metal_trash_can", x - 4.5, g, z + 2.6, 0.0, 1.0))
        self.boxes.append((x - 4.5, z + 2.6, 0.9, 0.3, 0.0))
        cx, cz, yaw = L.CAR
        self.boxes.append((cx, cz, 0.92, 2.17, yaw))
        self.spots["car"] = (cx, g + 1.0, cz)
        return np.zeros((0, 8), np.float32)

    # ---------------------------------------------------------------- interaction highlight
    def glow_rows(self, iid):
        """The campground triangles (kit rows) that light up for an interaction: those whose centre lies in
        its glow box. Ground decals (ash, sand) are left out."""
        box = self.glow_boxes.get(iid)
        if box is None or not len(self.kit):
            return np.zeros((0, 8), np.float32)
        x, y, z, hx, hy, hz, yaw = box[:7]
        tri = self.kit.reshape(-1, 3, 8)
        c = tri[:, :, :3].mean(1)
        kind = np.floor(tri[:, 0, 6] + 0.5)
        cs, sn = math.cos(yaw), math.sin(yaw)
        dx, dz = c[:, 0] - x, c[:, 2] - z
        lx, lz = cs * dx - sn * dz, sn * dx + cs * dz          # the colliders' box frame
        inside = (np.abs(lx) <= hx) & (np.abs(lz) <= hz) & (np.abs(c[:, 1] - y) <= hy) & (kind != 27) & (kind != 28)
        return np.ascontiguousarray(tri[inside].reshape(-1, 8))

    def glow_models(self, iid):
        """Placed models that light up for an interaction (named in its glow box)."""
        box = self.glow_boxes.get(iid)
        if box is None:
            return []
        names = box[7]
        x, z = box[0], box[2]
        r = max(box[3], box[5]) + 0.5
        return [m for m in self.models if m[0] in names and math.hypot(m[1] - x, m[3] - z) < r]

    # ---------------------------------------------------------------- asset pass: dressing and decals
    def _dressing(self):
        """Poly Haven props from the asset pass (docs/ASSET_PLAN.md). Each is skipped if its model is
        missing (the camp then looks as it did before)."""
        cx, cz = L.CAMP
        g = T.camp_height()
        tx, tz = L.TABLE

        def put(asset, x, z, yaw=0.0, scale=1.0, y=None, pitch=0.0, circle=None, box=None):
            if not _have_model(asset):
                return
            yy = self.gy(x, z) if y is None else y
            self.models.append((asset, x, yy, z, yaw, scale, pitch) if pitch else (asset, x, yy, z, yaw, scale))
            if circle:
                self.circles.append((x, z, circle))
            if box:
                self.boxes.append((x, z, box[0], box[1], yaw))

        # at the fire and the table
        put("wooden_bucket_01", cx - 0.9, cz - 1.6, 0.4, circle=0.22)                     # a fire bucket
        put("medical_box", tx + 0.4, tz - 0.2, 1.75, y=g + 0.75)
        put("vintage_lighter", tx - 0.6, tz + 0.15, 0.6, y=g + 0.75)
        bx, bz = L.BUNDLE
        put("hatchet", bx + 0.55, bz + 0.45, 1.1, y=self.gy(bx + 0.55, bz + 0.45) + 0.045, pitch=math.pi / 2)
        tsx, tsz, tyaw = L.TENT_TESSA                                                      # her stool
        put("folding_wooden_stool", tsx + math.sin(tyaw) * 2.0 + math.cos(tyaw) * 0.9,
            tsz + math.cos(tyaw) * 2.0 - math.sin(tyaw) * 0.9, tyaw + 0.4, circle=0.25)
        # the camp's edge: ferns and bushes (crossed pairs: the shrub scan is a flat spray)
        rng = np.random.default_rng(41)
        ox, oz = cx + 95.0, cz + 20.0
        for x, z in ((-104.0, -17.0), (-102.5, -26.5), (-86.0, -24.5), (-100.5, -9.0),
                     (-106.5, -12.5), (-83.5, -20.5)):
            x, z = x + ox, z + oz
            put("fern_02", x, z, float(rng.uniform(0, 6.3)), float(rng.uniform(0.75, 1.1)))
        for x, z in ((-106.0, -21.0), (-98.0, -31.5)):
            x, z = x + ox, z + oz
            a = float(rng.uniform(0, 3.1))
            put("shrub_03", x, z, a, 1.15)
            put("shrub_03", x, z, a + math.pi / 2, 1.0)
        # further out: a mossy rock cluster, a fallen trunk by the path from the road, a stump at site 3
        if _have_model("rock_moss_set_01"):
            put("rock_moss_set_01", -86.0, 24.0, 0.6, 0.7)
            self.circles += _mesh_circles("rock_moss_set_01", -86.0, 24.0, 0.6, 0.7)
        put("dead_tree_trunk", -101.5, -31.0, 0.45, 1.5, box=(2.25, 0.24))
        put("tree_stump_02", L.SITE3[0] + 4.5, L.SITE3[1] - 2.5, 1.0, 0.9, circle=0.6)
        return np.zeros((0, 8), np.float32)

    def _ash_ring(self):
        """Ash and charcoal trodden out round the fire pit (a ground decal, prop kind 27)."""
        cx, cz = L.CAMP
        return self._ground_disc(cx, cz, 2.5, 27.0)

    def _ground_disc(self, x, z, radius, kind, nr=10, na=40):
        r = np.linspace(0.0, radius, nr + 1)
        a = np.linspace(0.0, 2 * math.pi, na + 1)
        R, A = np.meshgrid(r, a, indexing="ij")
        X, Z = x + R * np.cos(A), z + R * np.sin(A)
        mask = np.clip(1.0 - (R / radius) ** 1.6, 0.0, 1.0)
        return self._decal_grid(X, Z, mask, kind)

    def _decal_grid(self, X, Z, mask, kind, lift=0.025, floor=None):
        Y = self.hf.sample(X.ravel(), Z.ravel()).reshape(X.shape)
        if floor is not None:
            Y = np.maximum(Y, floor)
        e = 0.3
        hx = (self.hf.sample(X.ravel() + e, Z.ravel()) - self.hf.sample(X.ravel() - e, Z.ravel())).reshape(X.shape)
        hz = (self.hf.sample(X.ravel(), Z.ravel() + e) - self.hf.sample(X.ravel(), Z.ravel() - e)).reshape(X.shape)
        N = np.stack([-hx, np.full_like(hx, 2 * e), -hz], -1)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        P = np.stack([X, Y + lift, Z], -1)
        cells = []
        for (i0, j0), (i1, j1), (i2, j2) in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1))):
            sl = lambda M, i, j: M[i:M.shape[0] - 1 + i, j:M.shape[1] - 1 + j]
            tri = []
            for i, j in ((i0, j0), (i1, j1), (i2, j2)):
                tri.append(np.concatenate([sl(P, i, j), sl(N, i, j), np.full(sl(mask, i, j).shape + (1,), kind),
                                           sl(mask, i, j)[..., None]], -1))
            t = np.stack(tri, 2)                                  # (nu-1, nv-1, 3, 8)
            # wind each triangle so that its front faces up
            p = t[..., :3]
            up = np.cross(p[..., 1, :] - p[..., 0, :], p[..., 2, :] - p[..., 0, :])[..., 1] < 0
            t[up] = t[up][:, ::-1]
            cells.append(t.reshape(-1, 3, 8))
        rows = np.concatenate(cells).reshape(-1, 8)
        t = rows.reshape(-1, 3, 8)
        area = np.linalg.norm(np.cross(t[:, 1, :3] - t[:, 0, :3], t[:, 2, :3] - t[:, 0, :3]), axis=1)
        keep = (t[:, :, 7].max(1) > 0.02) & (area > 1e-6)      # drop triangles outside the mask or collapsed
        return rows.reshape(-1, 3, 8)[keep].reshape(-1, 8).astype(np.float32)

    def _shore(self):
        """A strip of damp sand along the lake's edge (prop kind 28): found by walking out from the lake
        centre until the ground rises out of the water."""
        lx, lz = L.LAKE_C
        ax, az = L.LAKE_R
        n = 400
        ang = np.linspace(0.0, 2 * math.pi, n + 1)
        f = np.linspace(0.75, 1.6, 120)
        X = lx + np.outer(np.cos(ang), f) * ax
        Z = lz + np.outer(np.sin(ang), f) * az
        H = self.hf.sample(X.ravel(), Z.ravel()).reshape(X.shape)
        above = H > 0.0
        first = np.where(above.any(1), above.argmax(1), -1)
        if (first < 0).all():
            return np.zeros((0, 8), np.float32)
        sx = X[np.arange(n + 1), np.maximum(first, 0)]
        sz = Z[np.arange(n + 1), np.maximum(first, 0)]
        dx, dz = np.cos(ang) * ax, np.sin(ang) * az
        ln = np.hypot(dx, dz)
        dx, dz = dx / ln, dz / ln
        off = np.array([-1.2, -0.4, 0.3, 1.0, 1.8, 2.6, 3.4])             # metres across: water .. land
        Xs = sx[:, None] + dx[:, None] * off[None, :]
        Zs = sz[:, None] + dz[:, None] * off[None, :]
        mask = np.clip((3.4 - off) / 2.2, 0.0, 1.0)[None, :].repeat(n + 1, 0)
        Hs = self.hf.sample(Xs.ravel(), Zs.ravel()).reshape(Xs.shape)
        steep = np.clip(1.0 - (Hs[:, -1] - Hs[:, 2] - 1.0) / 0.8, 0.0, 1.0)  # rocky, steep banks: no sand
        mask = mask * steep[:, None] * (first >= 0)[:, None]
        return self._decal_grid(Xs, Zs, mask, 28.0, lift=0.07, floor=-0.25)

    # ---------------------------------------------------------------- collisions
    def add_tree_colliders(self, trees, rocks=None, logs=None):
        """Trunks block you; the canopy does not. Arrays of instances from terrain.scatter_*."""
        self.tree_xz = np.asarray(trees[:, [0, 2]], np.float64)
        self.tree_r = 0.017 * trees[:, 3] * trees[:, 5] + 0.12
        if rocks is not None and len(rocks):
            self.rock_xz = np.asarray(rocks[:, [0, 2]], np.float64)
            self.rock_r = rocks[:, 3] * 0.75
        else:
            self.rock_xz, self.rock_r = np.zeros((0, 2)), np.zeros(0)
        circles = np.array(self.circles, np.float64).reshape(-1, 3)
        self.all_circles = np.concatenate([
            np.column_stack([self.tree_xz, self.tree_r]),
            np.column_stack([self.rock_xz, self.rock_r]),
            circles])
        boxes = list(self.boxes)
        if logs is not None:
            for x, _, z, s, yaw, stretch, _, _ in logs:
                # (the instanced prop shader turns the other way round: yaw -> -yaw in this frame)
                boxes.append((float(x), float(z), float(s * stretch) / 2, float(s) / 2 + 0.05, -float(yaw)))
        self.all_boxes = np.array(boxes, np.float64).reshape(-1, 5)

    def platform_at(self, x, z, y=None):
        """The platform under (x, z) that you stand on, or None (the bare ground). A platform with a 7th
        value ("high") only counts for someone already up there (y near its top)."""
        best, ground = None, self.gy(x, z)
        for p in self.platforms:
            cx, cz, hx, hz, yaw, top = p[:6]
            if len(p) > 6 and (y is None or y < top - 1.0):
                continue
            c, s = math.cos(-yaw), math.sin(-yaw)
            lx, lz = c * (x - cx) + s * (z - cz), -s * (x - cx) + c * (z - cz)
            if abs(lx) <= hx and abs(lz) <= hz and top > ground and (best is None or top > best[5]):
                best = p
        return best

    def support(self, x, z, y=None):
        """Height of the walkable surface at (x, z): the ground or a platform (porch, dock, floor)."""
        p = self.platform_at(x, z, y)
        return p[5] if p is not None else self.gy(x, z)


def push_out(px, pz, radius, circles, boxes):
    """Move a circle of `radius` at (px, pz) out of every collider it overlaps. Returns (x, z, hit)."""
    hit = False
    if len(circles):
        d = np.hypot(circles[:, 0] - px, circles[:, 1] - pz)
        near = np.nonzero(d < circles[:, 2] + radius)[0]
        for i in near[np.argsort(d[near])]:
            cx, cz, r = circles[i]
            dx, dz = px - cx, pz - cz
            dist = math.hypot(dx, dz)
            if dist < r + radius:
                if dist < 1e-6:
                    dx, dz, dist = 1.0, 0.0, 1.0
                k = (r + radius - dist) / dist
                px, pz = px + dx * k, pz + dz * k
                hit = True
    if len(boxes):
        reach = np.hypot(boxes[:, 2], boxes[:, 3]) + radius
        near = np.nonzero(np.hypot(boxes[:, 0] - px, boxes[:, 1] - pz) < reach)[0]
        for i in near:
            cx, cz, hx, hz, yaw = boxes[i]
            c, s = math.cos(yaw), math.sin(yaw)
            # box frame: local x along (c, -s), local z along (s, c) (matches _rot(yaw) on +x / +z)
            dx, dz = px - cx, pz - cz
            lx, lz = c * dx - s * dz, s * dx + c * dz
            qx, qz = max(-hx, min(hx, lx)), max(-hz, min(hz, lz))
            ex, ez = lx - qx, lz - qz
            dist = math.hypot(ex, ez)
            if dist < radius:
                if dist < 1e-6:                      # centre inside the box: leave by the nearest side
                    pen = [hx - lx, hx + lx, hz - lz, hz + lz]
                    k = int(np.argmin(pen))
                    if k == 0:
                        lx = hx + radius
                    elif k == 1:
                        lx = -hx - radius
                    elif k == 2:
                        lz = hz + radius
                    else:
                        lz = -hz - radius
                else:
                    lx, lz = qx + ex / dist * radius, qz + ez / dist * radius
                px, pz = cx + c * lx + s * lz, cz - s * lx + c * lz
                hit = True
    return px, pz, hit


def segment_blocked(ax, az, bx, bz, circles, pad=0.0):
    """True if the straight line a->b passes through a circle (trunks block sight lines)."""
    if not len(circles):
        return False
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    if L2 < 1e-9:
        return False
    t = np.clip(((circles[:, 0] - ax) * dx + (circles[:, 1] - az) * dz) / L2, 0.0, 1.0)
    d = np.hypot(circles[:, 0] - (ax + t * dx), circles[:, 1] - (az + t * dz))
    inner = (t > 0.02) & (t < 0.98)
    return bool(np.any(inner & (d < circles[:, 2] + pad)))
