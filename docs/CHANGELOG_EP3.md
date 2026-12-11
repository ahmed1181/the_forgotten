# Changelog - Episode 3 "THE LAST CAMPFIRE"

## Tessa, Pryce and the interaction highlight (2026-12-08)

Backup: `Desktop\backup_before_highlight`.

- **Tessa and Pryce are real people now**: Renderpeople Sophia and Eric, with Mixamo animations
  (`docs/characters/tessa/`, `docs/characters/pryce/`). Both use the new "Standing W_Briefcase Idle" as
  their idle. The walk, sit, run and other clips you sent were Omar's files (made for his skeleton), so the
  importer now **retargets** clips onto another skeleton. Tessa's file was Z-up and came out lying flat;
  fixed (BUG-022). Pryce also has rifle-aim, rifle-walk and attack clips, Tessa a crying clip (ready, not
  used by the story yet).
- **Interaction highlight**: what you look at (and can use) glows softly at its edges - a cool-white rim
  tinted by the light around it, added on top of the texture, fading in over 0.3 s and breathing slowly. In
  firelight or the flashlight it eases off so the object keeps its own colour. Prompts read `[E] Pick up
  branch`, `[HOLD E] Pitch the tent`.
- **Q = hint**: objective items within 15 m glow for 3 s, also through trees and darkness; 20 s
  cooldown (a small bar under the counter).
- **Counter**: "Dry branches 2/4" under the objective.
- **Setting**: SETTINGS > HIGHLIGHT USABLE THINGS - off / subtle (default) / strong. Saved.
- **Data**: `INTERACTABLES` and `OBJECTIVES` in `game/campfire/layout.py` say what can glow and what
  counts; `level.glow_boxes` says which campground pieces light up.
- **Findability check** (`game/campfire/findable.py`): every item is clear of geometry, above the ground
  and within reach of walkable ground. Nothing had to be moved. 7 branches exist; the quest needs 4.
- Cost: 0.14 ms a frame in the worst case (all 7 branches pulsing + the woodpile), medium 720p.
- Tests: `tests/test_highlight.py` (12), `tests/test_characters_ep3.py` now checks all three people.

## Asset pass, part 2 - the 22 CC0 downloads (2026-12-08)

You said "go", so all 22 CC0 downloads in `docs/ASSET_PLAN.md` were fetched (Poly Haven and Freesound). Each one's licence was checked again, and all are credited in `assets/CREDITS.md`. Shots of the results are in `docs/asset_pass/after/a*.png`.

- **Props round the camp:**
  - a folding stool at Tessa's tent;
  - a hatchet by the kindling;
  - a lighter and a first-aid box on the table;
  - a bucket by the pit;
  - ferns and bushes at the camp edge;
  - a mossy rock cluster you can't walk through;
  - a fallen log by the path;
  - a second stump at site 3.

  Each prop is skipped if its file is missing.
- **Ground decals:**
  - ash and charcoal round the fire pit;
  - damp sand along the gentle lake shores, darker at the waterline.

  Their edges are torn by noise so they blend into the ground (prop kinds 27 and 28).
- **The cabin** has weathered board walls (`ep3_logwall`).
- **The sky** shows a real photo of a clear night sky with the Milky Way (`ep3_stars`). It fades out at dusk and dawn. Without the file the sky falls back to procedural stars.
- **The flashlight** is a real camping torch in your right hand, and it follows the beam.
- **Sounds:** tent cloth flapping inside your tent, light wind on the tents nearby, night crickets, the hiss of Pryce's lantern, and the sleeping-bag rustle.
- **Licence:** Omar's Renderpeople and Mixamo licence was confirmed by you.
- **Speed:** FPS dropped about 8%, but every tier is still within budget. Low 136, Medium 78, High 53, Ultra 41.
- **Tests:** `tests/test_asset_pass.py`.

## Asset pass, part 1 - walk fix, Omar, real tents (2026-12-08)

Brief: `ASSET_SHOPPING_PROMPT.md`. Backup: `Desktop\backup_before_assets`. Before/after: `docs/asset_pass/`.

- **Fixed: the game got stuck at "Walk down the road to site 4"** (BUG-020). Omar could not reach his last
  step (a seat log was in the way), and the story waited for him forever. Friends now give up a step they
  cannot reach, and the scene moves on 6 s after you arrive anyway.
- **Omar is a real person now**: your Renderpeople model with 12 Mixamo animations (idle, walk, run,
  crouch, sit, look around, terrified, hit, death, point, lift). New tools read the FBX files directly
  (`tools/fbx.py`, `tools/import_fbx_character.py omar` -> `assets/models/characters/omar/omar.glb`).
  The renderer draws textured, skinned models (up to 128 bones). Gate shots: `docs/characters/omar/`.
  Without the files (or with FORGOTTEN_NO_MODELS=1) he is the mannequin again.
