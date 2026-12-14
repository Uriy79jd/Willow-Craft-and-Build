"""A detailed enamel watering can, shared by the room (standing by the plant) and the rig (in her hands).

Can frame: origin at the middle of the base, Z up, the spout points along +X, the top handle runs
over the opening from back (-X) to front, the loop handle sits at the back.
Pure geometry helpers on blender_kit.Builder; textures are drawn with PIL (hand-drawn look).
"""
import math
import os
import random

R = 0.082            # body radius (front/back)
RY = 0.070           # body radius (side to side): a slightly oval can
HB = 0.215           # body height
TOP_GRIP = (0.0, 0.0, 0.318)       # where the top handle is held (carrying)
BACK_GRIP = (-0.128, 0.0, 0.205)   # top of the back loop handle (pouring hand)
SPOUT_BASE = (0.074, 0.0, 0.040)
SPOUT_TIP = (0.318, 0.0, 0.262)
ROSE_C = (0.330, 0.0, 0.272)       # centre of the rose's face
ROSE_N = (0.80, 0.0, 0.60)         # direction the rose faces (water leaves along this)

BODY_PROFILE = [(0.0, 0.0), (0.074, 0.0), (0.079, 0.004), (0.080, 0.012), (0.082, 0.05), (0.082, 0.17),
                (0.080, 0.196), (0.074, 0.208), (0.064, 0.215)]


def make_textures(tex_dir, force=False):
    from PIL import Image, ImageDraw, ImageFilter
    p = os.path.join(tex_dir, "can_enamel.png")
    if os.path.exists(p) and not force:
        return
    rnd = random.Random(7)
    W = 512
    im = Image.new("RGB", (W, W), (122, 158, 132))
    d = ImageDraw.Draw(im)
    # soft painted variation
    for _ in range(260):
        x, y = rnd.randrange(W), rnd.randrange(W)
        r = rnd.randrange(10, 40)
        c = rnd.choice([(128, 165, 138), (115, 150, 126), (132, 168, 140), (118, 152, 128)])
        d.ellipse((x - r, y - r // 2, x + r, y + r // 2), fill=c)
    im = im.filter(ImageFilter.GaussianBlur(5))
    d = ImageDraw.Draw(im)
    # hand-drawn hatching: short slanted pencil strokes in a darker green
    for _ in range(900):
        x, y = rnd.randrange(W), rnd.randrange(W)
        l = rnd.randrange(6, 16)
        d.line((x, y, x + l * 0.35, y + l), fill=(98, 130, 106), width=1)
    # a few chips in the enamel showing dark metal with a pale rim
    for _ in range(14):
        x, y = rnd.randrange(W), rnd.randrange(W)
        r = rnd.randrange(2, 6)
        d.ellipse((x - r - 1, y - r - 1, x + r + 1, y + r + 1), fill=(214, 222, 205))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(62, 62, 60))
    im.save(p)
    # the cream band with a painted vine of leaves and dots
    b = Image.new("RGB", (1024, 128), (236, 226, 198))
    d = ImageDraw.Draw(b)
    for _ in range(500):
        x, y = rnd.randrange(1024), rnd.randrange(128)
        d.point((x, y), fill=(226, 214, 184))
    d.line((0, 10, 1024, 10), fill=(70, 58, 46), width=3)
    d.line((0, 118, 1024, 118), fill=(70, 58, 46), width=3)
    pts = [(x, 64 + 14 * math.sin(x / 1024 * 2 * math.pi * 6)) for x in range(0, 1025, 8)]
    d.line(pts, fill=(86, 112, 74), width=4)
    for k in range(24):
        x = k * 1024 / 24 + 20
        y = 64 + 14 * math.sin(x / 1024 * 2 * math.pi * 6)
        up = -1 if k % 2 else 1
        cx, cy = x + 10, y + up * 18
        d.ellipse((cx - 13, cy - 7, cx + 13, cy + 7), fill=(104, 140, 86), outline=(56, 70, 44), width=2)
        d.line((cx - 10, cy, cx + 10, cy), fill=(70, 96, 60), width=1)
        if k % 3 == 0:
            fx, fy = x - 14, 64 - up * 26
            for a in range(5):
                ang = a * 2 * math.pi / 5
                px, py = fx + 7 * math.cos(ang), fy + 7 * math.sin(ang)
                d.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(222, 140, 112), outline=(120, 64, 50))
            d.ellipse((fx - 3, fy - 3, fx + 3, fy + 3), fill=(232, 196, 92))
    b.save(os.path.join(tex_dir, "can_band.png"))
    # water: pale blue with white streaks (alpha for the edges)
    w = Image.new("RGBA", (128, 256), (170, 214, 236, 220))
    d = ImageDraw.Draw(w)
    for k in range(6):
        x = 12 + k * 20 + rnd.randrange(-4, 4)
        d.line((x, 0, x + rnd.randrange(-6, 6), 256), fill=(240, 250, 255, 240), width=3)
    w.save(os.path.join(tex_dir, "can_water.png"))


