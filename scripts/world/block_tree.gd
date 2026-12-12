class_name BlockTree
extends RefCounted
## Trees made of blocks, like the rest of the world: log blocks for the trunk
## and branches, leaf blocks with see-through gaps for the crown. Every species
## grows its own shape (a round oak, a tall birch, a spruce cone, a cherry with
## wide pink canopies, a willow with hanging strands, a palm with drooping
## arms), and each comes in a few variants.
##
## Cells are on the world's block grid with the trunk's bottom block at
## (0, 0, 0); the mesh is centred so it lines up with the ground blocks when the
## tree stands at the middle of a block.

const LOG := 1
const LEAF := 2
const FRUIT := 3

## kind -> collision boxes (AABB, tree space).
static var _boxes: Dictionary = {}
## kind -> [point, along, radius] where a beehive hangs.
static var _hives: Dictionary = {}
## kind -> how tall the trunk is, in blocks.
static var _heights: Dictionary = {}
static var _materials: Dictionary = {}

var species := ""
var _rng := RandomNumberGenerator.new()
## Vector3i -> LOG / LEAF / FRUIT
var cells: Dictionary = {}
## Vector3i -> axis of a log (0 x, 1 y, 2 z)
var axis: Dictionary = {}
var trunk_height := 5


static func build(kind: String) -> ArrayMesh:
	var t := BlockTree.new()
	t.grow(TreeBuilder.species_of(kind), TreeBuilder.variant_of(kind))
	_boxes[kind] = t.collision_boxes()
	_hives[kind] = t.hive_spot()
	_heights[kind] = t.trunk_height
	return t.mesh(TreeBuilder.variant_of(kind))


static func boxes(kind: String) -> Array:
	if not _boxes.has(kind):
		Art.tree_mesh(kind)
	return _boxes.get(kind, [])


static func hive(kind: String) -> Array:
	if not _hives.has(kind):
		Art.tree_mesh(kind)
	return _hives.get(kind, [])


static func height(kind: String) -> int:
	if not _heights.has(kind):
		Art.tree_mesh(kind)
	return _heights.get(kind, 5)


# ------------------------------------------------------------------ growing

func grow(sp: String, variant: int) -> void:
	species = sp
	_rng.seed = hash("block/%s/%d" % [sp, variant])
	match sp:
		"birch": _round(_rng.randi_range(5, 7), 2, false)
		"apple_tree":
			_round(_rng.randi_range(4, 5), 2, false)
			_apples()
		"maple": _blob(_rng.randi_range(5, 6), 2.7, 2.3)
		"cherry": _cherry()
		"willow": _willow()
		"spruce": _spruce()
		"pine": _pine()
		"palm": _palm()
		_:
			if variant == 2:
				_big_oak()
			else:
				_round(_rng.randi_range(4, 6), 2, false)


func _log(c: Vector3i, ax := 1) -> void:
	cells[c] = LOG
	axis[c] = ax


func _leaf(c: Vector3i) -> void:
	if not cells.has(c):
		cells[c] = LEAF


func _trunk(h: int) -> void:
	trunk_height = h
	for y in h:
		_log(Vector3i(0, y, 0))


## The classic: two wide layers of leaves, two narrow ones on top, corners
## nibbled away at random.
func _round(h: int, r: int, _wide: bool) -> void:
	_trunk(h)
	var top := h
	for y in range(top - 3, top + 1):
		var rr := r if y < top - 1 else 1
		for x in range(-rr, rr + 1):
			for z in range(-rr, rr + 1):
				var corner := absi(x) == rr and absi(z) == rr
				if corner and (y == top or _rng.randf() < 0.5):
					continue
				_leaf(Vector3i(x, y, z))


## A big oak: taller, with a couple of branches each carrying its own crown.
func _big_oak() -> void:
	var h := _rng.randi_range(6, 7)
	_trunk(h)
	_ball(Vector3i(0, h, 0), 2.6, 2.0)
	var turn := _rng.randi() % 4
	for k in 2:
		var d: Vector3i = [Vector3i(1, 0, 0), Vector3i(0, 0, 1), Vector3i(-1, 0, 0), Vector3i(0, 0, -1)][(turn + k * 2) % 4]
		var y := h - 3 + k
		var p := Vector3i(0, y, 0)
		for i in 2:
			p += d
			_log(p, 0 if d.x != 0 else 2)
		p += d + Vector3i.UP
		_log(p)
		_ball(p + Vector3i.UP, 2.1, 1.6)


