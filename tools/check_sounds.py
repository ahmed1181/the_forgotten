"""Checks assets/sounds without starting the game (no pygame needed).

    py tools/check_sounds.py
"""
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from game.audio import KNOWN_SOUNDS, default_sound_dir, scan_sound_dir  # noqa: E402


def duration(path):
    if path.lower().endswith(".wav"):
        try:
            with wave.open(path) as w:
                return f"{w.getnframes() / w.getframerate():.1f}s"
        except Exception:
            return "?"
    return "-"


if __name__ == "__main__":
    folder = default_sound_dir()
    found, unknown = scan_sound_dir(folder)
    print(f"Sound folder: {folder}\n")
    for name, (kind, desc) in KNOWN_SOUNDS.items():
        files = found.get(name, [])
        mark = "OK " if files else "-- "
        info = ", ".join(f"{os.path.basename(f)} ({duration(f)})" for f in files) or "(using built-in sound)"
        print(f"{mark}{name:17s} {info}")
    if unknown:
        print("\nNot recognised (rename them to match a name above):")
        for fn in unknown:
            print("   ", fn)
    print(f"\n{len(found)} of {len(KNOWN_SOUNDS)} sounds have your own files.")
