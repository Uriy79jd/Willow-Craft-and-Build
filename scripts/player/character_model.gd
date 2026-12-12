class_name CharacterModel
extends Node3D
## The player you see in third person (and whose shadow you see in first
## person): the boy or girl made in Blender (tools/blender/build_characters.py),
## moved the way Minecraft moves its players.
##
## Minecraft's player animation is a few lines of maths, not keyframes, and
## this follows it closely (one Minecraft "tick" is 1/20 s):
## - Arms and legs swing like pendulums, opposite each other, as far and as
##   fast as you're moving. Walking swings a little less than running; at
##   sprinting speed the swing is at its fullest and quickest.
## - Standing still, the arms sway gently as you breathe.
## - Flying in creative swings the limbs the same way from how fast you fly
##   across, and they hang and sway while you hover.
## - Sneaking leans the body forward, tucks the arms and bends the legs back.
## - The head looks where you look; the body turns towards where you walk and
##   only follows the head once you've turned it far enough.
## - Digging, chopping and placing swing the right arm.

const KINDS := ["boy", "girl"]
const TICK := 1.0 / 20.0
## The model as made in Blender is 1.36 m tall (32 Minecraft pixels); the
## player scales it up to Minecraft's 1.8 m.
const MODEL_HEIGHT := 1.36
## One Minecraft pixel in the model's own units.
const PX := MODEL_HEIGHT / 32.0

var kind := ""
var parts := {}
var _rest := {}
var _limb_pos := 0.0
var _limb_amount := 0.0
var _age := 0.0
var _attack := -1.0
var _body_yaw := 0.0
var _sneak := 0.0
var _lids: Node3D
var _blink_wait := 2.0
var _blink_left := 0.0
var _blinks_queued := 0
## Sprint-swimming (lying flat, arms stroking) and treading water.
var swim := false
var paddle := false
var _swim := 0.0
var _paddle := 0.0
var _home: Variant = null

static var _materials := {}


static func chosen() -> String:
	var k := String(Saves.settings.get("character", "boy"))
	return k if k in KINDS else "boy"


func set_kind(new_kind: String) -> void:
	if new_kind == kind:
		return
	kind = new_kind
	for child in get_children():
		child.queue_free()
	parts.clear()
	_rest.clear()
	var path := "res://models/characters/%s.glb" % kind
	if not ResourceLoader.exists(path):
		push_warning("No character model at " + path)
		return
	var scene: Node3D = (load(path) as PackedScene).instantiate()
	add_child(scene)
	for key in ["head", "body", "arm_l", "arm_r", "leg_l", "leg_r"]:
		var node := scene.find_child(key, true, false) as Node3D
		if node == null:
			continue
		parts[key] = node
		_rest[key] = node.position
	# The eyelids ride on the head and show for a moment to blink.
	_lids = scene.find_child("lids", true, false) as Node3D
	if _lids != null and parts.has("head"):
		var head: Node3D = parts["head"]
		_lids.reparent(head, false)
		_lids.transform = Transform3D.IDENTITY
		_lids.visible = false
	for mesh: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		var m := mesh.mesh
		for i in m.get_surface_count():
			var mat := m.surface_get_material(i)
			var key := mat.resource_name if mat != null else ""
			mesh.set_surface_override_material(i, material(key))


## Our own materials for the character's keys ("knit:#6f9160" and so on).
static func material(key: String) -> Material:
	if _materials.has(key):
		return _materials[key]
	var kind_name := key.get_slice(":", 0)
	var colour := Color.html(key.get_slice(":", 1)) if ":" in key else Color(0.8, 0.8, 0.8)
	var m := StandardMaterial3D.new()
	m.albedo_color = colour
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.9
	match kind_name:
		"skin":
			m.roughness = 0.62
			m.rim_enabled = true
			m.rim = 0.2
			m.rim_tint = 0.8
		"knit", "cloth", "denim":
			# Soft fabric: matte, with a fuzzy glow at the edges.
			m.roughness = 0.95
			m.rim_enabled = true
			m.rim = 0.18
			m.rim_tint = 0.6
		"hair":
			m.roughness = 0.5
			m.metallic_specular = 0.55
		"eye":
			m.roughness = 0.18
			m.metallic_specular = 0.7
		"gloss":
			m.roughness = 0.1
			m.emission_enabled = true
			m.emission = colour * 0.25
		"leather":
			m.roughness = 0.48
		"wing", "wingdark", "wingdot":
			# Thin wings: seen from both sides, a little shiny.
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
			m.roughness = 0.45
			m.rim_enabled = true
			m.rim = 0.3
		"beewing":
			# Clear veined bee wings (textures/bee_wing.png carries the alpha).
			m.cull_mode = BaseMaterial3D.CULL_DISABLED
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			m.albedo_texture = load("res://textures/bee_wing.png")
			m.uv1_triplanar = true
			m.uv1_scale = Vector3.ONE * 9.0
			m.roughness = 0.25
			m.metallic_specular = 0.8
			m.vertex_color_use_as_albedo = false
		"fuzz":
			# Short soft fur, like a bumblebee's.
			_texture(m, "bee_fuzz", 14.0)
			m.roughness = 1.0
			m.rim_enabled = true
			m.rim = 0.45
			m.rim_tint = 0.7
		"paper":
			# A wild hive's layered papery wax.
			_texture(m, "hive_paper", 2.2)
			m.roughness = 0.7
		"hive":
			m.roughness = 0.75
		"lip", "blush":
			m.roughness = 0.7
		"brass":
			m.albedo_color = Color(0.86, 0.68, 0.38)
			m.metallic = 0.9
			m.roughness = 0.3
	_materials[key] = m
	return m


