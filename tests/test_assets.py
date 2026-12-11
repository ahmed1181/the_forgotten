"""Asset files: texture override loader, .obj model loader, imported sounds, and the credits list."""
import os
import re
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game import models, textures                         # noqa: E402
from game.world import _rot                               # noqa: E402

CUBE_OBJ = """# unit cube, quads
o Box
v 0 0 0
v 1 0 0
v 1 1 0
v 0 1 0
v 0 0 1
v 1 0 1
v 1 1 1
v 0 1 1
vn 0 0 -1
f 1//1 4//1 3//1 2//1
f 5 6 7 8
f 1 2 6 5
f 4 8 7 3
o Lid
v 0 2 0
v 1 2 0
v 0 2 1
f -3 -1 -2
"""


class ObjLoaderTest(unittest.TestCase):
    def test_parse_triangulates_and_splits_objects(self):
        parts = models.parse_obj(CUBE_OBJ)
        self.assertEqual(set(parts), {"Box", "Lid"})
        self.assertEqual(parts["Box"].shape, (4 * 2 * 3, 6))         # 4 quads -> 8 triangles
        self.assertEqual(parts["Lid"].shape, (3, 6))                 # negative indices work
        np.testing.assert_allclose(parts["Box"][0, 3:], (0, 0, -1))   # given normal kept
        # face without normals gets the computed face normal (unit length)
        n = parts["Box"][6, 3:]
        self.assertAlmostEqual(float(np.linalg.norm(n)), 1.0, places=5)

    def test_place_matches_furniture_rotation(self):
        tris = np.array([[0.3, 0.1, -0.2, 1.0, 0.0, 0.0]], np.float32)
        for rot in range(4):
            out = models.place(tris, rot, (10.0, 2.0, 5.0), (1, 1, 1))
            rx, rz = _rot(rot, 0.3, -0.2)
            nx, nz = _rot(rot, 1.0, 0.0)
            np.testing.assert_allclose(out[0, :3], (10 + rx, 2.1, 5 + rz), atol=1e-6)
            np.testing.assert_allclose(out[0, 3:6], (nx, 0.0, nz), atol=1e-6)

    def test_lantern_model_if_present(self):
        meshes = models.model_meshes("lantern")
        if meshes is None:
            self.skipTest("assets/models/lantern.obj not installed")
        mats = {m for m, _, _ in meshes}
        self.assertIn("glow", mats)
        allv = np.concatenate([t for _, _, t in meshes])
        height = allv[:, 1].max() - allv[:, 1].min()
        self.assertTrue(0.2 < height < 0.6, height)                  # a real-size lantern
        self.assertAlmostEqual(float(allv[:, 1].min()), 0.0, places=3)

    def test_missing_model_falls_back_to_boxes(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(models.model_meshes("lantern", directory=d))
        os.environ["FORGOTTEN_NO_MODELS"] = "1"
        try:
            from game.furniture import lantern
            self.assertTrue(lantern().boxes)
            self.assertFalse(lantern().meshes)
        finally:
            del os.environ["FORGOTTEN_NO_MODELS"]


class ModelFeaturesTest(unittest.TestCase):
    def test_usemtl_parts_and_lookup(self):
        parts = models.parse_obj("o Thing\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl wood\nf 1 2 3\nusemtl metal\nf 1 3 2\n")
        self.assertEqual(set(parts), {"Thing|wood", "Thing|metal"})
        table = {"metal": ("metal", (1, 1, 1)), "Thing": ("wall", (2, 2, 2))}
        self.assertEqual(models._look(table, "Thing|metal", None)[0], "wall")      # object name wins
        self.assertEqual(models._look({"metal": 1}, "Thing|metal", None), 1)

    def test_furniture_model_fills_its_box(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "box.obj"), "w") as f:
                f.write(CUBE_OBJ.replace("o Lid", "o Box2").replace("v 0 2 0", "v 0 0.5 0")
                        .replace("v 1 2 0", "v 1 0.5 0").replace("v 0 2 1", "v 0 0.5 1"))
            m = models.furniture_model("box", (0.5, 0.8, 2.0), {"*": ("wood", (1, 1, 1))}, directory=d)
            v = np.concatenate([t for _, _, t in m])
            np.testing.assert_allclose(v[:, :3].min(0), (-0.25, 0.0, -1.0), atol=1e-5)
            np.testing.assert_allclose(v[:, :3].max(0), (0.25, 0.8, 1.0), atol=1e-5)
            np.testing.assert_allclose(np.linalg.norm(v[:, 3:], axis=1), 1.0, atol=1e-5)

    def test_furniture_uses_models_and_keeps_collision(self):
        from game import furniture
        if not os.path.exists(os.path.join(models.FURNITURE_DIR, "chair.obj")):
            self.skipTest("furniture models not installed")
        chair = furniture.chair()
        self.assertTrue(chair.meshes)
        self.assertEqual((chair.foot, chair.height), ((0.45, 0.45), 0.95))
        v = np.concatenate([t for _, _, t in chair.meshes])
        self.assertLessEqual(float(np.abs(v[:, 0]).max()), 0.2251)
        # its backrest must be at the back (-z), like the box chair
        top = v[v[:, 1] > 0.7]
        self.assertLess(float(top[:, 2].mean()), 0.0)
        for kind in ("bed", "wardrobe"):                          # hiding places keep their boxes
            self.assertTrue(furniture.build_piece(kind).boxes)


