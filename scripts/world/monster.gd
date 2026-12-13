class_name Monster
extends CharacterBody3D
## A night monster, Willow's own (Blender-made) take on Minecraft's two
## classics, behaving the way they do there:
## - Zombie: 20 health. Shuffles toward you with its arms out once it sees
##   you (within 35 blocks), hits for 3 (a heart and a half) about once a
##   second when it reaches you, and drops 0-2 rotten flesh.
## - Skeleton: 20 health. Keeps its distance, draws its bow and shoots an
##   arrow about every 2 seconds (2-5 damage), backs off when you rush it,
##   and drops 0-2 bones and 0-2 arrows.
## Both burn in sunlight unless they're in water or something shades them,
## and in creative they wander about but leave you alone.

signal died(monster: Monster)

const TICK := 1.0 / 20.0
const KINDS := {
	"zombie": { "health": 20.0, "speed": 2.3, "chase": 2.3,
		"drops": { &"rotten_flesh": [0, 2] } },
	"skeleton": { "health": 20.0, "speed": 2.5, "chase": 2.5,
		"drops": { &"bone": [0, 2], &"arrow": [0, 2] } },
}
const SIZE := Vector3(0.6, 1.95, 0.6)
const SEE := 35.0             # how far a zombie notices you (Minecraft's follow range)
const SKELETON_SEE := 16.0
const ZOMBIE_REACH := 1.5
const ZOMBIE_HIT := 3.0
const ZOMBIE_HIT_EVERY := 1.0
const SHOOT_RANGE := 15.0
const SHOOT_EVERY := 2.0      # normal difficulty: 40 ticks between shots
const DRAW_TIME := 1.0        # the bow is drawn for 20 ticks first
const HURT_COOLDOWN := 0.5
const JUMP_SPEED := 6.4

var kind := "zombie"
var health := 20.0
var world: World
var player: Player
var vitals: Vitals
var day: DayCycle
## "wander", "chase", "dead"
var state := "wander"
var burning := 0.0   # seconds left on fire

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)
var _model: CharacterModel
var _meshes: Array[MeshInstance3D] = []
var _target := Vector3.ZERO
var _wander_left := 0.0
var _heading := 0.0
var _hurt_left := 0.0
var _flash_left := 0.0
var _attack_left := 0.0
var _draw := -1.0          # seconds into drawing the bow, < 0 when not drawing
var _shoot_wait := 1.0
var _say_left := randf_range(4.0, 14.0)
var _sun_check := 0.0
var _burn_tick := 0.0
var _fire: CPUParticles3D
var _far_time := 0.0
var _strafe := 1.0
var _strafe_left := 0.0
var _look_pitch := 0.0

static var _flash_mat: StandardMaterial3D


func setup(new_kind: String, in_world: World, the_player: Player, the_vitals: Vitals, the_day: DayCycle) -> void:
	kind = new_kind
	world = in_world
	player = the_player
	vitals = the_vitals
	day = the_day
	health = KINDS[kind]["health"]


func _ready() -> void:
	add_to_group("monsters")
	collision_layer = 16
	collision_mask = 1 | 4 | 8 | 16
	floor_snap_length = 0.3
	floor_max_angle = deg_to_rad(50.0)
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = SIZE
	shape.shape = box
	shape.position.y = SIZE.y * 0.5
	add_child(shape)
	# The model is drawn 32 Minecraft pixels tall; grow it to its full height.
	var visual := Node3D.new()
	visual.scale = Vector3.ONE * (SIZE.y / CharacterModel.MODEL_HEIGHT)
	add_child(visual)
	_model = CharacterModel.new()
	visual.add_child(_model)
	_model.set_kind(kind)
	for mesh: MeshInstance3D in _model.find_children("*", "MeshInstance3D", true, false):
		_meshes.append(mesh)
	_heading = randf() * TAU
	_wander_left = randf_range(1.0, 4.0)
	_target = global_position


