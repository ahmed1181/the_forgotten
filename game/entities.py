"""The player. Pure NumPy logic - no OpenGL, so it is unit-testable.

(The killer arrives in Phase 3; the Day 4 monster was removed with the old maze.)
"""
import math

import numpy as np

from . import config as C
from .mathutil import normalize

UP = np.array([0.0, 1.0, 0.0], dtype=np.float32)


class Player:
    def __init__(self, start=(10.0, 13.2)):
        self.level = 0
        self.foot_y = 0.0
        self.position = np.array([start[0], C.PLAYER_HEIGHT, start[1]], dtype=np.float32)
        self.yaw = -90.0
        self.pitch = 0.0
        self.front = np.array([0.0, 0.0, -1.0], dtype=np.float32)

        self.stamina = 1.0                 # 0..1
        self.exhausted = False             # must recover before sprinting again
        self.sprinting = False
        self.crouching = False
        self.eye_h = C.PLAYER_HEIGHT
        self.moving = False
        self._regen_delay = 0.0

        self.bob_phase = 0.0
        self.bob_amp = 0.0
        self._last_half = 0
        self._right = np.array([1.0, 0.0, 0.0], dtype=np.float32)

    # ------------------------------------------------------------------ look
    def refresh_direction(self):
        yaw, pitch = math.radians(self.yaw), math.radians(self.pitch)
        self.front = normalize(np.array([
            math.cos(yaw) * math.cos(pitch),
            math.sin(pitch),
            math.sin(yaw) * math.cos(pitch),
        ], dtype=np.float32))

    def look(self, dx, dy):
        self.yaw += dx * C.MOUSE_SENSITIVITY
        self.pitch = max(-89.0, min(89.0, self.pitch + dy * C.MOUSE_SENSITIVITY))
        self.refresh_direction()

    # ------------------------------------------------------------------ move
    def update(self, dt, forward, strafe, want_sprint, world, crouch=False):
        """Advance the player. Returns True when a footstep should be heard."""
        flat = normalize(np.array([self.front[0], 0.0, self.front[2]], dtype=np.float32))
        right = normalize(np.cross(flat, UP))
        self._right = right

        move = flat * forward + right * strafe
        self.moving = bool(forward or strafe)
        length = float(np.linalg.norm(move))
        if length > 0:
            move = move / length

        self.crouching = bool(crouch)
        self._update_stamina(dt, want_sprint and not self.crouching)
        speed = C.CROUCH_SPEED if self.crouching else (C.SPRINT_SPEED if self.sprinting else C.WALK_SPEED)
        step = move * speed * dt

        # Resolve X and Z separately so the player slides along walls.
        z = float(self.position[2])
        cand_x = float(self.position[0] + step[0])
        if not world.blocked(cand_x, z, C.PLAYER_RADIUS, self.level):
            self.position[0] = cand_x
        cand_z = float(self.position[2] + step[2])
        if not world.blocked(float(self.position[0]), cand_z, C.PLAYER_RADIUS, self.level):
            self.position[2] = cand_z

        # Stairs change both height and level.
        target_y, self.level = world.surface(float(self.position[0]), float(self.position[2]), self.level)
        if abs(target_y - self.foot_y) > 1.5:
            self.foot_y = target_y
        else:
            self.foot_y += (target_y - self.foot_y) * min(1.0, 16.0 * dt)
        target_h = C.CROUCH_HEIGHT if self.crouching else C.PLAYER_HEIGHT
        self.eye_h += (target_h - self.eye_h) * min(1.0, 12.0 * dt)
        self.position[1] = self.foot_y + self.eye_h

        # Head bob and footsteps
        target_amp = (0.06 if self.sprinting else (0.015 if self.crouching else 0.035)) if self.moving else 0.0
        self.bob_amp += (target_amp - self.bob_amp) * min(1.0, 10.0 * dt)
        if self.moving:
            self.bob_phase += dt * speed * 1.55
        half = int(self.bob_phase // math.pi)
        stepped = self.moving and half != self._last_half
        self._last_half = half
        return stepped

    def _update_stamina(self, dt, want_sprint):
        if want_sprint and self.moving and not self.exhausted and self.stamina > 0.0:
            self.sprinting = True
            self.stamina -= C.STAMINA_DRAIN * dt
            self._regen_delay = C.STAMINA_REGEN_DELAY
            if self.stamina <= 0.0:
                self.stamina = 0.0
                self.exhausted = True
                self.sprinting = False
            return
        self.sprinting = False
        if self._regen_delay > 0.0:
            self._regen_delay -= dt
        else:
            rate = C.STAMINA_REGEN_MOVING if self.moving else C.STAMINA_REGEN_IDLE
            self.stamina = min(1.0, self.stamina + rate * dt)
        if self.exhausted and self.stamina >= C.STAMINA_RECOVER_THRESHOLD:
            self.exhausted = False

    bob_scale = 1.0          # the CAMERA SHAKE setting: OFF calms the head bob too (set by Game)

    def eye_position(self, t):
        """Camera position with head-bob, sway and a faint breathing motion."""
        amp = self.bob_amp * self.bob_scale
        y = (self.foot_y + self.eye_h + math.sin(self.bob_phase) * amp
             + math.sin(t * 1.3) * 0.006 * self.bob_scale)
        sway = math.cos(self.bob_phase * 0.5) * amp * 0.5
        return np.array([self.position[0] + self._right[0] * sway, y,
                         self.position[2] + self._right[2] * sway], dtype=np.float32)
