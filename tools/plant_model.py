"""The big corner plant: a detailed monstera in a hand-painted glazed pot.

Hand-drawn look like the rest of the room: flat colours, ink outlines and pencil hatching drawn into
the textures. The leaves are bent grids that show a leaf atlas through an alpha cutout, so the
splits and holes of a mature monstera leaf are real gaps you can see through.
Everything is built in world space around the pot's base centre (px, py); the pot keeps the old
size, so the watering animation still pours onto the soil at SOIL_Z.
"""
import math
import os
import random

POT_R = 0.22          # widest radius of the pot
POT_H = 0.42          # rim height
SOIL_Z = 0.405        # top of the soil
INK = (44, 52, 36)
INK_POT = (58, 44, 36)

# right half of a monstera leaf outline in leaf units (midrib along +y from the sinus at 0 to the
# tip at 1, the two basal lobes hanging below the sinus); mirrored for the left half
OUTLINE = [(0.0, 0.0), (0.06, -0.08), (0.17, -0.135), (0.30, -0.10), (0.40, 0.02), (0.46, 0.20),
           (0.47, 0.38), (0.43, 0.56), (0.35, 0.72), (0.23, 0.86), (0.10, 0.96), (0.0, 1.0)]
Y0, Y1 = -0.16, 1.02          # leaf units covered by the leaf mesh and its atlas cell


def _cr(pts, n=10):
    """Catmull-Rom through pts."""
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    out.append(pts[-1])
    return out


def bez(pts, n=10):
    """Smooth quadratic/cubic Bezier through control points pts (3 or 4), as n+1 points."""
    from mathutils import Vector
    P = [Vector(p) for p in pts]
    out = []
    for k in range(n + 1):
        t = k / n
        Q = list(P)
        while len(Q) > 1:
            Q = [a.lerp(b, t) for a, b in zip(Q, Q[1:])]
        out.append(Q[0])
    return out


