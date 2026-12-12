class_name Herd
extends Node3D
## Keeps the world feeling lived in: small groups of cows, pigs and sheep turn
## up on open grass a little way from you, and ones far behind are let go.
## Animals close by are saved with the world.

const MAX_NEARBY := 12
const SPAWN_MIN := 22.0
const SPAWN_MAX := 44.0
const LET_GO := 110.0
const LOOK_EVERY := 2.5

var world: World
var _timer := 1.0


func animals() -> Array[Animal]:
	var out: Array[Animal] = []
	for c in get_children():
		if c is Animal and (c as Animal).state != "dead":
			out.append(c)
	return out


func spawn(kind: String, at: Vector3) -> Animal:
	var a := Animal.new()
	a.setup(kind, world)
	add_child(a)
	a.global_position = at
	return a


func _process(delta: float) -> void:
	if world == null or world.focus == null:
		return
	_timer -= delta
	if _timer > 0.0:
		return
	_timer = LOOK_EVERY
	var me := world.focus.global_position
	var near := 0
	for a in animals():
		var d := Vector2(a.global_position.x - me.x, a.global_position.z - me.z).length()
		if d > LET_GO:
			a.queue_free()
		elif d < SPAWN_MAX + 20.0:
			near += 1
	if near < MAX_NEARBY:
		_try_group(me)


## Looks for a patch of open grass a little way off and puts 2 to 4 animals of
## one kind on it.
func _try_group(me: Vector3) -> void:
	var a := randf() * TAU
	var r := randf_range(SPAWN_MIN, SPAWN_MAX)
	var x := floori(me.x + cos(a) * r)
	var z := floori(me.z + sin(a) * r)
	var spot := _grass_spot(x, z)
	if spot == Vector3.INF:
		return
	var roll := randf()
	var kind := "sheep" if roll < 0.36 else ("cow" if roll < 0.7 else "pig")
	for i in randi_range(2, 4):
		var p := _grass_spot(x + randi_range(-3, 3), z + randi_range(-3, 3))
		if p != Vector3.INF:
			spawn(kind, p)


## The top of a grass column with room to stand, or Vector3.INF.
func _grass_spot(x: int, z: int) -> Vector3:
	var top := world.top_at(x, z)
	var cell := Vector3i(x, top, z)
	if not world.block_at(cell) in World.GRAZABLE:
		return Vector3.INF
	if world.block_at(cell + Vector3i.UP) != TerrainGenerator.Block.AIR or world.block_at(cell + Vector3i(0, 2, 0)) != TerrainGenerator.Block.AIR:
		return Vector3.INF
	var at := Vector3(x + 0.5, top + 1.05, z + 0.5)
	if world.is_water(at) or not world.ground_ready(at):
		return Vector3.INF
	return at


func save_state() -> Array:
	var out := []
	for a in animals():
		out.append([a.species, a.global_position, a.rotation.y, a.health])
	return out


func restore_state(data: Array) -> void:
	for entry: Array in data:
		if entry.size() < 4 or not Animal.SPECIES.has(entry[0]):
			continue
		var a := spawn(entry[0], entry[1])
		a.rotation.y = entry[2]
		a.health = entry[3]
