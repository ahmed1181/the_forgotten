"""The drivable intro road, the vehicle models, the new gas station and the scarier killer."""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game import road as R                             # noqa: E402
from test_phase4 import Script, run_game               # noqa: E402


class RoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.road = R.Road()

    def test_long_winding_road(self):
        r = self.road
        self.assertGreater(r.length - R.DRIVE_START_S, 2000.0)
        turns = np.abs(np.diff(r.yaw))
        self.assertGreater(float(turns.sum()), math.radians(200))            # it really bends
        # the drive starts in your lane just north of the gas station, heading north
        x, z = r.point(R.DRIVE_START_S, R.LANE)
        self.assertAlmostEqual(x, R.LANE, places=3)
        self.assertAlmostEqual(z, -24.0, places=3)
        self.assertAlmostEqual(r.frame(R.DRIVE_START_S)[3], math.pi, places=6)
        self.assertTrue(R.DRIVE_START_S < R.TRUCK_S < R.FIGURE_S < R.LAYBY[0] < R.LAYBY[1] < r.length)

    def test_locate_is_the_inverse_of_point(self):
        r = self.road
        for s in (130.0, 640.0, 1111.0, 1777.7, 2050.0):
            for d in (-4.0, -1.75, 0.0, 1.75, 6.0):
                x, z = r.point(s, d)
                s2, d2 = r.locate(x, z, hint=s + 20.0)
                self.assertAlmostEqual(s2, s, delta=0.05)
                self.assertAlmostEqual(d2, d, delta=0.05)

    def test_layby_and_edges(self):
        r = self.road
        mid = sum(R.LAYBY) / 2
        self.assertTrue(r.in_layby(mid, 6.0))
        self.assertFalse(r.in_layby(mid, 1.75))                                # still on the road
        self.assertFalse(r.in_layby(R.LAYBY[0] - 50, 6.0))
        self.assertAlmostEqual(r.edge(mid), R.LAYBY_WIDTH)
        self.assertAlmostEqual(r.edge(R.TRUCK_S), R.SHOULDER)

    def test_road_surface_faces_up(self):
        v = self.road.strip(-R.HALF, R.HALF, 0.0, (1, 1, 1), 0, 300)
        t = v.reshape(-1, 3, 9)
        e1, e2 = t[:, 1, :3] - t[:, 0, :3], t[:, 2, :3] - t[:, 0, :3]
        self.assertTrue((np.cross(e1, e2)[:, 1] > 0).all())                    # counter-clockwise from above
        dashed = self.road.strip(-0.06, 0.06, 0.0, (1, 1, 1), 0, 300, dash=(3.0, 9.0))
        self.assertLess(len(dashed), len(v) * 0.5)

    def test_sign_letters(self):
        boxes = R.text_boxes("GAS", 0.1)
        xs = [c[0] for c, _ in boxes]
        self.assertAlmostEqual((min(xs) + max(xs)) / 2, 0.0, delta=0.1)       # centred
        self.assertTrue(all(abs(c[1]) < 0.36 for c, _ in boxes))
        box = R.oriented_box((1, 2, 3), (2, 1, 0.5), math.pi / 2, (1, 1, 1))
        np.testing.assert_allclose(box[:, :3].mean(0), (1, 2, 3), atol=1e-5)
        np.testing.assert_allclose(box[:, 0].max() - box[:, 0].min(), 0.5, atol=1e-5)   # turned 90 degrees


