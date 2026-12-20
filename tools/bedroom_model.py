"""Bedroom set, remade with detail in the hand-drawn look: bed with a channel-tufted headboard, piped mattress,
printed pillow cases and turned legs; the walnut nightstand with a drawer, globe lamp, alarm clock, glass of water,
mug and books; the dresser with panelled drawers, keyholes and brass pulls, a vase of dried flowers, a framed
photo and a trinket dish; framed prints with mats and glass; and the bedroom rug with fringe.
The bed's mattress, pillows and frame keep their old sizes, because the duvet and her getting into bed fit them.
"""
import math
import os
import random

import living_model as LV

INK = (52, 40, 34)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    marker = os.path.join(tex_dir, "bed_headboard.png")
    if os.path.exists(marker) and not force:
        return
    rnd = random.Random(12)
    P = lambda n: os.path.join(tex_dir, n)  # noqa: E731

    # headboard fabric: caramel wool with a fine twill and pencil hatching
    S = 512
    im = Image.new("RGB", (S, S), (176, 112, 66))
    LV._mottle(im, rnd, [(186, 122, 74), (164, 102, 58)], 60, 30, 80, 90, 14)
    d = ImageDraw.Draw(im)
    for k in range(0, S * 2, 6):
        d.line((k, 0, k - S, S), fill=(160, 100, 58), width=1)
    LV._hatch(d, rnd, S, S, (140, 86, 48), 700, 6, 0.3)
    im.save(P("bed_headboard.png"))

    # pillow cases: mustard with a ticking stripe border; plum with embroidered sprigs; white cotton with a scalloped hem
    def case(base, name, kind):
        W, H = 512, 256
        im = Image.new("RGB", (W, H), base)
        LV._mottle(im, rnd, [tuple(min(255, c + 10) for c in base), tuple(max(0, c - 10) for c in base)], 40, 16, 40, 110, 6)
        d = ImageDraw.Draw(im)
        LV._hatch(d, rnd, W, H, tuple(max(0, c - 24) for c in base), 500, 6, 0.3)
        if kind == "border":
            for inset in (18, 30):
                d.rectangle((inset, inset, W - inset, H - inset), outline=(250, 238, 206), width=5)
            d.rectangle((24, 24, W - 24, H - 24), outline=INK, width=2)
        elif kind == "sprigs":
            for j in range(3):
                for i in range(6):
                    x, y = 40 + i * 86 + (40 if j % 2 else 0), 50 + j * 76
                    d.line((x, y + 18, x, y - 14), fill=(214, 196, 150), width=3)
                    for s in (-1, 1):
                        d.ellipse((x + s * 4 - 7, y - 6 - 4, x + s * 4 + 7, y - 6 + 4), fill=(196, 214, 170))
                    d.ellipse((x - 6, y - 22, x + 6, y - 10), fill=(244, 196, 210), outline=INK, width=1)
        else:
            for x in range(0, W, 24):
                d.arc((x, H - 30, x + 24, H - 6), 0, 180, fill=(196, 186, 170), width=3)
            for x in range(10, W, 40):
                d.line((x, 10, x + 6, 22), fill=(214, 206, 192), width=2)
        d.rectangle((0, 0, W - 1, H - 1), outline=INK, width=5)
        im.save(P(name))
    case((224, 177, 63), "bed_pillow_mustard.png", "border")
    case((109, 90, 134), "bed_pillow_plum.png", "sprigs")
    case((238, 233, 224), "bed_pillow_white.png", "hem")

    # mattress ticking: soft cream with quilt diamonds
    S = 256
    im = Image.new("RGB", (S, S), (236, 230, 220))
    d = ImageDraw.Draw(im)
    for k in range(-S, S * 2, 32):
        d.line((k, 0, k + S, S), fill=(216, 208, 196), width=2)
        d.line((k, S, k + S, 0), fill=(216, 208, 196), width=2)
    for x in range(0, S, 32):
        for y in range(0, S, 32):
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(196, 186, 172))
    im.save(P("bed_ticking.png"))

    # walnut: dark brown boards with grain
    W, H = 512, 512
    im = Image.new("RGB", (W, H), (107, 70, 50))
    LV._mottle(im, rnd, [(116, 78, 56), (96, 62, 44)], 60, 20, 70, 110, 10)
    d = ImageDraw.Draw(im)
    for k in range(46):
        y = rnd.randrange(H)
        amp, ph = rnd.uniform(2, 7), rnd.uniform(0, 6.28)
        d.line([(x, y + amp * math.sin(x / 46 + ph)) for x in range(-10, W + 11, 8)],
               fill=rnd.choice([(84, 52, 36), (92, 58, 40), (128, 88, 62)]), width=rnd.choice((1, 2)))
    im.save(P("bed_walnut.png"))

    # a photo for the frame on the dresser: two figures on a hill under a big sun, in flat colours
    W, H = 256, 320
    im = Image.new("RGB", (W, H), (244, 222, 176))
    d = ImageDraw.Draw(im)
    d.ellipse((60, 40, 200, 180), fill=(236, 160, 90))
    d.pieslice((-120, 170, 380, 520), 180, 360, fill=(132, 162, 104), outline=INK, width=3)
    for x, c in ((105, (196, 88, 58)), (150, (70, 96, 140))):
        d.ellipse((x - 12, 160, x + 12, 184), fill=(238, 200, 170), outline=INK, width=2)
        d.rectangle((x - 14, 186, x + 14, 236), fill=c, outline=INK, width=2)
    d.rectangle((0, 0, W - 1, H - 1), outline=(250, 246, 238), width=14)
    im.save(P("bed_photo.png"))

    # alarm clock face
    S = 128
    im = Image.new("RGB", (S, S), (246, 240, 226))
    d = ImageDraw.Draw(im)
    for k in range(12):
        a = 2 * math.pi * k / 12
        r0 = 46 if k % 3 else 40
        d.line((64 + r0 * math.cos(a), 64 + r0 * math.sin(a), 64 + 54 * math.cos(a), 64 + 54 * math.sin(a)), fill=INK,
               width=3 if k % 3 == 0 else 2)
    d.line((64, 64, 64 + 26, 64 - 18), fill=INK, width=4)
    d.line((64, 64, 64 - 6, 64 - 40), fill=INK, width=3)
    d.ellipse((60, 60, 68, 68), fill=(196, 88, 58))
    d.ellipse((2, 2, S - 3, S - 3), outline=INK, width=4)
    im.save(P("bed_clock.png"))


def materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    C = dict(LV.materials(mat, tex_dir))
    C.update({"headboard": mat("BedHeadboard", "#ffffff", 0.9, tex=T("bed_headboard.png")),
              "hb_dark": mat("BedHeadboardSeam", "#7a4a2a", 0.9),
              "p_mustard": mat("BedPillowMustard", "#ffffff", 0.95, tex=T("bed_pillow_mustard.png")),
              "p_plum": mat("BedPillowPlum", "#ffffff", 0.95, tex=T("bed_pillow_plum.png")),
              "p_white": mat("BedPillowWhite", "#ffffff", 0.95, tex=T("bed_pillow_white.png")),
              "ticking": mat("BedTicking", "#ffffff", 0.95, tex=T("bed_ticking.png")),
              "sheet": mat("BedSheet", "#ece6dc", 0.95),
              "walnut_t": mat("BedWalnut", "#ffffff", 0.55, tex=T("bed_walnut.png")),
              "photo": mat("BedPhoto", "#ffffff", 0.6, tex=T("bed_photo.png")),
              "clock": mat("BedClockFace", "#ffffff", 0.4, tex=T("bed_clock.png")),
              "enamel": mat("BedEnamelRed", "#c8503a", 0.35),
              "water": mat("BedWater", "#8fc4d8", 0.05),
              "glass": mat("BedGlass", "#cfe7ea", 0.05),
              "vase": mat("BedVase", "#7aa0c4", 0.3),
              "pampas": mat("BedPampas", "#e6d4b0", 0.9),
              "lavender": mat("BedLavender", "#8d7bb6", 0.9),
              "stalk": mat("BedStalk", "#a99266", 0.9),
              "dish": mat("BedDish", "#e9b7a6", 0.3),
              "gold": mat("BedGold", "#d8b25e", 0.3, metal=0.6),
              "pearl": mat("BedPearl", "#f6f1e8", 0.2)})
    return C


