class_name Plants
extends RefCounted
## Small plants that grow on grass blocks: short and tall grass, and short and
## tall flowers in many colours. Each one fills one block space, like
## Minecraft's, can be broken with a hit and picked up, and placed again on
## grass or dirt. All drawn from our own shapes (no textures), swaying in the
## breeze and leaning away when you walk through.
##
## Colour travels in the mesh as UV2 = (red, green) and UV.x = blue, with
## UV.y = how far up the plant a point is (0 at the root, 1 at the top), which
## is how much it bends. See shaders/plant.gdshader.

const GRASS := ["short_grass", "tall_grass"]
const SHORT_FLOWERS := ["daisy", "buttercup", "poppy", "cornflower", "pink_tulip", "orange_tulip"]
const TALL_FLOWERS := ["lavender", "lupine", "foxglove", "sunflower"]

const NAMES := {
	"short_grass": "Short grass",
	"tall_grass": "Tall grass",
	"daisy": "Daisy",
	"buttercup": "Buttercup",
	"poppy": "Poppy",
	"cornflower": "Cornflower",
	"pink_tulip": "Pink tulip",
	"orange_tulip": "Orange tulip",
	"lavender": "Lavender",
	"lupine": "Lupine",
	"foxglove": "Foxglove",
	"sunflower": "Sunflower",
}

## How tall each plant stands, in blocks (for aiming at it).
const HEIGHT := {
	"short_grass": 0.45, "tall_grass": 1.3,
	"daisy": 0.4, "buttercup": 0.38, "poppy": 0.45, "cornflower": 0.45,
	"pink_tulip": 0.5, "orange_tulip": 0.5,
	"lavender": 0.8, "lupine": 1.0, "foxglove": 1.25, "sunflower": 1.75,
}

## Plants whose picture stands taller than a block.
const TWO_TALL := ["tall_grass", "sunflower", "foxglove", "lupine"]

## Saplings: one for every kind of tree, with its leaf colour and shape.
## Planted in survival they grow into a tree after a few minutes; in creative
## one tap plants the full-grown tree.
const SAPLINGS := {
	"oak": [Color(0.34, 0.55, 0.22), "broad"],
	"apple_tree": [Color(0.4, 0.6, 0.24), "broad"],
	"birch": [Color(0.55, 0.72, 0.3), "broad"],
	"maple": [Color(0.86, 0.4, 0.2), "broad"],
	"cherry": [Color(0.96, 0.66, 0.78), "broad"],
	"willow": [Color(0.5, 0.68, 0.32), "droop"],
	"pine": [Color(0.22, 0.42, 0.25), "cone"],
	"spruce": [Color(0.16, 0.34, 0.26), "cone"],
	"palm": [Color(0.42, 0.64, 0.26), "palm"],
}
const SAPLING_NAMES := {
	"oak": "Oak", "apple_tree": "Apple tree", "birch": "Birch", "maple": "Maple", "cherry": "Cherry",
	"willow": "Willow", "pine": "Pine", "spruce": "Spruce", "palm": "Palm",
}
const BARK := Color(0.42, 0.3, 0.2)

const STEM := Color(0.36, 0.56, 0.24)
const LEAF := Color(0.42, 0.64, 0.28)

static var _meshes: Dictionary = {}
static var _material: ShaderMaterial


static func all() -> Array:
	var out: Array = GRASS + SHORT_FLOWERS + TALL_FLOWERS
	for species: String in SAPLINGS:
		out.append(species + "_sapling")
	return out


static func is_plant(id: String) -> bool:
	return NAMES.has(id) or sapling_species(id) != ""


static func display_name(id: String) -> String:
	var species := sapling_species(id)
	return SAPLING_NAMES[species] + " sapling" if species != "" else NAMES.get(id, id)


## "oak" for "oak_sapling", "" for anything that isn't a sapling.
static func sapling_species(id: String) -> String:
	if not id.ends_with("_sapling"):
		return ""
	var species := id.trim_suffix("_sapling")
	return species if SAPLINGS.has(species) else ""


static func height(id: String) -> float:
	return 0.75 if sapling_species(id) != "" else HEIGHT.get(id, 0.5)


static func material() -> ShaderMaterial:
	if _material == null:
		_material = ShaderMaterial.new()
		_material.shader = load("res://shaders/plant.gdshader")
	return _material


static func mesh(id: String) -> ArrayMesh:
	if _meshes.has(id):
		return _meshes[id]
	if ResourceLoader.exists("res://textures/plant_%s.png" % id):
		_meshes[id] = _sprite_mesh(id)
		return _meshes[id]
	_meshes[id] = model_mesh(id)
	return _meshes[id]