func _ball(c: Vector3i, rxz: float, ry: float) -> void:
	var rx := ceili(rxz)
	var ryi := ceili(ry)
	for y in range(-ryi, ryi + 1):
		for x in range(-rx, rx + 1):
			for z in range(-rx, rx + 1):
				var d := Vector3(x / rxz, y / ry, z / rxz).length()
				if d <= 1.0 - _rng.randf() * 0.18:
					_leaf(c + Vector3i(x, y, z))


## Maple: a round, full crown.
func _blob(h: int, rxz: float, ry: float) -> void:
	_trunk(h)
	_ball(Vector3i(0, h - 1, 0), rxz, ry)


func _apples() -> void:
	for c: Vector3i in cells.keys():
		if cells[c] == LEAF and not cells.has(c + Vector3i.DOWN) and Vector2(c.x, c.z).length() >= 1.0 and _rng.randf() < 0.35:
			cells[c + Vector3i.DOWN] = FRUIT


## Cherry: a short trunk that splits into two arms, each under a wide, flat
## canopy of blossom with a few petals hanging down.
func _cherry() -> void:
	var h := _rng.randi_range(3, 4)
	_trunk(h)
	var turn := _rng.randi() % 2
	for k in 2:
		var d := Vector3i(1, 0, 0) if (k + turn) % 2 == 0 else Vector3i(0, 0, 1)
		if k == 1:
			d = -d
		var p := Vector3i(0, h - 1, 0)
		var steps := _rng.randi_range(2, 3)
		for i in steps:
			p += d + Vector3i.UP
			_log(p, 0 if d.x != 0 else 2)
		_log(p + Vector3i.UP)
		var c := p + Vector3i(0, 2, 0)
		for y in range(-1, 2):
			var rr := 3 if y < 1 else 2
			for x in range(-rr, rr + 1):
				for z in range(-rr, rr + 1):
					if absi(x) + absi(z) > rr + 1 or (absi(x) + absi(z) == rr + 1 and _rng.randf() < 0.6):
						continue
					_leaf(c + Vector3i(x, y, z))
		# Hanging blossom at the canopy's edge.
		for x in range(-3, 4):
			for z in range(-3, 4):
				var under := c + Vector3i(x, -2, z)
				if cells.get(under + Vector3i.UP, 0) == LEAF and absi(x) + absi(z) >= 2 and _rng.randf() < 0.3:
					_leaf(under)


## Willow: a wide, low dome with long strands hanging from its rim.
func _willow() -> void:
	var h := _rng.randi_range(5, 6)
	_trunk(h)
	for y in range(h - 2, h + 2):
		var rr := 3.4 - maxf(0, y - h) * 1.2
		var ri := ceili(rr)
		for x in range(-ri, ri + 1):
			for z in range(-ri, ri + 1):
				if Vector2(x, z).length() <= rr - _rng.randf() * 0.4:
					_leaf(Vector3i(x, y, z))
	for c: Vector3i in cells.keys():
		if cells[c] != LEAF or c.y != h - 2 or Vector2(c.x, c.z).length() < 2.0:
			continue
		if _rng.randf() < 0.55:
			for i in range(1, _rng.randi_range(2, 4) + 1):
				_leaf(c + Vector3i.DOWN * i)


## Spruce: a tall cone of rings that grow wider down the trunk.
func _spruce() -> void:
	var h := _rng.randi_range(8, 10)
	_trunk(h)
	_leaf(Vector3i(0, h, 0))
	_leaf(Vector3i(0, h + 1, 0))
	var r := 0
	var widest := 3
	for y in range(h - 1, 1, -1):
		var step := h - 1 - y
		r = (step % 2) + mini(step / 2, widest - 1) if step > 0 else 1
		for x in range(-r, r + 1):
			for z in range(-r, r + 1):
				if absi(x) + absi(z) > r + (1 if r >= 2 else 0):
					continue
				_leaf(Vector3i(x, y, z))


