class_name ModelKit
extends RefCounted
## Our own little modelling kit. Furniture, windows and blocks are built from
## soft rounded boxes, turned (lathe) shapes and rings, then given a gentle
## baked shadow in the corners (ambient occlusion) so they look solid and
## grounded instead of flat. No ready-made engine shapes.
##
## Each part goes on a material key (for example "paint:#a9bca0" or "chrome");
## commit() turns the lot into one ArrayMesh with one surface per key.

## Everything added is moved by this, so a whole sub-assembly can be placed.
var xform := Transform3D.IDENTITY
## Darken surfaces that face down towards the floor (furniture stands on it).
var ground := true
## How far a corner looks for nearby parts when baking shade, in metres.
var reach := 0.22
## Set false for a quick build with no baked shade.
var bake := true

var _parts: Dictionary = {}
## [AABB, owner shape id, casts shade]
var _shapes: Array = []
var _shape_vertex: Array = [] # per shape: [key, first vertex, last vertex]


func _part(key: String) -> Dictionary:
	if not _parts.has(key):
		_parts[key] = {
			"v": PackedVector3Array(), "n": PackedVector3Array(),
			"i": PackedInt32Array(), "shape": PackedInt32Array(),
		}
	return _parts[key]


func _begin_shape(key: String, bounds: AABB, casts: bool) -> int:
	var id := _shapes.size()
	_shapes.append([xform * bounds, casts])
	_shape_vertex.append([key, _part(key)["v"].size()])
	return id


func _add_vertex(p: Dictionary, pos: Vector3, n: Vector3, shape: int) -> int:
	p["v"].append(xform * pos)
	p["n"].append((xform.basis * n).normalized())
	p["shape"].append(shape)
	return p["v"].size() - 1


## Adds a triangle facing the way its vertex normals point.
func _tri(p: Dictionary, a: int, b: int, c: int) -> void:
	var v: PackedVector3Array = p["v"]
	var face := (v[b] - v[a]).cross(v[c] - v[a])
	if face.length_squared() < 1e-14:
		return
	var avg: Vector3 = p["n"][a] + p["n"][b] + p["n"][c]
	if face.dot(avg) > 0.0:
		p["i"].append_array([a, c, b])
	else:
		p["i"].append_array([a, b, c])


# ----------------------------------------------------------------- shapes

## A box with rounded edges and corners. Normals curve smoothly round the
## edges, so they catch a soft line of light. `joined` is a mask of sides that
## touch a neighbouring block (bit 0 -X, 1 +X, 2 -Y, 3 +Y, 4 -Z, 5 +Z): edges
## along those sides stay square so neighbours join seamlessly, and the face
## itself is left out because nobody can see it.
## joined: sides that touch another full block (squared off and not drawn).
## flat: sides that touch some other piece (squared off but still drawn), so
## no rounded groove or slit opens up where two pieces meet.
func box(key: String, size: Vector3, center: Vector3, radius := 0.02, segments := -1, casts := true, joined := 0, flat := 0) -> void:
	var h := size * 0.5
	var r := clampf(radius, 0.0, minf(h.x, minf(h.y, h.z)) - 0.0005)
	r = maxf(r, 0.0)
	if segments < 0:
		segments = 0 if r <= 0.0 else (2 if r < 0.012 else 3)
	var lo := -h + Vector3.ONE * r
	var hi := h - Vector3.ONE * r
	var square := joined | flat
	for a in 3:
		if square & (1 << (a * 2)):
			lo[a] = -h[a]
		if square & (1 << (a * 2 + 1)):
			hi[a] = h[a]
	var shape := _begin_shape(key, AABB(center - h, size), casts)
	var p := _part(key)
	var axes := [Vector3.RIGHT, Vector3.UP, Vector3.BACK]
	for a in 3:
		var ua := (a + 1) % 3
		var va := (a + 2) % 3
		var us := _coords(h[ua], lo[ua], hi[ua], r, segments)
		var vs := _coords(h[va], lo[va], hi[va], r, segments)
		for si in 2:
			if joined & (1 << (a * 2 + si)):
				continue
			var s := -1.0 if si == 0 else 1.0
			var first := p["v"].size() as int
			for j in vs.size():
				for i in us.size():
					var q := Vector3.ZERO
					q[a] = h[a] * s
					q[ua] = us[i]
					q[va] = vs[j]
					var clamped := q.clamp(lo, hi)
					var d := q - clamped
					var n: Vector3 = axes[a] * s
					var pos := q
					if r > 0.0 and d.length_squared() > 1e-12:
						n = d.normalized()
						pos = clamped + n * r
					_add_vertex(p, center + pos, n, shape)
			var w := us.size()
			for j in vs.size() - 1:
				for i in w - 1:
					var i00 := first + j * w + i
					_tri(p, i00, i00 + 1, i00 + w + 1)
					_tri(p, i00, i00 + w + 1, i00 + w)
	_shape_vertex[shape].append(p["v"].size())


