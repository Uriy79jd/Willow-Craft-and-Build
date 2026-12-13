class_name World
extends Node3D
## The open world: streams chunks of blocks in and out around the player,
## keeps track of dug and placed blocks, flowing water, chopped trees and
## building, and spawns item drops.

signal chunk_loaded(coord: Vector3i)

const N := TerrainGenerator.CHUNK_SIZE
## Columns of chunks kept around the player (radius, in chunks). 5 = ~170 m wide.
@export var view_radius := 5
var _want_center := Vector3i(1 << 30, 0, 0)
var _want_radius := -1
var _want_list: Array[Vector3i] = []
var _want_index := 0
@export var max_jobs := 3
@export var builds_per_frame := 3

var generator: TerrainGenerator
var build: BuildGrid
var herd: Herd
var critters: Critters
var focus: Node3D

var _chunks: Dictionary = {}       # Vector3i -> TerrainChunk
var _versions: Dictionary = {}     # Vector3i -> int, bumped by edits
var _jobs: Dictionary = {}         # task id -> [coord, version]
var _results: Array = []
var _results_lock := Mutex.new()
## Dug and placed blocks: chunk coord -> { cell Vector3i -> block id }.
## Water that flowed somewhere new: chunk coord -> { cell -> water level }.
## Never changed in place: an edit swaps in copies, so worker threads can keep
## reading the old snapshot safely.
var _edits: Dictionary = {}
var _water: Dictionary = {}
## Water cells to look at on the next water tick, and chunks whose water to redraw.
var _water_active: Dictionary = {}
var _water_dirty: Dictionary = {}
var _water_timer := 0.0
var _tops: Dictionary = {}          # Vector2i -> int, column tops (main thread)
var _chunk_tops: Dictionary = {}    # Vector2i -> PackedInt32Array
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
	herd = Herd.new()
	herd.name = "Herd"
	herd.world = self
	add_child(herd)
	critters = Critters.new()
	critters.name = "Critters"
	critters.world = self
	add_child(critters)


## Everything about this world that differs from what the seed makes, for saving.
func save_state() -> Dictionary:
	var pieces := {}
	for cell: Vector3i in build.cells:
		pieces[cell] = build.cells[cell]
	return { "edits": _edits, "water": _water, "removed_trees": _removed_trees, "build": pieces, "plants": plant_edits, "animals": herd.save_state(), "hives_down": critters.save_state(),
		"planted_trees": _planted_trees, "saplings": _saplings, "removed_rocks": _removed_rocks }


## Puts a saved world back. Call before the first chunks are made.
func restore_state(data: Dictionary) -> void:
	_edits = data.get("edits", {})
	_water = data.get("water", {})
	_removed_trees = data.get("removed_trees", {})
	_planted_trees = data.get("planted_trees", {})
	_saplings = data.get("saplings", {})
	_removed_rocks = data.get("removed_rocks", {})
	plant_edits = data.get("plants", {})
	herd.restore_state(data.get("animals", []))
	critters.restore_state(data.get("hives_down", {}))
	var pieces: Dictionary = data.get("build", {})
	build.restore(pieces)
	# Nibbled grass keeps growing back.
	for chunk: Vector3i in _edits:
		var cells: Dictionary = _edits[chunk]
		for cell: Vector3i in cells:
			if cells[cell] == Block.GRASS_GRAZED or cells[cell] == Block.GRASS_BALD:
				_grazed[cell] = true
	# Water that was still moving starts again near its edges.
	for chunk: Vector3i in _water:
		for cell: Vector3i in (_water[chunk] as Dictionary):
			_wake_water(cell)


func chunk_coord(pos: Vector3) -> Vector3i:
	return Vector3i(floori(pos.x / N), floori(pos.y / N), floori(pos.z / N))


## Builds the chunks around a spot right away (used before the player spawns).
func generate_now(center: Vector3, radius := 1) -> void:
	var c := chunk_coord(center)
	for coord in _wanted_coords(c, radius):
		if not _chunks.has(coord):
			_apply_result(coord, generator.generate_chunk(coord, _edits, _water))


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
	return minf(top_at(floori(pos.x), floori(pos.z)) + 1.0, pos.y - max_drop)


