# toonreel — working rules

Animated explainer shorts (Blender bpy scenes in `scenes/`, helpers in `toonreel/`, renders in `out/`).
These rules come from the owner's review notes. **Read both lists before touching a scene, and run the QA gate
before every render: preview, full, or stills batch.**

## Production pipeline (owner's standing order: every new video)

Production sheets sent by the script-writing session `session_01T1fr4BAT73CkMHJ1rC6HE8` are pre-approved:
start work as soon as one arrives, and tell the owner which open-decision defaults you used. Stages, each
gated on the owner's approval:

1. **Blockout.** Grey, unshaded geometry (Workbench, no cel shading), with the real animated camera, the
   animation timing, the voice and beat/caption overlays. Purpose: judge the motion and camera only.
2. **Corrections.** Write down every correction from the owner's blockout review here (the checklist below
   or Art direction), apply them, and send the corrected blockout.
3. **Styleframes.** Shaded stills of every key beat, per the design bible.
4. **Render locally** on the owner's machine (not the cloud): it is much faster. Hand over the exact commands
   (or run them via Remote Control when a folder is attached).
   **Final renders are Cycles** (owner, Dec 21 2026, H1: "make sure these are done in all the videos"):
   - Relight the scene for Cycles first: it bounces light for real, so drop EEVEE's fake fill/bounce lights and bring
     practicals and emissive bulbs down until the mood matches the approved stills (H1: `CYCLES_LIGHT`/`CYCLES_EMIT`).
     Check the relight with Cycles stills of the key beats before the owner renders.
   - Settings come from `toonreel/render_cycles.py` (`cycles_settings`): GPU, **persistent data on**, a **20 s per-frame
     time limit**, adaptive sampling + OpenImageDenoise, lean bounces and volume steps.
   - Deliver one self-contained `.blend` (`save_owner_blend`: full 1080×1920, PNG frames into `//<name>_frames/`,
     compressed). Scenes take `--engine cycles --blend <path>`. Cloud CPU stills pass `--seconds 0`.
   - Hand over the Windows command with Blender's full path and the file's full path (Blender is not on the owner's
     PATH and the console opens in System32), and remind them to pick the GPU (OptiX/HIP) in Preferences → System once;
     no `--factory-startup` for Cycles (it would skip that setting and render on the CPU):
     `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b "%USERPROFILE%\Downloads\<file>.blend" -a`

