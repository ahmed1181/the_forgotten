"""The photos on the attic wall: nine pictures of you, taken in the game itself -> assets/textures/polaroids.jpg

    py tools/make_polaroids.py
"""
import json
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["FORGOTTEN_SAVE_DIR"] = os.path.join(tempfile.gettempdir(), "forgotten_shots_save")
os.environ["FORGOTTEN_LEGACY"] = "0"
import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = False
import glfw  # noqa: E402
import numpy as np  # noqa: E402
from OpenGL import GL as gl  # noqa: E402
from PIL import Image, ImageEnhance, ImageFilter  # noqa: E402

# camera x y z yaw pitch level, you: room x y z yaw(rad) clip lean, flash
SHOTS = [
    ((5.6, 4.6, 8.0, -135, -8, 1), ("guest", 3.4, 3.0, 5.6, 2.6, "idle", 0.0), False),
    ((5.0, 4.6, 10.6, 115, -8, 1), ("bathroom", 4.0, 3.0, 13.2, 0.6, "look", 0.0), False),
    ((11.5, 1.6, 9.5, -120, -6, 0), ("mainhall", 9.6, 0.0, 6.0, 0.6, "walk", 0.0), False),
    ((5.8, 1.5, 4.2, 120, -8, 0), ("kitchen", 4.3, 0.0, 6.8, 2.4, "idle", 0.0), False),
    ((6.2, 1.6, 10.2, 140, -10, 0), ("living", 2.6, 0.0, 12.4, 2.0, "idle", 0.0), False),
    ((12.0, 1.4, 27.0, -105, -3, 0), ("yard", 9.5, 0.0, 19.5, 3.0, "walk", 0.0), True),
    ((14.0, 1.6, 41.0, 165, -4, 0), ("yard", 7.3, 0.0, 41.6, 0.2, "idle", 0.0), True),
    ((11.8, 4.6, 9.6, -110, -8, 1), ("uphall", 9.4, 3.0, 4.6, 0.2, "look", 0.0), False),
    ((17.6, 1.5, 10.4, 110, -10, 0), ("dining", 16.0, 0.0, 14.4, 2.8, "sit", 0.0), False),
]


def main():
    from game import characters
    from game.game import Game
    g = Game()
    cells = []
    try:
        g.renderer.post_enabled = False
        for cam, you, flash in SHOTS:
            g.start_episode("house_sitter", 2)
            ep = g.episode
            ep.skip_drive()
            ep.card, ep.subs, ep.power = None, [], True
            ep.lit_rooms = {r.id for r in g.world.room_list}
            ep._apply_lights()
            g.fade = g.fade_target = 0.0
            g.flashlight_on = flash
            x, y, z, yaw, pitch, level = cam
            p = g.player
            p.level = level
            p.position[:] = (x, y, z)
            p.foot_y = y - p.eye_h
            p.yaw, p.pitch = yaw, pitch
            p.refresh_direction()
            g.flash_dir = p.front.copy()
            g.current_room = g.world.room_at(x, z, level)
            body = characters.person("omar", 1.78, "sitter")
            room, bx, by, bz, byaw, clip, lean = you
            body.update(0.6, 0.0, clip=clip)
            body.update(0.6, 0.0, clip=clip)
            real = type(ep).extra_draws

            def extra(draws, t, ep=ep, real=real):
                out = real(ep, draws, t)
                if room in draws:
                    draws[room].dynamic += body.render(bx, by, bz, byaw, lean=lean)
                return out
            ep.extra_draws = extra
            for i in range(6):
                g.time, g.dt = 1.0 + i / 30, 1 / 30
                g.render()
                glfw.swap_buffers(g.window)
            g.render()
            w, h = glfw.get_framebuffer_size(g.window)
            gl.glReadBuffer(gl.GL_BACK)
            a = np.frombuffer(gl.glReadPixels(0, 0, w, h, gl.GL_RGB, gl.GL_UNSIGNED_BYTE), np.uint8).reshape(h, w, 3)[::-1]
            s = int(h * 0.62)
            x0, y0 = (w - s) // 2, int(h * 0.26)
            im = Image.fromarray(a[y0:y0 + s, x0:x0 + s]).resize((256, 256), Image.LANCZOS)
            im = ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(0.8))).enhance(0.6)
            im = ImageEnhance.Brightness(ImageEnhance.Contrast(im).enhance(1.15)).enhance(0.8 if flash else 1.25)
            cells.append(im)
            ep.__dict__.pop("extra_draws", None)
    finally:
        g.shutdown()
    sheet = Image.new("RGB", (768, 768))
    for i, im in enumerate(cells):
        sheet.paste(im, ((i % 3) * 256, (i // 3) * 256))
    out = os.path.join(ROOT, "assets", "textures", "polaroids.jpg")
    sheet.save(out, quality=88)
    meta = os.path.join(ROOT, "assets", "textures", "textures.json")
    with open(meta, encoding="utf-8") as f:
        d = json.load(f)
    d["polaroids"] = {"tex_scale": 1.0, "source": "this game (tools/make_polaroids.py)"}
    with open(meta, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    print("saved", out)


if __name__ == "__main__":
    main()
