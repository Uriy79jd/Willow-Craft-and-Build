class_name TerrainGenerator
extends RefCounted
## Turns a world seed into a random world made of 1 m blocks, like Minecraft:
## oceans and beaches, rolling meadows, forests, rivers and lakes, snowy
## mountains, and solid ground all the way down to an unbreakable floor, with
## ore in the stone. Trees, bushes, flowers and rocks stay soft and rounded on
## top of the blocks, which is our own spin on the look.
##
## Every block is one grid cell: cell (x, y, z) fills x..x+1, y..y+1, z..z+1,
## the same grid the building pieces use. Water is made of blocks too (see
## World for how it flows).
## Pure data with no nodes, so it's safe on worker threads.

const CHUNK_SIZE := 16
## Water fills every open cell below this height (cells y < SEA_LEVEL).
const SEA_LEVEL := 0.0
const SNOW_LINE := 27.0
## The unbreakable floor of the world.
const WORLD_BOTTOM := -400

## Water levels: 1..7 flowing (7 next to its source), 8 a still source block,
## 9 water falling down from above.
const WATER_SOURCE := 8
const WATER_FALLING := 9

## GRASS_GRAZED and GRASS_BALD are grass blocks animals have nibbled: patchy,
## then mostly bare. They grow back over time.
enum Block { AIR, GRASS, DIRT, STONE, SAND, BEDROCK, COAL, COPPER, IRON, GOLD, SNOW, GRASS_GRAZED, GRASS_BALD }
## What breaking a block gives you.
const BLOCK_ITEMS := {
	Block.GRASS: &"soil", Block.GRASS_GRAZED: &"soil", Block.GRASS_BALD: &"soil", Block.DIRT: &"soil", Block.SNOW: &"soil", Block.STONE: &"stone",
	Block.SAND: &"sand", Block.BEDROCK: &"bedrock", Block.COAL: &"coal",
	Block.COPPER: &"copper_ore", Block.IRON: &"iron_ore", Block.GOLD: &"gold_ore",
}
## Which block an item places.
const ITEM_BLOCKS := { &"soil": Block.DIRT, &"sand": Block.SAND, &"stone": Block.STONE }

enum Ore { NONE, COAL, COPPER, IRON, GOLD }
const ORE_ITEMS := [&"", &"coal", &"copper_ore", &"iron_ore", &"gold_ore"]
const ORE_BLOCKS := [Block.STONE, Block.COAL, Block.COPPER, Block.IRON, Block.GOLD]
## Props that can be shaken and chopped.
## Every tree kind, as "<species>_v<variant>" (see TreeBuilder).
static var TREE_KINDS: Array[String] = TreeBuilder.all_kinds()

var _seed: int
var _continent := FastNoiseLite.new()
var _hills := FastNoiseLite.new()
var _detail := FastNoiseLite.new()
var _ridges := FastNoiseLite.new()
var _river := FastNoiseLite.new()
var _moisture := FastNoiseLite.new()
var _temperature := FastNoiseLite.new()
var _flowers := FastNoiseLite.new()
var _biome := FastNoiseLite.new()
var _islands := FastNoiseLite.new()
var _ores: Array[FastNoiseLite] = []


## Grass tuft colours, matching the terrain shader's dry and lush tints.
const GRASS_DRY := Color(1.08, 1.03, 0.78)
const GRASS_LUSH := Color(0.8, 0.96, 0.86)


func _init(world_seed: int) -> void:
	_seed = world_seed
	_setup(_continent, 0, 0.0011, 4)
	_setup(_hills, 1, 0.0045, 4)
	_setup(_detail, 2, 0.035, 2)
	_setup(_ridges, 3, 0.0032, 4)
	_ridges.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_setup(_river, 4, 0.0017, 2)
	_setup(_moisture, 5, 0.0025, 2)
	_setup(_temperature, 6, 0.0016, 2)
	_setup(_flowers, 7, 0.06, 1)
	_setup(_biome, 8, 0.0021, 3)
	_setup(_islands, 9, 0.0065, 3)
	for i in 4:
		var ore := FastNoiseLite.new()
		_setup(ore, 20 + i, 0.11, 1)
		_ores.append(ore)


func _setup(noise: FastNoiseLite, offset: int, frequency: float, octaves: int) -> void:
	noise.seed = _seed + offset * 7919
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = frequency
	noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	noise.fractal_octaves = octaves


