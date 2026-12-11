"""Headless tests for navigation, the killer's senses and AI, and hiding."""
import math
import os
import sys
import time
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game import config as C                          # noqa: E402
from game.entities import Player                      # noqa: E402
from game.killer import Killer, player_view           # noqa: E402
from game.nav import NavGrid                          # noqa: E402
from game.world import World                          # noqa: E402

DT = 1 / 30


def pview(x, z, level, **kw):
    eye_y = C.LEVEL_Y[level] + 1.65
    return player_view(x, z, level, (x, eye_y, z), **kw)


def make(seed=1):
    w = World()
    nav = NavGrid(w)
    k = Killer(w, nav, seed=seed)
    k.wake()
    return w, nav, k


def place(k, x, z, level, state="patrol", freeze=False):
    k.x, k.z, k.level = x, z, level
    k.foot_y = C.LEVEL_Y[level]
    k.state, k.goal, k.path, k.search = state, None, [], None
    k.awareness = 0.0
    k.room = k.world.room_at(x, z, level)
    if freeze:                                   # stand still and look around (for sense tests)
        k.state, k.timer, k.after, k.spot_queue = "pause", 1e6, "patrol", []
        k._pause_total, k._spot_clock = 1e6, 1e6


def run(w, k, p, seconds, stop=None):
    events = []
    for _ in range(int(seconds / DT)):
        w.update(DT)
        ev = k.update(DT, p)
        events += ev
        if stop and any(e[0] == stop for e in ev):
            break
    return events


class NavTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = World()
        cls.nav = NavGrid(cls.w)

    def test_paths_cross_levels(self):
        for goal in ((10, 8, 2), (17, 6.6, 1), (10, 6.0, 0), (3, 12, 0)):
            p = self.nav.find_path((24, 14.2, 0), goal, partial=False)
            self.assertIsNotNone(p, goal)
        p = self.nav.find_path((24, 14.2, 0), (10, 8, 2), partial=False)
        self.assertEqual({q[2] for q in p}, {0, 1, 2})

    def test_locked_doors_make_rooms_unreachable(self):
        for d in self.w.doors:
            d.locked = bool(d.locked_by)
        blocked = self.nav.locked_cells()
        self.assertIsNone(self.nav.find_path((24, 14.2, 0), (3, 5, -1), blocked, partial=False))
        self.assertIsNone(self.nav.find_path((24, 14.2, 0), (10, 22, 0), blocked, partial=False))
        next(d for d in self.w.doors if d.id == "kitchen_pantry").locked = False
        blocked = self.nav.locked_cells()
        self.assertIsNotNone(self.nav.find_path((24, 14.2, 0), (3, 5, -1), blocked, partial=False))
        for d in self.w.doors:
            d.locked = bool(d.locked_by)

    def test_partial_path_goes_to_the_closest_reachable_cell(self):
        for d in self.w.doors:
            d.locked = bool(d.locked_by)
        p = self.nav.find_path((3, 12, 0), (3, 5, -1), self.nav.locked_cells(), partial=True)
        self.assertIsNotNone(p)
        self.assertEqual(p[-1][2], 0)                      # stops on the ground floor

    def test_paths_never_cut_through_walls(self):
        p = self.nav.find_path((24, 14.2, 0), (17, 6.6, 1), partial=False)
        for a, b in zip(p, p[1:]):
            if a[2] == b[2]:
                self.assertTrue(self.w.segment_clear(a[2], a[:2], b[:2], 0.27), (a, b))

    def test_search_is_time_sliced(self):
        se = self.nav.begin_search((24, 14.2, 0), (10, 8, 2), (), partial=True)
        frames = 0
        t0 = time.perf_counter()
        slice_ms = []
        while True:
            t = time.perf_counter()
            done = se.run(500)
            slice_ms.append((time.perf_counter() - t) * 1000)
            frames += 1
            if done:
                break
        self.assertGreater(frames, 1)                       # it really is spread over several frames
        self.assertLess(max(slice_ms), 25.0)
        self.assertIsNotNone(se.path)


