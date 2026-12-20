class_name Juniper
extends Node3D
## Juniper: walks the room, uses furniture, and shows how she feels on her face.

signal action_started(text: String)
signal action_finished

const WALK_SPEED := 1.1
const TURN_RATE := 9.0
const OUTLINE := preload("res://shaders/outline.gdshader")
const TOON := preload("res://shaders/toon.gdshader")
const TOON_DOUBLE := preload("res://shaders/toon_double.gdshader")
const HIDDEN := preload("res://shaders/hidden.gdshader")
const CORRECTIVES_PATH := "res://assets/correctives.json"
const BODY_MORPH_PATH := "res://assets/body_morph.json"
## Body editor: [id, label, min, max]. Each runs on a shape key of the same name in character.glb,
## except Weight (Thin below zero, Heavy above), Height (her whole size) and Head (head bone size).
const BODY_SLIDERS := [
	["Height", "Height", -1.0, 1.0], ["Weight", "Weight", -1.0, 1.0], ["Muscular", "Muscle", 0.0, 1.0],
	["Shoulders", "Shoulders", -1.0, 1.0], ["Bust", "Bust", -1.0, 1.0], ["Belly", "Belly", -1.0, 1.0],
	["Hips", "Hips", -1.0, 1.0], ["Bottom", "Bottom", -1.0, 1.0], ["Arms", "Arms", -1.0, 1.0],
	["Legs", "Legs", -1.0, 1.0], ["LegLength", "Leg length", -1.0, 1.0], ["Neck", "Neck", -1.0, 1.0],
	["Head", "Head size", -1.0, 1.0],
]
const BODY_KEYS := ["Heavy", "Thin", "Muscular", "Shoulders", "Bust", "Belly", "Hips", "Bottom", "Arms",
	"Legs", "LegLength", "Neck"]
const OUTLINED := ["JuniperBody", "Canvas", "CanvasToe", "ShoeTrim", "Sole", "Lace", "HairLock", "OutfitTee",
	"OutfitJeans", "OutfitPuffTop", "OutfitJacket", "OutfitSkirt", "OutfitHat", "BookCover", "BookSpine",
	"BookEdge", "CanEnamel", "CanRim", "CanBrass"]
const DOUBLE_SIDED := ["OutfitTee", "OutfitJeans", "OutfitPuffTop", "OutfitJacket", "OutfitSkirt",
	"OutfitHat", "OutfitRibbon"]
## Outfits: which pieces she wears. The pieces are separate meshes in character.glb named Outfit_<piece>.
const OUTFITS := {
	"Everyday": ["Tee", "Jeans"],
	"Sunday": ["PuffTop", "Skirt", "SunHat"],
	"Autumn": ["Tee", "Jeans", "Jacket"],
	"Picnic": ["PuffTop", "Jeans", "SunHat"],
	"Market": ["Tee", "Skirt"],
}
const OUTFIT_ORDER := ["Everyday", "Sunday", "Autumn", "Picnic", "Market"]
const HAIR_ORDER := ["Long", "Bob", "Ponytail"]
const LOOPING := ["Idle", "Walk", "Sit", "SitType", "Sleep", "Eat", "Read", "Dance", "Water", "SleepLoop",
	"SofaSit", "SofaNap", "DeskType", "ReadStand", "WaterPour"]
const FACE_KEYS := ["Blink", "Smile", "Sad", "Angry", "MouthOpen", "BrowsUp", "EyesWide", "Cry"]

enum State { IDLE, WALK, ALIGN, ACT, EXIT }

var state := State.IDLE
var nav: RoomNav
var model: Node3D
var anim: AnimationPlayer
var body: MeshInstance3D

