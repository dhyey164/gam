# toonreel: the whole cloud session, in order (Dec 8 – Dec 21 2026)

The cloud 3D-artist session (`session_01T1fr49rnwd1Kd2nf8xG3ce`, branch `claude/eager-sagan-1q6gr3` of
`dhyey164/gam`) ran for two weeks through 18 context compactions. This is what happened and what the owner decided.
Owner quotes are kept close to verbatim because they are the taste brief.

## 1. Origin: the koi reference and the toon pipeline (Dec 8)

- The owner uploaded "Never Keep Koi in a Tank, Do This Instead" (a 106 s vertical Blender toon-shaded short) and
  asked to build this type of video.
- First test: a cel shader (BlenderVitals tutorial) and a 10 s house-building timelapse with an orbiting camera and
  a night-to-day cycle (`scenes/house_timelapse.py`). The owner then added a progress bar, an MP4, audio, and
  "make it proper human scale and more detailed ... i loved the style and colors but it needs details"
  (`scenes/house_build.py`).
- Core modules: `toonreel/toon.py` (Shader-to-RGB cel material, inverted-hull ink, `MB` mesh builder, `key()`),
  `compose.py` (Pillow overlays + ffmpeg), `audio.py` (procedural numpy music/SFX).

## 2. Koi explainer (Dec 9): `koi_pilot.py` → `koi_v2.py` → `koi_v3.py`

- 30 s pilot with an original script (not the creator's narration). The voice was ElevenLabs; the owner **declined to
  give an API key** and pointed to the connector ("i have connected eleven labs why not using that?"). Rule since:
  never ask for keys.
- v3: one continuous camera on a cut-away diorama, anime cel shading (`toonreel/anime.py`), painted textures, grade.
- Owner notes that became C1–C10 (snaps, z-fighting, collisions, camera in geometry/void, audio clicks/highs,
  meaningful motion, readable waterfall/filter, subtle grain + varied rocks, real fish swimming, ramped state
  changes): "grain looks a bit intense ... rocks all look the same ... make the fish really swim with curvy turns".
- 50% preview render and a design bible (`docs/koi_design_bible/`).
- QA gate born: `toonreel/qa.py`.

## 3. Pipeline + Igloo #16 "How Igloos Stay Warm at −40°" (Dec 11–13)

- The owner set the standing order: production sheets from ScriptWriter (`session_01T1fr4BAT73CkMHJ1rC6HE8`) are
  pre-approved; stages Blockout → Corrections → Styleframes → Render locally on the owner's Windows PC (Blender 5.2).
- Opening idea from the owner: overhead 2.5D igloo, cold wind, fast focus change (became the C24 hook later).
- Video review tool: first a mod pane (owner: "video isnt playing right and the buttons are all messed up"), then the
  **Video review artifact** page (real `<video>`, draw on frames, notes, reference images, time ranges, undo,
  later a styleframes mode and a "Claude's replies" panel). Source `tools/video-review/`, launcher mod
  `tools/video-review-mod/`.
- Reviews and the rules they made:
  - rmxjbwqhk (blockout v2): C11 real people, C12 flows from their source, C13 domes close cleanly, C14 never dead,
    C15 no wiggle/snap zoom.
  - rmxlezc2u: C16 one smooth spiral for big moves, heads clear walls.
  - rmxli2nkp (styleframes, 12 notes): C17 one clear subject, C18 never flat colour, C19 face what you react to,
    C20 no spiky ink, C21 light faces don't blow them out; night-only polar story, insets with bezels, aurora.
  - rmxlmpqqh: C22 small spark particles, C23 both halves match, aurora ribbons.
- Final render on the owner's PC via `render/igloo_final.ps1` (fixed a PowerShell 5.1 stderr abort); a cloud split
  was abandoned. Thumbnail `render/igloo_thumbnail.jpg` ("action anime" look).
- After #16 shipped the owner noticed no hook: **C24 every video opens on a fast zoom-in hook**.

## 4. Pond #27 "What If Your Backyard Pond Was 1 Mile Deep?" (Dec 13–15)

- Blockout `scenes/pond27_v1.py` → `pond27_v3.py`; Modeller handoff (KoiHeroV2, StrataKit, PlateauBase).
- Voice saga: owner wanted it "more fun and playful", then "audio feels corny, too expressive". VoiceStudio skill
  installed (`.claude/skills/voicestudio`); local clones were "cursed"; the owner wanted one free long-term channel
  voice. **I refused to mix the unauthorized "Ryan" clone** ("use this voice i will handle the issues" was declined).
  The C11 designed voice is original and fine. ElevenLabs credits ran out.
- Owner: "the script dont seem engaging ... no goal ... no satisfying ending" → Art direction: **every video has a
  goal and a payoff**. Worked with ScriptWriter on v3.1 (pebble journey with a GOAL bar).
- Review rmxmrythn: C25 subject centred, C26 nothing unexplained, C27 show what you say, big. Replies didn't show to
  the owner ("i dont see your replies") → the `replies/<id>` db mirror.
- Camera: "too stiff and boring" + two reference shorts analysed by optical flow → **C28** camera life; then "keep it
  level", then "add a dutch roll", then "more easing ... slow down and speed up", then "increase more easing, smooth
  and snappy" (v4 → v7). The pond was paused there, awaiting the owner's camera verdict on v7.

## 5. Horror direction (Dec 15–17)

- Single realistic Cycles test frame "Last Tube" (`scenes/horror_test.py`, `toonreel/filmgrade.py`).
- 10 s found-footage wake-up POV (`scenes/horror_pov.py`, `horror_audio.py`, `found_footage.py`); page
  "Horror POV test (10 s)".
- ScriptWriter's new format **Bodycam Files**; H1 audio from the Audio session (60 s, then re-cut to 44.2 s).
- Backrooms reference: "the camera should never just fly away from the character, it should be stuck to it and always
  run, hide, rotate and move around" → **C29** + `check_pov` + `docs/found_footage_camera.md`.

## 6. H1 "The Last House on My Route" (Dec 17–21): see `h1_status.md`

- Blockouts v1–v3 (`scenes/h1_bodycam_v1.py`, `_v2.py`); **v3 approved** ("Approve blockout v3").
- "wait for modeller to provide you the environment" → Modeller set `library/h1/H1_LastHouse.blend`.
- `scenes/h1_final.py`: lights at 17 LIGHT_ empties, FX at 21 FX_ empties, story light cues. Styleframes v1 (17).
- Review rmxvq7rrn: blue torch + colour bleed (205), moonlight on the house (1215), hand through the paper / bread
  through the plate (1300) → Art direction "torchlight is cold", "moonlight shows the subject", **C30** contact +
  `check_contact`. Review rmxvtav6u approved 1215 and 1300.
- Owner: "dont re render all with blue light just update the changes only".
- Review rmxvtv347: "hold the paper like the reference" (corner pinch) → `hold_plan()` grip, C30 extended.
- Hand-off: EEVEE `.blend` (64 samples, volume samples up), a fast variant, then "can we do it in cycles?" → Cycles
  relight (`CYCLES_LIGHT`, `CYCLES_EMIT`), `H1_final_cycles.blend`, persistent data + 20 s/frame.
- **"make sure these are done in all the videos"** → CLAUDE.md stage 4 + `toonreel/render_cycles.py`.
- 17 Cycles styleframes loaded on the Video review page ("H1 styleframes Cycles v1"); 1300 reads dark.
- Owner rendering on the PC: start at 594 (`-s 594 -a`), then `tools/render_missing.py` for missing / 0 KB frames.
- "document this entire conversation and make it a skill i want to switch to a local session" → this skill.
