"""End-to-end smoke tests: the real Game loop + renderer code against fake GLFW/GL."""
import math
import os
import sys
import time
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402

LEVEL_Y = {-1: -3.0, 0: 0.0, 1: 3.0, 2: 6.0}


def run_game(frames, script):
    """Install the fakes, build a Game and run it. Returns (game, glfw, gl)."""
    fglfw, fgl = fakes.install(frames, {})
    from game.game import Game                    # imported AFTER the fakes are installed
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
    """Aim the camera at a world point."""
    p = g.player
    eye = np.array([p.position[0], p.position[1], p.position[2]])
    d = np.array([tx, ty, tz]) - eye
    p.yaw = math.degrees(math.atan2(d[2], d[0]))
    p.pitch = math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
    p.refresh_direction()


class KillerGameTests(unittest.TestCase):
    """The killer, hiding, health and game over inside the real game loop."""

    def start(self, fk, g):
        fk.press("ENTER")

    def test_killer_wakes_after_the_delay(self):
        def go(fk, g): fk.release("ENTER"); g.play_time = 24.95
        game, _, gl = run_game(40, {3: lambda fk, g: fk.press("ENTER"), 6: go})
        self.assertTrue(game.killer.active)
        self.assertIn("HEAVY", game.message)
        self.assertEqual(gl.uniform_errors, [])

    def test_killer_is_drawn_when_in_view(self):
        def go(fk, g):
            fk.release("ENTER")
            g.killer.wake()
            g.killer.x, g.killer.z, g.killer.level = 10.0, 9.0, 0
            g.killer.state = "pause"
            g.killer.timer = 1e6
            teleport(g, 10.0, 6.0, 0)
        game, _, gl = run_game(30, {3: lambda fk, g: fk.press("ENTER"), 6: go})
        draws = game._build_draws(game.player.eye_position(1.0), 1.0)[0]
        killers = [o for d in draws for o in d.dynamic if o.get("owner") == "killer"]
        self.assertGreaterEqual(len(killers), 16)
        self.assertEqual(gl.uniform_errors, [])

    def test_hide_in_wardrobe_and_leave(self):
        def setup(fk, g):
            fk.release("ENTER")
            teleport(g, 18.4, 8.2, 1)
            face(g, 19.6, 4.0, 8.2)
        def hide(fk, g): fk.press("E")
        def rel(fk, g): fk.release("E")
        checks = {}
        def look(fk, g):
            checks["hiding"] = g.hiding
            checks["pos"] = (float(g.player.position[0]), float(g.player.position[2]))
            draws = g._build_draws(g.player.eye_position(1.0), 1.0)[0]
            checks["hidden_piece_drawn"] = any(o.get("hide_id") == g.hiding.id for d in draws for o in d.dynamic)
            checks["fov"] = g.fov
        def leave(fk, g): fk.press("E")
        game, _, gl = run_game(80, {3: lambda fk, g: fk.press("ENTER"), 6: setup, 9: hide, 11: rel,
                                    20: look, 30: leave, 32: rel})
        self.assertIsNotNone(checks["hiding"])
        self.assertEqual(checks["hiding"].kind, "wardrobe")
        self.assertAlmostEqual(checks["pos"][0], 19.6, places=1)
        self.assertFalse(checks["hidden_piece_drawn"])         # the wardrobe is left out of your view
        self.assertIsNone(game.hiding)
        self.assertFalse(game.world.hide_spots[2].occupied)
        self.assertAlmostEqual(float(game.player.position[0]), 18.65, places=1)
        self.assertEqual(gl.uniform_errors, [])

    def test_holding_breath_runs_out_with_a_gasp(self):
        def setup(fk, g):
            fk.release("ENTER")
            teleport(g, 18.4, 8.2, 1)
            face(g, 19.6, 4.0, 8.2)
        def hide(fk, g): fk.press("E")
        def hold(fk, g): fk.release("E"); fk.press("LEFT_SHIFT")
        game, _, _ = run_game(480, {3: lambda fk, g: fk.press("ENTER"), 6: setup, 9: hide, 12: hold})
        self.assertIsNotNone(game.hiding)
        self.assertGreater(game.breath_lock, 0.0)               # ran out of air at least once

    def test_being_seen_hiding_gets_you_found_and_hurt(self):
        def setup(fk, g):
            fk.release("ENTER")
            teleport(g, 18.4, 8.2, 1)
            face(g, 19.6, 4.0, 8.2)
            k = g.killer
            k.wake()
            k.x, k.z, k.level, k.foot_y = 17.0, 5.6, 1, 3.0
            k.yaw = math.atan2(1.4, 2.6)
            k.state, k.awareness, k.last_known = "chase", 1.0, (18.4, 8.2, 1)
        def hide(fk, g): fk.press("E")
        def rel(fk, g): fk.release("E")
        game, _, _ = run_game(900, {3: lambda fk, g: fk.press("ENTER"), 6: setup, 8: hide, 10: rel})
        self.assertLess(game.health, 3)

    def test_killer_hears_your_footsteps(self):
        def setup(fk, g):
            fk.release("ENTER")
            teleport(g, 10.0, 6.0, 0)
            g.player.yaw = 90.0
            g.player.refresh_direction()
            k = g.killer
            k.wake()
            k.x, k.z, k.level, k.foot_y = 10.0, 3.6, 0, 0.0
            k.yaw = 0.0
            k.state, k.timer, k.after, k.spot_queue = "pause", 1e6, "patrol", []
            k._pause_total = k._spot_clock = 1e6
            fk.press("W")
        states = set()
        def watch(fk, g): states.add(g.killer.state)
        script = {3: lambda fk, g: fk.press("ENTER"), 6: setup}
        for f in range(10, 120, 4):
            script[f] = watch
        game, _, _ = run_game(130, script)
        self.assertTrue(states & {"investigate", "chase"}, states)

    def test_dying_ends_the_game_and_r_restarts(self):
        def setup(fk, g):
            fk.release("ENTER")
            g.health = 1
            teleport(g, 10.0, 6.0, 0)
            g.player.yaw = 90.0
            g.player.refresh_direction()
            k = g.killer
            k.wake()
            k.x, k.z, k.level, k.foot_y = 10.0, 4.9, 0, 0.0
            k.yaw = 0.0
            k.state, k.awareness, k.last_known = "chase", 1.0, (10.0, 6.0, 0)
        def restart(fk, g): fk.press("R")
        def rel(fk, g): fk.release("R")
        game, _, gl = run_game(400, {3: lambda fk, g: fk.press("ENTER"), 6: setup, 250: restart, 253: rel})
        self.assertEqual(game.state, "playing")                 # R brought us back
        self.assertEqual(game.health, 3)
        self.assertFalse(game.killer.active)
        self.assertEqual(gl.uniform_errors, [])

    def test_game_over_screen_state(self):
        def setup(fk, g):
            fk.release("ENTER")
            g.health = 1
            teleport(g, 10.0, 6.0, 0)
            k = g.killer
            k.wake()
            k.x, k.z, k.level, k.foot_y = 10.0, 4.9, 0, 0.0
            k.yaw = 0.0
            k.state, k.awareness, k.last_known = "chase", 1.0, (10.0, 6.0, 0)
        game, _, gl = run_game(200, {3: lambda fk, g: fk.press("ENTER"), 6: setup})
        self.assertEqual(game.state, "gameover")
        self.assertEqual(game.health, 0)
        self.assertEqual(gl.uniform_errors, [])

    def test_crouching_lowers_the_view(self):
        def go(fk, g): fk.release("ENTER"); fk.press("C")
        game, _, _ = run_game(60, {3: lambda fk, g: fk.press("ENTER"), 6: go})
        self.assertTrue(game.player.crouching)
        self.assertLess(game.player.eye_h, 1.1)