class PeopleTest(unittest.TestCase):
    def setUp(self):
        from game import people
        if not people.available():
            self.skipTest("person model not installed")
        self.people = people

    def test_every_triangle_has_one_limb(self):
        split = self.people.split()
        total = sum(len(t) for roles in split.values() for t in roles.values())
        parts = models.load_obj(os.path.join(models.MODEL_DIR, "person.obj"))
        self.assertEqual(total, sum(len(t) for t in parts.values()))
        for seg in ("head", "torso", "arm_l", "arm_r", "thigh_l", "shin_r"):
            self.assertTrue(split[seg], seg)
        # the head is on top, the shins at the bottom, the left arm on the -x side
        y = lambda s: np.concatenate(list(split[s].values()))[:, 1].mean()
        self.assertGreater(y("head"), y("torso"))
        self.assertLess(y("shin_l"), y("thigh_l"))
        self.assertLess(np.concatenate(list(split["arm_l"].values()))[:, 0].mean(), 0)

    def test_neutral_pose_does_not_move_anything(self):
        from game.mathutil import translate
        m = self.people.transforms(translate(0, 0, 0), {})
        for seg, mat in m.items():
            np.testing.assert_allclose(mat, np.identity(4), atol=1e-6, err_msg=seg)

    def test_sitting_victim_stays_on_the_floor(self):
        meshes = self.people.static_meshes(self.people.victim_outfit((1, 0, 0), (0, 0, 1)), self.people.SITTING,
                                           offset=(0.0, -0.40, -0.05))
        v = np.concatenate([t for _, _, t in meshes])
        self.assertGreater(float(v[:, 1].min()), -0.08)
        self.assertLess(float(v[:, 1].max()), 1.45)
        from game import textures
        for mat, _, _ in meshes:                                 # batched static mesh: world-mapped materials only
            self.assertEqual(textures.MATERIALS[mat]["mode"], 0, mat)

    def test_killer_uses_model_and_falls_back(self):
        from game.killer import Killer
        from types import SimpleNamespace
        fig = SimpleNamespace(x=1.0, z=2.0, foot_y=0.0, yaw=0.3, state="attack", anim=0.5, moving=True,
                              knocked=False, down_t=0.0, stun=0.0, attack_t=0.2, attack_hit=False, peer=0.0)
        parts = Killer.render_parts(fig)
        self.assertTrue(any("mesh" in p for p in parts))
        self.assertTrue(all(p.get("owner") == "killer" for p in parts))
        from game import models as fresh                          # (other tests may re-import the game package)
        self.assertTrue(all(k in fresh.MESHES for k in (p["mesh"] for p in parts if "mesh" in p)))
        os.environ["FORGOTTEN_NO_MODELS"] = "1"
        try:
            self.assertFalse(any("mesh" in p for p in Killer.render_parts(fig)))
        finally:
            del os.environ["FORGOTTEN_NO_MODELS"]


