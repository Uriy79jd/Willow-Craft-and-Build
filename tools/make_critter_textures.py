"""Textures for the bees and their wild hive, drawn from scratch with noise.

Run from the project folder:  python3 tools/make_critter_textures.py
Writes textures/hive_paper.png, bee_fuzz.png and bee_wing.png (with _n normals).
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from make_textures import OUT, colorize, fbm, normal_map, save, value_noise  # noqa: E402

SIZE = 512


def hive_paper():
    """A wild hive's papery wax: wavy layered bands with soft scalloped edges,
    honey-gold with darker streaks where the layers tuck under each other."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float) / SIZE
    wobble = fbm(4, 4) * 0.09 + np.sin(xx * np.pi * 2 * 6) * 0.012
    bands = (yy * 7 + wobble * 7) % 1.0          # 7 layers per tile
    # Each layer bulges out near its lower lip, then tucks under the next one.
    lip = np.clip(bands, 0, 1) ** 1.6
    scallop = 0.5 + 0.5 * np.cos(xx * np.pi * 2 * 14 + np.floor(yy * 7 + wobble * 7) * 1.7)
    height = lip * 0.8 + scallop * lip * 0.15 + fbm(32, 3) * 0.12
    streak = value_noise(48, SIZE)[:, :] * 0.5 + fbm(16, 3) * 0.5
    t = lip * 0.7 + streak * 0.3
    rgb = colorize(t, [(0.0, (120, 74, 30)), (0.25, (176, 116, 44)), (0.6, (222, 166, 72)), (1.0, (243, 204, 120))])
    fibres = fbm(96, 2)
    rgb *= (0.92 + fibres[..., None] * 0.14)
    save("hive_paper", rgb, height, 5.0)


def bee_fuzz():
    """Soft short fur in light greys (the material tints it gold or brown)."""
    stretch = np.zeros((SIZE, SIZE))
    r = np.random.default_rng(77)
    # Lots of tiny hair strokes.
    for _ in range(9000):
        x, y = r.integers(0, SIZE, 2)
        length = r.integers(4, 10)
        dx, dy = r.normal(0, 0.35), 1.0
        for i in range(length):
            px = int(x + dx * i) % SIZE
            py = int(y + dy * i) % SIZE
            stretch[py, px] += 1.0 - i / length
    stretch = np.clip(stretch / 2.0, 0, 1)
    base = fbm(16, 3)
    t = 0.55 + stretch * 0.35 + base * 0.1
    rgb = np.repeat((np.clip(t, 0, 1) * 255)[..., None], 3, axis=2)
    save("bee_fuzz", rgb, stretch * 0.6 + base * 0.4, 3.0)


def bee_wing():
    """A clear wing with fine dark veins; alpha in the PNG."""
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(float) / SIZE
    veins = np.zeros((SIZE, SIZE))
    # A few long veins along the wing and cross veins between them.
    for k in range(5):
        off = (k + 0.5) / 5 + 0.03 * np.sin(xx * 9 + k)
        veins = np.maximum(veins, np.exp(-((yy - off) ** 2) / 0.00004))
    for k in range(8):
        off = (k + 0.5) / 8 + 0.04 * np.sin(yy * 7 + k * 2)
        veins = np.maximum(veins, 0.7 * np.exp(-((xx - off) ** 2) / 0.00003))
    shimmer = fbm(4, 3)
    rgb = colorize(shimmer, [(0.0, (226, 238, 246)), (0.5, (240, 246, 236)), (1.0, (236, 232, 248))])
    rgb = rgb * (1 - veins[..., None]) + np.array([70, 56, 44]) * veins[..., None]
    alpha = 0.32 + veins * 0.6
    img = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    Image.fromarray(img, "RGBA").save(os.path.join(OUT, "bee_wing.png"))
    Image.fromarray(normal_map(veins * 0.5, 2.0), "RGB").save(os.path.join(OUT, "bee_wing_n.png"))
    print("wrote bee_wing")


if __name__ == "__main__":
    hive_paper()
    bee_fuzz()
    bee_wing()
