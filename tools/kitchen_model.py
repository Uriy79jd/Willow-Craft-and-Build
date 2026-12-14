"""The kitchen counter, built piece by piece: shaker cabinet doors with brass knobs, a narrow spice
pull-out, a deep ceramic sink set into a wooden worktop with a bridge tap, an enamel range with four
burners under cast-iron grates, oven window and control knobs, a kettle and a pot, hand-drawn subway
tiles, a utensil rail, a dish rack, a fruit bowl, mugs, jars of dry food and a tea towel.

The counter runs along the south wall: x 1.0 .. 2.3, from the wall at y -2.5 to the fronts at y -1.92.
Fronts face +y (into the room).
"""
import math
import os
import random

X0, X1, YW, YF = 1.0, 2.3, -2.5, -1.92
TOP = 0.92                  # worktop surface
SINK = (1.0, 1.5)           # sink cupboard
SPICE = (1.5, 1.7)          # narrow pull-out
RANGE = (1.7, 2.3)
BASIN = (1.1, 1.42, -2.36, -2.04, 0.72)   # inner x0, x1, y0, y1, floor z


def textures(tex_dir):
    from PIL import Image, ImageDraw, ImageFilter
    path = os.path.join(tex_dir, "kitchen_tiles.png")
    if os.path.exists(path):
        return
    rng = random.Random(11)
    # 9 x 8 subway tiles, 2:1, hand-drawn grout and a little colour drift per tile
    tw, th = 128, 64
    cols, rows = 9, 8
    img = Image.new("RGB", (tw * cols, th * rows), (205, 196, 180))
    d = ImageDraw.Draw(img)
    for r in range(rows):
        off = (tw // 2) if r % 2 else 0
        for c in range(-1, cols + 1):
            x0, y0 = c * tw + off + 3, r * th + 3
            x1, y1 = x0 + tw - 6, y0 + th - 6
            base = rng.choice([(238, 232, 218), (234, 228, 212), (241, 236, 224), (230, 224, 206)])
            d.rounded_rectangle((x0, y0, x1, y1), radius=6, fill=base)
            # glaze: a soft highlight stroke and a shade on the lower edge
            d.line([(x0 + 10, y0 + 9), (x0 + tw * 0.45, y0 + 8)], fill=(250, 248, 240), width=3)
            d.line([(x0 + 6, y1 - 3), (x1 - 6, y1 - 3)], fill=tuple(int(v * 0.93) for v in base), width=3)
            # ink outline, a little uneven
            pts = [(x0 + rng.uniform(-0.8, 0.8), y0 + rng.uniform(-0.8, 0.8)) for _ in range(1)]
            d.rounded_rectangle((x0, y0, x1, y1), radius=6, outline=(120, 104, 88), width=2)
    img = img.filter(ImageFilter.SMOOTH)
    img.save(path)
    # tea towel: cream linen with red stripes near the ends
    img = Image.new("RGB", (128, 256), (238, 230, 214))
    d = ImageDraw.Draw(img)
    for y in (26, 38, 218, 230):
        d.rectangle((0, y, 128, y + 6), fill=(178, 58, 48))
    for y in range(0, 256, 3):
        d.line([(0, y), (128, y)], fill=(230, 221, 204), width=1)
    d.rectangle((0, 0, 127, 255), outline=(150, 130, 110), width=2)
    img.save(os.path.join(tex_dir, "tea_towel.png"))


def materials(mat):
    return {
        "door": mat("KitchenDoorSage", "#86a084", 0.55),
        "carcass": mat("KitchenCarcass", "#6f876c", 0.6),
        "plinth": mat("KitchenPlinth", "#3c4a3b", 0.7),
        "wood": mat("ButcherBlock", "#c18a52", 0.5),
        "board": mat("CuttingBoard", "#d4a26a", 0.6),
        "sink": mat("SinkCeramic", "#f6f3ee", 0.15),
        "enamel": mat("RangeEnamel", "#eadfc6", 0.3),
        "black": mat("RangeBlack", "#22211f", 0.4),
        "iron": mat("CastIron", "#2c2b2a", 0.6, metal=0.4),
        "window": mat("OvenGlass", "#4a3a30", 0.06),
        "ovenin": mat("OvenInside", "#3e322b", 0.7),
        "rack": mat("OvenRack", "#a89f93", 0.3, metal=0.3),
        "glare": mat("GlassGlare", "#cdbfae", 0.05),
        "cooktop": mat("CooktopEnamel", "#4b4845", 0.35),
        "panel": mat("RangePanel", "#f1e8d2", 0.3),
        "dial": mat("DialBakelite", "#7b4a30", 0.3),
        "dialmark": mat("DialMark", "#3a2a22", 0.5),
        "knob": mat("KnobBlack", "#191817", 0.35),
        "cork": mat("Pinboard", "#ffffff", 0.95, tex="kitchen_pinboard.png"),
        "pin_r": mat("PinRed", "#c8463a", 0.3),
        "pin_y": mat("PinYellow", "#e3b23c", 0.3),
        "pin_b": mat("PinBlue", "#4f7fae", 0.3),
        "tiles": mat("SubwayTiles", "#ffffff", 0.3, tex="kitchen_tiles.png"),
        "towel": mat("TeaTowel", "#ffffff", 0.95, tex="tea_towel.png", double=True),
        "kettle": mat("KettleRed", "#c4473a", 0.3),
        "pot": mat("PotBlue", "#3f6f9a", 0.35),
        "coffee": mat("Coffee", "#3b2416", 0.2),
        "pasta": mat("Pasta", "#e8c46a", 0.8),
        "rice": mat("Rice", "#f1ece0", 0.9),
        "beans": mat("Beans", "#7a3f2a", 0.7),
        "jar": mat("JarGlass", "#d8e4e0", 0.08),
        "label": mat("JarLabel", "#efe6cf", 0.9),
        "banana": mat("Banana", "#ecc94b", 0.6),
        "orange": mat("Orange", "#e5822f", 0.6),
        "plate": mat("PlateWhite", "#f2efe8", 0.25),
        "plate_b": mat("PlateBlue", "#8fb2cf", 0.25),
    }


# ------------------------------------------------------------------ small pieces
def knob(b, M, x, y, z, r=0.012):
    b.cyl((x, y + 0.008, z), r * 0.45, 0.016, M["brass"], seg=8, rot=(math.pi / 2, 0, 0))
    b.sphere((x, y + 0.019, z), (r, r * 0.8, r), M["brass"], seg=10, rings=6)


def cup_pull(b, M, x, y, z, w=0.08):
    pts = [(x - w / 2 + w * i / 8, y + 0.004 + 0.016 * math.sin(math.pi * i / 8), z - 0.01 * math.sin(math.pi * i / 8))
           for i in range(9)]
    b.tube(pts, 0.005, M["brass"], seg=6)


def shaker(b, K, M, cx, cz, w, h, y, knob_at=None):
    """Shaker door or drawer front: frame of stiles and rails round a recessed panel."""
    s = min(0.055, w * 0.18)
    m = K["door"]
    for sx in (-1, 1):
        b.box((cx + sx * (w / 2 - s / 2), y + 0.011, cz), (s, 0.022, h), m, bevel=0.003)
    for sz in (-1, 1):
        b.box((cx, y + 0.011, cz + sz * (h / 2 - s / 2)), (w - 2 * s + 0.002, 0.022, s), m, bevel=0.003)
    b.box((cx, y + 0.006, cz), (w - 2 * s + 0.004, 0.012, h - 2 * s + 0.004), m)
    # a thin bead where the panel meets the frame
    b.box((cx, y + 0.0125, cz + h / 2 - s), (w - 2 * s, 0.004, 0.004), K["carcass"])
    if knob_at:
        knob(b, M, knob_at[0], y + 0.022, knob_at[1])


def mug(b, x, y, z, r, h, m, handle_dir=0.0, fill=None, M=None):
    b.lathe((x, y, z), [(r * 0.82, 0.0), (r, 0.008), (r, h), (r * 0.9, h), (r * 0.9, 0.012)], m, seg=18)
    b.cyl((x, y, z + 0.011), r * 0.9, 0.004, m, seg=18)
    if fill is not None:
        b.cyl((x, y, z + h * 0.72), r * 0.89, 0.004, fill, seg=18)
    c, s = math.cos(handle_dir), math.sin(handle_dir)
    pts = []
    for i in range(9):
        a = -math.pi / 2 + math.pi * i / 8
        rr = r + 0.004 + 0.022 * math.cos(a)
        pts.append((x + c * rr, y + s * rr, z + h * 0.5 + h * 0.32 * math.sin(a)))
    b.tube(pts, 0.0045, m, seg=6)


def jar(b, K, M, x, y, z, r, h, fill, lid):
    b.lathe((x, y, z), [(r * 0.92, 0), (r, 0.006), (r, h * 0.86), (r * 0.82, h * 0.92), (r * 0.82, h)], K["jar"], seg=16)
    b.lathe((x, y, z + 0.004), [(r * 0.9, 0), (r * 0.94, h * 0.6), (0.0, h * 0.62)], fill, seg=16)
    b.cyl((x, y, z + h + 0.01), r * 0.86, 0.02, lid, seg=16)
    b.sphere((x, y, z + h + 0.024), (r * 0.25, r * 0.25, r * 0.18), lid, seg=8, rings=5)
    b.box((x, y + r + 0.0005, z + h * 0.42), (r * 1.1, 0.002, h * 0.28), K["label"])


def plate(b, x, y, z, r, m, tilt=0.0):
    rot = (math.pi / 2 - tilt, 0.0, 0.0)
    b.lathe((x, y, z), [(r * 0.55, 0.0), (r * 0.6, 0.004), (r, 0.016), (r * 0.97, 0.018), (r * 0.57, 0.007)], m,
            seg=20, rot=rot)


def burner(b, K, M, x, y, z):
    b.cyl((x, y, z + 0.004), 0.05, 0.008, M["steel"], seg=18)
    b.cyl((x, y, z + 0.012), 0.036, 0.01, K["black"], seg=18)
    b.cyl((x, y, z + 0.019), 0.03, 0.004, M["brass"], seg=16)
    # cast iron grate: a square frame with four fingers toward the flame
    g, h = 0.115, z + 0.036
    corners = [(x - g, y - g), (x + g, y - g), (x + g, y + g), (x - g, y + g), (x - g, y - g)]
    b.tube([(cx, cy, h) for cx, cy in corners], 0.0055, K["iron"], seg=5)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        b.tube([(x + dx * g, y + dy * g, h), (x + dx * 0.04, y + dy * 0.04, h + 0.004)], 0.005, K["iron"], seg=5)
    for cx, cy in corners[:4]:
        b.cyl((cx, cy, z + 0.018), 0.006, 0.036, K["iron"], seg=6)


def kettle(b, K, M, x, y, z):
    m = K["kettle"]
    b.lathe((x, y, z), [(0.06, 0.0), (0.078, 0.03), (0.08, 0.07), (0.065, 0.12), (0.03, 0.15), (0.0, 0.152)], m, seg=20)
    b.cyl((x, y, z + 0.156), 0.012, 0.012, K["black"], seg=10)
    b.tube([(x + 0.07, y, z + 0.04), (x + 0.11, y, z + 0.09), (x + 0.135, y, z + 0.13), (x + 0.15, y, z + 0.135)],
           0.009, m, seg=8, r_end=0.006)
    pts = [(x - 0.05 + 0.1 * i / 8, y, z + 0.14 + 0.07 * math.sin(math.pi * i / 8)) for i in range(9)]
    b.tube(pts, 0.007, K["black"], seg=6)
    b.cyl((x, y, z + 0.004), 0.062, 0.008, M["steel"], seg=20)


def pot(b, K, M, x, y, z):
    m = K["pot"]
    b.lathe((x, y, z), [(0.085, 0.0), (0.09, 0.01), (0.09, 0.11), (0.094, 0.115)], m, seg=22)
    b.lathe((x, y, z + 0.115), [(0.095, 0.0), (0.08, 0.02), (0.02, 0.035), (0.0, 0.036)], m, seg=22)
    b.sphere((x, y, z + 0.155), (0.014, 0.014, 0.01), K["black"], seg=10, rings=6)
    for sx in (-1, 1):
        b.tube([(x + sx * 0.09, y, z + 0.09), (x + sx * 0.115, y, z + 0.095), (x + sx * 0.115, y, z + 0.075)],
               0.006, K["black"], seg=6)


# ------------------------------------------------------------------ the counter
def pinboard(b, K, M, x, z):
    """A cork pinboard on the wall: oak frame, papers drawn on the cork, pushpins in 3D."""
    w, h = PIN_W, PIN_H
    y = YW + 0.012
    b.box((x, y, z), (w + 0.04, 0.024, h + 0.04), M["oak"], bevel=0.006)
    b.plane((x, y + 0.0125, z), w, h, K["cork"], normal="+y")
    for (u, v, m) in PINS:
        px, pz = x + w / 2 - u * w, z + h / 2 - v * h
        b.cyl((px, y + 0.018, pz), 0.004, 0.008, M["chrome"], seg=6, rot=(math.pi / 2, 0, 0))
        b.sphere((px, y + 0.026, pz), (0.009, 0.007, 0.009), K[m], seg=10, rings=6)


PIN_W, PIN_H = 0.36, 0.46
# pin positions on the board as fractions (u across, v down), matching the papers in the texture
PINS = [(0.27, 0.08, "pin_r"), (0.72, 0.12, "pin_y"), (0.3, 0.58, "pin_b"), (0.74, 0.62, "pin_r"), (0.52, 0.86, "pin_y")]


def pinboard_texture(tex_dir):
    from PIL import Image, ImageDraw, ImageFilter
    path = os.path.join(tex_dir, "kitchen_pinboard.png")
    if os.path.exists(path):
        return
    rng = random.Random(23)
    W, H = 504, 644
    img = Image.new("RGB", (W, H), (190, 146, 98))
    d = ImageDraw.Draw(img)
    for _ in range(9000):
        x, y = rng.randrange(W), rng.randrange(H)
        c = rng.choice([(160, 118, 76), (206, 164, 116), (176, 132, 86), (140, 100, 64)])
        r = rng.choice((1, 1, 2))
        d.ellipse((x, y, x + r, y + r), fill=c)
    img = img.filter(ImageFilter.SMOOTH)
    d = ImageDraw.Draw(img)
    ink = (62, 48, 40)

    def paper(box, fill, ang=0):
        layer = Image.new("RGBA", (box[2] - box[0] + 40, box[3] - box[1] + 40), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.rectangle((24, 24, layer.width - 14, layer.height - 14), fill=(90, 62, 40, 70))   # drawn shadow
        ld.rectangle((20, 20, layer.width - 20, layer.height - 20), fill=fill, outline=ink, width=3)
        return layer, ld

    def scribble(ld, x0, y0, x1, n, gap, col=ink, wid=2):
        for i in range(n):
            y = y0 + i * gap
            x = x0
            end = x1 - rng.randint(0, (x1 - x0) // 3)
            while x < end:
                ln = rng.randint(14, 40)
                pts = [(x + k * ln / 6, y + rng.uniform(-2.2, 2.2)) for k in range(7)]
                ld.line(pts, fill=col, width=wid)
                x += ln + rng.randint(6, 12)

    def place(layer, cx, cy, ang):
        layer = layer.rotate(ang, resample=Image.BICUBIC, expand=True)
        img.paste(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)), layer)

    # recipe card: lined, a title, a drawn little pie, and made-up handwriting
    lay, ld = paper((0, 0, 210, 150), (246, 240, 226, 255))
    for i in range(6):
        ld.line([(30, 70 + i * 16), (210, 70 + i * 16)], fill=(150, 176, 200, 255), width=1)
    ld.line([(48, 26), (48, 160)], fill=(212, 120, 110, 255), width=1)
    scribble(ld, 56, 44, 160, 1, 0, (120, 50, 40, 255), 3)
    scribble(ld, 56, 68, 214, 6, 16)
    ld.ellipse((166, 30, 210, 60), fill=(220, 170, 100, 255), outline=ink, width=2)
    ld.line([(172, 44), (204, 44)], fill=(150, 90, 50, 255), width=2)
    place(lay, 136, 120, 4)
    # postcard: painted hills, sun and a lake
    lay, ld = paper((0, 0, 200, 140), (240, 232, 214, 255))
    ld.rectangle((30, 30, 210, 150), fill=(168, 206, 220, 255))
    ld.ellipse((150, 40, 186, 76), fill=(244, 196, 96, 255))
    ld.polygon([(30, 120), (80, 74), (130, 112), (176, 84), (210, 110), (210, 150), (30, 150)], fill=(118, 160, 104, 255),
               outline=ink)
    ld.polygon([(30, 136), (90, 112), (150, 132), (210, 122), (210, 150), (30, 150)], fill=(84, 128, 90, 255), outline=ink)
    ld.rectangle((30, 30, 210, 150), outline=ink, width=3)
    place(lay, 372, 150, -6)
    # shopping list: tall narrow note with a torn top and ticks
    lay, ld = paper((0, 0, 150, 220), (252, 236, 170, 255))
    for i in range(7):
        y = 48 + i * 24
        ld.rectangle((32, y - 6, 42, y + 4), outline=ink, width=2)
        if i in (1, 4):
            ld.line([(32, y - 2), (37, y + 4), (46, y - 10)], fill=(60, 120, 70, 255), width=3)
        scribble(ld, 52, y, 150, 1, 0)
    place(lay, 150, 400, -3)
    # photo: a polaroid with two figures in a sunny field
    lay, ld = paper((0, 0, 150, 172), (250, 248, 242, 255))
    ld.rectangle((34, 34, 156, 150), fill=(150, 196, 214, 255), outline=ink, width=2)
    ld.rectangle((34, 110, 156, 150), fill=(150, 188, 98, 255))
    for fx, col in ((76, (196, 90, 70, 255)), (114, (80, 110, 160, 255))):
        ld.ellipse((fx - 8, 70, fx + 8, 86), fill=(226, 184, 150, 255), outline=ink)
        ld.rectangle((fx - 10, 86, fx + 10, 122), fill=col, outline=ink)
    scribble(ld, 50, 166, 140, 1, 0)
    place(lay, 368, 412, 7)
    # a little doodled ticket at the bottom
    lay, ld = paper((0, 0, 170, 70), (214, 106, 88, 255))
    ld.line([(60, 20), (60, 90)], fill=(250, 240, 230, 255), width=2)
    scribble(ld, 70, 44, 180, 2, 16, (250, 240, 230, 255))
    place(lay, 262, 556, -2)
    img.save(path)


def build(Builder, M, mat, RND, tex_dir):
    textures(tex_dir)
    pinboard_texture(tex_dir)
    K = materials(mat)
    b = Builder("FURN_kitchen")
    yc = (YW + YF) / 2
    # plinth set back for toes, then the cupboard bodies
    b.box(((X0 + RANGE[0]) / 2, yc - 0.03, 0.05), (RANGE[0] - X0 - 0.02, YF - YW - 0.07, 0.1), K["plinth"])
    b.box(((SPICE[0] + SPICE[1]) / 2, yc, 0.49), (SPICE[1] - SPICE[0], YF - YW, 0.78), K["carcass"])
    # sink cupboard: open on top so the basin can sit in it
    b.box(((SINK[0] + SINK[1]) / 2, yc, 0.4), (SINK[1] - SINK[0], YF - YW, 0.6), K["carcass"])
    for x in (SINK[0] + 0.01, SINK[1] - 0.01):
        b.box((x, yc, 0.79), (0.02, YF - YW, 0.18), K["carcass"])
    b.box(((SINK[0] + SINK[1]) / 2, YF - 0.01, 0.79), (SINK[1] - SINK[0], 0.02, 0.18), K["carcass"])
    b.box(((SINK[0] + SINK[1]) / 2, YW + 0.01, 0.79), (SINK[1] - SINK[0], 0.02, 0.18), K["carcass"])
    # two shaker doors under the sink, a false drawer front above them
    w = (SINK[1] - SINK[0]) / 2 - 0.006
    for i, sx in enumerate((-1, 1)):
        cx = (SINK[0] + SINK[1]) / 2 + sx * (w / 2 + 0.003)
        shaker(b, K, M, cx, 0.43, w, 0.64, YF, knob_at=(cx - sx * (w / 2 - 0.045), 0.66))
    shaker(b, K, M, (SINK[0] + SINK[1]) / 2, 0.82, SINK[1] - SINK[0] - 0.006, 0.12, YF)
    # spice pull-out: one tall narrow front with a cup pull
    cx = (SPICE[0] + SPICE[1]) / 2
    shaker(b, K, M, cx, 0.5, SPICE[1] - SPICE[0] - 0.006, 0.76, YF)
    cup_pull(b, M, cx, YF + 0.022, 0.82, 0.07)
    # worktop round the sink hole, with a rounded front edge
    bx0, bx1, by0, by1, bz = BASIN
    t = 0.04
    zt = TOP - t / 2
    for (xa, xb, ya, yb) in ((X0 - 0.015, bx0 - 0.02, YW, YF + 0.02), (bx1 + 0.02, RANGE[0] - 0.003, YW, YF + 0.02),
                             (bx0 - 0.02, bx1 + 0.02, YW, by0 - 0.02), (bx0 - 0.02, bx1 + 0.02, by1 + 0.02, YF + 0.02)):
        b.box(((xa + xb) / 2, (ya + yb) / 2, zt), (xb - xa, yb - ya, t), K["wood"], bevel=0.004)
    for k in range(9):       # glued strips of the butcher block
        x = X0 + 0.02 + k * 0.075
        if bx0 - 0.03 < x < bx1 + 0.03:
            continue
        b.box((x, YF + 0.0205, zt), (0.002, 0.001, t * 0.8), K["plinth"])
    # the deep ceramic basin, with a rolled rim, drain and overflow
    wt = 0.016
    mx, my = (bx0 + bx1) / 2, (by0 + by1) / 2
    b.box((mx, my, bz - wt / 2), (bx1 - bx0 + 2 * wt, by1 - by0 + 2 * wt, wt), K["sink"], bevel=0.004)
    for sx in (-1, 1):
        b.box((mx + sx * ((bx1 - bx0) / 2 + wt / 2), my, (bz + TOP) / 2), (wt, by1 - by0 + 2 * wt, TOP - bz), K["sink"], bevel=0.004)
    for sy in (-1, 1):
        b.box((mx, my + sy * ((by1 - by0) / 2 + wt / 2), (bz + TOP) / 2), (bx1 - bx0, wt, TOP - bz), K["sink"], bevel=0.004)
    b.cyl((mx, my, bz + 0.001), 0.032, 0.003, M["chrome"], seg=16)
    b.cyl((mx, my, bz + 0.002), 0.02, 0.003, K["black"], seg=12)
    b.cyl((mx, by0 + 0.002, TOP - 0.04), 0.012, 0.003, M["chrome"], seg=10, rot=(math.pi / 2, 0, 0))
    # bridge tap on the back strip: two cross handles, a bridge and a gooseneck spout
    ty = YW + 0.075
    for sx in (-1, 1):
        x = mx + sx * 0.085
        b.cyl((x, ty, TOP + 0.004), 0.022, 0.008, M["chrome"], seg=14)
        b.cyl((x, ty, TOP + 0.04), 0.012, 0.07, M["chrome"], seg=10)
        b.cyl((x, ty, TOP + 0.085), 0.008, 0.02, M["chrome"], seg=8)
        for a in range(4):
            ang = a * math.pi / 2 + math.pi / 4
            b.tube([(x, ty, TOP + 0.094), (x + 0.03 * math.cos(ang), ty + 0.03 * math.sin(ang), TOP + 0.097)],
                   0.004, M["chrome"], seg=6)
            b.sphere((x + 0.031 * math.cos(ang), ty + 0.031 * math.sin(ang), TOP + 0.097), (0.006,) * 3,
                     M["chrome"], seg=8, rings=5)
        b.cyl((x, ty, TOP + 0.098), 0.008, 0.006, M["ceramic"], seg=10)
    b.tube([(mx - 0.085, ty, TOP + 0.05), (mx + 0.085, ty, TOP + 0.05)], 0.009, M["chrome"], seg=10)
    spout = [(mx, ty, TOP + 0.05), (mx, ty, TOP + 0.16)]
    for i in range(1, 9):
        a = math.pi * i / 8
        spout.append((mx, ty + 0.07 - 0.07 * math.cos(a), TOP + 0.16 + 0.07 * math.sin(a)))
    spout.append((mx, ty + 0.14, TOP + 0.13))
    b.tube(spout, 0.009, M["chrome"], seg=10)
    b.cyl((mx, ty + 0.14, TOP + 0.125), 0.011, 0.014, M["chrome"], seg=10)
    # dish rack beside the sink with plates on edge and a cup upside down
    rx0, rx1 = bx1 + 0.04, RANGE[0] - 0.02
    ry0, ry1 = YW + 0.05, YW + 0.3
    for x in (rx0, rx1):
        b.tube([(x, ry0, TOP + 0.01), (x, ry1, TOP + 0.01), (x, ry1, TOP + 0.09), (x, ry0, TOP + 0.09), (x, ry0, TOP + 0.01)],
               0.003, M["chrome"], seg=5)
    for y in (ry0, ry1):
        b.tube([(rx0, y, TOP + 0.01), (rx1, y, TOP + 0.01)], 0.003, M["chrome"], seg=5)
        b.tube([(rx0, y, TOP + 0.09), (rx1, y, TOP + 0.09)], 0.003, M["chrome"], seg=5)
    for k in range(7):
        y = ry0 + 0.03 + k * 0.032
        b.tube([(rx0, y, TOP + 0.012), (rx1, y, TOP + 0.012)], 0.002, M["chrome"], seg=4)
    for k, pm in enumerate((K["plate"], K["plate_b"], K["plate"], K["plate"])):
        y = ry0 + 0.05 + k * 0.045
        plate(b, (rx0 + rx1) / 2, y, TOP + 0.105, 0.095, pm, tilt=0.12)
    # mug drying upside down
    mug(b, rx1 - 0.03, ry1 + 0.05, TOP + 0.08, 0.038, 0.09, M["mug"], handle_dir=math.pi * 0.8)
    # range: enamel body, oven door with window and bar handle, control knobs, cooktop
    rcx = (RANGE[0] + RANGE[1]) / 2
    rw = RANGE[1] - RANGE[0] - 0.01
    b.box((rcx, yc, 0.47), (rw, YF - YW, 0.86), K["enamel"], bevel=0.012)
    b.box((rcx, yc - 0.03, 0.03), (rw - 0.04, YF - YW - 0.06, 0.06), K["black"])
    for sx in (-1, 1):
        b.cyl((rcx + sx * (rw / 2 - 0.04), YF - 0.06, 0.03), 0.018, 0.06, M["chrome"], seg=10)
    b.box((rcx, YF + 0.012, 0.39), (rw - 0.04, 0.024, 0.5), K["enamel"], bevel=0.01)
    # oven window: a dark inside box behind tinted glass, with the rack and a back glow showing through
    ww, wh, wz = rw - 0.16, 0.22, 0.42
    b.box((rcx, YF + 0.02, wz), (ww + 0.06, 0.004, wh + 0.06), M["chrome"], bevel=0.004)
    b.box((rcx, YF + 0.022, wz), (ww, 0.004, wh), K["ovenin"])
    for k in range(9):
        x = rcx - ww / 2 + 0.03 + k * (ww - 0.06) / 8
        b.box((x, YF + 0.0245, wz - 0.035), (0.004, 0.001, 0.05), K["rack"])
    b.box((rcx, YF + 0.0242, wz + 0.05), (ww - 0.05, 0.0005, 0.07), K["window"])
    b.box((rcx, YF + 0.0248, wz - 0.012), (ww - 0.04, 0.001, 0.006), K["rack"])
    b.box((rcx, YF + 0.0248, wz - 0.06), (ww - 0.04, 0.001, 0.005), K["rack"])
    b.box((rcx, YF + 0.0245, wz + 0.07), (ww - 0.06, 0.001, 0.004), K["rack"])
    # two hand-drawn glare streaks across the glass
    b.box((rcx - 0.09, YF + 0.0275, wz + 0.02), (0.012, 0.001, 0.2), K["glare"], rot=(0, 0.5, 0))
    b.box((rcx - 0.055, YF + 0.0275, wz + 0.03), (0.005, 0.001, 0.16), K["glare"], rot=(0, 0.5, 0))
    for sx in (-1, 1):
        b.cyl((rcx + sx * (rw / 2 - 0.08), YF + 0.04, 0.6), 0.008, 0.03, M["chrome"], seg=8, rot=(math.pi / 2, 0, 0))
    b.tube([(rcx - rw / 2 + 0.06, YF + 0.055, 0.6), (rcx + rw / 2 - 0.06, YF + 0.055, 0.6)], 0.011, M["chrome"], seg=10)
    # control panel: cream enamel with a chrome trim line, five walnut bakelite dials with tick rings
    b.box((rcx, YF + 0.004, 0.75), (rw - 0.02, 0.008, 0.16), K["panel"], bevel=0.004)
    b.box((rcx, YF + 0.009, 0.672), (rw - 0.03, 0.002, 0.006), M["chrome"])
    b.box((rcx, YF + 0.009, 0.828), (rw - 0.03, 0.002, 0.006), M["chrome"])
    for k in range(5):
        x = rcx - 0.2 + k * 0.1
        b.cyl((x, YF + 0.009, 0.76), 0.033, 0.002, M["chrome"], seg=20, rot=(math.pi / 2, 0, 0))
        for t in range(7):
            a = math.radians(-135 + t * 45)
            b.box((x + 0.037 * math.sin(a), YF + 0.0095, 0.76 + 0.037 * math.cos(a)), (0.003, 0.001, 0.008),
                  K["dialmark"], rot=(0, a, 0))
        b.cyl((x, YF + 0.022, 0.76), 0.024, 0.026, K["dial"], seg=16, rot=(math.pi / 2, 0, 0))
        for g in range(8):
            a = g * math.pi / 4
            b.box((x + 0.0245 * math.sin(a), YF + 0.022, 0.76 + 0.0245 * math.cos(a)), (0.004, 0.024, 0.004),
                  K["dial"], rot=(0, a, 0))
        b.box((x, YF + 0.0355, 0.771), (0.005, 0.002, 0.02), K["panel"])
    # cooktop in dark grey enamel with a chrome edge
    b.box((rcx, yc, TOP - 0.01), (rw, YF - YW, 0.02), K["cooktop"], bevel=0.004)
    b.box((rcx, YF - 0.004, TOP - 0.002), (rw, 0.01, 0.006), M["chrome"])
    pos = [(rcx - 0.14, -2.31), (rcx + 0.14, -2.31), (rcx - 0.14, -2.08), (rcx + 0.14, -2.08)]
    for x, y in pos:
        burner(b, K, M, x, y, TOP)
    # backguard with a little clock
    b.box((rcx, YW + 0.02, TOP + 0.08), (rw, 0.04, 0.16), K["enamel"], bevel=0.008)
    b.cyl((rcx, YW + 0.042, TOP + 0.085), 0.04, 0.006, M["chrome"], seg=20, rot=(math.pi / 2, 0, 0))
    b.cyl((rcx, YW + 0.046, TOP + 0.085), 0.034, 0.004, M["ceramic"], seg=20, rot=(math.pi / 2, 0, 0))
    b.box((rcx + 0.008, YW + 0.049, TOP + 0.095), (0.003, 0.002, 0.024), K["black"], rot=(0, 0.6, 0))
    b.box((rcx + 0.006, YW + 0.049, TOP + 0.08), (0.016, 0.002, 0.003), K["black"])
    kettle(b, K, M, pos[0][0], pos[0][1], TOP + 0.042)
    pot(b, K, M, pos[3][0], pos[3][1], TOP + 0.042)
    # tea towel over the oven handle
    b.plane((rcx + 0.1, YF + 0.06, 0.52), 0.14, 0.16, K["towel"], normal="+y")
    b.plane((rcx + 0.1, YF + 0.05, 0.62), 0.14, 0.03, K["towel"], normal="+z")
    # subway tiles up the wall, edged with a wooden trim
    b.plane(((X0 + X1) / 2, YW + 0.003, TOP + 0.33), X1 - X0, 0.66, K["tiles"], normal="+y")
    b.box(((X0 + X1) / 2, YW + 0.008, TOP + 0.665), (X1 - X0 + 0.02, 0.016, 0.02), K["wood"], bevel=0.003)
    # utensil rail with hooks, a ladle, a spatula and a whisk
    rz = TOP + 0.5
    b.tube([(X0 + 0.15, YW + 0.05, rz), (X0 + 0.75, YW + 0.05, rz)], 0.007, M["brass"], seg=8)
    for x in (X0 + 0.15, X0 + 0.75):
        b.tube([(x, YW + 0.005, rz), (x, YW + 0.05, rz)], 0.006, M["brass"], seg=6)
        b.cyl((x, YW + 0.005, rz), 0.016, 0.006, M["brass"], seg=10, rot=(math.pi / 2, 0, 0))
    tools = [(X0 + 0.25, "ladle"), (X0 + 0.38, "spatula"), (X0 + 0.5, "whisk"), (X0 + 0.62, "mug")]
    for x, kind in tools:
        b.tube([(x, YW + 0.05, rz + 0.01), (x, YW + 0.06, rz - 0.01), (x, YW + 0.05, rz - 0.025)], 0.002, M["chrome"], seg=4)
        if kind == "ladle":
            b.tube([(x, YW + 0.05, rz - 0.03), (x, YW + 0.055, rz - 0.22)], 0.004, M["chrome"], seg=6)
            b.lathe((x, YW + 0.06, rz - 0.255), [(0.0, 0.0), (0.03, 0.012), (0.035, 0.03)], M["chrome"], seg=14)
        elif kind == "spatula":
            b.tube([(x, YW + 0.05, rz - 0.03), (x, YW + 0.05, rz - 0.15)], 0.007, K["plinth"], seg=6)
            b.box((x, YW + 0.052, rz - 0.21), (0.06, 0.004, 0.08), K["board"], bevel=0.004)
        elif kind == "whisk":
            b.tube([(x, YW + 0.05, rz - 0.03), (x, YW + 0.05, rz - 0.12)], 0.008, K["board"], seg=6)
            for a in range(6):
                ang = a * math.pi / 6
                pts = [(x + 0.03 * math.sin(math.pi * i / 8) * math.cos(ang),
                        YW + 0.05 + 0.03 * math.sin(math.pi * i / 8) * math.sin(ang), rz - 0.12 - 0.13 * i / 8)
                       for i in range(9)]
                b.tube(pts, 0.0015, M["chrome"], seg=4)
        else:
            mug(b, x, YW + 0.07, rz - 0.13, 0.035, 0.085, M["ceramic_b"], handle_dir=math.pi / 2)
    # cutting board leaning on the tiles behind the sink, a knife block and a fruit bowl
    b.box((X0 + 0.06, YW + 0.035, TOP + 0.16), (0.02, 0.24, 0.32), K["board"], bevel=0.006, rot=(0, 0.12, 0))
    kx, ky = X0 + 0.06, YF - 0.12
    b.box((kx, ky, TOP + 0.09), (0.07, 0.12, 0.18), K["wood"], bevel=0.008, rot=(-0.3, 0, 0))
    for k in range(4):
        b.cyl((kx - 0.02 + (k % 2) * 0.04, ky + 0.02 - (k // 2) * 0.035, TOP + 0.2 + (k % 2) * 0.01), 0.009, 0.07,
              K["knob"], seg=8, rot=(-0.3, 0, 0))
    fx, fy = RANGE[0] - 0.12, YF - 0.12
    b.lathe((fx, fy, TOP), [(0.05, 0.0), (0.055, 0.008), (0.11, 0.06), (0.105, 0.063), (0.05, 0.014)], M["ceramic_b"], seg=22)
    for (dx, dy, dz, kind) in ((-0.03, -0.02, 0.05, "orange"), (0.035, 0.01, 0.05, "orange"), (0.0, 0.035, 0.05, "apple"),
                               (-0.01, -0.005, 0.085, "lemon")):
        mm = K["orange"] if kind == "orange" else M[kind]
        b.sphere((fx + dx, fy + dy, TOP + dz), (0.034, 0.034, 0.032), mm, seg=12, rings=8)
    pts = [(fx - 0.08 + 0.16 * i / 8, fy - 0.03 + 0.02 * math.sin(math.pi * i / 8), TOP + 0.075 + 0.05 * math.sin(math.pi * i / 8))
           for i in range(9)]
    b.tube(pts, 0.017, K["banana"], seg=8, r_end=0.008)
    # shelf above with brackets, jars of dry food and a little plant
    sz = 1.6
    b.box(((X0 + X1) / 2, YW + 0.12, sz), (X1 - X0, 0.22, 0.03), M["oak"], bevel=0.006)
    for x in (X0 + 0.12, X1 - 0.12, (X0 + X1) / 2):
        b.tube([(x, YW + 0.005, sz - 0.12), (x, YW + 0.005, sz - 0.015), (x, YW + 0.2, sz - 0.015)], 0.006, K["iron"], seg=6)
        b.tube([(x, YW + 0.005, sz - 0.1), (x, YW + 0.12, sz - 0.02)], 0.005, K["iron"], seg=6)
    fills = [K["pasta"], K["rice"], K["beans"], K["coffee"], K["pasta"]]
    lids = [M["oak"], M["brass"], M["oak"], K["black"], M["brass"]]
    for i in range(5):
        x = X0 + 0.15 + i * 0.22
        jar(b, K, M, x, YW + 0.12, sz + 0.015, 0.045 + 0.006 * (i % 2), 0.13 + 0.03 * (i % 3), fills[i], lids[i])
    mug(b, X1 - 0.1, YW + 0.12, sz + 0.015, 0.04, 0.09, M["mug"], handle_dir=math.pi / 2, fill=K["coffee"])
    pinboard(b, K, M, 0.79, 1.42)
    b.finish()
    return K
