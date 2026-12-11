"""Phase 4-6 tests: items, gate, car, gun, rats, both endings, dialogue, notes, font and the intro."""
import math
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes                                          # noqa: E402
from test_world import flood, reaches                 # noqa: E402

LEVEL_Y = {-1: -3.0, 0: 0.0, 1: 3.0, 2: 6.0}


def run_game(frames, script, story=False):
    fglfw, fgl = fakes.install(frames, {}, story=story)
    from game.game import Game
    game = Game()
    fglfw.script = {f: (lambda fk, fn=fn: fn(fk, game)) for f, fn in script.items()}
    game.run()
    return game, fglfw, fgl


def teleport(g, x, z, level=0):
    p = g.player
    p.level, p.foot_y = level, LEVEL_Y[level]
    p.position[0], p.position[2] = x, z
    p.position[1] = p.foot_y + 1.65


def face(g, tx, ty, tz):
    p = g.player
    eye = np.array([p.position[0], p.position[1], p.position[2]])
    d = np.array([tx, ty, tz]) - eye
    p.yaw = math.degrees(math.atan2(d[2], d[0]))
    p.pitch = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
    p.refresh_direction()


def take(g, item_id, offset=(0.0, 0.85)):
    """Stand next to an item and look at it (the next E press takes it)."""
    it = g.world.item(item_id)
    level = g.world.rooms[it.room].level
    teleport(g, it.pos[0] + offset[0], it.pos[2] + offset[1], level)
    face(g, *it.pos)


class Script:
    """Builds a frame -> action table for run_game."""

    def __init__(self):
        self.table, self.f = {}, 3

    def at(self, fn, gap=3):
        self.table[self.f] = fn
        self.f += gap

    def press(self, name):
        self.at(lambda fk, g: fk.press(name), 1)
        self.at(lambda fk, g: fk.release(name), 3)

    def click(self):
        self.at(lambda fk, g: setattr(fk, "mouse", True), 1)
        self.at(lambda fk, g: setattr(fk, "mouse", False), 3)

    def start(self):
        self.press("ENTER")


# --------------------------------------------------------------------------- world data
class ItemWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.world import World
        cls.World = World
        cls.world = World()

    def test_items_of_every_kind_exist(self):
        kinds = {it.kind for it in self.world.items}
        self.assertTrue({"key", "part", "pistol", "ammo", "medkit", "note"} <= kinds, kinds)
        ids = [it.id for it in self.world.items]
        self.assertEqual(len(ids), len(set(ids)))
        for kid in ("pantry_key", "front_key", "gate_key", "garage_key"):
            self.assertIn(kid, ids)

    def test_every_car_part_is_an_item(self):
        for part in self.world.car.parts:
            self.assertEqual(self.world.item(part).kind, "part")

    def test_items_are_not_glowing(self):
        for it in self.world.items:
            for o in it.objects:
                self.assertFalse(o["emissive"], it.id)

    def test_items_rest_on_something(self):
        """Each item sits on a floor or on a piece of furniture, not in the air."""
        w = self.world
        for it in self.world.items:
            level = w.rooms[it.room].level
            x, y, z = it.pos
            floor = abs(y - LEVEL_Y[level]) < 0.03
            mn, mx = w.cmin3[level], w.cmax3[level]
            under = np.any((mn[:, 0] - 0.02 <= x) & (x <= mx[:, 0] + 0.02) & (mn[:, 2] - 0.02 <= z)
                           & (z <= mx[:, 2] + 0.02) & (np.abs(mx[:, 1] - y) < 0.12))
            self.assertTrue(floor or under, f"{it.id} floats at {it.pos}")

    def test_every_note_has_text(self):
        from game.story import NOTES
        for it in self.world.items:
            if it.kind == "note":
                self.assertIn(it.note, NOTES)

    def test_gate_is_locked_and_blocks(self):
        g = self.world.gate
        self.assertTrue(g.locked)
        self.assertTrue(self.world.blocked(10.0, 27.0, 0.28, 0))
        self.assertEqual(len(g.leaf_objects()) > 10, True)

    def test_car_blocks_and_has_a_drive_path(self):
        w, car = self.world, self.world.car
        self.assertTrue(w.blocked(car.x, car.z, 0.28, 0))
        self.assertGreater(car.path_length, 25.0)
        x, z, yaw = car.drive_pose(car.path_length)
        self.assertGreater(z, 30.0)                                     # out past the gate
        for s in np.linspace(0, car.path_length, 40):
            px, pz, _ = car.drive_pose(s)
            self.assertTrue(np.isfinite([px, pz]).all())
        self.assertFalse(car.ready)
        objs = car.render_objects()                  # the car model (+ its inner shell) and the cabin boxes,
        self.assertTrue(any("mesh" in o for o in objs) or len(objs) > 20)   # or the all-box car
        self.assertGreater(len(objs), 12)

    def test_killer_does_not_spawn_inside_the_car(self):
        from game import config as C
        self.assertFalse(self.world.blocked(C.KILLER_SPAWN[0], C.KILLER_SPAWN[1], 0.28, 0))