static func _coords(h: float, lo: float, hi: float, r: float, segments: int) -> PackedFloat32Array:
	var out := PackedFloat32Array()
	if r <= 0.0 or segments == 0:
		out.append_array([-h, h])
		return out
	if lo <= -h + 1e-6:
		out.append(-h)
	else:
		for j in segments + 1:
			out.append(lo - r * cos(PI * 0.5 * j / segments))
	if hi >= h - 1e-6:
		out.append(h)
	else:
		for j in range(segments, -1, -1):
			out.append(hi + r * cos(PI * 0.5 * j / segments))
	return out


## A turned shape around the line from a to b. profile holds Vector2(radius,
## distance along the line) points from a to b; normals follow the outline.
func lathe(key: String, a: Vector3, b: Vector3, profile: PackedVector2Array, sides := 20, casts := false) -> void:
	var axis := (b - a).normalized()
	var length := a.distance_to(b)
	var side := axis.cross(Vector3.UP if absf(axis.y) < 0.9 else Vector3.RIGHT).normalized()
	var up := side.cross(axis).normalized()
	var max_r := 0.0
	for pt in profile:
		max_r = maxf(max_r, pt.x)
	var bounds := AABB(a, Vector3.ZERO).expand(b)
	bounds = bounds.grow(max_r)
	var shape := _begin_shape(key, bounds, casts)
	var p := _part(key)
	# Profile normals (in profile space: x = outward, y = along the axis).
	var pn := PackedVector2Array()
	for i in profile.size():
		var t := Vector2.ZERO
		if i > 0:
			t += (profile[i] - profile[i - 1]).normalized()
		if i < profile.size() - 1:
			t += (profile[i + 1] - profile[i]).normalized()
		t = t.normalized()
		pn.append(Vector2(t.y, -t.x))
	var first := p["v"].size() as int
	for i in profile.size():
		for s in sides + 1:
			var ang := TAU * s / sides
			var radial := side * cos(ang) + up * sin(ang)
			var pos := a + axis * profile[i].y + radial * profile[i].x
			var n := radial * pn[i].x + axis * pn[i].y
			if n.length_squared() < 1e-8:
				n = axis
			_add_vertex(p, pos, n, shape)
	var w := sides + 1
	for i in profile.size() - 1:
		for s in sides:
			var i00 := first + i * w + s
			_tri(p, i00, i00 + 1, i00 + w + 1)
			_tri(p, i00, i00 + w + 1, i00 + w)
	_shape_vertex[shape].append(p["v"].size())
	if length <= 0.0:
		return


## A rod with softly rounded ends, from a to b.
func rod(key: String, a: Vector3, b: Vector3, radius: float, sides := 16, casts := false) -> void:
	var length := a.distance_to(b)
	var rr := minf(radius * 0.6, length * 0.5)
	var prof := PackedVector2Array([Vector2(0, 0)])
	for j in range(1, 5):
		var t := PI * 0.5 * j / 4.0
		prof.append(Vector2(radius - rr + rr * sin(t), rr - rr * cos(t)))
	for j in range(0, 4):
		var t := PI * 0.5 * j / 4.0
		prof.append(Vector2(radius - rr + rr * cos(t), length - rr + rr * sin(t)))
	prof.append(Vector2(0, length))
	lathe(key, a, b, prof, sides, casts)


