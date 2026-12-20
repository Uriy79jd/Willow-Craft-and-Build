"""Hand-drawn icons for build mode and the island map: ink outlines over flat colour, drawn at 4x and scaled down
for a soft edge. Writes godot/assets/ui/<name>.png (128 px)."""
import math
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "godot/assets/ui")
INK = (59, 36, 24, 255)
CREAM = (250, 240, 222, 255)
RUST = (201, 113, 75, 255)
MUST = (224, 177, 63, 255)
SAGE = (122, 152, 100, 255)
BLUE = (98, 150, 206, 255)
BERRY = (160, 62, 70, 255)
WOOD = (184, 128, 76, 255)
WHITE = (255, 255, 255, 255)
S = 512
W = 22          # ink width at 4x


def canvas():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    im.resize((128, 128), Image.LANCZOS).save(os.path.join(OUT, name + ".png"))


def poly(d, pts, fill, w=W):
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=INK, width=w, joint="curve")


def ell(d, box, fill, w=W):
    d.ellipse(box, fill=fill, outline=INK, width=w)


def rrect(d, box, r, fill, w=W):
    d.rounded_rectangle(box, r, fill=fill, outline=INK, width=w)


def line(d, pts, w=W, fill=INK):
    d.line(pts, fill=fill, width=w, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=fill)


def arrow_head(d, tip, ang, size, fill):
    a1, a2 = ang + 2.6, ang - 2.6
    pts = [tip, (tip[0] + size * math.cos(a1), tip[1] + size * math.sin(a1)),
           (tip[0] + size * math.cos(a2), tip[1] + size * math.sin(a2))]
    poly(d, pts, fill, 16)