def _turned_leg(b, C, x, y, h, m):
    k = h / 0.14
    b.lathe((x, y, 0.0), [(0.018, 0.0), (0.02, 0.012 * k)], C["brass"], seg=12)
    b.lathe((x, y, 0.012 * k), [(0.019, 0.0), (0.024, 0.03 * k), (0.03, 0.06 * k), (0.026, 0.09 * k), (0.034, 0.11 * k),
                                (0.036, 0.128 * k)], m, seg=14, close_top=True)


# ------------------------------------------------------------------ bed
def bed(b, C, x0, x1, y0, y1):
    from mathutils import Vector
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    W, L = x1 - x0, y1 - y0
    wt = C["walnut_t"]
    # the frame: side rails and a footboard rail, each with a routed line, on turned legs
    b.box((cx, cy, 0.22), (W, L, 0.16), wt, bevel=0.02, tile=0.8)
    for s in (-1, 1):
        b.box((cx + s * (W / 2 + 0.001), cy, 0.22), (0.004, L - 0.1, 0.012), C["walnut"], tile=0.8)
    b.box((cx, y0 - 0.001, 0.22), (W - 0.1, 0.004, 0.012), C["walnut"], tile=0.8)
    for lx in (x0 + 0.06, x1 - 0.06):
        for ly in (y0 + 0.06, y1 - 0.06):
            _turned_leg(b, C, lx, ly, 0.14, wt)
    # headboard: a walnut backing board with seven padded channels in front, piped round the top
    b.box((cx, y1 - 0.02, 0.75), (W + 0.06, 0.05, 0.92), wt, bevel=0.012, tile=0.8)
    n = 7
    cw = (W + 0.0) / n
    for i in range(n):
        x = x0 + 0.03 + cw * (i + 0.5) - 0.03
        fs = b.rbox((x, y1 - 0.075, 0.78), (cw - 0.006, 0.07, 0.8), 0.03, C["headboard"], cuts=4, puff=0.0)
        b.tube([Vector((x - cw / 2 + 0.003, y1 - 0.11, 0.39)), Vector((x - cw / 2 + 0.003, y1 - 0.11, 1.17))], 0.003,
               C["hb_dark"], seg=5)
    b.tube(LV.bez([(x0 - 0.03, y1 - 0.05, 1.2), (cx, y1 - 0.05, 1.215), (x1 + 0.03, y1 - 0.05, 1.2)], 12), 0.006,
           C["walnut"], seg=6)
    # mattress in ticking, piped top and bottom, with side handles
    mw, ml = W - 0.06, L - 0.12
    b.rbox((cx, cy - 0.02, 0.38), (mw, ml, 0.2), 0.05, C["ticking"], cuts=4)
    for z in (0.465, 0.295):
        b.tube(LV.rrect(cx, cy - 0.02, z, mw - 0.016, ml - 0.016, 0.04), 0.005, C["hb_dark"], seg=5)
    for s in (-1, 1):
        for yy in (cy - 0.4, cy + 0.3):
            b.tube(LV.bez([(cx + s * (mw / 2), yy - 0.06, 0.39), (cx + s * (mw / 2 + 0.025), yy, 0.385),
                           (cx + s * (mw / 2), yy + 0.06, 0.39)], 6), 0.004, C["sheet"], seg=4)
    # the top sheet turned down under the pillows, with a scalloped hem line
    b.rbox((cx, y1 - 0.42, 0.485), (W - 0.04, 0.12, 0.025), 0.012, C["sheet"], cuts=3)
    b.tube([Vector((x0 + 0.03, y1 - 0.48, 0.494)), Vector((x1 - 0.03, y1 - 0.48, 0.494))], 0.003, C["hb_dark"], seg=4)
    # pillows in their cases: the two big ones and a small cushion in front
    from mathutils import Euler
    for (x, y, z, m, r, size) in ((cx - 0.38, y1 - 0.28, 0.58, C["p_mustard"], (0.35, 0, 0), (0.62, 0.32, 0.13)),
                                  (cx + 0.38, y1 - 0.28, 0.58, C["p_plum"], (0.35, 0, 0), (0.62, 0.32, 0.13)),
                                  (cx + 0.15, y1 - 0.5, 0.6, C["p_white"], (0.25, 0, 0.2), (0.4, 0.24, 0.1))):
        fs = b.rbox((x, y, z), size, 0.06 if size[2] > 0.11 else 0.05, m, cuts=6, puff=0.03, rot=r)
        R = Euler(r).to_matrix()
        for f in fs:
            for l in f.loops:
                p = R.transposed() @ (l.vert.co - Vector((x, y, z)))
                l[b.uv].uv = (p.x / size[0] + 0.5, p.y / size[1] + 0.5)
        # the flange round the pillow's edge
        ring = [Vector((x, y, z)) + R @ Vector((size[0] / 2 * 1.02 * math.cos(2 * math.pi * k / 40),
                                               size[1] / 2 * 1.04 * math.sin(2 * math.pi * k / 40), 0.0)) for k in range(41)]
        for k, v in enumerate(ring):
            a = 2 * math.pi * k / 40
            sx, sy = math.copysign(abs(math.cos(a)) ** 0.25, math.cos(a)), math.copysign(abs(math.sin(a)) ** 0.25, math.sin(a))
            ring[k] = Vector((x, y, z)) + R @ Vector((size[0] / 2 * 1.0 * sx, size[1] / 2 * 1.0 * sy, 0.0))
        b.tube(ring, 0.006, m, seg=5)


