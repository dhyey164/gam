# Working locally on the owner's Windows PC

The cloud session used `bpy 5.3.1` in `.venv` on Linux. Locally the owner has **Blender 5.2** at
`C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` (not on PATH; machine DESKTOP-NHT2I6N). Files saved by
5.3 open in 5.2 with a harmless "newer Blender binary" warning; locally, save with 5.2 and it goes away.

## Set-up (once)
```bat
git clone https://github.com/dhyey164/gam && cd gam && git checkout claude/eager-sagan-1q6gr3
set BLENDER="C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
```
- Scenes run in Blender itself: `%BLENDER% -b -P scenes\<scene>.py -- <args>` (args after `--`).
- The QA gate imports `bpy` as a module. Either make a venv with the bpy wheel that matches Blender's Python
  (`py -3.13 -m venv .venv && .venv\Scripts\pip install -r requirements.txt`, then
  `.venv\Scripts\python -m toonreel.qa --scene scenes\h1_final.py --audio assets\h1\mix_dc.wav`), or check whether
  qa runs under Blender (`%BLENDER% -b --python-expr "import runpy,sys; sys.argv=['qa','--scene','scenes/h1_final.py','--audio','assets/h1/mix_dc.wav']; runpy.run_module('toonreel.qa', run_name='__main__')"`).
  Verify which works before relying on it; the cloud never ran QA on Windows.
- `out/` is gitignored: cloud renders, logs and blends are not in the clone. Regenerate what you need.
- ffmpeg is needed for compose/encode (`toonreel/compose*.py`); install it if missing.
- Fonts for overlays are bundled under `assets/fonts` (the igloo render needed that on Windows).

## Rendering (GPU, Cycles, standing order)
1. Preferences → System → Cycles Render Devices → OptiX (NVIDIA) / HIP (AMD), once. Never `--factory-startup`.
2. Make the hand-over blend: `%BLENDER% -b -P scenes\h1_final.py -- --engine cycles --blend out\h1\H1_final_cycles.blend --scale 100`.
   Settings come from `toonreel/render_cycles.py`: GPU, 128 spp cap, adaptive (0.04, min 16), OIDN, bounces
   6/2/2/4/0 vol/8 transparent, volume step rate 6, caustics off, persistent data, 20 s per frame.
3. Render: `%BLENDER% -b out\h1\H1_final_cycles.blend -a` (or `-s N -e M -a`; `-s/-e` before `-a`).
4. Fill gaps: `%BLENDER% -b <blend> -P tools\render_missing.py [-- start end]`.
5. 50% previews first when testing a change (`--scale 50`), full res only when asked.

## Running it yourself (local session advantages)
Unlike the cloud session, a local session can run the render, watch the frames folder and re-render gaps directly:
run Blender detached, poll the `Saved:` lines, then `render_missing.py`, then QA `--frames`.
Keep the owner informed of what is running; stop only processes you started.
