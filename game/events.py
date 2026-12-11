"""Ambient 'haunting' events: distant footsteps, thumps, creaks, flickering lights, slamming doors.

They run every 20-45 seconds so the empty house never feels quite empty.
"""
import math
import random


class AmbientEvents:
    def __init__(self):
        self.timer = random.uniform(18.0, 30.0)
        self.flicker_room = None
        self.flicker_until = 0.0

    def reset(self):
        self.__init__()

    def light_factor(self, room_id, t):
        """Multiplier for lights in `room_id` while a flicker event is running."""
        if room_id == self.flicker_room and t < self.flicker_until:
            s = math.sin(t * 37.0) * math.sin(t * 11.0) + math.sin(t * 71.0) * 0.5
            return 0.05 if s > 0.2 else 1.0
        return 1.0

    def update(self, dt, game):
        self.timer -= dt
        if self.timer > 0.0:
            return
        self.timer = random.uniform(20.0, 45.0)
        event = random.choice(["thump", "steps", "creak", "flicker", "flicker", "slam"])
        audio = game.audio
        if event == "thump":
            audio.play("thump", 0.55)
        elif event == "steps":
            audio.play("far_steps", 0.5)
        elif event == "creak":
            audio.play("door_open", 0.35)
        elif event == "flicker":
            self.flicker_room = game.current_room
            self.flicker_until = game.time + 2.2
        elif event == "slam":
            self._slam_a_door(game)

    @staticmethod
    def _slam_a_door(game):
        p, w = game.player, game.world
        candidates = []
        for d in w.doors:
            if d.kind != "door" or d.target <= 0.0 or d.angle < 0.8:
                continue
            dist = math.hypot(d.x - float(p.position[0]), d.z - float(p.position[2]))
            if dist > 5.0 and game.current_room not in (d.a, d.b):
                candidates.append((d, dist))
        if candidates:
            door, dist = random.choice(candidates)
            door.target, door.fast = 0.0, True
            game.audio.play("door_slam", max(0.25, 1.0 - dist / 25.0))
