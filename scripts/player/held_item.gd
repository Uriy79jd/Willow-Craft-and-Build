class_name HeldItem
extends Node3D
## What you're holding, shown at the lower right in first person, like
## Minecraft's hand. With nothing in your hand you see your own arm (the
## sleeve and hand of the character you play). It sways a little as you walk,
## punches with Minecraft's snappy 6-tick swing when you dig, chop or hit, and
## dips for a moment each time you place something.

const REST := Vector3(0.3, -0.27, -0.6)
## Your arm, empty-handed: the shoulder low at the right, out of sight, so
## the sleeve and hand reach in from the corner of the screen.
const ARM_REST := Vector3(0.42, -0.42, -0.34)
const ARM_TURN := Vector3(2.0, 0.25, -0.12)
## Minecraft's swing lasts 6 ticks.
const SWING_TIME := 0.3
## After placing, the hand drops and comes back up 0.4 of the way a tick.
const DIP_DEPTH := 0.3

var camera: CameraRig
var _mesh := MeshInstance3D.new()
var _arm := Node3D.new()
var _arm_kind := ""
var _shown: StringName = &"none"
var _swing := -1.0     # 0..1 through a swing, < 0 when not swinging
var _height := 1.0     # 1 = resting, 0 = dipped all the way (just placed)
var _bob := 0.0
## True while you're eating what's in your hand.
var eating := false
var _eat_amount := 0.0
var _eat_clock := 0.0


func _ready() -> void:
	_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_mesh)
	add_child(_arm)
	position = REST
	Game.hotbar_changed.connect(_refresh)
	Game.inventory_changed.connect(_refresh)
	_refresh()


func swing() -> void:
	# A new swing only restarts once the last one is half done, like Minecraft.
	if _swing < 0.0 or _swing >= 0.5:
		_swing = 0.0


## The little dip when you place a block.
func dip() -> void:
	_height = 0.0


func is_swinging() -> bool:
	return _swing >= 0.0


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


## A copy of the right arm of the character you play, for first person.
func _update_arm() -> void:
	var model: CharacterModel = camera.target.model if camera != null and camera.target != null else null
	if model == null or model.kind == _arm_kind or not model.parts.has("arm_r"):
		return
	_arm_kind = model.kind
	for child in _arm.get_children():
		child.queue_free()
	var src: Node3D = model.parts["arm_r"]
	var copy := src.duplicate() as Node3D
	copy.transform = Transform3D.IDENTITY
	_arm.add_child(copy)
	var geo: Array = copy.find_children("*", "GeometryInstance3D", true, false)
	if copy is GeometryInstance3D:
		geo.append(copy)
	for g: GeometryInstance3D in geo:
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_arm.scale = Vector3.ONE * 0.9


func _process(delta: float) -> void:
	var first := camera != null and camera.view == CameraRig.View.FIRST
	visible = first
	if not first:
		return
	_update_arm()
	var empty := _mesh.mesh == null
	_arm.visible = empty
	var moving := 0.0
	if camera.target != null:
		var v: Vector3 = camera.target.velocity
		moving = clampf(Vector2(v.x, v.z).length() / 4.6, 0.0, 1.2) if camera.target.is_on_floor() else 0.0
	_bob += delta * 9.0 * moving
	var sway := Vector3(cos(_bob) * 0.012, absf(sin(_bob)) * 0.016, 0.0) * moving
	_height = minf(1.0, _height + delta * 20.0 * 0.4)
	var p := 0.0
	if _swing >= 0.0:
		_swing += delta / SWING_TIME
		if _swing >= 1.0:
			_swing = -1.0
		else:
			p = _swing
	# Minecraft's swing: a quick jab forward and across with the hand turning
	# down, then back. f peaks late and sharp, g early and soft.
	var f := sin(p * p * PI)
	var g := sin(sqrt(p) * PI)
	var jab := Vector3(-0.4 * g, 0.2 * sin(sqrt(p) * TAU), -0.2 * sin(p * PI)) * 0.5
	var dip := Vector3(0.0, -DIP_DEPTH * (1.0 - _height), 0.0)
	# Eating: the food comes up to your mouth and bobs as you chew, like
	# Minecraft (a bob every 4 ticks).
	_eat_amount = move_toward(_eat_amount, 1.0 if eating and not empty else 0.0, delta * 8.0)
	if _eat_amount > 0.0:
		_eat_clock += delta
		var chew := absf(cos(_eat_clock * 20.0 / 4.0 * PI)) * 0.05
		var mouth := Vector3(0.05, -0.2 + chew, -0.42)
		position = (REST + sway + dip).lerp(mouth, _eat_amount)
		rotation = Vector3(deg_to_rad(10.0), deg_to_rad(-25.0), deg_to_rad(-15.0)) * _eat_amount
		return
	_eat_clock = 0.0
	if empty:
		position = ARM_REST + sway + jab + dip
		rotation = ARM_TURN + Vector3(deg_to_rad(-30.0) * g, deg_to_rad(-25.0) * f, deg_to_rad(25.0) * g)
	else:
		position = REST + sway + jab + dip
		rotation = Vector3(deg_to_rad(-80.0) * g, deg_to_rad(-20.0) * f, deg_to_rad(-20.0) * g)
