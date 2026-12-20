"""Builds the island the characters live on, in Blender, for the island map in Godot.

The farm town takes the east part of the island: six lots along a dirt road with cottages (Juniper's brick
loft among them), a town square with a well and a market stall, a red barn and silo, a windmill, fields of
wheat, cabbages, pumpkins and corn, a pond and orchard. The rest of the island is left for later areas:
a forest in the west, grassy hills in the north, and a beach with a dock in the south.

Run (from life-sim/):  /tmp/bpyenv/bin/python tools/build_island.py
Outputs: godot/assets/island.glb, godot/assets/island.json (lots in Godot coordinates).
Blender is Z-up; Godot = (bx, bz, -by).
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from blender_kit import Builder, mat, clear_scene  # noqa: E402
import blender_kit  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEX = os.environ.setdefault("TEX_DIR", os.path.join(ROOT, "art/textures"))
blender_kit.TEX_DIR = TEX
import living_model as LV  # noqa: E402
import structure_model as SM  # noqa: E402

RND = random.Random(11)
R_ISLAND = 72.0
TOWN_Z = 0.6
INK = (52, 40, 34)


# ------------------------------------------------------------------ textures
def make_textures():
    from PIL import Image, ImageDraw, ImageFilter
    rnd = random.Random(3)
    P = lambda n: os.path.join(TEX, n)  # noqa: E731

    def base(size, col, mott, n=80, blur=10):
        im = Image.new("RGB", size, col)
        LV._mottle(im, rnd, mott, n, 20, 60, 90, blur)
        return im, ImageDraw.Draw(im)
    im, d = base((512, 512), (226, 206, 160), [(232, 214, 170), (216, 196, 150)])
    for _ in range(900):
        x, y = rnd.randrange(512), rnd.randrange(512)
        d.point((x, y), fill=(196, 176, 130))
    for _ in range(40):
        x, y = rnd.randrange(512), rnd.randrange(512)
        d.arc((x - 30, y - 8, x + 30, y + 8), 200, 340, fill=(206, 186, 140), width=2)
    im.save(P("isl_sand.png"))
    im, d = base((512, 512), (94, 158, 184), [(104, 168, 192), (84, 146, 174)], 60, 16)
    for _ in range(160):
        x, y = rnd.randrange(512), rnd.randrange(512)
        for ox in (-512, 0, 512):
            d.arc((x + ox - 18, y - 6, x + ox + 18, y + 6), 200, 340, fill=(206, 232, 238), width=3)
    im.save(P("isl_water.png"))
    im, d = base((512, 512), (168, 128, 88), [(178, 138, 96), (156, 118, 80)])
    for _ in range(500):
        x, y = rnd.randrange(512), rnd.randrange(512)
        d.ellipse((x - 3, y - 2, x + 3, y + 2), fill=rnd.choice([(140, 104, 70), (190, 154, 112)]))
    im.save(P("isl_dirt.png"))
    # tilled field: furrows
    im, d = base((512, 512), (128, 92, 62), [(136, 98, 66), (120, 86, 58)])
    for y in range(0, 512, 32):
        d.rectangle((0, y, 512, y + 12), fill=(104, 74, 50))
        d.line((0, y + 12, 512, y + 12), fill=(80, 56, 38), width=2)
    im.save(P("isl_tilled.png"))
    # shingles in rows, three colours of roof
    # hand-drawn grass: deep greens with painted strokes and little clover dots
    im, d = base((512, 512), (98, 150, 70), [(108, 162, 76), (88, 138, 62), (116, 166, 80)], 90, 14)
    for _ in range(2600):
        x, y = rnd.randrange(512), rnd.randrange(512)
        L = rnd.randint(5, 11)
        lean = rnd.randint(-3, 3)
        col = rnd.choice([(70, 116, 50), (76, 124, 54), (138, 184, 98), (126, 176, 90)])
        for ox in (-512, 0, 512):
            for oy in (-512, 0, 512):
                d.line((x + ox, y + oy, x + ox + lean, y + oy - L), fill=col, width=2)
    for _ in range(70):
        x, y = rnd.randrange(16, 496), rnd.randrange(16, 496)
        for k in range(3):
            a = k * 2.1
            d.ellipse((x + 4 * math.cos(a) - 3, y + 4 * math.sin(a) - 3, x + 4 * math.cos(a) + 3, y + 4 * math.sin(a) + 3), fill=(120, 170, 84))
    for _ in range(40):
        x, y = rnd.randrange(8, 504), rnd.randrange(8, 504)
        d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=rnd.choice([(244, 236, 210), (240, 206, 96)]))
    im.save(P("isl_grass.png"))
    # pavers: offset rows of pale stone with ink joints
    im, d = base((256, 256), (206, 198, 184), [(214, 206, 192), (196, 188, 174)], 30, 6)
    for r, y in enumerate(range(0, 256, 64)):
        d.line((0, y, 256, y), fill=(120, 108, 96), width=3)
        off = 32 if r % 2 else 0
        for x in range(off, 256 + 64, 64):
            d.line((x, y, x, y + 64), fill=(120, 108, 96), width=3)
    im.save(P("isl_paver.png"))
    for name, colr in (("isl_shingle_slate.png", (96, 102, 112)), ("isl_shingle_red.png", (178, 78, 58)), ("isl_shingle_blue.png", (78, 104, 136)),
                       ("isl_shingle_green.png", (92, 122, 84)), ("isl_shingle_brown.png", (120, 84, 60))):
        im, d = base((256, 256), colr, [tuple(min(255, c + 10) for c in colr), tuple(max(0, c - 10) for c in colr)], 30, 6)
        for r, y in enumerate(range(0, 256, 32)):
            off = 16 if r % 2 else 0
            d.line((0, y + 30, 256, y + 30), fill=tuple(max(0, c - 50) for c in colr), width=3)
            for x in range(-32 + off, 256, 32):
                d.line((x, y, x, y + 30), fill=tuple(max(0, c - 40) for c in colr), width=2)
        im.save(P(name))
    # clapboard siding in four paints
    for name, colr in (("isl_board_cream.png", (238, 226, 200)), ("isl_board_sage.png", (160, 184, 150)),
                       ("isl_board_blue.png", (150, 180, 206)), ("isl_board_yellow.png", (236, 206, 128)),
                       ("isl_board_red.png", (170, 62, 50))):
        im, d = base((256, 256), colr, [tuple(min(255, c + 8) for c in colr), tuple(max(0, c - 8) for c in colr)], 20, 6)
        for y in range(0, 256, 32):
            d.line((0, y + 30, 256, y + 30), fill=tuple(max(0, c - 46) for c in colr), width=3)
            d.line((0, y + 27, 256, y + 27), fill=tuple(min(255, c + 14) for c in colr), width=2)
        im.save(P(name))
    # crops
    im, d = base((256, 256), (222, 186, 92), [(230, 196, 104), (210, 172, 80)], 30, 6)
    for _ in range(700):
        x, y = rnd.randrange(256), rnd.randrange(256)
        d.line((x, y, x + 2, y - 12), fill=(170, 130, 50), width=1)
        d.ellipse((x - 2, y - 16, x + 3, y - 10), fill=(240, 210, 120))
    im.save(P("isl_wheat.png"))
    im, d = base((256, 256), (96, 146, 64), [(104, 156, 70), (86, 134, 58)], 30, 6)
    for _ in range(400):
        x, y = rnd.randrange(256), rnd.randrange(256)
        d.line((x, y, x + 3, y - 14), fill=(70, 110, 48), width=2)
    im.save(P("isl_corn.png"))


def M_():
    T = lambda n: os.path.join(TEX, n)  # noqa: E731
    C = SM.materials(mat, TEX)
    C.update({
        "grass": mat("IslGrass", "#ffffff", 1.0, tex=T("isl_grass.png")),
        "sand": mat("IslSand", "#ffffff", 1.0, tex=T("isl_sand.png")),
        "water": mat("IslWater", "#ffffff", 0.2, tex=T("isl_water.png")),
        "dirt": mat("IslDirt", "#ffffff", 1.0, tex=T("isl_dirt.png")),
        "tilled": mat("IslTilled", "#ffffff", 1.0, tex=T("isl_tilled.png")),
        "brick": mat("IslBrick", "#ffffff", 0.9, tex=T("brick_albedo.png")),
        "wheat": mat("IslWheat", "#ffffff", 0.9, tex=T("isl_wheat.png")),
        "cornleaf": mat("IslCorn", "#ffffff", 0.9, tex=T("isl_corn.png")),
        "cabbage": mat("IslCabbage", "#8fbf6a", 0.8), "pumpkin": mat("IslPumpkin", "#e0843a", 0.6),
        "stone": mat("IslStone", "#a8a29a", 0.9), "glass": mat("IslGlass", "#6f93b4", 0.1),
        "white": mat("IslWhitePaint", "#f2ede4", 0.6), "red": mat("IslBarnRed", "#a83c30", 0.8),
        "hay": mat("IslHay", "#e2c46a", 0.95), "metal": mat("IslMetal", "#9aa0a6", 0.4, metal=0.5),
        "sail": mat("IslSail", "#f1e6d0", 0.9, double=True), "steel": mat("IslSteel", "#26272b", 0.45, metal=0.5),
        "lamp": mat("IslLampGlow", "#fff1c8", 0.4, emit="#ffd28a", emit_strength=2.0),
        "awning_r": mat("IslAwningRed", "#c8503a", 0.8), "awning_w": mat("IslAwningWhite", "#f6efe2", 0.8),
        "door_teal": mat("IslDoorTeal", "#3a686c", 0.5), "door_red": mat("IslDoorRed", "#a83c30", 0.5),
        "door_yellow": mat("IslDoorYellow", "#d9a441", 0.5), "door_blue": mat("IslDoorBlue", "#3f6e8c", 0.5),
        "door_green": mat("IslDoorGreen", "#4f7a4a", 0.5),
        "sign": mat("IslSign", "#e9d9b8", 0.8),
        "ink": mat("IslInk", "#3a2a22", 0.9), "chalk": mat("IslChalk", "#2f3a34", 0.9),
        "paver": mat("IslPaver", "#ffffff", 0.95, tex=T("isl_paver.png")),
        "awning_g": mat("IslAwningGreen", "#5f8a5a", 0.8), "awning_b": mat("IslAwningBlue", "#5b86b0", 0.8),
        "apple_red": mat("IslApple", "#c23a2e", 0.5), "lemon": mat("IslLemon", "#e9cc4a", 0.5),
        "bread": mat("IslBread", "#c98b4a", 0.8), "post_blue": mat("IslPostBlue", "#3c5e8e", 0.5),
        "flag": mat("IslFlag", "#4d7fb3", 0.8, double=True), "clock": mat("IslClock", "#fbf6ea", 0.6),
        "shingle_slate": mat("IslSlate", "#ffffff", 0.85, tex=T("isl_shingle_slate.png")),
        "cow": mat("IslCow", "#f3eee6", 0.8), "cow_spot": mat("IslCowSpot", "#3b302b", 0.8),
        "pink": mat("IslPink", "#e8a3a0", 0.7), "horn": mat("IslHorn", "#e8dcc0", 0.6),
        "wool": mat("IslWool", "#f1ebdf", 1.0), "sheep_face": mat("IslSheepFace", "#3d322d", 0.8),
        "hen_brown": mat("IslHen", "#a8683c", 0.8), "comb": mat("IslComb", "#d23c32", 0.6),
        "beak": mat("IslBeak", "#e8a83a", 0.6), "hay_end": mat("IslHayEnd", "#c9a54e", 0.95),
        "tractor": mat("IslTractor", "#4f8a4a", 0.45), "hub": mat("IslHub", "#e8c140", 0.5),
        "tire": mat("IslTire", "#2a2624", 0.9), "truck": mat("IslTruck", "#b8443a", 0.45),
        "truck_blue": mat("IslTruckBlue", "#5d8fb0", 0.45),
    })
    for n in ("shingle_red", "shingle_blue", "shingle_green", "shingle_brown", "board_cream", "board_sage", "board_blue",
              "board_yellow", "board_red"):
        C[n] = mat("Isl_" + n, "#ffffff", 0.85, tex=T("isl_%s.png" % n))
    return C


# ------------------------------------------------------------------ terrain
def shore(theta):
    return R_ISLAND * (1.0 + 0.08 * math.sin(3 * theta + 0.7) + 0.05 * math.sin(7 * theta + 2.1) + 0.03 * math.sin(13 * theta))


def ground_h(x, y):
    r = math.hypot(x, y)
    th = math.atan2(y, x)
    s = shore(th)
    t = r / s
    h = TOWN_Z
    # hills in the north and west
    h += 4.5 * max(0.0, math.sin(th - 0.3)) ** 2 * max(0.0, 1 - abs(t - 0.6) / 0.35) * (0.6 + 0.4 * math.sin(x * 0.11) * math.cos(y * 0.09))
    # the town and the fields in the east are flat
    if 8 < x < 64 and -32 < y < 32:
        k = min(1.0, max(0.0, min(x - 8, 64 - x, y + 32, 32 - y) / 6.0))
        h = TOWN_Z * k + h * (1 - k) if k < 1 else TOWN_Z
    # the beach slopes down to the water
    if t > 0.86:
        h = h * max(0.0, (1.0 - t) / 0.14) - 0.8 * max(0.0, (t - 0.98) / 0.1)
    return h


def terrain(C):
    b = Builder("ISL_ground")
    NR, NT = 42, 120
    rows = []
    for i in range(NR + 1):
        row = []
        for j in range(NT):
            th = 2 * math.pi * j / NT
            r = shore(th) * 1.08 * (i / NR) ** 0.9
            x, y = r * math.cos(th), r * math.sin(th)
            row.append(b.bm.verts.new((x, y, ground_h(x, y))))
        rows.append(row)
    for i in range(NR):
        for j in range(NT):
            k = (j + 1) % NT
            if i == 0:
                continue
            f = b.bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][k], rows[i][k]))
            c = f.calc_center_median()
            th = math.atan2(c.y, c.x)
            f.material_index = b._mi(C["sand"] if math.hypot(c.x, c.y) > shore(th) * 0.86 else C["grass"])
            for l in f.loops:
                l[b.uv].uv = (l.vert.co.x / 4.0, l.vert.co.y / 4.0)
    centre = b.bm.verts.new((0, 0, ground_h(0, 0)))
    for j in range(NT):
        k = (j + 1) % NT
        f = b.bm.faces.new((centre, rows[1][j], rows[1][k]))
        f.material_index = b._mi(C["grass"])
        for l in f.loops:
            l[b.uv].uv = (l.vert.co.x / 4.0, l.vert.co.y / 4.0)
    b.bm.normal_update()
    for f in b.bm.faces:
        f.smooth = True
    b.finish()
    w = Builder("ISL_water")
    fs = w.cyl((0, 0, -0.05), 320, 0.02, C["water"], seg=64)
    for f in fs:
        for l in f.loops:
            l[w.uv].uv = (l.vert.co.x / 6.0, l.vert.co.y / 6.0)
    w.finish()


# ------------------------------------------------------------------ helpers
def prism(b, m, pts_lo, pts_hi):
    """Close two matching outlines into a solid (used for gables)."""
    lo = [b.bm.verts.new(p) for p in pts_lo]
    hi = [b.bm.verts.new(p) for p in pts_hi]
    n = len(lo)
    b.bm.faces.new(list(reversed(lo)))
    b.bm.faces.new(hi)
    fs = []
    for i in range(n):
        j = (i + 1) % n
        fs.append(b.bm.faces.new((lo[i], lo[j], hi[j], hi[i])))
    fs += [f for v in lo for f in v.link_faces if f not in fs]
    bmesh.ops.recalc_face_normals(b.bm, faces=list(set(fs)))
    b.bm.normal_update()
    return b._finish_prim(lo + hi, m, False, "world", 1.0)


def roof_plane(b, m, p0, p1, p2, p3, thick=0.08):
    """A slab of shingles between four corners (eave left, eave right, ridge right, ridge left)."""
    vs = [Vector(p) for p in (p0, p1, p2, p3)]
    n = (vs[1] - vs[0]).cross(vs[3] - vs[0]).normalized() * thick
    top = [b.bm.verts.new(v + n) for v in vs]
    bot = [b.bm.verts.new(v) for v in vs]
    fs = [b.bm.faces.new(top), b.bm.faces.new(list(reversed(bot)))]
    for i in range(4):
        j = (i + 1) % 4
        fs.append(b.bm.faces.new((bot[i], bot[j], top[j], top[i])))
    bmesh.ops.recalc_face_normals(b.bm, faces=fs)
    b.bm.normal_update()
    b._finish_prim(top + bot, m, False, "none")
    L = (vs[1] - vs[0]).length
    H = (vs[3] - vs[0]).length
    for f in fs:
        for l in f.loops:
            p = l.vert.co - vs[0]
            l[b.uv].uv = (p.dot((vs[1] - vs[0]).normalized()) / 1.2, p.dot((vs[3] - vs[0]).normalized()) / 1.2)


def window(b, C, x, y, z, w, h, face, shutter=None, box=True):
    """A window on a wall facing `face` (+1/-1 along x for side walls, given as unit vector in local space)."""
    fx, fy = face
    rot = math.atan2(fy, fx)
    off = Vector((fx, fy, 0)) * 0.03
    c = Vector((x, y, z))
    side = Vector((-fy, fx, 0))
    up = Vector((0, 0, 1))
    # the glass sits just proud of the wall inside a frame of four boards, so you can see it
    b.box(tuple(c + off * 0.4), (0.02, w, h), C["glass"], rot=(0, 0, rot))
    for s in (-1, 1):
        b.box(tuple(c + off + side * s * (w / 2 + 0.03)), (0.06, 0.08, h + 0.16), C["white"], rot=(0, 0, rot))
        b.box(tuple(c + off + up * s * (h / 2 + 0.03)), (0.06, w + 0.16, 0.08), C["white"], rot=(0, 0, rot))
    b.box(tuple(c + off * 1.3), (0.03, 0.04, h), C["white"], rot=(0, 0, rot))
    b.box(tuple(c + off * 1.3), (0.03, w, 0.04), C["white"], rot=(0, 0, rot))
    if shutter is not None:
        for s in (-1, 1):
            sc = c + off + side * s * (w / 2 + 0.16)
            b.box(tuple(sc), (0.04, 0.26, h + 0.08), shutter, bevel=0.01, rot=(0, 0, rot))
            for k in range(5):
                b.box(tuple(sc + off * 0.8 + Vector((0, 0, -h / 2 + 0.1 + k * h / 5))), (0.02, 0.22, 0.03), shutter, rot=(0, 0, rot))
    if box:
        bc = c + Vector((fx, fy, 0)) * 0.15 + Vector((0, 0, -h / 2 - 0.12))
        b.box(tuple(bc), (0.22, w + 0.1, 0.18), C["oak"], bevel=0.02, rot=(0, 0, rot))
        for k in range(7):
            p = bc + side * ((k - 3) / 3 * (w / 2)) + Vector((0, 0, 0.14))
            col = RND.choice([C["petal_p"], C["petal_w"], C["petal_y"], C["petal_b"]])
            b.sphere(tuple(p), (0.07, 0.07, 0.06), C["foliage"], seg=8, rings=5, uv="sphere")
            b.sphere(tuple(p + Vector((0, 0, 0.06))), (0.035, 0.035, 0.03), col, seg=6, rings=4)


# ------------------------------------------------------------------ cottage
def cottage(name, C, wall, roof, door, w=6.0, d=5.0, h=2.8, pitch=0.7, porch=True, chimney=True, dormer=False):
    """A cottage built at the origin with its front facing +x; the caller places and turns it."""
    b = Builder(name)
    # stone footing, clapboard walls, corner boards
    b.box((0, 0, 0.2), (d + 0.12, w + 0.12, 0.4), C["stone"], bevel=0.03)
    fs = b.box((0, 0, 0.4 + h / 2), (d, w, h), C[wall], tile=1.2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((sx * d / 2, sy * w / 2, 0.4 + h / 2), (0.14, 0.14, h), C["white"])
    b.box((0, 0, 0.4 + h), (d + 0.1, w + 0.1, 0.12), C["white"])
    # gable roof running along y, shingled, with overhangs, a ridge cap and gables filled in
    top = 0.4 + h + 0.06
    rise = (d / 2) * pitch
    ov = 0.35
    for s in (-1, 1):
        roof_plane(b, C[roof], (s * (d / 2 + ov), -w / 2 - ov, top - ov * pitch), (s * (d / 2 + ov), w / 2 + ov, top - ov * pitch),
                   (0, w / 2 + ov, top + rise), (0, -w / 2 - ov, top + rise))
    b.tube([(0, -w / 2 - ov, top + rise + 0.06), (0, w / 2 + ov, top + rise + 0.06)], 0.09, C["white"], seg=8)
    for s in (-1, 1):
        prism(b, C[wall], [(-d / 2, s * w / 2, top), (d / 2, s * w / 2, top), (0, s * w / 2, top + rise)],
              [(-d / 2, s * (w / 2 - 0.02), top), (d / 2, s * (w / 2 - 0.02), top), (0, s * (w / 2 - 0.02), top + rise)])
        window(b, C, 0, s * (w / 2 + 0.02), top + rise * 0.4, 0.5, 0.5, (0, s), box=False)
    # front door with a frame, knob, step and a lantern; windows with shutters and flower boxes
    fx = d / 2
    b.box((fx + 0.03, 0, 0.4 + 1.05), (0.06, 1.0, 2.1), C[door], bevel=0.02)
    b.box((fx + 0.05, 0, 0.4 + 1.12), (0.06, 1.2, 2.3), C["white"])
    b.box((fx + 0.07, 0, 0.4 + 1.05), (0.04, 0.9, 2.0), C[door], bevel=0.02)
    for k in range(2):
        for j in range(2):
            b.box((fx + 0.1, -0.2 + 0.4 * j, 0.4 + 0.6 + k * 0.85), (0.02, 0.3, 0.6), C[door], bevel=0.015)
    b.sphere((fx + 0.13, 0.32, 0.4 + 1.0), (0.04, 0.04, 0.04), C["brass"], seg=8, rings=6)
    b.box((fx + 0.35, 0, 0.3), (0.6, 1.4, 0.2), C["stone"], bevel=0.02)
    b.box((fx + 0.12, 0.7, 0.4 + 2.0), (0.12, 0.12, 0.25), C["steel"], bevel=0.01)
    b.sphere((fx + 0.16, 0.7, 0.4 + 2.0), (0.05, 0.05, 0.08), C["lamp"], seg=8, rings=6)
    for y in (-w / 2 + 1.2, w / 2 - 1.2):
        window(b, C, fx + 0.02, y, 0.4 + 1.5, 1.0, 1.1, (1, 0), shutter=C[door])
        window(b, C, -fx - 0.02, y, 0.4 + 1.5, 1.0, 1.1, (-1, 0), shutter=C[door])
    for s in (-1, 1):
        window(b, C, 0, s * (w / 2 + 0.02), 0.4 + 1.5, 1.0, 1.1, (0, s), shutter=C[door])
    if chimney:
        cx, cy = -d / 4, w / 2 - 1.0
        b.box((cx, cy, top + rise * 0.6 + 0.6), (0.6, 0.6, 2.4), C["brick"], tile=0.6)
        b.box((cx, cy, top + rise * 0.6 + 1.85), (0.72, 0.72, 0.12), C["stone"])
        b.cyl((cx, cy, top + rise * 0.6 + 2.0), 0.12, 0.25, C["steel"], seg=10)
    if porch:
        pz = 0.5
        b.box((fx + 1.0, 0, pz - 0.05), (1.8, w * 0.7, 0.12), C["oak"], tile=0.6)
        for y in (-w * 0.33, w * 0.33):
            b.box((fx + 1.8, y, pz + 1.15), (0.12, 0.12, 2.3), C["white"])
        roof_plane(b, C[roof], (fx + 2.1, -w * 0.37, pz + 2.35), (fx + 2.1, w * 0.37, pz + 2.35), (fx + 0.05, w * 0.37, pz + 2.85),
                   (fx + 0.05, -w * 0.37, pz + 2.85), 0.06)
        for k in range(11):
            y = -w * 0.33 + w * 0.66 * k / 10
            if abs(y) < 0.6:
                continue
            b.box((fx + 1.85, y, pz + 0.35), (0.04, 0.04, 0.6), C["white"])
        for y in (-w * 0.33, w * 0.33):
            b.box((fx + 1.85, y * 0.5 + (0.3 if y > 0 else -0.3), pz + 0.66), (0.08, abs(y) - 0.6, 0.06), C["white"])
        # a bench and a pot plant on the porch
        b.box((fx + 0.45, -w * 0.22, pz + 0.45), (0.4, 1.2, 0.06), C["oak"])
        b.box((fx + 0.3, -w * 0.22, pz + 0.75), (0.06, 1.2, 0.5), C["oak"])
        b.lathe((fx + 0.5, w * 0.25, pz), [(0.14, 0.0), (0.18, 0.3)], C["terracotta"] if "terracotta" in C else C["oak"], seg=12)
        b.sphere((fx + 0.5, w * 0.25, pz + 0.45), (0.25, 0.25, 0.25), C["foliage"], seg=10, rings=6, uv="sphere")
    if dormer:
        dx = d * 0.18
        b.box((dx, 0, top + rise * 0.45 + 0.4), (0.9, 1.3, 0.9), C[wall], tile=1.2)
        roof_plane(b, C[roof], (dx + 0.6, -0.8, top + rise * 0.45 + 0.85), (dx + 0.6, 0.0, top + rise * 0.45 + 1.25),
                   (dx - 0.6, 0.0, top + rise * 0.45 + 1.25), (dx - 0.6, -0.8, top + rise * 0.45 + 0.85), 0.05)
        roof_plane(b, C[roof], (dx - 0.6, 0.8, top + rise * 0.45 + 0.85), (dx - 0.6, 0.0, top + rise * 0.45 + 1.25),
                   (dx + 0.6, 0.0, top + rise * 0.45 + 1.25), (dx + 0.6, 0.8, top + rise * 0.45 + 0.85), 0.05)
        window(b, C, dx + 0.47, 0, top + rise * 0.45 + 0.4, 0.6, 0.55, (1, 0), box=False)
    return b


def loft(name, C):
    """Juniper's brick loft: two storeys of brick, big black steel windows, a flat roof with a parapet."""
    b = Builder(name)
    w, d, h = 7.0, 6.2, 6.2
    b.box((0, 0, 0.2), (d + 0.12, w + 0.12, 0.4), C["stone"], bevel=0.03)
    b.box((0, 0, 0.4 + h / 2), (d, w, h), C["brick"], tile=0.8)
    b.box((0, 0, 0.4 + h + 0.15), (d + 0.2, w + 0.2, 0.3), C["stone"])
    for s in (-1, 1):
        b.box((0, s * (w / 2 + 0.05), 0.4 + h + 0.45), (d + 0.2, 0.12, 0.4), C["brick"], tile=0.8)
        b.box((s * (d / 2 + 0.05), 0, 0.4 + h + 0.45), (0.12, w + 0.2, 0.4), C["brick"], tile=0.8)
    # steel grid windows on both floors
    for z in (0.4 + 1.5, 0.4 + 4.6):
        for y in (-1.6, 1.6):
            for (fx, face) in ((d / 2 + 0.02, (1, 0)), (-d / 2 - 0.02, (-1, 0))):
                b.box((fx, y, z), (0.08, 2.2, 2.0), C["steel"])
                b.box((fx + face[0] * 0.02, y, z), (0.06, 2.0, 1.8), C["glass"])
                for k in (-1, 0, 1):
                    b.box((fx + face[0] * 0.05, y + k * 0.5, z), (0.04, 0.05, 1.8), C["steel"])
                b.box((fx + face[0] * 0.05, y, z), (0.04, 2.0, 0.05), C["steel"])
    for s in (-1, 1):
        for z in (0.4 + 1.5, 0.4 + 4.6):
            b.box((0, s * (w / 2 + 0.02), z), (2.6, 0.08, 2.0), C["steel"])
            b.box((0, s * (w / 2 + 0.04), z), (2.4, 0.06, 1.8), C["glass"])
            for k in (-1, 0, 1):
                b.box((k * 0.6, s * (w / 2 + 0.07), z), (0.05, 0.04, 1.8), C["steel"])
    # the teal door from the room inside, a little awning and a bike by the wall
    fx = d / 2
    b.box((fx + 0.1, -2.9, 0.4 + 1.1), (0.06, 1.0, 2.2), C["door_teal"], bevel=0.02)
    b.box((fx + 0.05, -2.9, 0.4 + 1.2), (0.06, 1.2, 2.4), C["white"])
    b.sphere((fx + 0.15, -2.55, 0.4 + 1.0), (0.04, 0.04, 0.04), C["brass"], seg=8, rings=6)
    roof_plane(b, C["shingle_brown"], (fx + 0.9, -3.6, 0.4 + 2.55), (fx + 0.9, -2.2, 0.4 + 2.55), (fx, -2.2, 0.4 + 2.85),
               (fx, -3.6, 0.4 + 2.85), 0.05)
    b.box((fx + 0.4, -2.9, 0.3), (0.8, 1.4, 0.2), C["stone"])
    # roof garden: planters and a little shed
    for y in (-2.4, 0.0, 2.4):
        b.box((d / 2 - 0.6, y, 0.4 + h + 0.55), (0.6, 1.6, 0.5), C["oak"], tile=0.6)
        for k in range(4):
            b.sphere((d / 2 - 0.6, y - 0.6 + 0.4 * k, 0.4 + h + 0.95), (0.25, 0.25, 0.22), C["foliage"], seg=10, rings=6, uv="sphere")
    b.box((-d / 2 + 1.0, 2.2, 0.4 + h + 1.1), (1.4, 1.6, 1.6), C["board_sage"], tile=1.2)
    roof_plane(b, C["shingle_green"], (-d / 2 + 0.2, 1.3, 0.4 + h + 1.9), (-d / 2 + 0.2, 3.1, 0.4 + h + 1.9),
               (-d / 2 + 1.8, 3.1, 0.4 + h + 2.2), (-d / 2 + 1.8, 1.3, 0.4 + h + 2.2), 0.05)
    # a downpipe
    b.tube([(d / 2 + 0.08, w / 2 + 0.05, 0.4), (d / 2 + 0.08, w / 2 + 0.05, 0.4 + h + 0.3)], 0.06, C["steel"], seg=8)
    return b


