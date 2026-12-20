"""The shell of the house and the garden, remade with detail in the hand-drawn look: the steel window with glazing
beads, rivets, latches and a deep sill with a plant tray; the front door with raised panels, hinges, a letter slot,
a knob on a back plate and moulded casing; crown moulding, light switches and outlets; the ceiling pipe on proper
brackets; and outside, leafy trees with branches, bushes with flowers, a picket fence with a gate, stepping stones
and grass tufts.
"""
import math
import os
import random

import living_model as LV

INK = (44, 40, 36)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    marker = os.path.join(tex_dir, "st_foliage.png")
    if os.path.exists(marker) and not force:
        return
    rnd = random.Random(19)
    P = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    # foliage: overlapping hand-drawn leaves in three greens, each with an ink edge and a midrib (tileable)
    S = 512
    im = Image.new("RGB", (S, S), (76, 118, 58))
    d = ImageDraw.Draw(im)
    for _ in range(520):
        x, y = rnd.randrange(S), rnd.randrange(S)
        a = rnd.uniform(0, math.pi)
        L, Wd = rnd.uniform(18, 30), rnd.uniform(8, 12)
        c = rnd.choice([(94, 138, 66), (122, 162, 78), (70, 110, 54), (140, 176, 86)])
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                cx, cy = x + ox, y + oy
                pts = []
                for k in range(12):
                    t = 2 * math.pi * k / 12
                    px, py = L * math.cos(t), Wd * math.sin(t) * (1 - 0.3 * math.cos(t))
                    pts.append((cx + px * math.cos(a) - py * math.sin(a), cy + px * math.sin(a) + py * math.cos(a)))
                d.polygon(pts, fill=c, outline=(46, 70, 38))
                d.line((cx - L * 0.8 * math.cos(a), cy - L * 0.8 * math.sin(a), cx + L * 0.8 * math.cos(a),
                        cy + L * 0.8 * math.sin(a)), fill=(60, 92, 46), width=1)
    im.save(P("st_foliage.png"))
    # bark: brown with vertical cracks
    W, H = 256, 512
    im = Image.new("RGB", (W, H), (98, 72, 54))
    d = ImageDraw.Draw(im)
    for k in range(40):
        x = rnd.randrange(W)
        pts = [(x + rnd.uniform(-6, 6), y) for y in range(0, H + 1, 24)]
        d.line(pts, fill=rnd.choice([(70, 50, 38), (120, 92, 70)]), width=rnd.choice((1, 2, 3)))
    im.save(P("st_bark.png"))
    # plaster for the cream and charcoal walls: brushed, with hairline cracks and pencil shading
    for name, base in (("st_plaster_cream.png", (232, 222, 204)), ("st_plaster_charcoal.png", (92, 88, 86))):
        S = 512
        im = Image.new("RGB", (S, S), base)
        LV._mottle(im, rnd, [tuple(min(255, c + 8) for c in base), tuple(max(0, c - 8) for c in base)], 90, 30, 90, 80, 16)
        d = ImageDraw.Draw(im)
        for _ in range(220):
            x, y = rnd.randrange(S), rnd.randrange(S)
            d.arc((x - 30, y - 10, x + 30, y + 10), rnd.randrange(0, 180), rnd.randrange(180, 360),
                  fill=tuple(max(0, c - 10) for c in base), width=1)
        for _ in range(3):
            x, y = rnd.randrange(S), rnd.randrange(S)
            pts = [(x, y)]
            for k in range(6):
                x += rnd.uniform(-14, 14)
                y += rnd.uniform(6, 16)
                pts.append((x, y))
            d.line(pts, fill=tuple(max(0, c - 34) for c in base), width=1)
        im.save(P(name))
    # door panel paint: deep teal with brush strokes
    S = 256
    im = Image.new("RGB", (S, S), (58, 104, 108))
    LV._mottle(im, rnd, [(64, 112, 116), (52, 96, 100)], 40, 16, 40, 100, 6)
    d = ImageDraw.Draw(im)
    LV._hatch(d, rnd, S, S, (46, 86, 90), 500, 12, 0.0)
    im.save(P("st_door.png"))
    # grass tuft card and flowers are geometry; stepping stone top
    S = 128
    im = Image.new("RGB", (S, S), (176, 168, 156))
    d = ImageDraw.Draw(im)
    for _ in range(60):
        x, y = rnd.randrange(S), rnd.randrange(S)
        d.ellipse((x - 4, y - 3, x + 4, y + 3), fill=rnd.choice([(164, 156, 144), (188, 180, 168)]))
    d.ellipse((3, 3, S - 4, S - 4), outline=INK, width=4)
    im.save(P("st_stone.png"))


def materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    C = dict(LV.materials(mat, tex_dir))
    C.update({"foliage": mat("StFoliage", "#ffffff", 0.9, tex=T("st_foliage.png")),
              "bark": mat("StBark", "#ffffff", 0.95, tex=T("st_bark.png")),
              "cream": mat("StPlasterCream", "#ffffff", 0.9, tex=T("st_plaster_cream.png")),
              "charcoal": mat("StPlasterCharcoal", "#ffffff", 0.92, tex=T("st_plaster_charcoal.png")),
              "door": mat("StDoorTeal", "#ffffff", 0.5, tex=T("st_door.png")),
              "trim": mat("StTrimWhite", "#efeae2", 0.6),
              "steel": mat("StSteel", "#232428", 0.45, metal=0.6),
              "plate": mat("StPlate", "#f4f0e8", 0.4),
              "stone": mat("StStone", "#ffffff", 0.9, tex=T("st_stone.png")),
              "picket": mat("StPicket", "#f2ede4", 0.7),
              "grass_blade": mat("StGrassBlade", "#6f9a4a", 0.9, double=True),
              "grass_light": mat("StGrassLight", "#93b75c", 0.9, double=True),
              "petal_w": mat("StPetalWhite", "#f6f2ea", 0.8), "petal_p": mat("StPetalPink", "#ec9cb2", 0.8),
              "petal_y": mat("StPetalYellow", "#f1cd5a", 0.8), "petal_b": mat("StPetalBlue", "#8fb2e0", 0.8),
              "centre": mat("StFlowerCentre", "#e2a23c", 0.8)})
    return C


# ------------------------------------------------------------------ window
def window_detail(b, C, RX, wy0, wy1, wz0, wz1):
    from mathutils import Vector
    fx = RX + 0.05
    # glazing beads round every pane, rivets at the crossings, two latches and a hinge pin on the opening light
    ys = [wy0 + (wy1 - wy0) * i / 4 for i in range(5)]
    zs = [wz0 + (wz1 - wz0) * i / 3 for i in range(4)]
    for i in range(4):
        for j in range(3):
            y0, y1, z0, z1 = ys[i] + 0.017, ys[i + 1] - 0.017, zs[j] + 0.017, zs[j + 1] - 0.017
            pts = [Vector((fx - 0.026, y0, z0)), Vector((fx - 0.026, y1, z0)), Vector((fx - 0.026, y1, z1)),
                   Vector((fx - 0.026, y0, z1)), Vector((fx - 0.026, y0, z0))]
            b.tube(pts, 0.004, C["steel"], seg=4)
    for y in ys:
        for z in zs:
            b.sphere((fx - 0.031, y, z), (0.004, 0.008, 0.008), C["brass"], seg=6, rings=4)
    for z in (zs[1] - 0.15, zs[2] - 0.2):
        y = ys[2]
        b.box((fx - 0.04, y + 0.03, z), (0.012, 0.02, 0.05), C["steel"], bevel=0.002)
        b.tube([Vector((fx - 0.046, y + 0.03, z)), Vector((fx - 0.08, y + 0.03, z - 0.01)), Vector((fx - 0.085, y + 0.07, z - 0.015))],
               0.005, C["steel"], seg=6)
    # a plant tray on the sill with three tiny succulents
    sx, sy = RX - 0.06, wy1 - 0.35
    b.box((sx, sy, wz0 + 0.015), (0.09, 0.42, 0.02), C["oak"], bevel=0.004, tile=0.6)
    rnd = random.Random(6)
    for k in range(3):
        y = sy - 0.14 + 0.14 * k
        b.lathe((sx, y, wz0 + 0.025), [(0.025, 0.0), (0.03, 0.05), (0.032, 0.052)], C["teapot"], seg=14)
        for r in range(8):
            a = 2 * math.pi * r / 8 + rnd.uniform(-0.2, 0.2)
            c = Vector((sx + 0.012 * math.cos(a), y + 0.012 * math.sin(a), wz0 + 0.085))
            b.sphere(tuple(c), (0.014, 0.008, 0.02), C["yarn_s"], seg=6, rings=4, rot=(0.6, 0, a))
        b.sphere((sx, y, wz0 + 0.092), (0.01, 0.01, 0.016), C["yarn_s"], seg=6, rings=4)


