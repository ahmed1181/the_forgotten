"""Episode 3 forest pass (FOREST_GRAPHICS_PROMPT.md): the ground splat map, footstep-surface agreement
with what the terrain shader draws, the tree / ground-cover generators, LOD selection and cell lookups,
and the episode running without textures or models. Runs against fake GLFW/GL."""
import math
import os
import re
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402

_WORLD = None


def world():
    """One CampWorld for the generator tests (building it takes a couple of seconds)."""
    global _WORLD
    if _WORLD is None:
        fakes.install(1, {}, legacy=False)
        from game.campfire.world import CampWorld
        _WORLD = CampWorld()
    return _WORLD


def shader_surface(w, x, z):
    """What the terrain shader shows at (x, z), redone on the CPU from the two 8-bit splat textures the
    renderer uploads (bilinear at texel centres, as the GPU filters) plus the road detail - the
    strongest layer's name."""
    from game.campfire import terrain as T
    a, b = w.splat.textures()
    n = a.shape[0]
    tex = np.concatenate([a, b[..., :2]], -1).astype(np.float64) / 255.0      # grass..rock, gravel, dirt
    fx = (x + T.HALF) / T.SPLAT_CELL
    fz = (z + T.HALF) / T.SPLAT_CELL
    i, j = int(math.floor(fx)), int(math.floor(fz))
    tx, tz = fx - i, fz - j
    i1, j1 = min(i + 1, n - 1), min(j + 1, n - 1)
    wts = (tex[j, i] * (1 - tx) + tex[j, i1] * tx) * (1 - tz) + (tex[j1, i] * (1 - tx) + tex[j1, i1] * tx) * tz
    strip, rut = T.road_detail(x, z)
    strip, rut = float(strip), float(rut)
    g = wts[4]
    wts[0] += g * strip * 0.85
    wts[2] += g * rut * 0.35
    wts[4] = g * (1.0 - strip * 0.85 - rut * 0.35)
    return T.SURFACES[int(np.argmax(wts))]


