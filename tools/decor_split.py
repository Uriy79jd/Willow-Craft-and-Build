"""Takes the small things off the furniture so each one is its own object you can pick up in build mode:
everything that rests on a top or a shelf (the tea set, the laptop, the clock, rows of books, jars, the kettle),
and the pillows and the throw on the sofa and bed. Pieces that touch become one item (a cup and its saucer),
a lamp keeps its cord. Each item is exported as ITEM_<n> with a label for the build-mode bar.
"""
import bmesh
import bpy
from mathutils import Vector

# material name fragments -> the item's name, first match wins
LABELS = [("DeskPencil", "Pencil cup"), ("BedPampas", "Vase of pampas"), ("LivTeapot", "Tea set"), ("BedPhoto", "Photo and books"),
          ("BedPearl", "Trinket dish"), ("DeskSketch", "Sketchbook"), ("DeskPhoneScreen", "Phone"), ("DeskKeys", "Laptop"),
          ("DeskScreen", "Laptop"), ("DeskLampEnamel", "Desk lamp"), ("LivGlobe", "Globe lamp"), ("BedClock", "Alarm clock"),
          ("BedEnamel", "Alarm clock"), ("LivWax", "Candle"), ("LivBiscuit", "Plate of biscuits"), ("BedWater", "Glass of water"),
          ("LivCushSun", "Sun pillow"), ("LivCushStripe", "Striped pillow"), ("LivCushDots", "Dotty pillow"),
          ("LivThrow", "Knitted throw"), ("BedPillowMustard", "Mustard pillow"), ("BedPillowPlum", "Plum pillow"),
          ("BedPillowWhite", "Little pillow"), ("LivYarn", "Basket of yarn"), ("LivGlassesFrame", "Book and glasses"),
          ("LivMag", "Magazines"), ("LivPages", "Book"), ("MugGlaze", "Mug"), ("Mug", "Mug"), ("KettleRed", "Kettle"),
          ("PotBlue", "Cooking pot"), ("JarGlass", "Jar"), ("Banana", "Fruit bowl"), ("Orange", "Fruit bowl"),
          ("PlateWhite", "Dish rack"), ("PlateBlue", "Dish rack"), ("CuttingBoard", "Cutting board"),
          ("PlantCactus", "Cactus"), ("PlantTerracotta", "Pot plant"), ("Book", "Books"), ("LivChina", "Teacup")]


def _components(bm):
    seen = set()
    comps = []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack = [f]
        comp = []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        comps.append(comp)
    return comps


def _box(faces):
    vs = {v for f in faces for v in f.verts}
    lo = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    hi = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    return lo, hi


def _gap(a, b):
    d = 0.0
    for i in range(3):
        d = max(d, a[0][i] - b[1][i], b[0][i] - a[1][i])
    return d


