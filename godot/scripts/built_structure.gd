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
var mesh_node: MeshInstance3D
var body: StaticBody3D

static var _mats := {}


func _init(k := "wall") -> void:
	kind = k


func _ready() -> void:
	mesh_node = MeshInstance3D.new()
	add_child(mesh_node)
	rebuild()


func to_dict() -> Dictionary:
	return {"kind": kind, "style": style, "a": [a.x, a.z], "b": [b.x, b.z], "bend": bend, "height": height}


static func from_dict(d: Dictionary) -> BuiltStructure:
	var s := BuiltStructure.new(String(d.kind))
	s.style = String(d.get("style", "plaster"))
	s.a = Vector3(d.a[0], 0, d.a[1])
	s.b = Vector3(d.b[0], 0, d.b[1])
	s.bend = float(d.get("bend", 0.0))
	s.height = float(d.get("height", 2.8))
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
		"parapet":
			m.albedo_color = Color("efeae2")
	_mats[name] = m
	return m


func _wall_mesh() -> ArrayMesh:
	var pts := path()
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_material(_mat(style))
	var cap := SurfaceTool.new()
	cap.begin(Mesh.PRIMITIVE_TRIANGLES)
	cap.set_material(_mat("cap"))
	var left := PackedVector3Array()
	var right := PackedVector3Array()
	var along := PackedFloat32Array()
	var s := 0.0
	for i in pts.size():
		var t: Vector3
		if i == 0:
			t = pts[1] - pts[0]
		elif i == pts.size() - 1:
			t = pts[i] - pts[i - 1]
		else:
			t = pts[i + 1] - pts[i - 1]
		var n := Vector3(-t.z, 0, t.x).normalized()
		left.append(pts[i] + n * THICK * 0.5)
		right.append(pts[i] - n * THICK * 0.5)
		if i > 0:
			s += pts[i].distance_to(pts[i - 1])
		along.append(s)
	var up := Vector3(0, height, 0)
	var tile := 1.2
	for i in pts.size() - 1:
		for side in [left, right]:
			var p0: Vector3 = side[i]
			var p1: Vector3 = side[i + 1]
			var u0 := along[i] / tile
			var u1 := along[i + 1] / tile
			_quad(st, p0, p1, p1 + up, p0 + up, Vector2(u0, 0), Vector2(u1, 0), Vector2(u1, height / tile), Vector2(u0, height / tile), side == right)
		_quad(cap, left[i] + up, left[i + 1] + up, right[i + 1] + up, right[i] + up, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO, false)
	for e in [0, pts.size() - 1]:
		_quad(st, left[e], right[e], right[e] + up, left[e] + up, Vector2(0, 0), Vector2(THICK, 0), Vector2(THICK, height / tile), Vector2(0, height / tile), e == 0)
	st.generate_normals()
	cap.generate_normals()
	var m := st.commit()
	return cap.commit(m)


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
	for i in pts.size() - 1:
		var p := pts[i]
		var q := pts[i + 1]
		out.append([minf(p.x, q.x) - THICK, minf(p.z, q.z) - THICK, maxf(p.x, q.x) + THICK, maxf(p.z, q.z) + THICK])
	return out


func aabb() -> AABB:
	return mesh_node.mesh.get_aabb() if mesh_node and mesh_node.mesh else AABB()
