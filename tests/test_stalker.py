"""The man in the woods (game/stalker.py), the honest live cameras and night 5's recording."""
import math
import os
import sys
import time
import unittest
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import fakes  # noqa: E402
from test_episode1 import make_game, skip_card, spot, step, teleport, use  # noqa: E402

WINDOW_EYE = (15.8, 1.6, 1.2)                 # watering the plants in the sunroom (big windows to the north)


def yaw_front(deg):
    return np.array([math.cos(math.radians(deg)), 0.0, math.sin(math.radians(deg))])


def ctx(**kw):
    """What the episode tells him each frame (defaults: night 1, in the sunroom, nothing going on)."""
    d = dict(night=1, eye=np.array(WINDOW_EYE), front=yaw_front(90.0), level=0, room="sunroom", busy=False,
             phone=False, conds={}, drawn={"sunroom", "yard", "study", "kitchen", "living", "mainhall"}, cam=None,
             player_xz=(WINDOW_EYE[0], WINDOW_EYE[2]))
    d.update(kw)
    return SimpleNamespace(**d)


def kitchen_world(per_night=3):
    """A fresh world and the real man (night 1). Adds s.look_at_me(): the view straight at his
    visible part from the plants."""
    from game.episodes import house_sitter_layout as L
    from game.episodes import house_sitter_nights as N
    from game.stalker import Stalker
    from game.world import World
    s = Stalker(World(L), N.SIGHTINGS, per_night=per_night)
    s.reset_night(1)

    def look_at_me(eye=np.array(WINDOW_EYE)):
        vis, pts = s.visible_from(eye, 0, s.x, s.z, s.level)
        p = pts[int(np.argmax(vis))] if vis.any() else pts[0]
        to = p - eye
        return to / np.linalg.norm(to)
    s.look_at_me = look_at_me
    return s


def run(s, seconds, c, dt=1 / 60, watch=None):
    out = []
    for _ in range(int(seconds / dt)):
        before = (s.state, s.x, s.z, s.level)
        out.append(s.update(dt, c))
        if watch is not None:
            watch(before, s, c)
    return out


def place(s, opp_id, x, z, level=0, state="watch"):
    """Put him somewhere by hand (for the visibility rules). opp_id may also be an opportunity dict."""
    s.opp = s.by_id[opp_id] if isinstance(opp_id, str) else opp_id
    s.state, s.x, s.z, s.level = state, x, z, level
    s.cover, s.hide, s.state_t, s.look_t, s.tick = None, (x, z), 0.0, 0.0, 0.0
    s.duck_after = 5.0


