"""Build-mode catalog: every buyable item as its own object, origin at the middle of its base, so the game can place
copies anywhere. Pieces that already sit in the room are copied out of the room's meshes (cropped to a box);
the rest are built fresh from the same model code, so they match the room in every detail.
Writes godot/assets/catalog.glb and catalog.json.
"""
import json
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

# id, label, category, price, placement, source
#   placement: floor (stands on the floor), surface (sits on whatever is under it: floor, table, shelf, sofa), rug
#   source: ("crop", object, (xmin, xmax, ymin, ymax, zmin, zmax)) or ("whole", object) or ("fresh", name)
ITEMS = [
    ("sofa", "Velvet sofa", "Furniture", 850, "floor", ("whole", "FURN_sofa")),
    ("chair", "Oak chair", "Furniture", 160, "floor", ("whole", "FURN_chair")),
    ("coffeetable", "Oak coffee table", "Furniture", 240, "floor", ("crop", "FURN_coffeetable", (-9, 9, -9, 9, -1, 0.4265))),
    ("nightstand", "Walnut nightstand", "Furniture", 190, "floor", ("crop", "FURN_nightstand", (-9, 9, -9, 9, -1, 0.531))),
    ("dresser", "Walnut dresser", "Furniture", 420, "floor", ("crop", "FURN_dresser", (-9, 9, -9, 9, -1, 0.7905))),
    ("floorlamp", "Globe floor lamp", "Lighting", 210, "floor", ("crop", "FURN_floorlamp", (-2.98, -2.4, -2.55, -1.95, -1, 3))),
    ("tablelamp", "Globe table lamp", "Lighting", 95, "surface", ("crop", "FURN_nightstand", (1.84, 2.12, 2.13, 2.42, 0.5305, 2))),
    ("pillow_sun", "Sun pillow", "Decor", 35, "surface", ("fresh", "pillow_sun")),
    ("pillow_stripe", "Striped pillow", "Decor", 35, "surface", ("fresh", "pillow_stripe")),
    ("pillow_dots", "Dotty pillow", "Decor", 35, "surface", ("fresh", "pillow_dots")),
    ("vase", "Vase of pampas", "Decor", 60, "surface", ("crop", "FURN_dresser", (-1.45, -1.05, 2.05, 2.5, 0.7905, 2))),
    ("bookphoto", "Books and photo", "Decor", 40, "surface", ("crop", "FURN_dresser", (-1.08, -0.78, 2.08, 2.42, 0.7905, 2))),
    ("clock", "Alarm clock", "Decor", 30, "surface", ("crop", "FURN_nightstand", (1.67, 1.83, 2.1, 2.26, 0.5305, 2))),
    ("candle", "Candle jar", "Decor", 15, "surface", ("crop", "FURN_coffeetable", (-1.66, -1.54, -1.44, -1.32, 0.4265, 2))),
    ("teaset", "Tea set on a tray", "Decor", 75, "surface", ("crop", "FURN_coffeetable", (-1.62, -1.2, -1.32, -0.9, 0.4265, 2))),
    ("cup", "Teacup and saucer", "Decor", 12, "surface", ("crop", "FURN_coffeetable", (-1.33, -1.16, -0.88, -0.71, 0.4265, 2))),
    ("biscuits", "Plate of biscuits", "Decor", 10, "surface", ("crop", "FURN_coffeetable", (-1.67, -1.47, -0.74, -0.54, 0.4265, 2))),
    ("mug", "Glazed mug", "Decor", 14, "surface", ("fresh", "mug")),
    ("monstera", "Monstera", "Plants", 120, "floor", ("whole", "FURN_bigplant")),
    ("leafy", "Heart-leaf plant", "Plants", 30, "surface", ("fresh", "leafy")),
    ("cactus", "Little cactus", "Plants", 22, "surface", ("fresh", "cactus")),
    ("rug_living", "Wool rug", "Rugs", 180, "rug", ("whole", "DECO_rug")),
    ("rug_bed", "Bedroom rug", "Rugs", 150, "rug", ("whole", "DECO_bedrug")),
]


