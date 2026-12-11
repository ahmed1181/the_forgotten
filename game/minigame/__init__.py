"""LAST ROUND - the arcade shooting gallery in the GAS-N-GO (Episode 1).

    levels.py        the 30 levels (data table) and the three themes
    scoring.py       ring zones of a target, points, combo, bonuses, stars
    targets.py       target types and behaviour (slide, pop-up, spin, decoy, bonus, boss), ray hits
    weapon.py        the gloved hand and the pistol: magazine, reload, recoil springs, casings
    scenery.py       the three ranges as static meshes (The Range, The Junkyard, The Forest Road)
    gallery.py       the state machine (attract, help, playing, paused, results, failed, finished)
    gallery_ui.py    HUD and the cabinet's menus
    gallery_audio.py procedural fallbacks for every gal_* sound
    art.py           the target silhouette (shared by the textures and the hit test)

Everything works with no downloaded files; sound files in assets/sounds/minigame/ replace the
procedural sounds by name. While you play, the rest of the game is frozen (Game.state "arcade").
"""