## The plant as our own little 3D model: blades, petals and stems. The game
## shows it as two crossed pictures baked from this model
## (tools/bake_plant_sprites.gd), which keeps the cute look and matches the
## blocky world.
static func model_mesh(id: String) -> ArrayMesh:
	var b := _Builder.new()
	b.rng.seed = hash(id)
	match id:
		"short_grass":
			_tuft(b, 20, 0.18, 0.42, 0.03, 0.048, 0.25)
		"tall_grass":
			_tuft(b, 16, 0.65, 1.28, 0.04, 0.07, 0.28)
			_tuft(b, 10, 0.22, 0.45, 0.03, 0.05, 0.22)
		"daisy":
			_cluster(b, 3, 0.3, func(top: Vector3, s: float) -> void:
				_disc(b, top, 0.075 * s, 12, Color(0.98, 0.97, 0.93), 0.3, Color(1.0, 0.82, 0.25), 0.028 * s))
		"buttercup":
			_cluster(b, 4, 0.27, func(top: Vector3, s: float) -> void:
				_cup(b, top, 0.05 * s, 5, 0.6, Color(1.0, 0.86, 0.2)))
		"poppy":
			_cluster(b, 2, 0.38, func(top: Vector3, s: float) -> void:
				_cup(b, top, 0.085 * s, 4, 0.35, Color(0.9, 0.2, 0.17))
				_disc(b, top + Vector3.UP * 0.012, 0.0, 0, Color.BLACK, 0.0, Color(0.18, 0.14, 0.12), 0.022 * s))
		"cornflower":
			_cluster(b, 3, 0.36, func(top: Vector3, s: float) -> void:
				_disc(b, top, 0.06 * s, 9, Color(0.32, 0.5, 0.95), 0.55, Color(0.25, 0.3, 0.7), 0.02 * s))
		"pink_tulip":
			_cluster(b, 3, 0.42, func(top: Vector3, s: float) -> void:
				_cup(b, top, 0.055 * s, 6, 1.35, Color(0.98, 0.58, 0.7)), true)
		"orange_tulip":
			_cluster(b, 3, 0.42, func(top: Vector3, s: float) -> void:
				_cup(b, top, 0.055 * s, 6, 1.35, Color(1.0, 0.56, 0.22)), true)
		"lavender":
			_cluster(b, 6, 0.72, func(top: Vector3, s: float) -> void:
				_spike(b, top, 0.24 * s, 0.03, 8, Color(0.62, 0.5, 0.86)))
		"lupine":
			_cluster(b, 3, 0.92, func(top: Vector3, s: float) -> void:
				_spike(b, top, 0.36 * s, 0.05, 12, Color(0.52, 0.44, 0.92)), true)
		"foxglove":
			_cluster(b, 2, 1.15, func(top: Vector3, s: float) -> void:
				_bells(b, top, 0.45 * s, 8, Color(0.92, 0.5, 0.74)), true)
		"sunflower":
			_sunflower(b)
		_:
			if sapling_species(id) != "":
				_sapling(b, sapling_species(id))
	return b.commit(material())


## How tall a plant's picture stands, in blocks.
static func sprite_height(id: String) -> float:
	return 1.8 if id in TWO_TALL else 1.0


## Two crossed pictures through the middle of the block, corner to corner,
## like Minecraft's grass and flowers.
static func _sprite_mesh(id: String) -> ArrayMesh:
	var tall := sprite_height(id)
	var half := 0.45
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var indices := PackedInt32Array()
	for diag: Vector3 in [Vector3(1, 0, 1), Vector3(1, 0, -1)]:
		var a := -diag * half
		var b := diag * half
		var n := diag.cross(Vector3.UP).normalized()
		var first := verts.size()
		verts.append_array([a + Vector3.UP * tall, b + Vector3.UP * tall, b, a])
		uvs.append_array([Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)])
		for i in 4:
			normals.append(n)
		indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/plant_sprite.gdshader")
	mat.set_shader_parameter("sprite", load("res://textures/plant_%s.png" % id))
	mat.set_shader_parameter("tall", tall)
	m.surface_set_material(0, mat)
	return m


# ----------------------------------------------------------------- shapes