## Whether a hit can land now.
func can_hurt() -> bool:
	return state != "dead" and _hurt_left <= 0.0


## A hit from the player: flashes red, gets knocked back, turns on you.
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
	var mouth := global_position + Vector3.UP * 1.6
	Sound.play(&"attack", mouth, 0.0, 0.08)
	if health <= 0.0:
		Sound.play(StringName(kind + "_death"), mouth, 0.0, 0.05)
		_die(away)
	else:
		Sound.play(StringName(kind + "_hurt"), mouth, 0.0, 0.1)
		_say_left = randf_range(5.0, 12.0)
		if _hunts():
			state = "chase"
	return true


func _die(away: Vector3) -> void:
	state = "dead"
	_draw = -1.0
	set_collision_layer_value(5, false)
	if _fire != null:
		_fire.emitting = false
	var drops: Dictionary = KINDS[kind]["drops"]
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
		if is_instance_valid(m):
			m.material_overlay = _flash_mat if on else null


## Whether it goes after you (not in creative, and not once you're dead).
func _hunts() -> bool:
	return player != null and not Game.is_creative() and vitals != null and not vitals.dead


func _physics_process(delta: float) -> void:
	if world != null and not world.ground_ready(global_position):
		return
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
	_sunlight(delta)
	_voice(delta)

	var to_player := Vector3.ZERO
	var dist := INF
	if player != null:
		to_player = player.global_position - global_position
		dist = to_player.length()
	var sees := _hunts() and dist < (SEE if kind == "zombie" else SKELETON_SEE) and _can_see()
	if sees:
		state = "chase"
	elif state == "chase" and (not _hunts() or dist > SEE + 4.0):
		state = "wander"
		_draw = -1.0

	var want := Vector3.ZERO
	var speed: float = KINDS[kind]["speed"]
	var face_dir := Vector3.ZERO
	if state == "chase":
		var flat := Vector3(to_player.x, 0, to_player.z)
		face_dir = flat
		if kind == "zombie":
			if flat.length() > ZOMBIE_REACH * 0.8:
				want = flat.normalized() * KINDS[kind]["chase"]
			_zombie_attack(delta, dist)
		else:
			want = _skeleton_move(delta, flat, dist, sees)
	else:
		_wander_left -= delta
		var to := _target - global_position
		to.y = 0.0
		if _wander_left <= 0.0:
			_wander_left = randf_range(2.0, 7.0)
			if randf() < 0.5:
				var a := randf() * TAU
				_target = global_position + Vector3(cos(a), 0, sin(a)) * randf_range(3.0, 8.0)
			else:
				_target = global_position
		elif to.length() > 0.6:
			want = to.normalized() * speed * 0.45
			face_dir = to

	var in_water := world != null and world.is_water(global_position + Vector3.UP * 0.9)
	if in_water:
		velocity.y = move_toward(velocity.y, 1.6, delta * 10.0)
	elif not is_on_floor():
		velocity.y -= _gravity * delta
	var on_ground := is_on_floor()
	var steer := 10.0 if on_ground else 2.0
	velocity.x = move_toward(velocity.x, want.x, delta * steer)
	velocity.z = move_toward(velocity.z, want.z, delta * steer)
	move_and_slide()
	if want.length() > 0.1 and on_ground and is_on_wall():
		velocity.y = JUMP_SPEED
	if face_dir.length() > 0.05:
		_heading = atan2(-face_dir.x, -face_dir.z)
	var look_pitch := 0.0
	if state == "chase" and dist < INF:
		var eye := global_position + Vector3.UP * 1.7
		var at := player.global_position + Vector3.UP * 1.5
		look_pitch = -atan2(at.y - eye.y, Vector2(at.x - eye.x, at.z - eye.z).length())
	_look_pitch = look_pitch
	_model.update(delta, velocity, _heading, look_pitch, false, false)
	_pose_arms()
	_despawn_check(delta, dist)


