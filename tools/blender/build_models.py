"""Willow furniture and building parts, modelled in Blender from code.

Run with Blender's Python package (pip install bpy):

    python3 tools/blender/build_models.py [out_dir] [model ...]

Every model is our own design. Each one is built from parts with bevelled
edges, joined into one object, given baked ambient occlusion in its vertex
colours (Cycles) and exported as glTF (.glb) into res://models/.

Coordinates below are Godot's: +Y up, models face -Z, 1 unit = 1 grid cell,
origin at the floor centre of the cell. P() and S() turn them into Blender's
+Z-up space; the glTF exporter turns them back.

Material names are keys the game resolves at runtime (scripts/world/blocks.gd):
"paint:#rrggbb", "enamel:#rrggbb", "brass", "chrome", "butcher" and so on.
"$frame" and "$glass" are filled in per item (a brick window gets a brick
frame, a tinted window gets tinted glass).
"""

import math
import os
import sys

import bpy  # must come first: it sets up bmesh and mathutils
import bmesh
from mathutils import Matrix, Vector

# ------------------------------------------------------------------ keys

CABINET = "paint:#a7b99d"      # soft sage
CARCASS = "paint:#98ab8f"
KICK = "paint:#5d6a58"
WORKTOP = "butcher"
BRASS = "brass"
CHROME = "chrome"
ENAMEL = "enamel:#f1e9d8"      # warm cream
ENAMEL_DARK = "enamel:#2f3033"
FRIDGE = "enamel:#cfe4d8"      # pale mint
IRON = "iron"
BLACK_GLASS = "black_glass"
WOOD = "work_wood"
WOOD_LIGHT = "work_wood_light"
WOOD_DARK = "work_wood_dark"
STEEL = "steel"
DOOR_PAINT = "paint:#6f8f9c"   # dusty blue-green
FRAME = "$frame"
GLASS = "$glass"

FRONT = -0.37                  # cabinet front face

# Rough colours so the .blend files look right when opened in Blender.
PREVIEW = {
    BRASS: (0.78, 0.6, 0.3), CHROME: (0.85, 0.86, 0.88), WORKTOP: (0.72, 0.5, 0.3),
    IRON: (0.12, 0.12, 0.13), BLACK_GLASS: (0.05, 0.05, 0.06), WOOD: (0.55, 0.37, 0.22),
    WOOD_LIGHT: (0.7, 0.52, 0.33), WOOD_DARK: (0.33, 0.22, 0.13), STEEL: (0.55, 0.57, 0.6),
    FRAME: (0.9, 0.88, 0.84), GLASS: (0.7, 0.85, 0.9), "bark_log": (0.36, 0.26, 0.17),
    "craft_tile": (0.75, 0.58, 0.38),
}


def P(x, y, z):
    """Godot point -> Blender point."""
    return Vector((x, -z, y))


def S(x, y, z):
    """Godot size -> Blender size."""
    return Vector((x, z, y))


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    col = PREVIEW.get(name)
    if col is None and "#" in name:
        h = name.split("#")[1]
        col = tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    m.diffuse_color = (*(col or (0.8, 0.8, 0.8)), 1.0)
    return m


# ------------------------------------------------------------------ build

