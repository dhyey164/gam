"""Procedural 2D cel-style cartoon short: a man walking his dog down the street.
Writes raw RGB frames to stdout (pipe into ffmpeg)."""
import math, random, sys, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS = 1080, 1920, 30
DUR = 10.5
INK = (28, 20, 18)
SKIN = (232, 176, 132)
COAT = (122, 74, 48)
COAT_D = (84, 50, 34)
TROUS = (66, 52, 48)
SCARF = (196, 52, 40)
DOG = (214, 158, 70)
DOG_D = (160, 108, 44)
HARN = (238, 228, 206)
HANDLE = (70, 44, 30)

FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
timing = json.load(open(sys.argv[1]))  # caption words: [[word, start, end], ...]

# ---------- helpers ----------
def lerp(a, b, t): return a + (b - a) * t
def ease(t): t = max(0, min(1, t)); return t * t * (3 - 2 * t)

class Cam:
    def __init__(s, cx, cy, z): s.cx, s.cy, s.z = cx, cy, z
    def p(s, x, y): return ((x - s.cx) * s.z + W / 2, (y - s.cy) * s.z + H / 2)

frame_seed = 0
def boil(pts, cam, key, amp=1.4):
    r = random.Random(hash((frame_seed // 2, key)) & 0xffffffff)
    a = amp * (0.6 + 0.4 * min(cam.z, 3))
    return [(x + r.uniform(-a, a), y + r.uniform(-a, a)) for x, y in pts]

def shape(d, cam, pts, fill, key, ow=5, outline=True):
    sp = boil([cam.p(*q) for q in pts], cam, key)
    w = max(2, int(ow * cam.z ** 0.8))
    d.polygon(sp, fill=fill, outline=INK if outline else None, width=w if outline else 0)
    return sp

def limb(d, cam, pts, color, thick, key):
    sp = boil([cam.p(*q) for q in pts], cam, key)
    t = thick * cam.z
    o = max(3, int(5 * cam.z ** 0.8))
    d.line(sp, fill=INK, width=int(t + 2 * o), joint="curve")
    for q in (sp[0], sp[-1]):
        r = (t + 2 * o) / 2; d.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=INK)
    d.line(sp, fill=color, width=int(t), joint="curve")
    for q in (sp[0], sp[-1]):
        r = t / 2; d.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=color)

def ellipse_pts(cx, cy, rx, ry, n=28, rot=0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        out.append((cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)))
    return out

def rot(pt, c, a):
    dx, dy = pt[0] - c[0], pt[1] - c[1]
    return (c[0] + dx * math.cos(a) - dy * math.sin(a), c[1] + dx * math.sin(a) + dy * math.cos(a))

def hatch(img, sp, color, spacing, width, angle=0.8):
    xs, ys = [p[0] for p in sp], [p[1] for p in sp]
    x0, y0, x1, y1 = int(min(xs)) - 2, int(min(ys)) - 2, int(max(xs)) + 2, int(max(ys)) + 2
    x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0: return
    bw, bh = x1 - x0, y1 - y0
    mask = Image.new("L", (bw, bh), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - x0, y - y0) for x, y in sp], fill=255)
    lines = Image.new("L", (bw, bh), 0)
    ld = ImageDraw.Draw(lines)
    s = max(4, spacing)
    k = math.tan(angle)
    for i in range(-bh, bw + bh, int(s)):
        ld.line([(i, 0), (i - bh * k, bh)], fill=255, width=max(1, width))
    m = ImageChops.multiply(mask, lines)
    img.paste(Image.new("RGB", (bw, bh), color), (x0, y0), m)

# ---------- static textures ----------
random.seed(7)
grain = Image.effect_noise((W, H), 22).convert("L")
paper = Image.merge("RGB", [grain] * 3)
vign = Image.new("L", (W, H), 0)
vd = ImageDraw.Draw(vign)
for i in range(40):
    t = i / 40
    vd.ellipse([-W * 0.4 + t * W * 0.35, -H * 0.25 + t * H * 0.2, W * 1.4 - t * W * 0.35, H * 1.25 - t * H * 0.2], fill=int(150 * (1 - t)))
