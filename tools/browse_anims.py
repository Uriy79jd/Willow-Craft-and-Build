"""Looking out of the window and browsing the bookshelf.

WindowStep / WindowGaze: she settles at the big steel window, rests her left palm flat on the
mullion beside her, shifts her weight onto that leg and looks out: her gaze drifts along the street,
up to the sky and back, she breathes slowly, now and then reaches out to touch the glass with her
right fingertips, and taps her fingers on the frame.

ShelfBrowseStart / ShelfBrowse: at the bookshelf she raises a hand to the spines and runs a fingertip
along them, tilting her head to read the titles printed sideways, taps one she likes, moves to the
shelf above with the other hand, and stops to think with her fingers at her chin.

Keyed in anchor space (she starts at the origin facing -Y, her left is +X).
"""
import math

from mathutils import Vector

import furniture_anims as FA
import interactions as IX
from anim_kit import SIDES

# fingers: index straight, the rest curled, thumb tucked over the middle finger
POINT = {"thumb": (38, 26, 16, -4), "index": (4, 6, 3, -2), "middle": (62, 78, 40, 0),
         "ring": (66, 82, 42, 3), "pinky": (70, 84, 44, 6)}
# palm flat on a surface, fingers lightly spread
PALM = {"thumb": (6, 4, 2, -14), "index": (4, 6, 3, -6), "middle": (4, 6, 3, 0),
        "ring": (5, 7, 4, 5), "pinky": (6, 8, 5, 10)}
TAP = {"thumb": (6, 4, 2, -14), "index": (28, 30, 14, -6), "middle": (8, 10, 5, 0),
       "ring": (24, 26, 12, 5), "pinky": (8, 10, 6, 10)}


def wave(f, period, phase=0.0):
    return math.sin((f / period + phase) * 2 * math.pi)


def env(f, a, b, ramp=12):
    """0 outside [a, b], 1 inside, eased over `ramp` frames at each end."""
    return FA.smooth((f - a) / ramp) * FA.smooth((b - f) / ramp)


# ============================================================== window
W = IX.WINDOW_ANCHOR
MULLION = W.to_local(IX.WINDOW_MULLION)            # inner face of the steel bar beside her
GLASS_X = W.to_local((IX.WINDOW_GLASS_X, 0.0, 0.0))[1]   # local y of the glass plane
HAND_L = Vector((MULLION[0] - 0.012, MULLION[1] + 0.018, 1.30))
C_W = (0.045, 0.0)                                    # her weight over the left leg


def win_left(kit, f=None, tap=0.0):
    """Left palm flat on the mullion, fingers up and a little toward the glass."""
    p = HAND_L + Vector((0, 0, 0.004 * tap))
    return FA.hand(kit, "L", p, (0.05, -0.25, 1.0), (0.15, 1.0, 0.1), reach=0.07, palm=0.012,
                   pole=(0.8, 0.4, -0.5))


def win_body(kit, f, k, w=1.0):
    breath = wave(f, 120)
    c = (C_W[0] * w, C_W[1])
    k["hips"] = FA.hips_off(c, FA.REST_HIP.z - 0.016 - 0.004 * w, 0.0)
    k["@hips"] = [("Y", 3.5 * w), ("Z", -4 * w)]
    k["spine"] = [("X", 3 * w), ("Y", -2 * w)]
    k["chest"] = [("X", 2 * w + 1.2 * breath), ("Y", -1.5 * w)]
    k["leg.L"] = FA.foot_at("L", (0, 0), 0.0)
    # the free leg relaxes: knee forward, foot a little out and turned
    k["leg.R"] = FA.foot_at("R", (0.0, -0.03 * w), -8 * w, splay=4 + 8 * w)
    k["shoulder.L"] = [("Z", 4 * w)]
    return k


def window_step(kit):
    keys = []
    st = FA.stand(kit)
    keys.append((0, st))
    k = win_body(kit, 0, {}, 0.5)
    k["arm.L"] = FA.hand(kit, "L", HAND_L + Vector((-0.03, 0.06, -0.05)), (0.1, -0.4, 1.0), (0.2, 1.0, 0.1),
                         reach=0.07, palm=0.012, pole=(0.8, 0.4, -0.5))
    k["grip.L"] = ("relaxed", "open", 0.6)
    k["head"] = [("X", -4), ("Z", 6)]
    keys.append((18, k))
    k = win_body(kit, 0, {})
    k["arm.L"] = win_left(kit)
    k["grip.L"] = PALM
    k["arm.R"] = FA.arms_hang(kit, k["hips"], 0.0)["arm.R"]
    k["head"] = gaze_head(0)
    keys.append((36, k))
    kit.action("WindowStep", keys, length=36)