## True where a point is in water: the sea, a lake, a river or flowing water.
func is_water(pos: Vector3) -> bool:
	var cell := Vector3i(floori(pos.x), floori(pos.y), floori(pos.z))
	var level := water_at(cell)
	if level <= 0:
		return false
	# Only below the water's surface in that block.
	return water_at(cell + Vector3i.UP) > 0 or pos.y - cell.y < TerrainGenerator.water_height(level)


func _process(delta: float) -> void:
	_collect_finished_jobs()
	_apply_results()
	_fall_timer += delta
	if _fall_timer >= FALL_TICK:
		_fall_timer = 0.0
		_tick_falling()
	_water_timer += delta
	if _water_timer >= WATER_TICK:
		_water_timer = 0.0
		_tick_water()
	_redraw_water()
	_regrow_timer += delta
	if _regrow_timer >= REGROW_TICK:
		_regrow_grass()
		_grow_saplings(_regrow_timer)
		_regrow_timer = 0.0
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
	# Work through a nearest-first list, made once per move, so big render
	# distances don't rebuild a list of thousands of chunks every frame.
	if _want_center != center or _want_radius != view_radius:
		_want_center = center
		_want_radius = view_radius
		_want_list = _wanted_coords(center, view_radius)
		_want_list.sort_custom(func(a: Vector3i, b: Vector3i) -> bool:
			return (a - center).length_squared() < (b - center).length_squared())
		_want_index = 0
	while _want_index < _want_list.size() and _jobs.size() < max_jobs:
		var coord: Vector3i = _want_list[_want_index]
		_want_index += 1
		if not _chunks.has(coord) and not _is_pending(coord):
			_request(coord)


func _is_pending(coord: Vector3i) -> bool:
	for job in _jobs.values():
		if job[0] == coord:
			return true
	return false


func _request(coord: Vector3i, high_priority := false) -> void:
	var version: int = _versions.get(coord, 0)
	var edits := _edits # frozen snapshots: edits always replace the dictionary
	var water := _water
	var gen := generator
	var task := func() -> void:
		var data := gen.generate_chunk(coord, edits, water)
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
	_add_planted_trees(coord, data["props"])
	chunk.apply(data, _removed_props(), plant_edits)
	# Water may have flowed on since this was started; draw it as it is now.
	for dz in range(-1, 2):
		for dx in range(-1, 2):
			if _water.has(coord + Vector3i(dx, 0, dz)):
				_water_dirty[coord] = true
	chunk_loaded.emit(coord)


func wait_for_jobs() -> void:
	for id: int in _jobs.keys():
		WorkerThreadPool.wait_for_task_completion(id)
	_jobs.clear()


func _exit_tree() -> void:
	wait_for_jobs()


# ---------------------------------------------------------------- blocks

const Block := TerrainGenerator.Block
const WATER_TICK := 0.25
## Most water cells looked at per tick (the rest wait for the next one).
const WATER_BUDGET := 500


## The untouched top block of a column (cached).
func top_at(x: int, z: int) -> int:
	var key := Vector2i(x, z)
	var t: Variant = _tops.get(key)
	if t == null:
		if _tops.size() > 200000:
			_tops.clear()
		t = generator.column_top(x, z)
		_tops[key] = t
	return t


func chunk_at(coord: Vector3i) -> TerrainChunk:
	return _chunks.get(coord)


## True once a tree has been chopped down.
func is_tree_gone(key: Variant) -> bool:
	return _removed_trees.has(key)


func cell_of(pos: Vector3) -> Vector3i:
	return Vector3i(floori(pos.x), floori(pos.y), floori(pos.z))


## The block in a cell, with digging and building.
func block_at(cell: Vector3i) -> int:
	var e := TerrainGenerator.edited_block(_edits, cell)
	if e >= 0:
		return e
	var top := top_at(cell.x, cell.z)
	if cell.y > top:
		return Block.AIR
	var steep := 0
	for o: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
		steep = maxi(steep, absi(top_at(cell.x + o.x, cell.z + o.y) - top))
	return generator.base_block(cell.x, cell.y, cell.z, top, steep)


func is_solid_cell(cell: Vector3i) -> bool:
	var e := TerrainGenerator.edited_block(_edits, cell)
	if e >= 0:
		return e != Block.AIR
	return cell.y <= top_at(cell.x, cell.z)


