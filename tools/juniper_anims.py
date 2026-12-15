"""Juniper's animations, written as key poses for anim_kit.

Every interaction is authored in anchor space: the character's origin is the spot the game
puts her on (from room_layout.json "anchor"), she faces -Y, and the furniture geometry is
described in interactions.py with the same numbers the room builder uses.
"""
import math

from mathutils import Vector

from anim_kit import SIDES

import mh_char
import interactions as IX

J = mh_char.J
ANK_Z = J["l-ankle"].z
HIP = {s: Vector(J[f"{p}-upper-leg"]) for s, p in (("L", "l"), ("R", "r"))}
LEG_LEN = (J["l-upper-leg"] - J["l-knee"]).length + (J["l-knee"] - J["l-ankle"]).length
ARM_OUT = mh_char.ARM_OUT
STAND_X = 0.092


def side_sign(s):
    return 1 if s == "L" else -1


def stand_feet(spread=STAND_X, fwd_l=0.0, fwd_r=0.0):
    return {
        "leg.L": {"pos": (spread, -0.02 + fwd_l, ANK_Z), "rot": [("Z", -4)]},
        "leg.R": {"pos": (-spread, -0.02 + fwd_r, ANK_Z), "rot": [("Z", 4)]},
    }


def arms_down(swing_l=0.0, swing_r=0.0, bend=10.0):
    return {
        "arm.L": {"fk": {"upper_arm.L": [("Y", -ARM_OUT - 2), ("X", swing_l)], "forearm.L": [("X", -bend)],
                         "hand.L": [("X", -4)]}},
        "arm.R": {"fk": {"upper_arm.R": [("Y", ARM_OUT + 2), ("X", swing_r)], "forearm.R": [("X", -bend)],
                         "hand.R": [("X", -4)]}},
    }


def hip_drop_for(feet, hips_off):
    """Lowest the hips must sit so neither leg is overstretched."""
    need = 0.0
    for s, p in feet.items():
        hip = HIP[s] + Vector(hips_off)
        d = (hip - Vector(p)).length
        lim = LEG_LEN * 0.985
        if d > lim:
            horiz = Vector((hip.x - p[0], hip.y - p[1], 0)).length
            vz = math.sqrt(max(lim * lim - horiz * horiz, 0.0))
            need = max(need, (hip.z - p[2]) - vz)
    return need


def K(**kw):
    """Small helper so keys read like dicts with dotted names."""
    out = {}
    for k, v in kw.items():
        out[k.replace("__", ".")] = v
    return out


# ------------------------------------------------------------------ locomotion
def relaxed_arms(kit, hips_off=(0, 0, 0), tilt=0.0, swing_l=0.0, swing_r=0.0, out=0.0, bend=0.965):
    """Arms hanging loose at her sides: hands by the thighs, palms in, elbows soft and pointing back.
    The wrist hangs from wherever the posed shoulder is (see Kit 'hang')."""
    out_spec = {}
    for s in SIDES:
        sg = side_sign(s)
        sw = swing_l if s == "L" else swing_r
        d = Vector((sg * (0.06 + out), -0.02 - sw, -1.0)).normalized()
        fingers = Vector((sg * 0.05, -0.12 - sw * 0.6, -1.0))
        back = Vector((sg * 1.0, 0.25, 0.0))
        out_spec[f"arm.{s}"] = {"hang": (tuple(d), bend), "q": kit.hand_q(s, fingers, back),
                                "pole_off": (sg * 0.12, 0.6, -0.25)}
    return out_spec


def idle(kit):
    keys = []
    N = 160
    for f in range(0, N + 1, 20):
        t = f / N * 2 * math.pi
        s, c = math.sin(t), math.cos(t)
        # weight on her left leg: hips slide left and the right hip drops, right knee soft
        hx = 0.022 + 0.006 * s
        off = (hx, 0.0, -0.014 + 0.002 * c)
        k = {"hips": off, "@hips": [("Y", -3.5 - 0.8 * s), ("Z", 2.5 + 1.2 * c)],
             "spine": [("Y", 1.8), ("X", -3.0 + 1.0 * c)], "chest": [("Y", 2.4 + 0.6 * s), ("X", -2.5 - 1.2 * c)],
             "shoulder.L": [("Y", -1.5)], "shoulder.R": [("Y", 1.5)],
             "neck": [("Y", -1.5), ("X", -9)],
             "head": [("X", 8 + 2 * c), ("Z", 4 * math.sin(t * 0.5 + 0.5)), ("Y", -2.0)],
             "grip.L": "relaxed", "grip.R": "relaxed"}
        k["leg.L"] = {"pos": (STAND_X + 0.005, -0.02, ANK_Z), "rot": [("Z", -6)]}
        k["leg.R"] = {"pos": (-STAND_X - 0.03, -0.065, ANK_Z + 0.004), "rot": [("Z", 14), ("X", 3)]}
        k.update(relaxed_arms(kit, off, tilt=3.0, swing_l=0.01 * s, swing_r=-0.01 * s))
        keys.append((f, k))
    kit.action("Idle", keys, length=N, loop=True)