def split(obj_name, surfaces=(), mats=(), exclude=None, gap=0.003, rest=True, band=0.06, maxdim=0.75, counter=[0]):
    """Pull items off object obj_name. surfaces: heights things rest on; mats: material names whose pieces are
    items wherever they are (pillows); exclude(lo, hi, mat_names) -> True keeps a piece on the furniture."""
    ob = bpy.data.objects.get(obj_name)
    if ob is None:
        return []
    me = ob.data
    names = [m.name if m else "" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    bm.verts.index_update()
    comps = _components(bm)
    info = []
    for c in comps:
        lo, hi = _box(c)
        mset = {names[f.material_index] for f in c if f.material_index < len(names)}
        info.append({"faces": c, "lo": lo, "hi": hi, "mats": mset})
    cand = []
    for i, it in enumerate(info):
        lo, hi = it["lo"], it["hi"]
        if exclude and exclude(lo, hi, it["mats"]):
            continue
        by_mat = any(any(k in m for k in mats) for m in it["mats"])
        on_top = any(s - 0.004 <= lo.z <= s + band for s in surfaces)
        if not (by_mat or on_top):
            continue
        if max(hi.x - lo.x, hi.y - lo.y) > maxdim and not by_mat:
            continue
        cand.append(i)
    # anything resting on a candidate is part of it (glasses on a book, a mug in a rack)
    changed = rest
    cs = set(cand)
    while changed:
        changed = False
        for i, it in enumerate(info):
            if i in cs or (exclude and exclude(it["lo"], it["hi"], it["mats"])):
                continue
            for j in list(cs):
                o = info[j]
                if (it["lo"].z >= o["lo"].z and _gap((it["lo"], it["hi"]), (o["lo"], o["hi"])) < 0.004
                        and max(it["hi"].x - it["lo"].x, it["hi"].y - it["lo"].y) <= maxdim):
                    cs.add(i)
                    changed = True
                    break
    cand = sorted(cs)
    # group touching pieces
    parent = {i: i for i in cand}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a in range(len(cand)):
        for b_ in range(a + 1, len(cand)):
            i, j = cand[a], cand[b_]
            if mats and not rest:
                # pillows and throws: only pieces of the same cover join, even where two pillows overlap
                ki = [k for k in mats for m in info[i]["mats"] if k in m]
                kj = [k for k in mats for m in info[j]["mats"] if k in m]
                same = [m for m in info[i]["mats"] if m in info[j]["mats"]]
                if not same:
                    continue
            if _gap((info[i]["lo"], info[i]["hi"]), (info[j]["lo"], info[j]["hi"])) < gap:
                parent[find(i)] = find(j)
    groups = {}
    for i in cand:
        groups.setdefault(find(i), []).append(i)
    # little bits (tassels, a tea tag, fringe) go with the nearest bigger piece
    def gbox(members):
        lo = Vector((min(info[j]["lo"].x for j in members), min(info[j]["lo"].y for j in members), min(info[j]["lo"].z for j in members)))
        hi = Vector((max(info[j]["hi"].x for j in members), max(info[j]["hi"].y for j in members), max(info[j]["hi"].z for j in members)))
        return lo, hi
    for _ in range(3):
        keys = list(groups.keys())
        for r in keys:
            if r not in groups:
                continue
            lo, hi = gbox(groups[r])
            if max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z) > 0.07:
                continue
            best, bd = None, 0.06
            for q in groups:
                if q == r:
                    continue
                qlo, qhi = gbox(groups[q])
                if max(qhi.x - qlo.x, qhi.y - qlo.y, qhi.z - qlo.z) <= 0.07:
                    continue
                d = _gap((lo, hi), (qlo, qhi))
                if d < bd:
                    best, bd = q, d
            if best is not None:
                groups[best].extend(groups.pop(r))
    # cords go with the lamp they come out of
    for i, it in enumerate(info):
        if i in parent or not any("Cord" in m for m in it["mats"]):
            continue
        for root, members in groups.items():
            if any(_gap((it["lo"], it["hi"]), (info[j]["lo"], info[j]["hi"])) < 0.01 for j in members):
                members.append(i)
                break
    out = []
    dead = []
    for root, members in groups.items():
        faces = [f for j in members for f in info[j]["faces"]]
        mset = set()
        for j in members:
            mset |= info[j]["mats"]
        label = "Decor"
        for key, lab in LABELS:
            if any(key in m for m in mset):
                label = lab
                break
        counter[0] += 1
        name = "ITEM_%d" % counter[0]
        nb = bmesh.new()
        vmap = {}
        uvl = bm.loops.layers.uv.active
        nuv = nb.loops.layers.uv.new("UVMap") if uvl else None
        for f in faces:
            vs = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = nb.verts.new(v.co)
                vs.append(vmap[v.index])
            try:
                nf = nb.faces.new(vs)
            except ValueError:
                continue
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            if uvl:
                for l, ol in zip(nf.loops, f.loops):
                    l[nuv].uv = ol[uvl].uv
        bm.verts.index_update()
        nme = bpy.data.meshes.new(name)
        nb.to_mesh(nme)
        nb.free()
        for m in me.materials:
            nme.materials.append(m)
        no = bpy.data.objects.new(name, nme)
        ob.users_collection[0].objects.link(no)
        dead.extend(faces)
        lo = Vector((min(info[j]["lo"].x for j in members), min(info[j]["lo"].y for j in members),
                     min(info[j]["lo"].z for j in members)))
        hi = Vector((max(info[j]["hi"].x for j in members), max(info[j]["hi"].y for j in members),
                     max(info[j]["hi"].z for j in members)))
        out.append({"node": name, "label": label, "from": obj_name, "base_z": round(lo.z, 4),
                    "size": [round(hi.x - lo.x, 3), round(hi.z - lo.z, 3), round(hi.y - lo.y, 3)]})
    bm.verts.index_update()
    bmesh.ops.delete(bm, geom=list(set(dead)), context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    return out
