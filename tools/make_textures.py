"""Generates the game's original, seamless textures (colour + normal map).

Everything here is drawn from scratch with noise and simple shapes, so the art is
ours. Run from the project folder:  python3 tools/make_textures.py
Writes textures/<name>.png, <name>_n.png (normals) and <name>_h.png (height),
plus textures/preview.png.
"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIZE = 512
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textures")
rng = np.random.default_rng(1212)


# ---------- helpers -------------------------------------------------------

def value_noise(cells, size=SIZE, seed=None):
    """Seamless smooth noise in 0..1 with `cells` lattice cells across the tile."""
    r = np.random.default_rng(seed if seed is not None else rng.integers(1 << 30))
    grid = r.random((cells, cells))
    coords = np.arange(size) * cells / size
    i0 = np.floor(coords).astype(int)
    t = coords - i0
    t = t * t * (3 - 2 * t)
    i1 = (i0 + 1) % cells
    i0 = i0 % cells
    # interpolate rows then columns
    a = grid[i0][:, i0]
    b = grid[i0][:, i1]
    c = grid[i1][:, i0]
    d = grid[i1][:, i1]
    tx = t[None, :]
    ty = t[:, None]
    top = a + (b - a) * tx
    bot = c + (d - c) * tx
    return top + (bot - top) * ty


def fbm(base_cells, octaves=4, size=SIZE, gain=0.5):
    total = np.zeros((size, size))
    amp, norm, cells = 1.0, 0.0, base_cells
    for _ in range(octaves):
        if cells > size:
            break
        total += value_noise(cells, size) * amp
        norm += amp
        amp *= gain
        cells *= 2
    return total / norm


def normal_map(height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-dx, dy, np.ones_like(height)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def colorize(t, stops):
    """Map 0..1 values through colour stops [(pos, (r,g,b)), ...]."""
    t = np.clip(t, 0, 1)
    pos = np.array([s[0] for s in stops])
    cols = np.array([s[1] for s in stops], dtype=float)
    out = np.zeros(t.shape + (3,))
    for ch in range(3):
        out[..., ch] = np.interp(t, pos, cols[:, ch])
    return out


def save(name, rgb, height, strength):
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    Image.fromarray(rgb, "RGB").save(os.path.join(OUT, f"{name}.png"))
    Image.fromarray(normal_map(height, strength), "RGB").save(os.path.join(OUT, f"{name}_n.png"))
    # Height map (white = surface, black = deepest), used for real depth:
    # the block shader sinks brick grout, plank gaps and tile joints into the
    # surface with parallax, so they stay recessed as you walk past.
    h = (height - height.min()) / max(height.max() - height.min(), 1e-6)
    Image.fromarray((h * 255).astype(np.uint8), "L").save(os.path.join(OUT, f"{name}_h.png"))
    print("wrote", name)


def wrapped_cells(points, size=SIZE):
    """Distances to nearest and second-nearest point on a wrapping tile (Voronoi)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(float)
    d1 = np.full((size, size), 1e9)
    d2 = np.full((size, size), 1e9)
    idx = np.zeros((size, size), dtype=int)
    for k, (px, py) in enumerate(points):
        dx = np.abs(xx - px)
        dx = np.minimum(dx, size - dx)
        dy = np.abs(yy - py)
        dy = np.minimum(dy, size - dy)
        d = np.sqrt(dx * dx + dy * dy)
        closer = d < d1
        d2 = np.where(closer, d1, np.minimum(d2, d))
        idx = np.where(closer, k, idx)
        d1 = np.where(closer, d, d1)
    return d1, d2, idx


# ---------- building materials (1 tile = 1 metre) -------------------------