## How far inland a spot is: 0 = open sea, 1 = deep inland.
func inland(x: float, z: float) -> float:
	return smoothstep(-0.3, 0.35, _continent.get_noise_2d(x, z))


## 1 in the middle of a river, fading to 0 at its banks.
func river_amount(x: float, z: float) -> float:
	var r := absf(_river.get_noise_2d(x, z))
	return 1.0 - smoothstep(0.018, 0.055, r)


## How much a spot is open plains and how much it is forest, each 0..1.
## Plains are flat open fields with flowers and the odd lone tree; forests
## are thick with trees. Everything between is gentle meadow.
func lands(x: float, z: float) -> Vector2:
	var b := _biome.get_noise_2d(x, z)
	return Vector2(1.0 - smoothstep(-0.28, -0.08, b), smoothstep(0.04, 0.22, b))


## How much of an island rises out of the open sea here, 0..1.
func island_amount(x: float, z: float) -> float:
	var sea := 1.0 - smoothstep(0.02, 0.22, inland(x, z))
	return smoothstep(0.26, 0.52, _islands.get_noise_2d(x, z)) * sea


## The name of the kind of land at a spot, for the map and for tests.
func land_name(x: float, z: float) -> String:
	var top := column_top(floori(x), floori(z))
	if top < int(SEA_LEVEL) - 3:
		return "ocean"
	if island_amount(x, z) > 0.3:
		return "island"
	if top < int(SEA_LEVEL) + 2:
		return "beach"
	if top >= 20:
		return "mountains"
	var l := lands(x, z)
	if l.x > 0.6:
		return "plains"
	if l.y > 0.6:
		return "forest"
	return "meadow"


## Smooth ground height at a point, before it's cut into blocks.
func base_height(x: float, z: float) -> float:
	var land := inland(x, z)
	var kinds := lands(x, z)
	var h := _hills.get_noise_2d(x, z)
	# Plains flatten the hills right down into wide open fields.
	var hills := signf(h) * pow(absf(h), 1.4) * 16.0 * lerpf(1.0, 0.18, kinds.x)
	# Mountains rise only well inland, from a ridged noise for soft peaks.
	var ridge := _ridges.get_noise_2d(x, z) * 0.5 + 0.5
	var mountains := pow(ridge, 2.6) * 46.0 * smoothstep(0.55, 0.9, land) * (1.0 - kinds.x * 0.85)
	var height := 2.8 + hills + mountains + _detail.get_noise_2d(x, z) * 0.7 * (1.0 - kinds.x * 0.6)
	# Toward the sea, ease down to a sandy shelf and then the deep ocean floor.
	height = lerpf(-14.0 + hills * 0.25, height, smoothstep(0.0, 0.3, land))
	# Islands poke up out of the open sea, with sandy shores and a grassy middle.
	var isle := island_amount(x, z)
	if isle > 0.0:
		height = maxf(height, lerpf(-14.0, 5.5 + _detail.get_noise_2d(x, z) * 1.5, isle))
	# Rivers carve valleys through the lowlands, about three blocks deep.
	var river := river_amount(x, z) * smoothstep(0.1, 0.3, land) * (1.0 - smoothstep(0.6, 0.85, land))
	height = lerpf(height, minf(height, -2.6), river)
	return height


## The y of the highest untouched ground block in a column of cells.
func column_top(x: int, z: int) -> int:
	return floori(base_height(x + 0.5, z + 0.5))


func moisture(x: float, z: float) -> float:
	return _moisture.get_noise_2d(x, z) * 0.5 + 0.5


func temperature(x: float, z: float, height: float) -> float:
	return clampf(_temperature.get_noise_2d(x, z) * 0.5 + 0.5 - maxf(height - 12.0, 0.0) * 0.015, 0.0, 1.0)


## How much of each ore shows at a spot (coal, copper, iron, gold), 0..1.
## Coal is shallow and common, copper sits in the middle, iron is everywhere
## but richest under mountains, and gold only turns up deep down.
func ore_weights(x: float, y: float, z: float, depth: float, surface: float) -> Vector4:
	if depth < 2.0 or y <= WORLD_BOTTOM + 1:
		return Vector4.ZERO
	var w := Vector4.ZERO
	if y > -140.0:
		w.x = _vein(0, x, y, z, 0.5)
	if y > -220.0 and y < 30.0:
		w.y = _vein(1, x, y, z, 0.6)
	if y > -320.0:
		w.z = _vein(2, x, y, z, 0.5 if surface > 18.0 else 0.6)
	if y < -150.0:
		w.w = _vein(3, x, y, z, 0.64)
	return w


