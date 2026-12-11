"""Sky Canyon - a motion-controlled plane game.

    python main.py                 auto-detect the controller (keyboard always works)
    python main.py --port COM5     use a specific serial port
"""
import argparse
import math
import random
import sys

import pygame
from OpenGL.GL import *
from OpenGL.GLU import gluLookAt, gluPerspective

import config as C
from controller import Controller
from hud import HUD
from plane import Plane
from rings import RingManager
from world import World, draw_sky, setup_fog


# in-game toggles to find the right controller axis mapping
AXIS_KEYS = {pygame.K_F1: "SWAP_AXES", pygame.K_F2: "INVERT_ROLL", pygame.K_F3: "INVERT_PITCH",
             pygame.K_F4: "BUTTON_ACTIVE_LOW"}


class Game:
    def __init__(self, w, h, port=None, autopilot=False):
        self.w, self.h = w, h
        self.autopilot = autopilot
        self._init_gl()
        self.world = World()
        self.plane = Plane()
        self.rings = RingManager()
        self.hud = HUD(w, h)
        self.controller = Controller(port)
        self.clock = pygame.time.Clock()
        self.fps = 0.0
        self.time = 0.0
        self.boost_fov = 0.0
        self.reset()

    def _init_gl(self):
        glViewport(0, 0, self.w, self.h)
        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)
        glShadeModel(GL_SMOOTH)
        glClearColor(*C.FOG_COLOR, 1.0)
        glHint(GL_PERSPECTIVE_CORRECTION_HINT, GL_NICEST)
        # lighting is only switched on for the rings
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glEnable(GL_NORMALIZE)
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.5, 0.45, 0.45, 1.0))
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.75, 0.7, 0.65, 1.0))
        glLightfv(GL_LIGHT0, GL_SPECULAR, (0.0, 0.0, 0.0, 1.0))
        glEnable(GL_LIGHT0)
        setup_fog()

    def reset(self):
        self.world.reset()
        self.plane.reset()
        self.rings.reset()
        self.lives = C.LIVES
        self.elapsed = 0.0
        self.invincible = 0.0
        self.flash = 0.0
        self.shake = 0.0
        self.end_timer = 0.0
        self.state = "playing"
        self.cam_x = 0.0
        self.cam_y = self.plane.y + C.CAMERA_HEIGHT
        self.show_message("FLY THROUGH THE RINGS!", C.HUD_ACCENT_COLOR, 2.5)
        self.world.update(self.plane.dist)

    def show_message(self, text, color, seconds=C.MESSAGE_SEC):
        self.message = text
        self.message_color = color
        self.message_timer = seconds

    # -------------------------------------------------------------- loop ---
    def run(self, test_seconds=None, screenshot=None):
        prev_button = False
        running = True
        while running:
            dt = self.clock.tick(C.FPS_CAP) / 1000.0
            dt = min(dt, 0.05)                    # avoid huge jumps after a hitch
            self.time += dt
            self.fps = self.clock.get_fps()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_p and self.state in ("playing", "paused"):
                        self.state = "paused" if self.state == "playing" else "playing"
                    elif event.key == pygame.K_c:
                        if self.controller.recalibrate():
                            self.show_message("CALIBRATING - HOLD LEVEL", C.HUD_ACCENT_COLOR, 2.5)
                        else:
                            self.show_message("NO CONTROLLER CONNECTED", (255, 150, 150))
                    elif event.key == pygame.K_SPACE:
                        self._try_restart()
                    elif event.key in AXIS_KEYS:
                        name = AXIS_KEYS[event.key]
                        setattr(C, name, not getattr(C, name))
                        self.show_message(f"{name} = {getattr(C, name)}", C.HUD_ACCENT_COLOR)
                        print(f"[config] paste into config.py:  SWAP_AXES = {C.SWAP_AXES}   "
                              f"INVERT_ROLL = {C.INVERT_ROLL}   INVERT_PITCH = {C.INVERT_PITCH}   "
                              f"BUTTON_ACTIVE_LOW = {C.BUTTON_ACTIVE_LOW}")

            keys = pygame.key.get_pressed()
            self.controller.update(dt, keys)
            button = self.controller.button
            if button and not prev_button:
                self._try_restart()
            prev_button = button

            if self.state == "playing":
                self.update(dt, keys[pygame.K_SPACE] or button)
            elif self.state in ("gameover", "win"):
                self.end_timer += dt
                self.rings.animate(dt)
            self.message_timer -= dt

            self.render()
            if test_seconds is not None and self.time >= test_seconds:
                running = False
                if screenshot:
                    self.save_screenshot(screenshot)
            pygame.display.flip()
        self.controller.close()

    def _try_restart(self):
        if self.state in ("gameover", "win") and self.end_timer > C.RESTART_DELAY_SEC:
            self.reset()

    def update(self, dt, boost):
        p = self.plane
        roll, pitch = self.controller.roll, self.controller.pitch
        if self.autopilot:
            roll, pitch = self._autopilot()
        p.update(dt, roll, pitch, boost)
        self.elapsed += dt
        self.invincible = max(0.0, self.invincible - dt)
        self.flash = max(0.0, self.flash - dt)
        self.shake = max(0.0, self.shake - dt)

        # collisions: buildings on both sides and the road
        limit = C.STREET_HALF_WIDTH - C.PLANE_HALF_WINGSPAN
        if abs(p.x) > limit:
            side = 1.0 if p.x > 0 else -1.0
            p.x = side * limit
            p.vx = 0.0
            if self.invincible <= 0:
                self.crash()
                p.x = side * (limit - C.WALL_BOUNCE)
        if p.y < C.MIN_HEIGHT:
            p.y = C.MIN_HEIGHT
            p.vy = max(p.vy, 0.0)
            if self.invincible <= 0:
                self.crash()
                p.y = C.ROAD_BOUNCE_HEIGHT

        self.world.update(p.dist)

        for ev in self.rings.update(dt, p):
            if ev[0] == "collect":
                _, points, mult = ev
                text = f"+{points}" + (f"   COMBO x{mult}" if mult > 1 else "")
                self.show_message(text, C.HUD_ACCENT_COLOR)
            elif ev[0] == "miss":
                self.show_message("MISSED - COMBO RESET", (255, 170, 170))

        if self.state == "playing" and self.rings.collected >= C.RING_COUNT:
            self.state = "win"
            self.end_timer = 0.0

    def crash(self):
        self.lives -= 1
        self.invincible = C.INVINCIBLE_SEC
        self.flash = C.FLASH_SEC
        self.shake = C.SHAKE_SEC
        self.show_message("CRASH!", (255, 110, 110))
        if self.lives <= 0:
            self.state = "gameover"
            self.end_timer = 0.0

    def _autopilot(self):
        """Debug helper (--autopilot): steer at the next ring."""
        r = self.rings.next_ring()
        tx, ty = (r.x, r.y) if r else (0.0, 12.0)
        m = C.MAX_ANGLE_DEG
        roll = max(-m, min(m, (tx - self.plane.x) * 8.0))
        pitch = max(-m, min(m, (ty - self.plane.y) * 8.0))
        return roll, pitch

    # ------------------------------------------------------------ render ---
    def render(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        draw_sky(self.w, self.h)

        p = self.plane
        dt = self.clock.get_time() / 1000.0
        k = 1.0 - math.exp(-C.CAMERA_SMOOTHING * min(dt, 0.05))
        self.cam_x += (p.x * C.CAMERA_FOLLOW_X - self.cam_x) * k
        cam_y_target = C.START_HEIGHT + (p.y - C.START_HEIGHT) * C.CAMERA_FOLLOW_Y + C.CAMERA_HEIGHT
        self.cam_y += (cam_y_target - self.cam_y) * k
        sx = sy = 0.0
        if self.shake > 0:
            amp = C.SHAKE_AMOUNT * self.shake / C.SHAKE_SEC
            sx, sy = random.uniform(-amp, amp), random.uniform(-amp, amp)

        boost_target = C.BOOST_FOV if (p.boosting and self.state == "playing") else 0.0
        self.boost_fov += (boost_target - self.boost_fov) * (1.0 - math.exp(-8.0 * min(dt, 0.05)))

        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(C.FOV + self.boost_fov, self.w / self.h, C.NEAR_CLIP, C.FAR_CLIP)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glRotatef(p.roll * C.CAMERA_ROLL_SCALE, 0, 0, 1)
        cam_x = max(-C.STREET_HALF_WIDTH + 1, min(C.STREET_HALF_WIDTH - 1, self.cam_x + sx))
        gluLookAt(cam_x, max(1.5, self.cam_y + sy), -(p.dist - C.CAMERA_BACK),
                  p.x * 0.9, p.y + C.CAMERA_LOOK_UP, -(p.dist + C.CAMERA_LOOK_AHEAD),
                  0, 1, 0)

        glEnable(GL_FOG)
        self.world.draw()
        p.draw_shadow()
        self.rings.draw(p.dist, self.time)
        blink = self.invincible > 0 and int(self.time * 14) % 2 == 0
        if not blink:
            p.draw()
        glDisable(GL_FOG)

        self.hud.begin()
        self.hud.draw(self)
        self.hud.end()

    def save_screenshot(self, path):
        glReadBuffer(GL_BACK)
        data = glReadPixels(0, 0, self.w, self.h, GL_RGB, GL_UNSIGNED_BYTE)
        surf = pygame.image.frombuffer(data, (self.w, self.h), "RGB")
        pygame.image.save(pygame.transform.flip(surf, False, True), path)
        print(f"screenshot saved to {path}")


def create_window():
    flags = pygame.DOUBLEBUF | pygame.OPENGL
    if C.FULLSCREEN:
        flags |= pygame.FULLSCREEN
    size = (C.WINDOW_WIDTH, C.WINDOW_HEIGHT)
    if C.MULTISAMPLE:
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, C.MULTISAMPLE)
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
    for attempt in range(3):
        try:
            if attempt == 0:
                return pygame.display.set_mode(size, flags, vsync=1)
            return pygame.display.set_mode(size, flags)
        except pygame.error as e:
            print(f"display mode failed ({e}), retrying with fewer options")
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 0)
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 0)
    raise SystemExit("Could not open an OpenGL window")


def main():
    ap = argparse.ArgumentParser(description="Sky Canyon - motion-controlled plane game")
    ap.add_argument("--port", help="serial port of the controller, e.g. COM5 or /dev/ttyUSB0")
    ap.add_argument("--autopilot", action="store_true", help="debug: fly towards the rings automatically")
    ap.add_argument("--test-seconds", type=float, help=argparse.SUPPRESS)
    ap.add_argument("--screenshot", help=argparse.SUPPRESS)
    args = ap.parse_args()

    pygame.init()
    create_window()
    pygame.display.set_caption("Sky Canyon")
    w, h = pygame.display.get_surface().get_size()
    game = Game(w, h, port=args.port, autopilot=args.autopilot)
    try:
        game.run(test_seconds=args.test_seconds, screenshot=args.screenshot)
    finally:
        pygame.quit()


if __name__ == "__main__":
    sys.exit(main())
