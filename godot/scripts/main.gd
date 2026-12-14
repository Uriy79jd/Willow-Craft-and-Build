extends Node3D
## Builds the playable room: lights, Juniper, the camera and the interface, and turns taps
## into walking and actions.

const TAP_MOVE := 14.0     # pixels a finger may slide and still count as a tap
const TAP_TIME := 450      # milliseconds

var layout: Dictionary
var nav: RoomNav
var room: Node3D
var juniper: Juniper
var rig: CameraRig
var ui: GameUI
var sun: DirectionalLight3D
var env: Environment
var lamps: Array[OmniLight3D] = []
var walls := []    # [{node, outward}]
var picks := []    # [{item, aabb}]
var marker: MeshInstance3D

var _touches := {}
var _press := {}
var _pinch := 0.0


func _ready() -> void:
	layout = JSON.parse_string(FileAccess.get_file_as_string("res://assets/room_layout.json"))
	room = (load("res://assets/room.glb") as PackedScene).instantiate()
	add_child(room)
	_make_world()
	nav = RoomNav.new(layout)
	juniper = Juniper.new()
	add_child(juniper)
	var sp: Array = layout.spawn
	juniper.room = room
	juniper.setup(load("res://assets/character.glb"), nav, Vector3(sp[0], 0.0, sp[2]))
	# furniture that an interaction moves starts as it is when nobody uses it (no record on, arm at rest)
	for it in layout.interactables:
		for a in it.actions:
			var sq = a.get("seq", it.get("seq"))
			if typeof(sq) == TYPE_DICTIONARY and not sq.is_empty():
				juniper._set_props(sq, 0.0)
	notes = MusicNotes.new()
	add_child(notes)
	rig = CameraRig.new()
	add_child(rig)
	ui = GameUI.new()
	add_child(ui)
	ui.action_chosen.connect(func(item, action): juniper.use(item, action, _menu_hit))
	ui.cancel_pressed.connect(juniper.cancel)
	ui.outfit_pressed.connect(func(): ui.set_look(juniper.next_outfit(), juniper.hair))
	ui.hair_pressed.connect(func(): ui.set_look(juniper.outfit, juniper.next_hair()))
	ui.set_look(juniper.outfit, juniper.hair)
	ui.body_changed.connect(juniper.set_body)
	ui.body_reset.connect(juniper.reset_body)
	ui.body_editor_toggled.connect(_on_body_editor)
	_collect_walls()
	_collect_picks()
	_make_marker()
	if OS.has_environment("LIFESIM_SHOT"):
		var dbg := Node.new()
		dbg.set_script(load("res://scripts/debug_shot.gd"))
		add_child(dbg)


# ------------------------------------------------------------------ world
func _make_world() -> void:
	env = Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("e9dccb")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("f3dcc2")
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_exposure = 1.0
	env.glow_enabled = true
	env.glow_intensity = 0.35
	env.glow_bloom = 0.05
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.06
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	sun = DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.86, 0.68)
	sun.light_energy = 2.0
	sun.shadow_enabled = true
	sun.shadow_blur = 1.5
	sun.directional_shadow_max_distance = 25.0
	add_child(sun)
	sun.look_at_from_position(Vector3(7.0, 5.5, 1.5), Vector3(0.0, 0.0, -0.6), Vector3.UP)

	for l in layout.lamps:
		var o := OmniLight3D.new()
		o.position = Vector3(l.pos[0], l.pos[1], l.pos[2])
		o.light_color = Color(l.color[0], l.color[1], l.color[2])
		o.light_energy = float(l.energy) * 0.6
		o.omni_range = float(l.range)
		o.omni_attenuation = 1.4
		add_child(o)
		lamps.append(o)