func _vein(index: int, x: float, y: float, z: float, threshold: float) -> float:
	return smoothstep(threshold, threshold + 0.06, _ores[index].get_noise_3d(x, y, z))


## Which ore (if any) is in the stone at a spot.
func ore_at(pos: Vector3) -> Ore:
	return _ore_in_cell(floori(pos.x), floori(pos.y), floori(pos.z), column_top(floori(pos.x), floori(pos.z)))


func _ore_in_cell(x: int, y: int, z: int, top: int) -> Ore:
	var w := ore_weights(x + 0.5, y + 0.5, z + 0.5, top - y, top)
	var best := Ore.NONE
	var best_w := 0.5
	for i in 4:
		if w[i] > best_w:
			best_w = w[i]
			best = (i + 1) as Ore
	return best


## The untouched block in a cell. `top` is the column's highest ground block
## and `steep` how many blocks the column stands above or below its neighbours.
func base_block(x: int, y: int, z: int, top: int, steep: int) -> int:
	if y > top:
		return Block.AIR
	if y <= WORLD_BOTTOM:
		return Block.BEDROCK
	var depth := top - y
	# Beaches and the sea floor are sand.
	if top <= int(SEA_LEVEL) + 1 and depth < 3:
		return Block.SAND
	if depth == 0:
		if top + _detail.get_noise_2d(x, z) * 3.0 >= SNOW_LINE:
			return Block.SNOW
		return Block.STONE if steep >= 3 else Block.GRASS
	if depth <= 3:
		return Block.STONE if steep >= 4 else Block.DIRT
	return ORE_BLOCKS[_ore_in_cell(x, y, z, top)]


## The untouched water level in a cell (a source below sea level, else none).
static func base_water(y: int, top: int) -> int:
	return WATER_SOURCE if y < int(SEA_LEVEL) and y > top else 0


## A good place to start: dry land, not too steep or high, near the origin.
## Returns the middle of the top of a grass block.
func find_spawn() -> Vector3:
	for ring in range(0, 60):
		var steps := maxi(1, ring * 6)
		for i in steps:
			var angle := TAU * i / steps
			var x := floori(cos(angle) * ring * 12.0)
			var z := floori(sin(angle) * ring * 12.0)
			var h := column_top(x, z)
			if h > 2 and h < 12 and absi(column_top(x + 1, z) - h) <= 1 and absi(column_top(x, z + 1) - h) <= 1 \
					and absi(column_top(x - 1, z) - h) <= 1 and absi(column_top(x, z - 1) - h) <= 1:
				return Vector3(x + 0.5, h + 1, z + 0.5)
	return Vector3(0.5, column_top(0, 0) + 1, 0.5)


## The lowest and highest chunk layer (y) the ground surface touches in a column.
func surface_layers(column: Vector2i) -> Vector2i:
	var n := CHUNK_SIZE
	var lo := INF
	var hi := -INF
	for sz in 3:
		for sx in 3:
			var h := base_height(column.x * n + sx * n * 0.5, column.y * n + sz * n * 0.5)
			lo = minf(lo, h)
			hi = maxf(hi, h)
	if lo < SEA_LEVEL:
		hi = maxf(hi, SEA_LEVEL + 1.0) # the chunk holding the water surface
	return Vector2i(floori((lo - 3.0) / n), floori((hi + 2.0) / n))


## Column tops for a chunk and a one-cell rim around it: index (k * s + i) with
## s = CHUNK_SIZE + 2, i and k from 0 (the rim at -1) to s - 1.
func chunk_tops(coord: Vector3i) -> PackedInt32Array:
	var n := CHUNK_SIZE
	var s := n + 2
	var tops := PackedInt32Array()
	tops.resize(s * s)
	for k in s:
		for i in s:
			tops[k * s + i] = column_top(coord.x * n + i - 1, coord.z * n + k - 1)
	return tops


# ------------------------------------------------------------------ meshing

## For each face: normal, then the two axes across it (u, v).
const _FACES := [
	[Vector3i(1, 0, 0), Vector3i(0, 0, 1), Vector3i(0, 1, 0)],
	[Vector3i(-1, 0, 0), Vector3i(0, 0, 1), Vector3i(0, 1, 0)],
	[Vector3i(0, 1, 0), Vector3i(1, 0, 0), Vector3i(0, 0, 1)],
	[Vector3i(0, -1, 0), Vector3i(1, 0, 0), Vector3i(0, 0, 1)],
	[Vector3i(0, 0, 1), Vector3i(1, 0, 0), Vector3i(0, 1, 0)],
	[Vector3i(0, 0, -1), Vector3i(1, 0, 0), Vector3i(0, 1, 0)],
]
const _QUAD := [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 1)]
## Corner shade from how many blocks crowd it (Minecraft's soft corner shadows).
const _AO := [0.5, 0.68, 0.84, 1.0]


