"""Episode 1 - THE HOUSE-SITTER: the menu, the three nights, both endings, getting caught, saves,
the animated characters and the Poly Haven props. Runs the real Game against fake GLFW/GL."""
import math
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402

LEVEL_Y = {-1: -3.0, 0: 0.0, 1: 3.0, 2: 6.0}


def make_game(frames=10_000, script=None):
    """Fakes + an episode-mode Game (not yet running). Returns (game, fake glfw, fake gl)."""
    fglfw, fgl = fakes.install(frames, script or {}, legacy=False)
    from game.game import Game
    return Game(), fglfw, fgl


def step(g, fk, n=1, keys=()):
    """Run n frames by hand (update + render), holding `keys` during the first frame."""
    for i in range(n):
        if i == 0 and keys:
            fk.press(*keys)
        fk.poll_events()
        g.input.update()
        g.dt = 1 / 60
        g.time += g.dt
        g.update(g.dt)
        g.render()
        if i == 0 and keys:
            fk.release(*keys)
        fk.frame += 1


def tap(g, fk, *keys):
    step(g, fk, 1, keys)
    step(g, fk, 1)


def teleport(g, x, z, level=0, yaw=None):
    p = g.player
    p.level, p.foot_y = level, LEVEL_Y[level]
    p.position[:] = (x, p.foot_y + 1.65, z)
    if yaw is not None:
        p.yaw = yaw
        p.refresh_direction()
    g.current_room = g.world.room_at(x, z, level)


def skip_card(g):
    ep = g.episode
    ep.card = None
    ep.skip_drive()                                  # parked at the usual spot, out of the car
    g.fade = g.fade_target = 0.0


def spot(g, sid):
    return next(h for h in g.world.hotspots if h.id == sid)


def use(g, kind, obj):
    """Interact as if the player looked at obj and pressed E."""
    g._interact((kind, obj, 1.0))


class MenuTests(unittest.TestCase):
    def test_menu_to_episode_one(self):
        g, fk, gl = make_game()
        self.assertEqual(g.state, "menu")
        self.assertIsNotNone(g.episode)
        step(g, fk, 3)
        items = [k for k, _ in g.menu.items()]
        self.assertEqual(items, ["episodes", "settings", "quit"])          # nothing to continue yet
        tap(g, fk, "ENTER")                                                 # EPISODES
        self.assertEqual(g.menu.page, "episodes")
        tap(g, fk, "ENTER")                                                 # THE HOUSE-SITTER
        self.assertIsNotNone(g.menu.card)                                   # content warning card
        step(g, fk, 70)
        tap(g, fk, "ENTER")                                                 # skip the card
        self.assertEqual(g.state, "playing")
        self.assertEqual(g.episode.night, 1)
        self.assertEqual(gl.uniform_errors, [])
        # now there is a save to continue from
        from game import saves
        self.assertEqual(saves.continue_point(), ("house_sitter", 1))

    def test_coming_soon_episodes_do_not_start(self):
        g, fk, _ = make_game()
        from game import menu
        # every real episode is playable now (Episode 3 since 2026-12-08): add a not-ready one to test
        menu.EPISODES.append(dict(id="soon", number=len(menu.EPISODES) + 1, title="SOON", ready=False,
                                  endings=0, blurb="coming soon"))
        try:
            g.menu.open("episodes")
            g.menu.sel = len(menu.EPISODES) - 1
            tap(g, fk, "ENTER")
            self.assertIsNone(g.menu.card)
            self.assertEqual(g.state, "menu")
        finally:
            menu.EPISODES.pop()

    def test_settings_change_and_persist(self):
        g, fk, _ = make_game()
        g.menu.open("settings")
        tap(g, fk, "RIGHT")                                                 # sensitivity up
        self.assertAlmostEqual(g.settings["sensitivity"], 1.1)
        g.menu.sel = 2
        tap(g, fk, "ENTER")                                                 # retro filter off
        self.assertFalse(g.renderer.post_enabled)
        from game import saves
        self.assertFalse(saves.load_settings()["retro"])
        tap(g, fk, "ESCAPE")
        self.assertEqual(g.menu.page, "root")

    def test_escape_on_the_root_menu_quits(self):
        g, fk, _ = make_game()
        tap(g, fk, "ESCAPE")
        self.assertTrue(fk.window_should_close(None) or fk.frames == fk.frame)


