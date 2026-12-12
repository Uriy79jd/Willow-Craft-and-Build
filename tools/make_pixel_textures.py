"""Crisp, blocky textures in the spirit of Minecraft but a touch more detailed:
every block face is drawn at 32 x 32 pixels and blown up with hard edges, so
the world reads as clean pixel blocks from up close and from far away.

Run from the project folder:  python3 tools/make_pixel_textures.py [what ...]
  what: terrain, logs, leaves, plants, pixelate (the building blocks), all
Writes textures/<name>.png (+ _n normal and _h height where blocks need them).
All of it is drawn here from scratch, so the art is ours.
"""
import os
import sys
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textures")
P = 32          # pixels per block face
UP = 16         # each pixel becomes UP x UP texels (512 x 512 files)


# ---------------------------------------------------------------- helpers

def rng(seed):
    return np.random.default_rng(seed)


def noise(cells, seed, size=P):
    """Seamless smooth noise 0..1 on a size x size tile."""
    g = rng(seed).random((cells, cells))
    c = np.arange(size) * cells / size
    i0 = np.floor(c).astype(int)
    t = c - i0
    t = t * t * (3 - 2 * t)
    i1 = (i0 + 1) % cells
    i0 %= cells
    a, b, cc, d = g[i0][:, i0], g[i0][:, i1], g[i1][:, i0], g[i1][:, i1]
    top = a + (b - a) * t[None, :]
    bot = cc + (d - cc) * t[None, :]
    return top + (bot - top) * t[:, None]


def ramp(t, stops):
    """0..1 through colour stops, snapped to the stops' colours (a small palette)."""
    t = np.clip(t, 0, 0.999)
    cols = np.array(stops, dtype=float)
    i = np.floor(t * len(stops)).astype(int)
    return cols[i]


def blobs(count, rmin, rmax, seed, size=P):
    """Little clusters (wrapping), each a few pixels: returns mask and cluster id."""
    r = rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(float)
    mask = np.zeros((size, size), bool)
    ids = np.full((size, size), -1)
    for k in range(count):
        px, py = r.random(2) * size
        rad = r.uniform(rmin, rmax)
        dx = (xx - px + size / 2) % size - size / 2
        dy = (yy - py + size / 2) % size - size / 2
        lump = r.random((size, size)) * 0.6
        m = (dx * dx + dy * dy) / (rad * rad) + lump * 0.4 < 1.0
        mask |= m
        ids[m] = k
    return mask, ids


def big(a):
    """Pixel art up to 512 with hard edges."""
    return np.repeat(np.repeat(a, UP, axis=0), UP, axis=1)