## A ring (torus) lying flat around `axis`.
func ring(key: String, center: Vector3, axis: Vector3, big: float, small: float, sides := 28, around := 10) -> void:
	axis = axis.normalized()
	var side := axis.cross(Vector3.UP if absf(axis.y) < 0.9 else Vector3.RIGHT).normalized()
	var up := side.cross(axis).normalized()
	var shape := _begin_shape(key, AABB(center, Vector3.ZERO).grow(big + small), false)
	var p := _part(key)
	var first := p["v"].size() as int
	for i in sides + 1:
		var a := TAU * i / sides
		var radial := side * cos(a) + up * sin(a)
		for j in around + 1:
			var b := TAU * j / around
			var n := radial * cos(b) + axis * sin(b)
			_add_vertex(p, center + radial * big + n * small, n, shape)
	var w := around + 1
	for i in sides:
		for j in around:
			var i00 := first + i * w + j
			_tri(p, i00, i00 + 1, i00 + w + 1)
			_tri(p, i00, i00 + w + 1, i00 + w)
	_shape_vertex[shape].append(p["v"].size())


# ----------------------------------------------------------------- output

## Builds the mesh. resolve(key) gives each surface its material.
func commit(resolve: Callable) -> ArrayMesh:
	var shade := _bake_shade() if bake else {}
	var mesh := ArrayMesh.new()
	var keys: Array = _parts.keys()
	# Opaque parts first, see-through glass last.
	keys.sort_custom(func(x: String, y: String) -> bool: return not x.begins_with("glass") and y.begins_with("glass"))
	for key: String in keys:
		var p: Dictionary = _parts[key]
		if (p["i"] as PackedInt32Array).is_empty():
			continue
		var colors := PackedColorArray()
		var ao: PackedFloat32Array = shade.get(key, PackedFloat32Array())
		colors.resize(p["v"].size())
		for i in colors.size():
			var v := ao[i] if i < ao.size() else 1.0
			colors[i] = Color(v, v, v)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = p["v"]
		arrays[Mesh.ARRAY_NORMAL] = p["n"]
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = p["i"]
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(mesh.get_surface_count() - 1, resolve.call(key))
	return mesh


static var _dirs: PackedVector3Array = PackedVector3Array()


static func _sphere_dirs() -> PackedVector3Array:
	if _dirs.is_empty():
		var n := 40
		for i in n:
			var y := 1.0 - (i + 0.5) / n * 2.0
			var rad := sqrt(1.0 - y * y)
			var a := i * 2.399963
			_dirs.append(Vector3(cos(a) * rad, y, sin(a) * rad))
	return _dirs


## Soft shade in corners and under overhangs: from each corner of the model,
## look out in a spread of directions and see how many run into other parts.
func _bake_shade() -> Dictionary:
	var out := {}
	var dirs := _sphere_dirs()
	for key: String in _parts:
		var p: Dictionary = _parts[key]
		var ao := PackedFloat32Array()
		ao.resize(p["v"].size())
		ao.fill(1.0)
		out[key] = ao
		if key.begins_with("glass"):
			continue
	# Shape by shape, so each only checks the parts close to it.
	for id in _shape_vertex.size():
		var info: Array = _shape_vertex[id]
		var key: String = info[0]
		if key.begins_with("glass"):
			continue
		var p: Dictionary = _parts[key]
		var near: Array[AABB] = []
		var zone: AABB = (_shapes[id][0] as AABB).grow(reach)
		for other in _shapes.size():
			if other == id or not _shapes[other][1]:
				continue
			var b: AABB = _shapes[other][0]
			if b.intersects(zone):
				near.append(b)
		if near.is_empty() and not ground:
			continue
		var ao: PackedFloat32Array = out[key]
		var verts: PackedVector3Array = p["v"]
		var norms: PackedVector3Array = p["n"]
		for vi in range(info[1], info[2]):
			var pos := verts[vi]
			var n := norms[vi]
			var start := pos + n * 0.003
			var total := 0.0
			var hit := 0.0
			for d in dirs:
				var w := n.dot(d)
				if w <= 0.05:
					continue
				total += w
				var end := start + d * reach
				if ground and end.y < 0.0:
					# The floor: closer means darker.
					var t := start.y / maxf(start.y - end.y, 1e-4)
					hit += w * (1.0 - t * 0.6)
					continue
				for b in near:
					# Parts that overlap this one count as the same piece.
					if b.has_point(start):
						continue
					if b.intersects_segment(start, end):
						hit += w
						break
			if total > 0.0:
				ao[vi] = clampf(1.0 - hit / total * 0.85, 0.25, 1.0)
	return out