# ------------------------------------------------------------------ door
def door(b, C, dx0, dx1, dh, RY, WT):
    from mathutils import Vector
    cx = (dx0 + dx1) / 2
    w = dx1 - dx0 - 0.02
    y = -RY - WT / 2
    b.box((cx, y, dh / 2), (w, 0.05, dh - 0.01), C["door"], bevel=0.008, tile=0.6)
    # raised panels on the room side: two tall over two short, each with a bevelled frame
    for (pz, ph) in ((0.55, 0.7), (1.45, 0.95)):
        for s in (-1, 1):
            pc = Vector((cx + s * w / 4, y + 0.026, pz))
            b.box(tuple(pc), (w / 2 - 0.1, 0.012, ph - 0.06), C["door"], bevel=0.008, tile=0.6)
            for (a, c_) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
                b.tube([pc + Vector((a[0] * (w / 4 - 0.035), 0.007, a[1] * (ph / 2 - 0.015))),
                        pc + Vector((c_[0] * (w / 4 - 0.035), 0.007, c_[1] * (ph / 2 - 0.015)))], 0.005, C["trim"], seg=4)
    # knob on a back plate, a key escutcheon, three hinges, a letter slot
    kx = dx1 - 0.12
    b.rbox((kx, y + 0.03, 1.0), (0.05, 0.008, 0.2), 0.012, C["brass"], cuts=2)
    b.lathe((kx, y + 0.034, 1.03), [(0.0, 0.0), (0.012, 0.0), (0.008, 0.025), (0.028, 0.05), (0.024, 0.064), (0.0, 0.066)],
            C["brass"], seg=16, rot=(-math.pi / 2, 0, 0))
    b.box((kx, y + 0.036, 0.94), (0.008, 0.002, 0.018), C["cord"])
    for z in (0.25, 1.1, 1.95):
        b.box((dx0 + 0.02, y + 0.026, z), (0.03, 0.01, 0.1), C["brass"], bevel=0.002)
        b.cyl((dx0 + 0.008, y + 0.03, z), 0.006, 0.11, C["brass"], seg=8)
    b.box((cx, y + 0.028, 1.02 - 0.0), (0.26, 0.008, 0.05), C["brass"], bevel=0.003)
    b.box((cx, y + 0.033, 1.02), (0.22, 0.002, 0.016), C["cord"])
    # moulded casing on the room side: two legs and a head with a cornice
    for x in (dx0 + 0.03, dx1 - 0.03):
        b.box((x, -RY + 0.01, dh / 2), (0.08, 0.04, dh), C["trim"], bevel=0.006)
        b.box((x, -RY + 0.032, dh / 2), (0.02, 0.006, dh - 0.04), C["walnut"])
        b.box((x, -RY + 0.03, 0.1), (0.09, 0.05, 0.2), C["trim"], bevel=0.008)       # plinth block
    b.box((cx, -RY + 0.01, dh + 0.04), (dx1 - dx0 + 0.12, 0.05, 0.08), C["trim"], bevel=0.008)
    b.box((cx, -RY + 0.02, dh + 0.09), (dx1 - dx0 + 0.18, 0.07, 0.025), C["trim"], bevel=0.006)
    # a coat hook rail beside the door with a scarf and a tote bag
    hx = dx0 - 0.45
    b.box((hx, -RY + 0.015, 1.65), (0.6, 0.03, 0.08), C["oak"], bevel=0.006, tile=0.6)
    for k in range(4):
        x = hx - 0.22 + 0.15 * k
        b.tube(LV.bez([(x, -RY + 0.03, 1.66), (x, -RY + 0.09, 1.64), (x, -RY + 0.1, 1.69)], 6), 0.007, C["brass"], seg=6)
    scarf = [Vector((hx - 0.07, -RY + 0.09, 1.68)), Vector((hx - 0.09, -RY + 0.08, 1.45)), Vector((hx - 0.08, -RY + 0.07, 1.2))]
    b.tube(LV.bez(scarf, 10), 0.03, C["cush_dots"], seg=8, squash=(1.6, 0.4), up_hint=(0, 1, 0))
    scarf2 = [Vector((hx - 0.07, -RY + 0.09, 1.68)), Vector((hx - 0.02, -RY + 0.08, 1.5)), Vector((hx - 0.03, -RY + 0.07, 1.3))]
    b.tube(LV.bez(scarf2, 10), 0.03, C["cush_dots"], seg=8, squash=(1.6, 0.4), up_hint=(0, 1, 0))
    b.rbox((hx + 0.08, -RY + 0.06, 1.42), (0.26, 0.05, 0.3), 0.03, C["throw"], cuts=3, puff=0.01)
    b.tube(LV.bez([(hx - 0.02, -RY + 0.06, 1.56), (hx + 0.08, -RY + 0.09, 1.7), (hx + 0.18, -RY + 0.06, 1.56)], 10), 0.008,
           C["tassel"], seg=6)


