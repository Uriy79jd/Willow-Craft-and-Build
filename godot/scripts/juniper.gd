class_name Juniper
extends Node3D
## Juniper: walks the room, uses furniture, and shows how she feels on her face.

signal action_started(text: String)
signal action_finished

const WALK_SPEED := 1.1
const TURN_RATE := 9.0
const OUTLINE := preload("res://shaders/outline.gdshader")
const OUTLINED := ["JuniperBody", "Canvas", "CanvasToe", "ShoeTrim", "Sole", "Lace"]
const LOOPING := ["Idle", "Walk", "Sit", "SitType", "Sleep", "Eat", "Read", "Dance", "Water"]
const FACE_KEYS := ["Blink", "Smile", "Sad", "Angry", "MouthOpen", "BrowsUp", "EyesWide", "Cry"]

enum State { IDLE, WALK, ACT }

var state := State.IDLE
var nav: RoomNav
var model: Node3D
var anim: AnimationPlayer
var body: MeshInstance3D

var _path := PackedVector3Array()
var _path_i := 0
var _pending := {}      # {"item": Dictionary, "action": Dictionary}
var _current := {}
var _left := 0.0        # game minutes left in the current action
var _return_to := Vector3.ZERO
var _yaw := 0.0
var _face_idx := {}
var _face_now := {}
var _face_goal := {}
var _blink_wait := 2.5
var _blink_t := -1.0
var _wave_t := 0.0


func setup(model_scene: PackedScene, room_nav: RoomNav, start: Vector3) -> void:
	nav = room_nav
	model = model_scene.instantiate()
	add_child(model)
	position = start
	anim = model.find_child("AnimationPlayer", true, false)
	for m in model.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		_fix_materials(mi)
		if mi.mesh and mi.find_blend_shape_by_name("Blink") >= 0:
			body = mi
	if body:
		for k in FACE_KEYS:
			_face_idx[k] = body.find_blend_shape_by_name(k)
			_face_now[k] = 0.0
			_face_goal[k] = 0.0
	if anim:
		for n in LOOPING:
			if anim.has_animation(n):
				anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	_play("Idle")
	# say hi when the game starts
	if anim and anim.has_animation("Wave"):
		_wave_t = anim.get_animation("Wave").length
		_play("Wave")


func _fix_materials(mi: MeshInstance3D) -> void:
	if mi.mesh == null:
		return
	for s in mi.mesh.get_surface_count():
		var base := mi.get_active_material(s)
		if not base is BaseMaterial3D:
			continue
		var mat := (base as BaseMaterial3D).duplicate() as BaseMaterial3D
		var n := base.resource_name
		if n.begins_with("HairCard"):
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			mat.alpha_scissor_threshold = 0.35
			mat.alpha_antialiasing_mode = BaseMaterial3D.ALPHA_ANTIALIASING_ALPHA_TO_COVERAGE
			mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mat.roughness = 0.55
		elif n == "Tears":
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.albedo_color = Color(0.85, 0.93, 1.0, 0.3)
			mat.roughness = 0.05
		elif n in OUTLINED:
			var ink := ShaderMaterial.new()
			ink.shader = OUTLINE
			mat.next_pass = ink
		mi.set_surface_override_material(s, mat)


# ------------------------------------------------------------------ commands
func walk_to(p: Vector3) -> void:
	_stop_action()
	_pending = {}
	_go(p)


func use(item: Dictionary, action: Dictionary) -> void:
	_stop_action()
	var cost := int(action.get("coins", 0))
	if cost < 0 and Game.coins + cost < 0:
		action_started.emit("Not enough coins for that")
		return
	_pending = {"item": item, "action": action}
	var s: Array = item.stand
	_go(Vector3(s[0], 0.0, s[2]))


func cancel() -> void:
	_stop_action()
	_pending = {}
	_path = PackedVector3Array()
	state = State.IDLE
	_play("Idle")


func _go(p: Vector3) -> void:
	_path = nav.find_path(position, p)
	_path_i = 0
	state = State.WALK
	_play("Walk")


# ------------------------------------------------------------------ update
func _process(delta: float) -> void:
	var paused: bool = Game.speed_index == 0
	if anim:
		anim.speed_scale = 0.0 if paused else 1.0
	if paused:
		return
	match state:
		State.WALK:
			_walk(delta)
		State.ACT:
			_act(delta)
		State.IDLE:
			if _wave_t > 0.0:
				_wave_t -= delta
				if _wave_t <= 0.0:
					_play("Idle")
	_update_face(delta)


func _walk(delta: float) -> void:
	if _path_i >= _path.size():
		_arrive()
		return
	var target := _path[_path_i]
	var to := target - position
	to.y = 0.0
	var d := to.length()
	var step := WALK_SPEED * delta
	if d <= step:
		position = Vector3(target.x, 0.0, target.z)
		_path_i += 1
		return
	position += to / d * step
	_turn_toward(to, delta)


