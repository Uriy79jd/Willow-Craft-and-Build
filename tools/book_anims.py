"""Reading at the bookshelf: she hooks a book off the shelf with one finger, tilts it out, takes it
by the spine, turns it round in front of her, opens the cover with her right hand and reads,
turning pages by pinching the corner. Keyed in anchor space (she starts at the origin facing -Y).
"""
import math

from mathutils import Matrix, Quaternion, Vector

import book_model as BM
import furniture_anims as FA
import interactions as IX

A = IX.SHELF_ANCHOR
SWAP = IX.SHELF_BOOK_SWAP
TB, C, W, H, O = BM.TB, BM.C, BM.W, BM.H, BM.O


# ------------------------------------------------------------------ book transforms (anchor space)
def bmat(origin, X, Y, Z):
    M = Matrix.Identity(4)
    for i, v in enumerate((X, Y, Z)):
        v = Vector(v)
        for r in range(3):
            M[r][i] = v[r]
    for r in range(3):
        M[r][3] = origin[r]
    return M


def bp(T, p):
    return (T @ Vector((p[0], p[1], p[2], 1.0))).xyz


def bd(T, d):
    return (T.to_3x3() @ Vector(d)).normalized()


def blend(T0, T1, t):
    t = FA.smooth(t)
    l0, q0, _ = T0.decompose()
    l1, q1, _ = T1.decompose()
    return Matrix.LocRotScale(l0.lerp(l1, t), q0.slerp(q1, t), None)


def rot_about(T, pivot, axis, deg):
    """T turned by deg about a book-frame axis through a book-frame pivot."""
    P = Matrix.Translation(Vector(pivot))
    return T @ P @ Matrix.Rotation(math.radians(deg), 4, axis) @ P.inverted()


def shelf_T():
    o = A.to_local(IX.SHELF_BOOK_ORIGIN)
    o = (o[0], o[1], IX.SHELF_BOOK_ORIGIN[2])
    X, Y, Z = (A.dir_local(a) for a in IX.SHELF_BOOK_AXES)
    return bmat(o, X, Y, Z)


PHI = 48.0           # how far the book leans back toward her face
CENTER = Vector((0.0, -0.285, 1.105))


def read_axes(phi=PHI):
    c, s = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return (-1.0, 0.0, 0.0), (0.0, -c, -s), (0.0, -s, c)


def read_T(shift=0.0, phi=PHI, center=CENTER, sway=(0, 0, 0)):
    """The book held up to read. shift: how far the spine sits left of centre (closed book: W/2)."""
    X, Y, Z = (Vector(v) for v in read_axes(phi))
    o = Vector(center) + Vector(sway) - Z * (H / 2) - X * shift
    return bmat(o, X, Y, Z)


# ------------------------------------------------------------------ hands on the book
def spine_grip(kit, T, s="R"):
    """Palm on the spine, fingers wrapping round to the front cover."""
    p = bp(T, (-0.012, 0.0, H * 0.5))
    return FA.hand(kit, s, p, bd(T, (0.25, -1.0, 0.0)), bd(T, (-1.0, 0.0, 0.0)), reach=0.07, palm=0.022)


def top_hook(kit, T):
    """Index finger over the top of the spine, pulling it out of the row."""
    p = bp(T, (0.03, 0.0, H + 0.012))
    return FA.hand(kit, "R", p, bd(T, (0.9, 0.0, -0.45)), bd(T, (-0.3, 0.0, 1.0)), reach=0.07, palm=0.012)


def back_hold(kit, T, s, along, z, op=0.0, cover="back"):
    """Fingers spread on the back of a cover, thumb on the front, fingers toward the spine."""
    if cover == "back":
        p = bp(T, (along * (W + O), TB + C + 0.002, z))
        d = bd(T, (-1.0, 0.25, 0.0))
        b = bd(T, (0.0, 1.0, 0.0))
    else:   # the front cover, swung open by op
        p = bp(T, BM.cover_point(op, along, z, out=0.002))
        a = math.radians(-op)
        d = bd(T, (-math.cos(a), -math.sin(a), 0.0))
        b = bd(T, (math.sin(a), -math.cos(a), 0.0))
    return FA.hand(kit, s, p, d, b, reach=0.08, palm=0.024)


