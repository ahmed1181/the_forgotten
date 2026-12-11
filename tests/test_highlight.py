"""Episode 3 interaction highlight: layout flags, the glow's timing (fade, breathe, Q pulse, cooldown),
the HUD counter and prompts, the setting, the render pass through the fake GL, and that every objective
item can be found (not inside geometry, not under the ground, within reach of walkable ground)."""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import fakes  # noqa: E402
from test_campfire import make_game, step, tap  # noqa: E402


def kindling_game():
    """The episode at the kindling beat, standing next to the branch nearest the fire, looking at it."""
    g, fk, fgl = make_game()
    g.start_episode("campfire", 1)
    ep = g.campfire
    from game.campfire import layout as L
    from game.campfire import story
    ep.reset_scene()
    ep.fade = ep.fade_target = 0.0
    ep.script = story.gather(ep, L.BRANCHES_NEEDED)
    ep.wait = None
    ep.player.place(*L.CAMP)
    return g, fk, fgl, ep


def look_at_stick(g, fk, ep, i=0, frames=1):
    sx, sz = ep.sticks[i]
    for _ in range(frames):
        ep.player.place(sx + 1.2, sz + 0.3)
        ep.player.face(sx, sz, ep.world.ground_y(sx, sz) + 0.05)
        step(g, fk, 1)