class EndingReachabilityTests(unittest.TestCase):
    """Both escapes must be possible in order - and impossible to skip."""

    @classmethod
    def setUpClass(cls):
        from game.world import World
        cls.world = World()
        cls.start = (*cls.world.player_start, 0)

    def where(self, item_id):
        it = self.world.item(item_id)
        return it.pos[0], it.pos[2], self.world.rooms[it.room].level

    def reach(self, seen, item_id):
        x, z, lvl = self.where(item_id)
        return reaches(seen[0], seen[1], seen[2], x, z, lvl, 1.2)

    def test_on_foot(self):
        locked = ("front", "kitchen_pantry", "garage_door", "gate")
        s0 = flood(self.world, self.start, closed_doors=locked)
        self.assertTrue(self.reach(s0, "pantry_key"))
        self.assertTrue(self.reach(s0, "gate_key"))
        self.assertFalse(self.reach(s0, "front_key"), "front key reachable without the pantry key")
        s1 = flood(self.world, self.start, closed_doors=("front", "garage_door", "gate"))
        self.assertTrue(self.reach(s1, "front_key"))
        s2 = flood(self.world, self.start, closed_doors=("garage_door", "gate"))
        self.assertTrue(reaches(*s2, 10.0, 25.5, 0, 0.5), "gate unreachable after the front door")
        self.assertFalse(reaches(*s2, 10.0, 29.0, 0, 0.5), "walked through a locked gate")
        s3 = flood(self.world, self.start, closed_doors=("garage_door",))
        self.assertTrue(reaches(*s3, 10.0, 29.0, 0, 0.5), "no way out through the open gate")

    def test_by_car(self):
        locked = ("front", "kitchen_pantry", "garage_door", "gate")
        s0 = flood(self.world, self.start, closed_doors=locked)
        for item in ("garage_key", "fuel_can", "car_keys"):
            self.assertTrue(self.reach(s0, item), item)
        self.assertFalse(self.reach(s0, "battery"), "battery reachable without the pantry key")
        self.assertFalse(self.reach(s0, "spark_plugs"), "shed reachable without leaving the house")
        car = self.world.car
        self.assertTrue(reaches(*s0, car.x, car.z + 2.6, 0, 0.6), "car unreachable")
        s1 = flood(self.world, self.start, closed_doors=("front", "gate"))        # garage key used
        self.assertTrue(self.reach(s1, "spark_plugs"))
        s2 = flood(self.world, self.start, closed_doors=("front", "garage_door", "gate"))
        self.assertTrue(self.reach(s2, "battery"))