var _path := PackedVector3Array()
var _path_i := 0
var _pending := {}      # {"item": Dictionary, "action": Dictionary}
var _tap := Vector3.INF  # where the furniture was tapped (picks the spot on a sofa or bed)
var _current := {}
var _left := 0.0        # game minutes left in the current action
var _paid := false
var _return_to := Vector3.ZERO
var _yaw := 0.0
var _face_idx := {}
var _face_now := {}
var _face_goal := {}
var _blink_wait := 2.5
var _blink_t := -1.0
var _wave_t := 0.0
var _was_paused := false
var skeleton: Skeleton3D
var _fix := []          # joint correctives: {meshes, shape names, bone, rest, swing, rad}
var outfit := "Everyday"
var hair := "Long"
var _skin_mats := {}    # body surface -> its drawn material, for skin that clothes can hide
var room: Node3D        # the room scene, for furniture that moves with her (set by main)
var _seq := {}          # running interaction: {data, phase, then}
var _prop_base := {}    # furniture node -> its transform before any interaction moved it
var body_shape := {}    # body editor slider id -> value
var _key_targets := []  # [MeshInstance3D, blend shape index, key name]
var _morph := {}        # bone index -> {key: Vector3 move of its head at full key}
var _rest0 := []        # each bone's rest in skeleton space as exported
var _skins := []        # [Skin, [[bone index, original bind pose], ...]]
var _hips := -1
var _hips_off := Vector3.ZERO
var _hips_last := Vector3(INF, INF, INF)
var _head := -1
var _head_scale := 1.0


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
	for sk in model.find_children("*", "Skeleton3D", true, false):
		skeleton = sk
	_load_correctives()
	_load_body_morph()
	set_hair("Long")
	set_outfit("Everyday")
	if body:
		for k in FACE_KEYS:
			_face_idx[k] = body.find_blend_shape_by_name(k)
			_face_now[k] = 0.0
			_face_goal[k] = 0.0
	if anim:
		for n in LOOPING:
			if anim.has_animation(n):
				anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
		# the turned page jumps back to the right-hand side where the loop starts again; the
		# printing is the same on both sides, so stepping (not sweeping) it back can't be seen
		if anim.has_animation("ReadStand"):
			var a := anim.get_animation("ReadStand")
			for t in a.get_track_count():
				if String(a.track_get_path(t)).contains("book_page"):
					a.track_set_interpolation_type(t, Animation.INTERPOLATION_NEAREST)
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
		var src := base as BaseMaterial3D
		var n := base.resource_name
		if n != "Tears" and n != "CanWater":
			# drawn look: flat texture colour with one hard shadow tone
			var toon := ShaderMaterial.new()
			toon.shader = TOON_DOUBLE if n in DOUBLE_SIDED else TOON
			toon.set_shader_parameter("albedo_tex", src.albedo_texture)
			toon.set_shader_parameter("use_tex", src.albedo_texture != null)
			toon.set_shader_parameter("tint", src.albedo_color)
			if n.begins_with("HairCard"):
				toon.set_shader_parameter("alpha_cut", 0.35)
				toon.render_priority = 0
			var cut_out := n.begins_with("Outfit") and src.albedo_texture != null and n != "OutfitSkirt" \
				and n != "OutfitHat" and n != "OutfitRibbon"
			if cut_out:
				# clothes are trimmed to their hem by the texture's alpha
				toon.set_shader_parameter("alpha_cut", 0.5)
			if n in OUTLINED or n.begins_with("JuniperBody"):
				var ink0 := ShaderMaterial.new()
				ink0.shader = OUTLINE
				if cut_out:
					ink0.set_shader_parameter("albedo_tex", src.albedo_texture)
					ink0.set_shader_parameter("alpha_cut", 0.5)
				toon.next_pass = ink0
			mi.set_surface_override_material(s, toon)
			if n.begins_with("JuniperBody_"):
				_skin_mats[s] = {"mat": toon, "covers": n.substr(12).split("_")}
			continue
		var mat := src.duplicate() as BaseMaterial3D
		if n.begins_with("HairCard"):
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
			mat.alpha_scissor_threshold = 0.35
			mat.alpha_antialiasing_mode = BaseMaterial3D.ALPHA_ANTIALIASING_ALPHA_TO_COVERAGE
			mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mat.roughness = 0.55
		elif n == "CanWater":
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.albedo_color = Color(0.82, 0.93, 1.0, 0.62)
			mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mat.roughness = 0.05
			mat.emission_enabled = true
			mat.emission = Color(0.25, 0.32, 0.36)
		elif n == "Tears":
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.albedo_color = Color(0.85, 0.93, 1.0, 0.3)
			mat.roughness = 0.05
		elif n in OUTLINED:
			var ink := ShaderMaterial.new()
			ink.shader = OUTLINE
			mat.next_pass = ink
		mi.set_surface_override_material(s, mat)


