"""Willow tools and gathered things, modelled in Blender from code.

    python3 tools/blender/build_items.py [out_dir] [item ...]

Writes res://models/items/<item>.glb. Uses the same part kit and bake as
build_models.py. Tools stand upright in the X/Y plane, facing the camera
(-Z), handle at the bottom left and head at the top right, the way you'd
draw one on a shelf label. All shapes are our own.
"""

import math
import os
import random
import sys

import bpy  # noqa: F401  (sets up bmesh and mathutils)
import bmesh
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_models import Model, P  # noqa: E402

HANDLE = "work_wood"
HANDLE_DARK = "work_wood_dark"
ROCK = "rock"
TWINE = "paint:#c9b27c"
LEAF = "leaf:#5f9a3e"
LEAF_DARK = "leaf:#4b7f31"


# ------------------------------------------------------------- extra shapes

def lump(m, mat, center, radius, seed, rough=0.28, squash=(1, 1, 1), subdiv=3, casts=True, flat=True):
    """A rock-like lump: an icosphere pushed in and out with noise."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    off = Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    for v in bm.verts:
        d = v.co.normalized()
        n = noise.noise(d * 1.6 + off) * 0.6 + noise.noise(d * 3.4 + off) * 0.3
        r = radius * (1.0 + n * rough)
        v.co = Vector((d.x * r * squash[0], d.y * r * squash[2], d.z * r * squash[1])) + P(*center)
    ob = m._object(mat, bm, casts)
    for p in ob.data.polygons:
        p.use_smooth = True
    # Chipped, faceted stone keeps some hard edges; soft things don't.
    ob.data.set_sharp_from_angle(angle=math.radians(38 if flat else 80))
    return ob


def leaf(m, mat, base, tip, width, curl=0.02, seed=0, face=None):
    """A single leaf: a pointed oval folded along its middle vein, with a
    gentle curl. base and tip in Godot coords; the leaf faces up-ish."""
    base, tip = P(*base), P(*tip)
    axis = tip - base
    length = axis.length
    d = axis.normalized()
    # face: the Godot direction the leaf's top should look towards (default up).
    normal = P(*face) if face else Vector((0, 0, 1))
    side = d.cross(normal)
    if side.length < 0.1:
        side = d.cross(Vector((0, 1, 0)))
    side.normalize()
    up = side.cross(d).normalized()
    bm = bmesh.new()
    rows, cols = 9, 4
    grid = []
    for i in range(rows + 1):
        t = i / rows
        half = width * 0.5 * math.sin(math.pi * t ** 0.85) * (1.0 - 0.15 * t)
        row = []
        for j in range(-cols, cols + 1):
            s = j / cols
            fold = abs(s) * half * 0.35          # V fold along the vein
            bend = curl * math.sin(math.pi * t) * 4.0 - t * t * curl * 3.0
            p = base + d * (t * length) + side * (s * half) + up * (fold + bend)
            row.append(bm.verts.new(p))
        grid.append(row)
    for i in range(rows):
        for j in range(cols * 2):
            q = (grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j])
            if len(set(q)) == 4:
                bm.faces.new(q)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    # Give it a little thickness so it reads from both sides.
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = m._object(mat, bm)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.006
    sol.offset = 0
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def bent_stick(m, mat, points, radius, sides=10):
    """A stick through a few points, with knobbly joints."""
    for a, b in zip(points, points[1:]):
        m.rod(mat, a, b, radius, sides)


def arc_head(m, mat, center, span, rise, thick, depth, points=True, segs=14):
    """A pickaxe head: a curved bar that tapers to points at both ends,
    centred on `center`, lying across the handle's top."""
    cx, cy, cz = center
    for i in range(segs):
        t0 = i / segs
        t1 = (i + 1) / segs
        def at(t):
            x = (t - 0.5) * span
            y = cy + rise * (1.0 - (2 * t - 1) ** 2)
            return Vector((cx + x, y, cz))
        a, b = at(t0), at(t1)
        mid = (a + b) * 0.5
        taper = 1.0 - abs((t0 + t1) - 1.0) ** 1.6 if points else 1.0
        h = max(thick * taper, thick * 0.12)
        dz = max(depth * (0.55 + 0.45 * taper), depth * 0.3)
        seg = (b - a).length + 0.004
        ob = m.box(mat, (seg, h, dz), tuple(mid), min(h, dz) * 0.3)
        ang = math.atan2(b.y - a.y, b.x - a.x)
        # Rotate the segment round its centre to follow the curve
        # (around Godot's Z, which is Blender's -Y).
        from mathutils import Matrix
        c = P(*mid)
        ob.matrix_world = (Matrix.Translation(c) @ Matrix.Rotation(-ang, 4, "Y")
                           @ Matrix.Translation(-c)) @ ob.matrix_world


