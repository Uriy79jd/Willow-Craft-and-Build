class_name World
extends Node3D
## The open world: streams 3D terrain chunks in and out around the player,
## keeps track of digging, chopped trees and building, and spawns item drops.

signal chunk_loaded(coord: Vector3i)

const N := TerrainGenerator.CHUNK_SIZE
## Columns of chunks kept around the player (radius, in chunks). 5 = ~170 m wide.
@export var view_radius := 5
@export var max_jobs := 3
@export var builds_per_frame := 3

var generator: TerrainGenerator
var build: BuildGrid
var focus: Node3D

var _chunks: Dictionary = {}       # Vector3i -> TerrainChunk
var _versions: Dictionary = {}     # Vector3i -> int, bumped by edits
var _jobs: Dictionary = {}         # task id -> [coord, version]
var _results: Array = []
var _results_lock := Mutex.new()
## Dug and filled ground: chunk coord -> { sample Vector3i -> density }.
## Never changed in place: an edit swaps in copies, so worker threads can keep
## reading the old snapshot safely.
var _edits: Dictionary = {}
var _column_layers: Dictionary = {} # Vector2i -> Vector2i(lowest, highest) surface layer
var _removed_trees: Dictionary = {}
var _last_center := Vector3i(1 << 20, 0, 0)

const PICKUP := preload("res://scripts/world/pickup.gd")
const FALLING_TREE := preload("res://scripts/world/falling_tree.gd")


func _ready() -> void:
	generator = TerrainGenerator.new(Game.world_seed)
	build = BuildGrid.new()
	build.name = "Build"
	add_child(build)


func chunk_coord(pos: Vector3) -> Vector3i:
	return Vector3i(floori(pos.x / N), floori(pos.y / N), floori(pos.z / N))


## Builds the chunks around a spot right away (used before the player spawns).
func generate_now(center: Vector3, radius := 1) -> void:
	var c := chunk_coord(center)
	for coord in _wanted_coords(c, radius):
		if not _chunks.has(coord):
			_apply_result(coord, generator.generate_chunk(coord, _edits))


func loaded_chunk_count() -> int:
	return _chunks.size()


## Height of the ground under a point, found with a physics ray, so it sees
## digging, tunnels and buildings. Falls back to the generated height.
func ground_y(pos: Vector3, max_drop := 80.0) -> float:
	var space := get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(pos + Vector3.UP * 0.4, pos + Vector3.DOWN * max_drop, 1)
	var hit := space.intersect_ray(query)
	if not hit.is_empty():
		return (hit["position"] as Vector3).y
	return minf(generator.base_height(pos.x, pos.z), pos.y - max_drop)


## True where a point is under the sea, a lake or a river.
func is_water(pos: Vector3) -> bool:
	if pos.y >= TerrainGenerator.SEA_LEVEL:
		return false
	var floor_y := generator.base_height(pos.x, pos.z)
	return floor_y < TerrainGenerator.SEA_LEVEL + 0.3 and pos.y > floor_y - 0.5


func _process(_delta: float) -> void:
	_collect_finished_jobs()
	_apply_results()
	if focus != null:
		_stream_around(chunk_coord(focus.global_position))


func _surface_layers(column: Vector2i) -> Vector2i:
	var layers: Variant = _column_layers.get(column)
	if layers == null:
		layers = generator.surface_layers(column)
		_column_layers[column] = layers
	return layers


## Chunks to keep: the ground surface in every column around the player, plus
## the layers around the player when they've dug down or tunnelled in.
func _wanted_coords(center: Vector3i, radius: int) -> Array[Vector3i]:
	var wanted: Array[Vector3i] = []
	for z in range(-radius, radius + 1):
		for x in range(-radius, radius + 1):
			if Vector2(x, z).length() > radius + 0.5:
				continue
			var column := Vector2i(center.x + x, center.z + z)
			var layers := _surface_layers(column)
			for y in range(layers.x, layers.y + 1):
				wanted.append(Vector3i(column.x, y, column.y))
			if absi(x) <= 2 and absi(z) <= 2:
				for y in range(center.y - 1, center.y + 2):
					if y < layers.x or y > layers.y:
						wanted.append(Vector3i(column.x, y, column.y))
	return wanted