def yard(name, C, w, d, fence=True):
    """The lot around a house: lawn, a stone path to the road, a picket fence and a mailbox."""
    b = Builder(name)
    L, W = 11.0, 11.0
    b.box((0, 0, TOWN_Z + 0.01), (L, W, 0.02), C["grass"], tile=3.0)
    for k in range(5):
        x = d / 2 + 0.9 + k * 0.85
        fs = b.cyl((x, 0.12 * math.sin(k), TOWN_Z + 0.03), 0.3, 0.03, C["stone"], seg=12)
    if fence:
        for s in (-1, 1):
            for k in range(23):
                y = -W / 2 + k * W / 22
                b.box((-L / 2, y, TOWN_Z + 0.4), (0.05, 0.08, 0.8), C["picket"])
            for k in range(23):
                x = -L / 2 + k * L / 22
                b.box((x, s * W / 2, TOWN_Z + 0.4), (0.08, 0.05, 0.8), C["picket"])
        for k in range(23):
            y = -W / 2 + k * W / 22
            if abs(y) < 0.8:
                continue
            b.box((L / 2, y, TOWN_Z + 0.4), (0.05, 0.08, 0.8), C["picket"])
        for z in (0.3, 0.65):
            for s in (-1, 1):
                b.box((0, s * W / 2, TOWN_Z + z), (L, 0.03, 0.06), C["picket"])
            b.box((-L / 2, 0, TOWN_Z + z), (0.03, W, 0.06), C["picket"])
            for s in (-1, 1):
                b.box((L / 2, s * (W / 4 + 0.4), TOWN_Z + z), (0.03, W / 2 - 0.8, 0.06), C["picket"])
    b.cyl((L / 2 - 0.3, 1.2, TOWN_Z + 0.5), 0.05, 1.0, C["oak"], seg=8)
    b.rbox((L / 2 - 0.3, 1.2, TOWN_Z + 1.08), (0.25, 0.45, 0.22), 0.08, C["door_red"], cuts=2)
    # a tree in the corner of the yard and some flower beds along the house
    SM.bush(b, C, -L / 2 + 1.2, W / 2 - 1.2, 0.6, RND, flowers=True)
    tree_small(b, C, -L / 2 + 1.6, -W / 2 + 1.6, TOWN_Z, 1.0)
    return b