def _copy_cropped(src, box, name, coll):
    ob = bpy.data.objects[src]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    if box is not None:
        x0, x1, y0, y1, z0, z1 = box
        dead = []
        for f in bm.faces:
            c = f.calc_center_median()
            if not (x0 <= c.x <= x1 and y0 <= c.y <= y1 and z0 <= c.z <= z1):
                dead.append(f)
            elif c.z > z1 - 0.004 and f.normal.z < -0.5:
                dead.append(f)       # the underside of something standing on this piece
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    return _finish(bm, list(ob.data.materials), name, coll)


def _finish(bm, mats, name, coll):
    if not bm.verts:
        bm.free()
        return None
    lo = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
    hi = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
    off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    bm.transform(Matrix.Translation(-off))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o, hi - lo


def _fresh(kind, Builder, mat, tex, potted_plant):
    import living_model as LV
    b = Builder("tmp_" + kind)
    if kind.startswith("pillow"):
        C = LV.materials(mat, tex)
        m = {"pillow_sun": C["cush_sun"], "pillow_stripe": C["cush_stripe"], "pillow_dots": C["cush_dots"]}[kind]
        sz = 0.38
        fs = b.rbox((0, 0, 0.07), (sz, sz, 0.14), 0.07, m, cuts=6, puff=0.03)
        for f in fs:
            for l in f.loops:
                p = l.vert.co
                l[b.uv].uv = (p.x / sz + 0.5, p.y / sz + 0.5)
        for sx in (-1, 1):
            for sy in (-1, 1):
                c = Vector((sx * sz * 0.47, sy * sz * 0.47, 0.07))
                d = Vector((sx, sy, 0)).normalized()
                b.tube([c, c + d * 0.02, c + d * 0.035 + Vector((0, 0, -0.02))], 0.006, C["tassel"], seg=5, r_end=0.009)
    elif kind == "mug":
        import mug_model
        mug_model.make_textures(tex)
        mug_model.geometry(b, mug_model.materials(mat, tex), Matrix.Identity(4))
    elif kind in ("leafy", "cactus"):
        potted_plant(b, 0.0, 0.0, 0.0, 1.0, kind)
    return b


def build(Builder, mat, tex, potted_plant, root):
    coll = bpy.data.collections.new("Catalog")
    bpy.context.scene.collection.children.link(coll)
    entries = []
    for (iid, label, cat, price, place, src) in ITEMS:
        name = "CAT_" + iid
        if src[0] == "fresh":
            b = _fresh(src[1], Builder, mat, tex, potted_plant)
            tmp = b.finish(collection=coll)
            bm = bmesh.new()
            bm.from_mesh(tmp.data)
            res = _finish(bm, list(tmp.data.materials), name, coll)
            bpy.data.objects.remove(tmp)
        else:
            res = _copy_cropped(src[1], src[2] if src[0] == "crop" else None, name, coll)
        if res is None:
            print("catalog: nothing for", iid)
            continue
        o, size = res
        # Godot size: x, height, depth
        entries.append({"id": iid, "label": label, "category": cat, "price": price, "place": place, "node": name,
                        "size": [round(size.x, 3), round(size.z, 3), round(size.y, 3)]})
    # export just the catalog collection
    for ob in bpy.context.scene.objects:
        ob.select_set(ob.users_collection and ob.users_collection[0] == coll)
    out = os.path.join(root, "godot/assets/catalog.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=True, export_lights=False,
                              export_cameras=False, export_yup=True, use_selection=True)
    with open(os.path.join(root, "godot/assets/catalog.json"), "w") as f:
        json.dump({"items": entries, "categories": ["Furniture", "Lighting", "Decor", "Plants", "Rugs"]}, f, indent=1)
    print("catalog", len(entries), "items", os.path.getsize(out) // 1024, "KB")
    # take the catalog back out of the scene so nothing else sees it
    for ob in list(coll.objects):
        bpy.data.objects.remove(ob)
    bpy.data.collections.remove(coll)