class TextureLoaderTest(unittest.TestCase):
    def setUp(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("Pillow not installed")

    def test_file_overrides_material_and_flips_rows(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            img = np.zeros((8, 8, 3), np.uint8)
            img[0] = (255, 0, 0)                                      # top row red
            Image.fromarray(img).save(os.path.join(d, "brick.png"))
            with open(os.path.join(d, "textures.json"), "w") as f:
                f.write('{"brick": {"tex_scale": 1.25, "mode": 3}}')
            out = textures.build_material_images(d)
            albedo, normal, cfg = out["brick"]
            self.assertEqual(albedo.shape, (8, 8, 3))
            self.assertEqual(tuple(albedo[-1, 0]), (255, 0, 0))     # top of the picture = last row (v = 1)
            self.assertEqual(cfg["tex_scale"], 1.25)
            self.assertEqual(cfg["mode"], 0)                         # only safe keys can be overridden
            self.assertEqual(normal.shape, (4, 4, 3))                # no normal file -> flat
            self.assertNotIn("file", out["wall"][2])                 # others stay generated

    def test_env_switch_disables_files(self):
        os.environ["FORGOTTEN_NO_TEXTURES"] = "1"
        try:
            self.assertEqual(textures.texture_files(), {})
        finally:
            del os.environ["FORGOTTEN_NO_TEXTURES"]

    def test_broken_file_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "tile.jpg"), "wb") as f:
                f.write(b"not an image")
            out = textures.build_material_images(d)
            self.assertNotIn("file", out["tile"][2])
            self.assertEqual(out["tile"][0].shape[:2], (256, 256))