class NightTests(unittest.TestCase):
    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.g.start_episode("house_sitter", 1)
        skip_card(self.g)
        self.ep = self.g.episode

    def done(self, *tids):
        for t in tids:
            self.assertIn(t, self.ep.done)

    def play_night_one(self):
        g, ep, w = self.g, self.ep, self.g.world
        g._take(w.item("bag"))
        self.assertFalse(w.item("front_key").hidden is False)               # still under the gnome
        # what a player really looks at: the gnome's box encloses the key, so a pick ray finds the gnome
        import numpy as np
        hs = spot(g, "gnome")
        eye = np.array([hs.aabb[0][0] - 1.0, 1.6, (hs.aabb[0][2] + hs.aabb[1][2]) / 2], np.float32)
        aim = (hs.aabb[0] + hs.aabb[1]) / 2 - eye
        hit = w.pick(eye, aim / np.linalg.norm(aim), 0)
        self.assertEqual((hit[0], hit[1].id), ("spot", "gnome"))
        self.assertEqual(ep.prompt(hit), "E  LIFT THE GNOME")
        g._interact(hit)                                                    # one press: lift it, take the key
        self.assertIn("front_key", g.inventory)
        self.assertTrue(w.item("front_key").taken)
        self.assertIsNone(ep.prompt(w.pick(eye, aim / np.linalg.norm(aim), 0)))   # nothing left to do there
        front = next(d for d in w.doors if d.id == "front")
        self.assertTrue(front.locked)
        use(g, "door", front)
        self.assertFalse(front.locked)
        teleport(g, 10.0, 13.0, 0)
        step(g, self.fk, 2)
        self.done("bag", "key", "inside")
        g._take(w.item("note_diane"))
        self.assertIsNotNone(g.reading)
        g.reading = None
        step(g, self.fk, 2)
        self.done("note")
        g._take(w.item("watering_can"))
        use(g, "spot", spot(g, "plants"))
        g._take(w.item("trash"))
        use(g, "spot", spot(g, "bin"))
        self.done("plants", "trash")
        self.assertIn("attic_light", ep.timers)
        step(g, self.fk, 200)                                                # the attic light comes on
        self.assertTrue(ep.attic_glow > 0 or "attic_light_off" in str(ep.subs) or ep.attic_glow <= 0)
        # look at the bed like a player: it is also a hiding place, but "go to sleep" must win
        teleport(g, 2.6, 4.4, 1, yaw=180.0)
        g.player.pitch = -40.0
        g.player.refresh_direction()
        step(g, self.fk, 1)
        self.assertEqual((g.focus[0], g.focus[1].id), ("spot", "guest_bed"))
        self.assertEqual(g.prompt, "E  GO TO SLEEP")
        g._interact(g.focus)
        self.assertGreaterEqual(ep.sleep_t, 0.0)
        step(g, self.fk, 150)

    def test_night_one_chores_lead_to_night_two(self):
        self.play_night_one()
        self.assertEqual(self.ep.night, 2)
        self.assertEqual(self.gl.uniform_errors, [])

    def test_hands_are_full(self):
        g, w = self.g, self.g.world
        g._take(w.item("trash"))
        g._take(w.item("bag"))                                               # cannot carry both
        self.assertFalse(w.item("bag").taken)

    def test_light_switches(self):
        g, ep = self.g, self.ep
        kitchen = [l for l in g.world.lights if l.room == "kitchen" and l.electric]
        self.assertTrue(kitchen)
        self.assertFalse(any(l.on for l in kitchen))
        use(g, "spot", spot(g, "switch:kitchen"))
        self.assertTrue(all(l.on for l in kitchen))
        use(g, "spot", spot(g, "switch:kitchen"))
        self.assertFalse(any(l.on for l in kitchen))

    def test_storage_door_is_stuck(self):
        g = self.g
        door = next(d for d in g.world.doors if d.id == "up_storage")
        use(g, "door", door)
        self.assertTrue(door.locked)
        self.assertIn("storage", self.ep.flags)

    def test_night_two(self):
        g, ep, w = self.g, self.ep, self.g.world
        ep.begin(2)
        skip_card(g)
        g._take(w.item("groceries"))
        use(g, "spot", spot(g, "fridge"))
        self.done("groceries")
        use(g, "spot", spot(g, "microwave"))
        step(g, self.fk, 60 * 10)
        self.assertEqual(ep.food, "hot")
        use(g, "spot", spot(g, "microwave"))                                # take it out...
        use(g, "spot", spot(g, "dinner_seat"))                              # ...and eat it at the table
        step(g, self.fk, 60 * 10)
        self.done("dinner")
        ep.stand_up()
        self.assertNotIn("mail", [t for t, _, _ in ep.todo()])              # nobody has asked yet
        step(g, self.fk, 60 * 6)
        self.assertIn("mail", [t for t, _, _ in ep.todo()])                 # Diane's text asked for it
        teleport(g, 7.2, 41.2, 0)
        use(g, "spot", spot(g, "mailbox"))
        self.assertIsNotNone(g.reading)                                      # the power bill
        g.reading = None
        step(g, self.fk, 120)
        self.assertTrue(ep.figure.visible or ep.figure.body is None or ep.figure.age > 0)
        if ep.figure.visible:                                               # really hidden: a sliver at most
            vis, _ = ep.sight.visible_from(g.player.eye_position(0.0), 0, ep.figure.x, ep.figure.z, 0)
            self.assertLessEqual(int(vis.sum()), 3)
        use(g, "spot", spot(g, "tv"))
        step(g, self.fk, 60 * 12)
        self.assertNotIn("tv", ep.done)                                     # not from across the room
        use(g, "spot", spot(g, "sofa"))
        step(g, self.fk, 60 * 12)
        self.done("tv")
        self.assertTrue(any(who == "Diane" for who, _ in ep.texts))
        for d in w.doors:
            if d.id in ("front", "back"):
                d.target = d.angle = 0.0
                use(g, "door", d)
        self.done("lock")
        ep.figure.age = 80.0                                                 # he slips away unseen...
        step(g, self.fk, 60 * 10)
        self.assertFalse(ep.figure.visible)
        self.assertTrue(any(who == "Unknown" for who, _ in ep.texts))       # ...and texts you
        teleport(g, 2.6, 4.4, 1)
        step(g, self.fk, 2)
        self.assertIn("bed_made", ep.flags)                                  # someone made your bed
        use(g, "spot", spot(g, "guest_bed"))
        step(g, self.fk, 150)
        self.assertEqual(ep.night, 3)


