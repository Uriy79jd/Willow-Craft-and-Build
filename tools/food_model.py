"""Detailed food: an apple with a dimpled top, stem and leaf, and the same apple bitten and eaten down
to the core (cut with real booleans so the bites show the flesh inside)."""
import math

APPLE_PROFILE = [(0.004, 0.0), (0.014, 0.002), (0.026, 0.009), (0.034, 0.022), (0.036, 0.034),
                 (0.034, 0.048), (0.028, 0.058), (0.016, 0.063), (0.007, 0.059), (0.002, 0.054)]


def materials(mat):
    return {"apple": mat("AppleSkin", "#c2412f", 0.4),
            "blush": mat("AppleBlush", "#d9a443", 0.5),
            "flesh": mat("AppleFlesh", "#f3e6be", 0.8),
            "seed": mat("AppleSeed", "#4a2c1a", 0.5),
            "stem": mat("AppleStem", "#5a4232", 0.9),
            "leaf": mat("AppleLeaf", "#5d8f3c", 0.7, double=True)}


def apple(b, F, c, s=1.0, leaf=True):
    """Builds a whole apple standing at c (its bottom)."""
    x, y, z = c
    prof = [(r * s, h * s) for r, h in APPLE_PROFILE]
    b.lathe((x, y, z), prof[:6], F["apple"], seg=20)
    b.lathe((x, y, z), prof[5:], F["apple"], seg=20, close_bottom=False, close_top=True)
    # a soft yellow blush round the shoulder on one side
    b.sphere((x + 0.024 * s, y - 0.012 * s, z + 0.042 * s), (0.016 * s, 0.014 * s, 0.012 * s), F["blush"], seg=10, rings=6)
    b.tube([(x, y, z + 0.052 * s), (x + 0.002 * s, y, z + 0.066 * s), (x + 0.006 * s, y + 0.002 * s, z + 0.078 * s)],
           0.0022 * s, F["stem"], seg=5)
    if leaf:
        b.leaf((x + 0.004 * s, y, z + 0.068 * s), (0.8, 0.3, 0.45), 0.034 * s, 0.016 * s, F["leaf"], bend=0.25, steps=5)


def core(b, F, c, s=1.0):
    """What's left: skin caps top and bottom, a narrow waist of flesh with seeds showing."""
    x, y, z = c
    b.lathe((x, y, z), [(0.004 * s, 0.0), (0.016 * s, 0.003 * s), (0.022 * s, 0.01 * s), (0.02 * s, 0.014 * s)],
            F["apple"], seg=16)
    b.lathe((x, y, z), [(0.02 * s, 0.014 * s), (0.011 * s, 0.022 * s), (0.008 * s, 0.032 * s), (0.011 * s, 0.044 * s),
                        (0.019 * s, 0.05 * s)], F["flesh"], seg=16, close_bottom=False)
    b.lathe((x, y, z), [(0.019 * s, 0.05 * s), (0.022 * s, 0.055 * s), (0.014 * s, 0.062 * s), (0.004 * s, 0.059 * s)],
            F["apple"], seg=16, close_bottom=False, close_top=True)
    for a in (0.3, 2.4, 4.4):
        b.sphere((x + 0.0085 * s * math.cos(a), y + 0.0085 * s * math.sin(a), z + 0.032 * s),
                 (0.0022 * s, 0.0022 * s, 0.0038 * s), F["seed"], seg=6, rings=4)
    b.tube([(x, y, z + 0.058 * s), (x + 0.002 * s, y, z + 0.07 * s), (x + 0.005 * s, y, z + 0.08 * s)],
           0.0022 * s, F["stem"], seg=5)


def bite(ob, F, centers, r):
    """Cut round bites out of an apple object; the cut faces show the flesh."""
    import bpy
    from mathutils import Vector
    cut_me = bpy.data.meshes.new(ob.name + "_bite")
    import bmesh
    bm = bmesh.new()
    for c in centers:
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=r,
                                  matrix=__import__("mathutils").Matrix.Translation(Vector(c)))
    bm.to_mesh(cut_me)
    bm.free()
    cut_me.materials.append(F["flesh"])
    cutter = bpy.data.objects.new(ob.name + "_bite", cut_me)
    bpy.context.scene.collection.objects.link(cutter)
    if F["flesh"].name not in [m.name for m in ob.data.materials]:
        ob.data.materials.append(F["flesh"])
    mod = ob.modifiers.new("Bite", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    mod.solver = "EXACT"
    mod.material_mode = "TRANSFER"
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier="Bite")
    bpy.data.objects.remove(cutter)
    # the new bite faces belong to the same bone as the rest of the apple
    for g in ob.vertex_groups:
        g.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