- **New tents** (`game/campfire/tents.py`): a dome tent (crossing bent poles, rainfly with a vestibule, pale
  inner tent, zip door as its own mesh, zipper tape, guy lines, stakes) and a canvas ridge tent (sagging
  roof, two poles, door halves). Inside: groundsheet, mat, quilted sleeping bag, pack, hanging lantern.
  Seams, ripstop/canvas patterns, mud at the hem, wind sway, wet and dew looks, light through the cloth.
- **The tents live with the story**: doors are rolled open by day; at bedtime the friends zip up and read
  by lantern for a while (their tents glow); you lie inside with the door open a slit, and during the scare
  the zip opens from outside.
- Docs: `docs/ASSET_INVENTORY.md` (everything visible or audible, rated), `docs/ASSET_PLAN.md` (22 CC0
  downloads waiting for your "go").
- Tools: `tools/tent_shot.py` (tent before/after views), `tools/character_shot.py` (character gate shots).
  Probes no longer read your own settings (BUG-021).
- FPS (720p, UHD 630) with Omar and the tents: Low 148 / Medium 87 / High 59 / Ultra 45 (budgets 120/60/40/30).

## Forest pass - trees and ground (2026-12-08)

You said the trees and the ground looked bad. This pass rebuilds both. The full write-up is in `docs/FOREST_PASS.md`, and a before/after sheet is in `docs/forest_pass/before_after_high.png`. Backup: `Desktop\backup_before_forest_pass`.

- **Trees**
  - The forest is about 4x denser, grown from a density map, so you get thick stands, glades and forest edges. Ages are mixed: saplings, young, mature and old trees, plus dead snags.
  - There are 4 procedural conifer variants. Each has a trunk with a root flare, a dark inner core, and whorls of needle-spray cards.
  - Every tree gets its own hue, light through the needles, and wind.
  - Distant trees are impostors, baked at load from the real trees.
  - LOD changes cross-fade with a dither instead of popping.
  - Shadows come from the per-variant tree meshes.
- **Ground**
  - The ground uses 6 Poly Haven CC0 materials: grass, needles, mud, mossy rock, gravel and dirt.
  - A splat map baked at load decides which material goes where. Needles sit under the trees, grass in the open, gravel on the road and the lot, trampled dirt on paths and round the fires, mud at the shore and in hollows, rock on slopes.
  - The road has a patchy grass strip down the middle and two wheel ruts.
  - The ground is covered with grass tufts, ferns, bracken, bushes, reeds, needle and twig debris, fallen branches and pebbles.
  - Mild hummocks are added to the terrain.
- **Footsteps** read the same splat map the shader draws, plus the same road detail, so what you hear is what you see. A new footstep sound covers `dirt`.
- **Fog/light:** the grey frost wash is gone, and there is no frost under the trees.
- **Speed** at 720p on the UHD 630: Low 127, Medium 64, High 41, Ultra 32 FPS. All four meet their budgets.
  - The main gains came from a depth pre-pass for the vegetation and a cheaper terrain shader.
  - The render scales are lower than before, so High and Ultra are a bit softer.
- **Tests:** a new `tests/test_forest.py` (11 tests) covers the 30-point footstep/shader agreement, the road formula, splat rules, generators, LOD bands, cell lookups, running without textures or models, and every tier plus retro.
- Generated textures are cached in `assets/_cache/` (rebuilt automatically when the generator code changes).

## Phase 1.1 - real sounds and campsite props (2026-12-08)

You approved the downloads. Every file is CC0 and listed in `assets/CREDITS.md`.

- **20 real sounds from Freesound** replace all the Episode 3 stand-ins: fire crackle and roar, match, ignition, the tent zipper, nylon rustle, twig snap, owl, lake, footsteps (leaves, gravel, grass, mud, forest floor; 4 single steps each, played in random order), log drop, pen, the lantern creak, night woods, evening birds, and a low hit for the last scare.
  - `tools/fetch_freesound.py` (EP3_SOUNDS) checks each sound's page for CC0 before downloading.
  - `tools/import_assets.py` (EP3_CUTS) cuts, loops and levels them. Single-step cutting now respects `start`/`end`.
  - The procedural versions stay as fallbacks.