# ------------------------------------------------------------------ nightstand
def nightstand(b, C, nx, ny, mat, tex_dir):
    from mathutils import Vector
    wt = C["walnut_t"]
    b.box((nx, ny, 0.3), (0.5, 0.4, 0.4), wt, bevel=0.012, tile=0.8)
    b.box((nx, ny, 0.515), (0.53, 0.43, 0.03), wt, bevel=0.01, tile=0.8)       # top overhang
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.lathe((nx + sx * 0.21, ny + sy * 0.16, 0.0), [(0.012, 0.0), (0.016, 0.06), (0.02, 0.1), (0.024, 0.105)],
                    C["walnut"], seg=10, close_top=True)
    # drawer with a panel line, a brass knob, and an open shelf below with books lying down
    b.box((nx, ny - 0.2, 0.4), (0.44, 0.014, 0.15), C["oak"], bevel=0.004, tile=0.6)
    b.box((nx, ny - 0.208, 0.4), (0.38, 0.003, 0.004), C["walnut"])
    b.lathe((nx, ny - 0.207, 0.4), [(0.0, 0.0), (0.008, 0.0), (0.006, 0.01), (0.016, 0.02), (0.0, 0.03)], C["brass"],
            seg=12, rot=(math.pi / 2, 0, 0))
    b.box((nx, ny + 0.01, 0.25), (0.44, 0.36, 0.012), wt, tile=0.8)
    for k, m in enumerate((C["mag3"], C["mag2"], C["mag1"])):
        b.box((nx - 0.06 + 0.01 * k, ny - 0.02, 0.265 + 0.03 * k), (0.2 - 0.02 * k, 0.15, 0.028), m, bevel=0.003,
              rot=0.08 * (k - 1))
        b.box((nx - 0.06 + 0.01 * k + 0.004, ny - 0.02, 0.265 + 0.03 * k), (0.192 - 0.02 * k, 0.145, 0.022),
              C["pages"], rot=0.08 * (k - 1))
    top = 0.53
    # the globe lamp: stepped brass foot, stem with a pull chain, opal globe in a brass ring
    lx, ly = nx + 0.08, ny + 0.02
    b.lathe((lx, ly, top), [(0.0, 0.0), (0.065, 0.0), (0.068, 0.008), (0.05, 0.014), (0.045, 0.024), (0.02, 0.03),
                            (0.0, 0.03)], C["brass"], seg=24)
    b.cyl((lx, ly, top + 0.1), 0.008, 0.14, C["brass"], seg=10)
    b.lathe((lx, ly, top + 0.16), [(0.0, 0.0), (0.02, 0.0), (0.022, 0.02), (0.0, 0.025)], C["brass"], seg=14)
    b.sphere((lx, ly, top + 0.23), (0.09, 0.09, 0.09), C["globe"], seg=24, rings=14)
    b.tube([(lx + 0.12 * math.cos(a), ly + 0.12 * math.sin(a) * 0.4, top + 0.23 + 0.12 * math.sin(a))
            for a in [i * math.pi / 12 for i in range(25)]], 0.006, C["brass"], seg=6)
    for k in range(8):
        b.sphere((lx + 0.024, ly - 0.004, top + 0.15 - k * 0.009), (0.0025, 0.0025, 0.0025), C["brass"], seg=6, rings=4)
    b.tube(LV.bez([(lx + 0.03, ly + 0.05, top + 0.01), (lx + 0.08, ly + 0.2, top), (lx + 0.1, ly + 0.22, 0.4),
                   (lx + 0.1, ly + 0.23, 0.0)], 14), 0.003, C["cord"], seg=4)
    # the alarm clock: red enamel drum with two bells, a hammer and a face
    ax, ay = nx - 0.15, ny - 0.07
    b.cyl((ax, ay, top + 0.055), 0.05, 0.035, C["enamel"], seg=24, rot=(math.pi / 2, 0, 0.3))
    from mathutils import Matrix
    R = Matrix.Rotation(0.3, 3, "Z")
    fc = Vector((ax, ay, top + 0.055)) + R @ Vector((0, -0.018, 0))
    fs = b.cyl(tuple(fc), 0.044, 0.002, C["clock"], seg=24, rot=(math.pi / 2, 0, 0.3))
    for f in fs:
        for l in f.loops:
            p = R.transposed() @ (l.vert.co - fc)
            l[b.uv].uv = (p.x / 0.088 + 0.5, p.z / 0.088 + 0.5)
    for s in (-1, 1):
        bc = Vector((ax, ay, top)) + R @ Vector((s * 0.03, 0.0, 0.112))
        b.sphere(tuple(bc), (0.022, 0.022, 0.018), C["brass"], seg=14, rings=8)
        b.tube([Vector((ax, ay, top + 0.1)) + R @ Vector((s * 0.01, 0, 0)), bc], 0.003, C["brass"], seg=4)
        b.tube([Vector((ax, ay, top)) + R @ Vector((s * 0.03, 0, 0.02)), Vector((ax, ay, top)) + R @ Vector((s * 0.04, 0, 0.0))],
               0.004, C["brass"], seg=4)
    b.tube([Vector((ax, ay, top + 0.106)), Vector((ax, ay, top + 0.14))], 0.002, C["brass"], seg=4)
    # a glass of water
    gx, gy = nx - 0.03, ny - 0.1
    b.lathe((gx, gy, top), [(0.0, 0.0), (0.028, 0.0), (0.03, 0.004), (0.034, 0.1), (0.031, 0.1), (0.027, 0.006),
                            (0.0, 0.006)], C["glass"], seg=24)
    b.cyl((gx, gy, top + 0.04), 0.028, 0.068, C["water"], seg=20)
    # the old rust mug, now the same detailed stoneware as the desk mug
    import mug_model
    mug_model.make_textures(tex_dir)
    mug_model.geometry(b, mug_model.materials(mat, tex_dir),
                       Matrix.Translation((nx - 0.14, ny + 0.08, top)) @ Matrix.Rotation(2.4, 4, "Z"))


