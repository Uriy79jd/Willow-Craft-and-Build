class_name Monsters
extends Node3D
## Brings out zombies and skeletons the way Minecraft does: in the dark. On
## the surface that means at night; down in caves it means any time. They
## only appear a good way off (24 blocks or more, never right next to you),
## up to a handful at once around you, and wander off again when you're far
## away. Sunrise sets the ones on the surface alight.

const MAX_NEAR := 10           # the most at once around you
const SPAWN_EVERY := 1.0       # a try about every second
const MIN_DIST := 24.0
const MAX_DIST := 48.0
## Surface monsters come out from Minecraft's dusk (tick 13000) to dawn.
const NIGHT_FROM := 13000.0
const NIGHT_TO := 23000.0

var world: World
var player: Player
var vitals: Vitals
var day: DayCycle
var enabled := true

var _timer := 0.0


func _process(delta: float) -> void:
	if not enabled or world == null or player == null:
		return
	_timer -= delta
	if _timer > 0.0:
		return
	_timer = SPAWN_EVERY
	if count() >= MAX_NEAR:
		return
	_try_spawn()


func all() -> Array[Monster]:
	var list: Array[Monster] = []
	for child in get_children():
		if child is Monster and (child as Monster).state != "dead":
			list.append(child)
	return list


func count() -> int:
	return all().size()


## Any monster close to a spot? (Minecraft won't let you sleep with one
## within 8 blocks sideways and 5 up or down.)
func any_near(point: Vector3, across := 8.0, up_down := 5.0) -> bool:
	for m in all():
		var d := m.global_position - point
		if Vector2(d.x, d.z).length() <= across and absf(d.y) <= up_down:
			return true
	return false


func is_night() -> bool:
	return day != null and day.time >= NIGHT_FROM and day.time <= NIGHT_TO


func _try_spawn() -> void:
	var a := randf() * TAU
	var r := randf_range(MIN_DIST, MAX_DIST)
	var centre := player.global_position
	var x := floori(centre.x + cos(a) * r)
	var z := floori(centre.z + sin(a) * r)
	var top := world.generator.column_top(x, z)
	var cell := Vector3i(9999, 9999, 9999)
	var underground := randf() < 0.5
	if underground:
		# Somewhere in a cave near your height, well under the ground's top.
		var y := floori(centre.y) + randi_range(-12, 12)
		if y < top - 5:
			cell = _floor_near(Vector3i(x, y, z), 8)
	elif is_night():
		cell = _surface(x, z, top)
	if cell.x == 9999:
		return
	var spot := Vector3(cell) + Vector3(0.5, 0.0, 0.5)
	if spot.distance_to(centre) < MIN_DIST or not world.ground_ready(spot):
		return
	if world.is_water(spot + Vector3.UP * 0.5):
		return
	var monster := Monster.new()
	monster.setup("zombie" if randf() < 0.55 else "skeleton", world, player, vitals, day)
	add_child(monster)
	monster.global_position = spot + Vector3.UP * 0.05


## The top of the ground in a column (including anything built there), with
## two free blocks above it.
func _surface(x: int, z: int, top: int) -> Vector3i:
	var from := Vector3(x + 0.5, top + 24.0, z + 0.5)
	var query := PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * 60.0, 1 | 8)
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return Vector3i(9999, 9999, 9999)
	if (hit["normal"] as Vector3).y < 0.7:
		return Vector3i(9999, 9999, 9999)
	var cell := Vector3i(x, roundi((hit["position"] as Vector3).y), z)
	if not _room(cell):
		return Vector3i(9999, 9999, 9999)
	return cell


## Looks down from a cell for a floor with room for a monster to stand.
func _floor_near(cell: Vector3i, depth: int) -> Vector3i:
	for i in depth:
		var c := cell - Vector3i(0, i, 0)
		if world.is_solid_cell(c - Vector3i.UP) and _room(c):
			return c
	return Vector3i(9999, 9999, 9999)


func _room(cell: Vector3i) -> bool:
	for i in 2:
		var c := cell + Vector3i(0, i, 0)
		if world.is_solid_cell(c) or world.build.has_piece(c):
			return false
	return world.is_solid_cell(cell + Vector3i.DOWN) or world.build.has_piece(cell + Vector3i.DOWN)


## Clears every monster away (a new day after sleeping keeps them, like
## Minecraft, so this is only for tests).
func clear() -> void:
	for m in all():
		m.queue_free()
