class_name TreeBuilder
extends RefCounted
## Builds our own tree models from scratch, with no ready-made shapes: a trunk and
## branches grown as tapered tubes, and our drawn leaf clumps gathered into
## clusters at the branch tips. Every species comes in a few variants, so a forest
## doesn't repeat itself.
##
## A tree kind is "<species>" or "<species>_v<n>", like "maple_v2".

const VARIANTS := 3

## Broad trees branch out and carry leaf clusters at the tips; conifers grow
## whorls of drooping branches up a straight trunk; willows trail long strands;
## palms grow a curved trunk with a crown of fronds.
const SPECIES := {
	"oak": {
		"style": "broad", "height": [2.2, 2.7], "radius": 0.3, "levels": 2,
		"branches": [6, 3], "start": 0.42, "angle": [0.95, 0.75], "length": [2.4, 1.3],
		"tropism": 0.18, "bend": 0.3, "leaves": "leaves_oak", "tints": [Color(1, 1, 1), Color(0.92, 1.0, 0.86), Color(1.05, 1.02, 0.9)],
		"card": 1.55, "cards": 8, "cluster": 0.75, "bark": "bark", "bark_tint": Color(1.05, 1.0, 0.95),
	},
	"apple_tree": {
		"style": "broad", "height": [1.7, 2.1], "radius": 0.22, "levels": 2,
		"branches": [5, 3], "start": 0.6, "angle": [1.05, 0.8], "length": [2.0, 1.1],
		"tropism": 0.12, "bend": 0.35, "leaves": "leaves_apple", "tints": [Color(1, 1, 1), Color(0.95, 1.0, 0.9), Color(1.0, 1.0, 0.95)],
		"card": 1.4, "cards": 7, "cluster": 0.65, "bark": "bark", "bark_tint": Color(0.98, 0.9, 0.85), "fruit": "apple",
	},
	"birch": {
		"style": "broad", "height": [4.4, 5.2], "radius": 0.15, "levels": 2,
		"branches": [7, 2], "start": 0.42, "angle": [0.72, 0.55], "length": [1.9, 0.9],
		"tropism": 0.35, "bend": 0.25, "leaves": "leaves_birch", "tints": [Color(1, 1, 1), Color(1.05, 1.0, 0.8), Color(0.9, 1.0, 0.9)],
		"card": 1.15, "cards": 6, "cluster": 0.55, "bark": "birch_bark", "bark_tint": Color(1, 1, 1),
	},
	"maple": {
		"style": "broad", "height": [2.6, 3.2], "radius": 0.24, "levels": 2,
		"branches": [6, 3], "start": 0.5, "angle": [0.8, 0.7], "length": [2.1, 1.2],
		"tropism": 0.3, "bend": 0.25, "leaves": "leaves_maple", "tints": [Color(1, 1, 1), Color(1.0, 0.72, 0.62), Color(1.0, 1.08, 0.7)],
		"card": 1.45, "cards": 9, "cluster": 0.7, "bark": "bark", "bark_tint": Color(0.9, 0.86, 0.84),
	},
	"cherry": {
		"style": "broad", "height": [1.9, 2.3], "radius": 0.2, "levels": 2,
		"branches": [5, 3], "start": 0.6, "angle": [1.0, 0.8], "length": [1.9, 1.1],
		"tropism": 0.2, "bend": 0.4, "leaves": "blossom_cherry", "tints": [Color(1, 1, 1), Color(1.02, 0.94, 0.98), Color(1.0, 1.0, 1.0)],
		"card": 1.35, "cards": 8, "cluster": 0.6, "bark": "bark", "bark_tint": Color(0.82, 0.7, 0.7),
	},
	"willow": {
		"style": "willow", "height": [2.2, 2.6], "radius": 0.3, "levels": 2,
		"branches": [6, 3], "start": 0.7, "angle": [0.9, 0.6], "length": [2.2, 1.4],
		"tropism": 0.25, "bend": 0.3, "leaves": "leaves_willow", "strands": "strands_willow", "tints": [Color(1, 1, 1), Color(0.95, 1.0, 0.9), Color(1.05, 1.02, 0.88)],
		"card": 1.3, "cards": 4, "cluster": 0.6, "bark": "bark", "bark_tint": Color(0.86, 0.82, 0.74),
	},
	"pine": {
		"style": "conifer", "height": [7.0, 8.0], "radius": 0.22, "start": 0.45, "whorl": 0.5, "spread": 1.8, "droop": 0.05,
		"leaves": "needles_pine", "tints": [Color(1, 1, 1), Color(0.95, 1.0, 0.92), Color(1.05, 1.0, 0.95)],
		"card": 1.35, "bark": "bark", "bark_tint": Color(1.0, 0.82, 0.7),
	},
	"spruce": {
		"style": "conifer", "height": [6.0, 7.2], "radius": 0.2, "start": 0.12, "whorl": 0.42, "spread": 1.9, "droop": 0.35,
		"leaves": "needles_pine", "tints": [Color(0.78, 0.9, 0.95), Color(0.82, 0.92, 0.88), Color(0.75, 0.86, 0.92)],
		"card": 1.25, "bark": "bark", "bark_tint": Color(0.8, 0.74, 0.7),
	},
	"palm": {
		"style": "palm", "height": [4.6, 5.6], "radius": 0.19, "fronds": 10, "frond_length": 2.7,
		"leaves": "frond_palm", "tints": [Color(1, 1, 1), Color(1.05, 1.02, 0.9), Color(0.92, 1.0, 0.92)],
		"bark": "bark", "bark_tint": Color(1.1, 0.98, 0.82), "fruit": "coconut",
	},
}