def cover_pinch(kit, T, op, z=H * 0.4):
    """Right hand pinching the front cover's outer edge, thumb in front, to swing it open."""
    a = math.radians(-op)
    p = bp(T, BM.cover_point(op, 0.97, z, out=-0.002))
    d = bd(T, (-math.cos(a) * 0.8 + math.sin(a) * 0.2, -math.sin(a) * 0.8 - math.cos(a) * 0.2, -0.25))
    b = bd(T, (math.sin(a), -math.cos(a), 0.15))
    return FA.hand(kit, "R", p, d, b, reach=0.065, palm=0.012)


def page_pinch(kit, T, turn, op):
    """Thumb and index pinching the loose page's lower outer corner as it turns."""
    ang = BM.page_angles(turn, op)[-1]
    a = math.radians(-ang)
    p = bp(T, BM.page_point(turn, op, 0.95, O + 0.03))
    d = bd(T, (-math.cos(a), -math.sin(a), 0.35))
    b = bd(T, (math.sin(a), -math.cos(a), 0.0))
    return FA.hand(kit, "R", p, d, b, reach=0.06, palm=0.01)


def hold_pose(kit, k, T, op, rhand="hold"):
    k["arm.L"] = back_hold(kit, T, "L", 0.78, H * 0.42, op, cover="front")
    k["grip.L"] = "book"
    if rhand == "hold":
        k["arm.R"] = back_hold(kit, T, "R", 0.8, H * 0.38)
        k["grip.R"] = "book"
    return k


def reading_body(k, look=0.0, line=0.0):
    k["head"] = [("X", 17 + line * 6), ("Z", look)]
    k["neck"] = [("X", 9)]
    k["chest"] = [("X", 3)]
    return k


# ------------------------------------------------------------------ taking it off the shelf
OPEN = 168.0


def shelf_read_keys(kit):
    T0 = shelf_T()
    keys = []
    st = FA.stand(kit)
    st["head"] = [("X", -10)]
    keys.append((0, st))
    # reach up toward the book, fingers relaxing open
    k = {"head": [("X", -14), ("Z", 4)], "chest": [("X", -2)]}
    p = bp(T0, (0.03, 0.0, H + 0.06))
    k["arm.R"] = FA.hand(kit, "R", p, bd(T0, (0.9, 0.0, -0.45)), bd(T0, (-0.3, 0.0, 1.0)), reach=0.07, palm=0.03)
    k["grip.R"] = "open"
    keys.append((12, k))
    # the held book takes the shelf book's place just before the finger touches it
    keys.append((SWAP - 1, {"arm.R": top_hook(kit, T0), "grip.R": ("open", "handle", 0.6),
                            "book": {"T": T0, "open": 0.0}}))
    keys.append((SWAP, {"props": ("book",)}))
    keys.append((20, {"grip.R": "handle"}))
    # tilt the top out toward her, pivoting on the bottom front edge
    for f, t in ((24, 0.35), (28, 0.7), (32, 1.0)):
        T = rot_about(T0, (-0.012, 0.0, 0.0), (0, 1, 0), -20.0 * FA.smooth(t))
        keys.append((f, {"arm.R": top_hook(kit, T), "book": {"T": T, "open": 0.0},
                         "head": [("X", -12), ("Z", 2)]}))
    Ttilt = T
    # take it by the spine
    mid = top_hook(kit, Ttilt)
    keys.append((36, {"arm.R": {**spine_grip(kit, Ttilt), "pos": tuple(Vector(mid["pos"]).lerp(Vector(spine_grip(kit, Ttilt)["pos"]), 0.5))},
                      "grip.R": ("handle", "open", 0.7)}))
    keys.append((41, {"arm.R": spine_grip(kit, Ttilt), "grip.R": "book"}))
    # slide it out of the row and down
    out = None
    for f, t in ((44, 0.2), (48, 0.45), (52, 0.7), (56, 0.9), (60, 1.0)):
        e = FA.smooth(t)
        T = Matrix.Translation((0.0, 0.17 * e, -0.06 * e * e)) @ Ttilt
        out = T
        keys.append((f, {"arm.R": spine_grip(kit, T), "book": {"T": T, "open": 0.0},
                         "head": [("X", -6 + 12 * e)], "chest": [("X", 0)]}))
    # bring it round in front of her: spine to her left, front cover facing her
    Tc = read_T(shift=W / 2 + 0.01, phi=38)
    for i, f in enumerate(range(64, 97, 4)):
        t = (i + 1) / 9
        T = blend(out, Tc, t)
        k = {"arm.R": spine_grip(kit, T), "book": {"T": T, "open": 0.0}, "head": [("X", 4 + 12 * t)]}
        if f >= 88:
            # left hand comes up behind the spine side
            k["arm.L"] = back_hold(kit, T, "L", 0.18, H * 0.4)
            k["grip.L"] = ("relaxed", "book", FA.smooth((f - 84) / 12))
        keys.append((f, k))
    # left hand holds the spine side; right hand lets go and takes the cover's edge
    keys.append((100, {"arm.L": back_hold(kit, Tc, "L", 0.18, H * 0.4), "grip.L": "book",
                       "arm.R": cover_pinch(kit, Tc, 0.0), "grip.R": ("book", "pinch", 0.5)}))
    keys.append((106, {"arm.R": cover_pinch(kit, Tc, 4.0), "grip.R": "pinch", "book": {"T": Tc, "open": 4.0}}))
    # swing the cover open; the book slides so the spine ends up in the middle
    Topen = read_T(shift=0.0)
    for i, f in enumerate(range(110, 143, 4)):
        t = (i + 1) / 9
        op = 4.0 + (OPEN - 4.0) * FA.smooth(t)
        T = blend(Tc, Topen, t)
        keys.append((f, {"arm.R": cover_pinch(kit, T, op), "book": {"T": T, "open": op},
                         "arm.L": back_hold(kit, T, "L", 0.18, H * 0.4), "head": [("X", 16)]}))
    # right hand to the right edge, left hand slides over to the left cover
    keys.append((150, {"arm.R": back_hold(kit, Topen, "R", 0.8, H * 0.38), "grip.R": ("pinch", "book", 0.6)}))
    keys.append((156, {"grip.R": "book"}))
    keys.append((166, {"arm.L": back_hold(kit, Topen, "L", 0.78, H * 0.42, OPEN, cover="front"), "grip.L": "book"}))
    k = reading_body({}, 0.0)
    keys.append((176, k))
    return keys