# ------------------------------------------------------------------ wall extras
def crown(b, C, p0, p1, n, WALL_H):
    """Crown moulding along one wall: a cove and a fillet."""
    from mathutils import Vector
    a = Vector((p0[0], p0[1], 0))
    c = Vector((p1[0], p1[1], 0))
    nv = Vector((n[0], n[1], 0))
    for (off, z, r) in ((0.02, WALL_H - 0.05, 0.035), (0.008, WALL_H - 0.1, 0.012)):
        b.tube([a + nv * off + Vector((0, 0, z)), c + nv * off + Vector((0, 0, z))], r, C["trim"], seg=8)


def plate(b, C, x, y, z, n, kind):
    """A light switch or an outlet on its plate with two screws; n is the wall's inward normal."""
    from mathutils import Vector
    nv = Vector((n[0], n[1], 0))
    side = Vector((-n[1], n[0], 0))
    c = Vector((x, y, z)) + nv * 0.004
    rot = math.atan2(n[1], n[0])
    b.box(tuple(c), (0.008, 0.075, 0.12), C["plate"], bevel=0.002, rot=(0, 0, rot))
    for dz in (-0.045, 0.045):
        b.sphere(tuple(c + nv * 0.005 + Vector((0, 0, dz))), (0.004, 0.004, 0.004), C["brass"], seg=6, rings=4)
    if kind == "switch":
        b.box(tuple(c + nv * 0.008), (0.012, 0.014, 0.03), C["plate"], bevel=0.002, rot=(0, 0.25, rot))
    else:
        for dz in (-0.022, 0.022):
            for sg in (-1, 1):
                b.box(tuple(c + nv * 0.0045 + side * (sg * 0.008) + Vector((0, 0, dz))), (0.002, 0.003, 0.009), C["cord"],
                      rot=(0, 0, rot))


def pipe_brackets(b, C, RX, RY):
    for x in (-2.6, -1.3, 0.0, 1.3, 2.6):
        b.tube([(x, RY, 2.75), (x, RY - 0.08, 2.75)], 0.012, C["steel"], seg=8)
        ring = [(x, RY - 0.08 + 0.042 * math.cos(2 * math.pi * k / 16), 2.75 + 0.042 * math.sin(2 * math.pi * k / 16))
                for k in range(17)]
        b.tube(ring, 0.007, C["steel"], seg=6)
        b.cyl((x, RY - 0.002, 2.75), 0.03, 0.006, C["steel"], seg=12, rot=(math.pi / 2, 0, 0))


# ------------------------------------------------------------------ garden
def _tile_uv(b, fs, k):
    for f in fs:
        for l in f.loops:
            u, v = l[b.uv].uv
            l[b.uv].uv = (u * k * 2, v * k)