def half_width(y, curve):
    best = 0.0
    for (x0, y0), (x1, y1) in zip(curve, curve[1:]):
        if min(y0, y1) <= y <= max(y0, y1) and y1 != y0:
            best = max(best, x0 + (x1 - x0) * (y - y0) / (y1 - y0))
    return best


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    p = os.path.join(tex_dir, "plant_leaves.png")
    if os.path.exists(p) and not force:
        return
    rnd = random.Random(21)
    S = 1024
    atlas = Image.new("RGBA", (S * 3, S), (0, 0, 0, 0))
    right = _cr(OUTLINE, 12)

    def px(x, y, ox):
        return (ox + (x + 0.5) * S, (Y1 - y) / (Y1 - Y0) * S)

    for cell, kind in enumerate(("mature", "split", "young")):
        ox = cell * S
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        sc = 1.0 if kind != "young" else 0.92
        rr = [(x * sc, y) for x, y in right]
        poly = [px(x, y, 0) for x, y in rr] + [px(-x, y, 0) for x, y in reversed(rr)]
        base = (78, 128, 66) if kind != "young" else (112, 160, 80)
        light = (106, 156, 82) if kind != "young" else (140, 186, 98)
        d.polygon(poly, fill=base + (255,))
        # painted light on one half of the blade, soft dabs of colour
        lp = [px(0, y, 0) for _, y in rr] + [px(-x, y, 0) for x, y in reversed(rr)]
        d.polygon(lp, fill=light + (255,))
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).polygon(poly, fill=255)
        dab = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        dd = ImageDraw.Draw(dab)
        for _ in range(140):
            x, y = rnd.randrange(S), rnd.randrange(S)
            r = rnd.randrange(14, 40)
            c = rnd.choice([(92, 140, 72), (70, 118, 60), (118, 166, 90), (84, 132, 70)])
            dd.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=c + (70,))
        dab = dab.filter(ImageFilter.GaussianBlur(6))
        im.paste(dab, (0, 0), Image.composite(dab.getchannel("A"), Image.new("L", (S, S), 0), mask))
        d = ImageDraw.Draw(im)
        # pencil hatching on the shaded half
        for _ in range(700):
            x, y = rnd.randrange(S // 2, S), rnd.randrange(S)
            if mask.getpixel((x, y)) and mask.getpixel((min(S - 1, x + 8), min(S - 1, y + 14))):
                d.line((x, y, x + 4, y + 12), fill=(62, 104, 54, 255), width=1)
        # side veins: pairs curving from the midrib out to the edge
        veins = []
        nv = 7 if kind != "young" else 5
        for i in range(nv):
            y0 = 0.06 + i * (0.80 / nv)
            for sg in (1, -1):
                pts = []
                for k in range(9):
                    t = k / 8
                    x = sg * t * half_width(min(0.99, y0 + 0.18 * t), rr) * 0.97
                    y = y0 + 0.20 * t + 0.03 * t * t
                    pts.append((x, y))
                veins.append((sg, y0, pts))
                d.line([px(x, y, 0) for x, y in pts], fill=(146, 186, 100, 255), width=8)
                d.line([px(x, y, 0) for x, y in pts], fill=(56, 90, 46, 255), width=2)
        # midrib
        mid = [px(0.0, y, 0) for y in [i / 20 for i in range(21)]]
        d.line(mid, fill=(160, 196, 110, 255), width=11)
        d.line([(x - 6, y) for x, y in mid], fill=INK + (255,), width=2)
        # cuts: mature and split leaves have slits from the edge toward the midrib between veins,
        # and the mature one has a row of oval holes near the midrib
        cut = ImageDraw.Draw(mask)
        if kind in ("mature", "split"):
            depth = 0.75 if kind == "split" else 0.55
            for i in range(nv - 1):
                ya = 0.06 + (i + 0.5) * (0.80 / nv)
                for sg in (1, -1):
                    w = half_width(ya + 0.12, rr)
                    inner = (sg * w * (1 - depth), ya + 0.05)
                    outer_a = (sg * (w + 0.05), ya + 0.12 + 0.025)
                    outer_b = (sg * (w + 0.05), ya + 0.12 + 0.065)
                    tri = [px(*inner, 0), px(*outer_a, 0), px(*outer_b, 0)]
                    cut.polygon(tri, fill=0)
                    d.line([px(*inner, 0), px(*outer_a, 0)], fill=INK + (255,), width=5)
                    d.line([px(*inner, 0), px(*outer_b, 0)], fill=INK + (255,), width=5)
            if kind == "mature":
                for i in range(1, nv - 1):
                    ya = 0.06 + (i + 0.5) * (0.80 / nv)
                    for sg in (1, -1):
                        w = half_width(ya, rr)
                        cx, cy = px(sg * w * 0.32, ya + 0.04, 0)
                        a, b = 0.045 * S * (0.6 + 0.4 * rnd.random()), 0.018 * S
                        box = (cx - a, cy - b, cx + a, cy + b)
                        hole = Image.new("L", (S, S), 255)
                        ImageDraw.Draw(hole).ellipse(box, fill=0)
                        hole = hole.rotate(-sg * 28, center=(cx, cy), fillcolor=255)
                        mask = Image.composite(mask, Image.new("L", (S, S), 0), hole)
                        cut = ImageDraw.Draw(mask)
                        ring = Image.new("L", (S, S), 0)
                        ImageDraw.Draw(ring).ellipse((box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4), fill=255)
                        ring = ring.rotate(-sg * 28, center=(cx, cy))
                        im.paste(INK + (255,), (0, 0), ring)
                        im.paste((0, 0, 0, 0), (0, 0), Image.eval(hole, lambda v: 255 - v))
        # ink outline round the blade, then cut everything outside the mask away
        d.line(poly + [poly[0]], fill=INK + (255,), width=6, joint="curve")
        a = im.getchannel("A")
        grown = mask.filter(ImageFilter.MaxFilter(7))
        a = Image.composite(a, Image.new("L", (S, S), 0), grown)
        im.putalpha(a)
        atlas.paste(im, (ox, 0))
    atlas.save(p)

    # the pot: sage glaze, painted terracotta band with dots and leaves, ink lines, a darker foot
    W, H = 1024, 512
    pot = Image.new("RGB", (W, H), (118, 152, 122))
    d = ImageDraw.Draw(pot)
    for _ in range(260):
        x, y = rnd.randrange(W), rnd.randrange(H)
        r = rnd.randrange(14, 44)
        d.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=rnd.choice([(126, 160, 130), (110, 144, 114), (132, 166, 134)]))
    pot = pot.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(pot)
    for _ in range(1300):
        x, y = rnd.randrange(W), rnd.randrange(H)
        d.line((x, y, x + 4, y + 11), fill=(96, 128, 102), width=1)
    b0, b1 = int(H * 0.16), int(H * 0.34)            # the band (image y; 0 = rim)
    d.rectangle((0, b0, W, b1), fill=(206, 124, 84))
    for x in range(0, W, 4):
        d.point((x + rnd.randrange(3), b0 + rnd.randrange(b1 - b0)), fill=(190, 110, 74))
    d.line((0, b0, W, b0), fill=INK_POT, width=4)
    d.line((0, b1, W, b1), fill=INK_POT, width=4)
    for k in range(16):
        cx, cy = (k + 0.5) * W / 16, (b0 + b1) / 2
        d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), fill=(240, 226, 196), outline=INK_POT, width=3)
        d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(222, 168, 70))
        lx = cx + W / 32
        d.ellipse((lx - 14, cy - 7, lx + 14, cy + 7), fill=(108, 146, 90), outline=INK_POT, width=2)
    d.line([(x, int(H * 0.42) + 6 * math.sin(x / W * 2 * math.pi * 12)) for x in range(0, W + 1, 4)],
           fill=(70, 96, 76), width=3)
    d.rectangle((0, H - 40, W, H), fill=(150, 112, 88))
    d.line((0, H - 40, W, H - 40), fill=INK_POT, width=4)
    pot.save(os.path.join(tex_dir, "plant_pot.png"))

    # the soil: dark crumbly earth, bark chips, white perlite, a few pebbles
    S2 = 512
    soil = Image.new("RGB", (S2, S2), (64, 46, 34))
    d = ImageDraw.Draw(soil)
    for _ in range(2200):
        x, y = rnd.randrange(S2), rnd.randrange(S2)
        r = rnd.choice((1, 2, 2, 3))
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([(52, 36, 26), (82, 60, 42), (44, 30, 22)]))
    for _ in range(60):
        x, y = rnd.randrange(S2), rnd.randrange(S2)
        a = rnd.uniform(0, math.pi)
        l = rnd.randrange(10, 22)
        dx, dy = math.cos(a) * l, math.sin(a) * l
        d.line((x, y, x + dx, y + dy), fill=(132, 88, 56), width=6)
        d.line((x, y, x + dx, y + dy), fill=(96, 62, 40), width=2)
    for _ in range(90):
        x, y = rnd.randrange(S2), rnd.randrange(S2)
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(236, 232, 220), outline=(120, 110, 100))
    soil.save(os.path.join(tex_dir, "plant_soil.png"))

    # moss pole: tufts of moss in two greens with ink flecks
    moss = Image.new("RGB", (256, 512), (96, 118, 64))
    d = ImageDraw.Draw(moss)
    for _ in range(900):
        x, y = rnd.randrange(256), rnd.randrange(512)
        r = rnd.randrange(3, 9)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([(110, 134, 72), (84, 104, 56), (126, 146, 80), (102, 88, 60)]))
    for _ in range(300):
        x, y = rnd.randrange(256), rnd.randrange(512)
        d.line((x, y, x + rnd.randrange(-5, 6), y + 6), fill=(58, 70, 42), width=1)
    moss.save(os.path.join(tex_dir, "plant_moss.png"))

    # stems: green with fine darker lengthwise lines
    st = Image.new("RGB", (128, 256), (96, 140, 70))
    d = ImageDraw.Draw(st)
    for x in range(0, 128, 9):
        d.line((x, 0, x + 2, 256), fill=(78, 118, 58), width=2)
    st.save(os.path.join(tex_dir, "plant_stem.png"))


def materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    return {"leaf": mat("PlantLeaf", "#ffffff", 0.6, tex=T("plant_leaves.png"), alpha_tex=True, double=True),
            "pot": mat("PlantPot", "#ffffff", 0.35, tex=T("plant_pot.png")),
            "pot_in": mat("PlantPotInside", "#8c6a52", 0.9),
            "saucer": mat("PlantSaucer", "#c58a62", 0.5),
            "soil": mat("PlantSoil", "#ffffff", 1.0, tex=T("plant_soil.png")),
            "moss": mat("PlantMoss", "#ffffff", 1.0, tex=T("plant_moss.png")),
            "stem": mat("PlantStem", "#ffffff", 0.6, tex=T("plant_stem.png")),
            "roll": mat("PlantLeafRoll", "#8cbb62", 0.6),
            "root": mat("PlantRoot", "#7a5a40", 0.8),
            "twine": mat("PlantTwine", "#cdb48a", 0.9),
            "pebble": mat("PlantPebble", "#b9b2a6", 0.6),
            "bark": mat("PlantBark", "#8a5a36", 0.9)}


def _uv_cyl(b, fs, c, h, v0=0.0, v1=1.0):
    for f in fs:
        for l in f.loops:
            p = l.vert.co
            u = (math.atan2(p.y - c[1], p.x - c[0]) / (2 * math.pi)) % 1.0
            l[b.uv].uv = (u * 2.0, v0 + (v1 - v0) * (p.z - c[2]) / h)