def handle(m, length=0.9, radius=0.03, mat=HANDLE, grip=True):
    """A tool handle running from bottom-left to top-right. Returns the top."""
    a = Vector((-length * 0.35, 0.0, 0.0))
    b = Vector((length * 0.35, length * 0.92, 0.0))
    m.rod(mat, tuple(a), tuple(b), radius, 14)
    if grip:
        # Twine wrapped round the grip.
        d = (b - a).normalized()
        for i in range(6):
            c = a + d * (0.07 + i * 0.03)
            m.lathe(TWINE, tuple(c - d * 0.011), tuple(c + d * 0.011), [
                (0, 0), (radius * 1.18, 0), (radius * 1.25, 0.011), (radius * 1.18, 0.022), (0, 0.022)], 14)
    return a, b


def tilt(m, objs, pivot, degrees):
    """Leans parts round Godot's Z axis through pivot."""
    from mathutils import Matrix
    c = P(*pivot)
    rot = Matrix.Translation(c) @ Matrix.Rotation(math.radians(-degrees), 4, "Y") @ Matrix.Translation(-c)
    for ob in objs:
        ob.matrix_world = rot @ ob.matrix_world


def pickaxe(m, head_mat, head_rough=False):
    a, b = handle(m)
    start = len(m.parts)
    top = b - (b - a).normalized() * 0.04
    if head_rough:
        # Knapped stone: a curve of chipped lumps.
        for i in range(9):
            t = i / 8
            x = (t - 0.5) * 0.78
            y = 0.12 * (1.0 - (2 * t - 1) ** 2)
            size = 0.07 * (1.0 - abs(2 * t - 1) ** 1.8) + 0.02
            lump(m, head_mat, (top.x + x, top.y + y - 0.02, 0), size, seed=i + 1, rough=0.35, squash=(1.3, 1, 1), subdiv=2)
    else:
        arc_head(m, head_mat, (top.x, top.y - 0.04, 0.0), 0.86, 0.14, 0.095, 0.085)
    # The collar holding the head on.
    m.box(HANDLE_DARK if head_mat != "iron_tool" else "iron_tool", (0.1, 0.12, 0.1), (top.x, top.y, 0), 0.022)
    head = m.parts[start:]
    # Square the head across the handle's end.
    ang = math.degrees(math.atan2(b.x - a.x, b.y - a.y))
    tilt(m, head, (top.x, top.y, 0), -ang)


