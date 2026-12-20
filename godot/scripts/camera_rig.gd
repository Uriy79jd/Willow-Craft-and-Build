class_name CameraRig
extends Node3D
## Orbit camera for a dollhouse view: drag to turn, pinch to zoom, two fingers to slide.

var yaw := deg_to_rad(-28.0)
var pitch := deg_to_rad(42.0)
var distance := 8.2
var target := Vector3(0.0, 0.9, 0.0)
var bounds := AABB(Vector3(-3, 0, -2.5), Vector3(6, 2, 5))
var cam: Camera3D
var min_dist := 2.2
var max_dist := 13.0
var far := 80.0

var _yaw_goal := yaw
var _pitch_goal := pitch
var _dist_goal := distance
var _target_goal := target


func _ready() -> void:
	cam = Camera3D.new()
	cam.fov = 38.0
	cam.near = 0.05
	cam.far = far
	add_child(cam)
	_apply()


func orbit(rel: Vector2) -> void:
	_yaw_goal -= rel.x * 0.006
	_pitch_goal = clampf(_pitch_goal + rel.y * 0.004, deg_to_rad(18.0), deg_to_rad(78.0))


func zoom(factor: float) -> void:
	_dist_goal = clampf(_dist_goal * factor, min_dist, max_dist)


func pan(rel: Vector2) -> void:
	var right := cam.global_transform.basis.x
	var fwd := -cam.global_transform.basis.z
	right.y = 0.0
	fwd.y = 0.0
	var k := _dist_goal * 0.0016
	_target_goal += (-right.normalized() * rel.x + fwd.normalized() * rel.y) * k
	_target_goal.x = clampf(_target_goal.x, bounds.position.x, bounds.end.x)
	_target_goal.z = clampf(_target_goal.z, bounds.position.z, bounds.end.z)


func focus_on(p: Vector3) -> void:
	_target_goal = Vector3(p.x, 0.9, p.z)


## Close three-quarter view of someone facing `facing_yaw`, nudged left so a panel fits on the right.
## Returns the old view so it can be put back.
func frame_person(p: Vector3, facing_yaw: float) -> Array:
	var old := [_yaw_goal, _pitch_goal, _dist_goal, _target_goal]
	# keep the dollhouse side of the room: turn toward her front only as far as the open side allows
	var want := facing_yaw + 0.45
	var d := wrapf(want - _yaw_goal, -PI, PI)
	_yaw_goal += clampf(d, -0.6, 0.6)
	_pitch_goal = deg_to_rad(22.0)
	_dist_goal = 3.4
	var right := Vector3(cos(_yaw_goal), 0.0, -sin(_yaw_goal))
	_target_goal = Vector3(p.x, 0.98, p.z) + right * 0.5
	return old


func restore_view(old: Array) -> void:
	_yaw_goal = old[0]
	_pitch_goal = old[1]
	_dist_goal = old[2]
	_target_goal = old[3]


func _process(delta: float) -> void:
	var t := 1.0 - exp(-12.0 * delta)
	yaw = lerp_angle(yaw, _yaw_goal, t)
	pitch = lerpf(pitch, _pitch_goal, t)
	distance = lerpf(distance, _dist_goal, t)
	target = target.lerp(_target_goal, t)
	_apply()


func _apply() -> void:
	if cam == null:
		return
	var off := Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch)) * distance
	cam.global_position = target + off
	cam.look_at(target, Vector3.UP)


## Direction from the room toward the camera, flat on the floor.
func view_dir() -> Vector3:
	return Vector3(sin(yaw), 0.0, cos(yaw))
