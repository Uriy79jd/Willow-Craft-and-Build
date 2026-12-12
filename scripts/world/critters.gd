class_name Critters
extends Node3D
## The little life of the world: butterflies drifting over the grass, and
## beehives hanging in some of the leafy trees with bees buzzing round them.
## Knock a hive down and its bees come after you.

const HIVE_TREES := ["oak", "birch", "apple_tree", "cherry", "maple"]
const HIVE_EVERY := 6            # about one leafy tree in six has a hive
const BEES_PER_HIVE := 3
const BUTTERFLIES := 7
const BUTTERFLY_RANGE := 22.0
const HIVE_RANGE := 70.0
const BUTTERFLY_COLOURS := [
	Color("f2a541"), Color("f7d24a"), Color("8fc3f0"), Color("f29bc0"), Color("ffffff"), Color("b48ef0"),
]

var world: World
## Hives knocked down, by tree key, so they stay down.
var hives_down: Dictionary = {}
var _hives: Dictionary = {}      # tree key -> Beehive
var _timer := 0.0


func _ready() -> void:
	if world != null:
		world.chunk_loaded.connect(_on_chunk_loaded)


func _on_chunk_loaded(coord: Vector3i) -> void:
	var chunk: TerrainChunk = world.chunk_at(coord)
	if chunk == null:
		return
	for i in chunk.trees.size():
		var tree: Dictionary = chunk.trees[i]
		var key: String = str(tree["key"])
		if _hives.has(key) or hives_down.has(key) or tree.get("felled", false):
			continue
		if not TreeBuilder.species_of(tree["kind"]) in HIVE_TREES:
			continue
		if absi(hash(key)) % HIVE_EVERY != 0:
			continue
		var xform := chunk.tree_world_transform(i)
		if xform.origin.distance_to(world.focus.global_position if world.focus else xform.origin) > HIVE_RANGE:
			continue
		_add_hive(key, xform, tree["kind"])


func _add_hive(key: String, xform: Transform3D, kind := "") -> void:
	# Grown round one of the tree's own main branches, where it runs level.
	var spot := TreeBuilder.hive_spot(kind) if kind != "" else []
	var at: Vector3
	var along := xform.basis.x.normalized()
	if spot.is_empty():
		var s := xform.basis.get_scale().y
		at = xform.origin + Vector3.UP * (2.15 * s) + along * (0.75 * s)
	else:
		at = xform * (spot[0] as Vector3)
		along = xform.basis * (spot[1] as Vector3)
		# Sit a touch low, so the branch runs through the hive's top.
		at -= Vector3.UP * (spot[2] as float) * xform.basis.get_scale().y * 0.25
	along.y = 0.0
	if along.length() < 0.01:
		along = Vector3.RIGHT
	var hive := Beehive.new()
	hive.key = key
	hive.critters = self
	add_child(hive)
	hive.global_position = at
	# The model's branch runs along its X axis.
	hive.rotation.y = atan2(-along.z, along.x)
	_hives[key] = hive
	for i in BEES_PER_HIVE:
		var bee := Bee.new()
		bee.hive = hive
		bee.world = world
		add_child(bee)
		bee.global_position = at + Vector3(randf_range(-1, 1), randf_range(-0.9, 0.0), randf_range(-1, 1))
		hive.bees.append(bee)


## Called by a hive when it's knocked down.
func hive_knocked(hive: Beehive) -> void:
	hives_down[hive.key] = true


func hive_count() -> int:
	return _hives.size()


func _process(delta: float) -> void:
	if world == null or world.focus == null:
		return
	_timer -= delta
	if _timer > 0.0:
		return
	_timer = 1.0
	var me := world.focus.global_position
	# Let go of hives far away (they come back when you return).
	for key: String in _hives.keys():
		var hive: Beehive = _hives[key]
		if not is_instance_valid(hive):
			_hives.erase(key)
			continue
		if hive.global_position.distance_to(me) > HIVE_RANGE + 20.0 and not hive.bees_angry():
			hive.remove()
			_hives.erase(key)
		elif world.is_tree_gone(key) and not hive.fallen:
			hive.fall(null)
	# Keep a few butterflies about.
	var flies: Array[Butterfly] = []
	for c in get_children():
		if c is Butterfly:
			flies.append(c)
	for f in flies:
		if f.global_position.distance_to(me) > BUTTERFLY_RANGE * 1.6:
			f.queue_free()
	if flies.size() < BUTTERFLIES:
		var a := randf() * TAU
		var r := randf_range(6.0, BUTTERFLY_RANGE)
		var x := floori(me.x + cos(a) * r)
		var z := floori(me.z + sin(a) * r)
		var top := world.top_at(x, z)
		if world.block_at(Vector3i(x, top, z)) in World.GRAZABLE and world.water_at(Vector3i(x, top + 1, z)) == 0:
			var fly := Butterfly.new()
			fly.world = world
			fly.colour = BUTTERFLY_COLOURS[randi() % BUTTERFLY_COLOURS.size()]
			add_child(fly)
			fly.global_position = Vector3(x + 0.5, top + 1.6 + randf(), z + 0.5)


func save_state() -> Dictionary:
	return hives_down


func restore_state(data: Dictionary) -> void:
	hives_down = data
