# H1 "The Last House on My Route": state at hand-over (Dec 21 2026)

Bodycam Files horror. 44.2 s, 30 fps, frames 1–1326, a hard cut to the van at frame 1117 (`QA_CUTS`).

## Files
| What | Where | In git? |
|---|---|---|
| Final scene | `scenes/h1_final.py` (builds on `h1_bodycam_v1.py` / `_v2.py`, blockout v3 approved) | yes |
| Modeller set | `library/h1/H1_LastHouse.blend`, notes `HANDOFF_H1.md`, `ARTIST_NOTES_H1.md` | yes |
| Mix (clicks softened) | `assets/h1/mix_dc.wav` (copy of the cloud `out/h1/mix_dc.wav`) | yes |
| Line timings | `assets/h1/lines.json`, `lines_60s.json` | yes |
| Stills composer | `tools/h1_compose_stills.py` (`--src DIR --suffix S --name N`) | yes |
| Grip search | `tools/h1_grip_search.py` | yes |
| Owner's Cycles file | `%USERPROFILE%\Downloads\H1_final_cycles.blend` (frames → `Downloads\H1_frames\`) | owner's PC |
| Cloud renders, logs, blends | `out/h1/...` | **no** (cloud only; regenerate) |

## What the scene does (main flags)
`blender -b -P scenes/h1_final.py -- [--stills 20,100,...] [--out DIR] [--scale 50] [--samples 32]
[--engine eevee|cycles] [--seconds S] [--blend PATH] [--start N --end N] [--draft]`
- `--engine cycles --blend X.blend --scale 100` saves the owner's self-contained Cycles file (`save_owner_blend`).
- `--seconds 0` = no time limit (CPU stills).
- Key functions: `lights()` (cold LED torch `TORCH=(0.74,0.86,1.0)` + `L_torch_bleed` blue bounce),
  `world()` (8×8 m AREA moon `L_moon`, `MOON_W=1500`; a SUN moon does nothing in EEVEE because the world volume
  absorbs it), `cues()`, `hold_plan()` (sheet pinched at a corner, rides `hand.R`, fingers held at the f700 pose,
  6-frame eases), `seat_on()` (bread rests on plates; single-user meshes first), `to_cycles()`.
- QA lists in the scene: `QA_POV`, `QA_CUTS`, `QA_SHOW`, `QA_AMBIENT`, `QA_MOVERS`, `QA_SOLIDS`, `QA_CONTACT`.
- Last QA: 0 FAILs (`qa_final7.log` in the cloud).

## Review history on the Video review page
- Styleframes v1 → rmxvq7rrn (205, 1215, 1300 fixed) → rmxvtav6u (1215, 1300 approved) → rmxvtv347 (700 grip fixed,
  owner "works").
- Latest load: "H1 final v1" video (the owner's Cycles render v1.mp4 + bodycam HUD/captions via toonreel.bodycam with meta_v3, temporal blur off because the render already has motion blur). Before that: "H1 styleframes Cycles v1".
  Not yet reviewed by the owner. **1300 (the plate in the van) reads very dark**: offered to brighten it.

## Rendering status on the owner's PC
- The owner rendered `H1_final_cycles.blend` from frame 594 (`-s 594 -a`); some frames were missing or 0 KB.
- Fix: `tools/render_missing.py` (sent to the owner), run with
  `blender.exe -b "...\H1_final_cycles.blend" -P "...\render_missing.py" [-- start end]`. It re-renders missing,
  < 1 KB, non-PNG or cut-off (no IEND) frames, using the file's Cycles settings. Tested here on a dummy scene only.
- Then: check frames (`python -m toonreel.qa --frames %USERPROFILE%\Downloads\H1_frames`), compose the bodycam
  overlay pass (`toonreel/bodycam.py` / `found_footage.py`, as used for the blockout comps), mux `mix_dc.wav`,
  encode 1080×1920 H.264, load on Video review.

## Open items
- Owner verdict on Cycles stills (and whether to brighten 1300).
- If frames come out grainy (hazy door / van window shots), raise `CYCLES_SECONDS` to ~30 and re-save the blend.
- If frames keep coming out 0 KB, find out why (crash / interrupt while saving).
- Modeller issues and audio cue fixes were pending but messaging those sessions was blocked from the cloud
  (`elevated_session_untrusted_device`); that's the owner's call.
- Pond #27 is paused at blockout v7 awaiting the owner's camera verdict.

## Deliverables (Dec 21)
- `out/h1/final/H1_final_v1.mp4`: the owner's Cycles render (`v1.mp4`) + bodycam HUD and captions; on Video review.
  Known nit: "I didn't go down." lingers ~0.35 s past the cut (offered to end it at the cut).
- `out/h1/final/H1_final_v2.mp4`: same without the HOOK/BUILD beat chips (owner, Dec 22). Chips are off by default in
  `toonreel/bodycam.py`; a blockout comp can opt in with `"beat_chips": true` in its meta.
- `out/h1/final/H1_thumbnail.jpg`: **approved** by the owner ("Keep this one"). Made by `tools/h1_thumbnail.py`
  from frame 718 (plan in hand over the hatch, "THIS HOUSE HAS NO BASEMENT", red ring on the stove below,
  "SO WHO'S DOWN THERE?", REC/BODYCAM HUD, Anton font). Reuse this layout for future Bodycam Files covers.

## Status: UPLOADED (Dec 21)
The owner uploaded H1 v1. ScriptWriter briefly sent an "H1 v2" rewrite, then withdrew it: H1 is done, its board page
is marked 🟢 uploaded. The harder-hitting hook rules went into the next episode instead:

## Next: H2 "Forty-One Lights" (ScriptWriter board page p55, e1020–e1041; pre-approved)
15 beats, ~60 s, C29 body-action camera, BODYCAM 02, 03:12 AM. Reuses the 10 s bodycam test
(`scenes/horror_pov.py`: tiled flooded service tunnel, strip lights). New: cold open on a newer 41st light buzzing
over black water with a still figure far under it, then a HUD rewind to 02:58 AM and a red alarm panel; stencilled
10/20/30/40 at every tenth light; warm steaming water; a door with warm light under it and a tall thin man facing it
whose feet stop our ripples dead (he stands ON the water); lights dying one by one behind us, then a tilted run past
the stencils; ending in a quiet home kitchen where a laptop plays this footage, the paused frame shows him facing
the lens, the screen goes dark and its reflection shows him behind the narrator. Cut, one sting.
Needs: the full sheet from the board, Audio's VO/mix (owner pastes Audio's copy), then a blockout (stage 1).
