class_name BuiltStructure
extends Node3D
## A wall or a flat roof made in build mode. A wall runs from a to b and bends through a control point
## pushed sideways by `bend`, so dragging its middle handle curves it; its height can be raised for tall
## rooms. A roof is a flat slab over a rectangle with a low parapet, at a height you can drag.

const THICK := 0.12
const PLASTER := "res://assets/room_st_plaster_cream.png"
const BRICK := "res://assets/room_brick_albedo.png"

var kind := "wall"          # "wall" or "roof"
var style := "plaster"      # wall finish: "plaster" or "brick"
var a := Vector3.ZERO       # wall start, or roof corner (min x, min z)
var b := Vector3(2, 0, 0)   # wall end, or roof corner (max x, max z)
var bend := 0.0             # sideways push of the wall's middle, metres
var height := 2.8
var openings := []          # doors and windows cut into the wall: {kind, at (metres along), width, height, sill}
var mesh_node: MeshInstance3D
var frames_node: MeshInstance3D
var body: StaticBody3D

static var _mats := {}


func _init(k := "wall") -> void:
	kind = k


func _ready() -> void:
	mesh_node = MeshInstance3D.new()
	add_child(mesh_node)
	frames_node = MeshInstance3D.new()
	add_child(frames_node)
	rebuild()


func to_dict() -> Dictionary:
	return {"kind": kind, "style": style, "a": [a.x, a.z], "b": [b.x, b.z], "bend": bend, "height": height,
		"openings": openings.duplicate(true)}


static func from_dict(d: Dictionary) -> BuiltStructure:
	var s := BuiltStructure.new(String(d.kind))
	s.style = String(d.get("style", "plaster"))
	s.a = Vector3(d.a[0], 0, d.a[1])
	s.b = Vector3(d.b[0], 0, d.b[1])
	s.bend = float(d.get("bend", 0.0))
	s.height = float(d.get("height", 2.8))
	s.openings = (d.get("openings", []) as Array).duplicate(true)
	return s


## The wall's centre line as points on the floor.
func path(n := -1) -> PackedVector3Array:
	var pts := PackedVector3Array()
	var steps := n if n > 0 else (1 if absf(bend) < 0.01 else 20)
	var c := control()
	for i in steps + 1:
		var t := float(i) / steps
		pts.append(a.lerp(c, t).lerp(c.lerp(b, t), t))
	return pts


func control() -> Vector3:
	var mid := (a + b) * 0.5
	var d := b - a
	var n := Vector3(-d.z, 0, d.x).normalized() if d.length() > 0.001 else Vector3.RIGHT
	# the curve passes through mid + n*bend at t = 0.5, so the control point sits twice as far out
	return mid + n * bend * 2.0


func mid_point() -> Vector3:
	var c := control()
	return a.lerp(c, 0.5).lerp(c.lerp(b, 0.5), 0.5)


func rebuild() -> void:
	if mesh_node == null:
		return
	mesh_node.mesh = _wall_mesh() if kind == "wall" else _roof_mesh()
	if frames_node:
		frames_node.mesh = _frames_mesh() if kind == "wall" and not openings.is_empty() else null
	_make_body()


func _mat(name: String) -> StandardMaterial3D:
	if _mats.has(name):
		return _mats[name]
	var m := StandardMaterial3D.new()
	match name:
		"plaster", "brick":
			m.albedo_texture = load(PLASTER if name == "plaster" else BRICK)
			m.albedo_color = Color(0.86, 0.82, 0.76) if name == "plaster" else Color.WHITE
			m.roughness = 0.9
		"cap":
			m.albedo_color = Color("2c2b30")
		"roof":
			m.albedo_color = Color("8e8a86")
			m.roughness = 0.95
		"parapet", "trim":
			m.albedo_color = Color("efeae2")
		"door":
			m.albedo_color = Color("3a686c")
			m.roughness = 0.5
		"glass":
			m.albedo_color = Color(0.75, 0.88, 0.95, 0.35)
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.roughness = 0.05
		"brass":
			m.albedo_color = Color("d2a85c")
			m.metallic = 0.5
			m.roughness = 0.3
	_mats[name] = m
	return m