class SenseTests(unittest.TestCase):
    def setUp(self):
        self.w, self.nav, self.k = make()

    def test_sees_player_in_the_same_open_room(self):
        place(self.k, 10, 13, 0, freeze=True)
        self.k.yaw = 0.0                                   # facing +z
        self.assertTrue(self.k.can_see(pview(10, 15.0, 0)))

    def test_walls_block_sight(self):
        place(self.k, 10, 13, 0)
        self.assertFalse(self.k.can_see(pview(3, 13, 0)))  # living room, closed door in between

    def test_cannot_see_behind_unless_very_close(self):
        place(self.k, 10, 13, 0, freeze=True)
        self.k.yaw = math.pi                               # facing -z (away from the player)
        self.assertFalse(self.k.can_see(pview(10, 15.7, 0)))
        self.assertTrue(self.k.can_see(pview(10, 14.0, 0)))  # inside the near-sense range

    def test_hidden_player_is_never_seen(self):
        place(self.k, 10, 13, 0)
        spot = self.w.hide_spots[0]
        self.assertFalse(self.k.can_see(pview(10, 14.0, 0, hidden=spot)))

    def test_other_level_not_seen(self):
        place(self.k, 10, 13, 0)
        self.assertFalse(self.k.can_see(pview(10, 14.0, 1)))

    def test_noticing_takes_time_then_chase_starts(self):
        place(self.k, 10, 11.6, 0, freeze=True)
        self.k.yaw = 0.0
        p = pview(10, 15.0, 0, sprinting=False)
        self.assertLess(self.k.awareness, 1.0)
        ev = run(self.w, self.k, p, 6.0, stop="spotted")
        self.assertIn("spotted", [e[0] for e in ev])
        self.assertEqual(self.k.state, "chase")

    def test_crouching_is_noticed_more_slowly(self):
        times = {}
        for crouch in (False, True):
            w, nav, k = make()
            place(k, 10, 11.6, 0, freeze=True)
            k.yaw = 0.0
            p = pview(10, 15.5, 0, crouching=crouch)
            n = 0
            while k.state != "chase" and n < 600:
                w.update(DT)
                k.update(DT, p)
                n += 1
            times[crouch] = n
        self.assertGreater(times[True], times[False])

    def test_hearing_radius_and_levels(self):
        place(self.k, 10, 8, 0)
        self.assertFalse(self.k.hear(10, 30, 0, 6.0))
        self.assertFalse(self.k.hear(10, 8, 2, 6.0))       # two floors up: counts as 8 m extra
        self.assertTrue(self.k.hear(10, 5, 0, 6.0))
        self.assertEqual(self.k.state, "investigate")

    def test_sprinting_is_heard_from_further_away_than_walking(self):
        self.assertGreater(C.NOISE_SPRINT, C.NOISE_WALK)
        self.assertGreater(C.NOISE_WALK, C.NOISE_CROUCH)

    def test_investigating_a_noise_ends_with_a_look_around(self):
        place(self.k, 10, 8, 0)
        self.k.hear(10, 4.5, 0, 6.0)
        p = pview(3, 5, 1)                                  # far away upstairs
        closest, states = 99.0, set()
        for _ in range(int(12 / DT)):
            self.w.update(DT)
            self.k.update(DT, p)
            states.add(self.k.state)
            closest = min(closest, math.hypot(self.k.x - 10, self.k.z - 4.5))
        self.assertIn("investigate", states)
        self.assertIn("pause", states)                      # stopped to look around when he got there
        self.assertLess(closest, 1.2)