class Model:
    """Collects bevelled parts, then joins, bakes and exports them."""

    def __init__(self, name):
        self.name = name
        self.parts = []          # objects that cast shade
        self.clear = []          # glass and the like: baked white, cast nothing

    # -- primitives ------------------------------------------------------

    def _object(self, mat, bm, casts=True):
        me = bpy.data.meshes.new(f"{self.name}_part")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(material(mat))
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        (self.parts if casts else self.clear).append(ob)
        return ob

    def box(self, mat, size, center, radius=0.02, casts=True, step=0.07):
        """A box with rounded edges. Big faces are split into a grid so the
        baked shading has enough points to look soft."""
        sx, sy, sz = size
        radius = min(radius, min(size) * 0.49)
        bm = bmesh.new()
        h = S(sx, sy, sz) * 0.5
        c = P(*center)
        # Six grid faces, welded afterwards.
        for axis in range(3):
            for sign in (-1.0, 1.0):
                u_ax, v_ax = [a for a in range(3) if a != axis]
                nu = max(1, int(math.ceil(h[u_ax] * 2 / step)))
                nv = max(1, int(math.ceil(h[v_ax] * 2 / step)))
                grid = []
                for i in range(nu + 1):
                    row = []
                    for j in range(nv + 1):
                        p = Vector((0.0, 0.0, 0.0))
                        p[axis] = h[axis] * sign
                        p[u_ax] = -h[u_ax] + 2 * h[u_ax] * i / nu
                        p[v_ax] = -h[v_ax] + 2 * h[v_ax] * j / nv
                        row.append(bm.verts.new(c + p))
                    grid.append(row)
                for i in range(nu):
                    for j in range(nv):
                        q = (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
                        bm.faces.new(q if sign > 0 else q[::-1])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = self._object(mat, bm, casts)
        for p in ob.data.polygons:
            p.use_smooth = True
        if radius > 0.0005:
            bev = ob.modifiers.new("bevel", "BEVEL")
            bev.width = radius
            bev.segments = 4 if radius > 0.012 else 3
            bev.limit_method = "ANGLE"
            bev.angle_limit = math.radians(30)
            bev.harden_normals = True
            bev.profile = 0.6
        return ob

    def lathe(self, mat, a, b, profile, sides=20, casts=True, smooth=40):
        """Spins a profile of (radius, distance) points round the line a->b."""
        a, b = P(*a), P(*b)
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        bm = bmesh.new()
        rings = []
        for r, t in profile:
            centre = a + d * t
            if r < 1e-6:
                rings.append([bm.verts.new(centre)])
            else:
                rings.append([bm.verts.new(centre + (u * math.cos(2 * math.pi * i / sides)
                                                     + v * math.sin(2 * math.pi * i / sides)) * r)
                              for i in range(sides)])
        for r0, r1 in zip(rings, rings[1:]):
            if len(r0) == 1 and len(r1) == 1:
                continue
            for j in range(sides):
                k = (j + 1) % sides
                if len(r0) == 1:
                    bm.faces.new((r0[0], r1[k], r1[j]))
                elif len(r1) == 1:
                    bm.faces.new((r0[j], r0[k], r1[0]))
                else:
                    bm.faces.new((r0[j], r0[k], r1[k], r1[j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = self._object(mat, bm, casts)
        for p in ob.data.polygons:
            p.use_smooth = True
        ob.data.set_sharp_from_angle(angle=math.radians(smooth))
        return ob

    def rod(self, mat, a, b, radius, sides=14, casts=True):
        """A round bar with domed ends."""
        length = (Vector(b) - Vector(a)).length
        prof = []
        steps = 4
        for i in range(steps + 1):
            ang = math.pi * 0.5 * i / steps
            prof.append((radius * math.sin(ang), radius - radius * math.cos(ang)))
        for i in range(steps, -1, -1):
            ang = math.pi * 0.5 * i / steps
            prof.append((radius * math.sin(ang), length - radius + radius * math.cos(ang)))
        return self.lathe(mat, a, b, prof, sides, casts, smooth=60)

    def ring(self, mat, center, big, small, sides=28, around=8, casts=True):
        """A flat ring (torus) lying on the floor plane."""
        bm = bmesh.new()
        rings = []
        c = P(*center)
        for i in range(sides):
            a = 2 * math.pi * i / sides
            out = Vector((math.cos(a), math.sin(a), 0.0))
            rings.append([bm.verts.new(c + out * (big + small * math.cos(2 * math.pi * j / around))
                                       + Vector((0, 0, small * math.sin(2 * math.pi * j / around))))
                          for j in range(around)])
        for i in range(sides):
            r0, r1 = rings[i], rings[(i + 1) % sides]
            for j in range(around):
                k = (j + 1) % around
                bm.faces.new((r0[j], r1[j], r1[k], r0[k]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = self._object(mat, bm, casts)
        for p in ob.data.polygons:
            p.use_smooth = True
        return ob

    def rotate(self, objs, pivot, degrees_y):
        """Swings parts round a vertical line (Godot's Y) through pivot."""
        m = (Matrix.Translation(P(*pivot)) @ Matrix.Rotation(math.radians(degrees_y), 4, "Z")
             @ Matrix.Translation(-P(*pivot)))
        for ob in objs:
            ob.matrix_world = m @ ob.matrix_world

    # -- finish ------------------------------------------------------------

    def finish(self, path, ground=True, samples=96, reach=0.35):
        scene = bpy.context.scene
        deps = bpy.context.evaluated_depsgraph_get()

        def bake_ready(objs):
            """Applies modifiers and transforms, then joins into one object."""
            if not objs:
                return None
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
            return bpy.context.view_layer.objects.active

        solid = bake_ready(self.parts)
        solid.name = self.name
        floor = None
        if ground:
            fm = bpy.data.meshes.new("floor")
            bm = bmesh.new()
            bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=3.0)
            bm.to_mesh(fm)
            bm.free()
            floor = bpy.data.objects.new("floor", fm)
            scene.collection.objects.link(floor)

        attr = solid.data.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
        solid.data.color_attributes.active_color = attr
        solid.data.color_attributes.render_color_index = solid.data.color_attributes.active_color_index

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.render.bake.target = "VERTEX_COLORS"
        scene.render.bake.use_selected_to_active = False
        if scene.world is None:
            scene.world = bpy.data.worlds.new("World")
        scene.world.light_settings.distance = reach
        bpy.ops.object.select_all(action="DESELECT")
        solid.select_set(True)
        bpy.context.view_layer.objects.active = solid
        bpy.ops.object.bake(type="AO")

        # Soften: AO from 1 (open) to about 0.3 (deep corners), with a gentle
        # lift so nothing turns pitch black.
        data = attr.data
        for c in data:
            ao = c.color[0]
            ao = 0.24 + 0.76 * ao ** 1.35
            c.color = (ao, ao, ao, 1.0)

        if floor:
            bpy.data.objects.remove(floor)
        clear = bake_ready(self.clear)
        if clear:
            a2 = clear.data.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
            for c in a2.data:
                c.color = (1.0, 1.0, 1.0, 1.0)
            bpy.ops.object.select_all(action="DESELECT")
            solid.select_set(True)
            clear.select_set(True)
            bpy.context.view_layer.objects.active = solid
            bpy.ops.object.join()

        # Opaque surfaces first, glass last, so see-through parts draw after.
        mats = list(solid.data.materials)
        order = sorted(range(len(mats)), key=lambda i: (mats[i].name == GLASS, mats[i].name))
        if order != list(range(len(mats))):
            remap = {old: new for new, old in enumerate(order)}
            new_mats = [mats[i] for i in order]
            idx = [remap[p.material_index] for p in solid.data.polygons]
            solid.data.materials.clear()
            for m in new_mats:
                solid.data.materials.append(m)
            for p, i in zip(solid.data.polygons, idx):
                p.material_index = i

        bpy.ops.object.select_all(action="DESELECT")
        solid.select_set(True)
        bpy.context.view_layer.objects.active = solid
        kwargs = dict(filepath=path, export_format="GLB", use_selection=True,
                      export_normals=True, export_texcoords=False, export_materials="EXPORT",
                      export_apply=False, export_yup=True)
        try:
            bpy.ops.export_scene.gltf(export_vertex_color="ACTIVE", **kwargs)
        except TypeError:
            bpy.ops.export_scene.gltf(export_colors=True, **kwargs)
        print(f"wrote {path}: {len(solid.data.polygons)} faces, {len(mats)} materials")


# ------------------------------------------------------------------ pieces

def cabinet_body(m):
    m.box(KICK, (0.9, 0.09, 0.78), (0, 0.045, 0.07), 0.006)
    m.box(CARCASS, (0.96, 0.78, 0.84), (0, 0.48, 0.05), 0.01)
    # Worktop with a small overhang and a softly rounded front edge.
    m.box(WORKTOP, (1.0, 0.05, 0.97), (0, 0.895, -0.005), 0.016)


def shaker(m, key, w, h, cx, cy):
    """Door or drawer front: a frame round a recessed, chamfered panel."""
    t = 0.026
    z = FRONT - t * 0.5
    fw = min(0.065, min(w, h) * 0.22)
    m.box(key, (w, fw, t), (cx, cy + h * 0.5 - fw * 0.5, z), 0.007)
    m.box(key, (w, fw, t), (cx, cy - h * 0.5 + fw * 0.5, z), 0.007)
    m.box(key, (fw, h - fw * 2 + 0.004, t), (cx - w * 0.5 + fw * 0.5, cy, z), 0.007)
    m.box(key, (fw, h - fw * 2 + 0.004, t), (cx + w * 0.5 - fw * 0.5, cy, z), 0.007)
    m.box(key, (w - fw * 2 + 0.01, h - fw * 2 + 0.01, 0.014), (cx, cy, FRONT - 0.007), 0.005)
    # A raised field in the middle of the panel.
    if h > 0.2:
        m.box(key, (w - fw * 2 - 0.05, h - fw * 2 - 0.05, 0.01), (cx, cy, FRONT - 0.016), 0.006)


def pull(m, key, at, length, vertical, stand=0.03, radius=0.0085):
    """A bar pull on two posts. at = front surface point at its middle."""
    along = Vector((0, 1, 0)) if vertical else Vector((1, 0, 0))
    half = along * (length * 0.5 - radius * 1.5)
    at = Vector(at)
    for s in (-1.0, 1.0):
        base = at + half * s
        m.lathe(key, tuple(base), tuple(base + Vector((0, 0, -stand))), [
            (0.0, 0.0), (radius * 1.3, 0.0), (radius * 1.15, 0.004),
            (radius * 0.75, stand * 0.5), (radius * 0.8, stand)], 14)
    mid = at + Vector((0, 0, -stand))
    m.rod(key, tuple(mid - along * length * 0.5), tuple(mid + along * length * 0.5), radius, 16)


def knob(m, key, at, radius, depth):
    at = Vector(at)
    m.lathe(key, tuple(at), tuple(at + Vector((0, 0, -depth))), [
        (0.0, 0.0), (radius * 1.1, 0.0), (radius * 1.15, depth * 0.12),
        (radius * 0.9, depth * 0.3), (radius * 0.85, depth * 0.75),
        (radius * 0.8, depth * 0.95), (radius * 0.6, depth), (0.0, depth)], 24)


def countertop(m):
    cabinet_body(m)
    shaker(m, CABINET, 0.94, 0.16, 0, 0.77)
    pull(m, BRASS, (0, 0.77, FRONT - 0.026), 0.2, False)
    for s in (-1.0, 1.0):
        shaker(m, CABINET, 0.464, 0.555, s * 0.238, 0.4075)
        pull(m, BRASS, (s * 0.05, 0.57, FRONT - 0.026), 0.13, True)
        # Little brass hinge knuckles on the outer edges.
        for y in (0.2, 0.62):
            m.rod(BRASS, (s * 0.468, y - 0.03, FRONT - 0.03), (s * 0.468, y + 0.03, FRONT - 0.03), 0.007, 10)


def drawers(m):
    cabinet_body(m)
    y = 0.125
    for h in (0.26, 0.23, 0.2):
        shaker(m, CABINET, 0.94, h, 0, y + h * 0.5)
        pull(m, BRASS, (0, y + h * 0.5 + h * 0.12, FRONT - 0.026), 0.22, False)
        # A small brass label holder under the pull.
        m.box(BRASS, (0.08, 0.035, 0.006), (0, y + h * 0.5 - h * 0.12, FRONT - 0.03), 0.003)
        y += h + 0.012


def stove(m):
    m.box(ENAMEL_DARK, (0.88, 0.07, 0.76), (0, 0.035, 0.06), 0.008)
    m.box(ENAMEL, (0.96, 0.82, 0.84), (0, 0.48, 0.05), 0.04)
    m.box(ENAMEL_DARK, (0.92, 0.02, 0.76), (0, 0.89, 0.02), 0.008)
    m.box(ENAMEL, (0.96, 0.2, 0.09), (0, 0.99, 0.425), 0.04)
    m.box(CHROME, (0.9, 0.012, 0.03), (0, 1.093, 0.43), 0.005)
    # Clock in the back panel: chrome bezel, cream face, two hands.
    m.lathe(CHROME, (0, 1.0, 0.38), (0, 1.0, 0.367), [
        (0, 0), (0.05, 0), (0.054, 0.004), (0.05, 0.011), (0.042, 0.013), (0, 0.013)], 32)
    m.lathe(ENAMEL, (0, 1.0, 0.368), (0, 1.0, 0.364), [(0, 0), (0.04, 0), (0.04, 0.004), (0, 0.004)], 32)
    m.box(ENAMEL_DARK, (0.004, 0.03, 0.003), (0, 1.013, 0.362), 0.001)
    m.box(ENAMEL_DARK, (0.022, 0.004, 0.003), (0.01, 1.0, 0.362), 0.001)
    for bx in (-0.22, 0.22):
        for bz in (-0.17, 0.19):
            c = Vector((bx, 0.9, bz))
            m.ring(STEEL, tuple(c + Vector((0, 0.006, 0))), 0.055, 0.009, 28, 8)
            m.lathe(IRON, tuple(c), tuple(c + Vector((0, 0.03, 0))), [
                (0, 0), (0.048, 0), (0.046, 0.018), (0.036, 0.028), (0, 0.03)], 24)
            m.ring(IRON, tuple(c + Vector((0, 0.045, 0))), 0.105, 0.008, 32, 8)
            for a in range(4):
                ang = math.pi * 0.25 + a * math.pi * 0.5
                d = Vector((math.cos(ang), 0, math.sin(ang)))
                m.rod(IRON, tuple(c + d * 0.04 + Vector((0, 0.045, 0))), tuple(c + d * 0.125 + Vector((0, 0.045, 0))), 0.008, 8)
    m.box(ENAMEL_DARK, (0.88, 0.1, 0.012), (0, 0.805, FRONT - 0.016), 0.005)
    for x in (-0.33, -0.11, 0.11, 0.33):
        knob(m, ENAMEL, (x, 0.805, FRONT - 0.022), 0.03, 0.035)
        m.box(CHROME, (0.006, 0.025, 0.006), (x, 0.82, FRONT - 0.058), 0.002)
    m.box(ENAMEL, (0.86, 0.5, 0.045), (0, 0.455, FRONT - 0.03), 0.028)
    m.box(BLACK_GLASS, (0.58, 0.22, 0.012), (0, 0.45, FRONT - 0.054), 0.01)
    for y in (0.568, 0.332):
        m.box(CHROME, (0.62, 0.016, 0.01), (0, y, FRONT - 0.055), 0.004)
    for x in (-0.302, 0.302):
        m.box(CHROME, (0.016, 0.25, 0.01), (x, 0.45, FRONT - 0.055), 0.004)
    pull(m, CHROME, (0, 0.655, FRONT - 0.052), 0.72, False, 0.04, 0.012)
    m.box(ENAMEL, (0.86, 0.1, 0.035), (0, 0.135, FRONT - 0.025), 0.02)
    pull(m, CHROME, (0, 0.135, FRONT - 0.043), 0.24, False, 0.02, 0.008)
    # Little chrome feet.
    for x in (-0.4, 0.4):
        m.lathe(CHROME, (x, 0.0, FRONT + 0.05), (x, 0.07, FRONT + 0.05), [
            (0.02, 0), (0.024, 0.01), (0.018, 0.05), (0.02, 0.07)], 16)


def fridge(m):
    m.box(ENAMEL_DARK, (0.8, 0.06, 0.7), (0, 0.03, 0.08), 0.008)
    m.box(FRIDGE, (0.94, 1.86, 0.8), (0, 0.99, 0.07), 0.1)
    z = FRONT - 0.03
    m.box(FRIDGE, (0.9, 0.5, 0.06), (0, 1.64, z), 0.075)
    m.box(FRIDGE, (0.9, 1.27, 0.06), (0, 0.72, z), 0.075)
    pull(m, CHROME, (0.34, 1.55, z - 0.03), 0.24, True, 0.045, 0.013)
    pull(m, CHROME, (0.34, 1.1, z - 0.03), 0.42, True, 0.045, 0.013)
    for y in (1.86, 1.36, 0.1):
        m.box(CHROME, (0.06, 0.03, 0.05), (-0.41, y, z - 0.005), 0.013)
    m.box(CHROME, (0.16, 0.035, 0.008), (0, 1.69, z - 0.032), 0.013)
    m.box(CHROME, (0.92, 0.018, 0.05), (0, 0.07, z + 0.01), 0.008)
    # Vent grille at the bottom.
    for i in range(6):
        m.box(ENAMEL_DARK, (0.5, 0.008, 0.01), (0, 0.025 + i * 0.012, z - 0.015), 0.003)


def crafting_table(m):
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            m.box(WOOD_DARK, (0.13, 0.8, 0.13), (sx * 0.38, 0.4, sz * 0.38), 0.02)
            # Chunky feet.
            m.box(WOOD_DARK, (0.15, 0.04, 0.15), (sx * 0.38, 0.02, sz * 0.38), 0.012)
    for s in (-1.0, 1.0):
        m.box(WOOD, (0.64, 0.12, 0.05), (0, 0.72, s * 0.39), 0.014)
        m.box(WOOD, (0.05, 0.12, 0.64), (s * 0.39, 0.72, 0), 0.014)
        m.box(WOOD, (0.64, 0.06, 0.05), (0, 0.16, s * 0.39), 0.012)
        m.box(WOOD, (0.05, 0.06, 0.64), (s * 0.39, 0.16, 0), 0.012)
    for i in range(3):
        m.box(WOOD_LIGHT, (0.24, 0.03, 0.72), ((i - 1) * 0.245, 0.205, 0), 0.008)
    # Logs on the shelf, with end grain rings.
    for (x, y, z, r, l) in ((-0.12, 0.28, 0.02, 0.06, 0.56), (0.05, 0.275, -0.03, 0.055, 0.5), (-0.04, 0.385, 0.0, 0.05, 0.48)):
        m.lathe("bark_log", (x, y, z - l * 0.5), (x, y, z + l * 0.5), [
            (0, 0), (r * 0.92, 0), (r, 0.01), (r * 1.02, l * 0.5), (r, l - 0.01), (r * 0.92, l), (0, l)], 14, smooth=50)
    for i in range(3):
        x = (i - 1) * 0.334
        m.box(WOOD if i != 1 else WOOD_LIGHT, (0.33, 0.1, 1.0), (x, 0.83, 0), 0.018)
    # Pegs showing where the top is fixed on.
    for x in (-0.38, 0.38):
        for z in (-0.42, 0.42):
            m.lathe(WOOD_DARK, (x, 0.875, z), (x, 0.882, z), [(0, 0), (0.016, 0), (0.014, 0.007), (0, 0.007)], 12)
    m.box(WOOD_DARK, (0.6, 0.02, 0.6), (0, 0.885, -0.04), 0.01)
    for gx in range(3):
        for gz in range(3):
            m.box("craft_tile", (0.17, 0.022, 0.17), ((gx - 1) * 0.185, 0.895, (gz - 1) * 0.185 - 0.04), 0.009)
    # Hammer: wooden handle, steel head with a flat face and a claw.
    m.rod(WOOD_LIGHT, (0.34, 0.896, -0.42), (0.34, 0.896, -0.13), 0.016, 14)
    m.box(STEEL, (0.1, 0.045, 0.045), (0.34, 0.9, -0.1), 0.012)
    m.lathe(STEEL, (0.39, 0.9, -0.1), (0.42, 0.9, -0.1), [(0.02, 0), (0.024, 0.006), (0.024, 0.024), (0.02, 0.03), (0, 0.03)], 16)
    m.box(STEEL, (0.05, 0.03, 0.03), (0.275, 0.905, -0.1), 0.008)
    # Ruler with tick marks and a pencil.
    m.box("paint:#e6c768", (0.42, 0.006, 0.045), (-0.05, 0.884, 0.38), 0.002)
    for i in range(9):
        m.box(WOOD_DARK, (0.003, 0.002, 0.012 if i % 2 else 0.02), (-0.24 + i * 0.048, 0.888, 0.366), 0.0)
    m.rod("paint:#d9534a", (0.2, 0.889, 0.4), (0.36, 0.889, 0.365), 0.008, 8)
    m.lathe(WOOD_LIGHT, (0.36, 0.889, 0.365), (0.385, 0.889, 0.359), [(0.008, 0), (0.002, 0.022), (0, 0.025)], 8)
    # Vice on the front-left corner.
    m.box(STEEL, (0.16, 0.08, 0.05), (-0.3, 0.84, -0.525), 0.012)
    m.box(STEEL, (0.16, 0.08, 0.04), (-0.3, 0.84, -0.47), 0.012)
    m.rod(STEEL, (-0.3, 0.84, -0.55), (-0.3, 0.84, -0.62), 0.012, 12)
    m.rod(WOOD_DARK, (-0.38, 0.84, -0.62), (-0.22, 0.84, -0.62), 0.01, 12)


def window(m):
    d, fw = 0.25, 0.085
    m.box(FRAME, (1.0, fw, d), (0, 1.0 - fw * 0.5, 0), 0.02)
    m.box(FRAME, (fw, 1.0 - fw * 2, d), (-0.5 + fw * 0.5, 0.5, 0), 0.02)
    m.box(FRAME, (fw, 1.0 - fw * 2, d), (0.5 - fw * 0.5, 0.5, 0), 0.02)
    m.box(FRAME, (1.0, fw, d), (0, fw * 0.5, 0), 0.02)
    m.box(FRAME, (1.0, 0.045, d + 0.12), (0, fw + 0.0225 - 0.01, 0), 0.016)
    inner = 1.0 - fw * 2
    m.box(FRAME, (0.035, inner, 0.07), (0, 0.5, 0), 0.012)
    m.box(FRAME, (inner, 0.035, 0.07), (0, 0.52, 0), 0.012)
    for s in (-1.0, 1.0):
        m.box(FRAME, (inner, 0.02, 0.02), (0, 1.0 - fw - 0.01, s * 0.016), 0.006)
        m.box(FRAME, (inner, 0.02, 0.02), (0, fw + 0.055, s * 0.016), 0.006)
        m.box(FRAME, (0.02, inner - 0.06, 0.02), (-0.5 + fw + 0.01, 0.52, s * 0.016), 0.006)
        m.box(FRAME, (0.02, inner - 0.06, 0.02), (0.5 - fw - 0.01, 0.52, s * 0.016), 0.006)
    m.box(GLASS, (inner, inner - 0.04, 0.012), (0, 0.52, 0), 0.0, casts=False)


def door_leaf(m):
    """The door itself, hinged on its left edge. Returns its parts."""
    start = len(m.parts) + len(m.clear)
    w, h, t = 0.84, 1.92, 0.055
    x0, y0, z = -0.42, 0.02, 0.0
    cx = x0 + w * 0.5
    # Stiles and rails.
    m.box(DOOR_PAINT, (0.11, h, t), (x0 + 0.055, y0 + h * 0.5, z), 0.01)
    m.box(DOOR_PAINT, (0.11, h, t), (x0 + w - 0.055, y0 + h * 0.5, z), 0.01)
    for y, rh in ((y0 + 0.08, 0.16), (y0 + 0.92, 0.12), (y0 + h - 0.06, 0.12), (y0 + 1.32, 0.06)):
        m.box(DOOR_PAINT, (w - 0.2, rh, t), (cx, y, z), 0.008)
    # Two raised panels in the lower half.
    for px in (-0.15, 0.15):
        m.box(DOOR_PAINT, (0.27, 0.68, 0.03), (cx + px, y0 + 0.52, z), 0.006)
        m.box(DOOR_PAINT, (0.2, 0.6, 0.044), (cx + px, y0 + 0.52, z), 0.012)
    m.box(DOOR_PAINT, (0.04, 0.7, t), (cx, y0 + 0.52, z), 0.006)
    # Four glass lights in the top half, split by thin bars.
    glass_y = (y0 + 0.98 + y0 + 1.29) * 0.5
    gh = 1.29 - 0.98
    m.box(DOOR_PAINT, (0.025, gh, 0.035), (cx, glass_y, z), 0.006)
    m.box(DOOR_PAINT, (0.025, 0.5, 0.035), (cx, y0 + 1.6, z), 0.006)
    m.box(DOOR_PAINT, (w - 0.22, 0.025, 0.035), (cx, y0 + 1.6, z), 0.006)
    m.box(GLASS, (w - 0.22, gh, 0.01), (cx, glass_y, z), 0.0, casts=False)
    m.box(GLASS, (w - 0.22, 0.5, 0.01), (cx, y0 + 1.6, z), 0.0, casts=False)
    # Brass knob and keyhole plate on the side away from the hinges, both faces.
    for side in (-1.0, 1.0):
        zf = z + side * t * 0.5
        m.box(BRASS, (0.05, 0.16, 0.006), (x0 + w - 0.09, y0 + 0.98, zf + side * 0.003), 0.004)
        at = Vector((x0 + w - 0.09, y0 + 1.0, zf))
        depth, r = 0.05, 0.026
        m.lathe(BRASS, tuple(at), tuple(at + Vector((0, 0, side * depth))), [
            (0.0, 0.0), (r * 1.1, 0.0), (r * 1.15, depth * 0.12), (r * 0.9, depth * 0.3),
            (r * 0.85, depth * 0.75), (r * 0.8, depth * 0.95), (r * 0.6, depth), (0.0, depth)], 24)
    # Hinges.
    for y in (y0 + 0.3, y0 + 1.0, y0 + 1.7):
        m.rod(BRASS, (x0 - 0.008, y - 0.05, z - t * 0.5 - 0.004), (x0 - 0.008, y + 0.05, z - t * 0.5 - 0.004), 0.01, 10)
    return (m.parts + m.clear)[start:]


def door_frame(m):
    d, fw = 0.25, 0.08
    m.box(FRAME, (fw, 1.98, d), (-0.5 + fw * 0.5, 0.99, 0), 0.018)
    m.box(FRAME, (fw, 1.98, d), (0.5 - fw * 0.5, 0.99, 0), 0.018)
    m.box(FRAME, (1.0, 0.1, d), (0, 1.95, 0), 0.018)
    # Casing round both faces.
    for s in (-1.0, 1.0):
        z = s * (d * 0.5 + 0.01)
        m.box(FRAME, (0.06, 1.97, 0.02), (-0.47, 0.985, z), 0.007)
        m.box(FRAME, (0.06, 1.97, 0.02), (0.47, 0.985, z), 0.007)
        m.box(FRAME, (1.0, 0.08, 0.022), (0, 1.96, z), 0.007)
    # Threshold.
    m.box(WOOD_DARK, (0.84, 0.02, d + 0.04), (0, 0.01, 0), 0.006)


def door(m):
    door_frame(m)
    door_leaf(m)


def door_open(m):
    door_frame(m)
    leaf = door_leaf(m)
    # Swing it open into the room, round the hinge line.
    m.rotate(leaf, (-0.42, 0, -0.028), -90)


# A bed is two cells long: the foot sits in the cell you place it in (facing
# you) and the headboard is in the cell behind. Two beds side by side join
# into one double bed: "bed_pair_r" has its partner on its right (+X) and
# "bed_pair_l" on its left, so the halves meet in one quilt and headboard.
QUILT = "wool_sky"
SHEET = "wool_white"
PILLOW = "wool_cream"


def _bed(m, left=-0.47, right=0.47):
    joined_l = left < -0.49
    joined_r = right > 0.49
    # Where two halves meet, run each half a touch past the seam so their
    # rounded edges tuck under each other and the double bed reads as one.
    if joined_l:
        left -= 0.025
    if joined_r:
        right += 0.025
    w = right - left
    cx = (left + right) * 0.5
    # Legs, only on the outer sides (the middle of a double bed has none).
    for x, outer in ((left + 0.05, not joined_l), (right - 0.05, not joined_r)):
        if not outer:
            continue
        for z in (-0.44, 1.44):
            m.box(WOOD_DARK, (0.08, 0.14, 0.08), (x, 0.07, z), 0.015)
    # Frame: side rails and a foot rail, warm wood.
    m.box(WOOD, (w, 0.16, 1.9), (cx, 0.2, 0.5), 0.012)
    for x, outer in ((left + 0.025, not joined_l), (right - 0.025, not joined_r)):
        if outer:
            m.box(WOOD, (0.05, 0.2, 1.9), (x, 0.22, 0.5), 0.015)
    m.box(WOOD, (w, 0.36, 0.06), (cx, 0.26, -0.45), 0.012)
    m.box(WOOD_LIGHT, (w, 0.03, 0.075), (cx, 0.455, -0.45), 0.012)
    # Headboard with a rounded top rail and three slats.
    m.box(WOOD, (w, 0.78, 0.07), (cx, 0.47, 1.455), 0.012)
    m.box(WOOD_LIGHT, (w, 0.06, 0.1), (cx, 0.88, 1.455), 0.02)
    for i in range(3):
        m.box(WOOD_DARK, (0.14, 0.4, 0.01), (cx + (i - 1) * w * 0.3, 0.56, 1.416), 0.004)
    # Mattress and sheet, then the quilt over the foot two thirds.
    m.box(SHEET, (w - 0.02, 0.16, 1.84), (cx, 0.36, 0.5), 0.03)
    m.box(QUILT, (w, 0.05, 1.32), (cx, 0.455, 0.14), 0.02)
    # The quilt hangs down over the sides and the foot a little.
    for x, outer in ((left + 0.005, not joined_l), (right - 0.005, not joined_r)):
        if outer:
            m.box(QUILT, (0.03, 0.17, 1.32), (x, 0.4, 0.14), 0.012)
    m.box(QUILT, (w, 0.17, 0.03), (cx, 0.4, -0.52), 0.012)
    # Folded-back sheet edge.
    m.box(SHEET, (w, 0.065, 0.14), (cx, 0.47, 0.84), 0.025)
    # A plump pillow in the middle of this half.
    pc = 0.0 if not (joined_l or joined_r) else (0.02 if joined_l else -0.02)
    m.box(PILLOW, (0.58, 0.13, 0.32), (pc, 0.5, 1.18), 0.06)


def bed(m):
    _bed(m)


def bed_pair_r(m):
    _bed(m, -0.47, 0.5)


def bed_pair_l(m):
    _bed(m, -0.5, 0.47)


MODELS = {
    "countertop": (countertop, True),
    "drawers": (drawers, True),
    "stove": (stove, True),
    "fridge": (fridge, True),
    "crafting_table": (crafting_table, True),
    "window": (window, False),
    "door": (door, True),
    "door_open": (door_open, True),
    "bed": (bed, True),
    "bed_pair_r": (bed_pair_r, True),
    "bed_pair_l": (bed_pair_l, True),
}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    out = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "models")
    wanted = args[1:] or list(MODELS)
    os.makedirs(out, exist_ok=True)
    for name in wanted:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fn, ground = MODELS[name]
        m = Model(name)
        fn(m)
        m.finish(os.path.abspath(os.path.join(out, name + ".glb")), ground=ground)


if __name__ == "__main__":
    main()