func _turn_toward(dir: Vector3, delta: float) -> void:
	var want := atan2(dir.x, dir.z)
	_yaw = lerp_angle(_yaw, want, 1.0 - exp(-TURN_RATE * delta))
	basis = Basis(Vector3.UP, _yaw)


func _arrive() -> void:
	if _pending.is_empty():
		state = State.IDLE
		_play("Idle")
		return
	_start_action(_pending.item, _pending.action)
	_pending = {}


func _start_action(item: Dictionary, action: Dictionary) -> void:
	_current = {"item": item, "action": action}
	_left = float(action.minutes)
	_return_to = position
	var spot: Dictionary = item.get("use", {})
	match String(action.get("pose", "stand")):
		"sit":
			var r: Array = spot.get("sit_root", item.stand)
			position = Vector3(r[0], r[1], r[2])
			_face_dir(spot.get("facing", [0, 0, 1]))
		"lie":
			_lie(spot)
		_:
			_face_dir(spot.get("facing", [0, 0, 1]))
	var cost := int(action.get("coins", 0))
	if cost < 0:
		Game.add_coins(cost)
	state = State.ACT
	_play(String(action.anim))
	action_started.emit(String(action.label))


func _face_dir(f: Array) -> void:
	_yaw = atan2(float(f[0]), float(f[2]))
	basis = Basis(Vector3.UP, _yaw)


func _lie(spot: Dictionary) -> void:
	# lie on her back: head along lie_head_dir, face to the ceiling, feet at lie_feet
	var feet: Array = spot.lie_feet
	var hd: Array = spot.lie_head_dir
	var y_axis := Vector3(hd[0], hd[1], hd[2]).normalized()
	var z_axis := Vector3.UP
	var x_axis := y_axis.cross(z_axis).normalized()
	basis = Basis(x_axis, y_axis, z_axis)
	position = Vector3(feet[0], float(feet[1]) + 0.11, feet[2])


func _act(delta: float) -> void:
	var gm := Game.game_minutes_for(delta)
	var a: Dictionary = _current.action
	Game.apply_effects(a.get("effects", {}), gm)
	_left -= gm
	if _left <= 0.0:
		var pay := int(a.get("coins", 0))
		if pay > 0:
			Game.add_coins(pay)
		_stop_action()
		state = State.IDLE
		_play("Idle")


func _stop_action() -> void:
	if state == State.ACT:
		position = _return_to
		basis = Basis(Vector3.UP, _yaw)
		_current = {}
		state = State.IDLE
		action_finished.emit()


func _play(n: String) -> void:
	if anim and anim.has_animation(n) and anim.current_animation != n:
		anim.play(n, 0.25)


func current_label() -> String:
	if state == State.ACT:
		return String(_current.action.label)
	if state == State.WALK and not _pending.is_empty():
		return "Going to " + String(_pending.item.label).to_lower()
	return ""


# ------------------------------------------------------------------ face
func _update_face(delta: float) -> void:
	if body == null:
		return
	for k in FACE_KEYS:
		_face_goal[k] = 0.0
	var mood := Game.mood()
	var anim_name: String = anim.current_animation if anim else ""
	if anim_name == "Sleep":
		_face_goal.Blink = 1.0
	elif anim_name == "Dance":
		_face_goal.Smile = 1.0
		_face_goal.MouthOpen = 0.35
	elif anim_name == "Wave":
		_face_goal.Smile = 0.9
		_face_goal.BrowsUp = 0.5
	elif mood > 70.0:
		_face_goal.Smile = 0.6
	elif mood < 20.0:
		_face_goal.Sad = 1.0
		_face_goal.Cry = 1.0
	elif mood < 38.0:
		_face_goal.Sad = 0.8
	if Game.needs.hunger < 12.0 and anim_name != "Sleep":
		_face_goal.Angry = 0.5
		_face_goal.Smile = 0.0
	# blinking
	if anim_name != "Sleep":
		_blink_wait -= delta
		if _blink_wait <= 0.0:
			_blink_t = 0.0
			_blink_wait = randf_range(2.0, 5.5)
		if _blink_t >= 0.0:
			_blink_t += delta
			var b := 1.0 - absf(_blink_t / 0.07 - 1.0)
			_face_goal.Blink = maxf(_face_goal.Blink, clampf(b, 0.0, 1.0))
			if _blink_t > 0.14:
				_blink_t = -1.0
	for k in FACE_KEYS:
		var rate := 40.0 if k == "Blink" else 4.0
		_face_now[k] = lerpf(_face_now[k], _face_goal[k], 1.0 - exp(-rate * delta))
		if _face_idx[k] >= 0:
			body.set_blend_shape_value(_face_idx[k], _face_now[k])