func length() -> float:
	var pts := path(40)
	var L := 0.0
	for i in pts.size() - 1:
		L += pts[i].distance_to(pts[i + 1])
	return L


## The point, direction and outward side at distance d along the wall.
func frame_at(d: float) -> Array:
	var pts := path(maxi(2, int(length() / 0.05)))
	var acc := 0.0
	for i in pts.size() - 1:
		var seg := pts[i].distance_to(pts[i + 1])
		if acc + seg >= d or i == pts.size() - 2:
			var t := clampf((d - acc) / maxf(seg, 0.0001), 0.0, 1.0)
			var dir := (pts[i + 1] - pts[i]).normalized()
			return [pts[i].lerp(pts[i + 1], t), dir, Vector3(-dir.z, 0, dir.x)]
		acc += seg
	return [b, (b - a).normalized(), Vector3.RIGHT]


## Distance along the wall of the point nearest p.
func along(p: Vector3) -> float:
	var pts := path(maxi(2, int(length() / 0.05)))
	var acc := 0.0
	var best := 0.0
	var best_d := INF
	for i in pts.size() - 1:
		var q0 := pts[i]
		var q1 := pts[i + 1]
		var seg := q0.distance_to(q1)
		var t := clampf((p - q0).dot(q1 - q0) / maxf(seg * seg, 0.0001), 0.0, 1.0)
		var dd := p.distance_to(q0.lerp(q1, t))
		if dd < best_d:
			best_d = dd
			best = acc + seg * t
		acc += seg
	return best


func _hole_at(s: float) -> Dictionary:
	for o in openings:
		if absf(s - float(o.at)) < float(o.width) * 0.5:
			return o
	return {}