class StalkerTests(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {})

    def test_sight_is_the_worlds_line_of_sight(self):
        from game.stalker import sight_many
        s = kitchen_world()
        rng = np.random.default_rng(3)
        a = np.array(WINDOW_EYE)
        pts = np.column_stack([rng.uniform(-25, 30, 80), rng.uniform(0.1, 2.0, 80), rng.uniform(-15, 30, 80)])
        fast = sight_many(s.w, a[None, :], pts, 0)
        slow = np.array([s.w.has_sight(a, p, 0) for p in pts])
        self.assertTrue(np.array_equal(fast, slow))
        self.assertTrue(fast.any() and not fast.all())

    def test_never_seen_through_a_wall(self):
        s = kitchen_world()
        place(s, "s_kitchen_trees", 3.5, 13.0)                # in the living room, the door shut
        c = ctx(front=s.look_at_me(), drawn={"sunroom", "yard", "living"})
        out = run(s, 3.0, c)
        self.assertNotIn("seen", out)
        self.assertEqual(int(s.vis.sum()), 0)
        self.assertNotIn("s_kitchen_trees", s.found)

    def test_never_seen_behind_a_trunk_that_covers_him(self):
        s = kitchen_world()
        eye = np.array(WINDOW_EYE)
        cands = s._candidates(s.by_id["s_kitchen_trees"], eye, yaw_front(180.0), 0)
        for ci in cands:
            fit = s.fit(s.covers[ci], eye, 0, "peek")
            if fit:
                break
        self.assertIsNotNone(fit)
        P, H = fit
        place(s, "s_kitchen_trees", *H)
        out = run(s, 3.0, ctx(front=s.look_at_me()))
        self.assertEqual(int(s.vis.sum()), 0)                 # the trunk covers every body point
        self.assertNotIn("seen", out)
        place(s, "s_kitchen_trees", *P)                       # the sliver: now it counts
        out = run(s, 1.0, ctx(front=s.look_at_me()))
        self.assertIn("seen", out)

    def test_not_seen_when_his_bucket_is_not_drawn(self):
        s = kitchen_world()
        eye = np.array(WINDOW_EYE)
        ci = next(i for i in s._candidates(s.by_id["s_kitchen_trees"], eye, yaw_front(180.0), 0)
                  if s.fit(s.covers[i], eye, 0, "peek"))
        P, _ = s.fit(s.covers[ci], eye, 0, "peek")
        place(s, "s_kitchen_trees", *P)
        out = run(s, 2.0, ctx(front=s.look_at_me(), drawn={"sunroom"}))   # the yard is not drawn
        self.assertNotIn("seen", out)
        self.assertTrue(s.vis.any())                          # (he IS in your line of sight)

    def test_hiding_spot_is_behind_the_cover_with_a_sliver_showing(self):
        s = kitchen_world()
        eye = np.array(WINDOW_EYE)
        fits = 0
        for ci in s._candidates(s.by_id["s_kitchen_trees"], eye, yaw_front(180.0), 0)[:12]:
            cov = s.covers[ci]
            fit = s.fit(cov, eye, 0, "peek")
            if fit is None:
                continue
            fits += 1
            for (x, z), lo, hi in ((fit[0], 1, 2), (fit[1], 0, 0)):
                away = np.array([cov.x - eye[0], cov.z - eye[2]])
                self.assertGreater(float(np.dot([x - cov.x, z - cov.z], away)), 0.0)     # the far side
                vis, _ = s.visible_from(eye, 0, x, z, 0)
                self.assertTrue(lo <= int(vis.sum()) <= hi, (cov.name, int(vis.sum())))
        self.assertGreaterEqual(fits, 2)

    def test_no_popping_in_or_out_of_view(self):
        """Over two minutes of looking around the sunroom, every appearance and every disappearance
        happens where no part of him can be seen."""
        s = kitchen_world()
        problems = []
        changes = []

        def watch(before, s, c):
            was, bx, bz, bl = before
            if was == "away" and s.state != "away":
                changes.append("appear")
                if s._exposed_at(s.x, s.z, s.level, c):
                    problems.append(("appeared in view", s.x, s.z))
            if was != "away" and s.state == "away":
                changes.append("vanish")
                if s._exposed_at(bx, bz, bl, c):
                    problems.append(("vanished in view", bx, bz))
        t = 0.0
        for k in range(120 * 4):
            c = ctx(front=yaw_front((k * 37) % 360))           # glance about every quarter second
            if k % 9 == 0 and s.active:
                c.front = s.look_at_me()                       # ...and now and then right at him
            run(s, 0.25, c, watch=watch)
            t += 0.25
        self.assertEqual(problems, [])
        self.assertIn("appear", changes)

    def test_duck_relocate_cooldown_and_the_nightly_limit(self):
        s = kitchen_world(per_night=2)
        run(s, 6.0, ctx(front=yaw_front(90.0)))
        self.assertIn(s.state, ("approach", "watch"))
        run(s, 3.0, ctx(front=yaw_front(90.0)))
        self.assertEqual(s.state, "watch")
        out = run(s, 0.55, ctx(front=s.look_at_me()))
        self.assertNotIn("seen", out)                         # not yet: 0.6 s
        out = run(s, 1.4, ctx(front=s.look_at_me()))
        self.assertIn("seen", out)
        self.assertIn(s.state, ("duck", "hidden"))            # looked at for 0.7-1.2 s: he ducks
        run(s, 3.0, ctx(front=yaw_front(90.0)))
        self.assertEqual(s.state, "away")                     # gone while unseen
        self.assertGreaterEqual(s.cooldown, 25.0)             # 30-90 s before he moves again
        self.assertLessEqual(s.cooldown, 90.0)
        run(s, 20.0, ctx(front=yaw_front(90.0), room="mainhall", eye=np.array([10.0, 1.6, 6.0]),
                         player_xz=(10.0, 6.0)))
        self.assertEqual(s.state, "away")
        self.assertEqual(s.counts[1], 1)
        # the driveway one can still come (the kitchen one is found) - then the night's limit stops him
        s.cooldown = 0.0
        yard = ctx(room="yard", eye=np.array([10.0, 1.6, 22.0]), front=yaw_front(-90.0), player_xz=(10.0, 22.0),
                   drawn={"yard"})
        run(s, 8.0, yard)
        self.assertEqual(s.opp["id"] if s.opp else None, "s_driveway_end")
        s._vanish(0.0)
        s.cooldown = 0.0
        run(s, 8.0, yard)
        self.assertEqual(s.state, "away")                     # 2 appearances = tonight's maximum
        s.reset_night(1)                                      # a retry of the night: he can come again
        run(s, 8.0, yard)
        self.assertNotEqual(s.state, "away")

    def test_never_under_pressure_and_backs_off_when_you_come_close(self):
        s = kitchen_world()
        run(s, 6.0, ctx(front=yaw_front(90.0)))
        self.assertNotEqual(s.state, "away")
        run(s, 1.0, ctx(front=yaw_front(90.0), busy=True))     # a chase, a talk, reading, hiding...
        self.assertEqual(s.state, "away")                     # (out of view: simply gone)
        s.cooldown = 0.0
        run(s, 8.0, ctx(front=yaw_front(90.0)))
        self.assertNotEqual(s.state, "away")
        # you walk out into the yard toward him: he leaves, he never comes at you
        near = (s.x + 2.0, s.z)
        c = ctx(room="yard", eye=np.array([near[0], 1.6, near[1]]), player_xz=near, drawn={"yard"},
                front=yaw_front(180.0))
        d0 = math.hypot(s.x - near[0], s.z - near[1])
        run(s, 1.5, c)
        self.assertTrue(s.state in ("leave", "away"))
        if s.state == "leave":
            self.assertGreater(math.hypot(s.x - near[0], s.z - near[1]), d0)

    def test_handprint_left_while_nobody_looks(self):
        s = kitchen_world()
        s.reset_night(6)
        hall = ctx(night=6, room="uphall", level=1, eye=np.array([10.0, 4.6, 6.0]), player_xz=(10.0, 6.0),
                   drawn={"uphall"})
        run(s, 5.0, hall)
        self.assertIn("s_handprint", s.marks)                 # he was there; the print stays
        self.assertEqual(s.state, "away")
        eye = np.array([2.0, 4.6, 12.05])
        bath = ctx(night=6, room="bathroom", level=1, eye=eye, player_xz=(2.0, 12.05),
                   front=(np.array([-0.03, 4.62, 12.05]) - eye) / np.linalg.norm(np.array([-0.03, 4.62, 12.05]) - eye),
                   drawn={"bathroom", "uphall"})
        out = run(s, 1.0, bath)
        self.assertIn("seen", out)
        self.assertTrue(any(b == "bathroom" for b, _ in s.objects(0.0)))

    def test_saves_found_counts_and_cooldown_and_old_saves_load(self):
        s = kitchen_world()
        s.found = {"s_kitchen_trees"}
        s.counts = {1: 2}
        s.cooldown = 41.5
        data = s.save_state()
        s2 = kitchen_world()
        s2.load(data)
        self.assertEqual(s2.found, {"s_kitchen_trees"})
        self.assertEqual(s2.counts, {1: 2})
        self.assertAlmostEqual(s2.cooldown, 41.5)
        s3 = kitchen_world()                                   # a save from before: a plain list of ids
        s3.load(None, legacy_found=["s_kitchen_trees", "nonsense"])
        self.assertEqual(s3.found, {"s_kitchen_trees"})
        s3.load({"found": 5, "counts": {"x": "y"}, "cooldown": "?"})
        self.assertEqual((s3.found, s3.counts, s3.cooldown), (set(), {}, 0.0))
        # a found one never comes back (CONTINUE): the woods stay empty
        s2.reset_night(1)
        s2.cooldown = 0.0
        run(s2, 10.0, ctx(front=yaw_front(90.0)))
        self.assertEqual(s2.state, "away")


