"""Episode 1, the seven-night week: the new systems (noise bar, microphone, listening, sightings,
wrong details, cameras, the cat, saves) and every new night and ending, run headless."""
import math
import os
import sys
import unittest
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import fakes  # noqa: E402
from test_episode1 import make_game, skip_card, spot, step, tap, teleport, use  # noqa: E402



def finish_talk(g, fk, choice="1", limit=60):
    """Click through a talk, picking `choice` at a choice."""
    ep = g.episode
    for _ in range(limit):
        if ep.talk is None:
            return
        entry = ep.talk["lines"][ep.talk["i"]]
        tap(g, fk, choice if entry[0] == "choice" else "E")
        tap(g, fk, "E")
    raise AssertionError("the talk never ended")


# ====================================================================== the systems on their own
class NoiseBarTests(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {})

    def test_steady_noise_over_the_line_is_heard_after_the_hold(self):
        from game.noise_bar import NoiseBar
        bar = NoiseBar("normal")
        heard = [bar.update(1 / 60, {"look": 0.9}) for _ in range(int(60 * (bar.hold + 0.6)))]
        self.assertIn("heard", heard)
        self.assertEqual(bar.warnings, 1)

    def test_quiet_never_triggers_and_drains(self):
        from game.noise_bar import NoiseBar
        bar = NoiseBar("normal")
        bar.impulse(0.5)
        self.assertGreater(bar.level, 0.4)
        out = [bar.update(1 / 60, {"breath": 0.1}) for _ in range(300)]
        self.assertNotIn("heard", out)
        self.assertLess(bar.level, 0.2)

    def test_difficulty_changes_the_margin(self):
        from game.noise_bar import NoiseBar
        easy, hard = NoiseBar("easy"), NoiseBar("hard")
        self.assertGreater(easy.threshold, hard.threshold)
        self.assertGreater(easy.hold, hard.hold)
        self.assertEqual(NoiseBar("nonsense").difficulty, "normal")

    def test_look_noise(self):
        from game.noise_bar import look_noise
        self.assertEqual(look_noise(30.0), 0.0)
        self.assertGreater(look_noise(300.0), 0.8)


class MicTests(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {})

    def test_injected_levels_and_mute(self):
        from game.mic import Mic
        m = Mic(sensitivity=1.0, floor=0.01, loud=0.1)
        m.injected = 0.005
        for _ in range(30):
            quiet = m.level(1 / 60)
        m.injected = 0.2
        for _ in range(60):
            loud = m.level(1 / 60)
        self.assertLess(quiet, 0.1)
        self.assertGreater(loud, 0.8)
        m.muted = True
        self.assertEqual(m.level(1 / 60), 0.0)

    def test_calibration_sets_floor_and_loud(self):
        from game.mic import Mic
        m = Mic()
        m.begin_calibration()
        m.injected = 0.003
        phase = None
        for _ in range(60 * 4):
            phase = m.update_calibration(1 / 60) or phase
        self.assertEqual(phase, "loud")
        m.injected = 0.12
        for _ in range(60 * 4):
            phase = m.update_calibration(1 / 60) or phase
        self.assertEqual(phase, "done")
        s = m.settings()
        self.assertLess(s["mic_floor"], 0.01)
        self.assertGreater(s["mic_loud"], s["mic_floor"])

    def test_no_library_fails_gracefully(self):
        from game import mic
        m = mic.Mic()
        saved = sys.modules.get("sounddevice")
        sys.modules["sounddevice"] = None                     # "import sounddevice" now raises ImportError
        try:
            self.assertFalse(m.start())
            self.assertTrue(m.error)
            self.assertEqual(m.level(1 / 60), 0.0)
        finally:
            if saved is None:
                del sys.modules["sounddevice"]
            else:
                sys.modules["sounddevice"] = saved