const FRUIT_COLORS := { "apple": [Color(0.82, 0.16, 0.14), Color(0.9, 0.36, 0.16), Color(0.72, 0.12, 0.1)], "coconut": [Color(0.42, 0.3, 0.18)] }

static var _materials: Dictionary = {}
## kind -> [point, branch direction, branch radius] in the tree's own space:
## a sturdy, fairly level spot on a main branch where a beehive can hang.
static var _hive_spots: Dictionary = {}
var _hive_best := -INF
var _hive_spot: Array = []

var _p: Dictionary
var _rng := RandomNumberGenerator.new()
var _bark := _Surface.new()
var _leaves := _Surface.new()
var _fruit := _Surface.new()
## Leaf clusters to dress: [center, radius]
var _clusters: Array = []
## Hanging willow strands: [top, length]
var _strand_tops: Array = []
var _height := 0.0


## The species of a tree kind, without its variant: "maple_v2" -> "maple".
static func species_of(kind: String) -> String:
	var at := kind.rfind("_v")
	if at > 0 and kind.substr(at + 2).is_valid_int():
		return kind.substr(0, at)
	return "oak" if kind == "tree" else kind


static func variant_of(kind: String) -> int:
	var at := kind.rfind("_v")
	return kind.substr(at + 2).to_int() if at > 0 and kind.substr(at + 2).is_valid_int() else 0


## Every tree kind the world can grow, variants included.
static func all_kinds() -> Array[String]:
	var out: Array[String] = []
	for species: String in SPECIES:
		for v in VARIANTS:
			out.append("%s_v%d" % [species, v])
	return out


static func build(kind: String) -> ArrayMesh:
	var b := TreeBuilder.new()
	var mesh := b._build(species_of(kind), variant_of(kind))
	_hive_spots[kind] = b._hive_spot
	return mesh


## Where on a tree of this kind a beehive hangs (see _hive_spots); [] if none.
static func hive_spot(kind: String) -> Array:
	if not _hive_spots.has(kind):
		Art.tree_mesh(kind)
	if not _hive_spots.has(kind):
		build(kind)
	return _hive_spots.get(kind, [])


func _build(species: String, variant: int) -> ArrayMesh:
	_p = SPECIES.get(species, SPECIES["oak"])
	_rng.seed = hash("%s/%d" % [species, variant])
	var hr: Array = _p["height"]
	_height = lerpf(hr[0], hr[1], _rng.randf())
	match _p["style"]:
		"conifer":
			_grow_conifer()
		"palm":
			_grow_palm()
		_:
			_grow_broad()
	var tint: Color = (_p["tints"] as Array)[variant % (_p["tints"] as Array).size()]
	var mesh := ArrayMesh.new()
	_bark.commit(mesh, _bark_material(_p["bark"], _p["bark_tint"]))
	_leaves.commit(mesh, leaf_material(_p["leaves"], tint))
	if _p.has("strands"):
		var strands := _Surface.new()
		_dress_strands(strands)
		strands.commit(mesh, leaf_material(_p["strands"], tint))
	_fruit.commit(mesh, _fruit_material())
	return mesh