vign = vign.filter(ImageFilter.GaussianBlur(60))

def sky():
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    top, mid, low = (236, 168, 112), (246, 200, 140), (250, 222, 170)
    for y in range(H):
        t = y / H
        c = tuple(int(lerp(top[i], mid[i], t / 0.5)) if t < 0.5 else int(lerp(mid[i], low[i], (t - 0.5) / 0.5)) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([230 - 420, 760 - 420, 230 + 420, 760 + 420], fill=150)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img.paste(Image.new("RGB", (W, H), (255, 236, 190)), (0, 0), glow)
    d = ImageDraw.Draw(img)
    d.ellipse([230 - 120, 760 - 120, 230 + 120, 760 + 120], fill=(255, 240, 200))
    return img
SKY = sky()

# ---------- world ----------
rnd = random.Random(3)
PAL = [(201, 116, 74), (181, 96, 58), (216, 154, 95), (168, 90, 60), (190, 128, 82)]
buildings, s = [], -900
while s < 3600:
    w = rnd.randint(230, 360); h = rnd.randint(480, 820)
    buildings.append(dict(s=s, w=w, h=h, c=rnd.choice(PAL), bakery=False, seed=rnd.random()))
    s += w + rnd.randint(0, 20)
# make one a bakery that passes during shot 2
for b in buildings:
    if 700 < b["s"] < 1100: b["bakery"] = True; b["c"] = (222, 170, 110); break
far = [(x, rnd.randint(250, 520), rnd.randint(140, 260)) for x in range(-1500, 4500, 170)]
LAMPS = [200, 1150, 2150]
BENCH = 2040

def walk_d(t):
    v, stop0, stop1 = 230, 7.8, 8.7
    if t < stop0: return v * t
    u = min(t, stop1) - stop0; L = stop1 - stop0
    return v * stop0 + v * (u - u * u / (2 * L))

def draw_world(img, d, cam, dist):
    # far skyline (parallax .35)
    for i, (x, h, w) in enumerate(far):
        X = x - dist * 0.35
        shape(d, cam, [(X, -10), (X, -h - 380), (X + w, -h - 380), (X + w, -10)], (222, 150, 104), ("far", i), ow=3, outline=False)
    # buildings (parallax .9)
    for i, b in enumerate(buildings):
        X = b["s"] - dist * 0.9
        x0, x1, top = X, X + b["w"], -20 - b["h"]
        if (x1 - cam.cx) * cam.z + W / 2 < -50 or (x0 - cam.cx) * cam.z + W / 2 > W + 50: continue
        sp = shape(d, cam, [(x0, -20), (x0, top), (x1, top), (x1, -20)], b["c"], ("b", i))
        hatch(img, [cam.p(x1 - b["w"] * 0.22, -20), cam.p(x1 - b["w"] * 0.22, top), cam.p(x1, top), cam.p(x1, -20)], tuple(int(v * 0.8) for v in b["c"]), 9 * cam.z, max(1, int(1.4 * cam.z)))
        shape(d, cam, [(x0 - 10, top), (x0 - 10, top - 26), (x1 + 10, top - 26), (x1 + 10, top)], tuple(int(v * 0.75) for v in b["c"]), ("cor", i))
        r = random.Random(b["seed"])
        cols = max(2, int(b["w"] // 95)); gx = b["w"] / cols
        rows = int((b["h"] - 320) // 150)
        for cc in range(cols):
            for rr in range(rows):
                wx, wy = x0 + gx * cc + gx * 0.28, top + 70 + rr * 150
                lit = r.random() < 0.25
                shape(d, cam, [(wx, wy), (wx + gx * 0.44, wy), (wx + gx * 0.44, wy + 90), (wx, wy + 90)], (255, 214, 140) if lit else (92, 58, 44), ("w", i, cc, rr), ow=3)
        if b["bakery"]:
            ax0, ax1 = x0 + 15, x1 - 15
            for k in range(8):
                sx = lerp(ax0, ax1, k / 8); ex = lerp(ax0, ax1, (k + 1) / 8)
                shape(d, cam, [(sx, -300), (ex, -300), (ex + 8, -230), (sx + 8, -230)], (200, 60, 46) if k % 2 == 0 else (250, 232, 200), ("aw", k), ow=3)
            shape(d, cam, [(ax0 + 20, -215), (ax1 - 20, -215), (ax1 - 20, -60), (ax0 + 20, -60)], (255, 216, 150), ("bw", i))
            for k in range(5):
                lx = lerp(ax0 + 50, ax1 - 50, k / 4)
                shape(d, cam, ellipse_pts(lx, -95, 26, 14, 14), (196, 128, 60), ("loaf", k), ow=3)
        else:
            dx = x0 + b["w"] * 0.4
            shape(d, cam, [(dx, -20), (dx, -190), (dx + 80, -190), (dx + 80, -20)], (96, 52, 36), ("door", i))
    # sidewalk + road (parallax 1)
    shape(d, cam, [(-3000, -22), (5000, -22), (5000, 130), (-3000, 130)], (228, 196, 150), "walk", outline=False)
    d.line([cam.p(-3000, -22), cam.p(5000, -22)], fill=INK, width=max(2, int(4 * cam.z)))
    for k in range(-8, 40):
        x = k * 190 - (dist % 190)
        d.line([cam.p(x, -22), cam.p(x - 60, 130)], fill=(196, 160, 116), width=max(2, int(3 * cam.z)))
    shape(d, cam, [(-3000, 130), (5000, 130), (5000, 165), (-3000, 165)], (206, 170, 128), "curb")
    shape(d, cam, [(-3000, 165), (5000, 165), (5000, 1400), (-3000, 1400)], (122, 96, 84), "road", outline=False)
    for k in range(-6, 30):
        x = k * 420 - (dist * 1.0 % 420)
        shape(d, cam, [(x, 420), (x + 200, 420), (x + 190, 440), (x - 10, 440)], (232, 208, 160), ("dash", k), ow=2, outline=False)
    # lamps & bench
    for i, L in enumerate(LAMPS):
        X = L - dist * 0.9
        limb(d, cam, [(X, -30), (X, -820)], (56, 44, 40), 14, ("lamp", i))
        shape(d, cam, [(X - 40, -820), (X + 40, -820), (X + 26, -890), (X - 26, -890)], (255, 222, 150), ("lh", i))
    X = BENCH - dist * 0.9
    shape(d, cam, [(X - 130, -110), (X + 130, -110), (X + 130, -90), (X - 130, -90)], (120, 72, 44), "seat")
    shape(d, cam, [(X - 130, -200), (X + 130, -200), (X + 130, -150), (X - 130, -150)], (120, 72, 44), "back")
    for k, lx in enumerate((X - 110, X + 110)):
        limb(d, cam, [(lx, -200), (lx, -22)], (50, 40, 36), 10, ("bl", k))

# ---------- characters ----------
MAN_X, DOG_X = 0, 290

def man_hand(dist):
    bob = -abs(math.sin(dist / 260 * math.pi)) * 8
    return (MAN_X + 168, -338 + bob)

def draw_man(img, d, cam, dist, look_down=0.0, smile=0.0, t=0):
    ph = dist / 260 * math.pi
    bob = -abs(math.sin(ph)) * 8
    ox, oy = MAN_X, bob
    P = lambda x, y: (ox + x, oy + y)
    # back arm
    b = -0.45 * math.sin(ph)
    sh = P(-12, -455)
    el = (sh[0] + math.sin(b) * 95, sh[1] + math.cos(b) * 95)
    hd = (el[0] + math.sin(b + 0.35) * 85, el[1] + math.cos(b + 0.35) * 85)
    limb(d, cam, [sh, el, hd], COAT_D, 30, "barm")
    # legs
    for k, sgn in ((0, -1), (1, 1)):
        a = 0.38 * math.sin(ph) * sgn
        hip = (ox + 0, -250 + bob)
        knee_bend = max(0, -math.sin(ph) * sgn) * 0.5
        kn = (hip[0] + math.sin(a) * 125, hip[1] + math.cos(a) * 125)
        ft = (kn[0] + math.sin(a - knee_bend) * 125, min(-12, kn[1] + math.cos(a - knee_bend) * 125))
        col = TROUS if k else tuple(int(v * 0.8) for v in TROUS)
        limb(d, cam, [hip, kn, ft], col, 36, ("leg", k))
        shape(d, cam, [(ft[0] - 22, ft[1] - 14), (ft[0] + 40, ft[1] - 10), (ft[0] + 46, ft[1] + 10), (ft[0] - 22, ft[1] + 10)], (40, 28, 24), ("shoe", k))
    # coat
    coat = [P(-38, -488), P(40, -488), P(62, -440), P(72, -300), P(84, -228), P(-74, -222), P(-62, -300), P(-52, -440)]
    sp = shape(d, cam, coat, COAT, "coat")
    hatch(img, [cam.p(*P(-62, -440)), cam.p(*P(-20, -470)), cam.p(*P(-10, -222)), cam.p(*P(-74, -222))], COAT_D, 10 * cam.z, max(1, int(1.6 * cam.z)), 0.6)
    for k in range(3):
        bx, by = P(52, -420 + k * 60)
        shape(d, cam, ellipse_pts(bx, by, 6, 6, 10), (40, 28, 24), ("btn", k), ow=2)
    # scarf tail
    wv = math.sin(t * 6) * 10
    shape(d, cam, [P(-8, -492), P(10, -480), P(-55 + wv, -418), P(-78 + wv, -428)], SCARF, "stail")
    # head (rotates for look_down)
    neck = P(18, -490)
    R = lambda pts: [rot(P(*q), neck, look_down) for q in pts]
    shape(d, cam, R([(5, -500), (32, -500), (30, -478), (6, -478)]), SKIN, "neck")
    head = R([(-22, -600), (-28, -545), (-12, -508), (24, -492), (56, -496), (64, -514), (60, -528), (98, -540), (68, -562), (74, -580), (62, -604)])
    hs = shape(d, cam, head, SKIN, "head")
    hatch(img, [cam.p(*q) for q in R([(-22, -600), (-28, -545), (-12, -508), (12, -500), (5, -600)])], (190, 128, 90), 7 * cam.z, max(1, int(1.2 * cam.z)), 0.9)
    shape(d, cam, R(ellipse_pts(0, -548, 12, 16, 14)), (220, 158, 116), "ear", ow=3)
    # glasses: round dark lens + arm
    gs = [cam.p(*q) for q in R([(40, -562), (2, -556)])]
    d.line(gs, fill=INK, width=max(2, int(4 * cam.z)))
    shape(d, cam, R(ellipse_pts(56, -560, 15, 15, 18)), (24, 22, 30), "lens", ow=4)
    hl = cam.p(*R([(51, -566)])[0]); r = 3.5 * cam.z
    d.ellipse([hl[0] - r, hl[1] - r, hl[0] + r, hl[1] + r], fill=(220, 220, 230))
    # heavy brow
    d.line([cam.p(*q) for q in R([(36, -580), (58, -584), (80, -578)])], fill=INK, width=max(3, int(8 * cam.z)), joint="curve")
    # mouth
    m0, m1 = R([(46, -512), (62, -516)])
    mid = R([(54, -514 + 6 * smile)])[0]
    d.line([cam.p(*m0), cam.p(*mid), cam.p(*m1)], fill=INK, width=max(2, int(3.5 * cam.z)), joint="curve")
    # cap
    shape(d, cam, R([(-30, -592), (-26, -622), (36, -642), (70, -620), (104, -606), (100, -596), (62, -598)]), (78, 66, 58), "cap")
    # scarf wrap
    shape(d, cam, R([(-6, -500), (40, -502), (44, -476), (-10, -472)]), SCARF, "scarf")
    # front arm to harness handle
    hand = man_hand(dist)
    sh = P(18, -458)
    el = (lerp(sh[0], hand[0], 0.5) - 10, lerp(sh[1], hand[1], 0.5) + 28)
    limb(d, cam, [sh, el, hand], COAT, 30, "farm")
    shape(d, cam, ellipse_pts(hand[0], hand[1], 16, 14, 14), SKIN, "hand", ow=4)

def draw_dog(img, d, cam, dist, look_up=0.0, t=0, hand=None):
    ph = dist / 200 * math.pi
    bob = -abs(math.sin(ph)) * 5
    ox, oy = DOG_X, bob
    P = lambda x, y: (ox + x, oy + y)
    # far legs
    for k, (lx, sg) in enumerate(((70, 1), (-90, -1))):
        a = 0.42 * math.sin(ph + math.pi) * sg
        hip = P(lx, -150); ft = (hip[0] + math.sin(a) * 140, -14)
        limb(d, cam, [hip, ((hip[0] + ft[0]) / 2, (hip[1] + ft[1]) / 2), ft], DOG_D, 26, ("dfl", k))
    # tail
    wag = math.sin(t * 11) * 22
    limb(d, cam, [P(-125, -195), P(-160, -225 + wag * 0.3), P(-190 + wag * 0.4, -262 + wag)], DOG, 18, "tail")
    # body
    body = ellipse_pts(0, -178, 135, 58, 30)
    body = [P(x + (12 if x > 60 and y > -178 else 0), y + (14 if x > 40 and y > -178 else 0)) for x, y in body]
    sp = shape(d, cam, body, DOG, "dbody")
    hatch(img, [cam.p(*P(-130, -175)), cam.p(*P(120, -175)), cam.p(*P(140, -130)), cam.p(*P(-120, -128))], DOG_D, 9 * cam.z, max(1, int(1.4 * cam.z)), 0.7)
    # near legs
    for k, (lx, sg) in enumerate(((95, 1), (-70, -1))):
        a = 0.42 * math.sin(ph) * sg
        hip = P(lx, -150); ft = (hip[0] + math.sin(a) * 140, -12)
        limb(d, cam, [hip, ((hip[0] + ft[0]) / 2 + 6 * sg, (hip[1] + ft[1]) / 2), ft], DOG, 28, ("dnl", k))
        shape(d, cam, ellipse_pts(ft[0] + 8, ft[1] - 2, 20, 10, 12), DOG, ("paw", k), ow=4)
    # harness straps
    shape(d, cam, [P(62, -232), P(84, -232), P(98, -120), P(76, -118)], HARN, "strap1")
    shape(d, cam, [P(-30, -234), P(-8, -234), P(-2, -122), P(-24, -122)], HARN, "strap2")
    shape(d, cam, [P(-32, -238), P(86, -238), P(86, -222), P(-32, -222)], HARN, "strapT")
    # rigid handle up to man's hand
    if hand:
        a0, a1 = P(-20, -236), P(40, -236)
        limb(d, cam, [a0, (hand[0] + 6, hand[1] + 4)], HANDLE, 10, "h1")
        limb(d, cam, [a1, (hand[0] + 16, hand[1] + 8)], HANDLE, 10, "h2")
    # head (rotates)
    neckc = P(105, -225)
    R = lambda pts: [rot(P(*q), neckc, -look_up) for q in pts]
    shape(d, cam, R([(90, -240), (130, -290), (160, -250), (120, -200)]), DOG, "dneck")
    shape(d, cam, R(ellipse_pts(150, -272, 46, 42, 22)), DOG, "skull")
    shape(d, cam, R([(165, -282), (218, -262), (216, -238), (172, -232), (150, -245)]), DOG, "snout")
    shape(d, cam, R(ellipse_pts(214, -258, 10, 8, 12)), INK, "nose", ow=2)
    d.line([cam.p(*q) for q in R([(212, -240), (196, -238), (182, -244)])], fill=INK, width=max(2, int(3 * cam.z)))
    ey = R([(162, -282)])[0]; ep = cam.p(*ey); r = 7 * cam.z
    d.ellipse([ep[0] - r, ep[1] - r, ep[0] + r, ep[1] + r], fill=INK)
    r2 = 2.5 * cam.z; d.ellipse([ep[0] - r2 + 2 * cam.z, ep[1] - r2 - 2 * cam.z, ep[0] + r2 + 2 * cam.z, ep[1] + r2 - 2 * cam.z], fill=(255, 255, 255))
    d.line([cam.p(*q) for q in R([(150, -298), (172, -296)])], fill=INK, width=max(2, int(4 * cam.z)))
    flop = math.sin(ph * 2) * 4
    shape(d, cam, R([(128, -306), (146, -300), (140, -236 + flop), (116, -240 + flop)]), DOG_D, "ear")

# ---------- shots ----------
SHOTS = [  # (t0, t1, cam0, cam1)
    (0.0, 2.05, (330, -220, 2.35), (310, -210, 2.6)),
    (2.05, 5.25, (210, -520, 1.0), (210, -510, 1.06)),
    (5.25, 7.8, (45, -545, 2.9), (52, -555, 4.3)),
    (7.8, DUR, (220, -380, 1.85), (215, -385, 2.15)),
]

def caption(img, t):
    word = None
    for w, s0, s1 in timing:
        if s0 <= t < s1 + 0.12: word = (w, s0)
    if not word: return
    w, s0 = word
    age = t - s0
    sc = 1.0 + 0.1 * math.sin(min(1, age / 0.1) * math.pi)
    d = ImageDraw.Draw(img)
    txt = w.upper()
    base = 112
    while True:
        f = ImageFont.truetype(FONT, base)
        bb = d.textbbox((0, 0), txt, font=f, stroke_width=12)
        if bb[2] - bb[0] <= 900 or base < 50: break
        base -= 4
    f = ImageFont.truetype(FONT, int(base * sc))
    bb = d.textbbox((0, 0), txt, font=f, stroke_width=int(12 * sc))
    x = (W - (bb[2] - bb[0])) / 2 - bb[0]; y = H * 0.70 - (bb[3] - bb[1]) / 2 - bb[1]
    d.text((x + 6, y + 10), txt, font=f, fill=(0, 0, 0), stroke_width=int(12 * sc), stroke_fill=(0, 0, 0))
    d.text((x, y), txt, font=f, fill=(255, 214, 10), stroke_width=int(12 * sc), stroke_fill=(0, 0, 0))

def tag(img, text):
    f = ImageFont.truetype(FONT, 52)
    d = ImageDraw.Draw(img)
    d.text((70, 170), text, font=f, fill=(255, 244, 222), stroke_width=7, stroke_fill=INK)

out = sys.stdout.buffer
n = int(DUR * FPS)
for fi in range(n):
    frame_seed = fi
    t = fi / FPS
    si = next(i for i, s in enumerate(SHOTS) if s[0] <= t < s[1] or i == len(SHOTS) - 1)
    t0, t1, c0, c1 = SHOTS[si]
    u = ease((t - t0) / (t1 - t0))
    cam = Cam(*(lerp(a, b, u) for a, b in zip(c0, c1)))
    dist = walk_d(t)
    img = SKY.copy()
    d = ImageDraw.Draw(img)
    draw_world(img, d, cam, dist)
    look_up = 0.55 * ease((t - 8.4) / 0.6)
    look_down = 0.22 * ease((t - 8.6) / 0.6)
    smile = ease((t - 8.9) / 0.5)
    hand = man_hand(dist)
    draw_dog(img, d, cam, dist, look_up=look_up, t=t, hand=hand)
    draw_man(img, d, cam, dist, look_down=look_down, smile=smile, t=t)
    # warm grade, grain, vignette
    img = Image.blend(img, ImageChops.multiply(img, paper.point(lambda v: 200 + v // 4)), 0.5)
    img.paste(Image.new("RGB", (W, H), (40, 18, 8)), (0, 0), vign)
    if 2.3 <= t < 5.25: tag(img, "6:00 AM")
    caption(img, t)
    out.write(img.tobytes())
    if fi % 30 == 0: print(f"frame {fi}/{n}", file=sys.stderr)