## Show one hairstyle: "Long", "Bob" or "Ponytail".
func set_hair(style: String) -> void:
	hair = style
	for m in model.find_children("Hair_*", "Node3D", true, false):
		(m as Node3D).visible = m.name == "Hair_" + style


func next_hair() -> String:
	set_hair(HAIR_ORDER[(HAIR_ORDER.find(hair) + 1) % HAIR_ORDER.size()])
	return hair


## Dress her in one of OUTFITS: show its pieces, hide the others and the skin they cover.
func set_outfit(name_: String) -> void:
	if not OUTFITS.has(name_):
		return
	outfit = name_
	var wear: Array = OUTFITS[name_]
	for m in model.find_children("Outfit_*", "Node3D", true, false):
		(m as Node3D).visible = (m.name as String).substr(7) in wear
	if body == null:
		return
	for s in _skin_mats:
		var covered := false
		for g in _skin_mats[s].covers:
			if g in wear:
				covered = true
		body.set_surface_override_material(s, _hidden_mat() if covered else _skin_mats[s].mat)


func next_outfit() -> String:
	set_outfit(OUTFIT_ORDER[(OUTFIT_ORDER.find(outfit) + 1) % OUTFIT_ORDER.size()])
	return outfit


var _hid: ShaderMaterial
func _hidden_mat() -> ShaderMaterial:
	if _hid == null:
		_hid = ShaderMaterial.new()
		_hid.shader = HIDDEN
	return _hid


# ------------------------------------------------------------------ joint correctives
func _load_correctives() -> void:
	if skeleton == null or body == null or not FileAccess.file_exists(CORRECTIVES_PATH):
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(CORRECTIVES_PATH))
	if typeof(data) != TYPE_ARRAY:
		return
	var meshes: Array[MeshInstance3D] = []
	for m in model.find_children("*", "MeshInstance3D", true, false):
		meshes.append(m as MeshInstance3D)
	for c in data:
		var bone := skeleton.find_bone(c.bone)
		if bone < 0:
			continue
		# the body and every piece of clothing carry the same corrective shape
		var targets := []
		for mi in meshes:
			if mi.mesh == null:
				continue
			var shape := mi.find_blend_shape_by_name(c.key)
			if shape >= 0:
				targets.append([mi, shape])
		if targets.is_empty():
			continue
		var r: Array = c.rest_dir
		var w: Array = c.swing_dir
		_fix.append({"targets": targets, "bone": bone, "rest": Vector3(r[0], r[1], r[2]).normalized(),
			"swing": Vector3(w[0], w[1], w[2]).normalized(), "rad": deg_to_rad(float(c.deg))})


## Turn each corrective shape on by how far its joint bends toward the side it fixes.
## Directions are in the parent bone's own axes, which the glTF export keeps from Blender.
func _update_correctives() -> void:
	for f in _fix:
		var d: Vector3 = skeleton.get_bone_pose(f.bone).basis.y.normalized()
		var ang := atan2(d.dot(f.swing), d.dot(f.rest))
		var v := clampf(ang / f.rad, 0.0, 1.0)
		for t in f.targets:
			if (t[0] as MeshInstance3D).visible:
				(t[0] as MeshInstance3D).set_blend_shape_value(t[1], v)