func _stream_around(center: Vector3i) -> void:
	if center != _last_center:
		_last_center = center
		# Unload what's far away, sideways or (underground) above and below.
		for coord: Vector3i in _chunks.keys():
			var flat := Vector2(coord.x - center.x, coord.z - center.z).length()
			var layers := _surface_layers(Vector2i(coord.x, coord.z))
			var near_surface := coord.y >= layers.x and coord.y <= layers.y
			var near_player := absi(coord.y - center.y) <= 2 and flat <= 3.5
			if flat > view_radius + 1.5 or not (near_surface or near_player):
				(_chunks[coord] as Node).queue_free()
				_chunks.erase(coord)
	if _jobs.size() >= max_jobs:
		return
	var wanted := _wanted_coords(center, view_radius).filter(func(c: Vector3i) -> bool:
		return not _chunks.has(c) and not _is_pending(c))
	if wanted.is_empty():
		return
	wanted.sort_custom(func(a: Vector3i, b: Vector3i) -> bool:
		return (a - center).length_squared() < (b - center).length_squared())
	for coord: Vector3i in wanted:
		if _jobs.size() >= max_jobs:
			break
		_request(coord)


func _is_pending(coord: Vector3i) -> bool:
	for job in _jobs.values():
		if job[0] == coord:
			return true
	return false


func _request(coord: Vector3i, high_priority := false) -> void:
	var version: int = _versions.get(coord, 0)
	var edits := _edits # frozen snapshot: edits always replace the dictionary
	var gen := generator
	var task := func() -> void:
		var data := gen.generate_chunk(coord, edits)
		data["version"] = version
		_results_lock.lock()
		if high_priority:
			_results.push_front(data)
		else:
			_results.append(data)
		_results_lock.unlock()
	var id := WorkerThreadPool.add_task(task, high_priority, "chunk %s" % coord)
	_jobs[id] = [coord, version]


func _collect_finished_jobs() -> void:
	for id: int in _jobs.keys():
		if WorkerThreadPool.is_task_completed(id):
			WorkerThreadPool.wait_for_task_completion(id)
			_jobs.erase(id)


func _apply_results() -> void:
	_results_lock.lock()
	var ready := _results.slice(0, builds_per_frame)
	_results = _results.slice(builds_per_frame)
	_results_lock.unlock()
	for data: Dictionary in ready:
		var coord: Vector3i = data["coord"]
		if data["version"] != _versions.get(coord, 0):
			continue # an edit happened meanwhile; a newer build is on its way
		if focus != null and Vector2(coord.x, coord.z).distance_to(Vector2(_last_center.x, _last_center.z)) > view_radius + 1.5:
			continue # walked away before it finished
		_apply_result(coord, data)


func _apply_result(coord: Vector3i, data: Dictionary) -> void:
	var chunk: TerrainChunk = _chunks.get(coord)
	if chunk == null:
		chunk = TerrainChunk.new(coord)
		add_child(chunk)
		_chunks[coord] = chunk
	chunk.apply(data, _removed_trees)
	chunk_loaded.emit(coord)


func wait_for_jobs() -> void:
	for id: int in _jobs.keys():
		WorkerThreadPool.wait_for_task_completion(id)
	_jobs.clear()


func _exit_tree() -> void:
	wait_for_jobs()


# ---------------------------------------------------------------- digging

