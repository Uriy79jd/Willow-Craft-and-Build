"""Character v3 ("Juniper") built on the MakeHuman base mesh (CC0, art/makehuman/).

One skinned mesh "Body" holds: body with painted-on clothes (inflated where clothed),
eyes, lashes, teeth, tongue, shoes, hair and tears. Shape keys:
  face:   Blink Smile Sad Angry MouthOpen BrowsUp EyesWide Cry
  body:   Heavy Thin Tall Short Muscular   (for the character editor later)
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
SLIDERS = {
    "Heavy": {"macrodetails_universal-female-young-averagemuscle-maxweight.target": 1.0,
              "macrodetails_universal-female-young-averagemuscle-minweight.target": -0.3},
    "Thin": {"macrodetails_universal-female-young-averagemuscle-minweight.target": 0.7},
    "Tall": {"macrodetails_height_female-young-averagemuscle-averageweight-maxheight.target": 0.6},
    "Short": {"macrodetails_height_female-young-averagemuscle-averageweight-minheight.target": 0.6,
              "macrodetails_height_female-young-averagemuscle-averageweight-maxheight.target": -0.11},
    "Muscular": {"macrodetails_universal-female-young-maxmuscle-averageweight.target": 0.8},
}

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


def _bone_list():
    B = [
        ("root", (0, 0, 0), (0, 0, 0.15), None),
        ("hips", J["pelvis"], J["spine-3"], "root"),
        ("spine", J["spine-3"], J["spine-1"], "hips"),
        ("chest", J["spine-1"], J["neck"], "spine"),
        ("neck", J["neck"], J["head"], "chest"),
        ("head", J["head"], J["head-2"], "neck"),
    ]
    for s, side, p in ((1, "L", "l"), (-1, "R", "r")):
        B += [
            (f"upper_arm.{side}", J[f"{p}-shoulder"], J[f"{p}-elbow"], "chest"),
            (f"forearm.{side}", J[f"{p}-elbow"], J[f"{p}-hand"], f"upper_arm.{side}"),
            (f"hand.{side}", J[f"{p}-hand"], J[f"{p}-finger-3-4"], f"forearm.{side}"),
            (f"thigh.{side}", J[f"{p}-upper-leg"], J[f"{p}-knee"], "hips"),
            (f"shin.{side}", J[f"{p}-knee"], J[f"{p}-ankle"], f"thigh.{side}"),
            (f"foot.{side}", J[f"{p}-ankle"], J[f"{p}-toe-3-1"], f"shin.{side}"),
        ]
    wr = J["r-hand"]
    B += [
        ("prop_book", wr, wr + Vector((0, -0.06, 0)), "hand.R"),
        ("prop_food", wr, wr + Vector((0, -0.06, -0.01)), "hand.R"),
        ("prop_can", wr, wr + Vector((0, -0.06, -0.02)), "hand.R"),
    ]
    return [(n, tuple(h), tuple(t), p) for n, h, t, p in B]


BONES = _bone_list()
_ua = J["l-elbow"] - J["l-shoulder"]
ARM_ANG = math.degrees(math.atan2(_ua.x, -_ua.z))
ARM_FWD = math.degrees(math.atan2(-_ua.y, -_ua.z))
ARM_OUT = 12 - ARM_ANG


# ------------------------------------------------------------------ classification
SEGS = {n: (np.array(h), np.array(t)) for n, h, t, p in BONES if not n.startswith("prop") and n != "root"}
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


def zones(P, bi, bt):
    """0 skin, 1 tee, 2 jeans, 3 sock."""
    names = np.array(SEG_NAMES)[bi]
    z = P[:, 2]
    out = np.zeros(len(P), int)
    torso = np.isin(names, ["hips", "spine", "chest", "neck"])
    neckline = Z_NECK - np.where(P[:, 1] < 0, 0.045 * gauss(P[:, 0], 0.06) + 0.01, 0.0)
    tee = (torso & (z < neckline) & (z >= Z_WAIST)) | (np.char.startswith(names, "upper_arm") & (bt < SLEEVE_T))
    jeans = (torso & (z < Z_WAIST)) | np.char.startswith(names, "thigh") | (np.char.startswith(names, "shin") & (z > Z_HEM))
    sock = (np.char.startswith(names, "shin") | np.char.startswith(names, "foot")) & (z <= Z_HEM)
    out[tee] = 1
    out[jeans] = 2
    out[sock] = 3
    return out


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


def paint_body(tex_dir, verts, uvs, faces, size=2048, ao=None):
    pos, nor, cov, att = rasterize(verts, uvs, faces, size, ao)
    idx = np.nonzero(cov)
    P = pos[idx]
    N = nor[idx]
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    bi, bt, bd = nearest_bone(P)
    zn = zones(P, bi, bt)
    names = np.array(SEG_NAMES)[bi]
    col = np.zeros((len(P), 3))
    nz = _noise((size, size), 48, 1)[idx]
    nz2 = _noise((size, size), 200, 2)[idx]

    # --- skin
    skin = SKIN + nz[:, None] * 4 + nz2[:, None] * 2.5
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
        bz = ez + 0.0185 + 0.0075 * np.sin(np.pi * np.minimum(1.0, t * 1.25)) - 0.004 * t
        width = 0.0027 * (1 - 0.6 * t) + 0.0007
        inb = (bx > 0.009) & (bx < 0.058)
        dist = np.abs(z - bz)
        strokes = 0.9 + 0.1 * np.sin(bx * 900)
        mix(face & inb, (66, 38, 28), np.clip(1.4 - dist / width, 0, 1) ** 0.7 * strokes * sstep(0.0, 0.004, bx - 0.009)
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
    tee_col = np.array((236, 226, 206), float) + nz[:, None] * 5
    col[tee] = tee_col[tee]
    # painted folds on the tee: soft diagonal strokes
    folds = np.clip(nz * 0.6 + np.sin(z * 90 + x * 40 + nz * 2.5) * 0.5 - 0.55, 0, 1)
    mix(tee, (204, 192, 174), folds * 0.6)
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
    denim = np.array((112, 140, 176), float) + nz[:, None] * 6 + nz2[:, None] * 5
    # diagonal twill texture
    tw = np.sin((x + z) * 2600 + nz2) * 4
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

    # ---- painted shading: soft occlusion in warm shadow tones, a gentle top light, brush strokes
    A = att[idx]
    names_low = names
    a = np.clip((1.0 - A) * 1.15, 0, 1) ** 0.9
    shadow = col * np.array((0.74, 0.58, 0.56))
    col = col * (1 - a[:, None]) + shadow * a[:, None]
    col *= (1.0 + 0.07 * N[:, 2] / (np.linalg.norm(N, axis=1) + 1e-9))[:, None]
    stroke = _brush_strokes(size)[idx]
    col *= (1.0 + np.where(zn == 0, 0.025, 0.08) * stroke)[:, None]
    img = np.zeros((size, size, 3))
    img[idx] = col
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
    out = Image.fromarray(img.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    out.save(os.path.join(tex_dir, "juniper_body.png"))
    return zones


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
    push = np.select([zn == 1, zn == 2, zn == 3], [0.0045, 0.0028, 0.0012], 0.0)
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
        lam = np.where(zn == 1, 0.5, np.where(zn == 2, 0.3, 0.0))
        Q = Q + (avg - Q) * lam[:, None] * cloth[:, None]
    # tuck the feet in so the shoes cover them
    feet = BV[:, 2] < J["l-ankle"].z - 0.004
    Q[feet] -= vn[feet] * 0.005
    BV2 = Q
    if paint:
        uvs = M.VT
        bf = [[remap[v] for v in vs] for vs, ts in body_faces]
        ao = vertex_ao(BV2, bf, vn)
        paint_body(tex_dir, BV2, uvs, [(f, ts) for f, (vs, ts) in zip(bf, body_faces)], ao=ao)

    P = Parts()
    MATS = ["Body", "Eye", "Lash", "Teeth", "Tongue", "Shoe", "Sole", "HairBase", "HairA", "HairB", "HairC", "Tear",
            "MouthInside", "ShoeToe", "ShoeTrim", "Lace"]
    MI = {n: i for i, n in enumerate(MATS)}
    P.add(BV2, [[remap[v] for v in vs] for vs, ts in body_faces],
          [[tuple(M.VT[t]) for t in ts] for vs, ts in body_faces], MI["Body"], None, tag="body")
    P.body_n = len(BV2)
    P.body_src = np.array(bidx)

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


def _shoes(P, BV, zn, vn, MI):
    """Canvas sneakers lofted around the foot: convex slices, so the toes never show through."""
    NA = 28
    for s, p, side in ((1, "l", "L"), (-1, "r", "R")):
        ank = J[f"{p}-ankle"]
        sel = BV[(BV[:, 2] < ank.z + 0.03) & (np.sign(BV[:, 0]) == s) & (np.abs(BV[:, 0] - ank.x) < 0.09)]
        ctr = Vector((float(sel[:, 0].mean()), float(sel[:, 1].mean()), 0))
        levels = [0.014, 0.024, 0.036, 0.048, 0.06, 0.072, 0.08]
        rings = []
        for k, zl in enumerate(levels):
            band = sel[np.abs(sel[:, 2] - zl) < 0.008]
            if len(band) < 8:
                band = sel[sel[:, 2] < zl + 0.01]
            c = np.array((band[:, 0].mean(), band[:, 1].mean()))
            grow = 0.0055 if k < len(levels) - 1 else 0.004
            ring = []
            for a in range(NA):
                ang = 2 * math.pi * a / NA
                d = np.array((math.cos(ang), math.sin(ang)))
                r = ((band[:, :2] - c) @ d).max() + grow
                ring.append(Vector((c[0] + d[0] * r, c[1] + d[1] * r, zl)))
            rings.append(ring)
        # smooth each ring a little so it reads as one soft shape
        for ring in rings:
            pts = [q.copy() for q in ring]
            for a in range(NA):
                ring[a] = (pts[a - 1] + pts[a] * 2 + pts[(a + 1) % NA]) / 4
        verts = [q for ring in rings for q in ring]
        faces = []
        for k in range(len(rings) - 1):
            for a in range(NA):
                b = (a + 1) % NA
                faces.append([k * NA + a, k * NA + b, (k + 1) * NA + b, (k + 1) * NA + a])
        faces.append(list(range(NA))[::-1])
        toe = J[f"{p}-toe-3-1"]
        fwd = Vector((toe.x - ank.x, toe.y - ank.y, 0)).normalized()
        cap = [f for f in faces[:-1] if f[0] // NA <= 2 and
               (verts[f[0]] - ctr).normalized().dot(fwd) > 0.55]
        rest = [f for f in faces if f not in cap]
        P.add(verts, rest, None, MI["Shoe"], f"foot.{side}", tag=f"shoe_{p}")
        P.add(verts, cap, None, MI["ShoeToe"], f"foot.{side}", tag=f"shoe_{p}")
        # padded collar
        top = rings[-1] + [rings[-1][0]]
        _ribbon(P, top, [Vector((0, 0, 1))] * len(top), [0.0035] * len(top), [0.0035] * len(top),
                MI["ShoeTrim"], seg=6, tag=f"shoe_{p}", group=f"foot.{side}")
        # laces across the instep
        for k in range(3):
            lv = 3 + k
            ring = rings[min(lv, len(rings) - 2)]
            best = max(range(NA), key=lambda a: (ring[a] - ctr).normalized().dot(fwd))
            c = ring[best]
            sd = fwd.cross(Vector((0, 0, 1))).normalized()
            pts = [c + sd * (u * 0.011) + Vector((0, 0, 0.002 - 0.003 * u * u)) for u in (-1, -0.5, 0, 0.5, 1)]
            _ribbon(P, pts, [Vector((0, 0, 1))] * 5, [0.0018] * 5, [0.0012] * 5, MI["Lace"], seg=6,
                    tag=f"shoe_{p}", group=f"foot.{side}")
        # rubber sole
        sv = []
        for zl in (0.0, 0.019):
            for q in rings[0]:
                d = Vector((q.x - ctr.x, q.y - ctr.y, 0))
                sv.append(Vector((q.x, q.y, zl)) + d.normalized() * 0.002)
        sf = [[a, (a + 1) % NA, NA + (a + 1) % NA, NA + a] for a in range(NA)]
        sf += [list(range(NA))[::-1], list(range(NA, 2 * NA))]
        P.add(sv, sf, None, MI["Sole"], f"foot.{side}", tag=f"sole_{p}")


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
        # keep the feet on the ground
        D[:, 2] -= Dmh[M.body_idx][:, 2].min() if name in ("Tall", "Short") else 0.0
        key(name, D)
    return [k.name for k in me.shape_keys.key_blocks]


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
    from blender_kit import Builder
    wr = J["r-hand"]
    fd = (J["r-finger-3-4"] - wr).normalized()
    side = fd.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(fd).normalized()

    def P(a, s, u):
        return wr + fd * a + side * s + up * u
    b = Builder("Props")
    b.cur_group = "prop_book"
    for sgn in (-1, 1):
        b.box(P(0.07, sgn * 0.05, -0.03), (0.1, 0.008, 0.14), Ms["book"])
        b.box(P(0.07, sgn * 0.047, -0.037), (0.09, 0.006, 0.13), Ms["page"])
    b.cur_group = "prop_food"
    b.sphere(P(0.075, 0.0, -0.035), (0.034, 0.034, 0.032), Ms["apple"], seg=12, rings=8)
    b.cyl(P(0.075, 0.0, 0.0), 0.004, 0.02, Ms["belt"], seg=6)
    b.cur_group = "prop_can"
    c = P(0.07, 0.0, -0.06)
    b.cyl(c - Vector((0, 0, 0.12)), 0.06, 0.13, Ms["can"], seg=16)
    b.tube([c + Vector((0, -0.05, -0.1)), c + Vector((0, -0.13, -0.04)), c + Vector((0, -0.17, 0.0))], 0.01,
           Ms["can"], seg=8)
    b.cur_group = None
    return b.finish()


def auto_weights(rig, ob, P):
    """Bone-heat weights computed on the clothed body alone, copied to the combined mesh."""
    nb = P.body_n
    faces = [f for f, mi in zip(P.f, P.mi) if mi == 0]
    me = bpy.data.meshes.new("WeightTmp")
    me.from_pydata(P.v[:nb], [], faces)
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