## A young tree: a thin bark stem with a few leaves in its tree's colour and
## shape (round tufts, drooping willow strands, a little fir, palm fronds).
static func _sapling(b: _Builder, species: String) -> void:
	var leaf: Color = SAPLINGS[species][0]
	var style: String = SAPLINGS[species][1]
	var top := 0.5 if style != "palm" else 0.42
	for across: Vector3 in [Vector3.RIGHT, Vector3.BACK]:
		b.quad(-across * 0.018, across * 0.018, Vector3.UP * top + across * 0.01, Vector3.UP * top - across * 0.01,
			BARK.darkened(0.2), BARK, 0.12)
	match style:
		"cone":
			# Three tiers of needles, wide at the bottom.
			for t in 3:
				var y := 0.22 + t * 0.17
				var r := 0.24 - t * 0.065
				for i in 5:
					var a := i * TAU / 5.0 + t * 0.6
					var dir := Vector3(cos(a), -0.35, sin(a)).normalized()
					_leaf_card(b, Vector3.UP * y, dir, r, r * 0.42, leaf.darkened(0.08 * (2 - t)), 0.5 + t * 0.2)
			_leaf_card(b, Vector3.UP * 0.62, Vector3.UP, 0.12, 0.05, leaf.lightened(0.1), 1.0)
		"palm":
			for i in 6:
				var a := i * TAU / 6.0
				var dir := Vector3(cos(a), 0.25, sin(a)).normalized()
				_leaf_card(b, Vector3.UP * top, dir, 0.34, 0.08, leaf, 1.0)
		"droop":
			for i in 7:
				var a := i * TAU / 7.0
				var dir := Vector3(cos(a), -0.8, sin(a)).normalized()
				_leaf_card(b, Vector3.UP * (top + 0.04), dir, 0.36, 0.05, leaf, 1.0)
			_leaf_card(b, Vector3.UP * top, Vector3.UP, 0.12, 0.08, leaf.lightened(0.08), 1.0)
		_:
			# Round tufts of leaves along the top half of the stem.
			for i in 9:
				var a := i * 2.4
				var y := 0.28 + (i % 3) * 0.09
				var dir := Vector3(cos(a), 0.55 - (i % 3) * 0.2, sin(a)).normalized()
				_leaf_card(b, Vector3.UP * y, dir, 0.17, 0.085, leaf.darkened(0.06 * (i % 2)), 0.6 + y)


static func _leaf_card(b: _Builder, root: Vector3, dir: Vector3, length: float, w: float, c: Color, bend: float) -> void:
	var side := dir.cross(Vector3.UP if absf(dir.y) < 0.95 else Vector3.RIGHT).normalized() * w
	var mid := root + dir * length * 0.5
	var tip := root + dir * length
	b.quad(root, mid + side, tip, mid - side, c.darkened(0.12), c.lightened(0.08), bend * 0.3)


## A tuft of curved blades leaning out from the middle.
static func _tuft(b: _Builder, blades: int, h_lo: float, h_hi: float, w_lo: float, w_hi: float, spread: float) -> void:
	for i in blades:
		var a := b.rng.randf() * TAU
		var r := sqrt(b.rng.randf()) * spread
		var root := Vector3(cos(a) * r, 0.0, sin(a) * r)
		var lean_dir := Vector3(cos(a), 0.0, sin(a))
		if r < 0.02:
			lean_dir = Vector3(cos(a + 1.0), 0.0, sin(a + 1.0))
		var h := b.rng.randf_range(h_lo, h_hi)
		var shade := b.rng.randf_range(0.85, 1.1)
		b.blade(root, h, b.rng.randf_range(w_lo, w_hi), lean_dir * b.rng.randf_range(0.05, 0.12 + h * 0.15),
			b.rng.randf() * TAU, Color(0.42, 0.6, 0.3) * shade, Color(0.62, 0.79, 0.44) * shade, h / 1.3)


## Several stems of one flower, each topped by `head`. Leafy at the base.
static func _cluster(b: _Builder, stems: int, h: float, head: Callable, leaves := false) -> void:
	for i in stems:
		var a := i * TAU / stems + b.rng.randf_range(-0.4, 0.4)
		var r := 0.0 if stems == 1 else b.rng.randf_range(0.06, 0.18)
		var root := Vector3(cos(a) * r, 0.0, sin(a) * r)
		var s := b.rng.randf_range(0.85, 1.15)
		var top := root + Vector3(b.rng.randf_range(-0.04, 0.04), h * s, b.rng.randf_range(-0.04, 0.04))
		b.stem(root, top, 0.012, h * s / 1.75)
		head.call(top, s)
		if leaves:
			for k in 2:
				var la := a + k * PI + b.rng.randf_range(-0.5, 0.5)
				b.leaf(root + Vector3.UP * 0.02, Vector3(cos(la), 0.9, sin(la)).normalized(), 0.16 * s, 0.035, 0.1)
	# A few low leaves so the flowers sit in a little bit of green.
	_tuft(b, 6, 0.08, 0.18, 0.025, 0.04, 0.18)


