"""Episode 3 real character models (tools/import_fbx_character.py -> assets/models/characters/<name>/):
the converted .glb loads, has its clips and a sane skinned body, the episode uses it, and the mannequin
comes back when the model is missing. The FBX reader is checked on the source files when they exist."""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402

GLB = os.path.join(ROOT, "assets", "models", "characters", "omar", "omar.glb")
HEIGHTS = {"omar": 1.80, "tessa": 1.68, "pryce": 1.86}


def _glb(name):
    return os.path.join(ROOT, "assets", "models", "characters", name, f"{name}.glb")


class StandIn(unittest.TestCase):
    def test_the_mannequin_has_a_clip_for_everything_the_story_plays(self):
        """Without the real models (as downloaded from GitHub) "terrified" used to crash Episode 3."""
        fakes.install(1, {}, legacy=False)
        from game import characters
        if not characters.available():
            self.skipTest("no mannequin file")
        c = characters.Character("omar" if "omar" in characters.OUTFITS else next(iter(characters.OUTFITS)))
        for clip in [*characters.CLIPS, *characters.CLIP_STAND_IN, "something new"]:
            c.play(clip)
            c.update(0.05, 0.0, clip=clip)
            c.joints()


@unittest.skipUnless(os.path.exists(GLB), "Omar's model has not been converted")
class OmarModel(unittest.TestCase):
    def test_model_loads_with_clips_and_texture(self):
        for name in HEIGHTS:
            if os.path.exists(_glb(name)):
                with self.subTest(name):
                    self._check(name, HEIGHTS[name])

    def _check(self, name, height):
        fakes.install(1, {}, legacy=False)
        from game import characters, models
        from game.campfire.render import MAX_JOINTS
        c = characters.ModelCharacter(name, height)
        self.assertTrue(os.path.exists(c.texture))
        for clip in ("idle", "walk", "run", "sit", "crouch", "crouch_idle", "death", "hit"):
            self.assertIn(clip, c.model.clips)
        self.assertLessEqual(len(c.model.joints), MAX_JOINTS)
        data = models.SKINNED[f"model/{name}"]
        self.assertEqual(data.shape[1], 19)
        self.assertFalse(np.isnan(data).any())
        w = data[:, 13:17]
        self.assertTrue(np.allclose(w.sum(1), 1.0, atol=1e-3))
        uv = data[:, 17:19]
        self.assertTrue(np.all((uv > -0.01) & (uv < 1.01)))
        # posed (idle): standing at its height after scaling, feet on the ground, arms down (not a T-pose)
        c.update(0.5, 0.0)
        _, J = c.joints()
        jt = data[:, 9:13].astype(int)
        sk = np.einsum("nk,nkij->nij", w, J[jt])
        p = np.einsum("nij,nj->ni", sk, np.c_[data[:, :3], np.ones(len(data))])[:, :3] * c.scale
        self.assertAlmostEqual(p[:, 1].max() - p[:, 1].min(), height, delta=0.08)
        self.assertLess(abs(p[:, 1].min()), 0.06)
        self.assertLess(p[:, 0].max() - p[:, 0].min(), 0.9)
        # every clip stays finite and keeps a human-sized, upright body (a broken retarget explodes or
        # lies down: Tessa's Z-up file did both before its bind matrices were turned)
        for clip in c.model.clips:
            c.play(clip)
            c.update(0.4, 0.0, clip=clip)
            g, J = c.joints()
            self.assertTrue(np.isfinite(J).all(), clip)
            sk = np.einsum("nk,nkij->nij", w, J[jt])
            q = np.einsum("nij,nj->ni", sk, np.c_[data[:, :3], np.ones(len(data))])[:, :3] * c.scale
            size = q.max(0) - q.min(0)
            self.assertLess(size.max(), 2.4, (name, clip, size))
            if clip not in ("death", "sit", "crouch", "crouch_idle", "hit", "lift"):
                self.assertGreater(size[1], height * 0.8, (name, clip, size))
        # walk speed measured from the feet
        self.assertGreater(c.walk_speed, 1.0)
        self.assertLess(c.walk_speed, 2.2)

    def test_episode_uses_the_model_and_falls_back(self):
        fglfw, fgl = fakes.install(1_000_000, {}, legacy=False)
        from game.game import Game
        from game import characters
        g = Game()
        g.start_episode("campfire", 1)
        self.assertIsInstance(g.campfire.omar.char, characters.ModelCharacter)
        for name in ("tessa", "pryce"):
            npc = getattr(g.campfire, name)
            self.assertEqual(isinstance(npc.char, characters.ModelCharacter), os.path.exists(_glb(name)), name)
        for _ in range(3):
            fglfw.poll_events()
            g.input.update()
            g.update(1 / 60)
            g.render()
            fglfw.frame += 1
        self.assertEqual(fgl.uniform_errors, [])
        old = os.environ.get("FORGOTTEN_NO_MODELS")
        os.environ["FORGOTTEN_NO_MODELS"] = "1"
        try:
            self.assertFalse(characters.ModelCharacter.available("omar"))
        finally:
            if old is None:
                os.environ.pop("FORGOTTEN_NO_MODELS", None)
            else:
                os.environ["FORGOTTEN_NO_MODELS"] = old