def gaze_head(f):
    """Where she looks: slowly along the street, up to the sky, back."""
    turn = 16 * wave(f, 360, 0.0) + 5 * wave(f, 90, 0.3)
    up = -6 - 9 * env(f, 170, 250, 30) + 2 * wave(f, 120, 0.25)
    tilt = 4 + 3 * wave(f, 180, 0.6)
    return [("X", up), ("Z", turn), ("Y", tilt)]


def window_gaze(kit):
    L = 360
    keys = []
    for f in range(0, L + 1, 6):
        k = FA.base_pose()
        win_body(kit, f, k)
        # left fingers drum on the frame now and then
        tap = env(f, 280, 340, 6) * max(0.0, wave(f, 15))
        k["arm.L"] = win_left(kit, f, tap)
        k["grip.L"] = PALM if tap < 0.3 else TAP
        # right hand: at her side, then reaches up to touch the glass where she is looking
        touch = env(f, 90, 160, 22)
        hang = FA.arms_hang(kit, k["hips"], 0.0)["arm.R"]
        if touch > 0.02:
            gl = Vector((-0.10, GLASS_X + 0.035, 1.28))
            rest = Vector((-0.19, -0.05, 0.82))
            p = rest.lerp(gl, touch)
            k["arm.R"] = FA.hand(kit, "R", p, (-0.05, -1.0, 0.45 + 0.3 * touch), (-0.2, 0.3, 1.0),
                                 reach=0.06, palm=0.012, pole=(-0.8, 0.3, -0.5))
            k["grip.R"] = POINT if touch > 0.6 else "relaxed"
        else:
            k["arm.R"] = hang
            k["grip.R"] = "relaxed"
        k["head"] = gaze_head(f)
        if touch > 0.02:     # she looks at where her finger meets the glass
            k["head"] = [("X", -4 * touch - 6 * (1 - touch)), ("Z", -10 * touch), ("Y", 4)]
        k["neck"] = [("X", -2)]
        keys.append((f, k))
    kit.action("WindowGaze", keys, length=L, loop=True)


# ============================================================== bookshelf
S = IX.BROWSE_ANCHOR
SPINE = IX.SHELF_SPINE_X           # world x of the spines' faces
ROWS = IX.SHELF_ROWS               # world z of the middle of each row of spines


def spine(y, z, out=0.0):
    q = S.to_local((SPINE + out, y, z))
    return Vector(q)


def trace(kit, s, y, z, lift=0.0, d_up=0.25):
    """Fingertip on the spine at world (spine face, y, z); lift pulls it back off the spine."""
    p = spine(y, z, 0.075 + lift)          # the index finger is about 7 cm past the grip point
    sg = 1 if s == "L" else -1
    return FA.hand(kit, s, p, (sg * 0.25, -1.0, d_up + 0.35), (sg * 0.55, 0.25, 1.0), reach=0.06, palm=0.012,
                   pole=(sg * 0.8, 0.3, -0.5))


def look_at(p, tilt=0.0):
    """Head angles to look at local point p from about eye height."""
    eye = Vector((0.0, -0.02, 1.55))
    v = Vector(p) - eye
    turn = math.degrees(math.atan2(v.x, -v.y))
    down = math.degrees(math.atan2(-v.z, math.hypot(v.x, v.y)))
    return [("X", down * 0.6), ("Z", turn * 0.65), ("Y", tilt)]


def shelf_body(k, c=(0.0, 0.0), lean=0.0, th=0.0):
    k["hips"] = FA.hips_off(c, FA.REST_HIP.z - 0.014 - 0.03 * lean, th)
    k["@hips"] = [("Z", th), ("X", 8 * lean)]
    k["spine"] = [("X", 6 * lean), ("Z", th * 0.4)]
    k["chest"] = [("X", 4 * lean), ("Z", th * 0.3)]
    k["leg.L"] = FA.foot_at("L", (0, 0), 0.0)
    k["leg.R"] = FA.foot_at("R", (0, 0), 0.0)
    return k


Y_R0, Y_R1 = 1.15, 1.38        # right hand runs along the eye-level row (to her right)
Y_L0, Y_L1 = 0.78, 0.48        # then the left hand, same row, to her left


