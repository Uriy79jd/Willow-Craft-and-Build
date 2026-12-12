"""Our own textures for furniture: painted wood, marble, brushed metal and
butcher-block wood. Run from the project folder:
    python3 tools/make_furniture_textures.py
Reuses the noise helpers from make_textures.py."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_textures as T

S = T.SIZE


def stretched(cx, cy, seed):
    r = np.random.default_rng(seed)
    g = r.random((cy, cx))
    xs = np.arange(S) * cx / S
    ys = np.arange(S) * cy / S
    x0 = np.floor(xs).astype(int); tx = xs - x0; tx = tx * tx * (3 - 2 * tx)
    y0 = np.floor(ys).astype(int); ty = ys - y0; ty = ty * ty * (3 - 2 * ty)
    x1 = (x0 + 1) % cx; y1 = (y0 + 1) % cy
    a = g[y0][:, x0]; b = g[y0][:, x1]; c = g[y1][:, x0]; d = g[y1][:, x1]
    top = a + (b - a) * tx[None, :]; bot = c + (d - c) * tx[None, :]
    return top + (bot - top) * ty[:, None]


def painted_wood():
    # Near-white so the paint colour shows true; a faint vertical grain under the paint.
    grain = stretched(6, 64, 5) * 0.6 + stretched(12, 128, 6) * 0.4
    rings = np.sin((grain * 9.0 + stretched(3, 8, 7) * 4.0) * np.pi) * 0.5 + 0.5
    v = 0.93 + (rings - 0.5) * 0.035 + (T.value_noise(64, seed=8) - 0.5) * 0.02
    rgb = (np.clip(np.stack([v, v * 0.995, v * 0.985], -1), 0, 1) * 255).astype(np.uint8)
    T.save("painted_wood", rgb, rings * 0.25 + grain * 0.1, 1.2)


def marble():
    warp = T.fbm(3, 4)
    n1 = T.fbm(2, 5) * 0.7 + warp * 0.3
    n2 = T.fbm(4, 4) * 0.6 + warp * 0.4
    vein = np.exp(-np.abs(n1 - 0.5) * 55.0) * 0.5 + np.exp(-np.abs(n2 - 0.47) * 90.0) * 0.22
    vein += np.exp(-np.abs(n2 - 0.56) * 140.0) * 0.12
    cloud = T.fbm(6, 4)
    rgb = T.colorize(cloud, [(0.0, (0.90, 0.895, 0.885)), (1.0, (0.975, 0.97, 0.96))])
    tint = np.array([0.6, 0.61, 0.66])
    v = np.clip(vein, 0, 0.8)[..., None]
    rgb = rgb * (1 - v) + tint * v
    T.save("marble", (np.clip(rgb, 0, 1) * 255).astype(np.uint8), vein * 0.1, 0.5)


def brushed_metal():
    streak = stretched(256, 4, 11) * 0.6 + stretched(512, 8, 12) * 0.4
    v = 0.78 + (streak - 0.5) * 0.12 + (T.value_noise(32, seed=13) - 0.5) * 0.04
    rgb = (np.clip(np.stack([v, v * 1.0, v * 1.02], -1), 0, 1) * 255).astype(np.uint8)
    T.save("brushed_metal", rgb, streak * 0.3, 0.8)


def butcher_block():
    # Strips of warm wood glued side by side, each a slightly different tone.
    strips = 8
    x = np.arange(S)
    idx = (x * strips // S)
    r = np.random.default_rng(21)
    tones = 0.85 + r.random(strips) * 0.25
    grain = stretched(10, 96, 22)
    rings = np.sin((grain * 14.0 + stretched(4, 12, 23) * 5.0) * np.pi) * 0.5 + 0.5
    seam = (np.abs((x * strips / S) - np.round(x * strips / S)) < 0.012).astype(float)
    tone = tones[idx][None, :] * (0.92 + rings * 0.12)
    base = np.array([0.74, 0.52, 0.32])
    rgb = base[None, None, :] * tone[..., None]
    rgb = rgb * (1 - seam[None, :, None] * 0.35)
    T.save("butcher_block", (np.clip(rgb, 0, 1) * 255).astype(np.uint8), rings * 0.3 - seam[None, :] * 0.8, 2.5)


def work_wood():
    # Crafting-table oak: long, calm grain with darker late-wood lines, fine
    # streaks along the grain and a few thin pore flecks. Grain runs along Y.
    warp = stretched(5, 3, 31) * 0.75 + stretched(10, 6, 32) * 0.25
    x = np.arange(S)[None, :] / S
    rings = np.sin((x * 9.0 + warp * 0.9) * 2 * np.pi) * 0.5 + 0.5
    late = np.clip((rings - 0.78) / 0.22, 0, 1) ** 1.5
    streak = stretched(160, 6, 33) - 0.5
    flecks = np.clip((stretched(220, 14, 34) - 0.8) / 0.2, 0, 1)
    tone = 0.97 - late * 0.2 + streak * 0.07 - flecks * 0.12 + (warp - 0.5) * 0.08
    base = np.array([0.7, 0.5, 0.31])
    rgb = base[None, None, :] * tone[..., None]
    T.save("work_wood", (np.clip(rgb, 0, 1) * 255).astype(np.uint8), -late * 0.6 + streak * 0.5 - flecks * 0.4, 1.2)


def end_grain():
    # The cut end of a log: growth rings round a dark heart, with cracks.
    y, x = np.mgrid[0:S, 0:S] / S - 0.5
    r = np.sqrt(x * x + y * y) * 2.0
    a = np.arctan2(y, x)
    wob = T.value_noise(16, seed=61) * 0.06 + T.value_noise(64, seed=62) * 0.015
    rings = np.sin((r + wob) * 34.0 * np.pi) * 0.5 + 0.5
    crack = np.clip(1 - np.abs(np.sin(a * 3.0 + 0.6)) * 40, 0, 1) * np.clip(r * 1.4 - 0.2, 0, 1)
    tone = 0.92 - rings * 0.12 - crack * 0.35 - np.clip(0.18 - r, 0, 1) * 1.2
    base = np.array([0.82, 0.64, 0.42])
    rgb = base[None, None, :] * tone[..., None]
    T.save("end_grain", (np.clip(rgb, 0, 1) * 255).astype(np.uint8), -rings * 0.4 - crack, 1.0)


if __name__ == "__main__":
    import sys as _s
    only = _s.argv[1:]
    for f in (painted_wood, marble, brushed_metal, butcher_block, work_wood, end_grain):
        if not only or f.__name__ in only:
            f()
    print("done")