def leaf(b, C, base, d, up, L, cell, droop=0.25, fold=0.12, twist=0.0, wave=0.02, rnd=None):
    """A leaf mesh: a bent grid showing atlas cell `cell` (0 mature, 1 split, 2 young).
    base: where the petiole meets the blade (the sinus), d: midrib direction, up: the leaf's top side."""
    from mathutils import Vector
    d = Vector(d).normalized()
    up = Vector(up)
    side = d.cross(up).normalized()
    nrm = side.cross(d).normalized()
    base = Vector(base)
    NX, NY = 10, 16
    rows = []
    for j in range(NY + 1):
        y = Y0 + (Y1 - Y0) * j / NY
        row = []
        for i in range(NX + 1):
            x = -0.5 + i / NX
            yy = max(0.0, y)
            sag = droop * yy * yy                      # the blade arches over and down
            cup = fold * abs(x) * 2                    # V along the midrib
            wv = wave * math.sin(x * 9 + y * 7) * abs(x) * 2
            tw = twist * yy
            sd = side * math.cos(tw) + nrm * math.sin(tw)
            p = base + d * (y * L) + sd * (x * L) + nrm * (L * (cup + wv - sag))
            v = b.bm.verts.new(p)
            row.append((v, (cell + x + 0.5) / 3.0, (y - Y0) / (Y1 - Y0)))
        rows.append(row)
    fs = []
    for j in range(NY):
        for i in range(NX):
            q = (rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i])
            f = b.bm.faces.new([e[0] for e in q])
            for l, e in zip(f.loops, q):
                l[b.uv].uv = (e[1], e[2])
            fs.append(f)
    b.bm.normal_update()
    b._finish_prim([e[0] for r in rows for e in r], C["leaf"], True, uvmode="none")
    return fs


