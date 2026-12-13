"""Willow's people (and later its animals), modelled in Blender from code.

Run with Blender's Python package (pip install bpy):

    python3 tools/blender/build_characters.py [out_dir] [name ...]

Each character is our own design: a cozy, softly rounded take on a blocky
body (big head, box body, box arms and legs) with modelled hair, face,
knitwear, buttons, laces and so on.

A character is a few rigid parts, each its own object in the .glb with its
origin at the joint it turns round: "head" (neck), "body" (neck),
"arm_l"/"arm_r" (shoulders) and "leg_l"/"leg_r" (hips). The game swings them
in code the way Minecraft does (scripts/player/character_model.gd), so no
bones are needed.

Every part gets its own baked ambient occlusion in its vertex colours (baked
alone, so a swinging arm never carries the body's shadow). Material names are
keys the game turns into materials: "skin:#hex", "cloth:#hex", "knit:#hex",
"denim:#hex", "hair:#hex", "leather:#hex", "eye:#hex", "gloss:#hex" and
"brass".

Coordinates are Godot's: +Y up, the character faces -Z, 1 unit = 1 block.
"""

import math
import os
import sys

import bpy  # must come first
import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
from build_models import Model, P, material  # noqa: E402

# ------------------------------------------------------------------ sizes

HIP = 0.46          # top of the legs
NECK = 0.92         # top of the body
HEAD = 0.45         # head height
HEAD_W = 0.47
HEAD_D = 0.44
BODY_W = 0.40
BODY_D = 0.22
FRONT = -BODY_D / 2  # body front face
HF = -HEAD_D / 2     # head front face

PREVIEW_COLOURS = {"brass": (0.86, 0.68, 0.38)}


class Rig:
    """One Model per part; parts are joined, baked and exported together."""

    def __init__(self, name):
        self.name = name
        self.parts = {}
        self.pivots = {}

    def part(self, key, pivot):
        if key not in self.parts:
            self.parts[key] = Model(f"{self.name}_{key}")
            self.pivots[key] = pivot
        return self.parts[key]

    def finish(self, path, samples=64, reach=0.12):
        scene = bpy.context.scene
        deps = bpy.context.evaluated_depsgraph_get()
        joined = {}
        for key, m in self.parts.items():
            objs = m.parts + m.clear
            for ob in objs:
                ev = ob.evaluated_get(deps)
                me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=deps)
                me.transform(ob.matrix_world)
                ob.modifiers.clear()
                old = ob.data
                ob.data = me
                ob.matrix_world = Matrix.Identity(4)
                bpy.data.meshes.remove(old)
            bpy.ops.object.select_all(action="DESELECT")
            for ob in objs:
                ob.select_set(True)
            bpy.context.view_layer.objects.active = objs[0]
            if len(objs) > 1:
                bpy.ops.object.join()
            ob = bpy.context.view_layer.objects.active
            ob.name = key
            ob.data.name = f"{self.name}_{key}"
            pivot = P(*self.pivots[key])
            ob.data.transform(Matrix.Translation(-pivot))
            ob.location = pivot
            joined[key] = ob

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.render.bake.target = "VERTEX_COLORS"
        if scene.world is None:
            scene.world = bpy.data.worlds.new("World")
        scene.world.light_settings.distance = reach
        for key, ob in joined.items():
            for other in joined.values():
                other.hide_render = other is not ob
            attr = ob.data.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
            ob.data.color_attributes.active_color = attr
            ob.data.color_attributes.render_color_index = ob.data.color_attributes.active_color_index
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.bake(type="AO")
            for c in attr.data:
                ao = 0.3 + 0.7 * c.color[0] ** 1.25
                c.color = (ao, ao, ao, 1.0)
        for ob in joined.values():
            ob.hide_render = False

        root = bpy.data.objects.new(self.name, None)
        scene.collection.objects.link(root)
        for ob in joined.values():
            ob.parent = root
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        for ob in joined.values():
            ob.select_set(True)
        kwargs = dict(filepath=path, export_format="GLB", use_selection=True,
                      export_normals=True, export_texcoords=False, export_materials="EXPORT",
                      export_apply=False, export_yup=True)
        try:
            bpy.ops.export_scene.gltf(export_vertex_color="ACTIVE", **kwargs)
        except TypeError:
            bpy.ops.export_scene.gltf(export_colors=True, **kwargs)
        faces = sum(len(o.data.polygons) for o in joined.values())
        print(f"wrote {path}: {faces} faces in {len(joined)} parts")
        return joined


def turn(objs, center, degrees):
    """Rotates objects round their own point (Godot x, y, z degrees)."""
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    rx, ry, rz = degrees
    # Godot axes -> Blender axes: x -> x, y -> z, z -> -y.
    rot = Euler((math.radians(rx), math.radians(-rz), math.radians(ry)), "YXZ").to_matrix().to_4x4()
    m = Matrix.Translation(P(*center)) @ rot @ Matrix.Translation(-P(*center))
    for ob in objs:
        ob.matrix_world = m @ ob.matrix_world
    return objs[0] if len(objs) == 1 else objs


def rbox(m, mat, size, center, rot=(0, 0, 0), radius=0.012, step=0.05):
    ob = m.box(mat, size, center, radius=radius, step=step)
    if any(rot):
        turn(ob, center, rot)
    return ob