class LayoutFlags(unittest.TestCase):
    def test_every_interaction_has_data(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire import layout as L
        for iid, d in L.INTERACTABLES.items():
            self.assertIn(d["glow"], ("kit", "model", "tent", "person", None), iid)
            self.assertTrue(d["prompt"], iid)
            if d["objective"]:
                self.assertIn(d["objective"], L.OBJECTIVES)
        for key, o in L.OBJECTIVES.items():
            self.assertIn(o["item"], L.INTERACTABLES)
            self.assertEqual(L.INTERACTABLES[o["item"]]["objective"], key)
        self.assertEqual(L.interactable("stick5"), L.INTERACTABLES["stick"])
        self.assertIsNone(L.interactable("car"))
        # night 1 needs 6 dry branches; 9 lie around the camp (any 6 do it) and 2 wet ones
        self.assertEqual(L.OBJECTIVES["branches"]["need"], 6)
        self.assertEqual((len(L.STICKS), len(L.WET_STICKS)), (9, 2))

    def test_kit_glow_pieces_are_the_object_only(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire.world import CampWorld
        lv = CampWorld().level
        for iid in ("notice", "sign", "woodpile", "door", "seat"):
            rows = lv.glow_rows(iid)
            self.assertGreater(len(rows), 0, iid)
            self.assertEqual(len(rows) % 3, 0)
            box = lv.glow_boxes[iid]
            # nothing far outside its box (a wall or the ground would light up)
            self.assertLess(abs(rows[:, 1] - box[1]).max(), box[4] + 0.6, iid)
        self.assertEqual(lv.glow_rows("nothing").shape, (0, 8))
        self.assertTrue(any(m[0] == "stone_fire_pit" for m in lv.glow_models("fire")) or
                        len(lv.glow_rows("fire")) > 0)


class Timing(unittest.TestCase):
    def setUp(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire import highlight as H
        self.H = H
        self.s = {"highlight": "subtle"}
        self.items = {"stick0": (0.0, 0.0, 5.0, True), "door": (0.0, 1.0, 2.0, False),
                      "stick1": (0.0, 0.0, 30.0, True)}

    def run_for(self, h, seconds, focus, dt=1 / 60):
        for _ in range(int(round(seconds / dt))):
            h.update(dt, focus)

    def test_fade_in_breathe_and_fade_out(self):
        H = self.H
        h = H.Highlight()
        self.run_for(h, 0.15, "door")
        half = h.strengths(self.items, (0, 1.6, 0), self.s)["door"][0]
        self.run_for(h, 0.2, "door")
        full = h.levels["door"]
        self.assertAlmostEqual(full, 1.0)
        self.assertLess(half, 0.7)                        # still fading in at 0.15 s
        vals = []
        for _ in range(240):                              # two breathing cycles
            self.run_for(h, 1 / 60, "door")
            vals.append(h.strengths(self.items, (0, 1.6, 0), self.s)["door"][0])
        self.assertAlmostEqual(max(vals), 1.0, delta=0.02)
        self.assertAlmostEqual(min(vals), 1.0 - H.BREATHE_DEPTH, delta=0.02)
        self.assertFalse(h.strengths(self.items, (0, 1.6, 0), self.s)["door"][1])   # no x-ray for focus
        self.run_for(h, H.FADE_OUT + 0.05, None)
        self.assertEqual(h.strengths(self.items, (0, 1.6, 0), self.s), {})

    def test_q_pulse_range_objectives_and_cooldown(self):
        H = self.H
        h = H.Highlight()
        self.assertTrue(h.pulse())
        self.run_for(h, 0.6, None)
        got = h.strengths(self.items, (0, 1.6, 0), self.s)
        self.assertIn("stick0", got)                      # an objective item 5 m away
        self.assertNotIn("stick1", got)                   # 30 m: out of range
        self.assertNotIn("door", got)                     # not an objective item
        self.assertTrue(got["stick0"][1])                 # seen through foliage
        self.assertGreater(got["stick0"][0], 1.0)         # a little brighter than the focus glow
        self.assertFalse(h.pulse())                       # cooling down
        self.run_for(h, H.PULSE_TIME, None)
        self.assertEqual(h.strengths(self.items, (0, 1.6, 0), self.s), {})
        self.assertGreater(h.cooldown_fraction(), 0.0)
        self.run_for(h, H.PULSE_COOLDOWN, None)
        self.assertEqual(h.cooldown_fraction(), 0.0)
        self.assertTrue(h.pulse())

    def test_setting_levels(self):
        H = self.H
        h = H.Highlight()
        self.run_for(h, 0.5, "door")
        e = (0, 1.6, 0)
        self.assertEqual(h.strengths(self.items, e, {"highlight": "off"}), {})
        sub = h.strengths(self.items, e, {"highlight": "subtle"})["door"][0]
        strong = h.strengths(self.items, e, {"highlight": "strong"})["door"][0]
        self.assertGreater(strong, sub)
        self.assertEqual(h.strengths(self.items, e, {})["door"][0], sub)       # default = subtle


class InGame(unittest.TestCase):
    def test_focus_glows_prompt_counter_and_pickup(self):
        g, fk, fgl, ep = kindling_game()
        step(g, fk, 2)
        look_at_stick(g, fk, ep, 0, frames=30)
        self.assertIsNotNone(ep.focus)
        self.assertTrue(ep.focus.id.startswith("stick"))
        self.assertEqual(ep.focus.prompt, "Pick up branch")
        self.assertEqual(ep.counter(), ("Dry branches", 0, 6))
        v = ep.view(1280, 720)
        self.assertEqual(len(v.glow), 1)
        self.assertGreater(v.glow[0]["k"], 1.0)           # faded in (x the branch's gain)
        self.assertIn(v.glow[0]["kind"], ("model", "logs"))
        draws = fgl.draws
        step(g, fk, 1)
        self.assertGreater(fgl.draws, draws)
        self.assertEqual(fgl.uniform_errors, [])
        # pick it up: the counter moves, that branch no longer glows
        n = len(ep.sticks)
        tap(g, fk, "E")
        self.assertEqual(len(ep.sticks), n - 1)
        self.assertEqual(ep.counter(), ("Dry branches", 1, 6))
        ep.mode = "play"
        g.dialogue.reset()

    def test_hud_strings(self):
        g, fk, fgl, ep = kindling_game()
        step(g, fk, 2)
        look_at_stick(g, fk, ep, 0, frames=5)
        from game.campfire import hud
        seen = []

        class UI:
            def text(self, s, *a, **k): seen.append(s)
            def rect(self, *a, **k): pass
            def paragraph(self, *a, **k): pass
        hud.draw(UI(), ep, 1280, 720)
        self.assertIn("[E]  Pick up branch", seen)
        self.assertIn("Dry branches  0/6", seen)
        self.assertIn("Q  hint", seen)

    def test_q_key_pulse_and_setting_off(self):
        g, fk, fgl, ep = kindling_game()
        step(g, fk, 2)
        look_at_stick(g, fk, ep, 0, frames=2)
        tap(g, fk, "Q")
        self.assertGreater(ep.highlight.pulse_t, 0.0)
        self.assertEqual(g.state, "campfire")             # Q does not quit while playing
        step(g, fk, 30)
        v = ep.view(1280, 720)
        self.assertTrue(any(d["xray"] for d in v.glow))
        cd = ep.highlight.cooldown
        tap(g, fk, "Q")
        self.assertLess(ep.highlight.cooldown, cd)        # no restart while cooling down
        g.settings["highlight"] = "off"
        step(g, fk, 2)
        self.assertEqual(ep.view(1280, 720).glow, [])
        self.assertIsNotNone(ep.focus)                    # the prompt still works with the glow off
        # no pulse when nothing is to be found
        ep.obj = None
        ep.highlight.cooldown = 0.0
        ep.highlight.pulse_t = 0.0
        tap(g, fk, "Q")
        self.assertEqual(ep.highlight.pulse_t, 0.0)

    def test_every_glow_kind_draws(self):
        g, fk, fgl, ep = kindling_game()
        step(g, fk, 2)                                    # the first frame is the loading card
        r = ep.renderer
        self.assertIsNotNone(r)
        v = ep.view(1280, 720)
        for d in ({"kind": "kit", "id": "notice"}, {"kind": "kit", "id": "fire"},
                  {"kind": "tent", "tent_kind": 6, "inst": (-94.2, 0.0, -26.2, 1.0, 0.0, 1.0, 0.0, 1.0)},
                  {"kind": "logs", "inst": [(-95.0, 0.0, -20.0, 0.05, 0.3, 16.0, 0.0, 0.0)]},
                  {"kind": "model", "asset": "dry_branches_medium_01", "m": (-95.0, 0.0, -20.0, 0.3, 0.45, 0.0)}):
            d.update(k=1.0, xray=True)
            v.glow = [d]
            before = fgl.draws
            r._highlight(v)
            if d["kind"] != "model" or ep.branches_model:
                self.assertGreater(fgl.draws, before, d["kind"])
        self.assertEqual(fgl.uniform_errors, [])


class Settings(unittest.TestCase):
    def test_default_and_menu_cycle(self):
        fakes.install(1, {}, legacy=False)
        from game import saves
        from game.menu import Menu
        self.assertEqual(saves.DEFAULT_SETTINGS["highlight"], "subtle")
        s = dict(saves.DEFAULT_SETTINGS)
        m = Menu(s, lambda key: None)
        keys = [k for k, _ in m.setting_items()]
        self.assertIn("highlight", keys)
        m._change("highlight", 1)
        self.assertEqual(s["highlight"], "strong")
        for _ in range(2):
            m._change("highlight", 1)
        self.assertEqual(s["highlight"], "subtle")
        self.assertEqual(saves.load_settings()["highlight"], "subtle")    # saved


class Findable(unittest.TestCase):
    def test_every_item_can_be_found(self):
        fakes.install(1, {}, legacy=False)
        from game.campfire.world import CampWorld
        from game.campfire import findable as F
        w = CampWorld()
        report = F.audit(w)
        problems = [(k, p) for k, p, _ in report if p]
        self.assertEqual(problems, [])
        self.assertEqual(sum(1 for k, _, _ in report if k.startswith("stick")), 9)
        # no dressing prop lies on top of a branch (it would hide it)
        from game.campfire import layout as L
        for sx, sz in L.STICKS:
            for m in w.level.models:
                self.assertGreater(math.hypot(m[1] - sx, m[3] - sz), 0.8, (m[0], sx, sz))


if __name__ == "__main__":
    unittest.main()