def browse_start(kit):
    keys = [(0, FA.stand(kit))]
    k = shelf_body(FA.base_pose(), c=(-0.03, 0.0), th=-6)
    k.update({"arm.L": FA.arms_hang(kit, k["hips"], -6)["arm.L"], "arm.R": trace(kit, "R", Y_R0, ROWS[3], 0.05)})
    k["grip.R"] = ("relaxed", "relaxed", 0)
    k["head"] = look_at(spine(Y_R0, ROWS[3]))
    keys.append((16, k))
    k = dict(k)
    k["arm.R"] = trace(kit, "R", Y_R0, ROWS[3])
    k["grip.R"] = POINT
    keys.append((28, k))
    kit.action("ShelfBrowseStart", keys, length=28)


def shelf_browse(kit):
    L = 480
    keys = []
    for f in range(0, L + 1, 4):
        k = FA.base_pose()
        # 0-150: right fingertip slides along the eye-level row, stops twice to read
        # 150-200: taps the spine she likes twice
        # 200-240: hand back down, the left hand comes up to the row above
        # 240-360: left fingertip slides along the same row to her left, head tilted to read
        # 360-440: fingers to her chin, thinking; 440-480: right hand back to the start
        a = FA.smooth(min(1.0, f / 150.0))
        a = a + 0.04 * math.sin(f / 150.0 * 3 * math.pi) * (f < 150)   # little stops along the way
        yR = Y_R0 + (Y_R1 - Y_R0) * min(1.0, max(0.0, a))
        b = FA.smooth((f - 240) / 120.0)
        yL = Y_L0 + (Y_L1 - Y_L0) * b
        th = -6 + 12 * FA.smooth((f - 200) / 60.0) - 12 * FA.smooth((f - 440) / 40.0)
        shelf_body(k, c=(-0.03 + 0.06 * FA.smooth((f - 200) / 60.0) - 0.06 * FA.smooth((f - 440) / 40.0), 0.0),
                   th=th, lean=0.05 * env(f, 0, 200, 20))
        hips = k["hips"]
        hangL = FA.arms_hang(kit, hips, th)["arm.L"]
        hangR = FA.arms_hang(kit, hips, th)["arm.R"]
        # right hand
        if f < 200 or f >= 440:
            if f >= 440:
                yR, rise = Y_R0, FA.smooth((f - 440) / 40.0)
            else:
                rise = 1.0 - FA.smooth((f - 188) / 12.0)
            tapR = env(f, 160, 196, 4) * max(0.0, wave(f, 12))
            if rise > 0.95:
                k["arm.R"] = trace(kit, "R", yR, ROWS[3], 0.025 * tapR)
                k["grip.R"] = POINT
            else:
                k["arm.R"] = trace(kit, "R", yR, ROWS[3] - 0.25 * (1 - rise), 0.18 * (1 - rise))
                k["grip.R"] = "relaxed"
            if rise < 0.05:
                k["arm.R"] = hangR
        else:
            k["arm.R"] = hangR
            k["grip.R"] = "relaxed"
        # left hand
        upL = env(f, 205, 362, 28)
        chin = env(f, 362, 440, 18)
        if upL > 0.02:
            if upL > 0.9:
                k["arm.L"] = trace(kit, "L", yL, ROWS[3], d_up=0.4)
                k["grip.L"] = POINT
            else:
                k["arm.L"] = trace(kit, "L", yL, ROWS[3] - 0.3 * (1 - upL), 0.2 * (1 - upL), d_up=0.4)
                k["grip.L"] = "relaxed"
        elif chin > 0.02:
            # knuckles under her chin, elbow down: thinking about which one to read
            p = Vector((0.035, -0.115, 1.43)).lerp(Vector((0.17, -0.02, 0.9)), 1 - chin)
            k["arm.L"] = FA.hand(kit, "L", p, (-0.5, -0.3, 0.8), (0.2, -0.9, 0.2), reach=0.05, palm=0.012,
                                 pole=(0.6, 0.2, -1.0))
            k["grip.L"] = ("relaxed", "fist", 0.5)
        else:
            k["arm.L"] = hangL
            k["grip.L"] = "relaxed"
        # head: follows the fingertip, tilted to read sideways titles
        if f < 200 or f >= 440:
            k["head"] = look_at(spine(yR, ROWS[3]), tilt=-14 * env(f, 30, 190, 20))
        elif chin > 0.02:
            k["head"] = [("X", 6), ("Z", 4 * wave(f, 80)), ("Y", 6)]
        else:
            k["head"] = look_at(spine(yL, ROWS[3]), tilt=14 * env(f, 250, 360, 20))
        k["neck"] = [("X", 2)]
        keys.append((f, k))
    kit.action("ShelfBrowse", keys, length=L, loop=True)


IX.ANIMS.update({"WindowStep": window_step, "WindowGaze": window_gaze,
                 "ShelfBrowseStart": browse_start, "ShelfBrowse": shelf_browse})
