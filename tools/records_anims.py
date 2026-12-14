"""Putting a record on, then listening or dancing.

RecordsStart: she lifts the front sleeve out of the crate by its top edge (left hand), holds it up in
front of her, slides the record out of the open edge with her right hand, slips the empty sleeve
back into the crate, takes the record by both edges, turns it flat and lowers it onto the spindle,
then takes the tonearm by its finger lift and swings it across onto the lead-in groove.
RecordsListen: swaying gently to the music, nodding along, fingers tapping her thigh.
RecordsDance: a happy step-touch side to side with bouncing knees, swinging arms and a little shimmy.

Keyed in anchor space (she starts at the origin facing -Y, her left is +X). The record and the
sleeve are free bones placed by matrices; her hands are posed from where they are, so they stay on
the edges.
"""
import math

from mathutils import Matrix, Vector

import furniture_anims as FA
import interactions as IX
import records_model as RM
from anim_kit import SIDES

A = IX.RECORDS_ANCHOR
PICK, RETURN, PLACE = IX.REC_PICK, IX.REC_RETURN, IX.REC_PLACE
ARM0, ARM1, N = IX.REC_ARM0, IX.REC_ARM1, IX.REC_LEN


def W2A(T_world):
    """World matrix -> anchor space."""
    c, s = math.cos(A.th), math.sin(A.th)
    R = Matrix(((c, -s, 0, A.pos[0]), (s, c, 0, A.pos[1]), (0, 0, 1, 0), (0, 0, 0, 1)))
    return R.inverted() @ T_world


def P(T, p):
    return (T @ Vector((*p, 1.0))).xyz


def D(T, d):
    return (T.to_3x3() @ Vector(d)).normalized()


def blend_T(T0, T1, t):
    t = FA.smooth(t)
    return Matrix.LocRotScale(T0.translation.lerp(T1.translation, t),
                              T0.to_quaternion().slerp(T1.to_quaternion(), t), None)


# ---- where things are, in anchor space
SLV_CRATE = W2A(RM.front_sleeve_T())
SLV_UP = Matrix.Translation(Vector((0, 0, 0.22))) @ SLV_CRATE           # lifted clear of the crate
SLV_HOLD = Matrix.Translation(Vector((0.06, -0.30, 1.06))) @ Matrix.Rotation(math.radians(12), 4, "X")
G_SLEEVE = (0.085, 0.0, RM.SLEEVE / 2)                                  # where her left hand holds it (top edge)
REC_IN = Matrix.Rotation(math.radians(-90), 4, "X")                     # record inside the sleeve frame
PULL = 0.33


def rec_in_sleeve(Ts, s):
    return Ts @ Matrix.Translation(Vector((-s, 0, 0))) @ REC_IN


REC_SIDE = Matrix.Translation(Vector((-0.20, -0.34, 1.02))) @ Matrix.Rotation(math.radians(12), 4, "X") @ REC_IN
REC_SIDE2 = Matrix.Translation(Vector((-0.10, -0.33, 1.0))) @ Matrix.Rotation(math.radians(8), 4, "X") @ REC_IN
_pc = A.to_local((RM.PLATTER_C[0], RM.PLATTER_C[1], 0.0))
REC_DOWN = Matrix.Translation(Vector((_pc[0], _pc[1], RM.VINYL_Z)))
REC_OVER = Matrix.Translation(Vector((_pc[0], _pc[1], RM.VINYL_Z + 0.07)))
REC_TURN = Matrix.Translation(Vector((_pc[0] + 0.03, _pc[1] + 0.12, RM.VINYL_Z + 0.2))) @ \
    Matrix.Rotation(math.radians(55), 4, "X")


def sleeve_hand(kit, Ts, closed=True):
    """Left hand pinching the sleeve's top edge from the front: fingers down the cover side,
    thumb behind."""
    p = P(Ts, G_SLEEVE)
    d = D(Ts, (0.0, 0.25, -1.0))
    b = D(Ts, (0.0, 1.0, 0.35))
    if not closed:
        p = p + D(Ts, (0, 0.6, 1)) * 0.04
    return FA.hand(kit, "L", p, d, b, reach=0.05, palm=0.016, pole=(0.7, 0.3, -0.6))