class FootageTests(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {})
        from game.cameras import Cameras
        from game.episodes import house_sitter_layout as L
        from game.episodes import house_sitter_nights as N
        from game.world import World
        self.N = N
        self.w = World(L)
        self.c = Cameras(self.w, N.MOUNTS, N.CLIPS)

    def test_one_walk_one_clock(self):
        c = self.c
        log = c.record()
        again = [list(r) for r in c.record()]
        self.assertEqual([list(r) for r in log], again)       # deterministic
        clips = c.clips
        self.assertGreaterEqual(len(clips), 4)
        for cid, clip in clips.items():
            rows = c.in_view_times(clip["mount"])
            times = [c.log[i][0] for i in rows]
            self.assertTrue(times)
            # he is in that camera's view only inside its clip, and the clip is padded around him
            self.assertGreaterEqual(min(times), clip["start"])
            self.assertLessEqual(max(times), clip["start"] + clip["length"] + 1e-6)
        # the route goes kitchen -> hall -> upstairs -> guest room: the clips start in that order
        order = sorted(clips, key=lambda k: clips[k]["start"])
        self.assertLess(order.index("n5:kitchen"), order.index("n5:hall"))
        self.assertLess(order.index("n5:hall"), order.index("n5:upstairs"))
        self.assertEqual(order[-1], "n5:guest")
        # two cameras seeing the same moment show the same clock
        h, k = clips["n5:hall"], clips["n5:upstairs"]
        overlap = max(h["start"], k["start"]) + 0.5
        c.play("n5:hall")
        c.update(overlap - h["start"])
        a = c.clip_clock()
        c.play("n5:upstairs")
        c.update(overlap - k["start"])
        self.assertEqual(a, c.clip_clock())

    def test_replays_the_same_from_the_saved_log(self):
        from game.cameras import Cameras
        c = self.c
        c.record()
        c.carrying = 2
        c.mount("hall")
        c.mount("guest")
        c.unlocked = ["n5:hall", "n5:guest"]
        c2 = Cameras(self.w, self.N.MOUNTS, self.N.CLIPS)
        c2.load(c.state())
        self.assertEqual(c2.log, c.log)
        self.assertEqual(c2.clips, c.clips)
        self.assertEqual(c2.unlocked, ["n5:hall", "n5:guest"])
        c2.play("n5:guest")
        c2.update(c2.clips["n5:guest"]["length"] / 2)
        x, y, z, yaw, lvl, anim = c2.clip_figure()
        self.assertEqual(lvl, 1)
        self.assertTrue(c2.sees("guest", x, y + 1.2, z, lvl) or c2.sees("guest", x, y + 0.3, z, lvl))
        self.assertGreater(c2.doors_at(c2.clip_time())["up_guest"], 0.5)   # the door he opened is open


