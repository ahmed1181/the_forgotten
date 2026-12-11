# PROGRESS - Episode 3 "THE LAST CAMPFIRE"

Brief: `CAMPFIRE_PRODUCTION_BRIEF.md`. This file is the running log: what is done, what is next, what is blocked, and open questions.

## New story (2026-12-10) - DONE

`EPISODE3_STORY_BIBLE.md` replaces the old Episode 3 story. Details, file list and what differs from the bible: `EP3_PROGRESS.md`.

## Tessa + Pryce + interaction highlight (2026-12-08) - DONE

- Tessa and Pryce: your Renderpeople models, with clips retargeted from Omar's files (`docs/characters/`).
- Interaction highlight, Q hint pulse, objective counter, setting (off/subtle/strong). See CHANGELOG.
- Screenshots on/off in moon/fire/flashlight: `docs/highlight/sheet_off_on.png`.
- FPS 720p: Low 129, Medium 77, High 51, Ultra 41 (budgets 120/60/40/30). Glow pass: 0.14 ms worst case.

Not done / open:
- Tessa's crying and Pryce's rifle/attack clips are imported but the story does not use them (story unchanged).
- Quest says 4 branches; 7 exist (any 4). Say if you want exactly 4 - that removes 3 from the level.

## Asset pass (2026-12-08) - DONE (parts 1 and 2)

Brief: `ASSET_SHOPPING_PROMPT.md`. Backup: `Desktop\backup_before_assets`.

Done:
- The "walk to site 4" soft-lock is fixed (BUG-020), with tests.
- Omar uses your model and animations (`docs/characters/omar/`). You confirmed the licence on 2026-12-08.
- New dome and ridge tents with doors, interiors, lanterns, guy lines, sway
  (`docs/asset_pass/tents_before_after.png`).
- Part 2: all 22 CC0 downloads, approved with your "go", were checked and put in the game:
  - props: stool, hatchet, lighter, first-aid box, bucket, ferns, bushes, mossy rocks, fallen log,
    stump, and the torch in your hand;
  - ground: an ash ring round the pit and damp sand on the lake shore;
  - the cabin's board walls and a real star sky;
  - 5 sounds: tent flapping, light wind on the tents, crickets, lantern hiss, sleeping-bag rustle.
  - Shots: `docs/asset_pass/after/a*.png` (`py tools/asset_shot.py`).
- Tests: `tests/test_asset_pass.py` (5).
- FPS at 720p is lower than after part 1 but still within every budget:

  | Tier | After part 1 | Now | Budget |
  |------|--------------|-----|--------|
  | Low | 148 | 136 | 120 |
  | Medium | 87 | 78 | 60 |
  | High | 59 | 53 | 40 |
  | Ultra | 45 | 41 | 30 |

Still weak / not done:
- The outhouse is still a box.
- The lighter is not held in your hand when you light the fire.
- The fallen log reads very dark at night.
- The sand only shows on gentle shores; the bank nearest the camp is steep rock.

Blocked / waiting for you: nothing.

Next: the tent pitching stages (BUG-014).

## Forest pass (2026-12-08) - DONE, waiting for your review

You said "ok apply it", so `FOREST_GRAPHICS_PROMPT.md` is done. The backup is in `Desktop\backup_before_forest_pass`.

- The trees and the ground are rebuilt.
  - Details: `docs/FOREST_PASS.md`.
  - Before/after: `docs/forest_pass/before_after_high.png`.
  - Changelog: `docs/CHANGELOG_EP3.md`.
- Every FPS budget is met at 720p on the UHD 630. Low 127/120, Medium 64/60, High 41/40, Ultra 32/30.
- Other checks:
  - The canary passes 20/20.
  - The world builds in 2.3–2.5 s (budget 3 s).
  - `update()` takes 0.31 ms (budget 1 ms).
- Tests:
  - New: `tests/test_forest.py`, 11 tests.
  - The road surface check in `tests/test_campfire.py` now looks at a wheel track, because the middle of the road is now a grass strip.
- Downloads: 5 Poly Haven CC0 ground textures, credited in `assets/CREDITS.md`. The Poly Haven tree models were rejected (7.8 M and 17 M triangles), so the trees are procedural.
- Limits:
  - High and Ultra now render at a lower internal scale (0.76 and 0.80).
  - Needle cards look flat right up close.
  - Far impostors look the same from every side.

