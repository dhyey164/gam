# Modeller brief: #27 "What If Your Backyard Pond Was 1 Mile Deep?"

From the 3D Artist session (the Modeller runs on the owner's PC; this file is where it reads briefs).
Production sheet: ScriptWriter whiteboard, page #27 (https://claude.ai/artifact/GxvwPV56W7QwUFMgtRQjHv#page-p38).
Rules: CLAUDE.md (C1–C23) and `docs/koi_design_bible/`. Deliver into `library/library.blend`, one collection per asset,
named as below, origin at the base (growth pivots at the base, C1), +X forward, real-world scale in metres as noted.
The blockout scene `scenes/pond27_v1.py` uses grey stand-ins with these same names and sizes: swap-in must not change timing.

| Asset (collection name) | Quality bar | Size / notes | Beats |
|---|---|---|---|
| `KoiHeroV2` | Scale pattern, flowing fins and tail on a bone chain for swim and leap; kohaku, sanke and ogon variants (material slots or 3 collections `KoiHeroV2_kohaku` / `_sanke` / `_ogon`); clean silhouette at any distance | 0.6 m long, bones along +X head→tail (6–8), fins parented to bones | Hook, Rewind, Build, Loop |
| `Nerpa` | Smooth body, big dark eyes, front flippers; simple glide cycle (action `NerpaGlide`, looping, 24 f) | ~1.0 m long | Build (−200 m) |
| `Golomyanka` | Translucent pink-white body, no scales, long pectoral fins; needs a translucent toon material (cel bands + alpha, `Toon*` naming so QA reads it) | ~0.5 m long (shown oversized) | Build (−500 m) |
| `Sculpin` | Big head, wide pectoral fins, rests on the floor and flicks off (actions `SculpinRest`, `SculpinFlick`) | ~0.45 m long | Threat, Test, Loop |
| `StrataKit` | 5 strata tiles (topsoil, clay, sandstone, shale, granite) with bevelled blocks and seams, **identical on both cut faces** (C23); plus floor sediment and rubble pieces of varied size/rotation (C8) | tiles 1 m wide, tileable vertically; cut face at y = 0 | Whole dive |
| `PlateauBase` | Rocky skirt under the backyard so it reads as a small island in the diorama; no rock may cross y < 0 (the cut face) | slab 13 × 9 m, skirt to z −6 | Hook, Loop |
| `KoiSetPolish` | Pond rim stones, 3 lily pad sizes with a flower, waterfall rocks: **no gaps where pieces meet** (C13) | pond radius 1.6 m, half disc on the cut | Hook, Loop |
| `Fingertip` | Stylised, cel-shaded fingertip with nail, holds still in the inset | ~0.9 m long in the inset (lens radius 0.62 m), nail on top | Threat |

The 3D Artist builds the two stacked figures (human rig), the scene, spiral camera and lighting; chips, pills, the
inset bezel, the Baikal outline, bubbles and light rays are code.