# --------------------------------------------------------------------------- killer + gun
class StunTests(unittest.TestCase):
    def test_each_shot_stuns_for_less_time(self):
        from game import config as C
        from game.killer import Killer, player_view
        from game.nav import NavGrid
        from game.world import World
        w = World()
        k = Killer(w, NavGrid(w), seed=3)
        k.wake()
        p = player_view(10.0, 13.0, 0, (10.0, 1.65, 13.0))
        times = []
        for _ in range(5):
            times.append(k.shot(10.0, 13.0, 0))
            self.assertEqual(k.state, "stunned")
            self.assertTrue(k.knocked)
            x0, z0 = k.x, k.z
            ev, t = [], 0.0
            while k.state == "stunned" and t < 30:
                ev += k.update(1 / 30, p)
                t += 1 / 30
                self.assertEqual((k.x, k.z), (x0, z0))              # he does not move while down
            self.assertNotEqual(k.state, "stunned")
            self.assertIn(("recovered",), ev)
            self.assertFalse(k.knocked)
        self.assertEqual(times[:4], list(C.GUN_STUN_TIMES))
        self.assertEqual(times[4], C.GUN_STUN_TIMES[-1])
        self.assertTrue(all(a >= b for a, b in zip(times, times[1:])))

    def test_dormant_killer_ignores_bullets(self):
        from game.killer import Killer
        from game.nav import NavGrid
        from game.world import World
        w = World()
        k = Killer(w, NavGrid(w))
        self.assertEqual(k.shot(1, 1, 0), 0.0)
        self.assertEqual(k.state, "dormant")


class RatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.nav import NavGrid
        from game.world import World
        cls.w = World()
        cls.nav = NavGrid(cls.w)

    def make(self):
        from game.rats import Rats
        return Rats(self.w, self.nav, seed=4)

    def view(self, x, z, level=0, hidden=None):
        from game.killer import player_view
        return player_view(x, z, level, (x, LEVEL_Y[level] + 1.65, z), hidden=hidden)

    def test_spawns_out_of_sight_and_comes_to_bite(self):
        rats = self.make()
        p = self.view(10.0, 7.0)
        rat = rats.spawn_near(p.x, p.z, 0, p.eye)
        self.assertIsNotNone(rat)
        self.assertFalse(self.w.has_sight(p.eye, (rat.x, rat.foot_y + 0.15, rat.z), 0))
        d0 = math.hypot(rat.x - p.x, rat.z - p.z)
        bites = []
        for _ in range(int(40 / (1 / 30))):
            bites += [e for e in rats.update(1 / 30, p, allow_spawn=False) if e[0] == "bite"]
            if bites:
                break
        d1 = math.hypot(rat.x - p.x, rat.z - p.z)
        self.assertLess(d1, d0)
        self.assertTrue(bites, f"rat never bit (distance {d1:.1f})")

    def test_one_hit_kills_and_the_body_disappears(self):
        rats = self.make()
        rat = rats.spawn_near(10.0, 7.0, 0, None, near=1.0, far=3.0)
        self.assertTrue(rats.damage(rat))
        self.assertFalse(rat.alive)
        self.assertEqual(rats.killed, 1)
        p = self.view(30.0, 30.0)
        for _ in range(int(14 / (1 / 30))):
            rats.update(1 / 30, p, allow_spawn=False)
        self.assertNotIn(rat, rats.rats)

    def test_rats_give_up_when_you_hide(self):
        rats = self.make()
        rat = rats.spawn_near(10.0, 7.0, 0, None, near=3.0, far=5.0)
        p = self.view(10.0, 7.0, hidden=object())
        rats.update(1 / 30, p, allow_spawn=False)
        self.assertEqual(rat.state, "flee")

    def test_spawn_timer_respects_the_maximum(self):
        from game import config as C
        rats = self.make()
        p = self.view(10.0, 7.0)
        for _ in range(int(C.RAT_FIRST_DELAY + 8 * C.RAT_SPAWN_EVERY[1]) * 2):
            rats.update(0.5, p)
            self.assertLessEqual(len(rats.alive), C.RAT_MAX)
        self.assertGreater(len(rats.rats), 0)

    def test_ray_and_stomp_hits(self):
        rats = self.make()
        rat = rats.spawn_near(10.0, 7.0, 0, None, near=1.0, far=1.2)
        eye = np.array([10.0, 1.65, 7.0])
        d = np.array([rat.x, rat.foot_y + 0.1, rat.z]) - eye
        hit = rats.ray_hit(eye, d / np.linalg.norm(d), 0, 10.0)
        self.assertIsNotNone(hit)
        self.assertIs(hit[0], rat)
        self.assertIn(rat, rats.in_front(10.0, 7.0, 0, rat.x - 10.0, rat.z - 7.0, 1.5))
        self.assertNotIn(rat, rats.in_front(10.0, 7.0, 0, 10.0 - rat.x, 7.0 - rat.z, 1.5))

    def test_rat_model(self):
        rats = self.make()
        rat = rats.spawn_near(10.0, 7.0, 0, None, near=1.0, far=3.0)
        parts = rats.render_parts(rat)
        self.assertGreater(len(parts), 8)
        for o in parts:
            self.assertTrue(np.isfinite(o["model"]).all())


