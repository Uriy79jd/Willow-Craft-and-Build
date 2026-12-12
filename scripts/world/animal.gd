class_name Animal
extends CharacterBody3D
## A friendly farm animal (cow, pig or sheep), Blender-made in Willow's cozy
## style. It ambles about, stops to look around, puts its head down to graze
## (eating the grass under it), and runs off in a panic when hit. A few hits
## take it down in survival and creative alike, fewer with a sword.

signal died(animal: Animal)

const SPECIES := {
	"cow": { "health": 5, "speed": 1.15, "size": Vector3(0.82, 1.32, 1.2),
		"drops": { &"raw_beef": [1, 3], &"leather": [0, 2] } },
	"pig": { "health": 4, "speed": 1.25, "size": Vector3(0.7, 0.86, 1.0),
		"drops": { &"raw_porkchop": [1, 3] } },
	"sheep": { "health": 4, "speed": 1.15, "size": Vector3(0.78, 1.22, 1.08),
		"drops": { &"raw_mutton": [1, 2], &"wool": [1, 1] } },
}
const LEGS := ["leg_fl", "leg_fr", "leg_bl", "leg_br"]
const TICK := 1.0 / 20.0
const GRAZE_TIME := 2.0          # seconds with the head down, like Minecraft's sheep
const PANIC_TIME := 5.0
const HURT_COOLDOWN := 0.45

var species := "cow"
var health := 5.0
var world: World
## What it is doing: "idle", "walk", "graze", "panic" or "dead".
var state := "idle"

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)
var _model: Node3D
var _parts: Dictionary = {}
var _rest: Dictionary = {}
var _meshes: Array[MeshInstance3D] = []
var _state_left := 1.0
var _target := Vector3.ZERO
var _heading := 0.0
var _limb_pos := 0.0
var _limb_amount := 0.0
var _head_down := 0.0
var _hurt_left := 0.0
var _flash_left := 0.0
var _dead_time := 0.0
var _age := randf() * 100.0
var _last_pos := Vector3.ZERO
var _stuck := 0.0
var _has_eaten := false
## Like Minecraft: an animal calls out now and then (a moo, an oink, a baa),
## and its hooves patter softly as it walks.
var _say_left := randf_range(3.0, 20.0)
var _walked := 0.0

static var _flash_mat: StandardMaterial3D


func setup(kind: String, in_world: World) -> void:
	species = kind
	world = in_world
	health = SPECIES[kind]["health"]


func _ready() -> void:
	collision_layer = 16
	collision_mask = 1 | 4 | 8 | 16
	floor_snap_length = 0.3
	floor_max_angle = deg_to_rad(50.0)
	var size: Vector3 = SPECIES[species]["size"]
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	shape.position.y = size.y * 0.5
	add_child(shape)
	_model = Node3D.new()
	add_child(_model)
	var path := "res://models/animals/%s.glb" % species
	if ResourceLoader.exists(path):
		var scene: Node3D = (load(path) as PackedScene).instantiate()
		_model.add_child(scene)
		for key in ["body", "head"] + LEGS:
			var node := scene.find_child(key, true, false) as Node3D
			if node != null:
				_parts[key] = node
				_rest[key] = node.position
		for mesh: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
			_meshes.append(mesh)
			for i in mesh.mesh.get_surface_count():
				var mat := mesh.mesh.surface_get_material(i)
				mesh.set_surface_override_material(i, CharacterModel.material(mat.resource_name if mat != null else ""))
	_heading = randf() * TAU
	rotation.y = _heading
	_last_pos = global_position
	_pick_next()


## Whether a hit can land now (it can't for a moment after the last one).
func can_hurt() -> bool:
	return state != "dead" and _hurt_left <= 0.0