def walk(kit):
    N = 32
    stride = 1.1 * N / 30.0
    stance = 0.6
    keys = []
    for f in range(0, N + 1, 2):
        ph = f / N
        k = {"grip.L": "relaxed", "grip.R": "relaxed"}
        feet = {}
        for s, off in (("L", 0.0), ("R", 0.5)):
            p = (ph + off) % 1.0
            sg = side_sign(s)
            if p < stance:
                u = p / stance
                y = -stride * stance / 2 + stride * stance * u
                z = ANK_Z
                pitch = -14 * (1 - min(u / 0.15, 1)) + 34 * max(0, (u - 0.72) / 0.28) ** 1.4
                if pitch > 0:
                    z += 0.11 * math.sin(math.radians(pitch))
                toe = -pitch if pitch > 0 else 0
            else:
                u = (p - stance) / (1 - stance)
                e = 0.5 - 0.5 * math.cos(math.pi * u)
                y = stride * stance / 2 - stride * stance * e
                z = ANK_Z + 0.07 * math.sin(math.pi * u) + 0.05 * (1 - u) ** 2
                pitch = 34 * (1 - u) ** 2 - 14 * u ** 3
                toe = -max(0, 20 * (1 - u) ** 3)
            pos = (sg * (STAND_X - 0.012), y - 0.02, z)
            feet[s] = pos
            k[f"leg.{s}"] = {"pos": pos, "rot": [("Z", -4 * sg), ("X", pitch)]}
            k[f"toe.{s}"] = [("X", toe)]
        t = ph * 2 * math.pi
        c = math.cos(t)
        off = Vector((0.012 * math.sin(t), 0.0, 0.0))
        drop = hip_drop_for(feet, off)
        off.z = -max(drop + 0.004, 0.012) - 0.006 * (1 + math.cos(2 * t)) / 2
        k["hips"] = tuple(off)
        k["@hips"] = [("Z", 6 * c), ("Y", 2 * math.sin(t))]
        k["spine"] = [("X", 3)]
        k["chest"] = [("Z", -9 * c), ("X", 2)]
        k["head"] = [("Z", 3 * c), ("X", -3)]
        k.update(relaxed_arms(kit, tuple(off), swing_l=-0.28 * c, swing_r=0.28 * c, out=0.02, bend=0.95))
        keys.append((f, k))
    kit.action("Walk", keys, length=N)


def wave(kit):
    keys = []
    for f in range(0, 31, 3):
        a = math.sin(f / 15 * 2 * math.pi)
        k = {"arm.R": {"fk": {"upper_arm.R": [("Y", 150), ("X", -18)], "forearm.R": [("Y", 22 * a), ("X", -30)],
                              "hand.R": [("Y", 12 * a)]}},
             "head": [("Z", -6), ("Y", -4)], "chest": [("Z", -4)], "grip.R": "open", "grip.L": "relaxed",
             "hips": (0, 0, -0.012)}
        k.update(stand_feet())
        k["arm.L"] = relaxed_arms(kit, (0, 0, -0.012))["arm.L"]
        keys.append((f, k))
    kit.action("Wave", keys, length=30)


def hand_test(kit):
    keys = []
    for i, g in enumerate(["relaxed", "fist", "handle", "round", "open", "book", "type", "pinch"]):
        k = {"grip.L": g, "grip.R": g, "hips": (0, 0, -0.012)}
        k.update(stand_feet())
        k["arm.R"] = {"fk": {"upper_arm.R": [("Y", ARM_OUT + 10), ("X", -40)], "forearm.R": [("X", -70)]}}
        k["arm.L"] = arms_down()["arm.L"]
        keys.append((i * 10, k))
    kit.action("HandTest", keys, length=70)


ALL = {"Idle": idle, "Walk": walk, "Wave": wave, "HandTest": hand_test}
import interaction_anims  # noqa: E402,F401  (registers the furniture interactions)
import furniture_anims  # noqa: E402,F401
import book_anims  # noqa: E402,F401
import water_anims  # noqa: E402,F401
import records_anims  # noqa
import browse_anims  # noqa: E402,F401
ALL.update(IX.ANIMS)


def build_all(kit, only=None):
    for name, fn in ALL.items():
        if only and name not in only:
            continue
        print("anim", name)
        fn(kit)