# ------------------------------------------------------------------ body editor
func _load_body_morph() -> void:
	for s in BODY_SLIDERS:
		body_shape[s[0]] = 0.0
	for m in model.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if mi.mesh == null:
			continue
		for k in BODY_KEYS:
			var i := mi.find_blend_shape_by_name(k)
			if i >= 0:
				_key_targets.append([mi, i, k])
	if skeleton == null:
		return
	for b in skeleton.get_bone_count():
		_rest0.append(skeleton.get_bone_global_rest(b))
	_hips = skeleton.find_bone("hips")
	_head = skeleton.find_bone("head")
	if FileAccess.file_exists(BODY_MORPH_PATH):
		var data = JSON.parse_string(FileAccess.get_file_as_string(BODY_MORPH_PATH))
		if typeof(data) == TYPE_DICTIONARY:
			for bn in data:
				var b := skeleton.find_bone(bn)
				if b < 0:
					continue
				var row := {}
				for k in data[bn]:
					var v: Array = data[bn][k]
					row[k] = Vector3(v[0], v[1], v[2])
				_morph[b] = row
	# each skin's bind poses as exported; moving a joint means re-binding the skin to it. Only meshes
	# that reshape with the body (skin, clothes) re-bind; hair, hat and props ride on the moved bones.
	var keyed := {}
	for t in _key_targets:
		keyed[t[0]] = true
	var seen := {}
	for m in model.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if mi.skin == null:
			continue
		if not keyed.has(mi):
			mi.skin = mi.skin.duplicate()
			continue
		var sk: Skin = mi.skin
		if seen.has(sk.get_instance_id()):
			continue
		seen[sk.get_instance_id()] = true
		var binds := []
		for j in sk.get_bind_count():
			var bn := sk.get_bind_name(j)
			var b := skeleton.find_bone(bn) if bn != "" else sk.get_bind_bone(j)
			binds.append([b, sk.get_bind_pose(j)])
		_skins.append([sk, binds])
	if anim and not anim.mixer_applied.is_connected(_after_anim):
		anim.mixer_applied.connect(_after_anim)


## Change one body editor slider and reshape her: the skin and clothes through their shape keys,
## the skeleton's joints with them, so every animation still bends in the right places.
func set_body(id: String, value: float) -> void:
	body_shape[id] = value
	_apply_body()


func reset_body() -> void:
	for k in body_shape:
		body_shape[k] = 0.0
	_apply_body()


func _apply_body() -> void:
	var w := {}
	for k in BODY_KEYS:
		w[k] = float(body_shape.get(k, 0.0))
	var weight := float(body_shape.get("Weight", 0.0))
	w["Heavy"] = maxf(weight, 0.0)
	w["Thin"] = maxf(-weight, 0.0)
	for t in _key_targets:
		(t[0] as MeshInstance3D).set_blend_shape_value(t[1], w[t[2]])
	model.scale = Vector3.ONE * (1.0 + 0.07 * float(body_shape.get("Height", 0.0)))
	_head_scale = 1.0 + 0.08 * float(body_shape.get("Head", 0.0))
	if skeleton == null:
		return
	# where every joint sits now, in the skeleton's space
	var g := []
	for b in skeleton.get_bone_count():
		var t: Transform3D = _rest0[b]
		var off := Vector3.ZERO
		if _morph.has(b):
			for k in _morph[b]:
				off += _morph[b][k] * float(w.get(k, 0.0))
		t.origin += off
		g.append(t)
	for b in skeleton.get_bone_count():
		var p := skeleton.get_bone_parent(b)
		var local: Transform3D = g[b] if p < 0 else (g[p] as Transform3D).affine_inverse() * g[b]
		skeleton.set_bone_rest(b, local)
		skeleton.set_bone_pose_position(b, local.origin)
	if _hips >= 0:
		var p := skeleton.get_bone_parent(_hips)
		var pb: Basis = (g[p] as Transform3D).basis if p >= 0 else Basis()
		_hips_off = pb.inverse() * ((g[_hips] as Transform3D).origin - (_rest0[_hips] as Transform3D).origin)
	for s in _skins:
		var sk: Skin = s[0]
		for j in (s[1] as Array).size():
			var e: Array = s[1][j]
			var b: int = e[0]
			if b < 0:
				continue
			sk.set_bind_pose(j, (g[b] as Transform3D).affine_inverse() * (_rest0[b] as Transform3D) * (e[1] as Transform3D))


