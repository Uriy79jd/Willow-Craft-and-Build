class_name CameraRig
extends Camera3D
## First-person view by default, like Minecraft, with a third-person view
## behind the player one button away. Drag to look around; pinch to zoom in
## third person. The camera never goes through walls or the ground.

enum View { FIRST, THIRD }

## Turning works like Minecraft's: the view follows your finger or the stick
## directly, with no smoothing or drift, and you can look straight up and down.
## Radians per screen point dragged (about 220 degrees across the screen).
@export var look_sensitivity := 0.003
## Right stick turning speed at full tilt, radians per second (about 200
## degrees a second), the same up and down as side to side.
@export var stick_look_speed := 3.5
## The stick ignores tiny pushes, then speeds up gently so small pushes aim
## finely and a full push turns fast, like Minecraft on console.
const STICK_DEADZONE := 0.12
const STICK_CURVE := 2.0
const PITCH_LIMIT := PI * 0.5 - 0.001
@export var min_distance := 2.5
@export var max_distance := 9.0

var target: Player
var world: World
var view := View.FIRST
var yaw := 0.0
var pitch := -0.15
var distance := 4.5


static func sensitivity() -> float:
	return float(Saves.settings.get("look_sensitivity", 1.0))


func look(relative: Vector2) -> void:
	var k := look_sensitivity * sensitivity()
	yaw = wrapf(yaw - relative.x * k, -PI, PI)
	pitch = clampf(pitch - relative.y * k, -PITCH_LIMIT, PITCH_LIMIT)


func zoom(factor: float) -> void:
	if view == View.THIRD:
		distance = clampf(distance / factor, min_distance, max_distance)


func toggle_view() -> void:
	view = View.THIRD if view == View.FIRST else View.FIRST
	_update_player_visibility()


## Quarter turns for a placed piece so its front faces the player.
func build_rotation() -> int:
	return posmod(roundi(yaw / (PI * 0.5)) + 2, 4)


var held: HeldItem
## The field of view you set (degrees); it widens a little when you run or
## fly, like Minecraft's: +15% sprinting, +10% flying, both together +26%.
var base_fov := 70.0
var _fov_mult := 1.0


func _ready() -> void:
	base_fov = fov
	held = HeldItem.new()
	held.camera = self
	add_child(held)
	_update_player_visibility.call_deferred()


func refresh_player_visibility() -> void:
	_update_player_visibility.call_deferred()


func _update_player_visibility() -> void:
	if target == null:
		return
	# In first person you only see your own shadow.
	var mode := GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if view == View.FIRST else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for child: GeometryInstance3D in target.visual.find_children("*", "GeometryInstance3D", true, false):
		child.cast_shadow = mode


func _process(delta: float) -> void:
	if target == null:
		return
	var stick := Vector2.ZERO if Game.ui_open else Input.get_vector("look_left", "look_right", "look_up", "look_down", 0.0)
	var amount := stick.length()
	if amount > STICK_DEADZONE:
		var t := clampf((amount - STICK_DEADZONE) / (1.0 - STICK_DEADZONE), 0.0, 1.0)
		var turn := stick / amount * pow(t, STICK_CURVE) * stick_look_speed * sensitivity() * delta
		yaw = wrapf(yaw - turn.x, -PI, PI)
		pitch = clampf(pitch - turn.y, -PITCH_LIMIT, PITCH_LIMIT)
	var eye_height := target.eye_height - (0.35 if target.crouching else 0.0)
	var eye := target.global_position + Vector3.UP * (eye_height + target.step_offset)
	var look_basis := Basis.from_euler(Vector3(pitch, yaw, 0.0))
	var pos := eye
	if view == View.THIRD:
		var want := eye + look_basis * Vector3(0.35, 0.2, distance)
		var query := PhysicsRayQueryParameters3D.create(eye, want, 1 | 8)
		query.exclude = [target.get_rid()]
		var hit := get_world_3d().direct_space_state.intersect_ray(query)
		pos = want if hit.is_empty() else (hit["position"] as Vector3).lerp(eye, 0.15)
	# Hurt: the view tips for a moment (Minecraft's hurt camera, 10 ticks).
	# Dead: it rolls over onto its side and stays there.
	_hurt_left = maxf(0.0, _hurt_left - delta)
	var roll := 0.0
	if _hurt_left > 0.0:
		var f := _hurt_left / HURT_TIME
		roll = -sin(f * f * f * f * PI) * deg_to_rad(14.0) * _hurt_side
	_dead_roll = move_toward(_dead_roll, deg_to_rad(40.0) if dead else 0.0, delta * (deg_to_rad(40.0) / 0.5 if dead else 100.0))
	roll += _dead_roll
	if roll != 0.0:
		look_basis = look_basis * Basis(Vector3.BACK, roll)
	global_transform = Transform3D(look_basis, pos)
	_update_fov(delta)
	target.face_yaw = yaw
	target.face_pitch = pitch
	target.first_person = view == View.FIRST


const HURT_TIME := 0.5
var _hurt_left := 0.0
var _hurt_side := 1.0
var _dead_roll := 0.0
## True while you're dead (the view lies on its side).
var dead := false


## A hit: the view tips away from where it came from, then back.
func hurt_tilt(from: Variant = null) -> void:
	_hurt_left = HURT_TIME
	_hurt_side = 1.0
	if from is Vector3 and target != null:
		var to := (from as Vector3) - target.global_position
		var right := Basis.from_euler(Vector3(0, yaw, 0)) * Vector3.RIGHT
		_hurt_side = -1.0 if to.dot(right) > 0.0 else 1.0


func _update_fov(delta: float) -> void:
	var want := 1.0
	var flat := Vector2(target.velocity.x, target.velocity.z).length()
	if target.sprinting and flat > 1.0 and not target.crouching:
		want *= 1.15
	if target.flying:
		want *= 1.1
	# Minecraft eases half the way there each tick.
	_fov_mult = want + (_fov_mult - want) * pow(0.5, delta * 20.0)
	fov = base_fov * _fov_mult
