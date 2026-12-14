"""Small modelling kit on top of bmesh, shared by the room and character scripts.

Every prop is built into one Builder (one bmesh, several materials), so the
exported glTF has few nodes and no join operators are needed in background mode.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector, Euler

TEX_DIR = os.environ.get("TEX_DIR", "art/textures")


# ------------------------------------------------------------------ colour
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexlin(h):
    h = h.lstrip("#")
    return tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


# ------------------------------------------------------------------ materials
_MATS = {}
_IMGS = {}


def _img(name, non_color=False):
    key = (name, non_color)
    if key not in _IMGS:
        im = bpy.data.images.load(os.path.abspath(os.path.join(TEX_DIR, name)))
        if non_color:
            im.colorspace_settings.name = "Non-Color"
        _IMGS[key] = im
    return _IMGS[key]


def mat(name, color="#ffffff", rough=0.8, metal=0.0, tex=None, normal=None,
        emit=None, emit_strength=1.0, double=False, alpha_tex=False, normal_strength=1.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = not double
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*hexlin(color), 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if tex:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _img(tex)
        nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
        if alpha_tex:
            nt.links.new(n.outputs["Alpha"], b.inputs["Alpha"])
            m.blend_method = "CLIP" if hasattr(m, "blend_method") else None
    if normal:
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _img(normal, True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emit:
        b.inputs["Emission Color"].default_value = (*hexlin(emit), 1.0)
        b.inputs["Emission Strength"].default_value = emit_strength
    _MATS[name] = m
    return m


# ------------------------------------------------------------------ builder
def _rot(r):
    if r is None:
        return Matrix.Identity(4)
    if isinstance(r, (int, float)):
        return Euler((0, 0, r)).to_matrix().to_4x4()
    if isinstance(r, Matrix):
        return r.to_4x4()
    return Euler(r).to_matrix().to_4x4()


class Builder:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.verify()
        self.mats = []
        self.groups = {}  # vertex group name -> list of BMVert (character skinning)
        self.cur_group = None

    # -- internals
    def _mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def _finish_prim(self, verts, m, smooth, uvmode="world", tile=1.0, local=None):
        verts = [v for v in verts if v.is_valid]
        fs = set()
        for v in verts:
            fs.update(v.link_faces)
        mi = self._mi(m)
        for f in fs:
            f.material_index = mi
            f.smooth = smooth
        if uvmode == "world":
            for f in fs:
                n = f.normal
                ax = max(range(3), key=lambda i: abs(n[i]))
                for l in f.loops:
                    co = l.vert.co
                    if ax == 0:
                        l[self.uv].uv = ((-co.y if n.x < 0 else co.y) / tile, co.z / tile)
                    elif ax == 1:
                        l[self.uv].uv = ((co.x if n.y > 0 else -co.x) / tile * -1, co.z / tile)
                    else:
                        l[self.uv].uv = (co.x / tile, co.y / tile)
        elif uvmode == "sphere" and local is not None:
            c = local
            for f in fs:
                for l in f.loops:
                    d = (l.vert.co - c).normalized()
                    u = 0.5 + math.atan2(d.x, -d.y) / (2 * math.pi)
                    vv = 0.5 + math.asin(max(-1, min(1, d.z))) / math.pi
                    l[self.uv].uv = (u, vv)
        if self.cur_group:
            self.groups.setdefault(self.cur_group, []).extend(verts)
        return fs

    # -- primitives
    def box(self, center, size, m, bevel=0.0, rot=None, tile=1.0, uv="world", seg=2):
        M = Matrix.Translation(Vector(center)) @ _rot(rot) @ Matrix.Diagonal((*size, 1.0))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        verts = r["verts"]
        if bevel > 0:
            edges = list({e for v in verts for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges + verts, offset=bevel, segments=seg,
                                  profile=0.5, affect="EDGES", clamp_overlap=True)
            verts = list(set(verts) | set(res["verts"]))
            verts = [v for v in verts if v.is_valid]
            # gather all verts of the connected piece
            fs = set()
            for v in verts:
                fs.update(v.link_faces)
            verts = list({v for f in fs for v in f.verts})
        self.bm.normal_update()
        return self._finish_prim(verts, m, bevel > 0 and seg > 1, uv, tile)

    def rbox(self, center, size, radius, m, cuts=5, puff=0.0, rot=None):
        """Soft rounded box (cushions, pillows, mattresses)."""
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.subdivide_edges(tmp, edges=list(tmp.edges), cuts=cuts, use_grid_fill=True)
        piece = list(tmp.verts)
        h = Vector(size) * 0.5
        rr = min(radius, min(h) * 0.999)
        inner = Vector((h.x - rr, h.y - rr, h.z - rr))
        for v in piece:
            p = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
            q = Vector((max(-inner.x, min(inner.x, p.x)), max(-inner.y, min(inner.y, p.y)),
                        max(-inner.z, min(inner.z, p.z))))
            d = p - q
            if d.length > 1e-6:
                p = q + d.normalized() * rr
            if puff:
                fx = 1 - (p.x / h.x) ** 2
                fy = 1 - (p.y / h.y) ** 2
                p.z += puff * max(0, fx) * max(0, fy) * (1 if p.z > 0 else -1)
            v.co = p
        M = Matrix.Translation(Vector(center)) @ _rot(rot)
        bmesh.ops.transform(tmp, matrix=M, verts=piece)
        verts = self._merge(tmp)
        self.bm.normal_update()
        return self._finish_prim(verts, m, True, "world", 0.6)

    def _merge(self, tmp):
        tmp.verts.index_update()
        nv = [self.bm.verts.new(v.co) for v in tmp.verts]
        for f in tmp.faces:
            self.bm.faces.new([nv[v.index] for v in f.verts])
        tmp.free()
        return nv

    def cyl(self, center, r, h, m, seg=16, r2=None, rot=None, smooth=True, caps=True):
        M = Matrix.Translation(Vector(center)) @ _rot(rot)
        res = bmesh.ops.create_cone(self.bm, cap_ends=caps, cap_tris=False, segments=seg,
                                    radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=M)
        self.bm.normal_update()
        fs = self._finish_prim(res["verts"], m, smooth, "world", 0.5)
        if caps:
            ax = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
            for f in fs:
                if abs(f.normal.dot(ax)) > 0.95:
                    f.smooth = False
        return fs

    def sphere(self, center, radii, m, seg=16, rings=10, rot=None, uv="world", smooth=True):
        M = Matrix.Translation(Vector(center)) @ _rot(rot) @ Matrix.Diagonal((*radii, 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=1.0, matrix=M)
        self.bm.normal_update()
        return self._finish_prim(res["verts"], m, smooth, uv, 0.5, local=Vector(center))

    def lathe(self, center, profile, m, seg=24, rot=None, close_top=False, close_bottom=True):
        """profile: list of (radius, z) from bottom to top."""
        M = Matrix.Translation(Vector(center)) @ _rot(rot)
        rings = []
        for (rad, z) in profile:
            ring = []
            for i in range(seg):
                a = 2 * math.pi * i / seg
                ring.append(self.bm.verts.new(M @ Vector((rad * math.cos(a), rad * math.sin(a), z))))
            rings.append(ring)
        verts = [v for r in rings for v in r]
        for a, b in zip(rings[:-1], rings[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                try:
                    self.bm.faces.new((a[i], a[j], b[j], b[i]))
                except ValueError:
                    pass
        if close_bottom and profile[0][0] > 0:
            self.bm.faces.new(list(reversed(rings[0])))
        if close_top and profile[-1][0] > 0:
            self.bm.faces.new(rings[-1])
        self.bm.normal_update()
        return self._finish_prim(verts, m, True, "world", 0.5)

    def tube(self, pts, r, m, seg=8, r_end=None, squash=(1.0, 1.0), up_hint=None):
        """Sweep a circle along a polyline (pipes, vines, handles, hair strands)."""
        pts = [Vector(p) for p in pts]
        rings = []
        n = len(pts)
        prev_side = None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            if up_hint is not None:
                up = Vector(up_hint(p) if callable(up_hint) else up_hint)
            else:
                up = Vector((0, 0, 1)) if abs(t.z) < 0.95 else Vector((1, 0, 0))
            side = t.cross(up).normalized()
            if prev_side is not None and side.dot(prev_side) < 0:
                side = -side
            prev_side = side
            up2 = side.cross(t).normalized()
            rad = r if r_end is None else r + (r_end - r) * i / max(1, n - 1)
            ring = [self.bm.verts.new(p + (side * squash[0] * math.cos(2 * math.pi * k / seg) +
                                           up2 * squash[1] * math.sin(2 * math.pi * k / seg)) * rad)
                    for k in range(seg)]
            rings.append(ring)
        for a, b in zip(rings[:-1], rings[1:]):
            for k in range(seg):
                j = (k + 1) % seg
                self.bm.faces.new((a[k], a[j], b[j], b[k]))
        self.bm.faces.new(list(reversed(rings[0])))
        self.bm.faces.new(rings[-1])
        self.bm.normal_update()
        return self._finish_prim([v for r_ in rings for v in r_], m, True, "world", 0.5)

    def leaf(self, base, direction, length, width, m, bend=0.3, twist=0.0, steps=6, normal_up=None):
        """Flat leaf with a midrib fold, pointing along direction."""
        d = Vector(direction).normalized()
        up = Vector((0, 0, 1)) if normal_up is None else Vector(normal_up)
        side = d.cross(up)
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        nrm = side.cross(d).normalized()
        base = Vector(base)
        mid, left, right = [], [], []
        for i in range(steps + 1):
            u = i / steps
            w = width * 0.5 * (math.sin(math.pi * min(u * 1.15, 1.0)) ** 0.8)
            p = base + d * (length * u) - nrm * (bend * length * u * u)
            fold = nrm * (w * 0.25)
            tw = side * math.cos(twist * u) + nrm * math.sin(twist * u)
            mid.append(self.bm.verts.new(p))
            left.append(self.bm.verts.new(p + tw * w - fold))
            right.append(self.bm.verts.new(p - tw * w - fold))
        for i in range(steps):
            self.bm.faces.new((mid[i], mid[i + 1], left[i + 1], left[i]))
            self.bm.faces.new((mid[i], right[i], right[i + 1], mid[i + 1]))
        self.bm.normal_update()
        return self._finish_prim(mid + left + right, m, True, "world", 0.3)

    def plane(self, center, w, h, m, normal="-y", rot=None):
        """Upright picture plane with 0..1 UVs. normal: facing direction."""
        c = Vector(center)
        if normal == "-y":
            ax_u, ax_v = Vector((1, 0, 0)), Vector((0, 0, 1))
        elif normal == "+y":
            ax_u, ax_v = Vector((-1, 0, 0)), Vector((0, 0, 1))
        elif normal == "+x":
            ax_u, ax_v = Vector((0, 1, 0)), Vector((0, 0, 1))
        elif normal == "-x":
            ax_u, ax_v = Vector((0, -1, 0)), Vector((0, 0, 1))
        else:  # +z, floor decal
            ax_u, ax_v = Vector((1, 0, 0)), Vector((0, 1, 0))
        if rot is not None:
            R = _rot(rot).to_3x3()
            ax_u, ax_v = R @ ax_u, R @ ax_v
        corners = [c - ax_u * w / 2 - ax_v * h / 2, c + ax_u * w / 2 - ax_v * h / 2,
                   c + ax_u * w / 2 + ax_v * h / 2, c - ax_u * w / 2 + ax_v * h / 2]
        vs = [self.bm.verts.new(p) for p in corners]
        f = self.bm.faces.new(vs)
        for l, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            l[self.uv].uv = uv
        f.material_index = self._mi(m)
        self.bm.normal_update()
        if self.cur_group:
            self.groups.setdefault(self.cur_group, []).extend(vs)
        return {f}

    def jitter(self, faces, amount, seed=0):
        import random
        rnd = random.Random(seed)
        vs = {v for f in faces for v in f.verts}
        for v in vs:
            v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * amount

    # -- output
    def finish(self, collection=None, parent=None):
        me = bpy.data.meshes.new(self.name)
        # vertex group membership must be read before the bmesh is freed
        self.bm.verts.index_update()
        groups = {g: sorted({v.index for v in vs if v.is_valid}) for g, vs in self.groups.items()}
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        (collection or bpy.context.scene.collection).objects.link(ob)
        for g, idx in groups.items():
            vg = ob.vertex_groups.new(name=g)
            vg.add(idx, 1.0, "REPLACE")
        if parent:
            ob.parent = parent
        return ob


def empty(name, loc, collection=None):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    (collection or bpy.context.scene.collection).objects.link(e)
    return e


def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras,
                 bpy.data.armatures, bpy.data.actions):
        for b in list(coll):
            coll.remove(b)


# ------------------------------------------------------------------ drawn (toon) look for previews
def toonify(materials=None, light=(0.42, -0.62, 0.62), shadow=(0.76, 0.62, 0.64), edge=0.035, ao_dist=0.05, cut=0.12, use_ao=False):
    """Swap each material's lighting for flat drawn shading: the texture colour, and a hard-edged
    shadow tone where the surface turns away from the light or sits in a crease. Mirrors the
    game's toon shader so previews match what the iPhone draws."""
    L = Vector(light).normalized()
    for m in materials or bpy.data.materials:
        if not m.use_nodes or "Principled BSDF" not in m.node_tree.nodes:
            continue
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        col_link = b.inputs["Base Color"].links
        alpha_link = b.inputs["Alpha"].links
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        dot = nt.nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        dot.inputs[1].default_value = L
        nt.links.new(geo.outputs["Normal"], dot.inputs[0])
        lit = nt.nodes.new("ShaderNodeMapRange")
        lit.inputs["From Min"].default_value = cut - edge
        lit.inputs["From Max"].default_value = cut + edge
        nt.links.new(dot.outputs["Value"], lit.inputs["Value"])
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = ao_dist
        aor = nt.nodes.new("ShaderNodeMapRange")
        aor.inputs["From Min"].default_value = 0.55
        aor.inputs["From Max"].default_value = 0.7
        nt.links.new(ao.outputs["AO"], aor.inputs["Value"])
        mn = nt.nodes.new("ShaderNodeMath")
        mn.operation = "MINIMUM"
        nt.links.new(lit.outputs["Result"], mn.inputs[0])
        if use_ao:
            nt.links.new(aor.outputs["Result"], mn.inputs[1])
        else:
            mn.inputs[1].default_value = 1.0
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["B"].default_value = (*shadow, 1)
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        nt.links.new(mn.outputs["Value"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], mix.inputs["Factor"])
        if col_link:
            nt.links.new(col_link[0].from_socket, mix.inputs["A"])
        else:
            mix.inputs["A"].default_value = b.inputs["Base Color"].default_value
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(mix.outputs["Result"], em.inputs["Color"])
        out = nt.nodes["Material Output"]
        if alpha_link:
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            ms = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(alpha_link[0].from_socket, ms.inputs["Fac"])
            nt.links.new(tr.outputs[0], ms.inputs[1])
            nt.links.new(em.outputs[0], ms.inputs[2])
            nt.links.new(ms.outputs[0], out.inputs["Surface"])
        else:
            nt.links.new(em.outputs[0], out.inputs["Surface"])