## The animations hold the hips at the height they were made for: lift them by what the body editor
## moved, and size the head.
func _after_anim() -> void:
	if _hips >= 0:
		# only lift a pose the animation has just written, never one already lifted
		var cur := skeleton.get_bone_pose_position(_hips)
		if not cur.is_equal_approx(_hips_last):
			_hips_last = cur + _hips_off
			skeleton.set_bone_pose_position(_hips, _hips_last)
	if _head >= 0:
		skeleton.set_bone_pose_scale(_head, Vector3.ONE * _head_scale)


# ------------------------------------------------------------------ commands
func walk_to(p: Vector3) -> void:
	_pending = {}
	_leave(func(): _go(p))


func use(item: Dictionary, action: Dictionary, tap := Vector3.INF) -> void:
	_tap = tap
	var cost := int(action.get("coins", 0))
	if cost < 0 and Game.coins + cost < 0:
		action_started.emit("Not enough coins for that")
		return
	_leave(func():
		_pending = {"item": item, "action": action}
		var sq := _seq_for(item, action)
		var s: Vector3 = Vector3(sq.anchor[0], 0, sq.anchor[2]) if not sq.is_empty() else spot_now(item, item.stand)
		_go(Vector3(s.x, 0.0, s.z)))


func cancel() -> void:
	_pending = {}
	_path = PackedVector3Array()
	_leave(func():
		state = State.IDLE
		_play("Idle"))


## Finish what she is doing before the next thing: an interaction plays its way out first
## (out of bed, the chair pushed back), then `then` runs.
func _leave(then: Callable) -> void:
	if state == State.EXIT:
		_seq.then = then
		return
	if state == State.ACT and not _seq.is_empty() and _seq.data.get("exit") != null:
		var ex = _seq.data.exit
		_seq.phase = "exit"
		_seq.then = then
		state = State.EXIT
		if ex == "reverse":
			anim.play_backwards(String(_seq.data.enter), 0.2)
		else:
			anim.play(String(ex), 0.2)
		return
	_stop_action()
	then.call()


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
	if skeleton and not _fix.is_empty():
		_update_correctives()
	if paused:
		# a pause (or build mode) never leaves her frozen halfway through the hello wave, or halfway
		# through a blend into another pose (a paused player never finishes blending)
		if not _was_paused and anim:
			var target := String(anim.current_animation)
			var at := anim.current_animation_position
			if _wave_t > 0.0 or target == "Wave" or target == "":
				_wave_t = 0.0
				target = "Idle"
				at = 0.0
			if anim.has_animation(target):
				anim.stop()
				anim.play(target, 0.0)
				anim.seek(at, true)
		_was_paused = true
		return
	_was_paused = false
	match state:
		State.WALK:
			_walk(delta)
		State.ACT:
			_act(delta)
		State.ALIGN:
			_align(delta)
		State.EXIT:
			_exit_step()
		State.IDLE:
			if _wave_t > 0.0:
				_wave_t -= delta
				if _wave_t <= 0.0:
					_play("Idle")
	_update_face(delta)
	_update_food()


