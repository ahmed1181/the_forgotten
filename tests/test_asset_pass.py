"""Episode 3 asset pass (docs/ASSET_PLAN.md): ground decals, dressing props, the night sky, the torch."""
import math
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import fakes  # noqa: E402


def _with_env(env, fn):
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        return fn()
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _level():
    fakes.install(1, {}, legacy=False)
    from game.campfire import world as W
    return W.CampWorld().level


class Decals(unittest.TestCase):
    def test_ash_ring_and_shore_sand(self):
        lv = _level()
        from game.campfire import layout as L
        kind = np.floor(lv.kit[:, 6] + 0.5)
        ash = lv.kit[kind == 27]
        sand = lv.kit[kind == 28]
        self.assertGreater(len(ash), 300)
        self.assertGreater(len(sand), 300)
        # the ash lies round the fire pit, just above the ground, with its mask fading to the rim
        d = np.hypot(ash[:, 0] - L.CAMP[0], ash[:, 2] - L.CAMP[1])
        self.assertLess(d.max(), 2.6)
        gy = lv.hf.sample(ash[:, 0], ash[:, 2])
        self.assertTrue(np.all(np.abs(ash[:, 1] - gy - 0.025) < 0.02))
        self.assertTrue(np.all((ash[:, 7] >= 0.0) & (ash[:, 7] <= 1.0)))
        # decal triangles face up (they are seen from above)
        tri = ash[:, :3].reshape(-1, 3, 3)
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        self.assertTrue(np.all(n[:, 1] > 0))
        # the sand hugs the lake: every vertex is near the lake's ellipse, never far up a hill
        lx, lz = L.LAKE_C
        ax, az = L.LAKE_R
        e = np.hypot((sand[:, 0] - lx) / ax, (sand[:, 2] - lz) / az)
        self.assertTrue(np.all((e > 0.7) & (e < 1.65)))
        self.assertLess(float(sand[:, 1].max()), 4.0)


class Dressing(unittest.TestCase):
    NEW = ("wooden_bucket_01", "medical_box", "vintage_lighter", "hatchet", "folding_wooden_stool",
           "fern_02", "shrub_03", "rock_moss_set_01", "dead_tree_trunk", "tree_stump_02")

    def test_new_props_are_placed_with_colliders(self):
        lv = _level()
        placed = {m[0] for m in lv.models}
        for name in self.NEW:
            self.assertIn(name, placed, name)
        for m in lv.models:
            self.assertIn(len(m), (6, 7))
        hatchet = [m for m in lv.models if m[0] == "hatchet"][0]
        self.assertAlmostEqual(hatchet[6], math.pi / 2)          # lying flat on the ground
        # the rock cluster blocks you: some collider circles sit inside it
        rock = [m for m in lv.models if m[0] == "rock_moss_set_01"][0]
        self.assertTrue(any(math.hypot(x - rock[1], z - rock[3]) < 2.5 for x, z, r in lv.circles))

    def test_missing_models_leave_the_old_camp(self):
        lv = _with_env({"FORGOTTEN_NO_MODELS": "1"}, _level)
        names = {m[0] for m in lv.models}
        for name in self.NEW:
            self.assertNotIn(name, names)
        # the decals are not models: they stay
        kind = np.floor(lv.kit[:, 6] + 0.5)
        self.assertTrue(np.any(kind == 27))


class SkyAndTorch(unittest.TestCase):
    def _game(self):
        fglfw, fgl = fakes.install(1_000_000, {}, legacy=False)
        from game.game import Game
        g = Game()
        g.start_episode("campfire", 1)
        return fglfw, fgl, g

    def _frames(self, fglfw, g, n=3):
        for _ in range(n):
            fglfw.poll_events()
            g.input.update()
            g.update(1 / 60)
            g.render()
            fglfw.frame += 1

    def test_star_photo_or_procedural_fallback(self):
        fglfw, fgl, g = self._game()
        self._frames(fglfw, g)
        r = g.campfire.renderer
        have = os.path.exists(os.path.join(os.path.dirname(HERE), "assets", "textures", "ep3_stars.jpg"))
        self.assertEqual(r.stars_on, have)
        self.assertEqual(fgl.uniform_errors, [])

        def no_tex():
            f2, gl2, g2 = self._game()
            self._frames(f2, g2)
            self.assertFalse(g2.campfire.renderer.stars_on)
            self.assertEqual(gl2.uniform_errors, [])
        _with_env({"FORGOTTEN_NO_TEXTURES": "1"}, no_tex)

    def test_torch_in_hand_follows_the_beam(self):
        fglfw, fgl, g = self._game()
        self._frames(fglfw, g)
        ep = g.campfire
        if not ep.torch_model:
            self.skipTest("small_plastic_torch model not imported")
        from game.campfire.render import View  # noqa: F401
        ep.reset_scene()                              # no drive, no script: just you and the torch
        ep.script, ep.fade, ep.fade_target = None, 0.0, 0.0
        ep.light = "flash"
        captured = {}
        orig = ep.renderer.render

        def spy(view, *a):
            captured["models"] = list(view.models)
            return orig(view, *a)
        ep.renderer.render = spy
        self._frames(fglfw, g, 2)
        torch = [m for m in captured.get("models", []) if m[0] == "small_plastic_torch"]
        self.assertEqual(len(torch), 1)
        t = torch[0]
        eye = ep.player.eye() if callable(getattr(ep.player, "eye", None)) else None
        if eye is not None:
            self.assertLess(math.dist(eye, t[1:4]), 0.6)        # in your hand, not somewhere else
        self.assertEqual(len(t), 8)
        ep.light = "off"
        self._frames(fglfw, g, 2)
        self.assertFalse(any(m[0] == "small_plastic_torch" for m in captured["models"]))


if __name__ == "__main__":
    unittest.main()