def tree(b, C, x, y, s, rnd):
    from mathutils import Vector
    base = Vector((x, y, 0.0))
    top = base + Vector((rnd.uniform(-0.2, 0.2) * s, rnd.uniform(-0.2, 0.2) * s, 2.0 * s))
    fs = b.tube(LV.bez([base, base + Vector((0, 0, 1.0 * s)), top], 8), 0.15 * s, C["bark"], seg=12, r_end=0.07 * s)
    # roots flaring at the bottom
    for k in range(5):
        a = 2 * math.pi * k / 5 + rnd.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), math.sin(a), 0))
        b.tube(LV.bez([base + Vector((0, 0, 0.25 * s)), base + d * 0.15 * s + Vector((0, 0, 0.05)), base + d * 0.35 * s], 6),
               0.06 * s, C["bark"], seg=8, r_end=0.015 * s)
    # branches, each ending in a cluster of leafy puffs
    for k in range(7):
        a = 2 * math.pi * k / 7 + rnd.uniform(-0.4, 0.4)
        h = rnd.uniform(0.55, 0.95)
        p0 = base.lerp(top, h)
        d = Vector((math.cos(a), math.sin(a), rnd.uniform(0.5, 1.2))).normalized()
        L = rnd.uniform(0.6, 1.0) * s
        p1 = p0 + d * L
        b.tube(LV.bez([p0, p0 + d * L * 0.5 + Vector((0, 0, -0.1 * s)), p1], 6), 0.05 * s, C["bark"], seg=8, r_end=0.02 * s)
        for j in range(4):
            c = p1 + Vector((rnd.uniform(-0.35, 0.35), rnd.uniform(-0.35, 0.35), rnd.uniform(-0.1, 0.35))) * s
            rad = rnd.uniform(0.38, 0.6) * s
            fs = b.sphere(tuple(c), (rad, rad, rad * 0.8), C["foliage"], seg=14, rings=9, uv="sphere")
            _tile_uv(b, fs, 2.5 * s)
            b.jitter(fs, 0.08 * s, seed=int(x * 100 + y * 10 + k * 7 + j))
    for j in range(5):
        c = top + Vector((rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3), rnd.uniform(0.1, 0.6))) * s
        rad = rnd.uniform(0.55, 0.8) * s
        fs = b.sphere(tuple(c), (rad, rad, rad * 0.85), C["foliage"], seg=14, rings=9, uv="sphere")
        _tile_uv(b, fs, 3.0 * s)
        b.jitter(fs, 0.1 * s, seed=int(x * 31 + y * 17 + j))


def bush(b, C, x, y, r, rnd, flowers=True):
    from mathutils import Vector
    for k in range(4):
        c = Vector((x + rnd.uniform(-0.2, 0.2) * r * 2, y + rnd.uniform(-0.2, 0.2) * r * 2, r * 0.75 + rnd.uniform(-0.05, 0.1)))
        rr = r * rnd.uniform(0.6, 0.9)
        fs = b.sphere(tuple(c), (rr, rr, rr * 0.85), C["foliage"], seg=12, rings=8, uv="sphere")
        _tile_uv(b, fs, 1.6)
        b.jitter(fs, 0.04, seed=int(x * 50 + y * 13 + k))
    if flowers:
        m = rnd.choice([C["petal_p"], C["petal_w"], C["petal_y"], C["petal_b"]])
        for k in range(10):
            a = rnd.uniform(0, 2 * math.pi)
            el = rnd.uniform(0.2, 1.2)
            c = Vector((x, y, r * 0.7)) + Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * r * 0.95
            flower(b, C, c, Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))), 0.035, m)


def flower(b, C, c, n, size, m):
    from mathutils import Vector
    n = n.normalized()
    side = n.cross(Vector((0, 0, 1))).normalized() if abs(n.z) < 0.99 else Vector((1, 0, 0))
    up = side.cross(n)
    for k in range(5):
        a = 2 * math.pi * k / 5
        d = side * math.cos(a) + up * math.sin(a)
        b.sphere(tuple(c + d * size * 0.6), (size * 0.5, size * 0.5, size * 0.18), m, seg=8, rings=5,
                 rot=(0, math.acos(max(-1, min(1, n.z))), math.atan2(n.y, n.x)))
    b.sphere(tuple(c + n * size * 0.1), (size * 0.28, size * 0.28, size * 0.2), C["centre"], seg=8, rings=5)