def tree_small(b, C, x, y, z, s):
    b.tube(LV.bez([(x, y, z), (x + 0.1 * s, y, z + 1.4 * s), (x, y + 0.1 * s, z + 2.4 * s)], 4), 0.18 * s, C["bark"], seg=8,
           r_end=0.08 * s)
    for k in range(5):
        a = 2 * math.pi * k / 5 + RND.uniform(-0.3, 0.3)
        r = 0.8 * s
        c = (x + math.cos(a) * r * 0.7, y + math.sin(a) * r * 0.7, z + (2.4 + RND.uniform(0, 0.6)) * s)
        rad = RND.uniform(0.9, 1.2) * s
        fs = b.sphere(c, (rad, rad, rad * 0.85), C["foliage"], seg=10, rings=7, uv="sphere")
        SM._tile_uv(b, fs, 2.0 * s)
        b.jitter(fs, 0.1 * s, seed=int(x * 13 + y * 7 + k))
    fs = b.sphere((x, y, z + 3.3 * s), (1.0 * s, 1.0 * s, 0.9 * s), C["foliage"], seg=10, rings=7, uv="sphere")
    SM._tile_uv(b, fs, 2.0 * s)


def place(ob, x, y, z, rot):
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, rot)


# ------------------------------------------------------------------ the farm town
LOTS = [
    # id, name, (x, y), facing (radians, 0 = front toward +x), kind, wall, roof, door, residents
    ("juniper", "Juniper's loft", (20.0, 10.0), 0.0, "loft", None, None, None, "Juniper"),
    ("maple", "Maple cottage", (20.0, -10.0), 0.0, "cottage", "board_cream", "shingle_red", "door_red", ""),
    ("clover", "Clover house", (40.0, 10.0), math.pi, "cottage", "board_sage", "shingle_brown", "door_yellow", ""),
    ("hayfield", "Hayfield farmhouse", (40.0, -10.0), math.pi, "cottage", "board_yellow", "shingle_green", "door_green", ""),
    ("bluedoor", "Blue door cottage", (20.0, -24.0), 0.0, "cottage", "board_blue", "shingle_blue", "door_blue", ""),
    ("orchard", "Orchard cottage", (40.0, 24.0), math.pi, "cottage", "board_cream", "shingle_blue", "door_teal", ""),
]


def road(C, pts, w, name):
    b = Builder(name)
    for p, q in zip(pts, pts[1:]):
        p, q = Vector(p), Vector(q)
        d = q - p
        L = d.length
        c = (p + q) / 2
        fs = b.box((c.x, c.y, TOWN_Z + 0.015), (L + w, w, 0.03), C["dirt"], rot=(0, 0, math.atan2(d.y, d.x)), tile=2.0)
        # cart ruts
        for s in (-1, 1):
            n = Vector((-d.y, d.x, 0)).normalized() * s * w * 0.22
            b.box((c.x + n.x, c.y + n.y, TOWN_Z + 0.032), (L + w * 0.6, 0.18, 0.004), C["tilled"], rot=(0, 0, math.atan2(d.y, d.x)))
    b.finish()


def town(C):
    road(C, [(30, -34), (30, 34)], 3.0, "ISL_road_main")
    road(C, [(8, 0), (30, 0), (62, 0)], 2.6, "ISL_road_cross")
    road(C, [(30, 34), (22, 44), (8, 50)], 2.2, "ISL_road_north")
    lots_out = []
    for (lid, nm, (x, y), face, kind, wall, roof, door, who) in LOTS:
        if kind == "loft":
            hb = loft("HOUSE_" + lid, C)
            w_, d_ = 7.0, 6.2
        else:
            hb = cottage("HOUSE_" + lid, C, wall, roof, door, dormer=lid in ("clover", "orchard"))
            w_, d_ = 6.0, 5.0
        ho = hb.finish()
        place(ho, x, y, TOWN_Z, face)
        yb = yard("LOT_" + lid, C, w_, d_)
        yo = yb.finish()
        place(yo, x, y, 0.0, face)
        # godot: (x, z) = (bx, -by); facing as a direction on the ground
        lots_out.append({"id": lid, "name": nm, "house": "HOUSE_" + lid, "lot": "LOT_" + lid,
                         "center": [x, TOWN_Z, -y], "front": [math.cos(face), 0.0, -math.sin(face)], "size": [11.0, 11.0],
                         "residents": who, "kind": kind})
    square(C)
    barn(C, 50.0, -14.0)
    windmill(C, 54.0, 22.0)
    fields(C)
    pond(C, 14.0, 26.0)
    orchard(C, 50.0, 8.0)
    street(C)
    main_street(C)
    barnyard(C)
    tractor(C, 55.6, -15.5, 2.6)
    truck(C, 31.0, -14.5, math.pi / 2)
    truck(C, 27.6, 12.5, -math.pi / 2, paint="truck_blue")
    return lots_out


