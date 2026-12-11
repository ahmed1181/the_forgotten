"""Window, input, game states and the main loop.

States: menu -> intro -> playing (<-> paused) -> ending (drive-away) -> victory, or gameover.
While a dialogue box or a note is open, the house is frozen (visual-novel style).
"""
import math
import os
import time
from types import SimpleNamespace

import glfw
import numpy as np

from . import config as C
from . import models, saves, story, viewmodel
from .audio import Audio
from .dialogue import Dialogue
from .entities import Player
from .events import AmbientEvents
from .hud import UIBatch, draw_game_ui
from .killer import Killer, player_view
from .menu import Menu
from .mathutil import normalize, scale_matrix, translate
from .nav import NavGrid
from .rats import Rats
from .renderer import Renderer
from .world import World, YARD_ID

KEY_GROUPS = {
    "start": (glfw.KEY_ENTER, glfw.KEY_KP_ENTER, glfw.KEY_SPACE),
    "confirm": (glfw.KEY_ENTER, glfw.KEY_KP_ENTER),
    "restart": (glfw.KEY_R,),
    "flash": (glfw.KEY_F,),
    "use": (glfw.KEY_E,),
    "pause": (glfw.KEY_P,),
    "mute": (glfw.KEY_M,),
    "fire": (),                                         # left mouse button
    "holster": (glfw.KEY_Q,),
    "heal": (glfw.KEY_H,),
    "skip": (glfw.KEY_TAB,),
    "advance": (glfw.KEY_E, glfw.KEY_SPACE, glfw.KEY_ENTER, glfw.KEY_KP_ENTER),
    "fullscreen": (glfw.KEY_F11,),
    "sens_down": (glfw.KEY_LEFT_BRACKET,),
    "sens_up": (glfw.KEY_RIGHT_BRACKET,),
    "up": (glfw.KEY_W, glfw.KEY_UP),
    "down": (glfw.KEY_S, glfw.KEY_DOWN),
    "left": (glfw.KEY_A, glfw.KEY_LEFT),
    "right": (glfw.KEY_D, glfw.KEY_RIGHT),
    "back": (glfw.KEY_ESCAPE, glfw.KEY_BACKSPACE),
    "phone": (glfw.KEY_TAB,),
    "quit_menu": (glfw.KEY_Q,),
    "lock": (glfw.KEY_L,),
    "reply1": (glfw.KEY_1,),
    "reply2": (glfw.KEY_2,),
    "reply3": (glfw.KEY_3,),
    "fps": (glfw.KEY_F3,),
    "stalker_debug": (glfw.KEY_F4,),
    "jump": (glfw.KEY_F6,),
    "demo": (glfw.KEY_F10,),                             # the hands-free tour (game/demo.py), from the menu
}
MOUSE_GROUPS = ("start", "fire", "advance")