def normals(height, strength):
    """Normal map from a pixel height map: each pixel is a little raised tile."""
    h = big(height.astype(float))
    # Bevel: inside each pixel the height rounds off a touch toward its edges, so
    # every pixel catches the light like Minecraft's textures with a shader on.
    yy, xx = np.mgrid[0:h.shape[0], 0:h.shape[1]]
    fx = (xx % UP + 0.5) / UP
    fy = (yy % UP + 0.5) / UP
    bevel = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy))
    h = h + np.clip(bevel * 4, 0, 1) * 0.06
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.stack([-dx, dy, np.ones_like(h)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def save(name, rgb, height=None, strength=3.0, alpha=None, height_map=False):
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    if alpha is not None:
        a = (alpha > 0).astype(np.uint8) * 255
        img = np.dstack([rgb, a])
        img = _bleed(img)
        Image.fromarray(big(img), "RGBA").save(os.path.join(OUT, f"{name}.png"))
    else:
        Image.fromarray(big(rgb), "RGB").save(os.path.join(OUT, f"{name}.png"))
    if height is not None:
        Image.fromarray(normals(height, strength), "RGB").save(os.path.join(OUT, f"{name}_n.png"))
    if height_map and height is not None:
        h = (height - height.min()) / max(height.max() - height.min(), 1e-6)
        Image.fromarray(big((h * 255).astype(np.uint8)), "L").save(os.path.join(OUT, f"{name}_h.png"))
    print("wrote", name)


def _bleed(img):
    """Fill clear pixels with their neighbours' colour so far-off leaves keep no dark fringe."""
    out = img.copy()
    solid = out[..., 3] > 0
    for _ in range(4):
        acc = np.zeros(out.shape[:2] + (3,))
        cnt = np.zeros(out.shape[:2])
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                s = np.roll(np.roll(solid, dy, 0), dx, 1)
                acc += np.roll(np.roll(out[..., :3], dy, 0), dx, 1) * s[..., None]
                cnt += s
        fill = (~solid) & (cnt > 0)
        out[..., :3][fill] = (acc[fill] / cnt[fill][:, None]).astype(np.uint8)
        solid = solid | fill
    return out


def shade(rgb, amount):
    return rgb * amount


# ---------------------------------------------------------------- terrain

def grass_top():
    n = noise(4, 1) * 0.55 + rng(2).random((P, P)) * 0.45
    # A few blade highlights in short vertical dashes.
    r = rng(3)
    for _ in range(46):
        x, y = r.integers(0, P, 2)
        n[y, x] = min(1, n[y, x] + 0.35)
        n[(y + 1) % P, x] = min(1, n[(y + 1) % P, x] + 0.2)
    rgb = ramp(n, [(70, 124, 52), (84, 142, 60), (98, 158, 66), (112, 172, 74), (130, 186, 84), (150, 200, 96)])
    save("grass", rgb, n, 2.5)
    return rgb, n


def dirt_pixels(seed=10):
    n = noise(5, seed) * 0.5 + rng(seed + 1).random((P, P)) * 0.5
    rgb = ramp(n, [(92, 62, 42), (108, 74, 50), (122, 86, 58), (138, 98, 66), (152, 112, 78)])
    # Little stones and darker crumbs.
    m, ids = blobs(10, 0.8, 1.6, seed + 2)
    stone = np.array([150, 138, 124], float)
    rgb[m] = stone * (0.85 + 0.25 * rng(seed + 3).random(m.sum()))[:, None]
    h = n * 0.5 + m * 0.6
    crumbs = rng(seed + 4).random((P, P)) > 0.93
    rgb[crumbs & ~m] *= 0.75
    h[crumbs & ~m] -= 0.3
    return rgb, h


def dirt():
    rgb, h = dirt_pixels()
    save("dirt", rgb, h, 3.0)


def grass_side(top_rgb):
    """Dirt with a ragged grass lip; alpha marks the grass so the shader can tint it."""
    rgb, h = dirt_pixels(30)
    r = rng(31)
    grass = np.zeros((P, P), bool)
    depth = 5 + (noise(6, 32, P)[0] * 4).astype(int)
    for x in range(P):
        d = depth[x] + (r.integers(0, 3) if r.random() < 0.35 else 0)
        grass[:d, x] = True
        if r.random() < 0.18:  # a drip
            grass[d:d + r.integers(1, 3), x] = True
    rgb[grass] = top_rgb[grass]
    # The lowest grass pixel in each column is a touch darker: a shadowed edge.
    edge = grass & ~np.roll(grass, -1, 0)
    rgb[edge] *= 0.82
    h[grass] = 0.9 + top_rgb[grass].mean(-1) / 255 * 0.2
    a = np.where(grass, 255, 0)
    img = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), a.astype(np.uint8)])
    Image.fromarray(big(img), "RGBA").save(os.path.join(OUT, "grass_side.png"))
    Image.fromarray(normals(h, 3.0), "RGB").save(os.path.join(OUT, "grass_side_n.png"))
    print("wrote grass_side")


