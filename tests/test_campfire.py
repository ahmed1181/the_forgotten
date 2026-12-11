"""Episode 3 - THE LAST CAMPFIRE: the outdoor world (terrain, pads, surfaces, collision), and the whole
story played by a robot (tests/camp_bot.py): every segment, every ending, the choices, the checkpoints,
the Guest's rules, the F6 menu, the dialogue data, settings and the menu entry. Real Game, fake GL."""
import math
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402


def make_game(frames=1_000_000):
    fglfw, fgl = fakes.install(frames, {}, legacy=False)
    from game.game import Game
    return Game(), fglfw, fgl


def step(g, fk, n=1, keys=(), hold=False):
    for i in range(n):
        if (i == 0 or hold) and keys:
            fk.press(*keys)
        fk.poll_events()
        g.input.update()
        g.dt = 1 / 60
        g.time += g.dt
        g.update(g.dt)
        g.render()
        if keys and not hold:
            fk.release(*keys)
        fk.frame += 1
    if hold and keys:
        fk.release(*keys)


def tap(g, fk, *keys):
    step(g, fk, 1, keys)
    step(g, fk, 1)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def start(g, fk, night=1):
    g.start_episode("campfire", night)
    step(g, fk, 2)
    return g.campfire


class World(unittest.TestCase):
    def test_pads_paths_and_surfaces(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire.world import CampWorld
        from game.campfire import layout as L, terrain as T
        w = CampWorld()
        for name, (x, z) in {"camp": L.CAMP, "lot": L.LOT, "cabin": L.CABIN}.items():
            hs = [w.hf.sample(np.array([x + dx]), np.array([z + dz]))[0] for dx, dz in ((0, 0), (4, 0), (0, -4))]
            self.assertLess(max(hs) - min(hs), 0.05, f"{name} pad is not level")
        # the road: gravel in the wheel tracks (the middle is a patchy grass strip - tests/test_forest.py)
        self.assertEqual(w.surface(L.CAMP[0], L.road_z(L.CAMP[0]) + 1.8), "gravel")
        # no tree trunk on the road, the paths, or inside a landmark's clearing
        tx, tz = w.level.tree_xz[:, 0], w.level.tree_xz[:, 1]
        self.assertTrue(np.all(np.abs(tz - L.road_z(tx)) > 5.0))
        self.assertTrue(np.all(np.hypot(tx - L.CAMP[0], tz - L.CAMP[1]) > 15.0))
        self.assertTrue(np.all(T.path_dist(tx, tz) > 1.5))
        for k, v in T.SURFACE_NOISE.items():
            self.assertGreater(v, 0.0, k)
        self.assertGreater(T.SURFACE_NOISE["leaves"], T.SURFACE_NOISE["grass"])

    def test_collision_blocks_trunks_and_buildings(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire.world import CampWorld
        from game.campfire import layout as L
        w = CampWorld()
        x, z = w.level.tree_xz[0]
        nx, nz, hit = w.collide(x + 0.05, z, 0.3)
        self.assertTrue(hit)
        self.assertGreater(math.hypot(nx - x, nz - z), w.level.tree_r[0] + 0.29)
        cx, cz = L.CABIN
        nx, nz, hit = w.collide(cx - L.CABIN_SIZE[0] / 2, cz, 0.3)              # in the cabin's west wall
        self.assertTrue(hit)
        self.assertFalse(w.collide(cx - 0.6, cz + 0.6, 0.3)[2])                # its room is hollow
        self.assertTrue(w.sight_blocked(cx, cz - 8.0, cx, cz + 8.0))           # the cabin blocks a sightline
        # the porch is walkable at floor height
        self.assertGreater(w.ground_y(*L.PRYCE_PORCH), w.hf.sample(np.array([L.PRYCE_PORCH[0]]),
                                                                   np.array([L.PRYCE_PORCH[1]]))[0] + 0.2)


class Friends(unittest.TestCase):
    def test_npc_gives_up_an_unreachable_waypoint(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire.world import CampWorld
        from game.campfire.episode import NPC
        w = CampWorld()
        tx, tz = w.level.tree_xz[0]                                # a waypoint inside a tree trunk
        n = NPC(w, None, tx + 3.0, tz)
        n.walk([(tx, tz)])
        for _ in range(60 * 10):
            n.update(1 / 60)
        self.assertEqual(n.path, [])


STORY = ("1", "1b", "2", "2b", "3", "4", "4b", "5", "5b", "6", "7", "8", "8b", "9")


def bot_game(**kw):
    import camp_bot
    g, fk, gl = camp_bot.make_game()
    g.start_episode("campfire", 1)
    return g, fk, gl, camp_bot.Bot(g, fk, **kw)


class NightWalk(unittest.TestCase):
    """The Find Omar walk: nothing on the way may trap you, and nothing is loaded from disk in the middle of it."""

    def test_the_rocks_between_camp_and_the_pipe_do_not_trap_you(self):
        g, fk, gl, bot = bot_game()
        from game.campfire.player import Player
        from game.campfire import layout as L
        ep = g.campfire
        W = ep.world
        rng = np.random.default_rng(4)
        for _ in range(40):
            x, z, _ = W.collide(-86 + rng.uniform(-5, 5), 24 + rng.uniform(-5, 5), 0.3)
            if W.overlaps(x, z, 0.28):
                continue
            best = 0.0
            for a in range(0, 360, 30):
                p = Player(W, x, z, a)
                for _ in range(45):
                    p.update(1 / 30, 1.0, 0.0, False, False)
                best = max(best, p.distance(x, z))
            self.assertGreater(best, 1.5, f"trapped at {x:.1f}, {z:.1f}")

    def test_signing_late_updates_the_objective_and_bed_ends_the_night(self):
        for sign in (True, False):
            g, fk, gl, bot = bot_game(take={"register"} if sign else ())
            ep = g.campfire
            ep.start_segment("5b")
            bot.play(lambda: "tent" in ep.points)
            self.assertEqual(ep.obj, "bed")
            self.assertTrue(ep.todo)
            if sign:
                bot.use("register")
                self.assertTrue(ep.todo[0][1])
                self.assertEqual(ep.obj, "bed_back")
                self.assertIn(10, ep.wd)
                while ep.mode != "play":
                    bot.act()
            bot.use("tent")
            bot.play(lambda: ep.seg != "5b")
            self.assertEqual(ep.seg, "6")

    def test_day_four_ends_at_the_fire_when_everything_is_done(self):
        g, fk, gl, bot = bot_game()
        from game.campfire import layout as L
        ep = g.campfire
        ep.start_segment("8")
        real = bot.use
        bot.use = lambda iid: bot.frame() if iid == "seat" else real(iid)       # never sits down
        bot.play(lambda: ep.seg != "8" or ep.obj == "wait_dusk")
        for _ in range(900):
            if ep.seg != "8":
                break
            if ep.mode == "play":
                ep.player.place(L.FIRE[0] + 4.0, L.FIRE[1] - 3.0)
            bot.frame()
        self.assertEqual(ep.seg, "8b")

    def test_driving_is_episode_ones(self):
        g, fk, gl, bot = bot_game()
        from game.campfire import layout as L
        from game.campfire.activities import Drive
        ep = g.campfire
        d = Drive(ep, L.LOT[0], L.CAR_ROAD_START)
        for _ in range(60):
            d.update(1 / 30, 1, 0)
        self.assertGreater(d.v, 4.0)                                       # gas
        yaw = d.yaw
        for _ in range(15):
            d.update(1 / 30, 0, 1)
        self.assertLess(d.yaw, yaw)                                        # D turns right
        for _ in range(90):
            d.update(1 / 30, -1, 0)
        self.assertLess(d.v, -0.5)                                         # brake, then reverse
        for x in np.arange(L.LOT[0], L.CAR_ROAD_START - 8.0, -0.5):        # nothing stands on the road
            slope = L.road_z(x + 0.5) - L.road_z(x - 0.5)
            self.assertFalse(d.blocked(x, L.road_z(x), math.atan2(-1.0, -slope)), f"road blocked at {x}")
        for a in np.linspace(0, 6.28, 24):                                 # and nothing lets the car through the trees
            e = Drive(ep, L.LOT[0] - 40.0, L.CAR_ROAD_START)
            e.yaw = a
            for _ in range(400):
                e.update(1 / 30, 1, 0)
                self.assertFalse(e.blocked(e.x, e.z, e.yaw))

    def test_models_are_loaded_before_play(self):
        g, fk, gl, bot = bot_game()
        g.render()                                                         # "Loading..."
        g.render()
        r = g.campfire.renderer
        for m in g.campfire.world.level.models:
            self.assertIn(m[0], r._model_cache)

    def test_the_episode_starts_at_the_campground(self):
        g, fk, gl, bot = bot_game()
        ep = g.campfire
        ep.start_segment("1")
        for _ in range(60):
            bot.frame()
        self.assertIsNone(ep.activity)
        self.assertEqual(ep.obj, "checkin")
        self.assertIsNotNone(ep.car_at)


class Story(unittest.TestCase):
    def test_the_whole_story_to_the_dawn(self):
        """New game to the good ending, one segment after another, exactly as they chain in play."""
        g, fk, gl, bot = bot_game(take={"bandage", "register", "tracks"})
        from game import saves
        ep = g.campfire
        bot.play(lambda: False)
        order = [x for i, x in enumerate(bot.seen) if i == 0 or x != bot.seen[i - 1]]
        self.assertEqual([x for x in order if x != "9b"], list(STORY) + ["A"])
        self.assertEqual(ep.ending, "dawn")
        self.assertIn("dawn", saves.endings("campfire"))
        self.assertIsNone(saves.load_state("campfire"))
        self.assertEqual(bot.scares, 7)                                    # the seven scares
        self.assertGreaterEqual(len(ep.wd), 10)                            # (8 is a lie you may not tell)
        self.assertIn("PRYCE_ALIVE", ep.flags)
        self.assertIn("FIRE_TEST_DONE", ep.flags)
        self.assertEqual(ep.stats["caught"], 0)
        self.assertEqual(gl.uniform_errors, [])
        step(g, fk, 260)
        tap(g, fk, "ENTER")
        self.assertEqual(g.state, "menu")

    def _ending(self, night5="A", flags=(), seg="9", **kw):
        g, fk, gl, bot = bot_game(night5=night5, **kw)
        ep = g.campfire
        ep.flags |= set(flags)
        ep.start_segment(seg)
        bot.play(lambda: False)
        return ep

    READY = ("FIRE_TEST_DONE", "CABLE_IN", "KEROSENE", "FLARE", "PRYCE_ALIVE")

    def test_every_ending(self):
        self.assertEqual(self._ending("A", self.READY).ending, "dawn")
        self.assertEqual(self._ending("A", self.READY, seg="A", stop_for_tessa=True).ending, "passenger")   # you braked
        self.assertEqual(self._ending("A", ("TEST_SKIPPED", "CABLE_IN")).ending, "passenger")
        self.assertEqual(self._ending("C", self.READY).ending, "signal")
        self.assertEqual(self._ending("D", self.READY).ending, "crossing")
        self.assertEqual(self._ending("E", self.READY).ending, "under")

    def test_the_other_choices_also_play(self):
        """The second answer everywhere, in the segments that ask."""
        picks = {"2.keep": 1, "4.road": 1, "5.tessa": 1, "5.where": 2, "8.test": 1, "9.whistle": 1}
        for seg in ("2", "4b", "5", "8b"):
            g, fk, gl, bot = bot_game(choices=picks)
            ep = g.campfire
            ep.start_segment(seg)
            bot.play(lambda: ep.seg != seg)
            if seg == "8b":
                self.assertIn("TEST_SKIPPED", ep.flags)
            if seg == "5":
                self.assertIn(8, ep.wd)

    def test_too_slow_on_night_four_loses_pryce(self):
        g, fk, gl, bot = bot_game()
        from game.campfire import story
        ep = g.campfire
        story.HUNT_TIME = 1.0
        ep.start_segment("7")
        bot.play(lambda: ep.seg != "7")
        self.assertIn("PRYCE_DEAD", ep.flags)
        bot.play(lambda: ep.seg != "8")                                   # the drawer instead of the man
        self.assertIn("FLARE", ep.flags)

    def test_letting_the_fire_die_costs_the_night(self):
        g, fk, gl, bot = bot_game(night5="burn")
        ep = g.campfire
        ep.start_segment("9b")
        bot.play(lambda: ep.stats["caught"] > 0)
        self.assertEqual(ep.seg, "9b")

    def test_checkpoint_continue_pause_and_jump(self):
        g, fk, gl = make_game()
        from game import saves
        saves.save_state("campfire", {"seg": "4", "flags": ["PHOTO_KEPT"], "wd": [1, 2], "notes": ["photo_day1"], "caught": 1})
        saves.save_progress("campfire", 2)
        self.assertEqual(saves.continue_point(), ("campfire", 2))
        ep = start(g, fk, 2)
        self.assertEqual(ep.seg, "4")
        self.assertEqual(ep.wd, {1, 2})
        self.assertIn("PHOTO_KEPT", ep.flags)
        tap(g, fk, "ESCAPE")
        self.assertEqual(ep.mode, "paused")
        x = ep.player.x
        step(g, fk, 30, ("W",), hold=True)
        self.assertEqual(ep.player.x, x)                                   # frozen while paused
        tap(g, fk, "ESCAPE")
        tap(g, fk, "F6")                                                   # the debug menu
        self.assertEqual(ep.mode, "jump")
        step(g, fk, 2)
        tap(g, fk, "S")
        tap(g, fk, "E")
        self.assertEqual(ep.seg, "1b")
        step(g, fk, 60)
        tap(g, fk, "TAB")
        self.assertEqual(ep.mode, "notebook")
        step(g, fk, 2)
        tap(g, fk, "TAB")
        tap(g, fk, "ESCAPE")
        tap(g, fk, "Q")
        self.assertEqual(g.state, "menu")
        # a save from the old story does not break a new one
        saves.save_state("campfire", {"beat": "fetch"})
        ep = start(g, fk, 2)
        self.assertEqual(ep.seg, "1")

    def test_scares_respect_the_setting(self):
        for level, kick in (("full", 1.0), ("reduced", 0.25), ("off", 0.0)):
            g, fk, gl = make_game()
            ep = start(g, fk)
            g.settings["scare"] = level
            ep.scare()
            self.assertEqual(ep.fov_kick, kick)
            self.assertEqual(ep.shake > 0.0, level == "full")


class Data(unittest.TestCase):
    def test_text_is_printable_and_complete(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire import story
        from game.episodes import campfire_dialogue as S
        self.assertEqual([k for k, _ in S.SEGMENTS], list(story.SEGMENTS))
        self.assertEqual(sorted(S.ENDINGS), ["crossing", "dawn", "passenger", "signal", "under"])
        self.assertEqual(sorted(S.WRONG), list(range(1, 13)))
        for scene in list(S.SCENES.values()) + list(S.BARKS.values()):
            for who, text in scene:
                self.assertTrue((who + text).isascii(), text)
                self.assertTrue(text.strip())
        src = read(os.path.join(ROOT, "game", "campfire", "story.py"))
        import re
        for kind, pool in ((r'say\(ep, "([^"]+)"', S.SCENES), (r'SCENES\["([^"]+)"\]', S.SCENES), (r'barks\("([^"]+)"', S.BARKS),
                           (r'ask\(ep, "([^"]+)"', S.CHOICES), (r'ep\.obj = "([^"]+)"', S.OBJ), (r'\.tip\("([^"]+)"', S.HINTS),
                           (r'\.cap\("([^"]+)"', S.CAPTIONS)):
            for key in re.findall(kind, src):
                self.assertIn(key, pool)

    def test_no_old_story_left(self):
        for base in ("game",):
            for d, _, files in os.walk(os.path.join(ROOT, base)):
                for f in files:
                    if f.endswith(".py"):
                        text = read(os.path.join(d, f))
                        self.assertNotIn("campfire_story", text, f)

    def test_every_prop_builds(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire import kitparts as K
        from game.episodes import campfire_dialogue as S
        names = ["canoe", "canoe_red", "paddle", "register", "cooler", "cooler_open", "fish_a", "fish_b", "walkie", "camera", "rifle",
                 "flaregun", "guest", "dash", "engine", "cable", "cabin_door", "hoodie", "eyes", "hand_wet", "dadface", "flood",
                 "hanging_rope", "radio_ok", "radio_smashed", "log_chunk", "wet_patch", "torchstick", "marshmallow", "float", "rod"]
        for n in names + ["page:" + k for k in S.PAGES] + [f"print_{x}" for x in ("bare", "boot", "shoe", "deer", "shoe_old")]:
            parts = K.parts(n)
            self.assertTrue(parts, n)
            for tris, img, rough in parts:
                self.assertEqual(tris.shape[1], 8, n)
                self.assertFalse(np.isnan(tris).any(), n)


class TheGuest(unittest.TestCase):
    def _pair(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire.guest import Guest
        from game.campfire.player import Player
        from game.campfire.world import CampWorld
        from game.campfire import layout as L
        w = CampWorld()
        p = Player(w, L.TRAIL[1][0], L.TRAIL[1][1])
        return w, p, Guest(w), L

    def test_comes_from_the_dark_and_hears_steps(self):
        w, p, g, L = self._pair()
        g.start(1.0)
        for _ in range(120):
            g.update(1 / 30, p, 0.0, False)
        self.assertTrue(g.visible)
        self.assertGreater(p.distance(g.x, g.z), 8.0)
        g.hear(p.x, p.z)
        self.assertEqual(g.state, "hunt")

    def test_still_and_crouched_is_invisible(self):
        w, p, g, L = self._pair()
        g.start(0.0)
        g.x, g.z, g.state = p.x + 5.0, p.z, "lurk"
        p.crouch, p.speed, p.noise = 1.0, 0.0, 0.0
        g.update(1 / 30, p, 0.0, False)
        self.assertNotEqual(g.state, "chase")
        p.crouch, p.noise = 0.0, 12.0
        g.update(1 / 30, p, 0.0, False)
        self.assertIn(g.state, ("hunt", "chase"))

    def test_firelight_and_lantern_hold_it_back(self):
        w, p, g, L = self._pair()
        p.place(L.FIRE[0] + 1.5, L.FIRE[1])
        g.start(0.0)
        g.x, g.z, g.state, g.target = L.FIRE[0] + 16.0, L.FIRE[1], "chase", (p.x, p.z)
        for _ in range(200):
            g.update(1 / 30, p, 1.0, False)
            self.assertFalse(any(e[0] == "caught" for e in g.events))
            if g.state == "chase":
                self.assertGreater(math.hypot(g.x - L.FIRE[0], g.z - L.FIRE[1]), 10.5)
        p.place(*L.TRAIL[1])
        g.start(0.0)
        g.x, g.z, g.state, g.target = p.x + 9.0, p.z, "chase", (p.x, p.z)
        for _ in range(200):
            g.update(1 / 30, p, 0.0, True)
            self.assertFalse(any(e[0] == "caught" for e in g.events))

    def test_catches_you_in_the_open(self):
        w, p, g, L = self._pair()
        g.start(0.0)
        g.x, g.z, g.state, g.target = p.x + 4.0, p.z, "chase", (p.x, p.z)
        caught = False
        p.noise = 20.0
        for _ in range(200):
            g.update(1 / 30, p, 0.0, False)
            caught = caught or any(e[0] == "caught" for e in g.events)
        self.assertTrue(caught)


class Look(unittest.TestCase):
    def test_quality_tiers_retro_and_overlays(self):
        g, fk, gl = make_game()
        ep = start(g, fk)
        for q in ("low", "medium", "high", "ultra"):
            g.settings["quality"] = q
            step(g, fk, 2)
            self.assertEqual(ep.renderer.tier_name, q)
        g.settings["ep3_retro"] = True
        step(g, fk, 2)
        self.assertTrue(ep.renderer.retro)
        self.assertEqual(ep.renderer.sh, 240)
        tap(g, fk, "F3")
        tap(g, fk, "F4")
        self.assertTrue(ep.show_debug and ep.show_ai)
        step(g, fk, 3)
        self.assertEqual(gl.uniform_errors, [])


class MenuEntry(unittest.TestCase):
    def test_menu_lists_and_starts_episode_three(self):
        g, fk, gl = make_game()
        from game import menu
        ids = [e["id"] for e in menu.EPISODES]
        self.assertEqual(ids, ["house_sitter", "campfire"])
        g.menu.open("episodes")
        g.menu.sel = 1
        tap(g, fk, "ENTER")
        self.assertEqual(g.menu.card[0], "campfire")
        step(g, fk, 70)
        tap(g, fk, "ENTER")                                                     # skip the card
        step(g, fk, 3)                                                          # LOADING frame, then build
        self.assertEqual(g.state, "campfire")
        self.assertEqual(g.campfire.seg, "1")

    def test_settings_have_scare_and_look(self):
        g, fk, gl = make_game()
        keys = [k for k, _ in g.menu.setting_items()]
        self.assertIn("scare", keys)
        self.assertIn("ep3_retro", keys)
        g.menu._change("scare", 1)
        self.assertEqual(g.settings["scare"], "reduced")
        g.menu._change("quality", 1)
        g.menu._change("quality", 1)
        self.assertEqual(g.settings["quality"], "ultra")
        g.menu._change("ep3_retro", 1)
        self.assertTrue(g.settings["ep3_retro"])


class Sounds(unittest.TestCase):
    def test_new_sounds_have_fallbacks_and_pan(self):
        fakes.install(1, {}, legacy=False)
        from game.audio import KNOWN_SOUNDS, SoundBank, Audio
        bank = SoundBank(22050).build()
        for name in ("fire_crackle", "zipper", "twig_snap", "step_leaves", "step_gravel", "camp_amb", "stinger_low", "splash",
                     "whistle_two", "paddle", "hand_slap", "wood_chop", "flare", "tape_click", "rope_creak", "cast"):
            self.assertIn(name, KNOWN_SOUNDS)
            v = bank[name][0]
            self.assertFalse(np.isnan(v).any(), name)
            self.assertGreater(len(v), 100)
        self.assertTrue(hasattr(Audio, "play_at"))


if __name__ == "__main__":
    unittest.main()