# --------------------------------------------------------------------------- game loop
class GunAndItemGameTests(unittest.TestCase):
    def test_take_pistol_and_stun_the_killer(self):
        s = Script()
        s.start()
        s.at(lambda fk, g: take(g, "pistol", (-0.75, 0.6)))
        s.press("E")

        def killer_ahead(fk, g):
            k = g.killer
            k.wake()
            k.x, k.z, k.level, k.foot_y = 10.0, 5.0, 0, 0.0
            k.state, k.timer, k.after, k.spot_queue = "pause", 1e6, "patrol", []
            k._pause_total = k._spot_clock = 1e6
            teleport(g, 10.0, 9.5, 0)
            face(g, 10.0, 1.3, 5.0)
        s.at(killer_ahead)
        s.click()
        checks = {}
        s.at(lambda fk, g: checks.update(state=g.killer.state, knocked=g.killer.knocked, ammo=g.ammo,
                                         msg=g.message, shots=g.shots_fired))
        game, _, gl = run_game(s.f + 5, s.table)
        self.assertTrue(game.has_gun)
        self.assertEqual(checks["ammo"], 1)
        self.assertEqual(checks["shots"], 1)
        self.assertEqual(checks["state"], "stunned")
        self.assertTrue(checks["knocked"])
        self.assertIn("DOWN", checks["msg"])
        self.assertEqual(gl.uniform_errors, [])

    def test_walls_stop_bullets(self):
        s = Script()
        s.start()

        def setup(fk, g):
            g.has_gun, g.gun_out, g.ammo = True, True, 3
            k = g.killer
            k.wake()
            k.x, k.z, k.level, k.foot_y = 3.5, 12.5, 0, 0.0             # in the living room
            k.state, k.timer, k.spot_queue = "pause", 1e6, []
            k._pause_total = k._spot_clock = 1e6
            teleport(g, 10.0, 12.5, 0)                                    # entrance hall, wall between
            face(g, 3.5, 1.3, 12.5)
        s.at(setup)
        s.click()
        game, _, _ = run_game(s.f + 5, s.table)
        self.assertEqual(game.ammo, 2)
        self.assertFalse(game.killer.knocked)

    def test_empty_gun_clicks(self):
        s = Script()
        s.start()
        s.at(lambda fk, g: (setattr(g, "has_gun", True), setattr(g, "gun_out", True), setattr(g, "ammo", 0)))
        s.click()
        game, _, _ = run_game(s.f + 3, s.table)
        self.assertIn("NO BULLETS", game.message)

    def test_flashlight_swing_kills_a_rat(self):
        s = Script()
        s.start()
        holder = {}

        def setup(fk, g):
            teleport(g, 10.0, 7.0, 0)
            rat = g.rats.spawn_near(10.0, 7.0, 0, None, near=0.8, far=1.0)
            rat.state = "flee"
            rat.timer = 1e6
            holder["rat"] = rat
            face(g, rat.x, 0.1, rat.z)
        s.at(setup)
        s.click()
        game, _, _ = run_game(s.f + 3, s.table)
        self.assertFalse(holder["rat"].alive)
        self.assertEqual(game.rats.killed, 1)

    def test_ammo_and_first_aid(self):
        s = Script()
        s.start()
        s.at(lambda fk, g: take(g, "ammo_living", (0.0, 0.8)))
        s.press("E")
        s.at(lambda fk, g: take(g, "medkit_dining", (0.0, -0.85)))
        s.press("E")
        s.at(lambda fk, g: setattr(g, "health", 1))
        s.press("H")
        game, _, _ = run_game(s.f + 3, s.table)
        self.assertEqual(game.ammo, 2)
        self.assertEqual(game.health, 2)
        self.assertEqual(game.medkits, 0)
        self.assertTrue(game.world.item("ammo_living").taken)

    def test_reading_a_note_freezes_the_house(self):
        s = Script()
        s.start()
        s.at(lambda fk, g: take(g, "note_welcome", (0.0, -0.85)))
        s.press("E")
        got = {}

        def check(fk, g):
            got["reading"] = g.reading
            got["t"] = g.play_time
            fk.press("W")
        s.at(check, 20)
        s.at(lambda fk, g: got.update(t2=g.play_time, z=float(g.player.position[2])), 1)
        s.at(lambda fk, g: fk.release("W"))
        s.press("E")
        game, _, gl = run_game(s.f + 3, s.table)
        self.assertIsNotNone(got["reading"])
        self.assertEqual(got["t"], got["t2"])                       # time stands still while you read
        self.assertIsNone(game.reading)
        self.assertFalse(game.world.item("note_welcome").taken)     # notes stay where they are
        self.assertTrue(game.world.item("note_welcome").read)
        self.assertEqual(gl.uniform_errors, [])


