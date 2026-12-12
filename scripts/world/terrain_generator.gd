class_name TerrainGenerator
extends RefCounted
## Turns a world seed into a random, soft-edged world: oceans and beaches,
## rolling meadows, forests, rivers and lakes, snowy mountains, and solid ground
## all the way down to an unbreakable floor, with ore in the stone.
##
## The ground is a 3D density field (positive = solid) sampled every metre and
## turned into a smooth surface with "surface nets", so you can dig down,
## tunnel and carve caves without the world looking blocky.
## Pure data with no nodes, so it's safe on worker threads.

const CHUNK_SIZE := 16
const SEA_LEVEL := 0.0
const SNOW_LINE := 27.0
## The unbreakable floor of the world.
const WORLD_BOTTOM := -400

enum Ore { NONE, COAL, COPPER, IRON, GOLD }
const ORE_ITEMS := [&"", &"coal", &"copper_ore", &"iron_ore", &"gold_ore"]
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
var _ores: Array[FastNoiseLite] = []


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


## Generated ground height (before any digging or building) at a world position.
func base_height(x: float, z: float) -> float:
	var land := inland(x, z)
	var h := _hills.get_noise_2d(x, z)
	var hills := signf(h) * pow(absf(h), 1.4) * 16.0
	# Mountains rise only well inland, from a ridged noise for soft peaks.
	var ridge := _ridges.get_noise_2d(x, z) * 0.5 + 0.5
	var mountains := pow(ridge, 2.6) * 46.0 * smoothstep(0.55, 0.9, land)
	var height := 2.8 + hills + mountains + _detail.get_noise_2d(x, z) * 0.7
	# Toward the sea, ease down to a sandy shelf and then the ocean floor.
	height = lerpf(-10.0 + hills * 0.25, height, smoothstep(0.0, 0.3, land))
	# Rivers carve gentle valleys through the lowlands.
	var river := river_amount(x, z) * smoothstep(0.1, 0.3, land) * (1.0 - smoothstep(0.6, 0.85, land))
	height = lerpf(height, minf(height, -1.6), river)
	return height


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
	var surface := base_height(pos.x, pos.z)
	var w := ore_weights(pos.x, pos.y, pos.z, surface - pos.y, surface)
	var best := Ore.NONE
	var best_w := 0.5
	for i in 4:
		if w[i] > best_w:
			best_w = w[i]
			best = (i + 1) as Ore
	return best


## Density of untouched ground: positive inside, negative in the air.
func base_density(y: float, surface: float) -> float:
	if y <= WORLD_BOTTOM:
		return 50.0
	return surface - y


## A good place to start: dry land, not too steep or high, near the origin.
func find_spawn() -> Vector3:
	for ring in range(0, 60):
		var steps := maxi(1, ring * 6)
		for i in steps:
			var angle := TAU * i / steps
			var x := cos(angle) * ring * 12.0
			var z := sin(angle) * ring * 12.0
			var h := base_height(x, z)
			if h > 2.0 and h < 12.0 and absf(base_height(x + 2, z) - h) < 1.0 and absf(base_height(x, z + 2) - h) < 1.0:
				return Vector3(x, h, z)
	return Vector3(0, base_height(0, 0), 0)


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


# ------------------------------------------------------------------ meshing

const _CORNERS := [
	Vector3i(0, 0, 0), Vector3i(1, 0, 0), Vector3i(0, 1, 0), Vector3i(1, 1, 0),
	Vector3i(0, 0, 1), Vector3i(1, 0, 1), Vector3i(0, 1, 1), Vector3i(1, 1, 1),
]
const _EDGES := [
	[0, 1], [2, 3], [4, 5], [6, 7],
	[0, 2], [1, 3], [4, 6], [5, 7],
	[0, 4], [1, 5], [2, 6], [3, 7],
]


