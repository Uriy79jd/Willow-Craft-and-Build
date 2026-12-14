"""Watering the big plant: she steps over to the enamel can on the floor, bends and takes it by the
top handle, straightens up carrying it at her side, turns to the pot, lifts it and tips it, her left
hand steadying the can from underneath while the water runs out of the rose onto the soil.
Keyed in anchor space (she starts at the origin facing -Y). The can is a free bone placed by a
matrix; her right hand is always posed from where the can is, so it stays on the handle.
"""
import math

from mathutils import Matrix, Vector

import can_model as CM
import furniture_anims as FA
import interactions as IX

A = IX.PLANT_ANCHOR
SWAP = IX.CAN_SWAP

# where she stands to pick it up (the can 0.30 ahead of her, a hand's width to her right)
TH_PICK = IX.CAN_PICK_YAW
CAN_LOCAL = Vector(A.to_local(IX.CAN_SPOT))
C_PICK = Vector(A.to_local(IX.CAN_PICK_STAND))
SPOUT_FLOOR = Vector(A.dir_local(IX.CAN_SPOUT))
# where she stands to pour: half a step back from the anchor, square to the pot
TH_POUR = 0.0
C_POUR = Vector((0.07, -0.04, 0.0))
POT = Vector(A.to_local(IX.PLANT_POT))
SOIL_Z = IX.PLANT_POT[2] - 0.01


def can_T(origin, yaw, tilt=0.0, roll=0.0, spout=None):
    """Can frame -> anchor space: spout along the body yaw direction (or along spout), tipped
    forward by tilt."""
    fx = Vector(spout) if spout is not None else FA.fwd(yaw)
    Rz = Matrix.Rotation(math.atan2(fx.y, fx.x), 4, "Z")
    return (Matrix.Translation(Vector(origin)) @ Rz @ Matrix.Rotation(math.radians(roll), 4, "X")
            @ Matrix.Rotation(math.radians(tilt), 4, "Y"))


def floor_T():
    return can_T((CAN_LOCAL.x, CAN_LOCAL.y, 0.0), TH_PICK, spout=SPOUT_FLOOR)


def P(T, p):
    return (T @ Vector((*p, 1.0))).xyz if len(p) == 3 else (T @ Vector(p)).xyz


def D(T, d):
    return (T.to_3x3() @ Vector(d)).normalized()


FLOOR_GRIP = ((0.0, -0.55, -0.83), (0.0, 0.30, 1.0))    # palm down, fingers away from her
CARRY_GRIP = ((0.0, 0.62, -0.78), (0.0, -1.0, 0.25))    # like a suitcase: back of the hand outward


def top_grip(kit, T, closed=1.0, u=1.0):
    """Right hand round the top strap. u 0: lifting it off the floor palm down (strap across her);
    u 1: carrying it like a suitcase handle (strap along her, back of the hand outward)."""
    p = P(T, (-0.012 * u, 0.0, CM.TOP_GRIP[2] - 0.004))
    lift = 0.03 * (1.0 - closed)
    p = p + D(T, (0, 0, 1)) * lift
    d = Vector(FLOOR_GRIP[0]).lerp(Vector(CARRY_GRIP[0]), u)
    b = Vector(FLOOR_GRIP[1]).lerp(Vector(CARRY_GRIP[1]), u)
    return FA.hand(kit, "R", p, D(T, d), D(T, b), reach=0.052, palm=-0.002)


def under_hold(kit, T):
    """Left hand round the top of the back loop handle, fingers wrapped over it toward her right,
    so the hand never goes into the can."""
    p = P(T, (CM.BACK_GRIP[0] + 0.004, 0.0, CM.BACK_GRIP[2] - 0.004))
    return FA.hand(kit, "L", p, D(T, (0.0, -1.0, -0.4)), D(T, (0.0, -0.4, 1.0)), reach=0.052, palm=-0.002)


def carry_T(c, th, swing=0.0):
    """Hanging from her right hand beside her thigh, spout forward."""
    o = Vector((c[0], c[1], 0.0)) + FA.left(th) * -0.205 + FA.fwd(th) * (0.04 + swing)
    o.z = 0.50
    return can_T(o, th, tilt=-2.0 + 30 * swing)


def pour_T(tilt=CM.POUR_TILT, side=0.0, lift=0.0):
    """Tipped over the pot so the stream lands on the soil a little past the middle."""
    target = POT + Vector((0.0, -0.03, 0.0)) + FA.left(TH_POUR) * side
    z = 0.76 + lift
    yaw = TH_POUR
    T = can_T((0, 0, z), yaw, tilt)
    land = CM.stream_land(T, SOIL_Z)
    off = Vector((target.x - land.x, target.y - land.y, 0.0))
    return Matrix.Translation(off) @ T


def bend(k, b, th):
    """Bend at hips and knees toward the floor (b 0..1)."""
    k["@hips"] = [("Z", th), ("X", 40 * b)]
    k["spine"] = [("X", 20 * b)]
    k["chest"] = [("X", 14 * b)]
    k["neck"] = [("X", 4 * b)]
    k["head"] = [("X", 10 * b)]
    return k