## What the ground is made of at a point: soil near the top, stone below,
## ore where there's a vein, and bedrock at the very bottom.
func ground_material(pos: Vector3) -> StringName:
	if pos.y <= TerrainGenerator.WORLD_BOTTOM + 1.5:
		return &"bedrock"
	var surface := generator.base_height(pos.x, pos.z)
	var depth := surface - pos.y
	if depth < 2.8:
		return &"sand" if surface < TerrainGenerator.SEA_LEVEL + 1.6 else &"soil"
	var ore := generator.ore_at(pos)
	if ore != TerrainGenerator.Ore.NONE:
		return TerrainGenerator.ORE_ITEMS[ore]
	return &"stone"


## Density of the ground at a sample, with edits.
func density_at(sample: Vector3i) -> float:
	var owner := Vector3i(floori(float(sample.x) / N), floori(float(sample.y) / N), floori(float(sample.z) / N))
	var chunk_edits: Dictionary = _edits.get(owner, {})
	if chunk_edits.has(sample):
		return chunk_edits[sample]
	return generator.base_density(sample.y, generator.base_height(sample.x, sample.z))


func is_solid(pos: Vector3) -> bool:
	return density_at(Vector3i(roundi(pos.x), roundi(pos.y), roundi(pos.z))) > 0.0


## Carves a round hole (dig) or adds a round lump of soil (fill).
## Returns how many 1 m samples changed between solid and air.
func edit_ground(center: Vector3, radius: float, fill: bool) -> int:
	var r := ceili(radius) + 1
	var c := Vector3i(roundi(center.x), roundi(center.y), roundi(center.z))
	var new_edits := _edits.duplicate()
	var copied := {}
	var changed := 0
	var touched_samples: Array[Vector3i] = []
	for z in range(c.z - r, c.z + r + 1):
		for y in range(c.y - r, c.y + r + 1):
			if y <= TerrainGenerator.WORLD_BOTTOM:
				continue # bedrock can't be dug
			for x in range(c.x - r, c.x + r + 1):
				var sample := Vector3i(x, y, z)
				var dist := Vector3(sample).distance_to(center)
				var old := density_at(sample)
				var value := maxf(old, radius - dist) if fill else minf(old, dist - radius)
				value = clampf(value, -4.0, 4.0)
				if is_equal_approx(value, clampf(old, -4.0, 4.0)):
					continue
				if (old > 0.0) != (value > 0.0):
					changed += 1
				var owner := Vector3i(floori(float(x) / N), floori(float(y) / N), floori(float(z) / N))
				if not copied.has(owner):
					new_edits[owner] = (new_edits.get(owner, {}) as Dictionary).duplicate()
					copied[owner] = true
				(new_edits[owner] as Dictionary)[sample] = value
				touched_samples.append(sample)
	if touched_samples.is_empty():
		return 0
	_edits = new_edits
	_rebuild_around(touched_samples)
	return changed


func _rebuild_around(samples: Array[Vector3i]) -> void:
	# A chunk reads samples from one metre before its edges to two after,
	# so neighbours rebuild too.
	var coords := {}
	for s in samples:
		for cz in range(ceili(float(s.z - N - 2) / N), floori(float(s.z + 1) / N) + 1):
			for cy in range(ceili(float(s.y - N - 2) / N), floori(float(s.y + 1) / N) + 1):
				for cx in range(ceili(float(s.x - N - 2) / N), floori(float(s.x + 1) / N) + 1):
					coords[Vector3i(cx, cy, cz)] = true
	for coord: Vector3i in coords:
		_versions[coord] = _versions.get(coord, 0) + 1
		_request(coord, true)


# ---------------------------------------------------------------- trees

## Returns [chunk, tree_index] for a physics hit, or [] if it wasn't a tree.
func tree_from_hit(hit: Dictionary) -> Array:
	var collider: Object = hit.get("collider")
	var body := collider as Node
	if body == null:
		return []
	var chunk := body.get_parent() as TerrainChunk
	if chunk == null or not chunk.is_props_body(collider):
		return []
	var index := chunk.tree_index_from_hit(hit.get("shape", -1))
	if index >= 0 and not chunk.trees[index].get("felled", false):
		return [chunk, index]
	return []