func _wall_mesh() -> ArrayMesh:
	var L := length()
	var n := maxi(2, int(L / 0.05)) if not openings.is_empty() else (1 if absf(bend) < 0.01 else 20)
	var pts := path(n)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(_mat(style))
	var cap := SurfaceTool.new()
	cap.begin(Mesh.PRIMITIVE_TRIANGLES)
	cap.set_material(_mat("cap"))
	var left := PackedVector3Array()
	var right := PackedVector3Array()
	var along_s := PackedFloat32Array()
	var s := 0.0
	for i in pts.size():
		var t: Vector3
		if i == 0:
			t = pts[1] - pts[0]
		elif i == pts.size() - 1:
			t = pts[i] - pts[i - 1]
		else:
			t = pts[i + 1] - pts[i - 1]
		var nn := Vector3(-t.z, 0, t.x).normalized()
		left.append(pts[i] + nn * THICK * 0.5)
		right.append(pts[i] - nn * THICK * 0.5)
		if i > 0:
			s += pts[i].distance_to(pts[i - 1])
		along_s.append(s)
	var tile := 1.2
	for i in pts.size() - 1:
		var mid := (along_s[i] + along_s[i + 1]) * 0.5
		var o := _hole_at(mid)
		var spans := [[0.0, height]]
		if not o.is_empty():
			var lo := float(o.sill)
			var hi := lo + float(o.height)
			spans = [[0.0, lo], [hi, height]]
			# sill and lintel faces across the thickness of the wall
			_quad(st, left[i] + Vector3(0, lo, 0), left[i + 1] + Vector3(0, lo, 0), right[i + 1] + Vector3(0, lo, 0), right[i] + Vector3(0, lo, 0),
				Vector2.ZERO, Vector2(0.1, 0), Vector2(0.1, 0.1), Vector2(0, 0.1), false)
			_quad(st, left[i] + Vector3(0, hi, 0), left[i + 1] + Vector3(0, hi, 0), right[i + 1] + Vector3(0, hi, 0), right[i] + Vector3(0, hi, 0),
				Vector2.ZERO, Vector2(0.1, 0), Vector2(0.1, 0.1), Vector2(0, 0.1), true)
			# jambs where the hole starts and ends
			var prev := _hole_at((along_s[maxi(i - 1, 0)] + along_s[i]) * 0.5) if i > 0 else {}
			var nxt := _hole_at((along_s[i + 1] + along_s[mini(i + 2, pts.size() - 1)]) * 0.5) if i + 2 < pts.size() else {}
			if prev.is_empty() or prev != o:
				_quad(st, left[i] + Vector3(0, lo, 0), right[i] + Vector3(0, lo, 0), right[i] + Vector3(0, hi, 0), left[i] + Vector3(0, hi, 0),
					Vector2.ZERO, Vector2(0.1, 0), Vector2(0.1, 1), Vector2(0, 1), true)
			if nxt.is_empty() or nxt != o:
				_quad(st, left[i + 1] + Vector3(0, lo, 0), right[i + 1] + Vector3(0, lo, 0), right[i + 1] + Vector3(0, hi, 0), left[i + 1] + Vector3(0, hi, 0),
					Vector2.ZERO, Vector2(0.1, 0), Vector2(0.1, 1), Vector2(0, 1), false)
		for sp in spans:
			var z0: float = sp[0]
			var z1: float = sp[1]
			if z1 - z0 < 0.001:
				continue
			var y0 := Vector3(0, z0, 0)
			var y1 := Vector3(0, z1, 0)
			var u0 := along_s[i] / tile
			var u1 := along_s[i + 1] / tile
			for side in [left, right]:
				var p0: Vector3 = side[i]
				var p1: Vector3 = side[i + 1]
				_quad(st, p0 + y0, p1 + y0, p1 + y1, p0 + y1, Vector2(u0, z0 / tile), Vector2(u1, z0 / tile), Vector2(u1, z1 / tile), Vector2(u0, z1 / tile), side == right)
		var up := Vector3(0, height, 0)
		_quad(cap, left[i] + up, left[i + 1] + up, right[i + 1] + up, right[i] + up, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, false)
	var upv := Vector3(0, height, 0)
	for e in [0, pts.size() - 1]:
		_quad(st, left[e], right[e], right[e] + upv, left[e] + upv, Vector2(0, 0), Vector2(THICK, 0), Vector2(THICK, height / tile), Vector2(0, height / tile), e == 0)
	# a square post at each end, a hair wider than the wall, so two walls meeting at a corner close
	# up with no notch, and a lone wall gets a finished end
	for e in [0, pts.size() - 1]:
		var p := pts[e]
		var dv := (pts[1] - pts[0]) if e == 0 else (pts[e] - pts[e - 1])
		dv.y = 0.0
		dv = dv.normalized()
		var nv := Vector3(-dv.z, 0, dv.x)
		var h := THICK * 0.5 + 0.004
		var c4 := [p - dv * h - nv * h, p + dv * h - nv * h, p + dv * h + nv * h, p - dv * h + nv * h]
		for k in 4:
			var q0: Vector3 = c4[k]
			var q1: Vector3 = c4[(k + 1) % 4]
			var mid := (q0 + q1) * 0.5 - p
			_quad_out(st, q0, q1, q1 + upv, q0 + upv, Vector2(0, 0), Vector2(THICK / tile, 0), Vector2(THICK / tile, height / tile), Vector2(0, height / tile), mid)
		var top := Vector3(0, height + 0.004, 0)
		_quad_out(cap, c4[0] + top, c4[1] + top, c4[2] + top, c4[3] + top, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector3.UP)
	st.generate_normals()
	cap.generate_normals()
	var m := st.commit()
	return cap.commit(m)