def water_keys(kit):
    keys = []
    st = FA.stand(kit)
    keys.append((0, st))
    # step over to the can, turning toward it
    feet = FA.walk_steps(kit, keys, 2, 24, (0, 0), 0.0, C_PICK, TH_PICK, first="R", n=3)
    T0 = floor_T()
    # bend down and reach for the strap
    for f, b in ((28, 0.35), (32, 0.75), (36, 1.0)):
        k = bend({}, b, TH_PICK)
        k["hips"] = FA.hips_off(C_PICK, FA.REST_HIP.z - 0.012 - 0.36 * b, TH_PICK, back=0.12 * b)
        k["leg.L"], k["leg.R"] = feet["L"], feet["R"]
        k["arm.L"] = FA.arms_hang(kit, k["hips"], TH_PICK, out=0.04 * b)["arm.L"]
        if f >= 32:
            k["arm.R"] = top_grip(kit, T0, closed=0.0 if f < 36 else 0.4, u=0.0)
            k["grip.R"] = "open"
        keys.append((f, k))
    keys.append((SWAP - 1, {"arm.R": top_grip(kit, T0, 1.0, u=0.0), "grip.R": ("open", "handle", 0.6),
                            "free": {"can": T0}}))
    keys.append((SWAP, {"props": ("can",)}))
    keys.append((SWAP + 3, {"grip.R": "handle"}))
    # stand up with it, the can swinging up off the floor
    Tc = carry_T(C_PICK, TH_PICK)
    for i, f in enumerate(range(SWAP + 6, SWAP + 25, 3)):
        t = FA.smooth((i + 1) / 7)
        T = Matrix.LocRotScale(P(T0, (0, 0, 0)).lerp(P(Tc, (0, 0, 0)), t), T0.to_quaternion().slerp(Tc.to_quaternion(), t), None)
        k = bend({}, 1.0 - t, TH_PICK)
        k["hips"] = FA.hips_off(C_PICK, FA.REST_HIP.z - 0.012 - 0.36 * (1 - t), TH_PICK, back=0.12 * (1 - t))
        k["arm.R"] = top_grip(kit, T, u=t)
        k["arm.L"] = FA.arms_hang(kit, k["hips"], TH_PICK, out=0.04 * (1 - t))["arm.L"]
        k["free"] = {"can": T}
        keys.append((f, k))
    f_up = SWAP + 24
    # turn to the pot and take half a step back, the can swinging a little at her side

    def carry(fr, cc, tt):
        sw = 0.015 * math.sin((fr - f_up) * 0.4)
        T = carry_T(cc, tt, sw)
        return {"free": {"can": T}, "arm.R": top_grip(kit, T)}
    f_turn = f_up + 22
    FA.walk_steps(kit, keys, f_up + 2, f_turn, C_PICK, TH_PICK, C_POUR, TH_POUR, first="L", n=3,
                  feet=feet, extra=carry)
    # lift it up over the pot and tip it, the left hand coming under the front to steady it
    Tc2 = carry_T(C_POUR, TH_POUR)
    Tp = pour_T()
    for i, f in enumerate(range(f_turn + 3, f_turn + 28, 3)):
        t = FA.smooth((i + 1) / 8)
        tilt = CM.POUR_TILT * FA.smooth((t - 0.35) / 0.65)
        Tlift = Matrix.Translation(Tp.translation) @ can_T((0, 0, 0), TH_POUR, 0.0)
        if t < 0.5:
            u = t / 0.5
            T = Matrix.LocRotScale(P(Tc2, (0, 0, 0)).lerp(P(Tlift, (0, 0, 0)), u),
                                   Tc2.to_quaternion().slerp(Tlift.to_quaternion(), u), None)
        else:
            u = (t - 0.5) / 0.5
            T = Matrix.LocRotScale(P(Tlift, (0, 0, 0)).lerp(P(Tp, (0, 0, 0)), u),
                                   Tlift.to_quaternion().slerp(Tp.to_quaternion(), u), None)
        k = {"free": {"can": T}, "arm.R": top_grip(kit, T),
             "spine": [("X", 7 * t)], "chest": [("X", 4 * t)], "neck": [("X", 6 * t)], "head": [("X", 4 + 12 * t)]}
        if t > 0.4:
            k["arm.L"] = under_hold(kit, T)
            k["grip.L"] = ("open", "handle", min(1.0, (t - 0.4) / 0.4))
        keys.append((f, k))
    return keys, f_turn + 27


def pour_keys(kit, N=150):
    """Pouring: the stream sweeps slowly round the soil, her eyes following it."""
    keys = []
    base = FA.stand(kit, (C_POUR.x, C_POUR.y), TH_POUR)
    for f, side, tilt, look in ((0, 0.0, 0.0, 0), (38, 0.05, 3.0, 5), (75, 0.0, -2.0, 0),
                                (112, -0.05, 3.0, -5), (N - 1, 0.0, 0.0, 0)):
        T = pour_T(CM.POUR_TILT + tilt, side)
        k = dict(base) if f == 0 else {}
        k.update({"free": {"can": T}, "props": ("can", "can_water"),
                  "arm.R": top_grip(kit, T), "arm.L": under_hold(kit, T), "grip.R": "handle", "grip.L": "handle",
                  "spine": [("X", 7)], "chest": [("X", 4)], "neck": [("X", 6)], "head": [("X", 16), ("Z", look)]})
        keys.append((f, k))
    return keys


def water_plant(kit):
    keys, end = water_keys(kit)
    IX.WATER_ENTER_LEN = end
    kit.action("WaterPick", keys, length=end)


def water_loop(kit):
    kit.action("WaterPour", pour_keys(kit), length=150, loop=True)


IX.ANIMS.update({"WaterPick": water_plant, "WaterPour": water_loop})