Always: follow the design bible (`docs/koi_design_bible/`) and make it **fun and engaging to watch**:
something new on screen every 1–2 s, characters with personality (anticipation, squash, little reactions),
satisfying payoffs on each fact, and a camera with energy.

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
| C11 | **People are real figures, never squashed shapes.** Articulated limbs (2-bone arms and legs), real poses for walk, crawl, sit and cheer. Never fake a pose by scaling (sitting = bent hips and knees). Heads must clear the ceiling, walls and tunnel arches at every moment, including while walking in and sitting down (review rmxlezc2u: a head inside the igloo wall); keep seats well in from curved walls, and get down to crawl before a low arch. | *Manual: still of every pose*; `check_collide` with the scene's `QA_MOVERS` (heads) / `QA_SOLIDS` |
| C12 | **Flows come from their physical source.** Cold air only ever comes from outside; it never flows backwards out of a room to make a point. Show flows as curves that draw on and trim off (trim path), plus particles riding them. | *Manual* |
| C13 | **Domes close cleanly.** Spiral rows tile the shell with no skipped slivers or gaps, and the key block fills the crown (no stepped notch where a row meets the cut). | *Manual: section still at the key block* |
| C14 | **Never a dead moment.** While something slow happens (digging, walking), keep the explained flow moving on screen: dashes running along the flow curves, puffs cycling from the source. Something new must start on screen at least every 2 s (looping ambience such as snowfall is listed in the scene's `QA_AMBIENT` and doesn't count). | `check_dead` |
| C15 | **No camera wiggle, no snap zooms.** No handheld float or shake (small back-and-forth drift in position or aim), and no lens change that a camera move doesn't compensate. Dolly-zooms and push-ins are fine. | `check_camfeel` |
| C16 | **Big camera moves are one smooth curve.** A dive, pull-out or reveal is a single eased spiral (target, angle, log-distance and log-lens on one smootherstep), not a chain of waypoints, which pulses speed and reads as bumpy. No auto-roll inside these moves (review rmxlezc2u); re-frames bank with a dutch roll (see Art direction, C28). The rest of the path gets a light Gaussian pass so waypoints don't start or stop hard; a beat the camera should rest on is a `"stop"` waypoint. | `check_camfeel` (bumps: a slow-down between two surges; turn-rate jerks) |
| C17 | **One clear subject in every frame** (review rmxli2nkp). The audience always knows what to look at: the subject (here the igloo and the family) has the most contrast and a crisp ink silhouette at every distance (outline width scales with camera distance ÷ lens, so the far diorama still reads as a drawn igloo; seams turn navy when far). The background only complements it: dimmer, lower contrast, less saturated, fading with distance from the subject. | *Manual: still of every beat*; ink scaling in the style file |
| C18 | **Never a flat colour** (review rmxli2nkp). Every surface and every effect shows its form: cel shading, a gradient or a texture. Flow curves are tubes with a bright core and a deeper rim; air puffs are lumpy little clouds, each a different shape, with a gradient; rings fade from their centre; big snow planes get a painted depth gradient; aurora has many hues and soft edges. Only tiny decals (eyes, catchlights, blush, stars) may be flat. | `check_flat` (`QA_FLAT_OK` lists the decals) |
| C19 | **Characters look at what they react to** (review rmxli2nkp: the family faced away from the lamp because the lamp drifted). Every object holds its pose until its next action: add hold keys so Bezier curves never drift it toward a far-off later key. | `check_facing` (scene `QA_FACING`: rig, target, frame range) |
| C20 | **No stretched or spiky geometry** (review rmxli2nkp: a long shard off the key block). Ink hulls never use even-offset Solidify (it spikes on degenerate faces such as a dome's crown pole); blocks that morph stay well-formed at every frame. | `check_ink` (a hull may not reach > 3× its thickness past its mesh) |
| C21 | **Light the characters, don't blow them out** (review rmxli2nkp). A practical light (lamp, fire) gives a warm cel band on faces turned to it and a soft haze, never a white-hot glare; bloom only on small emissive bits. | *Manual: still of the light beat* |
| C22 | **Particles are small sparks** (review rmxlmpqqh). Glowing particles (warm air, embers, magic) are tiny hot points like fireflies: a bright core, a soft bloom halo, mostly tiny with a few bigger glows and little satellites, scattered. Never chunky blobs or lumpy balls. | `check_particles` (scene `QA_PARTICLES`: under 1.6% of the frame height on screen at every frame) |
| C23 | **Both halves of the subject match** (review rmxlmpqqh: the near half of the dome looked different from the far half). A stand-in (cut-away shell, X-ray half) is built like the half it mirrors: the same blocks, rows, seams, bevels and shading. Seams are drawn the same way on both halves at every distance, not only where the ink hull happens to catch them. | `check_twins` (scene `QA_TWINS`: same piece count as its twin) |
| C24 | **Every video opens on a fast zoom-in hook** (owner, after igloo #16 shipped without one). Frame 1 shows something strange the viewer wants to figure out (e.g. the whole mile-deep shaft as a thin tower under a yard), then within ~1 s one eased push-in (dolly + lens, a single smootherstep, starting at once) lands on the subject, with a whoosh and a landing hit. The framed width shrinks ≥ 2.5× in the first 45 frames. It is a camera move, not a lens-only snap zoom (C15), and the ending pulls back out to the frame-1 pose (loop). | `check_hook` |
| C25 | **The subject stays in the centre of the frame** (review rmxmrythn: the pond and shaft sat in the left third while the plateau filled the frame). A 9:16 phone frame has no room for off-centre compositions: the thing each beat is about sits in the middle (its screen centre inside the central 56% × 60%), and the camera re-frames to follow it as it moves. | `check_center` (scene `QA_SUBJECTS`: beat range, subject objects) |
| C26 | **Nothing unexplained draws the eye** (review rmxmrythn: "what is this?" at a grey seal nobody mentions). Every character or prop big enough to notice is named by the narration or labelled in its first second, or it is cut. Background life stays small and dim. | *Manual: for each moving element, name the line or label that explains it* |
| C27 | **Show what you say, big** (review rmxmrythn: "I don't see any adults here", "which fish?"). When the narration names a concrete thing ("two grown adults", "fish"), it is on screen, unoccluded and recognisable on a phone (≥ 6–8% of the frame height) while the words are spoken. A payoff creature gets a hero close-up, not a speck in a wide shot. | `check_show` (scene `QA_SHOW`: words, frames, objects, min height; ray-checked for occlusion) |
| C28 | **The camera is never stiff** (owner, after blockout v3: "too stiff and boring"; learned from the owner's reference shorts, a coin toss and a baseball glove, by optical flow). The refs' camera is still in only 11–19% of frames (never over ~1 s), makes a new move 1.5–1.8× a second, and keeps the subject at 40–70% of the frame (v3: 69% still on screen, one framing for 14 s, a pebble at ~5%). So: get close (wide 22–28 mm lens, subject ≥ 15% of the frame height); re-frame on every phrase (≤ 2 s) with ONE fast eased move (~20 frames: orbit + dolly + lens together) that hands the camera from subject to subject (the pebble carries it to the balloon, the thermometer, the clock); between moves keep drifting the way the last move went (slow orbit + push-in); ride a moving subject (a follow shot) so the world streams past; the camera follows subjects lazily (smoothed), so a hop moves the subject, not the camera. Moves that turn further take longer (turn acceleration stays under camfeel's 0.6°/frame²). **Every move eases visibly** (owner, blockout v5: "very linear and boring, the camera should slow down and speed up from place to place"): a slow start, a fast middle where the subject hands over, a long soft landing (an ease of an ease, peak ≈ 3.5× the mean speed), then the camera coasts on and settles before the next move starts; never glide at a steady speed, never run one move into the next. Moves travel (dolly, crane, truck) more than they turn; the lens eases gently. **Snappy and smooth** (owner, blockout v6: "increase more easing, smooth and snappy, still too sharp or linear"): moves are short (~20–30 frames) with most of the distance covered in a quick rush in the middle (peak ≥ 4× the mean speed, median over the video) and long, soft ends; to keep the rush fast the orbit swings stay small (most of a move is a slide, crane or push), and the dutch roll leans into the slide. | `check_camlife` (subject size, still time, re-frame cadence; ease: each move's peak ≥ 2.4× its mean speed, median ≥ 4×, and the camera slows to ≤ 12% between moves) (scene `QA_SUBJECTS`; art-directed rests in `QA_CAM_REST`); follow shots in `QA_CAM_FOLLOW` |
| C29 | **Found footage: the camera is a person** (owner, Backrooms reference, Dec 17 2026: "the camera should never just fly away from the character, it should be stuck to it and always run, hide, rotate and move around"). In a POV / bodycam story the camera is the character's head or hand-held camera: at a person's height (crouch to arm raised), never faster than a sprint, and it carries the step bob in 3D when it travels (not painted on in post). No fly-ins, cranes, orbits or eased explainer re-frames. It searches, stops and stares, freezes on the reveal, whips away (150–450°/s with blur), runs tilted at the floor, falls or hides (black, cut, a low steady hold), and peeks. See `docs/found_footage_camera.md`. | `check_pov` (scene `QA_POV`; replaces camfeel, camlife, hook and center in POV scenes) |
| C30 | **Things that rest or are held touch, never pass through** (reviews rmxvq7rrn, rmxvtv347: "the hand passed through the paper", a slice of bread cutting through the plate's rim on the fifth plate). A prop that lies on another (bread on a plate, a letter on the mat, a sheet on a clipboard) rests on its surface with no gap and no part inside it; a prop that is held is gripped at its surface by the hand, like a real grip (review rmxvtv347, ref photo: a sheet pinched at its corner, thumb pad in front, fingers behind, the sheet hanging free of the palm). A held prop rides the hand bone every frame it shows, the fingers hold the grip pose (easing in and out over 6 frames), and a prop that opens or grows in the hand pivots at the held point. Shared meshes are made single-user before they are seated, so one fix doesn't stack on its twins. | `check_contact` (scene `QA_CONTACT`: prop, its supports or holding hand, frames; FAIL on any intersecting triangles or a gap > 6 mm; hidden props are skipped) |

## Art direction (taste: the defaults for every new video)

- **Look:** anime cel shading (`toonreel/anime.py`). Contrasty, a cool blue-ish shadow tint, painted textures,
  light screentone, rim light, a dark navy ink outline `#141626`. Saturated but not neon. Grade: contrast 1.08,
  saturation 1.12, vignette 0.2, grain ≤ 0.015.
- **World:** a grounded, real place (a neighbourhood with houses, road, trees, hills) instead of floating islands
  or flat cloud cards. The sky is a gradient with depth.
- **Opening hook / ending:** always the C24 fast zoom-in first (wide strange view → subject in ~1 s). Then an isometric 2.5D diorama (near-orthographic: long lens from far away, ~35° down,
  corner-on): the place as a little plateau on a frozen sea, wind gusts sweeping across, then a mild orbit and
  a dolly-zoom dive into the X-ray reveal. The ending pulls back out to the same pose (loop).
  No handheld camera wiggle and no snap lens changes (review rmxjbwqhk, C15).
- **Camera language** (C28, the owner's reference shorts): the subject is big and centred, the camera is always
  moving, and every phrase gets a new view. Transitions are fast eased moves that land on the next subject in under
  a second, carried by the thing that moves (the camera rides the falling pebble, then hands off to whatever the
  line names). Low angles looking up at a sinking object, a push-in on the detail being named (the balloon being
  squeezed, the thermometer's lock), a pull-out for the twist. Never a long locked-off wide.
  Dutch roll (owner, after blockout v4, overriding the earlier "no auto-roll" note in C16 for re-frames): the camera
  banks into each fast re-frame, following the orbit speed, eased, at most ~6°, and is level again once the move
  settles. No roll in the C24 hook or the final rise (those stay one clean spiral).
- **Every video has a goal and a payoff** (owner, #27 blockout v2 review). The hook states one clear question or
  mission the viewer wants answered within the first 3 s ("let's drop a pebble down a mile-deep pond and see what's
  waiting at the bottom"). Every fact after it is a step toward that goal (a counter, a journey, a race), and the ending
  answers it with a satisfying reveal plus a twist that makes it matter (it's real, it's here, it's you), then loops.
  A list of facts about a thing is not a story; reject a script that has no question and no answer.
- **Loop:** the last frame matches the first (same camera, lens, state), so the video loops seamlessly.
- **Exaggerate the payoffs:** squash and stretch on reveals (a lamp igniting overshoots), shockwave rings, heat
  lines, glows. Show abstract facts as cute graphics (heat = wavy red noodles bouncing off a wall; a snowflake
  outside stays perfect = heat didn't escape).
- **Torchlight is cold and bleeds blue** (review rmxvq7rrn, flashlight ref). In a night / horror story the hand torch is a
  blue-white LED with a visible beam in the haze, and its bounce washes the surroundings in a soft blue (colour bleed),
  against the warm practicals (sodium, bulbs, windows). Warm vs cold carries the story: ours is cold, theirs is warm.
- **Moonlight shows the subject at night** (review rmxvq7rrn: "have some moon light to see the house"). A night exterior
  always has a cool moon key from the camera's side of the subject (raking the facade, not lighting its back), so the
  subject's shape reads in a wide shot, not only its lit windows.
- **Time of day** (review rmxli2nkp): a polar / Antarctic story stays in night all through (deep blue gradient sky, stars,
  aurora); the night makes the lit subject and foreground stand out. No day/night flips unless the script needs one.
- **Insets and lenses** (review rmxli2nkp): a magnifier or inset circle gets a bold bezel (navy ink + a bright cyan ring)
  so it never melts into the snow behind it.
- **Aurora** (reviews rmxli2nkp, rmxlmpqqh): separate flowing ribbons that wave across the sky in big S-curves and
  recede into depth, with dark sky between them (never a solid wall of colour). Green-dominant with a soft bright lower
  hem and soft vertical rays fading upward into cyan, blue and violet/pink tips. Every edge dissolves into a faint glow
  in the sky around it (a wide haze strip), never a hard cut.
- **Show physics as the thing itself:** trapped air = round, wobbling bubbles between snow grains (not flat
  discs); warm air circulates along the inside of the walls; ice crystals outside are small and drift down slowly.
- **Interiors are roomy and cozy:** space to sit, furs, rugs, cushions, lamp glow. Pits and trenches stay modest.
- **People:** detailed, appealing characters (faces, clothing, hands) at the styled stage; never blobby capsules.
- **Camera:** one continuous shot (no cuts) that moves through real 3D space: orbits, crane ups and downs,
  low skims across the water, top-downs, a little roll on turns, lens changes (22–40 mm). Not a 2.5D dolly that
  only pushes in and out. Motion is eased, never jerky.
- **Sound:** cheerful and warm, in a major key (I–IV–V–vi colours; no sad minor loops). Use soft instruments
  (marimba, ukulele, soft bass, light shaker). Music sits under the voice with ducking. SFX are cute and
  gentle (bubbly pops, soft thuds, a glassy tink), never harsh square or noise bursts.
  Module: `toonreel/sunny_audio.py`.
- **Voice:** ElevenLabs connector (voice "Ryan" for koi). Never ask for or store API keys. Use the connector.
- **Format:** 1080×1920, 30 fps, about 30 s. Big readable label chips. Narration-driven beats.
- **No structure tags on screen** (owner, Dec 22, on the H1 final: "why did you add these hook and build text"). Beat
  names (HOOK, BUILD, THREAT, REVEAL, LOOP) are for our blockout reviews only; final videos, thumbnails and styleframes
  meant as finals never show them. Labels that name things in the story (e.g. "NO BASEMENT" on the plan) stay.
- **Reference:** `docs/koi_design_bible/` (palette, materials, lighting, camera language).

## Video review loop

The owner reviews renders in the **Video review** page (artifact slug `ae4b01b9-30de-4834-8613-e54e1c72c11c`, source
in `tools/video-review/`); `/video-review` (mod in `tools/video-review-mod/`) links it.

- **Load a video:** copy it to `tools/video-review/video.mp4`, write `review.json` (`name`, `fps`, `frames`), then
  `publish_files` index.html + video.mp4 + review.json to that slug. Send the owner the page link.
- **Load styleframes** (stage 3): copy the composed stills to `tools/video-review/stills/NNNN.jpg` and list them in
  `review.json` as `"mode": "stills", "stills": {"name", "items": [{"file", "frame", "label"}]}` (keep `name`/`fps`/`frames`
  so the Video tab still works), then publish index.html + review.json + stills/. The owner reviews one still at a time,
  marks each **Approve** or **Needs fixes** and pins notes to it. A stills review in the db has `kind: "stills"`,
  `stills[]` (with `verdict`) and `notes[]` keyed by `frame`; annotate the full-res source still
  (`out/<proj>/styleframes/ov_NNNN.png`), fix only the stills marked for fixes, re-render those and reload the set.
- **When feedback arrives** (a "Send to Claude" comment naming a review id): `db_get` `reviews/<id>` for the notes
  (frame, text, strokes with 0..1 points), render annotated full-res frames with
  `tools/video-review-mod/scripts/annotate.py` from the source video, and look at each. Notes may carry `refs`
  (reference images the owner attached): read each with `read_asset` by its id and match it.
  A note may also carry a time range (`start`, `end` frames, e.g. 00:00–00:05): the issue spans that whole
  stretch. Look at its first, middle and last frames (and play it), not just `frame`, which is where any
  drawing was made.
- **Every review note becomes a standing rule for all future videos**, not just a fix for this one. Before you
  apply a review:
  1. Write each note as a general rule here: a new C-row in the checklist (a bug never to ship again) or a line
     in Art direction (taste). Tag it with the review id.
  2. Where a computer can measure it, add an automated check to `toonreel/qa.py`. Prove the check works: it must
     FAIL on the cut the owner reviewed and pass on the fixed one. Put its name in the Check column.
  3. Send the new rules to the script-writing session (`session_01T1fr4BAT73CkMHJ1rC6HE8`) so it plans the next
     production sheets with them.
  4. In the reply on the review thread, list which rule or check each note became.
- **Replies must show on the page** (owner: "i dont see your replies"). The owner reads answers in the page's
  "Claude's replies" panel, not in the comment thread. After every `reply_comment` on a review, also `db_write`
  `replies/<review id>` = `{review, video, at (ISO time), text}` with the same text (plain text, no markdown).

## Workflow notes

- The owner has **Blender 5.2** installed locally (Windows, DESKTOP-NHT2I6N). Keep scene scripts 5.2-compatible and
  runnable as `blender -b -P scenes/<scene>.py -- <args>` (parse args after `--`). Keep inputs a scene needs
  (voice words, approved takes) in tracked `assets/<proj>/`, since `out/` is not in git.
- Camera splines use monotone tangents (no overshoot past a waypoint), then a Gaussian smoothing pass; dives and
  pull-outs are `spiral()` segments (C16). Steep top-downs must look toward +y,
  or the bottom rays see the void in front of the cut.
- camfeel and follow shots (C28): inside a `QA_CAM_FOLLOW` span the bump test measures the camera relative to the
  followed object, and a position reversal counts as a wiggle only if it is also < 2° as seen from what the camera
  looks at (at 0.7 m a 10 cm orbit is a real move). Thresholds are unchanged.
- bpy 5.x lives in `.venv`. EEVEE at 4 samples is about 10 s per frame at 50%.
- Visibility uses the scale `HIDE = (1e-4,)*3`. `pop()` reads the current scale, so restore it before you re-pop.
- Set keyframe interpolation per key (headless prefs are ignored).
- **Styled stage** = `scenes/<proj>_style.py`, a subclass of the approved blockout scene (same geometry, timing, camera),
  so every QA check keeps holding; run the gate on the style file too. Ink hull materials are named `Ink*` (QA ignores
  them as geometry). See-through glows (halos, stars) get `obj["qa_ghost"] = True` so QA rays pass through them;
  keep them clear of the camera path anyway. Alpha fades are keyed on the material's `diffuse_color` too (QA reads it).
- Grade `bloom` (compose_koi) only blooms saturated brights, so white snow never glows.
- POV scenes on a modelled set (H1): tag the camera person's own hands, sleeves and carried kit `obj["qa_body"] = True`.
  `check_camera` and `check_pov` then treat them as the character, not the set. `check_camera` measures to the real
  surface once the bounding-box test hits, so a floor with a hatch or a van body is not a false positive.
  `check_dead` tracks each body's bounding-box centre, so a door swinging on its hinge counts as motion.
- A story that needs a hard cut (the Bodycam Files' time jump back to the van) lists its first frame in the scene's
  `QA_CUTS`: camfeel and camlife skip only the one step across it; every move on either side is still checked.