## The block id in an edited cell, or -1 when the cell is untouched.
static func edited_block(edits: Dictionary, cell: Vector3i) -> int:
	var n := CHUNK_SIZE
	var owner := Vector3i(floori(float(cell.x) / n), floori(float(cell.y) / n), floori(float(cell.z) / n))
	var chunk_edits: Dictionary = edits.get(owner, {})
	return chunk_edits.get(cell, -1)


## Builds everything a chunk needs. Runs on a worker thread.
## `edits` maps chunk coord -> { cell: block id } and `water` maps chunk
## coord -> { cell: water level }; neither may change while this runs (the
## World only ever swaps in new copies).
func generate_chunk(coord: Vector3i, edits: Dictionary, water: Dictionary = {}) -> Dictionary:
	var n := CHUNK_SIZE
	var s := n + 2
	var origin := coord * n
	var result := { "coord": coord, "empty": true, "props": {} }
	var tops := chunk_tops(coord)
	var lo := 1 << 30
	var hi := -(1 << 30)
	for t in tops:
		lo = mini(lo, t)
		hi = maxi(hi, t)

	var touched := false
	var wet := false
	for dz in range(-1, 2):
		for dy in range(-1, 2):
			for dx in range(-1, 2):
				var near := coord + Vector3i(dx, dy, dz)
				if not (edits.get(near, {}) as Dictionary).is_empty():
					touched = true
				if not (water.get(near, {}) as Dictionary).is_empty():
					wet = true

	if lo < origin.y + n + 2 and hi >= origin.y - 2:
		result["props"] = _scatter_props(coord, edits, tops)

	var maybe_water := wet or (origin.y < int(SEA_LEVEL) and lo < mini(int(SEA_LEVEL), origin.y + n) - 1)
	if maybe_water:
		_add_water(result, coord, tops, edits, water)

	var solid_all := lo > origin.y + n and origin.y - 1 > WORLD_BOTTOM
	var air_all := hi < origin.y - 1
	if not touched and (solid_all or air_all):
		return result

	# Which cells are solid, from one before the chunk to one after.
	var solid := PackedByteArray()
	solid.resize(s * s * s)
	var any_solid := false
	var any_air := false
	for k in s:
		for j in s:
			var y := origin.y + j - 1
			for i in s:
				var is_solid := y <= tops[k * s + i]
				if touched:
					var e := edited_block(edits, origin + Vector3i(i - 1, j - 1, k - 1))
					if e >= 0:
						is_solid = e != Block.AIR
				solid[(k * s + j) * s + i] = 1 if is_solid else 0
				if is_solid:
					any_solid = true
				else:
					any_air = true
	if not (any_solid and any_air):
		return result

	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var tangents := PackedFloat32Array()
	var uv := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	var faces := PackedVector3Array()
	for k in range(1, n + 1):
		for j in range(1, n + 1):
			for i in range(1, n + 1):
				if solid[(k * s + j) * s + i] == 0:
					continue
				var block := -1
				for face: Array in _FACES:
					var nrm: Vector3i = face[0]
					if solid[((k + nrm.z) * s + (j + nrm.y)) * s + (i + nrm.x)] == 1:
						continue
					if block < 0:
						block = _block_for_mesh(origin, i, j, k, tops, s, edits, touched)
					_add_face(Vector3i(i - 1, j - 1, k - 1), face, block, solid, s, origin, verts, normals, tangents, uv, colors, indices, faces)
	if indices.is_empty():
		return result
	result["empty"] = false
	result["vertices"] = verts
	result["normals"] = normals
	result["tangents"] = tangents
	result["uv"] = uv
	result["colors"] = colors
	result["indices"] = indices
	result["faces"] = faces
	return result


func _block_for_mesh(origin: Vector3i, i: int, j: int, k: int, tops: PackedInt32Array, s: int, edits: Dictionary, touched: bool) -> int:
	var cell := origin + Vector3i(i - 1, j - 1, k - 1)
	if touched:
		var e := edited_block(edits, cell)
		if e >= 0:
			return e
	var top := tops[k * s + i]
	var steep := 0
	for o: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
		steep = maxi(steep, absi(tops[(k + o.y) * s + i + o.x] - top))
	return base_block(cell.x, cell.y, cell.z, top, steep)


