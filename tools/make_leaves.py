"""Draws the leaf cards the trees are built from: clumps of leaves with see-through
gaps between them, all drawn from scratch here so the art is ours.

Run from the project folder:  python3 tools/make_leaves.py
Writes the leaf cards to textures/ (RGBA): oak, apple, birch, maple, willow,
cherry blossom, pine needles, willow strands and a palm frond.
The trees tint these a little per clump, so they're drawn in a mid green.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textures")
BIG = 2048   # draw large, then shrink for smooth edges
SIZE = 512


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def leaf_outline(base, angle, length, width, lobes=0, serrate=0.0, steps=40):
    """Points around one leaf from its stalk end, pointing along `angle`."""
    bx, by = base
    ca, sa = math.cos(angle), math.sin(angle)
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(math.pi * min(1.0, t * 1.08)) ** 0.75 * (1.0 - 0.25 * t)
        if lobes:
            w *= 0.78 + 0.32 * abs(math.sin(t * math.pi * lobes))
        if serrate:
            w *= 1.0 - serrate * (i % 2)
        along = t * length
        for side, out in ((1, left), (-1, right)):
            x = along
            y = side * w
            out.append((bx + x * ca - y * sa, by + x * sa + y * ca))
    return left + right[::-1]


def maple_outline(base, angle, length, scale=1.0, steps=90):
    """A five-pointed maple leaf, stalk at `base`."""
    cx = base[0] + math.cos(angle) * length * 0.48
    cy = base[1] + math.sin(angle) * length * 0.48
    R = length * 0.52 * scale
    pts = []
    for i in range(steps):
        phi = i / steps * math.tau - math.pi  # 0 = pointing along `angle`
        points = abs(math.cos(phi * 2.5)) ** 3
        back = 0.55 + 0.45 * math.cos(phi * 0.5) ** 0.6
        rr = R * (0.5 + 0.5 * points) * back
        if i % 3 == 1:
            rr *= 0.93  # little teeth
        a = angle + phi + math.pi
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return pts


def draw_maple(draw, base, angle, length, color, light, dark):
    tip = (base[0] + math.cos(angle) * length, base[1] + math.sin(angle) * length)
    draw.polygon(maple_outline(base, angle, length), fill=dark)
    inner = maple_outline(base, angle, length, 0.9)
    draw.polygon(inner, fill=color)
    draw.polygon(inner[: len(inner) // 2 + 1], fill=light)
    mid = (base[0] + math.cos(angle) * length * 0.48, base[1] + math.sin(angle) * length * 0.48)
    for k in (-1.1, 0, 1.1):
        a = angle + k
        draw.line([mid, (mid[0] + math.cos(a) * length * 0.28, mid[1] + math.sin(a) * length * 0.28)], fill=dark, width=max(2, int(length * 0.03)))
    draw.line([base, mid], fill=dark, width=max(2, int(length * 0.035)))


def draw_leaf(draw, base, angle, length, width, color, light, dark, lobes=0, serrate=0.0):
    if lobes == 5:
        draw_maple(draw, base, angle, length, color, light, dark)
        return
    pts = leaf_outline(base, angle, length, width, lobes, serrate)
    draw.polygon(pts, fill=dark)
    # A slightly smaller fill leaves a thin dark rim, which reads well on a phone.
    inner = leaf_outline(base, angle, length * 0.97, width * 0.86, lobes, serrate)
    draw.polygon(inner, fill=color)
    # The half facing the light is brighter.
    half = inner[: len(inner) // 2 + 1]
    tip = (base[0] + math.cos(angle) * length * 0.97, base[1] + math.sin(angle) * length * 0.97)
    draw.polygon(half + [tip, base], fill=light)
    # Midrib.
    draw.line([base, tip], fill=dark, width=max(2, int(width * 0.09)))


def finish(img, name):
    img = img.resize((SIZE, SIZE), Image.LANCZOS)
    a = np.asarray(img).astype(np.float32)
    alpha = a[..., 3]
    # Bleed leaf colours into the clear parts so far-away (mipmapped) leaves
    # don't get dark fringes.
    rgb = a[..., :3].copy()
    mask = alpha > 8
    filled = Image.fromarray(np.where(mask[..., None], rgb, 0).astype(np.uint8))
    weight = Image.fromarray((mask * 255).astype(np.uint8))
    for _ in range(6):
        fb = np.asarray(filled.filter(ImageFilter.BoxBlur(6))).astype(np.float32)
        wb = np.asarray(weight.filter(ImageFilter.BoxBlur(6))).astype(np.float32)[..., None]
        guess = fb / np.maximum(wb, 1) * 255
        rgb = np.where(mask[..., None], rgb, np.where(wb > 1, guess, rgb))
        filled = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
        mask = mask | (wb[..., 0] > 1)
        weight = Image.fromarray((mask * 255).astype(np.uint8))
    out = np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(OUT, f"{name}.png"))
    print("wrote", name)


def clump(name, seed, count, size, aspect, palette, lobes=0, serrate=0.0, spread=0.43):
    r = np.random.default_rng(seed)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = BIG / 2
    twig = (92, 70, 52, 255)
    leaves = []
    for _ in range(count):
        # Leaves sit inside a rounded clump, pointing outwards from its middle.
        ang = r.uniform(0, math.tau)
        dist = spread * BIG * math.sqrt(r.uniform(0.02, 1.0)) * 0.72
        base = (c + math.cos(ang) * dist, c + math.sin(ang) * dist * 0.92)
        point = ang + r.normal(0, 0.55)
        length = size * BIG * r.uniform(0.75, 1.15)
        leaves.append((dist, base, point, length))
    # Little twigs from the middle out to the leaves.
    for dist, base, point, length in leaves[::3]:
        d.line([(c, c + BIG * 0.08), base], fill=twig, width=int(BIG * 0.006))
    # Outer leaves first, so the middle ones sit on top and the clump looks round.
    leaves.sort(key=lambda l: -l[0])
    for dist, base, point, length in leaves:
        t = dist / (spread * BIG * 0.72)
        low = (base[1] - c) / BIG + 0.5  # 0 top .. 1 bottom
        tone = r.uniform(-0.12, 0.12) + 0.25 * (0.5 - low)
        col = mix(palette[0], palette[1], min(1, max(0, 0.5 + tone)))
        light = mix(col, palette[2], 0.45)
        dark = mix(col, (20, 30, 18), 0.45)
        draw_leaf(d, base, point, length, length * aspect, col + (255,), light + (255,), dark + (255,), lobes, serrate)
    finish(img, name)


def pine(name, seed):
    r = np.random.default_rng(seed)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    dark, mid, tip = (28, 58, 44), (46, 92, 64), (98, 146, 92)
    # Five twigs fanning out from the bottom middle, covered in needles.
    for k in range(5):
        ang = -math.pi / 2 + (k - 2) * 0.42 + r.normal(0, 0.06)
        start = (BIG * 0.5, BIG * 0.96)
        length = BIG * r.uniform(0.7, 0.86) * (1.0 - abs(k - 2) * 0.1)
        pts = []
        for i in range(30):
            t = i / 29
            bend = math.sin(t * math.pi) * 0.12 * (k - 2)
            a = ang + bend
            pts.append((start[0] + math.cos(a) * length * t, start[1] + math.sin(a) * length * t))
        for i, (x, y) in enumerate(pts[2:], 2):
            t = i / 29
            dirx, diry = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            a = math.atan2(diry, dirx)
            n_len = BIG * 0.085 * (1.0 - 0.55 * t) + BIG * 0.02
            for side in (-1, 1):
                for j in range(3):
                    na = a + side * (0.95 - 0.15 * j) + r.normal(0, 0.08)
                    end = (x + math.cos(na) * n_len, y + math.sin(na) * n_len)
                    col = mix(mid, tip, r.uniform(0, 0.6) * t + 0.1)
                    d.line([(x, y), end], fill=mix(col, dark, 0.35) + (255,), width=int(BIG * 0.011))
                    d.line([(x, y), end], fill=col + (255,), width=int(BIG * 0.006))
        d.line(pts, fill=(80, 62, 46, 255), width=int(BIG * 0.009))
    finish(img, name)


def blossom(name, seed):
    """Cherry blossom: pink flowers with a few fresh leaves between them."""
    r = np.random.default_rng(seed)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = BIG / 2
    for _ in range(14):
        ang = r.uniform(0, math.tau)
        dist = BIG * 0.3 * math.sqrt(r.uniform(0.1, 1))
        base = (c + math.cos(ang) * dist, c + math.sin(ang) * dist)
        length = BIG * r.uniform(0.1, 0.13)
        g = mix((70, 120, 52), (120, 160, 70), r.uniform(0, 1))
        draw_leaf(d, base, ang + r.normal(0, 0.4), length, length * 0.45, g + (255,), mix(g, (190, 210, 120), 0.4) + (255,), mix(g, (20, 30, 18), 0.45) + (255,))
    flowers = []
    for _ in range(95):
        ang = r.uniform(0, math.tau)
        dist = BIG * 0.4 * math.sqrt(r.uniform(0.0, 1))
        flowers.append((dist, c + math.cos(ang) * dist, c + math.sin(ang) * dist * 0.93))
    flowers.sort(key=lambda f: -f[0])
    for dist, x, y in flowers:
        pr = BIG * r.uniform(0.022, 0.03)
        low = (y - c) / BIG + 0.5
        base = mix((236, 150, 178), (252, 214, 226), min(1, max(0, r.uniform(0.2, 0.9) - 0.4 * (low - 0.5))))
        edge = mix(base, (170, 80, 110), 0.5)
        turn = r.uniform(0, math.tau)
        for k in range(5):
            a = turn + k * math.tau / 5
            px, py = x + math.cos(a) * pr * 0.95, y + math.sin(a) * pr * 0.95
            d.ellipse([px - pr * 0.82, py - pr * 0.82, px + pr * 0.82, py + pr * 0.82], fill=edge + (255,))
            d.ellipse([px - pr * 0.68, py - pr * 0.68, px + pr * 0.68, py + pr * 0.68], fill=base + (255,))
        d.ellipse([x - pr * 0.35, y - pr * 0.35, x + pr * 0.35, y + pr * 0.35], fill=(238, 196, 90, 255))
    finish(img, name)


def strands(name, seed):
    """Willow: long hanging twigs of narrow leaves; the top edge hangs from the branch."""
    r = np.random.default_rng(seed)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for k in range(10):
        x0 = BIG * (0.08 + 0.84 * k / 9 + r.normal(0, 0.015))
        length = BIG * r.uniform(0.78, 0.97)
        sway = r.normal(0, BIG * 0.05)
        pts = [(x0 + sway * (i / 40) ** 2, BIG * 0.01 + length * i / 40) for i in range(41)]
        d.line(pts, fill=(96, 84, 52, 255), width=int(BIG * 0.005))
        for i in range(3, 41, 2):
            x, y = pts[i]
            t = i / 40
            for side in (-1, 1):
                a = math.pi / 2 + side * r.uniform(0.35, 0.6)
                L = BIG * r.uniform(0.075, 0.1) * (1.0 - 0.35 * t)
                g = mix((96, 140, 56), (176, 200, 98), r.uniform(0, 1) * (1 - 0.4 * t))
                draw_leaf(d, (x, y), a, L, L * 0.24, g + (255,), mix(g, (210, 225, 140), 0.4) + (255,), mix(g, (24, 36, 18), 0.45) + (255,))
    finish(img, name)


def frond(name, seed):
    """Palm frond: a midrib up the middle (base at the bottom) with leaflets both sides."""
    r = np.random.default_rng(seed)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = BIG / 2
    for i in range(4, 60):
        t = i / 60
        y = BIG * (0.98 - 0.95 * t)
        L = BIG * 0.47 * math.sin(math.pi * min(1, t * 1.05)) ** 0.7 + BIG * 0.03
        for side in (-1, 1):
            a = -math.pi / 2 + side * (1.05 - 0.35 * t) + r.normal(0, 0.03)
            g = mix((48, 112, 52), (120, 168, 70), r.uniform(0.2, 1))
            draw_leaf(d, (cx, y), a, L, BIG * 0.022, g + (255,), mix(g, (190, 214, 120), 0.4) + (255,), mix(g, (20, 40, 18), 0.45) + (255,))
    d.line([(cx, BIG * 0.99), (cx, BIG * 0.03)], fill=(150, 140, 80, 255), width=int(BIG * 0.012))
    finish(img, name)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    clump("leaves_oak", 11, 70, 0.15, 0.42, [(58, 104, 46), (104, 150, 60), (160, 196, 96)], lobes=3)
    clump("leaves_apple", 12, 64, 0.14, 0.48, [(56, 108, 50), (98, 152, 66), (150, 196, 104)])
    clump("leaves_birch", 13, 85, 0.11, 0.55, [(98, 140, 52), (156, 190, 74), (206, 222, 120)], serrate=0.07, spread=0.47)
    pine("needles_pine", 14)
    clump("leaves_maple", 15, 60, 0.17, 0.62, [(196, 92, 34), (232, 150, 52), (250, 204, 104)], lobes=5)
    clump("leaves_willow", 16, 110, 0.13, 0.17, [(96, 140, 56), (150, 186, 80), (200, 220, 128)], spread=0.47)
    blossom("blossom_cherry", 17)
    strands("strands_willow", 18)
    frond("frond_palm", 19)
