"""Living room set, remade with detail in the hand-drawn look: the velvet sofa with tufted back, piped cushions,
turned legs and a knitted throw; the oak coffee table with a slatted shelf, a painted tea set on a tray, cups and
saucers, a plate of biscuits, a book with reading glasses and a candle; the wool rug with fringe; and the brass
globe floor lamp on a marble base.

Sizes that her animations rely on stay as they were: the sofa's seat, back and arms keep their old blocks, the
coffee table top stays at 0.425 m, the rug and lamp keep their footprint.
Textures are drawn with PIL: flat colour, a little paint mottling, pencil hatching and ink lines.
"""
import math
import os
import random

INK = (52, 40, 34)


# ------------------------------------------------------------------ textures
def _mottle(im, rnd, cols, n, rmin, rmax, alpha=None, blur=4):
    from PIL import Image, ImageDraw, ImageFilter
    W, H = im.size
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for _ in range(n):
        x, y = rnd.randrange(W), rnd.randrange(H)
        r = rnd.randrange(rmin, rmax)
        c = rnd.choice(cols)
        for ox in (-W, 0, W):            # wrap so the tile repeats cleanly
            for oy in (-H, 0, H):
                d.ellipse((x + ox - r, y + oy - r // 2, x + ox + r, y + oy + r // 2), fill=c + ((alpha or 140),))
    lay = lay.filter(ImageFilter.GaussianBlur(blur))
    im.paste(lay, (0, 0), lay)


def _hatch(d, rnd, W, H, col, n, length=9, slope=0.35, width=1):
    for _ in range(n):
        x, y = rnd.randrange(W), rnd.randrange(H)
        d.line((x, y, x + length * slope, y + length), fill=col, width=width)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    marker = os.path.join(tex_dir, "liv_velvet.png")
    if os.path.exists(marker) and not force:
        return
    rnd = random.Random(31)
    P = lambda n: os.path.join(tex_dir, n)  # noqa: E731

    # velvet: deep green, nap sheen in soft bands, fine weave hatching
    W = 512
    im = Image.new("RGB", (W, W), (50, 92, 57))
    _mottle(im, rnd, [(58, 102, 64), (44, 84, 51)], 60, 40, 90, 70, 18)
    d = ImageDraw.Draw(im)
    _hatch(d, rnd, W, W, (40, 76, 47), 1800, 7, 0.2)
    _hatch(d, rnd, W, W, (70, 116, 74), 500, 5, -0.2)
    im.save(P("liv_velvet.png"))

    # cushions: rust with an embroidered sun motif, mustard stripes, berry with polka dots
    def cushion(base, name, kind):
        S = 512
        im = Image.new("RGB", (S, S), base)
        _mottle(im, rnd, [tuple(min(255, c + 12) for c in base), tuple(max(0, c - 12) for c in base)], 50, 16, 40, 120, 6)
        d = ImageDraw.Draw(im)
        _hatch(d, rnd, S, S, tuple(max(0, c - 28) for c in base), 900, 6, 0.25)
        if kind == "sun":
            cx = cy = S // 2
            for k in range(16):
                a = 2 * math.pi * k / 16
                d.line((cx + 60 * math.cos(a), cy + 60 * math.sin(a), cx + 110 * math.cos(a), cy + 110 * math.sin(a)),
                       fill=(240, 214, 160), width=7)
            d.ellipse((cx - 48, cy - 48, cx + 48, cy + 48), fill=(240, 214, 160), outline=INK, width=4)
            d.ellipse((cx - 20, cy - 20, cx + 20, cy + 20), fill=base, outline=INK, width=3)
            for r in (150, 170):
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(240, 214, 160), width=3)
        elif kind == "stripes":
            for y in range(0, S, 64):
                d.rectangle((0, y + 22, S, y + 40), fill=(246, 234, 204))
                d.line((0, y + 22, S, y + 22), fill=INK, width=2)
                d.line((0, y + 40, S, y + 40), fill=INK, width=2)
                for x in range(0, S, 16):
                    d.line((x, y + 46, x + 8, y + 54), fill=(170, 120, 40), width=3)
        else:
            for j in range(8):
                for i in range(8):
                    x = i * 64 + (32 if j % 2 else 0) + 16
                    y = j * 64 + 32
                    d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(244, 206, 196), outline=INK, width=2)
        d.rectangle((0, 0, S - 1, S - 1), outline=INK, width=6)          # the seam round the edge
        im.save(P(name))
    cushion((200, 100, 59), "liv_cush_sun.png", "sun")
    cushion((221, 176, 72), "liv_cush_stripe.png", "stripes")
    cushion((142, 47, 60), "liv_cush_dots.png", "dots")

    # knitted throw: cream with cable columns, stitch v's, ink edges
    S = 512
    im = Image.new("RGB", (S, S), (236, 216, 182))
    _mottle(im, rnd, [(242, 224, 192), (226, 204, 168)], 60, 16, 40, 120, 6)
    d = ImageDraw.Draw(im)
    for x0 in range(0, S, 64):
        for y in range(0, S, 12):
            for x in range(x0 + 4, x0 + 28, 8):
                d.line((x, y, x + 4, y + 8), fill=(200, 176, 136), width=2)
                d.line((x + 8, y, x + 4, y + 8), fill=(200, 176, 136), width=2)
        for y in range(0, S, 48):            # the twisting cable
            d.arc((x0 + 32, y, x0 + 60, y + 48), 270, 90, fill=(176, 150, 112), width=4)
            d.arc((x0 + 32, y + 24, x0 + 60, y + 72), 90, 270, fill=(176, 150, 112), width=4)
        d.line((x0 + 30, 0, x0 + 30, S), fill=(190, 164, 124), width=2)
        d.line((x0 + 62, 0, x0 + 62, S), fill=(190, 164, 124), width=2)
    d.rectangle((0, S - 26, S, S), fill=(196, 110, 70))
    d.line((0, S - 26, S, S - 26), fill=INK, width=3)
    im.save(P("liv_throw.png"))

    # oak: warm planks with grain lines and knots in pencil
    W, H = 512, 512
    im = Image.new("RGB", (W, H), (184, 128, 76))
    _mottle(im, rnd, [(194, 138, 86), (172, 118, 70)], 70, 20, 70, 110, 10)
    d = ImageDraw.Draw(im)
    for k in range(40):
        y = rnd.randrange(H)
        amp, ph = rnd.uniform(2, 6), rnd.uniform(0, 6.28)
        pts = [(x, y + amp * math.sin(x / 50 + ph)) for x in range(-10, W + 11, 8)]
        d.line(pts, fill=rnd.choice([(166, 112, 64), (178, 124, 74), (150, 100, 58)]), width=rnd.choice((1, 2)))
    for _ in range(4):
        x, y = rnd.randrange(30, W - 30), rnd.randrange(30, H - 30)
        d.ellipse((x - 12, y - 6, x + 12, y + 6), outline=(130, 84, 48), width=2)
        d.ellipse((x - 4, y - 2, x + 4, y + 2), fill=(120, 78, 44))
    im.save(P("liv_oak.png"))

    # teapot glaze: white with a cobalt band of painted flowers and a thin gold line, cylindrical (u round, v up)
    W, H = 1024, 256
    im = Image.new("RGB", (W, H), (243, 240, 232))
    _mottle(im, rnd, [(236, 234, 226), (248, 246, 240)], 60, 20, 50, 120, 8)
    d = ImageDraw.Draw(im)
    b0, b1 = 90, 170
    d.line((0, b0, W, b0), fill=(60, 96, 160), width=4)
    d.line((0, b1, W, b1), fill=(60, 96, 160), width=4)
    d.line((0, b1 + 10, W, b1 + 10), fill=(214, 172, 86), width=3)
    for k in range(12):
        cx, cy = (k + 0.5) * W / 12, (b0 + b1) / 2
        for p in range(5):
            a = 2 * math.pi * p / 5
            px_, py_ = cx + 14 * math.cos(a), cy + 14 * math.sin(a)
            d.ellipse((px_ - 10, py_ - 10, px_ + 10, py_ + 10), fill=(80, 120, 184), outline=(40, 64, 120), width=2)
        d.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=(236, 196, 96))
        lx = cx + W / 24
        d.line((lx - 22, cy + 10, lx + 22, cy - 10), fill=(60, 96, 160), width=3)
        for s in (-1, 1):
            d.ellipse((lx + s * 10 - 7, cy - s * 5 - 4, lx + s * 10 + 7, cy - s * 5 + 4), fill=(120, 160, 120))
    im.save(P("liv_teapot.png"))

    # biscuit top: golden with darker bake spots and chocolate chips
    S = 128
    im = Image.new("RGB", (S, S), (214, 160, 92))
    d = ImageDraw.Draw(im)
    for _ in range(40):
        x, y = rnd.randrange(S), rnd.randrange(S)
        d.ellipse((x - 4, y - 3, x + 4, y + 3), fill=(190, 132, 70))
    for _ in range(9):
        x, y = rnd.randrange(14, S - 14), rnd.randrange(14, S - 14)
        d.ellipse((x - 7, y - 6, x + 7, y + 6), fill=(84, 50, 34), outline=INK)
    d.ellipse((2, 2, S - 3, S - 3), outline=INK, width=4)
    im.save(P("liv_biscuit.png"))

    # rug: the old design redrawn in wool, with ink outlines, tufted flecks and a woven border
    S = 1024
    im = Image.new("RGB", (S, S), (232, 222, 204))
    _mottle(im, rnd, [(226, 214, 194), (238, 230, 214), (222, 210, 190)], 260, 10, 34, 150, 4)
    d = ImageDraw.Draw(im)
    shapes = [("pie", (160, 190, 360, 450), 90, 270, (160, 62, 52)), ("pie", (550, 160, 880, 460), 0, 180, (220, 168, 62)),
              ("pie", (120, 560, 520, 960), 180, 360, (206, 92, 58)), ("ell", (590, 620, 750, 780), 0, 0, (122, 152, 100)),
              ("ell", (175, 255, 245, 325), 0, 0, (222, 168, 62))]
    for kind, box, a0, a1, col in shapes:
        if kind == "pie":
            d.pieslice(box, a0, a1, fill=col, outline=INK, width=5)
        else:
            d.ellipse(box, fill=col, outline=INK, width=5)
    d.ellipse((410, 410, 620, 620), outline=(196, 88, 56), width=22)
    d.ellipse((399, 399, 631, 631), outline=INK, width=3)
    d.ellipse((421, 421, 609, 609), outline=INK, width=3)
    for k in range(7):
        x = 640 + k * 40
        d.ellipse((x - 10, 870 - 10, x + 10, 870 + 10), fill=(122, 152, 100), outline=INK, width=2)
    for inset, col, w in ((24, (196, 88, 56), 14), (52, (222, 168, 62), 6)):
        d.rectangle((inset, inset, S - inset, S - inset), outline=col, width=w)
    for x in range(30, S - 30, 18):                     # woven border ticks
        d.line((x, 34, x + 8, 44), fill=(150, 64, 40), width=2)
        d.line((x, S - 44, x + 8, S - 34), fill=(150, 64, 40), width=2)
    for _ in range(9000):                                # wool flecks
        x, y = rnd.randrange(S), rnd.randrange(S)
        c = im.getpixel((x, y))
        d.point((x, y), fill=tuple(max(0, v - 26) for v in c))
    _hatch(d, rnd, S, S, (204, 190, 168), 2500, 6, 0.3)
    d.rectangle((0, 0, S - 1, S - 1), outline=INK, width=6)
    im.save(P("liv_rug.png"))

    # marble for the lamp base: cream with grey veins
    S = 256
    im = Image.new("RGB", (S, S), (232, 226, 216))
    d = ImageDraw.Draw(im)
    for _ in range(9):
        x, y = rnd.randrange(S), rnd.randrange(S)
        pts = []
        for k in range(12):
            x += rnd.uniform(-20, 26)
            y += rnd.uniform(-8, 20)
            pts.append((x, y))
        d.line(pts, fill=(176, 170, 164), width=rnd.choice((1, 2, 3)))
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    im.save(P("liv_marble.png"))


def materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    return {"velvet": mat("LivVelvet", "#ffffff", 0.95, tex=T("liv_velvet.png")),
            "velvet_dk": mat("LivVelvetDark", "#2f5636", 0.95),
            "pipe": mat("LivPiping", "#cba45a", 0.6),
            "cush_sun": mat("LivCushSun", "#ffffff", 0.95, tex=T("liv_cush_sun.png")),
            "cush_stripe": mat("LivCushStripe", "#ffffff", 0.95, tex=T("liv_cush_stripe.png")),
            "cush_dots": mat("LivCushDots", "#ffffff", 0.95, tex=T("liv_cush_dots.png")),
            "throw": mat("LivThrow", "#ffffff", 0.95, tex=T("liv_throw.png"), double=True),
            "tassel": mat("LivTassel", "#c46e46", 0.9),
            "walnut": mat("LivWalnut", "#6b4632", 0.55),
            "brass": mat("LivBrass", "#d2a85c", 0.3, metal=0.45),
            "oak": mat("LivOak", "#ffffff", 0.6, tex=T("liv_oak.png")),
            "teapot": mat("LivTeapot", "#ffffff", 0.25, tex=T("liv_teapot.png")),
            "china": mat("LivChina", "#f3f0ea", 0.25),
            "china_b": mat("LivChinaBlue", "#7aa0c4", 0.3),
            "tea": mat("LivTea", "#5e3418", 0.15),
            "biscuit": mat("LivBiscuit", "#ffffff", 0.8, tex=T("liv_biscuit.png")),
            "biscuit_side": mat("LivBiscuitSide", "#c98e50", 0.8),
            "sugar": mat("LivSugar", "#fbf8f2", 0.7),
            "silver": mat("LivSilver", "#c9ccd0", 0.25, metal=0.6),
            "glass_frame": mat("LivGlassesFrame", "#3a2a24", 0.4),
            "lens": mat("LivLens", "#dfeef0", 0.05),
            "wax": mat("LivWax", "#f4ead8", 0.6),
            "flame": mat("LivFlame", "#ffd27a", 0.4, emit="#ffc35a", emit_strength=5.0),
            "jar": mat("LivJar", "#d0a36c", 0.2),
            "rug": mat("LivRug", "#ffffff", 1.0, tex=T("liv_rug.png")),
            "fringe": mat("LivFringe", "#efe4cf", 1.0),
            "marble": mat("LivMarble", "#ffffff", 0.35, tex=T("liv_marble.png")),
            "globe": mat("LivGlobe", "#fff3d8", 0.4, emit="#ffd9a0", emit_strength=6.0),
            "cord": mat("LivCord", "#2a2a2a", 0.8),
            "basket": mat("LivBasket", "#b98d58", 0.9),
            "yarn_r": mat("LivYarnRust", "#c8643b", 0.95),
            "yarn_s": mat("LivYarnSage", "#8aa57d", 0.95),
            "mag1": mat("LivMag1", "#e6c66a", 0.7), "mag2": mat("LivMag2", "#5d87b5", 0.7),
            "mag3": mat("LivMag3", "#d97c64", 0.7), "pages": mat("LivPages", "#f3ede0", 0.9)}


