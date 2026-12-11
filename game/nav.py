"""Navigation for the killer: one grid for every level, A* search, staircases as connections.

Pure NumPy / Python - no OpenGL. Cells are 25 cm so door centres line up with cell centres.
Closed doors do not block the plan (the killer opens them); LOCKED doors do, until you
unlock them - so locked rooms really are safe until the player opens them.
"""
import heapq
import math

import numpy as np

from . import config as C

CELL = 0.25
RADIUS = 0.28                       # same clearance the player needs
SQ2 = math.sqrt(2.0)
DIRS = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, SQ2), (1, -1, SQ2), (-1, 1, SQ2), (-1, -1, SQ2))


class NavGrid:
    def __init__(self, world):
        self.world = world
        # the area the grid covers: the layout's NAV_AREA (Episode 2's big grounds), else the yard
        yx0, yz0, yx1, yz1 = getattr(getattr(world, "L", None), "NAV_AREA", None) or C.YARD
        self.x0, self.z0 = math.floor(yx0 / CELL) * CELL, math.floor(yz0 / CELL) * CELL
        self.nx = int((yx1 - self.x0) / CELL) + 1
        self.nz = int((yz1 - self.z0) / CELL) + 1
        xs = self.x0 + np.arange(self.nx) * CELL
        zs = self.z0 + np.arange(self.nz) * CELL
        X, Z = np.meshgrid(xs, zs, indexing="ij")
        self.walk = {}
        for lvl in C.LEVEL_Y:
            inside = np.zeros(X.shape, bool)
            for r in world.room_list:
                if r.level == lvl:
                    x0, z0, x1, z1 = r.rect
                    inside |= (X >= x0) & (X <= x1) & (Z >= z0) & (Z <= z1)
            if lvl == 0:
                inside |= (X >= yx0) & (X <= yx1) & (Z >= yz0) & (Z <= yz1)
            self.walk[lvl] = inside & ~self._blocked_cells(lvl, X, Z)
        self._build_stair_levels()
        self._build_door_cells()

    def _blocked_cells(self, level, X, Z):
        """world.blocked_mask for this grid, but each box only touches the cells around it
        (a big map has thousands of boxes; testing every box against every cell took seconds)."""
        w = self.world
        if not hasattr(w, "cmin"):
            return w.blocked_mask(level, X, Z, RADIUS)
        out = np.zeros(X.shape, bool)
        mn, mx = w.cmin[level], w.cmax[level]
        r2 = RADIUS * RADIUS
        for k in range(len(mn)):
            i0, i1 = self._range(mn[k, 0] - RADIUS, mx[k, 0] + RADIUS, self.x0, self.nx)
            j0, j1 = self._range(mn[k, 1] - RADIUS, mx[k, 1] + RADIUS, self.z0, self.nz)
            if i0 >= i1 or j0 >= j1:
                continue
            sx, sz = X[i0:i1, j0:j1], Z[i0:i1, j0:j1]
            cx = np.clip(sx, mn[k, 0], mx[k, 0])
            cz = np.clip(sz, mn[k, 1], mx[k, 1])
            out[i0:i1, j0:j1] |= (sx - cx) ** 2 + (sz - cz) ** 2 < r2
        return out

    # ------------------------------------------------------------------ setup
    def _build_stair_levels(self):
        """(level, i, j) -> level you end up on when stepping onto that cell (stairs only)."""
        self.level_of = {}
        for st in self.world.stairs:
            x0, z0, x1, z1 = st.rect
            for i in range(*self._range(x0, x1, self.x0, self.nx)):
                for j in range(*self._range(z0, z1, self.z0, self.nz)):
                    x, z = self.x0 + i * CELL, self.z0 + j * CELL
                    for lvl in (st.lower, st.upper):
                        _, nl = self.world.surface(x, z, lvl)
                        if nl != lvl:
                            self.level_of[(lvl, i, j)] = nl

    @staticmethod
    def _range(a, b, origin, n):
        return max(0, int(math.floor((a - origin) / CELL))), min(n, int(math.ceil((b - origin) / CELL)) + 1)

    def _build_door_cells(self):
        """Cells a locked door removes from the map (the doorway cross-section)."""
        self.door_cells = {}
        for d in self.world.doors:
            if d.kind == "arch":
                continue
            x0, z0, x1, z1 = d.rect()
            cells = set()
            pad = 0.45
            for i in range(*self._range(x0 - pad, x1 + pad, self.x0, self.nx)):
                for j in range(*self._range(z0 - pad, z1 + pad, self.z0, self.nz)):
                    cells.add((d.level, i, j))
            self.door_cells[d.id] = cells

    def locked_cells(self):
        out = set()
        for d in self.world.doors:
            if d.kind != "arch" and d.locked:
                out |= self.door_cells[d.id]
        return out

    def closed_cells(self):
        """Doorways that are shut right now (for creatures that cannot open doors)."""
        out = set()
        for d in self.world.doors:
            if d.kind != "arch" and d.blocking:
                out |= self.door_cells[d.id]
        return out

    # ------------------------------------------------------------------ queries
    def cell_of(self, x, z):
        i = int(round((x - self.x0) / CELL))
        j = int(round((z - self.z0) / CELL))
        return min(max(i, 0), self.nx - 1), min(max(j, 0), self.nz - 1)

    def pos_of(self, i, j):
        return self.x0 + i * CELL, self.z0 + j * CELL

    def nearest_walkable(self, x, z, level, max_ring=6, blocked=()):
        i, j = self.cell_of(x, z)
        walk = self.walk[level]
        if walk[i, j] and (level, i, j) not in blocked:
            return level, i, j
        for ring in range(1, max_ring + 1):
            best, best_d = None, 1e9
            for di in range(-ring, ring + 1):
                for dj in range(-ring, ring + 1):
                    if max(abs(di), abs(dj)) != ring:
                        continue
                    ni, nj = i + di, j + dj
                    if 0 <= ni < self.nx and 0 <= nj < self.nz and walk[ni, nj] and (level, ni, nj) not in blocked:
                        d = di * di + dj * dj
                        if d < best_d:
                            best, best_d = (level, ni, nj), d
            if best is not None:
                return best
        return None

    # ------------------------------------------------------------------ A*
    def begin_search(self, start, goal, blocked=(), partial=True, smooth=True, weight=1.5):
        """Start an incremental A* search. Call .run(budget) each frame until it returns True."""
        return PathSearch(self, start, goal, blocked, partial, smooth, weight)

    def find_path(self, start, goal, blocked=(), partial=True, smooth=True, weight=1.5):
        """Blocking convenience wrapper: start/goal = (x, z, level) -> [(x, z, level), ...] or None.
        With partial=True an unreachable goal gives a path to the reachable cell closest to it."""
        search = self.begin_search(start, goal, blocked, partial, smooth, weight)
        search.run(10 ** 9)
        return search.path

    def _smooth(self, pts, lookahead=18):
        """String-pulling: drop waypoints that a straight walk can skip."""
        if len(pts) <= 2:
            return pts
        out = [pts[0]]
        anchor = 0
        xz = np.array([(p[0], p[1]) for p in pts])
        lv = [p[2] for p in pts]
        while anchor < len(pts) - 1:
            lvl = lv[anchor]
            far = anchor + 1
            top = min(len(pts) - 1, anchor + lookahead)
            k_max = anchor + 1                                   # last point of the same-level run
            if lv[k_max] == lvl:
                while k_max + 1 <= top and lv[k_max + 1] == lvl:
                    k_max += 1
            if k_max >= anchor + 2:                             # test every shortcut in one go
                ks = np.arange(anchor + 2, k_max + 1)
                ok = self.world.segments_clear(lvl, xz[anchor], xz[ks], RADIUS + 0.03)
                good = np.nonzero(ok)[0]
                if good.size:
                    far = int(ks[good[-1]])
            out.append(pts[far])
            anchor = far
        return out