class LiveCameraTests(unittest.TestCase):
    """The night-5 feed in the real game (headless): what each feed frame really contains."""

    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.ep = self.g.episode
        g = self.g
        g.start_episode("house_sitter", 5)
        skip_card(g)
        self.ep.subs = []
        c = self.ep.cams
        c.carrying = 3
        for m in ("kitchen", "hall", "upstairs"):
            c.mount(m)
        self.frames = []
        real = g.renderer.draw_feed

        def spy(scene, w, h):
            self.frames.append(scene.draws)
            return real(scene, w, h)
        g.renderer.draw_feed = spy

    def skins(self, draws):
        ds = draws.values() if isinstance(draws, dict) else draws
        return {o["skin"] for d in ds for o in d.dynamic if "skin" in o}

    def feed(self, mid, frames=20):
        ep, c = self.ep, self.ep.cams
        c.view = c.placed_ids().index(mid)
        ep.phone_open, ep.tab, ep.feed_tex = True, 1, None
        self.frames = []
        step(self.g, self.fk, frames)
        ep.phone_open = False
        return self.frames

    def test_no_figure_unless_one_is_really_there(self):
        ep = self.ep
        ep.sight.cooldown = 1e9                               # he stays away
        teleport(self.g, 3.0, 13.0, 0)                        # you are in the living room (no camera)
        for mid in ("kitchen", "hall", "upstairs"):
            frames = self.feed(mid)
            self.assertTrue(frames)
            for draws in frames:
                self.assertEqual(self.skins(draws), set(), mid)   # no silhouette, no pale shape, nobody

    def test_you_appear_on_the_camera_that_sees_you(self):
        ep = self.ep
        ep.sight.cooldown = 1e9
        teleport(self.g, 3.0, 5.0, 0, yaw=0.0)                # in the kitchen, in front of its camera
        self.assertTrue(ep.player_in_view("kitchen"))
        frames = self.feed("kitchen")
        self.assertTrue(all(ep.avatar.keys[0] in self.skins(d) for d in frames))
        frames = self.feed("hall")                            # the hall camera cannot see the kitchen
        self.assertFalse(ep.player_in_view("hall"))
        self.assertTrue(all(ep.avatar.keys[0] not in self.skins(d) for d in frames))
        # and never in your own (first person) view
        draws = self.g._build_draws(self.g.player.eye_position(self.g.time), self.g.time)[0]
        self.assertNotIn(ep.avatar.keys[0], self.skins(draws))

    def test_he_is_on_a_camera_only_when_it_really_sees_him(self):
        ep, c = self.ep, self.ep.cams
        s = ep.sight
        s.cooldown = 1e9
        teleport(self.g, 3.0, 13.0, 0)
        place(s, "s_feed", 10.0, 5.0, 0, state="hidden")       # in the hall, in front of the hall camera
        s.duck_after = 1e9
        self.assertTrue(c.sees("hall", s.x, 1.2, s.z, 0))
        frames = self.feed("hall", 6)
        self.assertTrue(any(s.body.keys[0] in self.skins(d) for d in frames))
        teleport(self.g, 10.0, 25.0, 0)                       # (you are out in the yard now)
        place(s, "s_feed", 3.0, 13.5, 0, state="hidden")      # in the living room: no camera there
        self.assertFalse(any(c.sees(m, s.x, 1.2, s.z, 0) for m in ("hall", "kitchen", "upstairs")))
        for mid in ("hall", "kitchen"):
            frames = self.feed(mid, 6)
            self.assertTrue(all(s.body.keys[0] not in self.skins(d) for d in frames), mid)

    def test_frame_cost_with_him_and_with_the_feed(self):
        """The man and the avatar add well under a millisecond per frame (CPU side, fake GPU)."""
        ep, g = self.ep, self.g
        s = ep.sight
        teleport(g, 3.0, 5.0, 0, yaw=180.0)

        def timed(n=120):
            step(g, self.fk, 10)
            t0 = time.perf_counter()
            step(g, self.fk, n)
            return (time.perf_counter() - t0) / n * 1000.0

        def best():                       # best of 5: wall-clock noise only ever adds time (BUG-015)
            return min(timed() for _ in range(5))
        s.cooldown = 1e9
        base = best()
        stay = dict(id="test", night=5, cover=("trunk",), dist=(1.0, 99.0), pose="peek", near=0.5, life=1e9)
        place(s, stay, -14.0, 5.0, 0, state="watch")          # out past the kitchen window, watching
        s.duck_after = 1e9
        with_him = best()
        self.assertEqual(s.state, "watch")
        self.assertLess(with_him - base, 1.0, (base, with_him))
        ep.phone_open, ep.tab = True, 1
        ep.cams.view = ep.cams.placed_ids().index("kitchen")
        feed_with_you = best()
        ep.player_in_view = lambda mid: False
        feed_without = best()
        self.assertLess(feed_with_you - feed_without, 1.0, (feed_with_you, feed_without))
        print(f"\n  frame cost (ms): alone {base:.2f}, with him {with_him:.2f}, feed + you {feed_with_you:.2f}, "
              f"feed alone {feed_without:.2f}")


if __name__ == "__main__":
    unittest.main()