# ------------------------------------------------------------------ helpers
def bez(pts, n=10):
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


def uv_cyl(b, fs, c, z0, h, ru=1.0):
    for f in fs:
        for l in f.loops:
            p = l.vert.co
            u = (math.atan2(p.y - c[1], p.x - c[0]) / (2 * math.pi)) % 1.0
            l[b.uv].uv = (u * ru, (p.z - z0) / h)


def uv_top(b, fs, c, size):
    for f in fs:
        for l in f.loops:
            p = l.vert.co
            l[b.uv].uv = ((p.x - c[0]) / size + 0.5, (p.y - c[1]) / size + 0.5)


def rrect(cx, cy, z, w, d, r, n=4):
    """Points round a rounded rectangle (for piping and rims), closed."""
    from mathutils import Vector
    pts = []
    for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ccx, ccy = cx + qx * (w / 2 - r), cy + qy * (d / 2 - r)
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append(Vector((ccx + r * math.cos(a), ccy + r * math.sin(a), z)))
    pts.append(pts[0].copy())
    return pts


def sheet(b, m, rows, uv_rows=None):
    """A grid mesh from rows of points (all rows the same length); UVs run 0..1 across and along."""
    R, C = len(rows), len(rows[0])
    vs = [[b.bm.verts.new(p) for p in row] for row in rows]
    for j in range(R - 1):
        for i in range(C - 1):
            q = (vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i])
            f = b.bm.faces.new(q)
            for l, (jj, ii) in zip(f.loops, ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))):
                l[b.uv].uv = (ii / (C - 1), jj / (R - 1)) if uv_rows is None else uv_rows(jj, ii)
    b.bm.normal_update()
    b._finish_prim([v for r in vs for v in r], m, True, uvmode="none")