class EndingGameTests(unittest.TestCase):
    def test_car_ending(self):
        """Collect every part, put them back, open the garage, start the car and drive out."""
        s = Script()
        s.start()
        offsets = {"battery": (0.0, -0.9), "spark_plugs": (-0.85, 0.0), "fuel_can": (-0.85, 0.0),
                   "car_keys": (0.0, 0.85), "garage_key": (0.9, 0.0)}
        for part, off in offsets.items():
            s.at(lambda fk, g, part=part, off=off: take(g, part, off))
            s.press("E")

        def at_car(fk, g):
            car = g.world.car
            teleport(g, car.x, car.z + 2.75, 0)
            face(g, car.x, 0.9, car.z + 1.6)
        s.at(at_car)
        for _ in range(4):
            s.press("E")
        mid = {}
        s.at(lambda fk, g: mid.update(prompt=g.prompt, installed=set(g.world.car.installed)))

        def to_garage_door(fk, g):
            teleport(g, 24.0, 14.6, 0)
            face(g, 24.0, 1.2, 16.0)
        s.at(to_garage_door)
        s.press("E")                                                 # unlock
        s.press("E")                                                 # open
        s.at(at_car, 60)
        s.press("E")                                                 # start + drive
        game, _, gl = run_game(s.f + 60 * 20, s.table)
        self.assertEqual(mid["installed"], set(game.world.car.parts))
        self.assertIn("OPEN THE GARAGE", mid["prompt"])
        self.assertEqual(game.state, "victory")
        self.assertEqual(game.ending, "car")
        self.assertFalse(game.world.gate.locked)                     # you crashed through it
        self.assertEqual(gl.uniform_errors, [])

    def test_car_will_not_start_with_parts_missing(self):
        s = Script()
        s.start()

        def at_car(fk, g):
            car = g.world.car
            teleport(g, car.x, car.z + 2.75, 0)
            face(g, car.x, 0.9, car.z + 1.6)
        s.at(at_car)
        s.press("E")
        game, _, _ = run_game(s.f + 3, s.table)
        self.assertEqual(game.state, "playing")
        self.assertIn("MISSING", game.message)

    def test_gate_needs_its_key(self):
        s = Script()
        s.start()

        def to_gate(fk, g):
            teleport(g, 10.0, 25.2, 0)
            face(g, 10.0, 1.0, 27.0)
            fk.press("E")
        s.at(to_gate)
        s.at(lambda fk, g: (fk.release("E"), fk.press("W")), 1)
        game, _, _ = run_game(s.f + 200, s.table)
        self.assertTrue(game.world.gate.locked)
        self.assertEqual(game.state, "playing")
        self.assertLess(float(game.player.position[2]), 27.0)


