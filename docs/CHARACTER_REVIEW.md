# Character review

The quality gate from the brief (section 12): every character is rendered in firelight, moonlight,
flashlight and dawn, from close, mid and far, and judged honestly here before it is used.

## Phase 0 - art-direction test (2026-12-08)

**Character used:** the existing placeholder mannequin from Episode 1 (Universal Animation Library
body, `game/characters.py`, outfit "orderly", ~13.7k triangles, 53 bones, "torch" pose).
It has no face, hair or clothing detail. It is only a stand-in so both looks can be compared on the
same body in the same scene; it will **not** ship as Omar, Tessa or Pryce.

**Scene:** the benchmark campsite at night, High tier. He faces the fire (the key light); moon from
behind; the flashlight shot is taken from the dark side with the fire behind him.

Images (`docs/phase0/art/`):
- `compare_all_shots.png` - both looks side by side: close, mid, far, flashlight.
- `compare_closeup_1to1.png` - the close-up at real screen pixels (the retro look only shows its
  character at 1:1).
- the single shots: `<shot>_real.png`, `<shot>_retro.png`.

### Look A - realistic-stylized

Full resolution (scaled by tier), soft shadows, SSAO, bloom, god rays, film grain, ACES tonemap.
- + Firelight on skin and the ground looks warm and believable; the far and mid shots already
  read as "a person at a campfire in a dark forest".
- + Scales to the tiers (Medium/Low drop resolution and effects, same art).
- - Exposes every weakness of a model: at close range the blank mannequin face looks like a shop
  dummy. This look needs real faces, eyes, hair and cloth (brief section 12, steps 1-6) to work up
  close.
- Cost: High 59 FPS, Medium 111 FPS (see `PHASE0_BENCHMARK.md`).

### Look B - retro low-resolution

The scene drawn at 240 lines, vertices snapped to the pixel grid, 4x4 ordered dither, sharp
(nearest) upscale, fewer post effects.
- + Hides model and texture limits: the same blank face reads as "shadowed face" instead of
  "mannequin"; strongly horror (PS1-era games like it are a known style).
- + Cheapest by far: 137 FPS at High settings.
- - Fine detail is lost (small props, text on objects, facial expressions), and the brief's
  "AAA feel" pillar - dense believable environments, cinematic lighting - is weaker.
- - Players who dislike pixel art may read it as low-budget rather than stylised.

### Recommendation: Look A (realistic-stylized), with retro as a settings option

Why:
1. The brief's pillar is a big-studio feel: strong lighting, dense believable environments,
   cinematic moments. Look A carries that; the screenshots show the lighting is already there.
2. The benchmark shows Look A fits the performance targets with a big margin.
3. The retro look costs almost nothing to keep as a menu option ("Retro filter" - Episode 1 already
   has a VHS setting), so players who prefer it lose nothing.

The honest risk: Look A only works if the human characters reach the quality gate. If the test
character (next step) cannot reach it with free assets, the fallback is the brief's own rule -
change the shot (silhouette, backlight, partial cover) - or switching the default to Look B.

## Phase 1 - the slice's cast on the placeholder body (2026-12-08)

The slice needs Pryce, Omar and Tessa on screen now, so they wear new painted outfits on the same
placeholder mannequin: Pryce in a plaid flannel shirt and a cap with grey stubble; Omar in a dark red
hoodie with a beard; Tessa in a green parka. The shots are in `docs/phase1/shots/`.

Verdict: **they FAIL the quality gate close up** and pass only at mid and far range or in silhouette.
- Far and mid (`site_dusk`, `cabin_porch`, `camp_from_road`): they read as people, and the outfits
  tell the three apart.
- Close (`pryce_visit`): blank pale faces with no eyes, and a box for a cap. In the retro look
  (`pryce_visit_retro_medium`) it reads as "a shadowed face", which is better but still not good.
- Tessa: no hair (the auburn hair is only a tint on the scalp) and a male body. This is not acceptable
  for release.
- Where it matters most, the slice works around this by the brief's own rule, *change the shot*:
  - The stalk shows only a lantern in the trees.
  - The final scare is a shadow on the tent fabric (`tent_zip_high`).
  - The visit is the one close-up of a character, and it is the weakest shot in the slice.

Next, waiting on your approval to download: try Quaternius CC0 rigged characters (glb) as the real
test character, then put it through the gate (four lightings × three distances) before making the rest.

### What I need from you for the real test character

Nothing yet. After you choose the engine path and the look, the next step tries routes that need
no extra software first (CC0 rigged .glb characters from Quaternius/Kenney/OpenGameArt). Only if
they fail the gate will I ask you to install MakeHuman or Blender, or to do Mixamo steps, with
exact numbered instructions.