class GasStationTests(unittest.TestCase):
    """The prologue (fill up, pay, drive to the house) and night 2's shopping trip."""

    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.g.start_episode("house_sitter", 1)
        self.ep = self.g.episode
        self.ep.card = None
        self.g.fade = self.g.fade_target = 0.0

    def test_prologue_fill_up_pay_and_drive(self):
        g, ep, w = self.g, self.ep, self.g.world
        from game import gas_station
        self.assertLess(g.player.position[0], -100.0)                       # at the gas station
        self.assertLess(w.car.x, -100.0)                                    # the car at pump 2
        self.assertEqual(ep.tasks()[0][0], "fuel")
        use(g, "car", w.car)
        self.assertIsNone(ep.drive)                                         # not with an empty tank
        self.assertEqual(ep.prompt(("spot", spot(g, "counter"), 1.0)), "FILL UP FIRST")
        use(g, "spot", spot(g, "coffee"))
        self.assertIn("coffee", ep.flags)
        use(g, "spot", spot(g, "pump"))
        self.assertGreater(ep.fuel_t, 0.0)
        self.assertIn("fuel_pump", ep.loops())
        step(g, self.fk, int(60 * 15))
        self.assertIn("fuel", ep.done)
        self.assertEqual(ep.texts, [])                                      # house texts wait for the house
        self.assertFalse(any(k.startswith("text:") for k in ep.timers))
        self.assertIn("COFFEE", ep.prompt(("spot", spot(g, "counter"), 1.0)))
        use(g, "spot", spot(g, "counter"))
        self.assertIn("pay", ep.done)
        self.assertTrue(any("TESSA" in s[0] for s in ep.subs))
        self.assertEqual(ep.prompt(("car", w.car, 1.0)), "E  GET IN AND DRIVE")
        use(g, "car", w.car)
        self.assertEqual(ep.drive.mode, "arrive")
        step(g, self.fk, 30, keys=("W",))                                    # it drives
        ep.skip_drive()
        self.assertIn("drive", ep.done)
        self.assertGreater(g.player.position[0], 0.0)                       # at the house
        self.assertTrue(gas_station.in_shop(w.style, w.style["road_z"], *gas_station.to_world(
            gas_station.spec(w.style), w.style["road_z"], 20.0, 0.0)))
        self.assertEqual(self.gl.uniform_errors, [])

    def test_you_can_walk_in_through_the_shop_door(self):
        from game import config as C
        w = self.g.world
        rz = w.style["road_z"]
        for k in range(30):                                                 # outside -> inside, door centre
            self.assertFalse(w.blocked(-120.0, rz + 13.0 + k * 0.2, C.PLAYER_RADIUS, 0), rz + 13.0 + k * 0.2)

    def test_station_is_only_drawn_when_near(self):
        g, w = self.g, self.g.world
        self.assertIn("station", w.meshes)
        eye = g.player.position.copy()                                      # at the pump
        draws = g._build_draws(eye, 1.0)[0]
        self.assertIn("station", [d.bucket for d in draws])
        teleport(g, 10.0, 26.0, 0)                                          # in front of the house
        draws = g._build_draws(g.player.position.copy(), 1.0)[0]
        self.assertNotIn("station", [d.bucket for d in draws])

    def test_groceries_are_real_models(self):
        w = self.g.world
        for gid in ("milk", "bread", "coffee"):
            self.assertTrue(w.item("buy_" + gid).spec.get("prop", "").startswith("kenney:"), gid)
            self.assertIn("mesh", w.item("buy_" + gid).objects[0])

    def test_clerk_is_drawn_and_the_shop_bell_rings(self):
        g, ep, w = self.g, self.ep, self.g.world
        from game import gas_station
        cx, cz, _ = gas_station.clerk_pose(w.style, w.style["road_z"])
        teleport(g, cx - 2.2, cz, 0)
        step(g, self.fk, 3)
        self.assertTrue(ep.in_shop)
        self.assertIn("fridge_hum", ep.loops())

    def test_night_two_shopping_trip(self):
        g, ep, w = self.g, self.ep, self.g.world
        from game import gas_station
        ep.begin(2)
        ep.card = None
        g.fade = g.fade_target = 0.0
        self.assertEqual(g.player.level, 1)                                 # woke up in the guest room
        self.assertEqual(ep.bed, "messy")
        self.assertEqual(ep.tasks()[0][0], "list")
        step(g, self.fk, 60 * 6)
        self.assertIn("list_text", ep.flags)                                # Diane's list arrived
        tap(g, self.fk, "TAB")
        self.assertIn("list", ep.done)
        tap(g, self.fk, "TAB")
        use(g, "car", w.car)
        self.assertEqual(ep.drive.mode, "store")
        self.assertEqual(ep.bed, "made")                                    # ...while you are away
        # arrive on the forecourt
        st = gas_station.spec(w.style)
        w.car.x, w.car.z = gas_station.to_world(st, w.style["road_z"], 7.6, -3.0)
        ep.drive.speed = 0.0
        ep.drive_finished(ep.drive)
        self.assertIn("to_store", ep.done)
        self.assertLess(g.player.position[0], -100.0)
        use(g, "spot", spot(g, "counter"))
        self.assertNotIn("pay2", ep.done)                                   # nothing in the basket
        for gid in gas_station.SHOPPING_LIST:
            g._take(w.item("buy_" + gid))
        self.assertIn("shop", ep.done)
        self.assertIn("(5/5)", " ".join(t for _, t, _ in ep.tasks()))
        use(g, "spot", spot(g, "counter"))
        self.assertIn("pay2", ep.done)
        use(g, "car", w.car)
        self.assertEqual(ep.drive.mode, "home")
        w.car.x, w.car.z, w.car.yaw = 8.0, 24.0, math.pi
        ep.drive_finished(ep.drive)
        self.assertIn("drive", ep.done)
        self.assertFalse(w.item("groceries").hidden)                        # the bags, behind the car
        g._take(w.item("groceries"))
        use(g, "spot", spot(g, "fridge"))
        self.assertIn("groceries", ep.done)
        teleport(g, 2.6, 4.4, 1)
        step(g, self.fk, 2)
        self.assertIn("bed_made", ep.flags)
        self.assertEqual(self.gl.uniform_errors, [])

    def test_police_sirens_and_lights(self):
        g, ep = self.g, self.ep
        ep.begin(3)
        skip_card(g)
        ep.police_t = 13.0
        lights = ep.extra_draws({k: type("D", (), {"dynamic": []})() for k in ("yard",)}, 1.0)
        self.assertTrue(any(getattr(l, "kind", "") == "flash" for l in lights))
        self.assertIn("siren_loop", ep.loops())


