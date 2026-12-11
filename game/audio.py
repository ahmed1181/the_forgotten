"""Procedural sound effects and ambience.

All sounds are synthesised with NumPy, so no audio files are needed. Playback
uses pygame's mixer when it is installed (`py -m pip install pygame`); without
it the game runs silently (with simple beeps on Windows).
"""
import math
import os
import random
import re
import sys

import numpy as np

from . import config as C

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
try:                                     # optional dependency
    import pygame
    import pygame.mixer
except Exception:                        # pragma: no cover - depends on machine
    pygame = None


class SoundBank:
    """Synthesises every sound as a mono float array in [-1, 1]."""

    def __init__(self, sr):
        self.sr = sr
        self.rng = np.random.default_rng(7)

    # -- helpers -----------------------------------------------------------
    def t(self, dur):
        return np.arange(int(self.sr * dur), dtype=np.float32) / self.sr

    def noise(self, n):
        return self.rng.standard_normal(n).astype(np.float32)

    @staticmethod
    def lowpass(x, k):
        return np.convolve(x, np.ones(k, np.float32) / k, mode="same")

    def sine(self, t, freq):
        return np.sin(2 * np.pi * freq * t)

    # -- sounds ------------------------------------------------------------
    def step(self, pitch, kind="wood"):
        dur = 0.38 if kind == "stairs" else 0.22
        t = self.t(dur)
        n = len(t)
        if kind == "tile":
            tick = self.sine(t, 950 * pitch) * np.exp(-t * 70) * 0.5
            return tick + self.lowpass(self.noise(n), 3) * np.exp(-t * 60) * 0.7 + self.sine(t, 110) * np.exp(-t * 35) * 0.4
        if kind == "dirt":
            return self.lowpass(self.noise(n), 9) * np.exp(-t * 30) * 1.6 + self.sine(t, 50 * pitch) * np.exp(-t * 25) * 0.3
        if kind == "stone":
            return (self.lowpass(self.noise(n), 5) * np.exp(-t * 35) * 1.3
                    + self.sine(t, 60 * pitch) * np.exp(-t * 28) * 0.5)
        thud = self.sine(t, 70 * pitch) * np.exp(-t * 30)
        scuff = self.lowpass(self.noise(n), 12) * np.exp(-t * 45) * 2.5
        out = thud * 0.8 + scuff * 0.5
        if kind == "stairs":                                   # old wood groaning under your weight
            f = 190 - 60 * t / dur + 12 * np.sin(2 * np.pi * 9 * t)
            out = out + np.sin(np.cumsum(2 * np.pi * f / self.sr)) * np.exp(-t * 7) * 0.35
        return out

    def creak(self):
        t = self.t(1.0)
        f = 150 + 90 * np.sin(2 * np.pi * 1.8 * t) + 40 * t
        ph = np.cumsum(2 * np.pi * f / self.sr)
        tone = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
        grit = self.lowpass(self.noise(len(t)), 4) * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * t))
        return (tone * 0.5 + grit * 0.5) * np.clip(np.sin(np.pi * t / t[-1]), 0.0, 1.0) ** 0.7

    def door_close(self):
        t = self.t(0.35)
        return np.tanh(self.sine(t, 85) * np.exp(-t * 14) * 1.6 + self.lowpass(self.noise(len(t)), 8) * np.exp(-t * 22))

    def slam(self):
        t = self.t(0.8)
        return np.tanh(self.sine(t, 55) * np.exp(-t * 6) * 2.4 + self.noise(len(t)) * np.exp(-t * 16) * 1.1)

    def unlock(self):
        t = self.t(0.32)
        out = np.zeros_like(t)
        for t0 in (0.0, 0.14):
            tt = np.maximum(t - t0, 0)
            out += np.where(t >= t0, (self.sine(t, 2300) * 0.6 + self.noise(len(t)) * 0.3) * np.exp(-tt * 55), 0)
        return out

    def thump(self):
        t = self.t(0.6)
        return self.sine(t, 46) * np.exp(-t * 8) * 1.5 + self.lowpass(self.noise(len(t)), 30) * np.exp(-t * 9)

    def far_steps(self):
        t = self.t(2.6)
        out = np.zeros_like(t)
        for k in range(5):
            s0 = int(self.sr * (0.1 + 0.5 * k))
            st = self.lowpass(self.step(0.75), 10)
            out[s0:s0 + len(st)] += st[:len(out) - s0] * (1.0 - 0.1 * k)
        return out

    def click(self):
        t = self.t(0.05)
        return (self.noise(len(t)) * 0.6 + self.sine(t, 1800) * 0.4) * np.exp(-t * 110)

    def heartbeat(self):
        t = self.t(0.9)
        out = np.zeros_like(t)
        for t0, amp in ((0.0, 1.0), (0.30, 0.7)):
            tt = t - t0
            out += np.where(tt >= 0, self.sine(np.maximum(tt, 0), 55) * np.exp(-np.maximum(tt, 0) * 14), 0) * amp
        return out

    def growl(self):
        t = self.t(1.8)
        f = 62 + 8 * np.sin(2 * np.pi * 5 * t)
        phase = np.cumsum(2 * np.pi * f / self.sr)
        saw = 2 * ((phase / (2 * np.pi)) % 1.0) - 1
        nz = self.lowpass(self.noise(len(t)), 6)
        env = (1 - np.exp(-t * 20)) * np.exp(-t * 1.6)
        return np.tanh((saw * 0.6 + nz * 0.9) * env * 2.2)

    def sting(self):
        t = self.t(0.9)
        f = 2200 * np.exp(-t * 5) + 300
        tone = np.sin(np.cumsum(2 * np.pi * f / self.sr)) * np.exp(-t * 4)
        return np.clip(tone * 0.6 + self.noise(len(t)) * np.exp(-t * 9) * 0.8, -1, 1)

    def key(self):
        t = self.t(0.8)
        return (self.sine(t, 880) * np.exp(-t * 5) + 0.6 * self.sine(t, 1320) * np.exp(-t * 6)
                + 0.3 * self.sine(t, 1760) * np.exp(-t * 8))

    def hit(self):
        t = self.t(0.5)
        return np.tanh(self.sine(t, 50) * np.exp(-t * 9) * 2.0 + self.noise(len(t)) * np.exp(-t * 14) * 0.9)

    def door(self):
        t = self.t(2.6)
        rumble = self.lowpass(self.noise(len(t)), 80) * np.sin(np.pi * t / t[-1])
        return rumble * 6.0 + self.sine(t, 38) * 0.4 * np.sin(np.pi * t / t[-1])

    def denied(self):
        t = self.t(0.25)
        pulses = np.where((t % 0.12) < 0.06, 1.0, 0.0)
        return np.sign(self.sine(t, 140)) * pulses * np.exp(-t * 6) * 0.6

    def win(self):
        t = self.t(3.0)
        env = np.minimum(t / 0.6, 1.0) * np.exp(-t * 0.7)
        return sum(self.sine(t, f) for f in (220, 277, 330, 440)) * env

    def lose(self):
        t = self.t(2.4)
        f = 140 - 50 * t / 2.4
        tone = np.sin(np.cumsum(2 * np.pi * f / self.sr)) * (0.7 + 0.3 * np.sin(2 * np.pi * 7 * t))
        return tone * np.exp(-t * 0.9)

    def ambient(self):
        dur, fade = 8.0, 0.5
        n, m = int(self.sr * dur), int(self.sr * fade)
        t = np.arange(n, dtype=np.float32) / self.sr
        drone = (0.5 * self.sine(t, 55)
                 + 0.35 * np.sin(2 * np.pi * 82.5 * t + np.sin(2 * np.pi * 0.125 * t))
                 + 0.25 * self.sine(t, 110.5))
        drone *= 0.75 + 0.25 * self.sine(t, 0.25)
        raw = self.lowpass(self.noise(n + m), 400)
        loop = raw[:n].copy()
        w_in = np.linspace(0.0, 1.0, m, dtype=np.float32)
        loop[:m] = raw[:m] * w_in + raw[n:n + m] * (1.0 - w_in)   # seamless loop
        loop /= np.max(np.abs(loop)) + 1e-6
        wind = loop * (0.5 + 0.5 * np.sin(2 * np.pi * 0.125 * t + 0.7))
        return drone * 0.35 + wind * 0.5

    def killer_step(self):
        return np.tanh(self.step(0.55) * 1.8)

    def killer_breath(self):
        t = self.t(2.2)
        env = np.clip(np.sin(np.pi * t / t[-1] * 2.0), 0, 1) ** 1.5          # inhale, exhale
        rasp = self.lowpass(self.noise(len(t)), 30) * 1.6 + self.lowpass(self.noise(len(t)), 6) * 0.4
        return rasp * env

    def gasp(self):
        t = self.t(0.5)
        return self.lowpass(self.noise(len(t)), 5) * np.exp(-t * 6) * (1 - np.exp(-t * 60)) * 2.0

    def chase_music(self):
        """8-second loop: a pounding bass pulse under an uneasy, tremoling pair of tones."""
        dur = 8.0
        n = int(self.sr * dur)
        t = np.arange(n, dtype=np.float32) / self.sr
        beat = t % 0.5
        pulse = self.sine(t, 55) * np.exp(-beat * 9) * 1.2
        off = (t + 0.25) % 0.5
        pulse += self.sine(t, 82.5) * np.exp(-off * 14) * 0.5
        pad = (self.sine(t, 110) + self.sine(t, 116.5)) * (0.6 + 0.4 * self.sine(t, 4.0)) * 0.25
        sting = np.sign(self.sine(t, 220 + 55 * (np.floor(t / 2) % 2))) * 0.08 * (0.5 + 0.5 * self.sine(t, 0.5))
        return pulse + pad + sting

    # -- Phase 4+ ----------------------------------------------------------
    def gunshot(self):
        t = self.t(1.2)
        crack = self.noise(len(t)) * np.exp(-t * 38) * 2.5
        boom = self.sine(t, 60) * np.exp(-t * 7) * 1.6 + self.lowpass(self.noise(len(t)), 40) * np.exp(-t * 4) * 3.0
        tail = self.lowpass(self.noise(len(t)), 120) * np.exp(-t * 2.2) * 2.0          # room echo
        return np.tanh(crack + boom + tail)

    def gun_empty(self):
        t = self.t(0.12)
        return (self.noise(len(t)) * 0.5 + self.sine(t, 2600) * 0.5) * np.exp(-t * 90)

    def swing(self):
        t = self.t(0.3)
        env = np.sin(np.pi * t / t[-1]) ** 2
        return self.lowpass(self.noise(len(t)), 6) * env * 1.2

    def squeak(self, base=2600.0):
        t = self.t(0.22)
        f = base + 900 * np.sin(2 * np.pi * 9 * t) - 700 * t / t[-1]
        tone = np.sin(np.cumsum(2 * np.pi * f / self.sr))
        return tone * np.clip(np.sin(np.pi * t / t[-1]), 0.0, 1.0) ** 0.5 * 0.6

    def rat_die(self):
        t = self.t(0.5)
        f = 3000 * np.exp(-t * 4) + 900
        tone = np.sin(np.cumsum(2 * np.pi * f / self.sr)) * np.exp(-t * 6)
        return tone * 0.7 + self.thump()[:len(t)] * 0.5

    def clank(self):
        t = self.t(0.6)
        out = np.zeros_like(t)
        for f, a, d in ((420, 0.8, 9), (1130, 0.5, 14), (2210, 0.3, 20), (3100, 0.2, 25)):
            out += self.sine(t, f) * np.exp(-t * d) * a
        return out + self.noise(len(t)) * np.exp(-t * 60) * 0.6

    def _engine(self, t, rpm):
        """Engine tone for an rpm curve (array). Sawtooth firing pulses through a lowpass."""
        f = rpm / 60.0 * 2.0
        ph = np.cumsum(2 * np.pi * f / self.sr)
        pulses = np.maximum(np.sin(ph), 0) ** 6
        rumble = self.lowpass(pulses + 0.3 * self.noise(len(t)) * pulses, 8)
        return rumble * 2.0 + 0.3 * np.sin(ph * 0.5)

    def crank(self, dur=1.4):
        t = self.t(dur)
        chug = (np.sin(2 * np.pi * 5.5 * t) > 0.2).astype(np.float32)
        whirr = self.sine(t, 180 + 30 * np.sin(2 * np.pi * 5.5 * t)) * 0.4
        return (self.lowpass(self.noise(len(t)), 5) * 0.9 + whirr) * (0.4 + 0.6 * chug)

    def engine_fail(self):
        c = self.crank(1.6)
        t = self.t(0.5)
        cough = self._engine(t, 300 + 200 * np.exp(-t * 6)) * np.exp(-t * 6)
        return np.concatenate([c, cough * 0.8])

    def engine_start(self):
        c = self.crank(0.9)
        t = self.t(2.2)
        rpm = 700 + 2200 * np.exp(-((t - 0.5) ** 2) * 6) + 300 * np.minimum(t, 1.0)
        roar = self._engine(t, rpm) * np.minimum(t * 8, 1.0)
        return np.concatenate([c * 0.7, roar])

    def engine_loop(self):
        n = int(self.sr * 2.0)
        t = np.arange(n, dtype=np.float32) / self.sr
        return self._engine(t, np.full(n, 1900.0, np.float32)) + self.lowpass(self.noise(n), 30) * 0.4

    def engine_drive(self):
        n = int(self.sr * 2.0)
        t = np.arange(n, dtype=np.float32) / self.sr
        return self._engine(t, np.full(n, 3000.0, np.float32)) + self.lowpass(self.noise(n), 12) * 0.6

    def horn(self):
        t = self.t(0.9)
        env = np.clip(t * 40, 0, 1) * np.clip((0.9 - t) * 20, 0, 1)
        return np.tanh((self.sine(t, 349) + self.sine(t, 440) + 0.4 * self.sine(t, 698)) * 1.5) * env

    def tires_gravel(self):
        n = int(self.sr * 2.0)
        crackle = (self.rng.random(n) > 0.985).astype(np.float32) * self.noise(n) * 3.0
        return self.lowpass(self.noise(n), 6) * 0.5 + self.lowpass(crackle, 2)

    def glass_break(self):
        t = self.t(1.4)
        out = self.noise(len(t)) * np.exp(-t * 7) * 1.4
        for k in range(16):
            t0 = self.rng.uniform(0.0, 0.8)
            f = self.rng.uniform(2500, 7000)
            tt = np.maximum(t - t0, 0)
            out += np.where(t >= t0, self.sine(tt, f) * np.exp(-tt * 30), 0) * self.rng.uniform(0.2, 0.5)
        return np.tanh(out)

    def crash(self):
        t = self.t(1.5)
        boom = np.tanh(self.sine(t, 45) * np.exp(-t * 5) * 3.0 + self.noise(len(t)) * np.exp(-t * 6) * 2.0)
        metal = sum(self.sine(t, f) * np.exp(-t * d) for f, d in ((310, 3), (740, 5), (1490, 7))) * 0.4
        return boom + metal

    def knock(self):
        t = self.t(1.2)
        out = np.zeros_like(t)
        for t0 in (0.0, 0.28, 0.56):
            tt = np.maximum(t - t0, 0)
            hit = (self.sine(tt, 900) * 0.5 + self.sine(tt, 1900) * 0.3 + self.noise(len(t)) * 0.4) * np.exp(-tt * 45)
            out += np.where(t >= t0, hit, 0)
        return out

    def heal(self):
        t = self.t(0.7)
        rip = self.noise(len(t)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 38 * t))) * np.exp(-t * 4)
        return self.lowpass(rip, 3) * 1.2

    def paper(self):
        t = self.t(0.5)
        return self.lowpass(self.noise(len(t)), 2) * np.sin(np.pi * t / t[-1]) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))

    def pump(self):
        n = int(self.sr * 2.0)
        t = np.arange(n, dtype=np.float32) / self.sr
        return self.sine(t, 120) * 0.3 + self.lowpass(self.noise(n), 10) * 0.5 + self.sine(t, 240) * 0.1

    def pour(self):
        t = self.t(1.6)
        return self.lowpass(self.noise(len(t)), 3) * (0.5 + 0.5 * np.sin(2 * np.pi * 13 * t) ** 2) \
            * np.clip(np.sin(np.pi * t / t[-1]), 0.0, 1.0) ** 0.5

    def car_door(self):
        t = self.t(0.45)
        return np.tanh(self.sine(t, 95) * np.exp(-t * 18) * 1.8 + self.lowpass(self.noise(len(t)), 4) * np.exp(-t * 30))

    def blip(self):
        t = self.t(0.06)
        return self.sine(t, 1500) * np.exp(-t * 60) * 0.5

    def build(self):
        """Procedural fallbacks, keyed by the same names the sound files use (name -> [variants])."""
        return {
            "gunshot": [self.gunshot()], "gun_empty": [self.gun_empty()], "swing": [self.swing()],
            "rat_squeak": [self.squeak(2600), self.squeak(3200), self.squeak(2200)], "rat_die": [self.rat_die()],
            "car_part": [self.clank()], "engine_start": [self.engine_start()], "engine_fail": [self.engine_fail()],
            "engine_loop": [self.engine_loop()], "glass_break": [self.glass_break()], "crash": [self.crash()],
            "knock": [self.knock()], "heal": [self.heal()], "paper": [self.paper()], "fuel_pump": [self.pump()],
            "pour": [self.pour()], "car_door": [self.car_door()], "text_blip": [self.blip()],
            "engine_drive": [self.engine_drive()], "horn": [self.horn()], "tires_gravel": [self.tires_gravel()],
            "step_wood": [self.step(1.0), self.step(0.88)],
            "step_tile": [self.step(1.0, "tile"), self.step(0.9, "tile")],
            "step_stone": [self.step(1.0, "stone"), self.step(0.85, "stone")],
            "step_dirt": [self.step(1.0, "dirt"), self.step(0.85, "dirt")],
            "step_stairs": [self.step(1.0, "stairs"), self.step(0.85, "stairs")],
            "door_open": [self.creak()], "door_close": [self.door_close()],
            "door_slam": [self.slam()], "door_locked": [self.denied()], "door_unlock": [self.unlock()],
            "item_pickup": [self.key()], "flashlight_click": [self.click()],
            "heartbeat": [self.heartbeat()], "killer_growl": [self.growl()], "jumpscare": [self.sting()],
            "thump": [self.thump()], "far_steps": [self.far_steps()],
            "win": [self.win()], "lose": [self.lose()], "ambient_house": [self.ambient()],
            "hit": [self.hit()], "killer_step": [self.killer_step()], "killer_breath": [self.killer_breath()],
            "gasp": [self.gasp()], "chase_music": [self.chase_music()],
            # Episode 1
            "phone_buzz": [self.phone_buzz()], "switch": [self.click() * 1.4], "breaker": [self.breaker()],
            "tv_static": [self.static_loop()], "microwave": [self.hum_loop(120.0, 0.25)],
            "fridge_hum": [self.hum_loop(60.0, 0.12)], "siren": [self.siren()], "ding": [self.ding()],
            "siren_loop": [self.siren()], "register": [self.ding()], "shop_bell": [self.ding()],
            "scanner_beep": [self.sine(self.t(0.12), 2400) * 0.6],
            "power_down": [self.power_down()],
            # Episode 1, the seven-night week
            "meow": [self.squeak(700) * 0.8, self.squeak(820) * 0.8], "purr": [self.hum_loop(26.0, 0.35)],
            "hiss": [self.pour() * 0.9], "drip": [self.drips()], "scratch": [self.paper() * 1.2],
            "vent_breath": [self.killer_breath() * 0.6], "creak": [self.creak() * 0.7], "latch": [self.unlock()],
            "dog_bark": [self.squeak(420) * 0.7, self.squeak(380) * 0.7],
            "camera_beep": [self.sine(self.t(0.09), 1900) * 0.5], "phone_ring": [self.phone_buzz()],
            "rain_roof": [self.rain(0.35)], "notice_tick": [self.click() * 0.5], "hide_amb": [self.hum_loop(50.0, 0.04)],
            "boarder_hum": [self.hummed()], "night_amb": [self.ambient()],
            # Episode 2 - THE LAST WARD
            "amb_rain": [self.rain(0.5)], "amb_rain_in": [self.rain(0.25)], "thunder": [self.thunder()],
            "hale_keys": [self.jingle(3.0)], "keys_close": [self.jingle(1.0)], "hale_lock": [self.unlock()],
            "fluoro_hum": [self.hum_loop(120.0, 0.05)], "generator_run": [self.hum_loop(48.0, 0.6)],
            "generator_pull": [self.pull()], "camera_shutter": [self.click() * 1.5], "dart_shot": [self.dart()],
            "pipe_hit": [self.clank()], "chain_rattle": [self.jingle(1.5) * 1.3], "bulldozer_far": [self.hum_loop(35.0, 0.9)],
            "radio_static": [self.static_loop()], "piano_note": [self.piano()], "wheelchair_roll": [self.squeal()],
            "amb_tunnel": [self.drips()], "wind": [self.rain(0.3, 40)], "collapse": [self.thunder() * 1.4],
            "hale_breath": [self.killer_breath()], "hale_hum": [self.hummed()], "gate_open": [self.creak()],
            "camera_flash": [self.sine(self.t(0.3), 3800) * np.exp(-self.t(0.3) * 12) * 0.3],
            # LAST ROUND, the arcade shooting gallery (game/minigame/gallery_audio.py)
            **self._gallery(),
            # Episode 3 - THE LAST CAMPFIRE
            **self._campfire(),
        }

    # -- Episode 3 fallbacks (real CC0 recordings in assets/sounds override these by name)
    def _campfire(self):
        return {
            "fire_crackle": [self.crackle(1.0)], "fire_big": [self.crackle(1.8)],
            "fire_ignite": [self.ignite()], "match_strike": [self.match()], "zipper": [self.zipper(1.0), self.zipper(0.8)],
            "tent_rustle": [self.rustle(0.6), self.rustle(1.0)], "twig_snap": [self.snap(1.0), self.snap(0.8), self.snap(1.2)],
            "owl": [self.owl()], "lake_lap": [self.lapping()],
            "step_leaves": [self.step_soft(1.0, 2.2), self.step_soft(0.9, 2.4)],
            "step_gravel": [self.step_soft(1.0, 1.4, grit=True), self.step_soft(0.85, 1.5, grit=True)],
            "step_grass": [self.step_soft(1.0, 0.8), self.step_soft(0.9, 0.7)],
            "step_needles": [self.step_soft(1.0, 1.1), self.step_soft(0.9, 1.2)],
            "step_mud": [self.step_soft(0.8, 0.6, wet=True), self.step_soft(0.7, 0.6, wet=True)],
            "wood_drop": [self.thump() * 0.7], "pen_scratch": [self.pen()],
            "lantern_creak": [self.squeal() * 0.25], "camp_amb": [self.night_forest()],
            "dusk_amb": [self.dusk_birds()], "stinger_low": [self.low_sting()],
            "tent_flap": [self.flap(0.6)], "tent_flap_light": [self.flap(0.3)],
            "insects_night": [self.crickets()], "lantern_hiss": [self.hiss()],
            "bag_rustle": [self.rustle(0.45)],
            "birds_day": [self.hiss() * 0.15], "underwater": [self.lowpass(self.hiss(), 40)],
            "mus_cozy": [self.pad((110.0, 164.8, 220.0))], "mus_unease": [self.pad((55.0, 58.3, 82.4))],
            "mus_dawn": [self.pad((130.8, 196.0, 261.6))], "step_dock": [self.thump() * 0.35],
            "splash": [self.splash(1.0), self.splash(0.85)], "splash_small": [self.splash(0.4)], "paddle": [self.splash(0.3)],
            "cast": [self.lowpass(self.noise(len(self.t(0.5))), 3) * np.sin(np.pi * self.t(0.5) / 0.5) ** 3 * 0.5],
            "whistle_two": [self.two_notes()], "rope_creak": [self.squeal() * 0.4], "tape_click": [self.snap(0.7) * 0.6],
            "hand_slap": [self.thump() * 0.9 + 0.0], "wood_chop": [self.thump() * 0.8], "flare": [self.flare_shot()],
        }

    def pad(self, notes):
        """Eight seconds of a held chord that loops without a click (music fallback)."""
        t = self.t(8.0)
        out = np.zeros_like(t)
        for i, f in enumerate(notes):
            f = round(f * 8.0) / 8.0                             # whole cycles in the loop
            out += np.sin(2 * np.pi * f * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t * (i + 1) / 8.0)) * 0.12
        return out

    def splash(self, size):
        t = self.t(0.5 + 0.9 * size)
        body = self.lowpass(self.noise(len(t)), 8) * np.exp(-t * (6.0 / (0.4 + size)))
        drops = self.lowpass(self.noise(len(t)), 2) * np.exp(-np.abs(t - 0.25 * size) * 9.0) * 0.4
        return (body * 1.6 + drops) * (0.5 + 0.5 * size)

    def two_notes(self):
        """Daniel's whistle: two notes, breathy, the second one higher."""
        t = self.t(1.5)
        out = np.zeros_like(t)
        for f, a, d in ((1180.0, 0.05, 0.45), (1570.0, 0.65, 0.65)):
            env = np.clip((t - a) / 0.05, 0, 1) * np.clip((a + d - t) / 0.12, 0, 1)
            out += np.sin(2 * np.pi * (f * t + 2.0 * np.sin(2 * np.pi * 5.0 * t) / 5.0)) * env * 0.35
            out += self.lowpass(self.noise(len(t)), 2) * env * 0.03
        return out

    def flare_shot(self):
        t = self.t(2.2)
        pop = self.lowpass(self.noise(len(t)), 4) * np.exp(-t * 12.0) * 1.6
        fizz = self.noise(len(t)) * np.clip(t - 0.1, 0, 1) * np.exp(-t * 1.2) * 0.25
        return pop + fizz

    def flap(self, level):
        """Fabric moving in the wind: soft noise in slow, uneven swells (a loop)."""
        t = self.t(6.0)
        body = self.lowpass(self.noise(len(t)), 25)
        swell = 0.5 + 0.5 * np.sin(2 * np.pi * t / 6.0) * np.sin(2 * np.pi * t * 3 / 6.0)
        snaps = np.clip(np.sin(2 * np.pi * t * 7 / 6.0), 0.0, 1.0) ** 12
        return body * (0.35 * swell + 0.5 * snaps) * level

    def crickets(self):
        """A few crickets: short 4.5 kHz chirps in pulses (a loop)."""
        t = self.t(4.0)
        out = np.zeros_like(t)
        for f, rate, ph in ((4400.0, 2.5, 0.0), (4700.0, 3.0, 0.4), (4100.0, 2.0, 0.7)):
            gate = (np.sin(2 * np.pi * (t * rate + ph)) > 0.6) * (np.sin(2 * np.pi * t * 30.0) > 0.0)
            out += self.sine(t, f) * gate * 0.05
        return self.lowpass(out, 2)

    def hiss(self):
        """A pressure lantern's steady hiss (a loop)."""
        n = len(self.t(3.0))
        x = self.noise(n)
        return (x - self.lowpass(x, 6)) * 0.06

    def crackle(self, level):
        t = self.t(5.0)
        roar = self.lowpass(self.noise(len(t)), 40) * 0.25 * level
        out = roar
        n_pops = int(60 * level)
        for _ in range(n_pops):
            s = int(self.rng.uniform(0, 4.9) * self.sr)
            L = int(self.rng.uniform(0.004, 0.02) * self.sr)
            seg = self.noise(L) * np.exp(-np.arange(L) / (L * 0.25)) * self.rng.uniform(0.3, 1.0)
            out[s:s + L] += seg[:len(out[s:s + L])]
        return out

    def ignite(self):
        t = self.t(1.6)
        whoosh = self.lowpass(self.noise(len(t)), 25) * np.clip(t * 3, 0, 1) * np.exp(-t * 1.6) * 2.0
        return whoosh + self.crackle(0.8)[:len(t)] * np.clip(t - 0.4, 0, 1)

    def match(self):
        t = self.t(0.9)
        rasp = self.lowpass(self.noise(len(t)), 2) * np.where(t < 0.15, 1.0, 0.0) * 1.4
        flare = self.lowpass(self.noise(len(t)), 18) * np.clip((t - 0.12) * 20, 0, 1) * np.exp(-(t - 0.12) * 3) * 1.2
        return rasp + flare

    def zipper(self, speed):
        dur = 1.1 / speed
        t = self.t(dur)
        teeth = (np.sin(2 * np.pi * (180 + 140 * t / dur) * t) > 0.6).astype(np.float32)
        body = self.lowpass(self.noise(len(t)), 3) * teeth
        return body * np.clip(np.sin(np.pi * t / dur), 0, 1) ** 0.4 * 1.1

    def rustle(self, dur):
        t = self.t(dur)
        env = np.abs(np.sin(2 * np.pi * 3.5 * t)) * np.clip(np.sin(np.pi * t / dur), 0, 1)
        return self.lowpass(self.noise(len(t)), 5) * env * 0.9

    def snap(self, pitch):
        t = self.t(0.25)
        crack = self.noise(len(t)) * np.exp(-t * 90) * 1.6
        knock = self.sine(t, 300 * pitch) * np.exp(-t * 45) * 0.6
        return crack + knock

    def owl(self):
        t = self.t(2.6)
        out = np.zeros_like(t)
        for t0, d, f in ((0.0, 0.35, 390), (0.55, 0.2, 380), (0.85, 0.7, 360)):
            m = (t >= t0) & (t < t0 + d)
            tt = t[m] - t0
            out[m] += np.sin(2 * np.pi * f * tt) * np.sin(np.pi * tt / d) * 0.5
        return out

    def lapping(self):
        t = self.t(6.0)
        swell = 0.5 + 0.5 * np.sin(2 * np.pi * 0.35 * t) * np.sin(2 * np.pi * 0.13 * t + 1.0)
        return self.lowpass(self.noise(len(t)), 30) * swell * 0.5

    def step_soft(self, pitch, crunch, grit=False, wet=False):
        t = self.t(0.3)
        n = len(t)
        k = 3 if grit else (14 if wet else 6)
        body = self.lowpass(self.noise(n), k) * np.exp(-t * (26 if not wet else 18)) * crunch
        if grit:                                                      # little stones rolling
            body += (self.rng.random(n) > 0.995).astype(np.float32) * np.exp(-t * 20) * 0.8
        if crunch > 1.8:                                              # dry leaves: a second crackly layer
            body += self.lowpass(self.noise(n), 2) * np.exp(-((t - 0.05) * 30) ** 2) * 0.8
        return body + self.sine(t, 55 * pitch) * np.exp(-t * 30) * 0.3

    def pen(self):
        t = self.t(1.4)
        strokes = (np.sin(2 * np.pi * 5.5 * t) > 0.0).astype(np.float32)
        return self.lowpass(self.noise(len(t)), 2) * strokes * 0.22

    def night_forest(self):
        t = self.t(8.0)
        out = self.lowpass(self.noise(len(t)), 60) * 0.12                     # air in the pines
        chirp = (np.sin(2 * np.pi * 3800 * t) * (np.sin(2 * np.pi * 22 * t) > 0.3) *
                 (np.sin(2 * np.pi * 0.5 * t) > 0.2) * 0.04)
        return out + chirp

    def dusk_birds(self):
        t = self.t(8.0)
        out = self.lowpass(self.noise(len(t)), 50) * 0.1
        for _ in range(7):
            s = int(self.rng.uniform(0, 7.2) * self.sr)
            d = int(0.5 * self.sr)
            tt = np.arange(d) / self.sr
            f = self.rng.uniform(2200, 3400) + 800 * np.sin(2 * np.pi * 7 * tt)
            seg = np.sin(np.cumsum(2 * np.pi * f / self.sr)) * np.exp(-tt * 5) * 0.12
            out[s:s + d] += seg[:len(out[s:s + d])]
        return out

    def low_sting(self):
        t = self.t(2.5)
        return (self.sine(t, 46) * 0.8 + self.lowpass(self.noise(len(t)), 30) * 0.5) * np.exp(-t * 1.4) * \
            np.clip(t * 30, 0, 1)

    def _gallery(self):
        from .minigame import gallery_audio
        return gallery_audio.build(self)

    # -- Episode 2 fallbacks
    def rain(self, level, k=3):
        t = self.t(4.0)
        n = self.lowpass(self.noise(len(t)), k)
        drops = (self.rng.random(len(t)) > 0.9993).astype(np.float32)
        drops = np.convolve(drops, np.exp(-np.arange(200) / 30.0).astype(np.float32), "same")
        return n * level + drops * 0.4 * level

    def thunder(self):
        t = self.t(5.0)
        env = np.exp(-t * 0.8) * (1 - np.exp(-t * 12))
        return self.lowpass(self.noise(len(t)), 60) * env * 4.0

    def jingle(self, dur):
        t = self.t(dur)
        out = np.zeros_like(t)
        for _ in range(int(dur * 9)):
            s = self.rng.integers(0, max(1, len(t) - 2000))
            tt = t[:2000]
            f = self.rng.uniform(2800, 5200)
            out[s:s + 2000] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 40) * 0.4
        return out

    def pull(self):
        t = self.t(2.5)
        rip = self.lowpass(self.noise(len(t)), 6) * np.exp(-t * 6) * 1.2
        f = 30 + 15 * np.minimum(t, 1.0)
        motor = np.sin(np.cumsum(2 * np.pi * f / self.sr)) * np.clip(t - 0.4, 0, 1) * 0.7
        return rip + motor

    def dart(self):
        t = self.t(0.4)
        return self.lowpass(self.noise(len(t)), 3) * np.exp(-t * 25) + self.sine(t, 180) * np.exp(-t * 30) * 0.6

    def piano(self):
        t = self.t(3.0)
        return sum(self.sine(t, 392.0 * h) * np.exp(-t * (1.2 + h)) / h for h in (1, 2, 3, 4)) * 0.6

    def squeal(self):
        t = self.t(1.5)
        f = 1400 + 300 * np.sin(2 * np.pi * 3 * t)
        return np.sin(np.cumsum(2 * np.pi * f / self.sr)) * (0.5 + 0.5 * np.sin(2 * np.pi * 2 * t)) * 0.3

    def drips(self):
        t = self.t(5.0)
        out = self.lowpass(self.noise(len(t)), 80) * 0.15
        for _ in range(9):
            s = int(self.rng.uniform(0, 4.6) * self.sr)
            tt = t[:4000]
            f = self.rng.uniform(900, 1600)
            out[s:s + 4000] += np.sin(2 * np.pi * (f + 600 * tt) * tt) * np.exp(-tt * 35) * 0.5
        return out

    def hummed(self):
        t = self.t(6.0)
        melody = (196, 220, 247, 220, 196, 165, 196, 196)
        f = np.array([melody[int(x / 0.75) % len(melody)] for x in t], np.float32)
        ph = np.cumsum(2 * np.pi * f / self.sr)
        return (np.sin(ph) + 0.3 * np.sin(2 * ph)) * 0.4 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.66 * t) ** 2)

    # -- Episode 1 fallbacks
    def phone_buzz(self):
        t = self.t(0.9)
        gate = np.where((t % 0.45) < 0.3, 1.0, 0.0)
        return (np.sign(self.sine(t, 170)) * 0.5 + self.sine(t, 340) * 0.3) * gate * 0.7

    def breaker(self):
        t = self.t(0.4)
        return np.tanh(self.sine(t, 90) * np.exp(-t * 30) * 2.0 + self.noise(len(t)) * np.exp(-t * 45))

    def static_loop(self):
        t = self.t(3.0)
        return self.noise(len(t)) * 0.35 + self.sine(t, 15734.0 / 4) * 0.02

    def hum_loop(self, freq, noise):
        t = self.t(3.0)
        return (self.sine(t, freq) * 0.5 + self.sine(t, freq * 2) * 0.25
                + self.lowpass(self.noise(len(t)), 20) * noise)

    def siren(self):
        t = self.t(4.0)
        f = 750 + 350 * np.sin(2 * np.pi * 0.5 * t)
        ph = np.cumsum(f) / self.sr
        return np.sin(2 * np.pi * ph) * np.minimum(t / 0.5, 1.0) * 0.6

    def ding(self):
        t = self.t(1.0)
        return (self.sine(t, 1250) + 0.4 * self.sine(t, 2500)) * np.exp(-t * 4)

    def power_down(self):
        t = self.t(1.2)
        f = 180 * np.exp(-t * 2.5) + 30
        ph = np.cumsum(f) / self.sr
        return np.sin(2 * np.pi * ph) * np.exp(-t * 2) + self.noise(len(t)) * np.exp(-t * 30) * 0.8


