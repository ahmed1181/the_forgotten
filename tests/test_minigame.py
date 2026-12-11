"""LAST ROUND - the arcade shooting gallery in the gas station (game/minigame).

Scoring rings, ammo and reloads, combos, all 30 levels, retry and checkpoints, pause, the recoil
spring, saving the high score, and an end-to-end run with the fake GL: walk up to the cabinet,
play level 1, walk away - with the night's clock and messages frozen the whole time."""
import math
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402
from test_episode1 import make_game, spot, step, tap, use  # noqa: E402

STEP = 1.0 / 60.0


def _just(**on):
    keys = ("start", "use", "back", "pause", "fire", "restart", "up", "down", "left", "right")
    return {k: bool(on.get(k)) for k in keys}


class _Audio:
    def __init__(self):
        self.played = []

    def play(self, name, volume=1.0):
        self.played.append(name)


def headless_gallery():
    """A Gallery on a stub game (no window, no GPU): enough for the rules."""
    os.environ["FORGOTTEN_SAVE_DIR"] = tempfile.mkdtemp(prefix="forgotten_gal_")
    for name in [m for m in sys.modules if m == "game" or m.startswith("game.")]:
        del sys.modules[name]
    from game.minigame.gallery import Gallery
    g = SimpleNamespace(renderer=None, audio=_Audio(), settings={}, state="playing", cursor=(0.0, 0.0),
                        sensitivity=0.1, mouse_prev=None, input=SimpleNamespace(just=_just()))
    gal = Gallery(g)
    return gal, g


def run(gal, g, seconds, **keys):
    """Frames of gallery.update; `keys` are held for the first frame only."""
    n = max(1, int(round(seconds / STEP)))
    for i in range(n):
        g.input.just = _just(**keys) if i == 0 else _just()
        gal.update(STEP)


def aim_through(gal, t):
    """(eye, direction) of a shot that meets target t's face exactly at its centre (wind allowed for)."""
    eye = np.array((0.0, 1.55, 0.0))
    centre = t.matrix.astype(np.float64) @ np.array([0.0, 0.0, 0.0, 1.0])
    src = eye - np.array([gal.drift(t.z), 0.0, 0.0])
    d = centre[:3] - src
    return eye, d / np.linalg.norm(d)


