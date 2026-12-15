"""Juniper v6: MakeHuman body with a full hand skeleton, IK-authored animations.

Run (from life-sim/):  /tmp/bpyenv/bin/python tools/build_character.py [--render]
Outputs:
  godot/assets/character.glb      skinned mesh + armature + 10 animations
  art/textures/face_juniper.png   painted face texture
  renders/character_preview.png   (with --render)

Character faces -Y in Blender, which is +Z in Godot.
Animations: Idle Walk Sit SitType Sleep Wave Eat Read Dance Water
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("TEX_DIR", os.path.join(ROOT, "art/textures"))

import bpy  # noqa: E402
from mathutils import Vector, Quaternion, Matrix  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import blender_kit  # noqa: E402
from blender_kit import Builder, mat, clear_scene, hexlin  # noqa: E402

blender_kit.TEX_DIR = os.environ["TEX_DIR"]

import mh_char  # noqa: E402
import anim_kit  # noqa: E402
import juniper_anims  # noqa: E402
import char_model  # noqa: E402

PROPS = ["book", "prop_food", "can", "can_water", "rec", "sleeve", "mug"]


def build_rig(objs):
    arm = bpy.data.armatures.new("JuniperRig")
    ob = bpy.data.objects.new("Juniper", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    J = mh_char.J
    backs = {}
    for s, p in (("L", "l"), ("R", "r")):
        w = J[f"{p}-hand"]
        a, b = J[f"{p}-finger-2-1"] - w, J[f"{p}-finger-5-1"] - w
        backs[s] = (a.cross(b) if s == "L" else b.cross(a)).normalized()
    for name, h, t, p in mh_char.BONES:
        e = arm.edit_bones.new(name)
        e.head, e.tail = h, t
        e.roll = 0
        side = name[-1] if name[-2:] in (".L", ".R") else None
        if side and (name.split("_")[0] in mh_char.FINGERS or name.startswith("hand")):
            e.align_roll(backs[side])
        if p:
            e.parent = arm.edit_bones[p]
            e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    body = objs[0]
    for bone in arm.bones:
        bone.use_deform = not (bone.name.startswith(("prop", "book", "can", "rec", "sleeve", "mug")) or bone.name == "root"
                               or bone.name.startswith(mh_char.HELPER_BONES))
    mh_char.auto_weights(ob, body, PARTS)
    for bone in arm.bones:
        bone.use_deform = bone.name != "root"
    for o in objs[1:]:
        o.parent = ob
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = ob
    bpy.ops.object.select_all(action="DESELECT")
    return ob


def toe_weights(ob, P):
    """Shoes bend at the ball of the foot: blend foot -> toe bone along the shoe."""
    import numpy as np
    for s, p in (("L", "l"), ("R", "r")):
        heel, fwd, side, L = mh_char.shoe_frame(p)
        ids = P.tags.get(f"shoe_{p}", []) + P.tags.get(f"sole_{p}", [])
        gf = ob.vertex_groups.get(f"foot.{s}") or ob.vertex_groups.new(name=f"foot.{s}")
        gt = ob.vertex_groups.get(f"toe.{s}") or ob.vertex_groups.new(name=f"toe.{s}")
        for i in ids:
            u = (Vector(P.v[i]) - heel).dot(fwd) / L
            t = mh_char.fsstep(0.64, 0.8, u)
            gf.add([i], 1 - t, "REPLACE")
            if t > 0:
                gt.add([i], t, "REPLACE")


def cleanup_ik(rig, kit):
    for pb in rig.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector()
        pb.scale = Vector((1, 1, 1))
    for e in kit.empties.values():
        bpy.data.objects.remove(e)


clear_scene()
bpy.context.scene.render.fps = 30
TEX = os.environ["TEX_DIR"]
PARTS = parts = None
parts, MATS, MI = mh_char.build(TEX, paint=not os.environ.get("SKIP_PAINT"))
Ms = mh_char.materials()
Ms.update({k: v for k, v in char_model.materials().items() if k in ("book", "page", "apple", "belt", "can")})
body = mh_char.make_object(parts, MATS, Ms)
PARTS = parts
print("shape keys:", mh_char.add_shape_keys(body, parts))
props = mh_char.build_props(Ms)
import book_model
book_model.make_textures(TEX)
book = book_model.build_object("Book", book_model.materials(blender_kit.mat), rigged=True)


def build_food():
    """The apple she eats, in three stages (whole, bitten, core): the game shows one at a time."""
    import food_model
    F = food_model.materials(blender_kit.mat)
    wr = mh_char.J["r-hand"]
    fd = (mh_char.J["r-finger-3-4"] - wr).normalized()
    side = fd.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(fd).normalized()
    base = wr + fd * 0.075 + up * -0.035 - Vector((0, 0, 0.034))
    out = []
    for name in ("Food_Apple", "Food_AppleBitten", "Food_AppleCore"):
        b = Builder(name)
        b.cur_group = "prop_food"
        if name == "Food_AppleCore":
            food_model.core(b, F, tuple(base))
        else:
            food_model.apple(b, F, tuple(base))
        ob = b.finish()
        if name == "Food_AppleBitten":
            sd = fd.copy()
            food_model.bite(ob, F, [base + sd * 0.04 + Vector((0, 0, 0.036)),
                                    base + (sd + side * 0.8).normalized() * 0.04 + Vector((0, 0, 0.03))], 0.021)
        out.append(ob)
    return out


foods = build_food()
hairs = mh_char.make_hair_objects(parts, Ms)
show_hair = "Hair_" + os.environ.get("HAIR_STYLE", "Long")
for h in hairs:
    h.hide_render = h.name != show_hair
rig = build_rig([body, props, book] + foods + hairs)
mh_char.rigid_weights(body, parts)
toe_weights(body, parts)
mh_char.helper_weights(body, parts)
mh_char.add_correctives(body, rig, parts)
mh_char.helper_constraints(rig)
import wardrobe
outfits = wardrobe.build(parts, body, rig, TEX, hairs, paint=not os.environ.get("SKIP_PAINT"))
wardrobe.split_body_regions(body, parts)
with open(os.path.join(ROOT, "godot/assets/correctives.json"), "w") as fh:
    import json
    json.dump(mh_char.corrective_table(rig), fh, indent=1)
with open(os.path.join(ROOT, "godot/assets/body_morph.json"), "w") as fh:
    json.dump(mh_char.joint_morph_table(rig), fh, indent=1)
kit = anim_kit.Kit(rig, PROPS)
only = os.environ.get("ANIMS")
juniper_anims.build_all(kit, only.split(",") if only else None)
cleanup_ik(rig, kit)
import interactions as _IX
for _n in _IX.MIRRORED:
    if not only or _n in only.split(","):
        print("mirrored", _n, bool(anim_kit.mirror_action(rig, _n)))
print("actions:", [a.name for a in bpy.data.actions])

out = os.path.join(ROOT, os.environ.get("GLB", "godot/assets/character.glb"))
if not os.environ.get("NO_EXPORT"):
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_apply=False, export_yup=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_def_bones=False, export_skins=True, export_all_influences=True,
                              export_lights=False, export_cameras=False)
    print("exported", out, os.path.getsize(out) // 1024, "KB")

if "--render" in sys.argv:
    pose_name = os.environ.get("POSE", "Idle")
    rig.animation_data.action = bpy.data.actions[pose_name]
    try:
        if bpy.data.actions[pose_name].slots:
            rig.animation_data.action_slot = bpy.data.actions[pose_name].slots[0]
    except Exception as e:
        print("slot", e)
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    bpy.context.scene.frame_set(int(os.environ.get("FRAME", "0")))
    if os.environ.get("REST"):
        rig.data.pose_position = "REST"
    if os.environ.get("BONEPOSE"):
        # test pose: "bone:axis:deg,..." in each bone's own axes, no animation
        rig.animation_data.action = None
        for pb in rig.pose.bones:
            pb.rotation_quaternion = Quaternion()
        for item in os.environ["BONEPOSE"].split(","):
            bn, ax, deg = item.split(":")
            if ax == "S":
                tw = next(c[3] for c in mh_char.CORRECTIVES if c[2] == bn)
                rig.pose.bones[bn].rotation_quaternion = mh_char._swing(rig, bn, tw, float(deg))
                continue
            axis = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[ax]
            rig.pose.bones[bn].rotation_quaternion = Quaternion(axis, math.radians(float(deg))) @ rig.pose.bones[bn].rotation_quaternion
        if os.environ.get("TWISTCON"):
            mh_char.helper_constraints(rig)
        bpy.context.view_layer.update()
    wear = os.environ.get("OUTFIT", "Tee,Jeans").split(",")
    for o in outfits:
        o.hide_render = o.name.replace("Outfit_", "") not in wear
    import bmesh
    hide = [i for i, m in enumerate(body.data.materials) if m.name.startswith("JuniperBody_")
            and any(g in wear for g in m.name[len("JuniperBody_"):].split("_"))]
    if hide:
        bm = bmesh.new()
        bm.from_mesh(body.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in hide], context="FACES_ONLY")
        bm.to_mesh(body.data)
        bm.free()
    scene = bpy.context.scene
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.78, 0.68, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.25
    scene.world = world
    key = bpy.data.lights.new("Key", "AREA")
    key.energy = 95
    key.size = 1.5
    key.color = (1.0, 0.86, 0.72)
    ko = bpy.data.objects.new("Key", key)
    ko.location = (1.2, -1.8, 2.4)
    ko.rotation_euler = (Vector((0, 0, 1.1)) - ko.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(ko)
    cam = bpy.data.cameras.new("C")
    cam.lens = 60
    co = bpy.data.objects.new("C", cam)
    scene.collection.objects.link(co)
    zoom = os.environ.get("ZOOM") == "face"
    co.location = (float(os.environ.get("CX", "0.2")), -float(os.environ.get("CD", "0.72")), mh_char.EYE[1].z) if zoom else (1.0, -3.6, 1.3)
    tgt = Vector((0, 0, mh_char.EYE[1].z - 0.025)) if zoom else Vector((0, 0, 0.88))
    face = os.environ.get("FACE", "")
    head = bpy.data.objects["Body"]
    for item in filter(None, face.split(",")):
        k, v = item.split(":")
        head.data.shape_keys.key_blocks[k].value = float(v)
    if os.environ.get("LINES", "1") == "1":
        scene.render.use_freestyle = True
        scene.render.line_thickness_mode = "ABSOLUTE"
        scene.render.line_thickness = float(os.environ.get("LINE_W", "1.2"))
        vl = bpy.context.view_layer
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        fs.crease_angle = math.radians(128)
        ls = fs.linesets[0] if fs.linesets else fs.linesets.new("Lines")
        ls.select_by_visibility = True
        ls.select_silhouette = True
        ls.select_by_edge_types = True
        ls.select_border = False
        ls.select_crease = False
        ls.select_silhouette = True
        ls.select_material_boundary = False
        ls.select_external_contour = True
        # strand cards draw no outlines; their painted edges are enough
        for poly in head.data.polygons:
            poly.use_freestyle_mark = head.data.materials[poly.material_index].name.startswith(("HairCard", "Tears"))
        ls.select_by_face_marks = True
        ls.face_mark_negation = "EXCLUSIVE"
        ls.face_mark_condition = "ONE"
        ls.linestyle.color = (0.16, 0.09, 0.07)
        ls.linestyle.alpha = 0.85
    if os.environ.get("ZOOM") == "feet":
        co.location = (0.35, -0.85, 0.28)
        tgt = Vector((0, -0.05, 0.06))
    if os.environ.get("ZOOM") == "hand":
        hb = rig.pose.bones["hand." + os.environ.get("HAND", "R")]
        hp = rig.matrix_world @ hb.head
        co.location = hp + Vector((float(os.environ.get("HX", "-0.25")), float(os.environ.get("HY", "-0.3")), 0.12))
        tgt = hp + (rig.matrix_world @ hb.tail - hp) * 1.4
    if os.environ.get("CAMLOC"):
        co.location = Vector([float(x) for x in os.environ["CAMLOC"].split(",")])
        tgt = Vector([float(x) for x in os.environ["CAMTGT"].split(",")])
    if os.environ.get("TOON"):
        blender_kit.toonify()
        world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    fill = bpy.data.lights.new("Fill", "AREA")
    fill.energy = 40
    fill.size = 3
    fill.color = (0.85, 0.9, 1.0)
    fo = bpy.data.objects.new("Fill", fill)
    fo.location = (-2.0, -1.5, 1.6)
    fo.rotation_euler = (Vector((0, 0, 1.0)) - fo.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(fo)
    if os.environ.get("LINES", "1") == "1":
        lst = ls.linestyle
        tm = lst.thickness_modifiers.new("Taper", "ALONG_STROKE")
        tm.mapping = "CURVE"
        cm = tm.curve.curves[0]
        cm.points[0].location = (0, 0.35)
        cm.points[1].location = (1, 0.35)
        cm.points.new(0.5, 1.0)
        tm.curve.update()
        tm.value_min, tm.value_max = 0.4, 1.6
        nz = lst.geometry_modifiers.new("Wobble", "PERLIN_NOISE_1D")
        nz.frequency = 12
        nz.amplitude = 0.6
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co
    room_name = os.environ.get("ROOM")
    room_props = None
    if room_name:
        import interactions as IX
        it = IX.INTERACTIONS[room_name]
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "godot/assets/room.glb"))
        for o in set(bpy.data.objects) - before:
            if o.name.startswith(("WALL_S", "CEIL") + tuple(filter(None, os.environ.get("HIDE", "").split(",")))):
                o.hide_render = True
        A = it["anchor"]
        rig.location = (A.pos[0], A.pos[1], 0)
        rig.rotation_euler = (0, 0, A.th)
        room_props = it["props"]
        if os.environ.get("CLOTH"):
            # the simulated blanket replaces the shape-key duvet
            import numpy as np
            import cloth_sim as CS
            from duvet_mesh import DuvetMesh
            cd = np.load(os.path.join(ROOT, os.environ["CLOTH"]))
            CLOTH_X = cd["X"]
            dm = DuvetMesh(int(cd["NX"]), int(cd["NY"]), float(cd["HALF"]), CS.X0, CS.X1, CS.Y0, CS.Y1)
            old = [o for o in bpy.data.objects if o.name.startswith("FURN_bed_duvet")]
            mats = list(old[0].data.materials) if old else []
            for o in old:
                o.hide_render = True
            me = bpy.data.meshes.new("SimDuvet")
            me.from_pydata(dm.verts(CLOTH_X[0]).tolist(), [], dm.faces.tolist())
            for m in mats:
                me.materials.append(m)
            me.polygons.foreach_set("material_index", dm.mat.astype(np.int32))
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
            uvl = me.uv_layers.new(name="UVMap")
            li = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", li)
            uvl.data.foreach_set("uv", dm.uv[li].astype(np.float32).ravel())
            sim_duvet = bpy.data.objects.new("SimDuvet", me)
            scene.collection.objects.link(sim_duvet)
            room_props = [p for p in room_props if p["node"] != "FURN_bed_duvet"]
            room_props.append({"node": "SimDuvet", "kind": "cloth", "mesh": dm, "X": CLOTH_X})
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 3.0
        sun.color = (1.0, 0.85, 0.7)
        so = bpy.data.objects.new("Sun", sun)
        so.rotation_euler = Vector((-0.86, 0.22, -0.46)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(so)
        if os.environ.get("CAMLOC_W"):
            co.location = Vector([float(x) for x in os.environ["CAMLOC_W"].split(",")])
            tgt = Vector([float(x) for x in os.environ["CAMTGT_W"].split(",")])
            co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    else:
        floor = Builder("Floor")
        floor.box((0, 0, -0.01), (6, 6, 0.02), mat("FloorPreview", "#d9c2a5", 0.9))
        floor.finish()

    def apply_props(fr):
        if not room_props:
            return
        for p in room_props:
            ob = bpy.data.objects.get(p["node"])
            if ob is None:
                continue
            if p["kind"] == "cloth":
                X = p["X"][max(0, min(fr, len(p["X"]) - 1))]
                ob.data.vertices.foreach_set("co", p["mesh"].verts(X).astype("float32").ravel())
                ob.data.update()
                continue
            v = IX.curve_at(p["keys"], fr)
            if p["kind"] == "visible":
                ob.hide_render = v < 0.5
            elif p["kind"] == "yaw":
                ob.rotation_euler = (0, 0, math.radians(v) * p.get("sign", 1))
            elif p["kind"] == "blend":
                kb = ob.data.shape_keys.key_blocks.get(p["shape"])
                if kb:
                    kb.value = v
            elif p["kind"] == "fold":
                st = p["step"]
                for a in IX.FOLD_KEYS:
                    kb = ob.data.shape_keys.key_blocks.get(f"Fold{a}")
                    if kb:
                        kb.value = max(0.0, 1.0 - abs(v - a) / st)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(os.environ.get("SAMPLES", "64"))
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 48
    scene.render.resolution_x = int(os.environ.get("RES_X", "800"))
    scene.render.resolution_y = int(os.environ.get("RES_Y", "800"))
    scene.view_settings.view_transform = os.environ.get("VIEW", "Standard")
    scene.view_settings.exposure = float(os.environ.get("EXPOSURE", "-0.6"))
    frames = [int(x) for x in os.environ.get("FRAMES", os.environ.get("FRAME", "0")).split(",")]
    if os.environ.get("DUMP"):
        for fr in frames:
            scene.frame_set(fr)
            for bn in os.environ["DUMP"].split(","):
                if bn == "MOUTH":
                    pb = rig.pose.bones["head"]
                    m = rig.matrix_world @ pb.matrix @ rig.data.bones["head"].matrix_local.inverted() @ \
                        Vector((0.0, mh_char.FRONT_Y, mh_char.LIP_Z))
                    print("DUMP", fr, "MOUTH", tuple(round(x, 4) for x in m))
                    continue
                pb = rig.pose.bones[bn]
                h, t = rig.matrix_world @ pb.head, rig.matrix_world @ pb.tail
                print("DUMP", fr, bn, tuple(round(x, 3) for x in h), tuple(round(x, 3) for x in t))
        sys.exit(0)
    if os.environ.get("BODYDUMP"):
        # every frame of the action: her skinned surface (for the blanket cloth to collide with)
        # and the hand / fingertip frames (for the blanket to be gripped)
        import numpy as np
        skip = ("Hair", "Eye", "Lash", "Teeth", "Tongue", "Tear", "Mouth", "Brow")
        f0, f1 = [int(x) for x in os.environ.get("BODYRANGE", "0,196").split(",")]
        dg = bpy.context.evaluated_depsgraph_get()
        meshes = [o for o in scene.objects if o.type == "MESH" and (o.parent == rig or
                  any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers))]
        keep = {}
        for o in meshes:
            me = o.data
            ok = np.zeros(len(me.vertices), bool)
            for poly in me.polygons:
                mn = me.materials[poly.material_index].name if me.materials else ""
                if not any(k in mn for k in skip):
                    ok[list(poly.vertices)] = True
            keep[o.name] = np.nonzero(ok)[0]
        HM = {"L": [], "R": []}
        fing = ("hand", "thumb", "index", "middle", "ring", "pinky")
        for o in meshes:
            wl = np.zeros(len(o.data.vertices), np.float32)
            wr = np.zeros(len(o.data.vertices), np.float32)
            gl = {g.index for g in o.vertex_groups if g.name.endswith(".L") and g.name.split("_")[0].split(".")[0] in fing}
            gr = {g.index for g in o.vertex_groups if g.name.endswith(".R") and g.name.split("_")[0].split(".")[0] in fing}
            for v in o.data.vertices:
                for g in v.groups:
                    if g.group in gl:
                        wl[v.index] += g.weight
                    elif g.group in gr:
                        wr[v.index] += g.weight
            HM["L"].append(wl[keep[o.name]] > 0.3)
            HM["R"].append(wr[keep[o.name]] > 0.3)
        P, N, H, TP = [], [], [], []
        tips = [f"{fn}_3.{s}" for s in ("L", "R") for fn in ("thumb", "index", "middle", "ring", "pinky")]
        for fr in range(f0, f1 + 1):
            scene.frame_set(fr)
            dg = bpy.context.evaluated_depsgraph_get()
            ps, ns = [], []
            for o in meshes:
                oe = o.evaluated_get(dg)
                me = oe.to_mesh()
                n = len(me.vertices)
                co = np.empty(n * 3, np.float32)
                me.vertices.foreach_get("co", co)
                nn = np.empty(n * 3, np.float32)
                me.vertex_normals.foreach_get("vector", nn)
                M4 = np.array(oe.matrix_world, np.float32)
                co = co.reshape(-1, 3)[keep[o.name]] @ M4[:3, :3].T + M4[:3, 3]
                nn = nn.reshape(-1, 3)[keep[o.name]] @ np.linalg.inv(M4[:3, :3])
                nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
                ps.append(co)
                ns.append(nn)
                oe.to_mesh_clear()
            P.append(np.concatenate(ps))
            N.append(np.concatenate(ns))
            row = []
            for s in ("L", "R"):
                row.append(np.array(rig.matrix_world @ rig.pose.bones["hand." + s].matrix, np.float32))
            H.append(np.stack(row))
            TP.append([list(rig.matrix_world @ rig.pose.bones[b].tail) for b in tips])
            print("bodydump", fr, len(P[-1]))
        np.savez_compressed(os.environ["BODYDUMP"], P=np.stack(P), N=np.stack(N), H=np.stack(H),
                            TIPS=np.array(TP, np.float32), HANDL=np.concatenate(HM["L"]),
                            HANDR=np.concatenate(HM["R"]))
        sys.exit(0)
    for fr in frames:
        scene.frame_set(fr)
        apply_props(fr)
        if os.environ.get("ZOOM") == "hand":
            hb = rig.pose.bones["hand." + os.environ.get("HAND", "R")]
            hp = rig.matrix_world @ hb.head
            co.location = hp + Vector((float(os.environ.get("HX", "-0.25")), float(os.environ.get("HY", "-0.3")), 0.12))
            tgt = hp + (rig.matrix_world @ hb.tail - hp) * 1.4
            co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(ROOT, os.environ.get("OUT", "renders/character_preview.png").replace("{f}", str(fr)))
        bpy.ops.render.render(write_still=True)
        print("rendered", scene.render.filepath)
