"""Interactions: where Juniper stands, what she does, and how the furniture moves with her.

Everything here is pure Python so both builders can use it:
  build_juniper.py  bakes her animations (keys in anchor space, see interaction_anims.py)
  build_room.py     builds the moving furniture parts (duvet fold shape keys, fridge door)
                    and writes the anchor + prop timelines into room_layout.json

Anchor space: Blender metres, origin at the anchor, she faces -Y, Z up.
"""
import math


def v_sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def v_len(a):
    return math.sqrt(sum(x * x for x in a))


def v_norm(a):
    l = v_len(a)
    return tuple(x / l for x in a)


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


class Anchor:
    """Maps world <-> anchor space for one interaction (rotation about Z only)."""

    def __init__(self, pos, facing):
        self.pos = pos
        f = v_norm((facing[0], facing[1]))
        self.th = math.atan2(f[0], -f[1])     # R(th) maps anchor -Y onto the world facing
        self.facing = f

    def to_world(self, p):
        c, s = math.cos(self.th), math.sin(self.th)
        z = p[2] if len(p) > 2 else 0.0
        return (self.pos[0] + c * p[0] - s * p[1], self.pos[1] + s * p[0] + c * p[1], z)

    def to_local(self, p):
        c, s = math.cos(self.th), math.sin(self.th)
        x, y = p[0] - self.pos[0], p[1] - self.pos[1]
        z = p[2] if len(p) > 2 else 0.0
        return (c * x + s * y, -s * x + c * y, z)

    def dir_local(self, d):
        c, s = math.cos(self.th), math.sin(self.th)
        return (c * d[0] + s * d[1], -s * d[0] + c * d[1], d[2] if len(d) > 2 else 0.0)


def curve_at(keys, f):
    """keys: [(frame, value)], eased between keys."""
    if f <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            return lerp(v0, v1, smooth((f - f0) / max(f1 - f0, 1e-6)))
    return keys[-1][1]


# ------------------------------------------------------------------ the bed and its duvet
DUVET = {"x0": -0.13, "x1": 1.53, "y0": 0.33, "y1": 1.97, "z": 0.49, "thick": 0.06}
HINGE_A = (1.53, 1.02)          # fold line across the near top corner
HINGE_B = (0.62, 1.97)
CREASE_R = 0.03
DROOP = 1.1                     # how much the lifted flap sags
FOLD_STEP = 15                  # one shape key every 15 degrees
FOLD_KEYS = list(range(FOLD_STEP, 181, FOLD_STEP))


def _hinge_frame():
    h = v_norm(v_sub(HINGE_B, HINGE_A))
    c = v_sub((DUVET["x1"], DUVET["y1"]), HINGE_A)
    t = c[0] * h[0] + c[1] * h[1]
    n = v_norm((c[0] - h[0] * t, c[1] - h[1] * t))
    return h, n


HINGE_H, HINGE_N = _hinge_frame()


def _fold_profile(a, s):
    """Mid-surface curve of the flap: (distance along n, height, surface angle) at arc length s."""
    if a <= 1e-6 or s <= 0:
        return s, 0.0, 0.0
    Lc = CREASE_R * a
    if s <= Lc:
        th = s / CREASE_R
        return CREASE_R * math.sin(th), CREASE_R * (1 - math.cos(th)), th
    dn, dz = CREASE_R * math.sin(a), CREASE_R * (1 - math.cos(a))
    k = DROOP * math.sin(a)
    steps = max(2, int((s - Lc) / 0.01))
    ds = (s - Lc) / steps
    th = a
    for i in range(steps):
        thm = min(a + k * (i + 0.5) * ds, math.pi)
        dn += math.cos(thm) * ds
        dz += math.sin(thm) * ds
        th = min(a + k * (i + 1) * ds, math.pi)
    return dn, dz, th


def duvet_fold(p, a_deg):
    """Where a duvet vertex p=(x, y, z) goes when the corner flap is folded back by a_deg."""
    x, y, z = p
    d = (x - HINGE_A[0]) * HINGE_N[0] + (y - HINGE_A[1]) * HINGE_N[1]
    if d <= 0 or a_deg <= 0:
        return p
    a = math.radians(a_deg)
    bx, by = x - HINGE_N[0] * d, y - HINGE_N[1] * d
    h = z - DUVET["z"]
    dn, dz, th = _fold_profile(a, d)
    nx, nz = -math.sin(th), math.cos(th)
    lift = 0.006 * math.sin(a / 2)
    return (bx + HINGE_N[0] * (dn + nx * h), by + HINGE_N[1] * (dn + nx * h), DUVET["z"] + dz + nz * h + lift)


