# Found-footage camera: what the reference does

Source: the owner's reference "The Backrooms (Found Footage)" (9:14, 24 fps, handheld VHS camcorder).
Measured with optical flow on every frame (LK features + a similarity fit, 100° horizontal field of view assumed),
plus contact sheets. Script: the analysis lives in the session scratchpad. The numbers are below.

## The one rule

**The camera is a person.** It is held at chest/eye height by someone who is walking, stopping, peeking,
running and hiding. It never leaves the body: no crane-ups, no fly-ins, no smooth dolly glides, no orbits around
the subject. Every move the camera makes is a move a body makes (a step, a turn of the head, a crouch, a stumble).

## Numbers

| What | Reference |
|---|---|
| Angular speed (median / p90 / p99) | 10 / 95 / 470 °/s |
| Frames nearly still (< 0.15°/frame) | ~30% (mostly while hiding or staring) |
| Longest still hold | 9 s (hidden in the dark, staring at a lit doorway) |
| Whip frames (> 6°/frame, i.e. > 145°/s) | 6% of frames |
| Look-around turns | about 12 per minute, each about 1.1 s |
| Handheld sway (yaw / pitch / roll rms) | about 5 / 4 / 5°; sway peaks at 0.8–0.9 Hz (breathing, arm drift) |
| Walking bob | 1.7 Hz (one bob per step), present on all forward travel (57% of frames) |
| Dutch tilt | usually 0–3°; while running or falling 30°+, up to sideways |
| Black / dropped-camera frames | 6% (hard cuts, the lens covered, lights out) |

## Beat grammar (what the camera does, in order)

1. **Search.** A slow walk with a step bob, drifting looks left/right; the frame is often off-level by a few degrees.
2. **Find.** The camera stops on the thing and holds (0.5–1.5 s). A small push in as the person leans toward it.
   The writing on the wall ("DON'T MOVE / STAY STILL") gets a slow, shaky read, sliding across the words.
3. **Reveal.** The entity is shown far away, small, in the middle of a corridor; the camera freezes on it for about
   1 s (the person freezing), with only breathing sway.
4. **Whip away.** A 150–450°/s turn with heavy motion blur, then running: the frame points at the floor and the
   walls, tilted 20–40°, bouncing 4–5° at the step rate; the thing chasing is never framed while running.
5. **Fall / hide.** The camera hits the floor or is covered: black frames, a cut, or a low, steady view from cover.
   Hiding is the stillest the camera ever is: a long hold at crouch height, framing a lit doorway in the dark.
6. **Peek.** A slow lean around a corner (truck + turn together, 1–2 s), ready to snap back.

## Not found footage (what the H1 blockout v2 camera did)

- The opening flies 9.4 m to the door in about a second (up to 7+ m/s, no body).
- Craning and gliding moves ride a smooth eased spline with the bob only painted on in 2D afterwards.
- Orbits and eased "re-frames" on every phrase (the explainer rules C16/C28) read as a drone, not a person.

## How we check it

`toonreel/qa.py check_pov` runs for any scene that sets `QA_POV = {"eye": (0.25, 2.1), "vmax": 7.0, "bob": 0.008}`:
eye height above the floor under the camera stays in reach, travel never beats a person's sprint (except across
`QA_CUTS`), and every second of travel carries a 3D step bob. In POV scenes the explainer camera checks (camfeel,
camlife, hook, center) give way to it. On H1 blockout v2 it fails: out of reach at frame 515, too fast on 31
frames (the fly-in hook), and 22 gliding one-second windows. With `"body"` (an empty at the character's feet) the
lens is measured against the body: feet on a floor (a boot-wide probe, so seams between boards don't count), the lens
within `reach` sideways and `eye` above them. `scenes/h1_bodycam_v2.py` (blockout v3) rebuilds the camera this way
and passes: eye height -0.72 to 1.74 m (the cam lowered into the hatch on his arm, held up to the door glass), top
speed 3.7 m/s, no gliding.