func is_solid(pos: Vector3) -> bool:
	return is_solid_cell(cell_of(pos))


## What the ground is made of at a point, as the item it drops: soil, sand,
## stone, an ore, or bedrock at the very bottom. "" in the air.
func ground_material(pos: Vector3) -> StringName:
	return TerrainGenerator.BLOCK_ITEMS.get(block_at(cell_of(pos)), &"")


## Puts a block in a cell (Block.AIR digs it out). Returns the block that was
## there before, or -1 if nothing changed.
func set_block(cell: Vector3i, block: int) -> int:
	if cell.y <= TerrainGenerator.WORLD_BOTTOM and block == Block.AIR:
		return -1 # bedrock can't be dug
	var old := block_at(cell)
	if old == block:
		return -1
	# A block put where a plant grows replaces it; digging out the block under
	# a plant knocks the plant loose (it drops, like Minecraft's flowers).
	if block != Block.AIR and plant_at(cell) != "":
		_clear_plant(cell)
	elif block == Block.AIR and plant_at(cell + Vector3i.UP) != "":
		var loose := _clear_plant(cell + Vector3i.UP)
		if not Game.is_creative():
			spawn_pickup(StringName(loose), Vector3(cell) + Vector3(0.5, 1.3, 0.5), Vector3(randf_range(-0.6, 0.6), 2.0, randf_range(-0.6, 0.6)))
	var owner := chunk_coord(Vector3(cell))
	var new_edits := _edits.duplicate()
	var chunk_edits: Dictionary = (new_edits.get(owner, {}) as Dictionary).duplicate()
	chunk_edits[cell] = block
	new_edits[owner] = chunk_edits
	_edits = new_edits
	# A block placed into water pushes the water out.
	if block != Block.AIR:
		_set_water(cell, 0)
	_wake_water(cell)
	_rebuild_around([cell])
	if old != Block.AIR and block == Block.AIR:
		_fell_trees_on(cell)
		# Sand resting on this block loses its support and falls.
		_queue_fall(cell + Vector3i.UP)
	elif block in FALLING_BLOCKS:
		_queue_fall(cell)
	return old


# ---------------------------------------------------------------- plants

## Grass and flowers the player broke ("") or planted (a kind), by cell.
var plant_edits: Dictionary = {}


## The plant growing in a cell ("short_grass", "poppy"…), or "" if none.
func plant_at(cell: Vector3i) -> String:
	var chunk: TerrainChunk = _chunks.get(chunk_coord(Vector3(cell)))
	if chunk == null:
		return ""
	var p: Array = chunk.plants.get(cell, [])
	return "" if p.is_empty() else p[0]


## Breaks the plant in a cell. Returns what it was ("" if nothing).
func _clear_plant(cell: Vector3i) -> String:
	var kind := plant_at(cell)
	if kind == "":
		return ""
	_saplings.erase(cell)
	plant_edits[cell] = ""
	var chunk: TerrainChunk = _chunks.get(chunk_coord(Vector3(cell)))
	if chunk != null:
		chunk.set_plant(cell, "")
	return kind


func break_plant(cell: Vector3i) -> String:
	return _clear_plant(cell)


## Plants grow only on grass or soil, in an empty space (palms like sand too).
func can_plant(cell: Vector3i, kind := "") -> bool:
	var below := block_at(cell + Vector3i.DOWN)
	var soil := below in GRAZABLE or below == Block.GRASS_BALD or below == Block.DIRT
	if kind == "palm_sapling" and below == Block.SAND:
		soil = true
	return soil and block_at(cell) == Block.AIR \
		and plant_at(cell) == "" and build.item_at(cell) == &"" and water_at(cell) == 0


func plant(cell: Vector3i, kind: String) -> bool:
	if not can_plant(cell, kind):
		return false
	plant_edits[cell] = kind
	var chunk: TerrainChunk = _chunks.get(chunk_coord(Vector3(cell)))
	if chunk != null:
		chunk.set_plant(cell, kind)
	if Plants.sapling_species(kind) != "":
		_saplings[cell] = randf_range(SAPLING_GROW_SECONDS.x, SAPLING_GROW_SECONDS.y)
	return true


# ------------------------------------------------------- saplings, trees