static func _texture(m: StandardMaterial3D, texture_name: String, scale: float) -> void:
	m.albedo_texture = load("res://textures/%s.png" % texture_name)
	m.normal_enabled = true
	m.normal_texture = load("res://textures/%s_n.png" % texture_name)
	m.normal_scale = 0.8
	m.uv1_triplanar = true
	m.uv1_scale = Vector3.ONE * scale
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC


## Swings the right arm, like hitting or using something in Minecraft.
func swing() -> void:
	_attack = 0.0


## Called every physics frame by the player.
## velocity: how you're moving; look_yaw and look_pitch: where you look.
func update(delta: float, velocity: Vector3, look_yaw: float, look_pitch: float, sneaking: bool,
		first_person: bool) -> void:
	var ticks := delta / TICK
	_age += ticks
	# How far the limbs swing follows how far you moved this tick, eased in
	# and out, exactly like Minecraft's limbSwingAmount.
	var flat := Vector2(velocity.x, velocity.z)
	var per_tick := flat.length() * TICK
	var target := minf(per_tick * 4.0, 1.0)
	_limb_amount += (target - _limb_amount) * (1.0 - pow(0.6, ticks))
	_limb_pos += _limb_amount * ticks
	if _attack >= 0.0:
		_attack += ticks / 6.0
		if _attack >= 1.0:
			_attack = -1.0
	_sneak = move_toward(_sneak, 1.0 if sneaking else 0.0, delta * 8.0)
	_swim = move_toward(_swim, 1.0 if swim else 0.0, delta * 4.0)
	_paddle = move_toward(_paddle, 1.0 if paddle and not swim else 0.0, delta * 4.0)
	_blink(delta)

	# Body turning, Minecraft style.
	if first_person:
		_body_yaw = _turn_towards(_body_yaw, look_yaw, ticks, 0.5)
	elif flat.length() > 0.3:
		var move_yaw := atan2(-velocity.x, -velocity.z)
		# Walking backwards keeps you facing forwards.
		if absf(wrapf(move_yaw - look_yaw, -PI, PI)) > deg_to_rad(95.0):
			move_yaw = wrapf(move_yaw + PI, -PI, PI)
		_body_yaw = _turn_towards(_body_yaw, move_yaw, ticks, 0.3)
	var head_yaw := wrapf(look_yaw - _body_yaw, -PI, PI)
	var limit := deg_to_rad(75.0)
	if absf(head_yaw) > limit:
		_body_yaw = wrapf(look_yaw - signf(head_yaw) * limit, -PI, PI)
		head_yaw = signf(head_yaw) * limit
	rotation.y = _body_yaw
	# Sprint-swimming lies you down along the way you look, turning round the
	# middle of the body (not the feet), like Minecraft.
	if _home == null:
		_home = position
	var lean := -_swim * (PI * 0.5 - clampf(look_pitch, -1.2, 1.2))
	rotation.x = lean
	var mid := MODEL_HEIGHT * 0.5
	var shift := Vector3(0.0, mid - mid * cos(lean), -mid * sin(lean))
	position = (_home as Vector3) + Basis(Vector3.UP, _body_yaw) * shift

	if parts.is_empty():
		return
	var p := _limb_pos * 0.6662
	var a := _limb_amount
	# Minecraft's own numbers (its angles point the other way, hence the minus).
	var arm_r := Vector3(-cos(p + PI) * a, 0.0, 0.0)
	var arm_l := Vector3(-cos(p) * a, 0.0, 0.0)
	var leg_r := Vector3(-cos(p) * 1.4 * a, 0.0, 0.0)
	var leg_l := Vector3(-cos(p + PI) * 1.4 * a, 0.0, 0.0)
	# Breathing sway.
	var sway_z := cos(_age * 0.09) * 0.05 + 0.05
	var sway_x := sin(_age * 0.067) * 0.05
	arm_r.z += sway_z
	arm_l.z -= sway_z
	arm_r.x -= sway_x
	arm_l.x += sway_x
	var body := Vector3.ZERO
	# Hitting: the right arm chops forward and the body twists into it.
	if _attack >= 0.0:
		var f := _attack
		body.y = sin(sqrt(f) * TAU) * 0.2
		arm_r.y += body.y
		arm_l.y += body.y
		var f1 := pow(1.0 - f, 4.0)
		var f2 := sin((1.0 - f1) * PI)
		var f3 := sin(f * PI) * (0.7 - look_pitch) * 0.75
		arm_r.x += f2 * 1.2 + f3
		arm_r.y += body.y * 2.0
		arm_r.z -= sin(f * PI) * 0.4
	# Swimming: arms reach and sweep, legs flutter; treading water keeps the
	# arms out to the sides, paddling slowly.
	if _swim > 0.0 or _paddle > 0.0:
		var stroke := _age * 0.28
		var reach := Vector3(PI * 0.88 + sin(stroke) * 0.35, 0.0, 0.0)
		arm_r = arm_r.lerp(reach + Vector3(0, 0, 0.35 + 0.35 * sin(stroke)), _swim)
		arm_l = arm_l.lerp(reach + Vector3(0, 0, -0.35 - 0.35 * sin(stroke)), _swim)
		var kick := sin(_age * 0.7) * 0.4
		leg_r = leg_r.lerp(Vector3(kick, 0, 0), _swim)
		leg_l = leg_l.lerp(Vector3(-kick, 0, 0), _swim)
		var tread := sin(_age * 0.22)
		arm_r = arm_r.lerp(Vector3(0.25 + tread * 0.3, 0, 0.75 + tread * 0.2), _paddle)
		arm_l = arm_l.lerp(Vector3(0.25 - tread * 0.3, 0, -0.75 - tread * 0.2), _paddle)
		leg_r = leg_r.lerp(Vector3(tread * 0.35, 0, 0.08), _paddle)
		leg_l = leg_l.lerp(Vector3(-tread * 0.35, 0, -0.08), _paddle)
	# Sneaking.
	var s := _sneak
	body.x = -0.5 * s
	arm_r.x -= 0.4 * s
	arm_l.x -= 0.4 * s

	# Breathing: one slow breath about every 3.6 s; the chest swells a touch
	# and the head and shoulders lift with it.
	var breath := sin(_age * TICK * TAU / 3.6)
	var lift := Vector3(0, 0.0045 * breath, 0)
	_pose("body", body, Vector3(0, -3.2 * PX * s, 0) + lift * 0.5)
	(parts["body"] as Node3D).scale = Vector3(1.0 + 0.008 * breath, 1.0, 1.0 + 0.035 * breath)
	var head_pitch := lerpf(clampf(look_pitch, -1.45, 1.45), 1.1, _swim)
	_pose("head", Vector3(head_pitch, head_yaw, 0.0), Vector3(0, -4.2 * PX * s, 0) + lift)
	_pose("arm_r", arm_r, Vector3(0, -5.2 * PX * s, 0) + lift)
	_pose("arm_l", arm_l, Vector3(0, -5.2 * PX * s, 0) + lift)
	_pose("leg_r", leg_r, Vector3(0, -0.2 * PX * s, 4.0 * PX * s))
	_pose("leg_l", leg_l, Vector3(0, -0.2 * PX * s, 4.0 * PX * s))