## Pine: a long bare trunk with a small, high crown.
func _pine() -> void:
	var h := _rng.randi_range(9, 11)
	_trunk(h)
	_leaf(Vector3i(0, h, 0))
	var rings := [1, 2, 1, 2, 1]
	for i in rings.size():
		var y := h - 1 - i
		var r: int = rings[i]
		for x in range(-r, r + 1):
			for z in range(-r, r + 1):
				if absi(x) + absi(z) > r + (1 if r == 2 else 0):
					continue
				_leaf(Vector3i(x, y, z))


## Palm: a trunk that leans once partway up, and long leaf arms that droop.
func _palm() -> void:
	var h := _rng.randi_range(6, 7)
	var lean: Vector3i = [Vector3i(1, 0, 0), Vector3i(0, 0, 1), Vector3i(-1, 0, 0), Vector3i(0, 0, -1)][_rng.randi() % 4]
	var p := Vector3i.ZERO
	for y in h:
		p = Vector3i(p.x, y, p.z)
		if y == h / 2:
			p += lean
		_log(p)
	trunk_height = h
	var top := p + Vector3i.UP
	_leaf(top)
	for d: Vector3i in [Vector3i(1, 0, 0), Vector3i(-1, 0, 0), Vector3i(0, 0, 1), Vector3i(0, 0, -1)]:
		_leaf(top + d)
		_leaf(top + d * 2)
		_leaf(top + d * 3 + Vector3i.DOWN)
		_leaf(top + d * 3 + Vector3i.DOWN * 2)
	for d: Vector3i in [Vector3i(1, 0, 1), Vector3i(-1, 0, 1), Vector3i(1, 0, -1), Vector3i(-1, 0, -1)]:
		_leaf(top + d)
		_leaf(top + d * 2 + Vector3i.DOWN)
	# Coconuts tucked under the crown.
	for d: Vector3i in [Vector3i(1, 0, 0), Vector3i(0, 0, -1)]:
		cells[p + d] = FRUIT


# ------------------------------------------------------------------ meshing

const FACES := [
	[Vector3i(1, 0, 0), Vector3(1, 0, 0)], [Vector3i(-1, 0, 0), Vector3(-1, 0, 0)],
	[Vector3i(0, 1, 0), Vector3(0, 1, 0)], [Vector3i(0, -1, 0), Vector3(0, -1, 0)],
	[Vector3i(0, 0, 1), Vector3(0, 0, 1)], [Vector3i(0, 0, -1), Vector3(0, 0, -1)],
]


func mesh(variant: int) -> ArrayMesh:
	var side := TreeBuilder._Surface.new()
	var ends := TreeBuilder._Surface.new()
	var leaves := TreeBuilder._Surface.new()
	var fruit := TreeBuilder._Surface.new()
	for c: Vector3i in cells:
		var kind: int = cells[c]
		if kind == LOG:
			_log_cube(c, side, ends)
		elif kind == LEAF:
			_leaf_cube(c, leaves)
		else:
			_fruit_cube(c, fruit)
	var m := ArrayMesh.new()
	side.commit(m, log_material("log_" + _wood()))
	ends.commit(m, log_material("log_%s_top" % _wood()))
	var tints: Array = TreeBuilder.SPECIES.get(species, TreeBuilder.SPECIES["oak"])["tints"]
	var tint: Color = tints[variant % tints.size()]
	# Keep the variants close to the drawn colours; they only nudge them.
	tint = Color(1, 1, 1).lerp(tint, 0.5)
	leaves.commit(m, TreeBuilder.leaf_material("leafblock_" + species, tint))
	fruit.commit(m, _fruit_material())
	return m


func _wood() -> String:
	return species


## How much sky a cell sees: leaves above shade the ones below.
func _light(c: Vector3i) -> float:
	var above := 0
	for i in range(1, 6):
		var k: int = cells.get(c + Vector3i.UP * i, 0)
		if k == LEAF or k == LOG:
			above += 1
	return clampf(1.0 - above * 0.13, 0.45, 1.0)