## Trees grown from saplings (or planted in creative), by the same key felled
## trees use: [kind, chunk coord, transform in the chunk].
var _planted_trees: Dictionary = {}
## Saplings growing in survival, by cell: seconds until they become a tree.
var _saplings: Dictionary = {}
## A sapling takes a few minutes to grow, like Minecraft's.
const SAPLING_GROW_SECONDS := Vector2(150.0, 330.0)


## Room for a tree: the cell and a few above it are open air.
func can_grow_tree(cell: Vector3i) -> bool:
	for i in 5:
		var c := cell + Vector3i.UP * i
		if is_solid_cell(c) or build.has_piece(c):
			return false
	return true


## Puts a full-grown tree of a species on the ground block under `cell`.
func plant_tree(cell: Vector3i, species: String) -> bool:
	if not can_grow_tree(cell):
		return false
	var origin := Vector3(cell.x + 0.5, cell.y, cell.z + 0.5)
	var coord := chunk_coord(Vector3(cell) + Vector3(0.5, 0.5, 0.5))
	var local := origin - Vector3(coord * N)
	var kind := "%s_v%d" % [species, randi() % TreeBuilder.VARIANTS]
	var basis := Basis(Vector3.UP, randf() * TAU).scaled(Vector3.ONE * randf_range(0.85, 1.1))
	var xform := Transform3D(basis, local)
	var key := "%d,%d,%d,%d,%d" % [coord.x, coord.y, coord.z, roundi(local.x * 10.0), roundi(local.z * 10.0)]
	_removed_trees.erase(key)
	_planted_trees[key] = [kind, coord, xform]
	var chunk: TerrainChunk = _chunks.get(coord)
	if chunk != null:
		chunk.add_prop(kind, xform, _removed_props())
	return true


func _add_planted_trees(coord: Vector3i, props: Dictionary) -> void:
	for key: String in _planted_trees:
		var t: Array = _planted_trees[key]
		if t[1] != coord:
			continue
		if not props.has(t[0]):
			props[t[0]] = []
		props[t[0]].append(t[2])


## Survival saplings grow while you play; when one is ready and has room it
## turns into a tree (if not, it waits and tries again).
func _grow_saplings(elapsed: float) -> void:
	for cell: Vector3i in _saplings.keys():
		_saplings[cell] -= elapsed
		if _saplings[cell] > 0.0:
			continue
		var species := Plants.sapling_species(plant_at(cell))
		if species == "":
			if _chunks.has(chunk_coord(Vector3(cell))):
				_saplings.erase(cell) # broken or gone
			continue
		_clear_plant(cell)
		if not plant_tree(cell, species):
			plant(cell, species + "_sapling")
			_saplings[cell] = 30.0


# ------------------------------------------------------------------ rocks

## Felled trees and broken rocks, which stay gone when a chunk is redrawn.
func _removed_props() -> Dictionary:
	return _removed_trees if _removed_rocks.is_empty() else _removed_trees.merged(_removed_rocks)


## Rocks lying on the ground that were broken, by key (like felled trees).
var _removed_rocks: Dictionary = {}


## Breaks a ground rock a ray hit. Returns where it was, or null.
func break_rock(hit: Dictionary) -> Variant:
	var body := hit.get("collider") as Node
	if body == null:
		return null
	var chunk := body.get_parent() as TerrainChunk
	if chunk == null or not chunk.is_props_body(body):
		return null
	var key := chunk.rock_key_from_hit(hit.get("shape", -1))
	if key == "":
		return null
	var at := chunk.remove_rock(key)
	_removed_rocks[key] = true
	return at


func is_rock_hit(hit: Dictionary) -> bool:
	var body := hit.get("collider") as Node
	if body == null:
		return false
	var chunk := body.get_parent() as TerrainChunk
	return chunk != null and chunk.is_props_body(body) and chunk.rock_key_from_hit(hit.get("shape", -1)) != ""


# ------------------------------------------------------------- grazing

## Grass blocks an animal can still nibble.
const GRAZABLE := [Block.GRASS, Block.GRASS_GRAZED]
const REGROW_TICK := 5.0
## Chance per look that a nibbled block grows back a step (about a few minutes).
const REGROW_CHANCE := 0.06
var _grazed: Dictionary = {}       # Vector3i -> true
var _regrow_timer := 0.0