def blob(m, mat, center, radii, rot=(0, 0, 0)):
    """A soft ellipsoid (cheeks, buttons, the tip of a braid)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * radii[0], v.co.y * radii[2], v.co.z * radii[1]))
    for v in bm.verts:
        v.co += P(*center)
    ob = m._object(mat, bm)
    for p in ob.data.polygons:
        p.use_smooth = True
    if any(rot):
        turn(ob, center, rot)
    return ob


def ribs(m, mat, x0, x1, y0, y1, z, every=0.034, width=0.016, depth=0.007, side=-1):
    """Raised vertical ribs across a front (side -1) or back (+1) face."""
    n = max(1, int((x1 - x0) / every))
    gap = (x1 - x0) / n
    for i in range(n):
        x = x0 + gap * (i + 0.5)
        rbox(m, mat, (width, y1 - y0, depth * 2), (x, (y0 + y1) / 2, z + side * depth * 0.4),
             radius=0.006, step=0.06)


def ribs_side(m, mat, z0, z1, y0, y1, x, every=0.034, width=0.016, depth=0.007, side=1):
    n = max(1, int((z1 - z0) / every))
    gap = (z1 - z0) / n
    for i in range(n):
        z = z0 + gap * (i + 0.5)
        rbox(m, mat, (depth * 2, y1 - y0, width), (x + side * depth * 0.4, (y0 + y1) / 2, z),
             radius=0.006, step=0.06)


def band(m, mat, w, d, y0, y1, cx=0.0, cz=0.0, rib=True, puff=0.012):
    """A ribbed knit band wrapped round a box (cuffs, hems, collars)."""
    W, D = w + puff * 2, d + puff * 2
    rbox(m, mat, (W, y1 - y0, D), (cx, (y0 + y1) / 2, cz), radius=0.014)
    if rib:
        ribs(m, mat, cx - W / 2 + 0.01, cx + W / 2 - 0.01, y0 + 0.006, y1 - 0.006, cz - D / 2,
             every=0.022, width=0.01, depth=0.005)
        ribs(m, mat, cx - W / 2 + 0.01, cx + W / 2 - 0.01, y0 + 0.006, y1 - 0.006, cz + D / 2,
             every=0.022, width=0.01, depth=0.005, side=1)
        ribs_side(m, mat, cz - D / 2 + 0.01, cz + D / 2 - 0.01, y0 + 0.006, y1 - 0.006, cx - W / 2,
                  every=0.022, width=0.01, depth=0.005, side=-1)
        ribs_side(m, mat, cz - D / 2 + 0.01, cz + D / 2 - 0.01, y0 + 0.006, y1 - 0.006, cx + W / 2,
                  every=0.022, width=0.01, depth=0.005, side=1)


# ------------------------------------------------------------------ shared parts

def head_base(m, skin, ear=True):
    cy = NECK + HEAD / 2
    rbox(m, skin, (HEAD_W, HEAD, HEAD_D), (0, cy, 0), radius=0.07, step=0.04)
    if ear:
        for s in (-1, 1):
            rbox(m, skin, (0.04, 0.09, 0.07), (s * (HEAD_W / 2 + 0.012), NECK + 0.17, 0.02), radius=0.02)
            rbox(m, "skin:#dfa582", (0.01, 0.05, 0.035), (s * (HEAD_W / 2 + 0.03), NECK + 0.17, 0.02),
                 radius=0.004)
    # A neck, hidden by the collar, so a nodding head shows no gap.
    rbox(m, skin, (0.17, 0.08, 0.15), (0, NECK + 0.01, 0.0), radius=0.03)


def face(m, iris, brow, lip, blush, lashes=False, freckles=False, skin=None):
    ey = NECK + 0.175
    z = HF
    for s in (-1, 1):
        x = s * 0.105
        # Eye: dark outline, coloured iris, pupil, two catch-lights.
        rbox(m, "eye:#2a1f1c", (0.072, 0.092, 0.012), (x, ey, z - 0.002), radius=0.012)
        rbox(m, f"eye:{iris}", (0.054, 0.072, 0.012), (x, ey - 0.004, z - 0.006), radius=0.01)
        rbox(m, "eye:#1a1210", (0.03, 0.04, 0.01), (x, ey - 0.006, z - 0.01), radius=0.008)
        rbox(m, "gloss:#ffffff", (0.02, 0.02, 0.008), (x - s * 0.012, ey + 0.016, z - 0.014), radius=0.006)
        rbox(m, "gloss:#ffffff", (0.01, 0.01, 0.006), (x + s * 0.014, ey - 0.02, z - 0.013), radius=0.003)
        # Eyebrow, a little tilt.
        rbox(m, brow, (0.075, 0.018, 0.014), (x + s * 0.004, ey + 0.08, z - 0.003), (0, 0, -s * 6), radius=0.007)
        # Rosy cheek.
        blob(m, blush, (s * 0.165, ey - 0.075, z - 0.001), (0.036, 0.018, 0.006))
        if lashes:
            rbox(m, "eye:#2a1f1c", (0.03, 0.012, 0.012), (x + s * 0.045, ey + 0.042, z - 0.003), (0, 0, s * 28),
                 radius=0.005)
            rbox(m, "eye:#2a1f1c", (0.024, 0.01, 0.012), (x + s * 0.05, ey + 0.022, z - 0.003), (0, 0, s * 12),
                 radius=0.004)
    if freckles:
        for s in (-1, 1):
            for dx, dy in ((0.13, -0.05), (0.155, -0.035), (0.175, -0.058), (0.142, -0.07)):
                blob(m, "skin:#c88f6a", (s * dx, ey + dy, z - 0.003), (0.006, 0.006, 0.003))
    # Button nose.
    rbox(m, skin or "skin:#f0c09c", (0.05, 0.034, 0.022), (0, ey - 0.07, z - 0.008), radius=0.012)
    # A small smile from three soft pieces.
    my = ey - 0.125
    rbox(m, lip, (0.04, 0.014, 0.01), (0, my - 0.006, z - 0.003), radius=0.006)
    for s in (-1, 1):
        rbox(m, lip, (0.026, 0.013, 0.01), (s * 0.03, my, z - 0.003), (0, 0, s * 30), radius=0.006)


def lids(r, skin, lash="eye:#2a1f1c"):
    """Closed eyelids, a separate part the game shows for a moment to blink."""
    m = r.part("lids", (0, NECK, 0))
    ey = NECK + 0.175
    for s in (-1, 1):
        x = s * 0.105
        rbox(m, skin, (0.082, 0.1, 0.012), (x, ey, HF - 0.019), radius=0.014)
        # The closed eye: a soft lash line curving down.
        rbox(m, lash, (0.05, 0.012, 0.008), (x, ey - 0.012, HF - 0.027), radius=0.005)
        rbox(m, lash, (0.022, 0.011, 0.008), (x + s * 0.03, ey - 0.004, HF - 0.027), (0, 0, s * 25), radius=0.004)


def hand(m, skin, cx, w, d):
    rbox(m, skin, (w - 0.01, 0.1, d - 0.012), (cx, HIP + 0.05, 0), radius=0.03)
    # Thumb, on the front-inner side.
    s = 1 if cx < 0 else -1
    rbox(m, skin, (0.035, 0.05, 0.035), (cx + s * (w / 2 - 0.02), HIP + 0.07, -d / 2 + 0.005), radius=0.014)


def sleeve(m, mat, cx, w, d, cuff_mat, ribbed=True):
    top = NECK + 0.005
    y0 = HIP + 0.1
    rbox(m, mat, (w, top - y0 - 0.05, d), (cx, (top + y0 + 0.05) / 2, 0), radius=0.045)
    band(m, cuff_mat, w - 0.012, d - 0.012, y0, y0 + 0.055, cx=cx)
    if ribbed:
        ribs(m, mat, cx - w / 2 + 0.02, cx + w / 2 - 0.02, y0 + 0.07, top - 0.06, -d / 2, every=0.04,
             width=0.014, depth=0.005)
        ribs(m, mat, cx - w / 2 + 0.02, cx + w / 2 - 0.02, y0 + 0.07, top - 0.06, d / 2, every=0.04,
             width=0.014, depth=0.005, side=1)


# ------------------------------------------------------------------ the boy

def boy(r):
    skin = "skin:#f1c29e"
    hair = "hair:#7a4a2c"
    hair_dark = "hair:#653b22"
    sweater = "knit:#6f9160"
    cream = "knit:#efe3c8"
    cord = "cloth:#8c623f"
    cord_light = "cloth:#a57852"
    boot = "leather:#a5683b"
    sole = "leather:#3d2b20"

    # ---- head
    h = r.part("head", (0, NECK, 0))
    head_base(h, skin)
    face(h, "#6b4a2e", hair_dark, "lip:#b5584a", "blush:#f29b8f", freckles=True, skin="skin:#eab693")
    lids(r, skin)
    top = NECK + HEAD
    # Hair cap over the top, back and upper sides.
    rbox(h, hair, (HEAD_W + 0.03, 0.09, HEAD_D + 0.03), (0, top - 0.025, 0.0), radius=0.045)
    rbox(h, hair, (HEAD_W + 0.03, HEAD - 0.08, 0.06), (0, NECK + HEAD / 2 + 0.04, HEAD_D / 2 - 0.005),
         radius=0.03)
    for s in (-1, 1):
        rbox(h, hair, (0.05, 0.14, HEAD_D - 0.08), (s * (HEAD_W / 2 + 0.008), top - 0.1, 0.04), radius=0.025)
        # Sideburn.
        rbox(h, hair, (0.035, 0.08, 0.05), (s * (HEAD_W / 2 + 0.006), top - 0.2, -0.07), radius=0.015)
    # Fringe: chunky locks falling over the forehead, swept to one side.
    rbox(h, hair, (HEAD_W + 0.03, 0.07, 0.06), (0, top - 0.04, HF + 0.004), radius=0.028)
    locks = [(-0.19, 0.1, 10), (-0.125, 0.13, 2), (-0.055, 0.15, -8), (0.02, 0.14, -14),
             (0.09, 0.12, -18), (0.16, 0.1, -16), (0.21, 0.08, -8)]
    for x, ln, tilt in locks:
        rbox(h, hair, (0.1, ln, 0.05), (x, top - 0.035 - ln / 2, HF - 0.006), (8, 0, tilt), radius=0.026)
    # A cowlick on top and tufts at the back.
    rbox(h, hair, (0.06, 0.08, 0.04), (0.06, top + 0.035, 0.04), (0, 0, -28), radius=0.018)
    rbox(h, hair, (0.05, 0.06, 0.035), (0.1, top + 0.03, 0.07), (0, 30, -45), radius=0.015)
    for x in (-0.16, -0.06, 0.04, 0.14):
        rbox(h, hair, (0.11, 0.08, 0.045), (x, NECK + 0.085, HEAD_D / 2 + 0.02), (-12, 0, x * 60), radius=0.022)
    ribs(h, hair_dark, -0.2, 0.2, NECK + 0.14, top - 0.06, HEAD_D / 2 + 0.025, every=0.045, width=0.012,
         depth=0.004, side=1)

    # ---- body: a cable-knit sweater with a shirt collar peeking out
    b = r.part("body", (0, NECK, 0))
    rbox(b, sweater, (BODY_W, NECK - HIP - 0.02, BODY_D), (0, (NECK + HIP) / 2 + 0.01, 0), radius=0.05)
    band(b, sweater, BODY_W - 0.01, BODY_D - 0.01, HIP - 0.005, HIP + 0.065)
    ribs(b, sweater, -0.17, 0.17, HIP + 0.08, NECK - 0.06, FRONT, every=0.03, width=0.012, depth=0.005)
    ribs(b, sweater, -0.17, 0.17, HIP + 0.08, NECK - 0.03, -FRONT, every=0.03, width=0.012, depth=0.005,
         side=1)
    # Two cables down the front: little twisted links.
    for cx in (-0.085, 0.085):
        for i in range(7):
            y = HIP + 0.1 + i * 0.042
            rbox(b, cream if i % 2 else sweater, (0.04, 0.03, 0.014), (cx, y, FRONT - 0.008),
                 (0, 0, 35 if i % 2 else -35), radius=0.008)
    # Crew neck and the shirt collar.
    band(b, sweater, 0.2, 0.15, NECK - 0.03, NECK + 0.01)
    for s in (-1, 1):
        rbox(b, "cloth:#f6efe2", (0.07, 0.045, 0.012), (s * 0.04, NECK - 0.04, FRONT - 0.012), (0, 0, s * 35),
             radius=0.006)
    # A little embroidered willow leaf on the chest.
    blob(b, cream, (0.1, NECK - 0.1, FRONT - 0.006), (0.022, 0.012, 0.004), (0, 0, 40))
    rbox(b, "knit:#4f6e44", (0.003, 0.03, 0.004), (0.1, NECK - 0.1, FRONT - 0.009), (0, 0, 40), radius=0.001)

    # ---- arms: sleeves pushed to the wrist with cream cuffs
    aw, ad = 0.18, 0.2
    for key, s in (("arm_l", -1), ("arm_r", 1)):
        cx = s * (BODY_W / 2 + aw / 2 + 0.005)
        a = r.part(key, (cx, NECK - 0.05, 0))
        sleeve(a, sweater, cx, aw, ad, cream)
        hand(a, skin, cx, aw, ad)

    # ---- legs: corduroy trousers, rolled cuffs, laced boots
    lw, ld = 0.19, 0.21
    for key, s in (("leg_l", -1), ("leg_r", 1)):
        cx = s * (lw / 2 + 0.005)
        g = r.part(key, (cx, HIP, 0))
        rbox(g, cord, (lw, HIP - 0.17, ld), (cx, (HIP + 0.17) / 2 + 0.01, 0), radius=0.035)
        ribs(g, cord, cx - lw / 2 + 0.015, cx + lw / 2 - 0.015, 0.2, HIP - 0.02, -ld / 2, every=0.026,
             width=0.012, depth=0.005)
        ribs(g, cord, cx - lw / 2 + 0.015, cx + lw / 2 - 0.015, 0.2, HIP - 0.02, ld / 2, every=0.026,
             width=0.012, depth=0.005, side=1)
        ribs_side(g, cord, -ld / 2 + 0.015, ld / 2 - 0.015, 0.2, HIP - 0.02, cx + s * lw / 2, every=0.026,
                  width=0.012, depth=0.005, side=s)
        rbox(g, cord_light, (lw + 0.022, 0.05, ld + 0.022), (cx, 0.165, 0), radius=0.018)
        # Boot: upper, toe cap, sole, heel and laces.
        rbox(g, boot, (lw - 0.004, 0.13, ld - 0.004), (cx, 0.085, 0.005), radius=0.03)
        rbox(g, boot, (lw - 0.01, 0.07, 0.07), (cx, 0.055, -ld / 2 - 0.012), radius=0.03)
        rbox(g, sole, (lw + 0.012, 0.03, ld + 0.04), (cx, 0.015, -0.012), radius=0.012)
        for i in range(3):
            y = 0.06 + i * 0.03
            for t in (-1, 1):
                rbox(g, "cloth:#f3e8d2", (0.07, 0.009, 0.008), (cx, y, -ld / 2 + 0.002 - 0.004 * (i == 0)),
                     (0, 0, t * 22), radius=0.003)
        blob(g, "brass", (cx - 0.035, 0.135, -ld / 2 + 0.002), (0.008, 0.008, 0.004))
        blob(g, "brass", (cx + 0.035, 0.135, -ld / 2 + 0.002), (0.008, 0.008, 0.004))


# ------------------------------------------------------------------ the girl

def girl(r):
    skin = "skin:#f3c7a6"
    hair = "hair:#a8552f"
    hair_dark = "hair:#8a4224"
    top_knit = "knit:#e5b552"
    denim = "denim:#5f82a6"
    denim_light = "denim:#86a5c2"
    stitch = "cloth:#e8b45a"
    shoe = "leather:#7a4b33"
    sole = "leather:#3b2a22"

    # ---- head
    h = r.part("head", (0, NECK, 0))
    head_base(h, skin)
    face(h, "#4f8a5c", hair_dark, "lip:#c0595a", "blush:#f4a19a", lashes=True, skin="skin:#ecba98")
    lids(r, skin)
    top = NECK + HEAD
    rbox(h, hair, (HEAD_W + 0.035, 0.09, HEAD_D + 0.035), (0, top - 0.025, 0.0), radius=0.045)
    # Hair falls to the jaw at the back and sides, framing the face.
    rbox(h, hair, (HEAD_W + 0.035, HEAD + 0.02, 0.07), (0, NECK + HEAD / 2 - 0.005, HEAD_D / 2), radius=0.03)
    ribs(h, hair_dark, -0.21, 0.21, NECK + 0.02, top - 0.05, HEAD_D / 2 + 0.035, every=0.042, width=0.012,
         depth=0.004, side=1)
    for s in (-1, 1):
        rbox(h, hair, (0.055, HEAD - 0.02, HEAD_D - 0.06), (s * (HEAD_W / 2 + 0.012), NECK + HEAD / 2 + 0.005,
                                                             0.03), radius=0.025)
        # Face-framing locks in front of the ears, curling in at the ends.
        rbox(h, hair, (0.06, 0.3, 0.06), (s * (HEAD_W / 2 - 0.01), NECK + 0.2, HF + 0.01), (0, 0, s * 4),
             radius=0.025)
        rbox(h, hair_dark, (0.055, 0.05, 0.055), (s * (HEAD_W / 2 - 0.022), NECK + 0.05, HF + 0.012),
             (0, 0, -s * 20), radius=0.022)
    # Soft bangs, parted a little off centre.
    for x, ln, tilt in ((-0.16, 0.1, 10), (-0.09, 0.12, 6), (-0.02, 0.1, -10), (0.06, 0.12, -6),
                        (0.13, 0.1, -12)):
        rbox(h, hair, (0.085, ln, 0.05), (x, top - 0.02 - ln / 2, HF - 0.004), (6, 0, tilt), radius=0.024)
    # A high ponytail with a mint scrunchie.
    rbox(h, "cloth:#9fd0b4", (0.11, 0.06, 0.09), (0, top - 0.07, HEAD_D / 2 + 0.045), (25, 0, 0), radius=0.03)
    blob(h, hair, (0, top - 0.18, HEAD_D / 2 + 0.09), (0.07, 0.13, 0.06), (18, 0, 0))
    blob(h, hair_dark, (0.01, top - 0.32, HEAD_D / 2 + 0.105), (0.045, 0.07, 0.04), (10, 0, -8))
    # A leaf hair clip.
    blob(h, "gloss:#7fb069", (0.15, top - 0.06, HF - 0.03), (0.04, 0.018, 0.012), (0, 0, 30))
    blob(h, "gloss:#a6cf8a", (0.19, top - 0.045, HF - 0.03), (0.03, 0.014, 0.012), (0, 0, -20))

    # ---- body: a mustard knit top under denim dungarees
    b = r.part("body", (0, NECK, 0))
    rbox(b, top_knit, (BODY_W - 0.01, NECK - HIP - 0.02, BODY_D - 0.01), (0, (NECK + HIP) / 2 + 0.01, 0),
         radius=0.05)
    ribs(b, top_knit, -0.17, 0.17, HIP + 0.2, NECK - 0.05, -FRONT, every=0.03, width=0.012, depth=0.005,
         side=1)
    band(b, top_knit, 0.2, 0.15, NECK - 0.03, NECK + 0.01)
    # Waistband all round, bib on the front, straps over the shoulders.
    rbox(b, denim, (BODY_W + 0.012, 0.13, BODY_D + 0.012), (0, HIP + 0.06, 0), radius=0.03)
    rbox(b, denim, (0.27, 0.24, 0.02), (0, HIP + 0.22, FRONT - 0.006), radius=0.02)
    rbox(b, denim_light, (0.13, 0.08, 0.012), (0, HIP + 0.23, FRONT - 0.018), radius=0.012)
    for x0, x1, y in ((-0.065, 0.065, HIP + 0.27), (-0.065, 0.065, HIP + 0.19)):
        rbox(b, stitch, (x1 - x0, 0.004, 0.006), (0, y, FRONT - 0.025), radius=0.0015)
    # A little flower stitched on the pocket.
    for i in range(5):
        ang = i * 72
        blob(b, "cloth:#f6efe2", (0.0 + 0.013 * math.cos(math.radians(ang)), HIP + 0.23 + 0.013 * math.sin(
            math.radians(ang)), FRONT - 0.026), (0.009, 0.009, 0.004))
    blob(b, "cloth:#f0c34e", (0, HIP + 0.23, FRONT - 0.029), (0.007, 0.007, 0.004))
    for s in (-1, 1):
        x = s * 0.105
        rbox(b, denim, (0.05, NECK - (HIP + 0.3) + 0.03, 0.016), (x, (NECK + HIP + 0.3) / 2, FRONT - 0.008),
             radius=0.008)
        rbox(b, denim, (0.05, 0.03, BODY_D + 0.02), (x, NECK - 0.008, 0), radius=0.01)
        rbox(b, denim, (0.05, 0.3, 0.016), (x, NECK - 0.15, -FRONT + 0.008), (0, 0, -s * 14), radius=0.008)
        # Brass button where each strap meets the bib.
        blob(b, "brass", (x, HIP + 0.33, FRONT - 0.02), (0.018, 0.018, 0.008))
        # Side seam stitching on the waistband.
        rbox(b, stitch, (0.004, 0.1, 0.006), (s * (BODY_W / 2 + 0.006), HIP + 0.06, 0), radius=0.0015)
    for x0 in (-0.12, 0.12):
        rbox(b, stitch, (0.07, 0.004, 0.006), (x0, HIP + 0.115, FRONT - 0.008), radius=0.0015)

    # ---- arms: slim, mustard sleeves with ribbed cuffs
    aw, ad = 0.15, 0.19
    for key, s in (("arm_l", -1), ("arm_r", 1)):
        cx = s * (BODY_W / 2 + aw / 2 + 0.005)
        a = r.part(key, (cx, NECK - 0.05, 0))
        sleeve(a, top_knit, cx, aw, ad, top_knit)
        hand(a, skin, cx, aw, ad)

    # ---- legs: dungaree legs, rolled cuffs, striped socks, strap shoes
    lw, ld = 0.19, 0.21
    for key, s in (("leg_l", -1), ("leg_r", 1)):
        cx = s * (lw / 2 + 0.005)
        g = r.part(key, (cx, HIP, 0))
        rbox(g, denim, (lw, HIP - 0.21, ld), (cx, (HIP + 0.21) / 2 + 0.01, 0), radius=0.035)
        rbox(g, stitch, (0.004, HIP - 0.25, 0.006), (cx + s * (lw / 2 - 0.03), (HIP + 0.24) / 2, -ld / 2 - 0.002),
             radius=0.0015)
        rbox(g, denim_light, (lw + 0.022, 0.055, ld + 0.022), (cx, 0.205, 0), radius=0.018)
        for i, colour in enumerate(("knit:#f4ead6", "knit:#c9574b", "knit:#f4ead6", "knit:#c9574b")):
            y = 0.165 - i * 0.022
            rbox(g, colour, (lw - 0.012, 0.023, ld - 0.012), (cx, y, 0), radius=0.01)
        rbox(g, shoe, (lw - 0.004, 0.08, ld + 0.01), (cx, 0.055, -0.004), radius=0.035)
        rbox(g, sole, (lw + 0.01, 0.026, ld + 0.03), (cx, 0.013, -0.008), radius=0.011)
        # Strap and buckle.
        rbox(g, shoe, (lw + 0.006, 0.02, 0.03), (cx, 0.095, -0.03), radius=0.008)
        blob(g, "brass", (cx + s * (lw / 2 + 0.002), 0.095, -0.03), (0.006, 0.01, 0.01))
        # A little bow on the toe.
        for t in (-1, 1):
            blob(g, "cloth:#c9574b", (cx + t * 0.016, 0.085, -ld / 2 - 0.012), (0.016, 0.01, 0.006), (0, 0, t * 15))




# ------------------------------------------------------------------ animals
# Parts: "head" (turns at the neck), "body" (origin at its middle) and the
# legs "leg_fl", "leg_fr", "leg_bl", "leg_br" (front/back, left/right),
# each turning at the hip.

def animal_eye(m, x, y, z, side, size=0.05):
    """A friendly round eye on the side-front of a head (side -1 left, +1 right)."""
    rbox(m, "eye:#2a1f1c", (0.012, size * 1.15, size), (x + side * 0.004, y, z), radius=0.012)
    rbox(m, "gloss:#ffffff", (0.008, size * 0.36, size * 0.36), (x + side * 0.009, y + size * 0.22, z - size * 0.16),
         radius=0.005)


def front_eyes(m, y, z, spread, size=0.055):
    for s in (-1, 1):
        rbox(m, "eye:#2a1f1c", (size, size * 1.15, 0.012), (s * spread, y, z - 0.002), radius=0.014)
        rbox(m, "gloss:#ffffff", (size * 0.38, size * 0.38, 0.008), (s * spread - s * size * 0.15, y + size * 0.24, z - 0.008),
             radius=0.006)


def legs4(r, mat, hoof, w, h, xs, zf, zb, hoof_h=0.06, sock=None, sock_h=0.0):
    for key, x, z in (("leg_fl", -xs, zf), ("leg_fr", xs, zf), ("leg_bl", -xs, zb), ("leg_br", xs, zb)):
        g = r.part(key, (x, h, z))
        rbox(g, mat, (w, h - hoof_h + 0.02, w), (x, (h + hoof_h) / 2 + 0.01, z), radius=0.03)
        rbox(g, hoof, (w + 0.012, hoof_h, w + 0.012), (x, hoof_h / 2, z), radius=0.016)
        # The cleft of the hoof.
        rbox(g, "leather:#2a1f1a", (0.01, hoof_h * 0.7, 0.012), (x, hoof_h * 0.4, z - w / 2 - 0.004), radius=0.003)
        if sock:
            rbox(g, sock, (w + 0.04, sock_h, w + 0.04), (x, h - sock_h / 2 + 0.01, z), radius=0.03)
            for i in range(4):
                a = i * math.pi / 2 + 0.6
                blob(g, sock, (x + math.cos(a) * w * 0.55, h - sock_h - 0.005, z + math.sin(a) * w * 0.55),
                     (0.035, 0.03, 0.035))


def cow(r):
    hide = "cloth:#f1e6d4"
    patch = "cloth:#8b5a3a"
    nose = "skin:#f0b4a4"
    horn = "gloss:#efe3c4"
    hoof = "leather:#4a3a30"
    L0, L1 = 0.36, 0.86          # body bottom and top
    b = r.part("body", (0, (L0 + L1) / 2, 0))
    rbox(b, hide, (0.64, L1 - L0, 1.0), (0, (L0 + L1) / 2, 0.02), radius=0.07)
    # Soft brown patches wrapping the back and sides.
    for x, y, z, sx, sy, sz in ((0.0, L1, 0.18, 0.36, 0.03, 0.34), (-0.32, 0.66, 0.24, 0.03, 0.26, 0.3),
                                (0.32, 0.58, -0.18, 0.03, 0.22, 0.26), (0.32, 0.7, 0.32, 0.03, 0.16, 0.18),
                                (-0.1, L1, -0.3, 0.26, 0.03, 0.22), (-0.32, 0.56, -0.28, 0.03, 0.14, 0.16)):
        # Flush with the hide, standing proud by a few millimetres only.
        rbox(b, patch, (sx if sx > 0.1 else 0.016, sy if sy > 0.1 else 0.016, sz),
             (x if abs(x) < 0.3 else x * 1.0, y if sy > 0.1 else L1 + 0.002, z), radius=0.008)
    # Udder and tail.
    rbox(b, nose, (0.2, 0.06, 0.18), (0, L0 - 0.01, 0.32), radius=0.03)
    for s in (-1, 1):
        for t in (-1, 1):
            rbox(b, nose, (0.025, 0.04, 0.025), (s * 0.05, L0 - 0.05, 0.32 + t * 0.05), radius=0.01)
    b.rod(hide, (0, L1 - 0.04, 0.52), (0, L1 - 0.34, 0.6), 0.018)
    blob(b, patch, (0, L1 - 0.38, 0.6), (0.035, 0.06, 0.035))

    hz = -0.5                      # front of the body
    h = r.part("head", (0, 0.8, hz + 0.05))
    hy = 0.86
    rbox(h, patch, (0.44, 0.4, 0.32), (0, hy, hz - 0.12), radius=0.06)
    # A cream blaze down the face and a pink muzzle.
    rbox(h, hide, (0.14, 0.26, 0.02), (0, hy + 0.04, hz - 0.28), radius=0.02)
    rbox(h, nose, (0.34, 0.16, 0.1), (0, hy - 0.12, hz - 0.29), radius=0.045)
    for s in (-1, 1):
        rbox(h, "lip:#b86f66", (0.04, 0.05, 0.012), (s * 0.08, hy - 0.11, hz - 0.345), radius=0.012)
    front_eyes(h, hy + 0.05, hz - 0.28, 0.135)
    for s in (-1, 1):
        # Ears out to the side, horns curling up.
        rbox(h, patch, (0.12, 0.06, 0.08), (s * 0.27, hy + 0.1, hz - 0.06), (0, 0, s * 18), radius=0.025)
        rbox(h, nose, (0.07, 0.03, 0.05), (s * 0.28, hy + 0.1, hz - 0.11), (0, 0, s * 18), radius=0.012)
        h.rod(horn, (s * 0.15, hy + 0.2, hz - 0.08), (s * 0.24, hy + 0.3, hz - 0.08), 0.025)
        blob(h, "cloth:#f6efe2", (s * 0.15, hy - 0.04, hz - 0.29), (0.04, 0.022, 0.006))
    legs4(r, hide, hoof, 0.17, L0 + 0.06, 0.2, -0.34, 0.36)


def pig(r):
    pink = "skin:#f2b4a8"
    dark = "skin:#e39c92"
    snout = "skin:#ea9a8f"
    hoof = "leather:#a5675f"
    L0, L1 = 0.24, 0.66
    b = r.part("body", (0, (L0 + L1) / 2, 0))
    rbox(b, pink, (0.58, L1 - L0, 0.82), (0, (L0 + L1) / 2, 0.02), radius=0.09)
    # A curly tail from little beads.
    for i in range(7):
        a = i * 0.95
        blob(b, pink, (0.035 * math.cos(a), L1 - 0.08 + 0.035 * math.sin(a), 0.44 + i * 0.006), (0.022, 0.022, 0.022))
    # A few darker freckles on the back.
    for x, z in ((-0.12, 0.1), (0.09, -0.05), (0.15, 0.22), (-0.05, -0.2)):
        blob(b, dark, (x, L1 + 0.002, z), (0.04, 0.006, 0.035))

    hz = -0.39
    h = r.part("head", (0, 0.52, hz + 0.05))
    hy = 0.56
    rbox(h, pink, (0.44, 0.4, 0.34), (0, hy, hz - 0.14), radius=0.08)
    rbox(h, snout, (0.2, 0.13, 0.08), (0, hy - 0.06, hz - 0.33), radius=0.04)
    for s in (-1, 1):
        rbox(h, "lip:#b4625d", (0.035, 0.05, 0.012), (s * 0.045, hy - 0.06, hz - 0.373), radius=0.013)
        # Floppy ears folding forward.
        rbox(h, pink, (0.14, 0.03, 0.12), (s * 0.15, hy + 0.2, hz - 0.12), (-35, 0, s * 20), radius=0.012)
        blob(h, "blush:#f08c86", (s * 0.15, hy - 0.08, hz - 0.31), (0.04, 0.022, 0.006))
    front_eyes(h, hy + 0.06, hz - 0.31, 0.12, 0.05)
    legs4(r, pink, hoof, 0.15, L0 + 0.04, 0.18, -0.26, 0.28, hoof_h=0.05)


def sheep(r):
    wool = "knit:#f6f0e4"
    wool_shade = "knit:#e9e0cf"
    face_c = "skin:#d9c3ab"
    hoof = "leather:#4a3a30"
    L0, L1 = 0.34, 0.88
    b = r.part("body", (0, (L0 + L1) / 2, 0))
    rbox(b, wool, (0.66, L1 - L0, 0.92), (0, (L0 + L1) / 2, 0.02), radius=0.12)
    # Fluffy puffs all over, so the fleece looks soft and lumpy.
    import random
    rnd = random.Random(7)
    for _ in range(190):
        face_pick = rnd.random()
        if face_pick < 0.3:
            x, y, z = rnd.uniform(-0.3, 0.3), L1 - 0.01, rnd.uniform(-0.42, 0.46)
        elif face_pick < 0.75:
            x, y, z = rnd.choice((-0.33, 0.33)), rnd.uniform(L0 + 0.06, L1 - 0.06), rnd.uniform(-0.42, 0.46)
        else:
            x, y, z = rnd.uniform(-0.28, 0.28), rnd.uniform(L0 + 0.06, L1 - 0.06), rnd.choice((-0.44, 0.48))
        r0 = rnd.uniform(0.06, 0.1)
        blob(b, wool if rnd.random() < 0.7 else wool_shade, (x, y, z), (r0, r0 * 0.9, r0))
    blob(b, wool, (0, L1 - 0.12, 0.5), (0.07, 0.07, 0.06))

    hz = -0.44
    h = r.part("head", (0, 0.82, hz + 0.08))
    hy = 0.86
    rbox(h, face_c, (0.32, 0.36, 0.3), (0, hy, hz - 0.1), radius=0.07)
    # A small dark nose and a little smile, no snout.
    rbox(h, "lip:#6b4f45", (0.07, 0.035, 0.014), (0, hy - 0.07, hz - 0.252), radius=0.012)
    rbox(h, "lip:#6b4f45", (0.012, 0.04, 0.01), (0, hy - 0.1, hz - 0.252), radius=0.004)
    for s in (-1, 1):
        rbox(h, "lip:#6b4f45", (0.03, 0.01, 0.01), (s * 0.016, hy - 0.122, hz - 0.252), (0, 0, s * 25), radius=0.004)
        rbox(h, face_c, (0.14, 0.05, 0.07), (s * 0.21, hy + 0.06, hz - 0.04), (0, 0, -s * 15), radius=0.02)
        rbox(h, "skin:#e8b9a8", (0.08, 0.025, 0.04), (s * 0.22, hy + 0.06, hz - 0.075), (0, 0, -s * 15), radius=0.01)
        blob(h, "blush:#f0a49a", (s * 0.11, hy - 0.06, hz - 0.253), (0.03, 0.017, 0.005))
    front_eyes(h, hy + 0.04, hz - 0.25, 0.085, 0.045)
    # A woolly fringe on top of the head.
    for x, y, z, rr in ((-0.08, hy + 0.17, hz - 0.12, 0.07), (0.06, hy + 0.18, hz - 0.1, 0.075),
                        (0.0, hy + 0.17, hz - 0.2, 0.06), (0.0, hy + 0.19, hz - 0.02, 0.07)):
        blob(h, wool, (x, y, z), (rr, rr * 0.8, rr))
    legs4(r, face_c, hoof, 0.13, L0 + 0.06, 0.2, -0.3, 0.34, sock=wool, sock_h=0.1)


# ------------------------------------------------------------- critters

def wing(m, mat, root, span, length, side, lobes=((1.0, 0.0),), vein=None, thick=0.006):
    """A flat rounded wing lying in the X/Z plane, out to one side."""
    for scale, dz in lobes:
        blob(m, mat, (root[0] + side * span * 0.5 * scale, root[1], root[2] + dz),
             (span * 0.5 * scale, thick, length * 0.5 * scale))
    if vein:
        rbox(m, vein, (span * 0.8, thick * 1.4, 0.008), (root[0] + side * span * 0.42, root[1], root[2]), radius=0.003)


def bee(r):
    """A honeybee in the game's look: soft furry gold and brown, a tapered
    striped abdomen, big dark eyes, six little legs and clear veined wings."""
    gold = "fuzz:#d9a23c"
    amber = "fuzz:#8a5a26"
    brown = "fuzz:#2e1e12"
    shell = "leather:#2a1c12"
    b = r.part("body", (0, 0.0, 0))
    # Fuzzy thorax in the middle.
    blob(b, amber, (0, 0.012, -0.02), (0.052, 0.05, 0.05))
    # Abdomen: a tapered egg behind, dipping a little, with three brown bands.
    blob(b, gold, (0, -0.004, 0.065), (0.056, 0.05, 0.075), rot=(-8, 0, 0))
    for z, w in ((0.045, 0.057), (0.08, 0.052), (0.112, 0.04)):
        blob(b, brown, (0, -0.004 - (z - 0.045) * 0.14, z), (w, w * 0.9, 0.013), rot=(-8, 0, 0))
    b.rod(shell, (0, -0.016, 0.135), (0, -0.022, 0.158), 0.005, 8)
    # Head: dark and a little flat, with big glossy eyes on the sides.
    blob(b, brown, (0, 0.012, -0.08), (0.048, 0.046, 0.034))
    for s_ in (-1, 1):
        blob(b, "eye:#120c08", (s_ * 0.036, 0.018, -0.086), (0.017, 0.028, 0.022), rot=(0, s_ * 18, 0))
        blob(b, "gloss:#8a7a6a", (s_ * 0.043, 0.03, -0.096), (0.004, 0.006, 0.003))
        # Elbowed antennae.
        b.rod(shell, (s_ * 0.012, 0.04, -0.098), (s_ * 0.02, 0.07, -0.11), 0.0032, 6)
        b.rod(shell, (s_ * 0.02, 0.07, -0.11), (s_ * 0.03, 0.07, -0.14), 0.0028, 6)
        # Three legs a side, tucked under the thorax.
        for i, z in enumerate((-0.04, -0.018, 0.006)):
            hip = (s_ * 0.03, -0.02, z)
            knee = (s_ * 0.055, -0.05, z + 0.006 * (i - 1))
            foot = (s_ * 0.05, -0.075, z + 0.02 * (i - 1))
            b.rod(shell, hip, knee, 0.0045, 6)
            b.rod(shell, knee, foot, 0.0035, 6)
    # Two clear wings a side, a big front one and a smaller back one.
    for key, s_ in (("wing_l", -1), ("wing_r", 1)):
        root = (s_ * 0.022, 0.052, -0.03)
        g = r.part(key, root)
        blob(g, "beewing:#ffffff", (s_ * 0.075, 0.058, -0.01), (0.058, 0.0025, 0.026), rot=(0, s_ * -12, s_ * 6))
        blob(g, "beewing:#ffffff", (s_ * 0.058, 0.055, 0.025), (0.038, 0.0025, 0.018), rot=(0, s_ * -24, s_ * 6))


def butterfly(r):
    b = r.part("body", (0, 0, 0))
    b.rod("knit:#3a2a20", (0, 0, -0.06), (0, 0, 0.07), 0.012, 8)
    blob(b, "knit:#3a2a20", (0, 0.005, -0.07), (0.016, 0.016, 0.016))
    for s in (-1, 1):
        b.rod("knit:#3a2a20", (s * 0.004, 0.01, -0.08), (s * 0.03, 0.04, -0.12), 0.003, 6)
        blob(b, "knit:#3a2a20", (s * 0.03, 0.04, -0.12), (0.006, 0.006, 0.006))
    for key, s in (("wing_l", -1), ("wing_r", 1)):
        g = r.part(key, (s * 0.01, 0.0, 0))
        # A big front wing and a smaller round back wing, with spots.
        blob(g, "wing:#f2a541", (s * 0.075, 0.0, -0.03), (0.07, 0.004, 0.055))
        blob(g, "wing:#f2a541", (s * 0.06, 0.0, 0.045), (0.05, 0.004, 0.04))
        blob(g, "wingdark:#3b2a22", (s * 0.12, 0.002, -0.05), (0.026, 0.004, 0.022))
        blob(g, "wingdark:#3b2a22", (s * 0.085, 0.002, 0.06), (0.016, 0.004, 0.014))
        blob(g, "wingdot:#fff6e0", (s * 0.12, 0.004, -0.05), (0.009, 0.004, 0.008))


def beehive(r):
    """A wild hive grown round a branch: the branch runs along X through the
    top (the origin), and the hive hangs below in layers of papery wax, with a
    dark doorway, a peek of comb and a drip of honey."""
    import random
    rnd = random.Random(7)
    b = r.part("body", (0, 0, 0))
    # The collar that wraps the branch, long along it.
    blob(b, "paper:#ffffff", (0, 0.0, 0), (0.17, 0.09, 0.1))
    blob(b, "paper:#ffffff", (0, -0.06, 0), (0.15, 0.08, 0.14))
    # Layered body: rings that bulge, tuck in, and lean a little like real nests.
    layers = [(-0.1, 0.17), (-0.18, 0.205), (-0.27, 0.225), (-0.36, 0.22), (-0.45, 0.195), (-0.53, 0.15), (-0.6, 0.08)]
    for i, (y, rad) in enumerate(layers):
        sway = (rnd.uniform(-0.012, 0.012), 0, rnd.uniform(-0.012, 0.012))
        top, bottom = y + 0.07, y - 0.035
        tint = "paper:#ffffff" if i % 2 == 0 else "paper:#f0e2c8"
        b.lathe(tint, (sway[0], top, sway[2]), (sway[0], bottom, sway[2]), [
            (0, 0), (rad * 0.8, 0.0), (rad * 0.97, 0.05), (rad, 0.085), (rad * 0.9, 0.105), (0, 0.105)], 28, smooth=70)
    # The doorway, low on the front, with comb inside and a drip of honey.
    blob(b, "eye:#2a1608", (0, -0.42, -0.2), (0.06, 0.045, 0.03))
    for dx in (-0.025, 0.0, 0.025):
        blob(b, "hive:#d9922c", (dx, -0.425, -0.19), (0.011, 0.011, 0.008))
    blob(b, "gloss:#f2a72e", (0.04, -0.47, -0.205), (0.012, 0.03, 0.012))
    blob(b, "gloss:#f2a72e", (0.043, -0.505, -0.2), (0.009, 0.012, 0.009))


# ------------------------------------------------------------------ monsters
# Our own night monsters, in Willow's cozy style: a mossy, shambling zombie in
# old patched clothes, and a skeleton of rounded ivory bones with a wooden bow.

def zombie(r):
    skin = "skin:#93a47c"
    skin_dark = "skin:#7a8c64"
    moss = "cloth:#5d7a3c"
    hair = "hair:#3b3a2c"
    shirt = "cloth:#9a9a8c"
    vest = "knit:#b08a3e"
    trousers = "cloth:#6b5340"
    patch = "cloth:#8c6f4f"
    boot = "leather:#4a3a2e"

    h = r.part("head", (0, NECK, 0))
    head_base(h, skin, ear=False)
    for s in (-1, 1):
        rbox(h, skin, (0.04, 0.08, 0.06), (s * (HEAD_W / 2 + 0.01), NECK + 0.17, 0.02), radius=0.018)
    ey = NECK + 0.18
    for s in (-1, 1):
        x = s * 0.105
        # Sunken, shadowy eyes with a faint pale glow.
        rbox(h, "eye:#2c3324", (0.09, 0.08, 0.012), (x, ey, HF - 0.002), radius=0.016)
        rbox(h, "gloss:#d9d38f", (0.03, 0.026, 0.01), (x + s * 0.01, ey - 0.004, HF - 0.007), radius=0.008)
        # Heavy, tired brows.
        rbox(h, skin_dark, (0.1, 0.03, 0.02), (x, ey + 0.058, HF - 0.004), (0, 0, s * 10), radius=0.01)
    rbox(h, skin_dark, (0.05, 0.04, 0.024), (0, ey - 0.065, HF - 0.008), radius=0.012)
    # A crooked, stitched mouth.
    rbox(h, "eye:#2c2a20", (0.13, 0.016, 0.01), (0.01, ey - 0.13, HF - 0.003), (0, 0, -4), radius=0.006)
    for i in range(5):
        rbox(h, "cloth:#d8cfb0", (0.006, 0.034, 0.008), (-0.045 + i * 0.026, ey - 0.13, HF - 0.007), radius=0.002)
    # Patchy hair and a tuft of moss on top.
    top = NECK + HEAD
    rbox(h, hair, (HEAD_W + 0.02, 0.06, HEAD_D * 0.75), (0.02, top - 0.01, 0.05), radius=0.03)
    for x, z, ln in ((-0.15, -0.12, 0.08), (0.05, -0.15, 0.1), (0.17, -0.1, 0.07), (-0.05, 0.12, 0.09)):
        rbox(h, hair, (0.09, ln, 0.07), (x, top - ln / 2 + 0.01, z), (10, 0, x * 80), radius=0.025)
    blob(h, moss, (-0.12, top + 0.01, 0.06), (0.09, 0.035, 0.08))
    blob(h, moss, (HEAD_W / 2 - 0.01, NECK + 0.3, 0.1), (0.03, 0.06, 0.06))

    b = r.part("body", (0, NECK, 0))
    rbox(b, shirt, (BODY_W, NECK - HIP - 0.02, BODY_D), (0, (NECK + HIP) / 2 + 0.01, 0), radius=0.045)
    # A ragged knit vest, open at the front, with a frayed hem.
    for sx in (-1, 1):
        rbox(b, vest, (BODY_W / 2 - 0.04, NECK - HIP - 0.06, BODY_D + 0.02),
             (sx * (BODY_W / 4 + 0.02), (NECK + HIP) / 2 + 0.03, 0), radius=0.03)
        for i in range(3):
            rbox(b, vest, (0.05, 0.05, BODY_D + 0.02), (sx * (0.06 + i * 0.05), HIP + 0.04 - (i % 2) * 0.02, 0),
                 (0, 0, (i - 1) * 12), radius=0.015)
    rbox(b, vest, (BODY_W + 0.02, 0.2, 0.05), (0, (NECK + HIP) / 2 + 0.03, BODY_D / 2 + 0.005), radius=0.03)
    blob(b, moss, (0.13, NECK - 0.02, 0.0), (0.07, 0.03, 0.1))
    for i, (x, y) in enumerate(((-0.05, NECK - 0.12), (-0.04, NECK - 0.22))):
        blob(b, "cloth:#5b4a35", (x, y, FRONT - 0.006), (0.012, 0.012, 0.005))

    aw, ad = 0.17, 0.19
    for key, sx in (("arm_l", -1), ("arm_r", 1)):
        cx = sx * (BODY_W / 2 + aw / 2 + 0.005)
        a = r.part(key, (cx, NECK - 0.05, 0))
        top_y = NECK + 0.005
        rbox(a, shirt, (aw, 0.2, ad), (cx, top_y - 0.1, 0), radius=0.04)
        # Torn sleeve, bare arm and a big hand.
        for i in range(3):
            rbox(a, shirt, (0.05, 0.05, ad + 0.01), (cx - 0.05 + i * 0.05, top_y - 0.2 - (i % 2) * 0.02, 0),
                 (0, 0, (i - 1) * 15), radius=0.012)
        rbox(a, skin, (aw - 0.03, top_y - HIP - 0.25, ad - 0.03), (cx, (top_y - 0.2 + HIP + 0.05) / 2, 0), radius=0.035)
        rbox(a, skin, (aw - 0.01, 0.11, ad - 0.01), (cx, HIP + 0.055, 0), radius=0.03)
        if sx > 0:
            blob(a, moss, (cx + 0.06, top_y - 0.05, 0.02), (0.04, 0.05, 0.06))

    lw, ld = 0.19, 0.21
    for key, sx in (("leg_l", -1), ("leg_r", 1)):
        cx = sx * (lw / 2 + 0.005)
        g = r.part(key, (cx, HIP, 0))
        rbox(g, trousers, (lw, HIP - 0.12, ld), (cx, (HIP + 0.12) / 2 + 0.01, 0), radius=0.035)
        if sx < 0:
            rbox(g, patch, (0.1, 0.1, 0.012), (cx, 0.27, -ld / 2 - 0.004), (0, 0, 8), radius=0.01)
            for i in range(4):
                rbox(g, "cloth:#e0d5b8", (0.012, 0.004, 0.006), (cx - 0.05, 0.24 + i * 0.022, -ld / 2 - 0.01),
                     radius=0.002)
        else:
            # A torn cuff showing a green shin.
            rbox(g, skin, (lw - 0.03, 0.06, ld - 0.03), (cx, 0.13, 0), radius=0.02)
        rbox(g, boot, (lw + 0.004, 0.1, ld + 0.01), (cx, 0.05, -0.01), radius=0.03)
        rbox(g, "leather:#2e241c", (lw + 0.012, 0.025, ld + 0.03), (cx, 0.012, -0.012), radius=0.01)


def _bone(m, mat, a, b, w, knob=1.6):
    """A rounded bone from point a to point b (Godot coords), knobbly ends."""
    a, b = Vector(a), Vector(b)
    mid = (a + b) / 2
    ln = (b - a).length
    d = (b - a).normalized()
    ob = rbox(m, mat, (w, ln, w), tuple(mid), radius=w * 0.45)
    # Tilt from vertical towards d (only small tilts are used here).
    rx = math.degrees(math.atan2(-d.z, d.y))
    rz = math.degrees(math.atan2(-d.x, d.y))
    if abs(rx) > 0.1 or abs(rz) > 0.1:
        turn(ob, tuple(mid), (rx, 0, rz))
    for p in (a, b):
        blob(m, mat, tuple(p), (w * knob / 2, w * knob / 2.2, w * knob / 2))


def skeleton(r):
    bone = "bone:#e9e2cd"
    shade = "bone:#cfc6ad"
    hole = "eye:#1f1b17"

    h = r.part("head", (0, NECK, 0))
    cy = NECK + HEAD / 2
    rbox(h, bone, (HEAD_W - 0.02, HEAD - 0.04, HEAD_D - 0.02), (0, cy + 0.02, 0), radius=0.09, step=0.04)
    ey = NECK + 0.19
    for s in (-1, 1):
        # Round, hollow eye sockets with a tiny spark deep inside.
        blob(h, hole, (s * 0.1, ey, HF + 0.006), (0.058, 0.055, 0.02))
        blob(h, "gloss:#f3f0e6", (s * 0.1 + 0.01, ey + 0.01, HF - 0.006), (0.009, 0.009, 0.004))
        rbox(h, shade, (0.1, 0.022, 0.02), (s * 0.1, ey + 0.065, HF - 0.003), (0, 0, s * 6), radius=0.009)
    # Nose: a little upside-down heart.
    for s in (-1, 1):
        blob(h, hole, (s * 0.012, ey - 0.07, HF + 0.002), (0.014, 0.022, 0.012))
    # Jaw and a row of rounded teeth.
    rbox(h, bone, (HEAD_W - 0.1, 0.07, HEAD_D - 0.08), (0, NECK + 0.045, -0.01), radius=0.03)
    rbox(h, hole, (0.22, 0.012, 0.01), (0, NECK + 0.08, HF + 0.016), radius=0.005)
    for i in range(6):
        rbox(h, bone, (0.03, 0.04, 0.014), (-0.09 + i * 0.036, NECK + 0.08, HF + 0.012), radius=0.008)
    rbox(h, bone, (0.08, 0.08, 0.08), (0, NECK + 0.0, 0.0), radius=0.03)

    b = r.part("body", (0, NECK, 0))
    # Spine, ribcage hoops and a pelvis.
    _bone(b, shade, (0, HIP + 0.02, 0.06), (0, NECK - 0.02, 0.06), 0.05, 1.3)
    for i in range(4):
        y = NECK - 0.07 - i * 0.07
        w = BODY_W - 0.04 - i * 0.03
        rbox(b, bone, (w, 0.036, 0.03), (0, y, FRONT + 0.03), radius=0.014)
        for sx in (-1, 1):
            rbox(b, bone, (0.03, 0.036, BODY_D - 0.03), (sx * (w / 2 - 0.012), y, 0.02), radius=0.014)
        rbox(b, bone, (w, 0.036, 0.03), (0, y, BODY_D / 2 - 0.0), radius=0.014)
    rbox(b, bone, (0.05, 0.22, 0.03), (0, NECK - 0.15, FRONT + 0.025), radius=0.015)
    rbox(b, bone, (BODY_W - 0.02, 0.05, 0.05), (0, NECK - 0.015, 0.02), radius=0.022)
    rbox(b, bone, (BODY_W - 0.06, 0.09, BODY_D - 0.04), (0, HIP + 0.03, 0.01), radius=0.035)

    for key, sx in (("arm_l", -1), ("arm_r", 1)):
        cx = sx * (BODY_W / 2 + 0.06)
        a = r.part(key, (cx, NECK - 0.05, 0))
        _bone(a, bone, (cx, NECK - 0.02, 0), (cx, HIP + 0.24, 0), 0.06)
        _bone(a, bone, (cx, HIP + 0.24, 0), (cx, HIP + 0.08, 0), 0.05)
        rbox(a, bone, (0.08, 0.07, 0.09), (cx, HIP + 0.04, 0), radius=0.025)
        for i in range(3):
            rbox(a, shade, (0.016, 0.05, 0.016), (cx - 0.025 + i * 0.025, HIP - 0.01, -0.02), radius=0.006)
        if sx < 0:
            # The bow, in the left hand: our own simple curved stave of wood
            # with a pale cord. Held along the arm, it stands up when aimed.
            wood = "leather:#8a5a32"
            grip = "leather:#4a3020"
            hy = HIP + 0.02
            rbox(a, grip, (0.05, 0.07, 0.06), (cx, hy, 0), radius=0.015)
            for side in (-1, 1):
                for i in range(9):
                    t = i / 8.0
                    z = side * (0.03 + t * 0.21)
                    y = hy + 0.005 + t * t * 0.13
                    rbox(a, wood, (0.034, 0.034, 0.06), (cx, y, z), (side * math.degrees(math.atan(2 * t * 0.13 / 0.21)), 0, 0), radius=0.012)
                rbox(a, wood, (0.03, 0.05, 0.03), (cx, hy + 0.15, side * 0.255), radius=0.01)
            rbox(a, "cloth:#efe8d6", (0.006, 0.006, 0.5), (cx, hy + 0.16, 0), radius=0.002)

    for key, sx in (("leg_l", -1), ("leg_r", 1)):
        cx = sx * 0.075
        g = r.part(key, (cx, HIP, 0))
        _bone(g, bone, (cx, HIP - 0.02, 0), (cx, 0.24, 0), 0.065)
        _bone(g, bone, (cx, 0.24, 0), (cx, 0.06, 0), 0.055)
        rbox(g, bone, (0.09, 0.05, 0.15), (cx, 0.025, -0.03), radius=0.02)


MONSTERS = {"zombie": zombie, "skeleton": skeleton}


CRITTERS = {"bee": bee, "butterfly": butterfly, "beehive": beehive}


ANIMALS = {"cow": cow, "pig": pig, "sheep": sheep}

CHARACTERS = {"boy": boy, "girl": girl, **ANIMALS, **CRITTERS, **MONSTERS}


# ------------------------------------------------------------------ preview

def colour(name):
    if "#" in name:
        h = name.split("#")[1]
        c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return tuple(x ** 2.2 for x in c)
    c = PREVIEW_COLOURS.get(name, (0.8, 0.8, 0.8))
    return tuple(x ** 2.2 for x in c)


def preview_materials():
    for m in bpy.data.materials:
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        attr = nt.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "AO"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs[6].default_value = (*colour(m.name), 1.0)
        nt.links.new(attr.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        kind = m.name.split(":")[0]
        rough = {"skin": 0.55, "hair": 0.5, "eye": 0.15, "gloss": 0.1, "brass": 0.3, "leather": 0.45,
                 "lip": 0.5, "blush": 0.8}.get(kind, 0.85)
        bsdf.inputs["Roughness"].default_value = rough
        if kind == "brass":
            bsdf.inputs["Metallic"].default_value = 1.0
        if kind == "skin":
            bsdf.inputs["Subsurface Weight"].default_value = 0.15
            bsdf.inputs["Subsurface Radius"].default_value = (0.02, 0.008, 0.005)
        if kind in ("knit", "cloth", "denim"):
            bsdf.inputs["Sheen Weight"].default_value = 0.5
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def render_preview(path, rigs, yaws=(0, -35, 180), gap=0.78, group_gap=1.0, scale=5.0, height=0.74):
    """All characters side by side, front and three-quarter views."""
    scene = bpy.context.scene
    preview_materials()
    placed = []
    xs = []
    x = 1.6
    for joined in rigs:
        for yaw in yaws:
            dup = {}
            root = bpy.data.objects.new("view", None)
            scene.collection.objects.link(root)
            for key, ob in joined.items():
                c = ob.copy()
                c.parent = root
                c.hide_render = False
                scene.collection.objects.link(c)
                dup[key] = c
            root.location = P(x, 0, 0)
            xs.append(x)
            root.rotation_euler = (0, 0, math.radians(yaw))
            placed.append(root)
            x -= gap if yaw != yaws[-1] else group_gap
    # Ground and backdrop.
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.72, 0.45, 1)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    ground.data.materials.append(gm)
    world = scene.world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.78, 0.86, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.2
    sun.data.angle = math.radians(8)
    sun.data.color = (1.0, 0.95, 0.86)
    sun.rotation_euler = (math.radians(52), 0, math.radians(-35))
    scene.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    centre = (min(xs) + max(xs)) / 2
    cam.location = P(centre, height, -6)
    cam.rotation_euler = (math.radians(90), 0, math.radians(180))
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = 2000
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    scene.cycles.samples = 96
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    try:
        scene.cycles.use_denoising = True
    except AttributeError:
        pass
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    out = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "models", "characters")
    preview = None
    if "--preview" in args:
        i = args.index("--preview")
        preview = args[i + 1]
        args = args[:i] + args[i + 2:]
    wanted = args[1:] or list(CHARACTERS)
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rigs = []
    for name in wanted:
        r = Rig(name)
        CHARACTERS[name](r)
        joined = r.finish(os.path.abspath(os.path.join(out, name + ".glb")))
        # Keep them for the preview; tuck this one aside so the next bakes alone.
        for key, ob in joined.items():
            ob.hide_render = True
            # Free the plain part names ("head", ...) for the next character.
            ob.name = f"{name}_{key}_done"
        rigs.append(joined)
    for joined in rigs:
        for ob in joined.values():
            ob.hide_render = True
    if preview:
        if all(n in CRITTERS for n in wanted):
            render_preview(os.path.abspath(preview), rigs, yaws=(-40,), gap=0.6, group_gap=0.6, scale=1.6,
                           height=0.15)
        elif all(n in ANIMALS for n in wanted):
            render_preview(os.path.abspath(preview), rigs, yaws=(-40,), gap=1.7, group_gap=1.7, scale=5.2,
                           height=0.55)
        else:
            render_preview(os.path.abspath(preview), rigs)


if __name__ == "__main__":
    main()