def icons():
    # --- top bar
    im, d = canvas()
    poly(d, [(150, 90), (150, 420), (235, 340), (290, 450), (345, 425), (290, 315), (400, 305)], CREAM)
    save(im, "select")

    im, d = canvas()
    poly(d, [(250, 210), (300, 260), (130, 430), (80, 380)], WOOD)
    poly(d, [(200, 150), (330, 90), (430, 190), (370, 320), (330, 280), (280, 230)], (150, 156, 162, 255))
    save(im, "hammer")

    im, d = canvas()
    poly(d, [(330, 120), (390, 180), (190, 380), (130, 400), (150, 330)], CREAM)
    ell(d, (320, 60, 450, 190), BERRY)
    line(d, [(130, 400), (100, 440)], 18)
    save(im, "eyedropper")

    im, d = canvas()
    rrect(d, (100, 210, 330, 340), 24, MUST)
    rrect(d, (170, 140, 280, 215), 14, CREAM)
    poly(d, [(330, 230), (440, 250), (450, 360), (330, 330)], (150, 156, 162, 255))
    for x in (150, 230, 300):
        ell(d, (x - 40, 330, x + 40, 410), (80, 80, 86, 255))
    save(im, "bulldoze")

    for nm, flip in (("undo", False), ("redo", True)):
        im, d = canvas()
        pts = [(380 - 260 * (t / 20) * 0 + 0, 0) for t in range(1)]
        arc = [(256 + 140 * math.cos(math.radians(a)), 280 + 140 * math.sin(math.radians(a))) for a in range(-200, 40, 10)]
        if flip:
            arc = [(S - x, y) for x, y in arc]
        line(d, arc, 34)
        tip = arc[0]
        arrow_head(d, (tip[0] + (0 if not flip else 0), tip[1] - 10), math.radians(-90 if not flip else -90), 90, INK)
        save(im, nm)

    im, d = canvas()
    rrect(d, (90, 170, 420, 400), 40, BLUE)
    rrect(d, (190, 120, 320, 180), 18, BLUE)
    ell(d, (180, 200, 330, 350), CREAM)
    ell(d, (225, 245, 285, 305), INK, 0)
    save(im, "camera")

    im, d = canvas()
    poly(d, [(80, 280), (256, 120), (432, 280)], RUST)
    rrect(d, (130, 280, 380, 420), 10, CREAM)
    rrect(d, (220, 320, 290, 420), 8, WOOD)
    save(im, "roof")

    im, d = canvas()
    for r, row in enumerate(range(4)):
        for c in range(3):
            x0 = 90 + c * 115 + (55 if r % 2 else 0)
            y0 = 110 + r * 75
            if x0 + 110 > 450:
                continue
            rrect(d, (x0, y0, x0 + 105, y0 + 65), 8, RUST, 14)
    save(im, "walls")

    im, d = canvas()
    line(d, [(80, 380), (170, 200), (256, 160), (340, 200), (430, 380)], 60, RUST)
    line(d, [(80, 380), (170, 200), (256, 160), (340, 200), (430, 380)], 16, INK)
    ell(d, (226, 130, 286, 190), BLUE, 14)
    save(im, "curve")

    im, d = canvas()
    rrect(d, (90, 340, 420, 400), 10, SAGE)
    rrect(d, (90, 120, 420, 180), 10, RUST)
    line(d, [(256, 330), (256, 190)], 26)
    arrow_head(d, (256, 180), math.radians(-90), 80, INK)
    save(im, "tall")

    im, d = canvas()
    rrect(d, (70, 160, 440, 230), 12, (150, 156, 162, 255))
    rrect(d, (100, 230, 410, 400), 10, CREAM)
    save(im, "flatroof")

    im, d = canvas()
    for i in range(4):
        rrect(d, (90 + (i % 2) * 170, 110 + (i // 2) * 170, 250 + (i % 2) * 170, 270 + (i // 2) * 170), 10, WOOD, 14)
    save(im, "floor")

    im, d = canvas()
    line(d, [(140, 140), (372, 372)], 44)
    line(d, [(372, 140), (140, 372)], 44)
    save(im, "close")

    # --- item bar
    im, d = canvas()
    for ang in (0, 90, 180, 270):
        a = math.radians(ang)
        line(d, [(256, 256), (256 + 150 * math.cos(a), 256 + 150 * math.sin(a))], 26)
        arrow_head(d, (256 + 180 * math.cos(a), 256 + 180 * math.sin(a)), a, 80, INK)
    save(im, "move")

    im, d = canvas()
    rrect(d, (170, 90, 420, 340), 24, CREAM)
    rrect(d, (90, 170, 340, 420), 24, MUST)
    line(d, [(215, 250), (215, 340)], 22)
    line(d, [(170, 295), (260, 295)], 22)
    save(im, "duplicate")

    im, d = canvas()
    poly(d, [(230, 110), (230, 400), (90, 400)], BLUE)
    poly(d, [(282, 110), (282, 400), (422, 400)], CREAM)
    save(im, "flip")

    im, d = canvas()
    ell(d, (80, 90, 430, 420), CREAM)
    for (cx, cy, col) in ((190, 190, RUST), (300, 170, MUST), (360, 270, SAGE), (180, 300, BLUE)):
        ell(d, (cx - 38, cy - 38, cx + 38, cy + 38), col, 12)
    ell(d, (260, 290, 330, 360), WHITE, 12)
    save(im, "color")

    im, d = canvas()
    rrect(d, (150, 170, 362, 430), 24, CREAM)
    rrect(d, (110, 120, 402, 170), 12, RUST)
    rrect(d, (210, 80, 302, 125), 10, RUST)
    for x in (205, 256, 307):
        line(d, [(x, 220), (x, 380)], 16)
    save(im, "delete")

    im, d = canvas()
    for x in (150, 256, 362):
        ell(d, (x - 36, 220, x + 36, 292), INK, 0)
    save(im, "more")

    im, d = canvas()
    ell(d, (30, 30, 482, 482), BLUE, 0)
    line(d, [(140, 260), (225, 345), (380, 170)], 52, WHITE)
    save(im, "check")

    im, d = canvas()
    for i in range(4):
        line(d, [(100 + i * 104, 90), (100 + i * 104, 420)], 10, (150, 130, 110, 255))
        line(d, [(90, 100 + i * 104), (420, 100 + i * 104)], 10, (150, 130, 110, 255))
    ell(d, (160, 160, 250, 250), RUST, 14)
    save(im, "snap")

    im, d = canvas()
    arc = [(256 + 150 * math.cos(math.radians(a)), 256 + 150 * math.sin(math.radians(a))) for a in range(-60, 230, 10)]
    line(d, arc, 30, (60, 160, 90, 255))
    arrow_head(d, arc[-1], math.radians(230 + 90), 80, (60, 160, 90, 255))
    save(im, "rotate")

    im, d = canvas()
    line(d, [(256, 400), (256, 130)], 30)
    arrow_head(d, (256, 110), math.radians(-90), 90, INK)
    rrect(d, (130, 400, 382, 440), 10, WOOD, 14)
    save(im, "raise")

    im, d = canvas()
    poly(d, [(120, 380), (120, 160), (340, 160)], CREAM)
    line(d, [(200, 300), (400, 100)], 24)
    arrow_head(d, (410, 90), math.radians(-45), 80, INK)
    save(im, "resize")

    # --- catalog categories
    im, d = canvas()
    rrect(d, (70, 220, 442, 380), 40, SAGE)
    rrect(d, (100, 150, 412, 250), 40, SAGE)
    rrect(d, (50, 230, 120, 360), 26, SAGE)
    rrect(d, (392, 230, 462, 360), 26, SAGE)
    line(d, [(110, 380), (110, 430)], 22)
    line(d, [(402, 380), (402, 430)], 22)
    save(im, "cat_furniture")

    im, d = canvas()
    ell(d, (170, 80, 342, 252), (255, 236, 190, 255))
    line(d, [(256, 252), (256, 420)], 22)
    rrect(d, (170, 410, 342, 450), 14, MUST, 16)
    save(im, "cat_lighting")

    im, d = canvas()
    poly(d, [(200, 200), (312, 200), (350, 300), (320, 440), (192, 440), (162, 300)], BLUE)
    for (x, y) in ((220, 60), (260, 40), (300, 70)):
        line(d, [(256, 200), (x, y + 60)], 12, (150, 120, 70, 255))
        ell(d, (x - 26, y, x + 26, y + 70), (230, 212, 176, 255), 12)
    save(im, "cat_decor")

    im, d = canvas()
    poly(d, [(170, 330), (342, 330), (320, 450), (192, 450)], RUST)
    for ang in (-60, -20, 20, 60):
        a = math.radians(ang - 90)
        tip = (256 + 180 * math.cos(a), 330 + 180 * math.sin(a))
        mid = (256 + 90 * math.cos(a), 330 + 90 * math.sin(a))
        side = (-math.sin(a) * 50, math.cos(a) * 50)
        poly(d, [(256, 320), (mid[0] + side[0], mid[1] + side[1]), tip, (mid[0] - side[0], mid[1] - side[1])], SAGE, 14)
    save(im, "cat_plants")

    im, d = canvas()
    rrect(d, (80, 140, 432, 380), 14, (232, 222, 204, 255))
    ell(d, (180, 190, 330, 330), RUST, 14)
    for x in range(100, 432, 30):
        line(d, [(x, 380), (x, 420)], 8)
        line(d, [(x, 100), (x, 140)], 8)
    save(im, "cat_rugs")

    # --- island map
    im, d = canvas()
    poly(d, [(110, 260), (256, 120), (402, 260)], RUST)
    rrect(d, (150, 260, 362, 420), 10, CREAM)
    rrect(d, (230, 320, 282, 420), 8, WOOD)
    save(im, "house")

    im, d = canvas()
    ell(d, (90, 90, 422, 422), SAGE)
    line(d, [(256, 160), (256, 300)], 30)
    arrow_head(d, (256, 340), math.radians(90), 90, INK)
    save(im, "goto")

    im, d = canvas()
    poly(d, [(60, 300), (160, 180), (300, 140), (440, 220), (420, 360), (260, 420), (110, 390)], (122, 172, 96, 255))
    poly(d, [(170, 260), (250, 210), (320, 250), (260, 320)], MUST, 14)
    save(im, "island")

    # --- room, door, window, magnet (build tab)
    im, d = canvas()
    poly(d, [(110, 200), (300, 130), (410, 210), (220, 290)], (233, 215, 186, 255))
    poly(d, [(110, 200), (220, 290), (220, 400), (110, 310)], CREAM)
    poly(d, [(220, 290), (410, 210), (410, 320), (220, 400)], (236, 226, 208, 255))
    line(d, [(300, 130), (300, 240)], 12)
    save(im, "room")

    im, d = canvas()
    rrect(d, (150, 80, 362, 440), 12, CREAM)
    rrect(d, (186, 116, 326, 440), 8, WOOD)
    rrect(d, (206, 140, 306, 250), 6, (196, 142, 92, 255), 12)
    rrect(d, (206, 280, 306, 410), 6, (196, 142, 92, 255), 12)
    ell(d, (290, 270, 318, 298), MUST, 10)
    save(im, "door")

    im, d = canvas()
    rrect(d, (110, 110, 402, 380), 12, CREAM)
    rrect(d, (140, 140, 372, 350), 6, (170, 208, 232, 255), 14)
    line(d, [(256, 140), (256, 350)], 16)
    line(d, [(140, 245), (372, 245)], 16)
    rrect(d, (90, 380, 422, 420), 8, WOOD, 14)
    save(im, "window")


if __name__ == "__main__":
    icons()
    print("icons in", OUT, len(os.listdir(OUT)))
