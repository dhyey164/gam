"""Render only the frames that are missing or broken in a .blend's output folder.

Usage (Windows, the owner's machine):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b "<file>.blend" -P "<path>\\render_missing.py"
Optional range after "--":  ... -P render_missing.py -- 594 1326

A frame counts as missing if its PNG is absent, empty, or cut off (no PNG end chunk),
e.g. when a render was stopped mid-write. Uses the file's own render settings.
"""
import os
import sys

import bpy


def ok_png(path):
    try:
        if os.path.getsize(path) < 1024:
            return False
        with open(path, "rb") as f:
            if f.read(8) != b"\x89PNG\r\n\x1a\n":
                return False
            f.seek(-12, os.SEEK_END)
            return b"IEND" in f.read()
    except OSError:
        return False


def main():
    scene = bpy.context.scene
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    start = int(argv[0]) if len(argv) > 0 else scene.frame_start
    end = int(argv[1]) if len(argv) > 1 else scene.frame_end

    paths = {f: bpy.path.abspath(scene.render.frame_path(frame=f)) for f in range(start, end + 1)}
    missing = [f for f, p in paths.items() if not ok_png(p)]
    print(f"[render_missing] folder: {os.path.dirname(paths[start])}")
    print(f"[render_missing] frames {start}-{end}: {len(missing)} missing or broken")
    if missing:
        print("[render_missing] " + ", ".join(str(f) for f in missing))
    for i, f in enumerate(missing, 1):
        if os.path.exists(paths[f]):
            os.remove(paths[f])
        scene.frame_set(f)
        bpy.ops.render.render()
        bpy.data.images["Render Result"].save_render(paths[f], scene=scene)
        print(f"[render_missing] {i}/{len(missing)} done: frame {f}", flush=True)
    print("[render_missing] all frames present")


main()
