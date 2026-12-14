"""A detailed hardback book: cloth covers, a page block with ruled edges, printed pages in a made-up
script, and one loose page that can be turned.

The same geometry is used for the book on the bookshelf (closed, in the room) and for the book she
holds (rigged to bones in her skeleton). Book frame: the spine runs up +Z from z=0, the pages reach
out along +X, the front cover faces -Y. Opening swings the front cover (and the left half of the
page block) about the Z axis toward -Y and round to -X.
"""
import math
import os
import random

W = 0.145          # page width
HP = 0.215         # page height
O = 0.003          # cover overhang
C = 0.0026         # cover board thickness
TB = 0.0105        # thickness of each half of the page block
H = HP + 2 * O     # cover height
PAGE_EPS = 0.0007  # the loose page floats this far above the right-hand block
PAGE_COLS = 12
SEGS = 3           # bones along the loose page

INK = (52, 40, 32)
PAPER = (244, 236, 216)
CLOTH = (63, 104, 128)


# ------------------------------------------------------------------ textures
def _glyphs(rng, n=30):
    """A made-up alphabet: each letter is one to three short pen strokes in a unit cell."""
    out = []
    for _ in range(n):
        strokes = []
        for _s in range(rng.choice((1, 1, 2, 2, 3))):
            kind = rng.random()
            if kind < 0.35:      # a hook or arch
                a = (rng.uniform(0.0, 0.4), rng.uniform(0.2, 1.0))
                b = (rng.uniform(0.2, 0.8), rng.uniform(-0.2, 0.3))
                c = (rng.uniform(0.6, 1.0), rng.uniform(0.2, 1.0))
            elif kind < 0.6:     # a loop
                cx, cy, r = rng.uniform(0.3, 0.7), rng.uniform(0.3, 0.7), rng.uniform(0.18, 0.32)
                strokes.append(("loop", (cx, cy, r, rng.uniform(0, 6.28))))
                continue
            elif kind < 0.8:     # an ascender or descender
                x = rng.uniform(0.2, 0.8)
                a = (x, rng.choice((-0.6, 1.5)))
                b = (x + rng.uniform(-0.2, 0.2), 0.5)
                c = (x + rng.uniform(-0.1, 0.3), 0.0)
            else:                # a dot or short dash
                x, y = rng.uniform(0.2, 0.8), rng.uniform(0.9, 1.3)
                strokes.append(("dot", (x, y)))
                continue
            strokes.append(("curve", (a, b, c)))
        out.append(strokes)
    return out