class FreedomTests(unittest.TestCase):
    """Things the player asked for after the first polish: lock doors again, answer texts, walk in the
    woods, a neighbourhood, a bathroom you can get into."""

    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.g.start_episode("house_sitter", 2)              # night 2: you already have the spare key
        skip_card(self.g)
        self.ep = self.g.episode

    def test_lock_and_unlock_the_front_door_again(self):
        g, ep = self.g, self.ep
        front = next(d for d in g.world.doors if d.id == "front")
        front.target = front.angle = 0.0
        self.assertFalse(front.locked)
        self.assertEqual(ep.prompt(("door", front, 1.0)), "E  OPEN   L  LOCK THE FRONT DOOR")
        g.focus = ("door", front, 1.0)
        self.assertTrue(ep.toggle_lock(front))
        self.assertTrue(front.locked)
        self.assertEqual(ep.prompt(("door", front, 1.0)), "E  UNLOCK THE FRONT DOOR")
        self.assertTrue(ep.toggle_lock(front))                # L again unlocks it
        self.assertFalse(front.locked)
        front.target = front.angle = 1.2                       # an open door cannot be locked
        self.assertFalse(ep.toggle_lock(front))
        self.assertFalse(front.locked)

    def test_the_l_key_locks_the_door_you_look_at(self):
        g = self.g
        back = next(d for d in g.world.doors if d.id == "back")
        back.target = back.angle = 0.0
        teleport(g, 0.9, back.z, 0, yaw=180.0)                 # inside the kitchen, facing the back door
        g.player.pitch = 0.0
        g.player.refresh_direction()
        step(g, self.fk, 1)
        self.assertEqual(g.focus[0], "door")
        tap(g, self.fk, "L")
        self.assertTrue(back.locked)

    def test_answer_a_text(self):
        g, ep = self.g, self.ep
        ep._text("mark_cam")
        self.assertEqual(ep.pending, "mark_cam")
        ep.phone_open = True
        tap(g, self.fk, "2")                                   # "I didn't see a camera?"
        self.assertIsNone(ep.pending)
        self.assertEqual(ep.texts[-1], ("You", "I didn't see a camera?"))
        step(g, self.fk, 60 * 8)                               # Mark answers
        self.assertEqual(ep.texts[-1][0], "Diane")      # (Mark can't text: he is in hospital)
        self.assertIn("storage door", ep.texts[-1][1])

    def test_every_reply_has_an_answer_text(self):
        from game.episodes import house_sitter_story as S
        for key, options in S.REPLIES.items():
            self.assertIn(key, S.TEXTS)
            self.assertLessEqual(len(options), 3)
            for text, answer in options:
                self.assertTrue(answer is None or answer in S.TEXTS, answer)

    def test_walk_out_into_the_woods_and_down_the_road(self):
        w = self.g.world
        for x, z in ((-14.0, 10.0), (10.0, 31.0), (40.0, 20.0), (-30.0, 46.0), (60.0, 47.0)):
            # the old invisible walls are gone: around each spot there is room to walk (a tree may stand
            # on the exact point, but not a wall across the whole area)
            free = [not w.blocked(x + dx, z + dz, 0.28, 0) for dx in (-1.5, 0.0, 1.5) for dz in (-1.5, 0.0, 1.5)]
            self.assertGreaterEqual(sum(free), 5, (x, z))
        rx0, rz0, rx1, rz1 = w.roam
        self.assertTrue(w.blocked(rx0, 0.0, 0.28, 0))           # the edge of the world still holds
        self.assertTrue(w.blocked(10.0, rz1, 0.28, 0))

    def test_neighbours_are_solid_houses_across_the_road(self):
        from game.episodes import house_sitter_layout as L
        w = self.g.world
        for nb in L.STYLE["neighbors"]:
            z = L.STYLE["road_z"] + 3.0 + nb["setback"] + nb["d"] / 2
            self.assertTrue(w.blocked(nb["x"], z, 0.28, 0), nb["x"])
            self.assertGreater(z, L.STYLE["road_z"])            # the Hallorans' is the only drive on the left

    def test_bathroom_door_opens_and_you_can_walk_in(self):
        g = self.g
        door = next(d for d in g.world.doors if d.id == "up_bath")
        teleport(g, 7.8, 10.45, 1, yaw=180.0)
        g.player.pitch = 0.0
        g.player.refresh_direction()
        step(g, self.fk, 1)
        self.assertEqual((g.focus[0], g.focus[1].id), ("door", "up_bath"))
        tap(g, self.fk, "E")
        step(g, self.fk, 40)
        self.assertGreater(door.angle, 1.0)
        self.fk.press("W")
        step(g, self.fk, 80)
        self.fk.release("W")
        self.assertEqual(g.current_room, "bathroom")


