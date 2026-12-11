"""Real-GPU screenshots: opens the game window, places the camera, renders, saves PNGs.

    py tools/shot.py OUT_DIR --menu
    py tools/shot.py OUT_DIR [--night N] [--lights] [--flash] [--stalker X Z LEVEL] name x y z yaw pitch level ...
        looks: --clean (no HUD)  --lamp (this room's lamp only)  --day (even inspection light)
               --crisp / --retro (the old-camera filter off / on)
    py tools/shot.py OUT_DIR --legacy name x y z yaw pitch level ...      (the original house)
    py tools/shot.py OUT_DIR --night 1 --drive SECONDS name 0 0 0 YAW PITCH 0
        (at the wheel: SECONDS of gas from the night's start; YAW turns your head from straight ahead)
    py tools/shot.py OUT_DIR --night 1 --watcher name x y z yaw pitch level
        (Episode 1's hidden man: you look the way given by yaw while he takes cover, then the view turns
        to the part of him that shows; also saves name_zoom.png, the middle of the picture 4x)
    py tools/shot.py OUT_DIR --night 5 --feed kitchen name x y z yaw pitch level
        (the phone open on the CAMERAS tab, showing that camera live; cameras put up: kitchen, hall, upstairs)
    py tools/shot.py OUT_DIR --night 6 --clip n5:hall SECONDS name x y z yaw pitch level
        (night 5's recording, SECONDS into that camera's clip)

y is the eye height in metres. Uses the real renderer (needs OpenGL 3.3).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FORGOTTEN_NO_STORY", "1")
os.environ.setdefault("FORGOTTEN_SAVE_DIR", os.path.join(tempfile.gettempdir(), "forgotten_shots_save"))

import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = os.environ.get("FORGOTTEN_GL_DEBUG") == "1"   # as in the game: before OpenGL.GL
import glfw  # noqa: E402
import numpy as np  # noqa: E402
from OpenGL import GL as gl  # noqa: E402
from PIL import Image  # noqa: E402


def grab(window, path):
    w, h = glfw.get_framebuffer_size(window)
    gl.glReadBuffer(gl.GL_BACK)
    data = gl.glReadPixels(0, 0, w, h, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
    img = np.frombuffer(data, np.uint8).reshape(h, w, 3)[::-1]
    Image.fromarray(img).save(path)


def main(argv):
    out = argv[0]
    args = argv[1:]
    if "--legacy" in args:
        args.remove("--legacy")
        os.environ["FORGOTTEN_LEGACY"] = "1"
    else:
        os.environ["FORGOTTEN_LEGACY"] = "0"
    from game.game import Game
    os.makedirs(out, exist_ok=True)
    g = Game()
    try:
        if args and args[0] == "--menu":
            for i in range(40):
                g.time = 5.0 + i / 30
                g.update(1 / 30)
                g.render()
                glfw.swap_buffers(g.window)
            grab(g.window, os.path.join(out, "menu.png"))
            return
        night, lights, flash, stalker, drive, episode, dawn = 1, False, False, None, None, "house_sitter", False
        watcher, feed, clip = False, None, None
        look = set()
        while args and args[0].startswith("--"):
            opt = args.pop(0)
            if opt == "--night":
                night = int(args.pop(0))
            elif opt == "--lights":
                lights = True
            elif opt == "--flash":
                flash = True
            elif opt == "--episode":
                episode = args.pop(0)
            elif opt == "--dawn":
                dawn = True
            elif opt == "--drive":
                drive = float(args.pop(0))
            elif opt == "--stalker":
                stalker = (float(args.pop(0)), float(args.pop(0)), int(args.pop(0)))
            elif opt in ("--clean", "--day", "--lamp", "--retro", "--crisp"):
                look.add(opt)
            elif opt == "--watcher":
                watcher = True
            elif opt == "--feed":
                feed = args.pop(0)
            elif opt == "--clip":
                clip = (args.pop(0), float(args.pop(0)))
        if "--crisp" in look or "--retro" in look:
            g.renderer.post_enabled = "--retro" in look
        if "--day" in look:                                    # (no scene is set by day: an even inspection light)
            draw_scene = g.renderer.draw_scene

            def bright(sc, target=None):
                for d in sc.draws:
                    d.ambient = 11.0
                return draw_scene(sc, target=target)
            g.renderer.draw_scene = bright
        while args:
            name, x, y, z, yaw, pitch, level = args[:7]
            args = args[7:]
            if g.legacy:
                g.start_game(wake_scene=False)
            else:
                g.start_episode("house_sitter", night)
                ep = g.episode
                ep.card = None
                if drive is None:
                    ep.skip_drive()
                g.fade = g.fade_target = 0.0
                if lights:
                    ep.power = True
                    ep.lit_rooms = {r.id for r in g.world.room_list}
                    ep._apply_lights()
                g.flashlight_on = flash
                if "--lamp" in look:                           # only the lamp of the room you stand in
                    room = g.world.room_at(float(x), float(z), int(level))
                    ep.power = True
                    ep.lit_rooms = {room}
                    ep._apply_lights()
                if "--clean" in look:                          # no HUD
                    ep.subs = []
                    ep._draw_tasks = lambda ui: None
                if stalker:
                    k = g.killer
                    k.x, k.z, k.level = stalker
                    k.foot_y = {-1: -3.0, 0: 0.0, 1: 3.0, 2: 6.0}[k.level]
                    k.wake()
                    k.room = g.world.room_at(k.x, k.z, k.level)
                    import math
                    cy = math.radians(float(yaw))
                    k.yaw = math.atan2(-math.cos(cy), -math.sin(cy))    # facing the camera
            p = g.player
            if drive is not None and g.episode is not None and g.episode.drive is not None:
                d = g.episode.drive
                pedal = type("Pedal", (), {"just": {}, "down": lambda self, *k: glfw.KEY_W in k})()
                for i in range(int(drive * 30)):
                    d.update(1 / 30, pedal)
                p.yaw += float(yaw)
                p.pitch = float(pitch)
                p.refresh_direction()
                g.flash_dir = p.front.copy()
                for i in range(6):
                    g.time, g.dt = 1.0 + i / 30, 1 / 30
                    g.render()
                    glfw.swap_buffers(g.window)
                g.render()
                grab(g.window, os.path.join(out, name + ".png"))
                print("saved", name)
                continue
            p.level = int(level)
            p.position[:] = (float(x), float(y), float(z))
            p.foot_y = float(y) - p.eye_h
            p.yaw, p.pitch = float(yaw), float(pitch)
            p.refresh_direction()
            g.flash_dir = p.front.copy()
            g.current_room = g.world.room_at(float(x), float(z), int(level))
            ep = g.episode
            if watcher and ep is not None:
                aimed = _watcher(g, ep)
                print("him:", "\n  ".join(ep.sight.debug_lines()) if aimed else "did not come")
            if (feed or clip) and ep is not None:
                _phone(g, ep, feed, clip)
            for i in range(6):
                g.time = 1.0 + i / 30
                g.dt = 1 / 30
                if stalker and g.killer.body is not None:
                    g.killer.body.update(1 / 30, 0.0)
                g.render()
                glfw.swap_buffers(g.window)
            g.render()
            grab(g.window, os.path.join(out, name + ".png"))
            if watcher:
                img = Image.open(os.path.join(out, name + ".png"))
                w, h = img.size
                img.crop((w * 3 // 8, h * 3 // 8, w * 5 // 8, h * 5 // 8)).resize((w, h), Image.NEAREST) \
                    .save(os.path.join(out, name + "_zoom.png"))
            print("saved", name)
    finally:
        g.shutdown()


def _watcher(g, ep, seconds=20.0):
    """Let the hidden man take his place while you look the given way, then look at what shows of him."""
    import math
    p = g.player
    s = ep.sight
    s.cooldown = 0.0
    ep._drawn = {g.current_room, "yard"} | set(g.world.visible_rooms(g.current_room))
    for i in range(int(seconds * 30)):
        eye = p.eye_position(g.time)
        s.update(1 / 30, ep._stalker_ctx(eye))
        s.animate(1 / 30)
        if s.state == "watch":
            break
    if s.state != "watch":
        return False
    eye = p.eye_position(g.time)
    vis, pts = s.visible_from(eye, p.level, s.x, s.z, s.level)
    target = pts[int(np.argmax(vis))] if vis.any() else pts[0]
    to = target - eye
    p.yaw = math.degrees(math.atan2(to[2], to[0]))
    p.pitch = math.degrees(math.atan2(to[1], math.hypot(to[0], to[2])))
    p.refresh_direction()
    g.flash_dir = p.front.copy()
    s.tick = 0.0
    s.update(1 / 30, ep._stalker_ctx(eye))
    return True


def _phone(g, ep, feed, clip):
    """The phone out, on the CAMERAS tab: a camera live, or a clip of the night-5 recording."""
    c = ep.cams
    if not c.placed:
        c.carrying = 3
        for m in ("kitchen", "hall", "upstairs"):
            c.mount(m)
    ep.phone_open, ep.tab, ep.feed_tex = True, 1, None
    if feed:
        if feed not in c.placed:
            c.carrying += 1
            c.mount(feed)
        c.view = c.placed_ids().index(feed)
    if clip:
        cid, sec = clip
        c.record()
        c._clips = None
        mid = cid.split(":", 1)[1]
        if mid not in c.placed:
            c.carrying += 1
            c.mount(mid)
        if cid not in c.unlocked:
            c.unlocked.append(cid)
        c.play(cid)
        c.update(sec)
    g.state = "playing"


if __name__ == "__main__":
    main(sys.argv[1:])