# --------------------------------------------------------------------------- story (Phase 5/6)
class FontAndDialogueTests(unittest.TestCase):
    def test_lowercase_and_descenders(self):
        from game import font
        atlas = font.build_atlas()
        for ch in "abcdefghijklmnopqrstuvwxyz\"';*#&":
            u0, v0, u1, v1 = font.glyph_uv(ch)
            cell = atlas[int(v0 * font.ATLAS_H):int(v1 * font.ATLAS_H), int(u0 * font.ATLAS_W):int(u1 * font.ATLAS_W)]
            self.assertGreater(cell.sum(), 0, ch)
        for ch in "gjpqy":                                           # descenders reach below the baseline
            u0, v0, u1, v1 = font.glyph_uv(ch)
            y0 = int(v0 * font.ATLAS_H)
            self.assertGreater(atlas[y0 + 7:y0 + 9, int(u0 * font.ATLAS_W):int(u1 * font.ATLAS_W)].sum(), 0, ch)

    def test_wrap(self):
        from game import font
        text = "The quick brown fox jumps over the lazy dog near the old house in the forest."
        lines = font.wrap(text, 120, 1)                              # 20 characters per line
        self.assertTrue(all(len(l) <= 20 for l in lines))
        self.assertEqual(" ".join(lines), text)
        self.assertEqual(font.wrap("a\nb", 100, 1), ["a", "b"])
        self.assertTrue(all(len(l) <= 5 for l in font.wrap("abcdefghijkl", 30, 1)))

    def test_dialogue_types_then_advances(self):
        from game.dialogue import Dialogue
        done = []
        d = Dialogue()
        d.start([("A", "Hello there."), ("", "Second.")], on_done=lambda: done.append(1), scene="x")
        self.assertTrue(d.active)
        self.assertEqual(d.visible, "")
        d.advance()                                                  # the press that opened it is ignored
        self.assertEqual(d.index, 0)
        d.update(0.15)
        self.assertTrue(d.typing)
        d.advance()                                                  # first press completes the sentence
        self.assertEqual(d.visible, "Hello there.")
        d.update(0.2)
        d.advance()                                                  # second press goes on
        self.assertEqual(d.speaker, "")
        d.update(1.0)
        d.advance()
        self.assertFalse(d.active)
        self.assertEqual(done, [1])
        self.assertIn("x", d.history)

    def test_every_scene_line_fits_the_box(self):
        from game import font, story
        for name, lines in story.SCENES.items():
            for speaker, text in lines:
                self.assertLessEqual(len(font.wrap(text, 924, 3)), 3, (name, text))

    def test_story_firsts_point_to_scenes(self):
        from game import story
        for key, scene in story.FIRSTS.items():
            self.assertIn(scene, story.SCENES, key)

    def test_all_procedural_sounds_are_clean(self):
        from game.audio import SoundBank
        for name, variants in SoundBank(22050).build().items():
            for v in variants:
                self.assertTrue(np.isfinite(v).all(), name)
                self.assertGreater(len(v), 100, name)


