class_name CameraRig
extends Camera3D
## First-person view by default, like Minecraft, with a third-person view
## behind the player one button away. Drag to look around; pinch to zoom in
## third person. The camera never goes through walls or the ground.

enum View { FIRST, THIRD }

@export var look_sensitivity := 0.0042
## Right stick turning speed (radians per second at full tilt).
@export var stick_look_speed := 2.8
@export var min_distance := 2.5
@export var max_distance := 9.0

var target: Player
var world: World
var view := View.FIRST
var yaw := 0.0
var pitch := -0.15
var distance := 4.5


func look(relative: Vector2) -> void:
	var k := look_sensitivity * float(Saves.settings.get("look_sensitivity", 1.0))
	yaw -= relative.x * k
	pitch = clampf(pitch - relative.y * k, -1.45, 1.35)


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


func _ready() -> void:
	held = HeldItem.new()
	held.camera = self
	add_child(held)
	_update_player_visibility.call_deferred()


func _update_player_visibility() -> void:
	if target == null:
		return
	# In first person you only see your own shadow.
	var mode := GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if view == View.FIRST else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for child in target.visual.get_children():
		if child is GeometryInstance3D:
			(child as GeometryInstance3D).cast_shadow = mode


func _process(delta: float) -> void:
	if target == null:
		return
	# Right stick (or arrow keys) look, with a gentle curve for fine aiming.
	var stick := Vector2.ZERO if Game.ui_open else Input.get_vector("look_left", "look_right", "look_up", "look_down")
	if stick.length() > 0.0:
		stick = stick.normalized() * pow(stick.length(), 1.6)
		yaw -= stick.x * stick_look_speed * delta
		pitch = clampf(pitch - stick.y * stick_look_speed * 0.75 * delta, -1.45, 1.35)
	var eye_height := target.eye_height - (0.28 if target.crouching else 0.0)
	var eye := target.global_position + Vector3.UP * eye_height
	var look_basis := Basis.from_euler(Vector3(pitch, yaw, 0.0))
	var pos := eye
	if view == View.THIRD:
		var want := eye + look_basis * Vector3(0.35, 0.2, distance)
		var query := PhysicsRayQueryParameters3D.create(eye, want, 1 | 8)
		query.exclude = [target.get_rid()]
		var hit := get_world_3d().direct_space_state.intersect_ray(query)
		pos = want if hit.is_empty() else (hit["position"] as Vector3).lerp(eye, 0.15)
	global_transform = Transform3D(look_basis, pos)
	target.face_yaw = yaw
	target.first_person = view == View.FIRST