## The apple she eats goes from whole, to bitten, to the core as the snack time runs down. The hand
## bone hides it between snacks, so once she's done it's gone.
var _food: Array = []
func _update_food() -> void:
	if _food.is_empty():
		for n in ["Food_Apple", "Food_AppleBitten", "Food_AppleCore"]:
			var f := model.find_child(n, true, false) if model else null
			if f == null:
				return
			_food.append(f)
	var p := 0.0
	if state == State.ACT and not _current.is_empty() and String(_current.action.get("anim", "")) == "Eat" \
			and _seq.get("phase", "") == "loop":
		# measured over the eating itself, not the walk to the fridge and the grab
		if not _seq.has("eat_left"):
			_seq["eat_left"] = maxf(_left, 0.5)
		p = 1.0 - _left / float(_seq.eat_left)
	_food[0].visible = p < 0.3
	_food[1].visible = p >= 0.3 and p < 0.7
	_food[2].visible = p >= 0.7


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
	var sq := _seq_for(_pending.item, _pending.action)
	if not sq.is_empty():
		# turn on the spot to face the furniture before the interaction starts
		state = State.ALIGN
		_play("Idle")
		return
	_start_action(_pending.item, _pending.action)
	_pending = {}


func _align(delta: float) -> void:
	if _pending.is_empty():
		state = State.IDLE
		return
	var sq := _seq_for(_pending.item, _pending.action)
	var d: Array = sq.anchor_dir
	var want := atan2(float(d[0]), float(d[2]))
	var diff := absf(angle_difference(_yaw, want))
	if diff < 0.06:
		_start_action(_pending.item, _pending.action)
		_pending = {}
		return
	_yaw = lerp_angle(_yaw, want, 1.0 - exp(-6.0 * delta))
	basis = Basis(Vector3.UP, _yaw)


func _start_action(item: Dictionary, action: Dictionary) -> void:
	_current = {"item": item, "action": action}
	_left = float(action.minutes)
	_paid = false
	_return_to = position
	var spot: Dictionary = item.get("use", {})
	var sq := _seq_for(item, action)
	if not sq.is_empty() and anim and anim.has_animation(String(sq.enter)):
		_start_seq(sq)
	else:
		_start_pose(item, action, spot)
	var cost := int(action.get("coins", 0))
	if cost < 0:
		Game.add_coins(cost)
	state = State.ACT
	if _seq.is_empty():
		_play(String(action.anim))
	action_started.emit(String(action.label))


func _start_pose(item: Dictionary, action: Dictionary, spot: Dictionary) -> void:
	match String(action.get("pose", "stand")):
		"sit":
			var r: Array = spot.get("sit_root", item.stand)
			position = Vector3(r[0], r[1], r[2])
			_face_dir(spot.get("facing", [0, 0, 1]))
		"lie":
			_lie(spot)
		_:
			_face_dir(spot.get("facing", [0, 0, 1]))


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
	if not _seq.is_empty():
		_seq_step(delta)
		if _seq.phase == "enter":
			return      # let her finish getting in before she gets out again
	if _left <= 0.0 and not _paid:
		_paid = true
		var pay := int(a.get("coins", 0))
		if pay > 0:
			Game.add_coins(pay)
		_leave(func():
			state = State.IDLE
			_play("Idle"))


func _stop_action() -> void:
	if not _seq.is_empty():
		_set_props(_seq.data, 0.0)
		_seq = {}
	if state == State.ACT or state == State.EXIT:
		position = _return_to
		basis = Basis(Vector3.UP, _yaw)
		_current = {}
		state = State.IDLE
		action_finished.emit()