## A low leafy bush made of the same leaf cards as the trees.
static func build_bush() -> ArrayMesh:
	var b := TreeBuilder.new()
	b._p = SPECIES["apple_tree"].duplicate()
	b._p["card"] = 0.85
	b._p["cards"] = 7
	b._rng.seed = 77
	for k in 4:
		var a := k * TAU / 4 + 0.5
		b._clusters.append([Vector3(cos(a) * 0.35, 0.42 + 0.1 * (k % 2), sin(a) * 0.35), 0.32])
	b._clusters.append([Vector3(0, 0.65, 0), 0.35])
	b._dress_clusters(false)
	var mesh := ArrayMesh.new()
	# Its own copy of the leaf look, so only bushes lean when walked through.
	var mat := leaf_material("leaves_apple", Color(0.85, 0.95, 0.85)).duplicate() as ShaderMaterial
	mat.set_shader_parameter("push", 1.0)
	b._leaves.commit(mesh, mat)
	return mesh


## A lumpy boulder: a sphere pushed in and out by noise, with our rock texture.
static func build_rock(seed := 3) -> ArrayMesh:
	var noise := FastNoiseLite.new()
	noise.seed = seed
	noise.frequency = 1.4
	var s := _Surface.new()
	var rings := 8
	var sides := 12
	for i in rings + 1:
		var lat := PI * i / rings
		for j in sides + 1:
			var lon := TAU * (j % sides) / sides
			var n := Vector3(sin(lat) * cos(lon), cos(lat), sin(lat) * sin(lon))
			var r := 0.62 + noise.get_noise_3dv(n) * 0.22
			var p := n * r * Vector3(1.25, 0.62, 0.95)
			s.add(p + Vector3.UP * 0.12, n, Vector2(float(j) / sides, float(i) / rings), Color.WHITE, 0.0)
	for i in rings:
		for j in sides:
			var a := i * (sides + 1) + j
			s.quad(a, a + 1, a + sides + 2, a + sides + 1)
	# Smooth the normals from the bumpy shape.
	var acc := PackedVector3Array()
	acc.resize(s.verts.size())
	for t in range(0, s.indices.size(), 3):
		var ia := s.indices[t]
		var ib := s.indices[t + 1]
		var ic := s.indices[t + 2]
		var f := (s.verts[ic] - s.verts[ia]).cross(s.verts[ib] - s.verts[ia])
		acc[ia] += f
		acc[ib] += f
		acc[ic] += f
	for i in acc.size():
		s.normals[i] = acc[i].normalized() if acc[i].length() > 0.0 else Vector3.UP
	var mesh := ArrayMesh.new()
	var m := Art.textured("rock", Color(1, 1, 1)).duplicate() as StandardMaterial3D
	m.uv1_triplanar = true
	m.uv1_scale = Vector3(0.9, 0.9, 0.9)
	s.commit(mesh, m)
	return mesh


# ------------------------------------------------------------- broad trees

func _grow_broad() -> void:
	var lean := Vector3(_rng.randf_range(-1, 1), 0, _rng.randf_range(-1, 1)) * 0.08
	var r: float = _p["radius"] * _rng.randf_range(0.9, 1.1)
	var top := _branch(Vector3.ZERO, (Vector3.UP + lean).normalized(), _height + 1.2, r, r * 0.3, 0, 7)
	_add_roots(r)
	_clusters.append([top + Vector3.UP * 0.25, (_p["cluster"] as float) * 1.2])
	_dress_clusters()
	if _p.get("fruit", "") == "apple":
		_hang_fruit(22, 0.13)


## Grows one branch as a tube and its side branches. Returns where it ends.
func _branch(start: Vector3, dir: Vector3, length: float, r0: float, r1: float, level: int, segments: int) -> Vector3:
	var pts := PackedVector3Array([start])
	var radii := PackedFloat32Array([r0])
	var d := dir
	var p := start
	var tropism: float = _p["tropism"] * (0.25 if level == 0 else 1.0)
	var bend: float = _p["bend"] * (0.4 if level == 0 else 1.0)
	if _p["style"] == "willow" and level > 0:
		tropism = -0.12 * level
	for i in segments:
		d = (d + _rand_dir() * bend * 0.5 + Vector3.UP * tropism * 0.5).normalized()
		p += d * length / segments
		pts.append(p)
		radii.append(lerpf(r0, r1, float(i + 1) / segments))
	_tube(pts, radii, 7 if level == 0 else (5 if level == 1 else 4))
	if level == 1:
		_consider_hive_spot(pts, r0, r1)

	var levels: int = _p["levels"]
	if level < levels:
		var count: int = (_p["branches"] as Array)[level]
		var start_t: float = _p["start"] if level == 0 else 0.35
		var turn := _rng.randf() * TAU
		for k in count:
			var t := lerpf(start_t, 0.92, (k + _rng.randf_range(0.0, 0.7)) / count)
			var at := _along(pts, t)
			var parent := _direction_at(pts, t)
			var angle: float = (_p["angle"] as Array)[level] * _rng.randf_range(0.8, 1.2)
			var child := _turn_away(parent, angle, turn + k * 2.4)
			var cl: float = (_p["length"] as Array)[level] * _rng.randf_range(0.75, 1.15)
			if level == 0:
				cl *= lerpf(1.1, 0.65, (t - start_t) / maxf(0.01, 1.0 - start_t))
			var cr := lerpf(r0, r1, t) * 0.62
			_branch(at, child, cl, cr, cr * 0.3, level + 1, 4 if level == 0 else 3)
	var cluster: float = _p["cluster"]
	if level == levels:
		_clusters.append([p, cluster * _rng.randf_range(0.85, 1.15)])
		_clusters.append([_along(pts, 0.55), cluster * 0.8])
		if _p["style"] == "willow":
			_strand_tops.append(p)
			_strand_tops.append(_along(pts, 0.6))
	elif level == levels - 1 and level > 0:
		_clusters.append([p, cluster])
	return p