## One square face of a block, with soft shading in the corners.
func _add_face(cell: Vector3i, face: Array, block: int, solid: PackedByteArray, s: int, origin: Vector3i,
		verts: PackedVector3Array, normals: PackedVector3Array, tangents: PackedFloat32Array, uv: PackedVector2Array,
		colors: PackedColorArray, indices: PackedInt32Array, faces: PackedVector3Array) -> void:
	var nrm: Vector3i = face[0]
	var u: Vector3i = face[1]
	var v: Vector3i = face[2]
	var plane := Vector3(cell) + (Vector3(nrm) if nrm.x + nrm.y + nrm.z > 0 else Vector3.ZERO)
	var out := cell + nrm + Vector3i.ONE # the cell in front, in solid-array coordinates
	var wet := moisture(origin.x + cell.x, origin.z + cell.z)
	var tangent := Vector3(0, 0, 1) if nrm.x != 0 else Vector3(1, 0, 0)
	var base := verts.size()
	var ao := PackedFloat32Array()
	ao.resize(4)
	for q in 4:
		var c: Vector2i = _QUAD[q]
		var su := u * (1 if c.x == 1 else -1)
		var sv := v * (1 if c.y == 1 else -1)
		var a := _solid_at(solid, s, out + su)
		var b := _solid_at(solid, s, out + sv)
		var corner := _solid_at(solid, s, out + su + sv)
		var level := 0 if (a and b) else 3 - int(a) - int(b) - int(corner)
		ao[q] = _AO[level]
		verts.append(plane + Vector3(u) * c.x + Vector3(v) * c.y)
		normals.append(Vector3(nrm))
		tangents.append_array([tangent.x, tangent.y, tangent.z, 1.0])
		uv.append(Vector2(block, wet))
		colors.append(Color(ao[q], ao[q], ao[q], 1.0))
	# Split the square along the brighter diagonal so shading looks even.
	var order := [0, 1, 2, 0, 2, 3] if ao[0] + ao[2] >= ao[1] + ao[3] else [1, 2, 3, 1, 3, 0]
	for t in 2:
		_add_tri(indices, verts, Vector3(nrm), base + order[t * 3], base + order[t * 3 + 1], base + order[t * 3 + 2], faces)


static func _solid_at(solid: PackedByteArray, s: int, p: Vector3i) -> bool:
	if p.x < 0 or p.y < 0 or p.z < 0 or p.x >= s or p.y >= s or p.z >= s:
		return false
	return solid[(p.z * s + p.y) * s + p.x] == 1


## Adds a triangle facing the way of `normal` (also to the collision faces).
static func _add_tri(indices: PackedInt32Array, verts: PackedVector3Array, normal: Vector3, a: int, b: int, c: int, faces: PackedVector3Array) -> void:
	var face := (verts[a] - verts[c]).cross(verts[a] - verts[b])
	if face.dot(normal) < 0.0:
		var t := b
		b = c
		c = t
	indices.append(a); indices.append(b); indices.append(c)
	faces.append(verts[a]); faces.append(verts[b]); faces.append(verts[c])


# -------------------------------------------------------------------- water

## Water level in a cell (0 = none), from the snapshots. `top` is the
## column's untouched top block.
static func water_level(cell: Vector3i, top: int, edits: Dictionary, water: Dictionary) -> int:
	var e := edited_block(edits, cell)
	if e > 0 or (e < 0 and cell.y <= top):
		return 0 # solid ground
	var n := CHUNK_SIZE
	var owner := Vector3i(floori(float(cell.x) / n), floori(float(cell.y) / n), floori(float(cell.z) / n))
	var chunk_water: Dictionary = water.get(owner, {})
	if chunk_water.has(cell):
		return chunk_water[cell]
	return base_water(cell.y, top)


## Top of the water in a cell, 0..1 of the block.
## Deepest water the surface colour tells apart, in blocks.
const WATER_DEPTH_MAX := 12


static func water_height(level: int) -> float:
	if level >= WATER_SOURCE:
		return 0.875
	return maxf(0.12, level / 8.0 * 0.875)