## Blinks every 2 to 6 seconds, sometimes twice in a row.
func _blink(delta: float) -> void:
	if _lids == null:
		return
	if _blink_left > 0.0:
		_blink_left -= delta
		if _blink_left <= 0.0:
			_lids.visible = false
			if _blinks_queued > 0:
				_blinks_queued -= 1
				_blink_wait = 0.14
		return
	_blink_wait -= delta
	if _blink_wait <= 0.0:
		_lids.visible = true
		_blink_left = 0.12
		_blink_wait = randf_range(2.0, 6.0)
		if _blinks_queued == 0 and randf() < 0.2:
			_blinks_queued = 1


## True while the eyes are shut (for tests).
func blinking() -> bool:
	return _lids != null and _lids.visible


## Turns a part round its joint and moves it (for sneaking).
func _pose(key: String, euler: Vector3, offset: Vector3) -> void:
	var node: Node3D = parts.get(key)
	if node == null:
		return
	node.rotation = Vector3(euler.x, euler.y, euler.z)
	node.position = (_rest[key] as Vector3) + offset


static func _turn_towards(from: float, to: float, ticks: float, rate: float) -> float:
	var diff := wrapf(to - from, -PI, PI)
	return wrapf(from + diff * (1.0 - pow(1.0 - rate, ticks)), -PI, PI)