func _quad(s: TreeBuilder._Surface, c: Vector3i, normal: Vector3, shade: Color, inset := 0.0) -> void:
	# The cube's face on the side `normal` points to, centred on x/z so the
	# block grid lines up (the tree's origin is the middle of its bottom block).
	var centre := Vector3(c.x, c.y + 0.5, c.z) + normal * (0.5 - inset)
	var up := Vector3.UP if absf(normal.y) < 0.5 else Vector3.FORWARD
	var right := up.cross(normal)
	var first := s.verts.size()
	for v: Array in [[-1, 1, Vector2(0, 0)], [1, 1, Vector2(1, 0)], [1, -1, Vector2(1, 1)], [-1, -1, Vector2(0, 1)]]:
		var pos: Vector3 = centre + right * 0.5 * (v[0] as float) + up * 0.5 * (v[1] as float)
		s.add(pos, normal, v[2], shade, 0.0, right)
	s.quad(first, first + 1, first + 2, first + 3)


func _log_cube(c: Vector3i, side: TreeBuilder._Surface, ends: TreeBuilder._Surface) -> void:
	var ax: int = axis.get(c, 1)
	var light := _light(c)
	for f: Array in FACES:
		var d: Vector3i = f[0]
		if cells.get(c + d, 0) == LOG:
			continue
		var n: Vector3 = f[1]
		var along := absf(n[ax]) > 0.5
		var shade := Color(1, 1, 1, light)
		if along:
			_quad(ends, c, n, shade)
		elif ax == 1:
			_quad(side, c, n, shade)
		else:
			_quad_rotated(side, c, n, shade, ax)


## A log lying on its side: its bark grain runs along it.
func _quad_rotated(s: TreeBuilder._Surface, c: Vector3i, normal: Vector3, shade: Color, ax: int) -> void:
	var centre := Vector3(c.x, c.y + 0.5, c.z) + normal * 0.5
	var up := Vector3(1, 0, 0) if ax == 0 else Vector3(0, 0, 1)
	var right := up.cross(normal)
	var first := s.verts.size()
	for v: Array in [[-1, 1, Vector2(0, 0)], [1, 1, Vector2(1, 0)], [1, -1, Vector2(1, 1)], [-1, -1, Vector2(0, 1)]]:
		var pos: Vector3 = centre + right * 0.5 * (v[0] as float) + up * 0.5 * (v[1] as float)
		s.add(pos, normal, v[2], shade, 0.0, right)
	s.quad(first, first + 1, first + 2, first + 3)


func _leaf_cube(c: Vector3i, s: TreeBuilder._Surface) -> void:
	var light := _light(c)
	for f: Array in FACES:
		var d: Vector3i = f[0]
		var next: int = cells.get(c + d, 0)
		if next == LOG:
			continue
		var n: Vector3 = f[1]
		if next == LEAF:
			# Leaves see through to the leaves behind, like Minecraft's fancy
			# leaves; the plane between two leaf blocks is drawn once.
			if d.x + d.y + d.z < 0:
				continue
		var shade := Color(1, 1, 1, light * (0.85 if next == LEAF else 1.0))
		_quad(s, c, n, shade)


func _fruit_cube(c: Vector3i, s: TreeBuilder._Surface) -> void:
	var coconut := species == "palm"
	var size := 0.4 if coconut else 0.26
	var col: Color = Color(0.42, 0.3, 0.18) if coconut else [Color(0.82, 0.16, 0.14), Color(0.9, 0.3, 0.14)][(c.x + c.z) & 1]
	var centre := Vector3(c.x, c.y + 1.0 - size * 0.5 - 0.02, c.z)
	if not coconut:
		# An apple hangs from the leaf above on a little stalk.
		centre.y = c.y + 1.0 - size * 0.5 - 0.1
	for f: Array in FACES:
		var n: Vector3 = f[1]
		var up := Vector3.UP if absf(n.y) < 0.5 else Vector3.FORWARD
		var right := up.cross(n)
		var first := s.verts.size()
		for v: Array in [[-1, 1], [1, 1], [1, -1], [-1, -1]]:
			var pos: Vector3 = centre + n * size * 0.5 + right * size * 0.5 * (v[0] as float) + up * size * 0.5 * (v[1] as float)
			var shade: Color = col * (1.1 if n.y > 0.5 else 1.0)
			s.add(pos, n, Vector2.ZERO, shade, 0.0, right)
		s.quad(first, first + 1, first + 2, first + 3)
	if not coconut:
		var stalk := Color(0.36, 0.26, 0.16)
		var top := centre + Vector3.UP * size * 0.5
		for n: Vector3 in [Vector3(1, 0, 0), Vector3(0, 0, 1)]:
			var right := Vector3.UP.cross(n)
			var first := s.verts.size()
			for v: Array in [[-1, 1], [1, 1], [1, -1], [-1, -1]]:
				var pos: Vector3 = top + Vector3.UP * 0.05 + right * 0.025 * (v[0] as float) + Vector3.UP * 0.05 * (v[1] as float)
				s.add(pos, n, Vector2.ZERO, stalk, 0.0, right)
			s.quad(first, first + 1, first + 2, first + 3)
			s.quad(first + 3, first + 2, first + 1, first)


