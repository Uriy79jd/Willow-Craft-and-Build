"""Animation authoring kit for Juniper.

Animations are written as a few key poses. Hands and feet are placed with IK targets in
anchor space (the spot on a piece of furniture where the action happens), fingers use grip
presets, and the spine and head use small rotations. Each animation is then baked to plain
bone rotations, so the game only plays keyframes.

Anchor space = Blender metres, character origin at (0, 0, 0), facing -Y, Z up.
"""
import math

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

AX = {"X": Vector((1, 0, 0)), "Y": Vector((0, 1, 0)), "Z": Vector((0, 0, 1))}
SIDES = ("L", "R")
FINGERS = ("thumb", "index", "middle", "ring", "pinky")

# curl of the three joints and sideways spread, in degrees. thumb: (oppose, curl2, curl3, spread)
GRIPS = {
    "relaxed": {"thumb": (14, 12, 8, 0), "index": (14, 20, 10, -2), "middle": (18, 24, 12, 0),
                "ring": (22, 27, 14, 3), "pinky": (26, 30, 16, 6)},
    "open": {"thumb": (0, 0, 0, -10), "index": (2, 2, 1, -7), "middle": (2, 2, 1, 0),
             "ring": (2, 3, 1, 5), "pinky": (3, 3, 2, 11)},
    "flat": {"thumb": (4, 2, 0, -2), "index": (4, 4, 2, -1), "middle": (4, 4, 2, 0),
             "ring": (4, 4, 2, 1), "pinky": (5, 5, 3, 2)},
    "fist": {"thumb": (45, 35, 30, 0), "index": (85, 95, 55, 0), "middle": (88, 98, 55, 0),
             "ring": (90, 98, 55, 0), "pinky": (92, 98, 55, 0)},
    "handle": {"thumb": (40, 30, 22, 0), "index": (62, 82, 48, -2), "middle": (66, 86, 50, 0),
               "ring": (70, 88, 50, 2), "pinky": (74, 90, 52, 4)},
    "round": {"thumb": (42, 18, 12, -4), "index": (36, 42, 26, -8), "middle": (40, 46, 28, 0),
              "ring": (44, 48, 30, 6), "pinky": (48, 52, 32, 12)},
    "book": {"thumb": (22, 6, 4, -6), "index": (22, 18, 8, -1), "middle": (24, 20, 9, 0),
             "ring": (26, 22, 10, 1), "pinky": (28, 24, 12, 3)},
    "mug": {"thumb": (40, 22, 14, 0), "index": (70, 80, 40, 0), "middle": (72, 84, 42, 0),
            "ring": (76, 86, 44, 2), "pinky": (78, 88, 46, 4)},
    "type": {"thumb": (16, 10, 6, -2), "index": (30, 34, 16, -2), "middle": (32, 36, 18, 0),
             "ring": (34, 38, 18, 2), "pinky": (36, 40, 20, 4)},
    "pinch": {"thumb": (46, 16, 10, -2), "index": (46, 40, 20, -2), "middle": (40, 50, 30, 0),
              "ring": (60, 70, 40, 2), "pinky": (70, 80, 46, 4)},
    "cover": {"thumb": (20, 10, 6, -4), "index": (28, 30, 16, -2), "middle": (30, 32, 18, 0),
              "ring": (34, 36, 20, 2), "pinky": (38, 40, 22, 4)},
}


def ease(t):
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def qrot(rots):
    q = Quaternion()
    for axis, deg in rots:
        v = AX[axis] if isinstance(axis, str) else Vector(axis).normalized()
        q = Quaternion(v, math.radians(deg)) @ q
    return q