class BehaviourTests(unittest.TestCase):
    def test_patrol_roams_the_house(self):
        for seed in (3, 11):
            w, nav, k = make(seed)
            p = pview(3.0, 5.0, 1, room="children")
            seen = set()
            for _ in range(int(240 / DT)):
                w.update(DT)
                k.update(DT, p)
                seen.add(k.room)
                self.assertFalse(w.blocked(k.x, k.z, 0.2, k.level, ignore_doors=True), (seed, k.x, k.z))
                if k.state in ("chase", "attack"):
                    break
            self.assertGreaterEqual(len(seen - {None}), 5, (seed, seen))

    def test_opens_closed_doors_on_his_way(self):
        w, nav, k = make()
        place(k, 17, 12.5, 0)                                # dining room
        k._set_goal((10, 14, 0), immediate=True)             # entrance hall, behind a closed door
        k.state = "investigate"
        closest = 99.0
        for _ in range(int(25 / DT)):
            w.update(DT)
            k.update(DT, pview(3, 5, 1))
            closest = min(closest, math.hypot(k.x - 10, k.z - 14))
        door = next(d for d in w.doors if d.id == "ent_dining")
        self.assertGreater(door.target, 0)
        self.assertLess(closest, 1.5)                      # he made it through the door

    def test_does_not_open_locked_doors(self):
        w, nav, k = make()
        place(k, 3.5, 5.0, 0)                                # kitchen, pantry door is locked
        k.state = "investigate"
        k._set_goal((3.5, 1.5, 0), immediate=True)
        run(w, k, pview(3, 5, 1), 15)
        door = next(d for d in w.doors if d.id == "kitchen_pantry")
        self.assertTrue(door.locked)
        self.assertEqual(door.target, 0.0)
        self.assertGreater(k.z, 3.0)

    def test_chase_catches_a_standing_player(self):
        w, nav, k = make(4)
        place(k, 10, 4.5, 0)
        k.yaw = 0.0
        p = pview(10, 9.5, 0)
        ev = run(w, k, p, 10.0, stop="hit")
        names = [e[0] for e in ev]
        self.assertIn("spotted", names)
        self.assertIn("hit", names)

    def test_chase_speed_is_between_walking_and_sprinting(self):
        self.assertGreater(C.KILLER_CHASE_SPEED, C.WALK_SPEED)
        self.assertLess(C.KILLER_CHASE_SPEED, C.SPRINT_SPEED)

    def test_losing_the_player_leads_to_search_then_patrol(self):
        w, nav, k = make(5)
        place(k, 10, 4.5, 0)
        k.yaw = 0.0
        run(w, k, pview(10, 9.5, 0), 3.0, stop="spotted")
        self.assertEqual(k.state, "chase")
        far = pview(3, 5, -1)                                # player vanishes into the locked cellar
        states = set()
        for _ in range(int(60 / DT)):
            w.update(DT)
            k.update(DT, far)
            states.add(k.state)
        self.assertIn("search", states)
        self.assertEqual(k.state in ("patrol", "pause", "investigate", "search"), True)
        self.assertLess(k.awareness, 1.0)

    def test_locked_cellar_is_a_safe_room(self):
        w, nav, k = make(6)
        place(k, 3.5, 6.0, 0)
        p = pview(3, 5, -1)
        k.awareness = 1.0
        k.last_known = (3, 5, -1)
        k._begin_chase([])
        run(w, k, p, 20)
        self.assertEqual(k.level, 0)

    def test_attack_has_a_windup(self):
        w, nav, k = make(4)
        place(k, 10, 8.0, 0)
        k.yaw = 0.0
        k.awareness, k.state = 1.0, "chase"
        k.last_known = (10, 9.0, 0)
        p = pview(10, 9.0, 0)
        first_hit = None
        t = 0.0
        while t < 3.0:
            w.update(DT)
            ev = k.update(DT, p)
            t += DT
            if any(e[0] == "hit" for e in ev):
                first_hit = t
                break
        self.assertIsNotNone(first_hit)
        self.assertGreaterEqual(first_hit, C.KILLER_WINDUP * 0.9)     # the player gets a warning

    def test_render_parts_are_valid(self):
        w, nav, k = make()
        for state in ("patrol", "chase", "attack", "check_hide"):
            k.state = state
            k.attack_t = 0.3
            parts = k.render_parts()
            self.assertGreaterEqual(len(parts), 16)
            for part in parts:
                self.assertTrue(np.isfinite(part["model"]).all())
                self.assertGreater(abs(np.linalg.det(part["model"][:3, :3])), 1e-9)

    def test_killer_never_lands_on_the_player_start(self):
        w, nav, k = make()
        sx, sz = w.player_start
        self.assertGreater(math.hypot(k.x - sx, k.z - sz), 8.0)