## Can it see you? A straight line from its eyes to yours with no ground or
## building in between.
func _can_see() -> bool:
	var from := global_position + Vector3.UP * 1.7
	var to := player.global_position + Vector3.UP * 1.5
	var query := PhysicsRayQueryParameters3D.create(from, to, 1 | 8)
	query.exclude = [get_rid()]
	return get_world_3d().direct_space_state.intersect_ray(query).is_empty()


func _zombie_attack(delta: float, dist: float) -> void:
	_attack_left -= delta
	if _attack_left > 0.0 or vitals == null:
		return
	var dy := player.global_position.y - global_position.y
	if dist <= ZOMBIE_REACH + 0.3 and absf(dy) < 1.6:
		_attack_left = ZOMBIE_HIT_EVERY
		_model.swing()
		vitals.damage(ZOMBIE_HIT, global_position, "was slain by a zombie")


## Minecraft's skeleton: closes in while you're far, backs away when you're
## close, circles a little, and draws and looses an arrow when it can see you.
func _skeleton_move(delta: float, flat: Vector3, dist: float, sees: bool) -> Vector3:
	var speed: float = KINDS[kind]["chase"]
	var dir := flat.normalized() if flat.length() > 0.01 else Vector3.FORWARD
	var want := Vector3.ZERO
	if dist > SHOOT_RANGE * 0.75 or not sees:
		want = dir * speed
	elif dist < SHOOT_RANGE * 0.35:
		want = -dir * speed * 0.8
	_strafe_left -= delta
	if _strafe_left <= 0.0:
		_strafe_left = randf_range(1.0, 3.0)
		_strafe = -1.0 if randf() < 0.5 else 1.0
	if sees and dist <= SHOOT_RANGE:
		want += dir.cross(Vector3.UP) * _strafe * speed * 0.5
	_shoot_wait -= delta
	if sees and dist <= SHOOT_RANGE:
		if _draw < 0.0 and _shoot_wait <= 0.0:
			_draw = 0.0
		if _draw >= 0.0:
			_draw += delta
			if _draw >= DRAW_TIME:
				_draw = -1.0
				_shoot_wait = SHOOT_EVERY - DRAW_TIME
				_shoot(dist)
	else:
		_draw = -1.0
	return want


func _shoot(dist: float) -> void:
	var from := global_position + Vector3.UP * 1.45
	var at := player.global_position + Vector3.UP * 1.1
	# Aim a little above, more the further away, for the drop (like
	# Minecraft: dy + horizontal distance * 0.2).
	var flat := Vector2(at.x - from.x, at.z - from.z).length()
	at.y += flat * 0.2 * 0.5
	var dir := (at - from).normalized()
	# A small wobble, so it doesn't hit every time.
	dir = (dir + Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * 0.035).normalized()
	from += Vector3(dir.x, 0, dir.z).normalized() * 0.5
	var arrow := Arrow.new()
	arrow.vitals = vitals
	arrow.player = player
	arrow.shooter = self
	get_parent().add_child(arrow)
	arrow.launch(from, dir * Arrow.SPEED, randi_range(2, 4) + (1 if randf() < 0.15 else 0))
	Sound.play(&"bow_shoot", from, 0.0, 0.1)


## Zombies hold their arms out; a skeleton raises its bow to aim.
func _pose_arms() -> void:
	var arm_r: Node3D = _model.parts.get("arm_r")
	var arm_l: Node3D = _model.parts.get("arm_l")
	if arm_r == null or arm_l == null:
		return
	if kind == "zombie":
		var sway := sin(Time.get_ticks_msec() * 0.003) * 0.05
		var lunge := 0.0
		arm_r.rotation = Vector3(PI * 0.5 - 0.1 + sway + lunge, -0.1, 0.05)
		arm_l.rotation = Vector3(PI * 0.5 - 0.1 - sway + lunge, 0.1, -0.05)
	elif _draw >= 0.0 or state == "chase":
		var head: Node3D = _model.parts.get("head")
		var pitch := head.rotation.x if head != null else 0.0
		arm_l.rotation = Vector3(PI * 0.5 + pitch, 0.1 + 0.4, 0.0)
		var pull := clampf(_draw / DRAW_TIME, 0.0, 1.0) if _draw >= 0.0 else 0.0
		arm_r.rotation = Vector3(PI * 0.5 + pitch, -0.1 - 0.5 * pull, 0.0)