class StoryGameTests(unittest.TestCase):
    def test_wake_dialogue_freezes_until_read(self):
        s = Script()
        s.press("TAB")                                               # skip the intro
        got = {}
        s.at(lambda fk, g: (got.update(active=g.dialogue.active, scene=g.dialogue.scene), fk.press("W")), 40)
        s.at(lambda fk, g: (got.update(z=float(g.player.position[2])), fk.release("W")), 30)
        for _ in range(12):
            s.click()
            s.at(lambda fk, g: None, 6)
        game, _, gl = run_game(s.f + 5, s.table, story=True)
        self.assertTrue(got["active"])
        self.assertEqual(got["scene"], "wake")
        self.assertAlmostEqual(got["z"], 13.2, places=3)            # could not walk during the scene
        self.assertFalse(game.dialogue.active)
        self.assertIn("wake", game.dialogue.history)
        self.assertEqual(gl.uniform_errors, [])

    def test_first_pickup_plays_a_scene_once(self):
        s = Script()
        s.press("TAB")

        def skip(fk, g):
            g.dialogue.skip_all()
            g.story_pending.clear()
        s.at(skip, 10)
        s.at(lambda fk, g: take(g, "garage_key", (0.9, 0.0)))
        s.press("E")
        seen = {}
        s.at(lambda fk, g: seen.update(scene=g.dialogue.scene, active=g.dialogue.active), 10)
        game, _, _ = run_game(s.f + 3, s.table, story=True)
        self.assertTrue(seen["active"])
        self.assertEqual(seen["scene"], "garage_key")

    def test_intro_plays_through_to_the_house(self):
        """ENTER starts the intro; do every task; it ends in the house."""
        s = Script()
        s.press("ENTER")
        log = []

        def drive(fk, g):
            it = g.intro
            log.append(it.step)
            if g.dialogue.active:
                g.dialogue.skip_all()
            if it.step == "station":
                if it.task == "refuel":
                    it._act("pump")
                    it.fuel = 1.0
                elif it.task == "pay":
                    it._act("clerk")
                elif it.task == "leave":
                    it._act("car")
            elif it.step == "drive":
                it.skip_drive()
            elif it.step == "parked":
                if it.sub == "looking":
                    it.sub_t = 99.0
                elif it.sub == "crank":
                    it.crank_t = 99.0

        for i in range(160):
            if i < 150:
                s.at(lambda fk, g: drive(fk, g) if g.state == "intro" else None, 6)
        game, _, gl = run_game(s.f + 30, s.table, story=True)
        self.assertIn("station", log)
        self.assertIn("drive", log)
        self.assertIn("parked", log)
        self.assertEqual(game.state, "playing")
        self.assertTrue(game.intro.has_coffee)
        self.assertEqual(gl.uniform_errors, [])

    def test_tab_skips_the_intro(self):
        s = Script()
        s.press("ENTER")
        s.at(lambda fk, g: None, 30)
        s.press("TAB")
        game, _, _ = run_game(s.f + 3, s.table, story=True)
        self.assertEqual(game.state, "playing")

    def test_intro_station_walk_and_hotspots(self):
        s = Script()
        s.press("ENTER")
        got = {}

        def setup(fk, g):
            g.dialogue.skip_all()
            p = g.intro.p
            p.position[0], p.position[2] = 9.0, 3.0
            eye = p.eye_position(0)
            d = np.array([10.0, 1.1, 3.0]) - eye
            p.yaw = math.degrees(math.atan2(d[2], d[0]))
            p.pitch = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
            p.refresh_direction()
        s.at(setup)
        s.at(lambda fk, g: got.update(prompt=g.intro.prompt), 2)
        s.press("E")
        s.at(lambda fk, g: got.update(fueling=g.intro.fueling), 2)
        s.at(lambda fk, g: (fk.press("W"), got.update(x0=float(g.intro.p.position[0]))), 2)
        game, _, _ = run_game(s.f + 30, s.table, story=True)
        self.assertEqual(game.state, "intro")
        self.assertIn("FILL", got["prompt"])
        self.assertTrue(got["fueling"])


if __name__ == "__main__":
    unittest.main()
