"""Episode 3 tents (game/campfire/tents.py): meshes, door states, sway weights, and the story driving
the doors and lanterns."""
import math
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402


class TentMeshes(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire import tents
        self.T = tents

    def test_bodies_are_sane_and_in_budget(self):
        T = self.T
        for k in T.KINDS:
            b = T.body(k)
            self.assertTrue(np.isfinite(b).all(), k)
            n = T.triangle_count(k)
            self.assertGreater(n, 3000, k)                 # not a box: a real hero prop
            self.assertLess(n, 20000, k)                   # the brief's hero budget
            lo, hi = b[:, :3].min(0), b[:, :3].max(0)
            self.assertGreater(hi[1], 1.1)                 # you can sit up in it
            self.assertLess(hi[1], 1.6)
            self.assertGreater(lo[1], -0.1)                # stakes only just into the ground
            frac = b[:, 6] - np.floor(b[:, 6] + 0.5)
            self.assertTrue(((frac >= 0.0) & (frac < 0.41)).all(), k)       # sway rides in the fraction
            self.assertGreater(frac.max(), 0.2)            # the fabric does sway
            kinds = set(np.floor(b[:, 6] + 0.5).astype(int))
            for part in (k, T.POLE, T.CORD, T.FLOOR, T.MAT, T.GLASS):
                self.assertIn(part, kinds, (k, part))

    def test_windings_face_their_normals(self):
        for k in self.T.KINDS:
            for rows in (self.T.body(k), self.T.door(k, 0.0), self.T.door(k, 1.0)):
                P = rows[:, :3].reshape(-1, 3, 3).astype(np.float64)
                N = rows[:, 3:6].reshape(-1, 3, 3).sum(1)
                fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
                big = np.linalg.norm(fn, axis=1) > 1e-7
                self.assertGreater(((fn * N).sum(1)[big] > 0).mean(), 0.995, k)

    def test_door_opens_and_stays_finite(self):
        T = self.T
        for k in T.KINDS:
            shut, slit, rolled = T.door(k, 0.0), T.door(k, 0.25), T.door(k, 1.0)
            for d in (shut, slit, rolled):
                self.assertTrue(np.isfinite(d).all())
            self.assertGreater(np.abs(shut[:, :3] - slit[:, :3]).max(), 0.03)      # the slit is real
            self.assertGreater(np.abs(shut[:, :3] - rolled[:, :3]).max(), 0.3)     # out of the way
            self.assertEqual(T.door_level(0.0), 0)
            self.assertEqual(T.door_level(1.0), T.DOOR_LEVELS - 1)

    def test_the_inside_stays_inside(self):
        """Nothing in the tent (bag, mat, pack, lantern) pokes through the fabric."""
        T = self.T
        inside = (T.BAG_RED, T.BAG_BLUE, T.MAT, T.PACK, T.GLASS)
        for k in T.KINDS:
            b = T.body(k)
            kinds = np.floor(b[:, 6] + 0.5).astype(int)
            P = b[np.isin(kinds, inside), :3].astype(np.float64)
            self.assertGreater(len(P), 100, k)
            if T.TYPE[k] == "ridge":
                hw = T.RIDGE_W / 2
                roof = T.WALL_H + (T.RIDGE_H - T.WALL_H) * (1.0 - np.abs(P[:, 0]) / hw) - 0.1   # sag allowance
                self.assertTrue((P[:, 1] < roof).all(), "something pokes through the ridge tent's roof")
                self.assertTrue((np.abs(P[:, 2]) < T.RIDGE_L / 2).all())
            else:
                inner = T._inner()
                th = np.arctan2(P[:, 0], P[:, 2])
                t = np.clip(2 / np.pi * np.arcsin(np.clip(P[:, 1] / (T.DOME_H - 0.1), 0, 1)), 0, 0.999)
                wall = inner.pos(th, t)
                r_wall = np.hypot(wall[:, 0], wall[:, 2])
                self.assertTrue((np.hypot(P[:, 0], P[:, 2]) < r_wall).all(),
                                "something pokes through the dome's inner tent")

    def test_closed_dome_door_fills_its_hole(self):
        """The shut door covers the fly's door hole: the body has no triangles in it, the door does."""
        T = self.T
        b, d = T.body(3), T.door(3, 0.0)
        mid = T._fly().pos(0.0, T.FLY_T0 + T.DOOR_H * 0.5)
        dist_b = np.linalg.norm(b[:, :3] - mid, axis=1).min()
        dist_d = np.linalg.norm(d[:, :3] - mid, axis=1).min()
        self.assertLess(dist_d, 0.06)
        self.assertGreater(dist_b, 0.15)


def tick(g, fk, dt=0.05):
    fk.poll_events()
    g.input.update()
    g.dt = dt
    g.update(dt)
    fk.frame += 1


class TentStory(unittest.TestCase):
    def test_doors_and_lanterns_follow_the_night(self):
        fglfw, fgl = fakes.install(1_000_000, {}, legacy=False)
        from game.game import Game
        g = Game()
        g.start_episode("campfire", 1)
        ep = g.campfire
        from game.campfire import story
        ep.reset_scene()
        ep.script = None
        ep.fade = ep.fade_target = 0.0
        self.assertEqual(ep.tent_doors["omar"], 1.0)
        # night 1, bedtime: you in your bag with the door half down; on night 3 a lantern burns in Tessa's tent
        story.to_bed(ep)
        ep.tent_doors.update(omar=0.0, tessa=0.0, leah=0.4)
        ep.tent_lamps["tessa"] = 1.0
        for _ in range(10):
            tick(g, fglfw)
        self.assertEqual(ep.control, "lie")
        v = ep.view(1280, 720)
        self.assertEqual(len(v.tents), 3)
        self.assertTrue(any(len(t) == 8 and t[7] > 0.9 for t in v.tents))
        self.assertTrue(v.indoors)
        self.assertGreaterEqual(len(v.lights), 1)
        story.out_of_bed(ep)
        self.assertEqual(ep.control, "walk")
        # night 1: Omar's tent comes down again before it stays up
        ep.tent_up["omar"] = 0.15
        g.render()
        self.assertEqual(fgl.uniform_errors, [])


if __name__ == "__main__":
    unittest.main()
