"""Character model v2 ("Juniper"): adult proportions (about 1.72 m, head 1/7.6 of height),
one-piece smooth body, sculpted head with real eyes, moving lids, brows and a mouth that
opens, painted face, painted hair locks, and face shape keys.

Objects made (all parented to the rig by build_character.py):
  Body     smooth skin-modifier body, tee and jeans as painted zones (auto weights)
  Head     head, eyes, lids, brows, mouth, ears, hair, tears (rigid to 'head', shape keys)
  Clothes  shoes, belt, hems, collar (rigid pieces)
  Props    book, apple, watering can (rigid to prop bones)

Face shape keys: Blink Smile Sad Angry MouthOpen BrowsUp EyesWide Cry
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, Quaternion
from PIL import Image, ImageDraw, ImageFilter

from blender_kit import Builder, mat

SKIN = "#d29a76"
SKIN_SHADE = "#b87a5c"
RND = random.Random(11)

# ------------------------------------------------------------------ proportions
HC = Vector((0.0, 0.006, 1.612))      # head centre
HR = (0.077, 0.094, 0.112)            # head radii (half width, half depth, half height)
EYE_R = 0.0122
EYE_X, EYE_Z = 0.0305, 0.002
MOUTH_LAT = -37.5                     # on a 2.5 degree ring of the head sphere
MOUTH_Z = HR[2] * math.sin(math.radians(MOUTH_LAT))
MOUTH_W = 0.0225

ARM_ANG = 18.0                        # rest A-pose angle of the arms (degrees out from vertical)
SH = Vector((0.168, 0.004, 1.405))
_a = Vector((math.sin(math.radians(ARM_ANG)), 0, -math.cos(math.radians(ARM_ANG))))
EL = SH + _a * 0.295
WR = EL + _a * 0.245
HT = WR + _a * 0.18
HIP = Vector((0.088, 0.0, 0.885))
KNEE = Vector((0.094, -0.006, 0.49))
ANK = Vector((0.09, 0.006, 0.088))


def mirror(v, s):
    return Vector((v.x * s, v.y, v.z))


def make_bones():
    B = [
        ("root", (0, 0, 0), (0, 0, 0.15), None),
        ("hips", (0, 0, 0.93), (0, 0, 1.02), "root"),
        ("spine", (0, 0, 1.02), (0, 0, 1.2), "hips"),
        ("chest", (0, 0, 1.2), (0, 0.004, 1.4), "spine"),
        ("neck", (0, 0.012, 1.42), (0, 0.012, 1.53), "chest"),
        ("head", (0, 0.012, 1.53), (0, 0.006, 1.72), "neck"),
    ]
    for s, side in ((1, "L"), (-1, "R")):
        B += [
            (f"upper_arm.{side}", tuple(mirror(SH, s)), tuple(mirror(EL, s)), "chest"),
            (f"forearm.{side}", tuple(mirror(EL, s)), tuple(mirror(WR, s)), f"upper_arm.{side}"),
            (f"hand.{side}", tuple(mirror(WR, s)), tuple(mirror(HT, s)), f"forearm.{side}"),
            (f"thigh.{side}", tuple(mirror(HIP, s)), tuple(mirror(KNEE, s)), "hips"),
            (f"shin.{side}", tuple(mirror(KNEE, s)), tuple(mirror(ANK, s)), f"thigh.{side}"),
            (f"foot.{side}", tuple(mirror(ANK, s)), (ANK.x * s, -0.12, 0.025), f"shin.{side}"),
        ]
    wr = tuple(mirror(WR, -1))
    B += [
        ("prop_book", wr, (wr[0], wr[1] - 0.06, wr[2]), "hand.R"),
        ("prop_food", wr, (wr[0], wr[1] - 0.06, wr[2] - 0.01), "hand.R"),
        ("prop_can", wr, (wr[0], wr[1] - 0.06, wr[2] - 0.02), "hand.R"),
    ]
    return B


BONES = make_bones()
ARM_OUT = 7 - ARM_ANG                 # base pose brings the arms to 7 degrees out


def gauss(d, s):
    return math.exp(-(d / s) ** 2)


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def head_front_y(x, z):
    t = 1 - (x / HR[0]) ** 2 - (z / HR[2]) ** 2
    return -HR[1] * math.sqrt(max(t, 0.0))


def jaw_k(z):
    dz = -z / HR[2]
    return 1 - 0.34 * dz ** 1.6 if dz > 0 else 1.0


EYE_C = {s: HC + Vector((s * EYE_X, head_front_y(EYE_X, EYE_Z) + EYE_R * 0.78, EYE_Z)) for s in (1, -1)}


# ------------------------------------------------------------------ textures
def _uv_face(x, z):
    """UV of the face point at sculpted (x, z) relative to HC."""
    x0 = x / jaw_k(z)
    y = head_front_y(x0, z)
    d = Vector((x0, y, z)).normalized()
    return 0.5 + math.atan2(d.x, -d.y) / (2 * math.pi), 0.5 + math.asin(d.z) / math.pi


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def paint_skin(tex_dir):
    """Painted face: soft blush and shade, drawn crease lines, nose shading, lips, freckles,
    plus a light brush-stroke texture so it reads hand-painted."""
    S = 3
    W, H = 2048 * S, 1024 * S
    base = np.array(_rgb(SKIN), float)
    rng = np.random.default_rng(5)
    # brush strokes: horizontal-ish streaks of slightly varied tone
    n = rng.normal(0, 1, (H // 24, W // 96))
    n = np.array(Image.fromarray(((n * 20) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC),
                 float) - 128
    img = (base[None, None, :] + n[..., None] * np.array([0.10, 0.09, 0.08])).clip(0, 255)
    im = Image.fromarray(img.astype(np.uint8))

    def P(x, z):
        u, v = _uv_face(x, z)
        return u * W, (1 - v) * H

    def px(m):  # metres on the face to pixels (horizontal)
        return m / (2 * math.pi * HR[0] * 1.05) * W

    def layer(draw_fn, color, blur, alpha=1.0):
        nonlocal im
        m = Image.new("L", (W, H), 0)
        draw_fn(ImageDraw.Draw(m))
        if blur:
            m = m.filter(ImageFilter.GaussianBlur(px(blur)))
        if alpha < 1:
            m = m.point(lambda v: int(v * alpha))
        im = Image.composite(Image.new("RGB", (W, H), color), im, m)

    def ell(d, x, z, rx, rz, val=255):
        cx, cy = P(x, z)
        d.ellipse([cx - px(rx), cy - px(rz), cx + px(rx), cy + px(rz)], fill=val)

    def line(d, pts, w, val=255):
        d.line([P(*p) for p in pts], fill=val, width=max(1, int(px(w))), joint="curve")

    # under-jaw and side-of-face shade
    def jaw(d):
        for k in range(40):
            t = -1 + 2 * k / 39
            x = t * 0.075
            z = -0.112 + 0.02 * (1 - t * t) - 0.005
            ell(d, x, z, 0.014, 0.012, 200)
    layer(jaw, _rgb(SKIN_SHADE), 0.012, 0.7)
    # cheek blush and nose tip
    layer(lambda d: [ell(d, s * 0.044, -0.03, 0.019, 0.013, 170) for s in (1, -1)] + [ell(d, 0, -0.04, 0.008, 0.006, 120)],
          (214, 116, 104), 0.011)
    # eye socket shade and lid crease
    layer(lambda d: [ell(d, s * EYE_X, EYE_Z + 0.004, 0.02, 0.012, 150) for s in (1, -1)], _rgb(SKIN_SHADE), 0.006)
    for s in (1, -1):
        pts = [(s * (EYE_X + 0.016 * math.cos(a)), EYE_Z + 0.0105 + 0.0045 * math.sin(a))
               for a in np.linspace(math.pi * 0.95, math.pi * 0.08, 12)]
        layer(lambda d, pts=pts: line(d, pts, 0.0011, 190), (120, 66, 52), 0.0006)
        # under-eye soft line
        pts = [(s * (EYE_X + 0.012 * math.cos(a)), EYE_Z - 0.009 - 0.0025 * math.sin(a))
               for a in np.linspace(math.pi * 0.85, math.pi * 0.2, 10)]
        layer(lambda d, pts=pts: line(d, pts, 0.0008, 110), (150, 88, 70), 0.0008)
    # nose: side shading, nostrils, bridge highlight
    for s in (1, -1):
        layer(lambda d, s=s: line(d, [(s * 0.0085, -0.005), (s * 0.0095, -0.03), (s * 0.012, -0.042)], 0.004, 140),
              _rgb(SKIN_SHADE), 0.003, 0.45)
        layer(lambda d, s=s: ell(d, s * 0.0085, -0.0485, 0.0032, 0.0016, 230), (110, 58, 48), 0.0007)
    layer(lambda d: line(d, [(0.0, 0.0), (0.0, -0.034)], 0.003, 110), (236, 182, 150), 0.002)
    # lips
    lip_u, lip_l = (176, 84, 80), (190, 98, 92)

    def lips(d, upper):
        pts = []
        for i in range(31):
            t = -1 + 2 * i / 30
            x = t * MOUTH_W
            if upper:
                bow = 0.0016 * math.exp(-((abs(t) - 0.3) / 0.22) ** 2) - 0.0008 * math.exp(-(t / 0.12) ** 2)
                pts.append(P(x, MOUTH_Z + 0.0055 * (1 - t * t) ** 0.9 + bow))
            else:
                pts.append(P(x, MOUTH_Z - 0.0075 * (1 - t * t) ** 0.75))
        ends = [P(-MOUTH_W, MOUTH_Z), P(MOUTH_W, MOUTH_Z)]
        d.polygon([ends[0]] + pts + [ends[1]], fill=255)
    layer(lambda d: lips(d, True), lip_u, 0.0006)
    layer(lambda d: lips(d, False), lip_l, 0.0006)
    layer(lambda d: ell(d, 0.0, MOUTH_Z - 0.004, 0.008, 0.0018, 120), (220, 140, 128), 0.0015)
    layer(lambda d: line(d, [(-MOUTH_W, MOUTH_Z), (0, MOUTH_Z - 0.0006), (MOUTH_W, MOUTH_Z)], 0.0012, 220),
          (96, 42, 40), 0.0004)
    for s in (1, -1):  # mouth corners
        layer(lambda d, s=s: line(d, [(s * (MOUTH_W - 0.001), MOUTH_Z + 0.001), (s * (MOUTH_W + 0.003), MOUTH_Z - 0.002)],
                                  0.001, 140), (120, 60, 50), 0.0005)
    # chin and philtrum
    layer(lambda d: ell(d, 0, -0.1, 0.012, 0.007, 90), (236, 180, 150), 0.006)
    for s in (1, -1):
        layer(lambda d, s=s: line(d, [(s * 0.004, -0.051), (s * 0.0045, MOUTH_Z + 0.006)], 0.0009, 70), _rgb(SKIN_SHADE),
              0.0006)
    # freckles
    d_mask = Image.new("L", (W, H), 0)
    dd = ImageDraw.Draw(d_mask)
    for _ in range(46):
        fx, fz = RND.uniform(-0.05, 0.05), RND.uniform(-0.04, -0.012)
        if abs(fx) < 0.007:
            continue
        ell(dd, fx, fz, RND.uniform(0.0008, 0.0012), RND.uniform(0.0007, 0.0011), 110)
    im = Image.composite(Image.new("RGB", (W, H), (160, 98, 74)), im, d_mask.filter(ImageFilter.GaussianBlur(4)))
    im = im.resize((2048, 1024), Image.LANCZOS)
    im.save(os.path.join(tex_dir, "skin_face.png"))


def paint_eye(tex_dir):
    W, H = 512, 256
    S = 4
    im = Image.new("RGB", (W * S, H * S), (240, 233, 226))
    d = ImageDraw.Draw(im)
    cx, cy = W * S / 2, H * S / 2
    rr = 41 / 360 * W * S
    ry = 41 / 180 * H * S
    for k in range(12):  # sclera darkens toward the edges
        a = k / 12
        f = 3.4 - 2.2 * a
        c = tuple(int(v) for v in np.array((214, 200, 192)) * (1 - a) + np.array((242, 236, 230)) * a)
        d.ellipse([cx - rr * f, cy - ry * f * 0.8, cx + rr * f, cy + ry * f * 0.8], fill=c)
    d.ellipse([cx - rr * 1.08, cy - ry * 1.08, cx + rr * 1.08, cy + ry * 1.08], fill=(48, 30, 22))
    d.ellipse([cx - rr, cy - ry, cx + rr, cy + ry], fill=(104, 66, 38))
    for k in range(64):
        a = 2 * math.pi * k / 64
        c = (150, 104, 60) if k % 2 else (128, 86, 48)
        d.line([(cx + math.cos(a) * rr * 0.4, cy + math.sin(a) * ry * 0.4),
                (cx + math.cos(a) * rr * 0.92, cy + math.sin(a) * ry * 0.92)], fill=c, width=S * 2)
    d.ellipse([cx - rr * 0.4, cy - ry * 0.4, cx + rr * 0.4, cy + ry * 0.4], fill=(18, 12, 10))
    # shadow of the upper lid on the eye
    d.rectangle([0, 0, W * S, cy - ry * 0.85], fill=None)
    im = im.filter(ImageFilter.GaussianBlur(S * 0.8))
    d = ImageDraw.Draw(im)
    hx, hy = cx + rr * 0.32, cy - ry * 0.34
    d.ellipse([hx - rr * 0.17, hy - ry * 0.17, hx + rr * 0.17, hy + ry * 0.17], fill=(255, 255, 255))
    im = im.resize((W, H), Image.LANCZOS)
    im.save(os.path.join(tex_dir, "eye_brown.png"))


def paint_hair(tex_dir):
    """Hair lock texture: u across the lock, v from root (0) to tip (1). Painted strands."""
    W, H = 256, 1024
    rng = np.random.default_rng(3)
    u = np.linspace(0, 1, W)[None, :]
    v = np.linspace(0, 1, H)[:, None]
    base = np.array((92, 50, 34), float)
    img = np.ones((H, W, 3)) * base
    # strands: many thin lines of varied tone that drift slightly
    acc = np.zeros((H, W))
    for _ in range(90):
        x0 = rng.uniform(0, W)
        drift = rng.uniform(-14, 14)
        w = rng.uniform(1.0, 3.0)
        tone = rng.uniform(-1, 1)
        xs = x0 + drift * v[:, 0] + 3 * np.sin(v[:, 0] * rng.uniform(4, 9) + rng.uniform(0, 6))
        dist = np.abs(np.arange(W)[None, :] - xs[:, None])
        acc += tone * np.exp(-(dist / w) ** 2)
    img += acc[..., None] * np.array((20, 14, 10))
    # edges of the lock darker, centre lit, roots darker, sheen band
    edge = np.abs(u - 0.5) * 2
    img *= (1 - 0.42 * edge ** 2)[..., None]
    img *= (0.72 + 0.28 * np.clip(v / 0.25, 0, 1))[..., None]
    sheen = np.exp(-((v - 0.32) / 0.07) ** 2) * (1 - edge ** 2)
    img += sheen[..., None] * np.array((60, 40, 26))
    # drawn dark strand lines
    for _ in range(14):
        x0 = rng.uniform(W * 0.1, W * 0.9)
        drift = rng.uniform(-10, 10)
        xs = x0 + drift * v[:, 0]
        dist = np.abs(np.arange(W)[None, :] - xs[:, None])
        fade = np.clip(np.sin(np.pi * np.clip((v[:, 0] - rng.uniform(0, 0.3)) / 0.7, 0, 1)), 0, 1)[:, None]
        img *= (1 - 0.35 * np.exp(-(dist / 1.1) ** 2) * fade)[..., None]
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "hair_lock.png"))


def paint_cloth(tex_dir):
    """Tee with painted folds and a stitched hem look, tileable-ish; jeans reuse denim.png."""
    W = H = 512
    rng = np.random.default_rng(8)
    n = rng.normal(0, 1, (32, 32))
    n = np.array(Image.fromarray(((n * 30) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), float) - 128
    base = np.array(_rgb("#eee3cf"), float)
    img = base[None, None, :] + n[..., None] * 0.18
    yy = np.arange(H)[:, None]
    xx = np.arange(W)[None, :]
    for _ in range(18):  # soft fold strokes
        x0, y0 = rng.uniform(0, W), rng.uniform(0, H)
        ang = rng.uniform(-0.5, 0.5) + math.pi / 2
        L = rng.uniform(60, 160)
        dx, dy = math.cos(ang), math.sin(ang)
        px_ = xx - x0
        py_ = yy - y0
        along = px_ * dx + py_ * dy
        across = -px_ * dy + py_ * dx
        m = np.exp(-(across / 9) ** 2) * np.clip(1 - np.abs(along) / L, 0, 1)
        img -= m[..., None] * np.array((10, 11, 13))
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "tee_cream.png"))


# ------------------------------------------------------------------ body (skin modifier)
def _skel():
    pts = []

    def add(p, r, parent):
        pts.append((Vector(p), r, parent))
        return len(pts) - 1
    pelvis = add((0, 0.008, 0.905), 0.1, None)
    waist = add((0, 0.004, 1.02), 0.082, pelvis)
    belly = add((0, 0.0, 1.11), 0.085, waist)
    ribs = add((0, 0.002, 1.22), 0.092, belly)
    upper = add((0, 0.008, 1.32), 0.092, ribs)
    neck0 = add((0, 0.016, 1.42), 0.05, upper)
    neck1 = add((0, 0.014, 1.5), 0.045, neck0)
    add((0, 0.012, 1.57), 0.042, neck1)
    for s in (1, -1):
        sh0 = add((0.11 * s, 0.01, 1.385), 0.058, upper)
        sh = add(mirror(SH, s) + Vector((0, 0, 0.0)), 0.05, sh0)
        a = (mirror(EL, s) - mirror(SH, s))
        mid = add(mirror(SH, s) + a * 0.5, 0.04, sh)
        el = add(mirror(EL, s), 0.03, mid)
        f = (mirror(WR, s) - mirror(EL, s))
        fm = add(mirror(EL, s) + f * 0.35, 0.034, el)
        wr = add(mirror(WR, s), 0.022, fm)
        ad = f.normalized()
        y = Vector((0, 1, 0))
        pn = (Vector((-s, 0, 0)) - ad * ad.dot(Vector((-s, 0, 0)))).normalized()  # palm faces the body
        palm = add(mirror(WR, s) + ad * 0.05 + pn * 0.002, 0.025, wr)
        knuck = mirror(WR, s) + ad * 0.092
        for dy, ln in ((-0.0235, 0.064), (-0.0078, 0.075), (0.0078, 0.071), (0.0225, 0.056)):
            k0 = add(knuck + y * dy * 0.92, 0.0085, palm)
            k1 = add(knuck + y * dy + ad * ln * 0.5 + pn * 0.005, 0.0076, k0)
            add(knuck + y * dy * 1.05 + ad * ln + pn * 0.013, 0.0062, k1)
        t0 = add(mirror(WR, s) + ad * 0.03 - y * 0.018 + pn * 0.012, 0.011, wr)
        t1 = add(mirror(WR, s) + ad * 0.06 - y * 0.034 + pn * 0.018, 0.009, t0)
        add(mirror(WR, s) + ad * 0.085 - y * 0.042 + pn * 0.02, 0.0075, t1)
        hip = add(mirror(HIP, s) + Vector((0.004 * s, 0, 0)), 0.088, pelvis)
        th = add(mirror(HIP, s).lerp(mirror(KNEE, s), 0.45) + Vector((0.006 * s, 0, 0)), 0.07, hip)
        kn = add(mirror(KNEE, s), 0.049, th)
        calf = add(mirror(KNEE, s).lerp(mirror(ANK, s), 0.35) + Vector((0, 0.008, 0)), 0.05, kn)
        add(mirror(ANK, s), 0.032, calf)
    return pts


def _seg_t(c, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (c - a).dot(ab) / ab.length_squared))
    return t, (a + ab * t - c).length


def build_body_mesh(Ms, bones):
    pts = _skel()
    me = bpy.data.meshes.new("skel")
    edges = [(i, p[2]) for i, p in enumerate(pts) if p[2] is not None]
    me.from_pydata([p[0] for p in pts], edges, [])
    ob = bpy.data.objects.new("skel", me)
    bpy.context.scene.collection.objects.link(ob)
    sk = ob.modifiers.new("Skin", "SKIN")
    sk.branch_smoothing = 0.75
    sk.use_smooth_shade = True
    for i, p in enumerate(pts):
        me.skin_vertices[0].data[i].radius = (p[1], p[1])
    me.skin_vertices[0].data[0].use_root = True
    sub = ob.modifiers.new("Sub", "SUBSURF")
    sub.levels = 2
    dg = bpy.context.evaluated_depsgraph_get()
    body_me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)

    segs = {n: (Vector(h), Vector(t)) for n, h, t, par in bones if not n.startswith("prop") and n != "root"}

    def nearest(c):
        best, bd, bt = None, 1e9, 0
        for n, (a, b) in segs.items():
            t, d = _seg_t(c, a, b)
            if d < bd:
                best, bd, bt = n, d, t
        return best, bt

    # torso widening profile: factor on x for torso vertices
    prof = [(0.94, 1.0), (1.0, 1.36), (1.1, 1.4), (1.2, 1.38), (1.28, 1.32), (1.35, 1.12), (1.4, 1.0)]

    def widen(z):
        if z <= prof[0][0] or z >= prof[-1][0]:
            return 1.0
        for (z0, f0), (z1, f1) in zip(prof[:-1], prof[1:]):
            if z0 <= z <= z1:
                t = (z - z0) / (z1 - z0)
                t = t * t * (3 - 2 * t)
                return f0 + (f1 - f0) * t
        return 1.0

    cls = []
    for v in body_me.vertices:
        n, t = nearest(v.co)
        cls.append((n, t))
    for v, (n, t) in zip(body_me.vertices, cls):
        p = v.co.copy()
        if n in ("hips", "spine", "chest") or (n == "neck" and p.z < 1.44):
            p.x *= widen(p.z)
            # bust
            if p.y < 0:
                p.y -= 0.024 * gauss(abs(p.x) - 0.048, 0.034) * gauss(p.z - 1.245, 0.042)
                p.z += 0.006 * gauss(abs(p.x) - 0.048, 0.034) * gauss(p.z - 1.23, 0.03)
            # flatter front-back at the waist, a gentle back curve
            p.y *= 1 - 0.1 * gauss(p.z - 1.05, 0.07)
            if p.y > 0:
                p.y += 0.008 * gauss(p.z - 1.3, 0.07) - 0.006 * gauss(p.z - 1.06, 0.05)
        if n in ("hips",) or (n.startswith("thigh") and p.z > 0.72):
            # seat and hips
            if p.y > 0:
                p.y += 0.026 * gauss(abs(p.x) - 0.072, 0.05) * gauss(p.z - 0.86, 0.06)
            p.x += math.copysign(0.012, p.x) * gauss(p.z - 0.86, 0.06) * smoothstep(0.03, 0.12, abs(p.x))
        if n.startswith("thigh"):
            p.x += math.copysign(0.008, p.x) * gauss(p.z - 0.74, 0.08) * smoothstep(0.08, 0.14, abs(p.x))
        if n.startswith("shin") and p.y > 0:
            p.y += 0.01 * gauss(p.z - 0.36, 0.06)
        if n.startswith("hand"):
            # flatten the palm across its normal
            s = 1 if p.x > 0 else -1
            a, b = segs[n]
            ad = (b - a).normalized()
            pn = (Vector((-s, 0, 0)) - ad * ad.dot(Vector((-s, 0, 0)))).normalized()
            q = a + ad * (p - a).dot(ad)
            off = p - q
            off -= pn * off.dot(pn) * 0.38
            if t < 0.55:
                p = q + off
        if n.startswith("upper_arm") and t < 0.25:
            # deltoid roundness
            pass
        v.co = p

    mats = [Ms["skin"], Ms["shirt"], Ms["jeans"]]
    for m in mats:
        body_me.materials.append(m)
    for poly in body_me.polygons:
        c = poly.center
        n, t = nearest(c)
        z = c.z
        if n.startswith("upper_arm"):
            idx = 1 if t < 0.42 else 0
        elif n.startswith("forearm") or n.startswith("hand"):
            idx = 0
        elif n == "chest":
            # scoop neckline: lower in front
            neck_z = 1.418 if c.y < 0 else 1.45
            neck_z -= 0.02 * gauss(c.x, 0.05) * (1 if c.y < 0 else 0)
            idx = 0 if z > neck_z else 1
        elif n in ("neck", "head"):
            idx = 0 if z > 1.41 - (0.02 * gauss(c.x, 0.05) if c.y < 0 else 0) else 1
        elif n == "spine":
            idx = 1
        elif n == "hips":
            idx = 1 if z > 1.0 else 2
        elif n.startswith("thigh"):
            idx = 2
        elif n.startswith("shin"):
            idx = 2 if z > 0.14 else 0
        else:
            idx = 0
        poly.material_index = idx
        poly.use_smooth = True
    uvl = body_me.uv_layers.new(name="UV")
    for poly in body_me.polygons:
        for li in poly.loop_indices:
            co = body_me.vertices[body_me.loops[li].vertex_index].co
            uvl.data[li].uv = (math.atan2(co.x, -co.y) * 0.12 + co.x * 1.5, co.z * 2.2)
    ob = bpy.data.objects.new("Body", body_me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ clothes & props
def build_clothes(Ms):
    b = Builder("Clothes")
    for s, side in ((1, "L"), (-1, "R")):
        x = ANK.x * s
        b.cur_group = f"shin.{side}"
        b.lathe((x, 0.006, 0.13), [(0.041, 0), (0.044, 0.01), (0.044, 0.03), (0.04, 0.036)], Ms["cuff"], seg=20,
                close_bottom=False)
        b.cur_group = f"foot.{side}"
        b.rbox((x, -0.04, 0.055), (0.088, 0.245, 0.072), 0.034, Ms["shoe"], cuts=6, puff=0.004)
        b.rbox((x, -0.04, 0.016), (0.096, 0.256, 0.032), 0.014, Ms["sole"], cuts=5)
        b.rbox((x, 0.01, 0.092), (0.074, 0.09, 0.06), 0.028, Ms["shoe"], cuts=4)
        for k in range(4):
            b.box((x, -0.056 - k * 0.02, 0.093 - k * 0.007), (0.04, 0.006, 0.005), Ms["lace"], rot=(0.35, 0, 0))
        b.cyl((x, -0.155, 0.04), 0.028, 0.046, Ms["sole"], seg=14, rot=(math.pi / 2, 0, 0), r2=0.032)
    b.cur_group = "hips"
    b.lathe((0, 0.006, 0.99), [(0.121, 0), (0.121, 0.028)], Ms["belt"], seg=48, close_bottom=False,
            rot=None)
    b.box((0, -0.09, 1.004), (0.03, 0.008, 0.022), Ms["gold"])
    b.cur_group = None
    ob = b.finish()
    # belt is round; scale it to the body's elliptical waist
    for v in ob.data.vertices:
        if 0.985 < v.co.z < 1.022 and abs(v.co.x) > 0.001 and abs(v.co.y + 0.09) > 0.008:
            v.co.x *= 1.0
            v.co.y = 0.006 + (v.co.y - 0.006) * 0.8
    return ob


def build_props(Ms):
    wr = mirror(WR, -1)
    old = Vector((-0.237, 0, 0.89))
    q = Vector((-0.022, 0, -0.22)).rotation_difference(mirror(WR, -1) - mirror(EL, -1))

    def P(p):
        return wr + q @ (Vector(p) - old)
    b = Builder("Props")
    b.cur_group = "prop_book"
    bx, by, bz = -0.12, -0.06, 0.8
    for sgn in (-1, 1):
        b.box(P((bx + sgn * 0.055, by, bz)), (0.11, 0.008, 0.15), Ms["book"], rot=(0, 0, -0.25 * sgn))
        b.box(P((bx + sgn * 0.052, by - 0.008, bz)), (0.1, 0.006, 0.14), Ms["page"], rot=(0, 0, -0.25 * sgn))
    b.cur_group = "prop_food"
    b.sphere(P((-0.23, -0.05, 0.79)), (0.035, 0.035, 0.033), Ms["apple"], seg=12, rings=8)
    b.cyl(P((-0.23, -0.05, 0.83)), 0.004, 0.02, Ms["belt"], seg=6)
    b.cur_group = "prop_can"
    b.cyl(P((-0.24, -0.02, 0.69)), 0.06, 0.13, Ms["can"], seg=16)
    b.tube([P((-0.24, -0.06, 0.66)), P((-0.24, -0.14, 0.72)), P((-0.24, -0.18, 0.76))], 0.01, Ms["can"], seg=8)
    b.tube([P((-0.24, 0.02, 0.76)), P((-0.24, 0.0, 0.83)), P((-0.24, -0.02, 0.76))], 0.006, Ms["can"], seg=6)
    b.cur_group = None
    return b.finish()


# ------------------------------------------------------------------ head helpers
def _cap(b, E, r, phi0, phi1, a0, a1, m, n_phi=8, n_a=16, uv_band=False):
    """Sphere-cap patch around eye centre E. phi from top (0) to bottom (180), az 0 = front (-y)."""
    rows = []
    for i in range(n_phi + 1):
        ph = math.radians(phi0 + (phi1 - phi0) * i / n_phi)
        row = []
        for j in range(n_a + 1):
            az = math.radians(a0 + (a1 - a0) * j / n_a)
            d = Vector((math.sin(ph) * math.sin(az), -math.sin(ph) * math.cos(az), math.cos(ph)))
            row.append(b.bm.verts.new(E + d * r))
        rows.append(row)
    faces = []
    for i in range(n_phi):
        for j in range(n_a):
            faces.append(b.bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1])))
    b.bm.normal_update()
    for f in faces:
        if f.normal.dot(f.calc_center_median() - E) < 0:
            f.normal_flip()
    verts = [v for row in rows for v in row]
    b._finish_prim(verts, m, True, "world", 0.1)
    return verts


def ribbon(b, pts, normals, widths, thick, m, seg=8, uv_u=(0.0, 1.0)):
    """A flattened tube (hair lock / brow) with UVs: u around, v along (0 root .. 1 tip)."""
    n = len(pts)
    rings = []
    prev_side = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        nr = normals[i]
        side = t.cross(nr).normalized()
        if prev_side is not None and side.dot(prev_side) < 0:
            side = -side
        prev_side = side
        up = side.cross(t).normalized()
        if up.dot(nr) < 0:
            up = -up
        ring = []
        for k in range(seg + 1):
            a = 2 * math.pi * k / seg
            ring.append(b.bm.verts.new(p + side * math.cos(a) * widths[i] + up * math.sin(a) * thick[i]))
        rings.append(ring)
    faces = []
    mi = b._mi(m)
    for i in range(n - 1):
        for k in range(seg):
            f = b.bm.faces.new((rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]))
            f.material_index = mi
            f.smooth = True
            for l, (kk, ii) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                uu = abs(kk / seg * 2 - 1)  # fold so both faces of the lock read the same
                l[b.uv].uv = (uv_u[0] + (uv_u[1] - uv_u[0]) * uu, 1 - ii / (n - 1))
            faces.append(f)
    # merge the seam column (k=0 and k=seg are the same position)
    verts = [v for r in rings for v in r]
    bmesh.ops.remove_doubles(b.bm, verts=verts, dist=1e-7)
    verts = [v for v in verts if v.is_valid]
    if b.cur_group:
        b.groups.setdefault(b.cur_group, []).extend(verts)
    return verts


# ------------------------------------------------------------------ head
def build_head(Ms):
    b = Builder("Head")
    b.cur_group = "skull"
    fs = b.sphere(HC, HR, Ms["face"], seg=128, rings=72, uv="sphere")
    skull = list({v for f in fs for v in f.verts})
    for v in skull:
        p = v.co - HC
        x, y, z = p.x, p.y, p.z
        dz = -z / HR[2]
        x *= jaw_k(z)
        # lower face comes forward a little and the back of the jaw tucks in toward the neck
        if dz > 0:
            if y < 0:
                y *= 1 + 0.06 * dz
            else:
                y *= 1 - 0.5 * smoothstep(0.35, 1.0, dz)
        # fuller back of the skull, slightly flatter face
        if y > 0:
            y *= 1.08 + 0.05 * max(0.0, -dz)
        front = max(0.0, -y / HR[1])
        if y < 0:
            y *= 1 - 0.06 * gauss(z - 0.02, 0.05) * gauss(x, 0.05)
        # cheekbones
        for s in (1, -1):
            y -= 0.005 * gauss(x - s * 0.044, 0.018) * gauss(z + 0.014, 0.017) * front
            x += s * 0.003 * gauss(x - s * 0.06, 0.02) * gauss(z + 0.012, 0.02)
        # brow ridge and forehead
        y -= 0.0035 * gauss(z - 0.022, 0.01) * gauss(abs(x) - 0.03, 0.025) * front
        # temples in
        x *= 1 - 0.035 * gauss(z - 0.03, 0.035) * (1 - front)
        # nose: bridge, tip, wings
        nose = 0.0
        nose += 0.0085 * gauss(x, 0.0068) * smoothstep(0.014, -0.004, z) * smoothstep(-0.05, -0.03, z)
        nose += 0.0105 * gauss(math.hypot(x, (z + 0.038) * 1.15), 0.0078)
        for s in (1, -1):
            nose += 0.004 * gauss(math.hypot(x - s * 0.01, z + 0.0445), 0.0052)
        y -= nose * front ** 2
        y += 0.0012 * gauss(x, 0.004) * gauss(z + 0.054, 0.004) * front   # philtrum groove
        # lips
        mz = MOUTH_Z
        lipw = gauss(x, MOUTH_W * 0.8)
        y -= 0.0046 * lipw * gauss(z - (mz + 0.0045), 0.004) * front
        y -= 0.0056 * lipw * gauss(z - (mz - 0.0062), 0.0045) * front
        for s in (1, -1):
            y += 0.0025 * gauss(math.hypot(x - s * MOUTH_W, z - mz), 0.0045) * front
        y += 0.002 * gauss(x, 0.02) * gauss(z - (mz - 0.016), 0.006) * front    # under-lip dip
        y -= 0.005 * gauss(x, 0.016) * gauss(z + 0.1, 0.011) * front             # chin
        # eye sockets
        for s in (1, -1):
            y += 0.0055 * gauss(math.hypot((x - s * EYE_X) / 1.35, z - EYE_Z), 0.013) * front
        v.co = HC + Vector((x, y, z))
    # carve the eye openings down to the eyeball
    for v in skull:
        for s in (1, -1):
            E = EYE_C[s]
            dx, dzz = v.co.x - E.x, v.co.z - E.z
            # almond: a bit taller toward the inner corner, outer corner tilted up
            tilt = dzz - 0.12 * dx * s
            e = (dx / 0.0162) ** 2 + (tilt / 0.0108) ** 2
            if e < 2.0 and v.co.y < E.y:
                inner = E.y - math.sqrt(max((EYE_R * 1.02) ** 2 - dx * dx - dzz * dzz, 0.0))
                tgt = inner + 0.0012
                t = smoothstep(2.0, 0.95, e)
                if v.co.y < tgt:
                    v.co.y = v.co.y * (1 - t) + tgt * t
    # mouth slit
    b.bm.normal_update()
    ring_z = HC.z + MOUTH_Z
    slit = []
    for e in b.bm.edges:
        a, c = e.verts
        if all(abs(q.co.z - ring_z) < 0.0015 and q.co.y < HC.y - 0.04 and abs(q.co.x) < MOUTH_W * 0.97
               for q in (a, c)):
            slit.append(e)
    print("mouth slit edges:", len(slit))
    res = bmesh.ops.split_edges(b.bm, edges=slit)
    seam = set()
    for e in res["edges"]:
        seam.update(e.verts)
    for v in list(seam):
        if not v.is_valid:
            continue
        below = all(f.calc_center_median().z < ring_z for f in v.link_faces)
        above = all(f.calc_center_median().z > ring_z for f in v.link_faces)
        if below:
            v.co.z -= 0.0005
            v.co.y += 0.0004
        elif above:
            v.co.z += 0.0003
    sk = set(b.groups["skull"]) | {v for v in seam if v.is_valid}
    b.groups["skull"] = [v for v in sk if v.is_valid]

    # mouth interior, only seen when the mouth opens
    my = head_front_y(0, MOUTH_Z) + HC.y
    b.cur_group = "mouth"
    b.sphere((0, my + 0.024, HC.z + MOUTH_Z - 0.004), (0.021, 0.015, 0.012), Ms["mouth"], seg=16, rings=10)
    b.cur_group = "teeth_up"
    b.sphere((0, my + 0.0085, HC.z + MOUTH_Z + 0.0032), (0.0175, 0.0055, 0.004), Ms["teeth"], seg=16, rings=6)
    b.cur_group = "jaw_in"
    b.sphere((0, my + 0.0095, HC.z + MOUTH_Z - 0.0042), (0.0165, 0.005, 0.0034), Ms["teeth"], seg=16, rings=6)
    b.sphere((0, my + 0.015, HC.z + MOUTH_Z - 0.011), (0.015, 0.01, 0.005), Ms["tongue"], seg=12, rings=6)

    # eyes, lids, lashes, brows, ears
    for s, side in ((1, "L"), (-1, "R")):
        E = EYE_C[s]
        b.cur_group = f"eye_{side}"
        b.sphere(E, (EYE_R, EYE_R, EYE_R), Ms["eye"], seg=24, rings=16, uv="sphere")
        b.cur_group = f"lidU_{side}"
        _cap(b, E, EYE_R * 1.08, -45, 62, -128, 128, Ms["face_lid"], n_phi=12, n_a=24)
        _cap(b, E, EYE_R * 1.13, 53, 63, -92, 96, Ms["lash"], n_phi=2, n_a=18)
        # outer flick of the lash line
        o = E + Vector((s * EYE_R * 0.98, -EYE_R * 0.32, EYE_R * 0.36))
        b.tube([o, o + Vector((s * 0.004, 0.001, 0.0022)), o + Vector((s * 0.0065, 0.0025, 0.0042))],
               0.0011, Ms["lash"], seg=5, r_end=0.0003)
        b.cur_group = f"lidL_{side}"
        _cap(b, E, EYE_R * 1.07, 123, 200, -120, 120, Ms["face_lid"], n_phi=7, n_a=20)
        _cap(b, E, EYE_R * 1.1, 122, 126, -70, 80, Ms["lash_low"], n_phi=1, n_a=14)
        b.cur_group = f"brow_{side}"
        pts, nrm, wid, thk = [], [], [], []
        for k in range(9):
            t = k / 8
            x = s * (0.011 + 0.046 * t)
            z = EYE_Z + 0.019 + 0.0065 * math.sin(math.pi * min(1.0, t * 1.25)) - 0.004 * t
            y = head_front_y(x, z) - 0.0035 - 0.0015 * gauss(abs(x) - 0.03, 0.02)
            p = HC + Vector((x, y, z))
            pts.append(p)
            nrm.append((p - HC).normalized())
            wid.append(0.003 * (1 - 0.6 * t) + 0.0006)
            thk.append(0.0009)
        ribbon(b, pts, nrm, wid, thk, Ms["brow"], seg=6)
        b.cur_group = f"ear_{side}"
        ear_c = HC + Vector((s * 0.074, 0.016, -0.012))
        b.sphere(ear_c, (0.009, 0.017, 0.026), Ms["skin"], seg=14, rings=10, rot=(0.1, 0, -0.35 * s))
        b.sphere(ear_c + Vector((s * 0.004, -0.002, 0.0)), (0.005, 0.011, 0.017), Ms["skin_shade"], seg=12, rings=8,
                 rot=(0.1, 0, -0.35 * s))
        b.sphere(HC + Vector((s * 0.077, 0.006, -0.04)), (0.0035, 0.0035, 0.0035), Ms["gold"], seg=8, rings=6)

    # tears (collapsed into the eyes until 'Cry')
    b.cur_group = "tears"
    for s in (1, -1):
        pts, nrm, wid, thk = [], [], [], []
        for k in range(9):
            t = k / 8
            x = s * (EYE_X + 0.006 - 0.006 * t)
            z = EYE_Z - 0.012 - 0.05 * t
            y = head_front_y(x / jaw_k(z), z) - 0.0042 - 0.004 * gauss(abs(x) - 0.044, 0.018) * gauss(z + 0.014, 0.017)
            p = HC + Vector((x, y, z))
            pts.append(p)
            nrm.append((p - HC).normalized())
            wid.append(0.0011 + 0.001 * t)
            thk.append(0.0009)
        ribbon(b, pts, nrm, wid, thk, Ms["tear"], seg=6)

    build_hair(b, Ms)
    b.cur_group = None
    return b.finish()


# ------------------------------------------------------------------ hair
def hair_surf(th, ph, off=0.0):
    """Surface around the skull. th: 0 = front, +pi/2 = left. ph: latitude; below 0 the
    hair falls straight down to a jaw-length bob."""
    rx, ry, rz = HR[0] * 1.13, HR[1] * 1.09, HR[2] * 1.07
    cy = HC.y + 0.006
    if ph >= 0:
        p = Vector((rx * math.cos(ph) * math.sin(th), -ry * math.cos(ph) * math.cos(th), rz * math.sin(ph)))
        n = Vector((p.x / rx ** 2, p.y / ry ** 2, p.z / rz ** 2)).normalized()
        p *= 1.0 + 0.09 * math.sin(ph) * max(0.0, math.cos(ph * 1.2)) + 0.03 * max(0.0, math.cos(ph)) * max(0.0, math.cos(th))  # volume on top
    else:
        t = ph / (-math.pi / 4)
        flare = 1.0 + 0.07 * t + 0.2 * t ** 2.5
        p = Vector((rx * math.sin(th) * flare, -ry * math.cos(th) * flare, -0.145 * t))
        n = Vector((math.sin(th), -math.cos(th), 0.1)).normalized()
    return Vector((HC.x, cy, HC.z)) + p + n * off, n


def fringe_line(th):
    k = min(1.0, max(0.0, (th + 0.8) / 1.0))
    return math.radians(18 + 16 * k)


def build_hair(b, Ms):
    b.cur_group = "hair"
    nt, nph = 72, 36
    verts = {}
    for i in range(nt):
        th = -math.pi + 2 * math.pi * i / nt
        for j in range(nph + 1):
            ph = -math.pi / 4 + 0.75 * math.pi * j / nph
            verts[(i, j)] = b.bm.verts.new(hair_surf(th, ph)[0])
    for i in range(nt):
        for j in range(nph):
            th = -math.pi + 2 * math.pi * (i + 0.5) / nt
            ph = -math.pi / 4 + 0.75 * math.pi * (j + 0.5) / nph
            if abs(th) < math.radians(66) and ph < fringe_line(th) - math.radians(3):
                continue
            i2 = (i + 1) % nt
            b.bm.faces.new((verts[(i, j)], verts[(i2, j)], verts[(i2, j + 1)], verts[(i, j + 1)]))
    live = [v for v in verts.values() if v.link_faces]
    for v in verts.values():
        if not v.link_faces:
            b.bm.verts.remove(v)
    b.bm.normal_update()
    for f in {f for v in live for f in v.link_faces}:
        c = f.calc_center_median()
        if f.normal.dot(c - Vector((HC.x, HC.y, c.z if c.z < HC.z else HC.z))) < 0:
            f.normal_flip()
    b._finish_prim(live, Ms["hair_base"], True, "world", 0.2)

    part_th = math.radians(24)
    mats = [Ms["hair_a"], Ms["hair_b"], Ms["hair_a"], Ms["hair_c"]]

    def lock(th0, ph0, th1, ph1, width, off0=0.003, off1=0.008, n=16, curl=0.0, wave=0.0, thick=0.0045, waveo=0.004):
        pts, nrm, wid, thk = [], [], [], []
        phase = RND.uniform(0, 6.28)
        for k in range(n):
            t = k / (n - 1)
            e = t * t * (3 - 2 * t)
            th = th0 + (th1 - th0) * (0.3 * t + 0.7 * e) + wave * math.sin(t * 7 + phase) * t
            ph = ph0 + (ph1 - ph0) * t
            off = off0 + (off1 - off0) * math.sin(math.pi * min(1.0, t * 1.2)) + curl * t ** 3 + waveo * math.sin(t * 9.4 + phase) * smoothstep(0.25, 0.6, t)
            p, nn = hair_surf(th, ph, off)
            pts.append(p)
            nrm.append(nn)
            taper = 1.0 if t < 0.7 else 1.0 - 0.75 * ((t - 0.7) / 0.3) ** 1.5
            root = 0.05 + 0.95 * smoothstep(0.0, 0.16, t)
            if k == n - 1:
                taper = 0.04
            wid.append(width * (0.55 + 0.45 * math.sin(math.pi * min(1.0, 0.15 + t))) * taper * root)
            thk.append(thick * (0.6 + 0.4 * taper) * root)
        ribbon(b, pts, nrm, wid, thk, RND.choice(mats), seg=8)

    # side and back locks from the part to a soft jaw-length bob
    count = 30
    for k in range(count):
        th_end = math.radians(66) + (2 * math.pi - math.radians(132)) * (k + RND.uniform(-0.35, 0.35)) / (count - 1)
        if th_end > math.pi:
            th_end -= 2 * math.pi
        side = 1 if math.sin(th_end) > 0 else -1
        th_start = part_th + side * RND.uniform(0.02, 0.1)
        ph_end = math.radians(-45) + RND.uniform(0, 0.07) + (0.06 if abs(th_end) > 2.6 else 0)
        lock(th_start, math.radians(84), th_end, ph_end, RND.uniform(0.022, 0.03), off1=0.012,
             curl=0.008, wave=0.05, thick=0.006)
    # a second, shorter layer over the crown for volume
    for k in range(18):
        th_end = math.radians(70) + (2 * math.pi - math.radians(140)) * (k + RND.uniform(-0.4, 0.4)) / 17
        if th_end > math.pi:
            th_end -= 2 * math.pi
        side = 1 if math.sin(th_end) > 0 else -1
        lock(part_th + side * 0.05, math.radians(86), th_end, math.radians(-10) + RND.uniform(-0.15, 0.15),
             RND.uniform(0.018, 0.024), off0=0.006, off1=0.016, n=12, wave=0.04)
    # fringe swept across the forehead, away from the part
    for k in range(8):
        t = k / 7
        th_end = math.radians(-70) + math.radians(118) * t
        ph_end = fringe_line(th_end) - math.radians(7) + math.radians(4) * math.sin(t * 9)
        lock(part_th - 0.03, math.radians(80), th_end, ph_end, 0.019 + 0.006 * (1 - abs(t - 0.35)),
             off0=0.006, off1=0.011, curl=0.003, n=14)
    # cover the top-front beside the part
    for k in range(5):
        th = part_th + 0.12 + (math.radians(62) - part_th - 0.12) * k / 4
        lock(part_th + 0.01, math.radians(86), th, math.radians(22 + 4 * k), 0.024, off0=0.006, off1=0.012,
             n=12, thick=0.0055, waveo=0.0)
    # face-framing pieces in front of the ears
    for s in (1, -1):
        for k in range(3):
            th = s * math.radians(64 + k * 8)
            lock(part_th + (0.05 if s > 0 else -0.3), math.radians(70), th, math.radians(-38 - k * 3), 0.013,
                 off1=0.009, wave=0.06)


# ------------------------------------------------------------------ shape keys
def _rot_about(p, E, axis, deg):
    q = Quaternion(axis, math.radians(deg))
    return E + q @ (p - E)


def add_shape_keys(ob):
    me = ob.data
    names = {g.index: g.name for g in ob.vertex_groups}
    members = {n: [] for n in names.values()}
    for v in me.vertices:
        for g in v.groups:
            members[names[g.group]].append(v.index)
    base = [v.co.copy() for v in me.vertices]

    tear_target = {}
    for i in members.get("tears", []):
        tear_target[i] = base[i].copy()
        s = 1 if base[i].x > 0 else -1
        base[i] = EYE_C[s] + (base[i] - EYE_C[s]).normalized() * EYE_R * 0.3
        me.vertices[i].co = base[i]

    ob.shape_key_add(name="Basis", from_mix=False)
    X = Vector((1, 0, 0))

    def key(name, fn):
        sk = ob.shape_key_add(name=name, from_mix=False)
        for i, p in fn():
            sk.data[i].co = p

    def lids(up_deg, low_deg):
        for side, s in (("L", 1), ("R", -1)):
            for i in members.get(f"lidU_{side}", []):
                yield i, _rot_about(base[i], EYE_C[s], X, up_deg)
            for i in members.get(f"lidL_{side}", []):
                yield i, _rot_about(base[i], EYE_C[s], X, low_deg)

    def skull_disp(fn):
        for i in members.get("skull", []):
            d = fn(base[i] - HC)
            if d.length_squared > 1e-12:
                yield i, base[i] + d

    def corner_w(r, sx):
        return gauss(math.hypot(r.x - sx * MOUTH_W, r.z - MOUTH_Z), 0.012)

    def brows(fn):
        for side, s in (("L", 1), ("R", -1)):
            for i in members.get(f"brow_{side}", []):
                p = base[i]
                t = max(0.0, min(1.0, (abs(p.x) - 0.011) / 0.046))
                yield i, p + fn(t, s)

    def front(r):
        return max(0.0, -r.y / HR[1])

    def blink():
        yield from lids(58, -6)

    def smile():
        def d(r):
            out = Vector()
            for sx in (1, -1):
                out += Vector((sx * 0.0042, 0.0045, 0.0085)) * corner_w(r, sx)
                out += Vector((0, -0.003, 0.0045)) * gauss(r.x - sx * 0.04, 0.016) * gauss(r.z + 0.03, 0.014)
            out += Vector((0, 0, 0.0012)) * gauss(r.x, 0.02) * gauss(r.z - MOUTH_Z, 0.004)
            return out * front(r)
        yield from skull_disp(d)
        yield from lids(9, -19)
        yield from brows(lambda t, s: Vector((0, 0, 0.0012)))

    def sad():
        def d(r):
            out = Vector()
            for sx in (1, -1):
                out += Vector((-sx * 0.0008, 0.0015, -0.0045)) * corner_w(r, sx)
            out += Vector((0, -0.0012, 0.001)) * gauss(r.x, 0.009) * gauss(r.z - MOUTH_Z + 0.007, 0.005)
            return out * front(r)
        yield from skull_disp(d)
        yield from lids(13, -3)
        yield from brows(lambda t, s: Vector((-s * 0.0012 * (1 - t), 0, 0.0065 * (1 - t) - 0.0018 * t)))

    def angry():
        def d(r):
            out = Vector()
            for sx in (1, -1):
                out += Vector((sx * 0.0008, 0.0012, -0.002)) * corner_w(r, sx)
                out += Vector((0, -0.0016, 0.0012)) * gauss(r.x - sx * 0.01, 0.007) * gauss(r.z + 0.04, 0.006)
            return out * front(r)
        yield from skull_disp(d)
        yield from lids(19, -8)
        yield from brows(lambda t, s: Vector((-s * 0.0035 * (1 - t), -0.0015 * (1 - t), -0.0055 * (1 - t) + 0.002 * t)))

    def mouth_open():
        def d(r):
            if r.y > 0.01:
                return Vector()
            fr = smoothstep(0.01, -0.06, r.y)
            inside = smoothstep(MOUTH_W * 1.25, MOUTH_W * 0.6, abs(r.x))
            if r.z > MOUTH_Z:
                # upper lip lifts a touch inside the mouth
                return Vector((0, 0, 0.002)) * inside * gauss(r.z - MOUTH_Z, 0.007) * fr
            wz = max(smoothstep(MOUTH_Z, MOUTH_Z - 0.016, r.z), inside)
            wx = gauss(r.x, 0.05)
            return Vector((0, 0.0025, -0.013)) * wz * wx * fr
        yield from skull_disp(d)
        for g in ("jaw_in",):
            for i in members.get(g, []):
                yield i, base[i] + Vector((0, 0.002, -0.012))

    def brows_up():
        yield from brows(lambda t, s: Vector((0, 0.0004, 0.0065 - 0.0015 * t)))
        yield from skull_disp(lambda r: Vector((0, 0, 0.0025)) * gauss(r.z - 0.035, 0.016) * front(r))

    def eyes_wide():
        yield from lids(-12, 6)

    def cry():
        yield from tear_target.items()

    for name, fn in (("Blink", blink), ("Smile", smile), ("Sad", sad), ("Angry", angry),
                     ("MouthOpen", mouth_open), ("BrowsUp", brows_up), ("EyesWide", eyes_wide), ("Cry", cry)):
        key(name, fn)
    return [k.name for k in me.shape_keys.key_blocks]


def materials():
    return {
        "skin": mat("Skin", SKIN, 0.62),
        "skin_shade": mat("SkinShade", SKIN_SHADE, 0.7),
        "face": mat("FaceSkin", "#ffffff", 0.6, tex="skin_face.png"),
        "face_lid": mat("Eyelid", "#bd8262", 0.66),
        "eye": mat("EyeBrown", "#ffffff", 0.15, tex="eye_brown.png"),
        "lash": mat("Lashes", "#1b1311", 0.8),
        "lash_low": mat("LashesLow", "#6e4436", 0.8),
        "brow": mat("Brows", "#3a2117", 0.85),
        "mouth": mat("MouthInside", "#3e1716", 0.95),
        "teeth": mat("Teeth", "#efe8dc", 0.4),
        "tongue": mat("Tongue", "#a8505a", 0.6),
        "tear": mat("Tears", "#e8f6ff", 0.02, emit="#d8efff", emit_strength=0.6),
        "hair_base": mat("HairBase", "#3a2016", 0.75),
        "hair_a": mat("HairA", "#ffffff", 0.55, tex="hair_lock.png"),
        "hair_b": mat("HairB", "#e6d2c4", 0.55, tex="hair_lock.png"),
        "hair_c": mat("HairC", "#ffe6d0", 0.55, tex="hair_lock.png"),
        "gold": mat("Gold", "#d8b060", 0.3, metal=1.0),
        "shirt": mat("Shirt", "#ffffff", 0.95, tex="tee_cream.png"),
        "jeans": mat("Jeans", "#ffffff", 0.9, tex="denim.png"),
        "cuff": mat("JeansCuff", "#8aa5c4", 0.9),
        "shoe": mat("Canvas", "#f2efe8", 0.85),
        "sole": mat("Sole", "#e7dccb", 0.8),
        "lace": mat("Lace", "#3d3a40", 0.8),
        "belt": mat("Belt", "#5a3a28", 0.6),
        "book": mat("PropBook", "#3f6e8c", 0.8),
        "page": mat("PropPage", "#f4efe4", 0.9),
        "apple": mat("PropApple", "#c8443a", 0.4),
        "can": mat("PropCan", "#8fb6a3", 0.4, metal=0.3),
    }