def axe(m, head_mat, bound_with=None, rough=False):
    a, b = handle(m, grip=bound_with is None)
    start = len(m.parts)
    top = b - (b - a).normalized() * 0.08
    if rough:
        lump(m, head_mat, (top.x + 0.13, top.y, 0), 0.12, seed=7, rough=0.25, squash=(1.5, 0.45, 1.1), subdiv=2)
    else:
        # A wedge: thick at the back, thin at the edge, with a curved edge.
        bm = bmesh.new()
        prof = []
        for i in range(9):
            t = i / 8
            # Narrow neck that flares out to a wide, slightly curved cutting edge.
            prof.append((0.05 + 0.24 * t, 0.055 + 0.12 * t ** 1.7 - 0.012 * math.sin(math.pi * t)))
        verts = []
        for x, h in prof:
            th = 0.04 * (1.0 - (x - 0.05) / 0.24) ** 0.8 + 0.004
            for y, z in ((-h, -th), (h, -th), (h, th), (-h, th)):
                verts.append(bm.verts.new(P(top.x + x - 0.05, top.y + y, z)))
        for i in range(len(prof) - 1):
            for k in range(4):
                k2 = (k + 1) % 4
                bm.faces.new((verts[i * 4 + k], verts[i * 4 + k2], verts[(i + 1) * 4 + k2], verts[(i + 1) * 4 + k]))
        bm.faces.new(verts[0:4][::-1])
        bm.faces.new(verts[-4:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = m._object(head_mat, bm)
        bev = ob.modifiers.new("bevel", "BEVEL")
        bev.width = 0.006
        bev.segments = 2
        bev.limit_method = "ANGLE"
        for p in ob.data.polygons:
            p.use_smooth = True
        bev.harden_normals = True
        # The eye that wraps the handle, and a short blunt back (the poll).
        m.box(head_mat, (0.1, 0.14, 0.095), (top.x, top.y, 0), 0.02)
        m.box(head_mat, (0.07, 0.1, 0.08), (top.x - 0.075, top.y, 0), 0.018)
    if bound_with:
        for i in range(3):
            m.ring(bound_with, (top.x, top.y - 0.03 + i * 0.03, 0), 0.034, 0.008, 16, 6)
    head = m.parts[start:]
    ang = math.degrees(math.atan2(b.x - a.x, b.y - a.y))
    tilt(m, head, (top.x, top.y, 0), -ang)


# ------------------------------------------------------------------ items

def wood_pickaxe(m):
    pickaxe(m, HANDLE_DARK)


def stone_pickaxe(m):
    pickaxe(m, ROCK, head_rough=True)


def iron_pickaxe(m):
    pickaxe(m, "iron_tool")


def stick_axe(m):
    # A sharpened chunk of wood tied on with leaf twine.
    axe(m, "work_wood_light", bound_with=LEAF)


def sturdy_axe(m):
    axe(m, HANDLE_DARK)


def sticks(m):
    random.seed(3)
    bent_stick(m, HANDLE_DARK, [(-0.3, 0.0, 0.03), (-0.05, 0.27, 0.02), (0.3, 0.6, 0.0)], 0.024)
    bent_stick(m, HANDLE, [(0.3, 0.02, -0.02), (0.06, 0.3, -0.03), (-0.28, 0.58, -0.01)], 0.022)
    # Little side twigs.
    m.rod(HANDLE_DARK, (-0.05, 0.27, 0.02), (-0.16, 0.38, 0.03), 0.012, 8)
    m.rod(HANDLE, (0.06, 0.3, -0.03), (0.17, 0.4, -0.04), 0.011, 8)
    leaf(m, LEAF, (-0.16, 0.38, 0.03), (-0.26, 0.5, 0.03), 0.08, face=(0, 0.3, -1))


def leaves(m):
    for i, (ang, length) in enumerate(((-35, 0.42), (5, 0.48), (42, 0.4), (80, 0.3))):
        a = math.radians(ang)
        tip = (math.sin(a) * length, 0.08 + math.cos(a) * length * 0.95, -0.02 * i)
        leaf(m, LEAF if i % 2 == 0 else LEAF_DARK, (0, 0.04, 0.0), tip, length * 0.5, curl=0.025, face=(0, 0.3, -1))
    m.rod(HANDLE_DARK, (0.0, -0.05, 0.0), (0.0, 0.06, 0.0), 0.012, 8)


def apples(m):
    # Round with broad shoulders, a dimple on top and a small one underneath.
    prof = [(0.0, 0.03)]
    for i in range(1, 16):
        t = i / 16
        r = 0.205 * math.sin(math.pi * t) ** 0.7 * (0.86 + 0.16 * t)
        y = 0.19 - 0.18 * math.cos(math.pi * t)
        if t > 0.85:
            y -= (t - 0.85) / 0.15 * 0.05      # dip into the top dimple
        prof.append((r, y))
    prof.append((0.0, 0.31))
    m.lathe("apple", (0, 0, 0), (0, 1, 0), prof, 30, smooth=75)
    m.rod(HANDLE_DARK, (0, 0.3, 0), (0.03, 0.43, 0), 0.012, 8)
    leaf(m, LEAF, (0.03, 0.4, 0), (0.19, 0.49, -0.02), 0.09, curl=0.02, face=(0, 0.3, -1))


def wood(m):
    r, l = 0.17, 0.5
    m.lathe("bark_log", (-l / 2, 0.2, 0), (l / 2, 0.2, 0), [
        (r * 0.9, 0.0), (r, 0.012), (r * 1.03, l * 0.3), (r * 0.98, l * 0.6), (r, l - 0.012), (r * 0.9, l)], 20, smooth=60)
    for x, s in ((-l / 2, -1), (l / 2, 1)):
        m.lathe("log_end", (x, 0.2, 0), (x + s * 0.004, 0.2, 0), [(0, 0), (r * 0.92, 0), (r * 0.9, 0.004), (0, 0.004)], 20)
    # A short broken-off branch.
    m.lathe("bark_log", (0.05, 0.33, 0), (0.12, 0.43, -0.02), [(0.05, 0), (0.04, 0.05), (0.03, 0.1), (0.0, 0.11)], 10, smooth=60)


def stone(m):
    lump(m, ROCK, (0, 0.18, 0), 0.2, seed=11, rough=0.32, squash=(1.2, 0.85, 1.0))


def ore(m, mat, seed, nugget=0.045, count=7, glossy_flat=True):
    lump(m, ROCK, (0, 0.18, 0), 0.2, seed=seed, rough=0.3, squash=(1.15, 0.85, 1.0))
    rnd = random.Random(seed)
    for i in range(count):
        # Nuggets poking out of the stone's surface.
        th = rnd.uniform(0, math.tau)
        ph = rnd.uniform(-0.35, 1.2)
        d = Vector((math.cos(th) * math.cos(ph), math.sin(ph), math.sin(th) * math.cos(ph)))
        c = Vector((0, 0.18, 0)) + Vector((d.x * 0.23, d.y * 0.17, d.z * 0.2)) * 0.98
        lump(m, mat, tuple(c), nugget * rnd.uniform(0.7, 1.2), seed=seed * 10 + i, rough=0.4, subdiv=2, flat=glossy_flat)


def coal(m):
    ore(m, "coal", 21, 0.055, 8)


def copper_ore(m):
    ore(m, "ore_copper", 31)


def iron_ore(m):
    ore(m, "ore_iron", 41)


def gold_ore(m):
    ore(m, "ore_gold", 51, 0.04, 9, glossy_flat=False)


def mound(m, mat, seed, height=0.16):
    prof = []
    for i in range(13):
        t = i / 12
        prof.append((0.3 * (1 - t ** 1.6) + 0.001, height * math.sin(math.pi * 0.5 * t) ** 0.8))
    prof.append((0, height))
    prof[0] = (0.3, 0.0)
    ob = m.lathe(mat, (0, 0, 0), (0, 1, 0), [(0, 0)] + prof, 28, smooth=70)
    # Lumpy surface.
    off = Vector((seed, seed * 2, seed * 3))
    for v in ob.data.vertices:
        if v.co.z > 0.005:
            v.co.z += noise.noise(v.co * 14 + off) * 0.012
            v.co.x += noise.noise(v.co * 9 + off + Vector((5, 0, 0))) * 0.012


def sand(m):
    mound(m, "sand", 3, 0.14)


def soil(m):
    mound(m, "dirt", 7, 0.17)
    # A tuft of grass on top.
    for i in range(5):
        a = i * 1.26
        base = (math.cos(a) * 0.04, 0.15, math.sin(a) * 0.04)
        tip = (math.cos(a) * 0.12, 0.31 + (i % 2) * 0.05, math.sin(a) * 0.12)
        leaf(m, "leaf:#6fae45", base, tip, 0.035, curl=0.01)


def blade(m, mat, base_y, length, width, thick, jag=0.0, seed=1):
    """A sword blade standing up the Y axis from base_y: a diamond cross
    section that narrows to a point, with a soft bevel."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    rows = []
    steps = 12
    for i in range(steps + 1):
        t = i / steps
        y = base_y + length * t
        # Straight for most of the way, then curving in to the tip.
        w = width * (1.0 if t < 0.7 else max(0.0, 1.0 - ((t - 0.7) / 0.3) ** 1.4))
        w += jag * rnd.uniform(-1, 1) if 0 < i < steps else 0.0
        th = thick * (0.35 + 0.65 * w / width) if width > 0 else thick
        w = max(w, 0.004)
        rows.append([bm.verts.new(P(*q)) for q in ((-w, y, 0), (0, y, -th), (w, y, 0), (0, y, th))])
    for i in range(steps):
        for k in range(4):
            k2 = (k + 1) % 4
            bm.faces.new((rows[i][k], rows[i][k2], rows[i + 1][k2], rows[i + 1][k]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = m._object(mat, bm)
    bev = ob.modifiers.new("bevel", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    bev.limit_method = "ANGLE"
    for poly in ob.data.polygons:
        poly.use_smooth = True
    bev.harden_normals = True
    return ob


def sword(m, blade_mat, guard_mat, rough=False, fuller=None):
    start = len(m.parts)
    # Grip wrapped in twine, a round pommel and a crossguard.
    m.rod(HANDLE_DARK, (0, -0.44, 0), (0, -0.17, 0), 0.03, 14)
    for i in range(7):
        y = -0.41 + i * 0.033
        m.lathe(TWINE, (0, y - 0.011, 0), (0, y + 0.011, 0), [
            (0, 0), (0.035, 0), (0.038, 0.011), (0.035, 0.022), (0, 0.022)], 14)
    m.lathe(guard_mat, (0, -0.5, 0), (0, -0.43, 0), [
        (0, 0), (0.03, 0.004), (0.048, 0.035), (0.03, 0.066), (0, 0.07)], 16, smooth=60)
    m.box(guard_mat, (0.3, 0.055, 0.085), (0, -0.15, 0), 0.022)
    for sx in (-1, 1):
        m.box(guard_mat, (0.05, 0.08, 0.095), (sx * 0.15, -0.15, 0), 0.02)
    if rough:
        blade(m, blade_mat, -0.13, 0.8, 0.085, 0.04, jag=0.012, seed=5)
    else:
        blade(m, blade_mat, -0.13, 0.86, 0.075, 0.026)
    if fuller:
        # A darker groove down the middle of the blade.
        m.box(fuller, (0.018, 0.5, 0.058), (0, 0.17, 0), 0.008)
    tilt(m, m.parts[start:], (0, 0, 0), 37)


def wood_sword(m):
    sword(m, "work_wood_light", HANDLE_DARK)


def stone_sword(m):
    sword(m, ROCK, HANDLE_DARK, rough=True)


def iron_sword(m):
    sword(m, "steel", "iron_tool", fuller="iron_tool")


def meat_slab(m, flesh, fat, seed, bone=False, size=0.2):
    lump(m, flesh, (0, 0.1, 0), size, seed=seed, rough=0.14, squash=(1.35, 0.5, 1.0), subdiv=3)
    # A band of fat along one edge and a few streaks through it.
    lump(m, fat, (-size * 0.95, 0.11, 0.02), size * 0.42, seed=seed + 1, rough=0.12, squash=(0.55, 0.9, 2.1), subdiv=2)
    rnd = random.Random(seed)
    for i in range(4):
        x = rnd.uniform(-0.12, 0.12)
        z = rnd.uniform(-0.1, 0.1)
        m.box(fat, (0.09, 0.008, 0.016), (x, 0.2, z), 0.004)
    if bone:
        m.rod("bone", (size * 0.6, 0.12, -0.04), (size * 1.55, 0.14, -0.1), 0.028, 12)
        for dz in (-0.02, 0.025):
            m.lathe("bone", (size * 1.55, 0.14, -0.1 + dz), (size * 1.55, 0.14, -0.1 + dz + 0.001),
                    [(0, 0), (0.038, 0), (0.04, 0.001), (0, 0.001)], 14)
            lump(m, "bone", (size * 1.6, 0.14, -0.1 + dz), 0.036, seed=seed + 5, rough=0.05, subdiv=2)


def raw_beef(m):
    meat_slab(m, "meat:#b5413c", "meat:#f2dccb", 21, size=0.22)


def raw_porkchop(m):
    meat_slab(m, "meat:#e48b86", "meat:#f7e3d6", 23, bone=True, size=0.19)


def raw_mutton(m):
    meat_slab(m, "meat:#c4504a", "meat:#f4e2d2", 27, bone=True, size=0.17)


def rotten_flesh(m):
    # A greyish-green, wrinkled scrap: our own take, lumpy and a bit sorry.
    lump(m, "meat:#8a8f5a", (0, 0.07, 0), 0.2, seed=61, rough=0.3, squash=(1.3, 0.42, 0.9), subdiv=3)
    lump(m, "meat:#a36a5a", (0.06, 0.11, 0.03), 0.09, seed=62, rough=0.25, squash=(1.2, 0.5, 1.0), subdiv=2)
    lump(m, "meat:#6f7a48", (-0.09, 0.1, -0.04), 0.07, seed=63, rough=0.25, subdiv=2)
    for i in range(3):
        m.box("meat:#5d6640", (0.07, 0.006, 0.012), (-0.06 + i * 0.05, 0.15, 0.04 - i * 0.03), 0.003)


def bone(m):
    # A rounded ivory bone with knobbly ends.
    m.rod("bone", (-0.17, 0.08, 0), (0.17, 0.08, 0), 0.032, 12)
    for x in (-0.19, 0.19):
        for dz in (-0.03, 0.03):
            lump(m, "bone", (x, 0.08, dz), 0.042, seed=70 + int(x * 100) + int(dz * 100), rough=0.05, subdiv=2)


def arrow(m):
    # A straight wooden shaft, a small grey stone tip and three cream feathers,
    # lying corner to corner like Minecraft's item (tip up and to the right).
    a = Vector((-0.27, 0.03, 0.0))
    b = Vector((0.2, 0.5, 0.0))
    d = (b - a).normalized()
    m.rod(HANDLE, tuple(a), tuple(b), 0.017, 8)
    tip = b + d * 0.11
    m.lathe("rock", tuple(b - d * 0.01), tuple(tip), [(0, 0), (0.042, 0), (0.0, 0.12)], 4)
    side = Vector((-d.y, d.x, 0.0))
    for k in range(3):
        at = a + d * (0.05 + k * 0.0)
        for s in (-1, 1):
            c = a + d * 0.1 + side * s * 0.03
            ob = m.box("paint:#efe6d2" if s < 0 else "paint:#d9cfba", (0.11, 0.035, 0.006), tuple(c), 0.002)
            ob.rotation_euler = (0, 0, math.atan2(d.y, d.x))
        break


def leather(m):
    # A soft folded hide, a little wavy at the edges, with a stitched tag.
    lump(m, "hide:#9a6038", (0, 0.06, 0), 0.24, seed=31, rough=0.16, squash=(1.3, 0.18, 1.0), subdiv=3)
    lump(m, "hide:#87512e", (0.05, 0.12, -0.04), 0.17, seed=32, rough=0.18, squash=(1.2, 0.2, 0.9), subdiv=3)
    for i in range(5):
        m.box("hide:#e6c79a", (0.03, 0.006, 0.008), (-0.1 + i * 0.05, 0.17, -0.11), 0.002)


def wool(m):
    rnd = random.Random(41)
    for i in range(26):
        th = rnd.uniform(0, math.tau)
        ph = rnd.uniform(-0.4, 1.2)
        d = Vector((math.cos(th) * math.cos(ph), math.sin(ph), math.sin(th) * math.cos(ph)))
        c = Vector((0, 0.2, 0)) + Vector((d.x * 0.15, d.y * 0.11, d.z * 0.14))
        lump(m, "fleece:#f6f0e4" if i % 4 else "fleece:#e9e0cf", tuple(c), rnd.uniform(0.07, 0.1),
             seed=50 + i, rough=0.08, subdiv=2)


def _pail(m):
    """An iron pail: tapered sides, a rolled rim, two rivets and a wire handle."""
    metal = "iron_tool"
    # Outside and inside in one profile (radius, height), so it's hollow.
    m.lathe(metal, (0, 0, 0), (0, 0.32, 0), [
        (0.0, 0.0), (0.1, 0.0), (0.108, 0.006), (0.14, 0.29), (0.15, 0.3), (0.152, 0.312),
        (0.145, 0.32), (0.136, 0.31), (0.128, 0.29), (0.098, 0.02), (0.0, 0.02)], 32)
    # Two raised bands.
    for y, r in ((0.08, 0.114), (0.22, 0.133)):
        m.lathe(metal, (0, y - 0.008, 0), (0, y + 0.008, 0), [
            (r, 0.0), (r + 0.006, 0.004), (r + 0.006, 0.012), (r, 0.016)], 32)
    for sx in (-1.0, 1.0):
        m.lathe(metal, (sx * 0.143, 0.27, 0), (sx * 0.16, 0.27, 0), [
            (0.018, 0.0), (0.02, 0.006), (0.014, 0.015), (0.0, 0.017)], 12)
    # The wire handle, arching over the top.
    pts = []
    for i in range(13):
        a = math.pi * i / 12
        pts.append((math.cos(a) * 0.155, 0.27 + math.sin(a) * 0.17, 0.0))
    bent_stick(m, metal, pts, 0.008, 8)
    # A wooden grip in the middle of the handle.
    m.lathe(HANDLE, (-0.045, 0.44, 0), (0.045, 0.44, 0), [
        (0.013, 0.0), (0.017, 0.012), (0.017, 0.078), (0.013, 0.09)], 12)


def bucket(m):
    _pail(m)


def water_bucket(m):
    _pail(m)
    # Water filled almost to the brim, with a soft dome to catch the light.
    m.lathe("water_fill", (0, 0.27, 0), (0, 0.285, 0), [
        (0.0, 0.0), (0.133, 0.0), (0.134, 0.006), (0.09, 0.013), (0.0, 0.015)], 32)


ITEMS = {f.__name__: f for f in (
    bucket, water_bucket,
    wood_pickaxe, stone_pickaxe, iron_pickaxe, stick_axe, sturdy_axe,
    sticks, leaves, apples, wood, stone, coal, copper_ore, iron_ore, gold_ore, sand, soil,
    wood_sword, stone_sword, iron_sword, raw_beef, raw_porkchop, raw_mutton, leather, wool,
    rotten_flesh, bone, arrow)}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    out = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "models", "items")
    wanted = args[1:] or list(ITEMS)
    os.makedirs(out, exist_ok=True)
    for name in wanted:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        m = Model(name)
        ITEMS[name](m)
        m.finish(os.path.abspath(os.path.join(out, name + ".glb")), ground=False, reach=0.12)


if __name__ == "__main__":
    main()