static func log_material(texture_name: String) -> StandardMaterial3D:
	if _materials.has(texture_name):
		return _materials[texture_name]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://textures/%s.png" % texture_name)
	if ResourceLoader.exists("res://textures/%s_n.png" % texture_name):
		m.normal_enabled = true
		m.normal_texture = load("res://textures/%s_n.png" % texture_name)
		m.normal_scale = 0.8
	m.roughness = 0.9
	m.vertex_color_use_as_albedo = true
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_materials[texture_name] = m
	return m


static func _fruit_material() -> StandardMaterial3D:
	if _materials.has("fruit"):
		return _materials["fruit"]
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.5
	_materials["fruit"] = m
	return m


# -------------------------------------------------------------- collisions

## Boxes covering the trunk and crown, merged into as few as it takes, so you
## can stand on a tree and the leaves stop you like solid blocks.
func collision_boxes() -> Array:
	var solid := {}
	for c: Vector3i in cells:
		if cells[c] != FRUIT:
			solid[c] = true
	var out: Array = []
	var used := {}
	var keys: Array = solid.keys()
	keys.sort_custom(func(a: Vector3i, b: Vector3i) -> bool: return [a.y, a.z, a.x] < [b.y, b.z, b.x])
	for c: Vector3i in keys:
		if used.has(c):
			continue
		# Grow along x, then z, then y while every cell is free and solid.
		var size := Vector3i.ONE
		while _all(solid, used, c, size + Vector3i(1, 0, 0)):
			size.x += 1
		while _all(solid, used, c, size + Vector3i(0, 0, 1)):
			size.z += 1
		while _all(solid, used, c, size + Vector3i(0, 1, 0)):
			size.y += 1
		for x in size.x:
			for y in size.y:
				for z in size.z:
					used[c + Vector3i(x, y, z)] = true
		out.append(AABB(Vector3(c.x - 0.5, c.y, c.z - 0.5), Vector3(size)))
	return out


func _all(solid: Dictionary, used: Dictionary, c: Vector3i, size: Vector3i) -> bool:
	for x in size.x:
		for y in size.y:
			for z in size.z:
				var k := c + Vector3i(x, y, z)
				if not solid.has(k) or used.has(k):
					return false
	return true


## A leaf block's underside a little out from the trunk, low enough to see:
## where a beehive hangs, like a bee nest under a branch.
func hive_spot() -> Array:
	var best: Array = []
	var best_score := -INF
	for c: Vector3i in cells:
		if cells[c] == FRUIT or cells.has(c + Vector3i.DOWN) or cells.has(c + Vector3i.DOWN * 2):
			continue
		var out := Vector2(c.x, c.z).length()
		if out < 0.9 or c.y < 2 or c.y > 5:
			continue
		var score := -absf(c.y - 3.0) - absf(out - 1.4) + (1.0 if cells[c] == LOG else 0.0)
		if score > best_score:
			best_score = score
			var along := Vector3(1, 0, 0) if absi(c.x) >= absi(c.z) else Vector3(0, 0, 1)
			best = [Vector3(c.x, c.y + 0.08, c.z), along, 0.0]
	return best