## Water blocks: a top that slopes down as it flows away from its source, and
## sides wherever it meets air. Safe to call on any thread.
func _add_water(result: Dictionary, coord: Vector3i, tops: PackedInt32Array, edits: Dictionary, water: Dictionary) -> void:
	var data := build_water(coord, tops, edits, water)
	for key in data:
		result[key] = data[key]


## Just the water mesh of a chunk (used when water flows, on the main thread).
func build_water(coord: Vector3i, tops: PackedInt32Array, edits: Dictionary, water: Dictionary) -> Dictionary:
	var n := CHUNK_SIZE
	var s := n + 2
	var origin := coord * n
	var levels := {} # local cell -> level, for this chunk plus a one-cell rim
	var get_level := func(local: Vector3i) -> int:
		if levels.has(local):
			return levels[local]
		var top := 0
		if local.x >= -1 and local.z >= -1 and local.x <= n and local.z <= n:
			top = tops[(local.z + 1) * s + local.x + 1]
		else:
			top = column_top(origin.x + local.x, origin.z + local.z)
		var l := water_level(origin + local, top, edits, water)
		levels[local] = l
		return l
	# Cells that can hold water: under the sea, plus any that flowing water reached.
	var cells := {}
	for k in n:
		for i in n:
			var top := tops[(k + 1) * s + i + 1]
			for y in range(maxi(top + 1, origin.y), mini(int(SEA_LEVEL), origin.y + n)):
				cells[Vector3i(i, y - origin.y, k)] = true
	for c: Vector3i in (water.get(coord, {}) as Dictionary):
		cells[c - origin] = true
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var indices := PackedInt32Array()
	var colors := PackedColorArray()
	# How deep the water runs under a cell, in blocks (0 where there's none),
	# so the surface can tint shallow water turquoise and deep water blue.
	var depths := {}
	var depth_at := func(local: Vector3i) -> float:
		if depths.has(local):
			return depths[local]
		var d := 0
		while d < WATER_DEPTH_MAX and get_level.call(local + Vector3i(0, -d, 0)) > 0:
			d += 1
		depths[local] = float(d)
		return float(d)
	for local: Vector3i in cells:
		var level: int = get_level.call(local)
		if level <= 0:
			continue
		var above: int = get_level.call(local + Vector3i.UP)
		# Corner heights: each corner averages the water around it.
		var corner := PackedFloat32Array()
		corner.resize(4)
		for q in 4:
			var c: Vector2i = _QUAD[q]
			var total := 0.0
			var count := 0
			var full := above > 0
			for dz in range(c.y - 1, c.y + 1):
				for dx in range(c.x - 1, c.x + 1):
					var p := local + Vector3i(dx, 0, dz)
					var l: int = get_level.call(p)
					if l > 0:
						if get_level.call(p + Vector3i.UP) > 0:
							full = true
						total += water_height(l)
						count += 1
			corner[q] = 1.0 if full else total / maxi(count, 1)
		var p0 := Vector3(local)
		var top_pts := [p0 + Vector3(0, corner[0], 0), p0 + Vector3(1, corner[1], 0), p0 + Vector3(1, corner[2], 1), p0 + Vector3(0, corner[3], 1)]
		if above <= 0:
			_water_quad(verts, normals, indices, top_pts, Vector3.UP)
			# Each corner averages the depth of the four columns around it, so
			# the colour fades smoothly toward the shore.
			for q in 4:
				var c: Vector2i = _QUAD[q]
				var sum := 0.0
				for dz in range(c.y - 1, c.y + 1):
					for dx in range(c.x - 1, c.x + 1):
						sum += depth_at.call(local + Vector3i(dx, 0, dz))
				colors.append(Color(sum / 4.0 / WATER_DEPTH_MAX, 0, 0, 1))
		if get_level.call(local + Vector3i.DOWN) <= 0 and not _cell_solid_local(local + Vector3i.DOWN, origin, tops, s, edits):
			_water_quad(verts, normals, indices, [p0, p0 + Vector3(1, 0, 0), p0 + Vector3(1, 0, 1), p0 + Vector3(0, 0, 1)], Vector3.DOWN)
			for q in 4:
				colors.append(Color(1.0 / WATER_DEPTH_MAX, 0, 0, 1))
		# Sides against open air.
		for side: Array in [[Vector3i(0, 0, -1), 0, 1], [Vector3i(1, 0, 0), 1, 2], [Vector3i(0, 0, 1), 2, 3], [Vector3i(-1, 0, 0), 3, 0]]:
			var d: Vector3i = side[0]
			var nb := local + d
			if get_level.call(nb) > 0 or _cell_solid_local(nb, origin, tops, s, edits):
				continue
			var a: Vector3 = top_pts[side[1]]
			var b: Vector3 = top_pts[side[2]]
			_water_quad(verts, normals, indices, [Vector3(a.x, p0.y, a.z), Vector3(b.x, p0.y, b.z), b, a], Vector3(d))
			for q in 4:
				colors.append(Color(1.0 / WATER_DEPTH_MAX, 0, 0, 1))
	var out := {}
	if not verts.is_empty():
		out["water_vertices"] = verts
		out["water_normals"] = normals
		out["water_indices"] = indices
		out["water_colors"] = colors
	return out