class ListenerTests(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {})

    def src(self, **kw):
        d = dict(kind="steps", x=0.0, y=0.0, z=5.0, level=0, loud=1.0, label="footsteps")
        d.update(kw)
        return SimpleNamespace(**d)

    def test_needs_a_moment_then_hears_direction(self):
        from game.listening import Listener, direction_word
        ls = Listener()
        self.assertIsNone(ls.update(0.3, True, 0, 1.6, 0, 0.0, 1.0, 0, True, [self.src(x=3.0)]))
        res = ls.update(0.6, True, 0, 1.6, 0, 0.0, 1.0, 0, True, [self.src(x=3.0)])
        self.assertEqual(res["kind"], "steps")
        self.assertIn("footsteps", ls.heard)
        self.assertTrue(direction_word(res))

    def test_silence_is_a_result_and_letting_go_resets(self):
        from game.listening import Listener
        ls = Listener()
        res = ls.update(1.0, True, 0, 1.6, 0, 0.0, 1.0, 0, False, [self.src(z=40.0)])
        self.assertIsNone(res["kind"])
        self.assertIsNone(ls.update(0.1, False, 0, 1.6, 0, 0.0, 1.0, 0, False, []))
        self.assertFalse(ls.active)

    def test_above_you(self):
        from game.listening import Listener
        ls = Listener()
        res = ls.update(1.0, True, 0, 1.6, 0, 0.0, 1.0, 0, True, [self.src(level=1, z=0.5)])
        self.assertEqual(res["vertical"], "above")


class SightingTests(unittest.TestCase):
    """The sightings are now the one real man (game/stalker.py); tests/test_stalker.py has the rest."""

    def setUp(self):
        fakes.install(1, {})

    def test_seen_after_a_glimpse_then_ducks_behind_cover(self):
        from test_stalker import kitchen_world, run, ctx, yaw_front
        s = kitchen_world()
        run(s, 6.0, ctx(front=yaw_front(0.0)))               # you look away from the window: he gets there
        self.assertNotEqual(s.state, "away")
        out = run(s, 3.0, ctx(front=s.look_at_me()))          # you look at him
        self.assertIn("seen", out)
        self.assertIn("s_kitchen_trees", s.found)
        self.assertIn(s.state, ("duck", "hidden", "away"))     # ...and he is gone behind the trunk
        self.assertEqual(int(s.vis.sum()) if s.state != "away" else 0, 0)

    def test_never_under_pressure_and_conditions(self):
        from test_stalker import kitchen_world, run, ctx, yaw_front
        s = kitchen_world()
        run(s, 6.0, ctx(front=yaw_front(0.0), busy=True))
        self.assertEqual(s.state, "away")
        run(s, 6.0, ctx(front=yaw_front(0.0), phone=True))
        self.assertEqual(s.state, "away")
        s.reset_night(2)                                      # night 2: the TV doorway needs the TV on
        tv = ctx(night=2, room="living", eye=np.array([2.0, 1.6, 12.5]), front=yaw_front(0.0),
                 player_xz=(2.0, 12.5), drawn={"living", "entrance", "yard", "kitchen"})
        door = next(d for d in s.w.doors if d.id == "ent_living")
        door.angle = door.target = 1.4
        run(s, 6.0, tv)
        self.assertTrue(s.state == "away" or s.opp["id"] != "s_tv_doorway")
        tv.conds = {"tv_on": True}
        s.cooldown = 0.0
        run(s, 8.0, tv)
        self.assertEqual(s.opp["id"] if s.opp else None, "s_tv_doorway")

    def test_the_episode_has_twelve(self):
        from game.episodes import house_sitter_nights as N
        self.assertEqual(len(N.SIGHTINGS), 12)
        self.assertEqual(len({s["id"] for s in N.SIGHTINGS}), 12)


