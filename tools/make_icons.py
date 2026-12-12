"""Draws the inventory icons: little 3D views of every building piece in every
material (using our own textures), plus hand-drawn icons for items and tools.
Run from anywhere:  python3 tools/make_icons.py   (after make_textures.py)
"""
import math
import os
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "textures")
OUT = os.path.join(ROOT, "icons")
BIG = 256      # drawn large, then shrunk for smooth edges
FINAL = 96

import json
DATA = json.load(open(os.path.join(ROOT, "data", "building.json")))
MATERIALS = DATA["materials"]
PIECES = {k: v["boxes"] for k, v in DATA["pieces"].items()}
FURNITURE = DATA["furniture"]
_tex_cache = {}


def material_texture(key):
    """Texture image for a material key: a material id or paint:#rrggbb."""
    if key in _tex_cache:
        return _tex_cache[key]
    if key.startswith("paint:"):
        h = key[7:]
        col = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
        img = Image.new("RGBA", (64, 64), col + (255,))
    else:
        name = MATERIALS[key].get("texture", key)
        img = Image.open(os.path.join(TEX, f"{name}.png")).convert("RGBA")
    _tex_cache[key] = img
    return img


S = BIG * 0.36
C = math.cos(math.radians(30)) * S
H = math.sin(math.radians(30)) * S
OX, OY = BIG / 2, BIG * 0.52


def project(p):
    x, y, z = p
    return ((x - z) * C + OX, (x + z) * H - y * S + OY)


def face(img, tex, origin, eu, ev, shade):
    """Texture-map one rectangular face. origin/eu/ev in world units; texture
    spans 1 world unit per tile, so u, v in pixels = world * T."""
    T = tex.size[0]
    p0 = project(origin)
    pu = project(tuple(origin[i] + eu[i] for i in range(3)))
    pv = project(tuple(origin[i] + ev[i] for i in range(3)))
    pw = project(tuple(origin[i] + eu[i] + ev[i] for i in range(3)))
    lu = math.sqrt(sum(e * e for e in eu))
    lv = math.sqrt(sum(e * e for e in ev))
    nu, nv = math.ceil(lu - 1e-6), math.ceil(lv - 1e-6)
    if nu > 1 or nv > 1:
        tiled = Image.new("RGBA", (T * nu, T * nv))
        for i in range(nu):
            for j in range(nv):
                tiled.paste(tex, (i * T, j * T))
        tex = tiled
    # screen = p0 + a*(pu-p0) + b*(pv-p0), with a = u/(lu*T), b = v/(lv*T)
    ax, ay = (pu[0] - p0[0]) / (lu * T), (pu[1] - p0[1]) / (lu * T)
    bx, by = (pv[0] - p0[0]) / (lv * T), (pv[1] - p0[1]) / (lv * T)
    det = ax * by - ay * bx
    if abs(det) < 1e-9:
        return
    ia, ib, ic, id_ = by / det, -bx / det, -ay / det, ax / det
    # PIL wants input = M * output
    m = (ia, ib, -(ia * p0[0] + ib * p0[1]), ic, id_, -(ic * p0[0] + id_ * p0[1]))
    warped = tex.transform((BIG, BIG), Image.AFFINE, m, resample=Image.BILINEAR)
    r, g, b, a = warped.split()
    if shade != 1.0:
        r, g, b = (ch.point(lambda c: min(255, int(c * shade))) for ch in (r, g, b))
    mask = Image.new("L", (BIG, BIG), 0)
    ImageDraw.Draw(mask).polygon([p0, pu, pw, pv], fill=255)
    a = Image.composite(a, Image.new("L", (BIG, BIG), 0), mask)
    img.alpha_composite(Image.merge("RGBA", (r, g, b, a)))
    d = ImageDraw.Draw(img)
    d.line([p0, pu, pw, pv, p0], fill=(60, 44, 32, 90), width=2)


