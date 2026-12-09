# toonreel — working rules

Animated explainer shorts (Blender bpy scenes in `scenes/`, helpers in `toonreel/`, renders in `out/`).
These rules come from the owner's review notes. **Read both lists before touching a scene, and run the QA gate
before every render: preview, full, or stills batch.**

## Before any render: QA gate (mandatory)

```bash
.venv/bin/python -m toonreel.qa --scene scenes/<scene>.py --audio out/<proj>/mix.wav
```

- It must print `0 FAIL(s)`. Fix the cause; don't loosen a threshold to get green. Use `QA_ALLOW_SNAP` in the
  scene only for an intentional, art-directed snap, with a comment saying why.
- Send stills of the key beats (and the QA summary) and wait for approval before any render over ~10 min.
- Renders: start with a 50% preview (`--scale 50`). Run detached and resumable (`--start N`). Full resolution
  only when asked.
- After a render, run `--frames out/<proj>/frames50` to catch frame-to-frame pops.

## Corrections checklist (bugs the owner has caught: never ship these again)

Each one has an automated check in `toonreel/qa.py` where possible. The rest are manual checks, in italics.

| # | Correction | Check |
|---|---|---|
| C1 | **No snapping.** Nothing may jump in scale or position between frames: tree crowns swelling around their own centre, birds flying in too fast, looping particles teleporting back to the start. Growth pivots at the base or ground. Loops fade or shrink out before they wrap. | `check_snaps` |
| C2 | **No overlapping or flickering faces (z-fighting).** Coplanar faces from different objects need ≥ 5 mm of separation: road vs snow, roof snow vs roof, liner floor vs walls. | `check_zfight` |
| C3 | **No intersecting geometry.** Fish must not pass through rocks, the cave, the liner or each other. | `check_collide` |
| C4 | **The camera never enters geometry and never shows the void** below or behind the cut-away ground. | `check_camera`, `check_void` |
| C5 | **Audio: no clicks, no harsh highs, no clipping.** Peak ≤ −1 dBFS, no click transients, < 3% of energy above 6 kHz. Every SFX gets a soft attack and release. | `check_audio` |
| C6 | **Every motion must mean something.** No abstract "grow" or pop animations that don't depict a real action (e.g. turf blobs popping at the start). If soil is put back, show it being dropped or filled in. | *Manual: describe each animated element's meaning in one line before building.* |
| C7 | **Named features must read instantly.** If the narration says "fountain", "waterfall" or "filter", the viewer must recognise it in under 1 s: opaque water with a visible flow direction, foam and splash. Not a faint transparent quad. | *Manual: look at a still at the moment it's named.* |
| C8 | **Grain stays subtle** (≤ 0.015). Rocks, stones and props vary in size, rotation and shape. No obvious clones. | `export_meta` grade; *manual* |
| C9 | **Fish swim like fish:** a body wave from head to tail, banking into curved turns, speed bursts. No rigid sliding. | `toonreel/swim.py` |
| C10 | **Seasons and state changes ramp** over ≥ 6 frames, or are hidden by motion. Never a hard single-frame cut unless it is a deliberate story beat. | `check_snaps` (scale) + *manual* |

## Art direction (taste: the defaults for every new video)

- **Look:** anime cel shading (`toonreel/anime.py`). Contrasty, a cool blue-ish shadow tint, painted textures,
  light screentone, rim light, a dark navy ink outline `#141626`. Saturated but not neon. Grade: contrast 1.08,
  saturation 1.12, vignette 0.2, grain ≤ 0.015.
- **World:** a grounded, real place (a neighbourhood with houses, road, trees, hills) instead of floating islands
  or flat cloud cards. The sky is a gradient with depth.
- **Camera:** one continuous shot (no cuts) that moves through real 3D space: orbits, crane ups and downs,
  low skims across the water, top-downs, a little roll on turns, lens changes (22–40 mm). Not a 2.5D dolly that
  only pushes in and out. Motion is eased, never jerky.
- **Sound:** cheerful and warm, in a major key (I–IV–V–vi colours; no sad minor loops). Use soft instruments
  (marimba, ukulele, soft bass, light shaker). Music sits under the voice with ducking. SFX are cute and
  gentle (bubbly pops, soft thuds, a glassy tink), never harsh square or noise bursts.
  Module: `toonreel/sunny_audio.py`.
- **Voice:** ElevenLabs connector (voice "Ryan" for koi). Never ask for or store API keys. Use the connector.
- **Format:** 1080×1920, 30 fps, about 30 s. Big readable label chips. Narration-driven beats.
- **Reference:** `docs/koi_design_bible/` (palette, materials, lighting, camera language).

## Workflow notes

- bpy 5.x lives in `.venv`. EEVEE at 4 samples is about 10 s per frame at 50%.
- Visibility uses the scale `HIDE = (1e-4,)*3`. `pop()` reads the current scale, so restore it before you re-pop.
- Set keyframe interpolation per key (headless prefs are ignored).