class VehicleTests(unittest.TestCase):
    def setUp(self):
        from game import vehicles
        self.v = vehicles
        if self.v.fitted("car") is None:
            self.skipTest("car model not installed")

    def test_car_fills_its_collision_box(self):
        w, h, l = self.v.size("car")
        self.assertAlmostEqual(w, 1.8, places=3)
        self.assertAlmostEqual(l, 4.3, places=3)
        self.assertLess(h, 1.46)
        t = self.v.fitted("car")
        self.assertEqual(t.shape[1], 8)
        self.assertTrue(np.isfinite(t).all())
        if float(t[:, 6:].min()) < -0.01 or float(t[:, 6:].max()) > 1.01:    # texture coordinates that wrap
            from game import textures                                         # need a repeating texture
            self.assertTrue(textures.MATERIALS["car_paint"].get("smooth"))
        # the front (+z) is the low bonnet, the roof is in the middle
        c = t[:, :3]
        self.assertLess(c[c[:, 2] > 1.8][:, 1].max(), 1.0)
        self.assertGreater(c[np.abs(c[:, 2]) < 0.3][:, 1].max(), 1.3)

    def test_open_hood_removes_the_bonnet(self):
        closed = self.v.mesh_key("car")
        opened = self.v.mesh_key("car", hood_open=True)
        from game import models
        self.assertLess(len(models.MESHES[opened]), len(models.MESHES[closed]))

    def test_car_objects_model_and_fallback(self):
        from game.mathutil import translate
        objs = self.v.car_objects(translate(0, 0, 0), hood_open=True, lights=True)
        self.assertTrue(any(o.get("mesh") == "vehicle/car/hood_open" for o in objs))
        self.assertTrue(any(o["material"] == "leather" for o in objs))          # seats
        os.environ["FORGOTTEN_NO_MODELS"] = "1"
        try:
            boxes = self.v.car_objects(translate(0, 0, 0))
            self.assertFalse(any("mesh" in o for o in boxes))
            self.assertGreater(len(boxes), 20)                                # the old all-box car
        finally:
            del os.environ["FORGOTTEN_NO_MODELS"]

    def test_inner_shell_seen_from_the_drivers_seat(self):
        key = self.v.inner_mesh_key("car")
        if key is None:
            self.skipTest("no car texture")
        from game import models
        inner, outer = models.MESHES[key], models.MESHES[self.v.mesh_key("car")]
        inner, outer = np.asarray(inner), np.asarray(outer)
        self.assertLess(len(inner), len(outer))                              # the windows are left out
        self.assertGreater(len(inner), len(outer) // 8)                     # (the PSX car is mostly trim and glass)
        c = inner[:, :3]
        roof = (np.abs(c[:, 2]) < 0.5) & (c[:, 1] > 1.3)
        self.assertTrue(roof.any())
        self.assertLess(float(inner[roof, 4].mean()), 0.0)                  # roof faces point down, inwards

    def test_truck_and_wreck(self):
        self.assertGreater(self.v.size("truck")[1], 2.5)
        self.assertIsNotNone(self.v.fitted("wreck"))


class KillerLookTests(unittest.TestCase):
    def test_long_arms_and_tilted_head(self):
        from game import people
        from game.mathutil import translate
        m0 = people.transforms(translate(0, 0, 0), {})
        m1 = people.transforms(translate(0, 0, 0), dict(arm_len=1.2, tilt=0.3))
        hand = np.array([0.36, 0.80, 0.0, 1.0])
        self.assertLess((m1["arm_r"] @ hand)[1], (m0["arm_r"] @ hand)[1] - 0.1)  # the hand hangs lower
        top = np.array([0.0, 1.8, 0.0, 1.0])
        self.assertGreater(abs((m1["head"] @ top)[0]), 0.05)                      # the head leans sideways

    def test_sack_mask_and_cleaver(self):
        from game import people
        if not people.available():
            self.skipTest("person model not installed")
        from types import SimpleNamespace
        from game.killer import Killer
        fig = SimpleNamespace(x=0.0, z=0.0, foot_y=0.0, yaw=0.0, state="pause", anim=0.0, moving=False,
                              knocked=False, down_t=0.0, stun=0.0, attack_t=0.0, attack_hit=False, peer=0.0)
        parts = Killer.render_parts(fig)
        mats = [p["material"] for p in parts]
        self.assertGreaterEqual(mats.count("burlap"), 3)
        self.assertIn("metal", mats)
        self.assertGreater(max(p["model"][:3, 3][1] for p in parts), 1.9)       # over two metres


class DriveGameTests(unittest.TestCase):
    def _drive(self, frames, setup, each=None):
        s = Script()
        s.press("ENTER")
        log = {}

        def start(fk, g):
            g.dialogue.skip_all()
            setup(g.intro)
            fk.press("W")
        s.at(start, 1)
        for _ in range(frames):
            def step(fk, g):
                it = g.intro
                if g.state != "intro":
                    return
                a = it.lane_assist()
                for k in ("A", "D"):
                    fk.release(k)
                if a > 0.15:
                    fk.press("D")
                elif a < -0.15:
                    fk.press("A")
                if each:
                    each(it, log)
            s.at(step, 1)
        game, _, gl = run_game(s.f + 2, s.table, story=True)
        return game, log, gl

    def test_you_drive_the_car_down_the_road(self):
        def setup(it):
            it.task = "leave"
            it._act("car")

        def each(it, log):
            log.setdefault("d", []).append(it.car.d)
            log["s"] = it.car.s
            log["v"] = max(log.get("v", 0.0), it.car.speed)
        game, log, gl = self._drive(360, setup, each)
        self.assertEqual(game.intro.step, "drive")
        self.assertGreater(log["s"], R.DRIVE_START_S + 30)                      # it moved forward
        self.assertGreater(log["v"], 8.0)
        self.assertLess(max(abs(d - R.LANE) for d in log["d"]), 1.5)            # and stayed in its lane
        self.assertEqual(gl.uniform_errors, [])

    def test_truck_comes_and_goes(self):
        def setup(it):
            it.task = "leave"
            it._act("car")
            it.car.s, it.car.d = R.TRUCK_S - 205, R.LANE
            it.car.x, it.car.z, it.car.yaw = it._pose_at(it.car.s, it.car.d)
            it.car.speed = 20.0

        def each(it, log):
            if it.truck is not None:
                log["truck"] = True
                gap = it.truck.s - it.car.s
                log["closest"] = min(log.get("closest", 99.0),
                                     math.hypot(gap, it.truck.d - it.car.d) if abs(gap) < 5 else 99.0)
        game, log, _ = self._drive(640, setup, each)
        self.assertTrue(log.get("truck"))
        self.assertIn("truck", game.intro.events)
        self.assertGreater(log.get("closest", 99.0), 2.0)                       # no crash
        self.assertIsNone(game.intro.truck)                                     # it drove off behind you

    def test_rest_area_stop_leads_to_the_knocking(self):
        def setup(it):
            it.task = "leave"
            it._act("car")
            it.skip_drive()
        game, _, _ = self._drive(330, setup)
        self.assertIn(game.intro.step, ("parked", "smash", "done"))

    def test_driving_past_the_rest_area_still_ends_in_sleep(self):
        def setup(it):
            it.task = "leave"
            it._act("car")
            it.car.s, it.car.d = R.LAYBY[1] + 95, R.LANE
            it.car.x, it.car.z, it.car.yaw = it._pose_at(it.car.s, it.car.d)
            it.car.speed = 15.0
        game, _, _ = self._drive(330, setup)
        self.assertIn(game.intro.step, ("sleep", "parked"))


if __name__ == "__main__":
    unittest.main()