# ------------------------------------------------------------------ sofa
def sofa(b, C, x0, x1, y0, y1):
    from mathutils import Vector
    rnd = random.Random(4)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    L = y1 - y0
    V = C["velvet"]
    # the plinth, the back and the arms keep their old blocks (her sitting and lying poses are fitted to them)
    b.rbox((cx, cy, 0.26), (x1 - x0, L, 0.2), 0.04, V, cuts=4)
    b.rbox((x0 + 0.13, cy, 0.6), (0.24, L, 0.55), 0.08, V, cuts=5, puff=0.02, rot=(0, -0.08, 0))
    for y in (y0 + 0.1, y1 - 0.1):
        b.rbox((cx, y, 0.45), (x1 - x0, 0.2, 0.42), 0.08, V, cuts=4)
        # rolled front of the arm: a scroll with piping round it
        b.cyl((x1 - 0.005, y, 0.6), 0.07, 0.012, V, seg=20, rot=(0, math.pi / 2, 0))
        ring = [Vector((x1 + 0.002, y + 0.071 * math.cos(2 * math.pi * k / 20), 0.6 + 0.071 * math.sin(2 * math.pi * k / 20)))
                for k in range(21)]
        b.tube(ring, 0.006, C["pipe"], seg=6)
        # piping along the top of the arm
        b.tube([Vector((x0 + 0.06, y, 0.665)), Vector((x1 - 0.06, y, 0.665))], 0.005, C["velvet_dk"], seg=6)
    # tufting: buttons in a diamond grid on the face of the back, with creases running between them
    a = -0.08
    ca, sa = math.cos(a), math.sin(a)
    bc = Vector((x0 + 0.13, cy, 0.6))

    def on_back(yy, dz, out=0.0):
        lx = 0.12 + out
        return bc + Vector((lx * ca + dz * sa, yy, -lx * sa + dz * ca))
    buttons = []
    for row, dz in enumerate((-0.02, 0.1, 0.22)):
        n = 8 if row % 2 == 0 else 7
        for k in range(n):
            t = (k + (0.5 if row % 2 else 0.0) + 0.5) / 8
            yy = y0 + 0.24 + (L - 0.48) * t - (L - 0.48) / 16
            buttons.append((row, k, yy, dz))
            b.sphere(on_back(yy - cy, dz, -0.002), (0.004, 0.011, 0.011), C["velvet_dk"], seg=10, rings=6)
    for row, k, yy, dz in buttons:
        for row2, k2, yy2, dz2 in buttons:
            if row2 == row + 1 and abs(yy2 - yy) < (L - 0.48) / 8 * 0.6:
                b.tube([on_back(yy - cy, dz, -0.003), on_back((yy + yy2) / 2 - cy, (dz + dz2) / 2, 0.0015),
                        on_back(yy2 - cy, dz2, -0.003)], 0.0022, C["velvet_dk"], seg=4)
    # seat cushions as before, with piping round the top and bottom seams
    for i in range(2):
        y = y0 + 0.22 + (L - 0.44) * (i + 0.5) / 2
        w, dd = x1 - x0 - 0.2, (L - 0.44) / 2 - 0.02
        b.rbox((cx + 0.08, y, 0.43), (w, dd, 0.16), 0.06, V, cuts=5, puff=0.02)
        for z, inset in ((0.4924, 0.018), (0.3676, 0.018)):
            b.tube(rrect(cx + 0.08, y, z, w - 2 * inset, dd - 2 * inset, 0.045), 0.0055, C["velvet_dk"], seg=6)
    # throw pillows in the same spots, each with its own cover, piping and corner tassels
    for (x, y, z, m, r, sz) in ((x0 + 0.30, -1.70, 0.68, C["cush_sun"], 0.35, 0.40),
                                (x0 + 0.27, -0.19, 0.70, C["cush_stripe"], -0.40, 0.36),
                                (x0 + 0.36, -0.29, 0.66, C["cush_dots"], -0.20, 0.38)):
        fs = b.rbox((x, y, z), (0.14, sz, sz), 0.07, m, cuts=6, puff=0.03, rot=(r, -0.25, 0))
        from mathutils import Euler, Matrix
        R = Euler((r, -0.25, 0)).to_matrix()
        for f in fs:
            for l in f.loops:
                p = R.transposed() @ (l.vert.co - Vector((x, y, z)))
                l[b.uv].uv = (p.y / sz + 0.5, p.z / sz + 0.5)
        for sy in (-1, 1):
            for sz_ in (-1, 1):
                c = Vector((x, y, z)) + R @ Vector((0.0, sy * sz * 0.47, sz_ * sz * 0.47))
                d = R @ Vector((0.0, sy, sz_)).normalized()
                b.tube([c, c + d * 0.02, c + d * 0.035 + Vector((0, 0, -0.02))], 0.006, C["tassel"], seg=5, r_end=0.009)
    # turned walnut legs with brass shoes
    for y in (y0 + 0.08, y1 - 0.08):
        for x in (x0 + 0.08, x1 - 0.08):
            b.lathe((x, y, 0.0), [(0.017, 0.0), (0.019, 0.025)], C["brass"], seg=12)
            b.lathe((x, y, 0.025), [(0.017, 0.0), (0.02, 0.04), (0.026, 0.07), (0.022, 0.1), (0.028, 0.125),
                                    (0.03, 0.135)], C["walnut"], seg=12, close_top=True)
    # the knitted throw, draped over the far arm: across the arm top and down both sides, with fringe
    rows = []
    NX, NS = 16, 18
    xa, xb = x0 + 0.28, x0 + 0.74
    path = [(y1 - 0.205, 0.53), (y1 - 0.2, 0.62), (y1 - 0.17, 0.675), (y1 - 0.1, 0.685), (y1 - 0.03, 0.675),
            (y1 + 0.006, 0.63), (y1 + 0.012, 0.5), (y1 + 0.012, 0.36), (y1 + 0.03, 0.30)]
    from mathutils import Vector as Vv
    pp = bez([Vv((0, p[0], p[1])) for p in path[:5]], 8)[:-1] + bez([Vv((0, p[0], p[1])) for p in path[4:]], 9)
    for j in range(NX + 1):
        x = xa + (xb - xa) * j / NX
        row = []
        for i, p in enumerate(pp):
            s = i / (len(pp) - 1)
            fold = 0.012 * math.sin(j * 1.3 + s * 4) * (s > 0.6)   # loose folds where it hangs
            out = 0.008 if 0.2 < s < 0.8 else 0.004
            row.append(Vv((x + 0.02 * math.sin(s * 3 + j) * (s > 0.7), p.y + out + fold, p.z)))
        rows.append(row)
    sheet(b, C["throw"], rows)
    for j in range(0, NX * 3 + 1):
        x = xa + (xb - xa) * j / (NX * 3)
        e = Vv((x, y1 + 0.032, 0.295))
        b.tube([e, e + Vv((0, 0.004, -0.035 - 0.008 * rnd.random()))], 0.0028, C["tassel"], seg=4, r_end=0.0018)


