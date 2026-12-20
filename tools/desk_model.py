"""Desk corner, remade with detail in the hand-drawn look: an oak writing desk with a shallow drawer, trestle legs and
a stretcher; a laptop with real keys, trackpad and a drawing app on the screen; an articulated lamp with springs;
a pencil cup, sketchbook, sticky notes and a phone; the chair with a buttoned leather seat and spindle back; and
the bookshelf frame in oak with a beadboard back, crown and shelf lips.
Heights she is fitted to stay: desk top surface 0.76 m, laptop where it was, chair seat and back where they were,
bookshelf shelves at the same heights.
"""
import math
import os
import random

import living_model as LV

INK = (40, 36, 34)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw
    marker = os.path.join(tex_dir, "desk_keys.png")
    if os.path.exists(marker) and not force:
        return
    rnd = random.Random(5)
    P = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    # keyboard deck: grey aluminium, rows of keys with letters scribbled on, a trackpad outline
    W, H = 512, 384
    im = Image.new("RGB", (W, H), (150, 156, 162))
    d = ImageDraw.Draw(im)
    rows = [14, 14, 13, 12, 11]
    kw = 30
    for r, n in enumerate(rows):
        y = 20 + r * 34
        x = 20 + r * 6
        for k in range(n):
            w = kw if not (r == 4 and k == 5) else kw * 5
            d.rounded_rectangle((x, y, x + w, y + 28), 5, fill=(52, 54, 60), outline=INK, width=2)
            d.line((x + 9, y + 9, x + 15 + (k % 3) * 2, y + 17), fill=(190, 196, 204), width=2)
            x += w + 4
    d.rounded_rectangle((180, 210, 332, 340), 10, fill=(160, 166, 172), outline=(110, 116, 124), width=3)
    d.rectangle((0, 0, W - 1, H - 1), outline=INK, width=4)
    im.save(P("desk_keys.png"))
    # screen: a drawing app with a sketch of a fox, colour swatches and tool icons
    W, H = 512, 320
    im = Image.new("RGB", (W, H), (236, 232, 224))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 26), fill=(60, 70, 88))
    for k in range(4):
        d.ellipse((10 + k * 18, 8, 20 + k * 18, 18), fill=[(220, 90, 70), (230, 190, 80), (110, 180, 110), (200, 200, 210)][k])
    d.rectangle((0, 26, 50, H), fill=(214, 210, 200))
    for k in range(7):
        d.rounded_rectangle((10, 38 + k * 36, 40, 66 + k * 36), 5, fill=(236, 232, 224), outline=INK, width=2)
        d.line((18, 46 + k * 36, 32, 58 + k * 36), fill=INK, width=2)
    d.rectangle((W - 60, 26, W, H), fill=(214, 210, 200))
    for k, c in enumerate([(206, 92, 58), (222, 168, 62), (122, 152, 100), (70, 96, 140), (142, 47, 60), (52, 40, 34)]):
        d.ellipse((W - 46, 40 + k * 38, W - 16, 70 + k * 38), fill=c, outline=INK, width=2)
    # the fox drawing in progress
    d.polygon([(200, 230), (240, 150), (260, 175), (300, 175), (320, 150), (350, 230), (275, 270)], fill=(214, 120, 64),
              outline=INK)
    d.polygon([(240, 230), (275, 268), (310, 230), (275, 245)], fill=(246, 238, 226), outline=INK)
    d.ellipse((252, 198, 264, 210), fill=INK)
    d.ellipse((288, 198, 300, 210), fill=INK)
    d.line((360, 250, 440, 200, 430, 270, 360, 250), fill=(214, 120, 64), width=10, joint="curve")
    d.line((120, 80, 200, 110), fill=(160, 160, 170), width=2)
    im.save(P("desk_screen.png"))
    # sketchbook page: pencil sketches of a teapot and a plant
    W, H = 256, 192
    im = Image.new("RGB", (W, H), (246, 242, 232))
    d = ImageDraw.Draw(im)
    d.ellipse((30, 60, 110, 130), outline=(90, 90, 96), width=2)
    d.arc((90, 70, 130, 110), 270, 90, fill=(90, 90, 96), width=2)
    d.line((30, 80, 10, 60), fill=(90, 90, 96), width=2)
    for k in range(6):
        a = -0.6 + k * 0.3
        d.line((180, 160, 180 + 50 * math.sin(a), 160 - 70 * math.cos(a)), fill=(90, 110, 90), width=2)
        d.ellipse((172 + 50 * math.sin(a), 80 - 70 * math.cos(a) + 70, 190 + 50 * math.sin(a), 94 - 70 * math.cos(a) + 70),
                  outline=(90, 110, 90), width=2)
    for _ in range(80):
        x, y = rnd.randrange(W), rnd.randrange(H)
        d.line((x, y, x + 3, y + 6), fill=(210, 206, 196), width=1)
    d.line((W // 2, 0, W // 2, H), fill=(200, 194, 182), width=3)
    im.save(P("desk_sketch.png"))
    # beadboard for the back of the bookshelf
    W = 256
    im = Image.new("RGB", (W, W), (226, 214, 188))
    LV._mottle(im, rnd, [(232, 220, 196), (218, 206, 180)], 30, 20, 50, 90, 10)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 32):
        d.line((x, 0, x, W), fill=(176, 160, 130), width=3)
        d.line((x + 3, 0, x + 3, W), fill=(244, 236, 216), width=1)
    im.save(P("desk_beadboard.png"))


def materials(mat, tex_dir):
    T = lambda n: os.path.join(tex_dir, n)  # noqa: E731
    C = dict(LV.materials(mat, tex_dir))
    C.update({"keys": mat("DeskKeys", "#ffffff", 0.45, tex=T("desk_keys.png")),
              "alu": mat("DeskAlu", "#9aa0a6", 0.35, metal=0.5),
              "bezel": mat("DeskBezel", "#2a2c31", 0.4),
              "screen": mat("DeskScreen", "#ffffff", 0.3, tex=T("desk_screen.png"), emit="#ffffff", emit_strength=0.6),
              "sketch": mat("DeskSketch", "#ffffff", 0.9, tex=T("desk_sketch.png")),
              "lamp": mat("DeskLampEnamel", "#ddb048", 0.4),
              "steel": mat("DeskSteel", "#2b2c30", 0.45, metal=0.6),
              "bulb": mat("DeskBulb", "#fff1d0", 0.4, emit="#ffd9a0", emit_strength=4.0),
              "leather": mat("DeskLeather", "#a86a3c", 0.55),
              "leather_dk": mat("DeskLeatherSeam", "#7a4a2a", 0.6),
              "note_y": mat("DeskNoteYellow", "#f2d86a", 0.9), "note_p": mat("DeskNotePink", "#f2a6b4", 0.9),
              "note_b": mat("DeskNoteBlue", "#9cc8e6", 0.9),
              "pencil": mat("DeskPencil", "#e8b040", 0.6), "lead": mat("DeskLead", "#3a3a3a", 0.6),
              "eraser": mat("DeskEraser", "#e99aa0", 0.8),
              "phone": mat("DeskPhone", "#30343a", 0.3), "phone_s": mat("DeskPhoneScreen", "#5a7aa0", 0.2),
              "bead": mat("DeskBeadboard", "#ffffff", 0.8, tex=T("desk_beadboard.png"))})
    return C


# ------------------------------------------------------------------ desk
def desk(b, C, x0, x1, y0, y1, plant):
    from mathutils import Vector, Matrix
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    O = C["oak"]
    b.rbox((cx, cy, 0.74), (x1 - x0, y1 - y0, 0.04), 0.01, O, cuts=2)
    # a shallow drawer hung under the top on the right, with a leather pull
    b.box((cx, cy + 0.32, 0.695), (x1 - x0 - 0.1, 0.4, 0.05), O, bevel=0.004, tile=0.6)
    b.box((x0 + 0.04, cy + 0.32, 0.695), (0.012, 0.36, 0.036), C["walnut"], bevel=0.003)
    b.tube(LV.bez([(x0 + 0.032, cy + 0.29, 0.695), (x0 + 0.015, cy + 0.32, 0.69), (x0 + 0.032, cy + 0.35, 0.695)], 6),
           0.004, C["leather"], seg=5)
    # trestle legs at each end: two posts, a foot and a top rail; a stretcher along the back
    for y in (y0 + 0.04, y1 - 0.04):
        for x in (x0 + 0.06, x1 - 0.06):
            b.lathe((x, y, 0.04), [(0.02, 0.0), (0.024, 0.3), (0.026, 0.62), (0.03, 0.68)], C["walnut"], seg=12,
                    close_top=True)
        b.rbox(((x0 + x1) / 2, y, 0.025), (x1 - x0 - 0.04, 0.06, 0.05), 0.015, C["walnut"], cuts=2)
        b.box(((x0 + x1) / 2, y, 0.66), (x1 - x0 - 0.12, 0.04, 0.06), C["walnut"], bevel=0.006)
    b.box((x1 - 0.06, cy, 0.25), (0.03, y1 - y0 - 0.1, 0.05), C["walnut"], bevel=0.006)
    top = 0.76
    # laptop facing -x: keyboard deck, hinge, lid with bezel and the drawing app on screen
    lx = cx - 0.05
    fs = b.box((lx, cy, 0.77), (0.26, 0.36, 0.015), C["alu"], bevel=0.004)
    kf = [f for f in fs if f.normal.z > 0.9]
    for f in kf:
        f.material_index = b._mi(C["keys"])
        for l in f.loops:
            p = l.vert.co
            l[b.uv].uv = ((p.y - (cy - 0.18)) / 0.36, 1 - (p.x - (lx - 0.13)) / 0.26)
    b.cyl((lx + 0.128, cy, 0.778), 0.007, 0.3, C["bezel"], seg=10, rot=(math.pi / 2, 0, 0))
    b.box((lx + 0.13, cy, 0.89), (0.012, 0.36, 0.24), C["alu"], bevel=0.004, rot=(0, -0.25, 0))
    R = Matrix.Rotation(-0.25, 3, "Y")
    sc = Vector((lx + 0.123, cy, 0.89))
    b.plane(tuple(sc), 0.345, 0.225, C["bezel"], normal="-x", rot=(0, -0.25, 0))
    fs = b.plane(tuple(sc + R @ Vector((-0.0008, 0, 0))), 0.32, 0.195, C["screen"], normal="-x", rot=(0, -0.25, 0))
    for f in (fs or []):
        for l in f.loops:
            p = R.transposed() @ (l.vert.co - sc)
            l[b.uv].uv = (0.5 - p.y / 0.32, p.z / 0.195 + 0.5)
    b.sphere(tuple(sc + R @ Vector((-0.001, 0, 0.105))), (0.001, 0.003, 0.003), C["lead"], seg=6, rings=4)
    plant(b, cx + 0.12, cy - 0.45, top, 0.8, "leafy")
    # articulated lamp: weighted foot, two arms with springs, a cone shade with a warm bulb
    bx, by = cx + 0.15, cy + 0.32
    b.lathe((bx, by, top), [(0.0, 0.0), (0.055, 0.0), (0.058, 0.01), (0.05, 0.022), (0.02, 0.028), (0.0, 0.028)],
            C["lamp"], seg=24)
    j0 = Vector((bx, by, top + 0.04))
    j1 = Vector((bx, by - 0.02, top + 0.27))
    j2 = Vector((cx + 0.0, cy + 0.2, 1.12))
    b.sphere(tuple(j0), (0.014, 0.014, 0.014), C["steel"], seg=10, rings=6)
    for a, c in ((j0, j1), (j1, j2)):
        for s in (-1, 1):
            off = Vector((0.008 * s, 0, 0))
            b.tube([a + off, c + off], 0.0045, C["lamp"], seg=6)
        d = (c - a)
        n = 14
        sp = [a.lerp(c, 0.25 + 0.4 * k / (n * 6)) + Vector((0, 0.012 * math.cos(k * 1.1), 0.012 * math.sin(k * 1.1)))
              for k in range(n * 6 + 1)]
        b.tube(sp, 0.0016, C["steel"], seg=4)
    b.sphere(tuple(j1), (0.016, 0.016, 0.016), C["steel"], seg=10, rings=6)
    b.cyl((cx - 0.02, cy + 0.19, 1.08), 0.064, 0.11, C["lamp"], seg=24, r2=0.024, rot=(0.6, 0.3, 0))
    from mathutils import Euler
    E = Euler((0.6, 0.3, 0)).to_matrix()
    b.sphere(tuple(Vector((cx - 0.02, cy + 0.19, 1.08)) + E @ Vector((0, 0, -0.035))), (0.03, 0.03, 0.03), C["bulb"],
             seg=14, rings=8)
    b.tube([Vector((cx - 0.02, cy + 0.19, 1.08)) + E @ Vector((0.0, 0, 0.06)), j2], 0.008, C["steel"], seg=8)
    b.tube(LV.bez([(bx + 0.04, by + 0.03, top + 0.01), (bx + 0.08, by + 0.15, top), (x1 - 0.02, by + 0.18, 0.7),
                   (x1 + 0.01, by + 0.2, 0.0)], 14), 0.0028, C["cord"], seg=4)
    # pencil cup with pencils and a brush
    px_, py_ = cx + 0.18, cy - 0.27
    b.lathe((px_, py_, top), [(0.0, 0.0), (0.035, 0.0), (0.036, 0.1), (0.032, 0.1), (0.031, 0.006), (0.0, 0.006)],
            C["teapot"], seg=20)
    rnd = random.Random(8)
    for k in range(7):
        a = 2 * math.pi * k / 7
        p0 = Vector((px_ + 0.014 * math.cos(a), py_ + 0.014 * math.sin(a), top + 0.01))
        dvec = Vector((0.12 * math.cos(a), 0.12 * math.sin(a), 1.0)).normalized()
        L = 0.15 + 0.03 * rnd.random()
        m = [C["pencil"], C["note_b"], C["note_p"], C["cush_dots"]][k % 4]
        b.tube([p0, p0 + dvec * L], 0.0045, m, seg=6)
        tip = p0 + dvec * L
        if k % 3 == 0:
            b.tube([tip, tip + dvec * 0.02], 0.0047, C["eraser"], seg=6)
        else:
            b.tube([tip, tip + dvec * 0.018], 0.0045, C["wax"], seg=6, r_end=0.001)
    # open sketchbook with drawings, and a phone
    sk = Vector((cx - 0.13, cy - 0.33, top))
    for s in (-1, 1):
        rot = 0.15
        c = sk + Matrix.Rotation(rot, 3, "Z") @ Vector((0, s * 0.085, 0.006 + 0.004 * (s > 0)))
        fs = b.box(tuple(c), (0.2, 0.17, 0.006), C["pages"], rot=(s * 0.04, 0, rot))
        tops = [f for f in fs if f.normal.z > 0.8]
        for f in tops:
            f.material_index = b._mi(C["sketch"])
            for l in f.loops:
                p = Matrix.Rotation(-rot, 3, "Z") @ (l.vert.co - sk)
                l[b.uv].uv = (p.y / 0.34 + 0.5, p.x / 0.2 + 0.5)
    b.box(tuple(sk + Vector((0, 0, 0.002))), (0.205, 0.35, 0.004), C["mag2"], bevel=0.001, rot=0.15)
    b.rbox((cx - 0.15, cy + 0.12, top + 0.005), (0.075, 0.15, 0.009), 0.008, C["phone"], cuts=2, rot=(0, 0, -0.4))
    b.rbox((cx - 0.15, cy + 0.12, top + 0.0095), (0.065, 0.135, 0.001), 0.006, C["phone_s"], cuts=2, rot=(0, 0, -0.4))
    # sticky notes stuck along the back of the laptop lid
    for k, (yy, zz, m) in enumerate(((cy - 0.12, 0.93, C["note_y"]), (cy + 0.1, 0.96, C["note_p"]))):
        c = sc + R @ Vector((0.014, yy - cy, zz - 0.89))
        b.box(tuple(c), (0.002, 0.06, 0.06), m, rot=(0.1 * (k - 0.5), -0.25, 0))
        b.box(tuple(c + Vector((0.0012, 0, 0.01))), (0.001, 0.04, 0.003), C["lead"], rot=(0.1 * (k - 0.5), -0.25, 0))


# ------------------------------------------------------------------ chair
def chair(b, C, chx, chy):
    from mathutils import Vector
    # seat: a leather cushion on an oak frame, piped and buttoned; the back: a curved rail on spindles
    b.box((chx, chy, 0.43), (0.46, 0.46, 0.03), C["oak"], bevel=0.008, tile=0.6)
    b.rbox((chx, chy, 0.47), (0.44, 0.44, 0.07), 0.03, C["leather"], cuts=4, puff=0.01)
    b.tube(LV.rrect(chx, chy, 0.495, 0.42, 0.42, 0.03), 0.004, C["leather_dk"], seg=5)
    for dx, dy in ((-0.1, -0.1), (-0.1, 0.1), (0.1, -0.1), (0.1, 0.1), (0.0, 0.0)):
        b.sphere((chx + dx, chy + dy, 0.513), (0.009, 0.009, 0.004), C["leather_dk"], seg=8, rings=5)
    # the back panel keeps its old block, upholstered, inside an oak rail, with three spindles below it
    b.rbox((chx - 0.22, chy, 0.78), (0.05, 0.42, 0.42), 0.02, C["leather"], cuts=3, rot=(0, -0.1, 0))
    b.tube(LV.bez([(chx - 0.2, chy - 0.23, 1.0), (chx - 0.25, chy, 1.02), (chx - 0.2, chy + 0.23, 1.0)], 12), 0.014,
           C["oak"], seg=8)
    for s in (-1, 1):
        b.tube([Vector((chx - 0.19, chy + s * 0.22, 0.45)), Vector((chx - 0.235, chy + s * 0.225, 1.0))], 0.014, C["oak"],
               seg=8)
    for k in (-1, 0, 1):
        b.tube([Vector((chx - 0.19, chy + k * 0.1, 0.45)), Vector((chx - 0.2, chy + k * 0.1, 0.57))], 0.008, C["oak"], seg=6)
    # splayed legs with stretchers and felt pads
    for (dx, dy) in ((-0.18, -0.18), (-0.18, 0.18), (0.18, -0.18), (0.18, 0.18)):
        top = Vector((chx + dx, chy + dy, 0.42))
        foot = Vector((chx + dx * 1.12, chy + dy * 1.12, 0.0))
        b.tube([foot, top], 0.017, C["oak"], seg=10, r_end=0.021)
        b.cyl((foot.x, foot.y, 0.003), 0.017, 0.006, C["cord"], seg=10)
    for (a, c) in (((-0.18, -0.18), (0.18, -0.18)), ((-0.18, 0.18), (0.18, 0.18)), ((-0.18, -0.18), (-0.18, 0.18))):
        b.tube([Vector((chx + a[0] * 1.06, chy + a[1] * 1.06, 0.16)), Vector((chx + c[0] * 1.06, chy + c[1] * 1.06, 0.16))],
               0.009, C["oak"], seg=6)


# ------------------------------------------------------------------ bookshelf frame
def bookshelf_frame(b, C, x0, x1, y0, y1, H, shelves):
    from mathutils import Vector
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    O = C["oak"]
    for y in (y0 + 0.02, y1 - 0.02, cy):
        b.box((cx, y, H / 2), (x1 - x0, 0.04, H), O, bevel=0.006, tile=0.6)
        b.box((x1 + 0.004, y, H / 2), (0.008, 0.046, H), C["walnut"], bevel=0.002)        # face strip
    fs = b.box((x0 + 0.01, cy, H / 2), (0.012, y1 - y0, H), C["bead"])
    for f in fs:
        if f.normal.x > 0.8:
            for l in f.loops:
                p = l.vert.co
                l[b.uv].uv = ((p.y - y0) / 0.6, p.z / 0.6)
    for z in shelves:
        b.box((cx, cy, z), (x1 - x0, y1 - y0, 0.035), O, bevel=0.005, tile=0.6)
        b.box((x1 + 0.002, cy, z), (0.012, y1 - y0, 0.04), C["walnut"], bevel=0.003)          # shelf lip
    # crown on top and a kick plate at the bottom
    b.box((cx + 0.01, cy, H + 0.03), (x1 - x0 + 0.05, y1 - y0 + 0.06, 0.04), O, bevel=0.01, tile=0.6)
    b.tube([Vector((x1 + 0.03, y0 - 0.03, H + 0.012)), Vector((x1 + 0.03, y1 + 0.03, H + 0.012))], 0.012, C["walnut"], seg=8)
    b.box((x1 - 0.01, cy, 0.03), (0.02, y1 - y0, 0.06), C["walnut"], bevel=0.004)
    # brass label holders on the shelf lips
    for z in shelves[:-1]:
        for y in (cy - 0.4, cy + 0.4):
            b.box((x1 + 0.009, y, z), (0.002, 0.05, 0.022), C["brass"], bevel=0.001)
            b.box((x1 + 0.0105, y, z), (0.001, 0.04, 0.014), C["pages"])