## Main branches near head height that run fairly level, well clear of the
## trunk, make the best spots for a hive to hang from.
func _consider_hive_spot(pts: PackedVector3Array, r0: float, r1: float) -> void:
	for t: float in [0.3, 0.42, 0.55, 0.68, 0.8]:
		var at := _along(pts, t)
		var d := _direction_at(pts, t)
		var out := Vector2(at.x, at.z).length()
		var r := lerpf(r0, r1, t)
		if out < 0.6 or out > 2.4 or at.y < 1.7 or at.y > 3.3 or r < 0.035:
			continue
		var score := (1.0 - absf(d.y)) * 4.0 + minf(out, 1.6) * 0.9 - absf(at.y - 2.3) * 0.8
		if score > _hive_best:
			_hive_best = score
			_hive_spot = [at, d, lerpf(r0, r1, t)]


func _add_roots(r: float) -> void:
	for i in 4:
		var a := i * TAU / 4 + _rng.randf_range(-0.4, 0.4)
		var out := Vector3(cos(a), 0, sin(a))
		var pts := PackedVector3Array([Vector3.UP * 0.45 + out * r * 0.3, Vector3.UP * 0.12 + out * r * 1.1, out * r * 2.2 + Vector3.DOWN * 0.08])
		_tube(pts, PackedFloat32Array([r * 0.5, r * 0.32, r * 0.08]), 5)


# ---------------------------------------------------------------- conifers

func _grow_conifer() -> void:
	var r: float = _p["radius"] * _rng.randf_range(0.9, 1.1)
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	for i in 9:
		var t := i / 8.0
		pts.append(Vector3(sin(t * 3.0) * 0.04, t * _height, 0))
		radii.append(lerpf(r, 0.03, pow(t, 0.8)))
	_tube(pts, radii, 7)
	_add_roots(r * 0.8)
	var spread: float = _p["spread"]
	var droop: float = _p["droop"]
	var y: float = _height * _p["start"] + 0.3
	var turn := _rng.randf() * TAU
	while y < _height - 0.35:
		var t := y / _height
		# Long branches low down, short ones near the top: a cone.
		var crown: float = (t - (_p["start"] as float)) / maxf(0.1, 1.0 - (_p["start"] as float))
		var length := spread * pow(clampf(1.0 - crown, 0.0, 1.0), 0.8) * _rng.randf_range(0.85, 1.1) + 0.3
		var count := 5 if length > 0.7 else 4
		for k in count:
			var a := turn + k * TAU / count + _rng.randf_range(-0.25, 0.25)
			var out := Vector3(cos(a), 0, sin(a))
			var start := Vector3(0, y, 0)
			var mid := start + out * length * 0.55 + Vector3.UP * length * (0.12 - droop * 0.3)
			var end := start + out * length + Vector3.UP * length * (0.05 - droop * 0.75)
			_tube(PackedVector3Array([start, mid, end]), PackedFloat32Array([lerpf(r, 0.03, t) * 0.4, 0.025, 0.012]), 4)
			_needle_spray(start + out * 0.15, mid, end, length)
		turn += 0.7
		y += (_p["whorl"] as float) * _rng.randf_range(0.85, 1.15) * lerpf(1.0, 0.75, t)
	# The leading shoot at the very top.
	var tip := Vector3(0, _height, 0)
	for k in 3:
		var side := Vector3(cos(k * TAU / 3), 0, sin(k * TAU / 3))
		_card(_leaves, tip + Vector3.UP * 0.25, Vector3.UP, side, (_p["card"] as float) * 0.75, tip + Vector3.DOWN * 0.5)
	_shade_conifer()


