extends Node3D
## The island map. The farm town sits on the east side with its houses; the forest, hills and beach wait for
## later. Drag to look around, pinch to zoom, tap a house to pick it: go there, edit it in build mode, or
## bulldoze it.

const TAP_MOVE := 14.0
const TAP_TIME := 450

var data: Dictionary
var world: Node3D
var rig: CameraRig
var sails: Node3D
var lots := {}             # id -> {lot data, house node, lot node, aabb}
var picked := ""
var marker: MeshInstance3D
var ui: CanvasLayer
var card: PanelContainer
var card_title: Label
var card_info: Label
var card_buttons: HBoxContainer
var confirm: PanelContainer
var confirm_text: Label
var _touches := {}
var _press := {}
var _pinch := 0.0


func _ready() -> void:
	data = JSON.parse_string(FileAccess.get_file_as_string("res://assets/island.json"))
	world = (load("res://assets/island.glb") as PackedScene).instantiate()
	add_child(world)
	_ink_lines()
	_make_light()
	rig = CameraRig.new()
	rig.min_dist = 10.0
	rig.max_dist = 140.0
	rig.far = 700.0
	rig.distance = 70.0
	rig._dist_goal = 70.0
	rig.pitch = deg_to_rad(48.0)
	rig._pitch_goal = rig.pitch
	rig.target = Vector3(28, 0, 0)
	rig._target_goal = rig.target
	rig.bounds = AABB(Vector3(-80, 0, -80), Vector3(160, 2, 160))
	add_child(rig)
	sails = world.find_child("ISL_windmill_sails", true, false) as Node3D
	for l in data.lots:
		var h := world.find_child(String(l.house), true, false) as Node3D
		var y := world.find_child(String(l.lot), true, false) as Node3D
		lots[String(l.id)] = {"data": l, "house": h, "lot": y}
		if h and Game.is_bulldozed(String(l.id)):
			h.visible = false
	_area_labels()
	_make_marker()
	_make_ui()
	# start looking at the lot you came from
	var cur = lots.get(Game.current_lot)
	if cur != null:
		var c: Array = cur.data.center
		rig._target_goal = Vector3(c[0], 0, c[2])
		rig._dist_goal = 42.0
	if OS.has_environment("LIFESIM_SHOT"):
		var dbg := Node.new()
		dbg.set_script(load("res://scripts/debug_island.gd"))
		add_child(dbg)


## Hand-drawn look: an ink line round every house, tree, fence, animal and cart. The ground, water and
## roads are left without, so the lines sit only on the things standing on them.
func _ink_lines() -> void:
	var ink := ShaderMaterial.new()
	ink.shader = preload("res://shaders/outline.gdshader")
	ink.set_shader_parameter("ink_color", Color(0.2, 0.13, 0.1))
	ink.set_shader_parameter("width", 0.0055)
	ink.set_shader_parameter("max_width", 0.3)
	var bare := ["ISL_ground", "ISL_water", "ISL_road", "ISL_plaza", "ISL_pond", "ISL_field", "ISL_wires"]
	var plain: Array[MeshInstance3D] = []
	var drawn: Array[MeshInstance3D] = []
	for mi in world.find_children("*", "MeshInstance3D", true, false):
		var top: Node = mi
		while top.get_parent() != world and top.get_parent() != null:
			top = top.get_parent()
		var nm := String(top.name)
		var skip := false
		for p in bare:
			if nm.begins_with(p):
				skip = true
		if skip:
			plain.append(mi)
		else:
			drawn.append(mi)
	# the bare ground keeps its own copies of any material it shares with things that get a line
	for mi in plain:
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i)
			if m:
				mi.set_surface_override_material(i, m.duplicate())
	for mi in drawn:
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i)
			if m is BaseMaterial3D and m.next_pass == null and not (m as BaseMaterial3D).transparency:
				m.next_pass = ink


func _make_light() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("bfe0ea")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("f3e6cf")
	env.ambient_light_energy = 0.6
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.fog_enabled = true
	env.fog_light_color = Color("cfe6ee")
	env.fog_density = 0.0005
	env.glow_enabled = true
	env.glow_intensity = 0.3
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.9, 0.74)
	sun.light_energy = 1.5
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 160.0
	add_child(sun)
	sun.look_at_from_position(Vector3(60, 80, 40), Vector3.ZERO, Vector3.UP)


func _area_labels() -> void:
	for a in data.areas:
		var l := Label3D.new()
		l.text = String(a.name) + ("" if a.open else "\n(coming later)")
		l.font_size = 84
		l.outline_size = 22
		l.fixed_size = true
		l.pixel_size = 0.0003
		l.modulate = Color("3b2418")
		l.outline_modulate = Color(1, 0.97, 0.9)
		l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.no_depth_test = true
		var c: Array = a.center
		l.position = Vector3(c[0], 9.0, c[2])
		add_child(l)
	for id in lots:
		var l := Label3D.new()
		l.text = String(lots[id].data.name)
		l.font_size = 60
		l.outline_size = 18
		l.fixed_size = true
		l.pixel_size = 0.0003
		l.modulate = Color("3b2418")
		l.outline_modulate = Color(1, 0.97, 0.9)
		l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		var c: Array = lots[id].data.center
		l.position = Vector3(c[0], 10.5 if lots[id].data.kind == "loft" else 8.5, c[2])
		add_child(l)
		lots[id]["label"] = l