## Builds everything a chunk needs. Runs on a worker thread.
## `edits` maps chunk coord (Vector3i) -> { sample (Vector3i) -> density }, and
## must not be changed while this runs (the World only ever swaps in new copies).
func generate_chunk(coord: Vector3i, edits: Dictionary) -> Dictionary:
	var n := CHUNK_SIZE
	var origin := coord * n
	var s := n + 4 # samples at local -1 .. n+2
	var result := { "coord": coord, "empty": true, "props": {} }

	# Ground height for every column.
	var heights := PackedFloat32Array()
	heights.resize(s * s)
	var lo := INF
	var hi := -INF
	for k in s:
		for i in s:
			var h := base_height(origin.x + i - 1, origin.z + k - 1)
			heights[k * s + i] = h
			lo = minf(lo, h)
			hi = maxf(hi, h)

	var touched := false
	for dz in range(-1, 2):
		for dy in range(-1, 2):
			for dx in range(-1, 2):
				if not (edits.get(coord + Vector3i(dx, dy, dz), {}) as Dictionary).is_empty():
					touched = true

	if coord.y == 0 and lo < SEA_LEVEL + 0.3:
		_add_water(result, heights, s)
	if coord.y == floori(lo / n) or coord.y == floori(hi / n) or (lo < origin.y + n and hi >= origin.y):
		result["props"] = _scatter_props(coord, edits)

	var y0 := origin.y - 1
	var y1 := origin.y + n + 2
	var solid_all := lo > y1 + 1.0 and y0 > WORLD_BOTTOM + 1
	var air_all := hi < y0 - 1.0 and y0 > WORLD_BOTTOM
	if not touched and (solid_all or air_all):
		return result

	# Density field.
	var density := PackedFloat32Array()
	density.resize(s * s * s)
	var edited := PackedByteArray()
	edited.resize(s * s * s)
	var any_solid := false
	var any_air := false
	for k in s:
		for j in s:
			for i in s:
				var w := origin + Vector3i(i - 1, j - 1, k - 1)
				var d := base_density(w.y, heights[k * s + i])
				if touched:
					var owner := Vector3i(floori(float(w.x) / n), floori(float(w.y) / n), floori(float(w.z) / n))
					var chunk_edits: Dictionary = edits.get(owner, {})
					if chunk_edits.has(w):
						d = chunk_edits[w]
						edited[(k * s + j) * s + i] = 1
				density[(k * s + j) * s + i] = d
				if d > 0.0:
					any_solid = true
				else:
					any_air = true
	if not (any_solid and any_air):
		return result

	# One vertex per cell that the surface passes through.
	var c := n + 3 # cells with min corner at local -1 .. n+1
	var cell_vertex := PackedInt32Array()
	cell_vertex.resize(c * c * c)
	cell_vertex.fill(-1)
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var cell_edited := PackedByteArray()
	var corner := PackedFloat32Array()
	corner.resize(8)
	for ck in c:
		for cj in c:
			for ci in c:
				var mask := 0
				var any_edit := 0
				for q in 8:
					var o: Vector3i = _CORNERS[q]
					var idx := ((ck + o.z) * s + (cj + o.y)) * s + (ci + o.x)
					corner[q] = density[idx]
					if corner[q] > 0.0:
						mask |= 1 << q
					any_edit |= edited[idx]
				if mask == 0 or mask == 255:
					continue
				var sum := Vector3.ZERO
				var crossings := 0
				for e: Array in _EDGES:
					var d0 := corner[e[0]]
					var d1 := corner[e[1]]
					if (d0 > 0.0) != (d1 > 0.0):
						var t := d0 / (d0 - d1)
						sum += Vector3(_CORNERS[e[0]]).lerp(Vector3(_CORNERS[e[1]]), t)
						crossings += 1
				var p := sum / crossings
				# Density gradient points into the ground; the normal points out.
				var gx := (corner[1] - corner[0]) + (corner[3] - corner[2]) + (corner[5] - corner[4]) + (corner[7] - corner[6])
				var gy := (corner[2] - corner[0]) + (corner[3] - corner[1]) + (corner[6] - corner[4]) + (corner[7] - corner[5])
				var gz := (corner[4] - corner[0]) + (corner[5] - corner[1]) + (corner[6] - corner[2]) + (corner[7] - corner[3])
				var normal := -Vector3(gx, gy, gz).normalized()
				cell_vertex[(ck * c + cj) * c + ci] = verts.size()
				verts.append(Vector3(ci - 1, cj - 1, ck - 1) + p)
				normals.append(normal)
				cell_edited.append(any_edit)

	# Two triangles for every edge the surface crosses, owned by this chunk.
	var indices := PackedInt32Array()
	for lk in n:
		for lj in n:
			for li in n:
				var here := density[((lk + 1) * s + (lj + 1)) * s + (li + 1)]
				for axis in 3:
					var step := Vector3i(1 if axis == 0 else 0, 1 if axis == 1 else 0, 1 if axis == 2 else 0)
					var there := density[((lk + 1 + step.z) * s + (lj + 1 + step.y)) * s + (li + 1 + step.x)]
					if (here > 0.0) == (there > 0.0):
						continue
					# The four cells around this edge.
					var a: Vector3i
					var b: Vector3i
					if axis == 0:
						a = Vector3i(0, 1, 0); b = Vector3i(0, 0, 1)
					elif axis == 1:
						a = Vector3i(1, 0, 0); b = Vector3i(0, 0, 1)
					else:
						a = Vector3i(1, 0, 0); b = Vector3i(0, 1, 0)
					var base := Vector3i(li + 1, lj + 1, lk + 1)
					var q0 := _cell(cell_vertex, c, base - a - b)
					var q1 := _cell(cell_vertex, c, base - b)
					var q2 := _cell(cell_vertex, c, base)
					var q3 := _cell(cell_vertex, c, base - a)
					if q0 < 0 or q1 < 0 or q2 < 0 or q3 < 0:
						continue
					_add_tri(indices, verts, normals, q0, q1, q2)
					_add_tri(indices, verts, normals, q0, q2, q3)
	if indices.is_empty():
		return result

	# Surface look: grass, dirt, sand, stone, snow, deep stone and ore.
	var count := verts.size()
	var uv := PackedVector2Array()
	var uv2 := PackedVector2Array()
	var colors := PackedColorArray()
	var tangents := PackedFloat32Array()
	var custom := PackedFloat32Array()
	uv.resize(count)
	uv2.resize(count)
	colors.resize(count)
	tangents.resize(count * 4)
	custom.resize(count * 4)
	for v in count:
		var lp := verts[v]
		var wp := Vector3(origin) + lp
		var nrm := normals[v]
		var surface := _bilinear(heights, s, lp.x + 1.0, lp.z + 1.0)
		var depth := surface - wp.y
		var cut := cell_edited[v] == 1
		var slope := 1.0 - clampf(nrm.y, 0.0, 1.0)
		var sand := (1.0 - smoothstep(SEA_LEVEL + 0.8, SEA_LEVEL + 1.6, surface)) * (1.0 - smoothstep(1.5, 3.0, depth))
		var rock := maxf(smoothstep(2.5, 3.5, depth), smoothstep(0.45, 0.7, slope) * (1.0 - sand))
		var dirt := 0.0
		if depth > 0.5 or cut or nrm.y < 0.55:
			dirt = 1.0 - rock
		elif moisture(wp.x, wp.z) < 0.16:
			dirt = 0.35
		var snow := 0.0
		if depth < 0.6 and not cut:
			snow = smoothstep(SNOW_LINE - 2.0, SNOW_LINE + 3.0, wp.y + _detail.get_noise_2d(wp.x, wp.z) * 3.0) * (1.0 - rock * 0.7)
		var deep := smoothstep(40.0, 160.0, depth)
		uv[v] = Vector2(dirt, moisture(wp.x, wp.z))
		uv2[v] = Vector2(sand, rock)
		colors[v] = Color(snow, deep, 0, 1)
		var ore := ore_weights(wp.x, wp.y, wp.z, depth, surface)
		custom[v * 4] = ore.x
		custom[v * 4 + 1] = ore.y
		custom[v * 4 + 2] = ore.z
		custom[v * 4 + 3] = ore.w
		var tangent := nrm.cross(Vector3.BACK if absf(nrm.z) < 0.9 else Vector3.RIGHT).normalized()
		tangents[v * 4] = tangent.x
		tangents[v * 4 + 1] = tangent.y
		tangents[v * 4 + 2] = tangent.z
		tangents[v * 4 + 3] = 1.0

	var faces := PackedVector3Array()
	faces.resize(indices.size())
	for t in indices.size():
		faces[t] = verts[indices[t]]

	result["empty"] = false
	result["vertices"] = verts
	result["normals"] = normals
	result["tangents"] = tangents
	result["uv"] = uv
	result["uv2"] = uv2
	result["colors"] = colors
	result["custom0"] = custom
	result["indices"] = indices
	result["faces"] = faces
	return result


