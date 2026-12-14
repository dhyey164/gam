# rig_human: control spec and action list (step 1, #16 Igloo)

Rig: Auto-Rig Pro (already installed in Blender 5.2), unless the owner picks Rigify.
Scenes never use ARP names directly. They use the logical names below; `rig_human["ctrl_map"]` maps each one to the real bone,
so we can swap the rig later without touching scenes.

## Controls scenes can keyframe

| Logical name | ARP bone | Space / use |
|---|---|---|
| `root` | `c_traj` | World placement and heading. Origin at floor level between the feet. |
| `body` | `c_root_master.x` | Hip height (crouch, sit) |
| `look_target` | `c_eye_target.x` (head aims at it via a Damped Track, influence `look_head` 0–1) | Head and eyes look at what they react to |
| `hand_ik.L` / `hand_ik.R` | `c_hand_ik.l` / `.r` | World-space hand IK |
| `foot_ik.L` / `foot_ik.R` | `c_foot_ik.l` / `.r` | World-space foot IK, plus `foot_roll` |
| `socket_hand.L` / `.R` | child bones of `hand.l` / `.r` | Props parent here (Child Of). The prop's `socket_grip` empty lines up with the socket. |
| `blink` | custom prop on `rig_human`, 0–1 | Closes the lid meshes |
| `brow_L`, `brow_R` | custom props, −1 (angry) … +1 (surprised) | Moves the brow meshes |
| `grip` | custom props `grip_L`, `grip_R`, 0–1 | Mitten closes around the prop |

Custom properties on the `rig_human` object:
- `head_height`: height from the floor to the top of the head, in metres, at scale 1. Scenes multiply it by the object scale.
- `head_radius`: for checking that the head clears walls (C11)
- `scale_preset`: `adult` = 1.0, `child` = 0.62 (same rig, uniform scale; the head is kept bigger using the `child_head` shape key, 1.15×)

## Actions (NLA, named exactly; every one ends on a held pose with no drift)

| Action | Frames @30 fps | Loops? | Ends on |
|---|---|---|---|
| `idle_breathe` | 90 | yes (first frame = last frame) | neutral stand |
| `walk` | 32 per cycle | yes, in place; the root carries the forward motion (0.6 m per cycle stored in `stride`) | contact pose |
| `crouch_duck` | 24 in, held | no | low crouch with the head below 1.0 m (adult), for the tunnel |
| `kneel_work` | 20 in + 40 work loop | the work section loops | kneeling with both hands at block height |
| `cut_saw` | 36 per stroke | yes | knife arm raised, socket_hand.R used |
| `sit_down` | 30 | no | sitting on furs with bent hips and knees (never faked with scale, C11) |
| `warm_hands` | 60 | yes | sitting, palms toward the lamp, slow rub |

Root motion: only `root` moves through the world. Actions never move `root`, so they never drift.

## Props in library.blend (done, first pass)

| Collection | Size (m) | Sockets | Material slots |
|---|---|---|---|
| `prop_snow_knife` | 0.55 long | `socket_grip` | toon_wood, toon_bone, toon_rope |
| `prop_qulliq` | 0.48 × 0.17 × 0.065 | `socket_flame` (centre), `socket_flame_1/2` | toon_stone, toon_oil, toon_rope |
| `prop_furs` | 1.1 × 1.67, two hides stacked | none | toon_fur, toon_fur_light |
| `prop_sled` | 2.8 long, 0.74 wide | `socket_load`, `socket_tow` | toon_wood, toon_rope |

Every prop has its origin at the base, real scale and one bevel modifier, left live. Each placeholder material stores its flat colour in `toon_color` for `toonreel/anime.py`.