## A hit from the player: it flashes red, gets knocked back and runs off.
## Returns true when it lands.
func hurt(damage: float, from: Vector3) -> bool:
	if not can_hurt():
		return false
	health -= damage
	_hurt_left = HURT_COOLDOWN
	_flash_left = 0.3
	_set_flash(true)
	var away := global_position - from
	away.y = 0.0
	away = away.normalized() if away.length() > 0.01 else Vector3.FORWARD
	velocity = away * 5.0 + Vector3.UP * 4.2
	var mouth := global_position + Vector3.UP * 0.8
	Sound.play(&"attack", mouth, 0.0, 0.08)
	if health <= 0.0:
		# Like Minecraft: the pig has its own last squeal, the others their hurt cry, a bit low.
		if species == "pig":
			Sound.play(&"pig_death", mouth, 0.0, 0.05)
		else:
			Sound.play(StringName(species + "_hurt"), mouth, 0.0, 0.05, 0.85)
	else:
		Sound.play(StringName(species + "_hurt"), mouth, 0.0, 0.1)
		_say_left = randf_range(4.0, 12.0)
	if health <= 0.0:
		_die(away)
	else:
		state = "panic"
		_state_left = PANIC_TIME
		_target = global_position + away * 8.0
	return true


func _die(away: Vector3) -> void:
	state = "dead"
	_dead_time = 0.0
	# Tip over sideways, like Minecraft, then puff away.
	set_collision_layer_value(5, false)
	var drops: Dictionary = SPECIES[species]["drops"]
	var tip := create_tween()
	tip.tween_property(_model, "rotation:z", deg_to_rad(90.0), 0.45).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	tip.tween_interval(0.35)
	tip.tween_callback(func() -> void:
		var at := global_position + Vector3.UP * 0.5
		Debris.burst(get_parent(), at, &"", 22, Color(0.95, 0.95, 0.95))
		Sound.play(&"pickup", at, -2.0, 0.05, 0.55)
		if world != null:
			for item: StringName in drops:
				var range: Array = drops[item]
				for i in randi_range(range[0], range[1]):
					world.spawn_pickup(item, at, away * 1.2 + Vector3(randf_range(-1, 1), randf_range(2.0, 3.2), randf_range(-1, 1)))
		died.emit(self)
		queue_free())


func _set_flash(on: bool) -> void:
	if _flash_mat == null:
		_flash_mat = StandardMaterial3D.new()
		_flash_mat.albedo_color = Color(1.0, 0.1, 0.08, 0.5)
		_flash_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_flash_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for m in _meshes:
		m.material_overlay = _flash_mat if on else null


# ------------------------------------------------------------------- brain

func _pick_next() -> void:
	var roll := randf()
	if roll < 0.35:
		state = "idle"
		_state_left = randf_range(2.0, 6.0)
	elif roll < 0.6 and _grass_here():
		state = "graze"
		_state_left = GRAZE_TIME
	else:
		state = "walk"
		_state_left = randf_range(3.0, 7.0)
		var a := randf() * TAU
		_target = global_position + Vector3(cos(a), 0, sin(a)) * randf_range(3.0, 8.0)


func _grass_here() -> bool:
	if world == null:
		return false
	var cell := world.cell_of(global_position + Vector3.UP * 0.2)
	return world.plant_at(cell) in Plants.GRASS or world.block_at(cell + Vector3i.DOWN) in World.GRAZABLE


