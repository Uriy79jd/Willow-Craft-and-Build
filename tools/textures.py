"""Hand-painted style textures for the life sim, made with numpy + PIL.

Run:  python3 tools/textures.py <out_dir>
Everything here is original procedural art (no outside images).
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RNG = np.random.default_rng(7)
OUT = sys.argv[1] if len(sys.argv) > 1 else "art/textures"
os.makedirs(OUT, exist_ok=True)


# ---------------------------------------------------------------- helpers
def tile_noise(size, cells, seed=0, aspect=(1, 1)):
    """Seamless smooth value noise in [0,1]. size=(h,w)."""
    rng = np.random.default_rng(seed)
    ch, cw = max(1, int(cells * aspect[0])), max(1, int(cells * aspect[1]))
    g = rng.random((ch, cw)).astype(np.float32)
    big = np.tile(g, (3, 3))
    im = Image.fromarray((big * 255).astype(np.uint8))
    H, W = size
    im = im.resize((W * 3, H * 3), Image.BICUBIC)
    a = np.asarray(im).astype(np.float32) / 255.0
    return a[H:2 * H, W:2 * W]


def fbm(size, base=4, octaves=4, seed=0, aspect=(1, 1)):
    acc = np.zeros(size, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        acc += amp * tile_noise(size, base * (2 ** o), seed + o * 31, aspect)
        tot += amp
        amp *= 0.5
    return acc / tot


def streaks(size, seed=0, horizontal=True, length=40):
    """Brush-stroke like streaks: noise smeared along one axis (seamless)."""
    H, W = size
    rng = np.random.default_rng(seed)
    n = rng.random((H, W)).astype(np.float32)
    k = np.ones(length, np.float32) / length
    ax = 1 if horizontal else 0
    # circular convolution along axis
    f = np.fft.rfft(n, axis=ax)
    kk = np.zeros(W if horizontal else H, np.float32)
    kk[:length] = k
    fk = np.fft.rfft(kk)
    if horizontal:
        out = np.fft.irfft(f * fk[None, :], n=W, axis=1)
    else:
        out = np.fft.irfft(f * fk[:, None], n=H, axis=0)
    out = (out - out.min()) / (out.max() - out.min() + 1e-6)
    return out.astype(np.float32)


def blur_wrap(a, r):
    H, W = a.shape[:2]
    big = np.tile(a, (3, 3, 1) if a.ndim == 3 else (3, 3))
    im = Image.fromarray(np.clip(big * 255, 0, 255).astype(np.uint8))
    im = im.filter(ImageFilter.GaussianBlur(r))
    b = np.asarray(im).astype(np.float32) / 255.0
    return b[H:2 * H, W:2 * W]


def normal_from_height(h, strength=4.0):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def save(name, arr):
    arr = np.clip(arr, 0, 1)
    Image.fromarray((arr * 255).astype(np.uint8)).save(os.path.join(OUT, name))
    print("wrote", name)


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- brick
def brick(S=1024):
    # tile = 1.2 m; brick 0.3 x 0.1 m incl. mortar
    rows, cols = 12, 4
    H = W = S
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    row = (ys / (H / rows)).astype(int)
    off = (row % 2) * 0.5
    u = xs / (W / cols) + off
    col = np.floor(u).astype(int) % cols
    fu = u - np.floor(u)
    fv = ys / (H / rows) - row
    bw, bh = W / cols, H / rows
    dpx = np.minimum(np.minimum(fu, 1 - fu) * bw, np.minimum(fv, 1 - fv) * bh)
    wobble = (fbm((H, W), 10, 3, 11) - 0.5) * 5.0
    mask = np.clip((dpx + wobble - 4.0) / 3.0, 0, 1)  # 1 = brick
    # per-brick colour
    rng = np.random.default_rng(3)
    pal = [hexc("#b4614f"), hexc("#a9574a"), hexc("#c0705a"), hexc("#9e4f43"),
           hexc("#bb6a55"), hexc("#ad5d4d"), hexc("#c77b62")]
    ids = (row * 7 + col * 13) % 97
    table = np.array([pal[rng.integers(len(pal))] * rng.uniform(0.92, 1.06) for _ in range(97)])
    base = table[ids]
    # painted variation and brush strokes
    blot = fbm((H, W), 6, 4, 5)[..., None]
    st = streaks((H, W), 9, True, 60)[..., None]
    base = base * (0.86 + 0.24 * blot) * (0.95 + 0.1 * st)
    # top highlight / bottom shade (painted light)
    shade = np.clip(1.0 + 0.10 * (0.5 - fv) * 2, 0.85, 1.12)[..., None]
    base = base * shade
    # occasional chips
    chips = np.clip((fbm((H, W), 24, 2, 21) - 0.7) * 6, 0, 1)[..., None]
    base = base * (1 - 0.12 * chips)
    mortar = hexc("#cfae9e") * (0.85 + 0.2 * fbm((H, W), 16, 3, 2)[..., None])
    alb = lerp(mortar, base, mask[..., None])
    height = mask * 0.7 + blot[..., 0] * 0.2 + st[..., 0] * 0.1
    height = blur_wrap(height, 1.2)
    save("brick_albedo.png", alb)
    save("brick_normal.png", normal_from_height(height, 6.0))


# ---------------------------------------------------------------- plaster
def plaster(name, col, S=512, var=0.10):
    b = fbm((S, S), 3, 5, 41)[..., None]
    st = streaks((S, S), 43, False, 30)[..., None]
    alb = hexc(col) * (1 - var + 2 * var * b) * (0.97 + 0.06 * st)
    save(name + "_albedo.png", alb)
    save(name + "_normal.png", normal_from_height(blur_wrap(b[..., 0] * 0.6 + st[..., 0] * 0.4, 2), 2.0))


# ---------------------------------------------------------------- wood floor
def wood(S=1024):
    # tile 1.6 m, 10 planks across (x), planks run along v
    H = W = S
    n_pl = 10
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    pl = (xs / (W / n_pl)).astype(int)
    fx = xs / (W / n_pl) - pl
    rng = np.random.default_rng(5)
    # each plank column split into boards with random offsets (seamless in v)
    board_id = np.zeros((H, W), np.int32)
    seam = np.zeros((H, W), np.float32)
    for p in range(n_pl):
        cuts = sorted(rng.uniform(0, 1, rng.integers(1, 3)))
        m = pl == p
        v = ys[m] / H
        bid = np.searchsorted(cuts, v) % len(cuts)
        board_id[m] = p * 10 + bid
        d = np.min(np.abs(v[:, None] - np.array(cuts)[None, :]), axis=1)
        d = np.minimum(d, 1 - d)
        seam[m] = np.clip(d * H / 2.5, 0, 1)
    gap = np.clip(np.minimum(fx, 1 - fx) * (W / n_pl) / 2.0, 0, 1)
    pal = [hexc("#d2a46c"), hexc("#c99862"), hexc("#dcb07a"), hexc("#c28f5a"), hexc("#d6aa72")]
    tint = np.array([pal[rng.integers(len(pal))] * rng.uniform(0.94, 1.05) for _ in range(200)])
    base = tint[board_id % 200]
    # grain: stretched noise along v with wavy distortion
    g = fbm((H, W), 6, 4, 77, aspect=(0.25, 4))
    warp = fbm((H, W), 3, 2, 78)
    grain = np.sin((xs / W * 260 + warp * 5 + g * 3)) * 0.5 + 0.5
    grain = grain ** 3
    base = base * (0.93 + 0.1 * g[..., None]) * (1 - 0.10 * grain[..., None])
    st = streaks((H, W), 79, False, 90)[..., None]
    base = base * (0.95 + 0.08 * st)
    edge = np.minimum(gap, seam)[..., None]
    alb = base * (0.55 + 0.45 * edge)
    h = edge[..., 0] * 0.8 + grain * 0.1 + g * 0.1
    save("wood_albedo.png", alb)
    save("wood_normal.png", normal_from_height(blur_wrap(h, 1.0), 5.0))


def dark_wood(S=512):
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    g = fbm((S, S), 4, 4, 88, aspect=(0.3, 3))
    warp = fbm((S, S), 3, 2, 89)
    grain = (np.sin(xs / S * 90 + warp * 10 + g * 5) * 0.5 + 0.5) ** 3
    alb = hexc("#4a3428") * (0.9 + 0.2 * g[..., None]) * (1 - 0.15 * grain[..., None])
    save("darkwood_albedo.png", alb)


# ---------------------------------------------------------------- fabrics & rugs
def rug_living(S=1024):
    im = Image.new("RGB", (S, S), (236, 224, 204))
    d = ImageDraw.Draw(im)
    # border
    d.rectangle([24, 24, S - 25, S - 25], outline=(196, 92, 62), width=10)
    d.rectangle([48, 48, S - 49, S - 49], outline=(219, 166, 70), width=4)
    # big organic shapes (original layout)
    d.pieslice([120, 560, 520, 960], 180, 360, fill=(196, 92, 62))
    d.pieslice([560, 120, 900, 460], 0, 180, fill=(219, 166, 70))
    d.ellipse([600, 640, 760, 800], fill=(140, 158, 112))
    d.pieslice([300, 200, 560, 460], 90, 270, fill=(166, 70, 60))
    d.ellipse([180, 260, 250, 330], fill=(219, 166, 70))
    for i in range(7):
        x = 640 + i * 38
        d.ellipse([x, 880, x + 18, 898], fill=(140, 158, 112))
    d.arc([420, 420, 640, 640], 0, 360, fill=(196, 92, 62), width=8)
    a = np.asarray(im).astype(np.float32) / 255
    a = a * (0.92 + 0.12 * fbm((S, S), 32, 3, 51)[..., None])  # woven texture
    save("rug_living.png", a)


def rug_bed(S=512):
    im = Image.new("RGB", (S, S), (70, 72, 80))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, S - 21, S - 21], outline=(120, 120, 128), width=6)
    for i in range(6):
        y = 90 + i * 60
        d.line([(60, y), (S - 60, y)], fill=(92, 94, 104), width=12)
    a = np.asarray(im).astype(np.float32) / 255
    a = a * (0.9 + 0.15 * fbm((S, S), 40, 2, 52)[..., None])
    save("rug_bed.png", a)


def duvet(S=512):
    a = np.ones((S, S, 3), np.float32) * hexc("#f3eee6")
    im = Image.fromarray((a * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    step = 32
    for j in range(S // step):
        for i in range(S // step):
            x = i * step + (step // 2 if j % 2 else 0) + 8
            y = j * step + 8
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(120, 116, 138))
    a = np.asarray(im).astype(np.float32) / 255
    a = a * (0.95 + 0.07 * fbm((S, S), 6, 3, 61)[..., None])
    save("duvet.png", a)


def denim(S=512):
    st = streaks((S, S), 70, False, 8)
    st2 = streaks((S, S), 71, True, 8)
    b = fbm((S, S), 5, 3, 72)
    alb = hexc("#5f7fa8") * (0.85 + 0.15 * st[..., None] + 0.1 * st2[..., None]) * (0.9 + 0.15 * b[..., None])
    save("denim.png", alb)


def knit(name, col, S=256):
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    v = (np.sin(xs / S * 2 * math.pi * 24) * 0.5 + 0.5) * (np.sin(ys / S * 2 * math.pi * 48) * 0.5 + 0.5)
    alb = hexc(col) * (0.85 + 0.2 * v[..., None]) * (0.95 + 0.08 * fbm((S, S), 4, 2, 73)[..., None])
    save(name, alb)


def grass(S=512):
    b = fbm((S, S), 6, 5, 81)
    st = streaks((S, S), 82, False, 6)
    alb = lerp(hexc("#6f8f4e"), hexc("#97ae5c"), b[..., None]) * (0.9 + 0.15 * st[..., None])
    save("grass.png", alb)


def paving(S=512):
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    n = 4
    fx = (xs / (S / n)) % 1
    fy = (ys / (S / n)) % 1
    e = np.clip(np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)) * 60, 0, 1)
    b = fbm((S, S), 8, 3, 83)
    alb = hexc("#bdb3a3") * (0.85 + 0.2 * b[..., None]) * (0.75 + 0.25 * e[..., None])
    save("paving.png", alb)


def siding(S=512):
    ys, xs = np.mgrid[0:S, 0:S].astype(np.float32)
    fy = (ys / (S / 8)) % 1
    sh = 0.82 + 0.18 * fy
    b = fbm((S, S), 4, 3, 84)
    alb = hexc("#efe2c8") * sh[..., None] * (0.94 + 0.08 * b[..., None])
    save("siding.png", alb)


# ---------------------------------------------------------------- art prints (original)
def prints():
    W, H = 512, 640
    # 1: sun over hills
    im = Image.new("RGB", (W, H), (244, 236, 222))
    d = ImageDraw.Draw(im)
    d.ellipse([176, 150, 336, 310], fill=(222, 120, 72))
    d.pieslice([-120, 330, 380, 830], 180, 360, fill=(120, 140, 100))
    d.pieslice([140, 380, 700, 900], 180, 360, fill=(70, 96, 80))
    d.rectangle([0, 600, W, H], fill=(70, 96, 80))
    im.save(os.path.join(OUT, "print_sun.png"))
    # 2: botanical line drawing
    im = Image.new("RGB", (W, H), (240, 234, 224))
    d = ImageDraw.Draw(im)
    d.line([(256, 600), (256, 120)], fill=(40, 46, 40), width=6)
    for i, y in enumerate(range(160, 560, 70)):
        s = -1 if i % 2 else 1
        x2 = 256 + s * 140
        d.ellipse([min(256, x2), y - 30, max(256, x2), y + 30], outline=(40, 46, 40), width=5)
        d.line([(256, y), (256 + s * 120, y)], fill=(40, 46, 40), width=3)
    im.save(os.path.join(OUT, "print_leaf.png"))
    # 3: waves
    im = Image.new("RGB", (W, H), (232, 222, 206))
    d = ImageDraw.Draw(im)
    cols = [(70, 110, 140), (110, 150, 170), (196, 92, 62), (219, 166, 70)]
    for k in range(9):
        y0 = 120 + k * 52
        pts = [(x, y0 + 18 * math.sin(x / 40 + k)) for x in range(40, 480, 6)]
        d.line(pts, fill=cols[k % 4], width=14)
    im.save(os.path.join(OUT, "print_wave.png"))
    # 4: big canvas: night meadow with stars (brush strokes)
    W2, H2 = 768, 1024
    a = np.zeros((H2, W2, 3), np.float32)
    top, bot = hexc("#1d2233"), hexc("#3a3550")
    t = np.linspace(0, 1, H2)[:, None, None]
    a[:] = lerp(top, bot, t)
    rng = np.random.default_rng(91)
    im = Image.fromarray((a * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for _ in range(90):
        x, y = rng.integers(0, W2), rng.integers(0, 560)
        r = rng.integers(2, 6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(246, 230, 190))
    d.ellipse([480, 120, 600, 240], fill=(246, 230, 190))
    for _ in range(900):
        x = rng.integers(0, W2)
        y = 640 + rng.integers(0, 380)
        h = rng.integers(40, 220)
        c = tuple(int(v) for v in rng.choice([[236, 232, 220], [200, 196, 186], [150, 150, 150]]))
        d.line([(x, y), (x + rng.integers(-12, 12), y - h)], fill=c, width=int(rng.integers(2, 5)))
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    im.save(os.path.join(OUT, "canvas_night.png"))
    # 5: record labels
    im = Image.new("RGB", (256, 256), (24, 24, 26))
    d = ImageDraw.Draw(im)
    for r in range(120, 40, -6):
        d.ellipse([128 - r, 128 - r, 128 + r, 128 + r], outline=(40, 40, 44), width=2)
    d.ellipse([88, 88, 168, 168], fill=(196, 92, 62))
    d.ellipse([124, 124, 132, 132], fill=(20, 20, 20))
    im.save(os.path.join(OUT, "vinyl.png"))
    # 6: shirt print (original sun logo)
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([78, 60, 178, 160], fill=(222, 120, 72, 255))
    for k in range(5):
        y = 170 + k * 14
        d.rectangle([60, y, 196, y + 7], fill=(80, 110, 150, 255) if k % 2 else (219, 166, 70, 255))
    im.save(os.path.join(OUT, "shirt_print.png"))
    print("wrote prints")


# ---------------------------------------------------------------- outside foliage backdrop
def foliage(S=512):
    a = np.zeros((S, S, 3), np.float32)
    b = fbm((S, S), 5, 5, 95)
    c = fbm((S, S), 12, 3, 96)
    a[:] = lerp(hexc("#4f6b3c"), hexc("#a9c06a"), np.clip(b * 1.4 - 0.2, 0, 1)[..., None])
    a *= (0.8 + 0.4 * c[..., None])
    save("foliage.png", a)


def hair(S=512):
    st = streaks((S, S), 101, False, 120)
    st2 = streaks((S, S), 102, False, 30)
    b = fbm((S, S), 3, 3, 103)
    alb = lerp(hexc("#3d2218"), hexc("#7a4630"), (st * 0.6 + st2 * 0.4)[..., None]) * (0.9 + 0.2 * b[..., None])
    save("hair.png", alb)


if __name__ == "__main__":
    brick()
    plaster("charcoal", "#3d3f45", var=0.12)
    plaster("cream_wall", "#eadfcd", var=0.06)
    wood()
    dark_wood()
    rug_living()
    rug_bed()
    duvet()
    denim()
    knit("knit_mustard.png", "#d9a441")
    grass()
    paving()
    siding()
    prints()
    foliage()
    hair()