def read_loop_keys(kit, N=300):
    keys = []
    base = FA.stand(kit)
    sways = [(0, 0, 0), (0.004, 0.0, 0.006), (-0.003, 0.002, -0.004), (0, 0, 0)]

    def at(f, sway, extra=None, rhand="hold", turn=0.0, look=0.0, line=0.0):
        T = read_T(sway=sway)
        k = dict(base) if f == 0 else {}
        k["book"] = {"T": T, "open": OPEN, "turn": turn}
        k["props"] = ("book",)
        hold_pose(kit, k, T, OPEN, rhand)
        reading_body(k, look, line)
        if extra:
            k.update(extra)
        return k
    # reading down the left page, then the right, eyes moving line by line
    keys.append((0, at(0, sways[0], look=6)))
    keys.append((30, at(30, sways[1], look=5, line=0.3)))
    keys.append((60, at(60, sways[2], look=6, line=0.7)))
    keys.append((80, at(80, sways[0], look=-5, line=0.0)))
    keys.append((110, at(110, sways[1], look=-6, line=0.5)))
    keys.append((136, at(136, sways[2], look=-5, line=0.9)))
    # turn the page: let go, pinch the corner, carry it over
    T = read_T(sway=sways[0])
    keys.append((146, at(146, sways[0], {"arm.R": page_pinch(kit, T, 0.0, OPEN), "grip.R": ("book", "pinch", 0.5)},
                       rhand="free", look=-3, line=0.4)))
    keys.append((152, at(152, sways[0], {"arm.R": page_pinch(kit, T, 0.0, OPEN), "grip.R": "pinch"},
                       rhand="free", look=-2)))
    for i, f in enumerate(range(155, 192, 3)):
        t = (i + 1) / 13
        keys.append((f, at(f, sways[0], {"arm.R": page_pinch(kit, T, t, OPEN)}, rhand="free", turn=t,
                           look=-2 + 7 * t)))
    keys.append((198, at(198, sways[0], {"grip.R": ("pinch", "book", 0.5)}, rhand="free", turn=1.0, look=5)))
    keys.append((210, at(210, sways[0], turn=1.0, look=6)))
    keys.append((240, at(240, sways[1], turn=1.0, look=5, line=0.2)))
    keys.append((N - 1, at(N - 1, sways[0], turn=1.0, look=6)))
    return keys


def shelf_read(kit):
    kit.action("ShelfRead", shelf_read_keys(kit), length=176)


def read_stand(kit):
    kit.action("ReadStand", read_loop_keys(kit), length=300, loop=True)


IX.ANIMS.update({"ShelfRead": shelf_read, "ReadStand": read_stand})