## True once the ground around a point has been made (so animals don't fall
## through the world while it loads).
func ground_ready(pos: Vector3) -> bool:
	return _chunks.has(chunk_coord(pos)) and _chunks.has(chunk_coord(pos + Vector3.DOWN * 1.5))


## An animal eats at a cell: tall grass gets short, short grass goes, and the
## grass block under it gets bald patches, then mostly bare. Returns true if
## anything was eaten.
func graze(cell: Vector3i) -> bool:
	var p := plant_at(cell)
	if p == "tall_grass":
		_clear_plant(cell)
		plant(cell, "short_grass")
		return true
	if p == "short_grass":
		_clear_plant(cell)
		return true
	var ground := cell + Vector3i.DOWN
	var b := block_at(ground)
	if b == Block.GRASS or b == Block.GRASS_GRAZED:
		set_block(ground, Block.GRASS_GRAZED if b == Block.GRASS else Block.GRASS_BALD)
		_grazed[ground] = true
		return true
	return false


## Slowly grows nibbled grass back, a step at a time.
func _regrow_grass() -> void:
	if _grazed.is_empty():
		return
	var cells := _grazed.keys()
	for i in mini(cells.size(), 24):
		var cell: Vector3i = cells[randi() % cells.size()]
		if randf() > REGROW_CHANCE:
			continue
		var b := block_at(cell)
		if block_at(cell + Vector3i.UP) != Block.AIR or not (b == Block.GRASS_GRAZED or b == Block.GRASS_BALD):
			_grazed.erase(cell)
			continue
		set_block(cell, Block.GRASS if b == Block.GRASS_GRAZED else Block.GRASS_GRAZED)
		if b == Block.GRASS_GRAZED:
			_grazed.erase(cell)


# --------------------------------------------------------- falling sand

## Loose blocks that fall when nothing holds them up, like sand in Minecraft.
## Soil and stone stay where they are, the same as Minecraft's dirt.
const FALLING_BLOCKS := [Block.SAND]
const FALL_TICK := 0.06
var _falling: Dictionary = {}
var _fall_timer := 0.0


func _queue_fall(cell: Vector3i) -> void:
	if block_at(cell) in FALLING_BLOCKS:
		_falling[cell] = true


## Moves every unsupported loose block down by one cell. A column of sand
## comes down together, the bottom block first.
func _tick_falling() -> void:
	if _falling.is_empty():
		return
	var cells: Array = _falling.keys()
	_falling.clear()
	cells.sort_custom(func(a: Vector3i, b: Vector3i) -> bool: return a.y < b.y)
	for cell: Vector3i in cells:
		var block := block_at(cell)
		if not block in FALLING_BLOCKS:
			continue
		var below := cell + Vector3i.DOWN
		if is_solid_cell(below) or build.item_at(below) != &"":
			continue
		# set_block queues the block above this one, so the column follows.
		set_block(cell, Block.AIR)
		set_block(below, block)


# --------------------------------------------------------- ore veins

## Every ore block of the same kind joined to this one (sides, edges and
## corners), including this one. Breaking one ore takes the whole vein.
func ore_vein(cell: Vector3i, limit := 64) -> Array[Vector3i]:
	var kind := block_at(cell)
	var found: Array[Vector3i] = [cell]
	if not kind in [Block.COAL, Block.COPPER, Block.IRON, Block.GOLD]:
		return found
	var seen := { cell: true }
	var queue: Array[Vector3i] = [cell]
	while not queue.is_empty() and found.size() < limit:
		var c: Vector3i = queue.pop_front()
		for dz in range(-1, 2):
			for dy in range(-1, 2):
				for dx in range(-1, 2):
					var n := c + Vector3i(dx, dy, dz)
					if seen.has(n):
						continue
					seen[n] = true
					if block_at(n) == kind and found.size() < limit:
						found.append(n)
						queue.append(n)
	return found


## Kept for older callers: digs (or fills) the one block at a point.
func edit_ground(center: Vector3, _radius: float, fill: bool) -> int:
	return 1 if set_block(cell_of(center), Block.DIRT if fill else Block.AIR) >= 0 else 0


## Chunks to redraw at the end of this frame, on the main thread, so a block
## you place or break shows (or vanishes) straight away, like Minecraft.
var _now_chunks: Dictionary = {}
var _now_queued := false


