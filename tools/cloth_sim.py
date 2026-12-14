"""Blanket cloth simulation for the bed get-in, baked frame by frame.

The duvet is simulated as a soft, heavy sheet (its middle surface) with position-based dynamics:
stretch / shear / bend links, gravity, damping, friction, collision with the bed, pillows,
nightstand and floor (rounded-box distance fields), collision with Juniper's skinned body
(every frame of the BedGetIn action, dumped by build_juniper.py BODYDUMP=...), self-collision so
the folded part lies on top of itself, and gripping: when her fingers close on it, the cloth
near her fingertips follows her hand and is let go when she opens it.

The thick, quilted, puffy duvet surface is built around the simulated sheet by duvet_mesh.py.

  python tools/cloth_sim.py sim/bed_body.npz sim/bed_cloth.npz
"""
import math
import sys
import time

import numpy as np
from scipy.spatial import cKDTree

FPS = 30
SUB = 14                      # substeps per frame
ITERS = 2                     # constraint passes per substep
HALF = 0.036                  # half the duvet thickness (distance kept from surfaces)
BODY_GAP = HALF + 0.012       # distance kept from her skin / clothes
SELF_GAP = 2 * HALF * 0.92    # two layers of duvet lying on each other

# sheet: rest rectangle, flat over the mattress, hangs over the sides and the foot
X0, X1, Y0, Y1 = -0.25, 1.65, 0.20, 1.97
NX, NY = 58, 54
Z_REST = 0.48 + HALF + 0.02


def rot_xyz(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


class RBox:
    def __init__(self, center, size, radius, rot=(0, 0, 0)):
        self.c = np.array(center, float)
        self.h = np.array(size, float) / 2
        self.r = radius
        self.R = rot_xyz(*rot)

    def sdf(self, p):
        q = (p - self.c) @ self.R          # world -> local (R orthonormal)
        q = np.abs(q) - (self.h - self.r)
        out = np.linalg.norm(np.maximum(q, 0), axis=1)
        ins = np.minimum(q.max(axis=1), 0)
        return out + ins - self.r


# from build_room.build_bed / nightstand
BED_X0, BED_X1, BED_Y0, BED_Y1 = -0.1, 1.5, 0.35, 2.45
CX, CY = (BED_X0 + BED_X1) / 2, (BED_Y0 + BED_Y1) / 2
W, L = BED_X1 - BED_X0, BED_Y1 - BED_Y0
STATIC = [
    RBox((CX, CY - 0.02, 0.38), (W - 0.06, L - 0.12, 0.2), 0.05),                 # mattress
    RBox((CX, CY, 0.22), (W, L, 0.16), 0.02),                                    # frame
    RBox((CX, BED_Y1 - 0.05, 0.75), (W + 0.06, 0.12, 0.9), 0.05),                # headboard
    RBox((CX - 0.38, BED_Y1 - 0.28, 0.58), (0.62, 0.32, 0.13), 0.06, (0.35, 0, 0)),
    RBox((CX + 0.38, BED_Y1 - 0.28, 0.58), (0.62, 0.32, 0.13), 0.06, (0.35, 0, 0)),
    RBox((CX + 0.15, BED_Y1 - 0.5, 0.6), (0.4, 0.24, 0.1), 0.05, (0.25, 0, 0.2)),
    RBox((1.9, 2.25, 0.27), (0.5, 0.4, 0.5), 0.015),                             # nightstand
]

# when her fingers close on the blanket (from BedGetIn's grip keys): side, grab frame, let-go frame
GRABS = [("L", 23, 47.2), ("R", 149, 178)]


def static_sdf(p):
    d = np.full(len(p), 1e9)
    for b in STATIC:
        d = np.minimum(d, b.sdf(p))
    return np.minimum(d, p[:, 2])          # floor


def static_grad(p, eps=1e-3):
    g = np.zeros_like(p)
    for k in range(3):
        e = np.zeros(3)
        e[k] = eps
        g[:, k] = (static_sdf(p + e) - static_sdf(p - e)) / (2 * eps)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9)


def build_sheet():
    xs = np.linspace(X0, X1, NX)
    ys = np.linspace(Y0, Y1, NY)
    gx, gy = np.meshgrid(xs, ys)
    rest = np.stack([gx.ravel(), gy.ravel(), np.full(gx.size, Z_REST)], 1)
    idx = np.arange(NX * NY).reshape(NY, NX)
    links = []

    def add(a, b, k):
        links.append(np.stack([a.ravel(), b.ravel(), np.full(a.size, k)], 1))
    add(idx[:, :-1], idx[:, 1:], 0)                 # stretch
    add(idx[:-1, :], idx[1:, :], 0)
    add(idx[:-1, :-1], idx[1:, 1:], 1)              # shear
    add(idx[:-1, 1:], idx[1:, :-1], 1)
    add(idx[:, :-2], idx[:, 2:], 2)                 # bend
    add(idx[:-2, :], idx[2:, :], 2)
    add(idx[:-2, :-2], idx[2:, 2:], 3)              # bend diagonal (stiffer duvet filling)
    add(idx[:-2, 2:], idx[2:, :-2], 3)
    links = np.concatenate(links)
    a, b, kind = links[:, 0].astype(int), links[:, 1].astype(int), links[:, 2].astype(int)
    rl = np.linalg.norm(rest[a] - rest[b], axis=1)
    return rest, idx, a, b, kind, rl


