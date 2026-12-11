"""Episode 3 screenshots and FPS on the real GPU (opens the game window, drives the episode by script).

    py tools/campfire_shot.py places OUTDIR [--only camp,dock]          every location in 4 lights
    py tools/campfire_shot.py moments OUTDIR [--only trapdoor]          the story's big moments, played by a robot
    py tools/campfire_shot.py fps [--res 1280x720]                      FPS per tier along a fixed walk
    py tools/campfire_shot.py canary                                    the BUG-001 vertex-uniform self-test

The window is real (the same code path as playing); input comes from this script, not the keyboard.
"""
import argparse
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("FORGOTTEN_NO_DRIVE", "1")

import OpenGL  # noqa: E402

OpenGL.ERROR_CHECKING = False      # as in the game: with it on, every probe measures half speed
import numpy as np  # noqa: E402

def make_game(res):
    import glfw
    import tempfile
    # never read the player's own settings (fullscreen would render every probe at monitor size)
    os.environ.setdefault("FORGOTTEN_SAVE_DIR", tempfile.mkdtemp(prefix="forgotten_probe_"))
    from game import config as C
    C.WIDTH, C.HEIGHT = res
    from game.game import Game
    g = Game()
    glfw.swap_interval(0)
    return g


def frame(g, n=1, dt=1 / 60):
    import glfw
    for _ in range(n):
        g.input.update()
        g.dt = dt
        g.time += dt
        g.update(dt)
        g.render()
        glfw.swap_buffers(g.window)
        glfw.poll_events()