def bricks():
    rows, per_row = 6, 3
    bh = SIZE / rows
    bw = SIZE / per_row
    mortar = 7
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    row = (yy // bh).astype(int)
    shift = np.where(row % 2 == 1, bw / 2, 0)
    xs = (xx + shift) % SIZE
    col = (xs // bw).astype(int)
    lx = xs - col * bw
    ly = yy - row * bh
    edge = np.minimum.reduce([lx, bw - lx, ly, bh - ly])
    brick_id = row * per_row + col
    tint = rng.random(rows * per_row)[brick_id]
    grain = fbm(16, 4)
    shape = np.clip((edge - mortar / 2) / 5.0, 0, 1)
    shape = shape * shape * (3 - 2 * shape)
    brick_col = colorize(0.25 + tint * 0.5 + (grain - 0.5) * 0.35,
                         [(0, (120, 52, 40)), (0.5, (165, 76, 56)), (1, (196, 112, 82))])
    mortar_col = colorize(fbm(32, 3), [(0, (172, 164, 150)), (1, (212, 205, 190))])
    rgb = mortar_col + (brick_col - mortar_col) * shape[..., None]
    rgb *= (0.86 + 0.14 * np.clip(edge / 16, 0, 1))[..., None]  # soft edge shading
    height = shape * 0.8 + grain * 0.25
    save("brick", rgb, height, 6.0)


def planks():
    boards = 5
    bh = SIZE / boards
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    row = (yy // bh).astype(int)
    ly = yy - row * bh
    joint = (rng.random(boards) * SIZE)[row]
    lx = (xx - joint) % SIZE
    tint = rng.random(boards)[row]
    # long stretched grain: noise squashed horizontally
    g = value_noise(8, SIZE)[:, ::1]
    stretched = np.repeat(value_noise(64, SIZE)[:, :SIZE // 8], 8, axis=1)
    grain = 0.6 * stretched + 0.4 * fbm(24, 3)
    rings = 0.5 + 0.5 * np.sin((yy / bh * 9 + grain * 6 + row * 1.7) * 1.3)
    seam = np.clip(np.minimum(ly, bh - ly) / 4.0, 0, 1) * np.clip(np.minimum(lx, SIZE - lx) / 3.0, 0, 1)
    base = 0.3 + tint * 0.35 + (rings - 0.5) * 0.25 + (g - 0.5) * 0.1
    rgb = colorize(base, [(0, (112, 72, 44)), (0.5, (170, 118, 74)), (1, (212, 162, 106))])
    rgb *= (0.55 + 0.45 * seam)[..., None]
    # little nail heads near each board end
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for r in range(boards):
        cy = r * bh + bh / 2
        for jx in (joint[int(cy), 0] + 10, joint[int(cy), 0] - 10):
            for oy in (-bh * 0.25, bh * 0.25):
                x = jx % SIZE
                d.ellipse([x - 3, cy + oy - 3, x + 3, cy + oy + 3], fill=(84, 74, 66))
    rgb = np.asarray(img).astype(float)
    height = seam * 0.7 + rings * 0.15 + grain * 0.15
    save("planks", rgb, height, 5.0)


def concrete():
    mottling = fbm(4, 5)
    speck = rng.random((SIZE, SIZE))
    pores = (speck > 0.996).astype(float)
    t = 0.55 + (mottling - 0.5) * 0.5 + (speck - 0.5) * 0.06 - pores * 0.25
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    edge = np.minimum.reduce([xx, SIZE - 1 - xx, yy, SIZE - 1 - yy])
    seam = np.clip(edge / 3.0, 0, 1)
    rgb = colorize(t, [(0, (138, 136, 130)), (0.55, (184, 181, 174)), (1, (214, 211, 203))])
    rgb *= (0.75 + 0.25 * seam)[..., None]
    # two form-tie holes, like poured concrete panels
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for cx, cy in ((SIZE * 0.25, SIZE * 0.25), (SIZE * 0.75, SIZE * 0.25), (SIZE * 0.25, SIZE * 0.75), (SIZE * 0.75, SIZE * 0.75)):
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(128, 126, 121))
    rgb = np.asarray(img).astype(float)
    height = seam * 0.4 + mottling * 0.2 - pores * 0.3
    save("concrete", rgb, height, 3.0)


def cobblestone():
    # jittered grid gives evenly sized, rounded stones
    g = 6
    count = g * g
    cell = SIZE / g
    pts = np.array([((i + 0.5 + (rng.random() - 0.5) * 0.7) * cell, (j + 0.5 + (rng.random() - 0.5) * 0.7) * cell)
                    for j in range(g) for i in range(g)])
    d1, d2, idx = wrapped_cells(pts)
    edge = d2 - d1
    stone = np.clip(edge / 18.0, 0, 1)
    dome = np.sqrt(stone)
    tint = rng.random(count)[idx]
    grain = fbm(16, 4)
    rgb_stone = colorize(0.3 + tint * 0.45 + (grain - 0.5) * 0.3,
                         [(0, (104, 104, 102)), (0.5, (146, 144, 138)), (1, (186, 182, 172))])
    gap = colorize(fbm(32, 2), [(0, (66, 62, 56)), (1, (96, 90, 80))])
    mask = np.clip((edge - 3) / 4.0, 0, 1)
    rgb = gap + (rgb_stone * (0.75 + 0.25 * dome[..., None]) - gap) * mask[..., None]
    height = dome * 0.9 + grain * 0.2
    save("cobblestone", rgb, height, 7.0)


def stone_tiles():
    tiles = 2
    ts = SIZE / tiles
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    lx = xx % ts
    ly = yy % ts
    tid = (yy // ts).astype(int) * tiles + (xx // ts).astype(int)
    edge = np.minimum.reduce([lx, ts - lx, ly, ts - ly])
    bevel = np.clip((edge - 3) / 10.0, 0, 1)
    tint = rng.random(tiles * tiles)[tid]
    grain = fbm(8, 5)
    rgb = colorize(0.35 + tint * 0.3 + (grain - 0.5) * 0.4,
                   [(0, (150, 146, 136)), (0.5, (190, 184, 170)), (1, (220, 214, 200))])
    rgb *= (0.6 + 0.4 * bevel)[..., None]
    height = bevel + grain * 0.15
    save("stone_tiles", rgb, height, 5.0)


def roof_tiles():
    rows, per_row = 6, 5
    rh = SIZE / rows
    tw = SIZE / per_row
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    row = (yy // rh).astype(int)
    shift = np.where(row % 2 == 1, tw / 2, 0)
    xs = (xx + shift) % SIZE
    col = (xs // tw).astype(int)
    lx = (xs - col * tw) / tw - 0.5
    ly = (yy - row * rh) / rh
    # rounded bottom edge of each tile (scallop)
    curve = 1.0 - np.clip(ly + (lx * 2) ** 2 * 0.35, 0, 1)
    shade = np.clip(curve * 3, 0, 1)
    tint = rng.random(rows * per_row)[row * per_row + col]
    grain = fbm(16, 3)
    rgb = colorize(0.3 + tint * 0.4 + (grain - 0.5) * 0.3,
                   [(0, (140, 62, 44)), (0.5, (182, 88, 58)), (1, (214, 124, 84))])
    rgb *= (0.55 + 0.45 * shade)[..., None]
    rgb *= (0.85 + 0.15 * (1 - np.abs(lx * 2)))[..., None]
    height = shade * 0.8 + grain * 0.2
    save("roof_tiles", rgb, height, 6.0)


def drywall():
    paper = fbm(16, 4)
    fine = rng.random((SIZE, SIZE))
    t = 0.6 + (paper - 0.5) * 0.12 + (fine - 0.5) * 0.04
    rgb = colorize(t, [(0, (214, 208, 196)), (0.6, (236, 231, 221)), (1, (246, 242, 234))])
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    # faint taped seam down the middle and a soft edge, like real sheets
    seam = np.exp(-((xx - SIZE / 2) / 10.0) ** 2) * 0.035
    edge = np.clip(np.minimum.reduce([xx, SIZE - 1 - xx, yy, SIZE - 1 - yy]) / 2.0, 0, 1)
    rgb *= (1 - seam)[..., None] * (0.93 + 0.07 * edge)[..., None]
    save("drywall", rgb, paper * 0.15 + seam * 2, 2.0)


def glass(name, tint, alpha):
    """Tinted glass with a slim frame and soft highlights; colour and alpha baked in."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    edge = np.minimum.reduce([xx, SIZE - 1 - xx, yy, SIZE - 1 - yy])
    frame = (edge < 18).astype(float)
    inner_line = ((edge >= 18) & (edge < 22)).astype(float)
    streak = np.clip(1 - np.abs(((xx + yy) % SIZE) - SIZE * 0.35) / 18, 0, 1) * 0.8
    streak += np.clip(1 - np.abs(((xx + yy) % SIZE) - SIZE * 0.47) / 7, 0, 1) * 0.6
    tint = np.array(tint, dtype=float)
    rgb = np.ones((SIZE, SIZE, 3)) * tint * 255
    rgb = rgb + (255 - rgb) * (streak * 0.7)[..., None]
    rgb = rgb * (1 - frame * 0.18)[..., None]
    a = alpha + streak * 0.25 + frame * 0.45 + inner_line * 0.2
    rgba = np.dstack([np.clip(rgb, 0, 255), np.clip(a, 0, 1) * 255]).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(OUT, f"{name}.png"))
    print("wrote", name)


GLASS = {
    "glass_clear": ((0.86, 0.95, 1.0), 0.2),
    "glass_sky": ((0.5, 0.74, 0.95), 0.36),
    "glass_mint": ((0.55, 0.88, 0.68), 0.36),
    "glass_amber": ((0.98, 0.72, 0.32), 0.4),
    "glass_rose": ((0.96, 0.58, 0.66), 0.36),
    "glass_smoke": ((0.36, 0.36, 0.4), 0.5),
}


# ---------- terrain (tiled every few metres, tinted in the shader) --------

def grass():
    blades = rng.random((SIZE, SIZE))
    blades = np.repeat(blades[::3, :], 3, axis=0)[:SIZE]
    clumps = fbm(8, 4)
    t = clumps * 0.6 + blades * 0.25 + fbm(64, 2) * 0.15
    # light, slightly desaturated green; the shader tints it per area
    rgb = colorize(t, [(0, (84, 136, 64)), (0.5, (120, 172, 86)), (1, (160, 200, 112))])
    save("grass", rgb, t, 2.0)


def dirt():
    base = fbm(8, 5)
    pebbles_pts = rng.random((60, 2)) * SIZE
    d1, _, idx = wrapped_cells(pebbles_pts)
    radius = (3 + rng.random(60) * 6)[idx]
    peb = np.clip(1 - d1 / radius, 0, 1)
    rgb = colorize(base, [(0, (104, 74, 52)), (0.5, (138, 100, 70)), (1, (168, 128, 92))])
    peb_col = colorize(rng.random(60)[idx], [(0, (130, 120, 106)), (1, (178, 168, 150))])
    rgb = rgb + (peb_col - rgb) * (np.sqrt(peb) > 0.2)[..., None] * 0.9
    save("dirt", rgb, base * 0.4 + np.sqrt(peb) * 0.8, 4.0)


def sand():
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    warp = fbm(4, 3)
    ripples = 0.5 + 0.5 * np.sin((yy / SIZE * 14 + warp * 3) * 2 * np.pi)
    grain = rng.random((SIZE, SIZE))
    t = 0.5 + (ripples - 0.5) * 0.25 + (grain - 0.5) * 0.18 + (fbm(8, 3) - 0.5) * 0.3
    rgb = colorize(t, [(0, (206, 184, 140)), (0.5, (232, 214, 172)), (1, (248, 236, 204))])
    save("sand", rgb, ripples * 0.5 + grain * 0.1, 3.0)


def rock():
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    warp = fbm(4, 4)
    strata = 0.5 + 0.5 * np.sin((yy / SIZE * 6 + warp * 2.5) * 2 * np.pi)
    cracks = fbm(16, 4)
    t = strata * 0.45 + cracks * 0.55
    rgb = colorize(t, [(0, (110, 108, 104)), (0.5, (152, 148, 140)), (1, (192, 188, 178))])
    save("rock", rgb, t, 5.0)


def ore_mask():
    """Grey nugget mask; the terrain shader tints it per ore (coal, copper, iron, gold).
    Chunky, rounded nuggets read better on a phone than fine speckle."""
    r = np.random.default_rng(77)
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    wobble = value_noise(24) - 0.5
    field = np.zeros((SIZE, SIZE))
    for _ in range(46):
        px, py = r.random(2) * SIZE
        rad = r.uniform(9, 20)
        dx = (xx - px + SIZE / 2) % SIZE - SIZE / 2
        dy = (yy - py + SIZE / 2) % SIZE - SIZE / 2
        d = np.sqrt(dx * dx * r.uniform(0.6, 1.4) + dy * dy) / rad + wobble * 0.6
        field = np.maximum(field, np.clip((1.0 - d) * 4.0, 0, 1))
    facets = 0.78 + 0.22 * value_noise(64)
    out = (field * facets * 255).astype(np.uint8)
    Image.fromarray(out, "L").save(os.path.join(OUT, "ore_mask.png"))
    print("wrote ore_mask")


# Ore colours, matching the uniforms in shaders/terrain.gdshader.
ORES = {
    "coal_ore": (26, 26, 28),
    "copper_ore": (219, 128, 77),
    "iron_ore": (224, 178, 148),
    "gold_ore": (255, 209, 71),
}


def ore_swatch(name):
    rock_img = np.asarray(Image.open(os.path.join(OUT, "rock.png")).convert("RGB")).astype(float)
    mask = np.asarray(Image.open(os.path.join(OUT, "ore_mask.png"))).astype(float)[..., None] / 255.0
    col = np.array(ORES[name], float)[None, None, :]
    return Image.fromarray(np.clip(rock_img * (1 - mask) + col * mask, 0, 255).astype(np.uint8), "RGB")


# ---------- trees (mapped with the mesh's own UVs) ------------------------

def stretched_noise(cells_x, cells_y, seed):
    """Seamless noise with different detail across and along (for bark)."""
    a = value_noise(cells_x, seed=seed)
    b = value_noise(cells_y, seed=seed + 1)
    return a, b


def bark():
    """Brown bark with soft vertical ridges."""
    xx = np.arange(SIZE)[None, :].repeat(SIZE, 0) / SIZE
    warp = fbm(6, 3)
    ridges = 0.5 + 0.5 * np.sin((xx * 14 + warp * 1.6) * 2 * np.pi)
    ridges = ridges ** 1.6
    grain = np.repeat(rng.random((SIZE // 8, SIZE)), 8, axis=0)
    t = ridges * 0.6 + fbm(16, 3) * 0.3 + grain * 0.1
    rgb = colorize(t, [(0, (78, 52, 36)), (0.5, (118, 82, 58)), (1, (150, 108, 76))])
    save("bark", rgb, ridges * 0.8 + grain * 0.2, 6.0)


def birch_bark():
    """Pale birch bark with dark dashes."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    base = fbm(8, 3)
    rgb = colorize(base, [(0, (214, 208, 196)), (1, (244, 240, 230))])
    marks = np.zeros((SIZE, SIZE))
    r = np.random.default_rng(31)
    for _ in range(46):
        cx, cy = r.random(2) * SIZE
        w, h = r.uniform(18, 60), r.uniform(3, 8)
        dx = (xx - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (yy - cy + SIZE / 2) % SIZE - SIZE / 2
        marks = np.maximum(marks, np.clip(1.2 - np.sqrt((dx / w) ** 2 + (dy / h) ** 2), 0, 1))
    for _ in range(5):
        cx, cy = r.random(2) * SIZE
        dx = (xx - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (yy - cy + SIZE / 2) % SIZE - SIZE / 2
        marks = np.maximum(marks, np.clip(1.3 - np.sqrt((dx / 22) ** 2 + (dy / 14) ** 2) - (value_noise(16) - 0.5), 0, 1))
    m = np.clip(marks * 3, 0, 1)[..., None]
    rgb = rgb * (1 - m) + np.array([52, 46, 42]) * m
    save("birch_bark", rgb, base * 0.3 - marks * 0.6, 4.0)


def foliage():
    """Clusters of small leaves in light greys; the tree tints it green."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    shade = np.full((SIZE, SIZE), 0.5)
    height = np.zeros((SIZE, SIZE))
    r = np.random.default_rng(5)
    for _ in range(1700):
        cx, cy = r.random(2) * SIZE
        ang = r.uniform(0, np.pi)
        L, W = r.uniform(10, 18), r.uniform(5, 8)
        dx = (xx - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (yy - cy + SIZE / 2) % SIZE - SIZE / 2
        if abs(dx).min() > L or abs(dy).min() > L:
            pass
        u = dx * np.cos(ang) + dy * np.sin(ang)
        v = -dx * np.sin(ang) + dy * np.cos(ang)
        d = (u / L) ** 2 + (v / W) ** 2
        leaf = d < 1
        tone = r.uniform(0.7, 1.0)
        shade = np.where(leaf, tone * (1 - 0.25 * d), shade)
        height = np.where(leaf, 1 - d, height)
    shade = shade * (0.85 + 0.3 * fbm(8, 3))
    rgb = np.repeat((np.clip(shade, 0, 1) * 255)[..., None], 3, axis=2)
    save("foliage", rgb, height, 4.0)


BUILDING = ["planks", "brick", "concrete", "cobblestone", "stone_tiles", "roof_tiles", "drywall"]
TERRAIN = ["grass", "dirt", "sand", "rock"]
TREES = ["bark", "birch_bark", "foliage"]


def log_ends():
    """The cut ends of tree logs: our end-grain rings inside a band of bark,
    for the block trees (log_end for most trees, birch_log_end for birch)."""
    rings = np.asarray(Image.open(os.path.join(OUT, "end_grain.png")).convert("RGB"), float)
    ring_h = rings.mean(axis=2) / 255.0
    for name, bark_name in (("log_end", "bark"), ("birch_log_end", "birch_bark")):
        bark_rgb = np.asarray(Image.open(os.path.join(OUT, bark_name + ".png")).convert("RGB"), float)
        y, x = np.mgrid[0:SIZE, 0:SIZE]
        edge = np.minimum(np.minimum(x, SIZE - 1 - x), np.minimum(y, SIZE - 1 - y)) / SIZE
        # A slightly wobbly bark band about a ninth of the way in.
        wobble = (value_noise(6, seed=5) - 0.5) * 0.02
        band = edge < 0.1 + wobble
        rgb = np.where(band[..., None], bark_rgb, rings)
        # A thin dark line where the bark meets the wood.
        rim = np.abs(edge - (0.1 + wobble)) < 0.006
        rgb[rim] *= 0.6
        height = np.where(band, 0.7 + value_noise(16, seed=6) * 0.3, ring_h * 0.4)
        save(name, rgb, height, 4.0)


def preview():
    names = BUILDING + list(GLASS) + TERRAIN + list(ORES) + TREES
    cell = 256
    pad = 18
    label_h = 34
    cols = 6
    rows = (len(names) + cols - 1) // cols
    W = cols * (cell + pad) + pad
    H = rows * (cell + label_h + pad) + pad + 50
    sheet = Image.new("RGBA", (W, H), (246, 236, 220, 255))
    d = ImageDraw.Draw(sheet)
    font_paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
    try:
        title_font = ImageFont.truetype(font_paths[0], 26)
        font = ImageFont.truetype(font_paths[0], 18)
    except OSError:
        title_font = font = ImageFont.load_default()
    d.text((pad, 12), "Cozy game textures (2 x 2 tiles each, to show they repeat seamlessly)", fill=(80, 60, 44), font=title_font)
    for i, name in enumerate(names):
        r, c = divmod(i, cols)
        x = pad + c * (cell + pad)
        y = 50 + pad + r * (cell + label_h + pad)
        src = ore_swatch(name) if name in ORES else Image.open(os.path.join(OUT, f"{name}.png"))
        tex = src.convert("RGBA").resize((cell // 2, cell // 2), Image.LANCZOS)
        if name.startswith("glass"):
            # show glass over a little garden scene so the tint reads
            back = Image.new("RGBA", (cell, cell), (150, 196, 120, 255))
            ImageDraw.Draw(back).rectangle([0, 0, cell, cell * 0.55], fill=(170, 206, 236, 255))
            sheet.paste(back, (x, y))
        for ty in range(2):
            for tx in range(2):
                sheet.alpha_composite(tex, (x + tx * cell // 2, y + ty * cell // 2)) if sheet.mode == "RGBA" else sheet.paste(tex, (x + tx * cell // 2, y + ty * cell // 2), tex)
        d.text((x, y + cell + 6), name.replace("_", " ").title(), fill=(80, 60, 44), font=font)
    sheet.save(os.path.join(OUT, "preview.png"))
    print("wrote preview")


if __name__ == "__main__":
    import sys
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1:] == ["log_ends"]:
        log_ends()
        sys.exit()
    for fn in (planks, bricks, concrete, cobblestone, stone_tiles, roof_tiles, drywall, grass, dirt, sand, rock):
        fn()
    for fn in (bark, birch_bark, foliage):
        fn()
    log_ends()
    ore_mask()
    for name, (tint, alpha) in GLASS.items():
        glass(name, tint, alpha)
    preview()