def materials(mat, tex_dir):
    return {"enamel": mat("CanEnamel", "#ffffff", 0.5, tex=os.path.join(tex_dir, "can_enamel.png")),
            "band": mat("CanBand", "#ffffff", 0.6, tex=os.path.join(tex_dir, "can_band.png")),
            "rim": mat("CanRim", "#b9bdb6", 0.35, 0.6),
            "inside": mat("CanInside", "#3e4744", 0.8),
            "brass": mat("CanBrass", "#c9a24a", 0.3, 0.8),
            "rose": mat("CanRose", "#8a6c2c", 0.4, 0.6),
            "rivet": mat("CanRivet", "#8f948c", 0.4, 0.7),
            "water": mat("CanWater", "#ffffff", 0.1, tex=os.path.join(tex_dir, "can_water.png"), double=True),
            "wet": mat("CanWaterIn", "#6f97a8", 0.1)}


def geometry(b, C, M, group=None, water_group=None, with_water=True):
    """Adds the can to Builder b. M: 4x4 Matrix from can frame to the builder's space."""
    from mathutils import Matrix, Vector

    def P(p):
        return M @ Vector(p)

    rot3 = M.to_3x3()
    sx = Matrix.Diagonal((1.0, RY / R, 1.0, 1.0))
    b.cur_group = group

    def lathe(c, prof, m, seg=28, **kw):
        # lathes built in can frame (oval body), then moved by M
        tmp = M @ Matrix.Translation(Vector(c)) @ sx
        b.lathe((0, 0, 0), prof, m, seg=seg, rot=tmp, **kw)

    # body: enamel walls, rolled foot ring, shoulder and an open top with a rolled rim
    lathe((0, 0, 0), BODY_PROFILE, C["enamel"])
    lathe((0, 0, 0), [(0.083, 0.0), (0.085, 0.004), (0.085, 0.012), (0.082, 0.016)], C["rim"], close_bottom=False)
    lathe((0, 0, 0), [(0.0835, 0.088), (0.0835, 0.132)], C["band"], close_bottom=False)
    lathe((0, 0, 0), [(0.0838, 0.086), (0.0842, 0.088), (0.0842, 0.090)], C["rim"], close_bottom=False)
    lathe((0, 0, 0), [(0.0838, 0.130), (0.0842, 0.132), (0.0842, 0.134)], C["rim"], close_bottom=False)
    # the open top: rolled rim and the dark inside with a little water in it
    lathe((0, 0, 0), [(0.064, 0.215), (0.068, 0.219), (0.066, 0.224), (0.060, 0.221), (0.058, 0.214)],
          C["rim"], close_bottom=False)
    lathe((0, 0, 0), [(0.058, 0.214), (0.058, 0.150)], C["inside"], close_bottom=False)
    lathe((0, 0, 0), [(0.0585, 0.152)], C["wet"], close_bottom=True)
    # rivets along the side seam at the back
    for z in (0.03, 0.07, 0.11, 0.15, 0.19):
        b.sphere(P((-0.0825, 0.0, z)), (0.0035, 0.0035, 0.0035), C["rivet"], seg=8, rings=5)
    # spout: tapering tube from low on the front up to the rose, with a strap brace to the body
    sb, st = Vector(SPOUT_BASE), Vector(SPOUT_TIP)
    pts = [sb + (st - sb) * t + Vector((0, 0, 0.012 * math.sin(math.pi * t))) for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    b.tube([P(p) for p in pts], 0.0155, C["enamel"], seg=12, r_end=0.0085)
    b.lathe((0, 0, 0), [(0.0215, 0.0), (0.0215, 0.012), (0.017, 0.016)], C["rim"], seg=14,
            rot=M @ Matrix.Translation(sb) @ Vector((1, 0, 0.9)).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4())
    b.tube([P((0.083, 0.0, 0.17)), P((0.12, 0.0, 0.165)), P((0.19, 0.0, 0.142))], 0.004, C["rim"], seg=6)
    # the rose: a brass cone with a domed, pierced face
    n = Vector(ROSE_N).normalized()
    q = n.to_track_quat("Z", "Y").to_matrix().to_4x4()
    base = Vector(ROSE_C) - n * 0.022
    b.lathe((0, 0, 0), [(0.010, 0.0), (0.012, 0.004), (0.026, 0.020), (0.028, 0.023)], C["brass"], seg=18,
            rot=M @ Matrix.Translation(base) @ q, close_bottom=False)
    b.lathe((0, 0, 0), [(0.028, 0.0), (0.020, 0.004), (0.0, 0.006)], C["rose"], seg=18,
            rot=M @ Matrix.Translation(base + n * 0.023) @ q, close_bottom=False)
    # the holes: small dark dots in rings on the face
    for ring, cnt in ((0.0, 1), (0.008, 6), (0.016, 11), (0.023, 16)):
        for k in range(cnt):
            a = 2 * math.pi * k / cnt
            lp = Vector((ring * math.cos(a), ring * math.sin(a), 0.0))
            wp = base + n * (0.023 + 0.006 * (1 - (ring / 0.028) ** 2) + 0.0005) + (q.to_3x3() @ lp)
            b.sphere(P(wp), (0.0018, 0.0018, 0.0018), C["inside"], seg=6, rings=4)
    # top handle: a flat strap arching over the opening, riveted at both ends
    hp = [(-0.060, 0.0, 0.205), (-0.055, 0.0, 0.262), (-0.030, 0.0, 0.304), (0.0, 0.0, 0.318),
          (0.030, 0.0, 0.304), (0.055, 0.0, 0.262), (0.060, 0.0, 0.205)]
    b.tube([P(p) for p in hp], 0.0085, C["enamel"], seg=10, squash=(1.6, 0.6))
    for x in (-0.06, 0.06):
        b.sphere(P((x, 0.0, 0.205)), (0.006, 0.006, 0.004), C["rivet"], seg=8, rings=5)
    # back loop handle
    bh = [(-0.081, 0.0, 0.06), (-0.110, 0.0, 0.075), (-0.130, 0.0, 0.130), (-0.130, 0.0, 0.185),
          (-0.112, 0.0, 0.208), (-0.081, 0.0, 0.200)]
    b.tube([P(p) for p in bh], 0.0085, C["enamel"], seg=10, squash=(0.7, 1.4))
    b.cur_group = None
    if not with_water:
        return
    # the stream: a fan of falling ribbons from the rose, bending down under gravity when tilted to
    # the pouring angle (POUR_TILT, about the can's Y axis), and droplets beside them
    b.cur_group = water_group
    Rt = Matrix.Rotation(math.radians(-POUR_TILT), 4, "Y")          # pour pose -> can frame
    tip = Rt.inverted() @ (Vector(ROSE_C) + n * 0.008)               # rose in the tilted pose
    v0 = (Rt.inverted().to_3x3() @ n) * STREAM_V
    rnd = random.Random(3)
    for k in range(9):
        a = 2 * math.pi * k / 9
        off = Vector((0, 0.012 * math.cos(a), 0.012 * math.sin(a)))
        v = v0 + Vector((rnd.uniform(-0.08, 0.08), off.y * 8, rnd.uniform(-0.05, 0.05)))
        pts = []
        for i in range(12):
            t = i * 0.022
            p = tip + off + v * t + Vector((0, 0, -4.9 * t * t))
            pts.append(P(Rt @ p))
        b.tube(pts, 0.0022, C["water"], seg=5, r_end=0.0012)
        for i in range(2):
            t = 0.08 + 0.08 * i + rnd.uniform(0, 0.04)
            p = tip + off * 1.6 + v * t + Vector((0, 0, -4.9 * t * t))
            b.sphere(P(Rt @ p), (0.0028, 0.0028, 0.0042), C["water"], seg=6, rings=4)
    b.cur_group = None


POUR_TILT = 55.0     # degrees the can tips forward (spout down) while pouring
STREAM_V = 0.7      # m/s the water leaves the rose


def stream_land(T, z_soil):
    """Where the middle of the stream reaches height z_soil, for a can placed by T (4x4, can frame ->
    space) and already tipped. Mirrors the stream geometry above."""
    from mathutils import Vector
    n = Vector(ROSE_N).normalized()
    tip = T @ (Vector(ROSE_C) + n * 0.008)
    v = (T.to_3x3() @ n) * STREAM_V
    t = 0.0
    for _ in range(400):
        p = tip + v * t + Vector((0, 0, -4.9 * t * t))
        if p.z <= z_soil:
            return p
        t += 0.002
    return p
