"""Action-anime thumbnail composite for igloo short #16.
    python3 render/igloo_thumb_comp.py RAW.png MASK.png OUT.png  (RAW from render/igloo_thumb.py, 1080x1920)"""
import math, os, random, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageChops

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")
BLACK = os.path.join(FONTS, "InterDisplay-Black.otf")
INK = (20, 22, 38)
raw, maskp, out = sys.argv[1], sys.argv[2], sys.argv[3]
im = Image.open(raw).convert("RGB")
hero = Image.open(maskp).convert("L").point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.MaxFilter(17))
bg = ImageChops.invert(hero).filter(ImageFilter.GaussianBlur(2))     # effects go behind the hero only
W, H = im.size
rnd = random.Random(16)

# grade: punchier contrast + saturation, cool shadows
im = ImageEnhance.Contrast(im).enhance(1.15)
im = ImageEnhance.Color(im).enhance(1.25)

# 1. glow burst behind the hero (warm core -> cyan), screen-blended under everything else
cx, cy = int(W * 0.44), int(H * 0.52)
burst = Image.new("RGB", (W, H), 0)
d = ImageDraw.Draw(burst)
for i in range(46):                                  # sun-ray wedges
    a = i / 46 * 2 * math.pi + rnd.uniform(-0.03, 0.03)
    w = rnd.uniform(0.018, 0.045)
    r = H * 1.2
    pts = [(cx, cy), (cx + r * math.cos(a - w), cy + r * math.sin(a - w)), (cx + r * math.cos(a + w), cy + r * math.sin(a + w))]
    d.polygon(pts, fill=(60, 130, 200) if i % 2 else (25, 60, 120))
burst = burst.filter(ImageFilter.GaussianBlur(6))
rad = Image.radial_gradient("L").resize((int(W * 1.6), int(W * 1.6)))
mask = Image.new("L", (W, H), 0)
mask.paste(ImageChops.invert(rad), (cx - rad.width // 2, cy - rad.height // 2))
burst = ImageChops.multiply(burst, Image.merge("RGB", [mask] * 3))
sky = Image.new("L", (W, H), 0)                      # only on the sky (dark, blue pixels), never on the hero
vfade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((0.66 - v / 255) / 0.14 * 255))))
px_src = ImageChops.multiply(bg, vfade)               # sky only: the igloo wall keeps its blocks
im = Image.composite(ImageChops.screen(im, burst), im, px_src)
core = Image.new("RGB", (W, H), 0)
ImageDraw.Draw(core).ellipse((cx - 330, cy - 420, cx + 330, cy + 300), fill=(255, 140, 50))
core = core.filter(ImageFilter.GaussianBlur(150))
im = Image.composite(ImageChops.screen(im, core), im, px_src)

# 2. manga focus lines converging on the hero, stopping well outside him
lines = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(lines)
for i in range(340):
    a = rnd.uniform(0, 2 * math.pi)
    r0 = rnd.uniform(0.38, 0.62) * H * (0.7 + 0.3 * abs(math.sin(a)))
    r1 = H * 1.3
    w = rnd.choice((3, 4, 6, 9, 12))
    x0, y0 = cx + r0 * math.cos(a), cy + r0 * math.sin(a)
    x1, y1 = cx + r1 * math.cos(a), cy + r1 * math.sin(a)
    n = math.atan2(y1 - y0, x1 - x0) + math.pi / 2
    d.polygon([(x0, y0), (x1 + w * math.cos(n), y1 + w * math.sin(n)), (x1 - w * math.cos(n), y1 - w * math.sin(n))], fill=rnd.randint(140, 235))
lines = ImageChops.multiply(lines, bg)
im = Image.composite(Image.new("RGB", (W, H), (235, 248, 255)), im, lines)
# warm rim light on the hero's upper-left edge (the glow side), cool rim on the right
inner = Image.open(maskp).convert("L").point(lambda v: 255 if v > 128 else 0)
for dx, dy, col in ((14, 14, (255, 190, 110)), (-12, 6, (120, 220, 255))):
    rim = ImageChops.subtract(inner, ImageChops.offset(inner, dx, dy)).filter(ImageFilter.GaussianBlur(3))
    im = Image.composite(ImageChops.screen(im, Image.new("RGB", (W, H), col)), im, rim.point(lambda v: int(v * 0.8)))