class CameraAndDetailTests(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {})
        from game.episodes import house_sitter_layout as L
        from game.world import World
        self.w = World(L)

    def test_mount_tamper_fix_and_save(self):
        from game.cameras import Cameras
        from game.episodes import house_sitter_nights as N
        c = Cameras(self.w, N.MOUNTS, N.CLIPS)
        self.assertFalse(c.mount("hall"))                    # nothing to mount yet
        c.carrying = 3
        for m in ("hall", "kitchen", "upstairs"):
            self.assertTrue(c.mount(m))
        self.assertEqual(c.carrying, 0)
        self.assertTrue(c.unmount("kitchen"))
        self.assertEqual(c.carrying, 1)
        c.tamper("hall")
        self.assertTrue(c.placed["hall"]["tampered"])
        eye, front, level, room = c.pose("hall")
        self.assertEqual((level, room), (0, "mainhall"))
        self.assertTrue(c.fix("hall"))
        c.unlocked.append("n5:hall")
        c2 = Cameras(self.w, N.MOUNTS, N.CLIPS)
        c2.load(c.state())
        self.assertEqual(set(c2.placed), {"hall", "upstairs"})
        self.assertEqual(c2.unlocked, ["n5:hall"])
        c2.play("n5:hall")
        c2.update(5.0)
        self.assertIsNotNone(c2.clip_figure())
        self.assertIn("AM", c2.clip_clock())

    def test_details_notice_and_herrings(self):
        from game.episodes import house_sitter_nights as N
        from game.wrong_details import Details
        d = Details(self.w, N.DETAILS)
        d.set_night(2)
        chair = next(x for x in N.DETAILS if x["id"] == "kitchen_chair")
        x, y, z, _ = chair["after"]
        eye = np.array([x + 2.0, 1.6, z], np.float32)
        to = np.array([x, 0.3, z], np.float32) - eye
        front = to / np.linalg.norm(to)
        got = None
        for _ in range(90):
            got = d.update(1 / 60, eye, front, 0, "kitchen") or got
        self.assertEqual(got, "kitchen_chair")
        self.assertEqual(d.count(), 1)
        self.assertTrue(d.objects("kitchen"))
        d.set_night(5)
        self.assertIn("basement", d.lights_on())
        self.assertGreaterEqual(len(d.real), 10)
        self.assertTrue(any(x.get("herring") for x in d.table))


class CatTests(unittest.TestCase):
    def test_hisses_and_hides_when_he_comes(self):
        fakes.install(1, {})
        from game.episodes import house_sitter_layout as L
        from game.nav import NavGrid
        from game.pet import Cat
        from game.world import World
        w = World(L)
        cat = Cat(w, NavGrid(w))
        cat.place(3.0, 6.0, 1)
        ev = cat.update(1 / 60, (5.0, 6.0, 1), (4.0, 7.0, 1, True))
        self.assertIn(("hiss",), ev)
        self.assertEqual(cat.state, "flee")
        for _ in range(60 * 10):
            cat.update(1 / 60, (5.0, 6.0, 1), None)
        self.assertEqual(cat.state, "hide")
        self.assertTrue(cat.objects())
        cat.place(3.0, 6.0, 1)
        cat.feed((5.7, 8.35, 0))
        self.assertEqual(cat.state, "eat")


class AtmosphereTests(unittest.TestCase):
    def test_dust_stays_put_when_you_turn_your_head(self):
        fakes.install(1, {})
        from game import atmosphere
        eye = np.array([3.0, 1.65, 6.0], np.float32)
        a = atmosphere.dust(eye, np.array([1.0, 0.0, 0.0], np.float32), 10.0, floor_y=0.0)
        b = atmosphere.dust(eye, np.array([0.0, -0.3, -1.0], np.float32), 10.0, floor_y=0.0)
        pos = lambda objs: sorted(tuple(np.round(np.asarray(o['model'])[:3, 3], 4)) for o in objs)
        self.assertEqual(pos(a), pos(b))                      # looking around does not move it
        c = atmosphere.dust(eye + np.array([0.5, 0.0, 0.3], np.float32), np.array([1.0, 0.0, 0.0], np.float32),
                            10.0, floor_y=0.0)
        self.assertEqual(pos(a), pos(c))                      # nor does a small step