func _make_marker() -> void:
	marker = MeshInstance3D.new()
	var im := ImmediateMesh.new()
	marker.mesh = im
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color("f1cd5a")
	m.no_depth_test = true
	marker.material_override = m
	add_child(marker)
	marker.visible = false


func _process(delta: float) -> void:
	if sails:
		sails.rotate_object_local(Vector3.RIGHT, delta * 0.6)
	if marker.visible:
		marker.scale = Vector3.ONE * (1.0 + 0.02 * sin(Time.get_ticks_msec() * 0.006))


# ------------------------------------------------------------------ input
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var e := event as InputEventScreenTouch
		if e.pressed:
			_touches[e.index] = e.position
			_press[e.index] = {"pos": e.position, "t": Time.get_ticks_msec(), "moved": _touches.size() > 1}
			if _touches.size() == 2:
				_pinch = _spread()
				for k in _press:
					_press[k].moved = true
		else:
			var p = _press.get(e.index)
			var single := _touches.size() == 1
			_touches.erase(e.index)
			_press.erase(e.index)
			if p and single and not p.moved and Time.get_ticks_msec() - int(p.t) < TAP_TIME:
				_tap(e.position)
	elif event is InputEventScreenDrag:
		var e := event as InputEventScreenDrag
		_touches[e.index] = e.position
		if _touches.size() == 1:
			var p = _press.get(e.index)
			if p and (p.moved or e.position.distance_to(p.pos) > TAP_MOVE):
				p.moved = true
				rig.pan(e.relative * 6.0)
		elif _touches.size() >= 2:
			var d := _spread()
			if _pinch > 1.0 and d > 1.0:
				rig.zoom(_pinch / d)
				rig.orbit(Vector2(e.relative.x * 0.5, 0))
			_pinch = d
	elif event is InputEventMouseButton and event.pressed:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			rig.zoom(0.9)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			rig.zoom(1.1)


func _spread() -> float:
	var pts := _touches.values()
	return (pts[0] as Vector2).distance_to(pts[1]) if pts.size() >= 2 else 0.0


func _tap(pos: Vector2) -> void:
	if _over_ui(pos):
		return
	var from := rig.cam.project_ray_origin(pos)
	var dir := rig.cam.project_ray_normal(pos)
	var best := ""
	var best_d := INF
	for id in lots:
		var c: Array = lots[id].data.center
		var box := AABB(Vector3(c[0] - 5.5, 0, c[2] - 5.5), Vector3(11, 9, 11))
		var hit = box.intersects_ray(from, dir)
		if hit != null and from.distance_to(hit) < best_d:
			best_d = from.distance_to(hit)
			best = id
	pick(best)


func pick(id: String) -> void:
	picked = id
	confirm.visible = false
	if id == "":
		marker.visible = false
		card.visible = false
		return
	var l: Dictionary = lots[id].data
	var c: Array = l.center
	var im := marker.mesh as ImmediateMesh
	im.clear_surfaces()
	im.surface_begin(Mesh.PRIMITIVE_LINE_STRIP)
	for k in 5:
		var x: float = c[0] + (5.6 if k in [1, 2] else -5.6)
		var z: float = c[2] + (5.6 if k in [2, 3] else -5.6)
		im.surface_add_vertex(Vector3(x, 0.75, z))
	im.surface_end()
	marker.visible = true
	marker.position = Vector3.ZERO
	rig._target_goal = Vector3(c[0], 0, c[2])
	_fill_card(id)


# ------------------------------------------------------------------ the card for a picked house
func _make_ui() -> void:
	ui = CanvasLayer.new()
	add_child(ui)
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = _theme()
	ui.add_child(root)
	var title := PanelContainer.new()
	title.name = "Title"
	var th := HBoxContainer.new()
	th.add_theme_constant_override("separation", 10)
	var ic := TextureRect.new()
	ic.texture = load("res://assets/ui/island.png")
	ic.custom_minimum_size = Vector2(44, 44)
	ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	th.add_child(ic)
	var tl := Label.new()
	tl.text = "The island  ·  Farm town"
	tl.add_theme_font_size_override("font_size", 26)
	th.add_child(tl)
	title.add_child(th)
	title.position = Vector2(24, 16)
	root.add_child(title)
	card = PanelContainer.new()
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	card.add_child(v)
	card_title = Label.new()
	card_title.add_theme_font_size_override("font_size", 28)
	v.add_child(card_title)
	card_info = Label.new()
	card_info.add_theme_font_size_override("font_size", 18)
	v.add_child(card_info)
	card_buttons = HBoxContainer.new()
	card_buttons.add_theme_constant_override("separation", 10)
	v.add_child(card_buttons)
	root.add_child(card)
	card.visible = false
	confirm = PanelContainer.new()
	var cv := VBoxContainer.new()
	cv.add_theme_constant_override("separation", 8)
	confirm.add_child(cv)
	var cl := Label.new()
	confirm_text = cl
	cl.add_theme_font_size_override("font_size", 20)
	cl.autowrap_mode = TextServer.AUTOWRAP_WORD
	cl.custom_minimum_size = Vector2(440, 0)
	cv.add_child(cl)
	var ch := HBoxContainer.new()
	ch.add_theme_constant_override("separation", 10)
	var yes := Button.new()
	yes.text = "Bulldoze"
	yes.custom_minimum_size = Vector2(180, 52)
	yes.pressed.connect(_do_bulldoze)
	var no := Button.new()
	no.text = "Keep it"
	no.custom_minimum_size = Vector2(180, 52)
	no.pressed.connect(_close_confirm)
	ch.add_child(yes)
	ch.add_child(no)
	cv.add_child(ch)
	root.add_child(confirm)
	confirm.visible = false