# 3. sparkle on the knife tip + flying snow chips with motion smears
def sparkle(img, x, y, s, col):
    g = Image.new("RGB", img.size, 0)
    dd = ImageDraw.Draw(g)
    for ang, L in ((0, s), (90, s), (45, s * 0.45), (135, s * 0.45)):
        a = math.radians(ang)
        for k in (1, -1):
            ex, ey = x + k * L * math.cos(a), y + k * L * math.sin(a)
            nx, ny = -math.sin(a) * s * 0.07, math.cos(a) * s * 0.07
            dd.polygon([(x + nx, y + ny), (ex, ey), (x - nx, y - ny)], fill=col)
    halo = g.filter(ImageFilter.GaussianBlur(s * 0.12))
    dd.ellipse((x - s * 0.12, y - s * 0.12, x + s * 0.12, y + s * 0.12), fill=(255, 255, 255))
    return ImageChops.screen(ImageChops.screen(img, g), halo)
im = sparkle(im, 340, 640, 150, (255, 244, 200))
chips = Image.new("RGBA", (W, H))
d = ImageDraw.Draw(chips)
for i in range(24):
    x, y = rnd.uniform(60, W - 60), rnd.uniform(H * 0.28, H * 0.62)
    if abs(x - cx) < 220 and abs(y - cy) < 420:
        continue
    s = rnd.uniform(8, 22)
    a = math.atan2(y - 640, x - 340)
    tail = s * rnd.uniform(4, 8)
    d.line([(x, y), (x - tail * math.cos(a), y - tail * math.sin(a))], fill=(235, 248, 255, 120), width=int(s * 0.7))
    pts = [(x + s * rnd.uniform(0.6, 1.0) * math.cos(t), y + s * rnd.uniform(0.6, 1.0) * math.sin(t))
           for t in [k * 2 * math.pi / 5 + rnd.uniform(0, 0.6) for k in range(5)]]
    d.polygon(pts, fill=(245, 251, 255, 255), outline=INK + (255,), width=4)
im.paste(chips, (0, 0), chips)

# 4. vignette
vig = ImageChops.invert(Image.radial_gradient("L").resize((int(W * 1.5), int(H * 1.25)))).point(lambda v: int(v * 0.55 + 115))
vm = Image.new("L", (W, H), 255)
vm.paste(vig.crop(((vig.width - W) // 2, (vig.height - H) // 2, (vig.width + W) // 2, (vig.height + H) // 2)))
im = ImageChops.multiply(im, Image.merge("RGB", [vm] * 3))

# 5. title: slanted, thick ink stroke, hard offset shadow (action anime)
def title(img, text, size, cxy, fill, shadow, rot=-6, stroke=16, grad=None):
    f = ImageFont.truetype(BLACK, size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    tw, th = r - l + 60, b - t + 60
    lay = Image.new("RGBA", (tw + 40, th + 40))
    dd = ImageDraw.Draw(lay)
    o = (30 - l, 30 - t)
    dd.text((o[0] + 16, o[1] + 16), text, font=f, fill=shadow, stroke_width=stroke, stroke_fill=shadow)
    dd.text(o, text, font=f, fill=INK, stroke_width=stroke, stroke_fill=INK)
    face = Image.new("L", lay.size, 0)
    ImageDraw.Draw(face).text(o, text, font=f, fill=255)
    if grad:                                          # vertical two-tone fill
        g = Image.new("RGB", lay.size)
        gd = ImageDraw.Draw(g)
        for yy in range(lay.height):
            k = min(1, max(0, (yy - o[1] - f.getbbox(text)[1]) / max(1, f.getbbox(text)[3] - f.getbbox(text)[1])))
            gd.line([(0, yy), (lay.width, yy)], fill=tuple(int(grad[0][c] + (grad[1][c] - grad[0][c]) * k) for c in range(3)))
        lay.paste(g, (0, 0), face)
    else:
        lay.paste(Image.new("RGB", lay.size, fill), (0, 0), face)
    lay = lay.rotate(rot, resample=Image.BICUBIC, expand=True)
    img.paste(lay, (int(cxy[0] - lay.width / 2), int(cxy[1] - lay.height / 2)), lay)
    return img

im = im.convert("RGBA")
im = title(im, "−40°C", 250, (W * 0.5, 230), None, (0, 170, 255, 255), grad=((255, 255, 255), (150, 225, 255)))
im = title(im, "OUTSIDE", 92, (W * 0.38, 405), (190, 235, 255), (0, 120, 220, 255), stroke=12)
im = title(im, "+16°C INSIDE?!", 118, (W * 0.52, 1625), None, (230, 40, 40, 255), rot=-5, stroke=14,
           grad=((255, 236, 120), (255, 130, 40)))
im = title(im, "…AND IT'S MADE OF SNOW", 62, (W * 0.5, 1765), (255, 255, 255), (0, 120, 220, 255), rot=-5, stroke=10)
im.convert("RGB").save(out, quality=95)
print("saved", out)