def clear_level(gal, g, limit=60.0):
    """Shoot every required target in its middle as soon as it can be hit (front side)."""
    waited = 0.0
    while gal.state == "playing" and waited < limit:
        for t in gal.targets:
            if not t.required or t.cleared or not t.hittable():
                continue
            eye, d = aim_through(gal, t)
            hit = t.ray_hit(eye, d, gal.drift(t.z))
            if hit and hit[3]:
                gal._resolve_shot(eye, d)
        run(gal, g, 0.1)
        waited += 0.1
    return gal.state


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.gal, self.g = headless_gallery()
        from game.minigame import art, targets
        self.art, self.targets = art, targets

    def test_rings(self):
        art = self.art
        c = art.RING_CENTRE / art.ASPECT                         # v of the rings' centre
        self.assertEqual(art.zone(0.5, c), art.BULL)
        for r, inside, outside in ((art.RINGS[0], art.BULL, art.INNER), (art.RINGS[1], art.INNER, art.OUTER),
                                   (art.RINGS[2], art.OUTER, art.EDGE)):
            self.assertEqual(art.zone(0.5 + r - 1e-4, c), inside)
            self.assertEqual(art.zone(0.5 + r + 1e-4, c), outside)
        self.assertEqual(art.zone(0.02, 0.98), art.MISS)       # beside the head
        self.assertEqual(art.zone(0.5, 0.79), art.EDGE)        # the head scores 10

    def test_ray_at_centre_is_bullseye_and_miss_scores_nothing(self):
        from game.minigame import scoring
        t = self.targets.Target(dict(x=0.0, z=-10.0, size=1.0))
        eye = np.array((0.0, 1.55, 0.0))
        bull = t.matrix.astype(np.float64) @ np.array([0.0, (self.art.RING_CENTRE - self.art.ASPECT / 2) * t.w,
                                                       0.0, 1.0])
        d = (bull[:3] - eye) / np.linalg.norm(bull[:3] - eye)
        hit = t.ray_hit(eye, d)
        self.assertEqual(hit[1], self.art.BULL)
        self.assertTrue(hit[3])
        self.assertAlmostEqual(hit[0], np.linalg.norm(bull[:3] - eye), places=4)
        self.assertEqual(scoring.ring_points(hit[1]), 100)
        low = np.array([0.0, -0.5, -1.0]) / math.hypot(0.5, 1.0)
        self.assertIsNone(t.ray_hit(eye, low))                              # into the floor: a miss
        self.assertEqual(scoring.ring_points(self.art.MISS), 0)

    def test_overlapping_targets_pick_the_nearest(self):
        gal = self.gal
        gal.start_level(1)
        near = self.targets.Target(dict(x=0.0, z=-8.0, size=1.0))
        far = self.targets.Target(dict(x=0.0, z=-14.0, size=1.0))
        gal.targets = [far, near]
        eye, d = aim_through(gal, near)
        gal._resolve_shot(eye, d)
        self.assertTrue(near.cleared)
        self.assertFalse(far.cleared)

    def test_spinning_back_side_does_not_score(self):
        t = self.targets.Target(dict(x=0.0, z=-10.0, size=1.0, motion={"type": "spin", "speed": 0.0,
                                                                        "phase": math.pi}))
        t.update(STEP)
        eye = np.array((0.0, 1.55, 0.0))
        c = t.matrix.astype(np.float64)[:3, 3]
        hit = t.ray_hit(eye, (c - eye) / np.linalg.norm(c - eye))
        self.assertIsNotNone(hit)
        self.assertFalse(hit[3])
        self.assertEqual(t.register_hit(hit[1], hit[2], hit[3]), "back")
        self.assertFalse(t.cleared)


class WeaponTests(unittest.TestCase):
    def setUp(self):
        headless_gallery()
        from game.minigame.weapon import Spring, Weapon
        self.Weapon, self.Spring = Weapon, Spring

    def fire(self, w):
        w.cooldown = 0.0
        return w.fire()

    def test_magazine_dry_fire_and_reload(self):
        w = self.Weapon()
        w.reset(1)
        for k in range(7):
            self.assertEqual(self.fire(w), "shot")
            self.assertEqual(w.mag, 6 - k)
        self.assertTrue(w.slide_locked)                        # the slide stays back on the last round
        self.assertEqual(self.fire(w), "dry")                  # click: nothing spent
        self.assertEqual(w.mag, 0)
        self.assertTrue(w.reload())
        self.assertIsNone(self.fire(w))                        # no shooting while reloading
        for _ in range(int(1.3 / STEP)):
            w.step(STEP)
        self.assertFalse(w.reloading)
        self.assertEqual((w.mag, w.spares), (7, 0))
        self.assertFalse(w.slide_locked)
        for _ in range(7):
            self.fire(w)
        self.assertFalse(w.reload())                           # no spare magazines left
        self.assertTrue(w.empty)
        self.assertEqual(self.fire(w), "dry")
        self.assertGreaterEqual(w.mag, 0)
        names = [e[0] for e in w.take_events()]
        for n in ("gal_shot", "gal_dryfire", "gal_mag_out", "gal_mag_in", "gal_slide_forward", "casing"):
            self.assertIn(n, names)

    def test_full_magazine_cannot_reload(self):
        w = self.Weapon()
        self.assertFalse(w.reload())

    def test_recoil_springs_settle_and_never_diverge(self):
        w = self.Weapon()
        w.reset(3)
        peak = 0.0
        for k in range(7):                                     # rapid fire: a shot every 0.12 s
            self.fire(w)
            for _ in range(7):
                w.step(STEP)
                peak = max(peak, abs(w.climb.x), abs(w.kick.x))
        self.assertLess(peak, 1.0)
        for _ in range(int(0.6 / STEP)):
            w.step(STEP)
        for s in (w.kick, w.climb, w.cam_pitch, w.cam_roll):
            self.assertLess(abs(s.x), 0.02)
        s = self.Spring(420.0, 0.75)                           # one kick: back to rest quickly
        s.kick(1.0)
        for _ in range(int(0.3 / STEP)):
            s.step(STEP)
        self.assertLess(abs(s.x), 0.01)
        for _ in range(10000):                                 # and it stays there
            s.step(STEP)
        self.assertTrue(math.isfinite(s.x))
        self.assertEqual(s.x, 0.0)

    def test_casings_fall_and_land(self):
        from game.minigame.weapon import Debris
        d = Debris((0.0, 1.4, 0.0), (1.5, 1.0, 0.0))
        landed = sum(d.step(STEP) for _ in range(240))
        self.assertEqual(landed, 1)
        self.assertTrue(d.rest)
        self.assertAlmostEqual(d.p[1], 0.0)