## Needle cards lying along a branch, their twig ends at the trunk side.
func _needle_spray(start: Vector3, mid: Vector3, end: Vector3, length: float) -> void:
	var size: float = (_p["card"] as float) * clampf(length / 1.4, 0.55, 1.15)
	var along := (end - start).normalized()
	var flat := along.cross(Vector3.UP).normalized()
	var face := flat.cross(along).normalized()
	for i in 4:
		var t := 0.15 + i * 0.27
		var p := start.lerp(end, t)
		var s := size * (1.0 - i * 0.15)
		# Two cards crossed along the branch, so it looks full from the side too.
		for tilt: float in [0.55, -0.55]:
			var normal := Basis(along, tilt + _rng.randf_range(-0.2, 0.2)) * face
			_card(_leaves, p + along * s * 0.3, along, normal, s, Vector3(0, p.y + 0.4, 0))


func _shade_conifer() -> void:
	# Bend normals out from the trunk (a cone), and shade the inside darker.
	for i in _leaves.verts.size():
		var v: Vector3 = _leaves.verts[i]
		var out := Vector3(v.x, 0, v.z)
		var t := clampf(v.y / _height, 0, 1)
		var reach := maxf(0.3, (_p["spread"] as float) * (1.0 - t) + 0.3)
		var n := (out.normalized() + Vector3.UP * 0.6).normalized() if out.length() > 0.01 else Vector3.UP
		_leaves.normals[i] = n
		var ao := clampf(0.35 + 0.65 * out.length() / reach + 0.25 * t, 0.0, 1.0)
		var c: Color = _leaves.colors[i]
		c.a = ao
		_leaves.colors[i] = c


# ------------------------------------------------------------------- palms

func _grow_palm() -> void:
	var lean := Vector3(_rng.randf_range(-1, 1), 0, _rng.randf_range(-1, 1)).normalized()
	var r: float = _p["radius"]
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	for i in 11:
		var t := i / 10.0
		pts.append(Vector3.UP * t * _height + lean * pow(t, 1.8) * _height * 0.28)
		radii.append(lerpf(r * 1.35, r * 0.8, pow(t, 0.5)))
	_tube(pts, radii, 8, 3.0)
	var top := pts[pts.size() - 1]
	var fronds: int = _p["fronds"]
	for k in fronds:
		var a := k * TAU / fronds + _rng.randf_range(-0.2, 0.2)
		var out := Vector3(cos(a), 0, sin(a))
		var rise := _rng.randf_range(0.2, 0.75)
		_frond(top + Vector3.UP * 0.1, (out + Vector3.UP * rise).normalized(), (_p["frond_length"] as float) * _rng.randf_range(0.85, 1.1))
	_hang_fruit_at(top + Vector3.DOWN * 0.2, 4, 0.16)


## One frond: a strip of quads arching out and down, textured with our frond.
func _frond(base: Vector3, dir: Vector3, length: float) -> void:
	var segs := 7
	var p := base
	var d := dir
	var side := dir.cross(Vector3.UP).normalized()
	var start := _leaves.verts.size()
	for i in segs + 1:
		var t := float(i) / segs
		var width := 0.95 * sin(PI * clampf(t * 1.1, 0.0, 1.0)) * 0.6 + 0.12
		var flat_up := side.cross(d).normalized()
		# A little V fold down the middle makes the frond read as a leaf, not a plank.
		for j in 3:
			var u := j / 2.0
			var offset := side * (u - 0.5) * width * 2.0
			var fold := flat_up * (0.08 * width if j == 1 else 0.0)
			_leaves.add(p + offset + fold, flat_up, Vector2(u, 1.0 - t), Color(1, 1, 1, lerpf(0.55, 1.0, t)), 1.0)
		d = (d + Vector3.DOWN * 0.32).normalized()
		p += d * length / segs
	for i in segs:
		for j in 2:
			var a := start + i * 3 + j
			_leaves.quad(a, a + 1, a + 4, a + 3)
	for i in range(start, _leaves.verts.size()):
		_leaves.normals[i] = ((_leaves.verts[i] - base) * Vector3(1, 0.6, 1) + Vector3.UP * 0.8).normalized()


# ------------------------------------------------------------------- leaves

