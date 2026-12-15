"""Character v3 ("Juniper") built on the MakeHuman base mesh (CC0, art/makehuman/).

One skinned mesh "Body" holds: body with painted-on clothes (inflated where clothed),
eyes, lashes, teeth, tongue, shoes, hair and tears. Shape keys:
  face:   Blink Smile Sad Angry MouthOpen BrowsUp EyesWide Cry
  body:   Heavy Thin Muscular Shoulders Bust Belly Hips Bottom Arms Legs Neck LegLength (body editor)
Texture: art/textures/juniper_body.png, painted in 3D and baked to the MakeHuman UVs.
"""
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from PIL import Image, ImageFilter

from blender_kit import mat
import mh_load

RND = random.Random(21)

SHAPE = {
    "macrodetails_caucasian-female-young.target": 0.34,
    "macrodetails_african-female-young.target": 0.33,
    "macrodetails_asian-female-young.target": 0.33,
    "macrodetails_universal-female-young-averagemuscle-minweight.target": 0.3,
    "macrodetails_height_female-young-averagemuscle-averageweight-maxheight.target": 0.11,
    "macrodetails_proportions_female-young-averagemuscle-averageweight-idealproportions.target": 1.0,
    # softer, slightly stylised face
    "eyes_l-eye-scale-incr.target": 0.6, "eyes_r-eye-scale-incr.target": 0.6,
    "eyes_l-eye-height2-incr.target": 0.15, "eyes_r-eye-height2-incr.target": 0.15,
    "nose_nose-scale-horiz-decr.target": 0.35, "nose_nose-scale-vert-decr.target": 0.25,
    "nose_nose-scale-depth-decr.target": 0.25, "nose_nose-point-width-decr.target": 0.4,
    "nose_nose-nostrils-width-decr.target": 0.3,
    "mouth_mouth-upperlip-volume-incr.target": 0.3, "mouth_mouth-lowerlip-volume-incr.target": 0.35,
    "chin_chin-width-decr.target": 0.3, "chin_chin-prominent-decr.target": 0.2,
    "head_head-oval.target": 0.6,
    "cheek_l-cheek-volume-incr.target": 0.1, "cheek_r-cheek-volume-incr.target": 0.1,
    "neck_neck-scale-horiz-decr.target": 0.25,
}
def _pair(names, w=0.5, wd=None):
    """One key per slider: half the "incr" target minus half the "decr" target, so the game
    can run it from -1 to 1."""
    out = {}
    for n in names:
        out[n + "-incr.target"] = w
        out[n + "-decr.target"] = -(w if wd is None else wd)
    return out


_BREAST = "breast_female-young-averagemuscle-averageweight-%scup-averagefirmness.target"
SLIDERS = {
    "Heavy": {"macrodetails_universal-female-young-averagemuscle-maxweight.target": 1.0,
              "macrodetails_universal-female-young-averagemuscle-minweight.target": -0.3},
    "Thin": {"macrodetails_universal-female-young-averagemuscle-minweight.target": 0.7},
    "Muscular": {"macrodetails_universal-female-young-maxmuscle-averageweight.target": 0.8},
    "Shoulders": _pair(["torso_torso-vshape"]),
    "Bust": {_BREAST % "max": 0.5, _BREAST % "min": -0.5},
    "Belly": _pair(["stomach_stomach-pregnant"], 0.35, 0.5),
    "Hips": _pair(["hip_hip-scale-horiz"]),
    "Bottom": _pair(["buttocks_buttocks-volume"]),
    "Arms": _pair([f"armslegs_{s}-{p}-fat" for s in "lr" for p in ("upperarm", "lowerarm")]),
    "Legs": _pair([f"armslegs_{s}-{p}-fat" for s in "lr" for p in ("upperleg", "lowerleg")]),
    "Neck": _pair(["neck_neck-scale-vert"], 0.25),
}
LEG_LENGTH = 0.06     # the "LegLength" key makes the legs this much longer (fraction)

SKIN = np.array((214, 158, 124), float)
SKIN_SHADE = np.array((186, 122, 94), float)
INK = np.array((58, 36, 30), float)


def gauss(d, s):
    return np.exp(-(np.asarray(d) / s) ** 2)


def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def fsstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _softmin(a, b, k=0.03):
    """min(a, b) with a rounded corner k wide."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1 - h)


def _arm_joint(name):
    return any(t in name for t in ("shoulder", "elbow", "hand", "finger", "clavicle", "scapula"))


# ------------------------------------------------------------------ base shape
class MH:
    def __init__(self):
        self.V0, self.VT, self.F = mh_load.load_obj()
        n = len(self.V0)
        T = self.V0.copy()
        for k, w in SHAPE.items():
            T += mh_load.target_delta(n, k, w)
        self.B = mh_load.to_blender(T)
        self.body_idx = sorted({v for vs, ts in self.F["body"] for v in vs})
        self.ground = self.B[self.body_idx, 2].min()
        self.B[:, 2] -= self.ground
        self.slider_delta = {}
        for name, parts in SLIDERS.items():
            d = np.zeros((n, 3))
            for k, w in parts.items():
                d += mh_load.target_delta(n, k, w)
            D = mh_load.to_blender(d)
            self.slider_delta[name] = D
        self.J = {g[6:]: self.group_center(g) for g in self.F if g.startswith("joint-")}
        # where each joint goes under each slider, so the game can move the bones with the skin
        self.slider_joint = {}
        for name, D in self.slider_delta.items():
            self.slider_joint[name] = {g[6:]: D[self.group_verts(g)].mean(0) for g in self.F if g.startswith("joint-")}
        zh = self.J["l-upper-leg"].z
        self.slider_joint["LegLength"] = {
            k: np.array((0.0, 0.0, LEG_LENGTH * (zh if _arm_joint(k) else _softmin(c.z, zh))))
            for k, c in self.J.items()}

    def group_verts(self, g):
        return sorted({v for vs, ts in self.F[g] for v in vs})

    def group_center(self, g):
        return Vector(self.B[self.group_verts(g)].mean(0))


M = MH()
J = M.J
EYE = {1: J["l-eye"], -1: J["r-eye"]}
EYE_R = float(np.linalg.norm(M.B[M.group_verts("helper-l-eye")] - np.array(EYE[1]), axis=1).max()) * 0.99
TEETH_UP = M.B[M.group_verts("helper-upper-teeth")]
LIP_Z = float(TEETH_UP[:, 2].min()) - 0.0012
MOUTH_W = 0.0235
_BB = M.B[M.body_idx]
FRONT_Y = float(_BB[(np.abs(_BB[:, 0]) < 0.03) & (np.abs(_BB[:, 2] - LIP_Z) < 0.02)][:, 1].min())


FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def _bone_list():
    B = [
        ("root", (0, 0, 0), (0, 0, 0.15), None),
        ("hips", J["pelvis"], J["spine-3"], "root"),
        ("spine", J["spine-3"], J["spine-2"], "hips"),
        ("chest", J["spine-2"], J["spine-1"], "spine"),
        ("upper_chest", J["spine-1"], J["neck"], "chest"),
        ("neck", J["neck"], J["head"], "upper_chest"),
        ("head", J["head"], J["head-2"], "neck"),
        # jaw: hinges near the ear, points down to the chin
        ("jaw", Vector((0.0, J["head"].y + 0.012, LIP_Z + 0.035)), Vector((0.0, FRONT_Y + 0.012, LIP_Z - 0.048)), "head"),
    ]
    for side, p, sx in (("L", "l", 1), ("R", "r", -1)):
        e = J[f"{p}-eye"]
        # eyelids pivot at the eye centre, pointing forward
        B.append((f"lid_up.{side}", e, e + Vector((0, -0.03, 0.004)), "head"))
        B.append((f"lid_low.{side}", e, e + Vector((0, -0.03, -0.004)), "head"))
    for s, side, p in ((1, "L", "l"), (-1, "R", "r")):
        B += [
            (f"shoulder.{side}", J[f"{p}-clavicle"], J[f"{p}-shoulder"], "upper_chest"),
            (f"upper_arm.{side}", J[f"{p}-shoulder"], J[f"{p}-elbow"], f"shoulder.{side}"),
            (f"forearm.{side}", J[f"{p}-elbow"], J[f"{p}-hand"], f"upper_arm.{side}"),
            (f"hand.{side}", J[f"{p}-hand"], J[f"{p}-finger-3-1"], f"forearm.{side}"),
            # twist helpers: share the wrist's turn along the forearm, and cancel some of the
            # upper arm's turn near the shoulder, so the skin doesn't wring like a candy wrapper
            (f"forearm_twist.{side}", J[f"{p}-elbow"].lerp(J[f"{p}-hand"], 0.5), J[f"{p}-hand"], f"forearm.{side}"),
            (f"upper_arm_twist.{side}", J[f"{p}-shoulder"], J[f"{p}-shoulder"].lerp(J[f"{p}-elbow"], 0.5), f"upper_arm.{side}"),
            (f"thigh.{side}", J[f"{p}-upper-leg"], J[f"{p}-knee"], "hips"),
            (f"shin.{side}", J[f"{p}-knee"], J[f"{p}-ankle"], f"thigh.{side}"),
            (f"foot.{side}", J[f"{p}-ankle"], J[f"{p}-toe-3-1"], f"shin.{side}"),
            (f"toe.{side}", J[f"{p}-toe-3-1"], J[f"{p}-foot-2"], f"foot.{side}"),
        ]
        for fi, fname in enumerate(FINGERS, start=1):
            js = [J[f"{p}-finger-{fi}-{k}"] for k in range(1, 5)]
            par = f"hand.{side}"
            for k in range(3):
                h, t = js[k], js[k + 1]
                n = f"{fname}_{k + 1}.{side}"
                B.append((n, h, t, par))
                par = n
    wr = J["r-hand"]
    B += [
        ("prop_food", wr, wr + Vector((0, -0.06, -0.01)), "hand.R"),
    ]
    # the watering can: a free bone posed straight in body space; the stream hangs off it
    B += [("can", Vector((0, 0, 0)), Vector((0, 0, 0.3)), None),
          ("can_water", Vector((0, 0, 0)), Vector((0, 0, 0.3)), "can")]
    # the record and its sleeve (record player): free bones too
    B += [("rec", Vector((0, 0, 0)), Vector((0, 0, 0.3)), None),
          ("sleeve", Vector((0, 0, 0)), Vector((0, 0, 0.3)), None)]
    # her coffee mug (desk): a free bone too
    B += [("mug", Vector((0, 0, 0)), Vector((0, 0, 0.2)), None)]
    # the book she reads: a free bone posed straight in body space, with the front cover and the
    # loose page (three segments, so it curls as it turns) hinged on its spine
    import book_model as BM
    B += [("book", Vector((0, 0, 0)), Vector((0, 0, BM.H)), None),
          ("book_cover.L", Vector((0, 0, 0)), Vector((0, 0, BM.H)), "book")]
    par = "book"
    for k in range(BM.SEGS):
        x = BM.W * k / BM.SEGS
        n = f"book_page.{k + 1}"
        B.append((n, Vector((x, -BM.PAGE_EPS, 0)), Vector((x, -BM.PAGE_EPS, BM.H)), par))
        par = n
    return [(n, tuple(h), tuple(t), p) for n, h, t, p in B]


BONES = _bone_list()
_ua = J["l-elbow"] - J["l-shoulder"]
ARM_ANG = math.degrees(math.atan2(_ua.x, -_ua.z))
ARM_FWD = math.degrees(math.atan2(-_ua.y, -_ua.z))
ARM_OUT = 12 - ARM_ANG


# ------------------------------------------------------------------ classification
HELPER_BONES = ("jaw", "lid_", "forearm_twist", "upper_arm_twist")
SEGS = {n: (np.array(h), np.array(t)) for n, h, t, p in BONES
        if not n.startswith(("prop", "book", "can", "rec", "sleeve", "mug")) and n != "root" and not n.startswith(HELPER_BONES)}
SEG_NAMES = list(SEGS)


def nearest_bone(P):
    """P (N,3) -> (index into SEG_NAMES, t along bone, distance)."""
    best = np.full(len(P), 1e9)
    bi = np.zeros(len(P), int)
    bt = np.zeros(len(P))
    for i, n in enumerate(SEG_NAMES):
        a, b = SEGS[n]
        ab = b - a
        t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
        d = np.linalg.norm(a + t[:, None] * ab - P, axis=1)
        m = d < best
        best[m], bi[m], bt[m] = d[m], i, t[m]
    return bi, bt, best


Z_WAIST = J["spine-3"].z - 0.01
Z_NECK = J["neck"].z + 0.005
Z_HEM = J["l-ankle"].z + 0.05
SLEEVE_T = 0.42
TEE_HEM = Z_WAIST - 0.035


PUFF_T = 0.5
Z_JACKET = 0.905


def zones(P, bi, bt):
    """0 skin, 1 tee, 2 jeans, 3 sock."""
    names = np.array(SEG_NAMES)[bi]
    z = P[:, 2]
    out = np.zeros(len(P), int)
    torso = np.isin(names, ["hips", "spine", "chest", "upper_chest", "neck"]) | np.char.startswith(names, "shoulder")
    neckline = Z_NECK - np.where(P[:, 1] < 0, 0.045 * gauss(P[:, 0], 0.06) + 0.01, 0.0)
    tee = (torso & (z < neckline) & (z >= Z_WAIST)) | (np.char.startswith(names, "upper_arm") & (bt < SLEEVE_T))
    jeans = (torso & (z < Z_WAIST)) | np.char.startswith(names, "thigh") | (np.char.startswith(names, "shin") & (z > Z_HEM))
    sock = (np.char.startswith(names, "shin") | np.char.startswith(names, "foot") | np.char.startswith(names, "toe")) & (z <= Z_HEM)
    out[tee] = 1
    out[jeans] = 2
    out[sock] = 3
    return out


def garment_masks(P, bi, bt):
    """Where each switchable garment sits on the bare body (same test for texels and vertices)."""
    names = np.array(SEG_NAMES)[bi]
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    zn = zones(P, bi, bt)
    torso = np.isin(names, ["hips", "spine", "chest", "upper_chest", "neck"]) | np.char.startswith(names, "shoulder")
    uarm = np.char.startswith(names, "upper_arm")
    farm = np.char.startswith(names, "forearm")
    ax = np.abs(x)
    # puff-sleeve top: square neckline in front, low scoop at the back, tucked in at the waist
    sq = Z_NECK - 0.02 - 0.072 * sstep(0.098, 0.084, ax)
    top = np.where(y < 0.0, sq, Z_NECK - 0.035 - 0.02 * gauss(x, 0.05))
    puff = (torso & (z < top) & (z >= Z_WAIST - 0.02)) | (uarm & (bt < PUFF_T))
    # jacket: open front, collar stand at the back, hem below the waist, long sleeves
    open_w = 0.036 + 0.05 * sstep(Z_NECK - 0.24, Z_NECK - 0.02, z)
    collar = Z_NECK + 0.012 + 0.02 * sstep(-0.02, 0.03, y)
    jacket = (torso & (z < collar) & (z > Z_JACKET) & ~((y < 0.0) & (ax < open_w))) | uarm | (farm & (bt < 0.9))
    neckline = Z_NECK - np.where(y < 0, 0.045 * gauss(x, 0.06) + 0.01, 0.0)
    tee = (torso & (z < neckline) & (z >= TEE_HEM)) | (uarm & (bt < SLEEVE_T))
    return {"tee": tee, "jeans": zn == 2, "puff": puff, "jacket": jacket, "zn": zn}


# ------------------------------------------------------------------ texture painting
def _noise(shape, cells, seed):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (cells, cells))
    im = Image.fromarray(((n * 30) + 128).clip(0, 255).astype(np.uint8)).resize(shape[::-1], Image.BICUBIC)
    return (np.array(im, float) - 128) / 30


def rasterize(verts, uvs, faces, size, attr=None):
    """Returns per-texel 3D position and normal for the body UV layout."""
    H = W = size
    pos = np.zeros((H, W, 3))
    nor = np.zeros((H, W, 3))
    cov = np.zeros((H, W), bool)
    att = np.ones((H, W))
    attr = np.ones(len(verts)) if attr is None else attr
    vn = np.zeros_like(verts)
    for vs, ts in faces:
        p = verts[vs]
        n = np.cross(p[1] - p[0], p[2] - p[0]) + (np.cross(p[2] - p[0], p[3] - p[0]) if len(vs) == 4 else 0)
        vn[vs] += n
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    for vs, ts in faces:
        tris = [(0, 1, 2)] + ([(0, 2, 3)] if len(vs) == 4 else [])
        for a, b, c in tris:
            uv = np.array([uvs[ts[a]], uvs[ts[b]], uvs[ts[c]]]) * [W, H]
            uv[:, 1] = H - uv[:, 1]
            x0, y0 = np.floor(uv.min(0)).astype(int) - 1
            x1, y1 = np.ceil(uv.max(0)).astype(int) + 1
            x0, y0 = max(x0, 0), max(y0, 0)
            x1, y1 = min(x1, W - 1), min(y1, H - 1)
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = (uv[1, 1] - uv[2, 1]) * (uv[0, 0] - uv[2, 0]) + (uv[2, 0] - uv[1, 0]) * (uv[0, 1] - uv[2, 1])
            if abs(d) < 1e-12:
                continue
            l0 = ((uv[1, 1] - uv[2, 1]) * (xs - uv[2, 0]) + (uv[2, 0] - uv[1, 0]) * (ys - uv[2, 1])) / d
            l1 = ((uv[2, 1] - uv[0, 1]) * (xs - uv[2, 0]) + (uv[0, 0] - uv[2, 0]) * (ys - uv[2, 1])) / d
            l2 = 1 - l0 - l1
            m = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
            if not m.any():
                continue
            P = (l0[m, None] * verts[vs[a]] + l1[m, None] * verts[vs[b]] + l2[m, None] * verts[vs[c]])
            N = (l0[m, None] * vn[vs[a]] + l1[m, None] * vn[vs[b]] + l2[m, None] * vn[vs[c]])
            yy = (ys[m] - 0.5).astype(int)
            xx = (xs[m] - 0.5).astype(int)
            pos[yy, xx] = P
            att[yy, xx] = l0[m] * attr[vs[a]] + l1[m] * attr[vs[b]] + l2[m] * attr[vs[c]]
            nor[yy, xx] = N
            cov[yy, xx] = True
    return pos, nor, cov, att


_RAST = {}


def _around(P, bone):
    """Angle around a bone's axis and distance from it, per point."""
    a, b = SEGS[bone]
    ax = (b - a) / np.linalg.norm(b - a)
    ref = np.cross(ax, (0.0, 1.0, 0.0))
    ref /= np.linalg.norm(ref) + 1e-12
    ref2 = np.cross(ax, ref)
    d = P - a
    d = d - (d @ ax)[:, None] * ax
    return np.arctan2(d @ ref2, d @ ref), np.linalg.norm(d, axis=1)