- **Props from Poly Haven:**
  - Your fire pit is now Poly Haven's `stone_fire_pit`; the procedural stone ring stays as a fallback and at site 3.
  - The kindling is `dry_branches_medium_01`, newly downloaded and imported with `tools/import_polyhaven.py`.
  - An enamel pot sits by the fire, and after his visit Pryce's thermos is left on your log.
  - All are already-installed CC0 props except the branches.
- Fixed: the burning logs were placed for the old ring. They now sit on the pit floor; from seat height the flames hide them.
- FPS unchanged: Medium 100, High 58 at 720p.

## Phase 1 - the vertical slice (2026-12-08)

Backup before the phase: `Desktop\backup_before_phase1`.

Added
- `game/campfire/`, Episode 3's own outdoor engine, built from the Phase 0 benchmark code. Episodes 1 and 2 are untouched.
  - `layout.py`: data.
  - `terrain.py`: the heightfield, with flattened pads, a graded road, paths, surfaces and a noise value per surface.
  - `level.py`: the campground, built from boxes and props: the host cabin with porch, lit windows and rocking chair; the woodpile; the gate, sign and trail register; the outhouse; site 3; site 4 (fire ring, seat logs, tents, picnic table); the parking lot and your car.
  - `world.py`: collision, line of sight and the surface underfoot.
  - `render.py` and `glsl.py`: the renderer, which adds dusk, four extra point lights, fabric that glows when lit from behind and shows a figure's shadow, lantern halos in the fog, and Poly Haven / car models.
  - `glkit.py`: the GL helpers.
  - `player.py`: walk, run with stamina, crouch, strides and noise.
  - `pryce.py`: the host, scripted and stalking.
  - `slice.py`: the story controller.
  - `hud.py`: the HUD and the register page.
- The story, beat by beat: arrive → greet Pryce (with a choice) → the register (R looks closer: every "checked out" line is in one neat hand) → walk to site 4 → pitch the tent (three held stages) → kindling (4 of 7 sticks) → build and light the fire (the first match blows out) → sit: the lake's legend and a choice → Pryce visits with a lantern and a thermos → the fire burns low → fetch wood from his cabin → the stalk on the way back → feed the fire → sleep → inside the tent: an owl, footsteps in the leaves, a lantern at the door, his shadow on the fabric, silence, the zipper → the end card with stats. All text is in `game/episodes/campfire_story.py`.
- The stalk: Pryce keeps 18–30 m away, behind real tree trunks, with his lantern lit (you always get a cue).
  - Look at him for 0.5 s and he freezes.
  - Put your flashlight on him and he ducks behind a trunk and the lantern goes out.
  - He snaps twigs; you hear them panned, and captions say which side.
  - He never comes within 11 m of a burning fire.
  - The insects go quiet while he is near.
- Sound: 20 new sound names, all procedurally generated until real files are approved.
  - Fire crackle and roar, match, ignition, zipper, tent rustle, twig snap, owl, lake, footsteps on leaves/gravel/grass/needles/mud, wood drop, pen, lantern creak, two ambience beds, a low sting.
  - Panned one-shots via `Audio.play_at`.
- Settings:
  - QUALITY gains "ultra".
  - New: EP3 RETRO LOOK, SCARE INTENSITY (full / reduced / off).
- Menu: Episode 3 is playable. CONTINUE resumes from three checkpoints: after the register, after lighting the fire, and the wood fetch.
- Characters: outfits for Pryce (flannel plaid, cap, stubble), Omar and Tessa. New clips: walk_formal, talk, sit_talk, sit_enter, pickup.
- Tools: `tools/campfire_shot.py` (screenshots, FPS per tier, driver canary).
- Tests: `tests/test_campfire.py` (9 tests).
  - The whole first night is played by script, start to end card.
  - Also covered: checkpoints and pause, every tier plus retro and the overlays, scare intensity "off", the menu entry and settings, and sound fallbacks.

Measured (Intel UHD 630, 1280x720, a walk through the camp at night with the fire lit):

| Tier | Average FPS | 95th-percentile frame |
|---|---|---|
| Low | 196 | 6.7 ms |
| Medium | 102 | 13.3 ms |
| Medium + retro | 148 | 8.1 ms |
| High | 57 | 25.0 ms |
| Ultra | 45 | 29.8 ms |

- Game logic takes 0.2–0.25 ms per frame; the GPU is the limit.
- Driver canary: 20/20.

Fixed: BUG-005 to BUG-012 (see `docs/BUGS.md`).

Known limits (honest):
- The characters are still the mannequin body with painted clothes: blank faces, and Tessa has no hair. See BUG-013 and `docs/CHARACTER_REVIEW.md`. The final scare is built on a silhouette, so it works anyway.
- The sounds are procedural placeholders.
- The half-pitched tent is just a shorter tent (BUG-014).