## Puts leaf cards around every cluster, facing outwards, with the normals bent
## out from the middle of the whole crown.
## boxy: clumps a little square (trees) or round (bushes).
func _dress_clusters(boxy := true) -> void:
	if _clusters.is_empty():
		return
	var center := Vector3.ZERO
	for c: Array in _clusters:
		center += c[0]
	center /= _clusters.size()
	var extent := Vector3.ONE * 0.5
	for c: Array in _clusters:
		var o: Vector3 = (c[0] as Vector3) - center
		extent = extent.max(o.abs() + Vector3.ONE * (c[1] as float))
	var size: float = _p["card"]
	var cards: int = _p["cards"]
	for c: Array in _clusters:
		var cc: Vector3 = c[0]
		var cr: float = c[1]
		var shade := Color(_rng.randf_range(0.88, 1.0), _rng.randf_range(0.9, 1.0), _rng.randf_range(0.86, 1.0))
		# Each clump is a chunky, slightly boxy bundle of our leaves: cards
		# on the six sides of a soft cube, plus a few inside to fill it out.
		var half := cr * 0.95
		var spots: Array = []
		if not boxy:
			for k in cards:
				var p := cc + _rand_dir() * cr * sqrt(_rng.randf())
				spots.append([p, (((p - center) / extent).normalized() * 0.7 + _rand_dir() * 0.6).normalized()])
		for face: Vector3 in ([] if not boxy else [Vector3.UP, Vector3.DOWN, Vector3.LEFT, Vector3.RIGHT, Vector3.FORWARD, Vector3.BACK]):
			var u := face.cross(Vector3.FORWARD if absf(face.y) > 0.5 else Vector3.UP).normalized()
			var w := face.cross(u)
			for gu: float in [-0.5, 0.5]:
				for gw: float in [-0.5, 0.5]:
					var p: Vector3 = cc + face * half * _rng.randf_range(0.82, 1.0) + (u * gu + w * gw) * half * _rng.randf_range(0.8, 1.0)
					spots.append([p, (face + _rand_dir() * 0.18).normalized()])
		for k in (cards / 2 if boxy else 0):
			var p: Vector3 = cc + _rand_dir() * half * 0.5 * sqrt(_rng.randf())
			spots.append([p, (((p - center) / extent).normalized() * 0.7 + _rand_dir() * 0.6).normalized()])
		for spot: Array in spots:
			var p: Vector3 = spot[0]
			var normal: Vector3 = spot[1]
			var up := _rand_dir().cross(normal).normalized()
			var first := _leaves.verts.size()
			var card_size := half * _rng.randf_range(1.15, 1.4) if boxy else size * _rng.randf_range(0.8, 1.15)
			_card(_leaves, p, up, normal, card_size, center)
			for i in range(first, _leaves.verts.size()):
				var v: Vector3 = _leaves.verts[i]
				var e := (v - center) / extent
				_leaves.normals[i] = (e.normalized() * (0.45 if boxy else 0.8) + normal * (0.55 if boxy else 0.2)).normalized()
				var ao := clampf(0.2 + 0.75 * e.length() + 0.3 * e.y, 0.0, 1.0)
				_leaves.colors[i] = Color(shade.r, shade.g, shade.b, ao)


func _dress_strands(surface: _Surface) -> void:
	for top: Vector3 in _strand_tops:
		for k in 2:
			var length := _rng.randf_range(1.6, 2.6)
			var a := _rng.randf() * TAU
			var face := Vector3(cos(a), 0, sin(a))
			var side := face.cross(Vector3.UP)
			var w := 0.75
			var t := top + _rand_dir() * 0.25
			var first := surface.verts.size()
			var out := Vector3(t.x, 0, t.z).normalized()
			for v: Array in [[t - side * w * 0.5, Vector2(0, 0)], [t + side * w * 0.5, Vector2(1, 0)],
					[t + side * w * 0.5 + Vector3.DOWN * length + out * 0.3, Vector2(1, 1)], [t - side * w * 0.5 + Vector3.DOWN * length + out * 0.3, Vector2(0, 1)]]:
				var y: float = (v[0] as Vector3).y
				surface.add(v[0], (out + Vector3.UP * 0.3).normalized(), v[1], Color(1, 1, 1, clampf(0.5 + y / _height * 0.4, 0, 1)), 1.0)
			surface.quad(first, first + 1, first + 2, first + 3)