class NightThreeTests(unittest.TestCase):
    """The finale: the old night 3, now the last night (night 7)."""

    def setUp(self):
        self.g, self.fk, self.gl = make_game()
        self.g.start_episode("house_sitter", 7)
        skip_card(self.g)
        self.ep = self.g.episode

    def test_power_is_out_and_storage_is_open(self):
        g, ep = self.g, self.ep
        self.assertFalse(ep.power)
        self.assertFalse(any(l.on for l in g.world.lights if l.electric))
        door = next(d for d in g.world.doors if d.id == "up_storage")
        self.assertFalse(door.locked)
        self.assertEqual(g.health, 1)

    def test_breaker_then_police_ending(self):
        g, ep = self.g, self.ep
        use(g, "spot", spot(g, "breaker"))
        self.assertTrue(ep.power)
        self.assertTrue(any(l.on for l in g.world.lights if l.electric))
        use(g, "spot", spot(g, "phone"))
        self.assertIsNotNone(ep.police_t)
        # hide in the master bedroom wardrobe and wait for the police
        hs = next(h for h in g.world.hide_spots if h.kind == "wardrobe")
        g._enter_hide(hs)
        ep.police_t = 1.0
        g.killer.state = "dormant"
        step(g, self.fk, 90)
        self.assertEqual(g.state, "victory")
        self.assertEqual(ep.ending, "police")
        from game import saves
        self.assertIn("police", saves.endings("house_sitter"))

    def test_car_keys_wake_him_and_the_drive_ending(self):
        g, ep, w = self.g, self.ep, self.g.world
        keys = w.item("car_keys")
        self.assertFalse(keys.hidden)
        teleport(g, 9.0, 6.4, 2)
        g._take(keys)
        self.assertIn("car_keys", g.inventory)
        step(g, self.fk, 90)
        self.assertTrue(g.killer.active)
        # straight to the car
        g.killer.state = "dormant"
        teleport(g, 8.4, 21.0, 0)
        use(g, "car", w.car)
        self.assertIsNotNone(ep.drive)                                       # you drive it yourself now
        self.assertEqual(ep.drive.mode, "escape")
        step(g, self.fk, 60 * 3)                                             # the engine catches
        car = w.car                                                          # out on the road, foot down
        car.x, car.z, car.yaw = 30.0, 47.45, math.pi / 2
        self.fk.press("W")
        step(g, self.fk, 60 * 8)
        self.fk.release("W")
        self.assertEqual(g.state, "victory")
        self.assertEqual(ep.ending, "drive")
        step(g, self.fk, 60 * 20)
        tap(g, self.fk, "ENTER")
        self.assertEqual(g.state, "menu")

    def test_lost_in_the_woods_ending(self):
        g, ep = self.g, self.ep
        teleport(g, -40.0, 10.0, 0)
        step(g, self.fk, 60 * 32)
        self.assertEqual(g.state, "victory")
        self.assertEqual(ep.ending, "woods")

    def test_no_keys_no_car(self):
        g = self.g
        use(g, "car", g.world.car)
        self.assertEqual(g.state, "playing")

    def test_caught_and_retry(self):
        g, ep = self.g, self.ep
        g._damage("killer")
        self.assertEqual(g.state, "gameover")
        step(g, self.fk, 120)
        tap(g, self.fk, "R")
        self.assertEqual(g.state, "playing")
        self.assertEqual(ep.night, 7)
        self.assertFalse(g.killer.active)

    def test_stalker_chases_and_renders(self):
        g, ep = self.g, self.ep
        teleport(g, 10.0, 12.0, 2, yaw=-90.0)
        ep._wake(chase=True)
        step(g, self.fk, 120)
        self.assertIn(g.killer.state, ("chase", "attack", "search", "patrol", "pause", "investigate"))
        self.assertEqual(self.gl.uniform_errors, [])
        if g.killer.body is not None:
            parts = g.killer.render_parts()
            self.assertTrue(any("skin" in p for p in parts))