## A flat flower face: petals around a centre, tipped up by `tilt`.
static func _disc(b: _Builder, centre: Vector3, radius: float, petals: int, petal_col: Color, tilt: float, middle: Color, middle_r: float) -> void:
	var bend := centre.y / 1.75
	for i in petals:
		var a := i * TAU / maxi(petals, 1) + b.rng.randf_range(-0.1, 0.1)
		var out := Vector3(cos(a), tilt, sin(a)).normalized()
		var side := Vector3(-sin(a), 0.0, cos(a))
		var w := radius * 0.42
		b.quad(centre - side * w * 0.3, centre + side * w * 0.3,
			centre + out * radius + side * w * 0.5, centre + out * radius - side * w * 0.5, petal_col, petal_col.lightened(0.12), bend)
	if middle_r > 0.0:
		b.fan(centre + Vector3.UP * 0.006, middle_r, 8, middle, bend)


## A cup of petals opening upward (tulips, buttercups, poppies).
static func _cup(b: _Builder, base: Vector3, radius: float, petals: int, depth: float, col: Color) -> void:
	var bend := base.y / 1.75
	for i in petals:
		var a := i * TAU / petals
		var out := Vector3(cos(a), depth, sin(a)).normalized()
		var side := Vector3(-sin(a), 0.0, cos(a))
		var tip := base + out * radius * (1.0 + depth * 0.6)
		b.quad(base - side * radius * 0.25, base + side * radius * 0.25,
			tip + side * radius * 0.55, tip - side * radius * 0.55, col.darkened(0.15), col.lightened(0.1), bend)


## A spike of little blossoms climbing the top of the stem (lavender, lupine).
static func _spike(b: _Builder, top: Vector3, length: float, size: float, count: int, col: Color) -> void:
	for i in count:
		var t := float(i) / count
		var at := top - Vector3.UP * length * (1.0 - t)
		var s := size * lerpf(1.0, 0.45, t)
		var a := i * 2.4
		var out := Vector3(cos(a), 0.3, sin(a)).normalized()
		b.cross(at + out * s * 0.6, s, col.darkened(0.1 * (1.0 - t)), at.y / 1.75)
	b.stem(top - Vector3.UP * length, top, 0.008, top.y / 1.75)


## Bells hanging down one side of a tall stem (foxglove).
static func _bells(b: _Builder, top: Vector3, length: float, count: int, col: Color) -> void:
	for i in count:
		var t := float(i) / count
		var at := top - Vector3.UP * length * (1.0 - t)
		var a := i * 1.1
		var out := Vector3(cos(a), 0.0, sin(a))
		var s := lerpf(0.05, 0.028, t)
		var mouth := at + out * 0.03 - Vector3.UP * s * 1.2
		b.cone(at + out * 0.025, mouth, s, 6, col.darkened(0.1), col.lightened(0.15), at.y / 1.75)


static func _sunflower(b: _Builder) -> void:
	var top := Vector3(0.03, 1.6, 0.0)
	b.stem(Vector3.ZERO, top, 0.025, 1.0)
	for k in 4:
		var y := 0.35 + k * 0.28
		var a := k * 2.2
		b.leaf(Vector3(0, y, 0), Vector3(cos(a), 0.35, sin(a)).normalized(), 0.26, 0.09, y / 1.75)
	# The head faces out and a little up, like it's following the sun.
	var face := Vector3(0.0, 0.45, -1.0).normalized()
	var right := face.cross(Vector3.UP).normalized()
	var up := right.cross(face).normalized()
	var centre := top + face * 0.04
	for i in 22:
		var a := i * TAU / 22
		var out := (right * cos(a) + up * sin(a))
		var side := (right * -sin(a) + up * cos(a))
		b.quad(centre + out * 0.11 - side * 0.03, centre + out * 0.11 + side * 0.03,
			centre + out * 0.27 + side * 0.035 + face * 0.02, centre + out * 0.27 - side * 0.035 + face * 0.02,
			Color(1.0, 0.76, 0.12), Color(1.0, 0.86, 0.3), 1.0)
	b.fan_facing(centre + face * 0.015, 0.13, 14, face, Color(0.36, 0.24, 0.12), 1.0)


# ---------------------------------------------------------------- builder