def grab(g, path):
    from OpenGL import GL as gl
    from PIL import Image
    import glfw
    w, h = glfw.get_framebuffer_size(g.window)
    gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, 0)
    gl.glReadBuffer(gl.GL_BACK)
    data = gl.glReadPixels(0, 0, w, h, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    img = np.frombuffer(data, np.uint8).reshape(h, w, 3)[::-1]
    Image.fromarray(img).save(path)


def render_only(g, n=1):
    """Draw without advancing the story (for a held pose) and swap."""
    import glfw
    for _ in range(n):
        g.render()
        glfw.swap_buffers(g.window)
        glfw.poll_events()


def pose(g, sky="night", fire=1.0, light="off"):
    """The camp with nothing going on: no script, no dialogue, no fade."""
    ep = g.campfire
    ep.reset_scene()
    ep.t = max(ep.t, 1.0)
    ep.seg, ep.script, ep.wait = "pose", None, None
    ep.set_sky(sky)
    ep.fade = ep.fade_target = 0.0
    ep.light = light
    if fire > 0.0:
        ep.light_fire(fire)
        ep.fire_logs = 3
    return ep


def _spot(g, name):
    return g.campfire.world.level.spots[name]


def places_list(g):
    """name -> (x, z, look x, look y, look z, floor y or None)"""
    from game.campfire import layout as L
    lv = g.campfire.world.level
    gy = lv.gy
    s = lv.spots
    fx, fz = L.FIRE
    cx, cz = L.CABIN
    ex, ez = L.DOCK_END
    b = L.BOATHOUSE
    tx, tz = L.TOWER
    top = lv.tower_top
    rx = s["register"]
    out = {
        "road": (-262.0, L.road_z(-262.0), -240.0, gy(-240.0, L.road_z(-240.0)) + 1.5, L.road_z(-240.0), None),
        "bridge": (L.BRIDGE_X + 14, L.road_z(L.BRIDGE_X + 14), s["bridge"][0], s["bridge"][1], s["bridge"][2], None),
        "lot": (L.LOT[0] + 6, L.LOT[1] + 9, cx + 1, gy(cx, cz) + 1.6, cz, None),
        "cabin_in": (cx - 2.4, cz + 1.6, rx[0], rx[1] + 0.2, rx[2] - 0.3, None),
        "photo_wall": (s["photo_wall"][0] + (1.9 if s["photo_wall"][0] < cx else -1.9) * (abs(s["photo_wall"][2] - cz) < 2), s["photo_wall"][2] + (0 if abs(s["photo_wall"][2] - cz) < 2 else 1.9), *s["photo_wall"], None),
        "shed": (L.SHED[0] + 5, L.SHED[1] + 6, L.SHED[0] + 1, gy(*L.SHED) + 1.2, L.SHED[1], None),
        "camp": (fx + 7.5, fz - 8.0, fx - 2.0, lv.camp_y + 0.8, fz + 1.0, None),
        "fire_close": (fx + 1.6, fz - 2.2, fx, lv.camp_y + 0.4, fz, None),
        "dock": (L.DOCK[0] - 2.0, L.DOCK_Z - 3.0, ex, 0.6, ez, None),
        "dock_end": (ex - 5.0, ez, ex + 3.0, 0.4, ez + 0.4, None),
        "boathouse": (b[0] + 8.0, b[1] - 10.0, b[0], 1.8, b[1], None),
        "boathouse_in": (b[0] - 0.5, b[1] - 1.6, b[0] + 1.5, 1.6, b[1] + 3.0, None),
        "canoe": (L.CANOE_SPOT[0] - 4.0, L.DOCK_Z + 0.4, L.CANOE_SPOT[0], 0.3, L.CANOE_SPOT[1], None),
        "island": (L.CANOE_LAND[0] + 4.0, L.CANOE_LAND[1], L.ISLAND[0] + 3, gy(*L.ISLAND) + 1.0, L.ISLAND[1], None),
        "carving": (s["carving"][0] - 2.0, s["carving"][2], *s["carving"], None),
        "tower_base": (tx + 9.0, tz - 14.0, tx, gy(tx, tz) + 9.0, tz, None),
        "tower_top": (tx - 0.2, tz + 1.4, s["tower_radio"][0], s["tower_radio"][1], s["tower_radio"][2], top),
        "tower_view": (tx + 1.6, tz - 0.4, 40.0, 4.0, 90.0, top),
        "culvert": (s["culvert"][0] + 4.0, s["culvert"][2] + 3.0, *s["culvert"], None),
        "snare": (L.SNARE[0] + 5.0, L.SNARE[1] + 5.0, L.SNARE[0], gy(*L.SNARE) + 1.6, L.SNARE[1], None),
        "log": (L.HOLLOW_LOG[0] + 4.0, L.HOLLOW_LOG[1] + 3.0, *s["hollow_log"], None),
    }
    return out


LIGHTS = {"day": ("day", 0.0, "off"), "fire": ("night", 1.1, "lantern"), "moon": ("night", 0.0, "off"), "flash": ("night", 0.0, "flash")}


def places(args):
    g = make_game(args.res)
    g.settings["quality"] = args.tier
    g.start_campfire(1)
    os.makedirs(args.out, exist_ok=True)
    only = args.only.split(",") if args.only else None
    lights = args.lights.split(",")
    for name, (x, z, lx, ly, lz, y) in places_list(g).items():
        if only and name not in only:
            continue
        for lname in lights:
            sky, fire, light = LIGHTS[lname]
            ep = pose(g, sky, fire, light)
            ep.flags.add("LANTERN")
            ep.player.place(x, z, y=y)
            ep.player.face(lx, lz, ly)
            ep.photo = True
            frame(g, 14)
            ep.player.place(x, z, y=y)
            ep.player.face(lx, lz, ly)
            render_only(g, 2)
            grab(g, os.path.join(args.out, f"{name}_{lname}.png"))
            ep.photo = False
        print("saved", name, flush=True)
    g.shutdown()


class Keys:
    """Scripted keys for the robot: stands in for the keyboard of the real window."""

    def __init__(self, g):
        import glfw
        self.frame, self.held = 0, set()
        g.input.down = lambda *ks: any(k in self.held for k in ks)
        self.glfw = glfw

    def press(self, *names):
        self.held |= {getattr(self.glfw, "KEY_" + n) for n in names}

    def release(self, *names):
        self.held -= {getattr(self.glfw, "KEY_" + n) for n in names}

    def poll_events(self):
        self.glfw.poll_events()


# moment -> (segment, when to take it, frames to let it settle)
def _moments(ep):
    from game.campfire import layout as L
    said = lambda who: ep.g.dialogue.active and who in ep._script_at()
    return {
        "greet": ("1", lambda: ep.mode == "dialogue" and ep.obj == "checkin", 25),
        "page1": ("1", lambda: ep.mode == "page", 10),
        "branches": ("1", lambda: ep.obj == "branches", 20),
        "dinner": ("1", lambda: ep.control == "seat" and ep.mode == "dialogue" and ep.fire_size > 0.8, 30),
        "swim": ("1b", lambda: ep.obj == "shine" and ep.fade < 0.05, 30),
        "swim2": ("1b", lambda: ep.mode == "dialogue" and ep.obj == "shine", 20),
        "bed": ("1b", lambda: ep.control == "lie" and ep.mode == "dialogue", 30),
        "morning": ("2", lambda: ep.mode == "dialogue" and ep.obj == "tessa", 30),
        "fishing": ("2", lambda: ep.activity is not None and ep.activity.kind == "fish" and ep.activity.caught == 1, 60),
        "photo": ("2", lambda: "photo" in ep.points, 20),
        "photo_page": ("2", lambda: ep.mode == "page", 10),
        "canoe": ("2", lambda: ep.activity is not None and ep.activity.kind == "canoe" and ep.activity.left < 35, 2),
        "carving": ("2", lambda: ep.mode == "dialogue" and ep.obj == "carving", 30),
        "towertop": ("2b", lambda: ep.mode == "dialogue" and ep.obj == "view", 25),
        "smores": ("2b", lambda: ep.mode == "dialogue" and ep.obj == "evening", 30),
        "story": ("3", lambda: ep.mode == "dialogue" and ep.obj == "story", 40),
        "prints": ("3", lambda: ep.mode == "dialogue" and ep.obj == "check", 30),
        "lake": ("3", lambda: ep.seg == "3" and ep.fov_kick > 0.8, 8),
        "car": ("4", lambda: ep.mode == "dialogue" and ep.obj == "town", 30),
        "phone": ("4", lambda: ep.mode == "dialogue" and ep.obj == "phone", 25),
        "radio": ("4", lambda: ep.mode == "dialogue" and ep.obj == "radio", 25),
        "page1891": ("4", lambda: ep.mode == "page", 10),
        "trapdoor": ("4", lambda: ep.rifle and ep.mode == "dialogue", 12),
        "flood": ("4b", lambda: ep.mode == "dialogue" and ep.flood, 25),
        "note": ("5", lambda: ep.mode == "page", 10),
        "pipe": ("5", lambda: ep.hidden, 30),
        "pipe_hand": ("5", lambda: "hand" in ep.props, 6),
        "tracks": ("5", lambda: ep.obj == "tracks" and ep.mode == "play", 20),
        "snare": ("5", lambda: ep.omar.flip, 12),
        "wall": ("6", lambda: ep.mode == "dialogue" and ep.obj == "search", 25),
        "wallphoto": ("6", lambda: ep.mode == "page", 10),
        "shoulder": ("6", lambda: ep.rifle and ep.mode == "dialogue", 12),
        "hum": ("6", lambda: ep.mode == "dialogue" and 11 not in ep.wd and ep.omar.x < -70 and ep.env["day"] > 0.5 and "LANTERN" in ep.flags and ep.obj == "key" and ep.fire_lit, 25),
        "hand": ("7", lambda: ep.mode == "dialogue" and ep.rifle, 25),
        "hunt": ("7", lambda: ep.obj == "hunt" and ep.mode == "play", 60),
        "dock": ("7", lambda: ep.eyes, 10),
        "bandage": ("8", lambda: ep.mode == "dialogue", 25),
        "day4": ("8", lambda: ep.obj == "day4" and len(ep.props) > 4, 30),
        "firetest": ("8b", lambda: ep.tessa.fx[1] > 0.8, 4),
        "night5": ("9", lambda: ep.seg in ("9", "9b") and hasattr(ep, "night") and ep.night["min"] > 330 and ep.mode == "play", 2),
        "boards": ("9b", lambda: ep.grab is not None, 8),
        "dawnroad": ("A", lambda: ep.activity is not None and ep.activity.x < -226, 2),
        "flare": ("C", lambda: ep.mode == "dialogue" and ep.obj == "signal", 4),
        "crossing": ("D", lambda: "face3" in ep.props and ep.mode == "dialogue", 15),
        "end": ("E", lambda: ep.mode == "end", 260),
    }


def moments(args):
    sys.path.insert(0, os.path.join(ROOT, "tests"))
    from camp_bot import Bot
    g = make_game(args.res)
    g.settings["quality"] = args.tier
    g.start_campfire(1)
    ep = g.campfire
    keys = Keys(g)
    os.makedirs(args.out, exist_ok=True)
    only = args.only.split(",") if args.only else None
    for name, (seg, when, settle) in _moments(ep).items():
        if only and name not in only:
            continue
        ep.begin(1)
        if seg in ("9", "9b", "A", "B", "C", "D", "E"):
            ep.flags |= {"OMAR_ALIVE", "PRYCE_ALIVE", "FIRE_TEST_DONE", "CABLE_IN", "KEROSENE", "FLARE", "LANTERN"}
        ep.start_segment(seg, save=False)
        ep.__dict__.pop("scare", None)
        bot = Bot(g, keys, render_every=0)
        try:
            for _ in range(20000):
                if when():
                    break
                bot.act()
                if ep.capture:
                    render_only(g, 1)
            else:
                raise AssertionError("never happened")
            frame(g, settle)
            render_only(g, 1)
            print(name, ep.seg, ep.mode, f"fade {ep.fade:.2f} dying {ep.dying:.1f} caught {ep.stats['caught']}", getattr(ep, "night", ""))
            grab(g, os.path.join(args.out, f"{name}.png"))
            print("saved", name, flush=True)
        except Exception as exc:
            print("FAILED", name, type(exc).__name__, str(exc)[:200], flush=True)
        keys.held.clear()
    g.shutdown()


WALK = [(-150.0, -40.0), (-130.0, -45.0), (-110.0, -43.0), (-96.0, -14.0), (-84.0, 60.0), (-70.0, 90.0),
        (-50.0, 98.0), (-74.0, 78.0)]


def fps(args):
    g = make_game(args.res)
    from OpenGL import GL as gl
    out = {}
    g.start_campfire(1)
    ep = g.campfire
    from game.campfire import layout as L
    ep = pose(g, args.sky, 1.0, "flash" if args.sky == "night" else "off")
    ep.omar.place(*L.SEAT_W[:2], clip="sit")
    ep.tessa.place(*L.SEAT_E[:2], clip="sit")
    for tier in args.tiers.split(","):
        for retro in ((False, True) if tier == "medium" else (False,)):
            g.settings["quality"] = tier
            g.settings["ep3_retro"] = retro
            render_only(g, 20)
            gl.glFinish()
            times = []
            start = last = time.perf_counter()
            for i in range(args.frames):
                u = i / args.frames * (len(WALK) - 1)
                k = int(u)
                t = u - k
                a, b = WALK[k], WALK[min(k + 1, len(WALK) - 1)]
                x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                ep.player.place(x, z)
                ep.player.face(L.FIRE[0], L.FIRE[1])
                ep.player.yaw += 40.0 * math.sin(i * 0.02)
                ep.t += 1 / 60
                ep.omar.update(1 / 60)
                ep.tessa.update(1 / 60)
                render_only(g, 1)
                now = time.perf_counter()          # frame-to-frame time, CPU and GPU overlapping as in play
                times.append(now - last)
                last = now
            gl.glFinish()                          # the average includes every queued GPU frame
            total = time.perf_counter() - start
            times = np.array(times[10:])
            key = tier + ("+retro" if retro else "")
            out[key] = dict(avg_fps=round(args.frames / total, 1),
                            p95_ms=round(float(np.percentile(times, 95)) * 1000, 1),
                            worst_ms=round(float(times.max()) * 1000, 1))
            print(key, out[key], flush=True)
    r = ep.renderer
    out["canary"] = r.canary()
    out["res"] = list(args.res)
    print(json.dumps(out))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=1)
    g.shutdown()


def canary(args):
    g = make_game(args.res)
    g.start_campfire(1)
    ok = n = 0
    for tier in ("low", "medium", "high", "ultra"):
        g.settings["quality"] = tier
        for sky in ("night", "day", "rain", "dusk", "fog", "dawn"):
            pose(g, sky)
            render_only(g, 2)
            ok += g.campfire.renderer.canary()
            n += 1
    print(f"canary {ok}/{n}")
    g.shutdown()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["places", "moments", "fps", "canary"])
    ap.add_argument("out", nargs="?", default="docs/ep3_story/shots")
    ap.add_argument("--tier", default="medium")
    ap.add_argument("--tiers", default="low,medium,high,ultra")
    ap.add_argument("--lights", default="day,fire,moon,flash")
    ap.add_argument("--sky", default="night")
    ap.add_argument("--only", default="")
    ap.add_argument("--frames", type=int, default=400)
    ap.add_argument("--json", default="")
    ap.add_argument("--res", default="1280x720")
    args = ap.parse_args()
    args.res = tuple(int(v) for v in args.res.split("x"))
    {"places": places, "moments": moments, "fps": fps, "canary": canary}[args.cmd](args)


if __name__ == "__main__":
    main()