def geometry(b, C, px, py, seed=5):
    """The whole plant into Builder b, pot base centre at (px, py, 0)."""
    from mathutils import Vector
    rnd = random.Random(seed)
    c = (px, py, 0.0)
    # saucer, then the pot: a foot, a gentle belly, a thick rolled rim and the inner wall
    fs = b.lathe(c, [(0.0, 0.0), (0.20, 0.0), (0.225, 0.006), (0.235, 0.025), (0.228, 0.03), (0.20, 0.018), (0.0, 0.018)],
                 C["saucer"], seg=40)
    prof = [(0.155, 0.018), (0.17, 0.03), (0.195, 0.09), (0.215, 0.2), (0.22, 0.3), (0.214, 0.375), (0.21, 0.39)]
    fs = b.lathe(c, prof, C["pot"], seg=40, close_bottom=False)
    _uv_cyl(b, fs, c, POT_H, 0.0, 1.0)
    fs = b.lathe(c, [(0.21, 0.39), (0.228, 0.398), (0.232, 0.412), (0.226, 0.424), (0.21, 0.426), (0.198, 0.418)],
                 C["pot"], seg=40, close_bottom=False)
    _uv_cyl(b, fs, c, POT_H, 0.0, 1.0)
    b.lathe(c, [(0.198, 0.418), (0.196, SOIL_Z - 0.005)], C["pot_in"], seg=40, close_bottom=False)
    # soil, mounded a little toward the middle, with chips of bark and pebbles on top
    fs = b.lathe(c, [(0.197, SOIL_Z - 0.006), (0.15, SOIL_Z), (0.08, SOIL_Z + 0.012), (0.0, SOIL_Z + 0.016)],
                 C["soil"], seg=32, close_bottom=False)
    for f in fs:
        for l in f.loops:
            p = l.vert.co
            l[b.uv].uv = ((p.x - px) * 2.0 + 0.5, (p.y - py) * 2.0 + 0.5)
    for k in range(9):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.05, 0.17)
        z = SOIL_Z + 0.014 - 0.07 * r
        b.sphere((px + r * math.cos(a), py + r * math.sin(a), z), (0.012, 0.009, 0.006), C["pebble"], seg=8, rings=5,
                 rot=(0, 0, a))
    for k in range(7):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.06, 0.17)
        b.box((px + r * math.cos(a), py + r * math.sin(a), SOIL_Z + 0.012 - 0.06 * r), (0.04, 0.018, 0.006), C["bark"],
              rot=(rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), a), bevel=0.002)
    # the moss pole, leaning a touch toward the corner, tied with twine
    pole_b = Vector((px - 0.03, py + 0.03, SOIL_Z - 0.05))
    pole_t = Vector((px - 0.08, py + 0.08, 1.66))
    fs = b.tube([pole_b.lerp(pole_t, k / 6) for k in range(7)], 0.034, C["moss"], seg=14, r_end=0.03)
    for f in fs:
        for l in f.loops:
            p = l.vert.co
            l[b.uv].uv = ((math.atan2(p.y - py, p.x - px) / math.pi) % 1.0, p.z * 1.5)
    for z in (0.62, 0.95, 1.28, 1.56):
        t = (z - pole_b.z) / (pole_t.z - pole_b.z)
        cc = pole_b.lerp(pole_t, t)
        pts = [cc + Vector((0.037 * math.cos(2 * math.pi * k / 12), 0.037 * math.sin(2 * math.pi * k / 12), 0.004 * math.sin(k)))
               for k in range(13)]
        b.tube(pts, 0.0035, C["twine"], seg=5)
    # leaves: mostly reaching out into the room (+x, -y), a few up the pole and back toward the walls
    # (angle in degrees from +x, petiole length, leaf length, atlas cell, droop, height of the blade base)
    # she stands to the front-right of the pot (about -39 degrees) to water it, so nothing hangs low on that
    # side: low leaves run east along the north wall over the dresser, the ones toward the room sit above her
    # head, and the wall side gets short upright leaves; the bookshelf is just south of the pot
    specs = [(5, 0.50, 0.44, 0, 0.26, 1.12), (-12, 0.42, 0.40, 1, 0.22, 1.40), (-22, 0.45, 0.42, 0, 0.28, 1.86),
             (-58, 0.36, 0.38, 1, 0.24, 1.98), (-38, 0.30, 0.34, 0, 0.20, 2.12), (30, 0.36, 0.34, 0, 0.18, 1.62),
             (65, 0.30, 0.30, 1, 0.16, 1.20), (105, 0.28, 0.28, 2, 0.15, 0.98), (150, 0.26, 0.28, 1, 0.15, 1.52),
             (-95, 0.22, 0.26, 2, 0.14, 2.02), (15, 0.30, 0.30, 2, 0.15, 0.82), (-5, 0.52, 0.40, 1, 0.30, 0.98),
             (-28, 0.40, 0.36, 1, 0.22, 2.30), (42, 0.30, 0.32, 0, 0.18, 1.88)]
    for ang, pl, L, cell, droop, hz in specs:
        a = math.radians(ang + rnd.uniform(-6, 6))
        out = Vector((math.cos(a), math.sin(a), 0.0))
        # the petiole starts low on the pole or in the soil, arcs up and out, ends at the blade
        s0 = Vector((px + 0.03 * out.x, py + 0.03 * out.y, SOIL_Z + 0.01))
        if hz > 1.1:
            s0 = pole_b.lerp(pole_t, (hz - 0.55 - pole_b.z) / (pole_t.z - pole_b.z)) + out * 0.03
        wall = out.x < -0.3 or out.y > 0.3          # little room toward the walls: keep these short and upright
        reach = 0.10 + pl * (0.25 if wall else 0.55)
        tip = Vector((px, py, 0)) + out * reach + Vector((0, 0, hz))
        m1 = s0.lerp(tip, 0.45) + Vector((0, 0, 0.12)) - out * 0.03
        m2 = s0.lerp(tip, 0.8) + Vector((0, 0, 0.06))
        pts = [s0, m1, m2, tip]
        b.tube(bez(pts, 12), 0.0105, C["stem"], seg=8, r_end=0.006)
        # sheath at the base of the petiole
        b.tube(bez([s0, s0.lerp(m1, 0.1), s0.lerp(m1, 0.2)], 3), 0.016, C["stem"], seg=8, r_end=0.009)
        if wall:
            d = out * 0.25 + Vector((0, 0, 0.9)) + Vector((0.3, -0.3, 0))
            L *= 0.85
        else:
            d = (tip - m2).normalized() * 0.4 + out * 0.6 + Vector((0, 0, 0.25))
        up = Vector((0, 0, 1)) - out * 0.35
        leaf(b, C, tip, d, up, L, cell, droop=droop, fold=0.10 + 0.04 * rnd.random(),
             twist=rnd.uniform(-0.35, 0.35), wave=0.015 + 0.015 * rnd.random(), rnd=rnd)
    # a new leaf unfurling at the top of the pole: a rolled cone
    tip = pole_t + Vector((0.05, -0.04, 0.12))
    b.tube(bez([pole_t + Vector((0.03, -0.03, -0.12)), pole_t + Vector((0.05, -0.04, 0.0)), tip], 8), 0.009,
           C["stem"], seg=8)
    b.tube(bez([tip, tip + Vector((0.02, -0.03, 0.10)), tip + Vector((0.05, -0.06, 0.17))], 8), 0.022, C["roll"],
           seg=10, r_end=0.003)
    # aerial roots: thin brown cords that leave the pole, arc out and drop back into the soil
    for ang, z0 in ((-70, 0.66),):
        a = math.radians(ang)
        out = Vector((math.cos(a), math.sin(a), 0.0))
        t = (z0 - pole_b.z) / (pole_t.z - pole_b.z)
        s = pole_b.lerp(pole_t, t) + out * 0.03
        e = Vector((px, py, SOIL_Z + 0.002)) + out * 0.12
        b.tube(bez([s, s + out * 0.16 + Vector((0, 0, 0.02)), e + out * 0.06 + Vector((0, 0, 0.08)), e], 14), 0.0045,
               C["root"], seg=6, r_end=0.003)


