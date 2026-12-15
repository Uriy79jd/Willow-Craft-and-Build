"""A detailed stoneware coffee mug, shared by the room (on the desk) and the rig (in her hand).

Mug frame: origin at the middle of the base, Z up, the handle sticks out along +X.
A rust glaze with a cream glaze poured over the top (drips running down), an unglazed clay foot,
a rolled rim, a strap handle with a thumb rest, and coffee with a ring of crema inside.
Textures are drawn with PIL in the hand-drawn look (ink lines, flat colours, pencil hatching).
"""
import math
import os
import random

H = 0.098                      # height to the top of the rim
R = 0.041                      # body radius
COFFEE_Z = 0.080               # coffee surface
HANDLE_GRIP = (0.070, 0.0, 0.058)   # where her fingers wrap the handle
LIP = (-0.041, 0.0, 0.097)     # the bit of rim she drinks from (opposite the handle)

BODY = [(0.034, 0.007), (0.037, 0.014), (0.0398, 0.028), (0.0408, 0.050), (0.0413, 0.075),
        (0.0418, 0.090), (0.0420, 0.094)]
RIM = [(0.0420, 0.094), (0.0425, 0.0968), (0.0412, 0.0985), (0.0392, 0.0978), (0.0382, 0.0955)]
INNER = [(0.0382, 0.0955), (0.0378, 0.086), (0.0376, COFFEE_Z)]
FOOT = [(0.028, 0.0), (0.0315, 0.0006), (0.0335, 0.0035), (0.0340, 0.007)]
HANDLE = [(0.040, 0.0, 0.083), (0.052, 0.0, 0.0875), (0.064, 0.0, 0.083), (0.0715, 0.0, 0.071),
          (0.0735, 0.0, 0.056), (0.0705, 0.0, 0.041), (0.062, 0.0, 0.031), (0.050, 0.0, 0.027),
          (0.0395, 0.0, 0.029)]

RUST = (200, 100, 59)
RUST_D = (158, 72, 42)
CREAM = (240, 228, 200)
INK = (64, 46, 36)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    p = os.path.join(tex_dir, "mug_glaze.png")
    if os.path.exists(p) and not force:
        return
    rnd = random.Random(11)
    W, Hh = 1024, 512                 # u: round the mug (0 = handle side), v: up the side (0 = foot)
    im = Image.new("RGB", (W, Hh), RUST)
    d = ImageDraw.Draw(im)
    for _ in range(300):              # soft painted variation in the glaze
        x, y = rnd.randrange(W), rnd.randrange(Hh)
        r = rnd.randrange(14, 46)
        c = rnd.choice([(206, 106, 64), (192, 94, 55), (210, 112, 70), (186, 90, 52)])
        d.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=c)
    im = im.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(im)
    for _ in range(1100):             # pencil hatching, slanted, a shade darker
        x, y = rnd.randrange(W), rnd.randrange(Hh)
        l = rnd.randrange(6, 15)
        d.line((x, y, x + l * 0.35, y + l), fill=RUST_D, width=1)
    # the cream glaze poured over the top third, running down in drips with an ink edge
    top = Hh * 0.30                   # image y of the glaze line (image y 0 = top of the mug)
    edge = []
    for x in range(0, W + 1, 4):
        y = top + 10 * math.sin(x / W * 2 * math.pi * 5) + 6 * math.sin(x / W * 2 * math.pi * 13 + 1.0)
        edge.append((x, y))
    drips = []
    for k in range(16):
        cx = (k + rnd.random() * 0.6) * W / 16
        drips.append((cx, rnd.uniform(14, 22), rnd.uniform(25, 110)))
    poly = [(0, 0)] + edge + [(W, 0)]
    d.polygon(poly, fill=CREAM)
    for cx, w, ln in drips:
        y0 = top + 10 * math.sin(cx / W * 2 * math.pi * 5)
        d.rectangle((cx - w / 2, y0 - 4, cx + w / 2, y0 + ln - w / 2), fill=CREAM)
        d.ellipse((cx - w / 2, y0 + ln - w, cx + w / 2, y0 + ln), fill=CREAM)
    for _ in range(500):              # speckles of iron in the cream glaze
        x, y = rnd.randrange(W), rnd.randrange(int(top))
        r = rnd.choice((1, 1, 1, 2))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(150, 112, 80))
    # ink outline round the glaze edge and down each drip
    d.line(edge, fill=INK, width=3)
    for cx, w, ln in drips:
        y0 = top + 10 * math.sin(cx / W * 2 * math.pi * 5)
        d.line((cx - w / 2, y0 + 2, cx - w / 2, y0 + ln - w / 2), fill=INK, width=3)
        d.line((cx + w / 2, y0 + 2, cx + w / 2, y0 + ln - w / 2), fill=INK, width=3)
        d.arc((cx - w / 2, y0 + ln - w, cx + w / 2, y0 + ln), 0, 180, fill=INK, width=3)
    # a little painted sprig of leaves on the front (opposite the handle)
    fx, fy = W * 0.5, Hh * 0.62
    stem = [(fx - 40 + t * 80, fy + 18 * math.sin(t * math.pi)) for t in [i / 10 for i in range(11)]]
    d.line(stem, fill=(70, 86, 52), width=4)
    for i, t in enumerate((0.15, 0.35, 0.55, 0.75, 0.92)):
        px, py = fx - 40 + t * 80, fy + 18 * math.sin(t * math.pi)
        up = -1 if i % 2 else 1
        lx, ly = px + 6, py - up * 16
        d.ellipse((lx - 13, ly - 7, lx + 13, ly + 7), fill=(110, 140, 82), outline=INK, width=2)
        d.line((lx - 9, ly, lx + 9, ly), fill=(72, 96, 58), width=1)
    for dx in (-52, 52):
        d.ellipse((fx + dx - 5, fy - 5, fx + dx + 5, fy + 5), fill=CREAM, outline=INK, width=2)
    # a darker band where the glaze pools just above the foot, with an ink line under it
    d.rectangle((0, Hh - 26, W, Hh), fill=RUST_D)
    d.line((0, Hh - 26, W, Hh - 26), fill=INK, width=3)
    im.save(p)

    # unglazed clay foot: speckled tan with grit
    c = Image.new("RGB", (256, 256), (198, 168, 128))
    d = ImageDraw.Draw(c)
    for _ in range(900):
        x, y = rnd.randrange(256), rnd.randrange(256)
        d.point((x, y), fill=rnd.choice([(170, 140, 104), (120, 96, 74), (214, 188, 150)]))
    c.save(os.path.join(tex_dir, "mug_clay.png"))

    # coffee: dark brown centre, a mottled ring of crema, a little swirl of foam, an ink rim
    S = 512
    cf = Image.new("RGB", (S, S), (176, 120, 72))
    d = ImageDraw.Draw(cf)
    d.ellipse((S * 0.08, S * 0.08, S * 0.92, S * 0.92), fill=(122, 76, 44))
    d.ellipse((S * 0.2, S * 0.2, S * 0.8, S * 0.8), fill=(78, 46, 28))
    for _ in range(160):
        a = rnd.uniform(0, 2 * math.pi)
        rr = rnd.uniform(0.33, 0.47) * S
        x, y = S / 2 + rr * math.cos(a), S / 2 + rr * math.sin(a)
        r = rnd.randrange(4, 12)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([(196, 146, 92), (164, 112, 66), (210, 166, 112)]))
    sw = [(S / 2 + (40 + 3 * t) * math.cos(t * 0.35), S / 2 + (40 + 3 * t) * math.sin(t * 0.35)) for t in range(40)]
    d.line(sw, fill=(200, 152, 98), width=7)
    cf = cf.filter(ImageFilter.GaussianBlur(1.2))
    d = ImageDraw.Draw(cf)
    d.ellipse((S * 0.2, S * 0.2, S * 0.8, S * 0.8), outline=(58, 34, 22), width=3)
    d.ellipse((2, 2, S - 2, S - 2), outline=INK, width=8)
    cf.save(os.path.join(tex_dir, "mug_coffee.png"))


