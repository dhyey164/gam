# Modeller handoff: #27 pond (answers `BRIEF_27_pond.md`)

File: `library/library.blend` (Blender 5.2, opens in 5.3). Append by collection. All meshes are code-built;
the `src/` builders regenerate them (`runpy.run_path("src/build_tock.py")["build"]()` inside Blender).
Every material is `toon_*` with a `toon_color` custom prop (hex), so the scene shader can map it.

## Delivered (sized to `scenes/pond27_v1.py`: POND_R 1.6, WATER_Z -0.12, column x -3..3, back y 3.4, floor -40, column -44)

| Brief name | What's in it | Notes |
|---|---|---|
| `KoiHeroV2` → `KoiHeroV2_kohaku`, `_sanke`, `_ogon` | One mesh + armature each (`rig_tock`, `rig_sanke`, `rig_ogon`), 0.6 m, +X forward, origin at body centre | 20 bones: `spine_01` (head) … `spine_07`, `tail_top/mid/bot`, `pec_1/2.L/R`, `pelvic.L/R`, `dorsal_1/2`, `anal`. Fins are skinned to their bones. Actions `swim_cycle` (24 f loop), `glide`, `leap` on NLA tracks. **Swim in scenes: `toonreel.swim.animate_fish(rig, None, L, …)`** (commit 17e90f5) keys the bones from the path and mutes those tracks. |
| `StrataKit` (child `kit_pond_shaft_pond27`) | Column body with the shaft cut out, front face (y = 0) and side face (x = +3) block courses, shaft wall, under-water lip rubble, floor sediment + rubble at z -40 | Strata = the scene's STRATA: topsoil 0/-0.9, clay -3, sandstone -12, shale -26, granite -44. Face blocks overlap the wall edge and run past the corner (no seams, C13). |
| `PlateauBase` | Rocky skirt round the left, back and right of the 13 × 9 m slab, down to z -3 | Nothing crosses y < 0. The slab itself is still the scene's. |
| `KoiSetPolish` (children `_rim_`, `_lily_`, `_falls_pond27`) | Continuous coping ring over a mortar bed (no gaps, C13), 6 rim boulders; lily pads s/m/l + flower + bud (origins at the water surface, not placed); waterfall lip at y 1.85, top z 0.62 framed by packed boulders | Matches the scene's `Waterfall` ribbon (y 1.85 → 1.55). Lilies sit at the kit origin row y -2: place them. |

## Not delivered yet

- `Nerpa`, `Golomyanka`, `Sculpin`, `Fingertip`: not modelled. Keep the grey stand-ins.
- `KoiHeroV2` has no scale pattern (smooth body, painted patches only).
- `StrataKit` is a fitted kit for this scene, not 1 m tileable tiles; the shaft wall's top bands still show
  vertical block joints.

## Also in the file

#16 igloo props (`prop_snow_knife`, `prop_qulliq`, `prop_furs`, `prop_sled`), the koi v3 versions of the kits
(`kit_pond_shaft`, `kit_koi_rim`, `kit_koi_lily`, `kit_koi_falls`), and `preview_*` scenes for each.