def sand():
    n = noise(4, 40) * 0.45 + rng(41).random((P, P)) * 0.55
    rgb = ramp(n, [(196, 172, 122), (206, 184, 134), (214, 194, 146), (222, 204, 158), (230, 214, 170)])
    dots = rng(42).random((P, P)) > 0.95
    rgb[dots] = (196, 170, 128)
    save("sand", rgb, n * 0.4 - dots * 0.3, 2.0)


def rock():
    n = noise(6, 50) * 0.6 + rng(51).random((P, P)) * 0.4
    rgb = ramp(n, [(104, 104, 104), (118, 118, 116), (130, 130, 128), (142, 141, 138), (154, 153, 150)])
    # Short darker cracks, like Minecraft stone.
    r = rng(52)
    h = n * 0.6
    for _ in range(14):
        x, y = r.integers(0, P, 2)
        length = r.integers(2, 6)
        horiz = r.random() < 0.6
        for i in range(length):
            xx, yy = (x + i) % P if horiz else x, y if horiz else (y + i) % P
            rgb[yy, xx] = (88, 88, 88)
            h[yy, xx] -= 0.5
            if i % 2 == 0:
                rgb[(yy + 1) % P, xx] = (168, 167, 163)
                h[(yy + 1) % P, xx] += 0.2
    save("rock", rgb, h, 3.0)