def to_int16_stereo(x):
    x = np.nan_to_num(np.asarray(x, np.float32))
    peak = float(np.max(np.abs(x))) or 1.0
    mono = (np.clip(x / peak, -1.0, 1.0) * 0.9 * 32767).astype(np.int16)
    return np.ascontiguousarray(np.column_stack([mono, mono]))


# name -> (kind, what it is). File names in assets/sounds must start with one of these names,
# optionally followed by a number for variants: step_wood.wav, step_wood_2.ogg, door_open3.wav ...
KNOWN_SOUNDS = {
    "menu_music": ("loop", "title-screen music"),
    "ambient_house": ("loop", "dark house ambience (seamless loop)"),
    "ambient_forest": ("loop", "night forest ambience, heard outside (seamless loop)"),
    "chase_music": ("loop", "music while the killer chases you (Phase 3)"),
    "step_wood": ("one-shot", "footstep on wooden floors"),
    "step_tile": ("one-shot", "footstep on tile (kitchen, bathroom)"),
    "step_stone": ("one-shot", "footstep on concrete/stone (cellar, garage)"),
    "step_dirt": ("one-shot", "footstep on dirt/grass (yard, greenhouse)"),
    "step_stairs": ("one-shot", "footstep on creaky wooden stairs"),
    "door_open": ("one-shot", "door opening / creak"),
    "door_close": ("one-shot", "door closing"),
    "door_slam": ("one-shot", "door slamming shut somewhere in the house"),
    "door_locked": ("one-shot", "trying a locked door (rattle)"),
    "door_unlock": ("one-shot", "unlocking a door (key click)"),
    "item_pickup": ("one-shot", "picking up an item / key"),
    "flashlight_click": ("one-shot", "flashlight on/off click"),
    "gunshot": ("one-shot", "pistol shot (Phase 4)"),
    "gun_reload": ("one-shot", "picking up bullets (Phase 4)"),
    "gun_empty": ("one-shot", "empty pistol click (Phase 4)"),
    "swing": ("one-shot", "swinging the flashlight (Phase 4)"),
    "rat_squeak": ("one-shot", "rat squeak (Phase 4)"),
    "rat_die": ("one-shot", "rat killed (Phase 4)"),
    "car_part": ("one-shot", "putting a part back into the car (Phase 4)"),
    "engine_start": ("one-shot", "car engine starting (Phase 4)"),
    "engine_fail": ("one-shot", "engine cranks but will not start (intro)"),
    "engine_loop": ("loop", "engine idling (seamless loop)"),
    "engine_drive": ("loop", "engine at driving speed; blended in with the gas pedal (intro road)"),
    "horn": ("one-shot", "truck horn on the forest road (intro)"),
    "tires_gravel": ("loop", "tyres rolling on the gravel shoulder (intro road)"),
    "glass_break": ("one-shot", "car window smashed (intro)"),
    "crash": ("one-shot", "car crashing through the gate"),
    "knock": ("one-shot", "knocking on the car window (intro)"),
    "heal": ("one-shot", "using a first aid kit"),
    "paper": ("one-shot", "picking up / reading a note"),
    "fuel_pump": ("loop", "gas pump running (intro)"),
    "pour": ("one-shot", "pouring coffee (intro)"),
    "car_door": ("one-shot", "car door closing"),
    "text_blip": ("one-shot", "dialogue text advance"),
    "intro_music": ("loop", "music for the intro on the road (optional)"),
    "killer_step": ("one-shot", "heavy footstep of the killer (Phase 3)"),
    "killer_breath": ("one-shot", "killer breathing nearby (Phase 3)"),
    "killer_growl": ("one-shot", "killer growl / roar (Phase 3)"),
    "heartbeat": ("one-shot", "one heartbeat (lub-dub) when the killer is near"),
    "jumpscare": ("one-shot", "sudden sting"),
    "hit": ("one-shot", "the killer hits you"),
    "gasp": ("one-shot", "gasp when you run out of breath while hiding"),
    "thump": ("one-shot", "distant thump in the house"),
    "far_steps": ("one-shot", "muffled footsteps somewhere above/below"),
    "win": ("one-shot", "escape jingle"),
    "lose": ("one-shot", "game-over sound"),
    # Episode 1 - The House-Sitter
    "phone_buzz": ("one-shot", "phone vibrating (a text message)"),
    "switch": ("one-shot", "light switch click"),
    "breaker": ("one-shot", "fuse box breaker thrown"),
    "tv_static": ("loop", "TV static / white noise"),
    "microwave": ("loop", "microwave running"),
    "fridge_hum": ("loop", "fridge hum (kitchen)"),
    "siren": ("one-shot", "police siren in the distance"),
    "siren_loop": ("loop", "police car siren close by (the police ending)"),
    "register": ("one-shot", "cash register (paying at the gas station)"),
    "shop_bell": ("one-shot", "bell over the gas station shop door"),
    "scanner_beep": ("one-shot", "checkout scanner beep"),
    "ding": ("one-shot", "microwave ding"),
    "power_down": ("one-shot", "the power going out"),
    "wind": ("loop", "wind in the trees (outside)"),
    "whisper": ("one-shot", "a whisper close by"),
    "episode_music": ("loop", "quiet piano/drone for the episode menu"),
    # Episode 1, the seven-night week
    "meow": ("one-shot", "the cat meowing"),
    "purr": ("loop", "the cat purring"),
    "hiss": ("one-shot", "the cat hissing"),
    "drip": ("loop", "water dripping from the leaking roof"),
    "scratch": ("one-shot", "scratching inside a wall"),
    "vent_breath": ("one-shot", "air moving in a vent / behind boards"),
    "creak": ("one-shot", "a single floorboard creak"),
    "latch": ("one-shot", "a latch or shutter hook closing"),
    "dog_bark": ("one-shot", "a dog barking far away"),
    "camera_beep": ("one-shot", "a cheap camera pairing beep"),
    "phone_ring": ("loop", "an old house phone ringing"),
    "rain_roof": ("loop", "rain drumming on the roof, heard indoors"),
    "notice_tick": ("one-shot", "a soft tick (you noticed something)"),
    "hide_amb": ("loop", "muffled room tone inside a hiding place"),
    "boarder_hum": ("one-shot", "a man humming, muffled, somewhere in the house"),
    "night_amb": ("loop", "crickets and night forest"),
    # Episode 2 - THE LAST WARD
    "amb_rain": ("loop", "heavy rain outside"),
    "amb_rain_in": ("loop", "rain heard from indoors"),
    "thunder": ("one-shot", "thunder"),
    "hale_keys": ("loop", "Mr. Hale's key ring jingling as he walks"),
    "keys_close": ("one-shot", "keys jangling close by"),
    "hale_lock": ("one-shot", "an old key turning in a lock"),
    "fluoro_hum": ("loop", "fluorescent tube buzzing"),
    "generator_run": ("loop", "the generator running"),
    "generator_pull": ("one-shot", "pull-start cord of the generator"),
    "camera_shutter": ("one-shot", "camera shutter (evidence photo)"),
    "camera_flash": ("one-shot", "camera flash charging whine"),
    "dart_shot": ("one-shot", "tranquilliser dart gun"),
    "pipe_hit": ("one-shot", "crowbar hitting metal / a rat"),
    "chain_rattle": ("one-shot", "chains rattling on the front doors"),
    "bulldozer_far": ("loop", "demolition machines idling outside at dawn"),
    "radio_static": ("loop", "an old radio hissing"),
    "piano_note": ("one-shot", "one note of the chapel piano"),
    "wheelchair_roll": ("one-shot", "a wheelchair rolling by itself"),
    "amb_tunnel": ("loop", "dripping water in the tunnel"),
    "collapse": ("one-shot", "the building coming down"),
    "hale_breath": ("one-shot", "Mr. Hale breathing close to your hiding place"),
    "hale_hum": ("loop", "Mr. Hale humming a hymn"),
    "gate_open": ("one-shot", "the rusty iron gate"),
    # Episode 3 - THE LAST CAMPFIRE
    "fire_crackle": ("loop", "a small campfire crackling (seamless loop)"),
    "fire_big": ("loop", "a big campfire roaring and crackling (seamless loop)"),
    "fire_ignite": ("one-shot", "kindling catching fire"),
    "match_strike": ("one-shot", "a match being struck"),
    "zipper": ("one-shot", "a tent zipper being pulled"),
    "tent_rustle": ("one-shot", "tent fabric / sleeping bag rustle"),
    "twig_snap": ("one-shot", "a twig snapping under someone's foot in the woods"),
    "owl": ("one-shot", "an owl hooting"),
    "lake_lap": ("loop", "small waves lapping on the lake shore"),
    "step_leaves": ("one-shot", "footstep on dry leaves (loud)"),
    "step_gravel": ("one-shot", "footstep on gravel"),
    "step_grass": ("one-shot", "footstep on grass (quiet)"),
    "step_needles": ("one-shot", "footstep on pine needles"),
    "step_mud": ("one-shot", "footstep in mud at the shore"),
    "wood_drop": ("one-shot", "an armful of firewood dropped"),
    "pen_scratch": ("one-shot", "a pen writing in a book"),
    "lantern_creak": ("one-shot", "a lantern's handle creaking as it swings"),
    "camp_amb": ("loop", "night forest at the campsite: wind in pines, insects"),
    "dusk_amb": ("loop", "evening forest: the last birds, a soft breeze"),
    "stinger_low": ("one-shot", "a low, short horror sting"),
    "tent_flap": ("loop", "tent fabric flapping in the wind, heard from inside"),
    "tent_flap_light": ("loop", "tent fabric moving in a light wind, from outside"),
    "insects_night": ("loop", "crickets at night"),
    "lantern_hiss": ("loop", "a pressure lantern's hiss, close by"),
    "bag_rustle": ("one-shot", "turning over in a sleeping bag"),
    "birds_day": ("loop", "birds in the forest by day"),
    "underwater": ("loop", "under the water"),
    "mus_cozy": ("loop", "a calm guitar (the good evenings)"),
    "mus_unease": ("loop", "a low drone (the bad nights)"),
    "mus_dawn": ("loop", "a slow piano (the dawn ending)"),
    "step_dock": ("one-shot", "a step on the dock"),
    "splash": ("one-shot", "a body going into the lake"),
    "splash_small": ("one-shot", "a small splash"),
    "paddle": ("one-shot", "one canoe stroke"),
    "cast": ("one-shot", "casting a fishing line"),
    "whistle_two": ("one-shot", "Daniel's two-note whistle"),
    "rope_creak": ("one-shot", "a rope under weight"),
    "tape_click": ("one-shot", "a cassette player's button"),
    "hand_slap": ("one-shot", "a wet hand on concrete"),
    "wood_chop": ("one-shot", "an axe into a log"),
    "flare": ("one-shot", "a flare gun"),
}
from .minigame.gallery_audio import SOUNDS as _GALLERY_SOUNDS  # noqa: E402
KNOWN_SOUNDS.update(_GALLERY_SOUNDS)
AUDIO_EXTS = (".wav", ".ogg", ".mp3", ".flac")
SUBFOLDERS = ("minigame",)               # assets/sounds/minigame/ holds the arcade's sounds