# ------------------------------------------------------------------ interactions
## The interaction an action uses: its own, or the furniture's.
## Spots are stored as the room was built; they move and turn with the furniture (builder).
func _seq_for(item: Dictionary, action: Dictionary) -> Dictionary:
	var sq = action.get("seq", item.get("seq", {}))
	if typeof(sq) != TYPE_DICTIONARY or sq.is_empty():
		return {}
	var m := _moved(item)
	var spot := _pick_spot(sq, m)
	if m == Transform3D.IDENTITY and spot.is_empty():
		return sq
	var out: Dictionary = sq.duplicate(true)
	var a: Array = sq.anchor
	var d: Array = sq.anchor_dir
	var pa := Vector3(a[0], a[1], a[2])
	if not spot.is_empty():
		# where she was tapped to go on the furniture: the whole interaction moves along it, and on
		# the far side she plays it mirror-image (gets in from the other side, lies the other way)
		var o: Array = spot.offset
		pa += Vector3(o[0], o[1], o[2])
		if spot.get("mirror", false):
			out.mirror = true
			for k in ["enter", "loop"]:
				var nm = out.get(k)
				if nm != null and anim.has_animation(String(nm) + "_M"):
					out[k] = String(nm) + "_M"
	pa = m * pa
	var pd := m.basis * Vector3(d[0], d[1], d[2])
	out.anchor = [pa.x, pa.y, pa.z]
	out.anchor_dir = [pd.x, pd.y, pd.z]
	var fx = out.get("fx")
	if typeof(fx) == TYPE_DICTIONARY:
		var at := []
		for q in fx.at:
			var w := m * Vector3(q[0], q[1], q[2])
			at.append([w.x, w.y, w.z])
		fx.at = at
	for p in out.get("props", []):
		if p.has("dir"):
			var v := m.basis * Vector3(p.dir[0], p.dir[1], p.dir[2])
			p.dir = [v.x, v.y, v.z]
	return out


## Which of the furniture's spots the tap chose: the one nearest where it was tapped (in the room
## as built, so it still works once the furniture is moved), or the middle one without a tap.
## The effect the interaction shows while its loop plays (music notes from the speakers), or {}.
func active_fx() -> Dictionary:
	if state != State.ACT or _seq.is_empty() or _seq.phase != "loop":
		return {}
	var fx = _seq.data.get("fx")
	return fx if typeof(fx) == TYPE_DICTIONARY else {}


func _pick_spot(sq: Dictionary, m: Transform3D) -> Dictionary:
	var spots: Array = sq.get("spots", [])
	if spots.is_empty():
		return {}
	var best: Dictionary = {}
	var best_d := INF
	var t := Vector3.INF
	if _tap != Vector3.INF:
		t = m.affine_inverse() * _tap
	for sp in spots:
		var d: float
		if t == Vector3.INF:
			var o: Array = sp.offset
			d = Vector2(o[0], o[2]).length() + (0.5 if sp.get("mirror", false) else 0.0)
		else:
			d = Vector2(t.x - float(sp.at[0]), t.z - float(sp.at[1])).length()
		if d < best_d:
			best_d = d
			best = sp
	return best


## How far a piece of furniture has been moved and turned since the room was built.
static func _moved(item: Dictionary) -> Transform3D:
	var o = item.get("owner")
	if o == null or not is_instance_valid(o) or not item.has("home"):
		return Transform3D.IDENTITY
	var m: Transform3D = (o as Node3D).global_transform * (item.home as Transform3D).affine_inverse()
	return Transform3D.IDENTITY if m.is_equal_approx(Transform3D.IDENTITY) else m


## A spot of the furniture ([x, y, z] as built) where it stands now.
static func spot_now(item: Dictionary, p: Array) -> Vector3:
	return _moved(item) * Vector3(p[0], p[1], p[2])


func _start_seq(sq: Dictionary) -> void:
	var a: Array = sq.anchor
	var d: Array = sq.anchor_dir
	position = Vector3(a[0], 0.0, a[2])
	_return_to = position
	_face_dir(d)
	_prop_base.clear()    # furniture may have been moved in the builder since the last time
	_seq = {"data": sq, "phase": "enter", "then": Callable(), "spin": 0.0}
	anim.play(String(sq.enter), 0.15)
	_set_props(sq, 0.0)


func _seq_step(delta: float) -> void:
	var sq: Dictionary = _seq.data
	if _seq.phase == "enter":
		var len := anim.get_animation(String(sq.enter)).length
		var t := anim.current_animation_position if anim.current_animation == String(sq.enter) else len
		_set_props(sq, t * 30.0)
		if t >= len - 0.001 or anim.current_animation != String(sq.enter):
			_seq.phase = "loop"
			var lp = sq.get("loop")
			_play(String(lp) if lp != null else "Idle")
	else:
		_seq.spin += delta
		_set_props(sq, INF)