def ore_mask():
    """Chunky ore nuggets (grey 0..1); the terrain shader tints them per ore."""
    m, ids = blobs(7, 1.2, 2.2, 60)
    v = np.zeros((P, P))
    lum = 0.55 + 0.35 * rng(61).random((P, P))
    v[m] = lum[m]
    # A bright pixel on the top-left of each nugget.
    hi = m & ~np.roll(m, 1, 0) & ~np.roll(m, 1, 1)
    v[hi] = 1.0
    img = (np.clip(v, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(big(img), "L").save(os.path.join(OUT, "ore_mask.png"))
    print("wrote ore_mask")


# ---------------------------------------------------------------- logs

LOGS = {
    # species: bark colours (dark..light), ring colours (dark..light), style
    "oak": ([(76, 56, 34), (92, 68, 42), (108, 80, 50), (124, 94, 60)], [(130, 96, 58), (156, 120, 76), (178, 142, 94)], "stripes"),
    "apple_tree": ([(84, 60, 44), (100, 72, 52), (116, 86, 62), (132, 100, 72)], [(142, 104, 70), (166, 128, 88), (188, 150, 106)], "stripes"),
    "maple": ([(88, 74, 64), (104, 88, 76), (118, 102, 88), (134, 116, 100)], [(156, 120, 84), (178, 142, 102), (198, 164, 120)], "stripes"),
    "spruce": ([(46, 32, 22), (58, 42, 28), (70, 50, 34), (82, 60, 40)], [(104, 76, 46), (126, 94, 58), (146, 112, 72)], "plates"),
    "pine": ([(86, 54, 36), (104, 66, 42), (122, 80, 50), (140, 94, 60)], [(150, 110, 70), (172, 132, 86), (192, 152, 102)], "plates"),
    "birch": ([(210, 206, 196), (224, 220, 210), (236, 233, 224), (246, 244, 238)], [(186, 160, 116), (204, 180, 136), (220, 198, 156)], "birch"),
    "cherry": ([(58, 34, 38), (72, 42, 46), (86, 52, 54), (100, 62, 62)], [(176, 110, 104), (200, 134, 124), (220, 158, 146)], "rings"),
    "willow": ([(88, 82, 64), (102, 96, 74), (116, 108, 84), (130, 122, 96)], [(150, 128, 92), (172, 150, 110), (190, 170, 128)], "stripes"),
    "palm": ([(116, 92, 62), (136, 108, 74), (156, 126, 88), (174, 144, 102)], [(170, 140, 96), (190, 162, 114), (208, 182, 132)], "rings"),
}


def log_side(name, bark, style, seed):
    r = rng(seed)
    if style == "birch":
        n = r.random((P, P)) * 0.4 + 0.6
        rgb = ramp(n, bark)
        h = n * 0.3
        # Black dashes across the bark.
        for _ in range(16):
            x, y = r.integers(0, P, 2)
            w = r.integers(2, 6)
            for i in range(w):
                rgb[y, (x + i) % P] = (40, 38, 36) if i % 3 else (70, 66, 60)
                h[y, (x + i) % P] = 0.0
            if r.random() < 0.5:
                rgb[(y + 1) % P, x] = (60, 56, 52)
    else:
        col = noise(8, seed, P)[0]  # per column
        stripes = np.tile(col, (P, 1))
        grain = r.random((P, P))
        if style == "plates":
            rowshift = (noise(4, seed + 1, P) * 6).astype(int)
            n = np.take_along_axis(np.tile(np.arange(P), (P, 1)) * 0 + stripes, (np.arange(P)[None, :] + rowshift) % P, 1)
            n = n * 0.6 + grain * 0.4
            plates = (np.arange(P)[:, None] // 5 + (np.arange(P)[None, :] // 4)) % 3 == 0
            n = np.where(plates, n * 0.55, n)
        elif style == "rings":
            n = stripes * 0.3 + grain * 0.3 + 0.4
            bands = (np.arange(P) % 6 == 0)
            n[bands, :] *= 0.45
        else:
            n = stripes * 0.65 + grain * 0.35
            # Deep vertical furrows.
            for x in range(P):
                if col[x] < 0.32:
                    n[:, x] *= 0.55
        rgb = ramp(n, bark)
        h = n
    save("log_" + name, rgb, h, 3.5)


def log_top(name, bark, rings, seed):
    yy, xx = np.mgrid[0:P, 0:P]
    c = (P - 1) / 2
    d = np.maximum(abs(xx - c), abs(yy - c))  # square rings like a block
    d = d + rng(seed).random((P, P)) * 0.9
    ring = (np.floor(d / 2.6) % 2 == 0)
    rgb = np.where(ring[..., None], np.array(rings[1], float), np.array(rings[2], float))
    rgb[d < 2.5] = rings[0]
    edge = np.maximum(abs(xx - c), abs(yy - c)) > c - 2
    bark_rgb = ramp(rng(seed + 1).random((P, P)), bark)
    rgb[edge] = bark_rgb[edge]
    h = np.where(ring, 0.5, 0.6) - edge * 0.0 + rng(seed + 2).random((P, P)) * 0.1
    save("log_%s_top" % name, rgb, h, 2.5)


def logs():
    for k, (name, (bark, rings, style)) in enumerate(LOGS.items()):
        log_side(name, bark, style, 100 + k * 7)
        log_top(name, bark, rings, 200 + k * 7)


# ---------------------------------------------------------------- leaves

LEAVES = {
    # species: colours dark..light, hole amount
    "oak": [(42, 88, 34), (56, 108, 42), (70, 126, 50), (88, 144, 60), (108, 162, 72)],
    "apple_tree": [(40, 92, 40), (54, 112, 48), (70, 132, 58), (90, 152, 70), (112, 170, 84)],
    "birch": [(80, 120, 40), (100, 140, 48), (120, 160, 58), (142, 178, 70), (166, 196, 88)],
    "maple": [(150, 56, 26), (184, 80, 32), (212, 112, 40), (232, 146, 56), (244, 182, 84)],
    "cherry": [(206, 110, 146), (226, 140, 172), (240, 170, 196), (250, 198, 214), (255, 222, 232)],
    "willow": [(78, 112, 44), (96, 132, 52), (116, 152, 62), (138, 172, 74), (162, 190, 92)],
    "spruce": [(26, 56, 40), (34, 70, 48), (44, 84, 56), (56, 98, 64), (70, 112, 74)],
    "pine": [(36, 70, 42), (46, 86, 50), (58, 102, 58), (72, 118, 66), (88, 134, 78)],
    "palm": [(52, 112, 46), (66, 132, 54), (84, 150, 62), (104, 168, 74), (128, 186, 90)],
}


def leaf_block(name, cols, seed, holes=0.2):
    r = rng(seed)
    n = noise(5, seed) * 0.5 + r.random((P, P)) * 0.5
    rgb = ramp(n, cols)
    # Leaves in little clumps of 2-3 pixels: light on top, dark under.
    m, ids = blobs(34, 1.0, 1.8, seed + 1)
    top_edge = m & ~np.roll(m, 1, 0)
    under = ~m & np.roll(m, 1, 0)
    rgb[top_edge] = np.array(cols[-1], float)
    rgb[under] = np.array(cols[0], float) * 0.9
    h = n * 0.5 + m * 0.4
    # See-through gaps, in small irregular groups.
    gaps = (noise(7, seed + 2) * 0.75 + r.random((P, P)) * 0.25) < holes + 0.04
    gaps &= ~top_edge
    alpha = (~gaps).astype(int)
    if name == "cherry":
        # A few green leaves between the blossom.
        g = r.random((P, P)) > 0.9
        rgb[g] = (96, 150, 70)
    if name == "apple_tree":
        pass
    save("leafblock_" + name, rgb, h, 3.0, alpha=alpha)


def leaves():
    for k, (name, cols) in enumerate(LEAVES.items()):
        leaf_block(name, cols, 300 + k * 11, 0.26 if name in ("spruce", "pine") else 0.2)


# ---------------------------------------------------------------- plants

def plant_sprite(name, draw, h=P):
    """A cross-shaped plant: draw(rgb, alpha, rng) paints a P-wide, h-tall picture."""
    rgb = np.zeros((h, P, 3))
    a = np.zeros((h, P), int)
    draw(rgb, a, rng(hash(name) % 10000))
    save("plant_" + name, rgb, alpha=a)


def _blade(rgb, a, x, y0, length, lean, cols, r):
    x = float(x)
    for i in range(length):
        y = y0 - i
        if y < 0:
            break
        xi = int(round(x)) % P
        t = i / max(1, length - 1)
        rgb[y, xi] = cols[min(len(cols) - 1, int(t * len(cols)))]
        a[y, xi] = 1
        x += lean * (0.15 + t * 0.6)


GRASS_COLS = [(72, 122, 52), (88, 140, 60), (104, 156, 68), (124, 172, 80), (146, 188, 92)]


def short_grass(rgb, a, r):
    for _ in range(22):
        x = r.integers(2, P - 2)
        _blade(rgb, a, x, P - 1, int(r.integers(9, 22)), r.uniform(-1, 1), GRASS_COLS, r)


def tall_grass(rgb, a, r):
    hh = rgb.shape[0]
    for _ in range(26):
        x = r.integers(3, P - 3)
        _blade(rgb, a, x, hh - 1, int(r.integers(26, hh - 4)), r.uniform(-1.1, 1.1), GRASS_COLS, r)


def flower(head_cols, centre, petals="round", stem_len=14):
    def draw(rgb, a, r):
        stem = [(62, 110, 44), (74, 128, 50)]
        cx = P // 2
        top = P - 1 - stem_len
        for y in range(top, P):
            rgb[y, cx] = stem[(y // 3) % 2]
            a[y, cx] = 1
        # Two leaves on the stem.
        for side, yy in ((-1, P - 5), (1, P - 8)):
            for i in range(1, 4):
                rgb[yy - (i // 2), cx + side * i] = (84, 140, 56)
                a[yy - (i // 2), cx + side * i] = 1
        if petals == "round":
            for dy in range(-3, 4):
                for dx in range(-3, 4):
                    if dx * dx + dy * dy <= 10:
                        rgb[top + dy, cx + dx] = head_cols[0] if dx * dx + dy * dy > 4 else head_cols[1]
                        a[top + dy, cx + dx] = 1
        elif petals == "tulip":
            for dy in range(-4, 2):
                w = 2 if dy > -3 else 1
                for dx in range(-w, w + 1):
                    rgb[top + dy, cx + dx] = head_cols[0] if abs(dx) == w else head_cols[1]
                    a[top + dy, cx + dx] = 1
            for dx in (-2, 0, 2):
                rgb[top - 5, cx + dx] = head_cols[0]
                a[top - 5, cx + dx] = 1
        elif petals == "spike":
            for dy in range(0, 12):
                w = 1 if dy % 2 else 2
                for dx in range(-w, w + 1):
                    if r.random() < 0.85:
                        rgb[top - 10 + dy, cx + dx] = head_cols[dy % 2]
                        a[top - 10 + dy, cx + dx] = 1
        rgb[top, cx] = centre
        a[top, cx] = 1
    return draw


def sunflower(rgb, a, r):
    hh = rgb.shape[0]
    cx = P // 2
    for y in range(14, hh):
        rgb[y, cx] = (70, 118, 46) if (y // 3) % 2 else (82, 134, 52)
        a[y, cx] = 1
        if y % 9 == 0 and 24 < y < hh - 4:
            side = 1 if (y // 9) % 2 else -1
            for i in range(1, 6):
                yy = y - i // 2
                rgb[yy, cx + side * i] = (88, 144, 58) if i < 4 else (110, 160, 70)
                a[yy, cx + side * i] = 1
                rgb[yy + 1, cx + side * i] = (66, 112, 44)
                a[yy + 1, cx + side * i] = 1
    # A big face of petals around a brown middle.
    cy = 10
    for dy in range(-9, 10):
        for dx in range(-9, 10):
            d = (dx * dx + dy * dy) ** 0.5
            if d <= 9 and 0 <= cx + dx < P:
                if d <= 4.5:
                    rgb[cy + dy, cx + dx] = (96, 62, 30) if (dx + dy) % 2 else (120, 80, 38)
                elif d <= 6.5 or (d <= 9 and (int(abs(np.arctan2(dy, dx)) * 4) % 2 == 0)):
                    rgb[cy + dy, cx + dx] = (246, 196, 40) if d < 7.5 else (232, 168, 30)
                else:
                    continue
                a[cy + dy, cx + dx] = 1


def sapling(species):
    leaf = LEAVES[species]
    bark = LOGS[species][0]

    def draw(rgb, a, r):
        cx = P // 2
        for y in range(16, P):
            rgb[y, cx] = bark[1] if y % 3 else bark[2]
            a[y, cx] = 1
        if species in ("spruce", "pine"):
            for i, w in enumerate([1, 2, 3, 2, 4, 3, 5, 4, 6]):
                y = 6 + i * 2
                for dx in range(-w, w + 1):
                    rgb[y, cx + dx] = leaf[(dx + i) % len(leaf)]
                    a[y, cx + dx] = 1
                    rgb[y + 1, cx + dx] = leaf[1]
                    a[y + 1, cx + dx] = 1
        elif species == "palm":
            for k, (dx, dy) in enumerate([(-1, 0), (1, 0), (-1, -1), (1, -1)]):
                for i in range(1, 9):
                    x = cx + dx * i
                    y = 14 + int((i - 4) ** 2 * 0.25) + dy * 3
                    if 0 <= x < P:
                        rgb[y, x] = leaf[2 + (i % 2)]
                        a[y, x] = 1
        else:
            for dy in range(-7, 8):
                for dx in range(-8, 9):
                    if (dx / 8.5) ** 2 + (dy / 7.5) ** 2 <= 1 and r.random() < 0.88:
                        rgb[12 + dy, cx + dx] = leaf[min(4, max(0, int(2 - dy * 0.3 + r.integers(-1, 2))))]
                        a[12 + dy, cx + dx] = 1
            if species == "willow":
                for x in range(cx - 7, cx + 8, 3):
                    for y in range(14, 24):
                        rgb[y, x] = leaf[2]
                        a[y, x] = 1
    return draw


def plants():
    plant_sprite("short_grass", short_grass)
    plant_sprite("tall_grass", tall_grass, 2 * P)
    plant_sprite("daisy", flower([(240, 240, 236), (252, 252, 250)], (236, 196, 60)))
    plant_sprite("buttercup", flower([(236, 196, 40), (250, 220, 70)], (200, 150, 30)))
    plant_sprite("poppy", flower([(196, 40, 36), (226, 62, 50)], (40, 30, 30)))
    plant_sprite("cornflower", flower([(66, 96, 210), (96, 130, 236)], (40, 50, 120)))
    plant_sprite("pink_tulip", flower([(220, 120, 160), (246, 164, 196)], (246, 200, 220), "tulip"))
    plant_sprite("orange_tulip", flower([(220, 110, 40), (246, 150, 60)], (250, 190, 90), "tulip"))
    plant_sprite("lavender", flower([(140, 100, 200), (170, 132, 226)], (170, 132, 226), "spike", 20))
    plant_sprite("lupine", flower([(110, 90, 210), (210, 140, 220)], (230, 200, 240), "spike", 22))
    plant_sprite("foxglove", flower([(200, 90, 170), (236, 150, 206)], (240, 200, 230), "spike", 24))
    plant_sprite("sunflower", sunflower, 2 * P)
    for sp in LEAVES:
        plant_sprite(sp + "_sapling", sapling(sp))


# ------------------------------------------------- building blocks, pixelated

PIXELATE = ["planks", "birch_planks", "cherry_planks", "dark_planks", "brick", "cobblestone",
            "mossy_cobblestone", "stone_bricks", "smooth_stone", "stone_tiles", "roof_tiles",
            "concrete", "sandstone", "terracotta", "marble", "thatch", "white_tiles",
            "checker_tiles", "drywall", "painted_wood", "work_wood", "butcher_block"]


def pixelate(name):
    """Turn a smooth texture into a crisp 32 x 32 one with a small palette."""
    path = os.path.join(OUT, f"{name}.png")
    if not os.path.exists(path):
        return
    src = Image.open(path).convert("RGB")
    small = np.asarray(src.resize((P, P), Image.BOX)).astype(float)
    # A little more contrast per pixel, then snap to 8 tones of the texture.
    mean = small.mean(axis=(0, 1))
    small = mean + (small - mean) * 1.25
    lum = small.mean(-1)
    edges = np.quantile(lum, np.linspace(0, 1, 9)[1:-1])
    band = np.digitize(lum, edges)
    out = np.zeros_like(small)
    for b in range(8):
        sel = band == b
        if sel.any():
            out[sel] = small[sel].mean(0) * 0.5 + small[sel] * 0.5
    hpath = os.path.join(OUT, f"{name}_h.png")
    if os.path.exists(hpath):
        h = np.asarray(Image.open(hpath).convert("L").resize((P, P), Image.BOX)).astype(float) / 255
        h = np.round(h * 6) / 6
    else:
        h = lum / 255
    save(name, out, h, 3.0, height_map=os.path.exists(hpath))


def pixelate_all():
    for n in PIXELATE:
        pixelate(n)
    for c in ["black", "blue", "brown", "cream", "gray", "green", "lime", "orange", "pink", "purple", "red", "sky", "white", "yellow"]:
        pixelate("wool_" + c)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    what = sys.argv[1:] or ["all"]
    if "terrain" in what or "all" in what:
        top, _ = grass_top()
        grass_side(top)
        dirt()
        sand()
        rock()
        ore_mask()
    if "logs" in what or "all" in what:
        logs()
    if "leaves" in what or "all" in what:
        leaves()
    if "plants" in what or "all" in what:
        plants()
    if "pixelate" in what or "all" in what:
        pixelate_all()
