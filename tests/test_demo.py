"""The cinematic demo (F10 / --demo): every shot plays, nothing it does is kept, and it can be stopped."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakes  # noqa: E402


def make_game():
    fglfw, _ = fakes.install(1_000_000, {}, legacy=False)
    from game.game import Game
    return Game(), fglfw


def step(g, fk, n=1, keys=()):
    for _ in range(n):
        if keys:
            fk.press(*keys)
        fk.poll_events()
        g.input.update()
        g.dt = 1 / 30
        g.time += g.dt
        g.update(g.dt)
        g.render()
        if keys:
            fk.release(*keys)
        fk.frame += 1


class DemoTests(unittest.TestCase):
    def test_f10_starts_it_every_shot_plays_and_the_game_comes_back(self):
        g, fk = make_game()
        step(g, fk, 3)
        g.menu.card = None
        before, saved_dir, real = dict(g.settings), os.environ.get("FORGOTTEN_SAVE_DIR"), g.input
        files = sorted(os.listdir(saved_dir)) if saved_dir and os.path.isdir(saved_dir) else []
        step(g, fk, 1, ("F10",))
        self.assertIsNotNone(g.demo)
        d = g.demo
        self.assertTrue(120 <= d.length <= 185, d.length)           # two to three minutes
        self.assertNotEqual(os.environ["FORGOTTEN_SAVE_DIR"], saved_dir)
        for s in d.shots:                                           # (the whole film, fast)
            s.seconds = 0.5
            s.keys = [(0.1, name) for _, name in s.keys[:1]]
        for _ in range(60 + len(d.shots) * 30):
            if g.demo is None:
                break
            step(g, fk)
        self.assertIsNone(g.demo)                                   # it reached the end by itself
        self.assertEqual(d.i, len(d.shots))
        self.assertIs(g.input, real)
        self.assertEqual(g.state, "menu")
        self.assertEqual(g.settings, before)
        self.assertEqual(os.environ.get("FORGOTTEN_SAVE_DIR"), saved_dir)
        self.assertFalse(os.path.exists(d._tmp))
        if saved_dir and os.path.isdir(saved_dir):
            self.assertEqual(sorted(os.listdir(saved_dir)), files)  # no save of the player's was made
        g.start_episode("house_sitter", 1)                          # and you can play
        step(g, fk, 5)

    def test_escape_stops_it(self):
        g, fk = make_game()
        g.start_demo()
        step(g, fk, 20)
        self.assertIsNotNone(g.demo)
        g._on_focus(g.window, 0)                                    # a screen recorder taking the focus
        self.assertIsNotNone(g.demo)
        step(g, fk, 1, ("ESCAPE",))
        self.assertIsNone(g.demo)
        self.assertEqual(g.state, "menu")

    def test_the_text_is_plain_and_the_shots_are_in_order(self):
        fakes.install(1, {}, legacy=False)
        from game import demo
        shots = demo.script()
        self.assertTrue(shots[0].title and shots[-1].title)
        for s in shots:
            (s.title or "" + s.sub + s.caption).encode("ascii")     # the bitmap font has nothing else
            self.assertTrue(all(0 <= at < s.seconds for at, _ in s.keys))


if __name__ == "__main__":
    unittest.main()
