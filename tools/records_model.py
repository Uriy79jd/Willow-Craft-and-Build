"""The record corner: a walnut sideboard with cane doors, a belt-drive turntable, two bookshelf
speakers, a crate of records, and the record and sleeve she handles (shared by the room and the rig).

All sizes in metres, Blender world (Z up). The turntable's moving parts are their own objects:
FURN_platter (spins about its centre), FURN_vinyl (child of the platter, shown once she has put a
record on), FURN_tonearm (turns about its pivot) and FURN_sleeve (the front sleeve in the crate,
hidden while she holds it). Textures are drawn with PIL in the game's hand-drawn style: flat colour,
ink lines, a little pencil hatching.

Sleeve frame: origin at its centre, standing in its XZ plane, the cover on its +Y face; the open edge
is at -X (the cover's right-hand side seen from the front).
Record frame: origin at its centre, lying in its XY plane, label side up (+Z).
"""
import math
import os
import random

# --- sizes
REC_R = 0.150          # 12 inch record
REC_T = 0.002
LABEL_R = 0.050
SLEEVE = 0.312         # square sleeve
SLEEVE_T = 0.004

# --- where things are (room)
SB = {"x0": -0.80, "x1": 0.60, "y0": -2.48, "y1": -2.06, "top": 0.67}
DECK = {"x0": -0.53, "x1": -0.07, "y0": -2.46, "y1": -2.10}       # turntable plinth
DECK_TOP = SB["top"] + 0.068
PLATTER_C = (-0.26, -2.285)
PLATTER_TOP = DECK_TOP + 0.022          # top of the slipmat
VINYL_Z = PLATTER_TOP + REC_T / 2
PIVOT = (-0.465, -2.405)                # tonearm pivot
ARM_Z = DECK_TOP + 0.052                # height of the arm tube
ARM_L = 0.232                           # pivot to stylus
REST_DIR = (0.0, 1.0)                   # the arm rests pointing to the front
SPEAKERS = [(-0.695, -2.27), (0.495, -2.27)]
SPK = (0.19, 0.22, 0.31)                # w, d, h
CRATE = {"x0": 0.03, "x1": 0.37, "y0": -2.43, "y1": -2.09, "h": 0.17}
N_SLEEVES = 11
SLEEVE_TILT = 9.0                       # degrees the sleeves lean back in the crate


def stylus_at(yaw_deg):
    """Stylus tip (x, y) for a tonearm yaw (degrees, CCW from above, 0 = at rest)."""
    a = math.radians(yaw_deg)
    dx = REST_DIR[0] * math.cos(a) - REST_DIR[1] * math.sin(a)
    dy = REST_DIR[0] * math.sin(a) + REST_DIR[1] * math.cos(a)
    return (PIVOT[0] + ARM_L * dx, PIVOT[1] + ARM_L * dy)


def _play_yaw(r):
    """Yaw that puts the stylus at radius r from the platter centre (on the record)."""
    best, bd = 0.0, 9.0
    for k in range(0, 900):
        a = -k * 0.1
        x, y = stylus_at(a)
        d = abs(math.hypot(x - PLATTER_C[0], y - PLATTER_C[1]) - r)
        if d < bd:
            best, bd = a, d
    return best


PLAY_YAW = _play_yaw(REC_R - 0.012)     # lead-in groove
CLEAR_YAW = _play_yaw(REC_R + 0.03) * 0.0 - 6.0   # swung just off the rest, before it goes over


def front_sleeve_T():
    """World matrix of the front sleeve standing in the crate (the one she takes)."""
    from mathutils import Matrix, Vector
    cx = (CRATE["x0"] + CRATE["x1"]) / 2
    y = CRATE["y1"] - 0.035
    z = SB["top"] + 0.012 + SLEEVE / 2 * math.cos(math.radians(SLEEVE_TILT))
    return Matrix.Translation(Vector((cx, y, z))) @ Matrix.Rotation(math.radians(-SLEEVE_TILT), 4, "X")


