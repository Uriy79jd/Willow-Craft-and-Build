"""Builds the starter loft apartment in Blender and exports it for Godot.

Run (from life-sim/):  /tmp/bpyenv/bin/python tools/build_room.py [--render]
Outputs:
  godot/assets/room.glb           every wall, floor, prop and the garden
  godot/assets/room_layout.json   interaction spots, footprints, walls (Godot coords)
  renders/room_preview.png        Cycles preview (with --render)

Blender is Z-up; glTF/Godot is Y-up:  godot = (bx, bz, -by).
The room interior spans x -3..3, y -2.5..2.5 (Blender). Front wall (camera side) is -y.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from blender_kit import Builder, mat, empty, clear_scene  # noqa: E402
import interactions as IX  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("TEX_DIR", os.path.join(ROOT, "art/textures"))
import blender_kit  # noqa: E402
blender_kit.TEX_DIR = os.environ["TEX_DIR"]

RND = random.Random(42)
WALL_H = 3.0
WT = 0.15  # wall thickness
RX, RY = 3.0, 2.5

clear_scene()
scene = bpy.context.scene

# ------------------------------------------------------------------ palette
M = {}
M["brick"] = mat("Brick", "#ffffff", 0.9, tex="brick_albedo.png", normal="brick_normal.png", normal_strength=0.8)
M["charcoal"] = mat("PlasterCharcoal", "#ffffff", 0.92, tex="charcoal_albedo.png", normal="charcoal_normal.png", normal_strength=0.5)
M["cream"] = mat("PlasterCream", "#ffffff", 0.9, tex="cream_wall_albedo.png", normal="cream_wall_normal.png", normal_strength=0.4)
M["siding"] = mat("Siding", "#ffffff", 0.85, tex="siding.png")
M["cap"] = mat("WallCap", "#2c2b30", 0.9)
M["floor"] = mat("WoodFloor", "#ffffff", 0.65, tex="wood_albedo.png", normal="wood_normal.png", normal_strength=0.7)
M["found"] = mat("Foundation", "#8b847c", 0.95)
M["trim"] = mat("TrimDark", "#26262a", 0.6)
M["steel"] = mat("SteelBlack", "#1d1e22", 0.45, metal=0.6)
M["darkwood"] = mat("DarkWood", "#ffffff", 0.7, tex="darkwood_albedo.png")
M["oak"] = mat("Oak", "#c9955e", 0.6)
M["walnut"] = mat("Walnut", "#6b4632", 0.6)
M["white"] = mat("PaintedWhite", "#efeae2", 0.7)
M["duvet"] = mat("Duvet", "#ffffff", 0.95, tex="duvet.png")
M["sheet"] = mat("Sheet", "#e9e4dc", 0.95)
M["duvet_in"] = mat("DuvetInside", "#f1ebe0", 0.95)
M["fridge_in"] = mat("FridgeInside", "#f4f6f2", 0.5, emit="#fff6e4", emit_strength=0.35)
M["glass"] = mat("ShelfGlass", "#dfe9e6", 0.1)
M["apple"] = mat("AppleRed", "#c2412f", 0.45)
M["milk"] = mat("MilkCarton", "#f4efe4", 0.7)
M["milk_b"] = mat("MilkBlue", "#5d87b5", 0.7)
M["jam"] = mat("JamJar", "#8f2a3e", 0.25)
M["lemon"] = mat("Lemon", "#e8c64a", 0.5)
M["greens"] = mat("Greens", "#6f9a4a", 0.8)
M["bottle"] = mat("BottleGreen", "#4f7f63", 0.2)
M["pillow_y"] = mat("PillowMustard", "#e0b13f", 0.95)
M["pillow_p"] = mat("PillowPlum", "#6d5a86", 0.95)
M["sofa"] = mat("SofaGreen", "#3f6e45", 0.95)
M["cush_o"] = mat("CushionRust", "#c8643b", 0.95)
M["cush_m"] = mat("CushionMustard", "#ddb048", 0.95)
M["cush_r"] = mat("CushionBerry", "#8e2f3c", 0.95)
M["rug1"] = mat("RugLiving", "#ffffff", 1.0, tex="rug_living.png")
M["rug2"] = mat("RugBed", "#ffffff", 1.0, tex="rug_bed.png")
M["terracotta"] = mat("Terracotta", "#c56b48", 0.85)
M["soil"] = mat("Soil", "#3b2a20", 1.0)
M["leaf"] = mat("LeafGreen", "#4f8a3e", 0.7, double=True)
M["leaf2"] = mat("LeafLight", "#79a84a", 0.7, double=True)
M["leaf3"] = mat("LeafDeep", "#2f6b3a", 0.7, double=True)
M["cactus"] = mat("Cactus", "#5f8f52", 0.8)
M["brass"] = mat("Brass", "#d2a85c", 0.3, metal=0.45)
M["bulb"] = mat("BulbWarm", "#fff1d0", 0.4, emit="#ffd9a0", emit_strength=6.0)
M["shade"] = mat("LampShade", "#f4e6cf", 0.8, emit="#ffcf8a", emit_strength=0.6)
M["glass_frame"] = mat("FrameBlack", "#1b1b1e", 0.5)
M["paper"] = mat("Paper", "#f0ebe2", 0.9)
M["print_sun"] = mat("PrintSun", "#ffffff", 0.9, tex="print_sun.png")
M["print_leaf"] = mat("PrintLeaf", "#ffffff", 0.9, tex="print_leaf.png")
M["print_wave"] = mat("PrintWave", "#ffffff", 0.9, tex="print_wave.png")
M["canvas"] = mat("CanvasNight", "#ffffff", 0.9, tex="canvas_night.png")
M["vinyl"] = mat("Vinyl", "#ffffff", 0.4, tex="vinyl.png")
M["fridge"] = mat("FridgeMint", "#a9cfc0", 0.4)
M["counter"] = mat("CounterTop", "#e7e1d6", 0.5)
M["cabinet"] = mat("CabinetSage", "#7e977a", 0.6)
M["chrome"] = mat("Chrome", "#d3d6da", 0.22, metal=0.35)
M["laptop"] = mat("LaptopGrey", "#8b9096", 0.4, metal=0.5)
M["screen"] = mat("ScreenGlow", "#1f2a3a", 0.3, emit="#9cc4e8", emit_strength=1.2)
M["ceramic"] = mat("CeramicWhite", "#f3f0ea", 0.3)
M["ceramic_b"] = mat("CeramicBlue", "#7aa0c4", 0.3)
M["mug"] = mat("MugRust", "#c8643b", 0.4)
M["grass"] = mat("Grass", "#ffffff", 1.0, tex="grass.png")
M["paving"] = mat("Paving", "#ffffff", 0.95, tex="paving.png")
M["bark"] = mat("Bark", "#5a4232", 0.95)
M["foliage"] = mat("TreeFoliage", "#5e8a3f", 0.9)
M["foliage2"] = mat("TreeFoliageLight", "#88a94f", 0.9)
M["fence"] = mat("FenceWood", "#b99470", 0.9)
M["rubber"] = mat("Rubber", "#2a2a2a", 0.9)
M["tan"] = mat("Leather", "#a86a3c", 0.6)
import book_model  # noqa: E402
book_model.make_textures(os.environ["TEX_DIR"])
M["page_edge"] = mat("BookPagesRoom", "#ffffff", 0.95, tex="book_edge.png")
M["gilt"] = mat("BookGilt", "#d8b25e", 0.4, metal=0.5)
BOOK_MATS = [mat(f"Book{i}", c, 0.8) for i, c in enumerate(
    ["#b9483a", "#d9a441", "#3f6e8c", "#6f8f4e", "#e9e2d0", "#7d4e7a", "#2f3a4a", "#c9764b", "#9fb8c9"])]


# ------------------------------------------------------------------ structure
def wall_piece(b, x0, x1, y0, y1, z0, z1, inner_axis, inner_sign, inner_mat, tile=1.2):
    """Box with interior face material, cream siding outside and a dark cap on top."""
    cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
    fs = b.box((cx, cy, cz), (x1 - x0, y1 - y0, z1 - z0), M["siding"], tile=tile)
    for f in fs:
        n = f.normal
        if n.z > 0.9:
            f.material_index = b._mi(M["cap"])
        elif n.z < -0.9:
            f.material_index = b._mi(M["cap"])
        elif n[inner_axis] * inner_sign > 0.9:
            # only the face that lies on the interior plane gets the interior material
            c = f.calc_center_median()
            plane = (RX if inner_axis == 0 else RY) * -inner_sign
            if abs(c[inner_axis] - plane) < 0.01:
                f.material_index = b._mi(inner_mat)
    return fs


def baseboard(b, p0, p1, normal_axis, sign):
    x0, y0 = p0
    x1, y1 = p1
    if normal_axis == 1:
        b.box(((x0 + x1) / 2, y0 + sign * 0.012, 0.05), (abs(x1 - x0), 0.024, 0.1), M["trim"])
    else:
        b.box((x0 + sign * 0.012, (y0 + y1) / 2, 0.05), (0.024, abs(y1 - y0), 0.1), M["trim"])


def build_structure():
    # floor slab
    b = Builder("FLOOR")
    fs = b.box((0, 0, -0.1), (2 * RX + 2 * WT, 2 * RY + 2 * WT, 0.2), M["found"], tile=1.6)
    for f in fs:
        if f.normal.z > 0.9:
            f.material_index = b._mi(M["floor"])
    b.finish()

    # North (back) wall: brick inside, exposed pipe
    b = Builder("WALL_N")
    wall_piece(b, -RX - WT, RX + WT, RY, RY + WT, 0, WALL_H, 1, -1, M["brick"])
    baseboard(b, (-RX, RY), (RX, RY), 1, -1)
    b.tube([(-RX, RY - 0.08, 2.75), (RX, RY - 0.08, 2.75)], 0.035, M["steel"], seg=10)
    for x in (-2.0, 0.0, 2.0):
        b.box((x, RY - 0.04, 2.75), (0.03, 0.08, 0.03), M["steel"])
    b.finish()

    # West (left) wall: charcoal plaster
    b = Builder("WALL_W")
    wall_piece(b, -RX - WT, -RX, -RY, RY, 0, WALL_H, 0, 1, M["charcoal"])
    baseboard(b, (-RX, -RY), (-RX, RY), 0, 1)
    b.finish()

    # East (right) wall: big steel-framed window y -1..2, z 0.7..2.6
    b = Builder("WALL_E")
    wy0, wy1, wz0, wz1 = -1.0, 2.0, 0.65, 2.65
    wall_piece(b, RX, RX + WT, -RY, wy0, 0, WALL_H, 0, -1, M["brick"])
    wall_piece(b, RX, RX + WT, wy1, RY, 0, WALL_H, 0, -1, M["brick"])
    wall_piece(b, RX, RX + WT, wy0, wy1, 0, wz0, 0, -1, M["brick"])
    wall_piece(b, RX, RX + WT, wy0, wy1, wz1, WALL_H, 0, -1, M["brick"])
    baseboard(b, (RX, -RY), (RX, RY), 0, -1)
    # sill
    b.box((RX - 0.04, (wy0 + wy1) / 2, wz0 - 0.02), (0.16, wy1 - wy0 + 0.1, 0.05), M["white"], bevel=0.01)
    # steel frame: outer + 4x3 grid
    fx = RX + 0.05
    t = 0.05
    for z in (wz0, wz1):
        b.box((fx, (wy0 + wy1) / 2, z), (0.06, wy1 - wy0, t), M["steel"])
    for y in (wy0, wy1):
        b.box((fx, y, (wz0 + wz1) / 2), (0.06, t, wz1 - wz0), M["steel"])
    for i in range(1, 4):
        y = wy0 + (wy1 - wy0) * i / 4
        b.box((fx, y, (wz0 + wz1) / 2), (0.05, 0.03, wz1 - wz0), M["steel"])
    for i in range(1, 3):
        z = wz0 + (wz1 - wz0) * i / 3
        b.box((fx, (wy0 + wy1) / 2, z), (0.05, wy1 - wy0, 0.03), M["steel"])
    b.finish()

    # South (front) wall: cream plaster, door x -1.9..-1.05
    b = Builder("WALL_S")
    dx0, dx1, dh = -1.95, -1.05, 2.2
    wall_piece(b, -RX - WT, dx0, -RY - WT, -RY, 0, WALL_H, 1, 1, M["cream"])
    wall_piece(b, dx1, RX + WT, -RY - WT, -RY, 0, WALL_H, 1, 1, M["cream"])
    wall_piece(b, dx0, dx1, -RY - WT, -RY, dh, WALL_H, 1, 1, M["cream"])
    baseboard(b, (-RX, -RY), (dx0, -RY), 1, 1)
    baseboard(b, (dx1, -RY), (RX, -RY), 1, 1)
    # door + frame
    b.box(((dx0 + dx1) / 2, -RY - WT / 2, dh / 2), (dx1 - dx0 - 0.02, 0.05, dh - 0.01), M["walnut"], bevel=0.01)
    for x in (dx0 + 0.03, dx1 - 0.03):
        b.box((x, -RY + 0.01, dh / 2), (0.06, 0.04, dh), M["white"])
    b.box(((dx0 + dx1) / 2, -RY + 0.01, dh + 0.03), (dx1 - dx0 + 0.06, 0.04, 0.06), M["white"])
    b.sphere((dx1 - 0.12, -RY - 0.01, 1.0), (0.03, 0.03, 0.03), M["brass"], seg=10, rings=6)
    # records on the wall
    for i, x in enumerate((-0.6, -0.15, 0.3)):
        b.cyl((x, -RY + 0.012, 1.85 + 0.12 * (i % 2)), 0.16, 0.01, M["vinyl"], seg=24,
              rot=(math.pi / 2, 0, 0), smooth=False)
    b.finish()


# ------------------------------------------------------------------ furniture
LAYOUT = {"interactables": [], "footprints": [], "walls": [], "room": {}}


def G(x, y, z=0.0):
    """Blender -> Godot position."""
    return [round(x, 4), round(z, 4), round(-y, 4)]


def GD(x, y):
    """Blender planar direction -> Godot direction."""
    return [round(x, 4), 0.0, round(-y, 4)]


def foot(name, x0, x1, y0, y1):
    LAYOUT["footprints"].append({"name": name, "min": [x0, -y1], "max": [x1, -y0]})  # Godot x,z


MESHES = {"bed": ["FURN_bed", "FURN_bed_duvet"], "sofa": ["FURN_sofa"], "bookshelf": ["FURN_bookshelf", "FURN_shelfbook"],
          "bigplant": ["FURN_bigplant", "FURN_wateringcan"], "desk": ["FURN_desk", "FURN_chair", "FURN_mug"], "fridge": ["FURN_fridge", "FURN_fridge_door", "FURN_fridge_apple"],
          "records": ["FURN_sideboard", "FURN_platter", "FURN_tonearm", "FURN_sleeve"], "window": []}


def interact(id_, label, focus, stand, actions, use=None, seq=None):
    it = {"id": id_, "label": label, "focus": focus, "stand": stand,
          "use": use or {}, "actions": actions, "meshes": MESHES.get(id_, [])}
    if seq:
        it["seq"] = seq
    LAYOUT["interactables"].append(it)


def act(id_, label, anim, minutes, effects, pose="stand", coins=0, seq=None):
    a = {"id": id_, "label": label, "anim": anim, "minutes": minutes, "effects": effects,
         "pose": pose, "coins": coins}
    if seq:
        a["seq"] = IX.layout_entry(seq)
    return a


def potted_plant(b, x, y, z, size=1.0, kind="leafy", pot=None):
    pot = pot or M["terracotta"]
    s = size
    b.lathe((x, y, z), [(0.06 * s, 0), (0.075 * s, 0.01 * s), (0.09 * s, 0.11 * s), (0.1 * s, 0.13 * s),
                        (0.085 * s, 0.13 * s)], pot, seg=16)
    b.cyl((x, y, z + 0.12 * s), 0.084 * s, 0.01, M["soil"], seg=16)
    if kind == "cactus":
        b.sphere((x, y, z + 0.24 * s), (0.05 * s, 0.05 * s, 0.13 * s), M["cactus"], seg=12, rings=8)
        b.sphere((x + 0.05 * s, y, z + 0.26 * s), (0.025 * s, 0.025 * s, 0.05 * s), M["cactus"], seg=8, rings=6)
        return
    n = 7 if kind == "leafy" else 5
    for i in range(n):
        a = 2 * math.pi * i / n + RND.uniform(-0.3, 0.3)
        el = RND.uniform(0.6, 1.1)
        d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
        base = Vector((x, y, z + 0.12 * s))
        tip = base + d * 0.1 * s
        b.tube([base, base + d * 0.05 * s, tip], 0.006 * s, M["leaf3"], seg=5)
        b.leaf(tip, d + Vector((0, 0, 0.3)), 0.14 * s, 0.07 * s, RND.choice([M["leaf"], M["leaf2"]]),
               bend=0.35, steps=5)


def build_duvet():
    """Quilted duvet as its own mesh, with shape keys for folding the corner back and for her body under it."""
    D = IX.DUVET
    nx, ny = 58, 58
    x0, x1, y0, y1 = D["x0"], D["x1"], D["y0"], D["y1"]
    zm, t = D["z"], D["thick"]
    verts, faces, mats, uvs = [], [], [], []
    top = {}
    bot = {}

    def edge_round(i, j):
        e = min(i, j, nx - i, ny - j)
        return e
    for j in range(ny + 1):
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            y = y0 + (y1 - y0) * j / ny
            e = min(i, j, nx - i, ny - j)
            r = min(e / 2.0, 1.0)
            k = math.sqrt(max(0.0, 1 - (1 - r) ** 2))
            # quilting: soft pillows between stitch lines every ~27 cm
            qx = abs(math.sin(math.pi * (x - x0) / 0.276))
            qy = abs(math.sin(math.pi * (y - y0) / 0.273))
            quilt = 0.012 * (qx * qy) ** 0.6
            wob = 0.004 * math.sin(x * 7.3 + y * 3.1) * math.sin(y * 5.7)
            ht = (t / 2 + quilt + wob) * k
            hb = (t / 2 - 0.005) * k
            # rounded edges pull slightly outward at the rim
            top[(i, j)] = len(verts)
            verts.append((x, y, zm + ht))
            if e == 0:
                bot[(i, j)] = top[(i, j)]
            else:
                bot[(i, j)] = len(verts)
                verts.append((x, y, zm - hb))
    for j in range(ny):
        for i in range(nx):
            q = [top[(i, j)], top[(i + 1, j)], top[(i + 1, j + 1)], top[(i, j + 1)]]
            faces.append(q)
            mats.append(0)
            qb = [bot[(i, j)], bot[(i, j + 1)], bot[(i + 1, j + 1)], bot[(i + 1, j)]]
            faces.append(qb)
            mats.append(1)
    me = bpy.data.meshes.new("FURN_bed_duvet")
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(M["duvet"])
    me.materials.append(M["duvet_in"])
    uv = me.uv_layers.new(name="UVMap")
    for poly, mi in zip(me.polygons, mats):
        poly.material_index = mi
        poly.use_smooth = True
        for li in poly.loop_indices:
            co = verts[me.loops[li].vertex_index]
            uv.data[li].uv = ((co[0] - x0) / 0.55, (co[1] - y0) / 0.55)
    ob = bpy.data.objects.new("FURN_bed_duvet", me)
    scene.collection.objects.link(ob)
    base = ob.shape_key_add(name="Basis")
    flap = [((v[0] - IX.HINGE_A[0]) * IX.HINGE_N[0] + (v[1] - IX.HINGE_A[1]) * IX.HINGE_N[1]) > 0 for v in verts]
    for a in IX.FOLD_KEYS:
        sk = ob.shape_key_add(name=f"Fold{a}")
        for i, v in enumerate(verts):
            sk.data[i].co = IX.duvet_fold(v, a)
    folded = [IX.duvet_fold(v, 180) for v in verts]
    sk = ob.shape_key_add(name="Legs")
    legs_d = []
    for i, v in enumerate(verts):
        if flap[i]:
            d = IX.bump_legs(folded[i][0], folded[i][1]) * 0.9
        else:
            d = IX.bump_legs(v[0], v[1])
        legs_d.append(d)
        sk.data[i].co = (v[0], v[1], v[2] + d)
    sk = ob.shape_key_add(name="Torso")
    for i, v in enumerate(verts):
        if flap[i]:
            want = max(IX.bump_torso(v[0], v[1]) + IX.bump_legs(v[0], v[1]), 0.0)
            d = want - legs_d[i]
        else:
            d = IX.bump_torso(v[0], v[1])
        sk.data[i].co = (v[0], v[1], v[2] + d)
    # mirror-image keys for getting in from the other side of the bed: each vertex takes the shape
    # of its mirror twin, reflected across the middle of the duvet
    cxm = (x0 + x1) / 2
    twin = [0] * len(verts)
    for (i, j), k in top.items():
        twin[k] = top[(nx - i, j)]
    for (i, j), k in bot.items():
        twin[k] = bot[(nx - i, j)]
    for name in [f"Fold{a}" for a in IX.FOLD_KEYS] + ["Legs", "Torso"]:
        src = ob.data.shape_keys.key_blocks[name]
        sk = ob.shape_key_add(name=name.replace("Fold", "FoldM") if name.startswith("Fold") else name + "M")
        for i, v in enumerate(verts):
            c = src.data[twin[i]].co
            sk.data[i].co = (2 * cxm - c[0], c[1], c[2] + (v[2] - verts[twin[i]][2]))
    return ob


def build_bed():
    b = Builder("FURN_bed")
    x0, x1, y0, y1 = -0.1, 1.5, 0.35, 2.45
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    W, L = x1 - x0, y1 - y0
    # frame (dark wood) + legs
    b.box((cx, cy, 0.22), (W, L, 0.16), M["darkwood"], bevel=0.02, tile=0.8)
    for lx in (x0 + 0.06, x1 - 0.06):
        for ly in (y0 + 0.06, y1 - 0.06):
            b.box((lx, ly, 0.07), (0.07, 0.07, 0.14), M["darkwood"], bevel=0.01)
    # upholstered headboard
    b.rbox((cx, y1 - 0.05, 0.75), (W + 0.06, 0.12, 0.9), 0.05, M["tan"], cuts=4)
    # mattress + duvet
    b.rbox((cx, cy - 0.02, 0.38), (W - 0.06, L - 0.12, 0.2), 0.05, M["sheet"], cuts=4)
    # top sheet turned down under the pillows (the duvet is its own moving object)
    b.rbox((cx, y1 - 0.42, 0.485), (W - 0.04, 0.12, 0.025), 0.012, M["sheet"], cuts=3)
    # pillows
    b.rbox((cx - 0.38, y1 - 0.28, 0.58), (0.62, 0.32, 0.13), 0.06, M["pillow_y"], cuts=5, puff=0.03,
           rot=(0.35, 0, 0))
    b.rbox((cx + 0.38, y1 - 0.28, 0.58), (0.62, 0.32, 0.13), 0.06, M["pillow_p"], cuts=5, puff=0.03,
           rot=(0.35, 0, 0))
    b.rbox((cx + 0.15, y1 - 0.5, 0.6), (0.4, 0.24, 0.1), 0.05, M["sheet"], cuts=4, puff=0.02,
           rot=(0.25, 0, 0.2))
    b.finish()
    # bed rug
    b = Builder("DECO_bedrug")
    b.box((cx, 0.9, 0.006), (2.3, 1.6, 0.012), M["rug2"])
    fs = list(b.bm.faces)
    for f in fs:
        if f.normal.z > 0.9:
            for l, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
                l[b.uv].uv = uv
    b.finish()
    build_duvet()
    foot("bed", x0, x1, y0, y1)
    A = IX.BED_ANCHOR.pos
    interact("bed", "Bed", G(cx, cy, 0.5), G(A[0], A[1]),
             [act("sleep", "Sleep", "Sleep", 480, {"energy": 12.0, "comfort": 3.0}, "lie"),
              act("rest", "Lie down and rest", "Sleep", 45, {"energy": 4.0, "comfort": 10.0}, "lie")],
             use={"lie_feet": G(cx + 0.1, y0 + 0.25, 0.53), "lie_head_dir": GD(0, 1)},
             seq=IX.layout_entry("bed"))

    # nightstand + orb lamp
    b = Builder("FURN_nightstand")
    nx, ny = 1.9, 2.25
    b.box((nx, ny, 0.27), (0.5, 0.4, 0.5), M["walnut"], bevel=0.015)
    b.box((nx, ny - 0.2, 0.32), (0.44, 0.01, 0.16), M["oak"])
    b.sphere((nx, ny - 0.215, 0.32), (0.02, 0.02, 0.02), M["brass"], seg=8, rings=6)
    b.cyl((nx + 0.08, ny + 0.02, 0.54), 0.06, 0.02, M["brass"], seg=16)
    b.cyl((nx + 0.08, ny + 0.02, 0.62), 0.008, 0.16, M["brass"], seg=8)
    b.sphere((nx + 0.08, ny + 0.02, 0.76), (0.09, 0.09, 0.09), M["bulb"], seg=20, rings=12)
    b.tube([(nx + 0.08 + 0.12 * math.cos(a), ny + 0.02 + 0.12 * math.sin(a) * 0.4,
             0.76 + 0.12 * math.sin(a)) for a in [i * math.pi / 12 for i in range(25)]], 0.006, M["brass"], seg=6)
    b.lathe((nx - 0.12, ny + 0.05, 0.52), [(0.04, 0), (0.045, 0.09), (0.04, 0.1)], M["mug"], seg=14)
    b.box((nx - 0.1, ny - 0.08, 0.53), (0.16, 0.11, 0.03), BOOK_MATS[1], bevel=0.004)
    b.finish()
    foot("nightstand", nx - 0.25, nx + 0.25, ny - 0.2, ny + 0.2)
    LAYOUT["lamps"] = [{"pos": G(nx + 0.08, ny + 0.02, 0.8), "color": [1.0, 0.78, 0.5], "energy": 1.6, "range": 4.0}]


def build_dresser():
    b = Builder("FURN_dresser")
    x0, x1, y0, y1 = -1.9, -0.7, 2.02, 2.45
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    b.box((cx, cy, 0.42), (x1 - x0, y1 - y0, 0.72), M["darkwood"], bevel=0.015, tile=0.8)
    for i, z in enumerate((0.25, 0.58)):
        b.box((cx, y0 - 0.005, z), (x1 - x0 - 0.08, 0.02, 0.28), M["walnut"], bevel=0.008)
        b.tube([(cx - 0.18, y0 - 0.03, z + 0.05), (cx - 0.18, y0 - 0.05, z + 0.05),
                (cx + 0.18, y0 - 0.05, z + 0.05), (cx + 0.18, y0 - 0.03, z + 0.05)], 0.008, M["brass"], seg=6)
    for lx in (x0 + 0.05, x1 - 0.05):
        b.box((lx, cy, 0.03), (0.04, 0.3, 0.06), M["steel"])
    top = 0.78
    potted_plant(b, x0 + 0.2, cy, top, 1.0, "leafy")
    potted_plant(b, x0 + 0.42, cy + 0.02, top, 0.8, "cactus")
    for i in range(3):
        b.box((x1 - 0.25, cy, top + 0.025 + i * 0.035), (0.26 - i * 0.02, 0.19, 0.033), BOOK_MATS[i + 2],
              bevel=0.004, rot=0.1 * i)
    b.lathe((x1 - 0.55, cy + 0.05, top), [(0.05, 0), (0.07, 0.08), (0.04, 0.2), (0.05, 0.24)], M["ceramic_b"], seg=16)
    b.finish()
    foot("dresser", x0, x1, y0, y1)
    # framed prints above
    b = Builder("DECO_prints")
    for (x, z, w, h, m) in ((-1.75, 1.6, 0.42, 0.55, M["print_sun"]), (-1.25, 1.75, 0.38, 0.48, M["print_leaf"]),
                            (-0.8, 1.55, 0.4, 0.5, M["print_wave"])):
        b.box((x, RY - 0.015, z), (w + 0.05, 0.03, h + 0.05), M["glass_frame"])
        b.plane((x, RY - 0.032, z), w - 0.02, h - 0.02, m, normal="-y")
    b.finish()


def shelf_book(b, xf, y, z, d, t, h, cm, lean=0.0):
    """A hardback standing on a shelf, spine out at xf: boards, page block, rounded spine, gilt bands.
    y is its near side, z the shelf top."""
    cy, cz = y + t / 2, z + h / 2
    c, sn = math.cos(lean), math.sin(lean)

    def at(dx, dy, dz):
        return (xf - d / 2 + dx, cy + dy * c - dz * sn, cz + dy * sn + dz * c)
    r = (lean, 0, 0)
    bd = 0.0028
    for sg in (-1, 1):       # boards
        b.box(at(0.0, sg * (t / 2 - bd / 2), 0.0), (d, bd, h), cm, bevel=0.0008, rot=r)
    o = 0.004                # page block, set in from the board edges
    b.box(at(-o / 2, 0.0, 0.0), (d - o - 0.006, t - 2 * bd, h - 2 * o), M["page_edge"], rot=r)
    b.box(at(d / 2 - 0.003, 0.0, 0.0), (0.008, t + 0.0012, h), cm, bevel=0.0025, rot=r)   # spine
    nb = 2 if h > 0.26 else 1
    for k in range(nb):      # raised bands near the ends of the spine
        for zz in (h / 2 - 0.025 - k * 0.012, -h / 2 + 0.025 + k * 0.012):
            b.box(at(d / 2 + 0.0012, 0.0, zz), (0.002, t * 0.9, 0.0035), M["gilt"], rot=r)
    if RND.random() < 0.55:  # a title plate
        b.box(at(d / 2 + 0.0012, 0.0, h * 0.12), (0.002, t * 0.62, h * 0.22),
              RND.choice(BOOK_MATS[4:5] + [M["gilt"]]), rot=r)


def build_bookshelf():
    b = Builder("FURN_bookshelf")
    x0, x1, y0, y1 = -2.98, -2.6, 0.3, 1.9
    H = 2.3
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    # sides, back, shelves (black steel + oak shelves)
    for y in (y0 + 0.02, y1 - 0.02, cy):
        b.box((cx, y, H / 2), (x1 - x0, 0.04, H), M["steel"])
    shelves = [0.05, 0.48, 0.92, 1.36, 1.8, 2.26]
    for z in shelves:
        b.box((cx, cy, z), (x1 - x0, y1 - y0, 0.035), M["oak"], bevel=0.005)
    # books
    for si, z in enumerate(shelves[:-1]):
        for (ya, yb) in ((y0 + 0.05, cy - 0.03), (cy + 0.03, y1 - 0.05)):
            y = ya
            while y < yb - 0.05:
                if RND.random() < 0.12:
                    y += RND.uniform(0.06, 0.15)
                    continue
                t = RND.uniform(0.025, 0.05)
                h = RND.uniform(0.22, 0.34)
                d = RND.uniform(0.18, 0.24)
                if y + t > yb:
                    break
                if si == 3 and y + t > IX.SHELF_GAP[0] and y < IX.SHELF_GAP[1]:
                    y = IX.SHELF_GAP[1]      # the space round the book she reads
                    continue
                lean = RND.uniform(-0.08, 0.08) if RND.random() < 0.15 else 0
                shelf_book(b, x1 - 0.02, y, z + 0.0175, d, t, h, RND.choice(BOOK_MATS), lean)
                y += t + 0.004
            # occasional decor in gaps
        if si in (1, 3):
            potted_plant(b, x1 - 0.12, cy + 0.08 * (si - 2), z + 0.02, 0.7, "leafy")
    b.finish()
    # the book she takes down to read: the same detailed book she holds
    from mathutils import Matrix as Mx
    o, (X, Y, Z) = IX.SHELF_BOOK_ORIGIN, IX.SHELF_BOOK_AXES
    T = Mx(((X[0], Y[0], Z[0], o[0]), (X[1], Y[1], Z[1], o[1]), (X[2], Y[2], Z[2], o[2]), (0, 0, 0, 1)))
    book_model.build_object("FURN_shelfbook", book_model.materials(mat), rigged=False, matrix=T)
    foot("bookshelf", x0, x1 + 0.05, y0, y1)
    interact("bookshelf", "Bookshelf", G(cx, cy, 1.0), G(*IX.SHELF_ANCHOR.pos),
             [act("read", "Read a book", "Read", 60, {"fun": 14.0, "comfort": 4.0}, seq="shelf_read"),
              act("browse", "Browse the books", "Idle", 15, {"fun": 6.0}, seq="shelf_browse")],
             use={"facing": GD(-1, 0)})

    # big canvas above sofa on west wall
    b = Builder("DECO_canvas")
    b.box((-RX + 0.02, -1.0, 1.75), (0.04, 1.0, 1.25), M["white"], bevel=0.005)
    b.plane((-RX + 0.045, -1.0, 1.75), 0.92, 1.18, M["canvas"], normal="+x")
    b.finish()


def build_living():
    # sofa against west wall, facing +x
    b = Builder("FURN_sofa")
    x0, x1, y0, y1 = -2.95, -2.1, -2.0, 0.0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    L = y1 - y0
    b.rbox((cx, cy, 0.26), (x1 - x0, L, 0.2), 0.04, M["sofa"], cuts=4)  # base
    b.rbox((x0 + 0.13, cy, 0.6), (0.24, L, 0.55), 0.08, M["sofa"], cuts=5, puff=0.02,
           rot=(0, -0.08, 0))  # back
    for y in (y0 + 0.1, y1 - 0.1):  # arms
        b.rbox((cx, y, 0.45), (x1 - x0, 0.2, 0.42), 0.08, M["sofa"], cuts=4)
    for i in range(2):  # seat cushions
        y = y0 + 0.22 + (L - 0.44) * (i + 0.5) / 2
        b.rbox((cx + 0.08, y, 0.43), (x1 - x0 - 0.2, (L - 0.44) / 2 - 0.02, 0.16), 0.06, M["sofa"], cuts=5,
               puff=0.02)
    # throw pillows tucked into the corners against the arms, so all three seats are free to sit on
    for (x, y, z, m, r, sz) in ((x0 + 0.30, -1.70, 0.68, M["cush_o"], 0.35, 0.40),
                                (x0 + 0.27, -0.19, 0.70, M["cush_m"], -0.40, 0.36),
                                (x0 + 0.36, -0.29, 0.66, M["cush_r"], -0.20, 0.38)):
        b.rbox((x, y, z), (0.14, sz, sz), 0.07, m, cuts=5, puff=0.03, rot=(r, -0.25, 0))
    for y in (y0 + 0.08, y1 - 0.08):
        for x in (x0 + 0.08, x1 - 0.08):
            b.lathe((x, y, 0.0), [(0.02, 0), (0.025, 0.16)], M["walnut"], seg=8)
    b.box((cx + 0.1, y1 - 0.4, 0.52), (0.4, 0.5, 0.02), mat("Throw", "#e9d5b3", 0.95), bevel=0.01, rot=0.2)
    b.finish()
    foot("sofa", x0, x1, y0, y1)
    interact("sofa", "Sofa", G(cx, cy, 0.5), G(IX.SOFA_ANCHOR.pos[0], IX.SOFA_ANCHOR.pos[1]),
             [act("sit", "Sit and relax", "Sit", 60, {"comfort": 16.0, "fun": 2.0}, "sit", seq="sofa_sit"),
              act("nap", "Take a nap", "Sleep", 90, {"energy": 7.0, "comfort": 6.0}, "lie", seq="sofa_nap")],
             use={"sit_root": G(-2.42, -1.0), "facing": GD(1, 0),
                  "lie_feet": G(-2.45, -1.75, 0.5), "lie_head_dir": GD(0, 1)})

    # rug + coffee table with tea set
    b = Builder("DECO_rug")
    b.box((-1.45, -1.0, 0.006), (2.4, 2.4, 0.012), M["rug1"])
    for f in b.bm.faces:
        if f.normal.z > 0.9:
            for l, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
                l[b.uv].uv = uv
    b.finish()
    b = Builder("FURN_coffeetable")
    tx, ty = -1.4, -1.0
    b.box((tx, ty, 0.4), (0.65, 1.0, 0.05), M["oak"], bevel=0.015)
    b.box((tx, ty, 0.14), (0.6, 0.95, 0.025), M["oak"], bevel=0.008)
    for x in (tx - 0.28, tx + 0.28):
        for y in (ty - 0.44, ty + 0.44):
            b.box((x, y, 0.2), (0.035, 0.035, 0.38), M["steel"])
    # teapot (lathe) + spout + handle, two cups
    tz = 0.425
    b.lathe((tx, ty - 0.1, tz), [(0.05, 0), (0.09, 0.03), (0.1, 0.07), (0.085, 0.12), (0.04, 0.14),
                                  (0.045, 0.15), (0.0, 0.165)], M["ceramic"], seg=20, close_top=False)
    b.sphere((tx, ty - 0.1, tz + 0.175), (0.015, 0.015, 0.015), M["ceramic"], seg=8, rings=6)
    b.tube([(tx + 0.08, ty - 0.1, tz + 0.06), (tx + 0.13, ty - 0.1, tz + 0.09), (tx + 0.16, ty - 0.1, tz + 0.13)],
           0.014, M["ceramic"], seg=8, r_end=0.008)
    b.tube([(tx - 0.08, ty - 0.1, tz + 0.11), (tx - 0.14, ty - 0.1, tz + 0.1), (tx - 0.14, ty - 0.1, tz + 0.04),
            (tx - 0.09, ty - 0.1, tz + 0.03)], 0.008, M["ceramic"], seg=6)
    b.cyl((tx, ty - 0.1, tz - 0.004), 0.16, 0.008, M["oak"], seg=24)
    for (dx, dy) in ((0.15, 0.2), (-0.12, 0.25)):
        b.lathe((tx + dx, ty + dy, tz), [(0.03, 0), (0.045, 0.05), (0.047, 0.055)], M["ceramic_b"], seg=14)
        b.cyl((tx + dx, ty + dy, tz + 0.045), 0.04, 0.004, mat("Tea", "#8a5a2b", 0.2), seg=14)
    b.box((tx + 0.12, ty + 0.35, tz + 0.012), (0.2, 0.26, 0.025), BOOK_MATS[4], bevel=0.004, rot=0.3)
    b.finish()
    foot("coffeetable", tx - 0.33, tx + 0.33, ty - 0.5, ty + 0.5)

    # floor lamp in the corner
    b = Builder("FURN_floorlamp")
    lx, ly = -2.72, -2.25
    b.cyl((lx, ly, 0.015), 0.16, 0.03, M["steel"], seg=20)
    b.cyl((lx, ly, 0.8), 0.012, 1.6, M["brass"], seg=8)
    for i in range(4):
        z = 0.95 + i * 0.22
        a = 0.6 + i * 0.9
        px, py = lx + 0.16 * math.cos(a), ly + 0.16 * math.sin(a)
        b.tube([(lx, ly, z - 0.05), (px, py, z)], 0.008, M["brass"], seg=6)
        b.sphere((px, py, z + 0.03), (0.065, 0.065, 0.065), M["bulb"], seg=14, rings=8)
    b.finish()
    foot("floorlamp", lx - 0.2, lx + 0.25, ly - 0.2, ly + 0.25)
    LAYOUT["lamps"].append({"pos": G(lx, ly, 1.4), "color": [1.0, 0.8, 0.55], "energy": 2.2, "range": 5.0})

    # big monstera-style plant in the back-left corner
    b = Builder("FURN_bigplant")
    px, py = -2.55, 2.15
    b.lathe((px, py, 0), [(0.16, 0), (0.2, 0.05), (0.22, 0.4), (0.2, 0.42)], M["ceramic"], seg=24)
    b.cyl((px, py, 0.39), 0.19, 0.02, M["soil"], seg=20)
    for i in range(11):
        a = 2 * math.pi * i / 11 + RND.uniform(-0.2, 0.2)
        h = RND.uniform(0.5, 1.2)
        el = RND.uniform(0.2, 0.7)
        base = Vector((px, py, 0.4))
        tip = base + Vector((math.cos(a) * 0.35, math.sin(a) * 0.35, h))
        mid = base.lerp(tip, 0.5) + Vector((0, 0, 0.1))
        b.tube([base, mid, tip], 0.012, M["leaf3"], seg=6)
        d = Vector((math.cos(a), math.sin(a), -el))
        b.leaf(tip, d, RND.uniform(0.35, 0.5), RND.uniform(0.28, 0.38), RND.choice([M["leaf"], M["leaf3"]]),
               bend=0.25, steps=7)
    b.finish()
    foot("bigplant", px - 0.3, px + 0.3, py - 0.3, py + 0.3)
    # the enamel watering can waiting on the floor beside it (she picks this one up)
    import can_model
    can_model.make_textures(os.environ["TEX_DIR"])
    CC = can_model.materials(mat, os.environ["TEX_DIR"])
    Mc = Matrix.Translation((IX.CAN_SPOT[0], IX.CAN_SPOT[1], 0.0)) @ Matrix.Rotation(
        math.atan2(IX.CAN_SPOUT[1], IX.CAN_SPOUT[0]), 4, "Z")
    b = Builder("FURN_wateringcan")
    can_model.geometry(b, CC, Mc, with_water=False)
    b.finish()
    act_water = act("water", "Water the plant", "WaterPour", 10, {"fun": 10.0, "comfort": 6.0}, seq="water")
    interact("bigplant", "Fiddle plant", G(px, py, 0.9), G(*IX.PLANT_ANCHOR.pos),
             [act_water], use={"facing": GD(-0.6, 0.55)})


def build_desk():
    b = Builder("FURN_desk")
    x0, x1, y0, y1 = 2.35, 2.95, -0.6, 0.6
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    b.box((cx, cy, 0.74), (x1 - x0, y1 - y0, 0.04), M["oak"], bevel=0.01)
    for y in (y0 + 0.04, y1 - 0.04):
        b.box((cx, y, 0.37), (x1 - x0 - 0.06, 0.04, 0.72), M["steel"])
    b.box((x1 - 0.05, cy, 0.62), (0.03, y1 - y0 - 0.08, 0.2), M["steel"])
    # laptop facing -x (toward the chair)
    lx = cx - 0.05
    b.box((lx, cy, 0.77), (0.26, 0.36, 0.015), M["laptop"], bevel=0.004)
    b.box((lx + 0.13, cy, 0.89), (0.012, 0.36, 0.24), M["laptop"], bevel=0.004, rot=(0, -0.25, 0))
    b.plane((lx + 0.12, cy, 0.89), 0.33, 0.21, M["screen"], normal="-x", rot=(0, -0.25, 0))
    potted_plant(b, cx + 0.12, cy - 0.45, 0.76, 0.8, "leafy")
    # desk lamp
    b.cyl((cx + 0.15, cy + 0.32, 0.77), 0.05, 0.02, M["steel"], seg=12)
    b.tube([(cx + 0.15, cy + 0.32, 0.78), (cx + 0.15, cy + 0.3, 1.05), (cx + 0.0, cy + 0.2, 1.12)], 0.008,
           M["steel"], seg=6)
    b.cyl((cx - 0.02, cy + 0.19, 1.08), 0.06, 0.1, M["cush_m"], seg=14, r2=0.025, rot=(0.6, 0.3, 0))
    b.finish()
    # her coffee mug: its own object, so it can hide while the one in her hand is shown
    import mug_model
    from mathutils import Matrix
    mug_model.make_textures(os.environ["TEX_DIR"])
    MC = mug_model.materials(mat, os.environ["TEX_DIR"])
    b = Builder("FURN_mug")
    mug_model.geometry(b, MC, Matrix.Translation(IX.DESK_MUG) @ Matrix.Rotation(math.radians(IX.DESK_MUG_YAW), 4, "Z"))
    b.finish()
    # chair (separate so it can be skipped in footprints)
    b = Builder("FURN_chair")
    chx, chy = 2.05, 0.0
    b.rbox((chx, chy, 0.47), (0.46, 0.46, 0.07), 0.03, M["tan"], cuts=4, puff=0.01)
    b.rbox((chx - 0.22, chy, 0.78), (0.05, 0.42, 0.42), 0.02, M["tan"], cuts=3, rot=(0, -0.1, 0))
    for (dx, dy) in ((-0.18, -0.18), (-0.18, 0.18), (0.18, -0.18), (0.18, 0.18)):
        b.box((chx + dx, chy + dy, 0.22), (0.035, 0.035, 0.44), M["walnut"])
    b.finish()
    foot("desk", x0, x1, y0, y1)
    interact("desk", "Desk", G(cx, cy, 0.8), G(IX.DESK_ANCHOR.pos[0], IX.DESK_ANCHOR.pos[1]),
             [act("browse", "Browse the web", "SitType", 45, {"fun": 10.0}, "sit"),
              act("work", "Freelance illustration", "SitType", 120, {"fun": -3.0, "energy": -3.0}, "sit", 90)],
             use={"sit_root": G(2.12, 0.0), "facing": GD(1, 0)}, seq=IX.layout_entry("desk"))
    interact("window", "Window", G(RX, 0.5, 1.6), G(1.9, 0.9),
             [act("gaze", "Look outside", "Idle", 15, {"comfort": 10.0, "fun": 3.0}, seq="window_gaze")],
             use={"facing": GD(1, 0)})


def build_kitchen():
    import kitchen_model
    kitchen_model.build(Builder, M, mat, RND, os.environ["TEX_DIR"])
    # fridge: open box with shelves and food, plus a door that swings on its left hinge
    F = IX.FRIDGE
    fx0, fx1 = F["x0"], F["x1"]
    fcx = (fx0 + fx1) / 2
    yb, yf = F["y_back"], F["y_front"] - F["door_t"]
    H, wt = F["h"], 0.035
    b = Builder("FURN_fridge")
    b.box((fcx, (yb + yf) / 2, 0.025), (fx1 - fx0, yf - yb, 0.05), M["fridge"], bevel=0.01)
    b.box((fcx, (yb + yf) / 2, H - 0.025), (fx1 - fx0, yf - yb, 0.05), M["fridge"], bevel=0.02)
    for x in (fx0 + wt / 2, fx1 - wt / 2):
        b.box((x, (yb + yf) / 2, H / 2), (wt, yf - yb, H), M["fridge"], bevel=0.01)
    b.box((fcx, yb + wt / 2, H / 2), (fx1 - fx0, wt, H), M["fridge"], bevel=0.01)
    # white lit lining
    ix0, ix1 = fx0 + wt, fx1 - wt
    b.box((fcx, yb + wt + 0.003, H / 2), (ix1 - ix0, 0.006, H - 0.1), M["fridge_in"])
    for x in (ix0 + 0.003, ix1 - 0.003):
        b.box((x, (yb + yf) / 2, H / 2), (0.006, yf - yb - wt, H - 0.1), M["fridge_in"])
    b.box((fcx, (yb + yf) / 2, 0.053), (ix1 - ix0, yf - yb - wt, 0.006), M["fridge_in"])
    for z in (0.42, 0.78, 1.06, 1.36):
        b.box((fcx, (yb + yf) / 2, z), (ix1 - ix0, yf - yb - wt - 0.02, 0.01), M["glass"])
    # freezer divider + drawer
    b.box((fcx, (yb + yf) / 2, 1.5), (ix1 - ix0, yf - yb - wt, 0.03), M["fridge"])
    b.box((fcx, yf - 0.2, 0.22), (ix1 - ix0 - 0.02, 0.36, 0.3), M["glass"], bevel=0.01)
    for k in range(4):
        b.sphere((fx0 + 0.13 + k * 0.1, yf - 0.22, 0.2), (0.05, 0.04, 0.035), M["greens"], seg=10, rings=6)
    # food on the shelves, everything modelled: apples, a jam jar, milk, cheese, butter, eggs, leftovers
    import food_model
    FM = food_model.materials(mat)
    zs = {"top": 1.065, "mid": 0.785, "low": 0.425}
    xi0 = ix0 + 0.01
    for (x, y) in ((0.2, 0.08), (0.16, 0.17), (0.25, 0.16)):
        food_model.apple(b, FM, (fx0 + x, yf - y, zs["top"]), leaf=False)
    # a jam jar with a gingham lid and a handwritten label
    jx, jy = fx0 + 0.42, yf - 0.16
    b.lathe((jx, jy, zs["top"]), [(0.044, 0), (0.05, 0.008), (0.05, 0.09), (0.042, 0.1), (0.042, 0.11)], M["glass"], seg=16)
    b.lathe((jx, jy, zs["top"] + 0.004), [(0.046, 0), (0.047, 0.08), (0.0, 0.082)], M["jam"], seg=16)
    b.cyl((jx, jy, zs["top"] + 0.118), 0.047, 0.018, M["cush_r"], seg=16)
    b.box((jx, jy + 0.0505, zs["top"] + 0.05), (0.05, 0.002, 0.035), M["paper"])
    # cheese wedge with holes, on a little board
    cx_, cy_ = fx0 + 0.32, yf - 0.33
    b.box((cx_, cy_, zs["top"] + 0.006), (0.16, 0.11, 0.012), M["oak"], bevel=0.003)
    b.box((cx_, cy_, zs["top"] + 0.04), (0.1, 0.07, 0.055), M["lemon"], bevel=0.004, rot=(0, 0, 0.5))
    for (dx, dz) in ((-0.01, 0.03), (0.02, 0.05)):
        b.sphere((cx_ + dx, cy_ - 0.04, zs["top"] + dz), (0.008, 0.006, 0.008), M["jam"], seg=8, rings=5)
    # milk bottle with a foil cap, juice carton, butter dish
    mx_, my_ = fx0 + 0.38, yf - 0.2
    b.lathe((mx_, my_, zs["mid"]), [(0.035, 0), (0.038, 0.01), (0.038, 0.13), (0.022, 0.18), (0.02, 0.21)], M["milk"], seg=16)
    b.cyl((mx_, my_, zs["mid"] + 0.215), 0.021, 0.012, M["milk_b"], seg=14)
    b.box((mx_, my_ + 0.0385, zs["mid"] + 0.07), (0.04, 0.002, 0.05), M["milk_b"])
    b.box((fx0 + 0.15, yf - 0.32, zs["mid"] + 0.12), (0.08, 0.08, 0.24), M["lemon"], bevel=0.004)
    b.box((fx0 + 0.15, yf - 0.32, zs["mid"] + 0.255), (0.08, 0.015, 0.03), M["lemon"], bevel=0.002, rot=(0.0, 0, 0))
    b.box((fx0 + 0.15, yf - 0.279, zs["mid"] + 0.11), (0.06, 0.002, 0.08), M["cush_o"])
    b.box((fx0 + 0.16, yf - 0.14, zs["mid"] + 0.015), (0.14, 0.08, 0.03), M["ceramic"], bevel=0.006)
    b.lathe((fx0 + 0.16, yf - 0.14, zs["mid"] + 0.03), [(0.06, 0), (0.05, 0.03), (0.0, 0.036)], M["glass"], seg=14)
    b.box((fx0 + 0.16, yf - 0.14, zs["mid"] + 0.042), (0.08, 0.04, 0.02), M["lemon"], bevel=0.004)
    # leftovers in glass boxes with snap lids, and a lemon or two
    for k, (x, food) in enumerate(((0.16, M["cush_o"]), (0.4, M["greens"]))):
        b.box((fx0 + x, yf - 0.22, zs["low"] + 0.035), (0.18, 0.14, 0.07), M["glass"], bevel=0.008)
        b.box((fx0 + x, yf - 0.22, zs["low"] + 0.028), (0.16, 0.12, 0.05), food, bevel=0.01)
        b.box((fx0 + x, yf - 0.22, zs["low"] + 0.075), (0.185, 0.145, 0.012), M["milk_b"] if k else M["cush_r"], bevel=0.005)
    for k in range(2):
        b.sphere((fx0 + 0.3 + k * 0.07, yf - 0.08, zs["low"] + 0.03), (0.03, 0.035, 0.028), M["lemon"], seg=10, rings=6)
    # shelf fronts: a thin chrome trim on each glass shelf
    for z in (0.42, 0.78, 1.06, 1.36):
        b.box((fcx, yf - 0.015, z), (ix1 - ix0, 0.012, 0.016), M["chrome"])
    # a little light at the top, and the freezer's ice tray
    b.box((fcx, yb + 0.06, 1.47), (0.12, 0.05, 0.02), M["bulb"])
    b.box((fcx, (yb + yf) / 2, 1.57), (0.3, 0.12, 0.03), M["ceramic_b"], bevel=0.004)
    # crisper: carrots and lettuce behind the glass drawer
    for k in range(3):
        x = fx0 + 0.38 + k * 0.03
        b.tube([(x, yf - 0.32, 0.12), (x + 0.01, yf - 0.18, 0.14)], 0.012, M["cush_o"], seg=6, r_end=0.004)
    b.sphere((fx0 + 0.42, yf - 0.24, 0.2), (0.07, 0.06, 0.05), M["greens"], seg=10, rings=6)
    b.finish()
    # the apple she takes: its own object, hidden when it's in her hand
    b = Builder("FURN_fridge_apple")
    food_model.apple(b, FM, (IX.FRIDGE_APPLE[0], IX.FRIDGE_APPLE[1], IX.FRIDGE_APPLE[2] - 0.034))
    b.finish()
    # the door (origin on its hinge so the game can swing it)
    b = Builder("FURN_fridge_door")
    yd0, yd1 = F["y_front"] - F["door_t"], F["y_front"]
    b.rbox((fcx, (yd0 + yd1) / 2, 0.92), (fx1 - fx0, yd1 - yd0, 1.76), 0.022, M["fridge"], cuts=4)
    b.box((fcx, yd0 - 0.002, 0.92), (fx1 - fx0 - 0.08, 0.004, 1.6), M["fridge_in"])
    b.box((fcx, yd1 + 0.003, 1.5), (fx1 - fx0 - 0.04, 0.006, 0.012), M["trim"])
    hx = IX.FRIDGE_HINGE[0] - IX.HANDLE_R
    z0, z1 = IX.HANDLE_Z
    b.tube([(hx, yd1, z0), (hx, yd1 + IX.HANDLE_OUT, z0 + 0.02), (hx, yd1 + IX.HANDLE_OUT, z1 - 0.02),
            (hx, yd1, z1)], 0.011, M["chrome"], seg=8)
    # door bins with bottles and a carton
    for z in (0.55, 0.95, 1.3):
        b.box((fcx, yd0 - 0.05, z), (fx1 - fx0 - 0.1, 0.09, 0.012), M["glass"])
        b.box((fcx, yd0 - 0.095, z + 0.04), (fx1 - fx0 - 0.1, 0.006, 0.08), M["glass"])
    for k, m_ in enumerate((M["bottle"], M["milk"], M["bottle"])):
        b.lathe((fx0 + 0.15 + k * 0.13, yd0 - 0.05, 0.562), [(0.03, 0), (0.03, 0.17), (0.012, 0.22), (0.01, 0.25)],
                m_, seg=10)
    for k in range(6):       # eggs in the top bin
        b.sphere((fx0 + 0.12 + k * 0.06, yd0 - 0.05, 1.33), (0.022, 0.022, 0.03), M["paper"], seg=10, rings=7)
    b.box((fcx, yd0 - 0.05, 1.31), (fx1 - fx0 - 0.12, 0.07, 0.02), M["milk_b"], bevel=0.004)
    for k in range(2):       # jars of pickles and mustard in the middle bin
        x = fx0 + 0.18 + k * 0.2
        b.lathe((x, yd0 - 0.05, 0.962), [(0.03, 0), (0.033, 0.01), (0.033, 0.1), (0.028, 0.11)], M["glass"], seg=12)
        b.lathe((x, yd0 - 0.05, 0.966), [(0.031, 0), (0.031, 0.09), (0.0, 0.092)], M["greens"] if k == 0 else M["lemon"], seg=12)
        b.cyl((x, yd0 - 0.05, 1.08), 0.03, 0.016, M["brass"], seg=12)
    for (x, z, m_) in ((fcx + 0.1, 1.62, M["print_sun"]), (fcx - 0.05, 1.32, M["cush_o"])):
        b.box((x, yd1 + 0.005, z), (0.08, 0.01, 0.06), m_)
    door = b.finish()
    from mathutils import Matrix as _Mx
    hinge = Vector((IX.FRIDGE_HINGE[0], IX.FRIDGE_HINGE[1], 0.0))
    door.data.transform(_Mx.Translation(-hinge))
    door.location = hinge
    foot("kitchen", kitchen_model.X0, fx1, -2.5, -1.88)
    FA = IX.FRIDGE_ANCHOR.pos
    interact("fridge", "Fridge", G(fcx, -2.18, 1.0), G(FA[0], FA[1]),
             [act("snack", "Grab a snack", "Eat", 15, {"hunger": 110.0}),
              act("meal", "Cook a warm meal", "Eat", 45, {"hunger": 95.0, "comfort": 6.0}, coins=-12)],
             use={"facing": GD(0, -1)}, seq=IX.layout_entry("fridge"))

    # sideboard with record player, speakers and a crate of records (records_model.py)
    import records_model as RM
    RM.build_room(Builder, mat, M, os.environ["TEX_DIR"], plant=lambda b, x, y, z, s: potted_plant(b, x, y, z, s, "leafy",
                                                                                    pot=M["ceramic"]))
    foot("sideboard", RM.SB["x0"], RM.SB["x1"], RM.SB["y0"], RM.SB["y1"])
    RA = IX.RECORDS_ANCHOR.pos
    interact("records", "Record player", G(RM.PLATTER_C[0], RM.PLATTER_C[1], 0.8), G(RA[0], RA[1]),
             [act("dance", "Put a record on and dance", "Dance", 30, {"fun": 26.0, "energy": -6.0},
                  seq="records_dance"),
              act("listen", "Put a record on and listen", "Idle", 30, {"fun": 12.0, "comfort": 5.0},
                  seq="records_listen")],
             use={"facing": GD(0, -1)})


# ------------------------------------------------------------------ garden outside
def build_garden():
    b = Builder("GARDEN_ground")
    fs = b.box((0, 0, -0.16), (40, 40, 0.1), M["grass"], tile=3.0)
    b.box((-1.5, -6.0, -0.1), (1.2, 7.0, 0.04), M["paving"], tile=1.2)
    b.box((-1.5, -2.9, -0.07), (1.4, 0.6, 0.1), M["paving"], tile=1.2)
    b.finish()
    b = Builder("GARDEN_trees")
    trees = [(6.5, 3.5, 1.1), (7.5, -1.5, 0.9), (-6.5, 4.0, 1.2), (5.0, 7.0, 1.0), (-4.0, -6.5, 0.8),
             (3.0, -7.0, 0.7), (-7.5, -2.0, 0.9), (0.5, 7.5, 1.1)]
    for i, (x, y, s) in enumerate(trees):
        b.cyl((x, y, 1.0 * s), 0.12 * s, 2.0 * s, M["bark"], seg=10, r2=0.08 * s)
        for k in range(6):
            a = RND.uniform(0, 2 * math.pi)
            r = RND.uniform(0.2, 0.9) * s
            c = (x + math.cos(a) * r, y + math.sin(a) * r, (2.2 + RND.uniform(-0.3, 0.8)) * s)
            rad = RND.uniform(0.7, 1.1) * s
            fs = b.sphere(c, (rad, rad, rad * 0.85), RND.choice([M["foliage"], M["foliage2"]]), seg=10, rings=7)
            b.jitter(fs, 0.12 * s, seed=i * 10 + k)
    # hedge bushes along the house
    for i in range(10):
        x = -3.5 + i * 0.8
        fs = b.sphere((x, 3.2, 0.3), (0.5, 0.45, 0.45), RND.choice([M["foliage"], M["foliage2"]]), seg=10, rings=7)
        b.jitter(fs, 0.06, seed=200 + i)
    for i in range(5):
        y = -2.4 + i * 0.6
        if -1.2 < y < 2.2:
            continue
        fs = b.sphere((3.7, y, 0.28), (0.4, 0.4, 0.4), M["foliage2"], seg=10, rings=7)
        b.jitter(fs, 0.06, seed=300 + i)
    b.finish()
    b = Builder("GARDEN_fence")
    for i in range(30):
        x = -9 + i * 0.6
        b.box((x, 9.0, 0.45), (0.1, 0.05, 0.9), M["fence"], bevel=0.01)
    b.box((0, 8.98, 0.7), (18, 0.04, 0.08), M["fence"])
    b.box((0, 8.98, 0.3), (18, 0.04, 0.08), M["fence"])
    b.finish()


# ------------------------------------------------------------------ build all
build_structure()
LAYOUT["lamps"] = []
build_bed()
build_dresser()
build_bookshelf()
build_living()
build_desk()
build_kitchen()
build_garden()

LAYOUT["room"] = {"min": [-RX, -RY], "max": [RX, RY], "wall_height": WALL_H}  # Godot x,z (same extents)
LAYOUT["walls"] = [
    {"name": "WALL_N", "center": G(0, RY, 1.5), "outward": [0, 0, -1]},
    {"name": "WALL_S", "center": G(0, -RY, 1.5), "outward": [0, 0, 1]},
    {"name": "WALL_E", "center": G(RX, 0, 1.5), "outward": [1, 0, 0]},
    {"name": "WALL_W", "center": G(-RX, 0, 1.5), "outward": [-1, 0, 0]},
]
LAYOUT["spawn"] = G(0.2, -0.6)
LAYOUT["window"] = {"center": G(RX, 0.5, 1.65), "size": [3.0, 2.0]}

os.makedirs(os.path.join(ROOT, "godot/assets"), exist_ok=True)
with open(os.path.join(ROOT, "godot/assets/room_layout.json"), "w") as f:
    json.dump(LAYOUT, f, indent=1)

glb = os.path.join(ROOT, "godot/assets/room.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True, export_lights=False,
                          export_cameras=False, export_yup=True)
print("exported", glb, os.path.getsize(glb) // 1024, "KB")

# ------------------------------------------------------------------ preview render
if "--render" in sys.argv:
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 4.5
    sun.color = (1.0, 0.78, 0.55)
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("Sun", sun)
    scene.collection.objects.link(so)
    # light from +x (through the window), low and slightly from the back
    sdir = Vector((-0.86, 0.22, -0.46)).normalized()  # travelling toward -x, down
    so.rotation_euler = sdir.to_track_quat("-Z", "Y").to_euler()
    # ceiling that only blocks light (hidden from camera)
    cb = Builder("CeilingShadow")
    cb.box((0, 0, WALL_H + 0.05), (2 * RX + 0.3, 2 * RY + 0.3, 0.1), M["cap"])
    ceil = cb.finish()
    ceil.visible_camera = False
    # front wall hidden from camera like the game's cutaway
    for ob in bpy.data.objects:
        if ob.name in ("WALL_S",):
            ob.visible_camera = False
    for L in LAYOUT["lamps"]:
        pl = bpy.data.lights.new("Lamp", "POINT")
        pl.energy = 40 * L["energy"]
        pl.color = L["color"]
        pl.shadow_soft_size = 0.15
        po = bpy.data.objects.new("Lamp", pl)
        g = L["pos"]
        po.location = (g[0], -g[2], g[1])
        scene.collection.objects.link(po)
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.world = world
    cam = bpy.data.cameras.new("Cam")
    cam.lens = 30
    co = bpy.data.objects.new("Cam", cam)
    scene.collection.objects.link(co)
    co.location = (0.6, -7.6, 6.4)
    d = Vector((-0.2, 0.3, 0.6)) - co.location
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.camera = co
    char_glb = os.path.join(ROOT, "godot/assets/character.glb")
    if os.path.exists(char_glb):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=char_glb)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.parent is None:
                o.location = (0.3, -0.9, 0)
                o.rotation_euler = (0, 0, math.radians(-15))
    r = scene.render
    r.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(os.environ.get("SAMPLES", "96"))
    scene.cycles.use_denoising = True
    r.resolution_x, r.resolution_y = int(os.environ.get("RES_X", "1280")), int(os.environ.get("RES_Y", "720"))
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    r.filepath = os.path.join(ROOT, "renders/room_preview.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", r.filepath)