class ComboTests(unittest.TestCase):
    def test_combo_rises_resets_and_caps(self):
        headless_gallery()
        from game.minigame import art
        from game.minigame.scoring import Score
        s = Score()
        gains = [s.hit(art.BULL)[0] for _ in range(6)]
        self.assertEqual(gains, [100, 200, 300, 400, 400, 400])   # x2, x3, x4, capped
        s.miss()
        self.assertEqual(s.multiplier, 1)
        s.hit(art.EDGE)
        s.hit(art.EDGE)
        self.assertEqual(s.multiplier, 2)
        before = s.points
        self.assertEqual(s.decoy(), -100)
        self.assertEqual(s.points, before - 100)
        self.assertEqual(s.multiplier, 1)
        self.assertEqual(s.stars(), 2 if s.accuracy >= 0.6 else 1)


class LevelTests(unittest.TestCase):
    def setUp(self):
        self.gal, self.g = headless_gallery()
        from game.minigame import levels
        self.levels = levels

    def test_table(self):
        L = self.levels
        self.assertEqual(len(L.LEVELS), 30)
        self.assertEqual([L.theme_of(n) for n in (1, 10, 11, 20, 21, 30)],
                         ["range", "range", "junkyard", "junkyard", "forest", "forest"])
        self.assertEqual(L.checkpoints_up_to(26), [1, 6, 11, 16, 21, 26])
        self.assertEqual(L.checkpoint_of(14), 11)
        for lvl in L.LEVELS:
            self.assertGreater(L.required(lvl), 0)
            self.assertGreaterEqual((lvl["spare"] + 1) * 7, L.required(lvl) + 4)      # always enough ammo
            for t in lvl["targets"]:
                self.assertLess(abs(t["x"]) + (t.get("motion") or {}).get("amp", 0.0), 5.5)
        self.assertTrue(any(t["kind"] == "boss" and t["hits"] == 5 for t in L.level(30)["targets"]))
        self.assertTrue(any(t["kind"] == "decoy" for t in L.level(16)["targets"]))
        self.assertIsNone(L.level(1)["timer"])
        self.assertIsNotNone(L.level(7)["timer"])
        self.assertNotEqual(L.level(21)["wind"], 0.0)

    def test_every_level_can_be_cleared(self):
        gal, g = self.gal, self.g
        for n in range(1, 31):
            gal.start_level(n)
            state = clear_level(gal, g)
            run(gal, g, 1.0)
            self.assertIn(gal.state, ("results", "finished"), f"level {n}")
            if n < 30:
                self.assertEqual(gal.state, "results")
                run(gal, g, 1.2)
                run(gal, g, STEP, start=True)                   # E: the next level
                self.assertEqual((gal.state, gal.level_n), ("playing", n + 1))
        self.assertEqual(gal.state, "finished")
        self.assertEqual(gal.data["best_level"], 30)
        self.assertEqual(gal.data["checkpoint"], 26)
        self.assertGreater(gal.data["high_score"], 0)
        self.assertIn("coffee", gal.rewards)                   # level 10: the clerk's coffee

    def test_out_of_time_then_retry(self):
        gal, g = self.gal, self.g
        gal.start_level(7)
        run(gal, g, gal.lvl["timer"] + 0.5)
        self.assertEqual(gal.state, "failed")
        run(gal, g, 1.0)
        run(gal, g, STEP, start=True)
        self.assertEqual((gal.state, gal.level_n), ("playing", 7))
        self.assertEqual(gal.weapon.mag, 7)
        self.assertGreater(gal.timer, 30.0)
        self.assertEqual(gal.required_left(), self.levels.required(gal.lvl))

    def test_out_of_ammo_fails_and_checkpoint(self):
        gal, g = self.gal, self.g
        gal.start_level(14)
        gal.aim = [0.0, 13.0]                                  # into the sky
        for _ in range(80):
            if gal.state != "playing":
                break
            w = gal.weapon
            if w.mag == 0 and w.spares > 0:
                run(gal, g, STEP, restart=True)                # R
                run(gal, g, 1.3)
                continue
            w.cooldown = 0.0
            run(gal, g, STEP, fire=True)
        run(gal, g, 1.5)
        self.assertEqual(gal.state, "failed")
        self.assertEqual(gal.weapon.mag, 0)
        self.assertEqual(gal.weapon.spares, 0)
        run(gal, g, STEP, back=True)                           # ESC: back to the cabinet's screen
        self.assertEqual(gal.state, "attract")
        self.assertEqual(gal.level_n, 11)                      # from the checkpoint

    def test_pause_freezes_everything(self):
        gal, g = self.gal, self.g
        gal.start_level(5)                                     # sliding targets
        run(gal, g, 2.0)
        run(gal, g, STEP, pause=True)
        self.assertEqual(gal.state, "paused")
        xs = [t.x for t in gal.targets]
        mag, elapsed = gal.weapon.mag, gal.elapsed
        run(gal, g, 3.0)
        run(gal, g, STEP, fire=True)
        self.assertEqual([t.x for t in gal.targets], xs)
        self.assertEqual((gal.weapon.mag, gal.elapsed), (mag, elapsed))
        run(gal, g, STEP, back=True)                           # ESC resumes
        self.assertEqual(gal.state, "playing")
        run(gal, g, 0.5)
        self.assertNotEqual([t.x for t in gal.targets], xs)
        gal.weapon.cooldown = 0.0
        run(gal, g, STEP, fire=True)
        self.assertEqual(gal.weapon.mag, mag - 1)

    def test_aim_down_the_sights(self):
        """Right mouse: zoom in, the sights come to the middle, tighter shots; let go and it all comes back."""
        from game.minigame import gallery as GM
        from game.mathutil import look_at
        from game.viewmodel import camera_basis
        gal, g = self.gal, self.g
        gal.start_level(1)
        run(gal, g, 0.5)
        hip_spread = gal.spread()
        self.assertEqual((gal.ads, gal.fov()), (0.0, GM.FOV))
        g.input.aim_held = True
        run(gal, g, 0.3)
        self.assertEqual(gal.ads, 1.0)
        self.assertAlmostEqual(gal.fov(), GM.ADS_FOV)
        self.assertLess(gal.spread(), hip_spread * 0.5)
        self.assertGreater(gal.weapon.zoom_k, 1.5)
        # the front sight's dot is on the line of fire: the middle of the screen
        eye, front = gal.camera()
        gm = gal.weapon.gun_matrix(camera_basis(eye, front))
        dot = (gm @ np.array([0.0, 0.0405, -0.096, 1.0]))[:3]
        local = (look_at(eye, eye + front, np.array([0.0, 1.0, 0.0])) @ np.append(dot, 1.0))[:3]
        self.assertLess(math.hypot(local[0], local[1]) / -local[2], 0.01)
        # aiming is slower when zoomed in (the same mouse move turns less)
        g.cursor = (0.0, 0.0)
        run(gal, g, STEP)
        gal.aim = [0.0, 0.0]
        g.cursor = (100.0, 0.0)
        run(gal, g, STEP)
        zoomed = gal.aim[0]
        # no aiming down the sights while reloading
        gal.weapon.mag = 3
        run(gal, g, STEP, restart=True)
        run(gal, g, 0.3)
        self.assertEqual(gal.ads, 0.0)
        run(gal, g, 1.2)
        self.assertEqual(gal.ads, 1.0)                           # still held: back up after the reload
        g.input.aim_held = False
        run(gal, g, 0.3)
        self.assertEqual((gal.ads, gal.fov(), gal.weapon.zoom_k), (0.0, GM.FOV, 1.0))
        g.cursor = (0.0, 0.0)
        run(gal, g, STEP)
        gal.aim = [0.0, 0.0]
        g.cursor = (100.0, 0.0)
        run(gal, g, STEP)
        self.assertAlmostEqual(zoomed / gal.aim[0], GM.ADS_FOV / GM.FOV, places=3)

    def test_decoy_costs_points(self):
        gal, g = self.gal, self.g
        gal.start_level(16)
        decoy = next(t for t in gal.targets if t.kind == "decoy")
        gal._resolve_shot(*aim_through(gal, decoy))
        self.assertEqual(gal.score.points, -100)
        self.assertEqual(gal.score.decoys, 1)
        self.assertIn("gal_decoy_hit", g.audio.played)