def materials(mat, tex_dir):
    return {"glaze": mat("MugGlaze", "#ffffff", 0.35, tex=os.path.join(tex_dir, "mug_glaze.png")),
            "clay": mat("MugClay", "#ffffff", 0.9, tex=os.path.join(tex_dir, "mug_clay.png")),
            "coffee": mat("MugCoffee", "#ffffff", 0.15, tex=os.path.join(tex_dir, "mug_coffee.png"))}


def _uv(b, fs, Mi, mode, v_fixed=None):
    """Mug-frame UVs: 'cyl' round and up the side, 'disc' straight down from above."""
    for f in fs:
        for l in f.loops:
            p = Mi @ l.vert.co
            if mode == "cyl":
                u = (math.atan2(p.y, p.x) / (2 * math.pi)) % 1.0
                v = p.z / H if v_fixed is None else v_fixed
                l[b.uv].uv = (u, v)
            else:
                l[b.uv].uv = (0.5 + p.x / (2 * INNER[-1][0]), 0.5 + p.y / (2 * INNER[-1][0]))


def geometry(b, C, M, group=None, seg=32):
    """Adds the mug to Builder b. M: 4x4 Matrix from mug frame to the builder's space."""
    from mathutils import Vector
    Mi = M.inverted()
    b.cur_group = group

    def lathe(prof, m, mode="cyl", v=None, **kw):
        fs = b.lathe((0, 0, 0), prof, m, seg=seg, rot=M, **kw)
        _uv(b, fs, Mi, mode, v)

    lathe(FOOT, C["clay"], v=0.02)
    lathe(BODY, C["glaze"], close_bottom=False)
    lathe(RIM, C["glaze"], close_bottom=False, v=0.995)
    lathe(INNER, C["glaze"], close_bottom=False, v=0.99)
    lathe([(INNER[-1][0], COFFEE_Z)], C["coffee"], mode="disc")
    # the strap handle: flat across the loop, thin from inside to out, joined with little fillets
    y_w = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    fs = b.tube([M @ Vector(p) for p in HANDLE], 0.0080, C["glaze"], seg=12, squash=(0.62, 1.25),
                up_hint=tuple(y_w))
    for f in fs:
        for l in f.loops:
            p = Mi @ l.vert.co
            l[b.uv].uv = (0.02 + 0.04 * (p.z / H), max(0.08, min(0.66, p.z / H)))
    for p, s in (((0.0405, 0.0, 0.083), (0.007, 0.011, 0.007)), ((0.0400, 0.0, 0.029), (0.007, 0.011, 0.007))):
        fs = b.sphere(M @ Vector(p), s, C["glaze"], seg=10, rings=6, rot=M.to_3x3())
        _uv(b, fs, Mi, "cyl")
    # thumb rest: a small flattened pad on top of the handle
    fs = b.sphere(M @ Vector((0.057, 0.0, 0.0905)), (0.008, 0.0095, 0.0032), C["glaze"], seg=12, rings=6,
                  rot=M.to_3x3())
    _uv(b, fs, Mi, "cyl", 0.9)
    b.cur_group = None