func _cell(cell_vertex: PackedInt32Array, c: int, p: Vector3i) -> int:
	if p.x < 0 or p.y < 0 or p.z < 0 or p.x >= c or p.y >= c or p.z >= c:
		return -1
	return cell_vertex[(p.z * c + p.y) * c + p.x]


## Adds a triangle facing the same way as the surface normals.
func _add_tri(indices: PackedInt32Array, verts: PackedVector3Array, normals: PackedVector3Array, a: int, b: int, c: int) -> void:
	var face := (verts[a] - verts[c]).cross(verts[a] - verts[b])
	if face.dot(normals[a] + normals[b] + normals[c]) < 0.0:
		indices.append(a); indices.append(c); indices.append(b)
	else:
		indices.append(a); indices.append(b); indices.append(c)


func _bilinear(heights: PackedFloat32Array, s: int, x: float, z: float) -> float:
	var fx := clampf(x, 0.0, s - 1.001)
	var fz := clampf(z, 0.0, s - 1.001)
	var ix := int(fx)
	var iz := int(fz)
	var tx := fx - ix
	var tz := fz - iz
	return lerpf(lerpf(heights[iz * s + ix], heights[iz * s + ix + 1], tx), lerpf(heights[(iz + 1) * s + ix], heights[(iz + 1) * s + ix + 1], tx), tz)