SRC = os.path.join(ROOT, "assets", "_incoming", "characters", "omar", "Walking.fbx")


@unittest.skipUnless(os.path.exists(SRC), "source FBX not present")
class FbxReader(unittest.TestCase):
    def test_reads_skeleton_and_curves(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        from fbx import FbxDoc
        import import_fbx_character as I
        doc = FbxDoc(SRC)
        self.assertGreaterEqual(doc.version, 7000)
        bones = I.skeleton(doc)
        self.assertGreater(len(bones), 20)
        order = I.order_bones(bones)
        for i, n in enumerate(order):                       # parents before children
            p = bones[n].parent
            if p in bones:
                self.assertLess(order.index(p), i)
        n, tracks = I.read_clip(doc, order, True)
        self.assertGreater(n, 10)
        self.assertTrue(all(np.isfinite(t).all() for _, ts in tracks.values() for t in ts))
        # Euler helpers agree with each other
        r = np.array([[10.0, -35.0, 70.0]])
        for order_id in range(6):
            self.assertTrue(np.allclose(I.euler_matrices(r, order_id)[0], I.euler_matrix(r[0], order_id)))


class Retarget(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))

    def test_bone_maps(self):
        import import_fbx_character as I
        rp = ["rp_x_001", "rp_x_001_root", "rp_x_001_hip", "rp_x_001_spine_01", "rp_x_001_upperarm_l", "rp_x_001_CTRL"]
        can = I.canonical(rp, "rp")
        self.assertEqual(can["rp_x_001_hip"], "hip")
        self.assertEqual(can["rp_x_001_upperarm_l"], "upperarm_l")
        self.assertNotIn("rp_x_001_CTRL", can)
        self.assertNotIn("rp_x_001", can)
        self.assertEqual(I.canonical(["root", "hip", "hand_r"], "rp"), {"root": "root", "hip": "hip", "hand_r": "hand_r"})
        mx = I.canonical(["mixamorig4:Hips", "mixamorig4:LeftForeArm", "mixamorig4:RightHandIndex4"], "mixamo")
        self.assertEqual(mx, {"mixamorig4:Hips": "hip", "mixamorig4:LeftForeArm": "lowerarm_l",
                              "mixamorig4:RightHandIndex4": "index_end_r"})
        # every chain link names bones that the Mixamo map can produce
        targets = set(I._MIXAMO.values())
        for a, b in I._CHAIN.items():
            self.assertIn(a, targets)
            self.assertIn(b, targets)

    def test_rotation_between(self):
        import import_fbx_character as I
        rng = np.random.default_rng(3)
        for _ in range(20):
            a, b = rng.normal(size=3), rng.normal(size=3)
            r = I._between(a, b)
            self.assertTrue(np.allclose(r @ r.T, np.eye(3), atol=1e-9))
            self.assertAlmostEqual(np.linalg.det(r), 1.0, places=9)
            self.assertTrue(np.allclose(r @ (a / np.linalg.norm(a)), b / np.linalg.norm(b), atol=1e-9))
        r = I._between(np.array([0, 1.0, 0]), np.array([0, -1.0, 0]))         # opposite directions
        self.assertTrue(np.allclose(r @ [0, 1.0, 0], [0, -1.0, 0]))


if __name__ == "__main__":
    unittest.main()
