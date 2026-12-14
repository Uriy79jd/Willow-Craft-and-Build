"""Models, rigs and animates the starter character ("Juniper") in Blender.

Run (from life-sim/):  /tmp/bpyenv/bin/python tools/build_character.py [--render]
Outputs:
  godot/assets/character.glb      skinned mesh + armature + 10 animations
  art/textures/face_juniper.png   painted face texture
  renders/character_preview.png   (with --render)

Character faces -Y in Blender, which is +Z in Godot.
Animations: Idle Walk Sit SitType Sleep Wave Eat Read Dance Water
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("TEX_DIR", os.path.join(ROOT, "art/textures"))

import bpy  # noqa: E402
from mathutils import Vector, Quaternion, Matrix  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import blender_kit  # noqa: E402
from blender_kit import Builder, mat, clear_scene, hexlin  # noqa: E402

blender_kit.TEX_DIR = os.environ["TEX_DIR"]

SKIN = "#c98e6b"
SKIN_SHADE = "#b77a5a"
HAIR = "#4a2a1d"
HEAD_C = Vector((0.0, 0.0, 1.645))
HEAD_R = (0.104, 0.114, 0.128)


# ------------------------------------------------------------------ face texture
def face_uv(x, z):
    """Map a point on the head front (x, z in metres, relative) to texture pixels."""
    rx, ry, rz = HEAD_R
    t = 1 - (x / rx) ** 2 - (z / rz) ** 2
    y = -ry * math.sqrt(max(t, 0.01))
    d = Vector((x, y, z)).normalized()
    u = 0.5 + math.atan2(d.x, -d.y) / (2 * math.pi)
    v = 0.5 + math.asin(d.z) / math.pi
    return u, v


def paint_face():
    S = 4  # supersample
    W, H = 1024 * S, 512 * S
    skin = tuple(int(SKIN.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    im = Image.new("RGB", (W, H), skin)
    d = ImageDraw.Draw(im)

    def P(x, z):
        u, v = face_uv(x, z)
        return u * W, (1 - v) * H

    def scale_px(m):  # metres -> px roughly at the face front
        return m / (2 * math.pi * 0.105) * W

    # soft cheek blush (painted separately then blurred)
    blush = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(blush)
    for sx in (-1, 1):
        cx, cy = P(sx * 0.052, -0.035)
        r = scale_px(0.018)
        bd.ellipse([cx - r * 1.3, cy - r, cx + r * 1.3, cy + r], fill=110)
    blush = blush.filter(ImageFilter.GaussianBlur(scale_px(0.01)))
    im = Image.composite(Image.new("RGB", (W, H), (214, 120, 110)), im, blush)
    # eye-socket shading + nose shading
    shade = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shade)
    for sx in (-1, 1):
        cx, cy = P(sx * 0.037, 0.004)
        r = scale_px(0.02)
        sd.ellipse([cx - r * 1.2, cy - r * 0.8, cx + r * 1.2, cy + r * 0.7], fill=70)
    nx, ny = P(0.0, -0.02)
    sd.ellipse([nx - scale_px(0.012), ny - scale_px(0.006), nx + scale_px(0.012), ny + scale_px(0.008)], fill=80)
    shade = shade.filter(ImageFilter.GaussianBlur(scale_px(0.008)))
    sk2 = tuple(int(SKIN_SHADE.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    im = Image.composite(Image.new("RGB", (W, H), sk2), im, shade)
    d = ImageDraw.Draw(im)

    # eyes
    for sx in (-1, 1):
        ex, ez = sx * 0.037, -0.003
        cx, cy = P(ex, ez)
        ew, eh = scale_px(0.03), scale_px(0.0155)
        # almond white
        pts = []
        for i in range(40):
            a = 2 * math.pi * i / 40
            px = cx + math.cos(a) * ew / 2
            k = 1.0 if math.sin(a) < 0 else 0.75
            py = cy + math.sin(a) * eh / 2 * k
            # tilt outer corner slightly up
            py -= (px - cx) * sx * 0.12
            pts.append((px, py))
        d.polygon(pts, fill=(246, 240, 234))
        # iris + pupil + highlight
        ir = eh * 0.62
        d.ellipse([cx - ir, cy - ir + eh * 0.05, cx + ir, cy + ir + eh * 0.05], fill=(92, 62, 40))
        d.ellipse([cx - ir * 0.75, cy - ir * 0.7, cx + ir * 0.75, cy + ir * 0.8], fill=(128, 86, 52))
        d.ellipse([cx - ir * 0.42, cy - ir * 0.35, cx + ir * 0.42, cy + ir * 0.5], fill=(30, 20, 16))
        hr = ir * 0.26
        d.ellipse([cx + ir * 0.2 - hr, cy - ir * 0.45 - hr, cx + ir * 0.2 + hr, cy - ir * 0.45 + hr], fill=(255, 255, 255))
        # re-cut the almond shape (clear iris outside)
        mask = Image.new("L", (W, H), 255)
        ImageDraw.Draw(mask).polygon(pts, fill=0)
        # upper lash line
        upper = [p for p in pts if p[1] <= cy + 1]
        upper.sort()
        d.line(upper, fill=(36, 24, 20), width=int(scale_px(0.0028)))
        # outer lash flick
        ox = cx + sx * ew / 2
        oy = cy - sx * 0 - ew / 2 * 0.12
        d.line([(ox, oy), (ox + sx * scale_px(0.005), oy - scale_px(0.004))], fill=(36, 24, 20),
               width=int(scale_px(0.0025)))
        # lower lid soft line
        lower = sorted([p for p in pts if p[1] > cy])
        d.line(lower, fill=(150, 98, 80), width=int(scale_px(0.001)))
        # brow
        bx0, by0 = P(sx * 0.018, 0.026)
        bx1, by1 = P(sx * 0.04, 0.031)
        bx2, by2 = P(sx * 0.06, 0.025)
        for k in range(6):
            off = k * scale_px(0.0008)
            d.line([(bx0, by0 + off), (bx1, by1 + off - 2), (bx2, by2 + off * 0.5)], fill=(66, 40, 30),
                   width=int(scale_px(0.002)))
    # nostrils hint
    for sx in (-1, 1):
        cx, cy = P(sx * 0.008, -0.026)
        r = scale_px(0.0025)
        d.ellipse([cx - r, cy - r * 0.6, cx + r, cy + r * 0.6], fill=(150, 92, 72))
    # lips
    mx, my = P(0.0, -0.062)
    mw = scale_px(0.034)
    mh = scale_px(0.009)
    upper = [(mx - mw / 2, my), (mx - mw * 0.2, my - mh), (mx, my - mh * 0.6), (mx + mw * 0.2, my - mh),
             (mx + mw / 2, my)]
    lower = [(mx + mw / 2, my), (mx + mw * 0.25, my + mh * 1.2), (mx - mw * 0.25, my + mh * 1.2), (mx - mw / 2, my)]
    d.polygon(upper + lower, fill=(176, 92, 86))
    d.line([(mx - mw / 2, my), (mx, my + mh * 0.15), (mx + mw / 2, my)], fill=(120, 56, 54),
           width=int(scale_px(0.0018)))
    hx, hy = mx, my + mh * 0.6
    d.ellipse([hx - mw * 0.15, hy - mh * 0.25, hx + mw * 0.15, hy + mh * 0.25], fill=(198, 120, 112))
    # freckles
    import random
    rnd = random.Random(5)
    for _ in range(26):
        fx = rnd.uniform(-0.05, 0.05)
        fz = rnd.uniform(-0.04, -0.012)
        if abs(fx) < 0.012 and fz > -0.03:
            continue
        cx, cy = P(fx, fz)
        r = scale_px(rnd.uniform(0.0008, 0.0014))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(160, 100, 76))
    im = im.resize((1024, 512), Image.LANCZOS)
    path = os.path.join(os.environ["TEX_DIR"], "face_juniper.png")
    im.save(path)
    return path


# ------------------------------------------------------------------ model
def loft(b, rings, m, seg=14, cap_bottom=True, cap_top=True):
    """rings: list of (center(x,y,z), rx, ry) along the limb."""
    vs = []
    for (c, rx, ry) in rings:
        c = Vector(c)
        vs.append([b.bm.verts.new(c + Vector((rx * math.cos(2 * math.pi * i / seg),
                                                 ry * math.sin(2 * math.pi * i / seg), 0))) for i in range(seg)])
    for a, c in zip(vs[:-1], vs[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            b.bm.faces.new((a[i], a[j], c[j], c[i]))
    if cap_bottom:
        b.bm.faces.new(list(reversed(vs[0])))
    if cap_top:
        b.bm.faces.new(vs[-1])
    b.bm.normal_update()
    # make sure faces point outward
    import bmesh
    fs = {f for r in vs for v in r for f in v.link_faces}
    bmesh.ops.recalc_face_normals(b.bm, faces=list(fs))
    return b._finish_prim([v for r in vs for v in r], m, True, "world", 0.4)


def build_body():
    face_path = paint_face()
    Ms = {
        "skin": mat("Skin", SKIN, 0.6),
        "face": mat("Face", "#ffffff", 0.6, tex="face_juniper.png"),
        "shirt": mat("Shirt", "#efe6d4", 0.95),
        "jeans": mat("Jeans", "#ffffff", 0.9, tex="denim.png"),
        "cuff": mat("JeansCuff", "#86a1c2", 0.9),
        "shoe": mat("Canvas", "#f2efe8", 0.85),
        "sole": mat("Sole", "#d8b48a", 0.8),
        "lace": mat("Lace", "#3d3a40", 0.8),
        "hair": mat("Hair", "#ffffff", 0.55, tex="hair.png", double=True),
        "print_o": mat("PrintSunTee", "#de7848", 0.9),
        "print_b": mat("PrintBlueTee", "#50709a", 0.9),
        "print_y": mat("PrintYellowTee", "#dba646", 0.9),
        "belt": mat("Belt", "#5a3a28", 0.6),
        "earring": mat("Gold", "#d8b060", 0.3, metal=1.0),
        # props
        "book": mat("PropBook", "#3f6e8c", 0.8),
        "page": mat("PropPage", "#f4efe4", 0.9),
        "apple": mat("PropApple", "#c8443a", 0.4),
        "can": mat("PropCan", "#8fb6a3", 0.4, metal=0.3),
    }
    b = Builder("Body")

    def grp(name):
        b.cur_group = name

    # --- legs (jeans) + shoes
    for s, side in ((1, "L"), (-1, "R")):
        x = 0.1 * s
        grp(f"thigh.{side}")
        loft(b, [((x * 0.8, 0.0, 0.95), 0.1, 0.1), ((x, 0.0, 0.85), 0.085, 0.092), ((x, 0.0, 0.7), 0.07, 0.075),
                 ((x, 0.0, 0.55), 0.056, 0.06), ((x, 0.0, 0.48), 0.052, 0.055)], Ms["jeans"])
        grp(f"shin.{side}")
        b.sphere((x, 0.0, 0.5), (0.054, 0.056, 0.05), Ms["jeans"], seg=12, rings=8)
        loft(b, [((x, 0.0, 0.5), 0.053, 0.055), ((x, 0.005, 0.36), 0.05, 0.052), ((x * 0.98, 0.0, 0.2), 0.043, 0.045),
                 ((x * 0.97, 0.0, 0.16), 0.044, 0.046)], Ms["jeans"])
        loft(b, [((x * 0.97, 0.0, 0.17), 0.05, 0.052), ((x * 0.97, 0.0, 0.13), 0.05, 0.052)], Ms["cuff"])
        grp(f"foot.{side}")
        loft(b, [((x * 0.97, 0.0, 0.135), 0.034, 0.036), ((x * 0.97, 0.0, 0.09), 0.036, 0.04)], Ms["skin"])
        b.rbox((x * 0.97, -0.045, 0.055), (0.095, 0.25, 0.075), 0.035, Ms["shoe"], cuts=5)
        b.rbox((x * 0.97, -0.045, 0.018), (0.102, 0.262, 0.036), 0.015, Ms["sole"], cuts=4)
        for k in range(3):
            b.box((x * 0.97, -0.07 - k * 0.025, 0.093 - k * 0.006), (0.05, 0.008, 0.006), Ms["lace"])

    # --- pelvis (jeans) + belt
    grp("hips")
    loft(b, [((0, 0.0, 0.8), 0.1, 0.08), ((0, 0.0, 0.85), 0.155, 0.103), ((0, 0.0, 0.9), 0.17, 0.112), ((0, 0.0, 0.98), 0.162, 0.106),
             ((0, 0.0, 1.03), 0.15, 0.098)], Ms["jeans"])
    loft(b, [((0, 0.0, 1.0), 0.158, 0.103), ((0, 0.0, 1.03), 0.152, 0.1)], Ms["belt"], cap_bottom=False, cap_top=False)
    b.box((0, -0.103, 1.015), (0.04, 0.008, 0.026), Ms["earring"])

    # --- torso (tee)
    grp("spine")
    loft(b, [((0, 0.0, 0.99), 0.162, 0.108), ((0, 0.0, 1.1), 0.148, 0.096), ((0, 0.0, 1.23), 0.155, 0.1)],
         Ms["shirt"], cap_bottom=True, cap_top=False)
    grp("chest")
    loft(b, [((0, 0.0, 1.21), 0.155, 0.1), ((0, -0.004, 1.3), 0.168, 0.108), ((0, 0.0, 1.38), 0.17, 0.1),
             ((0, 0.005, 1.435), 0.13, 0.082), ((0, 0.01, 1.475), 0.066, 0.062)], Ms["shirt"], cap_bottom=False)
    for s in (1, -1):
        b.sphere((0.165 * s, 0.0, 1.38), (0.052, 0.054, 0.05), Ms["shirt"], seg=12, rings=8)
    # tee print: original sun + stripes
    b.cyl((0, -0.111, 1.325), 0.03, 0.004, Ms["print_o"], seg=20, rot=(math.pi / 2, 0, 0), smooth=False)
    for k, m in enumerate((Ms["print_y"], Ms["print_b"], Ms["print_y"])):
        b.box((0, -0.11, 1.28 - k * 0.012), (0.075 - k * 0.006, 0.004, 0.006), m)

    # --- arms
    for s, side in ((1, "L"), (-1, "R")):
        grp(f"upper_arm.{side}")
        loft(b, [((0.18 * s, 0.0, 1.4), 0.054, 0.056), ((0.196 * s, 0.0, 1.3), 0.054, 0.055),
                 ((0.204 * s, 0.0, 1.24), 0.053, 0.053)], Ms["shirt"])
        loft(b, [((0.2 * s, 0.0, 1.27), 0.045, 0.045), ((0.21 * s, 0.0, 1.16), 0.041, 0.041),
                 ((0.215 * s, 0.0, 1.115), 0.039, 0.039)], Ms["skin"])
        grp(f"forearm.{side}")
        b.sphere((0.215 * s, 0.0, 1.11), (0.039, 0.039, 0.039), Ms["skin"], seg=12, rings=8)
        loft(b, [((0.215 * s, 0.0, 1.11), 0.038, 0.038), ((0.226 * s, 0.0, 1.0), 0.034, 0.036),
                 ((0.236 * s, 0.0, 0.9), 0.026, 0.03)], Ms["skin"])
        grp(f"hand.{side}")
        b.sphere((0.24 * s, -0.004, 0.835), (0.025, 0.047, 0.06), Ms["skin"], seg=12, rings=8)
        b.sphere((0.243 * s, -0.004, 0.775), (0.021, 0.042, 0.04), Ms["skin"], seg=10, rings=7)
        b.sphere((0.232 * s, -0.04, 0.84), (0.012, 0.012, 0.03), Ms["skin"], seg=8, rings=6, rot=(0.5, 0, 0))

    # --- neck + head
    grp("neck")
    loft(b, [((0, 0.012, 1.43), 0.055, 0.052), ((0, 0.01, 1.53), 0.049, 0.048), ((0, 0.008, 1.59), 0.046, 0.045)],
         Ms["skin"])
    grp("head")
    fs = b.sphere(HEAD_C, HEAD_R, Ms["face"], seg=32, rings=20, uv="sphere")
    # jaw taper + chin: narrow the lower face
    for v in {v for f in fs for v in f.verts}:
        dz = (HEAD_C.z - v.co.z) / HEAD_R[2]
        if dz > 0:
            k = 1 - 0.28 * dz ** 1.4
            v.co.x = HEAD_C.x + (v.co.x - HEAD_C.x) * k
            if v.co.y < 0:
                v.co.y = HEAD_C.y + (v.co.y - HEAD_C.y) * (1 - 0.1 * dz)
        if v.co.y > 0:  # rounder back of the skull
            v.co.y *= 1.05
    b.sphere((0, -0.111, 1.622), (0.009, 0.011, 0.02), Ms["skin"], seg=10, rings=8, rot=(0.3, 0, 0))
    b.sphere((0, -0.117, 1.606), (0.011, 0.009, 0.008), Ms["skin"], seg=10, rings=6)
    for s in (1, -1):
        b.sphere((0.102 * s, 0.006, 1.635), (0.013, 0.024, 0.032), Ms["skin"], seg=10, rings=7)
        b.sphere((0.106 * s, 0.0, 1.598), (0.006, 0.006, 0.006), Ms["earring"], seg=8, rings=6)
    build_hair(b, Ms["hair"])

    # --- props, hidden by bone scale unless an animation uses them
    grp("prop_book")
    # open book, rest pose: between the hands in front (right hand is at -x)
    bx, by, bz = -0.12, -0.06, 0.8
    b.box((bx - 0.055, by, bz), (0.11, 0.008, 0.15), Ms["book"], rot=(0, 0, 0.25))
    b.box((bx + 0.055, by, bz), (0.11, 0.008, 0.15), Ms["book"], rot=(0, 0, -0.25))
    b.box((bx - 0.052, by - 0.008, bz), (0.1, 0.006, 0.14), Ms["page"], rot=(0, 0, 0.25))
    b.box((bx + 0.052, by - 0.008, bz), (0.1, 0.006, 0.14), Ms["page"], rot=(0, 0, -0.25))
    grp("prop_food")
    b.sphere((-0.23, -0.05, 0.79), (0.035, 0.035, 0.033), Ms["apple"], seg=12, rings=8)
    b.cyl((-0.23, -0.05, 0.83), 0.004, 0.02, Ms["belt"], seg=6)
    grp("prop_can")
    b.cyl((-0.24, -0.02, 0.69), 0.06, 0.13, Ms["can"], seg=16)
    b.tube([(-0.24, -0.06, 0.66), (-0.24, -0.14, 0.72), (-0.24, -0.18, 0.76)], 0.01, Ms["can"], seg=8)
    b.tube([(-0.24, 0.02, 0.76), (-0.24, 0.0, 0.83), (-0.24, -0.02, 0.76)], 0.006, Ms["can"], seg=6)
    b.cur_group = None
    return b.finish()


def build_hair(b, m):
    c = HEAD_C
    rx, ry, rz = HEAD_R[0] * 1.13, HEAD_R[1] * 1.13, HEAD_R[2] * 1.1
    nt, nphi = 48, 26
    z_end = c.z - 0.135
    grid = {}
    import bmesh  # noqa
    for i in range(nt + 1):
        th = -math.pi + 2 * math.pi * i / nt  # 0 = front
        for j in range(nphi + 1):
            ph = -0.25 * math.pi + (0.5 * math.pi + 0.25 * math.pi) * j / nphi  # -45..90 deg
            if ph >= 0:
                p = Vector((rx * math.cos(ph) * math.sin(th), -ry * math.cos(ph) * math.cos(th), rz * math.sin(ph)))
            else:
                t = ph / (-0.25 * math.pi)  # 0..1 going down
                flare = 1.0 - 0.06 * t + 0.1 * t ** 3
                p = Vector((rx * math.sin(th) * flare, -ry * math.cos(th) * flare * 0.98, -(c.z - z_end) * t))
                # slightly shorter at the front sides, longer in the back
                p.z -= 0.02 * t * (1 + math.cos(th)) * -0.5
            # side part sweep: a bit of extra volume on the crown
            p *= 1.0 + 0.03 * max(0, math.sin(ph)) * (1 + 0.5 * math.sin(th))
            grid[(i, j)] = p + c

    def keep(i, j):
        th = -math.pi + 2 * math.pi * (i + 0.5) / nt
        ph = -0.25 * math.pi + 0.75 * math.pi * (j + 0.5) / nphi
        front = abs(th) < math.radians(62)
        # fringe line: high on the left (part side), sweeping lower across to the right
        k = min(1.0, max(0.0, (th + 0.7) / 0.9))
        line = math.radians(12 + 12 * k)
        if front and ph < line:
            return False
        return True

    verts = {}
    for k, p in grid.items():
        verts[k] = b.bm.verts.new(p)
    for i in range(nt):
        for j in range(nphi):
            if keep(i, j):
                b.bm.faces.new((verts[(i, j)], verts[(i + 1, j)], verts[(i + 1, j + 1)], verts[(i, j + 1)]))
    # weld the seam column
    bmesh.ops.remove_doubles(b.bm, verts=[v for v in verts.values()], dist=1e-5)
    live = [v for v in verts.values() if v.is_valid and v.link_faces]
    for v in verts.values():
        if v.is_valid and not v.link_faces:
            b.bm.verts.remove(v)
    b.bm.normal_update()
    b._finish_prim(live, m, True, "sphere", local=c)
    # side-swept bangs from a part on the character's left
    # rounded hem along the bottom of the bob
    pts = []
    for k in range(25):
        th = math.radians(60 + k * (240 / 24))
        pts.append(c + Vector((rx * 1.0 * math.sin(th), -ry * 0.98 * math.cos(th), -(c.z - z_end) + 0.012)))
    b.tube(pts, 0.016, m, seg=8)


# ------------------------------------------------------------------ rig
import char_model  # noqa: E402
import mh_char  # noqa: E402
from mh_char import BONES, ARM_OUT  # noqa: E402
PROPS = ["prop_book", "prop_food", "prop_can"]


def build_rig(objs):
    arm = bpy.data.armatures.new("JuniperRig")
    ob = bpy.data.objects.new("Juniper", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for name, h, t, p in BONES:
        e = arm.edit_bones.new(name)
        e.head, e.tail = h, t
        e.roll = 0
        if p:
            e.parent = arm.edit_bones[p]
            e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    body = objs[0]
    # smooth body: automatic weights from deforming bones only
    for bone in arm.bones:
        bone.use_deform = not (bone.name.startswith("prop") or bone.name == "root")
    mh_char.auto_weights(ob, body, PARTS)
    for bone in arm.bones:
        bone.use_deform = bone.name != "root"
    # head: everything rigid to the head bone (shape keys do the face)
    for o in objs[1:]:
        o.parent = ob
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = ob
    bpy.ops.object.select_all(action="DESELECT")
    return ob


# ------------------------------------------------------------------ animation
AX = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}


def side_mirror(rots):
    """Helper: produce R values from L values (Y/Z rotations flip sign)."""
    return rots


def basis_rot(ob, bone, rots):
    rest = ob.data.bones[bone].matrix_local.to_quaternion()
    q = Quaternion()
    for axis, deg in rots:
        q = Quaternion(AX[axis], math.radians(deg)) @ q
    return rest.inverted() @ q @ rest


def basis_loc(ob, bone, t):
    rest = ob.data.bones[bone].matrix_local.to_quaternion()
    return rest.inverted() @ Vector(t)




def base_pose():
    return {
        "upper_arm.L": [("Y", -ARM_OUT)], "upper_arm.R": [("Y", ARM_OUT)],
        "forearm.L": [("X", -8)], "forearm.R": [("X", -8)],
    }


def merge(*ps):
    out = {}
    for p in ps:
        for k, v in p.items():
            if k.startswith("@"):
                out[k] = v
            else:
                out[k] = out.get(k, []) + list(v)
    return out


def key_action(ob, name, frames, props=()):
    """frames: list of (frame, pose dict). pose: bone -> [(axis, deg)], '@bone' -> location tuple."""
    act = bpy.data.actions.new(name)
    ob.animation_data_create()
    ob.animation_data.action = act
    for f, pose in frames:
        for pb in ob.pose.bones:
            rots = pose.get(pb.name, [])
            pb.rotation_quaternion = basis_rot(ob, pb.name, rots)
            loc = pose.get("@" + pb.name)
            pb.location = basis_loc(ob, pb.name, loc) if loc else Vector((0, 0, 0))
            if pb.name in PROPS:
                s = 1.0 if pb.name in props else 0.0
                pb.scale = (s, s, s)
            else:
                pb.scale = (1, 1, 1)
            pb.keyframe_insert("rotation_quaternion", frame=f)
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("scale", frame=f)
    track = ob.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, int(frames[0][0]), act)
    strip.name = name
    try:
        if hasattr(strip, "action_slot") and act.slots:
            strip.action_slot = act.slots[0]
    except Exception as e:  # pragma: no cover
        print("slot assign", e)
    ob.animation_data.action = None
    act.use_fake_user = True
    return act


def build_anims(ob):
    B = base_pose()
    # Idle -------------------------------------------------------------
    def idle(t):
        s = math.sin(t * 2 * math.pi)
        c = math.cos(t * 2 * math.pi)
        return merge(B, {"spine": [("X", 1.0 * s), ("Y", 0.8 * c)], "chest": [("X", -1.2 * s)],
                         "head": [("Z", 3 * c), ("X", 1.5 * s)],
                         "upper_arm.L": [("X", 2 * s)], "upper_arm.R": [("X", -2 * s)],
                         "thigh.L": [("Y", -1.5)], "thigh.R": [("Y", 1.5)],
                         "@hips": (0.006 * c, 0, 0.003 * s)})
    key_action(ob, "Idle", [(f, idle(f / 90)) for f in range(0, 91, 15)])

    # Walk -------------------------------------------------------------
    def walk(f):
        t = f / 32 * 2 * math.pi
        s, c = math.sin(t), math.cos(t)
        thL = -24 * c          # forward at f0
        thR = 24 * c
        # knee bend: swing phase (when leg moving forward) bends more
        knL = 8 + 30 * max(0, math.sin(t + math.pi)) ** 1.5 + 6 * max(0, s)
        knR = 8 + 30 * max(0, s) ** 1.5 + 6 * max(0, math.sin(t + math.pi))
        ftL = -12 * c + 8 * max(0, math.sin(t + 1.2))
        ftR = 12 * c + 8 * max(0, math.sin(t + math.pi + 1.2))
        bob = 0.022 * abs(math.sin(t))
        return merge(B, {
            "thigh.L": [("X", thL)], "thigh.R": [("X", thR)],
            "shin.L": [("X", knL)], "shin.R": [("X", knR)],
            "foot.L": [("X", ftL - knL * 0.3)], "foot.R": [("X", ftR - knR * 0.3)],
            "upper_arm.L": [("X", 20 * c)], "upper_arm.R": [("X", -20 * c)],
            "forearm.L": [("X", -10 - 10 * max(0, -c))], "forearm.R": [("X", -10 - 10 * max(0, c))],
            "hips": [("Z", 5 * c)], "chest": [("Z", -7 * c), ("X", 3)], "head": [("Z", 2 * c), ("X", -2)],
            "spine": [("X", 2)],
            "@hips": (0, 0, bob - 0.015)})
    key_action(ob, "Walk", [(f, walk(f)) for f in range(0, 33, 2)])

    # Sit --------------------------------------------------------------
    SIT = {"@hips": (0, 0, -0.43), "thigh.L": [("X", -88), ("Y", -3)], "thigh.R": [("X", -88), ("Y", 3)],
           "shin.L": [("X", 88)], "shin.R": [("X", 88)], "foot.L": [("X", -2)], "foot.R": [("X", -2)],
           "spine": [("X", -6)], "chest": [("X", 3)]}

    def sit(t):
        s = math.sin(t * 2 * math.pi)
        return merge(B, SIT, {"chest": [("X", -1.5 * s)], "head": [("Z", 4 * math.sin(t * 2 * math.pi + 1))],
                              "upper_arm.L": [("X", -22)], "upper_arm.R": [("X", -22)],
                              "forearm.L": [("X", -48)], "forearm.R": [("X", -48)]})
    key_action(ob, "Sit", [(f, sit(f / 90)) for f in range(0, 91, 15)])

    def sittype(f):
        a = math.sin(f / 6 * 2 * math.pi)
        return merge(B, SIT, {"upper_arm.L": [("X", -28), ("Y", 6)], "upper_arm.R": [("X", -28), ("Y", -6)],
                              "forearm.L": [("X", -68 + 4 * a)], "forearm.R": [("X", -68 - 4 * a)],
                              "hand.L": [("X", 10)], "hand.R": [("X", 10)],
                              "head": [("X", 8 + 1.5 * math.sin(f / 60 * 2 * math.pi))], "spine": [("X", 8)]})
    key_action(ob, "SitType", [(f, sittype(f)) for f in range(0, 61, 3)])

    # Sleep (lying is done by rotating the whole character in the game) ----------
    def sleep(t):
        s = math.sin(t * 2 * math.pi)
        return merge(B, {
                "chest": [("X", -2.0 * s)], "head": [("Z", 18), ("X", -4)],
                "thigh.L": [("X", -8), ("Y", -3)], "thigh.R": [("X", -4), ("Y", 3)],
                "shin.L": [("X", 14)], "shin.R": [("X", 6)], "foot.L": [("X", 25)], "foot.R": [("X", 25)]})
    key_action(ob, "Sleep", [(f, sleep(f / 120)) for f in range(0, 121, 20)])

    # Wave --------------------------------------------------------------
    def wave(f):
        a = math.sin(f / 15 * 2 * math.pi)
        return merge(B, {"upper_arm.R": [("Y", 140), ("X", -15)], "forearm.R": [("Y", 25 * a), ("X", -25)],
                         "hand.R": [("Y", 10 * a)], "head": [("Z", -6), ("Y", -4)], "chest": [("Z", -4)],
                         "upper_arm.L": [("Y", -4)]})
    key_action(ob, "Wave", [(f, wave(f)) for f in range(0, 31, 3)])

    # Eat ---------------------------------------------------------------
    def eat(f):
        a = 0.5 + 0.5 * math.sin(f / 40 * 2 * math.pi)
        return merge(B, {"upper_arm.R": [("X", -40 + 8 * a), ("Y", -12)], "forearm.R": [("X", -120 + 35 * a)],
                         "hand.R": [("Z", 20)], "head": [("X", 6 - 6 * a)],
                         "upper_arm.L": [("X", -10)], "forearm.L": [("X", -40)]})
    key_action(ob, "Eat", [(f, eat(f)) for f in range(0, 41, 5)], props=("prop_food",))

    # Read --------------------------------------------------------------
    def read(f):
        a = math.sin(f / 90 * 2 * math.pi)
        return merge(B, {"upper_arm.L": [("X", -28), ("Y", 14)], "upper_arm.R": [("X", -28), ("Y", -14)],
                         "forearm.L": [("X", -82), ("Y", 10)], "forearm.R": [("X", -82), ("Y", -10)],
                         "head": [("X", 20 + 2 * a), ("Z", 2 * a)], "chest": [("X", 4)]})
    key_action(ob, "Read", [(f, read(f)) for f in range(0, 91, 15)], props=("prop_book",))

    # Dance -------------------------------------------------------------
    def dance(f):
        t = f / 40 * 2 * math.pi
        s, c = math.sin(t), math.cos(t)
        s2 = math.sin(2 * t)
        return {
            "@hips": (0.03 * s, 0, -0.04 + 0.03 * abs(s2)),
            "hips": [("Z", 12 * s), ("Y", 4 * c)], "chest": [("Z", -10 * s), ("Y", -6 * c)],
            "head": [("Z", 8 * s), ("X", 5 * abs(s2))],
            "upper_arm.L": [("Y", -60 - 50 * max(0, s)), ("X", -20)], "upper_arm.R": [("Y", 60 + 50 * max(0, -s)), ("X", -20)],
            "forearm.L": [("X", -70 + 20 * c)], "forearm.R": [("X", -70 - 20 * c)],
            "thigh.L": [("X", -15 * abs(s2) - 5), ("Y", -4)], "thigh.R": [("X", -15 * abs(s2) - 5), ("Y", 4)],
            "shin.L": [("X", 28 * abs(s2) + 8)], "shin.R": [("X", 28 * abs(s2) + 8)],
            "foot.L": [("X", -10 * abs(s2))], "foot.R": [("X", -10 * abs(s2))],
        }
    key_action(ob, "Dance", [(f, dance(f)) for f in range(0, 41, 2)])

    # Water -------------------------------------------------------------
    def water(f):
        a = 0.5 + 0.5 * math.sin(f / 30 * 2 * math.pi)
        return merge(B, {"upper_arm.R": [("X", -48), ("Y", -4)], "forearm.R": [("X", -22)],
                         "hand.R": [("X", 12 + 22 * a)], "head": [("X", 14)], "chest": [("X", 6)],
                         "spine": [("X", 4)], "upper_arm.L": [("X", 4)]})
    key_action(ob, "Water", [(f, water(f)) for f in range(0, 31, 5)], props=("prop_can",))


# ------------------------------------------------------------------ main
clear_scene()
bpy.context.scene.render.fps = 30
TEX = os.environ["TEX_DIR"]
PARTS = parts = None
parts, MATS, MI = mh_char.build(TEX, paint=not os.environ.get("SKIP_PAINT"))
Ms = mh_char.materials()
Ms.update({k: v for k, v in char_model.materials().items() if k in ("book", "page", "apple", "belt", "can")})
body = mh_char.make_object(parts, MATS, Ms)
PARTS = parts
print("shape keys:", mh_char.add_shape_keys(body, parts))
props = mh_char.build_props(Ms)
rig = build_rig([body, props])
mh_char.rigid_weights(body, parts)
build_anims(rig)
print("actions:", [a.name for a in bpy.data.actions])

out = os.path.join(ROOT, "godot/assets/character.glb")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=False, export_yup=True,
                          export_animations=True, export_animation_mode="NLA_TRACKS",
                          export_force_sampling=True, export_def_bones=False, export_skins=True,
                          export_lights=False, export_cameras=False)
print("exported", out, os.path.getsize(out) // 1024, "KB")

if "--render" in sys.argv:
    pose_name = os.environ.get("POSE", "Idle")
    rig.animation_data.action = bpy.data.actions[pose_name]
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    bpy.context.scene.frame_set(int(os.environ.get("FRAME", "0")))
    if os.environ.get("REST"):
        rig.data.pose_position = "REST"
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.78, 0.68, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.25
    scene.world = world
    key = bpy.data.lights.new("Key", "AREA")
    key.energy = 95
    key.size = 1.5
    key.color = (1.0, 0.86, 0.72)
    ko = bpy.data.objects.new("Key", key)
    ko.location = (1.2, -1.8, 2.4)
    ko.rotation_euler = (Vector((0, 0, 1.1)) - ko.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ko)
    cam = bpy.data.cameras.new("C")
    cam.lens = 60
    co = bpy.data.objects.new("C", cam)
    scene.collection.objects.link(co)
    zoom = os.environ.get("ZOOM") == "face"
    co.location = (float(os.environ.get("CX", "0.2")), -float(os.environ.get("CD", "0.72")), mh_char.EYE[1].z) if zoom else (1.0, -3.6, 1.3)
    tgt = Vector((0, 0, mh_char.EYE[1].z - 0.025)) if zoom else Vector((0, 0, 0.88))
    face = os.environ.get("FACE", "")
    head = bpy.data.objects["Body"]
    for item in filter(None, face.split(",")):
        k, v = item.split(":")
        head.data.shape_keys.key_blocks[k].value = float(v)
    if os.environ.get("LINES", "1") == "1":
        scene.render.use_freestyle = True
        scene.render.line_thickness_mode = "ABSOLUTE"
        scene.render.line_thickness = float(os.environ.get("LINE_W", "1.2"))
        vl = bpy.context.view_layer
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        fs.crease_angle = math.radians(128)
        ls = fs.linesets[0] if fs.linesets else fs.linesets.new("Lines")
        ls.select_by_visibility = True
        ls.select_silhouette = True
        ls.select_by_edge_types = True
        ls.select_border = False
        ls.select_crease = False
        ls.select_silhouette = True
        ls.select_material_boundary = False
        ls.select_external_contour = True
        # strand cards draw no outlines; their painted edges are enough
        for poly in head.data.polygons:
            poly.use_freestyle_mark = head.data.materials[poly.material_index].name.startswith(("HairCard", "Tears"))
        ls.select_by_face_marks = True
        ls.face_mark_negation = "EXCLUSIVE"
        ls.face_mark_condition = "ONE"
        ls.linestyle.color = (0.16, 0.09, 0.07)
        ls.linestyle.alpha = 0.85
    if os.environ.get("ZOOM") == "feet":
        co.location = (0.35, -0.85, 0.28)
        tgt = Vector((0, -0.05, 0.06))
    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy = 40
    fill.size = 3
    fill.color = (0.85, 0.9, 1.0)
    fo = bpy.data.objects.new("Fill", fill)
    fo.location = (-2.0, -1.5, 1.6)
    fo.rotation_euler = (Vector((0, 0, 1.0)) - fo.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(fo)
    if os.environ.get("LINES", "1") == "1":
        lst = ls.linestyle
        tm = lst.thickness_modifiers.new("Taper", "ALONG_STROKE")
        tm.mapping = "CURVE"
        cm = tm.curve.curves[0]
        cm.points[0].location = (0, 0.35)
        cm.points[1].location = (1, 0.35)
        cm.points.new(0.5, 1.0)
        tm.curve.update()
        tm.value_min, tm.value_max = 0.4, 1.6
        nz = lst.geometry_modifiers.new("Wobble", "PERLIN_NOISE_1D")
        nz.frequency = 12
        nz.amplitude = 0.6
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co
    floor = Builder("Floor")
    floor.box((0, 0, -0.01), (6, 6, 0.02), mat("FloorPreview", "#d9c2a5", 0.9))
    floor.finish()
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(os.environ.get("SAMPLES", "64"))
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 48
    scene.render.resolution_x = int(os.environ.get("RES_X", "800"))
    scene.render.resolution_y = int(os.environ.get("RES_Y", "800"))
    scene.view_settings.view_transform = os.environ.get("VIEW", "Standard")
    scene.view_settings.exposure = float(os.environ.get("EXPOSURE", "-0.6"))
    scene.render.filepath = os.path.join(ROOT, os.environ.get("OUT", "renders/character_preview.png"))
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)