## Door and window frames, door leaves, glass and sills for every opening.
func _frames_mesh() -> ArrayMesh:
	var trim := SurfaceTool.new()
	trim.begin(Mesh.PRIMITIVE_TRIANGLES)
	trim.set_material(_mat("trim"))
	var door := SurfaceTool.new()
	door.begin(Mesh.PRIMITIVE_TRIANGLES)
	door.set_material(_mat("door"))
	var glass := SurfaceTool.new()
	glass.begin(Mesh.PRIMITIVE_TRIANGLES)
	glass.set_material(_mat("glass"))
	var brass := SurfaceTool.new()
	brass.begin(Mesh.PRIMITIVE_TRIANGLES)
	brass.set_material(_mat("brass"))
	for o in openings:
		var f := frame_at(float(o.at))
		var c: Vector3 = f[0]
		var dir: Vector3 = f[1]
		var nrm: Vector3 = f[2]
		var basis := Basis(dir, Vector3.UP, nrm)
		var w := float(o.width)
		var lo := float(o.sill)
		var hi := lo + float(o.height)
		var fw := 0.06
		var depth := THICK + 0.04
		# casing: two jambs and a head on both faces of the wall
		_obox(trim, c, basis, Vector3(-w * 0.5 - fw * 0.5, lo, 0), Vector3(fw, hi - lo + fw, depth))
		_obox(trim, c, basis, Vector3(w * 0.5 + fw * 0.5, lo, 0), Vector3(fw, hi - lo + fw, depth))
		_obox(trim, c, basis, Vector3(0, hi, 0), Vector3(w + fw * 2, fw, depth))
		if String(o.kind) == "door":
			_obox(door, c, basis, Vector3(0, lo, -0.02), Vector3(w - 0.02, hi - lo - 0.01, 0.04))
			for k in 2:
				for j in 2:
					_obox(door, c, basis, Vector3(-w * 0.22 + j * w * 0.44, lo + 0.25 + k * (hi - lo) * 0.45, -0.045), Vector3(w * 0.32, (hi - lo) * 0.35, 0.012))
			_obox(brass, c, basis, Vector3(w * 0.38, lo + 1.0, -0.06), Vector3(0.05, 0.05, 0.05))
			_obox(brass, c, basis, Vector3(w * 0.38, lo + 1.0, 0.02), Vector3(0.05, 0.05, 0.05))
		else:
			_obox(trim, c, basis, Vector3(0, lo - 0.03, 0.02), Vector3(w + 0.16, 0.04, depth + 0.08))
			_obox(trim, c, basis, Vector3(0, lo, 0), Vector3(0.04, hi - lo, 0.05))
			_obox(trim, c, basis, Vector3(0, (lo + hi) * 0.5, 0), Vector3(w, 0.04, 0.05))
			_obox(glass, c, basis, Vector3(0, lo, 0), Vector3(w, hi - lo, 0.01))
	for t in [trim, door, glass, brass]:
		t.generate_normals()
	var m := trim.commit()
	m = door.commit(m)
	m = glass.commit(m)
	return brass.commit(m)


## A box in the wall's frame: x along the wall, y up from the floor (bottom at y), z out of the wall.
static func _obox(st: SurfaceTool, c: Vector3, basis: Basis, off: Vector3, size: Vector3) -> void:
	var lo := Vector3(off.x - size.x * 0.5, off.y, off.z - size.z * 0.5)
	var hi := Vector3(off.x + size.x * 0.5, off.y + size.y, off.z + size.z * 0.5)
	var corners := [Vector3(lo.x, lo.y, lo.z), Vector3(hi.x, lo.y, lo.z), Vector3(hi.x, lo.y, hi.z), Vector3(lo.x, lo.y, hi.z),
		Vector3(lo.x, hi.y, lo.z), Vector3(hi.x, hi.y, lo.z), Vector3(hi.x, hi.y, hi.z), Vector3(lo.x, hi.y, hi.z)]
	var w := []
	for p in corners:
		var q: Vector3 = p
		w.append(c + basis.x * q.x + Vector3(0, q.y, 0) + basis.z * q.z)
	for fc in [[4, 5, 6, 7], [3, 2, 1, 0], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]:
		_quad(st, w[fc[0]], w[fc[1]], w[fc[2]], w[fc[3]], Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1), true)