def make_small_textures(tex_dir, force=False):
    """Terracotta for the small pots: warm clay with pencil hatching, a darker rim band and ink lines."""
    from PIL import Image, ImageDraw, ImageFilter
    p = os.path.join(tex_dir, "plant_terracotta.png")
    if os.path.exists(p) and not force:
        return
    rnd = random.Random(8)
    W, H = 512, 256
    im = Image.new("RGB", (W, H), (204, 110, 66))
    d = ImageDraw.Draw(im)
    for _ in range(160):
        x, y = rnd.randrange(W), rnd.randrange(H)
        r = rnd.randrange(8, 26)
        d.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=rnd.choice([(212, 120, 74), (192, 100, 60), (218, 132, 86)]))
    im = im.filter(ImageFilter.GaussianBlur(4))
    d = ImageDraw.Draw(im)
    for _ in range(700):
        x, y = rnd.randrange(W), rnd.randrange(H)
        d.line((x, y, x + 3, y + 8), fill=(168, 84, 50), width=1)
    d.rectangle((0, 0, W, int(H * 0.22)), fill=(186, 94, 56))       # the rolled rim (image top = rim)
    d.line((0, int(H * 0.22), W, int(H * 0.22)), fill=INK_POT, width=3)
    for _ in range(40):                                              # white mineral blush near the base
        x, y = rnd.randrange(W), rnd.randrange(int(H * 0.8), H)
        d.ellipse((x - 10, y - 3, x + 10, y + 3), fill=(222, 170, 136))
    im.save(p)