def scan_sound_dir(path):
    """Find sound files by name (also in the SUBFOLDERS). Returns ({sound_name: [file paths]},
    [files that matched nothing])."""
    found, unknown = {}, []
    if not os.path.isdir(path):
        return found, unknown
    folders = [path] + [os.path.join(path, s) for s in SUBFOLDERS if os.path.isdir(os.path.join(path, s))]
    for folder in folders:
        for fn in sorted(os.listdir(folder)):
            stem, ext = os.path.splitext(fn)
            if ext.lower() not in AUDIO_EXTS:
                continue
            key = re.sub(r"[\s\-]+", "_", stem.lower())
            group = re.match(r"^(.*?)(?:_?\d+)?$", key).group(1) or key
            if group in KNOWN_SOUNDS:
                found.setdefault(group, []).append(os.path.join(folder, fn))
            else:
                unknown.append(fn)
    return found, unknown


def default_sound_dir():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sounds")


class Audio:
    """Plays custom files from assets/sounds, falling back to procedural sounds for anything missing."""
    FADE_RATE = 1.2                          # loop volume change per second

    def __init__(self, sound_dir=None, verbose=True):
        self.enabled = False
        self.muted = False
        self.sound_dir = sound_dir or default_sound_dir()
        self.custom = {}                     # name -> [paths] found on disk
        self.unknown = []
        self.custom_loaded = set()
        self._groups = {}                    # name -> [Sound]
        self._last = {}
        self._loops = {}                     # name -> playing channel
        self._levels = {}                    # name -> current fade level 0..1
        self.custom, self.unknown = scan_sound_dir(self.sound_dir)
        if pygame is None:
            if verbose:
                print("[audio] pygame not found - running without sound. "
                      "Optional: py -m pip install pygame-ce")
            return
        try:
            pygame.mixer.init(44100, -16, 2, 512)
            freq, fmt, channels = pygame.mixer.get_init()
            if fmt != -16 or channels != 2:
                raise RuntimeError("unsupported mixer format")
            pygame.mixer.set_num_channels(24)
            for name, variants in SoundBank(freq).build().items():
                self._groups[name] = [pygame.mixer.Sound(buffer=to_int16_stereo(v).tobytes()) for v in variants]
            for name, paths in self.custom.items():
                loaded = []
                for path in paths:
                    try:
                        loaded.append(pygame.mixer.Sound(file=path))
                    except Exception as exc:
                        print(f"[audio] could not load {os.path.basename(path)}: {exc}")
                if loaded:
                    self._groups[name] = loaded
                    self.custom_loaded.add(name)
            self.enabled = True
            if verbose:
                self.report()
        except Exception as exc:             # pragma: no cover - depends on machine
            print(f"[audio] could not start sound ({exc}) - continuing silently.")
            self.enabled = False

    def report(self):
        n = sum(len(self._groups[k]) for k in self.custom_loaded)
        print(f"[audio] {n} custom sound file(s) loaded for {len(self.custom_loaded)} sound(s); "
              f"the rest use built-in sounds.")
        for fn in self.unknown:
            print(f"[audio] ignored '{fn}': name does not match any known sound "
                  f"(see assets/sounds/README.txt)")

    # ------------------------------------------------------------------ helpers
    def has(self, name):
        return name in self._groups

    def has_custom(self, name):
        return name in self.custom_loaded

    def _volume(self, name, volume=1.0):
        if self.muted:
            return 0.0
        v = volume * C.SOUND_VOLUMES.get(name, 1.0) * C.MASTER_VOLUME
        return max(0.0, min(1.0, v))

    def _pick(self, name):
        variants = self._groups[name]
        idx = random.randrange(len(variants))
        if len(variants) > 1 and idx == self._last.get(name):
            idx = (idx + 1) % len(variants)
        self._last[name] = idx
        return variants[idx]

    # ------------------------------------------------------------------ one-shots
    def play(self, name, volume=1.0):
        if self.enabled:
            if name in self._groups:
                snd = self._pick(name)
                snd.set_volume(self._volume(name, volume))
                snd.play()
        elif sys.platform == "win32" and name == "item_pickup":
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass

    def play_at(self, name, volume=1.0, pan=0.0):
        """A one-shot from one side: pan -1 = all left, 0 = centre, 1 = all right (equal-power)."""
        if not self.enabled or name not in self._groups:
            return
        snd = self._pick(name)
        snd.set_volume(1.0)
        ch = snd.play()
        if ch is not None:
            v = self._volume(name, volume)
            a = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi / 4
            ch.set_volume(v * math.cos(a), v * math.sin(a))

    def play_step(self, kind, volume=1.0):
        name = f"step_{kind}"
        volume *= random.uniform(0.82, 1.0)          # no two steps exactly alike (no machine-gun repeats)
        self.play(name if (not self.enabled or name in self._groups) else "step_stone", volume)

    # ------------------------------------------------------------------ loops (music + ambience)
    def _set_loop(self, name, level):
        """Start/stop a loop as its fade level crosses zero, and apply its volume."""
        ch = self._loops.get(name)
        if level > 0.005 and ch is None and name in self._groups:
            ch = self._groups[name][0].play(loops=-1)       # None if every channel is busy: retry later
            if ch is not None:
                self._loops[name] = ch
        if ch is not None:
            if level <= 0.005:
                ch.stop()
                self._loops.pop(name, None)
            else:
                ch.set_volume(self._volume(name, level))

    def update(self, dt, state, outdoors=False, chase=False, extra=None):
        """Fade the music/ambience loops toward what the current game state needs.
        `extra` = {loop name: level} for scene loops (engine, gas pump, ...)."""
        if not self.enabled:
            return
        targets = {}
        if state == "menu":
            targets["menu_music"] = 1.0
        elif state == "intro":
            if self.has("ambient_forest"):
                targets["ambient_forest"] = 0.8 if outdoors else 0.25
            if self.has("intro_music"):
                targets["intro_music"] = 0.6
        elif state in ("playing", "paused", "ending"):
            forest = self.has("ambient_forest")
            house = 1.0
            if outdoors:
                house = 0.2 if forest else 0.7
            if chase and self.has("chase_music"):
                house *= 0.35
                targets["chase_music"] = 1.0
            targets["ambient_house"] = house
            if forest:
                targets["ambient_forest"] = 1.0 if outdoors else 0.12
        targets.update(extra or {})                       # scene loops win (an episode can mute the crickets)
        for name in set(self._levels) | set(targets):
            cur = self._levels.get(name, 0.0)
            tgt = targets.get(name, 0.0)
            step = self.FADE_RATE * dt
            cur = min(tgt, cur + step) if cur < tgt else max(tgt, cur - step)
            self._levels[name] = cur
            self._set_loop(name, cur)
            if cur == 0.0 and tgt == 0.0:
                self._levels.pop(name, None)

    def stop_loops(self):
        for ch in self._loops.values():
            if ch is not None:
                ch.stop()
        self._loops.clear()
        self._levels.clear()

    def toggle_mute(self):
        self.muted = not self.muted
        for name, ch in self._loops.items():
            if ch is not None:
                ch.set_volume(self._volume(name, self._levels.get(name, 1.0)))
        return self.muted

    def shutdown(self):
        if self.enabled:
            self.stop_loops()
            pygame.mixer.quit()
            self.enabled = False