# ------------------------------------------------------------------ coffee table and what's on it
def coffee_table(b, C, tx, ty, book_mats, page_mat):
    from mathutils import Vector
    rnd = random.Random(9)
    O = C["oak"]
    tz = 0.425
    # top with a soft rounded edge and grain on every face
    b.rbox((tx, ty, 0.4), (0.65, 1.0, 0.05), 0.012, O, cuts=2)
    # aprons under the top, legs that taper toward the floor, a slatted lower shelf
    for sx in (-1, 1):
        b.box((tx + sx * 0.27, ty, 0.355), (0.02, 0.86, 0.05), O, bevel=0.004, tile=0.6)
    for sy in (-1, 1):
        b.box((tx, ty + sy * 0.435, 0.355), (0.52, 0.02, 0.05), O, bevel=0.004, tile=0.6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = tx + sx * 0.28, ty + sy * 0.44
            b.lathe((x, y, 0.0), [(0.012, 0.0), (0.016, 0.06), (0.02, 0.3), (0.022, 0.375)], C["walnut"], seg=10,
                    close_top=True)
            b.lathe((x, y, 0.0), [(0.013, 0.0), (0.014, 0.018)], C["brass"], seg=10)
    for k in range(6):
        y = ty - 0.4 + 0.8 * (k + 0.5) / 6
        b.box((tx, y, 0.14), (0.58, 0.11, 0.02), O, bevel=0.004, tile=0.6)
    for sx in (-1, 1):
        b.box((tx + sx * 0.28, ty, 0.125), (0.03, 0.9, 0.03), O, bevel=0.004, tile=0.6)
    # on the shelf: a stack of magazines and a woven basket of yarn
    for k, m in enumerate((C["mag1"], C["mag2"], C["mag3"])):
        z = 0.152 + 0.009 * k
        b.box((tx - 0.12, ty - 0.22, z + 0.004), (0.22, 0.29, 0.008), m, bevel=0.0015, rot=0.06 * (k - 1))
        b.box((tx - 0.12 + 0.002, ty - 0.22, z + 0.004), (0.215, 0.285, 0.006), C["pages"], rot=0.06 * (k - 1))
    bc = (tx + 0.1, ty + 0.22, 0.15)
    fs = b.lathe(bc, [(0.08, 0.0), (0.095, 0.02), (0.11, 0.1), (0.112, 0.112), (0.104, 0.112), (0.1, 0.012),
                      (0.0, 0.012)], C["basket"], seg=28)
    for k in range(7):                                      # woven rows
        z = 0.02 + k * 0.013
        r = 0.096 + 0.014 * (z / 0.1)
        b.tube([Vector((bc[0] + r * math.cos(2 * math.pi * i / 28), bc[1] + r * math.sin(2 * math.pi * i / 28),
                        bc[2] + z + 0.002 * math.sin(i * 1.7 + k))) for i in range(29)], 0.0035, C["basket"], seg=4)
    for (dx, dy, m) in ((-0.03, 0.02, C["yarn_r"]), (0.035, -0.01, C["yarn_s"]), (0.0, -0.045, C["yarn_r"])):
        c = Vector((bc[0] + dx, bc[1] + dy, bc[2] + 0.075))
        b.sphere(c, (0.042, 0.042, 0.04), m, seg=14, rings=10)
        for k in range(5):
            a = k * 0.7
            pts = [c + Vector((0.043 * math.cos(t) * math.cos(a), 0.043 * math.sin(t), 0.041 * math.cos(t) * math.sin(a)))
                   for t in [i * math.pi / 8 for i in range(9)]]
            b.tube(pts, 0.0025, m, seg=4)
    b.tube(bez([(bc[0] + 0.02, bc[1] - 0.04, bc[2] + 0.1), (bc[0] + 0.16, bc[1] - 0.06, bc[2] + 0.08),
                (bc[0] + 0.2, bc[1] - 0.1, 0.0)], 14), 0.0018, C["yarn_r"], seg=4)
    # tray under the tea set: oak disc with a raised rim and two cut-out handles
    tc = (tx, ty - 0.1, tz)
    b.lathe(tc, [(0.0, 0.0), (0.165, 0.0), (0.168, 0.004), (0.168, 0.02), (0.158, 0.02), (0.156, 0.006),
                 (0.0, 0.006)], O, seg=40)
    for s in (-1, 1):
        b.tube(bez([(tc[0] - 0.05, tc[1] + s * 0.165, tz + 0.012), (tc[0], tc[1] + s * 0.2, tz + 0.03),
                    (tc[0] + 0.05, tc[1] + s * 0.165, tz + 0.012)], 8), 0.006, C["walnut"], seg=6)
    # teapot: round painted body, lid with a knob, a curved spout and a looped handle
    pz = tz + 0.006
    prof = [(0.045, 0.0), (0.058, 0.004), (0.082, 0.025), (0.096, 0.055), (0.098, 0.075), (0.09, 0.1), (0.072, 0.12),
            (0.052, 0.13), (0.05, 0.134)]
    fs = b.lathe((tc[0], tc[1], pz), prof, C["teapot"], seg=36)
    uv_cyl(b, fs, tc, pz, 0.14)
    b.lathe((tc[0], tc[1], pz + 0.133), [(0.053, 0.0), (0.054, 0.004), (0.04, 0.02), (0.012, 0.03), (0.0, 0.031)],
            C["china"], seg=28, close_bottom=False)
    b.lathe((tc[0], tc[1], pz + 0.163), [(0.0, 0.0), (0.011, 0.003), (0.013, 0.012), (0.008, 0.02), (0.0, 0.022)],
            C["china_b"], seg=14, close_bottom=False)
    sp = bez([(tc[0] + 0.085, tc[1], pz + 0.04), (tc[0] + 0.13, tc[1], pz + 0.05), (tc[0] + 0.15, tc[1], pz + 0.1),
              (tc[0] + 0.175, tc[1], pz + 0.125)], 12)
    b.tube(sp, 0.016, C["china"], seg=10, r_end=0.0075)
    b.tube(bez([(tc[0] - 0.086, tc[1], pz + 0.098), (tc[0] - 0.15, tc[1], pz + 0.11), (tc[0] - 0.155, tc[1], pz + 0.04),
                (tc[0] - 0.092, tc[1], pz + 0.03)], 14), 0.009, C["china"], seg=8, squash=(0.6, 1.3))
    # a tea tag hanging over the rim
    b.tube(bez([(tc[0] - 0.03, tc[1] + 0.03, pz + 0.135), (tc[0] - 0.05, tc[1] + 0.06, pz + 0.14),
                (tc[0] - 0.06, tc[1] + 0.075, pz + 0.09)], 8), 0.0008, C["pages"], seg=3)
    b.box((tc[0] - 0.06, tc[1] + 0.076, pz + 0.08), (0.016, 0.002, 0.02), C["cush_sun"], rot=0.6)
    # sugar bowl with a spoon
    sc = (tc[0] - 0.06, tc[1] - 0.105, pz)
    b.lathe(sc, [(0.02, 0.0), (0.03, 0.01), (0.036, 0.035), (0.034, 0.04), (0.031, 0.036), (0.0, 0.03)], C["china_b"],
            seg=20)
    b.cyl((sc[0], sc[1], pz + 0.031), 0.03, 0.004, C["sugar"], seg=16)
    b.tube(bez([(sc[0], sc[1], pz + 0.03), (sc[0] + 0.02, sc[1] - 0.01, pz + 0.05), (sc[0] + 0.05, sc[1] - 0.03, pz + 0.06)], 6),
           0.0025, C["silver"], seg=5)
    b.sphere((sc[0] + 0.004, sc[1] + 0.002, pz + 0.033), (0.01, 0.007, 0.003), C["silver"], seg=8, rings=5)
    # two cups on saucers with handles and tea in them
    for (dx, dy, m) in ((0.17, 0.14, C["china_b"]), (-0.12, 0.18, C["china"])):
        c = (tx + dx, ty + dy, tz)
        b.lathe(c, [(0.0, 0.0), (0.06, 0.0), (0.068, 0.006), (0.066, 0.009), (0.035, 0.006), (0.0, 0.006)], m, seg=28)
        cz = tz + 0.006
        b.lathe((c[0], c[1], cz), [(0.025, 0.0), (0.03, 0.004), (0.042, 0.03), (0.047, 0.05), (0.048, 0.054),
                                   (0.044, 0.054), (0.04, 0.03), (0.0, 0.01)], m, seg=28)
        b.cyl((c[0], c[1], cz + 0.043), 0.043, 0.003, C["tea"], seg=24)
        b.tube(bez([(c[0] + 0.044, c[1], cz + 0.045), (c[0] + 0.075, c[1], cz + 0.048), (c[0] + 0.072, c[1], cz + 0.015),
                    (c[0] + 0.04, c[1], cz + 0.016)], 10), 0.0045, m, seg=6, squash=(0.6, 1.2))
        b.lathe((c[0], c[1], cz + 0.042), [(0.044, 0.0), (0.049, 0.0035)], C["brass"], seg=28, close_bottom=False)
        b.box((c[0] - 0.04, c[1] + 0.035, tz + 0.009), (0.06, 0.012, 0.002), C["silver"], bevel=0.001, rot=0.5)
    # plate of biscuits
    pc = (tx - 0.17, ty + 0.36, tz)
    b.lathe(pc, [(0.0, 0.0), (0.07, 0.0), (0.085, 0.01), (0.083, 0.013), (0.06, 0.006), (0.0, 0.006)], C["china"], seg=28)
    for k, (dx, dy, dz, tilt) in enumerate(((-0.02, -0.015, 0.006, 0.0), (0.025, 0.0, 0.006, 0.0),
                                            (0.0, 0.025, 0.006, 0.0), (0.0, 0.0, 0.016, 0.25))):
        c = (pc[0] + dx, pc[1] + dy, pc[2] + dz)
        fs = b.cyl((c[0], c[1], c[2] + 0.005), 0.03, 0.01, C["biscuit_side"], seg=20, rot=(tilt, 0.1 * k, 0))
        tops = [f for f in fs if f.normal.z > 0.8]
        for f in tops:
            f.material_index = b._mi(C["biscuit"])
        uv_top(b, tops, c, 0.06)
    # the book she was reading, open face down? no: closed with a ribbon, reading glasses on top
    bk = (tx + 0.14, ty + 0.38, tz)
    import mathutils
    R = mathutils.Matrix.Rotation(0.3, 3, "Z")
    cov = book_mats[4]
    b.box((bk[0], bk[1], tz + 0.002), (0.2, 0.26, 0.004), cov, bevel=0.0015, rot=0.3)
    b.box((bk[0], bk[1], tz + 0.026), (0.2, 0.26, 0.004), cov, bevel=0.0015, rot=0.3)
    off = R @ Vector((0.004, 0.0, 0.0))
    b.box((bk[0] + off.x, bk[1] + off.y, tz + 0.014), (0.192, 0.252, 0.02), page_mat, rot=0.3)
    sp = R @ Vector((-0.1, 0.0, 0.0))
    b.cyl((bk[0] + sp.x, bk[1] + sp.y, tz + 0.014), 0.014, 0.26, cov, seg=12, rot=(math.pi / 2, 0, 0.3))
    rb = R @ Vector((0.03, 0.13, 0.0))
    b.box((bk[0] + rb.x, bk[1] + rb.y, tz + 0.01), (0.008, 0.004, 0.04), C["cush_dots"], rot=0.3)
    gc = Vector((bk[0], bk[1], tz + 0.034))
    for s in (-1, 1):
        lc = gc + R @ Vector((0.0, s * 0.032, 0.006))
        rim = [lc + R @ Vector((0.022 * math.cos(2 * math.pi * k / 18), 0.027 * math.sin(2 * math.pi * k / 18), 0.0))
               for k in range(19)]
        b.tube(rim, 0.0022, C["glass_frame"], seg=5)
        b.sphere(lc, (0.021, 0.026, 0.0015), C["lens"], seg=16, rings=4, rot=(0, 0, 0.3))
        b.tube([lc + R @ Vector((-0.02, s * 0.02, 0.0)), lc + R @ Vector((-0.08, s * 0.024, -0.003)),
                lc + R @ Vector((-0.1, s * 0.022, -0.006))], 0.0016, C["glass_frame"], seg=4)
    b.tube(bez([gc + R @ Vector((0.0, -0.006, 0.008)), gc + R @ Vector((0.0, 0.0, 0.016)),
                gc + R @ Vector((0.0, 0.006, 0.008))], 6), 0.002, C["glass_frame"], seg=4)
    # a candle in an amber jar
    jc = (tx - 0.2, ty - 0.38, tz)
    b.lathe(jc, [(0.0, 0.0), (0.035, 0.0), (0.038, 0.01), (0.038, 0.07), (0.034, 0.074)], C["jar"], seg=24, close_top=False)
    b.cyl((jc[0], jc[1], tz + 0.04), 0.033, 0.06, C["wax"], seg=20)
    b.tube([(jc[0], jc[1], tz + 0.07), (jc[0], jc[1], tz + 0.078)], 0.0015, C["glass_frame"], seg=4)
    b.sphere((jc[0], jc[1], tz + 0.088), (0.006, 0.006, 0.013), C["flame"], seg=8, rings=6)


# ------------------------------------------------------------------ rug
def rug(b, C, cx, cy, w, d, m=None):
    m = m or C["rug"]
    b.box((cx, cy, 0.006), (w, d, 0.012), m, bevel=0.003)
    for f in b.bm.faces:
        if f.normal.z > 0.9 and f.material_index == b._mi(m):
            for l in f.loops:
                p = l.vert.co
                l[b.uv].uv = ((p.x - (cx - w / 2)) / w, (p.y - (cy - d / 2)) / d)
    from mathutils import Vector
    rnd = random.Random(2)
    for s in (-1, 1):                       # fringe on the two short ends
        x = cx + s * (w / 2)
        for k in range(90):
            y = cy - d / 2 + 0.03 + (d - 0.06) * k / 89
            e = Vector((x + s * (0.045 + 0.01 * rnd.random()), y + 0.01 * (rnd.random() - 0.5), 0.002))
            b.tube([Vector((x - s * 0.005, y, 0.008)), Vector((x + s * 0.02, y, 0.004)), e], 0.0022, C["fringe"], seg=4)


# ------------------------------------------------------------------ floor lamp
def floor_lamp(b, C, lx, ly):
    from mathutils import Vector
    # marble base with a brass collar
    fs = b.lathe((lx, ly, 0.0), [(0.0, 0.0), (0.15, 0.0), (0.162, 0.008), (0.162, 0.026), (0.15, 0.036), (0.06, 0.04),
                                 (0.03, 0.046), (0.0, 0.046)], C["marble"], seg=36)
    uv_top(b, fs, (lx, ly), 0.33)
    b.lathe((lx, ly, 0.044), [(0.02, 0.0), (0.024, 0.006), (0.024, 0.03), (0.016, 0.04)], C["brass"], seg=16,
            close_top=True)
    # the pole in three lengths joined by knurled collars
    for z0, z1 in ((0.08, 0.66), (0.68, 1.26), (1.28, 1.62)):
        b.cyl((lx, ly, (z0 + z1) / 2), 0.011, z1 - z0, C["brass"], seg=12)
    for z in (0.66, 1.26):
        b.lathe((lx, ly, z - 0.006), [(0.0, 0.0), (0.016, 0.0), (0.017, 0.006), (0.017, 0.026), (0.016, 0.032), (0.0, 0.032)],
                C["walnut"], seg=14)
        for k in range(10):
            a = 2 * math.pi * k / 10
            b.box((lx + 0.0175 * math.cos(a), ly + 0.0175 * math.sin(a), z + 0.01), (0.002, 0.002, 0.02), C["brass"],
                  rot=a)
    b.sphere((lx, ly, 1.635), (0.02, 0.02, 0.02), C["brass"], seg=12, rings=8)
    # four curved arms with sockets and opal globes
    for i in range(4):
        z = 0.95 + i * 0.22
        a = 0.6 + i * 0.9
        out = Vector((math.cos(a), math.sin(a), 0.0))
        p0 = Vector((lx, ly, z - 0.05))
        p1 = Vector((lx, ly, 0)) + out * 0.16 + Vector((0, 0, z))
        b.lathe((p0.x, p0.y, p0.z - 0.012), [(0.0, 0.0), (0.015, 0.0), (0.015, 0.024), (0.0, 0.024)], C["brass"], seg=12)
        b.tube(bez([p0, p0 + out * 0.09, p1 - Vector((0, 0, 0.04)), p1], 10), 0.0065, C["brass"], seg=8)
        b.lathe((p1.x, p1.y, p1.z - 0.006), [(0.0, 0.0), (0.014, 0.0), (0.016, 0.012), (0.02, 0.03), (0.0, 0.03)],
                C["brass"], seg=14)
        b.sphere((p1.x, p1.y, p1.z + 0.03 + 0.055), (0.065, 0.065, 0.065), C["globe"], seg=20, rings=12)
        b.lathe((p1.x, p1.y, p1.z + 0.15), [(0.0, 0.0), (0.012, 0.0), (0.006, 0.01), (0.0, 0.012)], C["brass"], seg=10)
    # cord across the floor to the wall, with a little foot switch
    pts = bez([(lx + 0.05, ly + 0.12, 0.006), (lx + 0.12, ly + 0.25, 0.004), (lx - 0.05, ly + 0.32, 0.004),
               (-2.97, ly + 0.36, 0.006)], 16)
    b.tube(pts, 0.0035, C["cord"], seg=5)
    sw = pts[8]
    b.rbox((sw.x, sw.y, 0.01), (0.05, 0.028, 0.016), 0.006, C["cord"], cuts=2)
    b.cyl((sw.x, sw.y, 0.019), 0.008, 0.004, C["brass"], seg=10)