def rec_edge(kit, s, Tr, closed=True):
    """Hand on the record's rim: right hand at its -X edge, left hand at its +X edge, fingers over
    the face and thumb behind."""
    sg = -1 if s == "R" else 1
    p = P(Tr, (sg * (RM.REC_R - 0.006), 0.0, 0.0))
    d = D(Tr, (-sg * 1.0, 0.0, -0.15))
    b = D(Tr, (0.0, 0.0, 1.0))
    if not closed:
        p = p + D(Tr, (sg, 0, 0.5)) * 0.04
    return FA.hand(kit, s, p, d, b, reach=0.042, palm=0.012,
                   pole=(sg * 0.8, 0.3, -0.5))


def arm_hand(kit, yaw, lift=0.0, closed=True):
    """Right hand pinching the tonearm's finger lift."""
    tip = Vector(A.to_local(tuple(RM.tonearm_tip(yaw, lift))))
    tip.z = RM.tonearm_tip(yaw, lift).z
    p = tip + Vector((0, 0, 0.0 if closed else 0.035))
    return FA.hand(kit, "R", p, (0.15, -0.35, -1.0), (0.0, 0.4, 1.0), reach=0.04, palm=0.012,
                   pole=(-0.8, 0.3, -0.4))


def lean(k, b, back=0.0):
    """Lean in over the sideboard (b 0..1)."""
    k["hips"] = FA.hips_off((0, 0), FA.REST_HIP.z - 0.012 - 0.03 * b, 0.0, back=back * b)
    k["@hips"] = [("X", 18 * b)]
    k["spine"] = [("X", 9 * b)]
    k["chest"] = [("X", 6 * b)]
    k["neck"] = [("X", 4 * b)]
    k["head"] = [("X", 10 * b)]
    return k


def hang(kit, s, k):
    return FA.arms_hang(kit, k.get("hips", FA.hips_off((0, 0), FA.REST_HIP.z - 0.012)), 0.0)[f"arm.{s}"]


