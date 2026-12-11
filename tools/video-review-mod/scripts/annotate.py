"""Draw review strokes onto a frame: annotate.py in.png out.png strokes.json"""
import json, math, sys
from PIL import Image, ImageDraw

src, dst, spec = sys.argv[1], sys.argv[2], sys.argv[3]
img = Image.open(src).convert("RGB")
W, H = img.size
d = ImageDraw.Draw(img)
lw = max(4, W // 160)
for s in json.load(open(spec)):
    col = s["color"]
    pts = [(x * W, y * H) for x, y in s["points"]]
    if not pts:
        continue
    a, b = pts[0], pts[-1]
    if s["tool"] == "pen":
        if len(pts) > 1:
            d.line(pts, fill=col, width=lw, joint="curve")
        for p in pts[:: max(1, len(pts) // 40)]:
            d.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=col)
    elif s["tool"] in ("circle", "box"):
        box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
        (d.ellipse if s["tool"] == "circle" else d.rectangle)(box, outline=col, width=lw)
    elif s["tool"] == "arrow":
        d.line([a, b], fill=col, width=lw)
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        L = lw * 5
        for da in (2.6, -2.6):
            d.line([b, (b[0] + L * math.cos(ang + da), b[1] + L * math.sin(ang + da))], fill=col, width=lw)
img.save(dst)