class SaveTests(unittest.TestCase):
    def test_high_score_saves_and_survives_bad_files(self):
        gal, g = headless_gallery()
        from game import saves
        d = saves.load_arcade()                                # no file yet: defaults
        self.assertEqual((d["high_score"], d["checkpoint"], d["tokens"]), (0, 1, 0))
        d.update(high_score=1234, checkpoint=11, tokens=2)
        self.assertTrue(saves.save_arcade(d))
        self.assertEqual(saves.load_arcade()["high_score"], 1234)
        path = os.path.join(saves.folder(), "arcade.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertEqual(saves.load_arcade()["high_score"], 0)
        with open(path, "w", encoding="utf-8") as f:
            f.write('{"high_score": "lots", "checkpoint": 99, "tokens": -4}')
        d = saves.load_arcade()
        self.assertEqual((d["high_score"], d["checkpoint"], d["tokens"]), (0, 26, 0))


class EndToEndTests(unittest.TestCase):
    """The real Game with fake GL: the cabinet in the GAS-N-GO, night 1."""

    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.g.start_episode("house_sitter", 1)
        self.ep = self.g.episode
        self.ep.card = None
        self.g.fade = self.g.fade_target = 0.0

    def test_play_level_one_and_walk_away(self):
        g, fk, ep = self.g, self.fk, self.ep
        from game import gas_station
        # the cabinet and the token are in the shop
        cab = spot(g, "arcade")
        self.assertIn("FREE PLAY", ep.prompt(("spot", cab, 1.0)))
        token = g.world.item("arcade_token")
        self.assertFalse(token.hidden)
        g._take(token)
        self.assertEqual(ep._arcade_data()["tokens"], 1)
        # something is about to happen in the night: it must wait while you play
        ep.timers["text:mom"] = 1.0
        ep.fuel_t = 0.0
        clock, pos = ep.night_time, g.player.position.copy()
        use(g, "spot", cab)                                    # first play is free
        self.assertEqual(g.state, "arcade")
        gal = g.arcade
        self.assertEqual(gal.state, "attract")
        self.assertEqual(ep._arcade_data()["tokens"], 1)       # (the token was not spent)
        step(g, fk, 40)
        tap(g, fk, "E")                                        # start -> the how-to-play card (first time)
        self.assertEqual(gal.state, "help")
        step(g, fk, 30)
        tap(g, fk, "E")
        self.assertEqual((gal.state, gal.level_n), ("playing", 1))
        step(g, fk, 30)
        # aim at each target in turn and fire
        for t in list(gal.targets):
            c = t.matrix[:3, 3]
            eye = np.array((0.0, 1.55, 0.0))
            d = c - eye
            gal.aim = [math.degrees(math.atan2(d[0], -d[2])),
                       math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))]
            gal.mouse_prev = g.cursor
            step(g, fk, 45)                                    # let the gun settle
            fk.mouse = True
            step(g, fk, 1)
            fk.mouse = False
            step(g, fk, 2)
            self.assertTrue(t.cleared, "missed a fixed target at rest")
        self.assertEqual(gal.weapon.mag, 2)
        self.assertGreater(len(gal.debris), 0)                 # shell casings on the floor
        step(g, fk, 90)
        self.assertEqual(gal.state, "results")
        self.assertEqual(gal.results["stars"], 3)
        self.assertGreater(gal.run_score, 500)
        # nothing in the night moved while the cabinet was on
        self.assertEqual(ep.night_time, clock)
        self.assertIn("text:mom", ep.timers)
        self.assertEqual(ep.texts, [])
        self.assertTrue(np.allclose(g.player.position, pos))
        tap(g, fk, "ESCAPE")                                   # results -> the cabinet's screen
        self.assertEqual(gal.state, "attract")
        tap(g, fk, "ESCAPE")                                   # walk away
        self.assertEqual(g.state, "playing")
        self.assertEqual(gal.state, "off")
        self.assertGreater(gal.data["high_score"], 500)
        self.assertTrue(gal.data["record_poster"])
        step(g, fk, 90)
        self.assertGreater(ep.night_time, clock)               # the night goes on
        self.assertNotIn("text:mom", ep.timers)
        self.assertEqual(self.gl.uniform_errors, [])
        # the next game costs the token
        self.assertIn("1 TOKEN", ep.prompt(("spot", cab, 1.0)))
        use(g, "spot", cab)
        self.assertEqual(g.state, "arcade")
        self.assertEqual(gal.data["tokens"], 0)
        tap(g, fk, "ESCAPE")
        self.assertEqual(g.state, "playing")
        self.assertIn("INSERT TOKEN", ep.prompt(("spot", cab, 1.0)))
        use(g, "spot", cab)
        self.assertEqual(g.state, "playing")                   # no token: the clerk says so
        self.assertTrue(any("tokens" in s[0] for s in ep.subs))
        # the high score survives a restart of the game
        from game import saves
        self.assertGreater(saves.load_arcade()["high_score"], 500)
        objs = gas_station.arcade_objects(g.world.style, 46.0, 1.0, 1234, True)
        from game import models                               # (the letters are baked into a few meshes)
        boxes = sum(len(models.MESHES[o["mesh"]]) // 36 if "mesh" in o else 1 for o in objs)
        self.assertGreater(boxes, 20)

    def test_pause_menu_quit_to_gas_station(self):
        g, fk = self.g, self.fk
        use(g, "spot", spot(g, "arcade"))
        gal = g.arcade
        gal.data["seen_help"] = True
        step(g, fk, 40)
        tap(g, fk, "ENTER")
        self.assertEqual(gal.state, "playing")
        tap(g, fk, "ESCAPE")
        self.assertEqual(gal.state, "paused")
        for _ in range(5):                                     # down to QUIT TO GAS STATION
            tap(g, fk, "S")
        tap(g, fk, "ENTER")
        self.assertEqual(g.state, "playing")
        step(g, fk, 5)
        self.assertEqual(self.gl.uniform_errors, [])


if __name__ == "__main__":
    unittest.main()
