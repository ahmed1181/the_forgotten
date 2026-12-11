"""The polish pass (POLISH_PASS.md): one test per bug fixed."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import fakes  # noqa: E402
from test_episode1 import make_game, skip_card  # noqa: E402


class RecorderUI:
    """Stands in for the UI batch: remembers where every piece of text went."""
    width, height = 1280.0, 720.0

    def __init__(self):
        self.texts = []

    def rect(self, *a, **k):
        pass

    def text(self, s, x, y, size=2, *a, **k):
        self.texts.append((s, x, y, size))

    def text_width(self, s, size=2):
        return len(s) * 8 * size


class MenuLayoutTests(unittest.TestCase):
    def test_every_settings_row_and_note_fits_on_a_720p_screen(self):
        fakes.install(1, {})
        from game import font, saves
        from game.menu import Menu
        m = Menu(dict(saves.DEFAULT_SETTINGS), lambda key: None)
        m.open("settings")
        for sel in range(len(m.items())):
            m.sel = sel
            ui = RecorderUI()
            m.draw(ui, 1.0)
            for s, x, y, size in ui.texts:
                self.assertLess(y + 10 * size, ui.height - 8, (sel, s))          # nothing off the bottom
            labels = [t for t in ui.texts if t[0] in {lab for _, lab in m.items()}]
            ys = sorted(t[2] for t in labels)
            hint_y = next(t[2] for t in ui.texts if t[0].startswith("W/S"))
            self.assertLess(ys[-1] + 22, hint_y, sel)                            # BACK is above the key hint
            for s, x, y, size in ui.texts:                                      # the notes stay on screen
                self.assertLessEqual(x + len(s) * font.ADVANCE * size, ui.width + 1, s)


class ArcadeDrawCallTests(unittest.TestCase):
    def test_the_cabinet_text_is_a_few_meshes_not_hundreds_of_boxes(self):
        fakes.install(1, {})
        from game import gas_station, models
        style = {"station": {"x": -120.0}}
        a = gas_station.arcade_objects(style, 46.0, 10.0, 1234, False)
        self.assertLess(len(a), 30)                                    # was ~390 draw calls a frame
        self.assertTrue(any("mesh" in o and o["mesh"] in models.MESHES for o in a))
        b = gas_station.arcade_objects(style, 46.0, 10.0 + 1 / 60, 1234, False)
        self.assertEqual({o.get("mesh") for o in a}, {o.get("mesh") for o in b})       # cached, not rebuilt
        rec = gas_station.arcade_objects(style, 46.0, 10.0, 1234, True)
        self.assertNotEqual({o.get("mesh") for o in a}, {o.get("mesh") for o in rec})  # the poster changes


class WindowFocusTests(unittest.TestCase):
    def setUp(self):
        self.g, self.fk, self.gl = make_game()

    def test_alt_tab_pauses_the_night_and_resets_the_mouse(self):
        g = self.g
        g.start_episode("house_sitter", 3)
        skip_card(g)
        g.state = "playing"
        g.mouse_prev = (100.0, 100.0)
        g.episode.phone_open = True
        g._on_focus(g.window, False)
        self.assertEqual(g.state, "paused")
        self.assertIsNone(g.mouse_prev)
        self.assertFalse(g.episode.phone_open)
        g._on_focus(g.window, True)                                    # coming back does not unpause by itself
        self.assertEqual(g.state, "paused")

    def test_f11_is_remembered_by_the_settings_page(self):
        g = self.g
        before = bool(g.settings.get("fullscreen"))
        g.input.just = {k: False for k in g.input.just}
        g.input.just["fullscreen"] = True
        g.update(1 / 60)
        self.assertEqual(g.fullscreen, not before)
        self.assertEqual(bool(g.settings["fullscreen"]), g.fullscreen)


class HeadBobSettingTests(unittest.TestCase):
    def test_camera_shake_off_calms_the_head_bob(self):
        fakes.install(1, {})
        from game.entities import Player
        p = Player((0.0, 0.0))
        p.bob_amp, p.bob_phase = 0.06, 1.2
        try:
            Player.bob_scale = 1.0
            full = abs(p.eye_position(0.0)[1] - (p.foot_y + p.eye_h))
            Player.bob_scale = 0.3
            calm = abs(p.eye_position(0.0)[1] - (p.foot_y + p.eye_h))
        finally:
            Player.bob_scale = 1.0
        self.assertLess(calm, full * 0.5)


if __name__ == "__main__":
    unittest.main()
