"""More of our own building textures: extra woods, stones, tiles, thatch and
wool in soft colours. Drawn from scratch like tools/make_textures.py, whose
helpers this uses. Run from the project folder:
    python3 tools/make_more_textures.py            (all of them)
    python3 tools/make_more_textures.py marble     (just some)
Writes textures/<name>.png, <name>_n.png and <name>_h.png, plus
textures/preview_more.png.
"""
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_textures as mt  # noqa: E402
from make_textures import SIZE, OUT, value_noise, fbm, colorize, save, wrapped_cells  # noqa: E402

rng = np.random.default_rng(2026)
mt.rng = rng

YY, XX = np.mgrid[0:SIZE, 0:SIZE].astype(float)


def _planks(name, stops, boards=5, knots=0):
    bh = SIZE / boards
    row = (YY // bh).astype(int)
    ly = YY - row * bh
    joint = (rng.random(boards) * SIZE)[row]
    lx = (XX - joint) % SIZE
    tint = rng.random(boards)[row]
    stretched = np.repeat(value_noise(64, SIZE)[:, :SIZE // 8], 8, axis=1)
    grain = 0.6 * stretched + 0.4 * fbm(24, 3)
    rings = 0.5 + 0.5 * np.sin((YY / bh * 9 + grain * 6 + row * 1.7) * 1.3)
    seam = np.clip(np.minimum(ly, bh - ly) / 4.0, 0, 1) * np.clip(np.minimum(lx, SIZE - lx) / 3.0, 0, 1)
    base = 0.3 + tint * 0.35 + (rings - 0.5) * 0.25 + (fbm(8, 2) - 0.5) * 0.1
    rgb = colorize(base, stops)
    # a few dark knots, for woods that have them
    for _ in range(knots):
        kx, ky = rng.random() * SIZE, rng.random() * SIZE
        dx = np.minimum(np.abs(XX - kx), SIZE - np.abs(XX - kx))
        dy = np.minimum(np.abs(YY - ky), SIZE - np.abs(YY - ky))
        k = np.exp(-((dx / 9) ** 2 + (dy / 5) ** 2))
        rgb *= (1 - 0.45 * k)[..., None]
    rgb *= (0.58 + 0.42 * seam)[..., None]
    height = seam * 0.7 + rings * 0.15 + grain * 0.15
    save(name, rgb, height, 5.0)


def birch_planks():
    _planks("birch_planks", [(0, (176, 150, 112)), (0.5, (214, 192, 152)), (1, (238, 222, 188))], knots=3)


def cherry_planks():
    _planks("cherry_planks", [(0, (150, 74, 70)), (0.5, (196, 112, 102)), (1, (226, 150, 136))])


def dark_planks():
    _planks("dark_planks", [(0, (52, 34, 24)), (0.5, (84, 56, 38)), (1, (118, 82, 56))], boards=6)


def _bricks(name, rows, per_row, mortar, stops, mortar_stops, strength=6.0, chip=0.0):
    bh = SIZE / rows
    bw = SIZE / per_row
    row = (YY // bh).astype(int)
    shift = np.where(row % 2 == 1, bw / 2, 0)
    xs = (XX + shift) % SIZE
    col = (xs // bw).astype(int)
    lx = xs - col * bw
    ly = YY - row * bh
    edge = np.minimum.reduce([lx, bw - lx, ly, bh - ly])
    tint = rng.random(rows * per_row)[row * per_row + col]
    grain = fbm(16, 4)
    rough = fbm(32, 3)
    # chipped corners: the edge eats in where rough noise is low
    edge = edge - chip * np.clip(0.5 - rough, 0, 1) * 10
    shape = np.clip((edge - mortar / 2) / 5.0, 0, 1)
    shape = shape * shape * (3 - 2 * shape)
    brick = colorize(0.25 + tint * 0.5 + (grain - 0.5) * 0.35, stops)
    mortar_col = colorize(rough, mortar_stops)
    rgb = mortar_col + (brick - mortar_col) * shape[..., None]
    rgb *= (0.86 + 0.14 * np.clip(edge / 16, 0, 1))[..., None]
    save(name, rgb, shape * 0.8 + grain * 0.25, strength)


def stone_bricks():
    _bricks("stone_bricks", 4, 2, 8,
            [(0, (108, 108, 106)), (0.5, (146, 145, 140)), (1, (178, 176, 170))],
            [(0, (82, 80, 76)), (1, (110, 106, 100))], chip=1.0)


def smooth_stone():
    mottle = fbm(6, 5)
    speck = rng.random((SIZE, SIZE))
    edge = np.minimum.reduce([XX, SIZE - 1 - XX, YY, SIZE - 1 - YY])
    rim = np.clip((edge - 10) / 6.0, 0, 1)
    t = 0.55 + (mottle - 0.5) * 0.35 + (speck - 0.5) * 0.05
    rgb = colorize(t, [(0, (132, 132, 130)), (0.5, (170, 170, 166)), (1, (198, 198, 194))])
    # a thin bevelled frame round each block, like Minecraft's smooth stone
    rgb *= (0.8 + 0.2 * rim)[..., None]
    save("smooth_stone", rgb, rim * 0.5 + mottle * 0.15, 4.0)


def sandstone():
    layers = fbm(4, 4)
    bands = 0.5 + 0.5 * np.sin(YY / SIZE * np.pi * 2 * 7 + layers * 4)
    grain = rng.random((SIZE, SIZE))
    t = 0.45 + (bands - 0.5) * 0.3 + (fbm(24, 3) - 0.5) * 0.2 + (grain - 0.5) * 0.08
    rgb = colorize(t, [(0, (196, 160, 104)), (0.5, (222, 192, 134)), (1, (240, 216, 166))])
    # a carved band near the top and bottom of each block
    top = np.exp(-((YY - SIZE * 0.12) / 5) ** 2) + np.exp(-((YY - SIZE * 0.88) / 5) ** 2)
    rgb *= (1 - 0.18 * top)[..., None]
    edge = np.minimum(YY, SIZE - 1 - YY)
    rgb *= (0.86 + 0.14 * np.clip(edge / 6, 0, 1))[..., None]
    save("sandstone", rgb, bands * 0.3 - top * 0.4 + grain * 0.05, 4.0)


def mossy_cobblestone():
    g = 6
    cell = SIZE / g
    pts = np.array([((i + 0.5 + (rng.random() - 0.5) * 0.7) * cell, (j + 0.5 + (rng.random() - 0.5) * 0.7) * cell)
                    for j in range(g) for i in range(g)])
    d1, d2, idx = wrapped_cells(pts)
    edge = d2 - d1
    stone = np.clip(edge / 18.0, 0, 1)
    dome = np.sqrt(stone)
    tint = rng.random(g * g)[idx]
    grain = fbm(16, 4)
    rock = colorize(0.3 + tint * 0.45 + (grain - 0.5) * 0.3,
                    [(0, (100, 102, 98)), (0.5, (140, 140, 132)), (1, (176, 174, 162))])
    gap = colorize(fbm(32, 2), [(0, (54, 60, 44)), (1, (82, 90, 64))])
    mask = np.clip((edge - 3) / 4.0, 0, 1)
    rgb = gap + (rock * (0.75 + 0.25 * dome[..., None]) - gap) * mask[..., None]
    # moss grows in the cracks and spreads over some stones
    moss_amount = fbm(6, 4)
    moss = np.clip((moss_amount - 0.45) * 4 + (1 - stone) * 0.9, 0, 1)
    moss_col = colorize(fbm(48, 3), [(0, (66, 96, 44)), (0.5, (96, 132, 58)), (1, (132, 162, 76))])
    rgb = rgb + (moss_col - rgb) * (moss * 0.85)[..., None]
    save("mossy_cobblestone", rgb, dome * 0.9 + grain * 0.2 + moss * 0.1, 7.0)


def marble():
    warp = fbm(3, 5)
    veins = np.abs(np.sin((XX + YY * 0.6) / SIZE * np.pi * 2 * 2 + warp * 9))
    fine = np.abs(np.sin((XX * 0.4 - YY) / SIZE * np.pi * 2 * 3 + fbm(6, 4) * 7))
    v = np.clip(1 - veins * 7, 0, 1) * 0.8 + np.clip(1 - fine * 14, 0, 1) * 0.35
    cloud = fbm(5, 4)
    rgb = colorize(0.6 + (cloud - 0.5) * 0.25, [(0, (214, 210, 204)), (0.6, (236, 233, 228)), (1, (248, 246, 242))])
    vein_col = np.array([132, 134, 140], dtype=float)
    rgb = rgb + (vein_col - rgb) * np.clip(v, 0, 1)[..., None] * 0.7
    edge = np.minimum.reduce([XX, SIZE - 1 - XX, YY, SIZE - 1 - YY])
    rgb *= (0.9 + 0.1 * np.clip(edge / 3, 0, 1))[..., None]
    save("marble", rgb, cloud * 0.1 - v * 0.05 + np.clip(edge / 3, 0, 1) * 0.2, 2.0)


def terracotta():
    mottle = fbm(5, 5)
    speck = rng.random((SIZE, SIZE))
    t = 0.5 + (mottle - 0.5) * 0.4 + (speck - 0.5) * 0.06
    rgb = colorize(t, [(0, (150, 78, 50)), (0.5, (184, 102, 66)), (1, (206, 128, 88))])
    edge = np.minimum.reduce([XX, SIZE - 1 - XX, YY, SIZE - 1 - YY])
    rgb *= (0.84 + 0.16 * np.clip(edge / 5, 0, 1))[..., None]
    save("terracotta", rgb, mottle * 0.2 + np.clip(edge / 5, 0, 1) * 0.3, 3.0)


def _tiles(name, n, colour_of, grout_col, grout=5):
    ts = SIZE / n
    lx = XX % ts
    ly = YY % ts
    ix = (XX // ts).astype(int)
    iy = (YY // ts).astype(int)
    edge = np.minimum.reduce([lx, ts - lx, ly, ts - ly])
    bevel = np.clip((edge - grout / 2) / 4.0, 0, 1)
    shine = fbm(8, 3)
    rgb = np.zeros((SIZE, SIZE, 3))
    for j in range(n):
        for i in range(n):
            m = (ix == i) & (iy == j)
            rgb[m] = colour_of(i, j)
    rgb *= (0.94 + (shine - 0.5) * 0.08 + rng.random((SIZE, SIZE)) * 0.02)[..., None]
    # glazed tiles: a soft highlight towards one corner of each tile
    glow = np.clip(1 - np.hypot(lx / ts - 0.3, ly / ts - 0.3) * 1.6, 0, 1) * 0.06
    rgb *= (1 + glow)[..., None]
    rgb *= (0.82 + 0.18 * np.clip(edge / 8, 0, 1))[..., None]
    g = np.array(grout_col, dtype=float)
    rgb = g + (rgb - g) * bevel[..., None]
    save(name, rgb, bevel * 0.8 + shine * 0.05, 5.0)


def white_tiles():
    _tiles("white_tiles", 4, lambda i, j: np.array([236, 236, 230]) - rng.random() * 8, (176, 172, 164))


def checker_tiles():
    _tiles("checker_tiles", 4, lambda i, j: np.array([236, 232, 222]) if (i + j) % 2 == 0 else np.array([52, 54, 60]),
           (150, 146, 138), grout=3)


def thatch():
    # long straw strands, sloping a little, in rows like a thatched roof
    rows = 4
    rh = SIZE / rows
    row = (YY // rh).astype(int)
    ly = (YY - row * rh) / rh
    strands = np.repeat(value_noise(128, SIZE)[:1, :], SIZE, axis=0)
    strands2 = np.repeat(value_noise(96, SIZE)[1:2, :], SIZE, axis=0)
    s = 0.6 * strands + 0.4 * np.roll(strands2, (row * 37)[:, 0], axis=1)[:, :]
    t = 0.35 + (s - 0.5) * 0.9 + (fbm(16, 3) - 0.5) * 0.2
    rgb = colorize(t, [(0, (138, 108, 52)), (0.5, (196, 160, 84)), (1, (232, 204, 128))])
    # each row overlaps the one below: darker at its bottom edge
    shade = 0.62 + 0.38 * np.clip((1 - ly) * 1.6, 0, 1)
    rgb *= shade[..., None]
    height = s * 0.5 + (1 - ly) * 0.6
    save("thatch", rgb, height, 6.0)


WOOL = {
    "white": (238, 234, 226), "cream": (234, 218, 184), "pink": (236, 168, 182),
    "red": (196, 70, 64), "orange": (230, 140, 64), "yellow": (238, 206, 88),
    "lime": (148, 196, 86), "green": (86, 132, 72), "sky": (128, 182, 226),
    "blue": (70, 98, 172), "purple": (142, 96, 176), "brown": (128, 88, 60),
    "gray": (126, 126, 128), "black": (44, 44, 48),
}


def _wool_pattern():
    # knitted look: little V stitches in columns, plus fuzzy fibres
    cols, rows = 16, 22
    cw, ch = SIZE / cols, SIZE / rows
    lx = (XX % cw) / cw - 0.5
    ly = (YY % ch) / ch
    v = np.abs(np.abs(lx) * 2 - (1 - ly) * 0.9)
    stitch = np.clip(1 - v * 2.2, 0, 1)
    fuzz = fbm(64, 3)
    height = stitch * 0.7 + fuzz * 0.3
    light = 0.82 + stitch * 0.18 + (fuzz - 0.5) * 0.12
    return light, height


def wool():
    light, height = _wool_pattern()
    for name, c in WOOL.items():
        rgb = np.array(c, dtype=float)[None, None, :] * light[..., None]
        save("wool_" + name, rgb, height, 4.0)


ALL = {
    "birch_planks": birch_planks, "cherry_planks": cherry_planks, "dark_planks": dark_planks,
    "stone_bricks": stone_bricks, "smooth_stone": smooth_stone, "sandstone": sandstone,
    "mossy_cobblestone": mossy_cobblestone, "marble": marble, "terracotta": terracotta,
    "white_tiles": white_tiles, "checker_tiles": checker_tiles, "thatch": thatch, "wool": wool,
}


def preview():
    names = [n for n in ALL if n != "wool"] + ["wool_" + w for w in WOOL]
    cell, pad, label_h, cols = 192, 14, 28, 7
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (cell + pad) + pad, rows * (cell + label_h + pad) + pad), (246, 236, 220))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    for i, name in enumerate(names):
        r, c = divmod(i, cols)
        x, y = pad + c * (cell + pad), pad + r * (cell + label_h + pad)
        tex = Image.open(os.path.join(OUT, f"{name}.png")).convert("RGB").resize((cell // 2, cell // 2), Image.LANCZOS)
        for ty in range(2):
            for tx in range(2):
                sheet.paste(tex, (x + tx * cell // 2, y + ty * cell // 2))
        d.text((x, y + cell + 5), name.replace("_", " ").title(), fill=(80, 60, 44), font=font)
    sheet.save(os.path.join(OUT, "preview_more.png"))
    print("wrote preview_more")


if __name__ == "__main__":
    wanted = sys.argv[1:] or list(ALL)
    for n in wanted:
        ALL[n]()
    preview()