class SmokeTests(unittest.TestCase):
    def test_menu_renders_without_input(self):
        game, _, gl = run_game(30, {})
        self.assertEqual(game.state, "menu")
        self.assertGreater(gl.draws, 30 * 5)
        self.assertEqual(gl.uniform_errors, [])

    def test_all_start_methods(self):
        for how in ("ENTER", "KP_ENTER", "SPACE", "mouse"):
            def start(fk, g, how=how):
                if how == "mouse":
                    fk.mouse = True
                else:
                    fk.press(how)
            game, _, _ = run_game(15, {5: start})
            self.assertEqual(game.state, "playing", how)

    def test_wasd_and_sprint_move_the_player(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g): fk.release("ENTER"); fk.press("W", "LEFT_SHIFT")
        game, _, gl = run_game(90, {5: start, 8: go})
        self.assertEqual(game.state, "playing")
        self.assertLess(float(game.player.position[2]), 12.5)
        self.assertTrue(game.player.sprinting or game.player.stamina < 1.0)
        self.assertEqual(gl.uniform_errors, [])

    def test_mouse_look(self):
        def start(fk, g): fk.press("ENTER")
        def m1(fk, g): fk.release("ENTER"); fk.cursor_cb(None, 100.0, 50.0)
        def m2(fk, g): fk.cursor_cb(None, 200.0, 50.0)
        game, _, _ = run_game(30, {3: start, 10: m1, 12: m2})
        self.assertGreater(game.player.yaw, -90.0 + 5.0)

    def test_pause_freezes_gameplay(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g): fk.release("ENTER"); fk.press("P")
        def rel(fk, g): fk.release("P"); fk.press("W")
        game, _, _ = run_game(50, {3: start, 6: go, 8: rel})
        self.assertEqual(game.state, "paused")
        self.assertAlmostEqual(float(game.player.position[2]), 13.2, places=3)

    def test_opening_a_door_by_looking_and_pressing_e(self):
        def start(fk, g): fk.press("ENTER")
        def setup(fk, g):
            fk.release("ENTER")
            teleport(g, 8.4, 13.5)                       # in the hall, facing the living-room door
            face(g, 7.0, 1.2, 13.5)
        def use(fk, g): fk.press("E")
        def rel(fk, g): fk.release("E")
        game, _, gl = run_game(90, {3: start, 6: setup, 9: use, 11: rel})
        door = next(d for d in game.world.doors if d.id == "ent_living")
        self.assertGreater(door.target, 0.0)
        self.assertGreater(door.angle, 1.0)
        self.assertEqual(gl.uniform_errors, [])

    def test_full_quest_playthrough(self):
        """Take the three keys, unlock two doors and the gate, walk out - scripted like a player."""
        script = {}
        f = [3]

        def at(fn, gap=3):
            script[f[0]] = fn
            f[0] += gap

        def press(name):
            at(lambda fk, g: fk.press(name), 1)
            at(lambda fk, g: fk.release(name), 3)

        at(lambda fk, g: fk.press("ENTER"), 1)
        at(lambda fk, g: fk.release("ENTER"), 3)
        # 1. pantry key on the master-bedroom nightstand (upper floor)
        def to_key1(fk, g):
            teleport(g, 15.8, 4.6, 1)
            face(g, *g.world.items[0].pos)
        at(to_key1)
        press("E")
        # 2. pantry door in the kitchen: unlock, then open
        def to_pantry(fk, g):
            teleport(g, 3.5, 4.4, 0)
            face(g, 3.5, 1.2, 3.0)
        at(to_pantry)
        press("E")
        press("E")
        # 3. front-door key on the workshop bench (cellar)
        def to_key2(fk, g):
            teleport(g, 11.3, 4.5, -1)
            face(g, *g.world.items[1].pos)
        at(to_key2)
        press("E")
        # 4. the gate padlock key in the children's toy chest (upper floor)
        def to_key3(fk, g):
            it = g.world.item("gate_key")
            teleport(g, it.pos[0], it.pos[2] + 0.9, 1)
            face(g, *it.pos)
        at(to_key3)
        press("E")
        # 5. front door: unlock + open
        def to_front(fk, g):
            teleport(g, 10.0, 14.8, 0)
            face(g, 10.0, 1.2, 16.0)
        at(to_front)
        press("E")
        press("E")
        # 6. the gate: unlock + open
        def to_gate(fk, g):
            teleport(g, 10.0, 25.2, 0)
            face(g, 10.0, 1.0, 27.0)
        at(to_gate)
        press("E")
        press("E")
        # 7. walk south through the open gate
        def to_drive(fk, g):
            teleport(g, 10.0, 22.5, 0)
            g.player.yaw = 90.0
            g.player.pitch = 0.0
            g.player.refresh_direction()
            fk.press("W")
        at(to_drive, 1)
        frames = f[0] + 400
        game, fglfw, gl = run_game(frames, script)

        self.assertEqual(game.inventory, {"pantry_key", "front_key", "gate_key"})
        doors = {d.id: d for d in game.world.doors}
        self.assertFalse(doors["kitchen_pantry"].locked)
        self.assertFalse(doors["front"].locked)
        self.assertFalse(doors["gate"].locked)
        self.assertGreater(doors["front"].target, 0)
        self.assertEqual(game.state, "victory")
        self.assertEqual(game.ending, "foot")
        self.assertEqual(gl.uniform_errors, [])

    def test_locked_door_stays_locked_without_key(self):
        def start(fk, g): fk.press("ENTER")
        def setup(fk, g):
            fk.release("ENTER")
            teleport(g, 10.0, 14.8, 0)
            face(g, 10.0, 1.2, 16.0)
        def use(fk, g): fk.press("E")
        game, _, _ = run_game(25, {3: start, 6: setup, 9: use})
        door = next(d for d in game.world.doors if d.id == "front")
        self.assertTrue(door.locked)
        self.assertEqual(door.target, 0.0)
        self.assertIn("LOCKED", game.message)

    def test_cannot_close_door_while_standing_in_it(self):
        def start(fk, g): fk.press("ENTER")
        def setup(fk, g):
            fk.release("ENTER")
            door = next(d for d in g.world.doors if d.id == "ent_living")
            door.target = door.angle = math.pi / 2
            teleport(g, door.x + 0.5, door.z)
            face(g, door.x, 1.2, door.z)
        def use(fk, g): fk.press("E")
        game, _, _ = run_game(25, {3: start, 6: setup, 9: use})
        door = next(d for d in game.world.doors if d.id == "ent_living")
        self.assertGreater(door.target, 0.0)

    def test_room_title_card_and_stairs_level_change(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g):
            fk.release("ENTER")
            teleport(g, 7.9, 10.45)
            g.player.yaw = -90.0
            g.player.refresh_direction()
            fk.press("W")
        game, _, _ = run_game(400, {3: start, 6: go})
        self.assertEqual(game.player.level, 1)
        self.assertEqual(game.current_room, "uphall")
        self.assertIn("UPSTAIRS", game.title_text)

    def test_ambient_events_run(self):
        def start(fk, g): fk.press("ENTER")
        def trigger(fk, g):
            fk.release("ENTER")
            g.events.timer = 0.0
            door = next(d for d in g.world.doors if d.id == "main_study")
            door.target = door.angle = math.pi / 2
        game, _, _ = run_game(60, {3: start, 6: trigger})
        self.assertGreater(game.events.timer, 0.0)       # an event fired and rescheduled

    def test_slam_closes_a_distant_open_door(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g):
            fk.release("ENTER")
            door = next(d for d in g.world.doors if d.id == "main_study")
            door.target = door.angle = math.pi / 2
            from game.events import AmbientEvents
            AmbientEvents._slam_a_door(g)
        game, _, _ = run_game(40, {3: start, 6: go})
        door = next(d for d in game.world.doors if d.id == "main_study")
        self.assertEqual(door.target, 0.0)
        self.assertLess(door.angle, 0.1)

    def test_light_masks_and_draw_budget(self):
        def start(fk, g): fk.press("ENTER")
        game, _, gl = run_game(120, {3: start})
        per_frame = gl.draws / 120.0
        self.assertLess(per_frame, 160, f"too many draw calls per frame: {per_frame:.0f}")

    def test_blood_decals_are_drawn_with_blending(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g): fk.release("ENTER"); teleport(g, 15.0, 5.0, 1); g.player.yaw = 0.0
        game, _, gl = run_game(20, {3: start, 6: go})
        self.assertEqual(game.current_room, "master")
        draws = game._build_draws(game.player.eye_position(1.0), 1.0)[0]
        self.assertTrue(any(d.decals for d in draws))
        self.assertGreater(gl.calls.get("glDepthMask", 0), 0)

    def test_garage_door_stays_locked(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g):
            fk.release("ENTER")
            teleport(g, 24.0, 14.8, 0)
            face(g, 24.0, 1.2, 16.0)
        def use(fk, g): fk.press("E")
        game, _, _ = run_game(25, {3: start, 6: go, 9: use})
        door = next(d for d in game.world.doors if d.id == "garage_door")
        self.assertTrue(door.locked)
        self.assertEqual(door.target, 0.0)
        self.assertIn("LOCKED", game.message)

    def test_walk_up_to_the_attic_and_see_its_name(self):
        def start(fk, g): fk.press("ENTER")
        def go(fk, g):
            fk.release("ENTER")
            teleport(g, 7.55, 15.1, 1)
            g.player.yaw, g.player.pitch = 0.0, 0.0
            g.player.refresh_direction()
            fk.press("W")
        game, _, gl = run_game(420, {3: start, 6: go})
        self.assertEqual(game.player.level, 2)
        self.assertEqual(game.current_room, "attic")
        self.assertEqual(game.title_text, "ATTIC")
        self.assertEqual(gl.uniform_errors, [])

    def test_python_side_frame_time(self):
        def start(fk, g): fk.press("ENTER")
        t0 = time.time()
        run_game(240, {3: start})
        dt = (time.time() - t0) / 240
        # includes world + texture generation amortised over 240 frames; just guard against disasters
        self.assertLess(dt, 0.05)

    def test_flashlight_toggle_and_resize(self):
        def start(fk, g): fk.press("ENTER")
        def f_on(fk, g): fk.release("ENTER"); fk.press("F")
        def f_off(fk, g): fk.release("F"); fk.fb = (800, 600)
        game, _, gl = run_game(30, {3: start, 6: f_on, 8: f_off})
        self.assertFalse(game.flashlight_on)
        self.assertEqual(gl.uniform_errors, [])


if __name__ == "__main__":
    unittest.main()
