"""Checkpoints and settings, stored as small JSON files in the user's app-data folder.

FORGOTTEN_SAVE_DIR overrides the folder (the tests point it at a temporary directory).
"""
import json
import os

SAVE_VERSION = 2               # 1 = the three-night Episode 1 (no "version" key in its files)

DEFAULT_SETTINGS = {"sensitivity": 1.0, "volume": 1.0, "retro": True, "fullscreen": False, "difficulty": "reporter",
                    "arcade_crt": True, "arcade_shake": True, "arcade_music": True,
                    # added with the seven-night Episode 1
                    "brightness": 1.0, "quality": "medium", "ep1_difficulty": "normal", "captions": False,
                    "shake": True, "mic": False, "mic_sensitivity": 1.0, "mic_floor": 0.004, "mic_loud": 0.08,
                    # added with Episode 3 (its own look: realistic by default, the retro camcorder optional)
                    "scare": "full", "ep3_retro": False,
                    # added with the interaction highlight (Episode 3): off / subtle / strong
                    "highlight": "subtle"}


def folder():
    path = os.environ.get("FORGOTTEN_SAVE_DIR")
    if not path:
        base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
        path = os.path.join(base, "TheForgotten")
    return path


def _path(name):
    return os.path.join(folder(), name)


def _read(name, default):
    try:
        with open(_path(name), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else dict(default)
    except (OSError, ValueError):
        return dict(default)


def _write(name, data):
    try:
        os.makedirs(folder(), exist_ok=True)
        tmp = _path(name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, _path(name))
        return True
    except OSError as exc:                     # read-only disk etc.: the game still runs
        print(f"[save] could not write {name}: {exc}")
        return False


def load_progress():
    """{"version", "last": {"episode", "night"}, "endings": {episode: [...]}}. A version-1 file (the
    three-night Episode 1) is upgraded on the fly: its night 3 was the finale, now night 7."""
    data = _read("progress.json", {})
    if int(data.get("version", 1) or 1) < 2:
        last = data.get("last")
        if isinstance(last, dict) and last.get("episode") == "house_sitter" and int(last.get("night", 1)) >= 3:
            last["night"] = 7
        data["version"] = SAVE_VERSION
    return data


def save_progress(episode, night):
    data = load_progress()
    data["version"] = SAVE_VERSION
    data["last"] = {"episode": episode, "night": int(night)}
    _write("progress.json", data)


def mark_finished(episode, ending):
    data = load_progress()
    done = data.setdefault("endings", {}).setdefault(episode, [])
    if ending not in done:
        done.append(ending)
    _write("progress.json", data)


def endings(episode):
    return list(load_progress().get("endings", {}).get(episode, []))


def continue_point():
    """(episode, night) to continue from, or None."""
    last = load_progress().get("last")
    if isinstance(last, dict) and last.get("episode", "last_ward") != "last_ward":     # (that episode was removed)
        return last["episode"], int(last.get("night", 1))
    return None


def save_state(episode, state):
    """A whole checkpoint (Episode 2: inventory, doors, clock, evidence...) as a JSON-able dict."""
    state = dict(state)
    state.setdefault("version", SAVE_VERSION)
    return _write(f"{episode}_checkpoint.json", state)


def load_state(episode):
    data = _read(f"{episode}_checkpoint.json", {})
    return data or None


def clear_state(episode):
    try:
        os.remove(_path(f"{episode}_checkpoint.json"))
    except OSError:
        pass


ARCADE_DEFAULT = {"high_score": 0, "best_level": 0, "last_level": 0, "checkpoint": 1, "tokens": 0,
                  "plays": 0, "seen_help": False, "free_play_used": False, "coffee": False, "record_poster": False,
                  "stars": {}}


def load_arcade():
    """LAST ROUND's high score, unlocked checkpoints, tokens... (a missing or broken file = defaults)."""
    data = _read("arcade.json", ARCADE_DEFAULT)
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in ARCADE_DEFAULT.items()}
    for k, v in data.items():
        if k in out and isinstance(v, type(out[k])):
            out[k] = v
    for k in ("high_score", "best_level", "last_level", "tokens", "plays"):
        out[k] = max(0, int(out[k]))
    out["checkpoint"] = max(1, min(26, int(out["checkpoint"])))
    return out


def save_arcade(data):
    return _write("arcade.json", {k: data[k] for k in ARCADE_DEFAULT if k in data})


def load_settings():
    s = dict(DEFAULT_SETTINGS)
    for k, v in _read("settings.json", {}).items():
        if k in DEFAULT_SETTINGS and (isinstance(v, type(DEFAULT_SETTINGS[k])) or
                                      (isinstance(DEFAULT_SETTINGS[k], float) and isinstance(v, int))):
            s[k] = v
    return s


def save_settings(settings):
    _write("settings.json", {k: settings[k] for k in DEFAULT_SETTINGS if k in settings})