def boxes_icon(box_list, default_material, height=1):
    """Draws boxes [size, centre(, material)]. Our data has the front at -Z; the
    icon camera looks at the +X/+Z sides, so flip Z to show the front."""
    global S, C, H, OY
    scale = 1.0 / max(1.0, height * 0.75)
    S = BIG * 0.36 * scale
    C = math.cos(math.radians(30)) * S
    H = math.sin(math.radians(30)) * S
    OY = BIG * 0.52 + (height - 1) * S * 0.5
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
    boxes = []
    for entry in box_list:
        size, centre = entry[0], [entry[1][0], entry[1][1], -entry[1][2]]
        mat = entry[2] if len(entry) > 2 else default_material
        is_glass = default_material.startswith("glass")
        if mat == "$frame":
            mat = "paint:#efe8dc" if is_glass else default_material
        elif mat == "$glass":
            mat = default_material if is_glass else "glass_clear"
        lo = [centre[i] - size[i] / 2 for i in range(3)]
        hi = [centre[i] + size[i] / 2 for i in range(3)]
        boxes.append((lo, hi, mat))
    # far to near
    # far to near; glass last so it tints what's behind it
    boxes.sort(key=lambda b: (b[2].startswith("glass"), (b[0][0] + b[1][0]) / 2 + (b[0][2] + b[1][2]) / 2 + (b[0][1] + b[1][1]) / 2))
    for lo, hi, mat in boxes:
        tex = material_texture(mat)
        sx, sy, sz = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
        # +Z face (lower left), +X face (lower right), top
        face(img, tex, (lo[0], hi[1], hi[2]), (sx, 0, 0), (0, -sy, 0), 0.72)
        face(img, tex, (hi[0], hi[1], lo[2]), (0, 0, sz), (0, -sy, 0), 0.86)
        face(img, tex, (lo[0], hi[1], lo[2]), (sx, 0, 0), (0, 0, sz), 1.06)
    return img


def finish(img, name):
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    alpha = img.split()[3].filter(ImageFilter.GaussianBlur(6))
    shadow.putalpha(alpha.point(lambda a: int(a * 0.35)))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.paste(shadow, (0, 6), shadow)
    out.alpha_composite(img)
    out.resize((FINAL, FINAL), Image.LANCZOS).save(os.path.join(OUT, f"{name}.png"))


