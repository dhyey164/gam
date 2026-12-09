# Toon reels: cel-shaded Blender shorts, built in code

Vertical (1080×1920) toon-shaded 3D shorts in the style of the "Never Keep Koi
in a Tank" explainer. The style uses flat pastel colours, a hard two-tone cel
shade, black ink outlines, simple primitive props, a slow camera, and 2D
graphics on top. Every scene is a Python script, so Claude can write and
iterate on them.

## The cel shader (`toonreel/toon.py`)

This is the BlenderVitals "Toon Shader in 1 Minute" recipe, done in code:

| Tutorial step | Code |
|---|---|
| Sun light, strength 5 | `lights_and_sky()` keyframes the sun up to 5 |
| Diffuse BSDF → Shader to RGB → Color Ramp | `Toon.material(color)` |
| Ramp set to *Constant*, right stop at 0.5 | `ramp.color_ramp.interpolation = "CONSTANT"` |
| Shadow = same colour with lower value | `shadow_of(color, value_factor)`. The tutorial uses ÷3; the default here is ×0.62, which matches the softer reference look. Pass `Toon(shadow_value=0.33)` for the tutorial's exact look. |
| Colour management → Standard | `setup_render()` |
| Black emission outline material with backface culling | `Toon.ink` |
| Solidify modifier, flip normals, material offset 1 | `Toon.outline(obj, thickness)` |

There is one addition to the tutorial. Every ramp output is multiplied by a
shared **DayTint** node group, so one keyframed colour can tint the whole
scene for night, dawn and day. A constant ramp can't do that by itself.

EEVEE is required, because Shader to RGB is an EEVEE-only node.

## The house timelapse (`scenes/house_timelapse.py`)

A 10-second short at 30 fps. A builder puts up a house overnight while the
camera orbits about 330°. The sky goes from night to dawn to day, and a
floodlight is on until sunrise.

The build, in order:

1. Foundation
2. Six courses of walls, laid around the house like bricks
3. Door and windows
4. A ladder goes up, then the gables
5. The roof slabs drop in, followed by the ridge and chimney
6. Path stones, bushes, a picket fence and a mailbox

The builder "teleports" between work spots, timelapse style, swinging a hammer.

`toonreel/compose.py` adds the reference-style 2D layer: a "▶▶ 4:30 AM"
fast-forward clock chip, a moon/sun icon, and bold captions that pop in.
Then it encodes an H.264 MP4.

## v2: full-scale build (`scenes/house_build.py`)

This version is the same style at real scale, with much more detail:

- **The house:** 10 × 7.5 m, with 3.2 m walls, a raised floor, a 35° roof and a front porch. A crew of three workers, each 1.8 m tall, builds it.
- **The build sequence:**
  1. Footings, stem walls and sill plates
  2. Floor joists and subfloor sheets
  3. Stud walls with headers, cripples and sills, framed flat on the deck and tilted up
  4. Interior partitions
  5. Roof trusses lowered one at a time, then the ridge board
  6. OSB sheathing on the walls and roof
  7. A brick chimney, course by course
  8. Shingles laid row by row, with rakes, fascia, soffits and gutters
  9. Lap siding with corner boards
  10. Trimmed windows with muntins and louvred shutters, and panelled doors
  11. The porch: deck boards, posts, railings, steps and a shed roof
  12. Sod rolled out over the dirt, then the driveway, pavers, plantings and a mailbox
- **The site:** floodlight towers for the night shift, a cement mixer, a wheelbarrow, a dumpster, a portable toilet, lumber stacks, cones, scaffolding, and a pickup truck that drives off at the end.
- **The neighbourhood:** a street with curbs, sidewalks and a centre line; street lamps and power lines; neighbour houses whose windows glow at night and switch off at dawn; fences; trees and a distant treeline; hills; clouds; stars and a moon.

Commands for this version:

```bash
.venv/bin/python scenes/house_build.py --stills 40,150,290 --scale 50 --out out/v2/test
```

```bash
.venv/bin/python scenes/house_build.py --out out/v2/frames --samples 8
```

```bash
.venv/bin/python scenes/house_build.py --events out/v2/events.json
```

```bash
.venv/bin/python -m toonreel.audio --events out/v2/events.json --out out/v2/audio.wav --chime 284
```

```bash
.venv/bin/python -m toonreel.compose --frames out/v2/frames --out out/v2/video.mp4 --captions "8-92:one night,|98-182:one crew,|190-296:one home."
```

Then mux the audio and video with the same `ffmpeg` command as v1 (in the house-timelapse commands below).

## Running it

Set up once:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

On a headless Linux box, EEVEE also needs Mesa's EGL:

```bash
sudo apt-get install -y libegl1 libgl1-mesa-dri libgles2 libxkbcommon0 libsm6 libxi6 libxrender1 libxxf86vm1 libxfixes3
```

Render one test frame at half size:

