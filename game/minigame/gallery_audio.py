"""Procedural fallbacks for every LAST ROUND sound, so the mini game always has sound.

Files in assets/sounds/minigame/ (or assets/sounds/) named like these replace them, e.g.
gal_shot.wav, gal_shot_2.ogg. The names and what they are: SOUNDS below.
"""
import numpy as np

SOUNDS = {
    "gal_shot": ("one-shot", "LAST ROUND: pistol shot with a short tail"),
    "gal_dryfire": ("one-shot", "LAST ROUND: empty gun click"),
    "gal_slide_back": ("one-shot", "LAST ROUND: the slide locking back on the last round"),
    "gal_slide_forward": ("one-shot", "LAST ROUND: slide released after a reload"),
    "gal_mag_out": ("one-shot", "LAST ROUND: magazine released"),
    "gal_mag_in": ("one-shot", "LAST ROUND: magazine inserted"),
    "gal_casing": ("one-shot", "LAST ROUND: a shell casing landing"),
    "gal_hit_metal": ("one-shot", "LAST ROUND: a hit on a target (metal ping)"),
    "gal_hit_bullseye": ("one-shot", "LAST ROUND: bullseye (brighter ping)"),
    "gal_target_fall": ("one-shot", "LAST ROUND: a target falling down"),
    "gal_target_pop": ("one-shot", "LAST ROUND: a target popping up"),
    "gal_decoy_hit": ("one-shot", "LAST ROUND: shot a decoy (buzzer)"),
    "gal_miss_ricochet": ("one-shot", "LAST ROUND: a miss (ricochet)"),
    "gal_bonus": ("one-shot", "LAST ROUND: bonus star hit"),
    "gal_coin": ("one-shot", "LAST ROUND: coin into the slot"),
    "gal_start": ("one-shot", "LAST ROUND: game start"),
    "gal_click": ("one-shot", "LAST ROUND: menu click"),
    "gal_pause": ("one-shot", "LAST ROUND: pause"),
    "gal_level_complete": ("one-shot", "LAST ROUND: level complete jingle"),
    "gal_level_fail": ("one-shot", "LAST ROUND: level failed"),
    "gal_combo_up": ("one-shot", "LAST ROUND: combo multiplier goes up"),
    "gal_star": ("one-shot", "LAST ROUND: a star on the results panel"),
    "gal_music_loop": ("loop", "LAST ROUND: chiptune music loop"),
    "gal_amb_range": ("loop", "LAST ROUND: indoor range hum"),
    "gal_amb_junkyard": ("loop", "LAST ROUND: dusk wind in the junkyard"),
    "gal_amb_forest": ("loop", "LAST ROUND: night forest"),
    "gal_crt_hum": ("loop", "LAST ROUND: the cabinet's CRT whine and hum"),
}


def _square(t, f):
    return np.sign(np.sin(2 * np.pi * f * t))


def _notes(bank, seq, step, wave="square", decay=6.0, vol=0.5):
    """A little chiptune phrase: seq = [(freq or 0, steps)]."""
    total = sum(n for _, n in seq) * step
    t = bank.t(total + 0.2)
    out = np.zeros_like(t)
    pos = 0.0
    for f, n in seq:
        dur = n * step
        i0, i1 = int(pos * bank.sr), int((pos + dur) * bank.sr)
        if f > 0:
            tt = t[:i1 - i0]
            w = _square(tt, f) if wave == "square" else np.sin(2 * np.pi * f * tt)
            env = np.exp(-tt * decay) * np.minimum(1.0, tt * 400)
            out[i0:i1] += w * env * vol
        pos += dur
    return out


