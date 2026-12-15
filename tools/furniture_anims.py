"""Juniper's furniture interactions, part two: the sofa, the desk chair, the bookshelf, the plant,
the record player and the window. Keyed in anchor space like interaction_anims.py.

Conventions (anchor space): she starts at the origin facing -Y. A body yaw 'th' (degrees, CCW from
above) turns that facing; forward is (sin th, -cos th), her left is (cos th, sin th).
"""
import math

from mathutils import Matrix, Vector

import interactions as IX
import juniper_anims as JA
from anim_kit import SIDES

REST_HIP = Vector((0.0, -0.019, 0.899))
ANK = JA.ANK_Z
SX = JA.STAND_X


# ------------------------------------------------------------------ small helpers
def fwd(th):
    r = math.radians(th)
    return Vector((math.sin(r), -math.cos(r), 0.0))


def left(th):
    r = math.radians(th)
    return Vector((math.cos(r), math.sin(r), 0.0))


def rotz(v, th):
    r = math.radians(th)
    c, s = math.cos(r), math.sin(r)
    v = Vector(v)
    return Vector((c * v.x - s * v.y, s * v.x + c * v.y, v.z))


def lerp(a, b, t):
    return a + (b - a) * t


def lerpv(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def hips_off(c, z, th=0.0, back=0.0):
    """Offset of the hips bone for a hips head at planar point c (+back along her rear), height z."""
    h = Vector((c[0], c[1], 0.0)) + rotz((0, -0.019, 0), th) - fwd(th) * back
    return (h.x - REST_HIP.x, h.y - REST_HIP.y, z - REST_HIP.z)


def foot_at(s, c, th, spread=SX, ahead=0.02, splay=4.0, lift=0.0, pitch=0.0):
    sg = 1 if s == "L" else -1
    p = Vector((c[0], c[1], 0.0)) + left(th) * (sg * spread) + fwd(th) * ahead
    rot = [("X", pitch), ("Z", th - sg * splay)] if pitch else [("Z", th - sg * splay)]
    return {"pos": (p.x, p.y, ANK + lift), "rot": rot}


def arms_hang(kit, off, th, swing_l=0.0, swing_r=0.0, out=0.0, bend=0.965):
    """JA.relaxed_arms turned to the body yaw."""
    spec = {}
    for s in SIDES:
        sg = 1 if s == "L" else -1
        sw = swing_l if s == "L" else swing_r
        d = rotz(Vector((sg * (0.06 + out), -0.02 - sw, -1.0)).normalized(), th)
        fingers = rotz((sg * 0.05, -0.12 - sw * 0.6, -1.0), th)
        back = rotz((sg * 1.0, 0.25, 0.0), th)
        spec[f"arm.{s}"] = {"hang": (tuple(d), bend), "q": kit.hand_q(s, fingers, back),
                            "pole_off": tuple(rotz((sg * 0.12, 0.6, -0.25), th))}
    return spec


def hand(kit, s, p, d, b, reach=0.075, palm=0.02, pole=None):
    return kit.grab(s, tuple(p), tuple(d), tuple(b), reach=reach, palm=palm, pole=pole)


def base_pose():
    return {"@hips": [], "spine": [], "chest": [], "neck": [], "head": [], "shoulder.L": [], "shoulder.R": [],
            "grip.L": "relaxed", "grip.R": "relaxed", "props": (), "toe.L": [], "toe.R": [],
            "hand.L": [], "hand.R": []}


def stand(kit, c=(0, 0), th=0.0, drop=0.012):
    k = base_pose()
    off = hips_off(c, REST_HIP.z - drop, th)
    k["hips"] = off
    k["@hips"] = [("Z", th)] if th else []
    k["leg.L"] = foot_at("L", c, th)
    k["leg.R"] = foot_at("R", c, th)
    k.update(arms_hang(kit, off, th))
    return k


def walk_steps(kit, keys, f0, f1, c0, th0, c1, th1, first="R", n=None, feet=None, arms=True,
               spread=SX, extra=None):
    """Short shuffling steps from (c0, th0) to (c1, th1). Each step lifts one foot and plants it in
    its place for the next stance; the hips glide along. Returns the foot specs at the end."""
    c0, c1 = Vector((c0[0], c0[1], 0)), Vector((c1[0], c1[1], 0))
    dist = (c1 - c0).length
    turn = abs(th1 - th0)
    if n is None:
        n = max(2, int(math.ceil(max(dist / 0.24, turn / 60.0))) + 1)
    feet = dict(feet or {"L": foot_at("L", c0, th0, spread), "R": foot_at("R", c0, th0, spread)})
    order = [first, "L" if first == "R" else "R"]
    dur = (f1 - f0) / n

    def body(t):
        e = smooth(t)
        return c0.lerp(c1, e), lerp(th0, th1, e)
    for i in range(n):
        s = order[i % 2]
        ta, tb = i / n, (i + 1) / n
        fa, fb = f0 + dur * i, f0 + dur * (i + 1)
        cb, thb = body(min(1.0, tb + 0.5 / n))
        if i >= n - 2:
            cb, thb = c1, th1
        target = foot_at(s, cb, thb, spread)
        start = feet[s]
        mid_p = lerpv(start["pos"], target["pos"], 0.5)
        mid = {"pos": (mid_p.x, mid_p.y, ANK + 0.055), "rot": [("X", 12)] + target["rot"]}
        for fr, t in ((fa, ta), (fa + dur * 0.5, (ta + tb) / 2), (fb, tb)):
            cc, tt = body(t)
            # weight goes onto the standing foot: hips lean toward it
            stand_s = "R" if s == "L" else "L"
            sgs = 1 if stand_s == "L" else -1
            lean = math.sin(math.pi * (fr - fa) / max(dur, 1e-6)) * 0.018
            cc = cc + left(tt) * (sgs * lean)
            off = hips_off(cc, REST_HIP.z - 0.016 - 0.006 * math.sin(math.pi * (fr - fa) / dur), tt)
            k = {"hips": off, "@hips": [("Z", tt)]}
            if fr == fa:
                k[f"leg.{s}"] = start
                k[f"toe.{s}"] = []
            elif fr == fb:
                k[f"leg.{s}"] = target
                k[f"toe.{s}"] = []
            else:
                k[f"leg.{s}"] = mid
                k[f"toe.{s}"] = [("X", -10)]
            if arms:
                sw = 0.08 * math.sin(math.pi * (fr - fa) / max(dur, 1e-6)) * (1 if s == "L" else -1)
                k.update(arms_hang(kit, off, tt, swing_l=-sw, swing_r=sw))
            if extra:
                k.update(extra(fr, cc, tt))
            keys.append((int(round(fr)), k))
        feet[s] = target
    return feet


# ================================================================== sofa
SA = IX.SOFA_ANCHOR


def sofa_local(p):
    return Vector(SA.to_local(p))


SOFA_TURN_C = sofa_local((-1.95, -0.75))         # standing with her back to the seat
SOFA_HIP = sofa_local((IX.SOFA_HIPS[0], IX.SOFA_HIPS[1], 0.0))
SIT_Z = IX.SOFA_SEAT_Z + 0.065
SOFA_FEET = {"L": {"pos": (-0.105, -0.205, ANK), "rot": [("Z", 186)]},
             "R": {"pos": (0.105, -0.195, ANK), "rot": [("Z", 174)]}}


def sofa_seated(kit, breath=0.0, look=0.0, lean_back=1.0, r_hand="thigh"):
    """Sat back on the sofa, hands resting on her thighs (anchor space, she faces +Y)."""
    k = base_pose()
    k["hips"] = hips_off((SOFA_HIP.x, SOFA_HIP.y), SIT_Z, 180)
    k["@hips"] = [("X", -16 * lean_back), ("Z", 180)]
    k["spine"] = [("X", 4 + 1.0 * breath)]
    k["chest"] = [("X", 6 - 1.5 * breath)]
    k["neck"] = [("X", 6)]
    k["head"] = [("X", 4), ("Z", look)]
    k["leg.L"] = dict(SOFA_FEET["L"], pole=(-0.15, 0.6, 0.9))
    k["leg.R"] = dict(SOFA_FEET["R"], pole=(0.15, 0.6, 0.9))
    z = 0.665 + 0.004 * breath
    k["arm.L"] = hand(kit, "L", (-0.125, -0.56, z), (0.2, 0.9, -0.35), (0, 0, 1), palm=0.016,
                      pole=(-0.55, -0.95, 0.7))
    if r_hand == "seat":
        k["arm.R"] = hand(kit, "R", (0.30, -0.60, IX.SOFA_SEAT_Z), (0.2, 1, -0.2), (0, 0, 1), palm=0.014,
                          pole=(0.6, -0.9, 0.9))
    else:
        k["arm.R"] = hand(kit, "R", (0.125, -0.56, z), (-0.2, 0.9, -0.35), (0, 0, 1), palm=0.016,
                          pole=(0.55, -0.95, 0.7))
    k["grip.L"] = k["grip.R"] = "relaxed"
    return k


def sofa_sit_keys(kit):
    keys = [(0, stand(kit))]
    # --- turn round on the spot, a little closer to the seat
    feet = walk_steps(kit, keys, 2, 30, (0, 0), 0.0, (SOFA_TURN_C.x, SOFA_TURN_C.y), 180.0, first="L", n=3)
    # a glance over her shoulder at the seat
    keys.append((30, {"head": [("Z", -25), ("X", 10)], "neck": [("Z", -10)]}))
    # --- reach back with both hands and lower herself
    seat_z = IX.SOFA_SEAT_Z
    hl = lambda y: hand(kit, "L", (-0.26, y, seat_z + 0.01), (-0.2, -1, -0.3), (0, 0, 1), palm=0.012,
                        pole=(-0.6, 0.3, 0.9))
    hr = lambda y: hand(kit, "R", (0.26, y, seat_z + 0.01), (0.2, -1, -0.3), (0, 0, 1), palm=0.012,
                        pole=(0.6, 0.3, 0.9))
    c = (SOFA_TURN_C.x, SOFA_TURN_C.y)
    keys.append((36, {"hips": hips_off(c, REST_HIP.z - 0.09, 180, back=0.06), "@hips": [("X", 18), ("Z", 180)],
                      "spine": [("X", 8)], "chest": [("X", 4)], "head": [("Z", -10), ("X", 4)], "neck": [],
                      "arm.L": hand(kit, "L", (-0.24, -0.30, 0.62), (-0.1, -1, -0.6), (0, 0, 1), palm=0.014,
                                    pole=(-0.6, 0.4, 0.9)),
                      "arm.R": hand(kit, "R", (0.24, -0.30, 0.62), (0.1, -1, -0.6), (0, 0, 1), palm=0.014,
                                    pole=(0.6, 0.4, 0.9)),
                      "grip.L": "open", "grip.R": "open"}))
    keys.append((42, {"hips": hips_off(c, 0.70, 180, back=0.28), "@hips": [("X", 32), ("Z", 180)],
                      "spine": [("X", 12)], "chest": [("X", 6)], "head": [("Z", 0), ("X", -14)],
                      "arm.L": hl(-0.40), "arm.R": hr(-0.40), "grip.L": "flat", "grip.R": "flat"}))
    keys.append((48, {"hips": hips_off((SOFA_HIP.x, SOFA_HIP.y), SIT_Z + 0.01, 180, back=-0.02),
                      "@hips": [("X", 22), ("Z", 180)], "spine": [("X", 10)], "chest": [("X", 4)],
                      "head": [("X", -8)], "arm.L": hl(-0.46), "arm.R": hr(-0.46),
                      "leg.L": dict(feet["L"], pole=(-0.15, 0.6, 0.9)), "leg.R": dict(feet["R"], pole=(0.15, 0.6, 0.9))}))
    # --- settle back into the cushions, hands come to her lap, feet slide out a touch
    keys.append((54, {"hips": hips_off((SOFA_HIP.x, SOFA_HIP.y), SIT_Z, 180), "@hips": [("X", 4), ("Z", 180)],
                      "spine": [("X", 2)], "chest": [("X", 2)], "head": [("X", 0)]}))
    end = sofa_seated(kit)
    keys.append((64, end))
    keys.append((72, end))
    return keys


def sofa_sit_down(kit):
    kit.action("SofaSitDown", sofa_sit_keys(kit), length=72)


def sofa_sit(kit):
    keys = []
    N = 360
    plan = [(0, 0.0, "thigh"), (60, 0.0, "thigh"), (100, -14.0, "thigh"), (150, -14.0, "seat"),
            (210, 8.0, "seat"), (260, 8.0, "thigh"), (300, 0.0, "thigh"), (360, 0.0, "thigh")]
    for f, look, rh in plan:
        b = math.sin(f / 90 * 2 * math.pi)
        keys.append((f, sofa_seated(kit, b, look, r_hand=rh)))
    # breathing between the plan keys
    for f in range(30, N, 30):
        if any(abs(f - p[0]) < 12 for p in plan):
            continue
        b = math.sin(f / 90 * 2 * math.pi)
        keys.append((f, {"spine": [("X", 4 + b)], "chest": [("X", 6 - 1.5 * b)]}))
    keys.sort(key=lambda x: x[0])
    kit.action("SofaSit", keys, length=N, loop=True)


# ---- nap: sit, then swing her legs up and lie back with her head on the armrest
NAP_HEAD = sofa_local((IX.SOFA_NAP_HEAD[0], IX.SOFA_NAP_HEAD[1], 0.0))
NAP_HIPS = sofa_local((-2.46, -1.12, 0.0))
NAP_Z = IX.SOFA_SEAT_Z + 0.09


def sofa_lying(kit, breath=0.0):
    # lying on her back along the sofa: head toward local +x (the far armrest), face up, a slight
    # turn toward the room
    k = base_pose()
    k["hips"] = hips_off((NAP_HIPS.x, NAP_HIPS.y), NAP_Z, 0)
    k["@hips"] = [("X", -84), ("Z", 270)]
    k["spine"] = [("X", -4)]
    k["chest"] = [("X", -2 + 1.2 * breath)]
    k["neck"] = [("X", 24)]
    k["head"] = [("X", 10), ("Z", -14)]
    # knees up, feet flat on the cushion toward the near end
    top = IX.SOFA_SEAT_Z + ANK
    k["leg.L"] = {"pos": (NAP_HIPS.x - 0.56, NAP_HIPS.y - 0.08, top), "rot": [("Z", -90)],
                  "pole": (NAP_HIPS.x - 0.3, NAP_HIPS.y - 0.12, 1.3)}
    k["leg.R"] = {"pos": (NAP_HIPS.x - 0.54, NAP_HIPS.y + 0.10, top), "rot": [("Z", -90)],
                  "pole": (NAP_HIPS.x - 0.3, NAP_HIPS.y + 0.14, 1.3)}
    z = NAP_Z + 0.17 + 0.008 * breath
    # left hand on her tummy, right hand tucked under her cheek on the armrest cushion
    k["arm.L"] = hand(kit, "L", (NAP_HIPS.x + 0.20, NAP_HIPS.y + 0.02, z), (0.2, 1, -0.2), (0, 0, 1),
                      palm=0.02, pole=(NAP_HIPS.x + 0.3, NAP_HIPS.y - 0.6, 0.9))
    k["arm.R"] = hand(kit, "R", (NAP_HEAD.x - 0.04, NAP_HEAD.y + 0.10, NAP_Z + 0.06), (1, -0.3, 0.1), (0, 0, 1),
                      palm=0.02, pole=(NAP_HIPS.x + 0.25, NAP_HIPS.y + 0.5, 0.9))
    k["grip.L"] = "relaxed"
    k["grip.R"] = "relaxed"
    return k


def sofa_lie_down(kit):
    keys = sofa_sit_keys(kit)
    keys = [(f, k) for f, k in keys if f <= 64]
    # --- lean onto her right hand toward the far armrest, swing the legs up
    keys.append((74, {"@hips": [("X", -10), ("Z", 200)], "spine": [("Y", 8)],
                      "arm.R": hand(kit, "R", (0.32, -0.66, IX.SOFA_SEAT_Z + 0.01), (1, 0, -0.2), (0, 0, 1),
                                    palm=0.012, pole=(0.5, -0.2, 0.9)),
                      "grip.R": "flat"}))
    keys.append((84, {"hips": hips_off((lerp(SOFA_HIP.x, NAP_HIPS.x, 0.5), lerp(SOFA_HIP.y, NAP_HIPS.y, 0.5)),
                                       NAP_Z + 0.04, 0),
                      "@hips": [("X", -45), ("Z", 240)],
                      "leg.L": {"pos": (-0.30, -0.58, IX.SOFA_SEAT_Z + ANK + 0.06), "rot": [("X", -20), ("Z", 250)]},
                      "leg.R": {"pos": (-0.28, -0.42, IX.SOFA_SEAT_Z + ANK + 0.08), "rot": [("X", -20), ("Z", 250)]},
                      "arm.R": hand(kit, "R", (0.62, -0.64, IX.SOFA_SEAT_Z + 0.02), (1, 0, -0.2), (0, 0, 1),
                                    palm=0.012, pole=(0.6, -0.2, 1.0)),
                      "neck": [("X", 14)], "head": [("X", 6), ("Z", -8)]}))
    end = sofa_lying(kit)
    keys.append((98, end))
    keys.append((106, end))
    kit.action("SofaLieDown", keys, length=106)


def sofa_nap(kit):
    keys = []
    for f in range(0, 181, 30):
        keys.append((f, sofa_lying(kit, math.sin(f / 180 * 2 * math.pi))))
    kit.action("SofaNap", keys, length=180, loop=True)


# ================================================================== desk
DA = IX.DESK_ANCHOR


def desk_local(p):
    return Vector(DA.to_local(p))


DESK_TH = -90.0                                    # facing the desk (world +x)
DESK_STAND = desk_local((2.12, 0.0, 0.0))
SEAT_Z = IX.CHAIR_SEAT_Z + 0.085


def chair_x(f):
    return IX.CHAIR[0] + IX.curve_at(IX.DESK_CHAIR, f)


def seat_hips(f):
    return desk_local((chair_x(f) + 0.03, 0.0, 0.0))


def chair_back_point(f, y=-0.19):
    return desk_local((IX.CHAIR_BACK_X + IX.curve_at(IX.DESK_CHAIR, f), y, 0.985))


KEYS_W = desk_local(IX.LAPTOP_KEYS)
KEYS_W.z = IX.LAPTOP_KEYS[2]

# ---- her coffee mug (mug frame: base centre, handle along +x; see mug_model)
import mug_model as MUG  # noqa: E402

# her mouth while she sips (anchor space), measured off the rig in the sip pose
SIP_MOUTH = desk_local((2.368, 0.0, 1.160))
SIP_TILT = 24.0                                    # degrees the mug tips toward her lips


def mug_T(pos, yaw_world, tilt=0.0):
    """Mug frame -> anchor space. pos in anchor space, yaw of the handle in world degrees, tilt
    tips the top toward the side 90 degrees from the handle (her lips when she holds it)."""
    yaw = math.radians(yaw_world) - DA.th
    return (Matrix.Translation(Vector(pos)) @ Matrix.Rotation(yaw, 4, "Z")
            @ Matrix.Rotation(math.radians(-tilt), 4, "X"))


MUG_DESK = mug_T(desk_local(IX.DESK_MUG), IX.DESK_MUG_YAW)


def mug_pt(T, p):
    return (T @ Vector((*p, 1.0))).xyz


def mug_dir(T, d):
    return (T.to_3x3() @ Vector(d)).normalized()


def mug_grip(kit, T, open_=0.0):
    """Left hand round the handle: fingers through the loop toward the mug, thumb on the rest,
    the back of the hand toward her. open_ backs the hand off the handle a little."""
    p = mug_pt(T, MUG.HANDLE_GRIP) + mug_dir(T, (1, 0.25, 0.3)) * (0.065 * open_)
    d = mug_dir(T, (-1.0, 0.0, -0.15))
    b = mug_dir(T, (0.0, 1.0, 0.35))
    lv = left(DESK_TH)
    return hand(kit, "L", p, d, b, reach=0.052, palm=0.014,
                pole=tuple(desk_local((2.10, 0.0, 0.80)) + lv * 0.50))


def sip_T(lift, tilt):
    """The mug on its way from the desk (lift 0) up to her lips (lift 1), tipped by tilt."""
    Tm = mug_T((0, 0, 0), 90.0, tilt)
    lip = Tm.to_3x3() @ Vector((0.0, MUG.R, MUG.H))
    top = SIP_MOUTH - lip
    T1 = Matrix.Translation(top) @ Tm
    if lift >= 1.0:
        return T1
    # arc: up first, then in toward her
    a = MUG_DESK.translation
    b = T1.translation
    e = smooth(lift)
    pos = a.lerp(b, e) + Vector((0, 0, 0.06 * math.sin(math.pi * e)))
    q = MUG_DESK.to_quaternion().slerp(T1.to_quaternion(), e)
    return Matrix.LocRotScale(pos, q, None)


def typing_pose(kit, t=0.0, look=0.0, press=0.0, trackpad=0.0):
    """Sat at the desk, hands on the laptop keys. t animates the finger taps."""
    k = base_pose()
    hp = seat_hips(104)
    k["hips"] = hips_off((hp.x, hp.y), SEAT_Z, DESK_TH)
    k["@hips"] = [("X", 6), ("Z", DESK_TH)]
    k["spine"] = [("X", 5)]
    k["chest"] = [("X", 3)]
    k["neck"] = [("X", 4)]
    k["head"] = [("X", 12), ("Z", look)]
    # feet flat under the desk
    fc = desk_local((2.50, 0.0, 0.0))
    k["leg.L"] = dict(foot_at("L", (fc.x, fc.y), DESK_TH, spread=0.10, ahead=0.0, splay=8),
                      pole=tuple(desk_local((2.6, 0.12, 0.8))))
    k["leg.R"] = dict(foot_at("R", (fc.x, fc.y), DESK_TH, spread=0.10, ahead=0.0, splay=8),
                      pole=tuple(desk_local((2.6, -0.12, 0.8))))
    f = fwd(DESK_TH)
    lv = left(DESK_TH)
    for s in SIDES:
        sg = 1 if s == "L" else -1
        tap = math.sin(t * 2 * math.pi + (0 if s == "L" else 2.1)) * 0.5 + 0.5
        p = KEYS_W + lv * (sg * 0.075) - f * 0.01 + Vector((0, 0, 0.012 - 0.006 * tap * press))
        if s == "R" and trackpad > 0:
            p = p.lerp(KEYS_W - lv * 0.02 - f * 0.085 + Vector((0, 0, 0.004)), trackpad)
        d = f * 1.0 + lv * (-sg * 0.18) + Vector((0, 0, -0.35))
        b = Vector((0, 0, 1)) + f * 0.2
        k[f"arm.{s}"] = hand(kit, s, p, d, b, reach=0.07, palm=0.022,
                             pole=tuple(desk_local((2.05, 0.0, 0.85)) + lv * (sg * 0.45)))
        k[f"grip.{s}"] = ("type", "relaxed", 0.25 * (1 - tap * press)) if not (s == "R" and trackpad > 0.5) \
            else ("pinch", "type", 0.6)
    k["props"] = ("mug",)
    k["free"] = {"mug": MUG_DESK}
    return k


def desk_sit_down(kit):
    keys = [(0, stand(kit))]
    # --- reach for the chair back with her left hand and pull it out
    bp0 = chair_back_point(0)
    grab_d = (-0.35, -0.1, -0.93)
    grab_b = (0.9, 0.0, 0.4)
    keys.append((8, {"chest": [("Z", 6), ("X", 4)], "head": [("Z", 8), ("X", 10)], "grip.L": "open",
                     "hips": hips_off((0.02, 0.02), REST_HIP.z - 0.02, 0),
                     "arm.L": hand(kit, "L", bp0 + Vector((0.02, 0.06, 0.07)), grab_d, grab_b, reach=0.08,
                                   palm=0.02, pole=(0.6, 0.4, 0.9))}))
    for f in range(14, 43, 4):
        bp = chair_back_point(f)
        e = smooth((f - 18) / 22)
        keys.append((f, {"grip.L": "open" if f < 16 else "handle",
                         "arm.L": hand(kit, "L", bp + Vector((0, 0, 0.0)), grab_d, grab_b, reach=0.075,
                                       palm=0.018, pole=(0.7, 0.4, 0.9)),
                         "hips": hips_off((0.02 + 0.06 * e, 0.03 * e), REST_HIP.z - 0.02, 0),
                         "@hips": [("Z", 8 * e), ("Y", -3 * e)], "chest": [("Z", 6 + 6 * e), ("X", 4)],
                         "head": [("Z", 8 + 10 * e), ("X", 10)],
                         "leg.L": foot_at("L", (0.05 * e, 0.0), 0, ahead=0.02)}))
    keys.append((46, {"grip.L": "open"}))
    feet = {"L": foot_at("L", (0.05, 0.0), 0), "R": foot_at("R", (0.0, 0.0), 0)}
    # --- step round in front of the seat, ending with her back to the chair
    feet = walk_steps(kit, keys, 48, 72, (0.02, 0.0), 0.0, (DESK_STAND.x, DESK_STAND.y), DESK_TH,
                      first="R", n=3, feet=feet)
    # --- sit down onto the pulled-out chair
    hp = seat_hips(84)
    c = (DESK_STAND.x, DESK_STAND.y)
    lv, fv = left(DESK_TH), fwd(DESK_TH)
    seat_l = lambda: hand(kit, "L", Vector((hp.x, hp.y, IX.CHAIR_SEAT_Z + 0.01)) + lv * 0.22 + fv * 0.10,
                          fv * 0.6 + Vector((0, 0, -1)), lv, reach=0.07, palm=0.012,
                          pole=tuple(Vector((hp.x, hp.y, 0.9)) + lv * 0.5))
    seat_r = lambda: hand(kit, "R", Vector((hp.x, hp.y, IX.CHAIR_SEAT_Z + 0.01)) - lv * 0.22 + fv * 0.10,
                          fv * 0.6 + Vector((0, 0, -1)), -lv, reach=0.07, palm=0.012,
                          pole=tuple(Vector((hp.x, hp.y, 0.9)) - lv * 0.5))
    keys.append((76, {"hips": hips_off(c, REST_HIP.z - 0.10, DESK_TH, back=0.08),
                      "@hips": [("X", 22), ("Z", DESK_TH)], "spine": [("X", 8)], "chest": [("X", 4)],
                      "head": [("X", 2)], "grip.L": "flat", "grip.R": "flat", "arm.L": seat_l(), "arm.R": seat_r()}))
    keys.append((84, {"hips": hips_off((hp.x, hp.y), SEAT_Z + 0.01, DESK_TH),
                      "@hips": [("X", 20), ("Z", DESK_TH)], "spine": [("X", 8)], "chest": [("X", 2)],
                      "head": [("X", -4)],
                      "leg.L": dict(feet["L"], pole=tuple(desk_local((2.4, 0.12, 0.8)))),
                      "leg.R": dict(feet["R"], pole=tuple(desk_local((2.4, -0.12, 0.8))))}))
    # --- scoot in: the chair rolls forward with her, feet walk under the desk
    for f in range(88, 105, 4):
        hpf = seat_hips(f)
        e = smooth((f - 84) / 20)
        fc = desk_local((lerp(2.12, 2.50, e), 0.0, 0.0))
        k = {"hips": hips_off((hpf.x, hpf.y), SEAT_Z, DESK_TH), "@hips": [("X", 12 - 6 * e), ("Z", DESK_TH)],
             "arm.L": hand(kit, "L", Vector((hpf.x, hpf.y, IX.CHAIR_SEAT_Z + 0.01)) + lv * 0.22 + fv * 0.10,
                           fv * 0.6 + Vector((0, 0, -1)), lv, reach=0.07, palm=0.012,
                           pole=tuple(Vector((hpf.x, hpf.y, 0.9)) + lv * 0.5)),
             "arm.R": hand(kit, "R", Vector((hpf.x, hpf.y, IX.CHAIR_SEAT_Z + 0.01)) - lv * 0.22 + fv * 0.10,
                           fv * 0.6 + Vector((0, 0, -1)), -lv, reach=0.07, palm=0.012,
                           pole=tuple(Vector((hpf.x, hpf.y, 0.9)) - lv * 0.5))}
        lift = 0.035 if f in (92, 100) else 0.0
        k["leg.L"] = dict(foot_at("L", (fc.x, fc.y), DESK_TH, spread=0.10, ahead=0.0, splay=8, lift=lift),
                          pole=tuple(desk_local((2.6, 0.12, 0.8))))
        k["leg.R"] = dict(foot_at("R", (fc.x, fc.y), DESK_TH, spread=0.10, ahead=0.0, splay=8,
                                  lift=0.035 if f in (88, 96) else 0.0),
                          pole=tuple(desk_local((2.6, -0.12, 0.8))))
        keys.append((f, k))
    keys.append((0, {"free": {"mug": MUG_DESK}}))
    keys.append((IX.DESK_MUG_SWAP, {"props": ("mug",)}))
    end = typing_pose(kit)
    keys.append((116, end))
    keys.append((122, end))
    kit.action("DeskSitDown", keys, length=122)


def desk_type(kit):
    """Typing in bursts, a pause to read, a moment on the trackpad, then she reaches over, takes her
    mug by the handle and has a sip of coffee before putting it back and going on."""
    keys = []
    N = 352
    S0 = 232                                       # the sip starts
    frames = sorted(set(range(0, S0, 4)) | set(range(S0, N - 1, 2)) | {N - 2, N})
    for f in frames:
        busy = 1.0 if (f < 70 or 110 <= f < 180) else 0.0
        tp = 1.0 if 190 <= f < 226 else 0.0
        look = -6.0 if 70 <= f < 110 else 0.0
        k = typing_pose(kit, t=f / 8.0, look=look, press=busy, trackpad=tp)
        if f < S0 or f >= N - 2:
            keys.append((f, k))
            continue
        # ---- the sip, timed in frames from S0
        u = f - S0
        lv = left(DESK_TH)
        typed_l = k["arm.L"]
        if u < 18:                                 # reach round to the handle side, hand opening
            T = MUG_DESK
            W = lift_arm(mug_grip(kit, T, open_=2.0), 0.7, T)
            if u < 10:
                e = smooth(u / 10)
                k["arm.L"] = round_arm(blend_arm(typed_l, W, e), typed_l, W, e)
            else:
                k["arm.L"] = blend_arm(W, mug_grip(kit, T, open_=1.0), smooth((u - 10) / 8))
            e = smooth(u / 18)
            k["grip.L"] = ("relaxed", "open", e)
            k["head"] = [("X", 12 + 4 * e), ("Z", 14 * e)]
        elif u < 24:                               # fingers close through the handle
            e = smooth((u - 18) / 6)
            T = MUG_DESK
            k["arm.L"] = mug_grip(kit, T, open_=1.0 - e)
            k["grip.L"] = ("open", "mug", e)
            k["head"] = [("X", 16), ("Z", 14)]
        elif u < 48:                               # lift it up to her lips
            e = (u - 24) / 24
            T = sip_T(e, SIP_TILT * smooth((e - 0.6) / 0.4))
            k["arm.L"] = mug_grip(kit, T)
            k["grip.L"] = "mug"
            k["head"] = [("X", lerp(16, 2, smooth(e))), ("Z", lerp(14, 0, smooth(e)))]
            k["neck"] = [("X", lerp(4, 0, smooth(e)))]
            k["spine"] = [("X", lerp(5, 1, smooth(e)))]
        elif u < 70:                               # sip: tip it a little further, eyes half closed
            e = (u - 48) / 22
            T = sip_T(1.0, SIP_TILT + 8 * math.sin(math.pi * e))
            k["arm.L"] = mug_grip(kit, T)
            k["grip.L"] = "mug"
            k["head"] = [("X", 2 - 3 * math.sin(math.pi * e))]
            k["neck"] = [("X", 0)]
            k["spine"] = [("X", 1)]
        elif u < 90:                               # lower it back onto the desk
            e = (u - 70) / 20
            T = sip_T(1.0 - e, SIP_TILT * (1 - smooth(e / 0.4)))
            k["arm.L"] = mug_grip(kit, T)
            k["grip.L"] = "mug"
            k["head"] = [("X", lerp(2, 14, smooth(e))), ("Z", lerp(0, 10, smooth(e)))]
            k["neck"] = [("X", lerp(0, 4, smooth(e)))]
            k["spine"] = [("X", lerp(1, 5, smooth(e)))]
        else:                                      # let go, out round the handle, back to the keys
            T = MUG_DESK
            v = u - 90
            W = lift_arm(mug_grip(kit, T, open_=2.0), 0.7, T)
            if v < 6:
                e = smooth(v / 6)
                k["arm.L"] = mug_grip(kit, T, open_=e)
                k["grip.L"] = ("mug", "open", e)
            elif v < 14:
                k["arm.L"] = blend_arm(mug_grip(kit, T, open_=1.0), W, smooth((v - 6) / 8))
                k["grip.L"] = "open"
            else:
                e = smooth((v - 14) / (N - 2 - S0 - 90 - 14))
                k["arm.L"] = round_arm(blend_arm(W, typed_l, e), W, typed_l, e)
                k["grip.L"] = ("open", "relaxed", e)
            e = smooth(v / (N - 2 - S0 - 90))
            k["head"] = [("X", lerp(14, 12, e)), ("Z", lerp(10, 0, e))]
        k["free"] = {"mug": T}
        keys.append((f, k))
    kit.action("DeskType", keys, length=N, loop=True)


def lift_arm(spec, h, T):
    """Carry the hand over the mug on its way to or from the handle, not through it."""
    out = dict(spec)
    out["pos"] = tuple(Vector(spec["pos"]) + Vector((0, 0, 0.05 * h)) + mug_dir(T, (1, 0, 0)) * (0.07 * h))
    return out


MUG_ROUND = desk_local((2.31, 0.24, 0.95))         # the hand goes round this side of the mug


def round_arm(spec, a, b, e):
    """Wrist on a curve from a to b bowing out toward her, so the hand passes beside the mug."""
    A, B = Vector(a["pos"]), Vector(b["pos"])
    out = dict(spec)
    out["pos"] = tuple(A * (1 - e) ** 2 + MUG_ROUND * (2 * e * (1 - e)) + B * e * e)
    return out


def blend_arm(a, b, t):
    """Blend two IK hand specs (position and rotation; the pole of the second)."""
    from mathutils import Quaternion
    qa, qb = Quaternion(a["q"]), Quaternion(b["q"])
    if qa.dot(qb) < 0:
        qb.negate()
    out = {"pos": tuple(Vector(a["pos"]).lerp(Vector(b["pos"]), t)), "q": qa.slerp(qb, t)}
    pole = b.get("pole", a.get("pole"))
    if pole is not None:
        out["pole"] = pole
    return out


IX.ANIMS.update({"SofaSitDown": sofa_sit_down, "SofaSit": sofa_sit, "SofaLieDown": sofa_lie_down,
                 "SofaNap": sofa_nap, "DeskSitDown": desk_sit_down, "DeskType": desk_type})
