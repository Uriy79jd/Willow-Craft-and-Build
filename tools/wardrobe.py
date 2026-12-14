"""Switchable outfits for Juniper.

Every piece is its own skinned mesh so the game can put it on or take it off:
  Outfit_Tee, Outfit_Jeans       the everyday tee and jeans (shells of the body, painted in outfit_tee_jeans.png)
  Outfit_PuffTop                 dusty rose puff-sleeve top with a smocked bodice (outfit_puff_top.png)
  Outfit_Jacket                  mustard corduroy jacket, open front, lined (outfit_jacket.png)
  Outfit_Skirt                   sage linen A-line skirt with soft gathers (outfit_skirt.png)
  Outfit_SunHat                  straw sun hat with a rust ribbon and bow (outfit_hat.png)

Body-shell garments copy the body's UVs, bone weights and shape keys (body sliders and joint correctives)
vertex by vertex, so they bend, fatten and stretch exactly like the skin under them. The body itself is
split into material slots by which garments fully cover each face, so the game can hide the covered skin.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector, Quaternion
from PIL import Image, ImageFilter

import mh_char as mh

INK = (58, 36, 30)
GARMENTS = ("Tee", "Jeans", "PuffTop", "Jacket", "Skirt", "SunHat")
# which body regions each garment hides (body-shell garments only)
HIDES = {"Tee": "tee", "Jeans": "jeans", "PuffTop": "puff", "Jacket": "jacket"}


def _sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ body shells
def _vertex_masks(P):
    nb = P.body_n
    V = np.array(P.v[:nb])
    return mh.garment_masks(V, P.body_bi, P.body_bt)


def _body_faces(P):
    nf = P.body_nf
    return P.f[:nf], P.uv[:nf]


def _adjacency(n, faces):
    adj = [set() for _ in range(n)]
    for f in faces:
        for i in range(len(f)):
            adj[f[i]].add(f[(i + 1) % len(f)])
            adj[f[i]].add(f[i - 1])
    return adj


def shell(P, mask, offset, smooth=4, lam=0.45, lining=None, lip=None, min_frac=0.7):
    """Faces of the body whose vertices are all in `mask`, pushed out along the normal by `offset`
    (per body vertex), relaxed so the anatomy underneath softens, with a hem that turns in toward the body.
    Returns dict(v, f, uv, mi, src)."""
    faces, uvs = _body_faces(P)
    V = np.array(P.v[:P.body_n])
    vn = P.body_vn
    # every face that touches the garment: the texture's alpha trims it to the exact hem
    sel = [k for k, f in enumerate(faces) if any(mask[i] for i in f)]
    used = sorted({i for k in sel for i in faces[k]})
    rm = {v: i for i, v in enumerate(used)}
    F = [[rm[i] for i in faces[k]] for k in sel]
    UV = [list(uvs[k]) for k in sel]
    src = np.array(used)
    off = np.asarray(offset, float)[src]
    Q = V[src] + vn[src] * off[:, None]
    # boundary: edges used by one face only
    ec = {}
    for f in F:
        for i in range(len(f)):
            e = (min(f[i], f[i - 1]), max(f[i], f[i - 1]))
            ec[e] = ec.get(e, 0) + 1
    bnd = np.zeros(len(src), bool)
    for (a, b), c in ec.items():
        if c == 1:
            bnd[a] = bnd[b] = True
    adj = _adjacency(len(src), F)
    for _ in range(smooth):
        avg = np.array([Q[list(a)].mean(0) if a else Q[i] for i, a in enumerate(adj)])
        Q = Q + (avg - Q) * (lam * ~bnd)[:, None]
        # never closer to the skin than most of the offset
        d = ((Q - V[src]) * vn[src]).sum(1)
        lo = off * min_frac
        Q = Q + vn[src] * np.maximum(lo - d, 0.0)[:, None]
    out = {"v": list(map(tuple, Q)), "f": [list(f) for f in F], "uv": [list(u) for u in UV], "mi": [0] * len(F), "src": list(src)}
    # hem: an inward lip (or the lining) so the edge has thickness
    bedges = []
    for f in F:
        for i in range(len(f)):
            a, b = f[i - 1], f[i]
            if ec[(min(a, b), max(a, b))] == 1:
                bedges.append((a, b))
    uv_of = {}
    for f, uv in zip(F, UV):
        for vi, t in zip(f, uv):
            uv_of[vi] = t
    n0 = len(out["v"])
    if lining is not None:
        # lining: second skin just inside, faces reversed, material 1
        Ql = V[src] + vn[src] * (off * lining)[:, None] + (Q - V[src] - vn[src] * off[:, None]) * 0.9
        out["v"] += list(map(tuple, Ql))
        out["src"] += list(src)
        for f, uv in zip(F, UV):
            out["f"].append([n0 + i for i in f[::-1]])
            out["uv"].append(list(uv[::-1]))
            out["mi"].append(1)
        inner = {i: n0 + i for i in range(len(src))}
    elif lip is None:
        bedges = []
        inner = {}
    else:
        inner = {}
        bv = sorted({a for e in bedges for a in e})
        for i in bv:
            inner[i] = len(out["v"])
            out["v"].append(tuple(V[src[i]] + vn[src[i]] * lip))
            out["src"].append(src[i])
    for a, b in bedges:
        out["f"].append([b, a, inner[a], inner[b]])
        out["uv"].append([uv_of[b], uv_of[a], uv_of[a], uv_of[b]])
        out["mi"].append(0)
    print(f"shell: {len(F)} faces, {len(bedges)} hem edges")
    return out


def _offsets(P):
    """Per body vertex offsets for each body-shell garment, with the shaping (puffs, ease) built in."""
    nb = P.body_n
    V = np.array(P.v[:nb])
    names = np.array(mh.SEG_NAMES)[P.body_bi]
    bt = P.body_bt
    uarm = np.char.startswith(names, "upper_arm")
    o = {}
    o["tee"] = np.full(nb, 0.0045) + 0.003 * _sstep(mh.SLEEVE_T - 0.15, mh.SLEEVE_T, bt) * uarm
    o["jeans"] = np.full(nb, 0.0030)
    # puff sleeves: a full round puff that rises over the shoulder and gathers into an elastic cuff
    t = np.clip(bt / mh.PUFF_T, 0, 1)
    puff = 0.026 * np.sin(np.pi * np.clip(t * 1.05, 0, 1)) ** 0.75
    gather = np.zeros(nb)
    for side in ("L", "R"):
        m = names == f"upper_arm.{side}"
        ang, _ = mh._around(V, f"upper_arm.{side}")
        gather[m] = (0.5 + 0.5 * np.sin(ang[m] * 8)) * 0.004
    o["puff"] = np.full(nb, 0.0050) + uarm * (puff + gather * np.sin(np.pi * t))
    # jacket: roomy, more ease in the sleeves
    farm = np.char.startswith(names, "forearm")
    o["jacket"] = np.full(nb, 0.0115) + 0.002 * uarm + 0.003 * farm
    return o


# ------------------------------------------------------------------ skirt (lathe)
def skirt_geometry(P, n_ang=128, V=None, dz_top=0.0, dz_hem=0.0):
    """V: body vertices to fit (default: the rest body); dz_*: how far the waist and knee moved."""
    V = np.array(P.v[:P.body_n]) if V is None else V
    z_top = mh.Z_WAIST + 0.032 + dz_top
    z_hem = mh.J["l-knee"].z + 0.115 + dz_hem
    near = np.abs(V[:, 2] - mh.Z_WAIST) < 0.02
    cy = float(V[near, 1].mean())
    names = np.array(mh.SEG_NAMES)[P.body_bi]
    bd = P.body_bd
    # torso and legs only: the hands hang beside the hips and must not widen the skirt
    keep = (np.isin(names, ["hips", "spine", "chest"]) & (bd < 0.17)) | \
           (np.isin(names, ["thigh.L", "thigh.R", "shin.L", "shin.R"]) & (bd < 0.10))
    keep &= np.abs(V[:, 0]) < 0.21
    V = V[keep]
    ang = np.arctan2(V[:, 0], -(V[:, 1] - cy))
    rad = np.hypot(V[:, 0], V[:, 1] - cy)
    th = np.linspace(-np.pi, np.pi, n_ang, endpoint=False)
    zs = np.concatenate([np.linspace(z_top, z_top - 0.03, 4), np.linspace(z_top - 0.03, z_hem, 26)[1:]])
    rings = []
    prev = None
    for k, z in enumerate(zs):
        slab = np.abs(V[:, 2] - z) < 0.012
        rb = np.zeros(n_ang)
        for j, t in enumerate(th):
            d = np.abs((ang[slab] - t + np.pi) % (2 * np.pi) - np.pi)
            m = d < 0.12
            rb[j] = rad[slab][m].max() if m.any() else (prev[j] if prev is not None else 0.1)
        # smooth around
        for _ in range(3):
            rb = 0.25 * np.roll(rb, 1) + 0.5 * rb + 0.25 * np.roll(rb, -1)
        band = k < 4
        r = rb + (0.0065 if band else 0.012)
        if prev is not None and not band:
            dz = zs[k - 1] - z
            r = np.maximum(r, prev + 0.20 * dz)
            # the skirt hangs: below the hips it never gets narrower
            r = np.maximum(r, prev)
        prev = r
        rings.append(r)
    R = np.array(rings)
    # soft gathers below the waistband, deeper toward the hem
    depth = _sstep(z_top - 0.03, z_top - 0.16, zs) * 0.004 + _sstep(z_top - 0.12, z_hem, zs) * 0.007
    R2 = R + depth[:, None] * (0.5 + 0.5 * np.sin(th[None, :] * 22))
    verts, uvs = [], []
    for k, z in enumerate(zs):
        for j, t in enumerate(th):
            verts.append((R2[k, j] * math.sin(t), cy - R2[k, j] * math.cos(t), z))
    # hem turn-up: one ring folded inside
    k = len(zs) - 1
    for j, t in enumerate(th):
        r = R2[k, j] - 0.004
        verts.append((r * math.sin(t), cy - r * math.cos(t), z_hem + 0.012))
    nr = len(zs) + 1
    faces, fuv = [], []
    for k in range(nr - 1):
        for j in range(n_ang):
            j2 = (j + 1) % n_ang
            a, b = k * n_ang + j, k * n_ang + j2
            c, d = (k + 1) * n_ang + j2, (k + 1) * n_ang + j
            faces.append([a, d, c, b])
            u0, u1 = j / n_ang, (j + 1) / n_ang
            v0 = 1 - min(k, nr - 2) / (nr - 2) * 0.96
            v1 = 1 - min(k + 1, nr - 2) / (nr - 2) * 0.96 - (0.03 if k + 1 == nr - 1 else 0.0)
            fuv.append([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    return verts, faces, fuv, dict(z_top=z_top, z_hem=z_hem, n_ang=n_ang, th=th, zs=zs)


def paint_skirt(tex_dir, info, size=1024):
    H = W = size
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:H, 0:W]
    u = (xx + 0.5) / W
    v = 1 - (yy + 0.5) / H          # 1 = waist, 0.04 = hem, below that the turn-up
    nz = np.array(Image.fromarray((rng.normal(0, 1, (40, 40)) * 30 + 128).clip(0, 255).astype(np.uint8))
                  .resize((W, H), Image.BICUBIC), float) / 30 - 128 / 30
    base = np.array((152, 170, 132), float)
    img = np.ones((H, W, 3)) * base + nz[..., None] * 2.0
    # linen slub: fine horizontal and vertical flecks
    slub = np.array(Image.fromarray((rng.normal(0, 1, (H // 2, 24)) * 30 + 128).clip(0, 255).astype(np.uint8))
                    .resize((W, H), Image.BICUBIC), float) / 30 - 128 / 30
    img += slub[..., None] * 1.6
    th = (u * 2 - 1) * np.pi
    nr = len(info["zs"])
    frac = 1 - v  # 0 at waist
    z = info["z_top"] + (info["z_hem"] - info["z_top"]) * np.clip(frac / 0.96, 0, 1)
    band = frac < 3 / (nr - 1 + 1) * 0.96 * (nr / (nr)) + 0.0
    zb = info["z_top"] - 0.03
    band = z > zb

    def mix(m, c, a):
        a = np.clip(a, 0, 1) * m
        img[:] = img * (1 - a[..., None]) + np.asarray(c, float) * a[..., None]

    # gathers: ink in the troughs, flat shadow beside them
    s = np.sin(th * 22)
    g = _sstep(zb, zb - 0.12, z)
    mix(~band, (128, 146, 110), 0.55 * _sstep(-0.35, -0.75, s) * g)
    tr = np.abs(((th * 22 / (2 * np.pi) - 0.75) % 1.0) - 0.5) * 2 * np.pi / 22 * 0.25  # ~metres from trough
    mix(~band, INK, 0.55 * np.clip(1.4 - tr / (0.0009 * (0.4 + g)), 0, 1) * g * _sstep(zb - 0.01, zb - 0.06, z))
    mix(~band, (174, 190, 154), 0.35 * _sstep(0.6, 0.95, s) * g)
    # waistband with ink edges and a button at her left side
    mix(band, (138, 156, 118), 0.6)
    mix(np.ones_like(band), INK, 0.9 * np.exp(-((z - zb) / 0.0012) ** 2))
    mix(np.ones_like(band), INK, 0.8 * np.exp(-((z - info["z_top"] + 0.001) / 0.0011) ** 2))
    bx = np.abs(((th - np.pi / 2 + np.pi) % (2 * np.pi)) - np.pi) * 0.13
    r = np.hypot(bx, z - (info["z_top"] - 0.015))
    mix(band, (236, 226, 206), _sstep(0.0062, 0.0050, r))
    mix(band, INK, 0.8 * np.exp(-((r - 0.0057) / 0.0006) ** 2))
    # hem: stitch line and the turned-up edge
    zh = info["z_hem"]
    mix(~band, INK, 0.9 * np.exp(-((z - zh) / 0.0013) ** 2) * (frac < 0.97))
    dash = (np.sin(th * 260) > 0).astype(float)
    mix(~band, INK, 0.5 * dash * np.exp(-((z - (zh + 0.011)) / 0.0007) ** 2))
    mix(frac > 0.96, (136, 152, 116), 1.0)
    out = Image.fromarray(img.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.4))
    out.save(os.path.join(tex_dir, "outfit_skirt.png"))


def skirt_weights(verts, info):
    z_top, z_hem = info["z_top"], info["z_hem"]
    zhip = mh.J["pelvis"].z
    W = []
    for x, y, z in verts:
        a = float(_sstep(zhip + 0.02, z_hem, z))
        cl = float(np.clip(0.5 + x / 0.34, 0, 1))
        cl = cl * cl * (3 - 2 * cl)
        legs = 0.5 * a
        top = float(_sstep(z_top - 0.04, z_top, z))
        w = {"thigh.L": legs * cl, "thigh.R": legs * (1 - cl)}
        rest = 1 - legs
        w["hips"] = rest * (1 - 0.6 * top)
        w["spine"] = rest * 0.6 * top
        W.append(w)
    return W


# ------------------------------------------------------------------ sun hat (lathe)
def hat_geometry(hair_points, n_ang=96):
    HC = Vector(mh.HC)
    tilt = Quaternion((1, 0, 0), math.radians(-11))   # top tips back, the front brim lifts off the face
    up = tilt @ Vector((0, 0, 1))
    c0 = HC + Vector((0, 0.008, 0.012))
    fwd = tilt @ Vector((0, -1, 0))
    side = up.cross(fwd).normalized()
    pts = np.array(hair_points)
    rel = pts - np.array(c0)
    h = rel @ np.array(up)
    pr = rel - h[:, None] * np.array(up)
    pr_r = np.linalg.norm(pr, axis=1)
    keep = (h > -0.01) & (pr_r < 0.14)
    hs = np.linspace(0.0, 0.16, 24)
    need = np.zeros(len(hs))
    for k, hh in enumerate(hs):
        m = keep & (np.abs(h - hh) < 0.008)
        need[k] = pr_r[m].max() if m.any() else 0.0
    rc0 = max(need[:3].max(), 0.085) + 0.008
    # crown: a soft round dome that clears the hair everywhere
    crown_h = 0.0
    for k in range(len(hs)):
        if need[k] > 0.02:
            crown_h = hs[k]
    crown_h = max(crown_h + 0.016, 0.105)
    prof = []                      # (radius, height) from brim edge over the crown to the top
    brim_r = rc0 + 0.125
    for k in range(9):            # brim, outer edge in
        t = k / 8
        r = brim_r + (rc0 - brim_r) * t
        droop = -0.028 * (1 - t) ** 1.6
        prof.append((r, droop))
    for k in range(1, 15):        # crown wall and dome
        t = k / 14
        r = rc0 * (1 - 0.06 * t) if t < 0.55 else rc0 * 0.94 * math.cos((t - 0.55) / 0.45 * math.pi / 2) ** 0.65
        hh = crown_h * (t / 0.55 * 0.72 if t < 0.55 else 0.72 + 0.28 * math.sin((t - 0.55) / 0.45 * math.pi / 2))
        prof.append((max(r, 0.004), hh))
    # make sure the crown clears the hair at every height
    prof2 = []
    for r, hh in prof:
        k = int(np.clip(round(hh / 0.16 * 23), 0, 23))
        if hh > 0.002 and need[k] > 0:
            r = max(r, need[k] + 0.006)
        prof2.append((r, hh))
    prof = prof2
    verts, faces, uvs = [], [], []
    th = np.linspace(0, 2 * np.pi, n_ang, endpoint=False)
    wave = lambda t: 0.007 * math.sin(5 * t + 0.6) + 0.003 * math.sin(9 * t)

    def P(r, hh, t, rim):
        rr = r + (wave(t) * rim)
        d = side * math.sin(t) + fwd * math.cos(t)
        return tuple(c0 + d * rr + up * (hh + 0.006 * rim * math.sin(3 * t)))

    total = 0.0
    lens = [0.0]
    for a, b in zip(prof[:-1], prof[1:]):
        total += math.hypot(b[0] - a[0], b[1] - a[1])
        lens.append(total)
    # top surface
    for k, (r, hh) in enumerate(prof):
        rim = max(0.0, 1 - k / 8)
        for t in th:
            verts.append(P(r, hh, t, rim))
    nr = len(prof)
    for k in range(nr - 1):
        for j in range(n_ang):
            j2 = (j + 1) % n_ang
            faces.append([k * n_ang + j, k * n_ang + j2, (k + 1) * n_ang + j2, (k + 1) * n_ang + j])
            v0, v1 = 0.5 + 0.5 * lens[k] / total, 0.5 + 0.5 * lens[k + 1] / total
            uvs.append([(j / n_ang, v0), ((j + 1) / n_ang, v0), ((j + 1) / n_ang, v1), (j / n_ang, v1)])
    # underside of the brim, a little below, and the rim joining them
    base = len(verts)
    for k in range(9):
        r, hh = prof[k]
        rim = max(0.0, 1 - k / 8)
        for t in th:
            p = Vector(P(r, hh, t, rim)) - up * 0.004
            verts.append(tuple(p))
    for k in range(8):
        for j in range(n_ang):
            j2 = (j + 1) % n_ang
            faces.append([base + k * n_ang + j, base + (k + 1) * n_ang + j, base + (k + 1) * n_ang + j2, base + k * n_ang + j2])
            v0, v1 = 0.05 + 0.4 * k / 8, 0.05 + 0.4 * (k + 1) / 8
            uvs.append([(j / n_ang, v0), (j / n_ang, v1), ((j + 1) / n_ang, v1), ((j + 1) / n_ang, v0)])
    for j in range(n_ang):
        j2 = (j + 1) % n_ang
        faces.append([j, base + j, base + j2, j2])
        uvs.append([(j / n_ang, 0.5), (j / n_ang, 0.48), ((j + 1) / n_ang, 0.48), ((j + 1) / n_ang, 0.5)])
    # ribbon band around the base of the crown
    rv, rf, ruv = [], [], []
    k_base = 9
    for j, t in enumerate(th):
        for hh in (0.004, 0.030):
            k = int(np.clip(k_base + round(hh / (crown_h * 0.72 / 0.55) * 14), k_base, nr - 1))
            r = prof[min(k_base + 1, nr - 1)][0] * (1 - 0.06 * hh / crown_h) + 0.0025
            d = side * math.sin(t) + fwd * math.cos(t)
            rv.append(tuple(c0 + d * r + up * (prof[k_base][1] + hh)))
    for j in range(n_ang):
        j2 = (j + 1) % n_ang
        rf.append([2 * j, 2 * j2, 2 * j2 + 1, 2 * j + 1])
        ruv.append([(j / n_ang * 4, 0.0), ((j + 1) / n_ang * 4, 0.0), ((j + 1) / n_ang * 4, 1.0), (j / n_ang * 4, 1.0)])
    # bow at the back: two loops and two tails, flat ribbon strips
    back = -fwd
    bc = c0 + back * (rc0 + 0.004) + up * (prof[k_base][1] + 0.017)

    def strip(path, width=0.026, twist=0.0):
        b0 = len(rv)
        for i, p in enumerate(path):
            nrm = back
            if i + 1 < len(path):
                tan = (path[i + 1] - p).normalized()
            else:
                tan = (p - path[i - 1]).normalized()
            wv = tan.cross(nrm).normalized() if abs(tan.dot(nrm)) < 0.98 else side
            wv = (Quaternion(tan, twist * i / max(1, len(path) - 1)) @ wv)
            rv.append(tuple(p + wv * width / 2))
            rv.append(tuple(p - wv * width / 2))
        for i in range(len(path) - 1):
            rf.append([b0 + 2 * i, b0 + 2 * i + 1, b0 + 2 * i + 3, b0 + 2 * i + 2])
            ruv.append([(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)])

    for s in (1, -1):
        loop = [bc + side * (s * 0.04 * math.sin(a) * (1 - 0.3 * math.sin(a))) + up * (0.018 * math.sin(2 * a) * 0.7)
                + back * (0.012 * math.sin(a)) for a in np.linspace(0, math.pi, 9)]
        strip([Vector(p) for p in loop], 0.022)
        tail = [bc + side * (s * 0.012 * t) - up * (0.11 * t) + back * (0.02 * t + 0.01 * math.sin(t * 3)) for t in np.linspace(0, 1, 8)]
        strip([Vector(p) for p in tail], 0.024, twist=0.4 * s)
    # knot
    knot = [bc + up * 0.012 * math.cos(a) + side * 0.009 * math.sin(a) + back * 0.003 for a in np.linspace(0, 2 * math.pi, 9)]
    strip([Vector(p) for p in knot], 0.012)
    return (verts, faces, uvs), (rv, rf, ruv)


def paint_hat(tex_dir, size=1024):
    H = W = size
    yy, xx = np.mgrid[0:H, 0:W]
    u = (xx + 0.5) / W
    v = 1 - (yy + 0.5) / H
    rng = np.random.default_rng(5)
    nz = np.array(Image.fromarray((rng.normal(0, 1, (48, 48)) * 30 + 128).clip(0, 255).astype(np.uint8))
                  .resize((W, H), Image.BICUBIC), float) / 30 - 128 / 30
    straw = np.array((228, 198, 140), float)
    img = np.ones((H, W, 3)) * straw + nz[..., None] * 3
    # spiral plait: rows along the brim, each row a chevron of little crossing strands
    rows = v * 110
    fr = rows % 1.0
    th = u * 2 * np.pi
    chev = np.abs(((th * 60 + (np.floor(rows) % 2) * np.pi) % (2 * np.pi)) - np.pi) / np.pi
    plait = np.abs(fr - 0.5 + 0.35 * (chev - 0.5))
    img *= (1 - 0.10 * _sstep(0.32, 0.45, plait) + 0.05 * _sstep(0.12, 0.0, plait))[..., None]
    img[..., 0] -= 14 * (fr < 0.10)
    img[..., 1] -= 16 * (fr < 0.10)
    img[..., 2] -= 14 * (fr < 0.10)
    # underside a touch darker and cooler
    under = v < 0.48
    img[under] = img[under] * np.array((0.9, 0.88, 0.86))
    # ink at the brim edge (both faces) and where brim meets crown
    for edge, a in ((0.5, 0.95), (0.485, 0.7), (0.05, 0.8)):
        img = img * (1 - a * np.exp(-((v - edge) / 0.0035) ** 2))[..., None] + np.array(INK) * (a * np.exp(-((v - edge) / 0.0035) ** 2))[..., None]
    out = Image.fromarray(img.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.45))
    out.save(os.path.join(tex_dir, "outfit_hat.png"))
    # ribbon: rust grosgrain with a fine rib and inked edges
    R = np.ones((128, 256, 3)) * np.array((176, 84, 62), float)
    yy, xx = np.mgrid[0:128, 0:256]
    R *= (1 - 0.07 * (np.sin(xx * 1.4) > 0.3))[..., None]
    for e in (3, 124):
        R = R * (1 - 0.9 * np.exp(-((yy - e) / 2.0) ** 2))[..., None] + np.array(INK) * (0.9 * np.exp(-((yy - e) / 2.0) ** 2))[..., None]
    R[30:98] *= np.array((1.04, 1.03, 1.02))
    Image.fromarray(R.clip(0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "outfit_ribbon.png"))


# ------------------------------------------------------------------ Blender objects
def _body_weights(body):
    names = [g.name for g in body.vertex_groups]
    W = {}
    for v in body.data.vertices:
        if v.groups:
            W[v.index] = [(names[g.group], g.weight) for g in v.groups]
    return W


def _make_mesh(name, verts, faces, uvs, mis, mats):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UV")
    for poly, uv, mi in zip(me.polygons, uvs, mis):
        poly.material_index = mi
        poly.use_smooth = True
        for li, t in zip(poly.loop_indices, uv):
            uvl.data[li].uv = t
    for m in mats:
        me.materials.append(m)
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _copy_from_body(ob, body, src, BW):
    groups = {}
    for i, s in enumerate(src):
        for g, w in BW.get(int(s), []):
            groups.setdefault(g, []).append((i, w))
    for g, lst in groups.items():
        vg = ob.vertex_groups.new(name=g)
        for i, w in lst:
            vg.add([i], w, "REPLACE")
    keys = body.data.shape_keys.key_blocks
    nb = len(body.data.vertices)
    base = np.zeros(nb * 3)
    keys[0].data.foreach_get("co", base)
    base = base.reshape(-1, 3)
    src = np.asarray(src)
    co = np.zeros(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    ob.shape_key_add(name="Basis", from_mix=False)
    added = []
    for kb in keys[1:]:
        k = np.zeros(nb * 3)
        kb.data.foreach_get("co", k)
        d = k.reshape(-1, 3)[src] - base[src]
        if np.abs(d).max() < 1e-6:
            continue
        sk = ob.shape_key_add(name=kb.name, from_mix=False)
        sk.data.foreach_set("co", (co + d).ravel())
        added.append(kb.name)
    return added


def _skin(ob, rig):
    ob.parent = rig
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig


def outfit_materials():
    m = mh.mat
    return {
        "Tee": m("OutfitTee", "#ffffff", 0.85, tex="outfit_tee.png", alpha_tex=True, double=True),
        "Jeans": m("OutfitJeans", "#ffffff", 0.85, tex="outfit_jeans.png", alpha_tex=True, double=True),
        "Puff": m("OutfitPuffTop", "#ffffff", 0.8, tex="outfit_puff_top.png", alpha_tex=True, double=True),
        "Jacket": m("OutfitJacket", "#ffffff", 0.9, tex="outfit_jacket.png", alpha_tex=True, double=True),
        "Skirt": m("OutfitSkirt", "#ffffff", 0.9, tex="outfit_skirt.png"),
        "Hat": m("OutfitHat", "#ffffff", 0.9, tex="outfit_hat.png"),
        "Ribbon": m("OutfitRibbon", "#ffffff", 0.6, tex="outfit_ribbon.png"),
    }


def build(P, body, rig, tex_dir, hairs, paint=True):
    """Make every outfit piece; returns the list of objects."""
    sv, sf, suv, info = skirt_geometry(P)
    if paint or not os.path.exists(os.path.join(tex_dir, "outfit_skirt.png")):
        paint_skirt(tex_dir, info)
    if paint or not os.path.exists(os.path.join(tex_dir, "outfit_hat.png")):
        paint_hat(tex_dir)
    Mo = outfit_materials()
    masks = _vertex_masks(P)
    offs = _offsets(P)
    BW = _body_weights(body)
    obs = []
    for name, region, mat in (("Tee", "tee", "Tee"), ("Jeans", "jeans", "Jeans"),
                              ("PuffTop", "puff", "Puff"), ("Jacket", "jacket", "Jacket")):
        sh = shell(P, masks[region], offs[region], smooth=6 if region in ("jacket", "puff") else 4, lam=0.5)
        mats = [Mo[mat]]
        ob = _make_mesh("Outfit_" + name, sh["v"], sh["f"], sh["uv"], sh["mi"], mats)
        keys = _copy_from_body(ob, body, sh["src"], BW)
        _skin(ob, rig)
        print(name, len(sh["v"]), "verts, keys:", len(keys))
        obs.append(ob)
    # skirt
    ob = _make_mesh("Outfit_Skirt", sv, sf, suv, [0] * len(sf), [Mo["Skirt"]])
    _skirt_keys(ob, P, body, sv)
    for i, w in enumerate(skirt_weights(sv, info)):
        for g, wt in w.items():
            if wt > 1e-4:
                (ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)).add([i], wt, "REPLACE")
    _skin(ob, rig)
    obs.append(ob)
    # sun hat, rigid to the head
    pts = []
    for h in hairs:
        pts += [tuple(v.co) for v in h.data.vertices]
    nbv = P.body_n
    V = np.array(P.v[:nbv])
    headv = V[(V[:, 2] > mh.J["neck"].z + 0.06)]
    pts += [tuple(p) for p in headv]
    (hv, hf, huv), (rv, rf, ruv) = hat_geometry(pts)
    nh = len(hv)
    ob = _make_mesh("Outfit_SunHat", hv + rv, hf + [[i + nh for i in f] for f in rf], huv + ruv,
                    [0] * len(hf) + [1] * len(rf), [Mo["Hat"], Mo["Ribbon"]])
    ob.vertex_groups.new(name="head").add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    _skin(ob, rig)
    obs.append(ob)
    return obs


def _skirt_keys(ob, P, body, sv):
    """Refit the skirt to the body under each body-editor key, so it follows her shape."""
    kb = body.data.shape_keys.key_blocks
    nb = P.body_n
    base = np.array([v.co[:] for v in body.data.vertices])[:nb]
    sv = np.array(sv)
    ob.shape_key_add(name="Basis", from_mix=False)
    zw = mh.J["spine-3"].z
    zk = mh.J["l-knee"].z
    for k in mh.BODY_KEYS:
        if k not in kb:
            continue
        co = np.empty(len(body.data.vertices) * 3)
        kb[k].data.foreach_get("co", co)
        V = co.reshape(-1, 3)[:nb]
        D = V - base
        dzt = float(D[np.abs(base[:, 2] - zw) < 0.02, 2].mean())
        dzh = float(D[np.abs(base[:, 2] - zk) < 0.02, 2].mean())
        v2, _, _, _ = skirt_geometry(P, V=V, dz_top=dzt, dz_hem=dzh)
        d = np.array(v2) - sv
        if np.abs(d).max() < 1e-5:
            continue
        sk = ob.shape_key_add(name=k, from_mix=False)
        sk.data.foreach_set("co", (sv + d).ravel())


def split_body_regions(body, P):
    """Give each group of body faces covered by the same garments its own material (a copy of the skin),
    named JuniperBody_<garments>, so the game can hide skin that is under clothes."""
    masks = _vertex_masks(P)
    faces, _ = _body_faces(P)
    nb = P.body_n
    adj = _adjacency(nb, faces)
    inner = {}
    for g, region in HIDES.items():
        m = masks[region]
        inner[g] = np.array([m[i] and all(m[j] for j in adj[i]) for i in range(nb)])
    base_mat = body.data.materials[0]
    slot = {}
    me = body.data
    for k, f in enumerate(faces):
        cover = [g for g in HIDES if all(inner[g][i] for i in f)]
        if not cover:
            continue
        key = "_".join(cover)
        if key not in slot:
            m = base_mat.copy()
            m.name = "JuniperBody_" + key
            me.materials.append(m)
            slot[key] = len(me.materials) - 1
        me.polygons[k].material_index = slot[key]
    print("body regions:", {k: sum(1 for p in me.polygons if p.material_index == i) for k, i in slot.items()})
