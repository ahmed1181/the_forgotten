"""Phase 0 benchmark (THE LAST CAMPFIRE): the GPU-free parts of tools/bench - terrain, scatter,
culling, LOD split and meshes. The GPU side is checked on the real machine by the benchmark's own
vertex-stage self-test (bench.Bench.canary)."""
import math
import os
import sys
import unittest

import numpy as np

BENCH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "bench")


def _scene():
    if BENCH not in sys.path:
        sys.path.insert(0, BENCH)
    import bench_scene
    return bench_scene


def _perspective(fovy, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy) / 2)
    return np.array([[f / aspect, 0, 0, 0], [0, f, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]])


def _look(eye, target):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = (target - eye) / np.linalg.norm(target - eye)
    s = np.cross(f, (0, 1, 0))
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


class TerrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = _scene()
        cls.hf = cls.S.Heightfield()

    def test_deterministic(self):
        h2 = self.S.Heightfield().h
        self.assertTrue(np.array_equal(self.hf.h, h2))

    def test_lake_is_under_water_and_land_is_dry(self):
        S = self.S
        cx, cz = S.LAKE_C
        self.assertLess(float(self.hf.sample(np.array([cx]), np.array([cz]))[0]), -3.0)
        # far from the lake the land never dips under the water plane
        x = np.random.default_rng(1).uniform(-S.HALF, S.HALF, 4000)
        z = np.random.default_rng(2).uniform(-S.HALF, S.HALF, 4000)
        lake, _ = S.lake_mask(x, z)
        dry = lake < 0.001
        self.assertTrue(np.all(self.hf.sample(x[dry], z[dry]) > S.WATER_Y))

    def test_campsite_is_flat_and_dry(self):
        S = self.S
        a = np.linspace(0, 2 * math.pi, 24)
        x, z = S.CAMP[0] + np.cos(a) * 6, S.CAMP[1] + np.sin(a) * 6
        h = self.hf.sample(x, z)
        self.assertLess(float(h.max() - h.min()), 0.3)
        self.assertGreater(float(h.min()), 1.0)

    def test_sample_matches_grid(self):
        i, j = 37, 121
        x, z = self.hf.xs[j], self.hf.xs[i]
        self.assertAlmostEqual(float(self.hf.sample(np.array([x]), np.array([z]))[0]), float(self.hf.h[i, j]), 4)

    def test_terrain_meshes(self):
        (iv, ii), (ov, oi) = self.S.terrain_meshes(self.hf)
        self.assertEqual(len(ii) % 3, 0)
        self.assertLess(int(ii.max()), len(iv))
        self.assertLess(int(oi.max()), len(ov))
        n = iv[:, 3:6]
        self.assertTrue(np.allclose(np.linalg.norm(n, axis=1), 1.0, atol=1e-4))
        self.assertTrue(np.all(n[:, 1] > 0))                  # a height field never faces down


class VegetationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = _scene()
        cls.hf = cls.S.Heightfield()
        cls.trees = cls.S.scatter_trees(cls.hf, 2000)

    def test_exact_count_and_placement(self):
        S, t = self.S, self.trees
        self.assertEqual(len(t), 2000)
        lake, _ = S.lake_mask(t[:, 0], t[:, 2])
        self.assertTrue(np.all(lake < 0.02))
        self.assertTrue(np.all(np.hypot(t[:, 0] - S.CAMP[0], t[:, 2] - S.CAMP[1]) > 17.0))
        self.assertTrue(np.all(np.abs(t[:, [0, 2]]) < S.HALF))
        # trees stand on the ground
        self.assertTrue(np.allclose(t[:, 1], self.hf.sample(t[:, 0], t[:, 2]) - 0.15, atol=1e-3))

    def test_ground_cover_avoids_lake_and_fire(self):
        S = self.S
        g = S.scatter_ground(self.hf, self.trees, 3000)
        lake, _ = S.lake_mask(g[:, 0], g[:, 2])
        self.assertTrue(np.all(lake < 0.01))
        self.assertTrue(np.all(np.hypot(g[:, 0] - S.CAMP[0], g[:, 2] - S.CAMP[1]) > 6.0))

    def test_reeds_grow_in_shallow_water(self):
        r = self.S.scatter_reeds(self.hf, 300)
        self.assertGreater(len(r), 50)
        self.assertTrue(np.all((r[:, 1] < 0.0) & (r[:, 1] > -0.95)))

    def test_far_trees_are_outside_the_playable_square(self):
        f = self.S.scatter_far_trees(500)
        self.assertEqual(len(f), 500)
        self.assertTrue(np.all(np.maximum(np.abs(f[:, 0]), np.abs(f[:, 2])) > self.S.HALF))


class CullingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = _scene()

    def test_frustum_keeps_front_and_drops_back(self):
        vp = _perspective(60, 16 / 9, 0.15, 2600) @ _look((0, 2, 0), (0, 2, -10))
        planes = self.S.frustum_planes(vp)
        c = np.array([[0, 2, -20], [0, 2, 20], [500, 2, -20], [0, 2, -3000]], float)
        vis = self.S.sphere_visible(planes, c, np.full(4, 1.0))
        self.assertEqual(list(vis), [True, False, False, False])
        # a big sphere just outside the side plane still counts (no popping at the screen edge)
        self.assertTrue(self.S.sphere_visible(planes, np.array([[25.0, 2, -20]]), np.array([10.0]))[0])

    def test_lod_split_is_a_partition_of_the_visible_set(self):
        S = self.S
        hf = S.Heightfield()
        trees = S.scatter_trees(hf, 2000)
        eye = np.array([-100.0, 16.0, -26.0])
        vp = _perspective(60, 16 / 9, 0.15, 2600) @ _look(eye, (-90, 16, 0))
        planes = S.frustum_planes(vp)
        l0, l1, imp = S.split_lods(trees, eye, planes, (24.0, 65.0), 210.0)
        c = trees[:, :3].astype(float).copy()
        c[:, 1] += trees[:, 3] * 0.5
        r = trees[:, 3].astype(float) * 0.6
        d = np.hypot(c[:, 0] - eye[0], c[:, 2] - eye[2])
        expect = S.sphere_visible(planes, c, r) & (d < 210.0 + r)
        self.assertEqual(len(l0) + len(l1) + len(imp), int(expect.sum()))
        for arr, lo, hi in ((l0, 0, 24), (l1, 24, 65), (imp, 65, 1e9)):
            dd = np.hypot(arr[:, 0] - eye[0], arr[:, 2] - eye[2])
            # the split uses the sphere centre, which only differs from the base in y
            self.assertTrue(np.all((dd >= lo) & (dd < hi)))


class MeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S = _scene()

    def test_lods_get_cheaper(self):
        S = self.S
        lod0 = S.pine_mesh(layers=9, segs=22, trunk_segs=8, mid=True)
        lod1 = S.pine_mesh(layers=5, segs=10, trunk_segs=6, mid=False)
        imp = S.impostor_quads()
        self.assertGreater(len(lod0), 4 * len(lod1))
        self.assertGreater(len(lod1), 4 * len(imp))
        self.assertEqual(len(imp) // 3, 8)                     # two crossed quads, both sides

    def test_mesh_rows_are_sane(self):
        S = self.S
        for mesh in (S.pine_mesh(), S.dead_tree_mesh(), S.rock_mesh(1), S.log_mesh(), S.card_mesh(3),
                     S.tent_mesh(), S.impostor_quads()):
            self.assertEqual(mesh.shape[1], 8)
            self.assertEqual(len(mesh) % 3, 0)
            self.assertTrue(np.all(np.isfinite(mesh)))
            n = np.linalg.norm(mesh[:, 3:6], axis=1)        # cards tilt normals up on purpose; shaders normalise
            self.assertTrue(np.all((n > 0.99) & (n < 1.1)))

    def test_unit_pine_fits_its_impostor_card(self):
        p = self.S.pine_mesh()
        self.assertLessEqual(float(np.abs(p[:, [0, 2]]).max()), 0.28)   # the baked card spans +-0.28
        self.assertLessEqual(float(p[:, 1].max()), 1.0)
        self.assertGreaterEqual(float(p[:, 1].min()), -0.06)


if __name__ == "__main__":
    unittest.main()