## One leaf card: a square centered at `p`, texture top along `up`.
func _card(surface: _Surface, p: Vector3, up: Vector3, normal: Vector3, size: float, center: Vector3) -> void:
	var right := up.cross(normal).normalized()
	var top := normal.cross(right).normalized()
	var h := size * 0.5
	var first := surface.verts.size()
	for v: Array in [[-1, 1, Vector2(0, 0)], [1, 1, Vector2(1, 0)], [1, -1, Vector2(1, 1)], [-1, -1, Vector2(0, 1)]]:
		var pos: Vector3 = p + right * h * (v[0] as float) + top * h * (v[1] as float)
		surface.add(pos, (pos - center).normalized(), v[2], Color(1, 1, 1, 1), 1.0)
	surface.quad(first, first + 1, first + 2, first + 3)


# -------------------------------------------------------------------- fruit

func _hang_fruit(count: int, radius: float) -> void:
	var placed := 0
	var center := Vector3.ZERO
	for c: Array in _clusters:
		center += c[0]
	center /= maxf(1, _clusters.size())
	for i in count * 4:
		if placed >= count:
			break
		var c: Array = _clusters[_rng.randi() % _clusters.size()]
		var p: Vector3 = (c[0] as Vector3) + Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-1.0, -0.2), _rng.randf_range(-1, 1)).normalized() * (c[1] as float) * 0.9
		if Vector2(p.x - center.x, p.z - center.z).length() < 0.7:
			continue # only where you can see them
		_sphere(_fruit, p, radius * _rng.randf_range(0.85, 1.15), _fruit_color())
		placed += 1


func _hang_fruit_at(at: Vector3, count: int, radius: float) -> void:
	for i in count:
		var a := i * TAU / count + 0.4
		_sphere(_fruit, at + Vector3(cos(a), -0.1, sin(a)) * radius * 1.6, radius, _fruit_color())


func _fruit_color() -> Color:
	var options: Array = FRUIT_COLORS.get(_p.get("fruit", "apple"), [Color.RED])
	return options[_rng.randi() % options.size()]


func _sphere(surface: _Surface, center: Vector3, radius: float, color: Color) -> void:
	var rings := 6
	var sides := 8
	var first := surface.verts.size()
	for i in rings + 1:
		var lat := PI * i / rings
		for j in sides + 1:
			var lon := TAU * j / sides
			var n := Vector3(sin(lat) * cos(lon), cos(lat), sin(lat) * sin(lon))
			# A little dimple at the top, like an apple.
			var r := radius * (1.0 - 0.18 * pow(maxf(0.0, n.y), 6.0))
			surface.add(center + n * r, n, Vector2(float(j) / sides, float(i) / rings), color, 0.0)
	for i in rings:
		for j in sides:
			var a := first + i * (sides + 1) + j
			surface.quad(a, a + 1, a + sides + 2, a + sides + 1)


# --------------------------------------------------------------------- tubes

## A tapered tube along `pts`. Bark UVs run along the length so the texture
## follows the wood.
func _tube(pts: PackedVector3Array, radii: PackedFloat32Array, _sides: int, v_scale := 1.0) -> void:
	# Trunks and branches are a little square, like a tree built from blocks:
	# four flat sides with their own light, following the branch's bends.
	var frames: Array = []
	var normal := Vector3.ZERO
	var v := 0.0
	for i in pts.size():
		var dir: Vector3
		if i == 0:
			dir = (pts[1] - pts[0]).normalized()
		elif i == pts.size() - 1:
			dir = (pts[i] - pts[i - 1]).normalized()
		else:
			dir = (pts[i + 1] - pts[i - 1]).normalized()
		if i == 0:
			# Start square to the world, so trunks line up with the blocks.
			normal = Vector3.RIGHT - dir * dir.x
			if normal.length() < 0.1:
				normal = Vector3.FORWARD - dir * dir.z
			normal = normal.normalized()
		else:
			v += pts[i].distance_to(pts[i - 1]) * 0.55 * v_scale
			normal = (normal - dir * normal.dot(dir)).normalized()
		frames.append([pts[i], dir, normal, dir.cross(normal), radii[i] * 0.95, v])
	var width := clampf(roundf(radii[0] * 8.0 / 0.45), 1.0, 3.0) * 0.25
	for f in 4:
		var first := _bark.verts.size()
		for fr: Array in frames:
			var p: Vector3 = fr[0]
			var n: Vector3 = fr[2]
			var bn: Vector3 = fr[3]
			var r: float = fr[4]
			# Face f points along one of the four sides; its corners sit at
			# that side's edges.
			var axis := [n, bn, -n, -bn][f] as Vector3
			var across := [bn, -n, -bn, n][f] as Vector3
			var ao := clampf(0.55 + p.y * 0.25, 0.55, 1.0)
			var shade := Color(ao, ao, ao, 1.0)
			_bark.add(p + (axis - across) * r, axis, Vector2(0.0, fr[5]), shade, 0.0, across, fr[1])
			_bark.add(p + (axis + across) * r, axis, Vector2(width, fr[5]), shade, 0.0, across, fr[1])
		for i in frames.size() - 1:
			var a := first + i * 2
			_bark.quad(a, a + 1, a + 3, a + 2)
	# Close the cut end at the tip so a square branch isn't hollow.
	var tip: Array = frames[frames.size() - 1]
	var tp: Vector3 = tip[0]
	var tn: Vector3 = tip[2]
	var tb: Vector3 = tip[3]
	var tr: float = tip[4]
	var cap := _bark.verts.size()
	for c: Vector2 in [Vector2(1, 1), Vector2(1, -1), Vector2(-1, -1), Vector2(-1, 1)]:
		_bark.add(tp + (tn * c.x + tb * c.y) * tr, tip[1], c * 0.1, Color.WHITE, 0.0, tn, tb)
	_bark.quad(cap, cap + 1, cap + 2, cap + 3)