class Input:
    """Polls GLFW once per frame and reports 'just pressed' edges."""

    def __init__(self, window):
        self.window = window
        self._prev = {name: False for name in KEY_GROUPS}
        self.just = {name: False for name in KEY_GROUPS}
        self.aim_held = False              # right mouse button held (aiming down the sights in the arcade)

    def down(self, *keys):
        return any(glfw.get_key(self.window, k) == glfw.PRESS for k in keys)

    def update(self):
        mouse = glfw.get_mouse_button(self.window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS
        self.aim_held = glfw.get_mouse_button(self.window, glfw.MOUSE_BUTTON_RIGHT) == glfw.PRESS
        for name, keys in KEY_GROUPS.items():
            now = self.down(*keys) or (mouse and name in MOUSE_GROUPS)
            self.just[name] = now and not self._prev[name]
            self._prev[name] = now


def flashlight_flicker(t, fear=0.0):
    """1.0 = steady beam; dips toward 0.25 in short bursts, more often when the killer is near."""
    s = math.sin(t * 23.0) * math.sin(t * 7.7) + 0.5 * math.sin(t * 41.0)
    return 0.25 + 0.35 * abs(math.sin(t * 90.0)) if s > 1.2 - fear * 0.85 else 1.0


def _glow_ball(pos, size, tint):
    """A glowing ball `size` across (a flame, a light bulb, the globe of a lamp)."""
    if "kit/ball" not in models.MESHES:
        from .homekit import lathe
        models.register_mesh("kit/ball", lathe([(0.5 * math.sin(a), -0.5 * math.cos(a)) for a in np.linspace(0, math.pi, 9)], 14))
    return models.mesh_object("kit/ball", translate(*pos) @ scale_matrix(*size), "wood", tint, emissive=True)


class Game:
    TITLE_TIME = 2.8

    def __init__(self):
        self.cursor = (0.0, 0.0)
        self.demo = None                                   # the hands-free tour while it runs (game/demo.py)
        self.time = 0.0
        self.dt = 1 / 60
        self.state = "menu"
        # The story (intro + dialogue scenes) can be switched off, e.g. for automated tests.
        self.story_enabled = os.environ.get("FORGOTTEN_NO_STORY") != "1"
        # legacy = the original single-house game (kept for the old tests); otherwise the episode menu
        self.legacy = os.environ.get("FORGOTTEN_LEGACY") == "1"
        self.settings = saves.load_settings()
        self.sensitivity = C.MOUSE_SENSITIVITY * self.settings["sensitivity"]
        Player.bob_scale = 1.0 if self.settings.get("shake", True) else 0.3
        self._base_volume = C.MASTER_VOLUME
        C.MASTER_VOLUME = self._base_volume * self.settings["volume"]
        self.fullscreen = False
        self.window = self._create_window()
        self.input = Input(self.window)
        self.renderer = Renderer()
        self.renderer.post_enabled = bool(self.settings["retro"])
        self._apply_graphics()
        self.audio = Audio()
        self.episode = None
        self.sky_cabinet = None                            # SKY CANYON, the other cabinet (its process)
        self.arcade = None                                 # LAST ROUND, the gas station's arcade cabinet
        self.campfire = None                               # Episode 3 (game/campfire/), built on first play
        self.menu = None
        self.slots = {}                                    # episode id -> its world, AI, GPU batches, controller
        self.loading = None                                # (episode, night) shown as LOADING for a frame
        if self.legacy:
            self.world = World()
            self.nav = NavGrid(self.world)
            self.killer = Killer(self.world, self.nav)
            self.rats = Rats(self.world, self.nav)
            self.renderer.build_batches(self.world.meshes)
        else:
            self.menu = Menu(self.settings, self._apply_setting)
            self.use_episode("house_sitter")               # (the menu's backdrop is the Episode 1 house)
        self.events = AmbientEvents()
        self.dialogue = Dialogue(on_blip=lambda: self.audio.play("text_blip", 0.25))
        self.ui = UIBatch()
        self.ui_top = UIBatch()                            # text drawn over the phone's camera feed
        self.show_fps = False
        self.intro = None                                  # built on first use (game/intro.py)
        self._reset_run()
        self._fps_timer, self._fps_frames = 0.0, 0
        self.fps = 0.0
        if self.settings.get("fullscreen"):
            self.toggle_fullscreen()

    def _apply_setting(self, key):
        """Called by the menu when a setting changes."""
        s = self.settings
        if key == "sensitivity":
            self.sensitivity = C.MOUSE_SENSITIVITY * s["sensitivity"]
        elif key == "volume":
            C.MASTER_VOLUME = self._base_volume * s["volume"]
            self.audio.play("switch", 0.6)
        elif key == "retro":
            self.renderer.post_enabled = bool(s["retro"])
        elif key == "fullscreen" and bool(s["fullscreen"]) != self.fullscreen:
            self.toggle_fullscreen()
        elif key in ("brightness", "quality"):
            self._apply_graphics()
        elif key == "shake":
            Player.bob_scale = 1.0 if s.get("shake", True) else 0.3
        elif key == "mic":
            ep = self.slots.get("house_sitter")
            ctl = ep.episode if ep is not None else None
            if ctl is not None and hasattr(ctl, "start_mic"):
                if s["mic"]:
                    err = ctl.start_mic()
                    if err:
                        s["mic"] = False
                        if self.menu is not None:
                            self.menu.notice = err
                elif ctl.mic is not None:
                    ctl.mic.stop()

    def _apply_graphics(self):
        """Brightness and the graphics quality preset (render resolution, bloom)."""
        s, r = self.settings, self.renderer
        q = C.QUALITY.get(s.get("quality", "medium"), C.QUALITY["medium"])
        r.brightness = max(0.5, min(1.8, float(s.get("brightness", 1.0))))
        r.render_height = q["render_height"]
        r.scale = q.get("scale", 1.0)
        r.bloom = q["bloom"]

    # every episode: (layout module, controller module) in game/episodes/
    EPISODE_MODULES = {"house_sitter": ("house_sitter_layout", "house_sitter")}

    def use_episode(self, episode_id):
        """Make an episode's world current: build it the first time (a few seconds for a big map),
        afterwards just swap the world, the nav grid, the AI, the GPU batches and the controller."""
        import importlib
        if episode_id not in self.EPISODE_MODULES:
            episode_id = "house_sitter"
        slot = self.slots.get(episode_id)
        if slot is None:
            lay_name, ctl_name = self.EPISODE_MODULES[episode_id]
            lay = importlib.import_module(f".episodes.{lay_name}", __package__)
            ctl = importlib.import_module(f".episodes.{ctl_name}", __package__)
            world = World(lay)
            nav = NavGrid(world)
            slot = SimpleNamespace(world=world, nav=nav, killer=ctl.make_killer(world, nav),
                                   rats=Rats(world, nav), batches=None, episode=None, module=ctl)
            self.renderer.build_batches(world.meshes)
            slot.batches = self.renderer.batches
            self.slots[episode_id] = slot
        self.world, self.nav, self.killer, self.rats = slot.world, slot.nav, slot.killer, slot.rats
        self.renderer.batches = slot.batches
        if slot.episode is None:
            slot.episode = slot.module.Controller(self)
        self.episode = slot.episode
        self.current_episode = episode_id
        if hasattr(self, "player"):
            self._reset_run()

    def start_episode(self, episode_id, night=1):
        self.menu.open("root")
        if episode_id == "campfire":                       # Episode 3 runs on its own outdoor engine
            self.start_campfire(night)
            return
        self.use_episode(episode_id)
        self.episode.begin(night)
        self.mouse_prev = None

    def start_campfire(self, night=1):
        """Episode 3: build its world the first time (about a second), then hand it the frame."""
        from .campfire.episode import Campfire
        self.audio.stop_loops()
        self.dialogue.reset()
        if self.campfire is None:
            self.campfire = Campfire(self)
        self.campfire.begin(night)
        self.state = "campfire"
        self.mouse_prev = None
        saves.save_progress("campfire", max(1, night))

    def open_arcade(self, on_exit=None):
        """Sit down at the LAST ROUND cabinet. While state is "arcade" nothing else in the game runs:
        no episode clock, no timers, no phone messages, no killer."""
        from .minigame.gallery import Gallery
        if self.arcade is None:
            self.arcade = Gallery(self, on_exit)
        else:
            self.arcade.on_exit = on_exit
        self.hiding = None
        self.hide_armed = False            # E was let go since you got in
        self.arcade.enter()

    def open_sky_canyon(self):
        """Sit down at the SKY CANYON cabinet: the plane game runs in its own window over this one (it reads
        the MPU6050 controller itself). The night stands still until you leave it with ESC."""
        from . import skycanyon
        try:
            x, y = glfw.get_window_pos(self.window)
            w, h = glfw.get_window_size(self.window)
            self.sky_cabinet = skycanyon.Cabinet((x, y, w, h))
        except (OSError, ValueError) as exc:
            print(f"[arcade] SKY CANYON did not start: {exc}")
            self.say("THE MACHINE IS OUT OF ORDER", 2.5)
            return
        self.state = "skycanyon"

    def _update_sky_cabinet(self):
        code = self.sky_cabinet.poll()
        if code is None:
            time.sleep(0.03)                               # (leave the machine to the plane game)
            return
        self.sky_cabinet = None
        self.state = "playing"
        self.mouse_prev = None
        if code:
            print(f"[arcade] SKY CANYON ended with error {code} (does 'py -m pip install -r requirements.txt' help?)")
            self.say("THE MACHINE IS OUT OF ORDER", 2.5)
        if self.fullscreen:                                # (a fullscreen window minimises itself when it loses focus)
            glfw.restore_window(self.window)
        glfw.focus_window(self.window)

    def to_menu(self):
        self.state = "menu"
        self.hiding = None
        self.reading = None
        self.audio.stop_loops()
        if getattr(self, "current_episode", "house_sitter") != "house_sitter":
            self.use_episode("house_sitter")
        if self.menu:
            self.menu.open("root")
        self.fade, self.fade_target = 1.0, 0.0

    # ------------------------------------------------------------------ setup
    def _create_window(self):
        if not glfw.init():
            raise RuntimeError("Could not initialise GLFW")
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)
        # anti-aliasing on the window only helps when the 3D scene is drawn straight into it (retro filter
        # off, HIGH quality). Otherwise the scene is drawn off-screen and window MSAA just costs ~3 ms a
        # frame at 1080p on an Intel UHD 630. (Changing these settings takes effect on the next start.)
        s = getattr(self, "settings", None) or {}
        direct = not s.get("retro", True) and s.get("quality", "medium") == "high"
        glfw.window_hint(glfw.SAMPLES, C.MSAA_SAMPLES if direct else 0)
        window = glfw.create_window(C.WIDTH, C.HEIGHT, C.TITLE, None, None)
        if not window:
            glfw.terminate()
            raise RuntimeError("Could not create the window (OpenGL 3.3 required)")
        glfw.make_context_current(window)
        glfw.swap_interval(1)
        try:                                   # adaptive vsync: a late frame is shown at once instead of
            if glfw.extension_supported("WGL_EXT_swap_control_tear") or \
                    glfw.extension_supported("GLX_EXT_swap_control_tear"):   # waiting a whole refresh
                glfw.swap_interval(-1)
        except Exception:
            pass
        glfw.set_input_mode(window, glfw.CURSOR, glfw.CURSOR_DISABLED)
        try:
            if glfw.raw_mouse_motion_supported():
                glfw.set_input_mode(window, glfw.RAW_MOUSE_MOTION, glfw.TRUE)
        except Exception:
            pass
        glfw.set_cursor_pos_callback(window, self._on_cursor)
        try:
            glfw.set_window_focus_callback(window, self._on_focus)
        except Exception:
            pass
        try:
            glfw.focus_window(window)
        except Exception:
            pass
        return window

    def _on_cursor(self, window, x, y):
        self.cursor = (x, y)

    def _on_focus(self, window, focused):
        """Alt-tab / clicking another window: pause the night (he must not catch you while you are away),
        and forget the mouse position so the view does not jump when you come back."""
        self.mouse_prev = None
        if getattr(self, "demo", None) is not None:        # (the film does not stop for a screen recorder)
            return
        if not focused and self.state == "playing" and not self.legacy:
            self.state = "paused"
            if self.episode is not None and getattr(self.episode, "phone_open", False):
                self.episode.phone_open = False
        elif not focused and self.state == "campfire" and self.campfire is not None:
            self.campfire.pause()
        elif not focused and self.state == "arcade" and self.arcade is not None \
                and self.arcade.state == "playing":
            self.arcade.state, self.arcade.sel = "paused", 0          # the cabinet's own pause menu

    def toggle_fullscreen(self):
        try:
            monitor = glfw.get_primary_monitor()
            if not self.fullscreen:
                mode = glfw.get_video_mode(monitor)
                glfw.set_window_monitor(self.window, monitor, 0, 0, mode.size.width, mode.size.height,
                                        mode.refresh_rate)
            else:
                glfw.set_window_monitor(self.window, None, 80, 80, C.WIDTH, C.HEIGHT, 0)
            self.fullscreen = not self.fullscreen
            self.mouse_prev = None
        except Exception as exc:                        # pragma: no cover - depends on machine
            print(f"[window] fullscreen not available: {exc}")

    def _reset_run(self):
        self.world.reset()
        self.player = Player(self.world.player_start)
        self.killer.reset()
        self.rats.reset()
        self.inventory = set()
        self.item_names = {}
        self.flashlight_on = True
        self.flash_dir = self.player.front.copy()
        self.play_time = 0.0
        self.fov = C.EPISODE_FOV if getattr(self, "episode", None) is not None else 75.0
        self.message, self.message_left = "", 0.0
        self.prompt = None
        self.focus = None
        self.current_room = self.world.room_at(self.world.player_start[0], self.world.player_start[1], 0)
        self.title_text, self.title_left = "", 0.0
        self.mouse_prev = None
        self.health = C.MAX_HEALTH
        self.invuln = 0.0
        self.damage_flash = 0.0
        self.hurt_by = ""
        self.hiding = None
        self.holding = False
        self.breath = 1.0
        self.breath_lock = 0.0
        self.fear = 0.0
        self.heart_timer = 0.0
        self.breath_timer = 2.0
        self.death_timer = 0.0
        # Phase 4
        self.has_gun = False
        self.gun_out = False
        self.ammo = 0
        self.medkits = 0
        self.shot_cd = 0.0
        self.muzzle = 0.0
        self.recoil = 0.0
        self.melee_t = 0.0
        self.ending = None
        self.drive_t = 0.0
        self.drive_dist = 0.0
        self.shots_fired = 0
        # Phase 5
        self.dialogue.reset()
        self.reading = None
        self.story_pending = []
        self.firsts = set()
        self.fade = 0.0
        self.fade_target = 0.0
        self.events.reset()

    def start_game(self, wake_scene=True):
        """Begin a run in the house (after the intro, or straight away with R / TAB)."""
        self._reset_run()
        self.state = "playing"
        self.say("THE FRONT DOOR IS LOCKED", 3.5)
        if self.story_enabled and wake_scene:
            self.fade, self.fade_target = 1.0, 0.0
            self.story_pending.append("wake")

    def start_intro(self):
        from .intro import Intro
        if self.intro is None:
            self.intro = Intro(self)
        self.intro.begin()
        self.dialogue.reset()
        self.state = "intro"
        self.mouse_prev = None

    def say(self, text, seconds=3.0):
        self.message, self.message_left = text, seconds

    def inventory_items(self):
        return [(k, self.item_names.get(k, k.upper())) for k in sorted(self.inventory)]

    # ------------------------------------------------------------------- loop
    def run(self):
        try:
            last = glfw.get_time()
            while not glfw.window_should_close(self.window):
                now = glfw.get_time()
                self.dt = min(now - last, 0.05)
                last, self.time = now, now
                glfw.poll_events()                 # poll FIRST so input is never a frame stale
                self.input.update()
                if self.legacy and self.input.down(glfw.KEY_ESCAPE):
                    glfw.set_window_should_close(self.window, True)
                self.update(self.dt)
                self.render()
                glfw.swap_buffers(self.window)
                self._update_title()
        finally:
            self.shutdown()

    def _update_title(self):
        self._fps_frames += 1
        self._fps_timer += self.dt
        if self._fps_timer >= 0.5:
            self.fps = self._fps_frames / self._fps_timer
            glfw.set_window_title(self.window, f"{C.TITLE}  |  {self.fps:.0f} FPS")
            self._fps_timer, self._fps_frames = 0.0, 0

    def shutdown(self):
        if self.sky_cabinet is not None:
            self.sky_cabinet.close()
        self.audio.shutdown()
        glfw.terminate()

    # ----------------------------------------------------------------- update
    def start_demo(self):
        """The cinematic tour (F10 in the menu, or --demo)."""
        if self.demo is None and not self.legacy:
            from .demo import Demo
            self.demo = Demo(self)

    def update(self, dt):
        if self.demo is None:
            self._update(dt)
            return
        if not self.demo.before(dt):
            self.demo.finish()
            return
        self._update(dt)
        self.demo.after(dt)

    def _update(self, dt):
        inp = self.input.just
        if inp["fullscreen"]:
            self.toggle_fullscreen()
            if not self.legacy and bool(self.settings.get("fullscreen")) != self.fullscreen:
                self.settings["fullscreen"] = self.fullscreen       # F11 and the settings page agree
                saves.save_settings(self.settings)
        if inp.get("fps"):
            self.show_fps = not self.show_fps
        if inp["sens_down"] or inp["sens_up"]:
            self.sensitivity = max(0.02, min(0.5, self.sensitivity * (1.15 if inp["sens_up"] else 1 / 1.15)))
            self.say(f"MOUSE SENSITIVITY {self.sensitivity / C.MOUSE_SENSITIVITY * 100:.0f}%", 1.5)
        extra_loops = {}
        if not self.legacy:
            extra_loops = self._update_episode_states(dt, inp)
            if extra_loops is None:
                return
        elif self.state == "menu":
            self.player.yaw = -90.0 + 40.0 * math.sin(self.time * 0.2)     # slow camera sweep
            self.player.refresh_direction()
            self.world.update(dt)
            if inp["skip"]:
                self.start_game()
            elif inp["start"]:
                if self.story_enabled:
                    self.start_intro()
                else:
                    self.start_game()
        elif self.state == "intro":
            self.dialogue.update(dt)
            if inp["skip"]:
                self.dialogue.reset()
                self.start_game()
            elif self.intro.update(dt, self.input):
                self.start_game()
            else:
                extra_loops = self.intro.loops()
        elif self.state == "playing":
            if inp["pause"]:
                self.state = "paused"
            else:
                self._update_playing(dt)
        elif self.state == "paused":
            if inp["pause"]:
                self.state = "playing"
                self.mouse_prev = None
        elif self.state == "ending":
            self._update_ending(dt)
            extra_loops = {"engine_loop": 0.9}
        elif self.state == "gameover":
            self.death_timer += dt
            self.world.update(dt)
            if (inp["restart"] or inp["confirm"]) and self.death_timer > 1.0:
                self.start_game(wake_scene=False)
        elif self.state == "victory":
            self.dialogue.update(dt)
            self.fade_target = 0.0
            if self.dialogue.active:
                if inp["advance"]:
                    self.dialogue.advance()
            elif inp["restart"] or inp["confirm"]:
                self.start_game(wake_scene=False)
        if inp["mute"]:
            self.say("SOUND OFF" if self.audio.toggle_mute() else "SOUND ON", 1.5)
        chase = self.killer.state in ("chase", "attack") and self.state == "playing"
        outdoors = self.state not in ("menu",) and self.current_room in (None, YARD_ID)
        if self.state == "intro":
            outdoors = self.intro.outdoors()
        self.audio.update(dt, self.state, outdoors, chase, extra_loops)
        # vertical field of view; the episode uses a natural one (75 = about 106 degrees across on a
        # wide screen, which made furniture look tiny and rooms huge)
        base_fov = C.EPISODE_FOV if self.episode is not None else 75.0
        target_fov = base_fov - 12.0 if self.hiding else base_fov + (6.0 if self.player.sprinting else 0.0)
        self.fov += (target_fov - self.fov) * min(1.0, 7.0 * dt)
        self.message_left = max(0.0, self.message_left - dt)
        self.title_left = max(0.0, self.title_left - dt)
        self.damage_flash = max(0.0, self.damage_flash - dt * 1.4)
        self.invuln = max(0.0, self.invuln - dt)
        rate = 0.9 if self.fade_target < self.fade else 0.7
        self.fade += max(-rate * dt, min(rate * dt, self.fade_target - self.fade))

    OUTSIDE_VIEW = float(os.environ.get("FORGOTTEN_OUTSIDE_VIEW", "6.0"))  # m: dark rooms seen through windows
    MENU_CAMERA = ((16.5, 1.6, 33.5), -118.0, 8.0)        # (eye, yaw, pitch): the house from the driveway

    def _update_episode_states(self, dt, inp):
        """State machine for the episode build. Returns the extra audio loops, or None to quit."""
        ep = self.episode
        extra = {}
        if self.loading is not None:                       # the LOADING frame has been shown: build now
            eid, night = self.loading
            self.loading = None
            self.start_episode(eid, night)
            return extra
        if self.state == "menu":
            (x, y, z), yaw, pitch = self.MENU_CAMERA
            p = self.player
            p.level, p.foot_y = 0, 0.0
            p.position[:] = (x + 0.6 * math.sin(self.time * 0.07), y, z)
            p.yaw = yaw + 5.0 * math.sin(self.time * 0.11)
            p.pitch = pitch + 1.5 * math.sin(self.time * 0.13)
            p.refresh_direction()
            self.current_room = YARD_ID
            ep.attic_glow = 1.0 if (self.time % 23.0) < 9.0 else 0.0
            if inp.get("demo") and self.demo is None and self.menu.card is None:
                self.start_demo()
                return extra
            action = self.menu.update(dt, inp)
            if action and action[0] == "quit":
                glfw.set_window_should_close(self.window, True)
                return None
            if action and action[0] == "play":
                if action[1] in self.slots:
                    self.start_episode(action[1], action[2])
                else:
                    self.loading = (action[1], action[2])  # draw one LOADING frame first
        elif self.state == "playing":
            if inp["pause"] or inp["back"]:
                if ep.phone_open:
                    ep.phone_open = False
                else:
                    self.state = "paused"
            else:
                self._update_playing(dt)
                extra = ep.loops()
        elif self.state == "arcade":                      # the cabinet: the house and the clock stand still
            extra = self.arcade.update(dt)
        elif self.state == "skycanyon":                   # the other cabinet: its own process
            self._update_sky_cabinet()
        elif self.state == "campfire":                    # Episode 3 runs everything itself
            extra = self.campfire.update(dt, inp)
            if extra == "menu":
                self.to_menu()
                extra = {}
        elif self.state == "paused":
            if inp["pause"] or inp["back"]:
                self.state = "playing"
                self.mouse_prev = None
            elif inp["quit_menu"]:
                self.to_menu()
        elif self.state == "ending":
            self._update_ending(dt)
            extra = {"engine_loop": 0.9}
        elif self.state == "gameover":
            self.death_timer += dt
            if inp["back"]:
                self.to_menu()
            elif (inp["restart"] or inp["confirm"]) and self.death_timer > 1.5:
                ep.retry()
                self.mouse_prev = None
        elif self.state == "victory":
            self.fade_target = 1.0
            if (inp["confirm"] or inp["back"]) and ep.ending_t > 3.0:
                self.to_menu()
        return extra

    def _apply_mouse(self, limit=None):
        if self.mouse_prev is None:
            self.mouse_prev = self.cursor
        dx = self.cursor[0] - self.mouse_prev[0]
        dy = self.mouse_prev[1] - self.cursor[1]
        self.mouse_prev = self.cursor
        p = self.player
        if dx or dy:
            p.yaw += dx * self.sensitivity
            p.pitch = max(-89.0, min(89.0, p.pitch + dy * self.sensitivity))
            p.refresh_direction()
        if self.hiding:                                    # you can only peek through the slats
            d = (p.yaw - self.hiding.yaw + 180.0) % 360.0 - 180.0
            p.yaw = self.hiding.yaw + max(-35.0, min(35.0, d))
            p.pitch = max(-15.0, min(15.0, p.pitch))
            p.refresh_direction()

    def _killer_view(self, hidden=True):
        p = self.player
        return player_view(float(p.position[0]), float(p.position[2]), p.level, p.position,
                           hidden=self.hiding if hidden else None, holding_breath=self.holding,
                           crouching=p.crouching, sprinting=p.sprinting,
                           flashlight_on=self.flashlight_on, room=self.current_room)

    def _make_noise(self, radius, x=None, z=None):
        p = self.player
        self.killer.hear(float(p.position[0]) if x is None else x,
                         float(p.position[2]) if z is None else z, p.level, radius)

    # ------------------------------------------------------------- the story
    def first(self, key):
        """Something happened for the first time this run: maybe play a dialogue scene."""
        if key in self.firsts or self.episode is not None:
            return
        self.firsts.add(key)
        scene = story.FIRSTS.get(key)
        if self.story_enabled and scene and scene not in self.dialogue.history and scene not in self.story_pending:
            self.story_pending.append(scene)

    def _story_safe(self):
        k = self.killer
        busy = k.state in ("chase", "attack") or (k.state == "check_hide") or self.hiding is not None
        return not busy and not self.dialogue.active and self.reading is None

    def _pump_story(self):
        if self.story_pending and self._story_safe():
            scene = self.story_pending.pop(0)
            self.dialogue.start(story.SCENES[scene], scene=scene)
            self.mouse_prev = None

    # ------------------------------------------------------------- playing
    def _update_playing(self, dt):
        inp, p, w, k = self.input, self.player, self.world, self.killer

        # A dialogue box or a note freezes the house until you are done with it
        if self.dialogue.active:
            self.dialogue.update(dt)
            if inp.just["advance"]:
                self.dialogue.advance()
            self.mouse_prev = None
            return
        if self.reading is not None:
            if inp.just["advance"] or inp.just["use"]:
                self.reading = None
                self.audio.play("paper", 0.5)
            self.mouse_prev = None
            return
        if self.episode is not None and self.episode.blocking(dt):
            self.mouse_prev = None
            return
        if self.episode is not None and getattr(self.episode, "drive", None) is not None:
            self._apply_mouse()                            # at the wheel: look around, the car does the rest
            self.focus = None
            self.episode.drive_frame(dt)
            return

        self.play_time += dt
        self._apply_mouse()
        self.shot_cd = max(0.0, self.shot_cd - dt)
        self.muzzle = max(0.0, self.muzzle - dt)
        self.recoil = max(0.0, self.recoil - dt * 4.0)
        if self.melee_t > 0.0:
            self.melee_t += dt
            if self.melee_t > 0.35:
                self.melee_t = 0.0

        if self.hiding:
            self._update_hidden(dt)
        elif getattr(self.episode, "seat", None) is not None:     # on the couch / at the table
            if self.episode.seat["t"] > 0.4 and inp.down(glfw.KEY_W, glfw.KEY_A, glfw.KEY_S, glfw.KEY_D):
                self.episode.stand_up()
        else:
            forward = int(inp.down(glfw.KEY_W, glfw.KEY_UP)) - int(inp.down(glfw.KEY_S, glfw.KEY_DOWN))
            strafe = int(inp.down(glfw.KEY_D, glfw.KEY_RIGHT)) - int(inp.down(glfw.KEY_A, glfw.KEY_LEFT))
            sprint = inp.down(glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT)
            crouch = inp.down(glfw.KEY_LEFT_CONTROL, glfw.KEY_C)
            if getattr(self.episode, "listening", False):       # ear to the wall: you creep
                crouch, sprint = True, False
            if p.update(dt, forward, strafe, sprint, w, crouch):
                kind = w.footstep_kind(float(p.position[0]), float(p.position[2]), p.level)
                self.audio.play_step(kind, 0.9 if p.sprinting else (0.2 if p.crouching else 0.5))
                self._make_noise(C.NOISE_SPRINT if p.sprinting else (C.NOISE_CROUCH if p.crouching else C.NOISE_WALK))
        w.update(dt)

        if inp.just["flash"]:
            self.flashlight_on = not self.flashlight_on
            self.audio.play("flashlight_click", 0.6)
        if inp.just["holster"] and self.has_gun and not self.hiding:
            self.gun_out = not self.gun_out
            self.audio.play("flashlight_click", 0.4)
        if inp.just["heal"]:
            self._use_medkit()
        if inp.just["fire"] and not self.hiding and self.episode is None:
            if self.gun_out:
                self._fire()
            else:
                self._melee()

        # What am I looking at?
        eye = p.eye_position(self.time)
        self.focus = None if self.hiding else w.pick(eye, p.front, p.level)
        if self.focus and self.focus[0] == "hide" and self.episode is not None:
            # a bed is both a hiding place and a thing to use ("go to sleep"): the use wins while it has one
            alt = w.pick(eye, p.front, p.level, skip_hide=True)
            if alt and alt[0] == "spot" and alt[2] <= self.focus[2] + 0.6 and \
                    (self.episode.prompt(alt) or "").startswith("E "):
                self.focus = alt
        self.prompt = self._prompt_for(self.focus)
        if getattr(self.episode, "seat", None) is not None:
            self.focus, self.prompt = None, "E  STAND UP"
        if inp.just["lock"] and self.episode is not None and not self.hiding and self.focus \
                and self.focus[0] == "door":
            self.episode.toggle_lock(self.focus[1])
            self.prompt = self._prompt_for(self.focus)
        quiet = self.hiding is not None and self.episode is not None and hasattr(self.episode, "quiet_exit")
        if quiet:                                          # tap E: out you go; hold E: slowly, without a sound
            ep = self.episode
            if not self.hide_armed:                        # (the E press that got you in must not let you out)
                self.hide_armed = not inp.down(glfw.KEY_E)
                ep.exit_hold = 0.0
            elif inp.down(glfw.KEY_E):
                ep.exit_hold += dt
                if ep.exit_hold >= C.SLOW_OPEN_TIME:
                    ep.exit_hold = 0.0
                    self._exit_hide(quiet=True)
            elif ep.exit_hold > 0.0:
                ep.exit_hold = 0.0
                self._exit_hide()
        elif inp.just["use"]:
            if self.hiding:
                self._exit_hide()
            elif getattr(self.episode, "seat", None) is not None:
                self.episode.stand_up()
            elif self.focus:
                self._interact(self.focus)
                if self.state != "playing":
                    return

        # Entering a room shows its name
        room = w.room_at(float(p.position[0]), float(p.position[2]), p.level)
        if room != self.current_room:
            self.current_room = room
            name = w.room_name(room) if room else ""
            if name:
                self.title_text, self.title_left = name, self.TITLE_TIME
            if room:
                self.first("room:" + room)

        if w.gate_reached(float(p.position[0]), float(p.position[2])) and p.level == 0:
            self._win("foot")
            return
        self._update_killer(dt)
        if self.episode is not None:
            if self.state == "playing":
                self.episode.update(dt)
            return
        self._update_rats(dt)
        if self.state == "playing":
            self.events.update(dt, self)
            self._pump_story()

    def _win(self, how):
        self.state = "victory"
        self.ending = how
        self.hiding = None
        self.audio.play("win")
        if self.story_enabled:
            self.dialogue.start(story.SCENES["ending_" + how], scene="ending_" + how)

    # ------------------------------------------------------------- the killer
    def _update_killer(self, dt):
        k, p = self.killer, self.player
        if not k.active and self.play_time >= C.KILLER_WAKE_DELAY and self.episode is None:
            k.wake()
            self.audio.play("jumpscare", 0.6)
            self.say("SOMETHING HEAVY IS MOVING IN THE HOUSE...", 3.5)
            self.first("killer")
        k.pressure = min(1.0, self.play_time / 600.0 + 0.12 * self.progress())
        px, pz = float(p.position[0]), float(p.position[2])
        for ev in k.update(dt, self._killer_view()):
            kind = ev[0]
            vol = max(0.0, 1.0 - k.distance_to(px, pz, p.level) / 20.0)
            if kind == "step" and vol > 0.04:
                self.audio.play("killer_step", vol * 0.9)
                if vol > 0.15 and self.episode is not None and hasattr(self.episode, "caption"):
                    self.episode.caption("killer_step")
            elif kind == "door":
                self.audio.play("door_open", max(0.15, vol))
            elif kind == "spotted":
                self.say("HE SEES YOU - RUN!", 2.0)
                self.audio.play("jumpscare", 0.7)
            elif kind == "growl":
                self.audio.play("killer_growl", max(0.3, vol))
            elif kind == "lost":
                self.say("YOU LOST HIM... FOR NOW", 2.5)
            elif kind == "recovered":
                self.say("HE IS GETTING UP", 2.0)
            elif kind == "hit":
                self._damage("killer")
            elif kind == "found":
                self.say("HE FOUND YOU!", 2.0)
                self._exit_hide(forced=True)
        # fear: drives the heartbeat, vignette, camera shake and flashlight flicker
        if k.active and self.state == "playing" and not k.knocked:
            d = k.distance_to(px, pz, p.level)
            base = max(0.0, min(1.0, 1.0 - d / 11.0))
            hunted = k.state in ("chase", "attack")
            self.fear = max(base, 0.8 if hunted else 0.0)
        else:
            self.fear = max(0.0, self.fear - dt * 0.5)
        if self.fear > 0.1:
            self.heart_timer -= dt
            if self.heart_timer <= 0.0:
                self.audio.play("heartbeat", 0.25 + 0.75 * self.fear)
                self.heart_timer = 1.15 - 0.6 * self.fear
        if k.active and k.state in ("patrol", "pause", "investigate", "search"):
            d = k.distance_to(px, pz, p.level)
            self.breath_timer -= dt
            if d < 7.0 and self.breath_timer <= 0.0:
                self.audio.play("killer_breath", 0.55 * (1.0 - d / 7.0))
                self.breath_timer = 3.5

    def progress(self):
        """How far you are toward either escape (keys + car parts) - the killer gets more aggressive."""
        keys = sum(1 for kid in ("pantry_key", "front_key", "gate_key", "garage_key") if kid in self.inventory
                   or self._used_key(kid))
        return keys + len(self.world.car.installed) + sum(1 for p in self.world.car.parts if p in self.inventory)

    def _used_key(self, key_id):
        return any(d.locked_by == key_id and not d.locked for d in self.world.doors)

    # ------------------------------------------------------------------ rats
    def _update_rats(self, dt):
        p = self.player
        allow = self.play_time >= C.RAT_FIRST_DELAY
        for ev in self.rats.update(dt, self._killer_view(), allow_spawn=allow):
            kind, rat = ev
            d = math.hypot(rat.x - float(p.position[0]), rat.z - float(p.position[2])) + 4 * abs(rat.level - p.level)
            if kind == "squeak":
                self.audio.play("rat_squeak", max(0.08, 0.7 - d / 14.0))
                self.first("rat")
            elif kind == "bite":
                self._damage("rat")

    def _damage(self, source="killer"):
        if self.invuln > 0.0 or self.state != "playing":
            return
        self.health -= 1
        self.invuln = C.INVULN_TIME
        self.damage_flash = 1.0
        self.hurt_by = source
        self.audio.play("hit")
        if source == "rat":
            self._make_noise(C.NOISE_GASP)                  # you cry out
        if self.health <= 0:
            self.state = "gameover"
            self.death_timer = 0.0
            self.hiding = None
            self.dialogue.reset()
            self.reading = None
            self.audio.play("lose")
        else:
            who = "A RAT BIT YOU" if source == "rat" else "YOU ARE HURT"
            hint = "  (H TO HEAL)" if self.medkits else ""
            self.say(f"{who} - {self.health} {'LIFE' if self.health == 1 else 'LIVES'} LEFT{hint}", 2.5)

    def _use_medkit(self):
        if not self.medkits:
            self.say("NO FIRST AID KIT", 1.5)
        elif self.health >= getattr(self.episode, "max_health", C.MAX_HEALTH):
            self.say("YOU ARE NOT HURT", 1.5)
        else:
            self.medkits -= 1
            self.health += 1
            self.audio.play("heal", 0.8)
            self.say("YOU PATCH YOURSELF UP", 2.0)

    # ------------------------------------------------------------- weapons
    def _fire(self):
        if self.shot_cd > 0.0:
            return
        if self.ammo <= 0:
            self.audio.play("gun_empty", 0.8)
            self.say("NO BULLETS LEFT", 1.5)
            self.shot_cd = 0.3
            return
        p, k = self.player, self.killer
        self.ammo -= 1
        self.shots_fired += 1
        self.shot_cd, self.muzzle, self.recoil = C.GUN_COOLDOWN, 0.07, 1.0
        self.audio.play("gunshot")
        eye = p.eye_position(self.time)
        direction = normalize(p.front.astype(np.float64))
        limit = min(C.GUN_RANGE, self.world.ray_blocked_at(eye, direction, p.level))
        hit_killer = None
        if k.active and k.level == p.level:
            mn, mx = k.hit_box()
            t = float(World._ray_aabb(np.asarray(eye, float), direction, mn, mx))
            if t < limit:
                hit_killer = t
        rat_hit = self.rats.ray_hit(eye, direction, p.level, limit)
        p.pitch = min(89.0, p.pitch + 2.5)                  # recoil kick
        p.refresh_direction()
        if hit_killer is not None and (rat_hit is None or hit_killer <= rat_hit[1]):
            k.shot(float(p.position[0]), float(p.position[2]), p.level)
            self.audio.play("killer_growl", 1.0)
            self.say("HE'S DOWN - RUN!", 2.5)
            self.first("shot")
        elif rat_hit is not None:
            self.rats.kill(rat_hit[0])
            self.audio.play("rat_die", 0.8)
        self._make_noise(C.NOISE_GUNSHOT)

    def _melee(self):
        if self.melee_t > 0.0:
            return
        p, k = self.player, self.killer
        self.melee_t = 0.001
        self.audio.play("swing", 0.6)
        px, pz = float(p.position[0]), float(p.position[2])
        targets = self.rats.in_front(px, pz, p.level, float(p.front[0]), float(p.front[2]), C.MELEE_RANGE)
        if targets:
            self.rats.damage(targets[0])
            self.audio.play("rat_die", 0.8)
        elif k.active and k.level == p.level and math.hypot(k.x - px, k.z - pz) < C.MELEE_RANGE + 0.3 \
                and not k.knocked:
            self.say("IT DOES NOTHING TO HIM", 1.5)
        self._make_noise(C.NOISE_MELEE)

    # ------------------------------------------------------------------ hiding
    def _enter_hide(self, spot):
        p = self.player
        seen = self.killer.can_see(self._killer_view(hidden=False))
        self.hiding = spot
        self.hide_armed = False
        spot.occupied = True
        p.level, p.foot_y = spot.level, C.LEVEL_Y[spot.level]
        p.position[0], p.position[2] = spot.inside
        p.eye_h = spot.eye_h
        p.position[1] = p.foot_y + p.eye_h
        p.yaw, p.pitch = spot.yaw, 0.0
        p.crouching = p.sprinting = p.moving = False
        p.refresh_direction()
        self.mouse_prev = None
        self.breath, self.holding, self.breath_lock = 1.0, False, 0.0
        self.killer.on_player_hide(spot, seen)
        self.audio.play("door_close", 0.25)
        self.say("HOLD SHIFT TO HOLD YOUR BREATH", 3.0)

    def _exit_hide(self, forced=False, quiet=False):
        spot, p = self.hiding, self.player
        if spot is None:
            return
        spot.occupied = False
        self.hiding, self.holding = None, False
        p.position[0], p.position[2] = spot.enter
        p.eye_h = C.PLAYER_HEIGHT
        p.position[1] = p.foot_y + p.eye_h
        p.yaw, p.pitch = spot.yaw, 0.0
        p.refresh_direction()
        self.mouse_prev = None
        self.killer.saw_enter = None
        self.audio.play("door_open", 0.08 if quiet else 0.3)
        if not quiet:
            self._make_noise(C.NOISE_DOOR * (0.6 if not forced else 0.0))

    def _update_hidden(self, dt):
        want = self.input.down(glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT)
        self.breath_lock = max(0.0, self.breath_lock - dt)
        gasp = False
        if want and self.breath_lock <= 0.0 and self.breath > 0.0:
            self.holding = True
            self.breath -= dt / getattr(self.episode, "breath_time", C.BREATH_TIME)
            if self.breath <= 0.0:                         # out of air: a loud gasp
                self.breath, self.holding, self.breath_lock = 0.0, False, 3.0
                self.audio.play("gasp", 0.8)
                self._make_noise(C.NOISE_GASP)
                gasp = True
        else:
            self.holding = False
            self.breath = min(1.0, self.breath + dt / C.BREATH_REGEN)
        if self.episode is not None and hasattr(self.episode, "hidden_frame"):
            p = self.player                                # how fast you turn your head in there
            look = (p.yaw, p.pitch)
            prev = getattr(self, "_hide_look", None) or look
            turn = math.hypot((look[0] - prev[0] + 180.0) % 360.0 - 180.0, look[1] - prev[1])
            self._hide_look = look
            self.episode.hidden_frame(dt, turn / max(dt, 1e-4), self.holding, gasp)
        else:
            self._hide_look = None

    # ------------------------------------------------------------- interaction
    def _part_name(self, part_id):
        return self.world.item(part_id).name

    def _prompt_for(self, hit):
        if self.hiding:
            return "E  LEAVE THE " + self.hiding.name
        if not hit:
            return None
        if self.episode is not None:
            text = self.episode.prompt(hit)
            if text is not None or hit[0] == "spot":
                return text
        kind, obj, _ = hit
        if kind == "item":
            if obj.kind == "note":
                return f"E  READ THE {obj.name}"
            return f"E  TAKE THE {obj.name}"
        if kind == "hide":
            return f"E  HIDE IN THE {obj.name}"
        if kind == "car":
            carried = [part for part in obj.missing if part in self.inventory]
            if carried:
                return f"E  PUT BACK THE {self._part_name(carried[0])}"
            if obj.missing:
                return f"YOUR CAR - {len(obj.missing)} PART{'S' if len(obj.missing) > 1 else ''} MISSING"
            if not self._garage_open():
                return "YOUR CAR - OPEN THE GARAGE DOOR FIRST"
            return "E  START THE CAR AND DRIVE"
        if obj.locked:
            return f"E  UNLOCK THE {obj.name}" if obj.locked_by in self.inventory else f"{obj.name} - LOCKED"
        return f"E  {'CLOSE' if obj.target > 0 else 'OPEN'} THE {obj.name}"

    def _garage_open(self):
        gd = next(d for d in self.world.doors if d.id == "garage_door")
        return not gd.locked and gd.angle > 1.0

    def _interact(self, hit):
        if self.episode is not None and self.episode.interact(hit):
            return
        kind, obj, _ = hit
        if kind == "item":
            self._take(obj)
            return
        if kind == "hide":
            self._enter_hide(obj)
            return
        if kind == "car":
            self._use_car(obj)
            return
        door = obj
        p = self.player
        if door.locked:
            if door.locked_by in self.inventory:
                door.locked = False
                self.audio.play("door_unlock")
                self.say(f"UNLOCKED THE {door.name}")
                self._make_noise(C.NOISE_UNLOCK, door.x, door.z)
            else:
                self.audio.play("door_locked")
                self.say(f"THE {door.name} IS LOCKED")
                self._make_noise(C.NOISE_UNLOCK * 0.6, door.x, door.z)
            return
        if door.target > 0:
            near_player = math.hypot(door.x - float(p.position[0]), door.z - float(p.position[2])) < 0.85
            k = self.killer
            near_killer = k.active and k.level == door.level and math.hypot(door.x - k.x, door.z - k.z) < 0.9
            if near_player or near_killer:
                self.say("SOMETHING IS IN THE DOORWAY", 1.5)
                return
            door.target = 0.0
            self.audio.play("door_close", 0.8)
        else:
            door.target = math.pi / 2
            self.audio.play("door_open", 0.6)
        self._make_noise(C.NOISE_DOOR, door.x, door.z)

    def _take(self, it):
        if self.episode is not None and self.episode.take(it):
            return
        if it.kind == "note":
            self.reading = it
            it.read = True
            self.audio.play("paper", 0.7)
            self.mouse_prev = None
            return
        it.taken = True
        self._make_noise(C.NOISE_PICKUP)
        if it.kind == "pistol":
            self.has_gun, self.gun_out = True, True
            self.ammo += it.ammo
            self.audio.play("item_pickup")
            self.say(f"YOU TOOK THE PISTOL - {it.ammo} BULLETS", 3.0)
            self.first("item:pistol")
        elif it.kind == "ammo":
            self.ammo += it.ammo
            self.audio.play("gun_reload" if self.audio.has("gun_reload") else "item_pickup", 0.8)
            self.say(f"+{it.ammo} BULLET{'S' if it.ammo > 1 else ''}" + ("" if self.has_gun else " (NO GUN YET)"), 2.0)
        elif it.kind == "medkit":
            self.medkits += 1
            self.audio.play("item_pickup", 0.7)
            self.say("FIRST AID KIT - PRESS H TO HEAL", 2.5)
            self.first("item:medkit")
        else:                                              # keys and car parts
            self.inventory.add(it.id)
            self.item_names[it.id] = it.name
            self.audio.play("item_pickup")
            self.say(f"YOU TOOK THE {it.name}")
            self.first("item:" + it.id)

    def _use_car(self, car):
        carried = [part for part in car.missing if part in self.inventory]
        if carried:
            part = carried[0]
            car.installed.add(part)
            self.inventory.discard(part)
            self.audio.play("car_part")
            self._make_noise(C.NOISE_CAR_PART, car.x, car.z)
            left = len(car.missing)
            self.say(f"YOU PUT BACK THE {self._part_name(part)} - " +
                     (f"{left} TO GO" if left else "THE CAR IS READY"), 2.5)
            return
        if car.missing:
            names = ", ".join(self._part_name(part) for part in car.missing)
            self.say(f"STILL MISSING: {names}", 3.0)
            return
        if not self._garage_open():
            self.say("THE BIG GARAGE DOOR IS SHUT", 2.0)
            return
        self._start_drive()

    # --------------------------------------------------------- the car ending
    def _start_drive(self):
        car = self.world.car
        car.running = True
        self.state = "ending"
        self.drive_t, self.drive_dist = 0.0, 0.0
        self.hiding = None
        self.gun_out = False
        self.audio.play("car_door")
        self.audio.play("engine_start")
        self._make_noise(C.NOISE_ENGINE, car.x, car.z)
        self._gate_crashed = False

    def _update_ending(self, dt):
        car, w = self.world.car, self.world
        self.drive_t += dt
        if self.drive_t > 1.6:                              # engine catches, then off you go
            speed = min(9.0, (self.drive_t - 1.6) * 3.2)
            self.drive_dist += speed * dt
        car.x, car.z, car.yaw = car.drive_pose(self.drive_dist)
        w.update(dt)
        if w.gate is None:                                 # the episode house: down the driveway, onto the road
            if self.drive_dist > car.path_length - 14.0:
                self.fade_target = 1.0
            if self.drive_dist >= car.path_length - 0.5 or self.drive_t > C.CAR_DRIVE_TIME + 12.0:
                self.episode.finish("drive")
            return
        if not self._gate_crashed and car.z > w.gate.z - 2.4:
            self._gate_crashed = True
            g = w.gate
            g.locked, g.target, g.fast = False, math.pi / 2, True
            g.angle = max(g.angle, 0.3)
            self.audio.play("crash")
        if car.z > w.gate.z + 3.0:
            self.fade_target = 1.0
        if self.drive_dist >= car.path_length - 0.5 or self.drive_t > C.CAR_DRIVE_TIME + 12.0:
            self.fade, self.fade_target = 1.0, 0.0
            self._win("car")

    # ----------------------------------------------------------------- render
    def _light_intensity(self, light, t):
        ph = light.phase
        if light.kind == "lamp":
            f = 0.93 + 0.05 * math.sin(t * 2.3 + ph)
        else:
            f = 0.80 + 0.17 * math.sin(t * (7 + ph % 5) + ph) + 0.05 * math.sin(t * 23 + ph * 2)
        return f * self.events.light_factor(light.room, t)

    def _build_draws(self, eye, t, room=None):
        """Pick visible rooms, the nearest 12 lights, per-room light masks, dynamic objects."""
        w, p = self.world, self.player
        if room is None:
            room = w.room_at(float(p.position[0]), float(p.position[2]), p.level)
        vis = w.visible_rooms(room)
        if self.episode is not None and room in (None, YARD_ID):
            # from outside you only see into rooms through their windows: skip the far ones
            keep = self.episode.keep_rooms() if hasattr(self.episode, "keep_rooms") else ()

            def near(rid):
                if rid not in w.rooms or rid in keep:
                    return True
                x0, z0, x1, z1 = w.rooms[rid].rect
                dx = max(x0 - eye[0], 0.0, eye[0] - x1)
                dz = max(z0 - eye[2], 0.0, eye[2] - z1)
                lim = self.OUTSIDE_VIEW + (6.0 if self.episode.lit(rid) else 0.0)
                return dx * dx + dz * dz < lim ** 2
            vis = [r for r in vis if near(r)] if isinstance(vis, list) else {r for r in vis if near(r)}
        cands = [l for l in w.lights if l.room in vis and l.on]
        cands.sort(key=lambda l: float(np.sum((l.pos - eye) ** 2)))
        n_free = C.NUM_LIGHTS
        extra = []
        ep = self.episode
        if ep is not None:
            draws_probe = {}                               # filled below; lights come first
            ep_lights = [l for l in ep.extra_draws(draws_probe, t) if l.room in vis]
            extra += ep_lights[:2]
            n_free -= len(extra)
        if self.muzzle > 0.0:                              # the muzzle flash lights up the room
            pos = viewmodel.muzzle_position(eye, self.player.front)
            extra.append(SimpleNamespace(pos=pos, color=np.array((6.0, 4.2, 2.0), np.float32),
                                         room=room, kind="flash", phase=0.0))
            n_free -= 1
        chosen = extra + cands[:n_free]
        light_pos = np.full((C.NUM_LIGHTS, 3), 1000.0, dtype=np.float32)
        light_col = np.zeros((C.NUM_LIGHTS, 3), dtype=np.float32)
        for i, l in enumerate(chosen):
            light_pos[i] = l.pos
            if l.kind == "flash":
                f = 1.0
            elif getattr(l, "electric", False):            # mains power: steady
                f = 1.0
            else:
                f = self._light_intensity(l, t)
            light_col[i] = l.color * f

        hide_id = self.hiding.id if self.hiding else None
        draws = {}
        for rid in vis:
            aff = w.affecting(rid)
            mask = 0
            for i, l in enumerate(chosen):
                if l.room in aff:
                    mask |= 1 << i
            level = w.rooms[rid].level if rid in w.rooms else 0
            dyn = [o for o in w.static_objects.get(rid, ()) if hide_id is None or o.get("hide_id") != hide_id]
            room_lit = ep.lit(rid) if ep is not None else True
            for g in w.glow.get(rid, ()):
                if g["kind"] == "bulb" and not room_lit:
                    continue
                f = 0.8 + 0.2 * math.sin(t * 9.0 + g["phase"]) if g["kind"] == "flame" else 1.0
                size = g["size"] * np.array([f, 0.85 + 0.3 * f, f], np.float32) if g["kind"] == "flame" else g["size"]
                dyn.append(_glow_ball(g["pos"], size, g["tint"]))
            for it in w.items:
                if it.room == rid and not it.taken and not it.hidden:
                    dyn += it.objects
            draws[rid] = SimpleNamespace(bucket=rid, y_origin=C.LEVEL_Y[level], mask=mask,
                                         ambient=3.0 if rid == YARD_ID else 1.0, dynamic=dyn,
                                         decals=list(w.static_decals.get(rid, ())))
            if ep is not None:                             # moonlight: full outside, a little through windows
                draws[rid].ambient = 1.0 if rid == YARD_ID else 0.6
                draws[rid].moon = 1.0 if rid == YARD_ID else (0.22 if YARD_ID in w._window_links.get(rid, ()) else 0.05)
        if ep is not None and YARD_ID in draws and "station" in w.meshes:
            # the gas station far down the road has its own batch: only drawn when you are near it
            from . import gas_station
            sx, sz = gas_station.centre(w.style, float(w.style.get("road_z", 46.0)))
            if (sx - eye[0]) ** 2 + (sz - eye[2]) ** 2 < gas_station.VIEW ** 2:
                yd = draws[YARD_ID]
                draws["station"] = SimpleNamespace(bucket="station", y_origin=0.0, mask=yd.mask,
                                                   ambient=yd.ambient, moon=getattr(yd, "moon", 1.0),
                                                   dynamic=[], decals=list(w.static_decals.get("station", ())))
        for d in w.doors:                                  # door leaves belong to whichever side you can see
            if d.kind == "gate":
                if YARD_ID in draws:
                    draws[YARD_ID].dynamic += d.leaf_objects()
                continue
            if d.kind != "door":
                continue
            owner = room if room in (d.a, d.b) else (d.a if d.a in draws else (d.b if d.b in draws else None))
            if owner in draws:
                draws[owner].dynamic += d.leaf_parts()
        car = w.car
        car_room = w.room_at(car.x, car.z, 0)
        if car_room in draws:
            draws[car_room].dynamic += car.render_objects()
        elif car.running and YARD_ID in draws:
            draws[YARD_ID].dynamic += car.render_objects()
        k = self.killer
        if k.active and k.room in draws and self.state in ("playing", "paused", "gameover"):
            draws[k.room].dynamic += k.render_parts()
        if ep is not None:
            ep.extra_draws(draws, t)
            if YARD_ID in draws:                           # windows of rooms we skipped: a glow or darkness
                for win in w.windows:
                    if win.backdrop is None or win.room in draws:
                        continue
                    c, size = win.backdrop
                    lit = ep.lit(win.room)
                    tint = (0.62, 0.45, 0.24) if lit else (0.008, 0.009, 0.012)
                    draws[YARD_ID].dynamic.append({
                        "model": (translate(*c) @ scale_matrix(*size)).astype(np.float32), "scale": size,
                        "material": "wood", "tint": tint, "emissive": True, "dynamic": True})
        for rat in self.rats.rats:
            rroom = w.room_at(rat.x, rat.z, rat.level)
            if rroom in draws:
                draws[rroom].dynamic += self.rats.render_parts(rat)

        def order(rid):                                    # front to back: the GPU can skip hidden pixels
            if rid == room:
                return -1.0
            if rid not in w.rooms:
                return 1e9                                 # the yard (huge) goes last
            cx, cz = w.rooms[rid].center
            return (cx - eye[0]) ** 2 + (cz - eye[2]) ** 2 + 9.0 * (C.LEVEL_Y[w.rooms[rid].level] - eye[1]) ** 2
        return [draws[r] for r in sorted(draws, key=order)], light_pos, light_col, room

    def render(self):
        self._render()
        if self.demo is not None:
            self.demo.overlay()                            # its fades, title cards and captions

    def _render(self):
        fb_w, fb_h = glfw.get_framebuffer_size(self.window)
        if fb_w == 0 or fb_h == 0:
            return
        t = self.time
        if self.state == "arcade" and self.arcade is not None:
            self._render_arcade(fb_w, fb_h, t)
            return
        if self.state == "skycanyon":                         # (its window covers ours)
            self.renderer.clear_black()
            return
        if self.state == "campfire" and self.campfire is not None:
            self.campfire.render(fb_w, fb_h)
            return
        if self.state == "intro":
            scene = self.intro.scene(fb_w, fb_h, t)
        else:
            scene = self._house_scene(fb_w, fb_h, t)
            self._render_feed(t)
        self.renderer.draw_scene(scene)

        ui_scale = fb_h / C.UI_HEIGHT
        ui_w = fb_w / ui_scale
        self.ui.begin(ui_w, C.UI_HEIGHT)
        self.ui_top.begin(ui_w, C.UI_HEIGHT)
        ep = self.episode
        if ep is not None and hasattr(ep, "feed_images"):
            ep.feed_images, ep.ui_top = None, self.ui_top
        draw_game_ui(self.ui, self)
        if self.show_fps:
            self.ui.text(f"{self.fps:.0f} FPS", ui_w - 16, C.UI_HEIGHT - 30, 2, (0.6, 1.0, 0.6, 0.9), "right")
        if self.loading is not None:
            self.ui.rect(0, 0, ui_w, C.UI_HEIGHT, (0, 0, 0, 1.0))
            self.ui.text("LOADING", ui_w / 2, C.UI_HEIGHT / 2 - 20, 4, (0.7, 0.68, 0.64, 1.0), "center")
        pulse = 0.5 + 0.5 * math.sin(t * (6.0 + 6.0 * self.fear))
        vignette = 0.78 + 0.32 * self.fear * (0.6 + 0.4 * pulse) + (0.15 if self.hiding else 0.0)
        if self.state == "intro":
            vignette = self.intro.vignette(t)
        damage = self.damage_flash
        if self.state == "playing" and self.health == 1:
            damage = max(damage, 0.22 + 0.10 * math.sin(t * 4.0))
        if self.state == "gameover":
            damage = max(damage, 0.5)
        post = None
        if self.episode is not None:
            k = self.killer
            near = 0.0
            if k.active and self.state == "playing":
                near = max(0.0, 1.0 - k.distance_to(float(self.player.position[0]), float(self.player.position[2]),
                                                    self.player.level) / 6.0)
            glitch = near * near * 0.8 + (0.6 if self.state == "gameover" and self.death_timer < 1.0 else 0.0)
            post = SimpleNamespace(glitch=glitch, fade=0.0, saturation=0.82)
            if hasattr(self.episode, "grade"):
                post.tint, post.contrast, post.bloom = self.episode.grade()
            vignette = 0.85 + 0.35 * self.fear + (0.2 if self.hiding else 0.0)
            damage = 0.35 if self.state == "gameover" else 0.0
        images = getattr(self.episode, "feed_images", None) if self.episode is not None else None
        top = self.ui_top.array() if images else None
        self.renderer.draw_overlay(ui_w, C.UI_HEIGHT, fb_w, fb_h, self.ui.array(), vignette, damage, 0.14, t,
                                   post, images=images, ui_top=top)

    def _render_feed(self, t):
        """Episode 1's cheap home cameras: a small picture from a camera, refreshed a few times a
        second and only while the phone's CAMERAS tab is open."""
        ep = self.episode
        if ep is None or not hasattr(ep, "feed_request") or self.state not in ("playing", "paused"):
            return
        req = ep.feed_request(self.dt)
        if req is None:
            return
        eye, front, level, room = req
        w, h = C.FEED_SIZE
        ep._feed_pass = True
        if hasattr(ep, "feed_scene_begin"):
            ep.feed_scene_begin()
        try:
            draws, light_pos, light_col, _ = self._build_draws(eye, t, room)
        finally:
            ep._feed_pass = False
            if hasattr(ep, "feed_scene_end"):
                ep.feed_scene_end()
        # night vision: the camera's own infrared lamp, a wide soft cone that lights what is near it
        infrared = bool(getattr(ep, "feed_infrared", lambda: False)())
        scene = SimpleNamespace(width=w, height=h, eye=eye, target=eye + front, fov=72.0, draws=draws,
                                light_pos=light_pos, light_col=light_col, fog=0.03, fog_color=(0.02, 0.02, 0.025),
                                moon_color=(0.42, 0.5, 0.72), flash_pos=eye, flash_dir=front,
                                inner=0.82 if infrared else 1.0, outer=0.55 if infrared else 0.99,
                                flash_intensity=C.FEED_IR if infrared else 0.0, viewmodel=None, view_room=None)
        ep.feed_tex = self.renderer.draw_feed(scene, w, h)

    def _render_arcade(self, fb_w, fb_h, t):
        """The cabinet fills the screen: its own scene, drawn small and blown up through the CRT shader."""
        from .minigame import gallery_ui
        r, gal = self.renderer, self.arcade
        saved = (r.post_enabled, r.render_height, r.batches)
        r.post_enabled = True
        r.render_height = C.GALLERY["render_height"]
        r.batches = gal.batches
        try:
            r.draw_scene(gal.scene(fb_w, fb_h))
            ui_scale = fb_h / C.UI_HEIGHT
            ui_w = fb_w / ui_scale
            self.ui.begin(ui_w, C.UI_HEIGHT)
            gallery_ui.draw(self.ui, gal)
            if self.message_left > 0:
                self.ui.text(self.message, ui_w / 2, C.UI_HEIGHT - 150, 2, (1, 1, 1, min(1.0, self.message_left)),
                             "center")
            crt = 1.0 if self.settings.get("arcade_crt", True) else 0.0
            post = SimpleNamespace(glitch=0.0, fade=0.0, saturation=1.08, crt=crt, levels=0.0 if crt else 48.0)
            r.draw_overlay(ui_w, C.UI_HEIGHT, fb_w, fb_h, self.ui.array(), 0.7, 0.0, 0.05, t, post)
        finally:
            r.post_enabled, r.render_height, r.batches = saved

    def _house_scene(self, fb_w, fb_h, t):
        p = self.player
        shake = (self.fear ** 2) * 0.02 * (1.0 if self.settings.get("shake", True) else 0.0)
        eye = p.eye_position(t) + np.array([math.sin(t * 47) * shake, math.sin(t * 39) * shake,
                                            math.sin(t * 53) * shake], dtype=np.float32)
        front = p.front.copy()
        room = None
        inner, outer = math.cos(math.radians(11.0)), math.cos(math.radians(22.0))
        if self.state == "gameover":                       # you collapse and look up at him
            drop = min(1.0, self.death_timer / 0.7)
            eye[1] -= drop * 1.1
            front = normalize(front + np.array([0.0, drop * 0.6, 0.0], dtype=np.float32))
        car = self.world.car
        if self.state == "ending" or (self.state == "victory" and self.ending == "car"):
            eye = car.seat()
            front = normalize(car.forward() + np.array([0.0, -0.06, 0.0], np.float32))
            room = self.world.room_at(car.x, car.z, 0)
        # flashlight: held at your side and lagging slightly behind your look direction
        self.flash_dir = normalize(self.flash_dir + (front - self.flash_dir) * min(1.0, 11.0 * self.dt))
        flash_pos = eye + p._right * 0.16 + np.array([0.0, -0.12, 0.0], dtype=np.float32)
        intensity = flashlight_flicker(t, self.fear) if self.flashlight_on else 0.0
        if car.running:                                    # headlights instead of the flashlight
            fwd = car.forward()
            flash_pos = np.array([car.x, 1.1, car.z], np.float32) + fwd * 2.3
            self.flash_dir = normalize(fwd + np.array([0.0, -0.09, 0.0], np.float32))
            inner, outer, intensity = math.cos(math.radians(18.0)), math.cos(math.radians(36.0)), 5.0

        if self.episode is not None and not car.running:   # a phone light: wider, softer, steady
            inner, outer = math.cos(math.radians(16.0)), math.cos(math.radians(34.0))
            intensity = 1.3 if self.flashlight_on and self.state in ("playing", "paused", "gameover") else 0.0
            flash_pos = eye + p._right * 0.12 + np.array([0.0, -0.2, 0.0], dtype=np.float32)
        draws, light_pos, light_col, room = self._build_draws(eye, t, room)
        outdoors = room in (None, YARD_ID)
        scene = SimpleNamespace(
            width=fb_w, height=fb_h, eye=eye, target=eye + front, fov=self.fov, draws=draws,
            light_pos=light_pos, light_col=light_col, fog=0.075 if outdoors else 0.05,
            flash_pos=flash_pos, flash_dir=self.flash_dir, inner=inner,
            outer=outer, flash_intensity=intensity, viewmodel=None, view_room=None)
        if self.episode is not None:
            scene.fog = 0.026 if outdoors else 0.03
            scene.fog_color = (0.055, 0.068, 0.1)
            scene.moon_color = (0.42, 0.5, 0.72)
            ep = self.episode
            if hasattr(ep, "dress_scene") and ep.dress_scene(scene, eye, front, t, draws, room):
                return scene                               # the episode set its own light and hands
            if self.state == "playing" and self.flashlight_on and not self.hiding and self.reading is None \
                    and not ep.phone_open and getattr(ep, "drive", None) is None and not car.running:
                view_room = next((d for d in draws if d.bucket == room), draws[0] if draws else None)
                if view_room is not None:                      # your phone in your hand, torch on
                    scene.view_room = SimpleNamespace(y_origin=view_room.y_origin, mask=view_room.mask,
                                                      ambient=2.2)
                    buzz = 1.0 if ep.popup and ep.popup[2] > 6.2 else 0.0
                    scene.viewmodel = viewmodel.phone(eye, front, t, True, p.bob_amp, p.bob_phase, buzz)
            return scene
        if self.state == "playing" and not self.hiding and self.reading is None:
            view_room = next((d for d in draws if d.bucket == room), draws[0] if draws else None)
            if view_room is not None:
                scene.view_room = SimpleNamespace(y_origin=view_room.y_origin, mask=view_room.mask, ambient=3.0)
                swing = self.melee_t / 0.35 if self.melee_t > 0 else 0.0
                scene.viewmodel = viewmodel.build(eye, front, t, self.gun_out, self.flashlight_on, swing,
                                                  self.recoil, self.muzzle > 0.0, p.bob_amp, p.bob_phase)
        return scene
