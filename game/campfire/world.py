"""THE LAST CAMPFIRE - the outdoor world as data (no OpenGL): ground, plants, landmarks, collision.

The renderer uploads these arrays once; the player, Mr. Pryce and the story query them every frame
(ground height, what you are standing on, what blocks you, what blocks a line of sight).
"""
import math
import time

import numpy as np

from . import layout as L
from . import terrain as T
from .level import Level, push_out, segment_blocked

N_TREES = 14000          # upper bound: the forest-density field decides (about 11k grow)
N_COVER = 60000          # upright ground cards (grass tufts, ferns, bracken, bushes); tiers draw a fraction
N_DEBRIS = 14000         # flat twig / cone cards under the trees


class CampWorld:
    def __init__(self, n_trees=N_TREES, cover=N_COVER):
        t0 = time.perf_counter()
        self.hf = T.Heightfield()
        self.level = Level(self.hf)
        avoid = T.spots_to_avoid(self.level)
        trees = T.scatter_trees(self.hf, n_trees, avoid=avoid)
        trees = np.concatenate([trees, T.island_trees(self.hf)])
        live = trees[:, 7] < 0.5
        self.pines = trees[live].copy()                         # every live conifer, saplings too (drawn)
        self.dead = trees[~live].copy()
        self.trees_all = trees[trees[:, 3] >= T.SAPLING_H].copy()   # trunks: collision, sight, cover
        self.splat = T.Splat(self.hf, trees)
        self.cover = T.scatter_cover(self.hf, self.splat, cover, avoid=avoid)
        reeds = T.scatter_reeds(self.hf, 900)
        if len(reeds):
            reeds[:, 7] = np.random.default_rng(34).uniform(0, 1, len(reeds))
            self.cover = np.concatenate([self.cover, reeds])
        self.debris = T.scatter_debris(self.hf, self.splat, N_DEBRIS, avoid=avoid)
        self.cover_index = T.CellIndex(self.cover)
        self.debris_index = T.CellIndex(self.debris)
        rng = np.random.default_rng(31)
        rocks = T.scatter_ground(self.hf, self.trees_all, 420, seed=32, size=(0.4, 2.2), near_trees=False)
        rocks[:, 5] = 1.0
        rocks[:, 1] -= rocks[:, 3] * 0.12
        self.rocks = rocks
        self.pebbles = T.scatter_pebbles(self.hf, self.splat, 2500)
        logs = T.scatter_ground(self.hf, self.trees_all, 160, seed=33, size=(0.35, 0.6))
        logs[:, 5] = rng.uniform(5, 11, len(logs)) / logs[:, 3]        # length / radius stretch
        self.logs = logs
        self.branches = T.scatter_branches(self.hf, self.splat, 1800, avoid=avoid)
        # small things only drawn near you (column 7 - pebble height scale < 1, branch 0 - keeps them all)
        self.pebble_index = T.CellIndex(self.pebbles)
        self.branch_index = T.CellIndex(self.branches)
        self.level.add_tree_colliders(self.trees_all, rocks, logs)
        fx, fz = L.FIRE
        self.fire = np.array([fx, T.camp_height() + 0.25, fz])
        self.extra_boxes = {}           # name -> (cx, cz, half x, half z, yaw): doors, the flood, anything that comes and goes
        # buildings that block a sightline (thin boxes - rails, posts - do not)
        self._sight_boxes = np.array([b for b in self.level.boxes if b[2] > 0.6 and b[3] > 0.6]
                                     + self.level.sight_boxes,
                                     np.float64).reshape(-1, 5)
        self.build_seconds = time.perf_counter() - t0

    # ------------------------------------------------------------------ queries
    def ground_y(self, x, z, y=None):
        """Walkable height. Pass your own y to stay on a high floor (the fire tower) above the ground."""
        return self.level.support(x, z, y)

    def _push(self, x, z, radius):
        lv = self.level
        x, z, hit = push_out(x, z, radius, lv.all_circles, lv.all_boxes)
        if self.extra_boxes:
            x, z, hit2 = push_out(x, z, radius, np.zeros((0, 3)), np.array(list(self.extra_boxes.values()), np.float64))
            hit = hit or hit2
        return x, z, hit

    def overlaps(self, x, z, radius):
        return self._push(x, z, radius)[2]

    def collide(self, x, z, radius):
        """Push a circle out of trunks, rocks, logs and buildings; keep it inside the map."""
        x, z, hit = self._push(x, z, radius)
        for _ in range(3):                                      # out of one thing may be into the next
            if not hit:
                break
            x, z, again = self._push(x, z, radius)
            if not again:
                break
        lim = L.HALF - 4.0
        x2, z2 = max(-lim, min(lim, x)), max(-lim, min(lim, z))
        return x2, z2, hit or (x2, z2) != (x, z)

    def surface(self, x, z, y=None):
        p = self.level.platform_at(x, z, y)
        if p is not None:
            return "metal" if len(p) > 6 else "wood"
        return T.surface_at(self.hf, x, z, self.splat)

    def sight_blocked(self, ax, az, bx, bz, pad=0.0):
        """True if tree trunks (or a building) stand between two points (2D, for line of sight)."""
        lv = self.level
        if segment_blocked(ax, az, bx, bz, lv.all_circles[: len(lv.tree_xz)], pad):
            return True
        B = self._sight_boxes
        if not len(B):
            return False
        t = np.linspace(0.05, 0.95, 12)                         # buildings: sample along the line
        px, pz = ax + (bx - ax) * t, az + (bz - az) * t
        c, s = np.cos(B[:, 4])[:, None], np.sin(B[:, 4])[:, None]
        dx, dz = px[None, :] - B[:, 0:1], pz[None, :] - B[:, 1:2]
        lx, lz = c * dx - s * dz, s * dx + c * dz
        return bool(np.any((np.abs(lx) < B[:, 2:3]) & (np.abs(lz) < B[:, 3:4])))

    def nearest_trees(self, x, z, radius):
        """Indices of tree trunks within `radius` of (x, z)."""
        d = np.hypot(self.level.tree_xz[:, 0] - x, self.level.tree_xz[:, 1] - z)
        return np.nonzero(d < radius)[0]