## Water surface over every column whose ground is below sea level.
func _add_water(result: Dictionary, heights: PackedFloat32Array, s: int) -> void:
	var n := CHUNK_SIZE
	var verts := PackedVector3Array()
	var indices := PackedInt32Array()
	for z in n:
		for x in n:
			var wet := false
			for o: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(0, 1), Vector2i(1, 1)]:
				if heights[(z + 1 + o.y) * s + (x + 1 + o.x)] < SEA_LEVEL + 0.3:
					wet = true
			if not wet:
				continue
			var base := verts.size()
			verts.append(Vector3(x, 0, z))
			verts.append(Vector3(x + 1, 0, z))
			verts.append(Vector3(x + 1, 0, z + 1))
			verts.append(Vector3(x, 0, z + 1))
			indices.append_array([base, base + 1, base + 2, base, base + 2, base + 3])
	if not verts.is_empty():
		result["water_vertices"] = verts
		result["water_indices"] = indices


## Deterministic decoration: the same spot always grows the same things.
## Candidates are picked per column, so each surface chunk keeps only the ones
## whose ground height falls inside it.
func _scatter_props(coord: Vector3i, edits: Dictionary) -> Dictionary:
	var n := CHUNK_SIZE
	var origin := coord * n
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(Vector3i(coord.x, coord.z, _seed))
	var props := {}
	for kind in TREE_KINDS + ["bush", "rock", "flowers"]:
		props[kind] = []
	var chunk_edits: Dictionary = edits.get(coord, {})
	for i in 40:
		var lx := rng.randf_range(0.5, n - 0.5)
		var lz := rng.randf_range(0.5, n - 0.5)
		var roll := rng.randf()
		var pick := rng.randf()
		var yaw := rng.randf() * TAU
		var size := rng.randf_range(0.8, 1.3)
		var wx := origin.x + lx
		var wz := origin.z + lz
		var h := base_height(wx, wz)
		if h < origin.y or h >= origin.y + n or h < SEA_LEVEL + 0.9:
			continue
		var cell := Vector3i(roundi(wx), roundi(h), roundi(wz))
		if not chunk_edits.is_empty() and (chunk_edits.has(cell) or chunk_edits.has(cell + Vector3i.DOWN) or chunk_edits.has(cell + Vector3i.UP)):
			continue # dug out or built over
		var slope := absf(base_height(wx + 1, wz) - base_height(wx - 1, wz)) + absf(base_height(wx, wz + 1) - base_height(wx, wz - 1))
		var wet := moisture(wx, wz)
		var warm := temperature(wx, wz, h)
		var kind := ""
		var variant := "_v%d" % (rng.randi() % TreeBuilder.VARIANTS)
		if h < SEA_LEVEL + 1.6:
			# Beaches stay open, with the odd palm where it's warm.
			if roll < 0.035 and warm > 0.5:
				kind = "palm" + variant
			elif roll < 0.07:
				kind = "rock"
		elif slope > 1.6 or h > SNOW_LINE:
			kind = "rock" if roll < 0.25 else (("spruce" if pick < 0.6 else "pine") + variant if roll < 0.32 and h < SNOW_LINE + 4.0 else "")
		else:
			var forest := smoothstep(0.45, 0.7, wet)
			if roll < 0.06 + forest * 0.34:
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
			elif roll < 0.38:
				kind = "bush" if pick < 0.5 else ""
			elif roll < 0.42:
				kind = "rock"
			elif _flowers.get_noise_2d(wx, wz) > 0.25 and wet < 0.7:
				kind = "flowers"
		if kind == "":
			continue
		var basis := Basis(Vector3.UP, yaw).scaled(Vector3.ONE * size)
		props[kind].append(Transform3D(basis, Vector3(lx, h - origin.y - 0.05, lz)))
	return props
