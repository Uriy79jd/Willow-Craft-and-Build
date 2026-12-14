"""Thick, quilted, puffy duvet surface built around the simulated cloth sheet (cloth_sim.py).

The sheet is smoothed to twice the simulated resolution (cubic), then a quilted top and a softer
underside are pushed out along its normal; both meet in a rounded, puffy rim at the edges.
Vertex order never changes between frames, so the game can play it back from a texture.
"""
import numpy as np
from scipy.ndimage import map_coordinates

UP = 2
QUILT = 0.276            # stitch spacing (m)


def _upsample(G, up):
    ny, nx, _ = G.shape
    yi = np.linspace(0, ny - 1, (ny - 1) * up + 1)
    xi = np.linspace(0, nx - 1, (nx - 1) * up + 1)
    yy, xx = np.meshgrid(yi, xi, indexing="ij")
    out = np.empty(yy.shape + (3,), np.float64)
    for k in range(3):
        out[..., k] = map_coordinates(G[..., k], [yy, xx], order=3, mode="nearest")
    return out


class DuvetMesh:
    def __init__(self, nx, ny, half, x0, x1, y0, y1, up=UP):
        self.nx, self.ny, self.half, self.up = nx, ny, half, up
        self.mx, self.my = (nx - 1) * up + 1, (ny - 1) * up + 1
        u = np.linspace(x0, x1, self.mx)
        v = np.linspace(y0, y1, self.my)
        U, V = np.meshgrid(u, v)
        self.U, self.V = U, V
        edge = np.minimum.reduce([U - x0, x1 - U, V - y0, y1 - V])
        r = np.clip(edge / 0.055, 0, 1)
        self.k = np.sqrt(np.maximum(0, 1 - (1 - r) ** 2))
        qx = np.abs(np.sin(np.pi * (U - x0) / QUILT))
        qy = np.abs(np.sin(np.pi * (V - y0) / QUILT))
        q = (qx * qy) ** 0.55
        wob = 0.003 * np.sin(U * 7.3 + V * 3.1) * np.sin(V * 5.7)
        self.top_off = (half * 0.78 + 0.017 * q + wob) * self.k
        self.bot_off = -(half * 0.8 + 0.005 * q) * self.k
        # vertex layout: top grid, then underside grid minus the shared rim
        rim = edge <= 1e-9
        self.rim = rim.ravel()
        nt = self.mx * self.my
        self.top_id = np.arange(nt).reshape(self.my, self.mx)
        bot = np.full(nt, -1)
        inner = np.nonzero(~self.rim)[0]
        bot[inner] = nt + np.arange(len(inner))
        bot[self.rim] = np.arange(nt)[self.rim]
        self.bot_id = bot.reshape(self.my, self.mx)
        self.nverts = nt + len(inner)
        self.inner = inner
        T, B = self.top_id, self.bot_id
        a, b, c, d = T[:-1, :-1], T[:-1, 1:], T[1:, 1:], T[1:, :-1]
        top_f = np.stack([a, b, c, d], -1).reshape(-1, 4)
        a, b, c, d = B[:-1, :-1], B[1:, :-1], B[1:, 1:], B[:-1, 1:]
        bot_f = np.stack([a, b, c, d], -1).reshape(-1, 4)
        self.faces = np.concatenate([top_f, bot_f])
        self.mat = np.r_[np.zeros(len(top_f), int), np.ones(len(bot_f), int)]
        uv = np.stack([(U - x0) / 0.55, (V - y0) / 0.55], -1).reshape(-1, 2)
        self.uv = np.concatenate([uv, uv[inner]])

    def verts(self, X):
        """X: (nx*ny, 3) simulated sheet -> (nverts, 3) duvet surface."""
        G = _upsample(X.reshape(self.ny, self.nx, 3).astype(np.float64), self.up)
        du = np.gradient(G, axis=1)
        dv = np.gradient(G, axis=0)
        n = np.cross(du, dv)
        n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
        top = (G + n * self.top_off[..., None]).reshape(-1, 3)
        bot = (G + n * self.bot_off[..., None]).reshape(-1, 3)
        return np.concatenate([top, bot[self.inner]])
