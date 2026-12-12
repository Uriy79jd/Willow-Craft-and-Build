extends Node3D
## A chopped tree tipping over: it leans slowly, speeds up like it really has
## weight, bounces once on the ground, then sinks away and leaves its drops.

signal landed(trunk_from: Vector3, trunk_to: Vector3)

const FALL_ANGLE := deg_to_rad(84.0)

var _mesh := MeshInstance3D.new()
var _axis := Vector3.RIGHT
var _base_basis := Basis()
var _angle := 0.0
var _speed := 0.0
var _state := 0 # 0 falling, 1 resting, 2 sinking
var _timer := 0.0
var _height := 3.0


func start(mesh: Mesh, xform: Transform3D, fall_direction: Vector3) -> void:
	_mesh.mesh = mesh
	add_child(_mesh)
	global_position = xform.origin
	_base_basis = xform.basis
	_height = 3.4 * xform.basis.get_scale().y
	var dir := fall_direction.normalized() if fall_direction.length() > 0.01 else Vector3.FORWARD
	_axis = Vector3.UP.cross(dir).normalized()
	_speed = 0.15


func _process(delta: float) -> void:
	match _state:
		0:
			_speed += delta * 2.6 * (0.3 + sin(_angle))
			_angle += _speed * delta
			if _angle >= FALL_ANGLE:
				_angle = FALL_ANGLE
				_speed = -_speed * 0.18 # small bounce
				if absf(_speed) < 0.08:
					_land()
		1:
			_timer += delta
			if _timer > 0.5:
				_state = 2
				_timer = 0.0
		2:
			_timer += delta
			var t := clampf(_timer / 0.6, 0.0, 1.0)
			scale = Vector3.ONE * (1.0 - t * t)
			if t >= 1.0:
				queue_free()
	basis = Basis(_axis, _angle) * _base_basis


func _land() -> void:
	_state = 1
	var tip := global_position + (Basis(_axis, FALL_ANGLE) * Vector3.UP) * _height
	landed.emit(global_position, tip)