def square(C):
    b = Builder("ISL_square")
    x, y = 30.0, 0.0
    b.cyl((x, y, TOWN_Z + 0.02), 5.5, 0.04, C["stone"], seg=32)
    for k in range(32):
        a = 2 * math.pi * k / 32
        b.box((x + 5.5 * math.cos(a), y + 5.5 * math.sin(a), TOWN_Z + 0.06), (0.3, 1.05, 0.08), C["stone"], rot=(0, 0, a))
    # the well: stone ring, a little shingled roof on posts, a bucket on a rope
    b.lathe((x, y, TOWN_Z), [(0.9, 0.0), (0.95, 0.8), (0.7, 0.8), (0.65, 0.1), (0.0, 0.1)], C["stone"], seg=24)
    for s in (-1, 1):
        b.box((x, y + s * 0.8, TOWN_Z + 1.4), (0.12, 0.12, 1.3), C["oak"])
    b.tube([(x, y - 0.8, TOWN_Z + 1.6), (x, y + 0.8, TOWN_Z + 1.6)], 0.05, C["oak"], seg=8)
    for s in (-1, 1):
        roof_plane(b, C["shingle_red"], (x + s * 0.8, -1.1, TOWN_Z + 1.95), (x + s * 0.8, 1.1, TOWN_Z + 1.95),
                   (x, 1.1, TOWN_Z + 2.45), (x, -1.1, TOWN_Z + 2.45), 0.05)
    b.tube([(x, y, TOWN_Z + 1.6), (x, y, TOWN_Z + 1.1)], 0.01, C["hay"], seg=4)
    b.lathe((x, y, TOWN_Z + 0.9), [(0.12, 0.0), (0.15, 0.2)], C["metal"], seg=12)
    # benches, lamp posts, a market stall with a striped awning and crates of produce, a signpost
    for k in range(4):
        a = 2 * math.pi * k / 4 + math.pi / 4
        bx, by = x + 3.8 * math.cos(a), y + 3.8 * math.sin(a)
        b.box((bx, by, TOWN_Z + 0.45), (0.5, 1.4, 0.06), C["oak"], rot=(0, 0, a))
        b.box((bx + 0.25 * math.cos(a), by + 0.25 * math.sin(a), TOWN_Z + 0.75), (0.06, 1.4, 0.5), C["oak"], rot=(0, 0, a))
        for s in (-1, 1):
            p = Vector((bx, by, 0)) + Vector((-math.sin(a), math.cos(a), 0)) * s * 0.6
            b.box((p.x, p.y, TOWN_Z + 0.22), (0.4, 0.06, 0.44), C["steel"], rot=(0, 0, a))
        lx, ly = x + 5.0 * math.cos(a + 0.4), y + 5.0 * math.sin(a + 0.4)
        b.cyl((lx, ly, TOWN_Z + 1.4), 0.05, 2.8, C["steel"], seg=8)
        b.lathe((lx, ly, TOWN_Z + 2.8), [(0.12, 0.0), (0.16, 0.25), (0.05, 0.4)], C["steel"], seg=8)
        b.sphere((lx, ly, TOWN_Z + 2.95), (0.12, 0.12, 0.14), C["lamp"], seg=8, rings=6)
    sx, sy = x - 3.0, y - 7.5
    b.box((sx, sy, TOWN_Z + 0.5), (1.0, 2.4, 1.0), C["oak"], tile=0.6)
    for s in (-1, 1):
        for t in (-1, 1):
            b.box((sx + s * 0.45, sy + t * 1.15, TOWN_Z + 1.2), (0.08, 0.08, 2.4), C["oak"])
    for k in range(8):
        m = C["awning_r"] if k % 2 == 0 else C["awning_w"]
        roof_plane(b, m, (sx + 0.9, sy - 1.3 + k * 0.325, TOWN_Z + 2.2), (sx + 0.9, sy - 1.3 + (k + 1) * 0.325, TOWN_Z + 2.2),
                   (sx - 0.6, sy - 1.3 + (k + 1) * 0.325, TOWN_Z + 2.6), (sx - 0.6, sy - 1.3 + k * 0.325, TOWN_Z + 2.6), 0.03)
    for k, (m, n) in enumerate(((C["pumpkin"], 5), (C["cabbage"], 6), (C["apple"] if "apple" in C else C["awning_r"], 9))):
        cy = sy - 0.8 + k * 0.8
        b.box((sx + 0.1, cy, TOWN_Z + 1.08), (0.6, 0.6, 0.16), C["oak"])
        for j in range(n):
            b.sphere((sx + 0.1 + 0.18 * ((j % 3) - 1), cy + 0.18 * ((j // 3) - 1), TOWN_Z + 1.22), (0.1, 0.1, 0.09), m, seg=8, rings=6)
    b.cyl((x + 6.5, y + 2.5, TOWN_Z + 1.2), 0.06, 2.4, C["oak"], seg=8)
    for k, (a, txt) in enumerate(((0.3, 0), (2.4, 1), (-1.4, 2))):
        b.box((x + 6.5 + 0.35 * math.cos(a), y + 2.5 + 0.35 * math.sin(a), TOWN_Z + 2.1 - k * 0.3), (0.7, 0.05, 0.22), C["sign"],
              rot=(0, 0, a + math.pi / 2))
    b.finish()


def barn(C, x, y):
    b = Builder("ISL_barn")
    w, d, h = 9.0, 7.0, 3.6
    b.box((x, y, TOWN_Z + h / 2), (d, w, h), C["board_red"], tile=1.2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((x + sx * d / 2, y + sy * w / 2, TOWN_Z + h / 2), (0.18, 0.18, h), C["white"])
    # gambrel roof: four slabs on each side
    z0 = TOWN_Z + h
    for s in (-1, 1):
        roof_plane(b, C["shingle_brown"], (x + s * (d / 2 + 0.3), y - w / 2 - 0.3, z0 - 0.2), (x + s * (d / 2 + 0.3), y + w / 2 + 0.3, z0 - 0.2),
                   (x + s * 2.2, y + w / 2 + 0.3, z0 + 1.9), (x + s * 2.2, y - w / 2 - 0.3, z0 + 1.9), 0.1)
        roof_plane(b, C["shingle_brown"], (x + s * 2.2, y - w / 2 - 0.3, z0 + 1.9), (x + s * 2.2, y + w / 2 + 0.3, z0 + 1.9),
                   (x, y + w / 2 + 0.3, z0 + 2.9), (x, y - w / 2 - 0.3, z0 + 2.9), 0.1)
    for s in (-1, 1):
        prism(b, C["board_red"], [(x - d / 2, y + s * w / 2, z0), (x - 2.2, y + s * w / 2, z0 + 1.9), (x, y + s * w / 2, z0 + 2.9),
                                  (x + 2.2, y + s * w / 2, z0 + 1.9), (x + d / 2, y + s * w / 2, z0)],
              [(x - d / 2, y + s * (w / 2 - 0.02), z0), (x - 2.2, y + s * (w / 2 - 0.02), z0 + 1.9), (x, y + s * (w / 2 - 0.02), z0 + 2.9),
               (x + 2.2, y + s * (w / 2 - 0.02), z0 + 1.9), (x + d / 2, y + s * (w / 2 - 0.02), z0)])
    # big doors with white X braces at the end facing the road, and the hayloft door above
    for k in (-1, 1):
        cy = y - w / 2 - 0.04
        cx = x + k * 1.0
        b.box((cx, cy, TOWN_Z + 1.4), (1.9, 0.08, 2.8), C["board_red"])
        b.box((cx, cy - 0.05, TOWN_Z + 1.4), (1.9, 0.04, 0.14), C["white"])
        for s in (-1, 1):
            b.box((cx, cy - 0.06, TOWN_Z + 1.4), (2.3, 0.03, 0.12), C["white"], rot=(0, s * 0.95, 0))
        b.box((cx, cy - 0.05, TOWN_Z + 2.75), (1.9, 0.04, 0.12), C["white"])
    b.box((x, y - w / 2 - 0.04, z0 + 1.2), (1.2, 0.08, 1.2), C["white"])
    b.box((x, y - w / 2 - 0.06, z0 + 1.2), (1.0, 0.06, 1.0), C["board_red"])
    # hay bales and the silo
    for k in range(5):
        b.cyl((x - 3.0 + k * 1.3, y - w / 2 - 2.5, TOWN_Z + 0.55), 0.55, 1.1, C["hay"], seg=16, rot=(math.pi / 2, 0, 0.2 * k))
    b.cyl((x - 1.5, y - w / 2 - 2.2, TOWN_Z + 1.4), 0.5, 0.9, C["hay"], seg=14, rot=(math.pi / 2, 0, 1.2))
    sx, sy = x + 2.0, y + w / 2 + 2.4
    b.cyl((sx, sy, TOWN_Z + 4.0), 1.6, 8.0, C["metal"], seg=24)
    for k in range(8):
        b.tube([(sx + 1.62 * math.cos(2 * math.pi * j / 24), sy + 1.62 * math.sin(2 * math.pi * j / 24), TOWN_Z + 1 + k) for j in range(25)],
               0.04, C["steel"], seg=4)
    b.sphere((sx, sy, TOWN_Z + 8.0), (1.62, 1.62, 1.2), C["shingle_red"], seg=20, rings=10)
    b.finish()


def windmill(C, x, y):
    b = Builder("ISL_windmill")
    b.lathe((x, y, TOWN_Z), [(2.2, 0.0), (1.6, 6.5), (1.7, 6.6)], C["board_cream"], seg=8)
    for k in range(3):
        window(b, C, x + 1.95 - 0.18 * k * 1.9, y, TOWN_Z + 1.5 + k * 1.9, 0.5, 0.7, (1, 0), box=False)
    b.box((x + 2.25, y, TOWN_Z + 1.0), (0.1, 1.0, 2.0), C["door_red"])
    b.lathe((x, y, TOWN_Z + 6.6), [(1.9, 0.0), (1.4, 1.2), (0.0, 2.0)], C["shingle_brown"], seg=12)
    b.finish()
    s = Builder("ISL_windmill_sails")
    for k in range(4):
        a = math.pi / 2 * k
        dvec = Vector((0, math.cos(a), math.sin(a)))
        s.tube([Vector((0, 0, 0)), dvec * 5.5], 0.08, C["oak"], seg=6)
        for j in range(6):
            p = dvec * (1.2 + j * 0.75)
            side = Vector((0, -math.sin(a), math.cos(a)))
            s.tube([p, p + side * 1.0], 0.03, C["oak"], seg=4)
        c = dvec * 3.4 + Vector((0, -math.sin(a), math.cos(a))) * 0.55
        s.box(tuple(c), (0.02, 0.9 if k % 2 == 0 else 4.2, 4.2 if k % 2 == 0 else 0.9), C["sail"], rot=(0, 0, 0))
    s.sphere((0, 0, 0), (0.3, 0.3, 0.3), C["oak"], seg=10, rings=6)
    so = s.finish()
    place(so, x + 2.2, y, TOWN_Z + 6.4, 0.0)


def fields(C):
    rows = [("wheat", 46, 60, -32, -20), ("cabbage", 46, 60, 26, 32), ("pumpkin", 56, 64, -14, -4), ("corn", 56, 64, 12, 22)]
    for kind, x0, x1, y0, y1 in rows:
        b = Builder("ISL_field_" + kind)
        b.box(((x0 + x1) / 2, (y0 + y1) / 2, TOWN_Z + 0.02), (x1 - x0, y1 - y0, 0.04), C["tilled"], tile=4.0)
        y = y0 + 0.6
        while y < y1 - 0.4:
            if kind == "wheat":
                fs = b.box(((x0 + x1) / 2, y, TOWN_Z + 0.45), (x1 - x0 - 0.6, 0.55, 0.8), C["wheat"], bevel=0.1, tile=1.0)
                for k in range(int((x1 - x0) / 0.5)):
                    b.sphere((x0 + 0.4 + k * 0.5, y, TOWN_Z + 0.9), (0.18, 0.25, 0.08), C["wheat"], seg=6, rings=4)
            elif kind == "corn":
                for k in range(int((x1 - x0) / 0.7)):
                    px = x0 + 0.5 + k * 0.7
                    b.tube([(px, y, TOWN_Z), (px, y, TOWN_Z + 1.9)], 0.04, C["cornleaf"], seg=5)
                    for j in range(3):
                        a = j * 2.1 + k
                        b.tube([(px, y, TOWN_Z + 0.6 + j * 0.4), (px + 0.4 * math.cos(a), y + 0.4 * math.sin(a), TOWN_Z + 0.8 + j * 0.4)],
                               0.05, C["cornleaf"], seg=3, r_end=0.005, squash=(1.0, 0.25))
                    b.lathe((px + 0.05, y, TOWN_Z + 1.2), [(0.04, 0.0), (0.06, 0.12), (0.0, 0.28)], C["hay"], seg=6)
            else:
                for k in range(int((x1 - x0) / 0.8)):
                    px = x0 + 0.5 + k * 0.8 + RND.uniform(-0.1, 0.1)
                    if kind == "cabbage":
                        b.sphere((px, y, TOWN_Z + 0.2), (0.28, 0.28, 0.22), C["cabbage"], seg=10, rings=6)
                        for j in range(5):
                            a = 2 * math.pi * j / 5
                            b.sphere((px + 0.25 * math.cos(a), y + 0.25 * math.sin(a), TOWN_Z + 0.12), (0.2, 0.12, 0.05), C["greens"] if "greens" in C else C["cabbage"],
                                     seg=6, rings=4, rot=(0, 0.5, a))
                    else:
                        if RND.random() < 0.6:
                            b.lathe((px, y, TOWN_Z + 0.03), [(0.0, 0.0), (0.22, 0.04), (0.3, 0.16), (0.22, 0.3), (0.0, 0.32)], C["pumpkin"], seg=10)
                            b.tube([(px, y, TOWN_Z + 0.33), (px + 0.03, y, TOWN_Z + 0.42)], 0.03, C["stalk"] if "stalk" in C else C["oak"], seg=5)
                        b.tube([(px - 0.4, y, TOWN_Z + 0.05), (px, y + 0.15, TOWN_Z + 0.08), (px + 0.4, y, TOWN_Z + 0.05)], 0.02, C["grass_blade"], seg=4)
            y += 1.2 if kind != "corn" else 1.4
        # fence round the field
        for (p, q) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            n = int(L / 2.0)
            for k in range(n + 1):
                t = k / n
                b.box((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, TOWN_Z + 0.5), (0.12, 0.12, 1.0), C["oak"])
            for z in (0.45, 0.85):
                b.tube([(p[0], p[1], TOWN_Z + z), (q[0], q[1], TOWN_Z + z)], 0.04, C["oak"], seg=5)
        b.finish()


def pond(C, x, y):
    b = Builder("ISL_pond")
    fs = b.cyl((x, y, TOWN_Z + 0.01), 4.0, 0.02, C["water"], seg=28)
    for f in fs:
        for l in f.loops:
            l[b.uv].uv = (l.vert.co.x / 3.0, l.vert.co.y / 3.0)
    for k in range(24):
        a = 2 * math.pi * k / 24
        b.sphere((x + 4.1 * math.cos(a), y + 4.1 * math.sin(a), TOWN_Z + 0.05), (0.35, 0.3, 0.15), C["stone"], seg=8, rings=5, rot=(0, 0, a))
    for k in range(10):
        a = RND.uniform(0, 2 * math.pi)
        r = RND.uniform(0.5, 3.0)
        b.cyl((x + r * math.cos(a), y + r * math.sin(a), TOWN_Z + 0.03), 0.3, 0.01, C["grass_blade"], seg=10)
    for k in range(8):
        a = 0.8 + k * 0.12
        px, py = x + 4.3 * math.cos(a), y + 4.3 * math.sin(a)
        b.tube([(px, py, TOWN_Z), (px, py, TOWN_Z + 1.2 + 0.2 * math.sin(k))], 0.02, C["grass_blade"], seg=4)
        b.cyl((px, py, TOWN_Z + 1.2 + 0.2 * math.sin(k)), 0.04, 0.2, C["bark"], seg=6)
    b.finish()


def orchard(C, x, y):
    b = Builder("ISL_orchard")
    for i in range(3):
        for j in range(3):
            tx, ty = x + i * 3.2, y + j * 3.2 - 3.2
            tree_small(b, C, tx, ty, TOWN_Z, 0.7)
            for k in range(6):
                a = RND.uniform(0, 2 * math.pi)
                b.sphere((tx + 0.9 * math.cos(a), ty + 0.9 * math.sin(a), TOWN_Z + 1.9 + RND.uniform(0, 0.5)), (0.08, 0.08, 0.08),
                         C["awning_r"], seg=6, rings=4)
    b.finish()


# ------------------------------------------------------------------ a real little town: shops, hall, streets, animals
def _letters(b, C, c, along, width, height, n_rows=1, seed=0):
    """Hand-lettered words on a sign: short ink strokes of made-up writing, in rows, centred on c."""
    r = random.Random(seed)
    up = Vector((0, 0, 1))
    for row in range(n_rows):
        z = (row - (n_rows - 1) / 2) * height * 1.4
        x = -width / 2
        while x < width / 2 - 0.04:
            w = r.uniform(0.03, 0.09)
            if x + w > width / 2:
                break
            if r.random() < 0.14:
                x += 0.06  # a space between words
                continue
            p = c + along * (x + w / 2) + up * (z + r.uniform(-0.01, 0.01))
            b.box(tuple(p), (0.012, w, height * r.uniform(0.7, 1.0)), C["ink"], rot=(0, 0, math.atan2(along.y, along.x) - math.pi / 2))
            x += w + 0.025


def _shopfront(b, C, fx, w, h, wall, trim, awn_a, awn_b, sign_seed, door_mat):
    """Big display windows, a glass door, a sign board on a false front and a striped awning, on the +x face."""
    # false front rising above the roof line with a cornice
    b.box((fx + 0.08, 0, 0.4 + (h + 1.3) / 2), (0.16, w + 0.3, h + 1.3), C[wall], tile=1.2)
    b.box((fx + 0.2, 0, 0.4 + h + 1.32), (0.32, w + 0.5, 0.14), C[trim])
    b.box((fx + 0.14, 0, 0.4 + h + 1.18), (0.2, w + 0.4, 0.08), C[trim])
    for s in (-1, 1):
        b.box((fx + 0.18, s * (w / 2 + 0.1), 0.4 + (h + 1.3) / 2), (0.12, 0.18, h + 1.3), C[trim])
    # sign board with lettering
    b.box((fx + 0.2, 0, 0.4 + h + 0.55), (0.06, w * 0.8, 0.7), C["sign"], bevel=0.02)
    b.box((fx + 0.19, 0, 0.4 + h + 0.55), (0.05, w * 0.8 + 0.12, 0.82), C[trim])
    _letters(b, C, Vector((fx + 0.24, 0, 0.4 + h + 0.55)), Vector((0, 1, 0)), w * 0.62, 0.16, 2, sign_seed)
    # door in the middle: glass with a wooden frame, a kick plate and a little bell
    b.box((fx + 0.2, 0, 0.4 + 1.1), (0.08, 1.15, 2.25), C[trim])
    b.box((fx + 0.23, 0, 0.4 + 1.05), (0.06, 0.95, 2.1), C[door_mat], bevel=0.015)
    b.box((fx + 0.27, 0, 0.4 + 1.25), (0.02, 0.7, 1.3), C["glass"])
    b.box((fx + 0.27, 0, 0.4 + 0.3), (0.02, 0.75, 0.3), C["brass"])
    b.sphere((fx + 0.3, 0.36, 0.4 + 1.0), (0.04, 0.04, 0.04), C["brass"], seg=8, rings=6)
    b.box((fx + 0.5, 0, 0.3), (0.6, 1.5, 0.2), C["stone"], bevel=0.02)
    # two display windows with mullions and stall boards under them
    ww = (w - 1.6) / 2
    for s in (-1, 1):
        y = s * (0.6 + ww / 2 + 0.1)
        b.box((fx + 0.2, y, 0.4 + 1.45), (0.08, ww + 0.12, 1.9), C[trim])
        b.box((fx + 0.25, y, 0.4 + 1.5), (0.02, ww - 0.08, 1.6), C["glass"])
        for k in (-1, 1):
            b.box((fx + 0.27, y + k * ww / 6, 0.4 + 1.5), (0.03, 0.04, 1.6), C[trim])
        b.box((fx + 0.27, y, 0.4 + 2.05), (0.03, ww - 0.08, 0.04), C[trim])
        b.box((fx + 0.3, y, 0.4 + 0.42), (0.2, ww + 0.1, 0.08), C[trim])
        b.box((fx + 0.22, y, 0.4 + 0.2), (0.06, ww, 0.4), C[wall], tile=1.2)
    # striped awning on brackets
    n = 10
    for k in range(n):
        y0 = -w / 2 - 0.1 + (w + 0.2) * k / n
        y1 = -w / 2 - 0.1 + (w + 0.2) * (k + 1) / n
        roof_plane(b, C[awn_a] if k % 2 == 0 else C[awn_b], (fx + 1.45, y0, 0.4 + 2.45), (fx + 1.45, y1, 0.4 + 2.45),
                   (fx + 0.2, y1, 0.4 + 2.95), (fx + 0.2, y0, 0.4 + 2.95), 0.03)
        # scalloped edge
        b.sphere((fx + 1.47, (y0 + y1) / 2, 0.4 + 2.38), (0.03, (y1 - y0) * 0.5, 0.1), C[awn_a] if k % 2 == 0 else C[awn_b], seg=8, rings=4)
    for s in (-1, 1):
        b.tube([(fx + 0.2, s * (w / 2), 0.4 + 2.5), (fx + 1.4, s * (w / 2), 0.4 + 2.45)], 0.025, C["steel"], seg=6)
    # flower boxes on the stall boards
    for s in (-1, 1):
        y = s * (0.6 + ww / 2 + 0.1)
        bc = Vector((fx + 0.45, y, 0.4 + 0.58))
        b.box(tuple(bc), (0.22, ww, 0.18), C["oak"], bevel=0.02)
        for k in range(6):
            p = bc + Vector((0, (k - 2.5) / 2.5 * ww * 0.42, 0.14))
            b.sphere(tuple(p), (0.08, 0.08, 0.07), C["foliage"], seg=8, rings=5, uv="sphere")
            b.sphere(tuple(p + Vector((0, 0, 0.07))), (0.035, 0.035, 0.03), RND.choice([C["petal_p"], C["petal_w"], C["petal_y"]]), seg=6, rings=4)


def shop(name, C, kind, wall, trim, awn_a, awn_b, door, roofm, seed, w=4.6, d=5.4, h=3.0):
    """A shop on Main street, built at the origin facing +x."""
    b = Builder(name)
    b.box((0, 0, 0.2), (d + 0.12, w + 0.12, 0.4), C["stone"], bevel=0.03)
    b.box((0, 0, 0.4 + h / 2), (d, w, h), C[wall], tile=1.2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((sx * d / 2, sy * w / 2, 0.4 + h / 2), (0.14, 0.14, h), C[trim])
    # low roof behind the false front
    top = 0.4 + h
    for s in (-1, 1):
        roof_plane(b, C[roofm], (-d / 2 - 0.25, s * (w / 2 + 0.2), top), (d / 2, s * (w / 2 + 0.2), top),
                   (d / 2, 0, top + 0.9), (-d / 2 - 0.25, 0, top + 0.9), 0.06)
    for s in (-1, 1):
        prism(b, C[wall], [(-d / 2, -w / 2, top), (-d / 2, w / 2, top), (-d / 2, 0, top + 0.9)],
              [(-d / 2 + 0.02, -w / 2, top), (-d / 2 + 0.02, w / 2, top), (-d / 2 + 0.02, 0, top + 0.9)]) if s < 0 else None
    for s in (-1, 1):
        window(b, C, -0.6, s * (w / 2 + 0.02), 0.4 + 1.6, 0.9, 1.0, (0, s), shutter=None, box=False)
    _shopfront(b, C, d / 2, w, h, wall, trim, awn_a, awn_b, seed, door)
    fx = d / 2 + 0.3
    if kind == "cafe":
        # little round tables with chairs and umbrellas out front, a chalkboard
        for k, y in enumerate((-1.3, 1.3)):
            tx = fx + 2.2
            b.cyl((tx, y, 0.4), 0.05, 0.75, C["steel"], seg=8)
            b.cyl((tx, y, 0.78), 0.4, 0.04, C["white"], seg=16)
            b.cyl((tx, y, 0.02), 0.22, 0.03, C["steel"], seg=12)
            b.lathe((tx + 0.12, y, 0.82), [(0.05, 0.0), (0.045, 0.09)], C["white"], seg=10)
            for a in (0.4, 2.7):
                cx, cy = tx + 0.62 * math.cos(a), y + 0.62 * math.sin(a)
                b.cyl((cx, cy, 0.45), 0.2, 0.04, C["awning_r"], seg=12)
                for j in range(3):
                    aa = a + j * 2.1
                    b.tube([(cx + 0.15 * math.cos(aa), cy + 0.15 * math.sin(aa), 0.44), (cx + 0.18 * math.cos(aa), cy + 0.18 * math.sin(aa), 0.0)], 0.015, C["steel"], seg=4)
                bx, by = cx + 0.18 * math.cos(a), cy + 0.18 * math.sin(a)
                b.tube([(bx, by, 0.45), (bx + 0.02 * math.cos(a), by + 0.02 * math.sin(a), 0.85)], 0.015, C["steel"], seg=4)
            b.cyl((tx, y, 1.4), 0.025, 1.4, C["oak"], seg=6)
            b.lathe((tx, y, 1.85), [(1.0, 0.0), (0.0, 0.35)], C["awning_w"] if k else C["awning_g"], seg=12)
        b.box((fx + 0.6, -1.9, 0.45), (0.04, 0.55, 0.8), C["steel"], rot=(0, 0.15, 0))
        b.box((fx + 0.62, -1.9, 0.5), (0.02, 0.45, 0.6), C["chalk"], rot=(0, 0.15, 0))
        _letters(b, C, Vector((fx + 0.64, -1.9, 0.55)), Vector((0, 1, 0)), 0.35, 0.05, 3, seed + 5)
    elif kind == "store":
        # crates of produce and barrels on the porch
        for k, (m, y) in enumerate(((C["apple_red"], -1.5), (C["pumpkin"], -0.9), (C["cabbage"], 1.0), (C["lemon"], 1.6))):
            b.box((fx + 0.5, y, 0.35), (0.5, 0.5, 0.3), C["oak"], bevel=0.01)
            for j in range(6):
                b.sphere((fx + 0.4 + 0.18 * (j % 2), y - 0.15 + 0.15 * (j // 2), 0.55), (0.08, 0.08, 0.07), m, seg=8, rings=5)
        for y in (-2.6, 2.6):
            b.lathe((fx + 0.3, y, 0.0), [(0.25, 0.0), (0.3, 0.4), (0.25, 0.8)], C["oak"], seg=14)
            for z in (0.15, 0.65):
                b.cyl((fx + 0.3, y, z), 0.29, 0.04, C["steel"], seg=14)
    elif kind == "bakery":
        # loaves in the windows, a bench and a chalk sign
        for s in (-1, 1):
            for j in range(5):
                b.sphere((d / 2 + 0.05, s * 1.3 + (j - 2) * 0.22, 0.4 + 0.65), (0.08, 0.1, 0.06), C["bread"], seg=8, rings=5)
        b.box((fx + 0.6, 2.0, 0.45), (0.4, 1.2, 0.06), C["oak"])
        b.box((fx + 0.45, 2.0, 0.75), (0.06, 1.2, 0.5), C["oak"])
        b.box((fx + 0.6, -2.0, 0.45), (0.04, 0.55, 0.8), C["steel"], rot=(0, 0.15, 0))
        b.box((fx + 0.62, -2.0, 0.5), (0.02, 0.45, 0.6), C["chalk"], rot=(0, 0.15, 0))
        _letters(b, C, Vector((fx + 0.64, -2.0, 0.55)), Vector((0, 1, 0)), 0.35, 0.05, 3, seed + 9)
    elif kind == "post":
        # a blue post box and a flag pole
        b.cyl((fx + 0.6, 2.0, 0.55), 0.22, 1.1, C["post_blue"], seg=16)
        b.sphere((fx + 0.6, 2.0, 1.1), (0.22, 0.22, 0.12), C["post_blue"], seg=16, rings=6)
        b.box((fx + 0.83, 2.0, 0.85), (0.02, 0.22, 0.04), C["steel"])
        b.cyl((fx + 0.8, -2.2, 2.5), 0.04, 5.0, C["white"], seg=8)
        b.box((fx + 0.8, -2.2 + 0.45, 4.6), (0.02, 0.9, 0.55), C["awning_r"])
    return b


def town_hall(name, C):
    """Brick town hall with a white portico, a pediment, a clock tower and a flag, facing +x."""
    b = Builder(name)
    w, d, h = 9.0, 7.0, 5.6
    b.box((0, 0, 0.25), (d + 0.3, w + 0.3, 0.5), C["stone"], bevel=0.03)
    b.box((0, 0, 0.5 + h / 2), (d, w, h), C["brick"], tile=0.8)
    b.box((0, 0, 0.5 + h), (d + 0.3, w + 0.3, 0.25), C["white"])
    b.box((0, 0, 0.5 + 2.9), (d + 0.12, w + 0.12, 0.12), C["white"])
    top = 0.5 + h + 0.12
    for s in (-1, 1):
        roof_plane(b, C["shingle_slate"], (-d / 2 - 0.3, s * (w / 2 + 0.3), top), (d / 2 + 0.3, s * (w / 2 + 0.3), top),
                   (d / 2 + 0.3, 0, top + 1.6), (-d / 2 - 0.3, 0, top + 1.6), 0.08)
    for x0 in (-d / 2, d / 2):
        prism(b, C["brick"], [(x0, -w / 2, top), (x0, w / 2, top), (x0, 0, top + 1.6)],
              [(x0 - 0.02 * (1 if x0 > 0 else -1), -w / 2, top), (x0 - 0.02 * (1 if x0 > 0 else -1), w / 2, top), (x0 - 0.02 * (1 if x0 > 0 else -1), 0, top + 1.6)])
    # windows on both floors, arched look with a white keystone
    fx = d / 2
    for z in (0.5 + 1.5, 0.5 + 4.2):
        for y in (-3.2, -1.6, 1.6, 3.2):
            window(b, C, fx + 0.02, y, z, 0.8, 1.3, (1, 0), shutter=None, box=z < 3)
            b.box((fx + 0.08, y, z + 0.78), (0.08, 0.2, 0.22), C["white"])
        for s in (-1, 1):
            for x in (-1.8, 0.0, 1.8):
                window(b, C, x, s * (w / 2 + 0.02), z, 0.8, 1.3, (0, s), box=False)
    # portico: steps, four columns, a pediment with a round window
    for k in range(3):
        b.box((fx + 0.6 + k * 0.3, 0, 0.42 - k * 0.15), (0.3 + 1.2 - k * 0.3, 4.2 + 0.3 * (2 - k), 0.15), C["stone"])
    b.box((fx + 1.3, 0, 0.45), (2.6, 4.4, 0.1), C["stone"])
    for y in (-1.8, -0.6, 0.6, 1.8):
        b.lathe((fx + 2.3, y, 0.5), [(0.2, 0.0), (0.2, 0.12), (0.15, 0.2), (0.14, 2.9), (0.2, 3.0), (0.2, 3.1)], C["white"], seg=14)
    b.box((fx + 1.35, 0, 0.5 + 3.2), (2.4, 4.6, 0.3), C["white"])
    prism(b, C["white"], [(fx + 2.5, -2.3, 0.5 + 3.35), (fx + 2.5, 2.3, 0.5 + 3.35), (fx + 2.5, 0, 0.5 + 4.3)],
          [(fx + 0.2, -2.3, 0.5 + 3.35), (fx + 0.2, 2.3, 0.5 + 3.35), (fx + 0.2, 0, 0.5 + 4.3)])
    roof_plane(b, C["shingle_slate"], (fx + 2.6, -2.45, 0.5 + 3.32), (fx + 0.1, -2.45, 0.5 + 3.32), (fx + 0.1, 0, 0.5 + 4.38), (fx + 2.6, 0, 0.5 + 4.38), 0.05)
    roof_plane(b, C["shingle_slate"], (fx + 0.1, 2.45, 0.5 + 3.32), (fx + 2.6, 2.45, 0.5 + 3.32), (fx + 2.6, 0, 0.5 + 4.38), (fx + 0.1, 0, 0.5 + 4.38), 0.05)
    b.cyl((fx + 2.52, 0, 0.5 + 3.75), 0.25, 0.04, C["glass"], seg=16, rot=(0, math.pi / 2, 0))
    # double doors
    for s in (-1, 1):
        b.box((fx + 0.04, s * 0.42, 0.5 + 1.2), (0.06, 0.8, 2.4), C["door_green"], bevel=0.02)
        b.sphere((fx + 0.1, s * 0.1, 0.5 + 1.15), (0.04, 0.04, 0.04), C["brass"], seg=8, rings=6)
    b.box((fx + 0.06, 0, 0.5 + 1.3), (0.06, 1.9, 2.7), C["white"])
    # name board over the doors
    b.box((fx + 0.12, 0, 0.5 + 2.75), (0.04, 2.6, 0.3), C["sign"])
    _letters(b, C, Vector((fx + 0.15, 0, 0.5 + 2.75)), Vector((0, 1, 0)), 2.2, 0.16, 1, 77)
    # clock tower on the ridge
    tz = top + 1.0
    b.box((0, 0, tz + 1.3), (1.9, 1.9, 2.6), C["white"])
    for s in (-1, 1):
        b.box((0, 0, tz + 2.65), (2.1, 2.1, 0.12), C["white"])
    for (fx2, fy, rot) in ((0.96, 0, (0, math.pi / 2, 0)), (-0.96, 0, (0, math.pi / 2, 0)), (0, 0.96, (math.pi / 2, 0, 0)), (0, -0.96, (math.pi / 2, 0, 0))):
        b.cyl((fx2, fy, tz + 1.6), 0.62, 0.04, C["clock"], seg=24, rot=rot)
        b.cyl((fx2 * 0.985, fy * 0.985, tz + 1.6), 0.67, 0.03, C["ink"], seg=24, rot=rot)
        nrm = Vector((fx2, fy, 0)).normalized() * 0.04
        c0 = Vector((fx2, fy, tz + 1.6)) + nrm
        side = Vector((-fy, fx2, 0)).normalized()
        b.tube([tuple(c0), tuple(c0 + Vector((0, 0, 0.42)))], 0.025, C["ink"], seg=4)
        b.tube([tuple(c0), tuple(c0 + side * 0.3)], 0.03, C["ink"], seg=4)
        for k in range(12):
            a = 2 * math.pi * k / 12
            p = c0 + side * 0.5 * math.cos(a) + Vector((0, 0, 0.5 * math.sin(a)))
            b.sphere(tuple(p), (0.03, 0.03, 0.03), C["ink"], seg=6, rings=4)
    # open belfry with a bell, then a little spire with a weathervane
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((sx * 0.75, sy * 0.75, tz + 3.4), (0.22, 0.22, 1.4), C["white"])
    b.lathe((0, 0, tz + 3.0), [(0.0, 0.7), (0.15, 0.68), (0.3, 0.3), (0.42, 0.0)], C["brass"], seg=16)
    b.box((0, 0, tz + 4.15), (2.0, 2.0, 0.12), C["white"])
    b.lathe((0, 0, tz + 4.2), [(1.1, 0.0), (0.0, 2.0)], C["shingle_slate"], seg=4, rot=(0, 0, math.pi / 4))
    b.cyl((0, 0, tz + 6.6), 0.02, 0.9, C["steel"], seg=6)
    b.box((0.2, 0, tz + 6.9), (0.5, 0.02, 0.12), C["steel"])
    # flag pole and flower beds
    b.cyl((fx + 3.2, 3.2, 3.5), 0.05, 7.0, C["white"], seg=8)
    b.box((fx + 3.2, 3.2 + 0.6, 6.6), (0.02, 1.2, 0.75), C["flag"])
    for s in (-1, 1):
        for k in range(5):
            b.sphere((fx + 0.4, s * (2.6 + k * 0.4), 0.7), (0.22, 0.22, 0.2), C["foliage"], seg=8, rings=5, uv="sphere")
            b.sphere((fx + 0.45, s * (2.6 + k * 0.4), 0.88), (0.06, 0.06, 0.05), RND.choice([C["petal_p"], C["petal_y"], C["petal_w"]]), seg=6, rings=4)
    return b


def street(C):
    """Sidewalks with curbs along the roads, lamp posts, and telephone poles with sagging wires."""
    b = Builder("ISL_street")
    sq = Vector((30.0, 0.0, 0))

    def walk(p, q, off):
        p, q = Vector((p[0], p[1], 0)), Vector((q[0], q[1], 0))
        d = q - p
        L = d.length
        dn = d.normalized()
        n = Vector((-dn.y, dn.x, 0))
        k = 0.0
        while k < L:
            c = p + dn * (k + 0.5) + n * off
            if (c - sq).length > 6.0:
                b.box((c.x, c.y, TOWN_Z + 0.05), (0.98, 1.1, 0.06), C["paver"], rot=(0, 0, math.atan2(dn.y, dn.x)), bevel=0.01)
                ce = c - n * (0.62 if off > 0 else -0.62)
                b.box((ce.x, ce.y, TOWN_Z + 0.06), (1.0, 0.14, 0.12), C["stone"], rot=(0, 0, math.atan2(dn.y, dn.x)))
            k += 1.0

    for s in (-1, 1):
        walk((30, -34), (30, 34), s * 2.15)
        walk((8, 0), (62, 0), s * 1.95)
    # lamp posts
    def lamp(x, y):
        b.cyl((x, y, TOWN_Z + 0.15), 0.12, 0.3, C["steel"], seg=10)
        b.cyl((x, y, TOWN_Z + 1.6), 0.045, 3.0, C["steel"], seg=8)
        b.tube([(x, y, TOWN_Z + 2.9), (x, y, TOWN_Z + 3.2), (x + 0.1, y, TOWN_Z + 3.35)], 0.03, C["steel"], seg=6)
        b.lathe((x, y, TOWN_Z + 3.1), [(0.1, 0.0), (0.16, 0.3), (0.12, 0.34)], C["glass"], seg=8)
        b.sphere((x, y, TOWN_Z + 3.25), (0.09, 0.09, 0.11), C["lamp"], seg=8, rings=6)
        b.lathe((x, y, TOWN_Z + 3.42), [(0.22, 0.0), (0.0, 0.18)], C["steel"], seg=8)
    for k in range(-30, 34, 9):
        if abs(k) > 7:
            lamp(28.0 if (k // 9) % 2 else 32.0, k)
    for k in range(10, 62, 9):
        if abs(k - 30) > 7:
            lamp(k, 2.2 if (k // 9) % 2 else -2.2)
    # telephone poles down the east side of the main road, wires sagging between them
    poles = [(33.4, y) for y in range(-32, 34, 11)]
    for (x, y) in poles:
        b.cyl((x, y, TOWN_Z + 3.0), 0.11, 6.0, C["bark"], seg=8)
        b.box((x, y, TOWN_Z + 5.6), (1.4, 0.1, 0.1), C["bark"])
        for s in (-0.55, 0.0, 0.55):
            b.cyl((x + s, y, TOWN_Z + 5.72), 0.035, 0.12, C["glass"], seg=6)
    b.finish()
    wb = Builder("ISL_wires")  # thin enough to go without an ink line
    for (p, q) in zip(poles, poles[1:]):
        for s in (-0.55, 0.0, 0.55):
            pa = (p[0] + s, p[1], TOWN_Z + 5.78)
            pb = (q[0] + s, q[1], TOWN_Z + 5.78)
            mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, TOWN_Z + 5.35)
            wb.tube(LV.bez([pa, mid, pb], 8), 0.015, C["ink"], seg=4)
    wb.finish()


def cow(b, C, x, y, a, s=1.0):
    f = Vector((math.cos(a), math.sin(a), 0))
    sd = Vector((-f.y, f.x, 0))
    z = TOWN_Z
    c = Vector((x, y, z + 0.95 * s))
    b.sphere(tuple(c), (0.85 * s, 0.42 * s, 0.42 * s), C["cow"], seg=14, rings=9, rot=(0, 0, a))
    r = random.Random(int(x * 31 + y * 17))
    for k in range(4):
        p = c + f * r.uniform(-0.5, 0.5) * s + sd * r.choice((-1, 1)) * 0.28 * s + Vector((0, 0, r.uniform(-0.05, 0.25) * s))
        b.sphere(tuple(p), (0.26 * s, 0.18 * s, 0.2 * s), C["cow_spot"], seg=10, rings=6, rot=(0, 0, a + r.uniform(-1, 1)))
    hc = c + f * 0.95 * s + Vector((0, 0, 0.15 * s))
    b.sphere(tuple(hc), (0.3 * s, 0.2 * s, 0.22 * s), C["cow"], seg=12, rings=8, rot=(0, 0.35, a))
    b.sphere(tuple(hc + f * 0.24 * s + Vector((0, 0, -0.08 * s))), (0.13 * s, 0.16 * s, 0.11 * s), C["pink"], seg=10, rings=6, rot=(0, 0, a))
    for sgn in (-1, 1):
        b.sphere(tuple(hc + sd * sgn * 0.24 * s + Vector((0, 0, 0.08 * s))), (0.05 * s, 0.13 * s, 0.04 * s), C["cow"], seg=8, rings=5, rot=(0, 0, a))
        b.tube([tuple(hc + sd * sgn * 0.12 * s + Vector((0, 0, 0.18 * s))), tuple(hc + sd * sgn * 0.2 * s + Vector((0, 0, 0.3 * s)))], 0.025 * s, C["horn"], seg=5, r_end=0.008 * s)
        b.sphere(tuple(hc + f * 0.1 * s + sd * sgn * 0.13 * s + Vector((0, 0, 0.06 * s))), (0.03 * s, 0.03 * s, 0.03 * s), C["ink"], seg=6, rings=4)
    for fx in (-0.55, 0.55):
        for sgn in (-1, 1):
            p = c + f * fx * s + sd * sgn * 0.22 * s
            b.tube([(p.x, p.y, z + 0.75 * s), (p.x, p.y, z + 0.08 * s)], 0.08 * s, C["cow"], seg=6, r_end=0.07 * s)
            b.cyl((p.x, p.y, z + 0.05 * s), 0.075 * s, 0.1 * s, C["ink"], seg=8)
    b.sphere(tuple(c - f * 0.25 * s + Vector((0, 0, -0.42 * s))), (0.14 * s, 0.12 * s, 0.08 * s), C["pink"], seg=8, rings=5)
    tb = c - f * 0.85 * s + Vector((0, 0, 0.25 * s))
    b.tube([tuple(tb), tuple(tb - f * 0.1 * s - Vector((0, 0, 0.6 * s)))], 0.025 * s, C["cow"], seg=5)
    b.sphere(tuple(tb - f * 0.1 * s - Vector((0, 0, 0.66 * s))), (0.05 * s, 0.05 * s, 0.09 * s), C["ink"], seg=6, rings=4)


def sheep(b, C, x, y, a):
    f = Vector((math.cos(a), math.sin(a), 0))
    sd = Vector((-f.y, f.x, 0))
    z = TOWN_Z
    r = random.Random(int(x * 13 + y * 29))
    c = Vector((x, y, z + 0.62))
    for k in range(11):
        p = c + f * r.uniform(-0.38, 0.38) + sd * r.uniform(-0.22, 0.22) + Vector((0, 0, r.uniform(-0.08, 0.18)))
        b.sphere(tuple(p), (0.22, 0.22, 0.2), C["wool"], seg=10, rings=7)
    hc = c + f * 0.52 + Vector((0, 0, 0.08))
    b.sphere(tuple(hc), (0.17, 0.11, 0.13), C["sheep_face"], seg=10, rings=7, rot=(0, 0.3, a))
    b.sphere(tuple(hc - f * 0.06 + Vector((0, 0, 0.1))), (0.1, 0.1, 0.07), C["wool"], seg=8, rings=5)
    for sgn in (-1, 1):
        b.sphere(tuple(hc - f * 0.05 + sd * sgn * 0.13), (0.03, 0.09, 0.025), C["sheep_face"], seg=6, rings=4, rot=(0, 0, a))
        b.sphere(tuple(hc + f * 0.06 + sd * sgn * 0.065 + Vector((0, 0, 0.03))), (0.018, 0.018, 0.018), C["white"], seg=6, rings=4)
    for fx in (-0.28, 0.28):
        for sgn in (-1, 1):
            p = c + f * fx + sd * sgn * 0.13
            b.tube([(p.x, p.y, z + 0.45), (p.x, p.y, z)], 0.035, C["sheep_face"], seg=5)


def chicken(b, C, x, y, a, brown=False):
    f = Vector((math.cos(a), math.sin(a), 0))
    z = TOWN_Z
    m = C["hen_brown"] if brown else C["white"]
    c = Vector((x, y, z + 0.22))
    b.sphere(tuple(c), (0.15, 0.1, 0.11), m, seg=10, rings=7, rot=(0, -0.2, a))
    b.sphere(tuple(c - f * 0.14 + Vector((0, 0, 0.08))), (0.06, 0.07, 0.1), m, seg=8, rings=5, rot=(0, 0.5, a))
    hc = c + f * 0.12 + Vector((0, 0, 0.13))
    b.sphere(tuple(hc), (0.06, 0.055, 0.065), m, seg=8, rings=6)
    b.sphere(tuple(hc + Vector((0, 0, 0.065))), (0.04, 0.012, 0.03), C["comb"], seg=6, rings=4, rot=(0, 0, a))
    b.lathe(tuple(hc + f * 0.05), [(0.018, 0.0), (0.0, 0.05)], C["beak"], seg=6, rot=(0, math.pi / 2, a))
    for sgn in (-1, 1):
        p = c + Vector((-f.y, f.x, 0)) * sgn * 0.04
        b.tube([(p.x, p.y, z + 0.12), (p.x, p.y, z)], 0.01, C["beak"], seg=4)


def barnyard(C):
    """Paddock by the barn: cows, sheep and hens, a water trough, hay bales, a coop, the tractor."""
    b = Builder("ISL_barnyard")
    x0, x1, y0, y1 = 45.0, 57.0, -8.6, -3.0
    for (p, q) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        n = max(1, int(L / 2.0))
        for k in range(n + 1):
            t = k / n
            b.box((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, TOWN_Z + 0.55), (0.12, 0.12, 1.1), C["oak"])
        for z in (0.4, 0.8):
            b.box(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, TOWN_Z + z), (L if p[1] == q[1] else 0.06, L if p[0] == q[0] else 0.06, 0.1), C["white"])
    # muddy ground patch and trodden grass
    b.cyl((50.5, -5.6, TOWN_Z + 0.012), 2.2, 0.01, C["dirt"], seg=20)
    cow(b, C, 47.5, -5.0, 0.3)
    cow(b, C, 51.5, -6.8, 2.6, 0.95)
    cow(b, C, 54.8, -4.4, -0.4, 1.05)
    for (sx, sy, a) in ((49.0, -7.6, 1.2), (53.0, -4.0, -2.2), (55.8, -7.4, 2.9), (50.2, -3.8, 0.1)):
        sheep(b, C, sx, sy, a)
    for k in range(7):
        chicken(b, C, 46.2 + RND.uniform(0, 3.0), -7.8 + RND.uniform(0, 1.4), RND.uniform(0, 6.28), brown=k % 2 == 0)
    # trough
    b.box((52.8, -8.0, TOWN_Z + 0.3), (1.6, 0.5, 0.5), C["metal"], bevel=0.04)
    b.box((52.8, -8.0, TOWN_Z + 0.5), (1.5, 0.4, 0.04), C["water"])
    # chicken coop on legs with a ramp
    cx, cy = 45.9, -3.9
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((cx + sx * 0.4, cy + sy * 0.3, TOWN_Z + 0.3), (0.06, 0.06, 0.6), C["oak"])
    b.box((cx, cy, TOWN_Z + 0.95), (0.9, 0.7, 0.7), C["board_red"], tile=1.2)
    roof_plane(b, C["shingle_brown"], (cx - 0.55, cy - 0.45, TOWN_Z + 1.3), (cx + 0.55, cy - 0.45, TOWN_Z + 1.3), (cx + 0.55, cy, TOWN_Z + 1.6), (cx - 0.55, cy, TOWN_Z + 1.6), 0.04)
    roof_plane(b, C["shingle_brown"], (cx + 0.55, cy + 0.45, TOWN_Z + 1.3), (cx - 0.55, cy + 0.45, TOWN_Z + 1.3), (cx - 0.55, cy, TOWN_Z + 1.6), (cx + 0.55, cy, TOWN_Z + 1.6), 0.04)
    b.box((cx + 0.7, cy - 0.1, TOWN_Z + 0.35), (0.7, 0.25, 0.03), C["oak"], rot=(0, 0.75, 0))
    # round hay bales and a stack of square ones beside the barn
    for (hx, hy) in ((44.2, -12.0), (44.2, -13.6), (44.2, -15.2)):
        b.cyl((hx, hy, TOWN_Z + 0.6), 0.6, 1.1, C["hay"], seg=18, rot=(math.pi / 2, 0, 0))
        b.cyl((hx, hy + 0.56, TOWN_Z + 0.6), 0.45, 0.01, C["hay_end"], seg=18, rot=(math.pi / 2, 0, 0))
    for k in range(3):
        for j in range(3 - k):
            b.box((54.9, -17.6 + j * 0.95 + k * 0.47, TOWN_Z + 0.25 + k * 0.5), (0.5, 0.9, 0.48), C["hay"], bevel=0.04)
    b.finish()


def tractor(C, x, y, a):
    b = Builder("ISL_tractor")
    b.box((0.4, 0, 0.95), (1.4, 0.7, 0.6), C["tractor"], bevel=0.06)
    b.box((0.4, 0, 1.28), (1.3, 0.6, 0.08), C["tractor"], bevel=0.02)
    b.box((1.12, 0, 0.95), (0.06, 0.62, 0.5), C["steel"])
    for k in range(5):
        b.box((1.15, 0, 0.75 + k * 0.1), (0.02, 0.56, 0.03), C["metal"])
    b.tube([(0.7, 0.18, 1.3), (0.7, 0.18, 2.0)], 0.04, C["steel"], seg=6)
    b.box((-0.45, 0, 0.95), (0.6, 0.9, 0.4), C["tractor"], bevel=0.04)
    b.box((-0.5, 0, 1.35), (0.35, 0.4, 0.08), C["steel"], bevel=0.02)
    b.box((-0.68, 0, 1.6), (0.06, 0.4, 0.5), C["steel"], bevel=0.02)
    b.tube([(-0.2, 0, 1.2), (-0.05, 0, 1.55)], 0.02, C["steel"], seg=6)
    b.cyl((-0.02, 0, 1.58), 0.16, 0.03, C["steel"], seg=12, rot=(0, -0.9, 0))
    for sgn in (-1, 1):
        b.cyl((-0.5, sgn * 0.72, 0.65), 0.65, 0.34, C["tire"], seg=24, rot=(math.pi / 2, 0, 0))
        b.cyl((-0.5, sgn * 0.9, 0.65), 0.36, 0.02, C["hub"], seg=18, rot=(math.pi / 2, 0, 0))
        b.cyl((0.9, sgn * 0.5, 0.38), 0.38, 0.22, C["tire"], seg=20, rot=(math.pi / 2, 0, 0))
        b.cyl((0.9, sgn * 0.62, 0.38), 0.2, 0.02, C["hub"], seg=14, rot=(math.pi / 2, 0, 0))
        b.sphere((1.15, sgn * 0.25, 1.1), (0.04, 0.07, 0.07), C["lamp"], seg=8, rings=5)
    ob = b.finish()
    place(ob, x, y, TOWN_Z, a)


def truck(C, x, y, a, paint="truck"):
    b = Builder("ISL_truck")
    b.box((0, 0, 0.55), (4.4, 1.7, 0.35), C[paint], bevel=0.08)
    b.box((1.05, 0, 1.05), (1.4, 1.62, 0.7), C[paint], bevel=0.1)
    b.box((1.5, 0, 1.05), (0.06, 1.4, 0.5), C["glass"], rot=(0, -0.35, 0))
    for sgn in (-1, 1):
        b.box((1.0, sgn * 0.82, 1.1), (0.9, 0.02, 0.45), C["glass"])
    b.box((1.85, 0, 0.62), (0.75, 1.68, 0.4), C[paint], bevel=0.08)
    b.box((2.25, 0, 0.5), (0.06, 1.75, 0.2), C["metal"], bevel=0.02)
    for k in range(4):
        b.box((2.24, 0, 0.65 + k * 0.06), (0.03, 0.8, 0.025), C["metal"])
    for sgn in (-1, 1):
        b.sphere((2.22, sgn * 0.62, 0.72), (0.04, 0.1, 0.1), C["lamp"], seg=8, rings=5)
        b.box((-2.2, sgn * 0.65, 0.65), (0.04, 0.12, 0.1), C["awning_r"])
    # the bed with a few hay bales and a crate
    for sgn in (-1, 1):
        b.box((-0.95, sgn * 0.82, 0.9), (2.4, 0.06, 0.4), C[paint])
    b.box((-2.15, 0, 0.9), (0.06, 1.7, 0.4), C[paint])
    b.box((-1.0, 0.3, 0.95), (0.8, 0.5, 0.4), C["hay"], bevel=0.04)
    b.box((-1.6, -0.35, 0.95), (0.5, 0.5, 0.4), C["oak"], bevel=0.01)
    for (wx, sgn) in ((1.45, -1), (1.45, 1), (-1.3, -1), (-1.3, 1)):
        b.cyl((wx, sgn * 0.8, 0.38), 0.38, 0.26, C["tire"], seg=20, rot=(math.pi / 2, 0, 0))
        b.cyl((wx, sgn * 0.93, 0.38), 0.2, 0.02, C["white"], seg=14, rot=(math.pi / 2, 0, 0))
    ob = b.finish()
    place(ob, x, y, TOWN_Z, a)


def main_street(C):
    """Shops on the east side of the main road, south of the crossroads; the town hall and two shops
    at the west end of the cross road."""
    specs = [
        ("SHOP_cafe", "cafe", "board_cream", "white", "awning_g", "awning_w", "door_teal", "shingle_green", 11, (37.6, -20.4)),
        ("SHOP_store", "store", "board_red", "white", "awning_r", "awning_w", "door_green", "shingle_brown", 23, (37.6, -25.4)),
        ("SHOP_bakery", "bakery", "board_yellow", "white", "awning_b", "awning_w", "door_blue", "shingle_red", 37, (11.0, 7.6)),
        ("SHOP_post", "post", "board_blue", "white", "awning_r", "awning_w", "door_red", "shingle_blue", 53, (11.0, -7.6)),
    ]
    for (nm, kind, wall, trim, aa, ab, door, roofm, seed, (x, y)) in specs:
        ob = shop(nm, C, kind, wall, trim, aa, ab, door, roofm, seed).finish()
        face = math.pi if x > 30 else (-math.pi / 2 if y > 0 else math.pi / 2)
        place(ob, x, y, TOWN_Z, face)
    ob = town_hall("SHOP_townhall", C).finish()
    place(ob, 5.0, 0.0, TOWN_Z, 0.0)
    # a little cobbled plaza in front of the hall
    b = Builder("ISL_plaza")
    for i in range(10):
        for j in range(14):
            b.box((8.4 + i * 0.5, -3.25 + j * 0.5, TOWN_Z + 0.04), (0.46, 0.46, 0.05), RND.choice([C["paver"], C["stone"]]), bevel=0.02)
    b.finish()


# ------------------------------------------------------------------ the rest of the island (later areas)
def forest(C):
    b = Builder("ISL_forest")
    k = 0
    while k < 70:
        a = RND.uniform(math.pi * 0.55, math.pi * 1.45)
        r = RND.uniform(12, shore(a) * 0.8)
        x, y = r * math.cos(a), r * math.sin(a)
        if x > 4:
            continue
        k += 1
        z = ground_h(x, y)
        if RND.random() < 0.45:
            # pine: stacked cones
            b.cyl((x, y, z + 0.8), 0.18, 1.6, C["bark"], seg=8)
            for j in range(4):
                b.lathe((x, y, z + 1.2 + j * 1.0), [(1.9 - j * 0.4, 0.0), (0.0, 1.8)], C["foliage"], seg=10)
        else:
            tree_small(b, C, x, y, z, RND.uniform(0.9, 1.4))
    b.finish()


def hills_and_beach(C):
    b = Builder("ISL_beach")
    # dock out into the water in the south, a rowboat, and a lighthouse on the north-west point
    dx, dy = 6.0, -shore(-math.pi / 2) * 0.93
    for k in range(14):
        b.box((dx, dy - k * 0.9, 0.35), (1.8, 0.8, 0.08), C["oak"], tile=0.6)
        if k % 2 == 0:
            for s in (-1, 1):
                b.cyl((dx + s * 0.9, dy - k * 0.9, -0.1), 0.1, 1.2, C["bark"], seg=8)
    b.lathe((dx + 2.0, dy - 9.0, 0.0), [(0.0, -0.1), (0.5, 0.0), (0.65, 0.35), (0.6, 0.4)], C["board_blue"], seg=12,
            rot=(0, 0, 0), close_top=False)
    lx, ly = -shore(2.4) * 0.8 * math.cos(-2.4) * -1, shore(2.4) * 0.8 * math.sin(2.4)
    lx, ly = shore(2.4) * 0.84 * math.cos(2.4), shore(2.4) * 0.84 * math.sin(2.4)
    z = ground_h(lx, ly)
    for k in range(6):
        b.lathe((lx, ly, z + k * 1.6), [(1.2 - k * 0.1, 0.0), (1.1 - k * 0.1, 1.6)], C["white"] if k % 2 == 0 else C["awning_r"], seg=16,
                close_bottom=False)
    b.lathe((lx, ly, z + 9.6), [(0.8, 0.0), (0.8, 1.0)], C["glass"], seg=12)
    b.sphere((lx, ly, z + 10.1), (0.4, 0.4, 0.4), C["lamp"], seg=10, rings=6)
    b.lathe((lx, ly, z + 10.6), [(1.0, 0.0), (0.0, 1.0)], C["awning_r"], seg=12)
    # driftwood, shells and beach grass along the south shore
    for k in range(40):
        a = RND.uniform(-math.pi * 0.95, -math.pi * 0.05)
        r = shore(a) * RND.uniform(0.88, 0.96)
        x, y = r * math.cos(a), r * math.sin(a)
        z = ground_h(x, y)
        if k % 3 == 0:
            b.tube([(x, y, z + 0.05), (x + 1.0, y + 0.3, z + 0.08)], 0.08, C["bark"], seg=6, r_end=0.04)
        else:
            for j in range(5):
                b.tube([(x, y, z), (x + 0.1 * math.cos(j), y + 0.1 * math.sin(j), z + 0.6)], 0.02, C["grass_light"], seg=3, r_end=0.002)
    b.finish()


# ------------------------------------------------------------------ main
def main():
    clear_scene()
    make_textures()
    LV.make_textures(TEX)
    SM.make_textures(TEX)
    C = M_()
    terrain(C)
    lots = town(C)
    forest(C)
    hills_and_beach(C)
    out = os.path.join(ROOT, "godot/assets/island.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_lights=False,
                              export_cameras=False, export_yup=True)
    areas = [{"name": "Farm town", "center": [32, 0, 0], "open": True},
             {"name": "Whisper forest", "center": [-35, 0, -5], "open": False},
             {"name": "North hills", "center": [5, 0, -45], "open": False},
             {"name": "South beach", "center": [6, 0, 60], "open": False}]
    with open(os.path.join(ROOT, "godot/assets/island.json"), "w") as f:
        json.dump({"lots": lots, "areas": areas, "radius": R_ISLAND}, f, indent=1)
    print("island", os.path.getsize(out) // 1024, "KB", len(lots), "lots")


main()