STIFF = np.array([1.0, 0.7, 0.32, 0.18])


class Cloth:
    def __init__(self, body):
        self.rest, self.idx, self.a, self.b, self.kind, self.rl = build_sheet()
        self.k = STIFF[self.kind]
        self.x = self.rest.copy()
        self.xp = self.x.copy()
        self.n = len(self.x)
        self.w = np.ones(self.n)
        self.P, self.N, self.H, self.T = body["P"], body["N"], body["H"], body["TIPS"]
        self.hand = {"L": body["HANDL"].astype(bool), "R": body["HANDR"].astype(bool)}
        self.grabbed = {}               # side -> (indices, local offsets, start substep time)
        self.grab_blend = {}
        # self-collision: pairs closer than this in the flat rest sheet are neighbours, not layers
        self.rest_tree = None

    # ------------------------------------------------------------------ body at time t (frames)
    def body_at(self, t):
        f = min(int(math.floor(t)), len(self.P) - 1)
        g = min(f + 1, len(self.P) - 1)
        u = t - f
        P = self.P[f] * (1 - u) + self.P[g] * u
        N = self.N[f] * (1 - u) + self.N[g] * u
        return P, N

    def hand_at(self, side, t):
        s = 0 if side == "L" else 1
        f = min(int(math.floor(t)), len(self.H) - 1)
        g = min(f + 1, len(self.H) - 1)
        u = t - f
        A, B = self.H[f, s], self.H[g, s]
        M = A * (1 - u) + B * u
        # re-orthonormalise the blended rotation
        U, _, Vt = np.linalg.svd(M[:3, :3])
        M = M.copy()
        M[:3, :3] = U @ Vt
        tips = self.T[f, s * 5:(s + 1) * 5] * (1 - u) + self.T[g, s * 5:(s + 1) * 5] * u
        return M, tips

    # ------------------------------------------------------------------ grabs
    def update_grabs(self, t):
        for side, g0, g1 in GRABS:
            if g0 <= t < g1 and side not in self.grabbed:
                M, tips = self.hand_at(side, t)
                grip = tips[:3].mean(0) * 0.5 + tips[0] * 0.25 + tips[1] * 0.25   # thumb + index + middle
                d = np.linalg.norm(self.x - grip, axis=1)
                near = np.nonzero(d < 0.075)[0]
                if len(near) < 4:
                    near = np.argsort(d)[:6]
                Minv = np.linalg.inv(M)
                loc = (np.c_[self.x[near], np.ones(len(near))] @ Minv.T)[:, :3]
                self.grabbed[side] = (near, loc, t)
                print(f"  grab {side} at {t:.1f}: {len(near)} points, nearest {d.min():.3f} m", flush=True)
            elif side in self.grabbed and t >= g1:
                near = self.grabbed.pop(side)[0]
                self.w[near] = 1.0
                print(f"  let go {side} at {t:.1f}", flush=True)

    def apply_grabs(self, t, dt):
        for side, (near, loc, t0) in self.grabbed.items():
            M, _ = self.hand_at(side, t)
            tgt = (np.c_[loc, np.ones(len(loc))] @ M.T)[:, :3]
            ease = min(1.0, (t - t0) / 2.0)          # settle into the fingers over two frames
            self.x[near] = self.x[near] + (tgt - self.x[near]) * (0.35 + 0.65 * ease)
            self.w[near] = 0.0

    # ------------------------------------------------------------------ solver
    def solve_links(self):
        x, a, b = self.x, self.a, self.b
        d = x[b] - x[a]
        ln = np.linalg.norm(d, axis=1)
        wa, wb = self.w[a], self.w[b]
        ws = wa + wb
        ok = ws > 0
        c = np.where(ok, (ln - self.rl) / np.maximum(ln, 1e-9) / np.maximum(ws, 1e-9), 0) * self.k
        # bending links resist only compression-free folding a little: let them shorten softly
        soft = self.kind >= 2
        c = np.where(soft & (ln < self.rl), c * 0.35, c)
        corr = d * c[:, None]
        acc = np.zeros_like(x)
        cnt = np.bincount(a, minlength=self.n) + np.bincount(b, minlength=self.n)
        for k in range(3):
            acc[:, k] += np.bincount(a, corr[:, k] * wa, minlength=self.n)
            acc[:, k] -= np.bincount(b, corr[:, k] * wb, minlength=self.n)
        x += acc / np.maximum(cnt, 1)[:, None] * 1.6

    def collide_static(self, xs0):
        x = self.x
        d = static_sdf(x)
        hit = d < HALF
        if hit.any():
            p = x[hit]
            g = static_grad(p)
            p += g * (HALF - d[hit])[:, None]
            # friction: cancel most sideways slide of this substep along the surface
            mv = p - xs0[hit]
            tang = mv - g * (mv * g).sum(1, keepdims=True)
            p -= tang * 0.75
            x[hit] = p

    def collide_body(self, P, N, Pprev, tree, xs0, free):
        x = self.x
        dist, j = tree.query(x, k=1, distance_upper_bound=0.16)
        valid = np.isfinite(dist) & free
        if not valid.any():
            return
        ii = np.nonzero(valid)[0]
        jj = j[ii]
        v, n = P[jj], N[jj]
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        s = ((x[ii] - v) * n).sum(1)
        pen = s < BODY_GAP
        if not pen.any():
            return
        ii, jj, v, n, s = ii[pen], jj[pen], v[pen], n[pen], s[pen]
        # the cover always ends up on top of her: on surfaces that don't face down, push up and out
        up = np.array([0.0, 0.0, 1.0])
        lift = n[:, 2:3] > -0.25
        m = np.where(lift, up, n)
        step = (BODY_GAP - s) / np.maximum((m * n).sum(1), 0.25)
        step = np.minimum(step, 0.03)
        p = x[ii] + m * step[:, None]
        # friction against her: move along with the part of her body it touches
        bodymv = P[jj] - Pprev[jj]
        rel = (p - xs0[ii]) - bodymv
        tang = rel - n * (rel * n).sum(1, keepdims=True)
        p -= tang * 0.15
        x[ii] = p

    def collide_self(self):
        x = self.x
        tree = cKDTree(x)
        pr = tree.query_pairs(SELF_GAP, output_type="ndarray")
        if len(pr) == 0:
            return
        i, j = pr[:, 0], pr[:, 1]
        far = np.linalg.norm(self.rest[i] - self.rest[j], axis=1) > SELF_GAP * 1.9
        i, j = i[far], j[far]
        if len(i) == 0:
            return
        d = x[j] - x[i]
        ln = np.linalg.norm(d, axis=1)
        wi, wj = self.w[i], self.w[j]
        ws = np.maximum(wi + wj, 1e-9)
        c = (ln - SELF_GAP) / np.maximum(ln, 1e-9) / ws
        corr = d * c[:, None]
        acc = np.zeros_like(x)
        cnt = np.bincount(i, minlength=self.n) + np.bincount(j, minlength=self.n)
        for k in range(3):
            acc[:, k] += np.bincount(i, corr[:, k] * wi, minlength=self.n)
            acc[:, k] -= np.bincount(j, corr[:, k] * wj, minlength=self.n)
        x += acc / np.maximum(cnt, 1)[:, None]

    def step_frame(self, frame, body_frame=True):
        dt = 1.0 / FPS / SUB
        g = np.array([0, 0, -9.81])
        for s in range(SUB):
            t = frame + (s + 1) / SUB if body_frame else 0.0
            tp = frame + s / SUB if body_frame else 0.0
            P, N = self.body_at(t)
            Pprev, _ = self.body_at(tp)
            keep = np.ones(len(P), bool)
            for side, g0, g1 in GRABS:            # the gripping hand passes into the cloth, no shoving
                if body_frame and g0 - 14 <= t <= g1 + 4:
                    keep &= ~self.hand[side]
            P, N, Pprev = P[keep], N[keep], Pprev[keep]
            tree = cKDTree(P)
            vel = (self.x - self.xp) * 0.996
            self.xp = self.x.copy()
            self.x += vel + (g * dt * dt) * (self.w > 0)[:, None]
            xs0 = self.xp
            if body_frame:
                self.update_grabs(t)
                self.apply_grabs(t, dt)
            free = self.w > 0
            for _ in range(ITERS):
                self.solve_links()
                self.collide_self()
                self.collide_body(P, N, Pprev, tree, xs0, free)
                self.collide_static(xs0)
            if body_frame:
                self.apply_grabs(t, dt)


def run(body_path, out_path, settle=110):
    body = dict(np.load(body_path))
    c = Cloth(body)
    t0 = time.time()
    for i in range(settle):                    # let it fall onto the bed and drape before she starts
        c.step_frame(0, body_frame=False)
    print(f"settled in {time.time() - t0:.1f}s", flush=True)
    frames = [c.x.copy()]
    nfr = len(body["P"])
    for f in range(nfr - 1):
        c.step_frame(f)
        frames.append(c.x.copy())
        if f % 10 == 0:
            print(f"frame {f + 1}/{nfr - 1}  {time.time() - t0:.0f}s", flush=True)
    np.savez_compressed(out_path, X=np.array(frames, np.float32), NX=NX, NY=NY, HALF=HALF)
    print("saved", out_path, np.array(frames).shape)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