func _collect_walls() -> void:
	for w in layout.walls:
		var n := room.find_child(String(w.name), true, false)
		if n:
			var c: Array = w.center
			walls.append({"node": n, "outward": Vector3(w.outward[0], w.outward[1], w.outward[2]),
				"center": Vector3(c[0], c[1], c[2]), "deco": []})
	# pictures hung on a wall hide with that wall
	for n in room.get_children():
		if not String(n.name).begins_with("DECO_") or not n is Node3D:
			continue
		var box := AABB()
		var found := false
		for mi in [n] + n.find_children("*", "MeshInstance3D", true, false):
			if mi is MeshInstance3D:
				var b: AABB = (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
				box = b if not found else box.merge(b)
				found = true
		if not found or box.position.y < 0.3:
			continue  # rugs stay
		var mid := box.get_center()
		for w in walls:
			var o: Vector3 = w.outward
			if absf((mid - (w.center as Vector3)).dot(o)) < 0.35:
				(w.deco as Array).append(n)


func _collect_picks() -> void:
	for item in layout.interactables:
		var box := AABB()
		var found := false
		for mname in item.meshes:
			var n := room.find_child(String(mname), true, false)
			if n == null:
				continue
			for mi in [n] + n.find_children("*", "MeshInstance3D", true, false):
				if mi is MeshInstance3D:
					var b: AABB = (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
					box = b if not found else box.merge(b)
					found = true
		if not found and item.id == "window":
			var c: Array = layout.window.center
			var s: Array = layout.window.size
			box = AABB(Vector3(c[0] - 0.15, c[1] - s[1] * 0.5, c[2] - s[0] * 0.5), Vector3(0.3, s[1], s[0]))
			found = true
		if found:
			picks.append({"item": item, "aabb": box})
		# remember where the furniture stood when the room was built: every spot the interaction
		# uses is measured from it, so the builder can move or turn the piece and she follows
		if item.meshes.size() > 0:
			var owner_ := room.find_child(String(item.meshes[0]), true, false) as Node3D
			if owner_ != null:
				item["owner"] = owner_
				item["home"] = owner_.global_transform


func _make_marker() -> void:
	marker = MeshInstance3D.new()
	var t := TorusMesh.new()
	t.inner_radius = 0.13
	t.outer_radius = 0.17
	marker.mesh = t
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(1.0, 0.95, 0.85, 0.9)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	marker.material_override = m
	marker.visible = false
	add_child(marker)


func _process(delta: float) -> void:
	# music notes drift out of the speakers while a record plays
	var fx := juniper.active_fx()
	var on := String(fx.get("kind", "")) == "notes"
	if on != notes.playing:
		notes.set_playing(on, fx.get("at", []))
	# cut away the walls between the camera and the room
	var vd := rig.view_dir()
	for w in walls:
		var show := (w.outward as Vector3).dot(vd) < 0.5
		(w.node as Node3D).visible = show
		for d in w.deco:
			(d as Node3D).visible = show
	# light follows the time of day
	var h := Game.hour_of_day()
	var day := clampf(minf(fsmooth(5.5, 8.0, h), 1.0 - fsmooth(18.0, 20.5, h)), 0.0, 1.0)
	sun.light_energy = 0.12 + 1.15 * day
	sun.light_color = Color(1.0, 0.86, 0.68).lerp(Color(0.55, 0.62, 0.9), 1.0 - day)
	env.ambient_light_energy = 0.1 + 0.35 * day
	env.ambient_light_color = Color("6f7aa8").lerp(Color("f3dcc2"), day)
	env.background_color = Color("2c3046").lerp(Color("e9dccb"), day)
	for o in lamps:
		o.light_energy = lerpf(1.6, 0.6, day)
	ui.set_status(juniper.current_label())
	if marker.visible:
		var mm := marker.material_override as StandardMaterial3D
		mm.albedo_color.a -= delta * 1.2
		marker.scale = Vector3.ONE * (1.0 + (0.9 - mm.albedo_color.a) * 0.4)
		if mm.albedo_color.a <= 0.0:
			marker.visible = false


static func fsmooth(a: float, b: float, x: float) -> float:
	return smoothstep(a, b, x)


# ------------------------------------------------------------------ input
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var e := event as InputEventScreenTouch
		if e.pressed:
			_touches[e.index] = e.position
			_press[e.index] = {"pos": e.position, "t": Time.get_ticks_msec(), "moved": _touches.size() > 1}
			if _touches.size() == 2:
				_pinch = _touch_spread()
				for k in _press:
					_press[k].moved = true
		else:
			var p = _press.get(e.index)
			var was_single := _touches.size() == 1
			_touches.erase(e.index)
			_press.erase(e.index)
			if p and was_single and not p.moved and Time.get_ticks_msec() - int(p.t) < TAP_TIME:
				_tap(e.position)
	elif event is InputEventScreenDrag:
		var e := event as InputEventScreenDrag
		_touches[e.index] = e.position
		if _touches.size() == 1:
			var p = _press.get(e.index)
			if p and (p.moved or e.position.distance_to(p.pos) > TAP_MOVE):
				p.moved = true
				rig.orbit(e.relative)
		elif _touches.size() >= 2:
			var d := _touch_spread()
			if _pinch > 1.0 and d > 1.0:
				rig.zoom(_pinch / d)
			_pinch = d
			rig.pan(e.relative * 0.5)
	elif event is InputEventMouseButton and event.pressed:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			rig.zoom(0.9)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			rig.zoom(1.1)
	elif event is InputEventMagnifyGesture:
		rig.zoom(1.0 / (event as InputEventMagnifyGesture).factor)
	elif event is InputEventPanGesture:
		rig.pan(-(event as InputEventPanGesture).delta * 8.0)


func _touch_spread() -> float:
	var pts := _touches.values()
	if pts.size() < 2:
		return 0.0
	return (pts[0] as Vector2).distance_to(pts[1])


var notes: MusicNotes
var _menu_hit := Vector3.INF   # where the furniture under the open menu was tapped


func _tap(pos: Vector2) -> void:
	if ui.is_over_ui(pos):
		return
	ui.hide_menu()
	var from := rig.cam.project_ray_origin(pos)
	var dir := rig.cam.project_ray_normal(pos)
	var best = null
	var best_d := INF
	for pk in picks:
		var hit = (pk.aabb as AABB).intersects_ray(from, dir)
		if hit != null:
			var d := from.distance_to(hit)
			if d < best_d:
				best_d = d
				best = pk
	var floor_hit := Vector3.ZERO
	var floor_d := INF
	if dir.y < -0.001:
		var t := -from.y / dir.y
		floor_hit = from + dir * t
		floor_d = t
	if best != null and best_d <= floor_d + 0.05:
		_menu_hit = (best.aabb as AABB).intersects_ray(from, dir)
		ui.show_menu(best.item, pos)
		return
	var r: Dictionary = layout.room
	if floor_d < INF and floor_hit.x > r.min[0] and floor_hit.x < r.max[0] and floor_hit.z > r.min[1] and floor_hit.z < r.max[1]:
		juniper.walk_to(floor_hit)
		marker.position = floor_hit + Vector3(0, 0.02, 0)
		(marker.material_override as StandardMaterial3D).albedo_color.a = 0.9
		marker.scale = Vector3.ONE
		marker.visible = true


var _view_before := []


## Opening the body editor brings the camera close to Juniper; closing it puts the view back.
func _on_body_editor(open: bool) -> void:
	if open:
		juniper.cancel()
		_view_before = rig.frame_person(juniper.global_position, juniper.global_rotation.y)
	elif not _view_before.is_empty():
		rig.restore_view(_view_before)
		_view_before = []