```bash
.venv/bin/python scenes/house_timelapse.py --still 200 --scale 50 --out out/test
```

Render all 300 frames:

```bash
.venv/bin/python scenes/house_timelapse.py --out out/house/frames --samples 8
```

Add the overlays and encode:

```bash
.venv/bin/python -m toonreel.compose --frames out/house/frames --out out/house/house_timelapse.mp4
```

To open the scene in the Blender app, add `--blend out/house.blend`.

Build the sound track and add it to the video:

```bash
.venv/bin/python scenes/house_timelapse.py --events out/house/events.json
```

```bash
.venv/bin/python -m toonreel.audio --events out/house/events.json --out out/house/audio.wav
```

```bash
ffmpeg -y -i out/house/house_timelapse.mp4 -i out/house/audio.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest out/house/house_timelapse_audio.mp4
```

`toonreel/audio.py` synthesizes everything, so there's nothing to license:

- a plucky C–G–Am–F music loop that starts muffled at night and opens up at sunrise
- crickets at night that cross-fade into birdsong after sunrise
- sound effects from the scene's own event list (`--events`): a pop for each new piece (pitch rises as the house grows), hammer taps, a whoosh and thud for each roof slab, and a chime when it's finished

Render speed: on a CPU-only container, a full-size frame takes about 15–25 s.
On a desktop GPU it takes well under a second.

## Koi pilot (30 s explainer)

An original 30-second explainer in the same toon style as the koi video: a tiny koi outgrows its tank, a pond is dug and filled, the water turns green, and a filter (sponge, bacteria, UV lamp) clears it.

- Script: `scripts_koi/pilot.txt`
- Narration: ElevenLabs, voice "Ryan – American Documentary Narrator", model `eleven_v4`. It was generated through the ElevenLabs connector, which also returns word timestamps. Save the audio to `out/koi/voice/voice.mp3` and the timestamps to `out/koi/voice/words.json` as `[{word, start, end}]`. With an API key you can use `toonreel/tts.py` instead.
- Scene: `scenes/koi_pilot.py`. It has three sets (indoor tank, backyard pond, filter cutaway), and the camera cuts between them on the narration's word timings.

Write the scene metadata (sound events, filter label positions, chip timings):

```bash
.venv/bin/python scenes/koi_pilot.py --meta out/koi/meta.json
```

Render test stills at half size:

```bash
.venv/bin/python scenes/koi_pilot.py --stills 60,200,450,680,880 --scale 50 --out out/koi/test
```

Render all 915 frames (about 9 s per frame on CPU at 4 samples):

```bash
.venv/bin/python scenes/koi_pilot.py --samples 4 --out out/koi/frames
```

Mix the narration, music bed (ducked under the voice) and sound effects:

```bash
.venv/bin/python -m toonreel.koi_audio --meta out/koi/meta.json --voice out/koi/voice/voice.mp3 --out out/koi/mix.wav
```

Add captions, chips, labels and badges, then encode with the audio:

```bash
.venv/bin/python -m toonreel.compose_koi --frames out/koi/frames --meta out/koi/meta.json --words out/koi/voice/words.json --audio out/koi/mix.wav --out out/koi/koi_pilot.mp4
```

## Koi pilot v2 (29 s): a pond koi can live in for decades

This version has a new script (`scripts_koi/pilot_v2.txt`) and an ElevenLabs narration in the same "Ryan" voice. The word timings are in `scripts_koi/words_v2.json`; copy them to `out/koi2/voice/words.json` next to `voice.mp3`.

Shots:

1. An underwater koi grows over the years.
2. Stakes and string mark out the pond.
3. A pond cross-section: dig, the 3 ft ruler, warm and cool layers in summer, ice on top in winter.
4. Lily pads, then a waterfall with oxygen bubbles.
5. A heron strikes and the koi hide in a stone cave.
6. A snowy yard with slow koi, then no feeding with a red ✗.
7. Spring, then "50 years later" with a koi leaping out of the water.

Write the metadata, render the frames, and mix the audio:

```bash
.venv/bin/python scenes/koi_v2.py --meta out/koi2/meta.json
```

```bash
.venv/bin/python scenes/koi_v2.py --samples 4 --out out/koi2/frames
```

```bash
.venv/bin/python -m toonreel.koi_audio --meta out/koi2/meta.json --voice out/koi2/voice/voice.mp3 --out out/koi2/mix.wav
```

Add the overlays and encode with the audio:

```bash
.venv/bin/python -m toonreel.compose_koi --frames out/koi2/frames --meta out/koi2/meta.json --words out/koi2/voice/words.json --audio out/koi2/mix.wav --out out/koi2/koi_v2.mp4
```

Note: `toonreel.toon.key()` now sets each keyframe's interpolation directly. Headless `bpy` ignores the preference for it, so without this every key was Bezier: CONSTANT on/off switches faded in and out instead of cutting.