def _draw_glyph(d, g, x, y, sz, rng, width=2, color=INK, wide=1.0):
    def P(u, v):
        return (x + u * sz * wide + rng.uniform(-0.25, 0.25), y - v * sz + rng.uniform(-0.25, 0.25))
    for kind, data in g:
        if kind == "curve":
            a, b, c = data
            pts = []
            for i in range(9):
                t = i / 8
                u = (1 - t) ** 2 * a[0] + 2 * (1 - t) * t * b[0] + t * t * c[0]
                v = (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * b[1] + t * t * c[1]
                pts.append(P(u, v))
            d.line(pts, fill=color, width=width, joint="curve")
        elif kind == "loop":
            cx, cy, r, a0 = data
            pts = [P(cx + r * math.cos(a0 + t * 6.0 / 12), cy + r * 1.2 * math.sin(a0 + t * 6.0 / 12))
                   for t in range(13)]
            d.line(pts, fill=color, width=width, joint="curve")
        else:
            px, py = P(*data)
            d.ellipse((px - width * 0.7, py - width * 0.7, px + width * 0.7, py + width * 0.7), fill=color)


def _paper(img, rng, edge_dark=0.06):
    from PIL import Image, ImageFilter
    w, h = img.size
    px = img.load()
    noise = Image.effect_noise((w // 4, h // 4), 24).resize((w, h), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2))
    nz = noise.load()
    for yy in range(h):
        for xx in range(w):
            ex = min(xx, w - 1 - xx) / w
            ey = min(yy, h - 1 - yy) / h
            e = max(0.0, 0.08 - min(ex, ey)) / 0.08 * edge_dark
            n = (nz[xx, yy] - 128) / 128 * 0.025
            r, g, b = px[xx, yy][:3]
            k = 1 - e + n
            px[xx, yy] = (int(r * k), int(g * k), int(b * (k - e * 0.4)))


def _word(d, G, rng, x, y, n, sz, width=2, color=INK):
    """A cursive word: letters joined by a flowing baseline stroke, like handwriting."""
    step = sz * 1.25
    for i in range(n):
        _draw_glyph(d, G[rng.randrange(len(G))], x, y, sz, rng, width=width, color=color, wide=1.05)
        if i < n - 1:
            # joining stroke from the end of this letter into the next
            x0, x1 = x + sz * 0.95, x + step + sz * 0.05
            ym = y - sz * rng.uniform(0.0, 0.25)
            d.line([(x0, y - sz * 0.1), ((x0 + x1) / 2, ym + sz * 0.12), (x1, y - sz * rng.uniform(0.2, 0.5))],
                   fill=color, width=max(1, width - 1), joint="curve")
        x += step
    return x


def _text_block(d, G, rng, x0, y0, x1, y1, sz=13, lead=20, indent=True, width=2):
    y = y0 + sz
    first = True
    while y < y1:
        x = x0 + (sz * 1.6 if first and indent else 0)
        first = False
        line_end = x1 if rng.random() > 0.12 else rng.uniform(x0 + (x1 - x0) * 0.3, x1)
        while x < line_end - sz:
            nlet = rng.randint(2, 7)
            if x + nlet * sz * 0.62 * 1.25 > line_end:
                break
            x = _word(d, G, rng, x, y, nlet, sz * 0.62, width)
            x += sz * 0.6
        if line_end < x1 - sz:      # paragraph ends: next line indents
            first = True
            y += lead * 0.35
        y += lead


def _sketch_plant(d, x0, y0, x1, y1, rng):
    """A small ink drawing of a potted sprig, like a book illustration."""
    cx = (x0 + x1) / 2
    base = y1 - 20
    d.line([(cx - 34, base), (cx + 34, base)], fill=INK, width=2)
    d.polygon([(cx - 28, base - 46), (cx + 28, base - 46), (cx + 20, base), (cx - 20, base)], outline=INK, width=2)
    for i in range(5):
        yy = base - 40 + i * 8
        d.line([(cx - 24 + i, yy), (cx - 10, yy + 3)], fill=INK, width=1)
    stem = [(cx, base - 46)]
    for i in range(1, 8):
        stem.append((cx + 8 * math.sin(i * 0.8), base - 46 - i * 18))
    d.line(stem, fill=INK, width=2, joint="curve")
    for i in range(1, 8):
        sx, sy = stem[i]
        side = 1 if i % 2 else -1
        tip = (sx + side * rng.uniform(30, 44), sy - rng.uniform(8, 18))
        mid = ((sx + tip[0]) / 2, (sy + tip[1]) / 2 - 10)
        d.line([(sx, sy), mid, tip], fill=INK, width=2, joint="curve")
        mid2 = ((sx + tip[0]) / 2, (sy + tip[1]) / 2 + 6)
        d.line([(sx, sy), mid2, tip], fill=INK, width=2, joint="curve")
        d.line([(sx, sy), ((sx + tip[0]) / 2, (sy + tip[1]) / 2 - 2)], fill=INK, width=1)
    for i in range(14):      # hatching for shade
        hx = cx + 26 + i * 3
        d.line([(hx, base - 2), (hx + 10, base - 12)], fill=INK, width=1)


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    names = ["book_page_a.png", "book_page_b.png", "book_cover.png", "book_spine.png", "book_edge.png"]
    if not force and all(os.path.exists(os.path.join(tex_dir, n)) for n in names):
        return
    rng = random.Random(7)
    G = _glyphs(rng)
    pw, ph = 512, 760
    # right-hand page: chapter mark, dropped capital, text, page number
    for name, illus in (("book_page_a.png", False), ("book_page_b.png", True)):
        img = Image.new("RGB", (pw, ph), PAPER)
        _paper(img, rng)
        d = ImageDraw.Draw(img)
        m = 46
        if not illus:
            # chapter heading: a big ornate glyph pair and a flourish
            for i, gi in enumerate((3, 11, 19)):
                _draw_glyph(d, G[gi], pw / 2 - 40 + i * 28, 96, 30, rng, width=3)
            d.line([(pw / 2 - 70, 116), (pw / 2 + 70, 116)], fill=INK, width=1)
            d.ellipse((pw / 2 - 4, 112, pw / 2 + 4, 120), fill=INK)
            # dropped capital in a box
            d.rectangle((m, 150, m + 52, 202), outline=INK, width=2)
            _draw_glyph(d, G[5], m + 10, 194, 44, rng, width=4)
            _text_block(d, G, rng, m + 62, 148, pw - m, 206, indent=False)
            _text_block(d, G, rng, m, 210, pw - m, ph - 80)
        else:
            d.rectangle((m + 30, 60, pw - m - 30, 300), outline=INK, width=2)
            _sketch_plant(d, m + 30, 60, pw - m - 30, 300, rng)
            for i, gi in enumerate((8, 2, 14, 21)):
                _draw_glyph(d, G[gi], pw / 2 - 40 + i * 20, 330, 14, rng, width=2)
            _text_block(d, G, rng, m, 350, pw - m, ph - 80)
        # page number
        _draw_glyph(d, G[17 if illus else 9], pw / 2 - 6, ph - 40, 16, rng, width=2)
        img = img.filter(ImageFilter.SMOOTH)
        img.save(os.path.join(tex_dir, name))
    # cloth cover with a stamped title and border
    cw, ch = 512, 760
    img = Image.new("RGB", (cw, ch), CLOTH)
    px = img.load()
    for yy in range(ch):
        for xx in range(cw):
            weave = ((xx % 4 < 2) ^ (yy % 4 < 2)) * 6 + rng.randint(-5, 5)
            r, g, b = px[xx, yy]
            px[xx, yy] = (r + weave, g + weave, b + weave)
    _paper(img, rng, edge_dark=0.18)
    d = ImageDraw.Draw(img)
    gold = (222, 184, 96)
    d.rectangle((34, 34, cw - 34, ch - 34), outline=gold, width=3)
    d.rectangle((46, 46, cw - 46, ch - 46), outline=gold, width=1)
    for (cx0, cy0, sx, sy) in ((34, 34, 1, 1), (cw - 34, 34, -1, 1), (34, ch - 34, 1, -1), (cw - 34, ch - 34, -1, -1)):
        # corner flourishes: a curl and a leaf in each corner
        pts = [(cx0 + sx * (12 + 30 * math.cos(a)), cy0 + sy * (12 + 30 * math.sin(a))) for a in
               [i * 0.25 for i in range(0, 8)]]
        d.line(pts, fill=gold, width=2, joint="curve")
        d.ellipse((cx0 + sx * 40 - 5, cy0 + sy * 40 - 5, cx0 + sx * 40 + 5, cy0 + sy * 40 + 5), fill=gold)
    trng = random.Random(3)
    _word(d, G, trng, cw / 2 - 150, 250, 6, 38, width=5, color=gold)
    _word(d, G, trng, cw / 2 - 72, 325, 3, 22, width=3, color=gold)
    _word(d, G, trng, cw / 2 + 2, 325, 3, 22, width=3, color=gold)
    d.line([(cw / 2 - 110, 360), (cw / 2 + 110, 360)], fill=gold, width=2)
    # emblem: a crescent moon cradling a sprig, inside a ring of dots
    ex, ey = cw / 2, 500
    for i in range(36):
        a = i * math.tau / 36
        d.ellipse((ex + 92 * math.cos(a) - 2.5, ey + 92 * math.sin(a) - 2.5,
                   ex + 92 * math.cos(a) + 2.5, ey + 92 * math.sin(a) + 2.5), fill=gold)
    d.ellipse((ex - 62, ey - 62, ex + 62, ey + 62), fill=gold)
    d.ellipse((ex - 38, ey - 74, ex + 74, ey + 44), fill=CLOTH)
    stem = [(ex - 10, ey + 40), (ex + 6, ey + 6), (ex + 14, ey - 30)]
    d.line(stem, fill=gold, width=3, joint="curve")
    for (px, py, sd) in ((ex + 2, ey + 18, -1), (ex + 9, ey - 4, 1), (ex + 12, ey - 22, -1)):
        tip = (px + sd * 26, py - 12)
        d.polygon([(px, py), ((px + tip[0]) / 2, py - 14), tip, ((px + tip[0]) / 2, py + 2)], fill=gold)
    _word(d, G, trng, cw / 2 - 40, 680, 3, 18, width=2, color=gold)
    img.filter(ImageFilter.SMOOTH).save(os.path.join(tex_dir, "book_cover.png"))
    # spine: bands and a vertical title
    sw, sh = 96, 760
    img = Image.new("RGB", (sw, sh), tuple(int(c * 0.85) for c in CLOTH))
    _paper(img, rng, edge_dark=0.25)
    d = ImageDraw.Draw(img)
    for y in (40, 52, sh - 52, sh - 40):
        d.line([(6, y), (sw - 6, y)], fill=gold, width=3)
    for i, gi in enumerate((3, 11, 19, 7, 1, 22)):
        _draw_glyph(d, G[gi], sw / 2 - 12, 120 + i * 70, 30, rng, width=3, color=gold)
    img.save(os.path.join(tex_dir, "book_spine.png"))
    # page edges: fine ruled lines
    img = Image.new("RGB", (256, 64), (236, 226, 204))
    d = ImageDraw.Draw(img)
    for y in range(0, 64, 2):
        c = 214 + rng.randint(-10, 8)
        d.line([(0, y), (256, y)], fill=(c, c - 10, c - 26), width=1)
    img.save(os.path.join(tex_dir, "book_edge.png"))


def materials(mat):
    """mat: blender_kit.mat"""
    return {"cover": mat("BookCover", "#ffffff", 0.9, tex="book_cover.png"),
            "spine": mat("BookSpine", "#ffffff", 0.9, tex="book_spine.png"),
            "page_a": mat("BookPageA", "#ffffff", 0.95, tex="book_page_a.png"),
            "page_b": mat("BookPageB", "#ffffff", 0.95, tex="book_page_b.png"),
            "edge": mat("BookEdge", "#ffffff", 0.95, tex="book_edge.png"),
            "endpaper": mat("BookEndpaper", "#e8d9b8", 0.95)}


# ------------------------------------------------------------------ geometry
class _Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.mat, self.w = [], [], [], [], []

    def vert(self, p, weights):
        self.v.append(tuple(p))
        self.w.append(dict(weights))
        return len(self.v) - 1

    def quad(self, ids, uvs, m):
        self.f.append(tuple(ids))
        self.uv.append(tuple(uvs))
        self.mat.append(m)

    def box(self, x0, x1, y0, y1, z0, z1, mats, weights, uvfn=None):
        """mats: dict face -> material key for '-y', '+y', '-x', '+x', '-z', '+z'."""
        P = {}
        for i, x in enumerate((x0, x1)):
            for j, y in enumerate((y0, y1)):
                for k, z in enumerate((z0, z1)):
                    wt = weights(x, y, z) if callable(weights) else weights
                    P[i, j, k] = self.vert((x, y, z), wt)
        faces = {"-y": [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
                 "+y": [(1, 1, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1)],
                 "-x": [(0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)],
                 "+x": [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
                 "-z": [(0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0)],
                 "+z": [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]}
        for key, corners in faces.items():
            m = mats.get(key)
            if m is None:
                continue
            ids = [P[c] for c in corners]
            if uvfn:
                uvs = [uvfn(key, self.v[i]) for i in ids]
            else:
                uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
            self.quad(ids, uvs, m)


def _page_weights(x):
    """Smooth split of the loose page across its bones by distance from the spine."""
    u = max(0.0, min(1.0, x / W)) * SEGS
    out = {}
    for s in range(SEGS):
        c = s + 0.5
        out[f"book_page.{s + 1}"] = max(0.0, 1.0 - abs(u - c) / 1.0) if 0 < s < SEGS - 1 else 0.0
    # ends: first and last bone own their halves fully
    if u <= 0.5:
        out = {"book_page.1": 1.0}
    elif u >= SEGS - 0.5:
        out = {f"book_page.{SEGS}": 1.0}
    else:
        s = int(u - 0.5)
        t = (u - 0.5) - s
        out = {f"book_page.{s + 1}": 1 - t, f"book_page.{s + 2}": t}
    return {k: v for k, v in out.items() if v > 1e-4}


def geometry(rigged=True):
    """Returns a _Mesh in the book frame. rigged=False gives a plain closed book (one group)."""
    M = _Mesh()
    root = {"book": 1.0}
    front = {"book_cover.L": 1.0} if rigged else root

    def cover_uv(face, p, back=False):
        x, y, z = p
        u = x / (W + O)
        if face == "-y":
            return (u, z / H)
        if face == "+y":
            return (1 - u, z / H)
        return (u * 0.98, z / H)

    # back cover (stays with the book bone) and front cover (swings open)
    M.box(0.0, W + O, TB, TB + C, 0.0, H,
          {"+y": "cover", "-y": "endpaper", "+x": "cover", "-z": "cover", "+z": "cover"}, root, cover_uv)
    M.box(0.0, W + O, -TB - C, -TB, 0.0, H,
          {"-y": "cover", "+y": "endpaper", "+x": "cover", "-z": "cover", "+z": "cover"}, front, cover_uv)

    # spine: a rounded strip behind the page block, half follows the front cover
    n = 7
    ring = []
    for i in range(n + 1):
        a = math.pi * (i / n - 0.5)                # -90..90 deg, from front to back
        r = TB + C
        y = r * math.sin(a)
        x = -0.004 - 0.006 * math.cos(a)
        wt = {"book": 1.0} if not rigged else {"book": 0.5 + 0.5 * math.sin(a) * 0.5 + 0.25,
                                               "book_cover.L": 0.25 - 0.25 * math.sin(a)}
        if rigged:
            s = wt["book"] + wt["book_cover.L"]
            wt = {k: v / s for k, v in wt.items()}
        ring.append((M.vert((x, y, 0.0), wt), M.vert((x, y, H), wt), i / n))
    for (a0, a1, u0), (b0, b1, u1) in zip(ring, ring[1:]):
        M.quad((b0, a0, a1, b1), ((u1, 0), (u0, 0), (u0, 1), (u1, 1)), "spine")

    # page blocks: right half stays, left half swings with the front cover
    def edge_uv(face, p):
        x, y, z = p
        if face in ("-z", "+z"):
            return (x / W, (y + TB) / (2 * TB))
        return (z / H, (y + TB) / (2 * TB))

    def block_uv(face, p, flip):
        x, y, z = p
        if face == ("-y" if not flip else "+y"):
            u = (x - 0.002) / (W - 0.002)
            return ((1 - u) if flip else u, (z - O) / HP)
        return edge_uv(face, p)
    M.box(0.002, W, 0.0, TB, O, H - O, {"-y": "page_a", "+x": "edge", "-z": "edge", "+z": "edge"}, root,
          lambda f, p: block_uv(f, p, False))
    M.box(0.002, W, -TB, 0.0, O, H - O, {"+y": "page_b", "+x": "edge", "-z": "edge", "+z": "edge"}, front,
          lambda f, p: block_uv(f, p, True))

    if rigged:
        # the loose page: a strip of columns, front printed as a right-hand page, back as a left
        cols = [0.002 + (W - 0.002) * i / PAGE_COLS for i in range(PAGE_COLS + 1)]
        for side, y, mkey in (("front", -PAGE_EPS, "page_a"), ("back", -PAGE_EPS + 0.0002, "page_b")):
            ids = [(M.vert((x, y, O), _page_weights(x)), M.vert((x, y, H - O), _page_weights(x))) for x in cols]
            for i in range(PAGE_COLS):
                (a0, a1), (b0, b1) = ids[i], ids[i + 1]
                u0, u1 = i / PAGE_COLS, (i + 1) / PAGE_COLS
                if side == "front":
                    M.quad((a0, b0, b1, a1), ((u0, 0), (u1, 0), (u1, 1), (u0, 1)), mkey)
                else:
                    M.quad((b0, a0, a1, b1), ((1 - u1, 0), (1 - u0, 0), (1 - u0, 1), (1 - u1, 1)), mkey)
    return M


def build_object(name, mats, rigged=True, matrix=None, collection=None):
    import bpy
    from mathutils import Matrix, Vector
    M = geometry(rigged)
    me = bpy.data.meshes.new(name)
    keys = list(dict.fromkeys(M.mat))
    me.from_pydata([tuple((matrix or Matrix()) @ Vector(v)) for v in M.v], [], M.f)
    for k in keys:
        me.materials.append(mats[k])
    uvl = me.uv_layers.new(name="UVMap")
    li = 0
    for poly, uvs, mk in zip(me.polygons, M.uv, M.mat):
        poly.material_index = keys.index(mk)
        for j, lidx in enumerate(poly.loop_indices):
            uvl.data[lidx].uv = uvs[j]
        li += 1
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    groups = {}
    for i, wt in enumerate(M.w):
        for g, v in wt.items():
            if g not in groups:
                groups[g] = ob.vertex_groups.new(name=g)
            groups[g].add([i], v, "REPLACE")
    return ob


# ------------------------------------------------------------------ pose maths (book frame)
def page_angles(turn, open_deg):
    """Absolute swing of each loose-page segment (degrees, toward the left) for turn 0..1.
    The outer segment leads, so the page curls up from the corner the finger lifts."""
    def s(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3 - 2 * t)
    lag = 0.18
    out = []
    for k in range(SEGS):
        t0 = lag * (SEGS - 1 - k)
        out.append(open_deg * s((turn - t0) / (1.0 - lag * (SEGS - 1))))
    return out


def page_point(turn, open_deg, along=1.0, z=None):
    """Point on the loose page (book frame) at fraction 'along' from the spine, height z."""
    ang = page_angles(turn, open_deg)
    seg = W / SEGS
    x, y = 0.0, -PAGE_EPS
    left_ = along * W
    for k in range(SEGS):
        L = min(seg, left_)
        if L <= 0:
            break
        a = math.radians(-ang[k])
        x += L * math.cos(a)
        y += L * math.sin(a)
        left_ -= L
    return (x, y, O + 0.02 if z is None else z)


def cover_point(open_deg, along=1.0, z=0.05, out=0.0):
    """Point on the front cover's outer face, along 0..1 from the spine (book frame)."""
    a = math.radians(-open_deg)
    x0, y0 = along * (W + O), -TB - C - out
    return (x0 * math.cos(a) - y0 * math.sin(a), x0 * math.sin(a) + y0 * math.cos(a), z)