func _rebuild_around(cells: Array) -> void:
	# The block's own chunk is redrawn right away, and so is any chunk it
	# touches face to face across a chunk edge (whose side faces open or
	# close). Soft corner shadows reach diagonally into a few more chunks;
	# those catch up a moment later on a worker thread.
	var now := {}
	var later := {}
	for c: Vector3i in cells:
		var own := chunk_coord(Vector3(c))
		now[own] = true
		for dz in range(-1, 2):
			for dy in range(-1, 2):
				for dx in range(-1, 2):
					var coord := chunk_coord(Vector3(c + Vector3i(dx, dy, dz)))
					if coord == own:
						continue
					if absi(dx) + absi(dy) + absi(dz) == 1:
						now[coord] = true
					else:
						later[coord] = true
	for coord: Vector3i in now:
		later.erase(coord)
		_versions[coord] = _versions.get(coord, 0) + 1
		if _chunks.has(coord):
			_now_chunks[coord] = true
		elif Vector2(coord.x, coord.z).distance_to(Vector2(_last_center.x, _last_center.z)) <= view_radius:
			_request(coord, true)
	for coord: Vector3i in later:
		_versions[coord] = _versions.get(coord, 0) + 1
		if _chunks.has(coord) or Vector2(coord.x, coord.z).distance_to(Vector2(_last_center.x, _last_center.z)) <= view_radius:
			_request(coord, true)
	if not _now_chunks.is_empty() and not _now_queued:
		_now_queued = true
		_rebuild_now.call_deferred()


func _rebuild_now() -> void:
	_now_queued = false
	var list := _now_chunks.keys()
	_now_chunks.clear()
	for coord: Vector3i in list:
		var data := generator.generate_chunk(coord, _edits, _water)
		data["version"] = _versions.get(coord, 0)
		_apply_result(coord, data)


## Trees standing on a block that was dug out come down, like after chopping.
func _fell_trees_on(cell: Vector3i) -> void:
	var chunk: TerrainChunk = _chunks.get(chunk_coord(Vector3(cell) + Vector3(0.5, 1.5, 0.5)))
	if chunk == null:
		return
	for index in chunk.trees_on(cell):
		var tree: Dictionary = chunk.trees[index]
		tree["hits"] = 999
		chop_tree(chunk, index, Vector3(cell) + Vector3(randf_range(-1, 1), 0, randf_range(-1, 1)))


# ----------------------------------------------------------------- water

## Water level in a cell: 0 none, 1..7 flowing, 8 still (a source), 9 falling.
func water_at(cell: Vector3i) -> int:
	return TerrainGenerator.water_level(cell, top_at(cell.x, cell.z), _edits, _water)


func _set_water(cell: Vector3i, level: int) -> void:
	var owner := chunk_coord(Vector3(cell))
	var base := 0
	if TerrainGenerator.edited_block(_edits, cell) == Block.AIR or cell.y > top_at(cell.x, cell.z):
		base = TerrainGenerator.base_water(cell.y, top_at(cell.x, cell.z))
	var chunk_water: Dictionary = _water.get(owner, {})
	if (chunk_water.get(cell, base) as int) == level:
		return
	var new_water := _water.duplicate()
	chunk_water = chunk_water.duplicate()
	if level == base:
		chunk_water.erase(cell)
	else:
		chunk_water[cell] = level
	if chunk_water.is_empty():
		new_water.erase(owner)
	else:
		new_water[owner] = chunk_water
	_water = new_water
	for d in [Vector3i.ZERO, Vector3i.LEFT, Vector3i.RIGHT, Vector3i.FORWARD, Vector3i.BACK, Vector3i.DOWN]:
		_water_dirty[chunk_coord(Vector3(cell + d))] = true


## A bucket scoops up a still block of water. Returns true if it did.
func take_water(cell: Vector3i) -> bool:
	if water_at(cell) != TerrainGenerator.WATER_SOURCE:
		return false
	_set_water(cell, 0)
	_wake_water(cell)
	return true


## A water bucket pours a still block of water into an open space.
func pour_water(cell: Vector3i) -> bool:
	if is_solid_cell(cell) or build.has_piece(cell) or water_at(cell) == TerrainGenerator.WATER_SOURCE:
		return false
	_clear_plant(cell)
	_set_water(cell, TerrainGenerator.WATER_SOURCE)
	_wake_water(cell)
	return true