func _theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 22
	var panel := StyleBoxFlat.new()
	panel.bg_color = Color(0.97, 0.93, 0.86, 0.96)
	panel.set_corner_radius_all(20)
	panel.set_border_width_all(2)
	panel.border_color = Color(0.55, 0.36, 0.24, 0.55)
	panel.content_margin_left = 18
	panel.content_margin_right = 18
	panel.content_margin_top = 12
	panel.content_margin_bottom = 12
	t.set_stylebox("panel", "PanelContainer", panel)
	t.set_color("font_color", "Label", Color("3b2418"))
	var btn := StyleBoxFlat.new()
	btn.bg_color = Color(1, 0.98, 0.94)
	btn.set_corner_radius_all(16)
	btn.set_border_width_all(2)
	btn.border_color = Color(0.55, 0.36, 0.24, 0.5)
	btn.content_margin_left = 14
	btn.content_margin_right = 14
	for s in ["normal", "hover", "focus"]:
		t.set_stylebox(s, "Button", btn)
	var pr := btn.duplicate() as StyleBoxFlat
	pr.bg_color = Color("c9714b")
	t.set_stylebox("pressed", "Button", pr)
	t.set_color("font_color", "Button", Color("3b2418"))
	t.set_color("font_hover_color", "Button", Color("3b2418"))
	return t


func _fill_card(id: String) -> void:
	var l: Dictionary = lots[id].data
	var gone := Game.is_bulldozed(id)
	card_title.text = String(l.name) if not gone else "Empty lot"
	var who := String(l.residents)
	if gone:
		card_info.text = "The house here was bulldozed. You can build something new." + ("\n%s still lives here." % who if who != "" else "")
	elif who != "":
		card_info.text = "%s lives here." % who
	else:
		card_info.text = "Nobody lives here yet."
	for c in card_buttons.get_children():
		c.queue_free()
	_card_button("goto", "Go there", func(): _go(id, false))
	_card_button("hammer", "Edit" if not gone else "Build here", func(): _go(id, true))
	if not gone:
		_card_button("bulldoze", "Bulldoze", func(): _ask_bulldoze(id))
	card.visible = true
	card.reset_size()
	var vp := get_viewport().get_visible_rect().size
	card.position = Vector2((vp.x - card.get_combined_minimum_size().x) * 0.5, vp.y - card.get_combined_minimum_size().y - 22)


func _card_button(icon: String, text: String, cb: Callable) -> void:
	var b := Button.new()
	b.text = text
	b.icon = load("res://assets/ui/%s.png" % icon)
	b.expand_icon = true
	b.custom_minimum_size = Vector2(190, 60)
	b.pressed.connect(cb)
	card_buttons.add_child(b)


func _close_confirm() -> void:
	confirm.visible = false


func _ask_bulldoze(id: String) -> void:
	var l: Dictionary = lots[id].data
	confirm_text.text = "Bulldoze %s? The house and everything built there will be gone." % String(l.name)
	confirm.visible = true
	confirm.reset_size()
	var vp := get_viewport().get_visible_rect().size
	confirm.position = (vp - confirm.get_combined_minimum_size()) * 0.5


func _do_bulldoze() -> void:
	confirm.visible = false
	if picked == "":
		return
	Game.bulldoze(picked)
	var h: Node3D = lots[picked].house
	if h:
		var tw := create_tween()
		tw.tween_property(h, "scale", Vector3(1.0, 0.02, 1.0), 0.6).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
		tw.tween_callback(_hide_house.bind(h))
	_fill_card(picked)


func _hide_house(h: Node3D) -> void:
	h.visible = false
	h.scale = Vector3.ONE


func _go(id: String, edit: bool) -> void:
	Game.current_lot = id
	Game.edit_on_arrive = edit
	get_tree().change_scene_to_file("res://scenes/main.tscn")


func _over_ui(p: Vector2) -> bool:
	for c in [card, confirm]:
		if c.visible and c.get_global_rect().has_point(p):
			return true
	return false