def duvet_surface(base_xy, a_deg, out=0.0):
    """Point on the surface that faces up/out at base_xy (the underside once flipped past 90)."""
    side = 1.0 if a_deg < 90 else -1.0
    h = side * (DUVET["thick"] / 2 + out)
    return duvet_fold((base_xy[0], base_xy[1], DUVET["z"] + h), a_deg)


def _capsule(x, y, a, b, r, hgt):
    ab = v_sub(b, a)
    t = ((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / (ab[0] ** 2 + ab[1] ** 2)
    t = min(max(t, 0.0), 1.0)
    d = math.hypot(x - (a[0] + ab[0] * t), y - (a[1] + ab[1] * t))
    return hgt * math.exp(-(d / r) ** 2 * 2.2)


def bump_legs(x, y):
    """Her hips, legs and shoes under the cover (she lies with hips near (1.05, 1.38))."""
    h = _capsule(x, y, (1.05, 1.42), (1.05, 1.05), 0.30, 0.17)          # hips
    for lx in (1.14, 0.96):
        h = max(h, _capsule(x, y, (lx, 1.30), (lx, 0.58), 0.17, 0.165))   # each leg
        h = max(h, _capsule(x, y, (lx, 0.55), (lx, 0.44), 0.15, 0.255))   # feet, toes up
    h = max(h, _capsule(x, y, (1.05, 1.2), (1.05, 0.5), 0.34, 0.13))      # cloth tented between
    return h


def bump_torso(x, y):
    return max(_capsule(x, y, (1.06, 1.40), (1.06, 1.88), 0.29, 0.21) - bump_legs(x, y), 0.0)


# ------------------------------------------------------------------ the fridge door
FRIDGE = {"x0": 2.35, "x1": 2.95, "y_front": -1.87, "y_back": -2.49, "h": 1.8, "door_t": 0.05}
FRIDGE_HINGE = (2.95, -1.87)
FRIDGE_APPLE = (2.48, -1.965, 1.099)    # the apple she takes (centre); her hand closes on it at frame 65
HANDLE_R = 0.52
HANDLE_OUT = 0.05
HANDLE_Z = (0.95, 1.45)


def door_point(r, out, z, deg):
    """Point on the fridge door at radius r from the hinge, 'out' in front of its outer face."""
    th = math.radians(deg)
    d = (-math.cos(th), math.sin(th))
    n = (math.sin(th), math.cos(th))
    return (FRIDGE_HINGE[0] + d[0] * r + n[0] * out, FRIDGE_HINGE[1] + d[1] * r + n[1] * out, z)


def door_dirs(deg):
    th = math.radians(deg)
    return (-math.cos(th), math.sin(th), 0.0), (math.sin(th), math.cos(th), 0.0)


# ------------------------------------------------------------------ living room, desk, shelf, plant, records, window
SOFA_SEAT_Z = 0.52                                  # top of the seat cushions
SOFA_HIPS = (-2.50, -0.75)                          # where her hips settle on the sofa
SOFA_ANCHOR = Anchor((-1.80, -0.75), (-1.0, 0.0))   # in front of the middle of the sofa, facing it
SOFA_NAP_HEAD = (-2.48, -1.80)                      # head on the armrest at the far end

CHAIR = (2.05, 0.0)                                 # chair centre at rest (seat top 0.505)
CHAIR_SEAT_Z = 0.505
CHAIR_BACK_X = 1.83                                 # x of the backrest rail, top at 0.99
DESK_ANCHOR = Anchor((1.92, -0.52), (0.0, 1.0))     # beside the chair, facing along the desk
CHAIR_PULL = -0.30                                  # chair slid out toward the room
CHAIR_IN = 0.04                                     # tucked in while she types
DESK_CHAIR = [(0, 0.0), (18, 0.0), (40, CHAIR_PULL), (84, CHAIR_PULL), (104, CHAIR_IN)]
LAPTOP_KEYS = (2.585, 0.0, 0.79)                    # middle of the keyboard
DESK_MUG = (2.50, 0.285, 0.76)                      # coffee mug on the desk, to the left of the laptop
DESK_MUG_YAW = 100.0                                # world yaw of the mug's handle (+x of the mug frame)
DESK_MUG_SWAP = 110                                 # DeskSitDown frame the desk mug becomes the one in the rig

# the book she reads stands on the fourth shelf, spine out. Book frame (see book_model): X runs
# from the spine into the shelf, Y toward the bookshelf's near end, Z up.
SHELF_BOOK_ORIGIN = (-2.632, 0.88, 1.3775)
SHELF_BOOK_AXES = ((-1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
SHELF_GAP = (0.80, 0.97)      # no other books between these y on that shelf
SHELF_BOOK_SWAP = 16          # frame the held book replaces the one on the shelf
SHELF_ANCHOR = Anchor((-2.20, 0.88), (-1.0, 0.0))

CAN_SPOT = (-2.07, 2.30)                            # watering can on the floor between the plant and the dresser
CAN_SPOUT = (-0.8, -0.6)                            # which way its spout points (world)
CAN_PICK_STAND = (-2.07, 2.04)                      # where she stands to pick it up, facing north
PLANT_POT = (-2.55, 2.15, 0.42)
PLANT_ANCHOR = Anchor((-2.02, 1.72), (-0.6, 0.55))
CAN_SWAP = 38                                       # frame her hand takes the can off the floor
CAN_PICK_YAW = math.degrees(math.atan2(PLANT_ANCHOR.dir_local((0, 1))[0], -PLANT_ANCHOR.dir_local((0, 1))[1]))

import records_model as RM  # noqa: E402
RECORDS_ANCHOR = Anchor((-0.10, -1.90), (0.0, -1.0))   # in front of the sideboard, between deck and crate
# RecordsStart timing (frames): sleeve out of the crate, back in, record on the platter, arm across
REC_PICK, REC_RETURN, REC_PLACE = 30, 130, 206
REC_ARM0, REC_ARM1, REC_LEN = 236, 270, 310
REC_FX = {"kind": "notes", "at": [[x, RM.SB["top"] + RM.SPK[2] * 0.6, y] for x, y in RM.SPEAKERS]}

WINDOW_ANCHOR = Anchor((2.55, 1.05), (1.0, 0.0))     # at the east window, facing out
WINDOW_MULLION = (3.025, 1.25, 0.0)                   # inner face of the steel bar to her left
WINDOW_GLASS_X = 3.04
BROWSE_ANCHOR = Anchor((-2.20, 0.98), (-1.0, 0.0))    # bookshelf, eye-level row just left of the divider
SHELF_SPINE_X = -2.62
SHELF_ROWS = [0.05 + 0.0175 + 0.14, 0.48 + 0.1575, 0.92 + 0.1575, 1.36 + 0.1575, 1.8 + 0.1575]


# ------------------------------------------------------------------ interaction table
BED_ANCHOR = Anchor((1.78, 1.55), (0.0, 1.0))      # beside the bed, facing the headboard
FRIDGE_ANCHOR = Anchor((2.30, -1.38), (0.0, -1.0))

BED_FLAP = [(0, 0.0), (26, 0.0), (44, 70.0), (49, 125.0), (56, 180.0), (150, 180.0), (176, 0.0)]
BED_LEGS = [(0, 0.0), (86, 0.0), (108, 1.0)]
BED_TORSO = [(0, 0.0), (162, 0.0), (180, 1.0)]
FRIDGE_DOOR = [(0, 0.0), (20, 0.0), (38, 40.0), (48, 60.0), (92, 60.0), (104, 22.0), (110, -1.5), (114, 0.0)]

INTERACTIONS = {
    "sofa_sit": {"anchor": SOFA_ANCHOR, "enter": "SofaSitDown", "loop": "SofaSit", "exit": "reverse", "props": []},
    "sofa_nap": {"anchor": SOFA_ANCHOR, "enter": "SofaLieDown", "loop": "SofaNap", "exit": "reverse", "props": []},
    "desk": {"anchor": DESK_ANCHOR, "enter": "DeskSitDown", "loop": "DeskType", "exit": "reverse",
             "props": [{"node": "FURN_chair", "kind": "slide", "dir": (1.0, 0.0, 0.0), "keys": DESK_CHAIR},
                       {"node": "FURN_mug", "kind": "visible",
                        "keys": [(0, 1), (DESK_MUG_SWAP - 1, 1), (DESK_MUG_SWAP, 0)]}]},
    "bed": {"anchor": BED_ANCHOR, "enter": "BedGetIn", "loop": "SleepLoop", "exit": "reverse",
            "props": [{"node": "FURN_bed_duvet", "kind": "fold", "keys": BED_FLAP, "step": FOLD_STEP},
                      {"node": "FURN_bed_duvet", "kind": "blend", "shape": "Legs", "keys": BED_LEGS},
                      {"node": "FURN_bed_duvet", "kind": "blend", "shape": "Torso", "keys": BED_TORSO}]},
    "shelf_read": {"anchor": SHELF_ANCHOR, "enter": "ShelfRead", "loop": "ReadStand", "exit": "reverse",
                   "props": [{"node": "FURN_shelfbook", "kind": "visible",
                              "keys": [(0, 1), (SHELF_BOOK_SWAP - 1, 1), (SHELF_BOOK_SWAP, 0)]}]},
    "window_gaze": {"anchor": WINDOW_ANCHOR, "enter": "WindowStep", "loop": "WindowGaze", "exit": "reverse",
                    "props": []},
    "shelf_browse": {"anchor": BROWSE_ANCHOR, "enter": "ShelfBrowseStart", "loop": "ShelfBrowse", "exit": "reverse",
                     "props": []},
    "water": {"anchor": PLANT_ANCHOR, "enter": "WaterPick", "loop": "WaterPour", "exit": "reverse",
              "props": [{"node": "FURN_wateringcan", "kind": "visible",
                         "keys": [(0, 1), (CAN_SWAP - 1, 1), (CAN_SWAP, 0)]}]},
    "records_listen": {"anchor": RECORDS_ANCHOR, "enter": "RecordsStart", "loop": "RecordsListen", "exit": "reverse",
                       "fx": "notes", "props": []},
    "records_dance": {"anchor": RECORDS_ANCHOR, "enter": "RecordsStart", "loop": "RecordsDance", "exit": "reverse",
                      "fx": "notes", "props": []},
    "fridge": {"anchor": FRIDGE_ANCHOR, "enter": "FridgeGrab", "loop": "Eat", "exit": None,
               "props": [{"node": "FURN_fridge_door", "kind": "yaw", "keys": FRIDGE_DOOR, "sign": -1},
                         {"node": "FURN_fridge_apple", "kind": "visible", "keys": [(0, 1), (64, 1), (65, 0)]}]},
}


# Spots: where you tap on the furniture picks one. offset moves the whole interaction (world x, y);
# mirror plays the mirror-image animations (named <anim>_M), so she can take the other side or lie
# the other way round. at is the point on the furniture that a tap nearest to it chooses.
def _mirror_offset(A, center):
    """Offset that, with the mirrored animation, mirrors the interaction about center along the
    anchor's own x axis."""
    ax = (math.cos(A.th), math.sin(A.th))
    d = (center[0] - A.pos[0]) * ax[0] + (center[1] - A.pos[1]) * ax[1]
    return (2 * d * ax[0], 2 * d * ax[1])


REC_PROPS = [{"node": "FURN_sleeve", "kind": "visible", "keys": [(0, 1), (REC_PICK, 1), (REC_PICK + 1, 0),
                                                                  (REC_RETURN, 0), (REC_RETURN + 1, 1)]},
             {"node": "FURN_vinyl", "kind": "visible", "keys": [(0, 0), (REC_PLACE, 0), (REC_PLACE + 1, 1)]},
             {"node": "FURN_tonearm", "kind": "yaw", "keys": [(0, 0.0), (REC_ARM0, 0.0), (REC_ARM1, RM.PLAY_YAW)]},
             {"node": "FURN_platter", "kind": "spin", "rate": -200.0, "keys": [(0, 0.0)]}]
INTERACTIONS["records_listen"]["props"] = REC_PROPS
INTERACTIONS["records_dance"]["props"] = REC_PROPS

SPOTS = {
    "sofa_sit": [{"offset": (0.0, dy), "at": (-2.5, -0.75 + dy)} for dy in (-0.60, -0.25, 0.04)],
    "sofa_nap": [{"offset": (0.0, 0.0), "at": (-2.5, -1.5)},
                 {"offset": _mirror_offset(SOFA_ANCHOR, (-2.5, -1.0)), "mirror": True, "at": (-2.5, -0.5)}],
    "bed": [{"offset": (0.0, 0.0), "at": (1.1, 1.4)},
            {"offset": _mirror_offset(BED_ANCHOR, (0.7, 1.4)), "mirror": True, "at": (0.3, 1.4)}],
}
MIRRORED = ["SofaLieDown", "SofaNap", "BedGetIn", "SleepLoop"]


def layout_entry(name):
    """JSON-ready description for room_layout.json (Godot coordinates)."""
    it = INTERACTIONS[name]
    A = it["anchor"]
    props = []
    for p in it["props"]:
        q = dict(p)
        q["keys"] = [[f, v] for f, v in p["keys"]]
        if "dir" in q:      # Blender direction -> Godot
            d = q["dir"]
            q["dir"] = [d[0], d[2] if len(d) > 2 else 0.0, -d[1]]
        if "exit_keys" in q:
            q["exit_keys"] = [[f, v] for f, v in q["exit_keys"]]
        props.append(q)
    return {"anchor": [A.pos[0], 0.0, -A.pos[1]], "anchor_dir": [A.facing[0], 0.0, -A.facing[1]],
            "enter": it["enter"], "loop": it["loop"], "exit": it["exit"], "props": props,
            "fx": ({"kind": "notes", "at": [[p[0], p[1], -p[2]] for p in REC_FX["at"]]}
                   if it.get("fx") == "notes" else None),
            "spots": [{"offset": [sp["offset"][0], 0.0, -sp["offset"][1]], "mirror": bool(sp.get("mirror")),
                       "at": [sp["at"][0], -sp["at"][1]]} for sp in SPOTS.get(name, [])]}


ANIMS = {}   # interaction_anims.py registers the baked animations here
