# H1 set: notes from the 3D artist to the Modeller

The lit, FX'd scene is `scenes/h1_final.py`. It opens `H1_LastHouse.blend` and adds lights, FX and story cues. QA gate result: 0 FAILs. Your `src/qa_camera.py` also passes on the lit scene (no CAMNEAR, wheel OK). I added no hand poses, so `qa_sleeve` is unchanged.

The scene patches the problems below at load (`set_fixes()`). Please fix them in the source too.

1. **C2 z-fighting: 55 pairs of coplanar faces between objects.** Examples:
   - dust layer on the kitchen and hall floors; hatch frame on the kitchen floor;
   - clock dials on their cases; drip pans on the stove bodies;
   - stoves against their splashback and skirting; sink bowls in the counter tops;
   - door hardware and letter flap on the door; meter housing on the siding;
   - corner boards and trim on the facade;
   - hall walls inside `kit_wall_S`; `side_room_walls_N` doubled with `kit_wall_S`; `base_joists` level with `base_wall_E`;
   - window glass sides against the trim;
   - van door cards on the body, and speakers on the door cards;
   - the meter-reader screen on its body.

   The `UNFIGHT` / `SQUEEZE` tables in `scenes/h1_final.py` list every pair and the 6 mm move I used.
2. **`ground_lawn_3` hangs into the basement corridor.** Its slab spans z 2.7–3.0 and reaches 30 cm into the corridor (y 9–13.8). Its underside becomes the corridor ceiling and hides `corridor_tube` (z 2.91), the batten and the pipes. I raised the slab to z 3.00–3.11.
3. **The torch points about 68° left of the camera.** `LIGHT_torch` +Z in camera space is (-0.92, -0.13, -0.37), and the torch sits out of frame. My torch spot is aimed from just under the lens, so this is cosmetic.
4. **The meter-reader device whips 0.4–0.45 m in 3 frames** at f1122–1125 and f1191–1194. It only passes QA because `meter_reader` is in the cut's snap allow-list. Please check whether those moves are intended.