# ------------------------------------------------------------------ textures
INK = (52, 38, 32)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    out = os.path.join(tex_dir, "rec_covers.png")
    if os.path.exists(out) and not force:
        return
    rnd = random.Random(31)

    def script(d, x, y, w, col, h=7, lines=1, gap=12):
        """A line of made-up handwriting: loops and ticks, not real letters."""
        for ln in range(lines):
            cx = x
            yy = y + ln * gap
            while cx < x + w - 6:
                wl = rnd.randint(3, 7)
                pts = []
                for i in range(wl):
                    px = cx + i * 3.2
                    py = yy + (h * 0.5 if i % 2 else -h * 0.2) + rnd.uniform(-1.2, 1.2)
                    pts.append((px, py))
                    if rnd.random() < 0.18:
                        pts.append((px + 1, yy - h * 0.7))
                        pts.append((px + 2, py))
                d.line(pts, fill=col, width=2, joint="curve")
                cx += wl * 3.2 + rnd.randint(5, 9)

    def hatch(d, box, col, n=120, ln=9):
        x0, y0, x1, y1 = box
        for _ in range(n):
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            d.line((x, y, x + ln * 0.4, y + ln), fill=col, width=1)

    def paper(im, base, var=6):
        d = ImageDraw.Draw(im)
        w, h = im.size
        for _ in range(w * h // 60):
            x, y = rnd.randrange(w), rnd.randrange(h)
            c = tuple(max(0, min(255, v + rnd.randint(-var, var))) for v in base)
            d.point((x, y), fill=c)

    # ---- album covers: 8 original illustrations in a 4 x 2 atlas (each 256 px)
    S = 256
    atlas = Image.new("RGB", (S * 4, S * 2), (240, 230, 210))

    def cover(k):
        im = Image.new("RGB", (S, S), (240, 230, 210))
        d = ImageDraw.Draw(im)
        if k == 0:      # sun over waves
            d.rectangle((0, 0, S, S), fill=(244, 214, 160))
            d.ellipse((70, 40, 186, 156), fill=(226, 104, 62), outline=INK, width=3)
            for i in range(5):
                y = 140 + i * 22
                pts = [(x, y + 7 * math.sin(x / 18 + i)) for x in range(-4, S + 8, 6)]
                d.polygon(pts + [(S + 8, S), (-4, S)], fill=[(70, 120, 150), (60, 104, 136), (52, 92, 124),
                                                            (46, 82, 112), (40, 72, 100)][i])
                d.line(pts, fill=INK, width=2)
            script(d, 20, 22, 120, INK)
        elif k == 1:    # mountains and a moon
            d.rectangle((0, 0, S, S), fill=(54, 66, 98))
            for _ in range(40):
                x, y = rnd.randrange(S), rnd.randrange(120)
                d.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(236, 226, 190))
            d.ellipse((160, 30, 210, 80), fill=(240, 228, 186), outline=INK, width=2)
            d.polygon([(0, 210), (70, 100), (130, 190), (190, 110), (256, 200), (256, 256), (0, 256)],
                      fill=(96, 120, 140), outline=INK)
            d.polygon([(70, 100), (55, 125), (86, 122)], fill=(236, 234, 226))
            d.polygon([(190, 110), (176, 132), (206, 130)], fill=(236, 234, 226))
            d.polygon([(0, 236), (90, 180), (170, 236), (256, 196), (256, 256), (0, 256)], fill=(64, 92, 84),
                      outline=INK)
            script(d, 24, 226, 150, (240, 230, 200))
        elif k == 2:    # a bunch of flowers
            d.rectangle((0, 0, S, S), fill=(236, 200, 190))
            for i in range(7):
                a = -0.9 + i * 0.3
                x1, y1 = 128 + 90 * math.sin(a), 120 - 80 * math.cos(a)
                d.line((128, 230, x1, y1), fill=(70, 110, 70), width=4)
                col = [(222, 96, 92), (250, 196, 90), (160, 120, 190), (240, 240, 230)][i % 4]
                for p in range(6):
                    pa = p * math.pi / 3
                    px, py = x1 + 13 * math.cos(pa), y1 + 13 * math.sin(pa)
                    d.ellipse((px - 10, py - 10, px + 10, py + 10), fill=col, outline=INK, width=2)
                d.ellipse((x1 - 7, y1 - 7, x1 + 7, y1 + 7), fill=(240, 200, 80), outline=INK, width=2)
            d.polygon([(100, 196), (156, 196), (146, 250), (110, 250)], fill=(196, 150, 100), outline=INK)
            script(d, 20, 20, 110, INK)
        elif k == 3:    # bold stripes
            cols = [(232, 170, 70), (214, 102, 70), (130, 70, 70), (70, 110, 120), (230, 220, 196)]
            for i in range(10):
                d.polygon([(i * 40 - 80, S), (i * 40 + 40, 0), (i * 40 + 80, 0), (i * 40 - 40, S)],
                          fill=cols[i % 5])
            d.rectangle((24, 24, 160, 70), fill=(240, 230, 210), outline=INK, width=3)
            script(d, 32, 40, 120, INK)
        elif k == 4:    # cat in a window
            d.rectangle((0, 0, S, S), fill=(110, 140, 120))
            d.rectangle((40, 30, 216, 210), fill=(246, 210, 140), outline=INK, width=4)
            d.line((128, 30, 128, 210), fill=INK, width=4)
            d.line((40, 120, 216, 120), fill=INK, width=4)
            d.ellipse((90, 150, 170, 226), fill=(46, 40, 40))
            d.ellipse((104, 112, 156, 162), fill=(46, 40, 40))
            d.polygon([(106, 124), (110, 96), (124, 116)], fill=(46, 40, 40))
            d.polygon([(154, 124), (150, 96), (136, 116)], fill=(46, 40, 40))
            d.ellipse((116, 130, 124, 138), fill=(236, 214, 110))
            d.ellipse((136, 130, 144, 138), fill=(236, 214, 110))
            d.arc((150, 180, 210, 240), 180, 300, fill=(46, 40, 40), width=8)
            script(d, 40, 226, 150, (240, 232, 214))
        elif k == 5:    # lemon tree
            d.rectangle((0, 0, S, S), fill=(240, 234, 214))
            d.rectangle((118, 150, 138, 236), fill=(130, 90, 60), outline=INK, width=2)
            d.ellipse((50, 40, 206, 170), fill=(110, 150, 90), outline=INK, width=3)
            for _ in range(11):
                x, y = rnd.randint(70, 186), rnd.randint(60, 150)
                d.ellipse((x - 9, y - 7, x + 9, y + 7), fill=(246, 214, 80), outline=INK, width=2)
            d.rectangle((0, 236, S, S), fill=(196, 150, 100))
            script(d, 20, 18, 140, INK)
        elif k == 6:    # a bicycle
            d.rectangle((0, 0, S, S), fill=(196, 222, 226))
            for cx in (72, 184):
                d.ellipse((cx - 44, 124, cx + 44, 212), outline=INK, width=5)
                for a in range(8):
                    an = a * math.pi / 4
                    d.line((cx, 168, cx + 42 * math.cos(an), 168 + 42 * math.sin(an)), fill=(90, 90, 90), width=1)
            d.line([(72, 168), (118, 118), (170, 118), (184, 168)], fill=(214, 90, 70), width=6)
            d.line([(118, 118), (128, 168), (72, 168)], fill=(214, 90, 70), width=6)
            d.line([(128, 168), (170, 118)], fill=(214, 90, 70), width=6)
            d.line([(112, 104), (130, 104)], fill=INK, width=6)
            d.line([(170, 118), (164, 96), (178, 92)], fill=INK, width=4)
            d.rectangle((150, 70, 196, 96), fill=(196, 150, 100), outline=INK, width=2)
            script(d, 24, 24, 150, INK)
        else:           # circles
            d.rectangle((0, 0, S, S), fill=(34, 34, 40))
            for i, (r, c) in enumerate(((110, (220, 120, 80)), (84, (240, 200, 110)), (58, (120, 170, 160)),
                                        (32, (236, 226, 200)))):
                d.ellipse((128 - r + i * 6, 128 - r - i * 4, 128 + r + i * 6, 128 + r - i * 4), fill=c,
                          outline=INK, width=3)
            script(d, 24, 226, 120, (236, 226, 200))
        hatch(d, (0, 0, S, S), tuple(max(0, v - 30) for v in im.getpixel((S // 2, 8))), n=90)
        # worn corners and an ink border, like a well-loved sleeve
        d.rectangle((1, 1, S - 2, S - 2), outline=INK, width=3)
        for (x, y) in ((0, 0), (S - 10, 0), (0, S - 10), (S - 10, S - 10)):
            d.rectangle((x, y, x + 9, y + 9), fill=(232, 222, 200))
        return im
    for k in range(8):
        atlas.paste(cover(k), ((k % 4) * S, (k // 4) * S))
    atlas.save(out)

    # ---- sleeve back and spine: cream card with a track list in made-up script
    back = Image.new("RGB", (256, 256), (232, 222, 198))
    paper(back, (232, 222, 198))
    d = ImageDraw.Draw(back)
    d.rectangle((1, 1, 254, 254), outline=INK, width=3)
    for i in range(9):
        y = 30 + i * 22
        d.text((22, y - 6), str(i + 1), fill=INK)
        script(d, 40, y, 150, INK)
    d.ellipse((196, 200, 236, 240), outline=INK, width=2)
    back.save(os.path.join(tex_dir, "rec_sleeve_back.png"))

    # ---- the record: grooves, a sheen and a paper label
    W = 512
    v = Image.new("RGB", (W, W), (26, 24, 24))
    d = ImageDraw.Draw(v)
    c = W / 2
    for i in range(170):
        r = W / 2 - 4 - i * 1.0
        if r < W / 2 * (LABEL_R / REC_R) + 8:
            break
        g = 30 + (i * 37 % 11)
        if i % 34 == 0 and i:                   # gaps between tracks
            g = 46
        d.ellipse((c - r, c - r, c + r, c + r), outline=(g, g - 2, g - 2))
    v = v.filter(ImageFilter.GaussianBlur(0.6))
    d = ImageDraw.Draw(v)
    # sheen: two soft light arcs, the way vinyl catches a lamp
    sheen = Image.new("L", (W, W), 0)
    sd = ImageDraw.Draw(sheen)
    for a0 in (20, 200):
        for i in range(30):
            r = W / 2 - 10 - i * 4
            sd.arc((c - r, c - r, c + r, c + r), a0, a0 + 36, fill=40 + i, width=3)
    sheen = sheen.filter(ImageFilter.GaussianBlur(6))
    v = Image.composite(Image.new("RGB", (W, W), (120, 116, 112)), v, sheen)
    d = ImageDraw.Draw(v)
    lr = W / 2 * (LABEL_R / REC_R)
    d.ellipse((c - lr, c - lr, c + lr, c + lr), fill=(232, 136, 78), outline=INK, width=3)
    d.ellipse((c - lr + 10, c - lr + 10, c + lr - 10, c + lr - 10), outline=(250, 214, 160), width=2)
    # a little sun mark and made-up words on the label
    d.ellipse((c - 14, c - lr + 18, c + 14, c - lr + 46), fill=(250, 214, 120), outline=INK, width=2)
    script(d, c - lr + 22, c + 14, 2 * lr - 44, INK)
    script(d, c - lr + 30, c + 34, 2 * lr - 60, INK)
    d.ellipse((c - 4, c - 4, c + 4, c + 4), fill=(20, 18, 18))
    d.ellipse((2, 2, W - 3, W - 3), outline=INK, width=4)
    v.save(os.path.join(tex_dir, "rec_vinyl.png"))

    # ---- slipmat: deep green felt with a printed ring
    m = Image.new("RGB", (W, W), (60, 82, 66))
    paper(m, (60, 82, 66), 10)
    m = m.filter(ImageFilter.GaussianBlur(1.2))
    d = ImageDraw.Draw(m)
    d.ellipse((40, 40, W - 40, W - 40), outline=(214, 196, 150), width=3)
    d.ellipse((60, 60, W - 60, W - 60), outline=(214, 196, 150), width=1)
    script(d, c - 90, 70, 180, (214, 196, 150))
    d.ellipse((2, 2, W - 3, W - 3), outline=INK, width=4)
    m.save(os.path.join(tex_dir, "rec_mat.png"))

    # ---- platter rim with strobe dots
    st = Image.new("RGB", (512, 32), (196, 198, 200))
    d = ImageDraw.Draw(st)
    for i in range(64):
        x = i * 8
        d.rectangle((x + 1, 6, x + 4, 26), fill=(110, 112, 116))
    d.line((0, 1, 512, 1), fill=INK, width=2)
    d.line((0, 30, 512, 30), fill=INK, width=2)
    st.save(os.path.join(tex_dir, "rec_strobe.png"))

    # ---- speaker grille cloth: a warm woven tweed
    g = Image.new("RGB", (256, 256), (122, 106, 92))
    d = ImageDraw.Draw(g)
    for y in range(0, 256, 3):
        d.line((0, y, 256, y), fill=(108, 94, 82) if (y // 3) % 2 else (132, 116, 100))
    for x in range(0, 256, 3):
        for y in range(0, 256, 6):
            if (x // 3 + y // 6) % 2:
                d.line((x, y, x, y + 3), fill=(146, 128, 110))
    for _ in range(300):
        x, y = rnd.randrange(256), rnd.randrange(256)
        d.line((x, y, x + rnd.randint(2, 6), y), fill=(96, 82, 72))
    g.save(os.path.join(tex_dir, "rec_grille.png"))

    # ---- cane webbing for the sideboard doors: straw strands over a dark ground
    cn = Image.new("RGB", (256, 256), (58, 42, 32))
    d = ImageDraw.Draw(cn)
    straw, edge = (222, 196, 140), (150, 118, 76)
    step = 32
    for k in range(-8, 16):
        o = k * step
        d.line((o, 0, o + 256, 256), fill=edge, width=7)
        d.line((o, 0, o + 256, 256), fill=straw, width=4)
        d.line((o + 256, 0, o, 256), fill=edge, width=7)
        d.line((o + 256, 0, o, 256), fill=straw, width=4)
    for k in range(0, 256, step):
        d.line((k + step / 2, 0, k + step / 2, 256), fill=edge, width=6)
        d.line((k + step / 2, 0, k + step / 2, 256), fill=straw, width=3)
        d.line((0, k + step / 2, 256, k + step / 2), fill=edge, width=6)
        d.line((0, k + step / 2, 256, k + step / 2), fill=straw, width=3)
    cn.save(os.path.join(tex_dir, "rec_cane.png"))


def materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    return {
        "covers": mat("RecCovers", "#ffffff", 0.7, tex=T("rec_covers.png")),
        "sleeve_back": mat("RecSleeveBack", "#ffffff", 0.8, tex=T("rec_sleeve_back.png")),
        "sleeve_edge": mat("RecSleeveEdge", "#d9cbb0", 0.8),
        "vinyl": mat("RecVinyl", "#ffffff", 0.35, tex=T("rec_vinyl.png")),
        "vinyl_edge": mat("RecVinylEdge", "#1e1c1c", 0.35),
        "mat": mat("RecSlipmat", "#ffffff", 0.95, tex=T("rec_mat.png")),
        "strobe": mat("RecStrobe", "#ffffff", 0.35, tex=T("rec_strobe.png")),
        "alu": mat("RecAluminium", "#c9ccd0", 0.3, metal=0.35),
        "chrome": mat("RecChrome", "#d6d9dc", 0.22, metal=0.35),
        "black": mat("RecBlack", "#2b2826", 0.5),
        "plate": mat("RecTopPlate", "#e6dcc6", 0.45),
        "walnut": mat("RecWalnut", "#6e4630", 0.55),
        "walnut_d": mat("RecWalnutDark", "#563524", 0.6),
        "oak": mat("RecOak", "#b88a58", 0.6),
        "cane": mat("RecCane", "#ffffff", 0.85, tex=T("rec_cane.png")),
        "brass": mat("RecBrass", "#d2a85c", 0.3, metal=0.45),
        "grille": mat("RecGrille", "#ffffff", 0.95, tex=T("rec_grille.png")),
        "cone": mat("RecCone", "#3a3532", 0.8),
        "red": mat("RecRedLight", "#e0563c", 0.3, emit="#e0563c", emit_strength=1.5),
        "crate": mat("RecCrate", "#c8a070", 0.7),
        "crate_d": mat("RecCrateDark", "#a07850", 0.7),
        "rubber": mat("RecRubber", "#33302e", 0.9),
    }


# ------------------------------------------------------------------ geometry helpers
def _face(b, pts, uvs, m):
    vs = [b.bm.verts.new(p) for p in pts]
    f = b.bm.faces.new(vs)
    for l, uv in zip(f.loops, uvs):
        l[b.uv].uv = uv
    f.material_index = b._mi(m)
    if b.cur_group:
        b.groups.setdefault(b.cur_group, []).extend(vs)
    return f


def disc(b, M, r, z, m, seg=48, up=True, uv_scale=1.0):
    """A flat round face in the frame M at height z, with UVs mapping a centred circle texture."""
    from mathutils import Vector
    pts, uvs = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg * (1 if up else -1)
        pts.append(M @ Vector((r * math.cos(a), r * math.sin(a), z)))
        uvs.append((0.5 + 0.5 * uv_scale * math.cos(a), 0.5 + 0.5 * uv_scale * math.sin(a)))
    f = _face(b, pts, uvs, m)
    f.smooth = False
    return f


def ring_wall(b, M, r, z0, z1, m, seg=48, uv_v=(0.0, 1.0)):
    from mathutils import Vector
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        p = [M @ Vector((r * math.cos(a0), r * math.sin(a0), z0)), M @ Vector((r * math.cos(a1), r * math.sin(a1), z0)),
             M @ Vector((r * math.cos(a1), r * math.sin(a1), z1)), M @ Vector((r * math.cos(a0), r * math.sin(a0), z1))]
        u0, u1 = i / seg * 4, (i + 1) / seg * 4
        _face(b, p, [(u0, uv_v[0]), (u1, uv_v[0]), (u1, uv_v[1]), (u0, uv_v[1])], m).smooth = True


def record(b, C, M, group=None):
    """The record in frame M (record frame: centred, lying in XY, label up)."""
    b.cur_group = group
    t = REC_T / 2
    disc(b, M, REC_R, t, C["vinyl"])
    disc(b, M, REC_R, -t, C["vinyl"], up=False)
    ring_wall(b, M, REC_R, -t, t, C["vinyl_edge"], seg=48)
    b.cur_group = None


def cover_uv(k):
    """UV rectangle (u0, v0, u1, v1) of cover k in the atlas."""
    col, row = k % 4, k // 4
    return (col / 4, 1 - (row + 1) / 2, (col + 1) / 4, 1 - row / 2)


def sleeve(b, C, M, k=0, group=None, with_record=False):
    """A record sleeve in frame M (sleeve frame: centred, standing in XZ, cover on +Y, open edge -X)."""
    from mathutils import Vector
    b.cur_group = group
    h, t = SLEEVE / 2, SLEEVE_T / 2
    P = lambda x, y, z: M @ Vector((x, y, z))  # noqa: E731
    u0, v0, u1, v1 = cover_uv(k)
    # front: seen from +Y, the picture's right is at -X
    _face(b, [P(h, t, -h), P(-h, t, -h), P(-h, t, h), P(h, t, h)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], C["covers"])
    _face(b, [P(-h, -t, -h), P(h, -t, -h), P(h, -t, h), P(-h, -t, h)], [(0, 0), (1, 0), (1, 1), (0, 1)],
          C["sleeve_back"])
    e = C["sleeve_edge"]
    _face(b, [P(h, -t, -h), P(h, t, -h), P(h, t, h), P(h, -t, h)], [(0, 0), (1, 0), (1, 1), (0, 1)], e)   # spine
    _face(b, [P(-h, -t, h), P(-h, t, h), P(h, t, h), P(h, -t, h)], [(0, 0), (1, 0), (1, 1), (0, 1)], e)   # top
    _face(b, [P(-h, t, -h), P(-h, -t, -h), P(h, -t, -h), P(h, t, -h)], [(0, 0), (1, 0), (1, 1), (0, 1)], e)  # bottom
    # the open edge: two thin lips with the dark inside showing between them
    _face(b, [P(-h, t * 0.9, -h), P(-h, t * 0.9, h), P(-h, -t * 0.9, h), P(-h, -t * 0.9, -h)],
          [(0, 0), (1, 0), (1, 1), (0, 1)], C["black"])
    b.cur_group = None


# ------------------------------------------------------------------ the room pieces
def build_room(Builder, mat, M_room, tex_dir, plant=None):
    """Builds the sideboard and everything on it. M_room: the room's own materials (for walnut and
    oak to match the rest of the furniture). plant(b, x, y, z, size) adds a pot plant.
    Returns the objects made."""
    from mathutils import Matrix, Vector
    make_textures(tex_dir)
    C = materials(mat, tex_dir)
    I = Matrix.Identity(4)
    x0, x1, y0, y1, top = SB["x0"], SB["x1"], SB["y0"], SB["y1"], SB["top"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    W, D = x1 - x0, y1 - y0
    b = Builder("FURN_sideboard")
    wal = M_room.get("walnut", C["walnut"])
    # ---- carcass: top with a softened lip, sides, base, a recessed kick
    b.box((cx, cy, top - 0.016), (W + 0.02, D + 0.016, 0.032), wal, bevel=0.01)
    b.box((cx, cy - 0.002, top - 0.034), (W + 0.006, D + 0.004, 0.006), C["walnut_d"])
    for x in (x0 + 0.012, x1 - 0.012):
        b.box((x, cy, 0.43), (0.024, D, 0.44), wal, bevel=0.004)
    b.box((cx, cy, 0.21), (W, D, 0.024), wal, bevel=0.004)
    b.box((cx, y0 + 0.008, 0.43), (W - 0.02, 0.016, 0.44), C["walnut_d"])
    # ---- front: cane doors at the ends, three drawers in the middle
    bay = W / 3
    fy = y1 + 0.006
    zc, zh = 0.43, 0.40
    for i in (0, 2):
        bx = x0 + bay * (i + 0.5)
        dw = bay - 0.016
        b.box((bx, fy, zc), (dw, 0.016, zh), M_room.get("oak", C["oak"]), bevel=0.005)          # frame
        b.box((bx, fy + 0.006, zc), (dw - 0.07, 0.008, zh - 0.07), C["walnut_d"])                # recess
        b.plane((bx, fy + 0.0105, zc), dw - 0.075, zh - 0.075, C["cane"], normal="+y")
        # the frame's inner bead
        for (ox, oz, sw, sh) in ((0, (zh - 0.07) / 2, dw - 0.07, 0.008), (0, -(zh - 0.07) / 2, dw - 0.07, 0.008),
                                 ((dw - 0.07) / 2, 0, 0.008, zh - 0.07), (-(dw - 0.07) / 2, 0, 0.008, zh - 0.07)):
            b.box((bx + ox, fy + 0.011, zc + oz), (sw, 0.006, sh), C["oak"], bevel=0.002)
        # brass knob near the middle
        kx = bx + (dw / 2 - 0.035) * (1 if i == 0 else -1)
        b.cyl((kx, fy + 0.016, zc), 0.011, 0.012, C["brass"], seg=14, rot=(math.pi / 2, 0, 0))
        b.sphere((kx, fy + 0.028, zc), (0.013, 0.008, 0.013), C["brass"], seg=12, rings=7)
    mx = x0 + bay * 1.5
    for j in range(3):
        dz = zc + zh / 2 - zh / 3 * (j + 0.5)
        b.box((mx, fy, dz), (bay - 0.016, 0.016, zh / 3 - 0.012), C["oak"], bevel=0.005)
        # long brass pull with two posts
        b.tube([(mx - 0.07, fy + 0.008, dz), (mx - 0.07, fy + 0.024, dz), (mx + 0.07, fy + 0.024, dz),
                (mx + 0.07, fy + 0.008, dz)], 0.0045, C["brass"], seg=8)
    # ---- tapered legs, splayed, with brass shoes
    for lx in (x0 + 0.07, x1 - 0.07):
        for ly in (y0 + 0.07, y1 - 0.06):
            sx = -0.025 if lx < cx else 0.025
            sy = -0.02 if ly < cy else 0.02
            b.tube([(lx, ly, 0.205), (lx + sx, ly + sy, 0.02)], 0.022, wal, seg=10, r_end=0.012)
            b.cyl((lx + sx, ly + sy, 0.012), 0.0125, 0.024, C["brass"], seg=10)

    # ---- turntable plinth
    dx0, dx1, dy0, dy1 = DECK["x0"], DECK["x1"], DECK["y0"], DECK["y1"]
    dcx, dcy = (dx0 + dx1) / 2, (dy0 + dy1) / 2
    for fx in (dx0 + 0.04, dx1 - 0.04):
        for fy_ in (dy0 + 0.04, dy1 - 0.04):
            b.cyl((fx, fy_, top + 0.008), 0.018, 0.016, C["rubber"], seg=12)
    b.box((dcx, dcy, top + 0.04), (dx1 - dx0, dy1 - dy0, 0.05), wal, bevel=0.008)
    b.box((dcx, dcy, top + 0.0155), (dx1 - dx0 - 0.006, dy1 - dy0 - 0.006, 0.006), C["chrome"])
    b.box((dcx, dcy, DECK_TOP - 0.002), (dx1 - dx0 - 0.02, dy1 - dy0 - 0.02, 0.004), C["plate"], bevel=0.002)
    # platter well, spindle bearing and belt motor
    disc(b, Matrix.Translation(Vector((PLATTER_C[0], PLATTER_C[1], 0))), REC_R + 0.006, DECK_TOP + 0.0005, C["black"])
    b.cyl((dx1 - 0.045, dy0 + 0.045, DECK_TOP + 0.004), 0.012, 0.008, C["alu"], seg=14)
    # speed selector, start button, power light
    b.cyl((dx0 + 0.04, dy1 - 0.035, DECK_TOP + 0.008), 0.016, 0.014, C["alu"], seg=16)
    b.box((dx0 + 0.04, dy1 - 0.035, DECK_TOP + 0.0155), (0.026, 0.004, 0.002), C["black"])
    for k, lab in enumerate((-0.035, 0.035)):
        b.box((dx0 + 0.04 + lab, dy1 - 0.018, DECK_TOP + 0.001), (0.012, 0.004, 0.002), C["black"])
    b.cyl((dx0 + 0.095, dy1 - 0.03, DECK_TOP + 0.005), 0.011, 0.008, C["black"], seg=14)
    b.cyl((dx1 - 0.03, dy1 - 0.022, DECK_TOP + 0.003), 0.004, 0.004, C["red"], seg=10)
    # tonearm base ring, arm rest post with its cradle, cue lever
    px, py = PIVOT
    b.cyl((px, py, DECK_TOP + 0.006), 0.034, 0.012, C["chrome"], seg=20)
    b.cyl((px, py, DECK_TOP + 0.014), 0.028, 0.004, C["black"], seg=20)
    rx, ry = stylus_at(0.0)
    rest = (PIVOT[0] + (rx - PIVOT[0]) * 0.72, PIVOT[1] + (ry - PIVOT[1]) * 0.72)
    b.cyl((rest[0], rest[1], DECK_TOP + 0.022), 0.006, 0.044, C["chrome"], seg=10)
    b.box((rest[0], rest[1], ARM_Z - 0.008), (0.022, 0.012, 0.006), C["rubber"], bevel=0.002)
    b.box((px + 0.036, py + 0.03, DECK_TOP + 0.016), (0.006, 0.03, 0.006), C["chrome"], bevel=0.002)
    b.sphere((px + 0.036, py + 0.046, DECK_TOP + 0.02), (0.006, 0.006, 0.006), C["black"], seg=8, rings=5)
    # dust cover hinges at the back
    for hx in (dx0 + 0.07, dx1 - 0.07):
        b.box((hx, dy0 + 0.004, DECK_TOP + 0.012), (0.03, 0.012, 0.024), C["chrome"], bevel=0.002)

    # ---- speakers: walnut cabinets, grille cloth on a frame, brass badge, little cone feet
    sw, sd, sh = SPK
    for (sx, sy) in SPEAKERS:
        b.box((sx, sy, top + 0.006 + sh / 2), (sw, sd, sh), wal, bevel=0.01)
        b.box((sx, sy + sd / 2 + 0.002, top + 0.006 + sh / 2), (sw - 0.02, 0.006, sh - 0.02), C["walnut_d"], bevel=0.003)
        b.plane((sx, sy + sd / 2 + 0.0055, top + 0.006 + sh / 2), sw - 0.028, sh - 0.028, C["grille"], normal="+y")
        b.box((sx, sy + sd / 2 + 0.006, top + 0.03), (0.03, 0.002, 0.008), C["brass"])
        # the drivers are just visible as soft rings through the cloth
        b.cyl((sx, sy + sd / 2 + 0.0062, top + 0.006 + sh * 0.36), 0.05, 0.001, C["cone"], seg=24,
              rot=(math.pi / 2, 0, 0))
        b.cyl((sx, sy + sd / 2 + 0.0062, top + 0.006 + sh * 0.76), 0.018, 0.001, C["cone"], seg=16,
              rot=(math.pi / 2, 0, 0))
        b.plane((sx, sy + sd / 2 + 0.0066, top + 0.006 + sh * 0.36), 0.09, 0.09, C["grille"], normal="+y")
        b.plane((sx, sy + sd / 2 + 0.0066, top + 0.006 + sh * 0.76), 0.03, 0.03, C["grille"], normal="+y")
        for fx in (sx - sw / 2 + 0.025, sx + sw / 2 - 0.025):
            for fy_ in (sy - sd / 2 + 0.025, sy + sd / 2 - 0.025):
                b.cyl((fx, fy_, top + 0.003), 0.012, 0.006, C["brass"], seg=10, r2=0.006)
        # speaker wire to the back
        b.tube([(sx + (0.09 if sx < 0 else -0.09), sy - sd / 2 + 0.01, top + 0.04),
                (sx + (0.12 if sx < 0 else -0.12), y0 + 0.02, top + 0.01)], 0.003, C["black"], seg=6)

    # ---- the record crate: slatted oak box with handholds
    c0, c1, e0, e1, ch = CRATE["x0"], CRATE["x1"], CRATE["y0"], CRATE["y1"], CRATE["h"]
    ccx, ccy = (c0 + c1) / 2, (e0 + e1) / 2
    b.box((ccx, ccy, top + 0.006), (c1 - c0, e1 - e0, 0.012), C["crate_d"], bevel=0.003)
    for x in (c0 + 0.008, c1 - 0.008):
        b.box((x, ccy, top + ch / 2), (0.016, e1 - e0, ch), C["crate"], bevel=0.003)
        b.box((x + (0.0085 if x > ccx else -0.0085), ccy, top + ch - 0.035), (0.002, 0.07, 0.022), C["crate_d"])
    for y in (e0 + 0.008, e1 - 0.008):
        for k in range(2):
            b.box((ccx, y, top + 0.03 + k * 0.075), (c1 - c0 - 0.03, 0.016, 0.055), C["crate"], bevel=0.003)
    # the sleeves standing in it (the front one is its own object, she takes it)
    cov = [1, 2, 3, 4, 5, 6, 7, 1, 3, 5, 2]
    rnd = random.Random(4)
    for k in range(1, N_SLEEVES):
        T = Matrix.Translation(Vector((rnd.uniform(-0.006, 0.006), -0.026 * k, rnd.uniform(-0.004, 0.004)))) @ \
            Matrix.Rotation(math.radians(rnd.uniform(-1.5, 1.5)), 4, "Z")
        sleeve(b, C, front_sleeve_T() @ T, cov[k % len(cov)])
    # a candle in a brass holder and a small stack of books under the right speaker's plant
    b.cyl((x1 - 0.31, y1 - 0.08, top + 0.008), 0.035, 0.016, C["brass"], seg=16)
    b.cyl((x1 - 0.31, y1 - 0.08, top + 0.055), 0.022, 0.08, C["plate"], seg=14)
    b.cyl((x1 - 0.31, y1 - 0.08, top + 0.1), 0.0015, 0.012, C["black"], seg=5)
    if plant:
        plant(b, SPEAKERS[1][0], SPEAKERS[1][1], top + 0.006 + SPK[2], 0.75)
    sideboard = b.finish()

    # ---- platter (spins about its centre): aluminium with strobe rim, felt slipmat, spindle
    pc = Vector((PLATTER_C[0], PLATTER_C[1], 0.0))
    b = Builder("FURN_platter")
    Mp = Matrix.Translation(pc)
    pz0, pz1 = DECK_TOP + 0.004, PLATTER_TOP - 0.003
    ring_wall(b, Mp, REC_R + 0.002, pz0, pz1, C["strobe"], seg=64)
    disc(b, Mp, REC_R + 0.002, pz1, C["alu"], seg=64)
    disc(b, Mp, REC_R - 0.004, pz1 + 0.0005, C["mat"], seg=64)
    ring_wall(b, Mp, REC_R - 0.004, pz1, pz1 + 0.0028, C["black"], seg=48, uv_v=(0.4, 0.5))
    disc(b, Mp, REC_R - 0.004, PLATTER_TOP - 0.0002, C["mat"], seg=64)
    b.cyl((pc.x, pc.y, PLATTER_TOP + 0.008), 0.0035, 0.018, C["chrome"], seg=10)
    b.sphere((pc.x, pc.y, PLATTER_TOP + 0.017), (0.0035, 0.0035, 0.003), C["chrome"], seg=10, rings=5)
    platter = b.finish()
    platter.data.transform(Matrix.Translation(-pc))
    platter.location = pc

    # ---- the record on the platter (child of the platter, so it turns with it)
    b = Builder("FURN_vinyl")
    record(b, C, Matrix.Translation(Vector((pc.x, pc.y, VINYL_Z))))
    vinyl = b.finish()
    vinyl.data.transform(Matrix.Translation(-pc))
    vinyl.parent = platter
    vinyl.location = (0, 0, 0)

    # ---- tonearm (turns about its pivot): gimbal, S-curved tube, headshell, cartridge, counterweight
    pv = Vector((PIVOT[0], PIVOT[1], 0.0))
    b = Builder("FURN_tonearm")
    sx_, sy_ = stylus_at(0.0)
    tip = Vector((sx_, sy_, ARM_Z))
    base = Vector((PIVOT[0], PIVOT[1], ARM_Z))
    d = (tip - base).normalized()
    side = Vector((d.y, -d.x, 0.0))
    b.cyl((pv.x, pv.y, DECK_TOP + 0.03), 0.012, 0.03, C["chrome"], seg=14)
    b.sphere((pv.x, pv.y, ARM_Z), (0.016, 0.016, 0.014), C["black"], seg=14, rings=8)
    b.box((pv.x, pv.y, ARM_Z + 0.002), (0.04, 0.008, 0.004), C["chrome"], bevel=0.001)
    # S-curve: bends toward the record side, then back, ending at the headshell
    pts = [base + d * 0.012]
    for k in range(1, 9):
        t = k / 8
        pts.append(base + d * (0.012 + (ARM_L - 0.045) * t) + side * (0.018 * math.sin(math.pi * t) * (1 - 0.3 * t)))
    b.tube([tuple(p) for p in pts], 0.0042, C["chrome"], seg=10)
    hs = base + d * (ARM_L - 0.03)
    b.box(tuple(hs + d * 0.012 - Vector((0, 0, 0.002))), (0.016, 0.032, 0.004), C["black"], bevel=0.0015,
          rot=(0, 0, math.atan2(d.y, d.x) - math.pi / 2))
    b.box(tuple(hs + d * 0.016 - Vector((0, 0, 0.011))), (0.012, 0.018, 0.013), C["red"], bevel=0.0015,
          rot=(0, 0, math.atan2(d.y, d.x) - math.pi / 2))
    b.box(tuple(tip - Vector((0, 0, 0.018))), (0.002, 0.002, 0.004), C["chrome"])
    # finger lift on the headshell's side
    lift0 = hs + d * 0.01 + side * -0.012
    b.tube([tuple(lift0), tuple(lift0 + side * -0.014 + Vector((0, 0, 0.006)))], 0.0018, C["chrome"], seg=6)
    # counterweight behind the pivot
    cw = base - d * 0.045
    b.tube([tuple(base - d * 0.01), tuple(cw - d * 0.012)], 0.004, C["chrome"], seg=8)
    b.cyl(tuple(cw), 0.014, 0.026, C["black"], seg=16, rot=(0, math.pi / 2, math.atan2(d.y, d.x)))
    b.cyl(tuple(cw + d * 0.014), 0.0145, 0.003, C["chrome"], seg=16, rot=(0, math.pi / 2, math.atan2(d.y, d.x)))
    tonearm = b.finish()
    tonearm.data.transform(Matrix.Translation(-pv))
    tonearm.location = pv

    # ---- the front sleeve in the crate (with its record in it)
    b = Builder("FURN_sleeve")
    sleeve(b, C, front_sleeve_T(), 0)
    front = b.finish()
    return [sideboard, platter, vinyl, tonearm, front]


def tonearm_tip(yaw_deg, lift=0.0):
    """World position of the finger lift on the headshell for a tonearm yaw (degrees) and lift."""
    from mathutils import Vector
    x, y = stylus_at(yaw_deg)
    tip = Vector((x, y, ARM_Z))
    base = Vector((PIVOT[0], PIVOT[1], ARM_Z))
    d = (tip - base).normalized()
    side = Vector((d.y, -d.x, 0.0))
    hs = base + d * (ARM_L - 0.03)
    return hs + d * 0.01 + side * -0.026 + Vector((0, 0, 0.006 + lift))


def make_fx_notes(path):
    """Hand-drawn music notes for the 'music is playing' effect: three glyphs side by side
    (eighth note, two beamed notes, a quarter note), cream with ink outlines, on transparent."""
    from PIL import Image, ImageDraw, ImageFilter
    S = 128
    im = Image.new("RGBA", (S * 3, S), (0, 0, 0, 0))

    def glyph(d, ox, kind):
        ink, fill = (52, 38, 32, 255), (255, 248, 232, 255)

        def head(cx, cy):
            # tilted oval head, drawn twice for the ink rim
            for r, c in ((0, ink), (-5, fill)):
                pts = []
                for i in range(24):
                    a = 2 * math.pi * i / 24
                    x, y = (22 + r) * math.cos(a), (15 + r) * math.sin(a)
                    ca, sa = math.cos(-0.45), math.sin(-0.45)
                    pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
                d.polygon(pts, fill=c)

        def stem(x, y0, y1):
            d.line((x, y0, x, y1), fill=ink, width=11)
            d.line((x, y0 + 4, x, y1 - 4), fill=fill, width=4)
        if kind == 0:
            stem(ox + 74, 22, 94)
            d.line([(ox + 74, 22), (ox + 98, 40), (ox + 104, 66), (ox + 94, 80)], fill=ink, width=11, joint="curve")
            d.line([(ox + 76, 26), (ox + 96, 42), (ox + 100, 64)], fill=fill, width=4, joint="curve")
            head(ox + 54, 96)
        elif kind == 1:
            stem(ox + 50, 30, 92)
            stem(ox + 106, 18, 80)
            d.polygon([(ox + 44, 24), (ox + 112, 8), (ox + 112, 30), (ox + 44, 46)], fill=ink)
            d.polygon([(ox + 50, 30), (ox + 106, 17), (ox + 106, 23), (ox + 50, 36)], fill=fill)
            head(ox + 32, 94)
            head(ox + 88, 82)
        else:
            stem(ox + 72, 18, 92)
            head(ox + 52, 96)
    d = ImageDraw.Draw(im)
    for k in range(3):
        glyph(d, k * S, k)
    # a soft glow so they read against busy backgrounds
    glow = im.split()[3].filter(ImageFilter.GaussianBlur(5)).point(lambda v: min(255, v) * 0.45)
    bg = Image.new("RGBA", im.size, (255, 244, 220, 0))
    bg.putalpha(glow)
    out = Image.alpha_composite(bg, im)
    out.save(path)