def small_materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    C = materials(mat, tex_dir)
    C.update({"terracotta": mat("PlantTerracotta", "#ffffff", 0.8, tex=T("plant_terracotta.png")),
              "cactus": mat("PlantCactus", "#5f9a5a", 0.6),
              "cactus_rib": mat("PlantCactusRib", "#4b8048", 0.6),
              "spine": mat("PlantSpine", "#f4efe2", 0.5),
              "bloom": mat("PlantBloom", "#ee8aa0", 0.5),
              "bloom_mid": mat("PlantBloomMid", "#f6cf6a", 0.5)})
    return C


def small_plant(b, C, x, y, z, s=1.0, kind="leafy", draws=None, seed=3):
    """A small pot plant on a shelf or table: a painted terracotta pot with a heart-leaf philodendron, or a ribbed
    cactus with spines and a flower. draws: the random angles, so callers keep their own random sequence."""
    from mathutils import Vector
    rnd = random.Random(seed + int(x * 1000) + int(y * 777))
    c = (x, y, z)
    H = 0.13 * s
    fs = b.lathe(c, [(0.058 * s, 0.0), (0.066 * s, 0.006 * s), (0.084 * s, 0.096 * s), (0.084 * s, 0.098 * s),
                     (0.096 * s, 0.102 * s), (0.099 * s, 0.128 * s), (0.092 * s, 0.132 * s), (0.084 * s, 0.128 * s)],
                 C["terracotta"], seg=24)
    _uv_cyl(b, fs, c, H, 0.0, 1.0)
    sz = z + 0.118 * s
    fs = b.lathe(c, [(0.085 * s, sz - z - 0.003), (0.05 * s, sz - z + 0.004 * s), (0.0, sz - z + 0.007 * s)], C["soil"],
                 seg=20, close_bottom=False)
    for f in fs:
        for l in f.loops:
            p = l.vert.co
            l[b.uv].uv = ((p.x - x) * 4.0 + 0.5, (p.y - y) * 4.0 + 0.5)
    for k in range(4):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.02, 0.06) * s
        b.sphere((x + r * math.cos(a), y + r * math.sin(a), sz + 0.004 * s), (0.008 * s, 0.006 * s, 0.004 * s),
                 C["pebble"], seg=6, rings=4, rot=(0, 0, a))
    if kind == "cactus":
        # ribbed body: eight lens-shaped ribs round a core, spines in rows on the ridges, a flower on top
        top = sz + 0.25 * s
        b.sphere((x, y, sz + 0.12 * s), (0.044 * s, 0.044 * s, 0.13 * s), C["cactus"], seg=16, rings=10)
        for k in range(8):
            a = 2 * math.pi * k / 8
            cx, cy = x + 0.03 * s * math.cos(a), y + 0.03 * s * math.sin(a)
            b.sphere((cx, cy, sz + 0.12 * s), (0.022 * s, 0.014 * s, 0.128 * s), C["cactus_rib"], seg=10, rings=10,
                     rot=(0, 0, a))
            for j in range(7):
                t = (j + 1) / 8
                zz = sz + 0.12 * s + (t - 0.5) * 0.22 * s
                rr = 0.052 * s * math.sqrt(max(0.0, 1 - ((zz - sz - 0.12 * s) / (0.13 * s)) ** 2))
                p = Vector((x + rr * math.cos(a), y + rr * math.sin(a), zz))
                o = Vector((math.cos(a), math.sin(a), 0.25)).normalized()
                for sp in (-0.5, 0.0, 0.5):
                    dd = (o + Vector((-math.sin(a) * sp, math.cos(a) * sp, 0.0))).normalized()
                    b.tube([p, p + dd * 0.012 * s], 0.0012 * s, C["spine"], seg=3, r_end=0.0003)
        # an arm
        b.sphere((x + 0.055 * s, y, sz + 0.15 * s), (0.022 * s, 0.022 * s, 0.05 * s), C["cactus"], seg=10, rings=8)
        for k in range(6):
            a = 2 * math.pi * k / 6
            b.sphere((x + 0.012 * s * math.cos(a), y + 0.012 * s * math.sin(a), top), (0.016 * s, 0.008 * s, 0.004 * s),
                     C["bloom"], seg=8, rings=4, rot=(0.35, 0, a))
        b.sphere((x, y, top + 0.004 * s), (0.006 * s, 0.006 * s, 0.004 * s), C["bloom_mid"], seg=8, rings=4)
        return
    # heart-leaf philodendron: leaves on arching stems, the young ones curled up in the middle
    draws = draws or [(2 * math.pi * i / 7, rnd.uniform(0.6, 1.1)) for i in range(7)]
    base = Vector((x, y, sz))
    for i, (a, el) in enumerate(draws):
        out = Vector((math.cos(a), math.sin(a), 0.0))
        L = (0.085 + 0.03 * ((i * 37) % 5) / 4) * s
        tip = base + out * (0.07 + 0.05 * math.cos(el)) * s + Vector((0, 0, (0.04 + 0.09 * math.sin(el)) * s))
        mid = base.lerp(tip, 0.5) + Vector((0, 0, 0.04 * s))
        b.tube(bez([base + out * 0.006, mid, tip], 6), 0.0032 * s, C["stem"], seg=5, r_end=0.0022 * s)
        d = out * 0.8 + Vector((0, 0, 0.35 + 0.3 * math.sin(el)))
        leaf(b, C, tip, d, Vector((0, 0, 1)) - out * 0.3, L, 2, droop=0.3, fold=0.12, twist=rnd.uniform(-0.3, 0.3),
             wave=0.01)
    b.tube(bez([base, base + Vector((0.004, 0, 0.06 * s)), base + Vector((0.01, -0.006, 0.1 * s))], 6), 0.006 * s,
           C["roll"], seg=8, r_end=0.001)