def paint_body(tex_dir, verts, uvs, faces, size=2048, ao=None, variant="clothes", fname="juniper_body.png"):
    """variant: base (bare skin and underwear), clothes (tee, jeans, socks), puff (puff-sleeve top), jacket."""
    key = (id(verts), size)
    if key not in _RAST:
        _RAST[key] = rasterize(verts, uvs, faces, size, ao)
    pos, nor, cov, att = _RAST[key]
    idx = np.nonzero(cov)
    P = pos[idx]
    N = nor[idx]
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    bi, bt, bd = nearest_bone(P)
    gm = garment_masks(P, bi, bt)
    zn = gm["zn"].copy()
    names0 = np.array(SEG_NAMES)[bi]
    torso0 = np.isin(names0, ["hips", "spine", "chest", "upper_chest", "neck"]) | np.char.startswith(names0, "shoulder")
    bra_lo = J["spine-1"].z - 0.045
    bra_hi = bra_lo + np.where(y < 0, 0.082 - 0.028 * gauss(x, 0.012), 0.036)
    brief_lo = J["pelvis"].z - 0.075 + 0.055 * sstep(0.03, 0.11, np.abs(x))
    brief_hi = Z_WAIST - 0.035
    if variant == "base":
        bra = ~np.char.startswith(names0, "upper_arm") & (z > bra_lo) & (z < bra_hi) & (z < Z_NECK - 0.05)
        briefs = (zn == 2) & (z > brief_lo) & (z < brief_hi)
        zn = np.where(zn == 3, 3, 0)
        zn[bra | briefs] = 6
    elif variant == "tee":
        zn = np.where(gm["tee"], 1, 0)
    elif variant == "jeans":
        zn = np.where(gm["jeans"], 2, 0)
    elif variant == "puff":
        zn = np.where(gm["puff"], 4, 0)
    elif variant == "jacket":
        zn = np.where(gm["jacket"], 5, 0)
    # garments are cut out of their texture: alpha is the garment, so the hem falls exactly on its ink line
    garment_code = {"tee": 1, "jeans": 2, "puff": 4, "jacket": 5}.get(variant)
    names = np.array(SEG_NAMES)[bi]
    col = np.zeros((len(P), 3))
    nz = _noise((size, size), 48, 1)[idx]
    nz2 = _noise((size, size), 200, 2)[idx]

    # --- skin
    skin = SKIN + nz[:, None] * 1.2 + nz2[:, None] * 0.8
    warm = np.array((222, 132, 112), float)
    # pink on knees, elbows, knuckles, cheeks, nose, ears
    pink = np.zeros(len(P))
    for p in ("l", "r"):
        pink += 0.5 * gauss(np.linalg.norm(P - np.array(J[f"{p}-elbow"]), axis=1), 0.03)
        pink += 0.6 * gauss(np.linalg.norm(P - np.array(J[f"{p}-hand"]) + 0.0, axis=1) - 0.05, 0.03)
    col[:] = skin
    col = col * (1 - 0.45 * pink[:, None]) + warm * (0.45 * pink[:, None])

    # --- face
    face = (z > J["neck"].z + 0.05) & (y < EYE[1].y + 0.03) & (N[:, 1] < 0.2)
    E = {s: np.array(EYE[s]) for s in (1, -1)}
    ez = EYE[1].z

    def mix(mask, c, a):
        a = np.clip(a, 0, 1) * mask
        col[:] = col * (1 - a[:, None]) + np.asarray(c, float) * a[:, None]

    for s in (1, -1):
        dx = x - E[s][0]
        dz = z - ez
        # blush
        mix(face, warm, 0.55 * gauss(np.hypot(x - s * 0.036, z - (ez - 0.032)), 0.017))
        # socket shade
        mix(face, SKIN_SHADE, 0.35 * gauss(np.hypot(dx / 1.3, dz - 0.004), 0.013))
        d3 = np.linalg.norm(P - E[s], axis=1)
        front = y < E[s][1] + 0.002
        # upper liner and lower lash line where the lid meets the eye
        liner = front & (d3 < EYE_R + 0.0022) & (dz > 0.0015 - 0.18 * np.abs(dx))
        mix(liner, INK, 0.95)
        lower = front & (d3 < EYE_R + 0.0016) & (dz < -0.0015)
        mix(lower, (150, 96, 82), 0.3)
        # outer wing
        wing = gauss(np.hypot(s * dx - (EYE_R + 0.002 + 0.002), dz - 0.002 - 0.35 * (s * dx - EYE_R)), 0.0012)
        mix(face & (s * dx > EYE_R) & (s * dx < EYE_R + 0.007), INK, 0.9 * wing)
        # crease
        ell = np.hypot(dx / 0.0175, (dz - 0.002) / 0.0115)
        mix(face & (dz > 0.004) & front, (150, 92, 76), 0.55 * gauss(ell - 1.0, 0.07))
        # brow: painted strokes
        bx = s * x
        t = np.clip((bx - 0.011) / 0.045, 0, 1)
        bz = ez + 0.0185 + 0.0068 * np.sin(np.pi * np.minimum(1.0, t * 1.15)) - 0.0025 * t
        width = 0.0027 * (1 - 0.6 * t) + 0.0007
        inb = (bx > 0.009) & (bx < 0.058)
        dist = np.abs(z - bz)
        strokes = 1.0
        mix(face & inb, (66, 38, 28), np.clip((1.15 - dist / width) * 3.0, 0, 1) * strokes * sstep(0.0, 0.004, bx - 0.009)
            * sstep(0.0, 0.003, 0.058 - bx))
    # nose: nostrils and soft side shade
    nose_tip_z = ez - 0.045
    for s in (1, -1):
        nos = gauss(np.hypot(x - s * 0.0072, z - (nose_tip_z - 0.0055)), 0.0024)
        mix(face & (N[:, 2] < 0.3), (110, 58, 48), 0.85 * nos)
        mix(face, SKIN_SHADE, 0.3 * gauss(np.abs(x - s * 0.0105), 0.0035) * sstep(ez - 0.01, ez - 0.04, z)
            * sstep(nose_tip_z - 0.01, nose_tip_z, z))
    # lips
    W = MOUTH_W
    u = np.clip(np.abs(x) / W, 0, 1.0)
    inmouth = face & (np.abs(x) < W) & (y < FRONT_Y + 0.04)
    up_top = LIP_Z + 0.0068 * (1 - u ** 2) ** 0.85 + 0.0012 * np.exp(-((u - 0.32) / 0.2) ** 2) - 0.0006 * np.exp(-(u / 0.12) ** 2)
    lo_bot = LIP_Z - 0.0092 * (1 - u ** 2) ** 0.7
    upper = inmouth & (z > LIP_Z) & (z < up_top)
    lower = inmouth & (z <= LIP_Z) & (z > lo_bot)
    mix(upper, (182, 88, 84), 0.92)
    mix(lower, (196, 104, 96), 0.92)
    mix(lower, (226, 150, 136), 0.5 * gauss(np.hypot(x / 2.2, z - (LIP_Z - 0.0045)), 0.0022))
    mix(inmouth, (92, 40, 38), gauss(z - LIP_Z, 0.0006) * 0.9)
    # freckles
    for _ in range(26):
        fx = RND.uniform(-0.045, 0.045)
        if abs(fx) < 0.006:
            continue
        fz = ez - RND.uniform(0.012, 0.04)
        r = RND.uniform(0.0005, 0.0008)
        mix(face, (170, 108, 80), 0.3 * gauss(np.hypot(x - fx, z - fz), r))

    # scalp under the hair, with a soft painted hairline
    rel = P - np.array(HC)
    rr = np.linalg.norm(rel, axis=1)
    headm = (rr < 0.17) & (z > J["neck"].z + 0.02)
    if headm.any():
        th = np.arctan2(rel[:, 0], -rel[:, 1])
        ph = np.arcsin(np.clip(rel[:, 2] / np.maximum(rr, 1e-6), -1, 1))
        hl = np.vectorize(hairline_lat)(th)
        k = sstep(-0.05, 0.03, ph - hl)
        mix(headm, (66, 38, 26), k)
        wisp = np.clip(np.sin(th * 260 + np.sin(th * 37) * 2) * 0.5 + 0.5, 0, 1) ** 3
        mix(headm, (88, 52, 36), 0.6 * wisp * sstep(-0.07, -0.01, ph - hl) * sstep(0.03, -0.01, ph - hl))

    # --- tee
    tee = zn == 1
    tee_col = np.array((236, 226, 206), float) + nz[:, None] * 1.5
    col[tee] = tee_col[tee]
    # painted folds on the tee: soft diagonal strokes
    # (folds are drawn later as ink strokes with flat shadow shapes)
    # under-bust and side shade
    mix(tee, (206, 194, 176), 0.5 * gauss(z - (J["spine-1"].z - 0.03), 0.02) * (y < 0))
    # neckline and sleeve hems: ink lines + band
    nl = Z_NECK - np.where(y < 0, 0.045 * gauss(x, 0.06) + 0.01, 0.0)
    mix(tee, INK, 0.9 * gauss(z - (nl - 0.0015), 0.0011))
    mix(tee, (214, 202, 182), 0.8 * ((z > nl - 0.009) & (z < nl - 0.002)))
    mix(tee, INK, 0.5 * gauss(z - (nl - 0.0095), 0.0008))
    arm = np.char.startswith(names, "upper_arm")
    L = float(np.linalg.norm(SEGS["upper_arm.L"][1] - SEGS["upper_arm.L"][0]))
    mix(tee & arm, INK, 0.9 * gauss((bt - SLEEVE_T) * L, 0.0012))
    mix(tee & arm, (212, 200, 180), 0.7 * (((SLEEVE_T - bt) * L) < 0.012) * (((SLEEVE_T - bt) * L) > 0.003))
    mix(tee & arm, INK, 0.45 * gauss((bt - SLEEVE_T) * L + 0.012, 0.0007))
    # hem of the untucked tee
    mix(tee & ~arm, INK, 0.9 * gauss(z - (TEE_HEM + 0.0013), 0.0011))
    mix(tee & ~arm, INK, 0.45 * gauss(z - (TEE_HEM + 0.011), 0.0007))
    # side seams
    for s in (1, -1):
        side = np.arctan2(x, y)
        mix(tee & ~arm, INK, 0.35 * gauss(side - s * math.pi / 2 * 1.02, 0.02))
    # little embroidered sun on the chest (original motif)
    cx, cz = 0.045, J["spine-1"].z + 0.06
    r = np.hypot(x - cx, z - cz)
    mix(tee & (y < 0), (222, 132, 74), sstep(0.0062, 0.0052, r))
    ang = np.arctan2(z - cz, x - cx)
    rays = (np.abs(np.sin(ang * 6)) < 0.25) & (r > 0.0075) & (r < 0.0115)
    mix(tee & (y < 0), (218, 168, 70), rays.astype(float))

    # --- jeans
    jeans = zn == 2
    denim = np.array((112, 140, 176), float) + nz[:, None] * 2.5 + nz2[:, None] * 1.5
    # diagonal twill texture
    tw = np.sin((x + z) * 2600 + nz2) * 1.8
    denim += tw[:, None]
    col[jeans] = denim[jeans]
    # fades on thighs front and knees, whiskers at the hip
    for p in ("l", "r"):
        k = np.array(J[f"{p}-knee"])
        mix(jeans & (y < k[1] + 0.02), (150, 176, 206), 0.45 * gauss(np.hypot(z - (k[2] + 0.16), 0), 0.12))
        mix(jeans, (88, 112, 148), 0.5 * gauss(np.linalg.norm(P - k - np.array((0, 0.05, 0.0)), axis=1), 0.04))
    # waistband, fly, pockets, side seams, hem
    mix(jeans, INK, 0.9 * gauss(z - (Z_WAIST - 0.0015), 0.0012))
    mix(jeans, INK, 0.7 * gauss(z - (Z_WAIST - 0.036), 0.001))
    mix(jeans & (z > Z_WAIST - 0.035), (96, 122, 160), 0.6)
    mix(jeans & (y < 0) & (z < Z_WAIST - 0.036) & (z > J["pelvis"].z - 0.04), INK,
        0.7 * gauss(x - 0.012 - 0.01 * sstep(J["pelvis"].z, J["pelvis"].z - 0.04, z), 0.0011))
    for s in (1, -1):
        # front pocket curve
        pz = Z_WAIST - 0.036
        pc = np.hypot((s * x - 0.105) / 0.055, (z - pz) / 0.07)
        mix(jeans & (y < 0) & (z < pz) & (s * x > 0.05), INK, 0.75 * gauss(pc - 1.0, 0.035))
        # back pocket
        bp = (np.abs(s * x - 0.07) < 0.04) & (z < Z_WAIST - 0.045) & (z > Z_WAIST - 0.15) & (y > 0.02)
        edge = np.minimum.reduce([np.abs(np.abs(s * x - 0.07) - 0.04), np.abs(z - (Z_WAIST - 0.045)),
                                  np.abs(z - (Z_WAIST - 0.15))])
        mix(bp, INK, 0.7 * gauss(edge, 0.0012))
        # outer leg seam
        leg = np.char.startswith(names, "thigh") | np.char.startswith(names, "shin")
        lx = np.where(leg, x - np.array([SEGS["thigh.L"][0][0] if v > 0 else SEGS["thigh.R"][0][0] for v in x]), 0)
        side = np.arctan2(lx, y - 0.0)
        mix(jeans & leg & (s * x > 0), INK, 0.45 * gauss(side - s * math.pi / 2, 0.06))
    mix(jeans, INK, 0.9 * gauss(z - (Z_HEM + 0.0015), 0.0012))
    mix(jeans & (z < Z_HEM + 0.03), (98, 128, 168), 0.5)
    mix(jeans, INK, 0.55 * gauss(z - (Z_HEM + 0.03), 0.0008))

    # --- socks
    col[zn == 3] = (np.array((236, 230, 220), float) + nz[:, None] * 4)[zn == 3]

    # --- underwear (only seen with nothing on)
    und = zn == 6
    col[und] = (np.array((240, 232, 220), float) + nz[:, None] * 1.5)[und]
    mix(und, INK, 0.8 * (gauss(z - bra_hi + 0.001, 0.0010) + gauss(z - bra_lo - 0.001, 0.0010)) * (z < bra_hi + 0.01))
    mix(und, (222, 210, 196), 0.8 * ((z > bra_lo) & (z < bra_lo + 0.008)))
    mix(und, INK, 0.8 * (gauss(z - brief_hi + 0.001, 0.0010) + gauss(z - brief_lo - 0.001, 0.0010)) * (z < brief_hi + 0.01) * (z < bra_lo))

    # --- puff-sleeve top: dusty rose cotton with a small cream flower print, smocked bodice, gathered sleeves
    pf = zn == 4
    if pf.any():
        rose = np.array((224, 166, 156), float) + nz[:, None] * 1.6 + nz2[:, None] * 1.0
        col[pf] = rose[pf]
        ids = np.nonzero(pf)[0]
        rng = np.random.default_rng(7)
        for c in P[rng.choice(ids, 170, replace=False)]:
            d = np.linalg.norm(P[ids] - c, axis=1)
            near = d < 0.007
            if not near.any():
                continue
            sub = ids[near]
            q = P[sub] - c
            ang = np.arctan2(q[:, 2], q[:, 0] + q[:, 1])
            pet = np.linalg.norm(q, axis=1) < 0.0042 * (0.62 + 0.38 * np.abs(np.cos(ang * 2.5)))
            m = np.zeros(len(P), bool)
            m[sub[pet]] = True
            mix(m, (246, 236, 220), 0.9)
            m2 = np.zeros(len(P), bool)
            m2[sub[np.linalg.norm(q, axis=1) < 0.0013]] = True
            mix(m2, (214, 156, 70), 1.0)
        sq = Z_NECK - 0.02 - 0.072 * sstep(0.098, 0.084, np.abs(x))
        top = np.where(y < 0.0, sq, Z_NECK - 0.035 - 0.02 * gauss(x, 0.05))
        bod = pf & ~np.char.startswith(names0, "upper_arm")
        # neckline binding and ink edge
        mix(bod, (232, 200, 188), 0.85 * ((z > top - 0.009) & (z < top - 0.002)))
        mix(bod, INK, 0.9 * gauss(z - (top - 0.0012), 0.001))
        mix(bod, INK, 0.45 * gauss(z - (top - 0.0095), 0.0007))
        # smocking: wavy shirring rows under the bust
        sm_hi = bra_lo - 0.004
        for k in range(9):
            zr = sm_hi - 0.011 * k
            if zr < Z_WAIST + 0.004:
                break
            wav = zr + 0.0014 * np.sin(np.arctan2(x, -y) * 46)
            mix(bod & (z < sm_hi + 0.004), INK, 0.42 * gauss(z - wav, 0.0007))
            mix(bod & (z < sm_hi + 0.004), (198, 138, 128), 0.35 * gauss(z - wav - 0.003, 0.0016))
        # gathers above the smocking (falling from the neckline)
        gath = np.sin(np.arctan2(x, -y) * 38 + 2 * nz) * 0.5 + 0.5
        mix(bod & (z > sm_hi), (200, 140, 130), 0.3 * gath ** 4 * sstep(sm_hi, sm_hi + 0.03, z) * sstep(top - 0.01, top - 0.04, z))
        # hem tucked in at the waist and side seams
        mix(bod, INK, 0.7 * gauss(z - (Z_WAIST - 0.018), 0.0012))
        for s in (1, -1):
            mix(bod, INK, 0.32 * gauss(np.arctan2(x, y) - s * math.pi / 2 * 1.02, 0.02))
        # sleeves: shoulder seam, gathers at both ends, elastic cuff
        for side in ("L", "R"):
            arm = pf & (names0 == f"upper_arm.{side}")
            if not arm.any():
                continue
            ang, rad = _around(P, f"upper_arm.{side}")
            L = float(np.linalg.norm(SEGS[f"upper_arm.{side}"][1] - SEGS[f"upper_arm.{side}"][0]))
            dc = (PUFF_T - bt) * L
            g = (np.sin(ang * 16 + nz) * 0.5 + 0.5) ** 3
            mix(arm, INK, 0.38 * g * (sstep(0.045, 0.012, dc) + sstep(0.05, 0.015, bt * L)))
            mix(arm, (196, 136, 126), 0.3 * g * sstep(0.06, 0.02, dc))
            mix(arm, (234, 204, 192), 0.85 * ((dc > 0.002) & (dc < 0.011)))
            mix(arm, INK, 0.9 * gauss(dc - 0.0012, 0.0011))
            mix(arm, INK, 0.5 * gauss(dc - 0.0115, 0.0008))
            mix(arm, INK, 0.5 * gauss(bt * L - 0.006, 0.0009))

    # --- jacket: mustard corduroy, open front with lapels, patch pockets, buttons, cuffs
    jk = zn == 5
    if jk.any():
        mus = np.array((200, 150, 72), float) + nz[:, None] * 1.8 + nz2[:, None] * 1.2
        col[jk] = mus[jk]
        # corduroy wales run along each limb and down the body
        wale = np.zeros(len(P))
        for bn in ("spine", "chest", "upper_chest", "hips", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R",
                   "shoulder.L", "shoulder.R"):
            m = jk & (names0 == bn)
            if not m.any() or bn not in SEGS:
                continue
            ang, rad = _around(P[m], bn)
            wale[m] = ang * np.maximum(rad, 0.02)
        stripe = np.sin(wale * 2 * math.pi / 0.0042)
        col[jk] *= (1.0 - 0.07 * sstep(0.2, 0.7, stripe) + 0.03 * sstep(-0.2, -0.8, stripe))[jk, None]
        ax_ = np.abs(x)
        open_w = 0.036 + 0.05 * sstep(Z_NECK - 0.24, Z_NECK - 0.02, z)
        tor = jk & ~np.char.startswith(names0, "upper_arm") & ~np.char.startswith(names0, "forearm")
        fr = tor & (y < 0)
        # lapels: a lighter facing folded back along the opening, tapering down to the top button
        lap_w = 0.045 * sstep(Z_NECK - 0.26, Z_NECK - 0.08, z) * sstep(Z_NECK + 0.02, Z_NECK - 0.05, z)
        lap = fr & (ax_ < open_w + lap_w) & (lap_w > 0.002)
        mix(lap, (214, 168, 92), 0.9)
        mix(fr & (lap_w > 0.002), INK, 0.85 * gauss(ax_ - (open_w + lap_w), 0.0012))
        mix(fr, INK, 0.9 * gauss(ax_ - open_w, 0.0012))
        # collar band at the back
        mix(tor & (y > 0) & (z > Z_NECK - 0.03), (184, 136, 62), 0.7)
        mix(tor & (y > 0), INK, 0.7 * gauss(z - (Z_NECK - 0.03), 0.0011))
        # hem band, centre back seam, back yoke
        mix(tor & (z < Z_JACKET + 0.03), (184, 136, 62), 0.55)
        mix(tor, INK, 0.65 * gauss(z - (Z_JACKET + 0.03), 0.0009))
        mix(tor & (y > 0), INK, 0.5 * gauss(x, 0.0012))
        mix(tor & (y > 0), INK, 0.45 * gauss(z - (Z_NECK - 0.11) + 0.03 * gauss(x, 0.08), 0.0011))
        for s in (1, -1):
            mix(tor, INK, 0.35 * gauss(np.arctan2(x, y) - s * math.pi / 2 * 1.02, 0.02))
            # patch pockets at the hips with a flap
            px, pz = s * 0.10, Z_JACKET + 0.075
            inp = fr & (np.abs(x - px) < 0.035) & (np.abs(z - pz) < 0.035)
            mix(inp, (190, 142, 66), 0.5)
            e = np.minimum(np.abs(np.abs(x - px) - 0.035), np.abs(np.abs(z - pz) - 0.035))
            mix(fr & (np.abs(x - px) < 0.036) & (np.abs(z - pz) < 0.036), INK, 0.8 * gauss(e, 0.0011))
            mix(fr & (np.abs(x - px) < 0.035), INK, 0.6 * gauss(z - (pz + 0.022), 0.0009) * (np.abs(z - pz) < 0.036))
        # buttons down her left front edge
        for k in range(4):
            bz = Z_WAIST + 0.12 - 0.075 * k
            r = np.hypot(x - (open_w + 0.014), z - bz)
            mix(fr & (x > 0), (122, 80, 52), sstep(0.0062, 0.0052, r))
            mix(fr & (x > 0), INK, 0.8 * gauss(r - 0.0058, 0.0006))
            for hx in (-0.0016, 0.0016):
                mix(fr & (x > 0), (70, 44, 30), sstep(0.0011, 0.0007, np.hypot(x - (open_w + 0.014) - hx, z - bz)))
            # buttonholes on the other side
            mix(fr & (x < 0), INK, 0.7 * (gauss(z - bz, 0.0007) * (np.abs(-x - (open_w + 0.014)) < 0.007)))
        # sleeves: shoulder seam, elbow folds, cuffs
        for side in ("L", "R"):
            ua = jk & (names0 == f"upper_arm.{side}")
            mix(ua, INK, 0.55 * gauss(bt * float(np.linalg.norm(SEGS[f"upper_arm.{side}"][1] - SEGS[f"upper_arm.{side}"][0])) - 0.004, 0.0009))
            fa = jk & (names0 == f"forearm.{side}")
            Lf = float(np.linalg.norm(SEGS[f"forearm.{side}"][1] - SEGS[f"forearm.{side}"][0]))
            dc = (0.9 - bt) * Lf
            mix(fa & (dc < 0.035), (184, 136, 62), 0.6)
            mix(fa, INK, 0.65 * gauss(dc - 0.035, 0.0009))
            mix(fa, INK, 0.9 * gauss(dc - 0.0012, 0.0011))
            ang, rad = _around(P, f"forearm.{side}")
            mix(fa, INK, 0.4 * gauss(bt * Lf - 0.03 - 0.006 * np.sin(ang), 0.001) * (np.cos(ang) < 0.2))

    # ---- drawn finish: ink strokes for folds and features, flat shadow shapes in the creases
    _drawn_lines(P, N, zn, names, bt, mix, nz)
    A = att[idx]
    crease = sstep(0.40, 0.46, (1.0 - A) + 0.05 * nz)
    shade_tone = np.where((zn == 0)[:, None], np.array((0.80, 0.64, 0.62)), np.array((0.80, 0.74, 0.78)))
    col = col * (1 - 0.85 * crease[:, None]) + col * shade_tone * (0.85 * crease[:, None])
    stroke = _brush_strokes(size)[idx]
    col *= (1.0 + np.where(zn == 0, 0.006, 0.012) * stroke)[:, None]
    img = np.zeros((size, size, 4))
    img[idx] = np.concatenate([col, 255.0 * ((zn == garment_code) if garment_code else np.ones(len(col)))[:, None]], 1)
    # dilate to fill seams
    filled = cov.copy()
    for _ in range(6):
        sh = []
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh.append((np.roll(img, (dy, dx), (0, 1)), np.roll(filled, (dy, dx), (0, 1))))
        newimg = img.copy()
        newf = filled.copy()
        for im2, f2 in sh:
            m = ~newf & f2
            newimg[m] = im2[m]
            newf |= m
        img, filled = newimg, newf
    out = Image.fromarray(img[..., :3].clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.35))
    if garment_code:
        a = Image.fromarray(img[..., 3].clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
        out = out.convert("RGBA")
        out.putalpha(a)
    out.save(os.path.join(tex_dir, fname))
    return zones


def _poly_dist(X, pts):
    """Distance from 2D points X (n,2) to a polyline, and how far along it (0..1) the nearest point is."""
    pts = np.asarray(pts, float)
    seg = np.diff(pts, axis=0)
    L = np.linalg.norm(seg, axis=1)
    cum = np.concatenate([[0], np.cumsum(L)])
    best = np.full(len(X), 1e9)
    tt = np.zeros(len(X))
    for k in range(len(seg)):
        a = pts[k]
        u = np.clip(((X - a) @ seg[k]) / (seg[k] @ seg[k]), 0, 1)
        d = np.linalg.norm(X - (a + u[:, None] * seg[k]), axis=1)
        m = d < best
        best[m] = d[m]
        tt[m] = (cum[k] + u[m] * L[k]) / cum[-1]
    return best, tt


def _arc(a, b, sag, n=8):
    a, b = np.array(a, float), np.array(b, float)
    t = np.linspace(0, 1, n)
    nrm = np.array((-(b - a)[1], (b - a)[0]))
    nrm /= np.linalg.norm(nrm) + 1e-12
    return a + (b - a) * t[:, None] + nrm * (sag * 4 * t * (1 - t))[:, None]


def _drawn_lines(P, N, zn, names, bt, mix, nz):
    """Ink strokes the way an illustrator would put them in: tapered at both ends, on fold lines,
    the nose, the chin, under the lip, and flat shadow shapes beside the folds."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    front = y < 0.0
    XZ = np.stack([x, z], 1)
    ez = EYE[1].z

    def stroke(mask, pts, w, a=0.85, col=INK, shade=None):
        d, t = _poly_dist(XZ, pts)
        taper = np.sin(np.pi * np.clip(t, 0, 1)) ** 0.6
        wid = w * (0.35 + 0.65 * taper)
        mix(mask, col, a * np.clip(1.5 - d / np.maximum(wid, 1e-6), 0, 1) * (t > 0.0) * (t < 1.0 + 1e-6))
        if shade is not None:
            # flat shadow shape on one side of the fold, hard edged
            side, depth, tone = shade
            pts2 = np.asarray(pts, float)
            nrm = np.array((-(pts2[-1] - pts2[0])[1], (pts2[-1] - pts2[0])[0]))
            nrm /= np.linalg.norm(nrm) + 1e-12
            sgn = ((XZ - pts2[0]) @ nrm) * side > 0
            mix(mask & sgn, tone, 0.55 * (d < depth * taper) * (t > 0.05) * (t < 0.95))

    tee = zn == 1
    jeans = zn == 2
    skin = zn == 0
    face = (z > J["neck"].z + 0.05) & (y < EYE[1].y + 0.03)
    TSH = (212, 200, 182)
    DSH = (92, 118, 156)
    for s in (1, -1):
        # tee: armpit pull folds and the curve under the bust
        stroke(tee & front, _arc((s * 0.150, 1.280), (s * 0.118, 1.250), 0.003 * s), 0.0011, a=0.5, shade=(s, 0.005, TSH))
        stroke(tee & front, _arc((s * 0.150, 1.258), (s * 0.124, 1.236), 0.002 * s), 0.0009, a=0.4)
        stroke(tee & front, _arc((s * 0.035, 1.198), (s * 0.122, 1.212), -0.008), 0.0012, a=0.6, shade=(-1, 0.007, TSH))
        # side bunching where the tee meets the waistband
        for k, dz in enumerate((0.022, 0.04)):
            stroke(tee & front, _arc((s * (0.09 + 0.01 * k), Z_WAIST + dz), (s * (0.125 - 0.004 * k), Z_WAIST + dz + 0.012), 0.003),
                   0.001, a=0.6)
        # back: shoulder-blade folds
        stroke(tee & ~front, _arc((s * 0.03, 1.30), (s * 0.11, 1.27), 0.006), 0.0011, a=0.55)
        # jeans: hip whiskers, knee folds behind, stacked hem
        stroke(jeans & front, _arc((s * 0.05, Z_WAIST - 0.10), (s * 0.11, Z_WAIST - 0.075), 0.004), 0.001, a=0.55)
        stroke(jeans & front, _arc((s * 0.045, Z_WAIST - 0.125), (s * 0.10, Z_WAIST - 0.105), 0.004), 0.0009, a=0.45)
        kx = J[f"{'l' if s == 1 else 'r'}-knee"].x
        kz = J["l-knee"].z
        for dz in (-0.01, 0.015):
            stroke(jeans & ~front, _arc((kx - 0.035, kz + dz), (kx + 0.035, kz + dz + 0.004), 0.006), 0.0011, a=0.6,
                   shade=(-1, 0.006, DSH))
        for k, dz in enumerate((0.05, 0.075, 0.105)):
            stroke(jeans & front, _arc((kx - 0.03 + 0.008 * k, Z_HEM + dz), (kx + 0.028, Z_HEM + dz + 0.006 * s), 0.004),
                   0.001, a=0.55, shade=(-1, 0.005, DSH))
    # face: nose side line on the shadow side, the curve under the nose, chin and lip crease
    nose_tip = ez - 0.045
    stroke(face & skin, [(-0.0055, ez - 0.012), (-0.0068, ez - 0.03), (-0.0085, nose_tip + 0.002)], 0.0007, a=0.45)
    stroke(face & skin, _arc((-0.009, LIP_Z - 0.0155), (0.009, LIP_Z - 0.0155), 0.002), 0.0008, a=0.45)
    stroke(face & skin, _arc((-0.012, LIP_Z - 0.042), (0.012, LIP_Z - 0.042), -0.003), 0.0008, a=0.3)
    # highlights: nose bridge, cheekbones, top of the lower lip, chin
    HL = (246, 214, 190)
    stroke(face & skin, [(0.0015, ez - 0.006), (0.002, ez - 0.032)], 0.0012, a=0.45, col=HL)
    stroke(face & skin, [(-0.004, LIP_Z - 0.032), (0.005, LIP_Z - 0.031)], 0.0015, a=0.3, col=HL)
    # cast shadow under the chin onto the neck: flat shape, hard edge
    chin_z = LIP_Z - 0.056 + 0.42 * np.abs(x)
    under = skin & (y < -0.01) & (z < chin_z) & (z > chin_z - 0.024 - 0.006 * nz) & (z < LIP_Z - 0.04) & (np.abs(x) < 0.07)
    mix(under, (178, 112, 92), 0.6)
    # neck: notch at the base of the throat
    stroke(skin & front & (z > Z_NECK - 0.06), _arc((-0.006, Z_NECK - 0.010), (0.006, Z_NECK - 0.010), -0.003),
           0.0006, a=0.22)


def paint_hair(tex_dir):
    """Painted hair: u across (tiles around the head), v root (0) to tip (1).
    Broad clumps with soft light centres, dark painted separations, a broken sheen band."""
    W, H = 512, 1024
    rng = np.random.default_rng(5)
    v = np.linspace(0, 1, H)[:, None]
    X = np.arange(W)[None, :].astype(float)
    base = np.array((70, 39, 26), float)
    img = np.ones((H, W, 3)) * base
    # clump borders drift and wave along v
    nb = 3
    borders = []
    for k in range(nb):
        x0 = (k + rng.uniform(-0.15, 0.15)) * W / nb
        borders.append(x0 + rng.uniform(-18, 18) * v[:, 0] + 7 * np.sin(v[:, 0] * rng.uniform(3, 6) + rng.uniform(0, 6)))
    B = np.stack(borders, 1)  # H x nb
    # distance to nearest border (wrapping) and position inside the clump
    d = np.min(np.abs(((X[:, :, None] - B[:, None, :]) + W / 2) % W - W / 2), axis=2)
    half = W / nb / 2
    inside = np.clip(d / half, 0, 1)
    light = inside ** 0.8
    img *= (0.82 + 0.24 * light)[..., None]
    # big soft tone variation, like broad brush passes
    lowf = sum(np.sin(2 * np.pi * X / W * k + rng.uniform(0, 6) + v * rng.uniform(1, 4)) / k for k in (1, 2, 3))
    img *= (1.0 + 0.07 * lowf)[..., None]
    # painted strand strokes inside clumps
    acc = np.zeros((H, W))
    for _ in range(110):
        x0 = rng.uniform(0, W)
        xs = x0 + rng.uniform(-14, 14) * v[:, 0] + 4 * np.sin(v[:, 0] * rng.uniform(3, 7) + rng.uniform(0, 6))
        w = rng.uniform(1.5, 4)
        dist = np.abs(((X - xs[:, None]) + W / 2) % W - W / 2)
        fade = np.clip(np.sin(np.pi * np.clip((v[:, 0] - rng.uniform(0.0, 0.4)) / rng.uniform(0.3, 0.7), 0, 1)), 0, 1)[:, None]
        acc += rng.choice((-1, 1)) * rng.uniform(0.4, 1) * np.exp(-(dist / w) ** 2) * fade
    img += acc[..., None] * np.array((14, 10, 7))
    # dark separation lines between clumps (ink-like, painted)
    img *= (1 - 0.3 * np.exp(-(d / 2.5) ** 2) * np.clip(v / 0.08, 0, 1))[..., None]
    # sheen band, broken by the clumps
    sheen = np.exp(-((v - 0.26 - 0.03 * np.sin(X / W * 2 * np.pi * 3)) / 0.06) ** 2) * light
    img += sheen[..., None] * np.array((70, 48, 30))
    # roots darker, tips a touch lighter and warmer
    img *= (0.9 + 0.1 * np.clip(v / 0.2, 0, 1))[..., None]
    img += (np.clip((v - 0.75) / 0.25, 0, 1) * 14)[..., None] * np.array((1.0, 0.7, 0.45))
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)).save(
        os.path.join(tex_dir, "hair_lock.png"))


def _brush_strokes(size, seed=11, n=9000):
    """Short soft dabs of lighter and darker paint, -1..1."""
    from PIL import ImageDraw
    rng = np.random.default_rng(seed)
    im = Image.new("L", (size, size), 128)
    d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y = rng.uniform(0, size, 2)
        ang = rng.normal(0.6, 0.5)
        ln = rng.uniform(10, 34) * size / 2048
        w = int(rng.uniform(3, 7) * size / 2048) + 1
        tone = int(128 + rng.normal(0, 26))
        d.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)], fill=tone, width=w)
    im = im.filter(ImageFilter.GaussianBlur(1.6 * size / 2048))
    return (np.array(im, float) - 128) / 40


def vertex_ao(V, faces, normals, rays=20, dist=0.12):
    bvh = BVHTree.FromPolygons([tuple(p) for p in V], faces)
    rng = np.random.default_rng(4)
    dirs = rng.normal(0, 1, (rays, 3))
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    ao = np.ones(len(V))
    for i, (p, n) in enumerate(zip(V, normals)):
        nv = Vector(n)
        o = Vector(p) + nv * 0.0015
        occ = 0.0
        tot = 0.0
        for dd in dirs:
            d = Vector(dd)
            c = d.dot(nv)
            if c < 0:
                d = -d
                c = -c
            hit = bvh.ray_cast(o, d, dist)
            tot += c
            if hit[0] is not None:
                occ += c * (1.0 - hit[3] / dist) ** 0.5
        ao[i] = 1.0 - occ / max(tot, 1e-6)
    return ao


def paint_eye(tex_dir):
    W, H, S = 512, 256, 4
    im = Image.new("RGB", (W * S, H * S), (238, 230, 222))
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    cx, cy = W * S / 2, H * S / 2
    rr = 30 / 360 * W * S
    ry = 30 / 180 * H * S
    d.ellipse([cx - rr * 1.07, cy - ry * 1.07, cx + rr * 1.07, cy + ry * 1.07], fill=(44, 28, 22))
    d.ellipse([cx - rr, cy - ry, cx + rr, cy + ry], fill=(98, 62, 36))
    for k in range(72):
        a = 2 * math.pi * k / 72
        c = (150, 102, 58) if k % 2 else (124, 82, 46)
        d.line([(cx + math.cos(a) * rr * 0.42, cy + math.sin(a) * ry * 0.42),
                (cx + math.cos(a) * rr * 0.9, cy + math.sin(a) * ry * 0.9)], fill=c, width=S * 2)
    d.ellipse([cx - rr * 0.42, cy - ry * 0.42, cx + rr * 0.42, cy + ry * 0.42], fill=(16, 10, 9))
    im = im.filter(ImageFilter.GaussianBlur(S * 0.7))
    d = ImageDraw.Draw(im)
    hx, hy = cx + rr * 0.34, cy - ry * 0.36
    d.ellipse([hx - rr * 0.16, hy - ry * 0.16, hx + rr * 0.16, hy + ry * 0.16], fill=(255, 255, 255))
    im.resize((W, H), Image.LANCZOS).save(os.path.join(tex_dir, "eye_brown.png"))


# ------------------------------------------------------------------ mesh assembly
class Parts:
    """Collect vertices/faces/uvs/material per face/vertex group into one mesh."""

    def __init__(self):
        self.v, self.f, self.uv, self.mi, self.grp = [], [], [], [], []
        self.tags = {}

    def add(self, verts, faces, uvs, mat_i, group, tag=None):
        base = len(self.v)
        self.v.extend([tuple(p) for p in verts])
        for k, f in enumerate(faces):
            self.f.append([base + i for i in f])
            self.uv.append(uvs[k] if uvs is not None else [(0.5, 0.5)] * len(f))
            self.mi.append(mat_i)
        self.grp.extend([group] * len(verts))
        if tag:
            self.tags.setdefault(tag, []).extend(range(base, base + len(verts)))
        return base


def sphere_uv(p, c):
    d = (Vector(p) - c).normalized()
    return (0.5 + math.atan2(d.x, -d.y) / (2 * math.pi), 0.5 + math.asin(max(-1, min(1, d.z))) / math.pi)


def build(tex_dir, paint=True):
    if paint:
        paint_eye(tex_dir)
        paint_hair(tex_dir)
        paint_hair_cards(tex_dir)
        paint_hair_locks(tex_dir)
    B = M.B.copy()
    body_faces = M.F["body"]
    bidx = M.body_idx
    remap = {v: i for i, v in enumerate(bidx)}
    BV = B[bidx]

    # vertex normals of the body
    vn = np.zeros_like(BV)
    for vs, ts in body_faces:
        p = BV[[remap[v] for v in vs]]
        n = np.cross(p[2] - p[0], p[3 % len(vs)] - p[1]) if len(vs) == 4 else np.cross(p[1] - p[0], p[2] - p[0])
        for v in vs:
            vn[remap[v]] += n
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    bi, bt, bd = nearest_bone(BV)
    zn = zones(BV, bi, bt)
    # clothes: push out along the normal and soften the anatomy underneath
    # bare body: clothes are separate shells now (see wardrobe.py); only the socks hug the feet
    push = np.select([zn == 3], [0.0012], 0.0)
    adj = [[] for _ in range(len(BV))]
    for vs, ts in body_faces:
        r = [remap[v] for v in vs]
        for i in range(len(r)):
            adj[r[i]].append(r[(i + 1) % len(r)])
            adj[r[i]].append(r[i - 1])
    Q = BV + vn * push[:, None]
    cloth = zn > 0
    for it in range(6):
        avg = np.array([Q[a].mean(0) if a else Q[i] for i, a in enumerate(adj)])
        lam = np.zeros(len(zn))
        Q = Q + (avg - Q) * lam[:, None] * cloth[:, None]
    # tuck the feet in so the shoes cover them
    Q_pre = Q.copy()
    Q = tuck_feet(Q)
    BV2 = Q
    if paint:
        uvs = M.VT
        bf = [[remap[v] for v in vs] for vs, ts in body_faces]
        ao = vertex_ao(BV2, bf, vn)
        fl = [(f, ts) for f, (vs, ts) in zip(bf, body_faces)]
        for variant, fname in (("base", "juniper_body.png"), ("tee", "outfit_tee.png"), ("jeans", "outfit_jeans.png"),
                               ("puff", "outfit_puff_top.png"), ("jacket", "outfit_jacket.png")):
            paint_body(tex_dir, BV2, uvs, fl, ao=ao, variant=variant, fname=fname)
            print("painted", fname)

    P = Parts()
    MATS = ["Body", "Eye", "Lash", "Teeth", "Tongue", "Shoe", "Sole", "HairBase", "HairA", "HairB", "HairC", "Tear",
            "MouthInside", "ShoeToe", "ShoeTrim", "Lace", "HairLock"]
    MI = {n: i for i, n in enumerate(MATS)}
    P.add(BV2, [[remap[v] for v in vs] for vs, ts in body_faces],
          [[tuple(M.VT[t]) for t in ts] for vs, ts in body_faces], MI["Body"], None, tag="body")
    P.body_n = len(BV2)
    P.body_nf = len(body_faces)
    P.weight_v = [tuple(q) for q in Q_pre]
    P.body_src = np.array(bidx)
    P.body_vn = vn
    P.body_bi, P.body_bt, P.body_bd = bi, bt, bd

    def add_helper(group, mname, tag, uvfn=None):
        vs_all = M.group_verts(group)
        rm = {v: i for i, v in enumerate(vs_all)}
        faces = [[rm[v] for v in vs] for vs, ts in M.F[group]]
        pts = B[vs_all]
        uvs = [[uvfn(pts[i]) for i in f] for f in faces] if uvfn else None
        base = P.add(pts, faces, uvs, MI[mname], "head", tag=tag)
        P.tags.setdefault("src_" + tag, []).extend(vs_all)
        return base

    for s, p in ((1, "l"), (-1, "r")):
        c = EYE[s]
        add_helper(f"helper-{p}-eye", "Eye", f"eye_{p}", lambda q, c=c: sphere_uv(q, c))
        add_helper(f"helper-{p}-eyelashes-2", "Lash", f"lashU_{p}")
    add_helper("helper-upper-teeth", "Teeth", "teeth_up")
    add_helper("helper-lower-teeth", "Teeth", "teeth_low")
    add_helper("helper-tongue", "Tongue", "tongue")

    # mouth interior: a dark pocket behind the lips
    mc = Vector((0, FRONT_Y + 0.03, LIP_Z - 0.004))
    _sphere(P, mc, (0.022, 0.018, 0.014), MI["MouthInside"], "head", "mouth", 16, 10, inward=True)

    # shoes from the foot shape
    _shoes(P, BV2, zn, vn, MI)

    # hair
    bvh = BVHTree.FromPolygons([tuple(p) for p in BV], [[remap[v] for v in vs] for vs, ts in body_faces])
    P.bvh = bvh
    if os.environ.get("HAIR") == "cards":
        _hair(P, bvh, MI)
    _tears(P, bvh, MI)
    return P, MATS, MI


def _sphere(P, c, r, mi, group, tag, seg=16, rings=10, inward=False):
    verts, faces = [], []
    for i in range(rings + 1):
        ph = math.pi * i / rings
        for j in range(seg):
            th = 2 * math.pi * j / seg
            verts.append(c + Vector((r[0] * math.sin(ph) * math.cos(th), r[1] * math.sin(ph) * math.sin(th),
                                     r[2] * math.cos(ph))))
    for i in range(rings):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            f = [a, a + seg, b + seg, b] if not inward else [a, b, b + seg, a + seg]
            faces.append(f)
    P.add(verts, faces, None, mi, group, tag)


SHOE = {}


def shoe_frame(p):
    """Heel point, forward axis, side axis and length for one foot (p = 'l' or 'r')."""
    if p in SHOE:
        return SHOE[p]
    ank, tip = J[f"{p}-ankle"], J[f"{p}-foot-2"]
    fwd = Vector((tip.x - ank.x, tip.y - ank.y, 0)).normalized()
    s = 1 if p == "l" else -1
    BB = M.B[M.body_idx]
    sel = BB[(BB[:, 2] < ank.z + 0.02) & (np.sign(BB[:, 0]) == s) & (np.abs(BB[:, 0] - ank.x) < 0.1)]
    f2 = np.array((fwd.x, fwd.y, 0.0))
    u = (sel - np.array(ank)) @ f2
    heel = Vector(ank) + fwd * float(u.min() - 0.006)
    heel.z = 0.0
    length = float(u.max() - u.min()) + 0.014
    side = Vector((fwd.y, -fwd.x, 0)) * s  # points to the outside of the foot
    if side.dot(Vector((s, 0, 0))) < 0:
        side = -side
    SHOE[p] = (heel, fwd, side, length)
    return SHOE[p]


SOLE_T = 0.016


def shoe_section(u):
    """Half width, upper height, bottom lift, outward shift and squareness at u (0 heel .. 1 toe)."""
    w = float(np.interp(u, [0, 0.06, 0.2, 0.45, 0.66, 0.8, 0.92, 0.985, 1.0],
                        [0.012, 0.027, 0.031, 0.033, 0.042, 0.041, 0.031, 0.016, 0.004]))
    h = float(np.interp(u, [0, 0.04, 0.18, 0.3, 0.5, 0.68, 0.84, 0.95, 1.0],
                        [0.052, 0.078, 0.086, 0.082, 0.062, 0.046, 0.036, 0.026, 0.016]))
    lift = 0.012 * max(0.0, (u - 0.8) / 0.2) ** 2
    shift = 0.006 * float(np.interp(u, [0, 0.5, 0.7, 1.0], [0, 0.4, 1.0, 0.6]))
    return w, h, lift, shift


def shoe_point(p, u, ang, grow=0.0):
    """Point on the shoe upper. ang 0 = outside, pi/2 = top, pi = inside, -pi/2 = bottom."""
    heel, fwd, side, L = shoe_frame(p)
    w, h, lift, shift = shoe_section(u)
    c = heel + fwd * (u * L) + side * shift
    zb = SOLE_T + lift
    hh = h - SOLE_T
    ca, sa = math.cos(ang), math.sin(ang)
    e = 2.6 if sa > 0 else 6.0       # rounded top, flat bottom
    x = math.copysign(abs(ca) ** (2 / e), ca) * (w + grow)
    y = math.copysign(abs(sa) ** (2 / e), sa)
    z = zb + (hh * 0.5) * (1 + y) + (grow if sa > 0 else -grow * 0.3)
    return c + side * x + Vector((0, 0, z - c.z))


def _shoes(P, BV, zn, vn, MI):
    """Slim canvas sneakers on a proper shoe last: straight, narrow heel, wider ball, toe spring."""
    NU, NA = 30, 24
    for s, p, side in ((1, "l", "L"), (-1, "r", "R")):
        us = [0.5 - 0.5 * math.cos(math.pi * k / (NU - 1)) for k in range(NU)]
        angs = [2 * math.pi * a / NA for a in range(NA)]
        verts = [shoe_point(p, u, a) for u in us for a in angs]
        faces = []
        for i in range(NU - 1):
            for a in range(NA):
                b = (a + 1) % NA
                f = [i * NA + a, i * NA + b, (i + 1) * NA + b, (i + 1) * NA + a]
                faces.append(f if s > 0 else f[::-1])
        heel_c, toe_c = len(verts), len(verts) + 1
        verts.append(sum(verts[:NA], Vector()) / NA)
        verts.append(sum(verts[(NU - 1) * NA:(NU - 1) * NA + NA], Vector()) / NA)
        for a in range(NA):
            b = (a + 1) % NA
            f1 = [heel_c, b, a]
            f2 = [toe_c, (NU - 1) * NA + a, (NU - 1) * NA + b]
            faces += [f1 if s > 0 else f1[::-1], f2 if s > 0 else f2[::-1]]
        toe_faces = [f for f in faces if len(f) == 4 and f[0] // NA >= int(NU * 0.78)
                     and math.sin(angs[f[0] % NA]) > -0.3] + faces[-2 * NA:][1::2]
        tf = set(map(tuple, toe_faces))
        rest = [f for f in faces if tuple(f) not in tf]
        P.add(verts, rest, None, MI["Shoe"], f"foot.{side}", tag=f"shoe_{p}")
        P.add(verts, toe_faces, None, MI["ShoeToe"], f"foot.{side}", tag=f"shoe_{p}")
        # padded collar: follow the top opening around the ankle
        heel, fwd, sd, L = shoe_frame(p)
        ank = J[f"{p}-ankle"]
        col = []
        for k in range(25):
            t = 2 * math.pi * k / 24
            q = Vector(ank) + fwd * (0.012 + 0.052 * math.cos(t) * 0.5) + sd * (0.036 * math.sin(t))
            q -= fwd * 0.026 * (1 - math.cos(t)) * 0.5 * 0
            q.z = 0.074 + 0.008 * math.cos(t)
            col.append(q)
        _ribbon(P, col, [Vector((0, 0, 1))] * len(col), [0.0045] * len(col), [0.004] * len(col),
                MI["ShoeTrim"], seg=6, tag=f"shoe_{p}", group=f"foot.{side}")
        # laces over the instep
        for k in range(4):
            u = 0.36 + 0.07 * k
            c = shoe_point(p, u, math.pi / 2, 0.001)
            w = shoe_section(u)[0] * 0.55
            pts = [shoe_point(p, u, math.pi / 2 + q * 0.75, 0.0015) for q in (-0.7, -0.35, 0, 0.35, 0.7)]
            _ribbon(P, pts, [Vector((0, 0, 1))] * 5, [0.0016] * 5, [0.0012] * 5, MI["Lace"], seg=6,
                    tag=f"shoe_{p}", group=f"foot.{side}")
        # rubber sole with a slightly thicker heel
        NS = 40
        ring = []
        for k in range(NS):
            t = 2 * math.pi * k / NS
            u = 0.5 - 0.5 * math.cos(t)
            ang = 0.0 if math.sin(t) >= 0 else math.pi
            q = shoe_point(p, u, ang, 0.0025)
            ring.append(Vector((q.x, q.y, 0.0)))
        # tidy the order around the outline
        sv = []
        for zl in (0.0, 1.0):
            for k, q in enumerate(ring):
                u = 0.5 - 0.5 * math.cos(2 * math.pi * k / NS)
                lift = shoe_section(u)[2]
                top = SOLE_T + lift + 0.001
                sv.append(Vector((q.x, q.y, (lift * 0.6) if zl == 0 else top)))
        sf = [[a, (a + 1) % NS, NS + (a + 1) % NS, NS + a] for a in range(NS)]
        if s < 0:
            sf = [f[::-1] for f in sf]
        bot, top = list(range(NS))[::-1], list(range(NS, 2 * NS))
        sf += [bot, top] if s > 0 else [bot[::-1], top[::-1]]
        P.add(sv, sf, None, MI["Sole"], f"foot.{side}", tag=f"sole_{p}")


def tuck_feet(Q):
    """Pull the bare foot inside the shoe so no toes poke through."""
    for p in ("l", "r"):
        heel, fwd, side, L = shoe_frame(p)
        ank = J[f"{p}-ankle"]
        s = 1 if p == "l" else -1
        m = (Q[:, 2] < ank.z + 0.012) & (np.sign(Q[:, 0]) == s) & (np.abs(Q[:, 0] - ank.x) < 0.12)
        for i in np.where(m)[0]:
            q = Vector(Q[i])
            d = q - heel
            u = min(max(d.dot(fwd) / L, 0.03), 0.97)
            w, h, lift, shift = shoe_section(u)
            c = heel + fwd * (u * L) + side * shift
            x = (q - c).dot(side)
            zb, zt = SOLE_T + lift + 0.004, h - 0.006
            x = max(-w * 0.8, min(w * 0.8, x))
            z = max(zb, min(zt, q.z))
            Q[i] = tuple(c + side * x + Vector((0, 0, z - c.z)))
    return Q


def _foot_outline(Q, ctr, n):
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        d = np.array((math.cos(a), math.sin(a)))
        proj = (Q[:, :2] - np.array(ctr[:2])) @ d
        pts.append(np.array(ctr[:2]) + d * (proj.max() + 0.004))
    return pts


# ------------------------------------------------------------------ hair
HC = Vector((0.0, EYE[1].y + 0.085, EYE[1].z + 0.018))


def _scalp(bvh, d):
    hit = bvh.ray_cast(HC + d * 0.3, -d)
    if hit[0] is None:
        return 0.09
    return (hit[0] - HC).length


def hairline_lat(th):
    """Latitude of the hairline seen from HC (radians), th 0 = front, +pi/2 = left."""
    a = abs(((th + math.pi) % (2 * math.pi)) - math.pi)
    front = math.radians(19) + math.radians(5) * fsstep(0.0, math.radians(50), a)
    temple = math.radians(-6)
    nape = math.radians(-34)
    if a < math.radians(62):
        return front
    if a < math.radians(82):
        return front + (temple - front) * fsstep(math.radians(62), math.radians(82), a)
    if a < math.radians(112):  # up and around the ear
        k = (a - math.radians(82)) / math.radians(30)
        return temple + math.radians(16) * math.sin(math.pi * k) + (math.radians(-14) - temple) * k
    return math.radians(-14) + (nape - math.radians(-14)) * fsstep(math.radians(112), math.pi, a)


def _sdir(th, ph):
    return Vector((math.cos(ph) * math.sin(th), -math.cos(ph) * math.cos(th), math.sin(ph)))


def _hair_bun(P, bvh, MI):
    """Hair pulled back from a soft side part into a messy low bun, with two loose face-framing strands."""
    part = math.radians(24)
    G = _sdir(math.pi, math.radians(-14))  # where the hair gathers

    def on_scalp(d, lift):
        return HC + d * (_scalp(bvh, d) + lift)

    UP = Vector((0, 0, 1))

    def path_dir(dR, t):
        # quadratic curve on the sphere from the root to the gather point, bowed over the crown
        T = (dR + G + UP * 1.3).normalized()
        d = dR * (1 - t) ** 2 + T * (2 * t * (1 - t) * 1.35) + G * t * t
        return d.normalized()

    # ---- main cap: strands from the hairline loop to the gather point
    NI, NJ = 96, 26
    outer, inner, faces, uvs = [], [], [], []
    for i in range(NI + 1):
        th = -math.pi + 2 * math.pi * i / NI
        dR = _sdir(th, hairline_lat(th))
        for j in range(NJ + 1):
            t = j / NJ
            d = path_dir(dR, t)
            # volume: tight at the hairline, fuller over the top, a soft lift along the part
            dp = abs(((th - part + math.pi) % (2 * math.pi)) - math.pi)
            front = 1.0 - fsstep(math.radians(60), math.radians(100), dp if dp < math.pi else 0)
            lift = -0.0012 + 0.0028 * fsstep(0.0, 0.06, t) + 0.0098 * fsstep(0.0, 0.5, t) * (1 - 0.3 * fsstep(0.6, 0.85, t)) + 0.007 * fsstep(0.8, 1.0, t)
            lift += 0.002 * front * math.exp(-((t - 0.25) / 0.2) ** 2)
            outer.append(on_scalp(d, lift))
            inner.append(on_scalp(d, max(-0.0015, lift - 0.006)))
    for i in range(NI):
        for j in range(NJ):
            a = i * (NJ + 1) + j
            b = (i + 1) * (NJ + 1) + j
            faces.append([a, b, b + 1, a + 1])
            u0, u1 = i / NI * 10, (i + 1) / NI * 10
            uvs.append([(u0, 1 - j / NJ), (u1, 1 - j / NJ), (u1, 1 - (j + 1) / NJ), (u0, 1 - (j + 1) / NJ)])
    P.add(outer, faces, uvs, MI["HairA"], "head", tag="hair")
    P.add(inner, [f[::-1] for f in faces], None, MI["HairBase"], "head", tag="hair")

    mats = [MI["HairA"], MI["HairB"], MI["HairA"], MI["HairC"]]

    def tube(pts, width, flat=0.55, mi=None, nrm=None, seg=10):
        n = len(pts)
        wid, thk, nr = [], [], []
        for k in range(n):
            t = k / (n - 1)
            taper = 1.0 if t < 0.6 else max(0.04, 1.0 - ((t - 0.6) / 0.4) ** 1.5)
            root = 0.3 + 0.7 * fsstep(0.0, 0.15, t)
            w = width * taper * root
            wid.append(w)
            thk.append(max(w * flat, 0.0007))
            nr.append(nrm[k] if nrm else (pts[k] - HC).normalized())
        _ribbon(P, pts, nr, wid, thk, mi if mi is not None else RND.choice(mats), seg=seg)

    # ---- a few surface clumps over the cap so the flow reads as painted locks
    for k in range(30):
        th = -math.pi + 2 * math.pi * (k + RND.uniform(-0.3, 0.3)) / 30
        dR = _sdir(th, hairline_lat(th) + math.radians(1))
        pts = []
        for j in range(16):
            t = 0.12 + 0.82 * j / 15
            d = path_dir(dR, t)
            lift = 0.0026 + 0.0098 * fsstep(0.0, 0.5, t) * (1 - 0.3 * fsstep(0.6, 0.85, t)) + 0.007 * fsstep(0.8, 1.0, t)
            pts.append(on_scalp(d, lift))
        tube(pts, RND.uniform(0.009, 0.013), flat=0.75)

    # ---- messy low bun: loops of thick clumps around the gather point
    rG = _scalp(bvh, G)
    C = HC + G * (rG + 0.032)
    out = G
    side = Vector((1, 0, 0))
    upv = out.cross(side).normalized()
    for k in range(9):
        ang0 = RND.uniform(0, 2 * math.pi)
        tilt = RND.uniform(-0.5, 0.5)
        ax_out = (out + side * tilt * 0.4 + upv * RND.uniform(-0.3, 0.3)).normalized()
        e1 = ax_out.cross(Vector((0, 0, 1))).normalized()
        e2 = ax_out.cross(e1).normalized()
        R = RND.uniform(0.022, 0.034)
        sweep = RND.uniform(1.3, 1.9) * math.pi
        pts = []
        for j in range(18):
            t = j / 17
            a = ang0 + sweep * t
            rr = R * (1 - 0.25 * t)
            pts.append(C + (e1 * math.cos(a) + e2 * math.sin(a)) * rr + ax_out * (0.012 * math.sin(t * 3 + k)))
        tube(pts, RND.uniform(0.024, 0.032), flat=0.6, nrm=[(q - C).normalized() for q in pts])
    # a few short loose ends sticking out of the bun
    for k in range(5):
        a = RND.uniform(0, 2 * math.pi)
        e1 = out.cross(Vector((0, 0, 1))).normalized()
        e2 = out.cross(e1).normalized()
        dirv = (e1 * math.cos(a) + e2 * math.sin(a)) * 0.8 + out * 0.4
        p0 = C + (e1 * math.cos(a) + e2 * math.sin(a)) * 0.02
        pts = [p0 + dirv * (0.035 * j / 7) + Vector((0, 0, -0.012 * (j / 7) ** 2)) for j in range(8)]
        tube(pts, 0.009, flat=0.5)

    # ---- loose face-framing strands in front of the ears
    for sgn in (1, -1):
        for k in range(2):
            th = sgn * math.radians(64 + 8 * k)
            d0 = _sdir(th, hairline_lat(th) + math.radians(6))
            p0 = on_scalp(d0, 0.004)
            horiz = Vector((d0.x, d0.y, 0)).normalized()
            phase = RND.uniform(0, 6)
            pts = [p0 + Vector((0, 0, -(0.1 + 0.012 * k) * (j / 15))) + horiz * (0.003 + 0.007 * j / 15)
                   + Vector((sgn * 0.003 * math.sin(j / 15 * 8 + phase), 0, 0)) for j in range(16)]
            tube(pts, 0.0065 - 0.001 * k, flat=0.5, nrm=[horiz] * 16)


# ------------------------------------------------------------------ loose hair (cards)
CARD_COLS = 4


def paint_hair_cards(tex_dir):
    """RGBA atlas of painted strand cards. 4 columns, root at the top (v=1), tips at the bottom.
    Each card is a fan of fine painted strands with soft alpha, varied lengths and a warm sheen."""
    CW, H = 256, 1024
    W = CW * CARD_COLS
    rng = np.random.default_rng(11)
    rgb = np.zeros((H, W, 3))
    alpha = np.zeros((H, W))
    y = np.arange(H)[:, None].astype(float)
    yf = y / (H - 1)
    dark = np.array((52, 28, 19), float)
    mid = np.array((96, 56, 36), float)
    light = np.array((150, 96, 62), float)
    for c in range(CARD_COLS):
        x0c = c * CW
        X = np.arange(CW)[None, :].astype(float)
        col_rgb = np.zeros((H, CW, 3))
        col_a = np.zeros((H, CW))
        # soft dense underpaint near the root so a card never reads as see-through at its base
        edge = np.clip(np.minimum(X, CW - 1 - X) / (CW * 0.22), 0, 1) ** 1.2
        under = edge * np.clip(1.0 - (yf - 0.35) / 0.45, 0, 1) * 0.85
        col_rgb += dark * under[..., None]
        col_a = np.maximum(col_a, under)
        nstr = 150 + 30 * c
        order = rng.permutation(nstr)
        for k in order:
            xs = rng.uniform(CW * 0.08, CW * 0.92)
            L = rng.uniform(0.55, 1.0) if c != 3 else rng.uniform(0.35, 0.8)
            drift = rng.uniform(-14, 14)
            wav = rng.uniform(1.5, 5.0)
            ph = rng.uniform(0, 6.3)
            # strands converge slightly toward the card centre at the tip (clumping)
            conv = (CW / 2 - xs) * rng.uniform(0.15, 0.45)
            xc = xs + drift * yf + conv * yf ** 2 + wav * np.sin(yf * rng.uniform(4, 9) + ph)
            wpx = rng.uniform(0.9, 2.2)
            t = np.clip(yf / L, 0, 1.2)
            taper = np.clip(1.0 - ((t - 0.55) / 0.45).clip(0, None) ** 1.3, 0, 1) * (yf <= L)
            prof = np.exp(-((X - xc) / wpx) ** 2) * taper
            a = prof * rng.uniform(0.55, 0.95)
            tone = rng.uniform(0, 1)
            base = dark * (1 - tone) + mid * tone
            # sheen: a broken band a third of the way down, brighter on some strands
            sheen = np.exp(-((yf - rng.uniform(0.18, 0.32)) / 0.07) ** 2) * rng.uniform(0.2, 0.9)
            colr = base[None, None, :] * (1 - sheen[..., None]) + light[None, None, :] * sheen[..., None]
            colr = colr * (0.9 + 0.1 * np.sin(yf * 30 + ph))[..., None]
            col_rgb = col_rgb * (1 - a[..., None]) + colr * a[..., None]
            col_a = col_a + a * (1 - col_a)
        rgb[:, x0c:x0c + CW] = col_rgb / np.maximum(col_a, 1e-3)[..., None]
        alpha[:, x0c:x0c + CW] = col_a
    alpha = np.clip(alpha * 1.15, 0, 1)
    # soft root so the start of each card melts into the hair under it
    alpha *= np.clip(yf / 0.06, 0, 1) ** 0.8
    # colour where alpha is zero: keep the dark brown so mipmaps don't bleed white
    rgb = np.where(alpha[..., None] > 0.02, rgb, dark)
    img = np.dstack([rgb.clip(0, 255), alpha * 255]).astype(np.uint8)
    Image.fromarray(img, "RGBA").save(os.path.join(tex_dir, "hair_cards.png"))


def _hair_paths(bvh, rng):
    """Comb strands over the scalp from a side part under gravity, then let them hang to the shoulders."""
    XP = 0.28  # part offset (direction units, character's left)
    UP = Vector((0, 0, 1))
    G = Vector((0, 0, -1))

    def scalp_pt(d, lift):
        return HC + d * (_scalp(bvh, d) + lift)

    def strand(d0, lift, tip_z, side_bias=0.0):
        d = d0.normalized()
        sig = 1.0 if d.x > XP else -1.0
        if side_bias:
            sig = side_bias
        wb = fsstep(0.25, 0.7, d.y + (0.35 - d.z) * 0.6)
        v = (Vector((sig, 0, 0)) + Vector((0, 0.55, 0))) * (1 - wb) + G * wb
        v = (v - d * v.dot(d)).normalized()
        pts = []
        arc = 0.0
        ds = 0.004
        p = scalp_pt(d, -0.0008)
        pts.append(p)
        # over the scalp
        for it in range(80):
            if d.z < 0.02 and it > 1:
                break
            n = d
            gt = G - n * G.dot(n)
            k = 0.05 + 0.10 * fsstep(0.15, -0.1, d.z)
            v = v * (1 - k) + gt.normalized() * k if gt.length > 1e-6 else v
            v = (v - n * v.dot(n)).normalized()
            q = p + v * ds
            d = (q - HC).normalized()
            arc += ds
            lf = -0.0008 + (lift + 0.0008) * fsstep(0.0, 0.025, arc) + 0.003 * fsstep(0.0, 0.08, arc)
            p_new = scalp_pt(d, lf)
            v = (p_new - p).normalized()
            p = p_new
            pts.append(p)
        # hang
        h0 = Vector((p.x - HC.x, p.y - HC.y, 0))
        h0 = h0.normalized() if h0.length > 1e-6 else Vector((0, 1, 0))
        s = 0.0
        vel = (v * 0.12 + G * 0.88).normalized()
        margin = 0.009 + lift
        for it in range(120):
            if p.z < tip_z:
                break
            s += ds
            flare = 0.05 * math.exp(-s / 0.06)
            vel = (vel * 0.6 + G * 0.4 + h0 * flare).normalized()
            q = p + vel * ds
            loc, nrm, idx, dist = bvh.find_nearest(q)
            if loc is not None:
                off = (q - loc).dot(nrm)
                if off < margin:
                    q = q + nrm * (margin - off)
            vel = (q - p).normalized()
            p = q
            pts.append(p)
        return pts

    roots = []
    # hairline ring
    for i in range(72):
        th = -math.pi + 2 * math.pi * (i + rng.uniform(-0.3, 0.3)) / 72
        roots.append(_sdir(th, hairline_lat(th) + math.radians(2.5)))
    # part line from the front hairline back to the crown, strands to both sides
    part_roots = []
    for i in range(16):
        a = math.radians(24 + 100 * i / 15)
        s_ = Vector((0, -math.cos(a), math.sin(a)))
        part_roots.append((s_ + Vector((XP * (1 - 0.6 * i / 15), 0, 0))).normalized())
    # interior: fibonacci points above the hairline
    n = 360
    for i in range(n):
        z = 1 - (i + 0.5) / n * 2
        r = math.sqrt(max(0, 1 - z * z))
        a = i * math.pi * (3 - math.sqrt(5))
        d = Vector((r * math.cos(a), r * math.sin(a), z))
        th = math.atan2(d.x, -d.y)
        if math.asin(d.z) > hairline_lat(th) + math.radians(4):
            roots.append(d)
    return strand, roots, part_roots


def _resample(pts, n):
    arr = np.array([tuple(p) for p in pts])
    seg = np.linalg.norm(np.diff(arr, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1]
    tt = np.linspace(0, L, n)
    out = np.stack([np.interp(tt, cum, arr[:, k]) for k in range(3)], 1)
    # light smoothing, ends kept
    for _ in range(2):
        out[1:-1] = out[1:-1] * 0.5 + (out[:-2] + out[2:]) * 0.25
    return [Vector(p) for p in out], L


def _card(P, pts, w_root, w_mid, w_tip, col, mi, curl=0.18):
    n = len(pts)
    verts, faces, uvs = [], [], []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        axis_c = Vector((HC.x, HC.y, min(p.z, HC.z)))
        nr = (p - axis_c).normalized()
        side = t.cross(nr)
        side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
        nr2 = side.cross(t).normalized()
        if nr2.dot(nr) < 0:
            nr2 = -nr2
        f = i / (n - 1)
        w = (w_root + (w_mid - w_root) * fsstep(0.0, 0.35, f)) if f < 0.6 else w_mid + (w_tip - w_mid) * fsstep(0.6, 1.0, f)
        verts += [p - side * w / 2, p + nr2 * w * curl, p + side * w / 2]
    for i in range(n - 1):
        for k in range(2):
            a, b = i * 3 + k, (i + 1) * 3 + k
            faces.append([a, b, b + 1, a + 1])
            u0, u1 = (col + k / 2) / CARD_COLS, (col + (k + 1) / 2) / CARD_COLS
            v0, v1 = 1 - i / (n - 1), 1 - (i + 1) / (n - 1)
            uvs.append([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    P.add(verts, faces, uvs, mi, "head", tag="hair")


def _hair(P, bvh, MI):
    """Loose shoulder-length hair from a soft side part, built from layered painted strand cards."""
    rng = np.random.default_rng(3)
    strand, roots, part_roots = _hair_paths(bvh, rng)
    layers = [  # lift, material, width scale, keep fraction
        (0.0015, MI["HairB"], 2.0, 1.0),
        (0.0050, MI["HairA"], 1.1, 0.8),
        (0.0085, MI["HairC"], 0.9, 0.45),
    ]
    count = 0
    for li, (lift, mi, ws, keep) in enumerate(layers):
        for d in roots:
            if rng.uniform() > keep:
                continue
            dj = (d + Vector(rng.normal(0, 0.035, 3))).normalized()
            tip = 1.395 + rng.uniform(-0.03, 0.025) - 0.01 * li
            pts = strand(dj, lift, tip)
            if len(pts) < 4:
                continue
            pts, L = _resample(pts, max(8, min(40, int(len(pts) / 2.5))))
            w = rng.uniform(0.020, 0.028) * ws
            _card(P, pts, w * 0.7, w, w * 0.55, int(rng.integers(0, CARD_COLS - 1)), mi)
            count += 1
        for d in part_roots:
            for sb in (-1.0, 1.0):
                if sb > 0 and rng.uniform() < 0.4:
                    continue
                dj = (d + Vector(rng.normal(0, 0.02, 3))).normalized()
                pts = strand(dj, lift + 0.001, 1.40 + rng.uniform(-0.02, 0.02), side_bias=sb)
                pts, L = _resample(pts, 36)
                w = rng.uniform(0.022, 0.03) * ws
                _card(P, pts, w * 0.6, w, w * 0.55, int(rng.integers(0, CARD_COLS - 1)), mi)
                count += 1
    # a few short wispy flyaways on top
    for k in range(24):
        d = roots[int(rng.integers(0, len(roots)))]
        pts = strand(d, 0.011, 1.5)
        pts = pts[: max(4, int(len(pts) * rng.uniform(0.3, 0.6)))]
        pts, L = _resample(pts, 10)
        _card(P, pts, 0.008, 0.012, 0.006, CARD_COLS - 1, MI["HairC"], curl=0.0)
        count += 1
    print("hair cards:", count)


def _ribbon(P, pts, normals, widths, thick, mi, seg=8, tag="hair", group="head"):
    n = len(pts)
    verts, faces, uvs = [], [], []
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
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append(p + side * math.cos(a) * widths[i] + up * math.sin(a) * thick[i])
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append([i * seg + k, (i + 1) * seg + k, (i + 1) * seg + k2, i * seg + k2])
            u0, u1 = abs(k / seg * 2 - 1), abs((k + 1) / seg * 2 - 1)
            v0, v1 = 1 - i / (n - 1), 1 - (i + 1) / (n - 1)
            uvs.append([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    P.add(verts, faces, uvs, mi, group, tag=tag)


# ------------------------------------------------------------------ sculpted drawn hair locks
LOCK_COLS = 4


def paint_hair_locks(tex_dir, base=(92, 52, 34)):
    """Drawn texture for sculpted hair clumps. u across the clump (4 variants side by side), v root (1) to tip (0).
    A smooth gradient from a deep root to a warm lit middle, one broad hard-edged shine band, a fine groove
    down the middle where the clump splits, a few strand lines, and ink at the clump's edges."""
    W, H = 512, 512
    rng = np.random.default_rng(21)
    img = np.ones((H, W, 3)) * np.array(base, float)
    v = np.linspace(1, 0, H)[:, None]           # row 0 = root (v=1)
    ink = np.array((38, 20, 14), float)
    b = np.array(base, float)
    root = b * 0.70
    mid = np.clip(b * np.array((1.16, 1.12, 1.10)), 0, 255)
    tip = np.clip(b * np.array((1.06, 1.0, 0.96)) + np.array((8, 4, 0)), 0, 255)
    lite = np.clip(b * np.array((1.5, 1.44, 1.4)) + 8, 0, 255)
    cw = W // LOCK_COLS
    for c in range(LOCK_COLS):
        x = (np.arange(cw)[None, :] + 0.5) / cw       # 0..1 across the clump
        e = np.abs(x * 2 - 1)                          # 0 centre, 1 edge
        # gradient root -> middle -> tip, and a little darker toward the sides
        t1 = _sm(0.99, 0.78, v)
        t2 = _sm(0.40, 0.05, v)
        col = root * (1 - t1[..., None]) + mid * t1[..., None]
        col = col * (1 - t2[..., None]) + tip * t2[..., None]
        col = col * (1.0 - 0.16 * e[..., None] ** 2) * (0.97 + 0.06 * rng.uniform())
        blk = np.broadcast_to(col, (H, cw, 3)).copy()
        # broad shine band: a tapered shape across the upper middle, hard edged like a drawing
        vc = 0.66 + 0.05 * rng.uniform(-1, 1)
        band = np.abs(v - vc - 0.05 * (x - 0.5)) < 0.055 * (1 - e ** 2) * (0.8 + 0.2 * np.sin(x * 17 + c))
        band &= e < 0.78
        blk[band] = blk[band] * 0.55 + lite * 0.45
        # groove down the middle where the clump splits, fading out toward the root
        g = np.abs(x - 0.5 - 0.02 * np.sin(v * 7 + c)) < 0.010 * (0.4 + 0.6 * _sm(0.95, 0.5, v))
        g &= (v > 0.06) & (v < 0.9)
        blk[g] = blk[g] * 0.5 + ink * 0.5
        # strand lines
        for k in range(4):
            lx = rng.uniform(0.18, 0.82)
            va, vb = rng.uniform(0.05, 0.35), rng.uniform(0.5, 0.9)
            d = np.abs(x - lx - 0.03 * np.sin(v * 6 + k))
            m = (d < 0.007) & (v > va) & (v < vb)
            blk[m] = blk[m] * 0.62 + ink * 0.38
        # ink at the edges of the clump
        edge = np.clip((e - 0.84) / 0.07, 0, 1)
        blk = blk * (1 - edge[..., None]) + ink * edge[..., None]
        img[:, c * cw:(c + 1) * cw] = blk
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5)).save(
        os.path.join(tex_dir, "hair_locks.png"))


