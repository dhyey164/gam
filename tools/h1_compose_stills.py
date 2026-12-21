"""compose H1 styleframes with the bodycam HUD and load them into tools/video-review/stills/ (stills review mode)"""
import json
import os
import random
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import ImageFont  # noqa: E402

from toonreel import bodycam as B  # noqa: E402

SRC, META, OUT, REV = "out/h1/styleframes", "out/h1/meta_v3.json", "out/h1/styleframes/ov", "tools/video-review"
LABELS = {20: "Hook: the last house on the route, rain", 100: "The gas meter (torch)", 205: "Six years of mail behind the door",
          280: "The meter moves (loud tick)", 370: "Door opens: the dusty hall", 450: "Dust, no prints but mine",
          530: "Cold stove, ticking below", 600: "Knocks: the hatch lid", 700: "The plan: no basement",
          800: "The same kitchen, below", 880: "The stove is lit (blue flames)", 940: "Four plates, steaming",
          1025: "One chair pulled out", 1105: "I didn't go down (lid slams)", 1160: "Van: the meter reader",
          1215: "The windows light up, one by one", 1300: "Five (the fifth plate)"}
# stills re-rendered after a review get a new file name, so the page never shows a cached old copy
FIXED = {205: "v2", 1215: "v2", 1300: "v2",       # review rmxvq7rrn: blue torch + bleed, moonlit house, bread seated
         700: "v2"}                                  # review rmxvtv347: the plan pinched at its corner like the ref
NAME = "H1 styleframes v3 (rmxvtv347 fix: the plan held at 700)"
# --src DIR --suffix S --name N: compose another set (e.g. the Cycles stills) under new file names
if "--src" in sys.argv:
    SRC = sys.argv[sys.argv.index("--src") + 1]
    OUT = os.path.join(SRC, "ov")
    sfx = sys.argv[sys.argv.index("--suffix") + 1]
    FIXED = {f: sfx for f in LABELS}
    NAME = sys.argv[sys.argv.index("--name") + 1]
meta = json.load(open(META))
fr = sorted(int(f[:4]) for f in os.listdir(SRC) if f[:4].isdigit() and f.endswith(".png"))
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(REV, "stills"), exist_ok=True)
k = 540 / 540.0
fonts = (ImageFont.truetype(B.FONT, int(26 * k)), ImageFont.truetype(B.FONT, int(22 * k)),
         ImageFont.truetype(B.SANS, int(36 * k)), ImageFont.truetype(B.SANS, int(22 * k)),
         ImageFont.truetype(B.SANS, int(30 * k)))
items = []
for f in fr:
    im = B.frame(os.path.join(SRC, f"{f:04d}.png"), f, meta, fonts, random.Random(5))
    im.save(os.path.join(OUT, f"ov_{f:04d}.png"))
    fn = f"stills/{f:04d}" + (f"_{FIXED[f]}" if f in FIXED else "") + ".jpg"
    im.convert("RGB").save(os.path.join(REV, fn), quality=90)
    lab = LABELS.get(f, f"f{f}") + (" (fixed)" if f in FIXED and "--src" not in sys.argv else "")
    items.append({"file": fn, "frame": f, "label": lab})
json.dump({"name": NAME, "fps": 30, "frames": 1326, "mode": "stills",
           "stills": {"name": NAME, "items": items}}, open(os.path.join(REV, "review.json"), "w"), indent=1)
print(len(items), "stills")
