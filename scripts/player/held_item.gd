class_name HeldItem
extends Node3D
## What you're holding, shown at the lower right in first person, like
## Minecraft's hand. It sways a little as you walk and swings when you dig,
## chop, shake or place.

const REST := Vector3(0.3, -0.27, -0.6)

var camera: CameraRig
var _mesh := MeshInstance3D.new()
var _shown: StringName = &"none"
var _swing := 0.0
var _bob := 0.0


func _ready() -> void:
	_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_mesh)
	position = REST
	Game.hotbar_changed.connect(_refresh)
	Game.inventory_changed.connect(_refresh)
	_refresh()


func swing() -> void:
	_swing = 1.0


func _refresh() -> void:
	var item := Game.held()
	if item == _shown:
		return
	_shown = item
	_mesh.mesh = null
	_mesh.rotation = Vector3.ZERO
	if item == &"":
		return
	var info := Items.get_item(item)
	var kind: String = info.get("kind", "")
	var mesh: Mesh = Blocks.model_mesh(item) if not kind in ["piece", "furniture"] else Blocks.mesh(item)
	if mesh == null:
		mesh = Art.pickup_mesh(item)
	if mesh == null:
		return
	var box := mesh.get_aabb()
	var longest := maxf(box.size.x, maxf(box.size.y, box.size.z))
	var tool := kind in ["axe", "pickaxe", "sword"]
	# Tools are held by the handle, head up and leaning away; everything else
	# is a small copy held in front of you.
	var size := 0.34 if tool else 0.16
	_mesh.mesh = mesh
	_mesh.scale = Vector3.ONE * (size / maxf(longest, 0.001))
	if tool:
		# The models lean their handle 37 degrees to the right. Stand it up,
		# lean the top in towards the + and away from you, and hold it a
		# third of the way up the handle, with the head seen side on.
		_mesh.rotation = Vector3(deg_to_rad(-25.0), deg_to_rad(20.0), deg_to_rad(52.0))
		var grip := Vector3(-0.2, 0.16, 0.0) * _mesh.scale.x
		_mesh.position = -(_mesh.basis * grip)
	else:
		_mesh.rotation = Vector3(0.0, deg_to_rad(-30.0), 0.0)
		_mesh.position = -(_mesh.basis * (box.get_center() * _mesh.scale.x))


func _process(delta: float) -> void:
	visible = camera != null and camera.view == CameraRig.View.FIRST and _mesh.mesh != null
	if not visible:
		return
	var moving := 0.0
	if camera.target != null:
		var v: Vector3 = camera.target.velocity
		moving = clampf(Vector2(v.x, v.z).length() / 4.6, 0.0, 1.2) if camera.target.is_on_floor() else 0.0
	_bob += delta * 9.0 * moving
	var sway := Vector3(cos(_bob) * 0.012, absf(sin(_bob)) * 0.016, 0.0) * moving
	_swing = maxf(0.0, _swing - delta * 4.0)
	# A quick arc down and in, then back.
	var s := sin((1.0 - _swing) * PI) if _swing > 0.0 else 0.0
	position = REST + sway + Vector3(-0.1 * s, -0.08 * s, -0.08 * s)
	rotation = Vector3(-0.9 * s, 0.25 * s, 0.35 * s)