class PathSearch:
    """Weighted A* that can be run a few thousand node expansions per frame."""

    def __init__(self, nav, start, goal, blocked, partial, smooth, weight):
        self.nav, self.blocked, self.partial, self.smooth, self.weight = nav, blocked, partial, smooth, weight
        self.path = None
        self.done = False
        s = nav.nearest_walkable(start[0], start[1], start[2])
        g = nav.nearest_walkable(goal[0], goal[1], goal[2], blocked=blocked)
        if s is None or g is None:
            self.done = True
            return
        self.goal = g
        if s == g:
            self.path = [(*nav.pos_of(g[1], g[2]), g[0])]
            self.done = True
            return
        self.gx, self.gz = g[1], g[2]
        self.heap = [(self._h(s[1], s[2]), 0.0, s)]
        self.gscore = {s: 0.0}
        self.came = {}
        self.closed = set()
        self.best, self.best_h = s, self._h(s[1], s[2])

    def _h(self, i, j):
        dx, dz = abs(i - self.gx), abs(j - self.gz)
        return ((dx + dz) + (SQ2 - 2.0) * min(dx, dz)) * self.weight

    def run(self, budget):
        """Expand up to `budget` nodes. Returns True when the search has finished."""
        if self.done:
            return True
        nav = self.nav
        walk, level_of, nx, nz = nav.walk, nav.level_of, nav.nx, nav.nz
        heap, gscore, came, closed, blocked = self.heap, self.gscore, self.came, self.closed, self.blocked
        goal = self.goal
        while heap and budget > 0:
            _, gcur, node = heapq.heappop(heap)
            if node in closed:
                continue
            budget -= 1
            closed.add(node)
            if node == goal:
                self.best = goal
                heap.clear()
                break
            lvl, i, j = node
            hh = self._h(i, j)
            if hh < self.best_h:
                self.best, self.best_h = node, hh
            wl = walk[lvl]
            for di, dj, cost in DIRS:
                ni, nj = i + di, j + dj
                if not (0 <= ni < nx and 0 <= nj < nz):
                    continue
                nl = level_of.get((lvl, ni, nj), lvl)
                if not walk[nl][ni, nj] or (nl, ni, nj) in blocked:
                    continue
                if di and dj and not (wl[i + di, j] and wl[i, j + dj]):
                    continue                              # never cut a corner
                nn = (nl, ni, nj)
                ng = gcur + cost
                if ng < gscore.get(nn, 1e18):
                    gscore[nn] = ng
                    came[nn] = node
                    heapq.heappush(heap, (ng + self._h(ni, nj), ng, nn))
        if heap:
            return False
        self._finish()
        return True

    def _finish(self):
        self.done = True
        if self.best != self.goal and not self.partial:
            self.path = None
            return
        nodes = [self.best]
        while nodes[-1] in self.came:
            nodes.append(self.came[nodes[-1]])
        nodes.reverse()
        nav = self.nav
        pts = [(*nav.pos_of(i, j), lvl) for lvl, i, j in nodes]
        self.path = nav._smooth(pts) if self.smooth else pts
        self.reached = self.best == self.goal
