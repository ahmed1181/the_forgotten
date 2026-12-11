"""Download CC0 sound previews from Freesound (https://freesound.org) into assets/_incoming/freesound/.

    py tools/fetch_freesound.py            # everything in SOUNDS below (skips files already there)

Safety and licensing:
- every sound's own page is fetched first and must carry the CC0 licence link
  (creativecommons.org/publicdomain/zero); anything else is skipped and reported;
- only the public .ogg preview is saved (no login, no executables, no archives);
- the title and author are kept in tools/freesound_meta.json and written to assets/CREDITS.md
  (the "freesound-ep2" block) by `write_credits`.
Then add the file to tools/import_assets.py SOUNDS and run `py tools/import_assets.py --sounds`.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "_incoming", "freesound")
META = os.path.join(ROOT, "tools", "freesound_meta.json")      # (only audio files go into _incoming)
UA = {"User-Agent": "Mozilla/5.0"}

# game sound -> (freesound id, uploader's user id)   (found with the CC0 filter on freesound.org search)
SOUNDS = {
    # Episode 2 - THE LAST WARD (2026-12-02)
    "amb_rain":        (238431, 4205952),     # SuburbRain_OutdoorLoop
    "amb_rain_in":     (242889, 4047489),     # Rain from Indoors - Perfect loop
    "thunder":         (169534, 1648170),     # high thunder suburb
    "hale_keys":       (321476, 5485024),     # Keys Jangle (Close), looped
    "keys_close":      (321483, 5485024),     # Keys Jangle (Far)
    "hale_lock":       (407310, 612689),      # old key lock turn
    "fluoro_hum":      (638895, 11418394),    # Fluorescent lightbulb hum buzz
    "generator_run":   (182329, 3348293),     # gen_loop
    "generator_pull":  (450929, 612689),      # generator cord pull start
    "camera_shutter":  (271010, 2276808),     # Camera Shutter Click
    "dart_shot":       (466310, 9395330),     # Air Rifle
    "pipe_hit":        (455808, 612689),      # metal pipe hit thud
    "chain_rattle":    (593458, 11182796),    # Chain rattling
    "bulldozer_far":   (737208, 2397507),     # Excavator in operation
    "radio_static":    (476694, 901927),      # AM radio static
    "piano_note":      (794463, 5287430),     # Upright Piano G4
    "wheelchair_roll": (389687, 6861640),     # Squeaky Wheels
    "amb_tunnel":      (177958, 985466),      # Water Dripping in Cave
    "wind":            (84914, 854782),       # wind howl
    "collapse":        (712918, 15139380),    # building collapse / demolition
    "hale_breath":     (538870, 6801313),     # Heavy breath male
    "hale_hum":        (368817, 6397583),     # male_hum
    "gate_open":       (637583, 612689),      # big rusty metal door creak
}

# LAST ROUND, the arcade shooting gallery (2026-12-03); uploader ids are read from each page
GALLERY_SOUNDS = {
    "gal_slide_forward":  (589849, None),     # Taurus G2c Slide Racking
    "gal_mag_in":         (880839, None),     # Airsoft 1911 Mag Insert
    "gal_mag_out":        (812532, None),     # Handgun clip change
    "gal_level_fail":     (878327, None),     # 8-Bit Game Over
    "gal_level_complete": (457547, None),     # success.wav (beepBox)
    "gal_amb_forest":     (475376, None),     # night_forest_owl
    "gal_shot":           (427592, None),     # 9mm pistol shot
    "gal_miss_ricochet":  (213925, None),     # pistol_riccochet
    "gal_casing":         (210102, None),     # Brass bullet shell casing drop onto concrete
    "gal_hit_metal":      (675951, None),     # Shooting gallery; hitting metal targets
    "gal_dryfire":        (881271, None),     # Empty Weapon Dry Fire
}
SOUNDS.update(GALLERY_SOUNDS)

# Episode 1, the seven-night week + the old Episode 1 stand-ins (2026-12-06)
EP1_SOUNDS = {
    "meow":         (110011, 1537422),    # cat meow
    "purr":         (508688, 10953321),   # SND_CatPurring_Loop_01
    "hiss":         (146963, 2580450),    # catHisses1
    "drip":         (568057, 12456089),   # Water Dripping
    "scratch":      (390869, 5956166),    # Scratching02
    "vent_breath":  (422342, 6613494),    # heavy breathing
    "creak":        (367053, 6090639),    # Wooden floor creak
    "latch":        (213404, 3156517),    # WoodDoorCloseLatch
    "dog_bark":     (581478, 11015511),   # Dogs Barking in Distance_Rural
    "camera_beep":  (459992, 6253486),    # Beep Short
    "phone_ring":   (275163, 476277),     # Phone Old Landline Ringing
    "rain_roof":    (333509, 5887515),    # January rain on a roof
    "hide_amb":     (761024, 9616576),    # Very Quiet Indoor Roomtone
    "boarder_hum":  (693937, 7369543),    # man humming
    "night_amb":    (477863, 10100504),   # summer night crickets
    "phone_buzz":   (782969, 71257),      # Good Phone Notification Sound (was a glass vibrate; user asked for a change)
    "switch":       (788643, 11135759),   # Light Switch on
    "breaker":      (131599, 823769),     # Kill Switch (Large Breaker Switch)
    "tv_static":    (721495, 2381713),    # Static TV Sound
    "microwave":    (383791, 7146007),    # Microwave Cooking Running
    "fridge_hum":   (485953, 7932944),    # Refrigerator Hum
    "ding":         (699188, 2383863),    # Microwave Ding
    "power_down":   (400194, 6392380),    # power cut
    "door_slam":    (571797, 5620304),    # Door slamming hard
    "far_steps":    (475339, 2798390),    # Footsteps_Upstairs
    "step_stairs":  (398784, 5923045),    # footsteps - wood stairs 02
    "step_tile":    (117631, 1160789),    # footstops - stone tile floor
    "thump":        (332667, 950925),     # big thud3
    "whisper":      (446580, 9134393),    # Whispers
}
SOUNDS.update(EP1_SOUNDS)

# Episode 3 - THE LAST CAMPFIRE, the vertical slice (2026-12-08, user-approved); uploader ids from each page
EP3_SOUNDS = {
    "fire_crackle": (204348, None),     # Crackling Fire
    "fire_big":     (508110, None),     # fire ambience, flames, crackles, pops, burning
    "fire_ignite":  (186374, None),     # Bonfire Being Lit
    "match_strike": (248237, None),     # Match - Strike and Light 01
    "zipper":       (438985, None),     # Zipper for a tent or large bag
    "tent_rustle":  (569536, None),     # Tent Fabric Moved by Hands
    "twig_snap":    (452570, None),     # branch breaking forest twig snap crunch
    "owl":          (465697, None),     # Owl Hoot
    "lake_lap":     (614299, None),     # Gentle waves on a lake
    "step_leaves":  (218305, None),     # 01-20 Footsteps, sneakers on dry leaves
    "step_gravel":  (274832, None),     # Gravel road walk
    "step_grass":   (206030, None),     # footsteps grass
    "step_mud":     (231317, None),     # Footsteps-Mud&Grass
    "step_needles": (162620, None),     # Walking_In_The_Forest
    "wood_drop":    (681416, None),     # wooden log drop
    "pen_scratch":  (234016, None),     # Writing On Paper
    "camp_amb":     (532301, None),     # Night Woods
    "dusk_amb":     (509937, None),     # birds singing in the evening forest
    "lantern_creak": (411530, None),    # Lantern swinging
    "stinger_low":  (222517, None),     # Dramatic Hit
    # asset pass (2026-12-08, docs/ASSET_PLAN.md, approved by the user)
    "tent_flap":       (569537, None),  # Tent Fabric Flapping in Wind Ambient
    "tent_flap_light": (569538, None),  # Tent Fabric Blow in Light Wind
    "insects_night":   (751465, None),  # Crickets chirping in the Night at the Forest 001
    "lantern_hiss":    (159386, None),  # Propane Lantern
    "bag_rustle":      (617019, None),  # Rustle of rough fabric
    # the new story (2026-12-10, the user pre-approved the approved sources)
    "splash":       (280220, None),     # jump into water
    "splash_small": (398032, None),     # Splash
    "paddle":       (702386, None),     # Water paddle, rowing in a canoe
    "wood_chop":    (536736, None),     # Chop
    "tape_click":   (403247, None),     # Tape Deck Buttons and Switches
    "rope_creak":   (664929, None),     # rope leathery creaking
    "hand_slap":    (495118, None),     # Wet Splat 1
    "flare":        (675636, None),     # Flares gun fires
    "birds_day":    (634511, None),     # Spring Birds & Woodpeckers (loop)
    "underwater":   (504641, None),     # Underwater Ambience
    "mus_cozy":     (421737, None),     # acoustic calm
    "mus_unease":   (744098, None),     # Lake Night
    "mus_dawn":     (331873, None),     # piano loop
    "step_dock":    (636080, None),     # Walking On Wood Dock
}
SOUNDS.update(EP3_SOUNDS)


def _load_meta():
    try:
        with open(META, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except Exception as exc:                          # network hiccup or rate limit: wait, retry
            if i == tries - 1:
                raise
            print("  retry", url, exc)
            time.sleep(4 * (i + 1))


def fetch_one(name, sid, uid=None):
    """uid may be None: the preview's file name is then read from the sound's own page."""
    os.makedirs(OUT, exist_ok=True)
    known = _load_meta()
    if name in known and known[name].get("id") == sid and os.path.exists(os.path.join(OUT, known[name]["file"])):
        return known[name]
    page = get(f"https://freesound.org/s/{sid}/").decode("utf-8", "replace")
    if "creativecommons.org/publicdomain/zero" not in page:
        raise ValueError("not CC0 on its page - skipped")
    if uid is None:
        m = re.search(r"previews/\d+/%d_(\d+)-(?:hq|lq)\.(?:ogg|mp3)" % sid, page)
        if not m:
            raise ValueError("no preview link on its page")
        uid = int(m.group(1))
    fn = f"{sid}_{uid}-hq.ogg"
    path = os.path.join(OUT, fn)
    m = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    title = html.unescape(m.group(1)) if m else str(sid)
    m = re.search(r'href="/people/([^/"]+)/sounds/%d/' % sid, page)
    author = html.unescape(m.group(1)) if m else "?"
    data = get(f"https://cdn.freesound.org/previews/{sid // 1000}/{fn}")
    if data[:4] != b"OggS":                                # an audio file, nothing else
        raise ValueError("preview is not an Ogg file")
    with open(path, "wb") as f:
        f.write(data)
    meta = {"name": name, "id": sid, "title": title, "author": author, "file": fn,
            "url": f"https://freesound.org/people/{author}/sounds/{sid}/", "license": "CC0"}
    known[name] = meta
    with open(META, "w", encoding="utf-8") as f:
        json.dump(known, f, indent=1)
    print(f"  ok {name:16s} {title[:50]}  ({len(data) // 1024} KB)")
    time.sleep(1.0)                                        # be polite to the server
    return meta


def write_credits(metas, block="freesound-ep2", heading="Episode 2"):
    path = os.path.join(ROOT, "assets", "CREDITS.md")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    start, end = f"<!-- {block}:start -->", f"<!-- {block}:end -->"
    lines = [start, "", f"## Sounds - Freesound, {heading} (freesound.org) - CC0", "",
             "Fetched by tools/fetch_freesound.py (each sound's page was checked for the CC0 licence), "
             "processed by tools/import_assets.py.", "",
             "| Game sound | Original title | Author | Source | File | License |", "|---|---|---|---|---|---|"]
    for m in metas:
        suffix = " by " + m["author"]
        if m["title"].endswith(suffix):                    # (the page title is "<title> by <author>")
            m = dict(m, title=m["title"][:-len(suffix)])
        lines.append(f"| {m['name']} | {m['title']} | {m['author']} | {m['url']} | {m['file']} | CC0 |")
    lines += ["", end]
    block = "\n".join(lines)
    if start in text:
        text = text[:text.index(start)] + block + text[text.index(end) + len(end):]
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main(only=None):
    metas = []
    for name, (sid, uid) in SOUNDS.items():
        if only and name not in only:
            continue
        try:
            metas.append(fetch_one(name, sid, uid))
        except Exception as exc:
            print(f"  FAILED {name}: {exc}")
    # keep every Episode 2 sound already on disk in the credits, even when only some were fetched now
    have = {m["name"] for m in metas}
    for name, meta in _load_meta().items():
        if name not in have and name in SOUNDS:
            metas.append(meta)
    order = list(SOUNDS)
    metas.sort(key=lambda m: order.index(m["name"]) if m["name"] in order else 999)
    gal = [m for m in metas if m["name"] in GALLERY_SOUNDS]
    ep1 = [m for m in metas if m["name"] in EP1_SOUNDS]
    ep3 = [m for m in metas if m["name"] in EP3_SOUNDS]
    write_credits([m for m in metas if m["name"] not in GALLERY_SOUNDS and m["name"] not in EP1_SOUNDS
                   and m["name"] not in EP3_SOUNDS])
    if ep3:
        write_credits(ep3, "freesound-ep3", "Episode 3, THE LAST CAMPFIRE")
    if ep1:
        write_credits(ep1, "freesound-ep1week", "Episode 1, the seven-night week")
    if gal:
        write_credits(gal, "freesound-gallery", "LAST ROUND arcade (assets/sounds/minigame/)")


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
