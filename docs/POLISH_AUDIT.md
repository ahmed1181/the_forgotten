# POLISH AUDIT (2026-12-06)

How it was checked: read the code of the main loop, menus, settings, audio, HUD and the Episode 1
controller; ran scripted playthroughs in the real window on the Intel UHD 630 (1280x720, MEDIUM,
retro filter off) with screenshots and FPS numbers; one run with `FORGOTTEN_GL_DEBUG=1` (no GL errors
anywhere); a frame-time probe of the real game loop (update + render) in 5 places.


Severity: **high** = breaks the game or hides something important, **medium** = a first-time player
notices, **low** = small.

## Top 15

| # | Problem | Where | Why it hurts | Sev. | Fix | Status |
|---|---|---|---|---|---|---|
| 1 | The gas station ran at **24-27 FPS** (the house: 64-80) | Ep1 prologue + night 2/5 shop | The very first thing a player sees stutters. The arcade cabinet's pixel letters and the poster were ~390 separate draw calls every frame | high | Letters baked into a few cached meshes (same look, checked with before/after screenshots) | **FIXED: 27 -> 72 FPS** (58 in the scripted run) |
| 2 | The **settings page runs off the screen**: BACK and the last row are below the bottom edge, the key hint is drawn over a row | Menu - Settings | You cannot see where BACK is; the help notes (difficulty, quality, **microphone privacy**) were never visible at all | high | Tighter rows; the help notes moved into a wrapped box on the right | **FIXED** (screenshot + test) |
| 3 | **Alt-tab does not pause**: the night (and the man hunting you) keeps going while you are in another window; the view jumps when you come back | Everywhere | Unfair deaths, a jarring jump | high | Losing window focus pauses (the arcade opens its own pause menu) and resets the mouse | **FIXED** (test) |
| 4 | **F11 and the settings page disagree** (F11 switched, the page still said OFF; choosing it switched back) | Settings | Confusing | medium | F11 now updates and saves the setting | **FIXED** (test) |
| 5 | The **controls hint** shows for 10 s at the start of night 1, then never again; the Ep1 pause screen listed no controls | Ep1 pause | A new player forgets V (listen), L (lock), TAB replies | medium | Pause screen lists every Ep1 control; title moved below the to-do list (they overlapped) | **FIXED** (screenshot) |
| 6 | **CAMERA SHAKE off did not reduce head bob** | Settings | The accessibility option did half its job | medium | OFF also calms the head bob to 30% | **FIXED** (test) |
| 7 | Settings without any explanation (sensitivity, volume, retro, fullscreen, shake) | Settings | Players don't know `[` `]`, M, F11 exist | low | One-line help for each | **FIXED** |
| 8 | Footsteps: same loudness every step | Walking | Sounds mechanical | low | Each step 82-100% volume at random | **FIXED** |
| 9 | Only one volume slider (no separate music / effects) | Settings | Players who want quieter music must lower everything | low | New sliders = a new feature: see IDEAS_FOR_LATER | not changed |
| 10 | Q on the pause screen quits **without asking**; in Ep2 Q is also the camera key | Both pause screens | Easy to lose progress since the last checkpoint by habit | medium | A "press Q again" confirm - design question | not changed (question) |
| 11 | The menu works with keyboard only (a mouse click selects, but the mouse cannot move the highlight) | Menu | Mouse users try to click items | low | Mouse hover/click would be new input code: IDEAS_FOR_LATER | not changed |
| 12 | Ep2 pause screen shows only the tool keys, not movement | Ep2 pause | Minor | low | Same as #5 | **FIXED** |
| 13 | Night 2 can stack three scary beats if you rush (figure -> text -> TV doorway) | Ep1 night 2 | Pacing | low | Design: leave, flagged in HANDOFF 2.14 | not changed (design) |
| 14 | Entrance/kitchen run 64-67 FPS at 720p; at 1080p fullscreen this is ~45-55 on MEDIUM | Ep1 house | Below 60 on the user's real screen | medium | Already MEDIUM renders at 75%; the NVIDIA GPU setting is the real fix | not changed (see "check by hand") |
| 15 | Settings change "quality" only applies MSAA on the next start (it says nothing) | Settings | Small surprise | low | Note in QUALITY text | not changed |

## Things checked that were fine
- No GL errors with `FORGOTTEN_GL_DEBUG=1` (menu, gas station, house rooms, Ep2 start).
- No frame hitches in the real loop: worst frame 28.7 ms once, p95 12-18 ms (night 1 yard, night 4
  hall and storm, night 6 kitchen, night 7 upstairs).
- Minimized window: rendering is skipped (no crash). Save files are written safely (temp file + rename)
  and a broken save file falls back to defaults. No sound device: the game runs silently.
- Mute (M) works in every state including the arcade and the drive. Pausing stops the clock, timers,
  AI and phone texts; the loops fade out.
- Episode 1 story text: see HANDOFF 2.14 (story-consistency review, same day).

## FPS before / after (1280x720 window, MEDIUM, retro off, render only)
| Place | Before | After |
|---|---|---|
| Gas station (start of the prologue) | 24.0 | 60.7 (72 in the profiler run) |
| Ep1 entrance | 64.0 | 67.1 |
| Ep1 kitchen | 66.9 | 65.3 |
| Ep1 guest room | 71.0 | 77.9 |
| Ep1 living room | 72.3 | 72.5 |
| Ep1 yard | 79.5 | 79.5 |
| Ep2 start (grounds) | 108.4 | 116.4 |
(Differences of a few FPS in the house are run-to-run noise; only the gas station changed.)

## Design questions for the user
1. Should Q on the pause screen ask "press Q again to quit"? (It would stop accidental quits.)
2. Do you want separate MUSIC and EFFECTS volume sliders? (Small, but it is a new setting.)
3. Night 2 pacing (see #13) - leave it, or make the TV-doorway sighting wait a minute after the figure?

## Check by hand (needs your real screen, mouse and speakers)
- Alt-tab out while being chased in Ep1 night 7: the game should be paused when you come back, and
  the view must not jump.
- Press F11 twice, then open SETTINGS: FULLSCREEN should show the real state.
- SETTINGS: walk down the list with S. Every row, BACK and the help box on the right must be readable.
- The gas station in fullscreen: press F3. It should now be about as smooth as the house.
- CAMERA SHAKE OFF, then walk and run: the head should barely bob.
- Listen to footsteps on wood and gravel: they should vary a little, never too quiet.
