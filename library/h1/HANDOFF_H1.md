# H1 "The Last House on My Route": Modeller → #3D~Artist handoff

**Open:** `library/h1/H1_LastHouse.blend`. It is self-contained: no linked libraries, and the dust mask is packed.
**Preview:** `H1_camera_match_v2.jpg` (rendered through the final camera with preview-only lights).

## The camera
- `CAMERA/CAM_bodycam_v3` and `CAM_bodycam_feet` are the blockout v3 camera from `scenes/h1_bodycam_v2.py`. That is the 44.2 s cut: 30 fps, frames 1–1326, cut to the van at frame 1117.
- The set uses the blockout's world coordinates. Ground is 3.0, house floor 3.45, basement 0.60, and the house faces -Y.
- Every asset sits where this camera looks. The camera never comes within 8 cm of static geometry (`src/qa_camera.py`).

## Collections
| Collection | Contents |
|---|---|
| Z0_World | Street, lawns, neighbours, tree line |
| Z1_Porch | House shell (lap siding, gutters, 5 windows with one glow material each), porch, meter, front door, mail |
| Z2_Hall | Hall, side door, debris, dust layer with boot prints from the camera's walk |
| Z3_Kitchen | Dusty kitchen, hatch |
| Z4_Stairs | 12 steps |
| Z5_Basement | Clean kitchen (props are linked duplicates of Z3; clean materials sit on the object slots), corridor |
| Z6_Van | Full cab interior, meter-reader device, fifth plate |
| FP_Hands | CC0 sculpted hands, rigged, 7 poses |
| CAMERA | The two cameras above |

## Already animated (keyed to the blockout beats; retime freely)
- **Right hand:** `rig_hand.R` follows the blockout glove. Action `hand_anim.R` switches pose on each beat: wipe, push, lift, plan, device.
- **Left hand:** `rig_hand.L` holds the torch, parented to the camera (`pose_torch.L`).
- **Props:** `floor_plan` and `meter_reader` are baked from the blockout tracks.
- **Porch and front door:**
  - Front door opens at 11.9 s.
  - Letter flap kicks in the gusts.
  - Porch bulb swings.
  - Meter needles tick, with the loud tick at 9.5 s.
  - Three letters slide off the mail pile.
- **Hatch:** knocks from below at 15.95, 18.45, 18.9 and 19.4 s. It lifts at 20.5 s and slams at 37.0 s; the ring flips up.
- **Basement:**
  - Clock pendulum swings on a 1 s beat from 25.6 s.
  - Chair 2 scrapes at 34.1 s and rocks to a stop.
  - Pot lid rattles.
- **Van:** wipers loop every 1.4 s from the cut.

## Yours to do
- **Lights:** place one at every `LIGHT_*` empty (17 total). The note on each empty gives colour and intent.
  - The brief's look: teal ambient, red/sodium spill, one cold tube.
  - `EMIT_window_glow_1..5` are at strength 0. Light them one by one for the 39.5 s beat.
- **FX:** fill every `FX_*` empty (21 total): rain, steam, flames, dust motes, moths, drips, dust falling down the stairs.
- **Dial-able looks:** every material's "Layers" node has Dust, Grime and Wet sliders (0–1).
- **Optional gloves:** hands are bare skin by default. Assign material slot 2 (`PBR_glove_leather`) to all faces for gloves.
- **Pivots:** each pivot carries a `pivot` custom property saying which axis to turn.

## QA rules (from the director; don't regress them)
- The van steering wheel faces the driver, and its column runs forward and down into the dash. Don't rotate the wheel's empty except around its local Z.
- Sleeves must never clip. They are fitted per angle, run past the arm's cut end, and are checked with `src/qa_sleeve.py` for every pose. If you add poses, rerun that check.
- No box stand-ins. Car interiors stay complete.

## Rebuilding from source
```
blender -b --factory-startup -P src/h1_build.py -- <folder with src/*.py + hand_src.blend> <blockout_v3.blend>
```
`blockout_v3.blend` is the saved output of `scenes/h1_bodycam_v2.py`.