func _physics_process(delta: float) -> void:
	if world != null and not world.ground_ready(global_position):
		return # wait for the ground to load under us
	_age += delta / TICK
	_hurt_left -= delta
	if _flash_left > 0.0:
		_flash_left -= delta
		if _flash_left <= 0.0:
			_set_flash(false)
	if state == "dead":
		velocity.x = move_toward(velocity.x, 0.0, delta * 8.0)
		velocity.z = move_toward(velocity.z, 0.0, delta * 8.0)
		velocity.y -= _gravity * delta
		move_and_slide()
		return

	_state_left -= delta
	var want := Vector3.ZERO
	var speed: float = SPECIES[species]["speed"]
	match state:
		"walk", "panic":
			var to := _target - global_position
			to.y = 0.0
			if to.length() < 0.6:
				if state == "panic" and _state_left > 0.0:
					var a := randf() * TAU
					_target = global_position + Vector3(cos(a), 0, sin(a)) * randf_range(4.0, 8.0)
				else:
					_state_left = 0.0
			else:
				want = to.normalized() * (speed * (2.1 if state == "panic" else 1.0))
		"graze":
			if _state_left <= GRAZE_TIME * 0.35 and not _has_eaten:
				_has_eaten = true
				_eat()
	if _state_left <= 0.0:
		_has_eaten = false
		_pick_next()

	# Water: float and paddle, like Minecraft's animals.
	var in_water := world != null and world.is_water(global_position + Vector3.UP * 0.45)
	if in_water:
		velocity.y = move_toward(velocity.y, 1.6, delta * 10.0)
	elif not is_on_floor():
		velocity.y -= _gravity * delta
	var on_ground := is_on_floor()
	var steer := 10.0 if on_ground else 2.0
	velocity.x = move_toward(velocity.x, want.x, delta * steer)
	velocity.z = move_toward(velocity.z, want.z, delta * steer)
	move_and_slide()
	# Hop up a block when something's in the way.
	if want.length() > 0.1 and on_ground and is_on_wall():
		velocity.y = 6.4
	# Walking into nothing for a while: give up and do something else.
	var moved := (global_position - _last_pos).length()
	_voice_and_steps(delta, moved, on_ground)
	_last_pos = global_position
	if want.length() > 0.1 and moved < delta * 0.2:
		_stuck += delta
		if _stuck > 1.5:
			_stuck = 0.0
			_state_left = 0.0
	else:
		_stuck = 0.0
	if want.length() > 0.1:
		_heading = lerp_angle(_heading, atan2(-want.x, -want.z), clampf(delta * 6.0, 0.0, 1.0))
		rotation.y = _heading
	_animate(delta)


func _voice_and_steps(delta: float, moved: float, on_ground: bool) -> void:
	_say_left -= delta
	if _say_left <= 0.0:
		# Minecraft's animals call every 4 s at the soonest, about every 10-20 s.
		_say_left = randf_range(8.0, 22.0)
		Sound.play(StringName(species + "_say"), global_position + Vector3.UP * 0.8, 0.0, 0.1)
	if on_ground and moved > 0.0:
		_walked += moved
		if _walked > 1.3:
			_walked = 0.0
			Sound.play(&"hoof_step", global_position, 0.0, 0.1, 0.9 if species == "cow" else 1.05)


## Eats the grass under its nose: tall grass gets shorter, short grass goes,
## and a grass block gets bald patches.
func _eat() -> void:
	if world == null:
		return
	var cell := world.cell_of(global_position + Vector3.UP * 0.2)
	world.graze(cell)


# --------------------------------------------------------------- animation

func _animate(delta: float) -> void:
	var ticks := delta / TICK
	var flat := Vector3(velocity.x, 0, velocity.z)
	var target := minf(flat.length() * TICK * 4.0, 1.0)
	_limb_amount += (target - _limb_amount) * (1.0 - pow(0.6, ticks))
	_limb_pos += _limb_amount * ticks
	# Minecraft's four-legged walk: diagonal legs swing together.
	var swing := cos(_limb_pos * 0.6662) * 1.4 * _limb_amount
	_rot("leg_fl", Vector3(swing, 0, 0))
	_rot("leg_br", Vector3(swing, 0, 0))
	_rot("leg_fr", Vector3(-swing, 0, 0))
	_rot("leg_bl", Vector3(-swing, 0, 0))
	# Head down to graze, with a little chewing nod; a slow look about otherwise.
	var down := 1.0 if state == "graze" else 0.0
	_head_down = move_toward(_head_down, down, delta * 4.0)
	var chew := sin(_age * 0.9) * 0.12 * _head_down
	var look := sin(_age * 0.03) * 0.35 * (1.0 - _head_down) * (1.0 if state == "idle" else 0.3)
	if _parts.has("head"):
		var head: Node3D = _parts["head"]
		head.rotation = Vector3(-1.0 * _head_down + chew, look, 0)
		head.position = _rest["head"] + Vector3(0, -0.12 * _head_down, -0.04 * _head_down)
	# Breathing.
	if _parts.has("body"):
		var b := sin(_age * TICK * TAU / 3.2)
		(_parts["body"] as Node3D).scale = Vector3(1.0 + 0.012 * b, 1.0, 1.0)


func _rot(key: String, euler: Vector3) -> void:
	if _parts.has(key):
		(_parts[key] as Node3D).rotation = euler