class Splat(unittest.TestCase):
    def test_footsteps_match_the_ground_you_see(self):
        """30 points - road strip, ruts, verge, lot, fire ring, paths, shore, forest, meadow, random -
        the footstep surface equals the layer the shader draws strongest."""
        from game.campfire import layout as L
        w = world()
        rz = L.road_z
        x = L.CAMP[0]
        pts = [(x, rz(x)), (x, rz(x) + 1.05), (x, rz(x) - 1.05), (x, rz(x) + 1.8), (x, rz(x) + 2.6),
               (-120.0, rz(-120.0)), (-120.0, rz(-120.0) + 0.6), (-60.0, rz(-60.0) - 1.6),
               L.LOT, (L.LOT[0] + 2.5, L.LOT[1] - 1.0), L.FIRE, (L.FIRE[0] + 3.5, L.FIRE[1] + 1.0),
               (L.CAMP[0], L.CAMP[1] - 6.0), (L.CABIN[0], L.CABIN[1] + 7.5), L.REGISTER, L.OUTHOUSE,
               L.WOODPILE, L.SITE3]
        # the camp-side lake shore, just above the water line
        cx, cz = L.LAKE_C
        for t in np.linspace(0.0, 1.0, 400):
            px, pz = L.FIRE[0] + (cx - L.FIRE[0]) * t, L.FIRE[1] + (cz - L.FIRE[1]) * t
            if w.hf.sample(np.array([px]), np.array([pz]))[0] < 0.5:
                pts.append((px, pz))
                break
        rng = np.random.default_rng(5)
        while len(pts) < 30:
            px, pz = rng.uniform(-L.HALF + 5, L.HALF - 5, 2)
            if w.hf.sample(np.array([px]), np.array([pz]))[0] > 0.1:                # on land
                pts.append((float(px), float(pz)))
        self.assertEqual(len(pts), 30)
        seen = set()
        for px, pz in pts:
            heard = w.surface(px, pz)
            seen.add(heard)
            self.assertEqual(heard, shader_surface(w, px, pz), (px, pz))
        # and the set covers the main surfaces (the points were picked to cross them)
        for name in ("gravel", "dirt", "grass", "needles"):
            self.assertIn(name, seen)

    def test_layout_road_matches_the_shader(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire import glsl as G, layout as L
        m = re.search(r"abs\(w\.y - \((.*?)\)\);", G.TERRAIN_FRAG)
        self.assertIsNotNone(m, "road centre line not found in the terrain shader")
        expr = m.group(1).replace("w.x", "x")
        for x in np.linspace(-300.0, 300.0, 41):
            self.assertAlmostEqual(eval(expr, {"sin": math.sin, "x": float(x)}), L.road_z(float(x)), places=6)
        self.assertNotIn("%", G.TERRAIN_FRAG.split("void main")[0].replace("%%", ""))   # all filled in

    def test_splat_rules(self):
        from game.campfire import layout as L, terrain as T
        w = world()
        s = w.splat
        self.assertFalse(np.isnan(s.w).any())
        total = s.w.sum(-1)
        self.assertTrue(np.allclose(total, 1.0, atol=1e-4), (total.min(), total.max()))
        names = T.SURFACES

        def top(x, z):
            return names[int(np.argmax(s.weights_at(x, z)[0]))]
        self.assertEqual(top(*L.LOT), "gravel")                     # the parking area
        self.assertEqual(top(*L.FIRE), "dirt")                      # trampled round the fire
        self.assertEqual(top(L.CABIN[0], L.CABIN[1] + 4.5), "dirt")  # the porch
        # under a dense stand the needles win; in the open far from trees it is grass
        cov = s.canopy
        j, i = np.unravel_index(np.argmax(cov * (s.w[..., 4] < 0.01) * (s.w[..., 5] < 0.01)), cov.shape)
        self.assertGreater(cov[j, i], 0.7)
        self.assertEqual(names[int(np.argmax(s.w[j, i]))], "needles")
        open_ = (cov < 0.02) & (s.w[..., 3] < 0.05) & (s.w[..., 2] < 0.05) & (s.w[..., 4] < 0.01) & (s.w[..., 5] < 0.01)
        self.assertTrue(open_.any())
        self.assertTrue(np.all(np.argmax(s.w[open_], -1) == 0))   # grass
        # rock only on slopes
        y = w.hf.sample(*np.meshgrid(np.linspace(-T.HALF, T.HALF, s.n), np.linspace(-T.HALF, T.HALF, s.n)))
        slope = np.hypot(*np.gradient(y, T.SPLAT_CELL))
        self.assertLess(np.median(slope[s.w[..., 3] > 0.5]), np.median(slope) + 1.0)
        self.assertGreater(np.median(slope[s.w[..., 3] > 0.5]), np.median(slope))
        # the 8-bit textures carry the same weights the CPU uses
        a, b = s.textures()
        self.assertEqual(a.dtype, np.uint8)
        self.assertEqual(a.shape, (s.n, s.n, 4))
        q = np.concatenate([a, b[..., :2]], -1) / 255.0
        self.assertTrue(np.allclose(q, s.quantised(), atol=1e-6))


class Generators(unittest.TestCase):
    def test_trees(self):
        from game.campfire import layout as L, terrain as T
        w = world()
        for name in ("pines", "dead", "trees_all", "cover", "debris", "rocks", "pebbles", "logs", "branches"):
            inst = getattr(w, name)
            self.assertEqual(inst.ndim, 2, name)
            self.assertGreater(len(inst), 0, name)
            self.assertFalse(np.isnan(inst).any(), name)
            self.assertTrue(np.all(np.abs(inst[:, 0]) <= T.HALF) and np.all(np.abs(inst[:, 2]) <= T.HALF), name)
        self.assertGreater(len(w.pines), 6000)                    # a dense forest, not a park
        self.assertLess(len(w.pines) + len(w.dead), 14000)        # (N_TREES candidates at most)
        self.assertGreater(len(w.dead), 100)
        var = np.floor(w.pines[:, 6]).astype(int)
        self.assertEqual(set(var.tolist()), set(range(T.TREE_VARIANTS)))   # every variant is used
        self.assertTrue(np.all((w.pines[:, 6] % 1.0) >= 0.0))
        self.assertTrue(np.all(w.pines[:, 3] > 0.5) and np.all(w.pines[:, 3] < 30.0))
        # saplings exist but only trees >= SAPLING_H block you and hide him
        self.assertTrue(np.any(w.pines[:, 3] < T.SAPLING_H))
        self.assertTrue(np.all(w.trees_all[:, 3] >= T.SAPLING_H))
        # nothing grows on the road, in the lake or on an interaction spot / stick
        for inst in (w.pines, w.dead):
            self.assertTrue(np.all(T.road_dist(inst[:, 0], inst[:, 2]) > L.ROAD_HALF + 1.0))
            island = np.hypot(inst[:, 0] - L.ISLAND[0], inst[:, 2] - L.ISLAND[1]) < 20.0      # (its own pines)
            self.assertTrue(np.all((T.lake_mask(inst[:, 0], inst[:, 2])[0] < 0.5) | island))
        for ax, az, r in T.spots_to_avoid(w.level):
            if math.hypot(ax - L.ISLAND[0], az - L.ISLAND[1]) < 20.0:
                continue                                # the carved tree IS a tree
            for inst in (w.trees_all, w.cover):
                self.assertTrue(np.all(np.hypot(inst[:, 0] - ax, inst[:, 2] - az) > r - 1e-4), (ax, az))
        for sx, sz in L.STICKS:
            self.assertTrue(np.all(np.hypot(w.trees_all[:, 0] - sx, w.trees_all[:, 2] - sz) > 1.0))

    def test_ground_cover_rules(self):
        from game.campfire import terrain as T
        w = world()
        c = w.cover
        layers = set(np.unique(c[:, 5]).astype(int).tolist())
        for k in (T.FERN, T.TUFT, T.BRACKEN, T.BUSH):
            self.assertIn(k, layers)
        wt = w.splat.weights_at(c[:, 0], c[:, 2])
        strip, _ = T.road_detail(c[:, 0], c[:, 2])
        # nothing on trampled dirt; on gravel only on the road's grass strip (reeds at the shore aside)
        upright = c[:, 5] != T.REED
        self.assertTrue(np.all(wt[upright, 5] < 0.3 + 1e-6))
        self.assertTrue(np.all((wt[upright, 4] < 0.25) | (strip[upright] > 0.6)))
        self.assertTrue(np.all(T.path_dist(c[upright, 0], c[upright, 2]) > 0.4))
        # ferns grow under trees, tufts in the open
        fern = np.isin(c[:, 5], (T.FERN, T.FERN_DARK))
        tuft = np.isin(c[:, 5], (T.TUFT, T.TUFT_DRY))
        can = w.splat.canopy_at(c[:, 0], c[:, 2])
        self.assertGreater(can[fern].mean(), can[tuft].mean() + 0.2)
        # ranks for the quality tiers, sizes sane, sitting on the ground
        self.assertTrue(np.all((c[:, 7] >= 0) & (c[:, 7] <= 1)))
        self.assertTrue(np.all((c[upright, 3] > 0.1) & (c[upright, 3] < 2.0)))
        self.assertTrue(np.all((c[:, 3] > 0.1) & (c[:, 3] < 4.0)))              # reeds stand taller
        y = w.hf.sample(c[:, 0], c[:, 2])
        self.assertTrue(np.all(np.abs(c[upright, 1] - y[upright]) < 0.2))
        # debris and branches lie under the trees, not on the road
        self.assertTrue(np.all(w.splat.weights_at(w.debris[:, 0], w.debris[:, 2])[:, 4] < 0.2 + 1e-6))
        self.assertTrue(np.all(w.debris[:, 5] == T.DEBRIS))
        self.assertTrue(np.all(w.splat.weights_at(w.branches[:, 0], w.branches[:, 2])[:, 1] > 0.5 - 1e-6))

    def test_tree_meshes(self):
        from game.campfire import terrain as T
        for v in range(T.TREE_VARIANTS):
            near, mid = T.conifer_cards(v, 0), T.conifer_cards(v, 1)
            self.assertEqual(len(near) % 3, 0)
            self.assertGreater(len(near), len(mid))              # LOD1 is cheaper
            self.assertLess(len(near) // 3, 2000)                # and LOD0 stays a game asset
            for m in (near, mid, T.conifer_bark(v, 0), T.conifer_bark(v, 1)):
                self.assertFalse(np.isnan(m).any())
                self.assertGreaterEqual(m[:, 1].min(), -0.1)     # unit height, roots just below ground
                self.assertLessEqual(m[:, 1].max(), 1.05)


class Lods(unittest.TestCase):
    def test_split_lods_bands_and_order(self):
        from game.campfire import terrain as T
        from game.campfire.glkit import perspective, look_at
        eye = np.array([0.0, 1.6, 0.0])
        vp = perspective(70.0, 16 / 9, 0.1, 1000.0) @ look_at(eye, eye + np.array([0.0, 0.0, -1.0]))
        planes = T.frustum_planes(vp)
        dists = np.array([5.0, 19.0, 20.0, 21.0, 40.0, 58.0, 60.0, 62.0, 100.0, 300.0])
        inst = np.zeros((len(dists) + 1, 8), np.float32)
        inst[:-1, 2] = -dists[::-1]                                 # in front, far ones first in the array
        inst[-1, 2] = 30.0                                          # behind you
        inst[:, 3] = 1.0                                            # 1 m tall: spheres barely overlap bands
        lod0, lod1, imp = T.split_lods(inst, eye, planes, (20.0, 60.0), 200.0, band=(2.0, 3.0))
        d0, d1, di = (-l[:, 2] for l in (lod0, lod1, imp))
        self.assertEqual(sorted(d0.tolist()), [5.0, 19.0, 20.0, 21.0])
        self.assertEqual(sorted(d1.tolist()), [19.0, 20.0, 21.0, 40.0, 58.0, 60.0, 62.0])
        self.assertEqual(sorted(di.tolist()), [58.0, 60.0, 62.0, 100.0])        # 300 m is past `far`
        self.assertTrue(np.all(np.diff(d0) >= 0) and np.all(np.diff(d1) >= 0))  # near first
        self.assertNotIn(-30.0, np.concatenate([d0, d1, di]).tolist())          # culled behind
        # precomputed spheres give the same answer
        again = T.split_lods(inst, eye, planes, (20.0, 60.0), 200.0, (2.0, 3.0), T.tree_spheres(inst))
        for a, b in zip((lod0, lod1, imp), again):
            self.assertTrue(np.array_equal(a, b))
        # no band: every visible tree in exactly one list
        l0, l1, li = T.split_lods(inst, eye, planes, (20.0, 60.0), 200.0)
        self.assertEqual(len(l0) + len(l1) + len(li), 9)

    def test_cell_index(self):
        from game.campfire import terrain as T
        rng = np.random.default_rng(3)
        inst = np.zeros((5000, 8), np.float32)
        inst[:, 0] = rng.uniform(-T.HALF, T.HALF, 5000)
        inst[:, 2] = rng.uniform(-T.HALF, T.HALF, 5000)
        inst[:, 7] = rng.uniform(0, 1, 5000)
        idx = T.CellIndex(inst)
        for x, z, r in ((0.0, 0.0, 30.0), (-290.0, 295.0, 25.0), (100.0, -40.0, 70.0)):
            got = idx.near(x, z, r)
            want = inst[np.hypot(inst[:, 0] - x, inst[:, 2] - z) < r]
            self.assertEqual(len(got), len(want))
            self.assertEqual(sorted(map(tuple, got.tolist())), sorted(map(tuple, want.tolist())))
            half = idx.near(x, z, r, 0.5)
            self.assertTrue(np.all(half[:, 7] < 0.5))
            self.assertLess(len(half), len(got))


class Fallbacks(unittest.TestCase):
    def _run(self, env):
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            fglfw, fgl = fakes.install(1_000_000, {}, legacy=False)
            from game.game import Game
            g = Game()
            g.start_episode("campfire", 1)
            for _ in range(4):
                fglfw.poll_events()
                g.input.update()
                g.dt = 1 / 60
                g.update(g.dt)
                g.render()
                fglfw.frame += 1
            self.assertEqual(g.state, "campfire")
            self.assertGreater(fgl.draws, 20)
            self.assertEqual(fgl.uniform_errors, [])
            r = g.campfire.renderer
            self.assertIsNotNone(r)
            return r
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_runs_without_textures(self):
        self._run({"FORGOTTEN_NO_TEXTURES": "1"})

    def test_runs_without_models(self):
        self._run({"FORGOTTEN_NO_MODELS": "1"})

    def test_quality_tiers_render(self):
        """Every tier (and retro) draws through the fake GL with the pre-pass / single-pass paths."""
        fglfw, fgl = fakes.install(1_000_000, {}, legacy=False)
        from game.game import Game
        g = Game()
        g.start_episode("campfire", 1)
        for tier in ("low", "medium", "high", "ultra"):
            for retro in (False, True):
                g.settings["quality"] = tier
                g.settings["ep3_retro"] = retro
                before = fgl.draws
                for _ in range(2):
                    fglfw.poll_events()
                    g.input.update()
                    g.update(1 / 60)
                    g.render()
                    fglfw.frame += 1
                self.assertGreater(fgl.draws - before, 20, (tier, retro))
        self.assertEqual(fgl.uniform_errors, [])


if __name__ == "__main__":
    unittest.main()