def grass_tufts(b, C, rnd, area, n, avoid):
    from mathutils import Vector
    x0, x1, y0, y1 = area
    k = 0
    while k < n:
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        if any(ax0 <= x <= ax1 and ay0 <= y <= ay1 for ax0, ax1, ay0, ay1 in avoid):
            continue
        k += 1
        for j in range(5):
            a = rnd.uniform(0, 2 * math.pi)
            h = rnd.uniform(0.08, 0.18)
            p0 = Vector((x + 0.02 * math.cos(a), y + 0.02 * math.sin(a), -0.11))
            p1 = p0 + Vector((0.05 * math.cos(a), 0.05 * math.sin(a), h))
            b.tube([p0, p0.lerp(p1, 0.5) + Vector((0, 0, 0.02)), p1], 0.008, rnd.choice([C["grass_blade"], C["grass_light"]]),
                   seg=3, r_end=0.001, squash=(1.0, 0.25))


def garden(b_trees, b_fence, b_ground, C, M, RND):
    from mathutils import Vector
    rnd = random.Random(77)
    trees = [(6.5, 3.5, 1.1), (7.5, -1.5, 0.9), (-6.5, 4.0, 1.2), (5.0, 7.0, 1.0), (-4.0, -6.5, 0.8),
             (3.0, -7.0, 0.7), (-7.5, -2.0, 0.9), (0.5, 7.5, 1.1)]
    for (x, y, s) in trees:
        tree(b_trees, C, x, y, s, rnd)
    # hedge along the back of the house, broken by flowering shrubs, and a row along the east side
    for i in range(10):
        bush(b_trees, C, -3.5 + i * 0.8, 3.2, 0.48, rnd, flowers=(i % 2 == 0))
    for y in (-2.4, -1.8, 2.4):
        bush(b_trees, C, 3.75, y, 0.4, rnd, flowers=True)
    # flower bed by the front door
    for k in range(18):
        x = -3.0 + rnd.uniform(0, 1.0)
        y = -2.85 - rnd.uniform(0, 0.4)
        m = rnd.choice([C["petal_p"], C["petal_w"], C["petal_y"], C["petal_b"]])
        h = rnd.uniform(0.18, 0.35)
        b_trees.tube([Vector((x, y, -0.11)), Vector((x + 0.02, y, h - 0.11))], 0.004, C["grass_blade"], seg=4)
        flower(b_trees, C, Vector((x + 0.02, y, h - 0.1)), Vector((0.2, -0.4, 1.0)), 0.03, m)
    # picket fence with pointed tops, two rails and a gate in line with the path
    for i in range(30):
        x = -9 + i * 0.6
        if abs(x + 1.5) < 0.5:
            continue
        for k in range(3):
            px = x + (k - 1) * 0.2
            b_fence.box((px, 9.0, 0.42), (0.08, 0.025, 0.84), C["picket"], bevel=0.006)
            b_fence.lathe((px, 9.0, 0.84), [(0.0565, 0.0), (0.0, 0.07)], C["picket"], seg=4, rot=(0, 0, math.pi / 4))
        b_fence.box((x, 9.02, 0.45), (0.1, 0.05, 0.95), C["picket"], bevel=0.01)
    for z in (0.3, 0.68):
        b_fence.box((0, 9.035, z), (18, 0.03, 0.07), C["picket"], bevel=0.006)
    # stepping stones along the path to the door and grass tufts across the lawn
    for k in range(9):
        y = -3.3 - k * 0.65
        x = -1.5 + 0.12 * math.sin(k * 1.3)
        fs = b_ground.cyl((x, y, -0.09), 0.24 + 0.03 * math.sin(k), 0.03, C["stone"], seg=14)
        LV.uv_top(b_ground, [f for f in fs if f.normal.z > 0.8], (x, y), 0.5)
    grass_tufts(b_ground, C, rnd, (-9, 9, -9, 9), 320, [(-3.2, 3.2, -2.7, 2.7), (-2.2, -0.8, -9, -2.6)])
