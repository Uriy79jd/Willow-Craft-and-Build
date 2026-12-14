"""Juniper's furniture interactions, keyed in anchor space against interactions.py geometry.

BedGetIn: fold back the duvet corner, turn and sit, swing her legs in, lie back, pull the cover up.
SleepLoop: breathing under the covers.
FridgeGrab: open the door, step in, take an apple, step back, swing the door shut.
Eat: bites of the apple.
"""
import math

from mathutils import Vector

import interactions as IX
import juniper_anims as JA

REST_HIP = Vector((0.0, -0.019, 0.899))   # hips bone head at rest


def hips_at(x, y, z):
    return (x - REST_HIP.x, y - REST_HIP.y, z - REST_HIP.z)


def lerp3(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ================================================================== bed
B = IX.BED_ANCHOR
DU = IX.DUVET
CORNER_BASE = (DU["x1"] - 0.05, DU["y1"] - 0.05)
_mid = ((IX.HINGE_A[0] + IX.HINGE_B[0]) / 2, (IX.HINGE_A[1] + IX.HINGE_B[1]) / 2)
PULL_BASE = (_mid[0] + IX.HINGE_N[0] * 0.30, _mid[1] + IX.HINGE_N[1] * 0.30)

SIT_HIPS = hips_at(0.38, 0.10, 0.575)
LONG_HIPS = hips_at(0.70, 0.22, 0.575)
LIE_HIPS = hips_at(0.73, 0.17, 0.585)
LIE_ROT = [("X", -88), ("Z", -180)]
FOOT_SIT = [("Z", -90)]
FOOT_LONG = [("X", -70), ("Z", -180)]
FOOT_LIE = [("X", -78), ("Z", -180)]


def bl(p):
    """World point -> bed anchor space."""
    return B.to_local(p)


def bed_hand(kit, s, world_pt, d1, b1, reach=0.075, palm=0.018):
    return kit.grab(s, bl(world_pt), B.dir_local(d1), B.dir_local(b1), reach=reach, palm=palm)


def lying_pose(kit, breath=0.0):
    k = {"hips": LIE_HIPS, "@hips": LIE_ROT, "spine": [("X", 2)], "chest": [("X", -2 + 1.5 * breath)],
         "neck": [("X", 18)], "head": [("X", 7), ("Z", 4)],
         "leg.L": {"pos": (0.64, 1.05, 0.54), "rot": FOOT_LIE, "pole": (0.60, 0.70, 1.4)},
         "leg.R": {"pos": (0.82, 1.05, 0.54), "rot": FOOT_LIE, "pole": (0.86, 0.70, 1.4)},
         "toe.L": [("X", -10)], "toe.R": [("X", -10)],
         "grip.L": "relaxed", "grip.R": "relaxed", "props": ()}
    z = 0.735 + 0.006 * breath
    k["arm.R"] = kit.grab("R", (0.80, -0.14, z), (-1, -0.25, 0), (0, 0, 1), reach=0.07, palm=0.02,
                          pole=(1.25, 0.05, 0.6))
    k["arm.L"] = kit.grab("L", (0.66, -0.06, z), (1, -0.15, 0), (0, 0, 1), reach=0.07, palm=0.02,
                          pole=(0.25, 0.05, 0.6))
    return k


def bed_get_in(kit):
    keys = []
    flap = lambda f: IX.curve_at(IX.BED_FLAP, f)
    stand = {"hips": (0, 0, -0.012), "@hips": [], "spine": [], "chest": [], "neck": [], "head": [],
             "grip.L": "relaxed", "grip.R": "relaxed", "props": (), "toe.L": [], "toe.R": []}
    stand.update(JA.stand_feet())
    stand.update(JA.relaxed_arms(kit, (0, 0, -0.012)))
    keys.append((0, dict(stand)))
    # --- reach for the top edge of the blanket by the corner (her front left): she bends at the
    #     hips and knees, steps her left foot in, and pinches the edge
    corner = lambda a, out=0.0: IX.duvet_surface(CORNER_BASE, a, out)
    STEP_L = {"pos": (JA.STAND_X + 0.10, -0.16, JA.ANK_Z), "rot": [("Z", 18)]}

    def bent(b, lift=0.0):
        return {"hips": (0.05 * b, 0.12 * b, -0.13 * b - 0.012), "@hips": [("X", 30 * b), ("Z", 20 * b)],
                "spine": [("X", 4 + 16 * b), ("Y", -4 * b)], "chest": [("X", 3 + 10 * b), ("Z", 8 * b)],
                "neck": [("X", 4 * b)], "head": [("X", 4 + 8 * b), ("Z", 12 * b), ("Y", 4 * (1 - b))]}
    k = bent(0.55)
    k.update({"grip.L": "open", "leg.L": STEP_L,
              "arm.L": bed_hand(kit, "L", tuple(Vector(corner(0)) + Vector((0, 0, 0.10))),
                                (0.1, 0.6, -1), (-0.6, 0.2, 0.6))})
    keys.append((12, k))
    for f in range(20, 45, 3):
        a = flap(f)
        pt = corner(a, 0.025)
        b = 1 - IX.smooth((f - 26) / 18)
        k = bent(b)
        k.update({"grip.L": "open" if f < 23 else "pinch",
                  "arm.L": bed_hand(kit, "L", pt, (0.1, 0.6, -1 + 1.2 * (1 - b)), (-0.6, 0.2, 0.6))})
        if f >= 38:
            k["leg.L"] = {"pos": (JA.STAND_X + 0.04, -0.06, JA.ANK_Z), "rot": [("Z", 6)]}
        keys.append((f, k))
    # --- flick it over: the arm follows through past the fold line and lets go, so the corner
    #     sails over and lands folded back
    for f, a, b in ((46, 105, 0.25), (48, 140, 0.15)):
        k = bent(b)
        k.update({"grip.L": "pinch" if f < 47 else "open",
                  "@hips": [("X", 30 * b), ("Z", 26)], "chest": [("X", 3 + 10 * b), ("Z", 12)],
                  "arm.L": bed_hand(kit, "L", corner(a, 0.025), (-0.3, -0.5, -0.4), (-0.6, 0.2, 0.6)),
                  "leg.L": {"pos": (JA.STAND_X + 0.04, -0.06, JA.ANK_Z), "rot": [("Z", 6)]}})
        keys.append((f, k))
    # --- arm comes back down
    keys.append((51, {"grip.L": "open", "head": [("X", 6), ("Z", 6)], "chest": [("X", 2), ("Z", 4)],
                      "arm.L": JA.relaxed_arms(kit, (0, 0, -0.015))["arm.L"]}))
    # --- turn her back to the bed and sit
    keys.append((52, {"hips": (0.04, 0.02, -0.02), "@hips": [("Z", -20)], "spine": [("X", 2)],
                      "chest": [("Z", -4)], "head": [("Z", -6)], "grip.L": "relaxed",
                      "leg.R": {"pos": (-0.09, -0.02, JA.ANK_Z), "rot": [("Z", 4)]}}))
    keys.append((56, {"leg.R": {"pos": (-0.09, 0.09, JA.ANK_Z + 0.06), "rot": [("Z", -45)]}}))
    keys.append((60, {"hips": (0.12, 0.08, -0.06), "@hips": [("Z", -55)],
                      "leg.R": {"pos": (-0.07, 0.19, JA.ANK_Z), "rot": FOOT_SIT},
                      "leg.L": {"pos": (0.09, -0.02, JA.ANK_Z), "rot": [("Z", -4)]}}))
    keys.append((64, {"leg.L": {"pos": (0.01, 0.0, JA.ANK_Z + 0.06), "rot": [("Z", -60)]},
                      "hips": (0.22, 0.10, -0.14), "@hips": [("Z", -80)], "spine": [("X", 14)],
                      "chest": [("X", 6)], "head": [("X", -6)]}))
    hand_sit_l = kit.grab("L", (0.44, -0.16, 0.50), (-1, -0.1, -0.15), (0, 0, 1), reach=0.07, palm=0.015)
    hand_sit_r = kit.grab("R", (0.44, 0.36, 0.50), (-1, 0.1, -0.15), (0, 0, 1), reach=0.07, palm=0.015)
    keys.append((68, {"leg.L": {"pos": (-0.07, 0.01, JA.ANK_Z), "rot": FOOT_SIT},
                      "hips": (0.33, 0.115, -0.27), "@hips": [("Z", -90)], "spine": [("X", 16)],
                      "arm.L": hand_sit_l, "arm.R": hand_sit_r, "grip.L": "flat", "grip.R": "flat"}))
    keys.append((76, {"hips": SIT_HIPS, "@hips": [("Z", -90)], "spine": [("X", 4)], "chest": [("X", 2)],
                      "head": [("X", 2)]}))
    # --- swing the legs in and turn to sit along the bed
    keys.append((84, {"hips": SIT_HIPS, "@hips": [("Z", -95), ("Y", 4)], "spine": [("X", -4)],
                      "leg.L": {"pos": (0.02, 0.06, 0.30), "rot": [("X", 20), ("Z", -100)]},
                      "leg.R": {"pos": (0.0, 0.26, 0.34), "rot": [("X", 20), ("Z", -100)]}}))
    keys.append((92, {"hips": lerp3(SIT_HIPS, LONG_HIPS, 0.45), "@hips": [("X", 6), ("Z", -135)],
                      "spine": [("X", -6)],
                      "leg.L": {"pos": (0.25, 0.52, 0.62), "rot": [("X", -30), ("Z", -150)]},
                      "leg.R": {"pos": (0.42, 0.60, 0.66), "rot": [("X", -30), ("Z", -150)]},
                      "arm.L": kit.grab("L", (0.40, 0.10, 0.50), (-0.6, 0.6, -0.2), (0, 0, 1), reach=0.07, palm=0.015),
                      "arm.R": kit.grab("R", (0.62, -0.08, 0.50), (-0.6, -0.6, -0.2), (0, 0, 1), reach=0.07, palm=0.015)}))
    keys.append((100, {"hips": lerp3(SIT_HIPS, LONG_HIPS, 0.85), "@hips": [("X", 4), ("Z", -170)],
                       "leg.L": {"pos": (0.55, 0.95, 0.60), "rot": FOOT_LONG},
                       "leg.R": {"pos": (0.75, 0.97, 0.62), "rot": FOOT_LONG}}))
    keys.append((108, {"hips": LONG_HIPS, "@hips": [("X", 2), ("Z", -180)], "spine": [("X", -6)],
                       "chest": [("X", -2)], "head": [("X", 6)],
                       "leg.L": {"pos": (0.61, 1.08, 0.54), "rot": FOOT_LONG, "pole": (0.58, 0.6, 1.4)},
                       "leg.R": {"pos": (0.79, 1.08, 0.54), "rot": FOOT_LONG, "pole": (0.82, 0.6, 1.4)},
                       "arm.L": kit.grab("L", (0.50, 0.05, 0.50), (0, 1, -0.2), (0, 0, 1), reach=0.07, palm=0.015,
                                         pole=(0.3, 0.3, 0.9)),
                       "arm.R": kit.grab("R", (0.90, 0.05, 0.50), (0, 1, -0.2), (0, 0, 1), reach=0.07, palm=0.015,
                                         pole=(1.1, 0.3, 0.9))}))
    # --- lie back
    keys.append((118, {"hips": lerp3(LONG_HIPS, LIE_HIPS, 0.5), "@hips": [("X", -40), ("Z", -180)],
                       "spine": [("X", 4)], "neck": [("X", 14)], "head": [("X", 8)],
                       "leg.L": {"pos": (0.63, 1.06, 0.54), "rot": FOOT_LIE, "pole": (0.60, 0.7, 1.4)},
                       "leg.R": {"pos": (0.81, 1.06, 0.54), "rot": FOOT_LIE, "pole": (0.84, 0.7, 1.4)},
                       "arm.L": kit.grab("L", (0.47, -0.10, 0.50), (0, 1, -0.2), (0, 0, 1), reach=0.07, palm=0.015,
                                         pole=(0.2, 0.0, 0.9)),
                       "arm.R": kit.grab("R", (0.95, -0.10, 0.50), (0, 1, -0.2), (0, 0, 1), reach=0.07, palm=0.015,
                                         pole=(1.2, 0.0, 0.9))}))
    side_r = kit.grab("R", (0.98, 0.10, 0.52), (0, 1, 0), (0, 0, 1), reach=0.07, palm=0.015, pole=(1.3, 0.0, 0.8))
    side_l = kit.grab("L", (0.48, 0.10, 0.52), (0, 1, 0), (0, 0, 1), reach=0.07, palm=0.015, pole=(0.15, 0.0, 0.8))
    keys.append((132, {"hips": LIE_HIPS, "@hips": LIE_ROT, "spine": [("X", 2)], "chest": [("X", -2)],
                       "neck": [("X", 18)], "head": [("X", 7)], "toe.L": [("X", -10)], "toe.R": [("X", -10)],
                       "arm.L": side_l, "arm.R": side_r, "grip.L": "relaxed", "grip.R": "relaxed"}))
    # --- reach over and pull the cover up
    pull = lambda a: IX.duvet_surface(PULL_BASE, a, 0.0)
    keys.append((144, {"neck": [("X", 30)], "chest": [("X", 6), ("Y", -4)], "grip.R": "open",
                       "arm.R": bed_hand(kit, "R", tuple(Vector(pull(180)) + Vector((0, 0, 0.06))),
                                         (-0.5, -0.5, -0.6), (0, 0, 1))}))
    for f in range(150, 177, 3):
        a = IX.curve_at(IX.BED_FLAP, f)
        keys.append((f, {"grip.R": "cover", "neck": [("X", 30 - 10 * (f - 150) / 26)],
                         "chest": [("X", 6), ("Y", -4)],
                         "arm.R": bed_hand(kit, "R", pull(a), (-0.5, -0.5, -0.6 + 0.4 * (f - 150) / 26), (0, 0, 1))}))
    end = lying_pose(kit)
    keys.append((188, end))
    keys.append((196, end))
    kit.action("BedGetIn", keys, length=196)


def sleep_loop(kit):
    keys = []
    for f in range(0, 121, 20):
        b = math.sin(f / 120 * 2 * math.pi)
        keys.append((f, lying_pose(kit, b)))
    kit.action("SleepLoop", keys, length=120, loop=True)


# ================================================================== fridge
FA = IX.FRIDGE_ANCHOR


def fl(p):
    return FA.to_local(p)


def fridge_grab(kit):
    keys = []
    door = lambda f: IX.curve_at(IX.FRIDGE_DOOR, f)
    stand = {"hips": (0, 0, -0.012), "@hips": [], "spine": [], "chest": [], "neck": [], "head": [],
             "grip.L": "relaxed", "grip.R": "relaxed", "props": (), "toe.L": [], "toe.R": []}
    stand.update(JA.stand_feet())
    stand.update(JA.relaxed_arms(kit, (0, 0, -0.012)))
    keys.append((0, dict(stand)))

    def handle(deg):
        p = IX.door_point(IX.HANDLE_R, IX.HANDLE_OUT, 1.15, deg)
        d, n = IX.door_dirs(deg)
        return kit.grab("L", fl(p), (-n[0], -n[1], 0), (-d[0], -d[1], 0.25), reach=0.08, palm=0.012,
                        pole=(0.45, 0.2, 0.9))
    keys.append((10, {"grip.L": "open", "chest": [("Z", 4)], "head": [("X", 4)],
                      "arm.L": kit.grab("L", (0.15, -0.30, 1.10), (0, -1, 0), (1, 0, 0.25), reach=0.08, palm=0.012)}))
    for f in range(18, 39, 2):
        a = door(f)
        keys.append((f, {"grip.L": "open" if f < 20 else "handle", "arm.L": handle(a),
                         "hips": (0.0, 0.03 * min(a / 40, 1), -0.016), "spine": [("X", -2 * min(a / 40, 1))],
                         "chest": [("Z", 4 + 6 * min(a / 40, 1))]}))
    keys.append((44, {"grip.L": "open", "arm.L": JA.relaxed_arms(kit, (0.02, -0.04, -0.02))["arm.L"]}))
    # --- step in and reach for an apple
    keys.append((46, {"leg.R": {"pos": (-0.092, -0.02, JA.ANK_Z), "rot": [("Z", 4)]}, "grip.L": "relaxed"}))
    keys.append((50, {"leg.R": {"pos": (-0.09, -0.13, JA.ANK_Z + 0.05), "rot": [("Z", 2), ("X", 10)]},
                      "hips": (0.0, -0.05, -0.03)}))
    keys.append((54, {"leg.R": {"pos": (-0.08, -0.24, JA.ANK_Z), "rot": [("Z", 0)]},
                      "hips": (0.02, -0.10, -0.035), "@hips": [("X", 4)], "spine": [("X", 10)],
                      "chest": [("X", 6), ("Z", 8)], "head": [("X", 8), ("Z", 6)], "grip.R": "open",
                      "arm.R": kit.grab("R", (0.10, -0.45, 1.16), (0.3, -1, -0.1), (0.2, 0.1, 1), reach=0.08,
                                        palm=0.03, pole=(-0.5, 0.2, 1.0)),
                      "leg.L": {"pos": (0.092, -0.02, JA.ANK_Z), "rot": [("Z", -4)]}}))
    food = fl((2.48, -1.96, 1.10))
    keys.append((62, {"arm.R": kit.grab("R", food, (0.35, -1, -0.25), (0.1, 0.25, 1), reach=0.07, palm=0.035,
                                        pole=(-0.5, 0.2, 1.0)), "grip.R": "open"}))
    keys.append((65, {"grip.R": "round", "props": ("prop_food",)}))
    keys.append((74, {"arm.R": kit.grab("R", (-0.02, -0.30, 1.06), (0.4, -0.6, 0.3), (0.0, 0.3, 1), reach=0.07,
                                        palm=0.035, pole=(-0.5, 0.3, 0.8)),
                      "hips": (0.01, -0.06, -0.03), "spine": [("X", 6)], "chest": [("X", 2), ("Z", 6)]}))
    keys.append((78, {"leg.R": {"pos": (-0.09, -0.12, JA.ANK_Z + 0.05), "rot": [("Z", 2), ("X", -6)]}}))
    keys.append((84, {"leg.R": {"pos": (-0.092, -0.02, JA.ANK_Z), "rot": [("Z", 4)]},
                      "hips": (0.0, 0.0, -0.014), "@hips": [], "spine": [("X", 1)], "chest": [("Z", 6)],
                      "head": [("X", 2), ("Z", 8)]}))
    # --- swing the door shut with the left hand
    def edge(deg):
        p = IX.door_point(0.585, 0.0, 1.20, deg)
        d, n = IX.door_dirs(deg)
        return kit.grab("L", fl(p), (n[0], n[1], 0), (0, 0, 1), reach=0.07, palm=0.02, pole=(0.6, 0.3, 0.9))
    keys.append((88, {"grip.L": "open", "chest": [("Z", 14)], "head": [("Z", 18)],
                      "arm.L": kit.grab("L", tuple(Vector(fl(IX.door_point(0.6, 0.06, 1.2, 60))) + Vector((0, 0.05, 0))),
                                        (1, 0, 0), (0, 0, 1), reach=0.07, palm=0.02, pole=(0.6, 0.3, 0.9))}))
    for f in range(92, 105, 2):
        keys.append((f, {"grip.L": "handle", "arm.L": edge(door(f)), "chest": [("Z", 14 - 6 * (f - 92) / 12)],
                         "head": [("Z", 18 - 12 * (f - 92) / 12)]}))
    keys.append((108, {"grip.L": "open"}))
    eat0 = eat_pose(kit, 0.0)
    keys.append((122, dict(eat0, **{"arm.L": JA.relaxed_arms(kit, (0.0, 0.0, -0.014))["arm.L"]})))
    keys.append((130, eat0))
    kit.action("FridgeGrab", keys, length=130)


def eat_pose(kit, bite, turn=0.0):
    """bite 0: apple held at the chest, 1: at her mouth."""
    k = {"hips": (0.015, 0.0, -0.014), "@hips": [("Y", -2.5)], "spine": [("Y", 1.5)],
         "chest": [("X", 2 * bite)], "neck": [("X", 4 * bite)], "head": [("X", 4 - 8 * bite), ("Z", 0)],
         "grip.L": "relaxed", "grip.R": "round", "props": ("prop_food",), "toe.L": [], "toe.R": []}
    k.update(JA.stand_feet())
    k["arm.L"] = JA.relaxed_arms(kit, (0.015, 0.0, -0.014))["arm.L"]
    chest = (-0.07, -0.24, 1.07)
    mouth = (-0.008, -0.23, 1.455)
    pos = lerp3(chest, mouth, bite)
    # at the chest the apple rests in her upturned palm; on the way up she turns her wrist so the
    # palm (and the apple in it) faces her mouth and the back of her hand faces away. turn rolls
    # the apple a little between bites so she bites a fresh side.
    d = lerp3((0.5, -0.5, 0.2), (0.12 + turn, 0.0, 1.0), bite)
    b = lerp3((0.0, 0.3, 1.0), (-1.0, -0.15 - turn, 0.0), bite)
    k["arm.R"] = kit.grab("R", pos, d, b, reach=0.07, palm=0.035, pole=(-0.5, 0.35, 0.8))
    return k


def eat(kit):
    keys = []
    for f, b, t in ((0, 0.0, 0.0), (18, 1.0, 0.0), (24, 1.0, 0.0), (34, 0.25, 0.0), (60, 0.15, 0.2), (78, 1.0, 0.2),
                    (84, 1.0, 0.2), (96, 0.2, 0.1), (120, 0.0, 0.0)):
        keys.append((f, eat_pose(kit, b, t)))
    kit.action("Eat", keys, length=120, loop=True)


IX.ANIMS.update({"BedGetIn": bed_get_in, "SleepLoop": sleep_loop, "FridgeGrab": fridge_grab, "Eat": eat})