class Kit:
    """Wraps the armature: IK targets, rest data, keying and baking."""

    def __init__(self, rig, props=()):
        self.rig = rig
        self.props = list(props)
        self.bones = {b.name: b for b in rig.data.bones}
        self.rest_q = {n: b.matrix_local.to_quaternion() for n, b in self.bones.items()}
        self.head = {n: b.head_local.copy() for n, b in self.bones.items()}
        self.tail = {n: b.tail_local.copy() for n, b in self.bones.items()}
        self.empties = {}
        self._thumb_axes()
        self._targets()

    def _thumb_axes(self):
        """Thumb bends toward the middle of the palm, not around the finger hinge."""
        self.thumb_ax = {}
        for s in SIDES:
            knuck = [self.head[f"{f}_1.{s}"] for f in ("index", "middle", "ring", "pinky")]
            wrist = self.head[f"hand.{s}"]
            a, b = knuck[0] - wrist, knuck[3] - wrist
            back = (a.cross(b) if s == "L" else b.cross(a)).normalized()
            palm = (wrist + sum(knuck, Vector()) / 4) * 0.5 - back * 0.025
            self.back = getattr(self, "back", {})
            self.back[s] = back
            for k in (1, 2, 3):
                n = f"thumb_{k}.{s}"
                d = (self.tail[n] - self.head[n]).normalized()
                tgt = palm if k == 1 else (knuck[1] - back * 0.02)
                self.thumb_ax[n] = d.cross((tgt - self.head[n]).normalized()).normalized()

    # ---------------------------------------------------------------- setup
    def _empty(self, name, loc):
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.05
        e.location = loc
        e.rotation_mode = "QUATERNION"
        bpy.context.scene.collection.objects.link(e)
        self.empties[name] = e
        return e

    def _targets(self):
        r = self.rig
        for s in SIDES:
            hand = self._empty(f"T_hand.{s}", self.head[f"hand.{s}"])
            hand.rotation_quaternion = self.rest_q[f"hand.{s}"]
            elbow = self.head[f"forearm.{s}"]
            self._empty(f"P_arm.{s}", elbow + Vector((0.15 * (1 if s == "L" else -1), 0.5, -0.1)))
            foot = self._empty(f"T_foot.{s}", self.head[f"foot.{s}"])
            foot.rotation_quaternion = self.rest_q[f"foot.{s}"]
            knee = self.head[f"shin.{s}"]
            self._empty(f"P_leg.{s}", knee + Vector((0, -0.6, 0)))
            for chain, end, tgt, pole in ((f"forearm.{s}", f"hand.{s}", f"T_hand.{s}", f"P_arm.{s}"),
                                          (f"shin.{s}", f"foot.{s}", f"T_foot.{s}", f"P_leg.{s}")):
                pb = r.pose.bones[chain]
                ik = pb.constraints.new("IK")
                ik.name = "IK"
                ik.target = self.empties[tgt]
                ik.pole_target = self.empties[pole]
                ik.chain_count = 2
                ik.use_tail = True
                cr = r.pose.bones[end].constraints.new("COPY_ROTATION")
                cr.name = "ROT"
                cr.target = self.empties[tgt]
                # IK targets the wrist/ankle: put the target at the chain's tail
            # the IK target is the head of the hand/foot = tail of forearm/shin
        self._calibrate_poles()

    def _calibrate_poles(self):
        """Pick the pole angle that bends each elbow/knee toward its pole target."""
        r = self.rig
        dg = bpy.context.evaluated_depsgraph_get()
        for s in SIDES:
            for chain, upper, pole, push in ((f"forearm.{s}", f"upper_arm.{s}", f"P_arm.{s}", Vector((0, 0, 0.12))),
                                             (f"shin.{s}", f"thigh.{s}", f"P_leg.{s}", Vector((0, 0, 0.15)))):
                end = "hand" if "forearm" in chain else "foot"
                tgt = self.empties[f"T_{end}.{s}"]
                base = tgt.location.copy()
                tgt.location = base + push        # bend the chain a little
                ik = r.pose.bones[chain].constraints["IK"]
                best, best_d = 0.0, -1e9
                pdir = (self.empties[pole].location - self.head[chain]).normalized()
                for deg in range(-180, 180, 15):
                    ik.pole_angle = math.radians(deg)
                    bpy.context.view_layer.update()
                    j = r.matrix_world @ r.pose.bones[chain].head
                    mid = (r.matrix_world @ r.pose.bones[upper].head + base) * 0.5
                    d = (j - mid).dot(pdir)
                    if d > best_d:
                        best, best_d = deg, d
                ik.pole_angle = math.radians(best)
                tgt.location = base
                print("pole", chain, best)
        bpy.context.view_layer.update()

    # ---------------------------------------------------------------- pose helpers
    def fk(self, bone, rots):
        """Rotation given in armature axes (as if the parent were at rest)."""
        rest = self.rest_q[bone]
        return rest.inverted() @ qrot(rots) @ rest

    def finger_q(self, bone, curl, spread=0.0, twist=0.0):
        # rolls are set so local X is the knuckle hinge and local Z the back of the hand
        q = Quaternion((1, 0, 0), math.radians(-curl))
        if spread:
            q = Quaternion((0, 0, 1), math.radians(spread)) @ q
        if twist:
            q = Quaternion((0, 1, 0), math.radians(twist)) @ q
        return q

    def hand_frame(self, s):
        d = (self.tail[f"hand.{s}"] - self.head[f"hand.{s}"]).normalized()
        b = self.back[s]
        b = (b - d * b.dot(d)).normalized()
        return d, b

    def hand_q(self, s, d1, b1):
        """World rotation that turns the rest hand so it points along d1 with its back toward b1."""
        d0, b0 = self.hand_frame(s)
        d1 = Vector(d1).normalized()
        b1 = Vector(b1)
        b1 = (b1 - d1 * b1.dot(d1)).normalized()
        F0 = Matrix((d0, b0, d0.cross(b0))).transposed()
        F1 = Matrix((d1, b1, d1.cross(b1))).transposed()
        return (F1 @ F0.transposed()).to_quaternion()

    def grab(self, s, point, d1, b1, reach=0.085, palm=0.022, pole=None):
        """IK spec that puts the palm around 'point' with fingers along d1, back of hand toward b1."""
        d1 = Vector(d1).normalized()
        b1 = Vector(b1)
        b1 = (b1 - d1 * b1.dot(d1)).normalized()
        wrist = Vector(point) - d1 * reach + b1 * palm
        spec = {"pos": tuple(wrist), "q": self.hand_q(s, d1, b1)}
        if pole is not None:
            spec["pole"] = tuple(pole)
        return spec

    def rest_hand_pos(self, s):
        return self.head[f"hand.{s}"].copy()

    def rest_foot_pos(self, s):
        return self.head[f"foot.{s}"].copy()

    # ---------------------------------------------------------------- authoring
    def action(self, name, keys, length=None, loop=False, step=1, props=()):
        """keys: list of (frame, dict). Channels hold their last value between keys.
        dict keys:
          'hips': (dx, dy, dz) offset of the hips from rest, '@hips': rotation list
          bone names (spine, chest, neck, head, shoulder.L, toe.L, ...): rotation lists (FK)
          'arm.L': {'pos', 'rot', 'pole'} IK hand target (anchor space) or 'fk': {bone: rots}
          'leg.L': {'pos', 'rot', 'pole'} IK foot target
          'grip.L': preset name or (preset_a, preset_b, t)
          'props': tuple of visible prop bones
        """
        r = self.rig
        scene = bpy.context.scene
        self._book_q = None
        self._free_q = {}
        state = {}
        resolved = []
        if any(b[0] < a[0] for a, b in zip(keys, keys[1:])):
            print("keys out of order, sorted:", name)
        for f, k in sorted(keys, key=lambda fk: fk[0]):
            for kk, vv in k.items():
                if kk == "free":
                    state[kk] = {**state.get(kk, {}), **vv}
                else:
                    state[kk] = vv
            resolved.append((f, dict(state)))
        end = length if length is not None else resolved[-1][0]
        # actions for the rig (FK + constraint influence) and for each empty
        r.animation_data_create()
        work = bpy.data.actions.new(name + "_work")
        r.animation_data.action = work
        eacts = {}
        for en, e in self.empties.items():
            e.animation_data_create()
            a = bpy.data.actions.new(f"{name}_{en}")
            e.animation_data.action = a
            eacts[en] = a
        for f, st in resolved:
            self._key_pose(f, st)
        if loop:
            self._key_pose(end, resolved[0][1])
        # interpolation: smooth
        for a in [work] + list(eacts.values()):
            for fc in _fcurves(a):
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
                fc.update()
        # bake
        bpy.ops.object.select_all(action="DESELECT")
        r.select_set(True)
        bpy.context.view_layer.objects.active = r
        bpy.ops.object.mode_set(mode="POSE")
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.nla.bake(frame_start=0, frame_end=int(end), step=step, only_selected=False,
                         visual_keying=True, clear_constraints=False, clear_parents=False,
                         use_current_action=False, bake_types={"POSE"})
        bpy.ops.object.mode_set(mode="OBJECT")
        baked = r.animation_data.action
        baked.name = name
        # drop the authoring actions
        bpy.data.actions.remove(work)
        for en, e in self.empties.items():
            e.animation_data.action = None
            bpy.data.actions.remove(eacts[en])
        _push_nla(r, baked)
        return baked

    def _clavicles(self, st):
        arms = [(s, st.get(f"arm.{s}")) for s in SIDES]
        arms = [(s, a) for s, a in arms if a and "pos" in a and "fk" not in a and f"shoulder.{s}" not in st
                and not st.get("no_clav")]
        if not arms:
            return
        bpy.context.view_layer.update()
        pbs = self.rig.pose.bones
        rest = self.bones["upper_chest"].matrix_local.to_3x3()
        posed = pbs["upper_chest"].matrix.to_3x3()
        to_body = rest @ posed.inverted()
        for s, a in arms:
            ua = f"upper_arm.{s}"
            sh = pbs[ua].head
            v = to_body @ (Vector(a["pos"]) - sh)
            Lsum = (self.head[f"forearm.{s}"] - self.head[ua]).length + (self.head[f"hand.{s}"] - self.head[f"forearm.{s}"]).length
            if v.length < 1e-4:
                continue
            d = v.normalized()
            elev = math.degrees(math.asin(max(-1.0, min(1.0, d.z))))
            reach = min(1.0, v.length / Lsum)
            raise_ = min(22.0, 0.32 * max(0.0, elev + 25.0))
            fwd = max(0.0, -d.y)
            protract = 14.0 * fwd * max(0.0, (reach - 0.55) / 0.45)
            sg = 1 if s == "L" else -1
            pbs[f"shoulder.{s}"].rotation_quaternion = self.fk(f"shoulder.{s}", [("Y", -sg * raise_), ("Z", -sg * protract)])

    def _free(self, name, T):
        """A parentless prop bone (the watering can) placed by a matrix in anchor space."""
        pbs = self.rig.pose.bones
        if name not in pbs:
            return
        pb = pbs[name]
        pb.matrix = (T if isinstance(T, Matrix) else Matrix(T)) @ self.rig.data.bones[name].matrix_local
        q = pb.rotation_quaternion.copy()
        prev = self._free_q.get(name)
        if prev is not None and prev.dot(q) < 0:
            q.negate()
            pb.rotation_quaternion = q
        self._free_q[name] = q

    def _book(self, bk):
        pbs = self.rig.pose.bones
        if bk is None or "book" not in pbs:
            return
        import book_model as BM
        T = bk["T"] if isinstance(bk["T"], Matrix) else Matrix(bk["T"])
        pb = pbs["book"]
        pb.matrix = T @ self.rig.data.bones["book"].matrix_local
        q = pb.rotation_quaternion.copy()
        prev = getattr(self, "_book_q", None)
        if prev is not None and prev.dot(q) < 0:
            q.negate()
            pb.rotation_quaternion = q
        self._book_q = q
        op = bk.get("open", 0.0)
        pbs["book_cover.L"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(-op))
        angs = BM.page_angles(bk.get("turn", 0.0), op)
        last = 0.0
        for k, a in enumerate(angs):
            pbs[f"book_page.{k + 1}"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(-(a - last)))
            last = a

    def _key_pose(self, f, st):
        r = self.rig
        pbs = r.pose.bones
        # reset FK
        for pb in pbs:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion()
            pb.location = Vector()
            pb.scale = Vector((1, 1, 1))
        # hips
        off = Vector(st.get("hips", (0, 0, 0)))
        hq = qrot(st.get("@hips", []))
        pbs["hips"].rotation_quaternion = self.fk("hips", st.get("@hips", []))
        rest_h = self.head["hips"]
        pbs["hips"].location = self.rest_q["hips"].inverted() @ off
        for bone in ("spine", "chest", "neck", "head", "shoulder.L", "shoulder.R", "toe.L", "toe.R",
                     "hand.L", "hand.R", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R"):
            if bone in st:
                pbs[bone].rotation_quaternion = self.fk(bone, st[bone])
        # the book: placed straight in body space, cover opened, loose page turned
        self._book(st.get("book"))
        for fb, T in st.get("free", {}).items():
            self._free(fb, T)
        # props: visible ones at scale 1
        vis = st.get("props", ())
        for p in self.props:
            s = 1.0 if p in vis else 0.0
            pbs[p].scale = Vector((s, s, s))
        # fingers
        for s in SIDES:
            g = st.get(f"grip.{s}", "relaxed")
            if isinstance(g, tuple):
                ga, gb, t = g
                A, Bv = GRIPS[ga], GRIPS[gb]
                vals = {fn: tuple(lerp(a, b, t) for a, b in zip(A[fn], Bv[fn])) for fn in FINGERS}
            elif isinstance(g, dict):
                vals = dict(GRIPS["relaxed"])
                vals.update(g)
            else:
                vals = GRIPS[g]
            for fn in FINGERS:
                c1, c2, c3, sp = vals[fn]
                if fn == "thumb":
                    t1 = f"thumb_1.{s}"
                    pbs[t1].rotation_quaternion = self.fk(t1, [(self.thumb_ax[t1], c1), (self.back[s], -sp * (1 if s == "L" else -1))])
                    for k, c in ((2, c2), (3, c3)):
                        n = f"thumb_{k}.{s}"
                        pbs[n].rotation_quaternion = self.fk(n, [(self.thumb_ax[n], c)])
                else:
                    pbs[f"{fn}_1.{s}"].rotation_quaternion = self.finger_q(f"{fn}_1.{s}", c1, sp)
                    pbs[f"{fn}_2.{s}"].rotation_quaternion = self.finger_q(f"{fn}_2.{s}", c2)
                    pbs[f"{fn}_3.{s}"].rotation_quaternion = self.finger_q(f"{fn}_3.{s}", c3)
        # collarbones follow the arms: lift when the hand reaches high, roll forward on long reaches
        self._clavicles(st)
        # limbs
        for s in SIDES:
            for limb, chain, end, upper in (("arm", f"forearm.{s}", f"hand.{s}", f"upper_arm.{s}"),
                                            ("leg", f"shin.{s}", f"foot.{s}", f"thigh.{s}")):
                spec = st.get(f"{limb}.{s}")
                ik = pbs[chain].constraints["IK"]
                rot = pbs[end].constraints["ROT"]
                T = self.empties[f"T_{end.split('.')[0]}.{s}"]
                P = self.empties[f"P_{limb}.{s}"]
                if spec is None or "fk" in spec:
                    ik.influence = 0.0
                    rot.influence = 0.0
                    for b, rr in (spec or {}).get("fk", {}).items():
                        pbs[b].rotation_quaternion = self.fk(b, rr)
                    T.location = self.head[end]
                    T.rotation_quaternion = self.rest_q[end]
                else:
                    ik.influence = 1.0
                    rot.influence = spec.get("rot_w", 1.0)
                    if "hang" in spec:
                        # hang the wrist from the posed shoulder
                        bpy.context.view_layer.update()
                        sh = r.matrix_world.inverted() @ (r.matrix_world @ pbs[upper].head)
                        dvec, bend = spec["hang"]
                        Lu = (self.head[chain] - self.head[upper]).length
                        Lf = (self.head[end] - self.head[chain]).length
                        spec = dict(spec)
                        spec["pos"] = tuple(sh + Vector(dvec).normalized() * (Lu + Lf) * bend)
                        spec["pole"] = tuple(sh + Vector(spec.get("pole_off", (0, 0.6, -0.25))))
                    T.location = Vector(spec["pos"])
                    if "q" in spec:
                        T.rotation_quaternion = spec["q"] @ self.rest_q[end]
                    else:
                        T.rotation_quaternion = qrot(spec.get("rot", [])) @ self.rest_q[end]
                    if "pole" in spec:
                        P.location = Vector(spec["pole"])
                    else:
                        P.location = _default_pole(limb, s, Vector(spec["pos"]), off, self)
                ik.keyframe_insert("influence", frame=f)
                rot.keyframe_insert("influence", frame=f)
                T.keyframe_insert("location", frame=f)
                T.keyframe_insert("rotation_quaternion", frame=f)
                P.keyframe_insert("location", frame=f)
        for pb in pbs:
            pb.keyframe_insert("rotation_quaternion", frame=f)
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("scale", frame=f)


def _default_pole(limb, s, pos, hips_off, kit):
    sg = 1 if s == "L" else -1
    if limb == "arm":
        sh = kit.head[f"upper_arm.{s}"] + hips_off
        mid = (sh + pos) * 0.5
        return mid + Vector((0.35 * sg, 0.45, -0.1))
    hip = kit.head[f"thigh.{s}"] + hips_off
    mid = (hip + pos) * 0.5
    return mid + Vector((0.05 * sg, -0.7, 0.0))


def _fcurves(action):
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def _push_nla(ob, act):
    track = ob.animation_data.nla_tracks.new()
    track.name = act.name
    strip = track.strips.new(act.name, 0, act)
    strip.name = act.name
    try:
        if hasattr(strip, "action_slot") and act.slots:
            strip.action_slot = act.slots[0]
    except Exception as e:  # pragma: no cover
        print("slot assign", e)
    ob.animation_data.action = None
    act.use_fake_user = True


def mirror_action(rig, src_name, dst_name=None):
    """Bake a mirror image (left <-> right, across the rig's own X axis) of a finished action as a new
    action <src>_M on its own NLA track. Works on armature-space matrices, so it holds for any bone
    roll: each bone takes its twin's pose reflected across X, corrected so the rest pose maps to the
    rest pose. Run after cleanup_ik (no constraints left), so the pose is just the keyed channels.
    Hidden props (scale 0) are posed at scale 1 for the maths and keep their twin's scale."""
    from mathutils import Matrix
    src = bpy.data.actions.get(src_name)
    if src is None:
        return None
    dst_name = dst_name or src_name + "_M"
    ad = rig.animation_data
    S = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))
    bones = rig.data.bones
    pbs = rig.pose.bones

    def twin(n):
        if n.endswith(".L"):
            t = n[:-2] + ".R"
        elif n.endswith(".R"):
            t = n[:-2] + ".L"
        else:
            t = n
        return t if t in bones else n
    order = [b.name for b in bones]   # parents come before children in this list
    R = {n: bones[n].matrix_local.copy() for n in order}
    par = {n: (bones[n].parent.name if bones[n].parent else None) for n in order}
    C = {}
    for n in order:
        rt = (S @ R[twin(n)] @ S).to_3x3()
        C[n] = (rt.inverted() @ R[n].to_3x3()).to_4x4()
    mutes = [(t, t.mute) for t in ad.nla_tracks]
    for t, _ in mutes:
        t.mute = True
    ad.action = src
    try:
        if hasattr(ad, "action_slot") and src.slots:
            ad.action_slot = src.slots[0]
    except Exception as e:  # pragma: no cover
        print("slot", e)
    f0, f1 = int(round(src.frame_range[0])), int(round(src.frame_range[1]))
    scene = bpy.context.scene
    frames = []
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        M, scl = {}, {}
        for n in order:
            loc, q, sc = pbs[n].matrix_basis.decompose()
            scl[n] = sc.copy()
            B = Matrix.LocRotScale(loc, q, Vector((1, 1, 1)) if min(abs(sc.x), abs(sc.y), abs(sc.z)) < 1e-4 else sc)
            p = par[n]
            M[n] = (M[p] @ R[p].inverted() @ R[n] @ B) if p else (R[n] @ B)
        frames.append((M, scl))
    dst = bpy.data.actions.new(dst_name)
    ad.action = dst
    last_q = {}
    for f, (mats, scl) in zip(range(f0, f1 + 1), frames):
        Mm = {n: S @ mats[twin(n)] @ S @ C[n] for n in order}
        for n in order:
            p = par[n]
            B = (R[n].inverted() @ R[p] @ Mm[p].inverted() @ Mm[n]) if p else (R[n].inverted() @ Mm[n])
            loc, q, sc = B.decompose()
            if n in last_q and last_q[n].dot(q) < 0:
                q.negate()
            last_q[n] = q
            ts = scl[twin(n)]
            if min(abs(ts.x), abs(ts.y), abs(ts.z)) < 1e-4:
                sc = ts
            pb = pbs[n]
            pb.rotation_mode = "QUATERNION"
            pb.location, pb.rotation_quaternion, pb.scale = loc, q, sc
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_quaternion", frame=f)
            pb.keyframe_insert("scale", frame=f)
    for fc in _fcurves(dst):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    for t, m in mutes:
        t.mute = m
    _push_nla(rig, dst)
    for pb in pbs:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)
    return dst