func _cell_solid_local(local: Vector3i, origin: Vector3i, tops: PackedInt32Array, s: int, edits: Dictionary) -> bool:
	var e := edited_block(edits, origin + local)
	if e >= 0:
		return e != Block.AIR
	var n := CHUNK_SIZE
	if local.x >= -1 and local.z >= -1 and local.x <= n and local.z <= n:
		return origin.y + local.y <= tops[(local.z + 1) * s + local.x + 1]
	return origin.y + local.y <= column_top(origin.x + local.x, origin.z + local.z)


func _water_quad(verts: PackedVector3Array, normals: PackedVector3Array, indices: PackedInt32Array, pts: Array, normal: Vector3) -> void:
	var base := verts.size()
	for p: Vector3 in pts:
		verts.append(p)
		normals.append(normal)
	var unused := PackedVector3Array()
	_add_tri(indices, verts, normal, base, base + 1, base + 2, unused)
	_add_tri(indices, verts, normal, base, base + 2, base + 3, unused)


# -------------------------------------------------------------------- props

## Deterministic decoration: the same spot always grows the same things.
## Every prop stands in the middle of the top of a block.
func _scatter_props(coord: Vector3i, edits: Dictionary, tops: PackedInt32Array) -> Dictionary:
	var n := CHUNK_SIZE
	var s := n + 2
	var origin := coord * n
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(Vector3i(coord.x, coord.z, _seed))
	var props := {}
	for kind in TREE_KINDS + ["bush", "rock"]:
		props[kind] = []
	var used := {}
	for attempt in 70:
		var cx := rng.randi_range(0, n - 1)
		var cz := rng.randi_range(0, n - 1)
		var roll := rng.randf()
		var pick := rng.randf()
		var yaw := rng.randf() * TAU
		var size := rng.randf_range(0.8, 1.3)
		var variant := "_v%d" % (rng.randi() % TreeBuilder.VARIANTS)
		var top := tops[(cz + 1) * s + cx + 1]
		var h := top + 1 # the prop stands on this height
		if h < origin.y or h >= origin.y + n or h < int(SEA_LEVEL) + 1:
			continue
		if used.has(Vector2i(cx, cz)):
			continue
		var wx := origin.x + cx
		var wz := origin.z + cz
		# Gone if the ground under it was dug or something was built on it.
		if edited_block(edits, Vector3i(wx, top, wz)) >= 0 or edited_block(edits, Vector3i(wx, h, wz)) >= 0:
			continue
		var steep := 0
		for o: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			steep = maxi(steep, absi(tops[(cz + 1 + o.y) * s + cx + 1 + o.x] - top))
		var wet := moisture(wx, wz)
		var warm := temperature(wx, wz, h)
		var kinds := lands(wx, wz)
		var isle := island_amount(wx, wz) > 0.3
		var block := base_block(wx, top, wz, top, steep)
		var kind := ""
		if block == Block.SAND:
			# Beaches stay open, with the odd palm where it's warm.
			if roll < 0.035 and warm > 0.5:
				kind = "palm" + variant
			elif roll < 0.07:
				kind = "rock"
		elif block != Block.GRASS:
			if roll < 0.25:
				kind = "rock"
			elif roll < 0.32 and block == Block.SNOW:
				kind = ("spruce" if pick < 0.6 else "pine") + variant
		elif isle:
			# Little islands: palms, bushes and flowers.
			if roll < 0.12:
				kind = "palm" + variant
			elif roll < 0.2:
				kind = "bush"
		else:
			# Forests are thick with trees, plains are open fields with the odd
			# lone tree, and meadows sit in between.
			var forest := maxf(kinds.y, smoothstep(0.55, 0.8, wet) * 0.5)
			var tree_chance := lerpf(0.035 + forest * 0.5, 0.006, kinds.x)
			if roll < tree_chance:
				var species := ""
				if h < SEA_LEVEL + 4.0 and wet > 0.55 and pick < 0.45:
					species = "willow" # by the water
				elif warm < 0.3 or h > 18.0:
					species = "spruce" if pick < 0.55 else "pine"
				elif warm < 0.45:
					species = "birch" if pick < 0.5 else ("pine" if pick < 0.7 else "oak")
				elif warm < 0.6:
					species = "oak" if pick < 0.45 else ("maple" if pick < 0.8 else "birch")
				else:
					species = "oak" if pick < 0.35 else ("apple_tree" if pick < 0.6 else ("cherry" if pick < 0.8 else "maple"))
				kind = species + variant
			elif roll < tree_chance + 0.04 + forest * 0.05:
				kind = "bush" if pick < 0.6 else ""
			elif roll < tree_chance + 0.07 + forest * 0.05 and kinds.x < 0.5:
				kind = "rock"
		if kind == "":
			continue
		used[Vector2i(cx, cz)] = true
		if kind != "rock":
			# Trees and bushes are blocks: they turn in quarter turns and keep
			# their size, so they line up with the ground.
			yaw = snappedf(yaw, PI / 2)
			size = 1.0
		var basis := Basis(Vector3.UP, yaw).scaled(Vector3.ONE * size)
		# Rocks sit a little into the block so they look settled, not perched.
		var sink := 0.18 if kind == "rock" else 0.0
		props[kind].append(Transform3D(basis, Vector3(cx + 0.5, h - origin.y - sink, cz + 0.5)))
	_scatter_plants(props, used, origin, edits, tops)
	return props