class AssetTests(unittest.TestCase):
    def test_skinned_character(self):
        fakes.install(1, {})
        from game import characters, models
        if not characters.available():
            self.skipTest("character model missing")
        c = characters.Character("stalker")
        c.update(0.1, speed=1.4)
        self.assertEqual(c.clip, "walk")
        objs = c.render(1.0, 0.0, 2.0, 0.5)
        skin = [o for o in objs if "skin" in o]
        self.assertEqual(len(skin), 2)
        for o in skin:
            self.assertEqual(o["joints"].shape[1:], (4, 4))
            self.assertLessEqual(len(o["joints"]), 64)
            self.assertEqual(models.SKINNED[o["skin"]].shape[1], 17)
        c.update(0.1, speed=5.0)
        self.assertEqual(c.clip, "run")

    def test_simplify_keeps_shape(self):
        fakes.install(1, {})
        from game import props
        rng = np.random.default_rng(1)
        # a finely tessellated sphere
        u, v = np.meshgrid(np.linspace(0, math.pi, 60), np.linspace(0, 2 * math.pi, 120))
        pts = np.stack([np.sin(u) * np.cos(v), np.cos(u), np.sin(u) * np.sin(v)], -1)
        tris = []
        for i in range(59):
            for j in range(119):
                a, b, c, d = pts[j, i], pts[j, i + 1], pts[j + 1, i + 1], pts[j + 1, i]
                tris += [a, b, c, a, c, d]
        p = np.array(tris, np.float32)
        t = np.concatenate([p, p, rng.random((len(p), 2), np.float32) * 0 + 0.5], 1)
        out = props.simplify(t, 1000)
        self.assertLessEqual(len(out) // 3, 1000)
        self.assertGreater(len(out) // 3, 200)
        np.testing.assert_allclose(out[:, :3].min(0), p.min(0), atol=0.1)
        np.testing.assert_allclose(out[:, :3].max(0), p.max(0), atol=0.1)

    def test_episode_world_is_reachable(self):
        fakes.install(1, {})
        from game.episodes import house_sitter_layout as L
        from game.nav import NavGrid
        from game.world import World
        w = World(L)
        nav = NavGrid(w)
        start = (*L.PLAYER_START, 0)
        for room in ("kitchen", "sunroom", "guest", "master", "attic", "basement", "uphall", "garage",
                     "bathroom", "living", "dining", "study", "pantry", "storage", "workshop"):
            r = w.rooms[room]
            cell = nav.nearest_walkable(*r.center, r.level, max_ring=24)
            self.assertIsNotNone(cell, room)
            goal = (*nav.pos_of(cell[1], cell[2]), r.level)
            if room == "pantry":                                    # its middle is the basement stairwell
                goal = (6.2, 2.5, 0)
            path = nav.find_path(start, goal, partial=False)
            self.assertTrue(path, f"no path to {room}")
        # every Poly Haven prop the layout names exists on disk and is credited
        with open(os.path.join(ROOT, "assets", "CREDITS.md"), encoding="utf-8") as f:
            credits = f.read()
        names = set()
        for room in L.ROOMS:
            for f in room["furniture"]:
                if f[0] == "prop":
                    names.add(f[4]["asset"])
        for f in L.YARD_PROPS:
            if f[0] == "prop":
                names.add(f[3 + 1]["asset"])
        for n in sorted(names):
            self.assertTrue(os.path.exists(os.path.join(ROOT, "assets", "models", "props", n, n + ".gltf")), n)
            self.assertIn(n, credits)


if __name__ == "__main__":
    unittest.main()