def _lock(P, pts, widths, thick, col, mi):
    n = len(pts)
    seg = 14
    verts, faces, uvs = [], [], []
    prev_side = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        axis_c = Vector((HC.x, HC.y, min(p.z, HC.z)))
        nr = (p - axis_c).normalized()
        side = t.cross(nr)
        side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
        if prev_side is not None and side.dot(prev_side) < 0:
            side = -side
        prev_side = side
        up = side.cross(t).normalized()
        if up.dot(nr) < 0:
            up = -up
        for k in range(seg):
            a = 2 * math.pi * k / seg
            # rounded clump: domed top with a shallow groove down the middle, softer underside
            sn, cs = math.sin(a), math.cos(a)
            h = sn * thick[i] if sn > 0 else sn * thick[i] * 0.55
            if sn > 0:
                h -= thick[i] * 0.22 * math.exp(-(cs / 0.22) ** 2) * sn
            verts.append(p + side * cs * widths[i] + up * h)
    for i in range(n - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            faces.append([i * seg + k, (i + 1) * seg + k, (i + 1) * seg + k2, i * seg + k2])
            u0 = (col + 0.5 + 0.5 * math.cos(2 * math.pi * k / seg)) / LOCK_COLS
            u1 = (col + 0.5 + 0.5 * math.cos(2 * math.pi * k2 / seg)) / LOCK_COLS
            v0, v1 = 1 - i / (n - 1), 1 - (i + 1) / (n - 1)
            uvs.append([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    # close the tip
    P.add(verts, faces, uvs, mi, "head", tag="hair")


HAIR_STYLES = ("Long", "Bob", "Ponytail")


def _hair_locks(P, bvh, MI, style="Long"):
    """Solid sculpted locks in layers. Long: loose to the shoulders from a side part.
    Bob: chin length, ends turned under. Ponytail: combed back to a tie, tail down the back."""
    rng = np.random.default_rng(7)
    strand, roots, part_roots = _hair_paths(bvh, rng)
    mi = MI["HairLock"]
    if style == "Ponytail":
        return _ponytail(P, bvh, MI, rng, roots)
    tip_lift = 0.0 if style == "Long" else 0.065
    layers = [  # lift, width, keep fraction, tip height
        (0.0030, 0.066, 0.075, 1.392),
        (0.0110, 0.058, 0.070, 1.400),
        (0.0190, 0.050, 0.045, 1.410),
    ]
    count = 0

    def make(d, lift, w, tip, sb=0.0):
        nonlocal count
        pts = strand(d, lift, tip + tip_lift, side_bias=sb)
        if len(pts) < 5:
            return
        pts, L = _resample(pts, max(10, min(40, int(len(pts) / 2.2))))
        n = len(pts)
        if style == "Bob":
            # ends turn under toward the neck
            for i in range(n):
                f = i / (n - 1)
                k = fsstep(0.7, 1.0, f)
                if k > 0:
                    p = pts[i]
                    inward = Vector((HC.x - p.x, HC.y - p.y, 0))
                    if inward.length > 1e-6:
                        pts[i] = p + inward.normalized() * 0.014 * k + Vector((0, 0, 0.006 * k * k))
        # keep both eyes clear: a clump that would hang across an eye is left out
        for q in pts:
            if q.y < EYE[1].y + 0.03 and EYE[1].z - 0.035 < q.z < EYE[1].z + 0.022 and abs(q.x) < 0.068:
                return
        # volume: the clump lifts off the scalp near the root, then settles
        for i in range(n):
            f = i / (n - 1)
            rad = pts[i] - HC
            if rad.length > 1e-6:
                pts[i] = pts[i] + rad.normalized() * 0.011 * math.sin(math.pi * min(f / 0.4, 1.0)) * (1 - f)
        # pointed tips that flick out (most) or curl in (a few)
        flick = 1.0 if rng.uniform() < 0.72 else -0.6
        for i in range(n):
            f = i / (n - 1)
            k = fsstep(0.72, 1.0, f)
            if k > 0:
                p = pts[i]
                out = Vector((p.x - HC.x, p.y - HC.y, 0))
                if out.length > 1e-6:
                    pts[i] = p + out.normalized() * 0.022 * flick * k * k + Vector((0, 0, 0.014 * k * k * max(flick, 0)))
        wid, thk = [], []
        for i in range(n):
            f = i / (n - 1)
            ww = w * (0.72 + 0.28 * fsstep(0.0, 0.2, f)) * (1 - fsstep(0.40, 1.0, f) ** 1.25)
            wid.append(max(ww, 0.0008))
            thk.append(max(ww * 0.42, 0.0006))
        _lock(P, pts, wid, thk, int(rng.integers(0, LOCK_COLS)), mi)
        count += 1

    for lift, w, keep, tip in layers:
        for d in roots:
            if rng.uniform() > keep:
                continue
            make((d + Vector(rng.normal(0, 0.03, 3))).normalized(), lift, w * rng.uniform(0.85, 1.15),
                 tip + rng.uniform(-0.02, 0.02))
    for i, d in enumerate(part_roots):
        for sb in (-1.0, 1.0):
            if i % 2:
                continue
            make((d + Vector(rng.normal(0, 0.015, 3))).normalized(), 0.012, 0.050 * rng.uniform(0.9, 1.1),
                 1.405 + rng.uniform(-0.02, 0.02), sb)
    print("hair locks:", count)


def _tears(P, bvh, MI):
    for s in (1, -1):
        E = EYE[s]
        pts, nrm, wid, thk = [], [], [], []
        for k in range(9):
            t = k / 8
            x = E.x + s * (0.004 - 0.006 * t)
            z = E.z - EYE_R * 0.9 - 0.048 * t
            hit = bvh.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
            p = hit[0] if hit[0] is not None else Vector((x, E.y - 0.01, z))
            nn = hit[1] if hit[1] is not None else Vector((0, -1, 0))
            pts.append(p + nn * 0.0007)
            nrm.append(nn)
            wid.append((0.0011 + 0.0006 * t) * (1 - 0.5 * fsstep(0.75, 1.0, t)))
            thk.append(0.00035)
        _ribbon(P, pts, nrm, wid, thk, MI["Tear"], seg=6, tag=f"tear_{'l' if s > 0 else 'r'}")



def _ponytail(P, bvh, MI, rng, roots):
    mi = MI["HairLock"]
    g = Vector((0.0, 0.93, -0.05)).normalized()          # gather point direction, back of the head
    G = HC + g * (_scalp(bvh, g) + 0.012)
    count = 0
    for lift, w, keep in ((0.003, 0.062, 0.10), (0.010, 0.052, 0.08)):
        for ri, d in enumerate(roots):
            # every hairline root on the first layer so the temples and nape are covered
            if not (lift < 0.005 and ri < 72 and ri % 2 == 0) and rng.uniform() > keep:
                continue
            d = (d + Vector(rng.normal(0, 0.03, 3))).normalized()
            ang = d.angle(g)
            if ang < 0.25:
                continue
            n = max(8, int(ang / 0.05))
            pts = []
            for i in range(n + 1):
                t = i / n
                dd = d.slerp(g, t).normalized()
                lf = lift + 0.006 * fsstep(0.0, 0.3, t)
                pts.append(HC + dd * (_scalp(bvh, dd) + lf))
            pts, L = _resample(pts, max(8, min(30, n)))
            m = len(pts)
            wid = [w * (0.7 + 0.3 * fsstep(0.0, 0.2, i / (m - 1))) * (1 - 0.55 * fsstep(0.6, 1.0, i / (m - 1))) for i in range(m)]
            thk = [ww * 0.36 for ww in wid]
            _lock(P, pts, wid, thk, int(rng.integers(0, LOCK_COLS)), mi)
            count += 1
    # the tail: a few broad locks out from the tie, falling down the back
    G2 = G + Vector((0, 0.02, 0))
    for k in range(9):
        a = 2 * math.pi * k / 9
        off = Vector((0.010 * math.cos(a), 0.006 * math.sin(a), 0.008 * math.sin(a)))
        p = G2 + off
        vel = Vector((off.x * 6, 0.45, 0.25)).normalized()
        pts = [p.copy()]
        tip_z = 1.24 + rng.uniform(-0.03, 0.03)
        for it in range(200):
            if p.z < tip_z:
                break
            vel = (vel * 0.9 + Vector((0, 0, -1)) * 0.1).normalized()
            q = p + vel * 0.006
            loc, nrm, idx, dist = bvh.find_nearest(q)
            if loc is not None:
                o = (q - loc).dot(nrm)
                if o < 0.012:
                    q = q + nrm * (0.012 - o)
            vel = (q - p).normalized()
            p = q
            pts.append(p.copy())
        pts, L = _resample(pts, 24)
        m = len(pts)
        wid = [0.034 * (0.55 + 0.45 * fsstep(0.0, 0.25, i / (m - 1))) * (1 - fsstep(0.45, 1.0, i / (m - 1)) ** 1.2) + 0.0008
               for i in range(m)]
        thk = [ww * 0.5 for ww in wid]
        # the tail's tips flick out
        for i in range(m):
            k = fsstep(0.7, 1.0, i / (m - 1))
            pts[i] = pts[i] + Vector((off.x * 3, 0.03, 0.01)) * k * k
        _lock(P, pts, wid, thk, int(rng.integers(0, LOCK_COLS)), mi)
        count += 1
    # hair tie
    ring = []
    for k in range(13):
        a = 2 * math.pi * k / 12
        ring.append(G2 + Vector((0.017 * math.cos(a), 0.004, 0.017 * math.sin(a))))
    _ribbon(P, ring, [Vector((0, 1, 0))] * len(ring), [0.0045] * len(ring), [0.004] * len(ring), MI["HairTie"], seg=8)
    print("ponytail locks:", count)


def make_hair_objects(P, Ms):
    """Each hairstyle as its own mesh, skinned rigidly to the head, so the game can switch them."""
    obs = []
    for style in HAIR_STYLES:
        Ph = Parts()
        _hair_locks(Ph, P.bvh, {"HairLock": 0, "HairTie": 1}, style)
        me = bpy.data.meshes.new(f"Hair_{style}")
        me.from_pydata(Ph.v, [], Ph.f)
        uvl = me.uv_layers.new(name="UV")
        for poly, uvs, mi in zip(me.polygons, Ph.uv, Ph.mi):
            poly.material_index = mi
            poly.use_smooth = True
            for li, uv in zip(poly.loop_indices, uvs):
                uvl.data[li].uv = uv
        me.materials.append(Ms["HairLock"])
        me.materials.append(Ms["HairTie"])
        me.validate()
        ob = bpy.data.objects.new(f"Hair_{style}", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.vertex_groups.new(name="head").add(list(range(len(me.vertices))), 1.0, "REPLACE")
        obs.append(ob)
    return obs


# ------------------------------------------------------------------ Blender object
def make_object(P, MATS, Ms):
    me = bpy.data.meshes.new("Body")
    me.from_pydata(P.v, [], P.f)
    uvl = me.uv_layers.new(name="UV")
    for poly, uvs, mi in zip(me.polygons, P.uv, P.mi):
        poly.material_index = mi
        poly.use_smooth = True
        for li, uv in zip(poly.loop_indices, uvs):
            uvl.data[li].uv = uv
    for n in MATS:
        me.materials.append(Ms[n])
    me.validate()
    ob = bpy.data.objects.new("Body", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _tear_mat():
    m = mat("Tears", "#cfe6f2", 0.03)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Alpha"].default_value = 0.22
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 1.0
    m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    return m


def materials():
    return {
        "Body": mat("JuniperBody", "#ffffff", 0.62, tex="juniper_body.png"),
        "Eye": mat("EyeBrown", "#ffffff", 0.12, tex="eye_brown.png"),
        "Lash": mat("Lashes", "#1b1311", 0.8),
        "Teeth": mat("Teeth", "#efe8dc", 0.4),
        "Tongue": mat("Tongue", "#a8505a", 0.6),
        "Shoe": mat("Canvas", "#ece4d6", 0.9),
        "ShoeToe": mat("CanvasToe", "#f6f2ea", 0.7),
        "ShoeTrim": mat("ShoeTrim", "#b4613a", 0.8),
        "Lace": mat("Lace", "#fbf8f2", 0.8),
        "Sole": mat("Sole", "#c8956a", 0.75),
        "HairBase": mat("HairBase", "#3a2016", 0.75),
        "HairA": mat("HairCardA", "#d8c4b4", 0.5, tex="hair_cards.png", alpha_tex=True, double=True),
        "HairB": mat("HairCardB", "#7a6050", 0.6, tex="hair_cards.png", alpha_tex=True, double=True),
        "HairC": mat("HairCardC", "#f0dcc8", 0.45, tex="hair_cards.png", alpha_tex=True, double=True),
        "Tear": _tear_mat(),
        "MouthInside": mat("MouthInside", "#3e1716", 0.95),
        "HairLock": mat("HairLock", "#ffffff", 0.7, tex="hair_locks.png"),
        "HairTie": mat("HairTie", "#a8453a", 0.6),
    }


# ------------------------------------------------------------------ shape keys
def _rotate(p, c, axis, deg):
    return c + Quaternion(axis, math.radians(deg)) @ (p - c)


def add_shape_keys(ob, P):
    me = ob.data
    base = np.array([v.co[:] for v in me.vertices])
    nb = P.body_n
    tags = P.tags
    X = Vector((1, 0, 0))

    # tears collapse into the eyes in the basis
    tear_target = {}
    for p, s in (("l", 1), ("r", -1)):
        for i in tags.get(f"tear_{p}", []):
            tear_target[i] = Vector(base[i])
            base[i] = np.array(EYE[s] + (Vector(base[i]) - EYE[s]).normalized() * EYE_R * 0.3)
            me.vertices[i].co = base[i]
    ob.shape_key_add(name="Basis", from_mix=False)

    Bv = base[:nb]
    x, y, z = Bv[:, 0], Bv[:, 1], Bv[:, 2]

    def key(name, D):
        """D: dict index -> new position, or (N,3) delta array over all verts."""
        sk = ob.shape_key_add(name=name, from_mix=False)
        if isinstance(D, dict):
            for i, p in D.items():
                sk.data[i].co = p
        else:
            co = base + D
            sk.data.foreach_set("co", co.ravel())

    def lid_w(s, upper):
        c = np.array(EYE[s])
        d = np.linalg.norm(Bv - c, axis=1)
        front = y < c[1] + 0.006
        w = sstep(EYE_R + 0.011, EYE_R + 0.0035, d) * front
        if upper:
            w *= sstep(c[2] - 0.002, c[2] + 0.002, z)
        else:
            w *= sstep(c[2] + 0.0, c[2] - 0.004, z)
        return w

    def lids(up_deg, low_deg):
        D = np.zeros_like(base)
        for s, p in ((1, "l"), (-1, "r")):
            c = EYE[s]
            for upper, deg, lash in ((True, up_deg, f"lashU_{p}"), (False, low_deg, f"lashL_{p}")):
                w = lid_w(s, upper)
                for i in np.nonzero(w > 0.001)[0]:
                    q = _rotate(Vector(base[i]), c, X, deg * w[i])
                    D[i] = np.array(q) - base[i]
                for i in tags.get(lash, []):
                    D[i] = np.array(_rotate(Vector(base[i]), c, X, deg)) - base[i]
        return D

    def front_w():
        return sstep(EYE[1].y + 0.03, EYE[1].y, y)

    def corner_w(sx):
        return gauss(np.hypot(x - sx * MOUTH_W, z - LIP_Z), 0.011)

    def brow_w(s):
        c = EYE[s]
        bx = s * x
        t = np.clip((bx - 0.011) / 0.045, 0, 1)
        bz = c.z + 0.0185 + 0.0075 * np.sin(np.pi * np.minimum(1.0, t * 1.25)) - 0.004 * t
        return gauss(z - bz, 0.007) * sstep(0.0, 0.01, bx) * sstep(0.075, 0.05, bx) * front_w(), t

    def face_disp(fn):
        D = np.zeros_like(base)
        D[:nb] = fn()
        return D

    def blink():
        return lids(53, -11)

    def smile():
        def f():
            d = np.zeros_like(Bv)
            for sx in (1, -1):
                d += np.array((sx * 0.004, 0.004, 0.0075)) * corner_w(sx)[:, None]
                d += np.array((0, -0.003, 0.004)) * (gauss(x - sx * 0.034, 0.014) * gauss(z - (LIP_Z + 0.026), 0.013))[:, None]
            return d * front_w()[:, None]
        D = face_disp(f) + lids(8, -16) * 1.0
        return D

    def sad():
        def f():
            d = np.zeros_like(Bv)
            for sx in (1, -1):
                d += np.array((-sx * 0.0008, 0.0015, -0.0045)) * corner_w(sx)[:, None]
                w, t = brow_w(sx)
                d += np.stack([-sx * 0.0012 * (1 - t), 0 * t, 0.0055 * (1 - t) - 0.0016 * t], 1) * w[:, None]
            return d * front_w()[:, None]
        return face_disp(f) + lids(12, -3)

    def angry():
        def f():
            d = np.zeros_like(Bv)
            for sx in (1, -1):
                d += np.array((sx * 0.0008, 0.0012, -0.002)) * corner_w(sx)[:, None]
                d += np.array((0, -0.0015, 0.001)) * (gauss(x - sx * 0.009, 0.006) * gauss(z - (LIP_Z + 0.03), 0.006))[:, None]
                w, t = brow_w(sx)
                d += np.stack([-sx * 0.003 * (1 - t), -0.0012 * (1 - t), -0.005 * (1 - t) + 0.0018 * t], 1) * w[:, None]
            return d * front_w()[:, None]
        return face_disp(f) + lids(17, -7)

    def mouth_open():
        D = np.zeros_like(base)
        piv = Vector((0, EYE[1].y + 0.075, LIP_Z + 0.02))
        inside = sstep(MOUTH_W + 0.006, MOUTH_W - 0.004, np.abs(x))
        wz = inside * sstep(LIP_Z + 0.0008, LIP_Z - 0.0015, z) + (1 - inside) * sstep(LIP_Z + 0.002, LIP_Z - 0.03, z)
        wx = sstep(0.07, 0.035, np.abs(x))
        wy = sstep(piv.y + 0.01, piv.y - 0.03, y)
        wn = sstep(LIP_Z - 0.085, LIP_Z - 0.05, z)
        w = wz * wx * wy * wn
        ang = 11.0
        for i in np.nonzero(w > 0.001)[0]:
            D[i] = np.array(_rotate(Vector(base[i]), piv, X, ang * w[i])) - base[i]
        for i in tags.get("teeth_low", []):
            D[i] = np.array(_rotate(Vector(base[i]), piv, X, ang)) - base[i]
        for i in tags.get("tongue", []):
            D[i] = np.array(_rotate(Vector(base[i]), piv, X, ang * 0.6)) - base[i] + np.array((0, 0.004, -0.001))
        # upper lip lifts a touch
        up = inside * gauss(z - LIP_Z - 0.003, 0.004) * (z > LIP_Z) * front_w()
        D[:nb, 2] += 0.0015 * up
        return D

    def brows_up():
        def f():
            d = np.zeros_like(Bv)
            for sx in (1, -1):
                w, t = brow_w(sx)
                d += np.stack([0 * t, 0 * t, 0.006 - 0.0015 * t], 1) * w[:, None]
            d[:, 2] += 0.002 * gauss(z - (EYE[1].z + 0.045), 0.015) * front_w()
            return d
        return face_disp(f)

    def eyes_wide():
        return lids(-10, 5)

    def cry():
        return {i: p for i, p in tear_target.items()}

    # open the eyes a little in the rest face (rounder, friendlier eyes)
    D0 = lids(-7, 3)
    base += D0
    bk = me.shape_keys.key_blocks["Basis"]
    bk.data.foreach_set("co", base.ravel())
    me.vertices.foreach_set("co", base.ravel())
    for name, fn in (("Blink", blink), ("Smile", smile), ("Sad", sad), ("Angry", angry),
                     ("MouthOpen", mouth_open), ("BrowsUp", brows_up), ("EyesWide", eyes_wide), ("Cry", cry)):
        key(name, fn())

    # body sliders: MakeHuman target deltas on the body; extras follow their nearest body vertex
    kd = KDTree(nb)
    for i in range(nb):
        kd.insert(base[i], i)
    kd.balance()
    near = np.array([kd.find(base[i])[1] for i in range(nb, len(base))], int)
    src = P.body_src
    helper_src = {}
    for t, lst in tags.items():
        if t.startswith("src_"):
            helper_src[t[4:]] = lst
    for name, Dmh in M.slider_delta.items():
        D = np.zeros_like(base)
        D[:nb] = Dmh[src]
        D[nb:] = D[near]
        # helpers that come from MakeHuman use their own deltas
        for t, lst in helper_src.items():
            ids = tags[t]
            D[ids] = Dmh[lst]
        key(name, D)
    # longer legs: everything below the hip joints stretches up, the rest rides on top
    zh = J["l-upper-leg"].z
    names = np.array(SEG_NAMES)[P.body_bi]
    arm = np.array([_arm_joint(n.replace("upper_arm", "shoulder").replace("forearm", "elbow"))
                    or n.split("_")[0] in FINGERS for n in names])
    D = np.zeros_like(base)
    D[:nb, 2] = LEG_LENGTH * np.where(arm, zh, _softmin(base[:nb, 2], zh))
    D[nb:] = D[near]
    key("LegLength", D)
    return [k.name for k in me.shape_keys.key_blocks]


BODY_KEYS = list(SLIDERS) + ["LegLength"]


def joint_morph_table(rig):
    """For every bone: how far its head moves (Godot axes, metres) at full weight of each body key.
    Each bone head sits on a MakeHuman joint; helper bones blend the two nearest joints."""
    names = list(J)
    pts = np.array([tuple(J[n]) for n in names])
    out = {}
    for b in rig.data.bones:
        h = np.array(tuple(rig.matrix_world @ b.head_local))
        d = np.linalg.norm(pts - h, axis=1)
        o = np.argsort(d)[:2]
        w = 1.0 / (d[o] + 1e-4) ** 2
        w /= w.sum()
        row = {}
        for k in BODY_KEYS:
            v = sum(wi * M.slider_joint[k][names[oi]] for wi, oi in zip(w, o))
            if np.abs(v).max() > 1e-5:
                row[k] = [round(float(v[0]), 5), round(float(v[2]), 5), round(float(-v[1]), 5)]
        if row:
            out[b.name] = row
    return out


def rigid_weights(ob, P):
    """After automatic weights: helper parts get rigid weights."""
    vg = {g.name: g for g in ob.vertex_groups}
    for g in ("head", "foot.L", "foot.R"):
        if g not in vg:
            vg[g] = ob.vertex_groups.new(name=g)
    extra = list(range(P.body_n, len(P.v)))
    for g in ob.vertex_groups:
        g.remove(extra)
    by = {}
    for i in extra:
        by.setdefault(P.grp[i], []).append(i)
    for g, ids in by.items():
        vg[g].add(ids, 1.0, "REPLACE")


# ------------------------------------------------------------------ props (held in the right hand)
def build_props(Ms):
    """The watering can, built at the origin in its own frame (the free 'can' bone places it)."""
    import os
    from blender_kit import Builder, mat
    from mathutils import Matrix
    import can_model
    tex = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "art", "textures")
    can_model.make_textures(tex)
    C = can_model.materials(mat, tex)
    b = Builder("Props")
    can_model.geometry(b, C, Matrix.Identity(4), group="can", water_group="can_water")
    import records_model
    records_model.make_textures(tex)
    R = records_model.materials(mat, tex)
    records_model.record(b, R, Matrix.Identity(4), group="rec")
    records_model.sleeve(b, R, Matrix.Identity(4), 0, group="sleeve")
    import mug_model
    mug_model.make_textures(tex)
    mug_model.geometry(b, mug_model.materials(mat, tex), Matrix.Identity(4), group="mug")
    return b.finish()


def auto_weights(rig, ob, P):
    """Bone-heat weights computed on the clothed body alone, copied to the combined mesh."""
    nb = P.body_n
    faces = [f for f, mi in zip(P.f, P.mi) if mi == 0]
    me = bpy.data.meshes.new("WeightTmp")
    me.from_pydata(getattr(P, "weight_v", P.v[:nb]), [], faces)
    tmp = bpy.data.objects.new("WeightTmp", me)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.ops.object.select_all(action="DESELECT")
    tmp.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    w = {}
    zlo, zhi = J["neck"].z + 0.03, J["head"].z + 0.01
    for v in me.vertices:
        f = fsstep(zlo, zhi, v.co.z)
        tot = sum(g.weight for g in v.groups) or 1.0
        for g in v.groups:
            nm = tmp.vertex_groups[g.group].name
            w.setdefault(nm, []).append((v.index, g.weight / tot * (1 - f) + (f if nm == "head" else 0.0)))
        if f > 0 and not any(tmp.vertex_groups[g.group].name == "head" for g in v.groups):
            w.setdefault("head", []).append((v.index, f))
    print("weighted body verts:", sum(1 for v in me.vertices if len(v.groups)), "of", nb)
    bpy.data.objects.remove(tmp)
    for name, lst in w.items():
        vg = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
        for i, wt in lst:
            vg.add([i], wt, "REPLACE")
    ob.parent = rig
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig


# ------------------------------------------------------------------ helper-bone weights
def _sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def helper_weights(ob, P):
    """Weights for the twist, jaw and eyelid bones, split off the weights bone heat gave.

    Bone heat ran with these bones switched off, so here each one takes a share of its
    parent's weight: twist bones by position along the limb, jaw and lids by distance
    from their pivots on the face."""
    me = ob.data
    n = len(me.vertices)
    V = np.array(P.v[:n])
    names = [g.name for g in ob.vertex_groups]
    W = {nm: np.zeros(n) for nm in names}
    for v in me.vertices:
        for g in v.groups:
            W[names[g.group]][v.index] = g.weight
    for nm in ("jaw", "lid_up.L", "lid_up.R", "lid_low.L", "lid_low.R", "forearm_twist.L", "forearm_twist.R",
               "upper_arm_twist.L", "upper_arm_twist.R"):
        if nm not in W:
            ob.vertex_groups.new(name=nm)
            names.append(nm)
            W[nm] = np.zeros(n)

    def move(src, dst, share):
        amt = W[src] * share
        W[src] = W[src] - amt
        W[dst] = W[dst] + amt

    for s, p in (("L", "l"), ("R", "r")):
        # forearm: the half by the wrist follows the hand's turn
        a, b = np.array(J[f"{p}-elbow"]), np.array(J[f"{p}-hand"])
        t = ((V - a) @ (b - a)) / ((b - a) @ (b - a))
        move(f"forearm.{s}", f"forearm_twist.{s}", _sm(0.15, 0.85, t))
        # upper arm: the half by the shoulder holds back some of the arm's turn
        a, b = np.array(J[f"{p}-shoulder"]), np.array(J[f"{p}-elbow"])
        t = ((V - a) @ (b - a)) / ((b - a) @ (b - a))
        move(f"upper_arm.{s}", f"upper_arm_twist.{s}", 1.0 - _sm(0.15, 0.75, t))

    # jaw: lower lip, chin and jawline, fading out toward the ears and down the throat
    hy = J["head"].y
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    below_lip = _sm(LIP_Z + 0.0015, LIP_Z - 0.003, z)           # 1 below the mouth slit
    # the lip split curves up a little at the corners
    corner = np.abs(x) > MOUTH_W * 0.8
    below_lip = np.where(corner, _sm(LIP_Z + 0.004, LIP_Z - 0.012, z), below_lip)
    front = _sm(hy + 0.005, hy - 0.045, y)                       # face, not the back of the head
    side = 1.0 - _sm(0.045, 0.065, np.abs(x))                    # not the ears
    chin_low = LIP_Z - 0.055
    throat = _sm(chin_low - 0.035, chin_low + 0.005, z)          # fade down into the neck
    under = np.where(y > FRONT_Y + 0.045, throat * _sm(FRONT_Y + 0.085, FRONT_Y + 0.045, y), 1.0)
    wj = below_lip * front * side * throat * under
    wj = np.where(np.arange(n) < P.body_n, wj, 0.0)
    move("head", "jaw", wj)
    for tag, w in (("teeth_low", 1.0), ("tongue", 1.0)):
        for i in P.tags.get(tag, []):
            W["jaw"][i] = w
            W["head"][i] = 1.0 - w
    # eyelids: skin around each eye above (upper lid) or below (lower lid) the eye centre
    for sx, s, p in ((1, "L", "l"), (-1, "R", "r")):
        e = np.array(EYE[sx])
        d = V - e
        r = np.linalg.norm(d, axis=1)
        near = 1.0 - _sm(EYE_R + 0.004, EYE_R + 0.011, r)
        infront = _sm(0.0, -0.006, d[:, 1])
        body = np.arange(n) < P.body_n
        up = near * infront * _sm(0.0, 0.004, d[:, 2]) * body
        low = near * infront * _sm(0.0, -0.004, d[:, 2]) * body * 0.7
        move("head", f"lid_up.{s}", up)
        move("head", f"lid_low.{s}", low)
        for i in P.tags.get(f"lashU_{p}", []):
            W[f"lid_up.{s}"][i] = 1.0
            W["head"][i] = 0.0
    for nm in names:
        g = ob.vertex_groups[nm]
        w = W[nm]
        nz = np.nonzero(w > 1e-4)[0]
        z0 = np.nonzero(w <= 1e-4)[0]
        if len(z0):
            g.remove([int(i) for i in z0])
        for i in nz:
            g.add([int(i)], float(w[i]), "REPLACE")
    print("helper weights: jaw", int((W["jaw"] > 0.05).sum()), "lid_up.L", int((W["lid_up.L"] > 0.05).sum()),
          "forearm_twist.L", int((W["forearm_twist.L"] > 0.05).sum()))


def helper_constraints(rig):
    """Twist bones follow their neighbours; baked into the actions with visual keying."""
    pbs = rig.pose.bones
    for s in ("L", "R"):
        c = pbs[f"forearm_twist.{s}"].constraints.new("COPY_ROTATION")
        c.name = "TWIST"
        c.target, c.subtarget = rig, f"hand.{s}"
        c.use_x = c.use_z = False
        c.mix_mode = "ADD"
        c.target_space = c.owner_space = "LOCAL"
        c.influence = 0.6
        c = pbs[f"upper_arm_twist.{s}"].constraints.new("COPY_ROTATION")
        c.name = "TWIST"
        c.target, c.subtarget = rig, f"upper_arm.{s}"
        c.use_x = c.use_z = False
        c.invert_y = True
        c.mix_mode = "ADD"
        c.target_space = c.owner_space = "LOCAL"
        c.influence = 0.5


# ------------------------------------------------------------------ corrective shapes
# (key, parent bone, child bone, which way the child swings, degrees)
CORRECTIVES = []
for _s, _sx in (("L", 1), ("R", -1)):
    CORRECTIVES += [
        (f"fix_elbow.{_s}", f"upper_arm.{_s}", f"forearm.{_s}", (0, -1, 0), 130.0),
        (f"fix_knee.{_s}", f"thigh.{_s}", f"shin.{_s}", (0, 1, 0), 130.0),
        (f"fix_hip.{_s}", "hips", f"thigh.{_s}", (0, -1, 0), 90.0),
        (f"fix_shoulder.{_s}", f"shoulder.{_s}", f"upper_arm.{_s}", (_sx, 0, 0.35), 80.0),
    ]


def _swing(rig, bone, toward, deg):
    """Local rotation that swings a bone toward a world direction by deg degrees."""
    b = rig.data.bones[bone]
    d = (b.tail_local - b.head_local).normalized()
    f = Vector(toward).normalized()
    ax = d.cross(f)
    if ax.length < 1e-6:
        ax = Vector((1, 0, 0))
    rest = b.matrix_local.to_quaternion()
    return rest.inverted() @ Quaternion(ax.normalized(), math.radians(deg)) @ rest


def add_correctives(ob, rig, P):
    """Shape keys that keep joints full when they bend far.

    For each joint: bend it, then push every collapsed vertex back out to the distance it had
    from the bones at rest (skin keeps its volume instead of folding flat), smooth the change,
    and carry it back to rest space through the skinning. The game turns each key on by how far
    the joint is bent."""
    me = ob.data
    nb = P.body_n
    if not me.shape_keys:
        ob.shape_key_add(name="Basis", from_mix=False)
    rest_co = np.array([v.co[:] for v in me.vertices])
    names = [g.name for g in ob.vertex_groups]
    W = np.zeros((len(me.vertices), len(names)))
    for v in me.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    gi = {n: i for i, n in enumerate(names)}
    adj = [set() for _ in range(len(me.vertices))]
    for e in me.edges:
        a, b = e.vertices
        adj[a].add(b)
        adj[b].add(a)
    adj = [list(a) for a in adj]

    def seg_dist(p, a, b):
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        q = a + t[:, None] * ab
        return np.linalg.norm(p - q, axis=1), q

    out = []
    for key, par, child, toward, deg in CORRECTIVES:
        for pb in rig.pose.bones:
            pb.rotation_quaternion = Quaternion()
            pb.location = Vector()
        rig.pose.bones[child].rotation_quaternion = _swing(rig, child, toward, deg)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        em = ev.to_mesh()
        posed = np.array([v.co[:] for v in em.vertices])
        ev.to_mesh_clear()
        # region: skin weighted to either bone (twist helpers count with their parent)
        cols = [gi[n] for n in names if n in (par, child) or n == child.replace("forearm", "forearm_twist")
                or n == par.replace("upper_arm", "upper_arm_twist")]
        wsum = W[:, cols].sum(1)
        bp, bc = rig.data.bones[par], rig.data.bones[child]
        rp = (np.array(bp.head_local), np.array(bp.tail_local))
        rc = (np.array(bc.head_local), np.array(bc.tail_local))
        Mp = rig.pose.bones[par].matrix @ bp.matrix_local.inverted()
        Mc = rig.pose.bones[child].matrix @ bc.matrix_local.inverted()
        pp = (np.array(Mp @ bp.head_local), np.array(Mp @ bp.tail_local))
        pc = (np.array(Mc @ bc.head_local), np.array(Mc @ bc.tail_local))
        joint = np.array(bc.head_local)
        reach = max(0.15, 0.6 * min(np.linalg.norm(rp[1] - rp[0]), np.linalg.norm(rc[1] - rc[0])))
        idx = np.nonzero((wsum > 0.05) & (np.arange(len(rest_co)) < nb)
                         & (np.linalg.norm(rest_co - joint, axis=1) < reach))[0]
        R = rest_co[idx]
        Q = posed[idx]
        d0p, _ = seg_dist(R, *rp)
        d0c, _ = seg_dist(R, *rc)
        d0 = np.minimum(d0p, d0c)
        d1p, qp = seg_dist(Q, *pp)
        d1c, qc = seg_dist(Q, *pc)
        near = np.where((d1p < d1c)[:, None], qp, qc)
        d1 = np.minimum(d1p, d1c)
        dirn = (Q - near) / (d1[:, None] + 1e-9)
        grow = np.clip(d0 - d1, 0, 0.025)
        fall = 1 - _sm(reach * 0.6, reach, np.linalg.norm(R - joint, axis=1))
        D = np.zeros_like(posed)
        D[idx] = dirn * (grow * fall)[:, None]
        # smooth the change so it never shows a hard edge
        for _ in range(4):
            Dn = D.copy()
            for i in idx:
                a = adj[i]
                if a:
                    Dn[i] = D[i] * 0.5 + D[a].mean(0) * 0.5
            D = Dn
        # back to rest space through the blended bone matrices
        mats = {}
        for n in names:
            b = rig.data.bones.get(n)
            if b is not None and b.use_deform:
                mats[n] = np.array((rig.pose.bones[n].matrix @ b.matrix_local.inverted()).to_3x3())
        Drest = np.zeros_like(D)
        for i in idx:
            A = np.zeros((3, 3))
            tot = 0.0
            for j in np.nonzero(W[i] > 0)[0]:
                g, w = names[j], W[i, j]
                if g in mats:
                    A += w * mats[g]
                    tot += w
            if tot > 0:
                Drest[i] = np.linalg.solve(A / tot, D[i])
        sk = ob.shape_key_add(name=key, from_mix=False)
        co = rest_co + Drest
        sk.data.foreach_set("co", co.ravel())
        out.append((key, int((np.linalg.norm(Drest, axis=1) > 0.001).sum()), float(np.linalg.norm(Drest, axis=1).max())))
    for pb in rig.pose.bones:
        pb.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()
    print("correctives:", out)
    return out


def corrective_table(rig):
    """What the game needs to drive the keys: the swing direction in the parent's rest space."""
    tab = []
    for key, par, child, toward, deg in CORRECTIVES:
        bp, bc = rig.data.bones[par], rig.data.bones[child]
        d = (bc.tail_local - bc.head_local).normalized()
        f = Vector(toward).normalized()
        swing_dir = (f - d * d.dot(f)).normalized()
        inv = bp.matrix_local.to_3x3().inverted()
        tab.append({"key": key, "parent": par, "bone": child, "deg": deg,
                    "rest_dir": list(inv @ d), "swing_dir": list(inv @ swing_dir)})
    return tab
