class_name Butterfly
extends Node3D
## A butterfly fluttering over the grass in its own colour, wandering in
## lazy loops and now and then settling for a moment.

var world: World
var colour := Color("f2a541")
var _model: Node3D
var _wings: Array[Node3D] = []
var _target := Vector3.ZERO
var _left := 0.0
var _rest := 0.0
var _age := randf() * 10.0
var _vel := Vector3.ZERO
var _home := Vector3.ZERO


func _ready() -> void:
	_home = global_position
	_model = Beehive.load_model("butterfly")
	if _model == null:
		return
	add_child(_model)
	_model.scale = Vector3.ONE * randf_range(0.9, 1.2)
	var wing := CharacterModel.material("wing:#f2a541").duplicate() as StandardMaterial3D
	wing.albedo_color = colour
	for key in ["wing_l", "wing_r"]:
		var w := _model.find_child(key, true, false) as Node3D
		if w == null:
			continue
		_wings.append(w)
		for mesh: MeshInstance3D in w.find_children("*", "MeshInstance3D", true, true) + ([w] if w is MeshInstance3D else []):
			for i in mesh.mesh.get_surface_count():
				var mat := mesh.mesh.surface_get_material(i)
				if mat != null and mat.resource_name.begins_with("wing:"):
					mesh.set_surface_override_material(i, wing)


func _process(delta: float) -> void:
	_age += delta
	var flap := 1.0 if _rest <= 0.0 else 0.15
	var a := (sin(_age * 16.0) * 0.5 + 0.5) * 1.1 * flap + (0.6 if _rest > 0.0 else 0.0)
	if _wings.size() == 2:
		_wings[0].rotation.z = -a
		_wings[1].rotation.z = a
	if _rest > 0.0:
		_rest -= delta
		return
	_left -= delta
	if _left <= 0.0:
		_left = randf_range(1.5, 3.5)
		_target = _home + Vector3(randf_range(-4, 4), 0, randf_range(-4, 4))
		if world != null:
			var top := world.top_at(floori(_target.x), floori(_target.z))
			_target.y = top + 1.0 + randf_range(0.4, 1.8)
		if randf() < 0.15:
			_rest = randf_range(1.5, 3.0)
	var to := _target - global_position
	var want := to.limit_length(1.0) * 1.4 + Vector3(0, sin(_age * 5.0) * 0.6, 0)
	_vel = _vel.lerp(want, clampf(delta * 2.0, 0.0, 1.0))
	global_position += _vel * delta
	if Vector2(_vel.x, _vel.z).length() > 0.05:
		rotation.y = lerp_angle(rotation.y, atan2(-_vel.x, -_vel.z), clampf(delta * 4.0, 0.0, 1.0))