class SaveTests(unittest.TestCase):
    def test_old_progress_maps_night_three_to_the_finale(self):
        fakes.install(1, {})
        from game import saves
        saves._write("progress.json", {"last": {"episode": "house_sitter", "night": 3},
                                       "endings": {"house_sitter": ["drive"]}})
        self.assertEqual(saves.continue_point(), ("house_sitter", 7))
        self.assertEqual(saves.endings("house_sitter"), ["drive"])
        saves.save_progress("house_sitter", 4)
        self.assertEqual(saves.load_progress()["version"], saves.SAVE_VERSION)
        self.assertEqual(saves.continue_point(), ("house_sitter", 4))

    def test_settings_ignore_bad_types(self):
        fakes.install(1, {})
        from game import saves
        saves._write("settings.json", {"brightness": "very", "quality": "high", "mic": 1, "volume": 1})
        s = saves.load_settings()
        self.assertEqual(s["brightness"], 1.0)
        self.assertEqual(s["quality"], "high")
        self.assertEqual(s["volume"], 1)


# ====================================================================== the nights
class WeekTests(unittest.TestCase):
    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.ep = self.g.episode

    def start(self, night):
        self.g.start_episode("house_sitter", night)
        skip_card(self.g)
        self.ep.subs = []

    def sleep(self):
        g, ep = self.g, self.ep
        n = ep.night
        use(g, "spot", spot(g, "guest_bed"))
        self.assertGreaterEqual(ep.sleep_t, 0.0, ep.tasks())
        step(g, self.fk, 150)
        self.assertEqual(ep.night, n + 1)
        ep.card = None                                        # (skip the title card)
        g.fade = g.fade_target = 0.0
        ep.subs = []

    def test_night_three_the_neighbours(self):
        g, ep, w = self.g, self.ep, self.g.world
        self.start(3)
        self.assertEqual([t for t, _, _ in ep.tasks()], ["feed", "dish", "shed"])
        use(g, "spot", spot(g, "bowls"))
        self.assertIn("feed", ep.done)
        self.assertEqual(ep.cat.state, "eat")
        use(g, "spot", spot(g, "shed_latch"))                 # no tools yet
        self.assertNotIn("shed", ep.done)
        g._take(w.item("toolbox"))
        use(g, "spot", spot(g, "shed_latch"))
        self.assertIn("shed", ep.done)
        g._take(w.item("dish"))
        self.assertIn("dish", g.inventory)
        teleport(g, 18.2, 56.5, 0, yaw=90.0)
        use(g, "spot", spot(g, "pruitt_door"))
        self.assertIsNotNone(ep.talk)
        finish_talk(g, self.fk, "1")                          # tell her everything
        self.assertEqual(ep.run["choices"]["pruitt"], "tell")
        self.assertIn("neighbor", ep.run["clues"])
        self.assertNotIn("dish", g.inventory)
        teleport(g, 10.0, 30.0, 0)
        step(g, self.fk, 3)
        self.assertIn("back_from_pruitts", ep.flags)
        self.assertEqual(self.gl.uniform_errors, [])
        self.sleep()

    def test_night_four_the_storm(self):
        g, ep, w = self.g, self.ep, self.g.world
        self.start(4)
        self.assertTrue(ep.storm)
        for sid in ("shutter:living", "shutter:kitchen", "shutter:dining"):
            use(g, "spot", spot(g, sid))
        self.assertIn("shutters", ep.done)
        use(g, "spot", spot(g, "bowls"))
        g._take(w.item("bucket"))
        use(g, "spot", spot(g, "leak"))
        self.assertIn("leak", ep.done)
        use(g, "spot", spot(g, "stove"))
        step(g, self.fk, 60 * 9)
        self.assertEqual(ep.cook[0], "stir")
        use(g, "spot", spot(g, "stove"))
        self.assertIn("meal", g.inventory)
        use(g, "spot", spot(g, "dinner_seat"))                # sit down and eat it
        step(g, self.fk, 60 * 10)
        tap(g, self.fk, "E")
        self.assertIsNone(ep.seat)
        self.assertIn("cook", ep.done)
        step(g, self.fk, 60 * 6)
        self.assertFalse(ep.power)                            # the storm takes the power
        use(g, "spot", spot(g, "breaker"))
        self.assertFalse(ep.power)                            # the fuse is blown
        g._take(w.item("fuse"))
        use(g, "spot", spot(g, "breaker"))
        self.assertTrue(ep.power)
        teleport(g, 3.0, 6.0, -1, yaw=0.0)                     # (still down at the fuse box)
        step(g, self.fk, 60 * 42)                              # a calm minute, then she hides
        self.assertTrue(ep.cat.hiding(), (ep.cat.state, g.player.position, g.player.level))                      # Biscuit hid from the thunder
        use(g, "spot", spot(g, "guest_bed"))
        self.assertIn("cat", ep.done)
        # listen at the storage room door
        teleport(g, 10.0, 10.5, 1, yaw=90.0)
        self.fk.press("V")
        step(g, self.fk, 90)
        self.fk.release("V")
        step(g, self.fk, 2)
        self.assertIn("listen", ep.done)
        self.assertEqual(self.gl.uniform_errors, [])
        self.sleep()

    def test_night_five_cameras_and_night_six_the_calls(self):
        g, ep, w = self.g, self.ep, self.g.world
        self.start(5)
        use(g, "spot", spot(g, "bowls"))
        ep.complete("to_store")                               # (the drive itself is tested elsewhere)
        g._take(w.item("campack"))
        self.assertIn("campack", g.inventory)
        use(g, "spot", spot(g, "counter"))
        self.assertIn("buy", ep.done)
        self.assertEqual(ep.cams.carrying, 3)
        ep._arrived()
        self.assertIn("drive", ep.done)
        for mid in ("hall", "upstairs", "kitchen"):
            use(g, "spot", spot(g, "mount:" + mid))
        self.assertIn("mount", ep.done)
        ep.phone_open = True
        ep.tab = 1
        before = self.gl.calls.get("glFramebufferTexture2D", 0)
        step(g, self.fk, 60 * 3)
        self.assertIn("watch", ep.done)
        self.assertIsNotNone(ep.feed_tex)                     # the feed was rendered...
        self.assertGreaterEqual(self.gl.calls.get("glFramebufferTexture2D", 0), before)
        self.assertNotIn("s_feed", ep.sight.found)            # ...watching alone does not count any more
        teleport(g, 3.0, 13.0, 0, yaw=180.0)                  # (the living room: out of every camera's room)
        seen_on_camera = False
        for _ in range(60 * 60):
            step(g, self.fk, 1)
            if ep.sight.cam_vis.any():
                c = ep.cams
                seen_on_camera = seen_on_camera or c.sees(c.current(), ep.sight.x, 1.2, ep.sight.z, ep.sight.level)
            if "s_feed" in ep.sight.found:
                break
            if not ep.sight.active and ep.sight.cooldown <= 0.0 and _ % 240 == 239:
                tap(g, self.fk, "1")                          # flick through the cameras now and then
        self.assertIn("s_feed", ep.sight.found)               # he really walked into a camera's view
        self.assertTrue(seen_on_camera)
        ep.phone_open = False
        self.sleep()
        # night 6: last night's recording, a camera turned to the wall
        self.assertTrue(ep.cams.unlocked)
        self.assertTrue(any(v["tampered"] for v in ep.cams.placed.values()))
        ep.phone_open = True
        ep.tab = 1
        tap(g, self.fk, "2")
        step(g, self.fk, 60 * 7)
        self.assertIn("clip", ep.done)
        ep.phone_open = False
        bad = next(m for m, v in ep.cams.placed.items() if v["tampered"])
        use(g, "spot", spot(g, "mount:" + bad))
        self.assertIn("fixcam", ep.done)
        use(g, "spot", spot(g, "phone"))
        finish_talk(g, self.fk)
        self.assertIn("sheriff", ep.done)
        use(g, "spot", spot(g, "phone"))
        finish_talk(g, self.fk)
        self.assertIn("diane", ep.done)
        step(g, self.fk, 60 * 30)
        self.assertTrue(ep.ringing)
        self.assertTrue(any(who == "Diane" and "flight" in msg for who, msg in ep.texts))
        use(g, "spot", spot(g, "phone"))
        finish_talk(g, self.fk, "2")
        self.assertIn("answer", ep.done)
        self.assertNotIn("deputy", [t for t, _, _ in ep.todo()])     # not before he knocks
        step(g, self.fk, 60 * 23)
        self.assertTrue(ep.deputy_here)
        self.assertIn("deputy", [t for t, _, _ in ep.todo()])
        front = next(d for d in w.doors if d.id == "front")
        use(g, "door", front)
        finish_talk(g, self.fk)
        self.assertIn("deputy", ep.done)
        step(g, self.fk, 60 * 62)
        self.assertTrue(ep.pruitt_dark)
        self.assertTrue(ep.tree_down)
        self.assertTrue(ep.road_blocks())
        self.assertEqual(self.gl.uniform_errors, [])
        self.sleep()
        self.assertEqual(ep.night, 7)
        # the week carries over: the run was saved and loads back
        from game import saves
        data = saves.load_state("house_sitter")
        self.assertEqual(data["version"], saves.SAVE_VERSION)
        self.assertTrue(data["cameras"]["placed"])

    def test_wrong_detail_and_sighting_in_the_house(self):
        g, ep = self.g, self.ep
        self.start(2)
        chair = next(d for d in __import__("game.episodes.house_sitter_nights", fromlist=["x"]).DETAILS
                     if d["id"] == "kitchen_chair")
        x, _, z, _ = chair["after"]
        teleport(g, x + 1.8, z, 0, yaw=180.0)
        g.player.pitch = -38.0
        g.player.refresh_direction()
        step(g, self.fk, 100)
        self.assertIn("kitchen_chair", ep.details.noticed)
        # night 1's first sighting: watering the plants in the sunroom, turned away from the windows while
        # he takes his place behind a trunk; then glance out of the window at him
        self.start(1)
        teleport(g, 15.8, 1.2, 0, yaw=90.0)
        g.player.pitch = 0.0
        g.player.refresh_direction()
        for _ in range(60 * 12):
            step(g, self.fk, 1)
            if ep.sight.state == "watch":
                break
        self.assertEqual(ep.sight.state, "watch", ep.sight.debug_lines())
        s = ep.sight
        target = s.visible_from(g.player.eye_position(g.time), 0, s.x, s.z, s.level)[1][int(np.argmax(s.vis))]
        to = target - g.player.eye_position(g.time)
        g.player.yaw = math.degrees(math.atan2(to[2], to[0]))
        g.player.pitch = math.degrees(math.atan2(to[1], math.hypot(to[0], to[2])))
        g.player.refresh_direction()
        step(g, self.fk, 90)
        self.assertIn("s_kitchen_trees", ep.sight.found)

    def test_noise_bar_sends_him_to_your_hiding_place_and_quiet_exit(self):
        g, ep = self.g, self.ep
        self.start(7)
        k = g.killer
        hs = next(h for h in g.world.hide_spots if h.kind == "wardrobe")
        g._enter_hide(hs)
        k.wake()
        k.state = "patrol"
        k.x, k.z, k.level = 16.0, 8.0, 1
        for _ in range(60 * 3):
            ep.noise.impulse(0.05)
            step(g, self.fk, 1)
            if k.state == "check_hide":
                break
        self.assertEqual(k.state, "check_hide")
        self.assertGreaterEqual(ep.run["warnings"], 1)
        # a slow, quiet exit makes no noise
        heard = []
        k.hear = lambda *a, **kw: heard.append(a) or False
        k.state = "dormant"
        self.fk.press("E")
        step(g, self.fk, int(60 * 1.1))
        self.fk.release("E")
        self.assertIsNone(g.hiding)
        self.assertEqual(heard, [])

    def test_he_never_stands_still_on_his_rounds(self):
        """Let him loose for four minutes: he keeps getting somewhere and sees most of the house."""
        g = self.g
        self.start(7)
        k, p = g.killer, g.player
        teleport(g, 3.0, 45.0, 0)                            # you are far away, in the yard
        k.wake()
        rooms, still, worst, last = set(), 0.0, 0.0, (k.x, k.z)
        for _ in range(60 * 240):
            k.update(1 / 60, g._killer_view())
            for d in g.world.doors:
                d.update(1 / 60)
            rooms.add(k.room)
            moved = math.hypot(k.x - last[0], k.z - last[1])
            if k.state in ("pause", "check_hide") or moved > 0.3:
                still, last = 0.0, (k.x, k.z)
            else:
                still += 1 / 60
                worst = max(worst, still)
        self.assertLess(worst, 3.0, (k.state, k.room, k.x, k.z))
        self.assertGreaterEqual(len(rooms), 9, rooms)

    def test_he_reaches_you_anywhere_in_the_house(self):
        g = self.g
        self.start(7)
        k, p = g.killer, g.player
        for x, z, lvl in ((10.0, 14.0, 0), (4.5, 7.5, 0), (5.0, 11.0, 0), (18.5, 14.8, 0), (11.0, 5.0, 1), (5.0, 12.0, 1)):
            k.reset()
            k.wake()
            teleport(g, x, z, lvl)
            k.state, k.awareness, k.last_known = "chase", 1.0, (x, z, lvl)
            got = False
            for _ in range(60 * 45):
                k.lost_timer = 0.0
                ev = k.update(1 / 60, g._killer_view())
                for d in g.world.doors:
                    d.update(1 / 60)
                if any(e[0] == "hit" for e in ev):
                    got = True
                    break
            self.assertTrue(got, ((x, z, lvl), k.state, k.x, k.z, k.level, k.room))

    def test_sky_canyon_freezes_the_night_until_you_leave_it(self):
        from unittest import mock
        g, ep = self.g, self.ep
        self.start(7)
        code = [None]
        fake = mock.Mock()
        fake.poll = lambda: code[0]
        with mock.patch("game.skycanyon.Cabinet", return_value=fake):
            hs = spot(g, "skycanyon")
            use(g, "spot", hs)
            self.assertEqual(g.state, "skycanyon")
            t = ep.time if hasattr(ep, "time") else None
            step(g, self.fk, 5)
            self.assertEqual(g.state, "skycanyon")
            code[0] = 0
            step(g, self.fk, 2)
        self.assertEqual(g.state, "playing")
        self.assertIsNone(g.sky_cabinet)

    def test_the_press_that_hides_you_does_not_throw_you_out(self):
        g = self.g
        self.start(7)
        g.killer.state = "dormant"
        for kind in ("wardrobe", "bed"):
            hs = next(h for h in g.world.hide_spots if h.kind == kind)
            for frames in (3, 100):                          # a normal press of E, and E kept down
                self.fk.press("E")
                g._enter_hide(hs)
                step(g, self.fk, frames)
                self.fk.release("E")
                step(g, self.fk, 60)
                self.assertIs(g.hiding, hs, (kind, frames))
                tap(g, self.fk, "E")                         # a new press lets you out
                self.assertIsNone(g.hiding, (kind, frames))

    def test_mic_noise_feeds_the_bar(self):
        g, ep = self.g, self.ep
        self.start(7)
        from game.mic import Mic
        ep.mic = Mic()
        ep.mic.running = True
        ep.mic.injected = 0.5
        hs = next(h for h in g.world.hide_spots if h.kind == "wardrobe")
        g._enter_hide(hs)
        step(g, self.fk, 40)
        self.assertGreater(ep.noise.level, ep.noise.threshold)

    # ------------------------------------------------------------------ the endings
    def test_confront_ending(self):
        g, ep, w = self.g, self.ep, self.g.world
        self.start(7)
        g._take(w.item("padlock"))
        door = next(d for d in w.doors if d.id == "up_storage")
        door.target = door.angle = 0.0
        k = g.killer
        k.wake()
        k.x, k.z, k.level = 10.0, 6.0, 0
        k.room = "mainhall"
        use(g, "door", door)                                  # he is not up there: refuse
        self.assertEqual(g.state, "playing")
        k.x, k.z, k.level = 10.0, 9.0, 2
        k.room = "attic"
        use(g, "door", door)
        self.assertEqual(g.state, "victory")
        self.assertEqual(ep.ending, "confront")

    def test_secret_ending_needs_three_clues(self):
        g, ep, w = self.g, self.ep, self.g.world
        self.start(7)
        boards = next(d for d in w.doors if d.id == "boards")
        use(g, "door", boards)
        self.assertTrue(boards.locked)                        # no clues: just a wall
        g._take(w.item("guestbook"))
        g.reading = None
        ep.run["clues"].append("neighbor")
        teleport(g, 10.0, 5.6, 2, yaw=-90.0)                  # ear to the end wall of the attic
        self.fk.press("V")
        step(g, self.fk, 80)
        self.fk.release("V")
        self.assertIn("wall", ep.run["clues"])
        self.assertEqual(ep.prompt(("door", boards, 1.0)), "E  PULL THE BOARDS")
        use(g, "door", boards)
        self.assertFalse(boards.locked)
        teleport(g, 10.0, 3.9, 2)
        step(g, self.fk, 3)
        g._take(w.item("c_signed"))
        self.assertIn("c_signed", ep.run["collect"])
        g.reading = None
        step(g, self.fk, 3)
        self.assertEqual(g.state, "victory")
        self.assertEqual(ep.ending, "secret")

    def test_police_with_evidence_and_the_stats(self):
        g, ep = self.g, self.ep
        self.start(7)
        ep.cams.carrying = 1
        ep.cams.mount("hall")
        ep.cams.watched.add("n5:hall")
        ep.finish("police")
        self.assertEqual(ep.ending_key, "police_evidence")
        self.assertEqual(ep.run["pet"], "safe")
        names = [n for n, _ in ep.stats()]
        self.assertEqual(len(names), 7)
        step(g, self.fk, 60 * 25)                             # the epilogue and the stats screen draw
        self.assertEqual(self.gl.uniform_errors, [])

    def test_woods_loses_the_cat_and_all_five_endings_exist(self):
        g, ep = self.g, self.ep
        self.start(7)
        ep.finish("woods")
        self.assertEqual(ep.run["pet"], "lost")
        from game.episodes import house_sitter_story as S
        for e in ("drive", "police", "confront", "woods", "secret"):
            self.assertIn(e, S.ENDINGS)


