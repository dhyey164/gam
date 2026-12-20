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
    im.convert("RGB").save(os.path.join(REV, "stills", f"{f:04d}.jpg"), quality=90)
    items.append({"file": f"stills/{f:04d}.jpg", "frame": f, "label": LABELS.get(f, f"f{f}")})
json.dump({"name": "H1 styleframes v1 (lit set)", "fps": 30, "frames": 1326, "mode": "stills",
           "stills": {"name": "H1 styleframes v1", "items": items}}, open(os.path.join(REV, "review.json"), "w"), indent=1)
print(len(items), "stills")