## Grass and flowers on open grass blocks, one plant per block like
## Minecraft's. Flowers grow in patches of one kind; plains and meadows have
## the most tall grass. Each plant: [cell in the chunk, kind, tint, yaw, size, offset].
func _scatter_plants(props: Dictionary, used: Dictionary, origin: Vector3i, edits: Dictionary, tops: PackedInt32Array) -> void:
	var n := CHUNK_SIZE
	var s := n + 2
	var plants: Array = []
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(Vector3i(origin.x * 7 + 1, origin.z * 13 + 5, _seed + 99))
	# Short flowers are twice as common as tall ones.
	var flowers: Array = Plants.SHORT_FLOWERS + Plants.SHORT_FLOWERS + Plants.TALL_FLOWERS
	for cz in n:
		for cx in n:
			# Always draw the same numbers per column so plants never shift.
			var roll := rng.randf()
			var pick := rng.randf()
			var jitter := Vector2(rng.randf_range(-0.12, 0.12), rng.randf_range(-0.12, 0.12))
			var yaw := rng.randf() * TAU
			var size := rng.randf_range(0.85, 1.15)
			var top := tops[(cz + 1) * s + cx + 1]
			var h := top + 1
			if h < origin.y or h >= origin.y + n or h < int(SEA_LEVEL) + 1:
				continue
			if roll > 0.8 or used.has(Vector2i(cx, cz)):
				continue
			var wx := origin.x + cx
			var wz := origin.z + cz
			if edited_block(edits, Vector3i(wx, top, wz)) >= 0 or edited_block(edits, Vector3i(wx, h, wz)) >= 0:
				continue
			var steep := 0
			for o: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				steep = maxi(steep, absi(tops[(cz + 1 + o.y) * s + cx + 1 + o.x] - top))
			if base_block(wx, top, wz, top, steep) != Block.GRASS:
				continue
			var open := lands(wx, wz).x
			var kind := ""
			var tint := Color.WHITE
			var patch := _flowers.get_noise_2d(wx, wz)
			if patch > 0.32 - open * 0.2 and roll < 0.42:
				# One kind per patch, picked from where the patch is.
				var which := absi(hash(Vector2i(floori(wx / 9.0), floori(wz / 9.0)) + Vector2i(_seed, 0)))
				kind = flowers[which % flowers.size()]
				if pick < 0.2:
					kind = flowers[(which + 1) % flowers.size()]
			elif roll < lerpf(0.45, 0.8, open):
				kind = "tall_grass" if pick < 0.08 + open * 0.2 else "short_grass"
				tint = GRASS_DRY.lerp(GRASS_LUSH, moisture(wx, wz))
			else:
				continue
			plants.append([Vector3i(cx, h - origin.y, cz), kind, tint, yaw, size, jitter])
	props["plants"] = plants