def start_keys(kit):
    keys = []
    st = FA.stand(kit)
    st["props"] = ()
    st["free"] = {"sleeve": SLV_CRATE, "rec": rec_in_sleeve(SLV_CRATE, 0.0)}
    keys.append((0, st))
    # --- the left hand goes to the front sleeve's top edge
    k = lean({}, 0.25)
    k["arm.L"] = sleeve_hand(kit, SLV_CRATE, closed=False)
    k["grip.L"] = "open"
    k["head"] = [("X", 14), ("Z", 8)]
    keys.append((20, k))
    k = lean({}, 0.3)
    k["arm.L"] = sleeve_hand(kit, SLV_CRATE)
    k["grip.L"] = ("open", "pinch", 0.6)
    keys.append((PICK - 1, k))
    keys.append((PICK, {"grip.L": "pinch", "props": ("sleeve", "rec"),
                        "free": {"sleeve": SLV_CRATE, "rec": rec_in_sleeve(SLV_CRATE, 0.0)}}))
    # --- up out of the crate, then round in front of her
    for f, T, b in ((PICK + 12, SLV_UP, 0.15), (PICK + 22, blend_T(SLV_UP, SLV_HOLD, 0.55), 0.0),
                    (PICK + 30, SLV_HOLD, 0.0)):
        k = lean({}, b)
        k["free"] = {"sleeve": T, "rec": rec_in_sleeve(T, 0.0)}
        k["arm.L"] = sleeve_hand(kit, T)
        k["head"] = [("X", 12), ("Z", 4)]
        keys.append((f, k))
    # --- right hand to the open edge, slides the record out
    f_grab = PICK + 42
    k = {"arm.R": rec_edge(kit, "R", rec_in_sleeve(SLV_HOLD, 0.0), closed=False), "grip.R": "open"}
    keys.append((f_grab - 8, k))
    keys.append((f_grab, {"arm.R": rec_edge(kit, "R", rec_in_sleeve(SLV_HOLD, 0.01)), "grip.R": "pinch"}))
    f_out = f_grab + 26
    for i in range(1, 7):
        t = i / 6
        s = 0.01 + (PULL - 0.01) * FA.smooth(t)
        Tr = rec_in_sleeve(SLV_HOLD, s)
        keys.append((int(f_grab + (f_out - f_grab) * t), {"free": {"rec": Tr}, "arm.R": rec_edge(kit, "R", Tr)}))
    # the record swings to her right while the left hand slips the sleeve back into the crate
    Tr_out = rec_in_sleeve(SLV_HOLD, PULL)
    for f, t in ((f_out + 10, 0.5), (f_out + 20, 1.0)):
        Tr = blend_T(Tr_out, REC_SIDE, t)
        keys.append((f, {"free": {"rec": Tr}, "arm.R": rec_edge(kit, "R", Tr)}))
    seq = [(f_out + 8, blend_T(SLV_HOLD, SLV_UP, 0.45)), (f_out + 18, SLV_UP), (RETURN - 4, SLV_CRATE)]
    for f, T in seq:
        k = lean({}, 0.15 if f < RETURN - 6 else 0.3)
        k["free"] = {"sleeve": T}
        k["arm.L"] = sleeve_hand(kit, T)
        k["head"] = [("X", 14), ("Z", 10)]
        keys.append((f, k))
    keys.append((RETURN, {"grip.L": "open", "props": ("rec",), "free": {"sleeve": SLV_CRATE}}))
    k = lean({}, 0.2)
    k["arm.L"] = sleeve_hand(kit, SLV_CRATE, closed=False)
    keys.append((RETURN + 4, k))
    # --- the left hand comes over to the record's other edge
    keys.append((RETURN + 10, {"free": {"rec": REC_SIDE2}, "arm.R": rec_edge(kit, "R", REC_SIDE2),
                               "arm.L": rec_edge(kit, "L", REC_SIDE2, closed=False), "head": [("X", 10), ("Z", 0)]}))
    keys.append((RETURN + 18, {"arm.L": rec_edge(kit, "L", REC_SIDE2), "grip.L": "pinch"}))
    # --- turn it flat over the platter, leaning in, and lower it onto the spindle
    path = [(RETURN + 34, blend_T(REC_SIDE2, REC_TURN, 1.0), 0.4), (PLACE - 16, REC_OVER, 0.9),
            (PLACE - 6, Matrix.Translation(Vector((0, 0, 0.012))) @ REC_DOWN, 1.0), (PLACE, REC_DOWN, 1.0)]
    for f, Tr, b in path:
        k = lean({}, b, back=0.06)
        k["free"] = {"rec": Tr}
        k["arm.R"] = rec_edge(kit, "R", Tr)
        k["arm.L"] = rec_edge(kit, "L", Tr)
        k["head"] = [("X", 10 + 10 * b)]
        keys.append((f, k))
    keys.append((PLACE + 1, {"props": ()}))
    k = lean({}, 0.8, back=0.06)
    k["arm.R"] = rec_edge(kit, "R", REC_DOWN, closed=False)
    k["arm.L"] = rec_edge(kit, "L", REC_DOWN, closed=False)
    k["grip.L"] = k["grip.R"] = "open"
    keys.append((PLACE + 8, k))
    # --- the tonearm: left hand back to her side, right hand to the finger lift
    k = lean({}, 0.6, back=0.04)
    k["arm.L"] = hang(kit, "L", k)
    k["grip.L"] = "relaxed"
    k["arm.R"] = arm_hand(kit, 0.0, closed=False)
    keys.append((ARM0 - 10, k))
    keys.append((ARM0, {"arm.R": arm_hand(kit, 0.0), "grip.R": "pinch", "head": [("X", 20), ("Z", -8)]}))
    for i in range(1, 6):
        t = i / 5
        yaw = RM.PLAY_YAW * FA.smooth(t)
        keys.append((int(ARM0 + (ARM1 - ARM0) * t), {"arm.R": arm_hand(kit, yaw)}))
    keys.append((ARM1 + 6, {"grip.R": "open", "arm.R": arm_hand(kit, RM.PLAY_YAW, closed=False)}))
    # --- straighten up, a small satisfied nod
    end = FA.stand(kit)
    end["props"] = ()
    keys.append((ARM1 + 22, dict(end, head=[("X", 8)])))
    keys.append((N, end))
    return keys


def records_start(kit):
    kit.action("RecordsStart", start_keys(kit), length=N)