func _roof_mesh() -> ArrayMesh:
	var lo := Vector3(minf(a.x, b.x), 0, minf(a.z, b.z))
	var hi := Vector3(maxf(a.x, b.x), 0, maxf(a.z, b.z))
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(_mat("roof"))
	_box(st, Vector3(lo.x, height - 0.2, lo.z), Vector3(hi.x, height, hi.z))
	var pp := SurfaceTool.new()
	pp.begin(Mesh.PRIMITIVE_TRIANGLES)
	pp.set_material(_mat("parapet"))
	var t := 0.12
	var h1 := height + 0.18
	_box(pp, Vector3(lo.x - 0.02, height - 0.22, lo.z - 0.02), Vector3(hi.x + 0.02, height - 0.18, hi.z + 0.02))
	_box(pp, Vector3(lo.x, height, lo.z), Vector3(hi.x, h1, lo.z + t))
	_box(pp, Vector3(lo.x, height, hi.z - t), Vector3(hi.x, h1, hi.z))
	_box(pp, Vector3(lo.x, height, lo.z), Vector3(lo.x + t, h1, hi.z))
	_box(pp, Vector3(hi.x - t, height, lo.z), Vector3(hi.x, h1, hi.z))
	st.generate_normals()
	pp.generate_normals()
	return pp.commit(st.commit())


static func _quad(st: SurfaceTool, p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, u0: Vector2, u1: Vector2, u2: Vector2, u3: Vector2, flip: bool) -> void:
	var tri := [[p0, u0], [p1, u1], [p2, u2], [p0, u0], [p2, u2], [p3, u3]]
	if flip:
		tri = [[p0, u0], [p2, u2], [p1, u1], [p0, u0], [p3, u3], [p2, u2]]
	for v in tri:
		st.set_uv(v[1])
		st.add_vertex(v[0])


## A quad that faces `out`.
static func _quad_out(st: SurfaceTool, p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, u0: Vector2, u1: Vector2, u2: Vector2, u3: Vector2, out: Vector3) -> void:
	_quad(st, p0, p1, p2, p3, u0, u1, u2, u3, (p1 - p0).cross(p2 - p0).dot(out) > 0.0)


static func _box(st: SurfaceTool, lo: Vector3, hi: Vector3) -> void:
	var c := [Vector3(lo.x, lo.y, lo.z), Vector3(hi.x, lo.y, lo.z), Vector3(hi.x, lo.y, hi.z), Vector3(lo.x, lo.y, hi.z),
		Vector3(lo.x, hi.y, lo.z), Vector3(hi.x, hi.y, lo.z), Vector3(hi.x, hi.y, hi.z), Vector3(lo.x, hi.y, hi.z)]
	var faces := [[4, 5, 6, 7], [3, 2, 1, 0], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
	for f in faces:
		_quad(st, c[f[0]], c[f[1]], c[f[2]], c[f[3]], Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1), true)


func _make_body() -> void:
	if body:
		body.queue_free()
	body = StaticBody3D.new()
	var cs := CollisionShape3D.new()
	var sh := ConcavePolygonShape3D.new()
	sh.set_faces(mesh_node.mesh.get_faces())
	sh.backface_collision = true
	cs.shape = sh
	body.add_child(cs)
	add_child(body)


## Floor boxes [x0, z0, x1, z1] that Juniper must walk around.
func footprints() -> Array:
	var out := []
	if kind != "wall":
		return out
	var pts := path(maxi(2, int(a.distance_to(b) / 0.3)))
	var run := 0.0
	for i in pts.size() - 1:
		var p := pts[i]
		var q := pts[i + 1]
		var seg := p.distance_to(q)
		var h := _hole_at(run + seg * 0.5)
		run += seg
		if not h.is_empty() and String(h.kind) == "door":
			continue  # she can walk through a door
		out.append([minf(p.x, q.x) - THICK, minf(p.z, q.z) - THICK, maxf(p.x, q.x) + THICK, maxf(p.z, q.z) + THICK])
	return out


func aabb() -> AABB:
	return mesh_node.mesh.get_aabb() if mesh_node and mesh_node.mesh else AABB()