# -------------------------------------------------------------------- helpers

func _rand_dir() -> Vector3:
	return Vector3(_rng.randfn(), _rng.randfn(), _rng.randfn()).normalized()


func _along(pts: PackedVector3Array, t: float) -> Vector3:
	var f := clampf(t, 0.0, 1.0) * (pts.size() - 1)
	var i := mini(int(f), pts.size() - 2)
	return pts[i].lerp(pts[i + 1], f - i)


func _direction_at(pts: PackedVector3Array, t: float) -> Vector3:
	var f := clampf(t, 0.0, 1.0) * (pts.size() - 1)
	var i := mini(int(f), pts.size() - 2)
	return (pts[i + 1] - pts[i]).normalized()


## A direction `angle` radians away from `dir`, turned `around` it.
func _turn_away(dir: Vector3, angle: float, around: float) -> Vector3:
	var side := dir.cross(Vector3.UP if absf(dir.y) < 0.95 else Vector3.RIGHT).normalized()
	side = side.rotated(dir, around)
	return dir.rotated(side, angle).normalized()


static func leaf_material(texture_name: String, tint: Color) -> ShaderMaterial:
	var key := "leaf_%s_%s" % [texture_name, tint.to_html()]
	if _materials.has(key):
		return _materials[key]
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/leaves.gdshader")
	m.set_shader_parameter("leaf_texture", load("res://textures/%s.png" % texture_name))
	m.set_shader_parameter("tint", Color(tint.r, tint.g, tint.b))
	_materials[key] = m
	return m


static func _bark_material(texture_name: String, tint: Color) -> StandardMaterial3D:
	var key := "bark_%s_%s" % [texture_name, tint.to_html()]
	if _materials.has(key):
		return _materials[key]
	var m := Art.textured(texture_name, tint).duplicate() as StandardMaterial3D
	m.vertex_color_use_as_albedo = true
	_materials[key] = m
	return m


static func _fruit_material() -> StandardMaterial3D:
	if _materials.has("fruit"):
		return _materials["fruit"]
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.45
	_materials["fruit"] = m
	return m


## Vertex lists for one material of a tree.
class _Surface:
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var tangents := PackedFloat32Array()
	var uvs := PackedVector2Array()
	var uv2s := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()

	func add(pos: Vector3, normal: Vector3, uv: Vector2, color: Color, flutter: float, tangent := Vector3.ZERO, along := Vector3.UP) -> void:
		verts.append(pos)
		normals.append(normal)
		uvs.append(uv)
		uv2s.append(Vector2(flutter, 0))
		colors.append(color)
		if tangent == Vector3.ZERO:
			tangent = normal.cross(Vector3.UP if absf(normal.y) < 0.95 else Vector3.RIGHT).normalized()
		var w := 1.0 if normal.cross(tangent).dot(along) >= 0.0 else -1.0
		tangents.append_array([tangent.x, tangent.y, tangent.z, w])

	## Two triangles, wound so the face is seen from the side its normals point to
	## (Godot draws clockwise faces).
	func quad(a: int, b: int, c: int, d: int) -> void:
		var face := (verts[b] - verts[a]).cross(verts[c] - verts[a])
		if face.dot(normals[a] + normals[c]) > 0.0:
			indices.append_array([a, c, b, a, d, c])
		else:
			indices.append_array([a, b, c, a, c, d])

	func commit(mesh: ArrayMesh, material: Material) -> void:
		if indices.is_empty():
			return
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TANGENT] = tangents
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_TEX_UV2] = uv2s
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = indices
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(mesh.get_surface_count() - 1, material)