class ImportToolTest(unittest.TestCase):
    def test_loop_crossfade_and_normalise(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import import_assets as tool
        rate = 1000
        a = np.random.default_rng(1).normal(0, 0.1, (rate * 10, 2)).astype(np.float32)
        out, r = tool.process_sound(a, rate, dict(start=1.0, end=9.0, loop=2.0, rms=0.05, mono=True, rate=500))
        self.assertEqual(r, 500)
        self.assertEqual(out.ndim, 1)
        self.assertEqual(len(out), (8 - 2) * 500)                    # loop removes one cross-fade length
        self.assertAlmostEqual(float(np.sqrt(np.mean(out ** 2))), 0.05, places=3)
        shot, _ = tool.process_sound(a, rate, dict(end=1.0, fade=0.2, peak=0.8))
        self.assertAlmostEqual(float(np.abs(shot).max()), 0.8, places=4)
        self.assertLess(abs(float(shot[-1, 0])), 1e-3)               # faded out

    def test_split_steps_finds_each_footstep(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import import_assets as tool
        rate = 8000
        a = np.random.default_rng(2).normal(0, 0.002, (rate * 4, 2)).astype(np.float32)
        hits = (0.3, 1.1, 1.9, 2.7)
        for k, t in enumerate(hits):                                # four thumps, the second the quietest
            i = int(t * rate)
            a[i:i + 800] += (0.2 if k == 1 else 0.8) * np.exp(-np.arange(800) / 150.0)[:, None]
        clips = tool.split_steps(a, rate, 3)
        self.assertEqual(len(clips), 3)                             # the 3 loudest, in time order
        starts = [float(np.argmax(np.abs(c[:, 0]))) for c in clips]
        self.assertTrue(all(s < 0.05 * rate for s in starts))      # each clip starts at its step


EXTRACTED = {"kenney_furniture": "kenney_furniturePack.zip", "LowPolyDude": "LowPolyDude.zip",
             "psx_cars": "psx_style_cars_by_ggbot_august2023.zip", "suburb": "suburb_assets_pt1.zip",
             "ual": "universal_animation_librarystandard.zip", "corrado": "corrado_car_rohezal.zip",
             "suitcase": "suitcase_loafbrr.zip", "kenney_food": "kenney_food-kit.zip"}
POLYHAVEN_DATA = (".gltf", ".bin", ".json", ".jpg", ".png")       # Poly Haven API downloads: plain data


class CreditsTest(unittest.TestCase):
    def test_every_downloaded_file_is_credited(self):
        incoming = os.path.join(ROOT, "assets", "_incoming")
        credits_path = os.path.join(ROOT, "assets", "CREDITS.md")
        if not os.path.isdir(incoming):
            self.skipTest("no downloaded assets")
        with open(credits_path, encoding="utf-8") as f:
            credits = f.read()
        for dirpath, _, files in os.walk(incoming):
            rel = os.path.relpath(dirpath, incoming).replace("\\", "/").split("/")
            zip_name = next((EXTRACTED[p] for p in rel if p in EXTRACTED), None)
            for fn in files:
                if rel[0] == "polyhaven" and len(rel) >= 3:   # polyhaven/<models|textures>/<asset id>/...
                    self.assertIn(f"https://polyhaven.com/a/{rel[2]}", credits, fn)
                elif zip_name:                                # extracted from a credited zip
                    self.assertIn(zip_name, credits, fn)
                elif fn.endswith(("_diff_1k.jpg", "_nor_gl_1k.jpg")):
                    key = re.sub(r"_(diff|nor_gl)_1k\.jpg$", "", fn)
                    self.assertIn(f"https://polyhaven.com/a/{key}", credits, fn)
                else:
                    self.assertIn(fn, credits, fn)

    def test_only_safe_file_types_downloaded(self):
        incoming = os.path.join(ROOT, "assets", "_incoming")
        for dirpath, _, files in os.walk(incoming):
            parts = dirpath.replace("\\", "/").split("/")
            extracted = any(p in EXTRACTED for p in parts)
            for fn in files:
                ok = (".png", ".jpg", ".wav", ".ogg", ".obj", ".glb", ".zip")
                if extracted:
                    ok += (".mtl", ".txt", ".gltf")            # plain-text colour names, licence, glTF JSON
                if "polyhaven" in parts:
                    ok += POLYHAVEN_DATA
                if "characters" in parts:                      # rigged people: FBX only to convert
                    ok += (".fbx",)                            # (tools/import_fbx_character.py)
                self.assertTrue(fn.lower().endswith(ok), fn)

    def test_zips_pass_the_safety_check(self):
        zips = os.path.join(ROOT, "assets", "_incoming", "zips")
        if not os.path.isdir(zips):
            self.skipTest("no zips")
        import subprocess
        for fn in os.listdir(zips):
            out = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "check_zip.py"),
                                  os.path.join(zips, fn)], capture_output=True, text=True, timeout=60).stdout
            self.assertIn("no problems found", out, fn)

    def test_zip_check_catches_bad_archives(self):
        import subprocess
        import zipfile
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "bad.zip")
            with zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("run_me.exe", b"MZ")
                z.writestr("../escape.txt", b"x")
                z.writestr("bomb.bin", b"\0" * 5_000_000)
                z.writestr("inner.zip", b"PK")
            out = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "tools", "check_zip.py"), bad,
                                  "--extract", os.path.join(d, "out"), "txt"],
                                 capture_output=True, text=True, timeout=60).stdout
            for word in ("executable", "unsafe path", "ratio", "nested archive"):
                self.assertIn(word, out)
            self.assertFalse(os.path.exists(os.path.join(d, "out")))      # nothing extracted

    def test_imported_sounds_have_known_names(self):
        from game.audio import scan_sound_dir, default_sound_dir
        found, unknown = scan_sound_dir(default_sound_dir())
        self.assertEqual(unknown, [])


if __name__ == "__main__":
    unittest.main()