Next, after your review: the test character through the quality gate (when you hand the characters over), then Phase 2 of the brief.

## Phase 1 - Vertical slice (2026-12-08) - DONE, waiting for your review ("show me before going wider")

Decisions you made:
- (a) Keep Python + OpenGL.
- Realistic-stylized is the main look; retro is an option.

Done:
- Backup: `Desktop\backup_before_phase1`.
- Episode 3 is playable from the menu: the first night at Lake Wren, about 10-15 minutes, start to end card. The beats are listed in `docs/CHANGELOG_EP3.md`.
- Its own outdoor engine in `game/campfire/`, built from the Phase 0 benchmark. It follows the BUG-001 rule, and the driver canary passes 20/20.
- FPS at 720p on the UHD 630:

  | Tier | FPS | Target |
  |---|---|---|
  | Low | 196 | 60 |
  | Medium | 102 | 40 |
  | Medium + retro | 148 | – |
  | High | 57 | – |
  | Ultra | 45 | – |

- Screenshots: `docs/phase1/shots/`, 12 scenes at High, plus Medium and retro comparisons. I reviewed them myself and fixed 7 visual and logic bugs (BUG-005 to BUG-011).
- Tests: `tests/test_campfire.py` (9 tests; the whole night is played by script). The full suite still passes, including Episodes 1 and 2.
- Docs:
  - `README.md` has an Episode 3 section.
  - `docs/CHANGELOG_EP3.md`, `docs/BUGS.md`, `docs/CHARACTER_REVIEW.md` and `CLAUDE.md` section 21 are updated.

Not good enough yet (honest):
1. **Characters fail the close-up quality gate** (BUG-013): blank faces, and Tessa has no hair. The slice hides this with silhouettes and distance, except during Pryce's visit.
2. ~~Sounds are procedural placeholders~~. Done in Phase 1.1: real CC0 recordings.
3. The half-pitched tent is just a shorter tent (BUG-014).
4. No music yet. That belongs to Phase 6 in the brief.

Update 2026-12-08 (Phase 1.1): the sounds are no longer placeholders. All 20 are real CC0 Freesound
recordings. The fire pit and kindling are Poly Haven models. See `docs/CHANGELOG_EP3.md`.

Waiting on you: **the characters.** You said you will download characters with animations yourself.
Put them in `assets/_incoming/characters/<name>/`. What I need:
- File type: `.glb` with the skeleton and the animations inside. The asset rules allow png/jpg/wav/ogg/obj/glb/ttf, so FBX files need a "may I accept FBX?" from you first.
- Source: from the allowed sources (Quaternius CC0 is ideal), or Mixamo once you have confirmed its licence.
- The licence or readme file, and the page URL, so I can credit it.
- Clips: idle, walk, run, crouch walk, sit, talk, look around / fear idle, pick up. Nice to have: sneak, turn, point, hurt.
- At least one man (Pryce, Omar) and one woman (Tessa, Leah's hands later).

Once they arrive I will run the safety check (`tools/check_zip.py` for archives), import one test character, and put it through the quality gate (four lightings × three distances). Then I'll show you before doing the rest.

Your feedback (2026-12-08): "the graphics for the trees and the ground are too bad". The fix is
written up as a brief in `FOREST_GRAPHICS_PROMPT.md`: a full trees + ground pass with fixed before/after
views, FPS budgets and a done checklist. (Done - see "Forest pass" at the top.)

Next, after your review: Phase 2 of the brief (the full world and tools), and the test character through the gate.

## Phase 0 - Technology benchmark and art direction (2026-12-08) - DONE

- Benchmark scene in `tools/bench/`. Measured on the UHD 630 at 720p: Low 164 FPS, Medium 111 FPS. Report: `docs/PHASE0_BENCHMARK.md`.
- Found and fixed the Intel driver bug BUG-001, with a self-test.
- Art-direction test: `docs/CHARACTER_REVIEW.md`, images in `docs/phase0/art/`.
- Tests: `tests/test_phase0_bench.py` (14 tests).
- Your decisions: (a) keep the stack, and realistic-stylized with retro as an option.