## Shaking a tree: sticks, leaves and sometimes apples, never logs.
func shake_tree(chunk: TerrainChunk, index: int, from: Vector3) -> String:
	var tree: Dictionary = chunk.trees[index]
	var now := Time.get_ticks_msec() / 1000.0
	if tree["shakes"] <= 0 and now - tree["rested_at"] > TerrainChunk.SHAKE_REGROW_SECONDS:
		tree["shakes"] = TerrainChunk.SHAKES_PER_TREE
	chunk.wobble_tree(index, 1.0)
	if tree["shakes"] <= 0:
		return "This tree has nothing left to drop for now."
	tree["shakes"] -= 1
	if tree["shakes"] == 0:
		tree["rested_at"] = now
	var xform := chunk.tree_world_transform(index)
	var canopy := xform.origin + Vector3.UP * 2.6 * xform.basis.get_scale().y
	var drops := { &"sticks": randi_range(1, 2), &"leaves": randi_range(1, 3) }
	var species := TreeBuilder.species_of(tree["kind"])
	var apple_chance: float = { "apple_tree": 0.75, "oak": 0.12, "cherry": 0.05 }.get(species, 0.0)
	if randf() < apple_chance:
		drops[&"apples"] = randi_range(1, 2) if species == "apple_tree" else 1
	drop_items(drops, canopy, from, 1.6)
	return ""


## One axe swing. Returns true when the tree comes down.
func chop_tree(chunk: TerrainChunk, index: int, from: Vector3) -> bool:
	var tree: Dictionary = chunk.trees[index]
	tree["hits"] += 1
	chunk.wobble_tree(index, 0.6)
	if tree["hits"] < Game.chops_needed():
		return false
	var xform := chunk.tree_world_transform(index)
	chunk.remove_tree(index)
	_removed_trees[tree["key"]] = true
	var falling := FALLING_TREE.new()
	add_child(falling)
	var away := xform.origin - from
	away.y = 0
	falling.start(Art.tree_mesh(tree["kind"]), xform, away)
	falling.landed.connect(func(trunk_from: Vector3, trunk_to: Vector3) -> void:
		Sound.play(&"tree_fall", trunk_from.lerp(trunk_to, 0.5), 2.0, 0.08)
		var drops := { &"wood": randi_range(3, 5), &"leaves": randi_range(2, 4), &"sticks": randi_range(0, 2) }
		var species := TreeBuilder.species_of(tree["kind"])
		if species == "apple_tree":
			drops[&"apples"] = randi_range(1, 3)
		elif species == "oak" and randf() < 0.25:
			drops[&"apples"] = 1
		for item: StringName in drops:
			for i in drops[item]:
				var t := randf()
				spawn_pickup(item, trunk_from.lerp(trunk_to, t) + Vector3.UP * 0.4, Vector3(randf_range(-1, 1), randf_range(2.0, 3.5), randf_range(-1, 1)))
		)
	return true


func drop_items(drops: Dictionary, origin: Vector3, toward: Vector3, spread: float) -> void:
	var dir := toward - origin
	dir.y = 0
	dir = dir.normalized() if dir.length() > 0.01 else Vector3.FORWARD
	for item: StringName in drops:
		for i in drops[item]:
			var offset := Vector3(randf_range(-spread, spread), randf_range(-0.3, 0.3), randf_range(-spread, spread))
			var vel := dir * randf_range(0.6, 1.6) + Vector3(randf_range(-0.6, 0.6), randf_range(0.5, 1.5), randf_range(-0.6, 0.6))
			spawn_pickup(item, origin + offset, vel)


func spawn_pickup(item: StringName, at: Vector3, velocity: Vector3) -> Node3D:
	var p := PICKUP.new()
	p.setup(item, self, velocity)
	add_child(p)
	p.global_position = at
	return p