# ------------------------------------------------------------------ dresser
def dresser(b, C, x0, x1, y0, y1, plant):
    from mathutils import Vector, Matrix
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    wt = C["walnut_t"]
    b.box((cx, cy, 0.43), (x1 - x0 - 0.02, y1 - y0 - 0.02, 0.66), wt, bevel=0.012, tile=0.8)
    b.box((cx, cy, 0.775), (x1 - x0 + 0.02, y1 - y0 + 0.02, 0.03), wt, bevel=0.01, tile=0.8)      # top
    b.box((cx, cy - 0.005, 0.115), (x1 - x0, y1 - y0 + 0.01, 0.03), wt, bevel=0.008, tile=0.8)    # plinth
    for lx in (x0 + 0.05, x1 - 0.05):
        for ly in (y0 + 0.05, y1 - 0.05):
            b.lathe((lx, ly, 0.0), [(0.016, 0.0), (0.02, 0.05), (0.026, 0.1)], C["walnut"], seg=10, close_top=True)
    # three drawers across two rows: panel moulding, a keyhole, and a bail pull on two brass roses
    w = x1 - x0 - 0.08
    for z, cols in ((0.27, 1), (0.6, 2)):
        for i in range(cols):
            dw = (w - 0.02 * (cols - 1)) / cols
            dx = x0 + 0.04 + dw / 2 + i * (dw + 0.02)
            b.box((dx, y0 - 0.005, z), (dw, 0.02, 0.28), C["oak"], bevel=0.006, tile=0.6)
            fr = [Vector((dx + sx * (dw / 2 - 0.04), y0 - 0.016, z + sz * 0.1)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
            b.tube(fr, 0.004, C["walnut"], seg=4)
            b.lathe((dx, y0 - 0.016, z + 0.03), [(0.0, 0.0), (0.012, 0.0), (0.012, 0.003)], C["brass"], seg=12,
                    rot=(math.pi / 2, 0, 0))
            b.box((dx, y0 - 0.019, z + 0.028), (0.003, 0.002, 0.008), C["cord"])
            for s in (-1, 1):
                b.lathe((dx + s * 0.07, y0 - 0.016, z - 0.02), [(0.0, 0.0), (0.014, 0.0), (0.01, 0.006), (0.0, 0.008)],
                        C["brass"], seg=12, rot=(math.pi / 2, 0, 0))
            b.tube(LV.bez([(dx - 0.07, y0 - 0.024, z - 0.02), (dx - 0.06, y0 - 0.05, z - 0.065),
                           (dx + 0.06, y0 - 0.05, z - 0.065), (dx + 0.07, y0 - 0.024, z - 0.02)], 12), 0.005, C["brass"], seg=6)
    top = 0.79
    plant(b, x0 + 0.2, cy, top, 1.0, "leafy")
    plant(b, x0 + 0.42, cy + 0.02, top, 0.8, "cactus")
    # stacked books with page edges
    for i in range(3):
        m = C["mag%d" % (i + 1)]
        z = top + 0.017 + i * 0.035
        b.box((x1 - 0.25, cy, z), (0.26 - i * 0.02, 0.19, 0.033), m, bevel=0.004, rot=0.1 * i)
        b.box((x1 - 0.25 + 0.006, cy, z), (0.25 - i * 0.02, 0.185, 0.027), C["pages"], rot=0.1 * i)
    # a framed photo leaning on its stand
    pf = Vector((x1 - 0.25, cy + 0.06, top + 0.105 + 0.11))
    b.box(tuple(pf), (0.13, 0.016, 0.16), C["walnut"], bevel=0.004, rot=(-0.12, 0, 0.15))
    from mathutils import Euler
    R = Euler((-0.12, 0, 0.15)).to_matrix()
    pc = pf + R @ Vector((0, -0.009, 0))
    fs = b.box(tuple(pc), (0.1, 0.002, 0.13), C["photo"], rot=(-0.12, 0, 0.15))
    for f in fs:
        for l in f.loops:
            p = R.transposed() @ (l.vert.co - pc)
            l[b.uv].uv = (p.x / 0.1 + 0.5, p.z / 0.13 + 0.5)
    # the vase, now painted, holding dried pampas and lavender
    vx, vy = x1 - 0.55, cy + 0.05
    fs = b.lathe((vx, vy, top), [(0.0, 0.0), (0.045, 0.0), (0.06, 0.03), (0.072, 0.08), (0.058, 0.15), (0.036, 0.2),
                                 (0.04, 0.23), (0.05, 0.245), (0.044, 0.248)], C["teapot"], seg=28, close_top=False)
    LV.uv_cyl(b, fs, (vx, vy), top, 0.25)
    rnd = random.Random(14)
    for k in range(9):
        a = rnd.uniform(0, 2 * math.pi)
        lean = rnd.uniform(0.12, 0.35)
        base = Vector((vx + 0.012 * math.cos(a), vy + 0.012 * math.sin(a), top + 0.2))
        tip = base + Vector((math.sin(lean) * math.cos(a) * 0.4, math.sin(lean) * math.sin(a) * 0.4, 0.38 + 0.08 * rnd.random()))
        mid = base.lerp(tip, 0.5) + Vector((0, 0, 0.03))
        b.tube(LV.bez([base, mid, tip], 8), 0.0025, C["stalk"], seg=4)
        if k % 3 == 0:          # lavender: little buds up the last part of the stem
            for j in range(10):
                p = base.lerp(tip, 0.75 + 0.025 * j)
                b.sphere(tuple(p), (0.006, 0.006, 0.008), C["lavender"], seg=6, rings=4)
        else:                   # pampas plume: a fluffy tapered head
            d = (tip - mid).normalized()
            side = d.cross(Vector((0, 0, 1))).normalized() if abs(d.z) < 0.99 else Vector((1, 0, 0))
            up = side.cross(d).normalized()
            for j in range(16):             # a soft fluffy head: overlapping tufts that thin toward the tip
                t = j / 15
                p = tip - d * (0.13 * (1 - t))
                r = 0.016 * math.sin(math.pi * (0.15 + 0.8 * t)) + 0.004
                off = side * (0.004 * math.sin(j * 2.1)) + up * (0.004 * math.cos(j * 1.7))
                b.sphere(tuple(p + off), (r, r, r * 1.6), C["pampas"], seg=8, rings=6,
                         rot=(0, math.acos(max(-1, min(1, d.z))), math.atan2(d.y, d.x)))
    # a trinket dish with a ring and a string of pearls
    tdx, tdy = x0 + 0.62, cy - 0.06
    b.lathe((tdx, tdy, top), [(0.0, 0.0), (0.04, 0.0), (0.055, 0.012), (0.052, 0.015), (0.038, 0.006), (0.0, 0.006)],
            C["dish"], seg=24)
    b.tube([Vector((tdx + 0.01 + 0.011 * math.cos(2 * math.pi * k / 16), tdy + 0.011 * math.sin(2 * math.pi * k / 16), top + 0.01))
            for k in range(17)], 0.0025, C["gold"], seg=5)
    for k in range(22):
        a = 2 * math.pi * k / 22
        b.sphere((tdx - 0.01 + 0.022 * math.cos(a), tdy + 0.016 * math.sin(a), top + 0.012), (0.0045, 0.0045, 0.0045),
                 C["pearl"], seg=6, rings=4)


# ------------------------------------------------------------------ prints
def prints(b, C, M, RY):
    for (x, z, w, h, m) in ((-1.75, 1.6, 0.42, 0.55, M["print_sun"]), (-1.25, 1.75, 0.38, 0.48, M["print_leaf"]),
                            (-0.8, 1.55, 0.4, 0.5, M["print_wave"])):
        y = RY - 0.015
        # a moulded frame: four bevelled sides, then a cream mat, the print, and a glass sheen line
        for (dx, dz, sw, sh) in ((0, (h + 0.05) / 2 - 0.0125, w + 0.05, 0.025), (0, -(h + 0.05) / 2 + 0.0125, w + 0.05, 0.025),
                                 ((w + 0.05) / 2 - 0.0125, 0, 0.025, h + 0.05), (-(w + 0.05) / 2 + 0.0125, 0, 0.025, h + 0.05)):
            b.box((x + dx, y, z + dz), (sw, 0.032, sh), C["walnut_t"], bevel=0.006, tile=0.5)
        b.plane((x, y - 0.012, z), w, h, C["pages"], normal="-y")
        b.plane((x, y - 0.014, z), w - 0.08, h - 0.08, m, normal="-y")
        b.box((x + w * 0.25, y - 0.017, z + h * 0.1), (0.01, 0.001, h * 0.5), C["glass"], rot=(0, 0.6, 0))
        b.sphere((x, y + 0.01, z + h / 2 + 0.06), (0.005, 0.01, 0.005), C["brass"], seg=6, rings=4)
