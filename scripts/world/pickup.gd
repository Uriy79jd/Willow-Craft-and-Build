extends Node3D
## A dropped item: it pops out, lands on the ground with a little bob, then
## floats over to the player when they come close.

const MAGNET_RANGE := 3.5
const COLLECT_RANGE := 0.7
const LIFETIME := 180.0

var item: StringName
## How many of the item this one drop holds (a whole stack, when you die).
var count := 1
## Seconds before it floats to the player (longer for items you drop yourself).
var magnet_delay := 0.7
var _world: Node
var _velocity := Vector3.ZERO
var _age := 0.0
var _resting := false
var _ground := -INF
var _ground_check := 0.0
var _mesh := MeshInstance3D.new()


func setup(item_id: StringName, world: Node, velocity: Vector3) -> void:
	item = item_id
	_world = world
	_velocity = velocity
	var kind: String = Items.get_item(item_id).get("kind", "")
	if kind == "plant":
		var plant := Plants.mesh(String(item_id))
		_mesh.mesh = plant
		_mesh.scale = Vector3.ONE * (0.42 / maxf(plant.get_aabb().size.y, 0.3))
		_mesh.position.y = -0.18
	elif kind in ["piece", "furniture"]:
		# A little copy of the piece itself, like Minecraft's dropped blocks.
		var tall := Blocks.height(Items.get_item(item_id))
		_mesh.mesh = Blocks.mesh(item_id)
		_mesh.scale = Vector3.ONE * (0.3 / tall)
		_mesh.position.y = -0.15
	else:
		var model := Blocks.model_mesh(item_id)
		if model != null:
			# Our own 3D model, sized to a small drop.
			var box := model.get_aabb()
			_mesh.mesh = model
			_mesh.scale = Vector3.ONE * (0.38 / maxf(box.size.x, maxf(box.size.y, box.size.z)))
			_mesh.position = -box.get_center() * _mesh.scale.x
		else:
			_mesh.mesh = Art.pickup_mesh(item_id)
	add_child(_mesh)


func _process(delta: float) -> void:
	_age += delta
	if _age > LIFETIME:
		queue_free()
		return
	var player: Node3D = _world.focus
	var to_player := Vector3.ZERO
	if player != null:
		to_player = player.global_position + Vector3.UP * 0.6 - global_position

	if _age > magnet_delay and player != null and to_player.length() < MAGNET_RANGE and not Game.player_dead:
		var pull := clampf(1.0 - to_player.length() / MAGNET_RANGE, 0.2, 1.0)
		_velocity = _velocity.lerp(to_player.normalized() * (4.0 + 8.0 * pull), clampf(delta * 6.0, 0.0, 1.0))
		_resting = false
		global_position += _velocity * delta
		if to_player.length() < COLLECT_RANGE:
			Game.add_item(item, count)
			Sound.play(&"pickup", global_position, 0.0, 0.12)
			queue_free()
			return
	elif not _resting:
		_velocity.y -= 9.8 * delta
		global_position += _velocity * delta
		_ground_check -= delta
		if _ground_check <= 0.0:
			_ground_check = 0.1
			_ground = _world.ground_y(global_position, 30.0) + 0.15
		var ground := _ground
		if global_position.y <= ground:
			global_position.y = ground
			if absf(_velocity.y) < 1.0:
				_resting = true
			_velocity = Vector3(_velocity.x * 0.4, -_velocity.y * 0.3, _velocity.z * 0.4)
	else:
		_ground_check -= delta
		if _ground_check <= 0.0:
			# Fall again if the ground under it was dug away.
			_ground_check = 0.5
			var below: float = _world.ground_y(global_position + Vector3.UP * 0.2, 30.0) + 0.15
			if below < _ground - 0.3:
				_resting = false
			_ground = below
		global_position.y = _ground + 0.08 + sin(_age * 2.5) * 0.06
	_mesh.rotation.y += delta * 1.2