class _Builder:
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var indices := PackedInt32Array()
	var rng := RandomNumberGenerator.new()

	func _v(p: Vector3, c: Color, bend: float) -> int:
		verts.append(p)
		normals.append(Vector3.UP)
		uv.append(Vector2(c.b, clampf(bend, 0.0, 1.0)))
		uv2.append(Vector2(c.r, c.g))
		return verts.size() - 1

	## Four corners in order; c0 at the first edge, c1 at the far edge.
	func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, c0: Color, c1: Color, bend: float) -> void:
		var base_bend := clampf(minf(a.y, b.y) / 1.75, 0.0, 1.0)
		var i0 := _v(a, c0, base_bend)
		var i1 := _v(b, c0, base_bend)
		var i2 := _v(c, c1, bend)
		var i3 := _v(d, c1, bend)
		indices.append_array([i0, i1, i2, i0, i2, i3])

	func blade(root: Vector3, h: float, w: float, lean: Vector3, face: float, c0: Color, c1: Color, top_bend: float) -> void:
		var across := Vector3(cos(face), 0.0, sin(face))
		var start := verts.size()
		const SEG := 3
		for i in SEG + 1:
			var t := float(i) / SEG
			var centre := root + Vector3.UP * h * t + lean * t * t
			var half := w * (1.0 - t * 0.92) * 0.5
			var c := c0.lerp(c1, t)
			_v(centre - across * half, c, top_bend * t)
			_v(centre + across * half, c, top_bend * t)
		for i in SEG:
			var k := start + i * 2
			indices.append_array([k, k + 2, k + 1, k + 1, k + 2, k + 3])

	## A thin stem: two crossed strips.
	func stem(from: Vector3, to: Vector3, w: float, top_bend: float) -> void:
		for across: Vector3 in [Vector3.RIGHT, Vector3.BACK]:
			quad(from - across * w, from + across * w, to + across * w * 0.6, to - across * w * 0.6,
				Plants.STEM.darkened(0.15), Plants.STEM, top_bend)

	func leaf(root: Vector3, dir: Vector3, length: float, w: float, bend: float) -> void:
		var side := dir.cross(Vector3.UP).normalized() * w
		var mid := root + dir * length * 0.5
		var tip := root + dir * length
		var c := Plants.LEAF
		var i0 := _v(root, c.darkened(0.15), bend * 0.3)
		var i1 := _v(mid + side, c, bend * 0.7)
		var i2 := _v(tip, c.lightened(0.1), bend)
		var i3 := _v(mid - side, c, bend * 0.7)
		indices.append_array([i0, i1, i2, i0, i2, i3])

	## Two crossed little squares: a tiny blossom.
	func cross(at: Vector3, s: float, c: Color, bend: float) -> void:
		for across: Vector3 in [Vector3(1, 0, 1).normalized(), Vector3(1, 0, -1).normalized()]:
			quad(at - across * s - Vector3.UP * s, at + across * s - Vector3.UP * s,
				at + across * s + Vector3.UP * s, at - across * s + Vector3.UP * s, c.darkened(0.1), c.lightened(0.1), bend)

	## A round flat centre facing up.
	func fan(centre: Vector3, r: float, sides: int, c: Color, bend: float) -> void:
		fan_facing(centre, r, sides, Vector3.UP, c, bend)

	func fan_facing(centre: Vector3, r: float, sides: int, facing: Vector3, c: Color, bend: float) -> void:
		var right := facing.cross(Vector3.UP if absf(facing.y) < 0.9 else Vector3.RIGHT).normalized()
		var up := right.cross(facing).normalized()
		var mid := _v(centre, c.lightened(0.08), bend)
		var first := verts.size()
		for i in sides:
			var a := i * TAU / sides
			_v(centre + (right * cos(a) + up * sin(a)) * r, c.darkened(0.1), bend)
		for i in sides:
			indices.append_array([mid, first + i, first + (i + 1) % sides])

	## An open cone (a bell), point at `tip`, open at `mouth`.
	func cone(tip: Vector3, mouth: Vector3, r: float, sides: int, c0: Color, c1: Color, bend: float) -> void:
		var axis := (mouth - tip).normalized()
		var right := axis.cross(Vector3.RIGHT if absf(axis.x) < 0.9 else Vector3.UP).normalized()
		var up := right.cross(axis).normalized()
		var t := _v(tip, c0, bend)
		var first := verts.size()
		for i in sides:
			var a := i * TAU / sides
			_v(mouth + (right * cos(a) + up * sin(a)) * r, c1, bend)
		for i in sides:
			indices.append_array([t, first + i, first + (i + 1) % sides])

	func commit(mat: Material) -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TEX_UV] = uv
		arrays[Mesh.ARRAY_TEX_UV2] = uv2
		arrays[Mesh.ARRAY_INDEX] = indices
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		m.surface_set_material(0, mat)
		return m