class StoryDataTests(unittest.TestCase):
    def test_tasks_talks_notes_and_layout_match(self):
        fakes.install(1, {})
        from game.episodes import house_sitter_layout as L
        from game.episodes import house_sitter_story as S
        self.assertEqual(sorted(S.TASKS), list(range(1, 8)))
        self.assertEqual(sorted(S.NIGHT_CARDS), list(range(1, 8)))
        items = {d["id"] for d in L.ITEMS}
        for cid in S.COLLECTIBLES:
            self.assertIn(cid, items)
            self.assertIn(cid, S.NOTES)
        self.assertEqual(len(S.COLLECTIBLES), 12)
        for key, lines in S.TALKS.items():
            for entry in lines:
                self.assertIn(entry[0], ("choice", "You", "Mrs. Pruitt", "Dispatch", "Diane", "Woman", "Deputy"), key)
        for key, options in S.REPLIES.items():
            self.assertIn(key, S.TEXTS)
            for _, answer in options:
                self.assertTrue(answer is None or answer in S.TEXTS)
        hs = {h["id"] for h in L.HOTSPOTS}
        for h in ("bowls", "pruitt_door", "shed_latch", "leak", "stove", "mount:hall"):
            self.assertIn(h, hs)


if __name__ == "__main__":
    unittest.main()