class HidingTests(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.nav = NavGrid(self.w)

    def spot(self, sid):
        return next(h for h in self.w.hide_spots if h.id == sid)

    def test_there_are_enough_hiding_spots(self):
        self.assertGreaterEqual(len(self.w.hide_spots), 6)
        self.assertGreaterEqual({h.kind for h in self.w.hide_spots}, {"wardrobe", "bed"})
        self.assertGreaterEqual(len({h.room for h in self.w.hide_spots}), 4)

    def test_entry_points_are_free_and_face_the_room(self):
        for h in self.w.hide_spots:
            self.assertFalse(self.w.blocked(h.enter[0], h.enter[1], 0.28, h.level, ignore_doors=True), h.id)
            lo, hi = h.aabb
            self.assertTrue(lo[0] - 0.01 <= h.inside[0] <= hi[0] + 0.01 and lo[2] - 0.01 <= h.inside[1] <= hi[2] + 0.01)

    def test_hiding_spots_can_be_picked(self):
        h = self.spot("hide_2")                                # master bedroom wardrobe
        eye = np.array([h.enter[0], C.LEVEL_Y[h.level] + 1.6, h.enter[1]])
        direction = np.array([h.inside[0] - h.enter[0], -0.1, h.inside[1] - h.enter[1]])
        direction /= np.linalg.norm(direction)
        hit = self.w.pick(eye, direction, h.level)
        self.assertIsNotNone(hit)
        self.assertEqual(hit[0], "hide")
        h.occupied = True
        self.assertIsNone(self.w.pick(eye, direction, h.level))

    def found_fraction(self, spot_id, trials=80, **view):
        found = 0
        for seed in range(trials):
            w = World()
            nav = NavGrid(w)
            k = Killer(w, nav, seed=seed)
            k.wake()
            spot = next(h for h in w.hide_spots if h.id == spot_id)
            x, z = spot.enter
            place(k, x + 0.0, z + 1.5 if spot.kind == "wardrobe" else z + 0.5, spot.level)
            k.room = spot.room
            k.saw_enter = view.pop("saw_enter_flag", None) and spot
            k._begin_pause("patrol")
            p = pview(spot.inside[0], spot.inside[1], spot.level, hidden=spot,
                      holding_breath=view.get("holding_breath", False))
            view2 = dict(view)
            ev = run(w, k, p, 8.0, stop="found")
            if any(e[0] == "found" for e in ev):
                found += 1
        return found / trials

    def test_hiding_unseen_usually_works_but_not_always(self):
        f = self.found_fraction("hide_0")
        self.assertGreater(f, 0.1)
        self.assertLess(f, 0.9)

    def test_holding_your_breath_helps(self):
        normal = self.found_fraction("hide_0", trials=100)
        breath = self.found_fraction("hide_0", trials=100, holding_breath=True)
        self.assertLess(breath, normal)

    def test_being_seen_going_in_means_he_checks(self):
        w = World()
        nav = NavGrid(w)
        k = Killer(w, nav, seed=2)
        k.wake()
        spot = next(h for h in w.hide_spots if h.id == "hide_0")
        place(k, 5.7, 12.5, 0, "chase")
        k.awareness = 1.0
        k.on_player_hide(spot, seen=True)
        self.assertEqual(k.state, "check_hide")
        p = pview(spot.inside[0], spot.inside[1], 0, hidden=spot)
        ev = run(w, k, p, 10.0, stop="found")
        self.assertIn("found", [e[0] for e in ev])


class PlayerCrouchTests(unittest.TestCase):
    def test_crouching_is_slower_and_lower(self):
        w = World()
        walk, crouch = Player(w.player_start), Player(w.player_start)
        for _ in range(60):
            walk.update(1 / 60, 1, 0, False, w)
            crouch.update(1 / 60, 1, 0, True, w, crouch=True)
        self.assertGreater(13.2 - float(crouch.position[2]), 1.0)
        self.assertLess(float(crouch.position[2]), float(walk.position[2]) + 3.0)
        self.assertGreater(float(walk.position[1]) - float(crouch.position[1]), 0.4)
        self.assertFalse(crouch.sprinting)


if __name__ == "__main__":
    unittest.main()