func _wake_water(cell: Vector3i) -> void:
	_water_active[cell] = true
	for d in [Vector3i.LEFT, Vector3i.RIGHT, Vector3i.UP, Vector3i.DOWN, Vector3i.FORWARD, Vector3i.BACK]:
		_water_active[cell + d] = true


## One step of Minecraft-style water: it falls straight down, spreads up to
## seven blocks across flat ground, dries up when its source is cut off, and
## two still blocks side by side fill the gap between them for good.
func _tick_water() -> void:
	if _water_active.is_empty():
		return
	var cells: Array = _water_active.keys()
	_water_active = {}
	if cells.size() > WATER_BUDGET:
		for c: Vector3i in cells.slice(WATER_BUDGET):
			_water_active[c] = true
		cells = cells.slice(0, WATER_BUDGET)
	var changes := {}
	for c: Vector3i in cells:
		var want := _wanted_water(c)
		if want != water_at(c):
			changes[c] = want
	for c: Vector3i in changes:
		_set_water(c, changes[c])
		_wake_water(c)


func _wanted_water(c: Vector3i) -> int:
	if is_solid_cell(c):
		return 0
	var here := water_at(c)
	if here == TerrainGenerator.WATER_SOURCE:
		return here
	if water_at(c + Vector3i.UP) > 0:
		return TerrainGenerator.WATER_FALLING
	var below := c + Vector3i.DOWN
	var resting := is_solid_cell(below) or water_at(below) == TerrainGenerator.WATER_SOURCE
	var best := 0
	var sources := 0
	for d in [Vector3i.LEFT, Vector3i.RIGHT, Vector3i.FORWARD, Vector3i.BACK]:
		var nb: Vector3i = c + d
		var l := water_at(nb)
		if l <= 0:
			continue
		if l == TerrainGenerator.WATER_SOURCE:
			sources += 1
		# Water only spreads sideways from where it rests on something.
		var under: Vector3i = nb + Vector3i.DOWN
		if not (is_solid_cell(under) or water_at(under) == TerrainGenerator.WATER_SOURCE):
			continue
		best = maxi(best, 7 if l >= TerrainGenerator.WATER_SOURCE else l - 1)
	if sources >= 2 and resting:
		return TerrainGenerator.WATER_SOURCE
	return best


func _redraw_water() -> void:
	var done := 0
	for coord: Vector3i in _water_dirty.keys():
		_water_dirty.erase(coord)
		var chunk: TerrainChunk = _chunks.get(coord)
		if chunk == null:
			continue
		var column := Vector2i(coord.x, coord.z)
		var tops: Variant = _chunk_tops.get(column)
		if tops == null:
			if _chunk_tops.size() > 400:
				_chunk_tops.clear()
			tops = generator.chunk_tops(coord)
			_chunk_tops[column] = tops
		chunk.apply_water(generator.build_water(coord, tops, _edits, _water))
		done += 1
		if done >= 4:
			break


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
	# Now and then a sapling falls out too, like leaves in Minecraft.
	if randf() < 0.2:
		drops[StringName(species + "_sapling")] = 1
	drop_items(drops, canopy, from, 1.6)
	return ""


## One axe swing. Returns true when the tree comes down.
func chop_tree(chunk: TerrainChunk, index: int, from: Vector3) -> bool:
	var tree: Dictionary = chunk.trees[index]
	tree["hits"] += 1
	if tree["hits"] < Game.chops_needed():
		chunk.wobble_tree(index, 0.6)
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
		# Blocks of wood, one for about each block of trunk.
		var drops := { &"wood": randi_range(4, 6), &"leaves": randi_range(2, 4), &"sticks": randi_range(0, 2) }
		var species := TreeBuilder.species_of(tree["kind"])
		if species == "apple_tree":
			drops[&"apples"] = randi_range(1, 3)
		elif species == "oak" and randf() < 0.25:
			drops[&"apples"] = 1
		if randf() < 0.75:
			drops[StringName(species + "_sapling")] = randi_range(1, 2)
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


func spawn_pickup(item: StringName, at: Vector3, velocity: Vector3, amount := 1) -> Node3D:
	var p := PICKUP.new()
	p.setup(item, self, velocity)
	p.count = amount
	add_child(p)
	p.global_position = at
	return p