def build(bank):
    """{name: [variants]} using the main SoundBank's helpers (bank.t, bank.noise, bank.sine...)."""
    t, noise, lp, sine = bank.t, bank.noise, bank.lowpass, bank.sine

    def shot():
        tt = t(0.7)
        crack = noise(len(tt)) * np.exp(-tt * 60) * 1.6
        body = lp(noise(len(tt)), 6) * np.exp(-tt * 14) * 1.4
        thump = sine(tt, 70) * np.exp(-tt * 22) * 1.2
        tail = lp(noise(len(tt)), 40) * np.exp(-tt * 4.5) * 0.9
        return np.tanh((crack + body + thump + tail) * 1.4)

    def click(f=2600, d=0.06, k=90):
        tt = t(d)
        return (noise(len(tt)) * 0.5 + sine(tt, f) * 0.5) * np.exp(-tt * k)

    def double_click(gap, f1, f2):
        tt = t(gap + 0.08)
        out = np.zeros_like(tt)
        a = click(f1)
        b = click(f2)
        out[:len(a)] += a
        i = int(gap * bank.sr)
        out[i:i + len(b)] += b[:len(out) - i]
        return out

    def ping(f, dur=0.9, bright=1.0):
        tt = t(dur)
        partials = sine(tt, f) + 0.5 * sine(tt, f * 2.76) * bright + 0.25 * sine(tt, f * 5.4) * bright
        return partials * np.exp(-tt * 6) * 0.6 + noise(len(tt)) * np.exp(-tt * 120) * 0.4

    def tink():
        tt = t(0.25)
        return (sine(tt, 5200) + 0.6 * sine(tt, 7900)) * np.exp(-tt * 35) * 0.5

    def fall():
        tt = t(0.6)
        return np.tanh(sine(tt, 95) * np.exp(-tt * 10) * 1.5 + lp(noise(len(tt)), 10) * np.exp(-tt * 12))

    def pop():
        tt = t(0.25)
        f = 300 + 900 * tt
        return np.sin(np.cumsum(2 * np.pi * f / bank.sr)) * np.exp(-tt * 12) * 0.5

    def buzzer():
        tt = t(0.55)
        return _square(tt, 110) * 0.45 + _square(tt, 116) * 0.35

    def ricochet():
        tt = t(0.6)
        f = 3200 * np.exp(-tt * 3.5) + 600
        whine = np.sin(np.cumsum(2 * np.pi * f / bank.sr)) * np.exp(-tt * 5) * 0.5
        return whine + noise(len(tt)) * np.exp(-tt * 70) * 0.8

    def coin():
        tt = t(0.5)
        return (sine(tt, 2100) * np.exp(-tt * 10) + 0.7 * sine(np.maximum(tt - 0.09, 0), 2800)
                * np.exp(-np.maximum(tt - 0.09, 0) * 9) * (tt > 0.09)) * 0.6

    C5, D5, E5, G5, A5, C6, E6, G6 = 523.3, 587.3, 659.3, 784.0, 880.0, 1046.5, 1318.5, 1568.0
    start = _notes(bank, [(C5, 1), (E5, 1), (G5, 1), (C6, 3)], 0.07)
    complete = _notes(bank, [(G5, 1), (C6, 1), (E6, 1), (G6, 2), (0, 1), (E6, 1), (G6, 4)], 0.085, decay=4.0)
    fail = _notes(bank, [(G5, 2), (E5, 2), (C5, 2), (130.8, 6)], 0.11, decay=2.5)
    combo = _notes(bank, [(E6, 1), (G6, 1)], 0.05, decay=10.0, vol=0.35)
    star = _notes(bank, [(C6, 1), (G6, 2)], 0.06, wave="sine", decay=5.0)
    bonus = _notes(bank, [(C6, 1), (E6, 1), (G6, 1), (C6 * 2, 2)], 0.05, decay=6.0, vol=0.4)
    pause = _notes(bank, [(G5, 1), (C5, 2)], 0.06, decay=8.0, vol=0.35)

    def music():
        """An 8-bar loop: a bass line, a minor arpeggio and a hi-hat (it loops seamlessly)."""
        bpm, steps = 132.0, 64
        step = 60.0 / bpm / 2
        n = int(steps * step * bank.sr)
        tt = np.arange(n, dtype=np.float32) / bank.sr
        out = np.zeros(n, np.float32)
        bass = [110.0, 110.0, 98.0, 98.0, 87.3, 87.3, 98.0, 103.8]                    # A, G, F, G#
        arp = [[440, 523.3, 659.3], [392, 493.9, 587.3], [349.2, 440, 523.3], [415.3, 493.9, 659.3]]
        for s in range(steps):
            i0, i1 = int(s * step * bank.sr), int((s + 1) * step * bank.sr)
            seg = tt[:i1 - i0]
            bar = (s // 8) % 8
            out[i0:i1] += _square(seg, bass[bar]) * np.exp(-seg * 5) * 0.32
            chord = arp[(s // 16) % 4]
            out[i0:i1] += _square(seg, chord[s % 3] * 2) * np.exp(-seg * 14) * 0.12
            if s % 2 == 1:
                out[i0:i1] += noise(len(seg)) * np.exp(-seg * 90) * 0.12
            if s % 8 == 0:
                out[i0:i1] += sine(seg, 55) * np.exp(-seg * 18) * 0.5                 # kick
        return out

    def hum(freq, hiss, whine=0.0):
        tt = t(3.0)
        out = sine(tt, freq) * 0.4 + sine(tt, freq * 2) * 0.2 + lp(noise(len(tt)), 25) * hiss
        if whine:
            out += sine(tt, 15734.0 / 2) * whine
        return out

    def wind():
        tt = t(4.0)
        n = lp(noise(len(tt)), 60)
        return n * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * tt)) * 2.0

    def forest():
        tt = t(6.0)
        out = lp(noise(len(tt)), 80) * 0.6
        for t0 in (1.2, 1.7, 4.4):                                                    # an owl: hoo... hoo-hoo
            seg = (tt >= t0) & (tt < t0 + 0.35)
            k = tt[seg] - t0
            out[seg] += np.sin(2 * np.pi * (390 - 40 * k) * k) * np.sin(np.pi * k / 0.35) * 0.35
        crick = (np.sin(2 * np.pi * 4300 * tt) * (np.sin(2 * np.pi * 18 * tt) > 0.6)) * 0.03
        return out + crick

    return {
        "gal_shot": [shot()], "gal_dryfire": [click(1900, 0.05, 120)],
        "gal_slide_back": [double_click(0.05, 1500, 900)], "gal_slide_forward": [double_click(0.04, 900, 2100)],
        "gal_mag_out": [double_click(0.06, 1200, 600)], "gal_mag_in": [double_click(0.03, 700, 1700) * 1.3],
        "gal_casing": [tink(), tink() * 0.8],
        "gal_hit_metal": [ping(1250), ping(1180)], "gal_hit_bullseye": [ping(1900, 1.2, 1.4)],
        "gal_target_fall": [fall()], "gal_target_pop": [pop()], "gal_decoy_hit": [buzzer()],
        "gal_miss_ricochet": [ricochet(), lp(noise(len(t(0.2))), 4) * np.exp(-t(0.2) * 30)],
        "gal_bonus": [bonus], "gal_coin": [coin()], "gal_start": [start], "gal_click": [click(2200, 0.04, 150)],
        "gal_pause": [pause], "gal_level_complete": [complete], "gal_level_fail": [fail],
        "gal_combo_up": [combo], "gal_star": [star],
        "gal_music_loop": [music()], "gal_amb_range": [hum(60.0, 0.06)], "gal_amb_junkyard": [wind()],
        "gal_amb_forest": [forest()], "gal_crt_hum": [hum(60.0, 0.02, 0.05)],
    }