# ---- listening: sway, nod, tap fingers; the beat is 15 frames (120 per minute at 30 fps)
def records_listen(kit):
    keys = []
    L = 240
    for f in range(0, L + 1, 5):
        t = f / 30.0 * 2 * math.pi / 2.0          # sway: one side every 2 s
        beat = math.sin(f / 15.0 * math.pi) ** 2
        sway = math.sin(t)
        c = (0.018 * sway, 0.0)
        k = FA.stand(kit, c)
        k["hips"] = FA.hips_off(c, FA.REST_HIP.z - 0.012 - 0.006 * beat, 0.0)
        k["@hips"] = [("Y", -3 * sway)]
        k["spine"] = [("Y", 2 * sway)]
        k["chest"] = [("Y", 2 * sway), ("X", -2)]
        k["neck"] = [("X", 4 * beat)]
        k["head"] = [("X", 6 * beat - 2), ("Y", 4 * sway), ("Z", 6 * math.sin(t * 0.5))]
        k["leg.L"] = FA.foot_at("L", (0, 0), 0.0)
        k["leg.R"] = FA.foot_at("R", (0, 0), 0.0)
        k["toe.L"] = []
        k["toe.R"] = [("X", -10 * beat)]       # tapping her right foot
        k["grip.R"] = ("relaxed", "flat", beat * 0.6)
        keys.append((f, k))
    kit.action("RecordsListen", keys, length=L, loop=True)


def records_dance(kit):
    """Step-touch to each side on the beat (15 frames), knees bouncing, arms swinging bent at the
    elbows, shoulders shimmying; every other bar she turns a little to face the room."""
    keys = []
    L = 240
    step = 0.13
    for f in range(0, L + 1, 3):
        ph = f / 60.0                                 # one step-touch each way per 60 frames
        side = math.sin(ph * 2 * math.pi)             # -1..1: where her weight is
        bounce = abs(math.sin(f / 15.0 * math.pi))
        turn = 12.0 * math.sin(f / 240.0 * 2 * math.pi)
        c = (step * side, 0.0)
        k = FA.base_pose()
        k["hips"] = FA.hips_off(c, FA.REST_HIP.z - 0.03 - 0.03 * bounce, turn)
        k["@hips"] = [("Z", turn), ("Y", -6 * side), ("X", 4)]
        k["spine"] = [("Y", 4 * side), ("X", 2)]
        k["chest"] = [("Y", 5 * side), ("Z", 6 * math.sin(f / 7.5 * math.pi))]
        k["neck"] = [("X", -2)]
        k["head"] = [("X", 6 * bounce - 6), ("Y", -6 * side), ("Z", 4 * side)]
        # feet: the far foot lifts and taps beside the other at each end of the step
        for s in SIDES:
            sg = 1 if s == "L" else -1
            lead = max(0.0, sg * side)                # this foot carries her weight when side points its way
            lift = 0.05 * max(0.0, math.sin(ph * 2 * math.pi * 2 + (0 if s == "L" else math.pi))) * (1 - lead)
            fx = c[0] + sg * (FA.SX + 0.06 * lead) - sg * 0.05 * (1 - lead)
            p = Vector((fx, 0.02, 0.0))
            p = FA.rotz(p, turn)
            k[f"leg.{s}"] = {"pos": (p.x, p.y, FA.ANK + lift),
                             "rot": [("X", 10 if lift > 0.01 else 0), ("Z", turn - sg * 6)]}
            k[f"toe.{s}"] = [("X", -14)] if lift > 0.01 else []
        # arms bent at the elbows, hands loose fists in front of her, pumping opposite to the step;
        # in the second half the hand on her weight side rises to shoulder height on the beat
        half2 = f >= L // 2
        for s in SIDES:
            sg = 1 if s == "L" else -1
            sw = math.sin(ph * 2 * math.pi + (0 if s == "L" else math.pi))
            up = 0.0
            if half2:
                up = max(0.0, sg * side) * 0.22 * bounce
            hp = Vector((sg * (0.16 + 0.03 * sw - 0.25 * up), -0.23 - 0.06 * sw, 1.07 + 0.05 * sw + 0.025 * bounce + up))
            hp = FA.rotz(hp, turn) + Vector((c[0], 0, 0))
            k[f"arm.{s}"] = FA.hand(kit, s, hp, FA.rotz((-sg * 0.35, -0.9, 0.2 + up * 3), turn),
                                    FA.rotz((sg * 0.55, 0.0, 0.85), turn), reach=0.05, palm=0.02,
                                    pole=tuple(FA.rotz((sg * 0.6, 0.5, -0.6), turn)))
            k[f"grip.{s}"] = ("relaxed", "fist", 0.45)
            k[f"shoulder.{s}"] = [("X", -4 * sw)]
        keys.append((f, k))
    kit.action("RecordsDance", keys, length=L, loop=True)


IX.ANIMS.update({"RecordsStart": records_start, "RecordsListen": records_listen, "RecordsDance": records_dance})
