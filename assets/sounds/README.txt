SOUND FILES FOR THE FORGOTTEN
=============================
Put your sound files in this folder, run the game, and read the first lines printed in the
console: it tells you how many were loaded and lists any file name it did not understand.
Anything you do not provide uses the built-in generated sound, so you can add files one by one.

Formats: .wav or .ogg (best), .mp3 / .flac also work. Any sample rate is fine.
Variants: add a number to get several versions that are picked at random (no immediate repeats):
    step_wood.wav   step_wood_2.wav   step_wood_3.ogg      (or step_wood1, step_wood2 ...)
Loops (menu music, ambience, chase) must be SEAMLESS loops. Keep each one under ~2 minutes
(prefer .ogg) because they are loaded into memory.
Too loud or too quiet? Change that sound's number in game/config.py -> SOUND_VOLUMES.
Check your names without starting the game:   py tools/check_sounds.py

NAME                 WHAT IT IS                                          NOTES
-------------------  --------------------------------------------------  --------------------
menu_music           title-screen music                                  loop, plays in menu
ambient_house        dark house ambience                                 loop, whole game
ambient_forest       night forest: wind, crickets, owl                   loop, fades in outside
chase_music          music while the killer chases you                   loop, Phase 3
step_wood            footstep on wooden floors                           3-4 variants, ~0.3 s
step_tile            footstep on tile (kitchen, bathroom)                3-4 variants
step_stone           footstep on concrete/stone (cellar, garage)         3-4 variants
step_dirt            footstep on dirt/grass (yard, greenhouse)           3-4 variants
step_stairs          footstep on creaky wooden stairs                    2-3 variants
door_open            door opening / creak                                2-3 variants, 1-2 s
door_close           door closing                                        1-2 variants
door_slam            door slamming (heard from far away)                 1-2 variants
door_locked          trying a locked door (rattle)                       1-2 variants
door_unlock          unlocking (key click)                               1 variant
item_pickup          picking up an item / key                            1-2 variants
flashlight_click     flashlight on/off                                   1 variant
gunshot              pistol shot                                         loud, with room echo
gun_reload           picking up bullets (magazine click)                 1 variant
gun_empty            empty pistol click                                  1 variant
swing                swinging the flashlight (whoosh)                    1-2 variants
rat_squeak           rat squeak                                          2-3 variants, short
rat_die              rat killed (squeal + thud)                          1 variant
car_part             clank of a part going back into the car             1-2 variants
engine_start         car engine cranks and starts                        ~3 s
engine_fail          engine cranks but will NOT start (intro)            ~2 s
engine_loop          engine idling                                       loop
engine_drive         engine at driving speed (blended in with the gas)   loop
tires_gravel         tyres on the gravel shoulder (intro road)           loop
horn                 truck horn on the forest road (intro)               1 variant
heal                 using a first aid kit (bandage tearing)             1 variant
paper                picking up / reading a note                         1 variant
crash                car smashing through the gate                       ~1.5 s
--- intro ---
knock                knocking on the car window (3 knocks)               ~1 s
glass_break          the car window is smashed                           ~1.5 s
fuel_pump            gas pump running                                    loop
pour                 pouring coffee                                      ~1.5 s
car_door             car door closing                                    1 variant
intro_music          music on the night road (optional)                  loop
text_blip            soft click while dialogue text types                very short, quiet
---
killer_step          heavy footstep of the killer                        Phase 3
killer_breath        killer breathing nearby                             Phase 3
killer_growl         killer growl                                        Phase 3
heartbeat            one heartbeat (lub-dub)                             plays near the killer
jumpscare            sudden sting
hit                  the killer (or a rat) hurts you
gasp                 gasp when you run out of breath while hiding
thump               distant thump in the house                          haunting event
far_steps            muffled footsteps somewhere else                    haunting event
win                  escape jingle
lose                 game-over sound

--- episode 1, the seven-night week (real CC0 recordings since 2026-12-06; built-in fallbacks remain) ---
meow                 Biscuit the cat meows                               short
purr                 the cat purring                                     loop
hiss                 the cat hisses (he is near)                         short
drip                 water dripping (night 4's leak)                     short
scratch              scratching inside a wall                            ~1.5 s
vent_breath          breathing through the heating vent                  ~2 s
creak                a floorboard creaks                                 short
latch                a latch or shutter clicking shut                    short
dog_bark             a dog barking far away                              short
camera_beep          a home camera turning on                            very short
phone_ring           the old landline ringing                            ~2 s
rain_roof            rain on the roof (night 4 storm)                    loop
notice_tick          soft tick when you notice something changed         very short
hide_amb             the close, muffled air inside a hiding place        loop
boarder_hum          a man humming behind the boarded wall               ~3 s
night_amb            crickets and wind outside                           loop
Keep a note of where each file came from and its licence in assets/CREDITS.md.
The .wav files already in this folder were made from CC0 Freesound downloads by
tools/import_assets.py (see assets/CREDITS.md). Delete one to hear the built-in sound again.