## Sunlight sets it alight (once a second, like Minecraft's check), unless
## it's in water or something above shades it. Fire does 1 damage a second.
func _sunlight(delta: float) -> void:
	_sun_check -= delta
	if _sun_check <= 0.0:
		_sun_check = 1.0
		if day != null and day.is_bright_day() and not _in_water() and _sky_above():
			burning = maxf(burning, 8.0)
	if _in_water():
		burning = 0.0
	if burning > 0.0:
		burning -= delta
		_burn_tick -= delta
		if _burn_tick <= 0.0:
			_burn_tick = 1.0
			Sound.play(&"burn", global_position + Vector3.UP, -4.0, 0.1)
			_fire_hurt(1.0)
	_show_fire(burning > 0.0)


func _fire_hurt(amount: float) -> void:
	if state == "dead":
		return
	health -= amount
	_flash_left = 0.3
	_set_flash(true)
	if health <= 0.0:
		Sound.play(StringName(kind + "_death"), global_position + Vector3.UP * 1.6, 0.0, 0.05)
		_die(Vector3.ZERO)
	else:
		Sound.play(StringName(kind + "_hurt"), global_position + Vector3.UP * 1.6, -3.0, 0.1)


func _in_water() -> bool:
	return world != null and world.is_water(global_position + Vector3.UP * 0.5)


func _sky_above() -> bool:
	var from := global_position + Vector3.UP * 2.0
	var query := PhysicsRayQueryParameters3D.create(from, from + Vector3.UP * 60.0, 1 | 4 | 8)
	query.exclude = [get_rid()]
	return get_world_3d().direct_space_state.intersect_ray(query).is_empty()


## Little licks of flame, our own soft orange sparks.
func _show_fire(on: bool) -> void:
	if not on:
		if _fire != null:
			_fire.emitting = false
		return
	if _fire == null:
		_fire = CPUParticles3D.new()
		var quad := QuadMesh.new()
		quad.size = Vector2(0.16, 0.16)
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		mat.vertex_color_use_as_albedo = true
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		quad.material = mat
		_fire.mesh = quad
		_fire.amount = 28
		_fire.lifetime = 0.6
		_fire.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		_fire.emission_box_extents = Vector3(0.3, 0.9, 0.3)
		_fire.position = Vector3(0, 1.0, 0)
		_fire.direction = Vector3.UP
		_fire.spread = 12.0
		_fire.gravity = Vector3(0, 1.5, 0)
		_fire.initial_velocity_min = 0.6
		_fire.initial_velocity_max = 1.2
		_fire.scale_amount_min = 0.6
		_fire.scale_amount_max = 1.3
		var ramp := Gradient.new()
		ramp.set_color(0, Color(1.0, 0.92, 0.45, 1.0))
		ramp.add_point(0.45, Color(1.0, 0.55, 0.15, 0.9))
		ramp.set_color(ramp.get_point_count() - 1, Color(0.8, 0.2, 0.08, 0.0))
		_fire.color_ramp = ramp
		add_child(_fire)
	_fire.emitting = true


func _voice(delta: float) -> void:
	_say_left -= delta
	if _say_left <= 0.0:
		_say_left = randf_range(6.0, 18.0)
		Sound.play(StringName(kind + "_say"), global_position + Vector3.UP * 1.6, -2.0, 0.1)


## Like Minecraft: a monster far from you for a while quietly goes away.
func _despawn_check(delta: float, dist: float) -> void:
	if dist > 128.0:
		queue_free()
		return
	if dist > 40.0:
		_far_time += delta
		if _far_time > 30.0 and randf() < delta * 0.05:
			queue_free()
	else:
		_far_time = 0.0