def draw_items():
    k = BIG / 128
    def s(*v):
        return [x * k for x in v]

    # sticks
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.line(s(28, 100, 100, 28), fill=(124, 86, 56), width=int(12 * k))
    d.line(s(40, 30, 96, 96), fill=(150, 108, 72), width=int(10 * k))
    d.line(s(64, 64, 84, 52), fill=(124, 86, 56), width=int(7 * k))
    finish(img, "sticks")
    # leaves
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    for ang, col in ((-35, (86, 150, 72)), (25, (110, 176, 88))):
        leaf = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); ld = ImageDraw.Draw(leaf)
        ld.ellipse(s(34, 44, 94, 84), fill=col)
        ld.line(s(36, 64, 92, 64), fill=(60, 110, 50), width=int(3 * k))
        img.alpha_composite(leaf.rotate(ang, center=(BIG / 2, BIG / 2), resample=Image.BICUBIC))
    finish(img, "leaves")
    # apple
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.ellipse(s(28, 40, 70, 104), fill=(204, 52, 46)); d.ellipse(s(58, 40, 100, 104), fill=(204, 52, 46))
    d.ellipse(s(40, 50, 56, 70), fill=(236, 120, 100))
    d.line(s(64, 44, 68, 22), fill=(110, 76, 50), width=int(5 * k))
    d.ellipse(s(68, 22, 92, 36), fill=(104, 168, 80))
    finish(img, "apples")
    # wood log
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.polygon(s(30, 50, 86, 34, 104, 82, 48, 98), fill=(120, 82, 56))
    d.line(s(40, 62, 92, 48), fill=(96, 64, 44), width=int(3 * k)); d.line(s(44, 78, 98, 64), fill=(96, 64, 44), width=int(3 * k))
    d.ellipse(s(18, 46, 52, 102), fill=(214, 172, 118)); d.ellipse(s(26, 58, 44, 90), outline=(170, 128, 84), width=int(3 * k))
    finish(img, "wood")
    # soil
    tex = Image.open(os.path.join(TEX, "dirt.png")).convert("RGBA").resize((BIG, BIG))
    mask = Image.new("L", (BIG, BIG), 0); ImageDraw.Draw(mask).chord(s(16, 40, 112, 128), 180, 360, fill=255)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); img.paste(tex, (0, 0), mask)
    ImageDraw.Draw(img).rectangle(s(16, 82, 112, 86), fill=(90, 64, 44))
    finish(img, "soil")
    # sand: a little heap
    tex = Image.open(os.path.join(TEX, "sand.png")).convert("RGBA").resize((BIG, BIG))
    mask = Image.new("L", (BIG, BIG), 0); ImageDraw.Draw(mask).chord(s(16, 48, 112, 128), 180, 360, fill=255)
    img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); img.paste(tex, (0, 0), mask)
    finish(img, "sand")
    # stone and ores: a chunky faceted rock, ores with coloured nuggets
    rock_tex = Image.open(os.path.join(TEX, "rock.png")).convert("RGBA").resize((BIG, BIG))
    chunk = s(22, 70, 40, 36, 80, 28, 106, 52, 104, 92, 66, 108, 30, 98)
    top = s(40, 36, 80, 28, 106, 52, 70, 62, 22, 70)
    for name, col in (("stone", None), ("coal", (34, 34, 36)), ("copper_ore", (219, 128, 77)), ("iron_ore", (224, 178, 148)), ("gold_ore", (255, 209, 71))):
        mask = Image.new("L", (BIG, BIG), 0); ImageDraw.Draw(mask).polygon(chunk, fill=255)
        img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); img.paste(rock_tex, (0, 0), mask)
        d = ImageDraw.Draw(img, "RGBA")
        d.polygon(top, fill=(255, 255, 255, 46))
        d.polygon(s(70, 62, 106, 52, 104, 92, 66, 108), fill=(0, 0, 0, 40))
        d.line(chunk + chunk[:2], fill=(84, 80, 76), width=int(3 * k))
        if col:
            for (x, y, r) in ((46, 56, 9), (78, 46, 8), (84, 80, 10), (52, 88, 8), (64, 70, 6)):
                d.ellipse(s(x - r, y - r * 0.8, x + r, y + r * 0.8), fill=col)
                d.ellipse(s(x - r * 0.5, y - r * 0.6, x - r * 0.1, y - r * 0.2), fill=tuple(min(255, c + 70) for c in col))
        finish(img, name)
    # pickaxes
    for name, head in (("wood_pickaxe", (176, 132, 86)), ("stone_pickaxe", (150, 148, 142)), ("iron_pickaxe", (214, 206, 196))):
        img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.line(s(34, 110, 84, 32), fill=(124, 86, 56), width=int(10 * k))
        d.arc(s(34, 14, 118, 74), 200, 340, fill=head, width=int(14 * k))
        d.arc(s(34, 14, 118, 74), 200, 340, fill=tuple(max(0, c - 45) for c in head), width=int(4 * k))
        d.ellipse(s(74, 24, 92, 42), fill=(110, 76, 50))
        finish(img, name)
    # axes
    for name, head, wrap in (("stick_axe", (176, 132, 86), (110, 176, 88)), ("sturdy_axe", (150, 150, 146), (120, 82, 56))):
        img = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
        d.line(s(36, 108, 84, 28), fill=(124, 86, 56), width=int(10 * k))
        d.polygon(s(70, 30, 104, 22, 110, 50, 78, 54), fill=head)
        d.line(s(104, 22, 110, 50), fill=tuple(max(0, c - 40) for c in head), width=int(4 * k))
        d.line(s(68, 44, 86, 48), fill=wrap, width=int(8 * k))
        finish(img, name)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".png"):
            os.remove(os.path.join(OUT, f))
    for material, info in MATERIALS.items():
        for piece in info.get("pieces", DATA["default_pieces"]):
            finish(boxes_icon(PIECES[piece], material), f"{material}_{piece}")
    for fid, info in FURNITURE.items():
        finish(boxes_icon(info["parts"], "planks", info.get("height", 1)), fid)
    draw_items()
    # preview sheet
    files = sorted(f for f in os.listdir(OUT) if f.endswith(".png") and f != "preview.png")
    cols = 12
    cell = 104
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell + 8, rows * cell + 8), (198, 186, 168, 255))
    d = ImageDraw.Draw(sheet)
    for i, f in enumerate(files):
        r, c = divmod(i, cols)
        x, y = 4 + c * cell, 4 + r * cell
        d.rounded_rectangle([x + 2, y + 2, x + cell - 2, y + cell - 2], 10, fill=(246, 236, 220), outline=(150, 130, 108), width=2)
        icon = Image.open(os.path.join(OUT, f))
        sheet.alpha_composite(icon, (x + 4, y + 4))
    sheet.save(os.path.join(OUT, "preview.png"))
    print(len(files), "icons")