func _exit_step() -> void:
	var sq: Dictionary = _seq.data
	var ex = sq.exit
	var name_ := String(sq.enter) if ex == "reverse" else String(ex)
	var playing := anim.current_animation == name_ and anim.is_playing()
	var t := anim.current_animation_position if playing else 0.0
	if ex == "reverse":
		_set_props(sq, t * 30.0)
	else:
		_set_props(sq, INF, t * 30.0)
	var done: bool = not playing or (ex == "reverse" and t <= 0.001) or \
		(ex != "reverse" and t >= anim.get_animation(name_).length - 0.001)
	if done:
		var then: Callable = _seq.then
		_stop_action()
		_play("Idle")
		if then.is_valid():
			then.call()


## Move the furniture an interaction uses to where it is at `frame` (INF: held as at the end of
## getting in, while the loop plays). exit_frame drives "exit" keys of a separate exit animation.
func _set_props(sq: Dictionary, frame: float, exit_frame := -1.0) -> void:
	if room == null:
		return
	for p in sq.get("props", []):
		var n := room.find_child(String(p.node), true, false) as Node3D
		if n == null:
			continue
		if not _prop_base.has(n):
			_prop_base[n] = n.transform
		var keys: Array = p.keys
		if exit_frame >= 0.0 and p.has("exit_keys"):
			keys = p.exit_keys
			frame = exit_frame
		var v := _curve(keys, frame)
		var base: Transform3D = _prop_base[n]
		match String(p.kind):
			"yaw":
				n.transform = base
				n.rotate_object_local(Vector3.UP, deg_to_rad(v * float(p.get("sign", 1))))
			"slide":
				var d: Array = p.dir
				n.transform = base.translated(Vector3(d[0], d[1], d[2]) * v)
			"spin":
				n.transform = base
				if frame == INF:
					n.rotate_object_local(Vector3.UP, deg_to_rad(float(p.rate)) * float(_seq.get("spin", 0.0)))
			"visible":
				n.visible = v > 0.5
			"blend":
				# the mirror-image interaction uses the mirror-image shape (<shape>M)
				var mi := n as MeshInstance3D
				var mir: bool = sq.get("mirror", false)
				var i := mi.find_blend_shape_by_name(String(p.shape) + ("M" if mir else ""))
				var other := mi.find_blend_shape_by_name(String(p.shape) + ("" if mir else "M"))
				if other >= 0:
					mi.set_blend_shape_value(other, 0.0)
				if i >= 0:
					mi.set_blend_shape_value(i, v)
			"fold":
				var mi := n as MeshInstance3D
				var step := float(p.step)
				var k := floori(v / step)
				var f := v / step - k
				var pre := "FoldM" if sq.get("mirror", false) else "Fold"
				var off := "Fold" if sq.get("mirror", false) else "FoldM"
				for j in range(1, int(180.0 / step) + 1):
					var ob := mi.find_blend_shape_by_name(off + "%d" % int(j * step))
					if ob >= 0:
						mi.set_blend_shape_value(ob, 0.0)
					var bi := mi.find_blend_shape_by_name(pre + "%d" % int(j * step))
					if bi >= 0:
						var w := 0.0
						if j == k:
							w = 1.0 - f
						elif j == k + 1:
							w = f
						mi.set_blend_shape_value(bi, w)


## Keys [[frame, value], ...], eased between keys like the animation was made.
static func _curve(keys: Array, f: float) -> float:
	if keys.is_empty():
		return 0.0
	if f <= float(keys[0][0]):
		return float(keys[0][1])
	for i in range(1, keys.size()):
		if f <= float(keys[i][0]):
			var f0 := float(keys[i - 1][0])
			var f1 := float(keys[i][0])
			var t := clampf((f - f0) / maxf(f1 - f0, 0.000001), 0.0, 1.0)
			t = t * t * (3.0 - 2.0 * t)
			return lerpf(float(keys[i - 1][1]), float(keys[i][1]), t)
	return float(keys[keys.size() - 1][1])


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
