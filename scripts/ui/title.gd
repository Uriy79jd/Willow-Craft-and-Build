class_name TitleScreen
extends Node3D
## The first thing you see, like opening Minecraft: the Willow logo fades in
## and out on a cream screen, then the title screen with a slowly turning view
## of a world behind it and the main menu.
##   Play -> your worlds (or straight to making one if you have none)
##   Create a world -> name it, pick Survival or Creative
##   Settings -> sound, look speed, how taps aim
## Works with touch and with a controller (A / Cross picks, B / Circle goes back).

const TITLE_SEED := 4242
const CREAM_BG := Color(0.96, 0.89, 0.8)
const INK := Hud.INK
const LEAF_DARK := Color(0.33, 0.47, 0.25)

var _world: World
var _cam: Camera3D
var _pivot := Vector3.ZERO
var _yaw := 0.4
var _ui: Control
var _splash: Control
var _menus: Control
var _stack: Array[Control] = []
var _ready_for_input := false


func _ready() -> void:
	Saves.current_id = ""
	_build_scene()
	_build_ui()
	_play_splash()


# ------------------------------------------------------------ backdrop

func _build_scene() -> void:
	var main_scene: PackedScene = load("res://scenes/main.tscn")
	var state := main_scene.get_state()
	# Borrow the game's sky and sunlight so the title looks like the game.
	for i in state.get_node_count():
		var nname := state.get_node_name(i)
		if nname == "Environment" or nname == "Sun":
			var node: Node = ClassDB.instantiate(state.get_node_type(i))
			for p in state.get_node_property_count(i):
				node.set(state.get_node_property_name(i, p), state.get_node_property_value(i, p))
			add_child(node)
	Game.world_seed = TITLE_SEED
	_world = World.new()
	_world.view_radius = 4
	add_child(_world)
	_pivot = _world.generator.find_spawn()
	_world.generate_now(_pivot, 1)
	var focus := Node3D.new()
	add_child(focus)
	focus.global_position = _pivot
	_world.focus = focus
	_cam = Camera3D.new()
	_cam.fov = 70.0
	_cam.far = 300.0
	add_child(_cam)
	_cam.current = true
	_place_camera()


func _place_camera() -> void:
	var at := _pivot + Vector3.UP * 5.0
	_cam.global_position = at
	_cam.rotation = Vector3(-0.16, _yaw, 0)


func _process(delta: float) -> void:
	_yaw += delta * 0.035
	_place_camera()


# ----------------------------------------------------------------- UI

func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	_ui = Control.new()
	_ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ui.theme = Hud.make_theme()
	layer.add_child(_ui)

	_menus = Control.new()
	_menus.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_menus.modulate.a = 0.0
	_ui.add_child(_menus)

	_splash = ColorRect.new()
	(_splash as ColorRect).color = CREAM_BG
	_splash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ui.add_child(_splash)
	var logo := TextureRect.new()
	logo.texture = load("res://ui/splash.png")
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	logo.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	logo.anchor_top = 0.1
	logo.anchor_bottom = 0.9
	logo.modulate.a = 0.0
	logo.name = "Logo"
	_splash.add_child(logo)


func _play_splash() -> void:
	var logo: Control = _splash.get_node("Logo")
	var t := create_tween()
	t.tween_property(logo, "modulate:a", 1.0, 0.6)
	t.tween_interval(1.3)
	t.tween_property(logo, "modulate:a", 0.0, 0.5)
	t.tween_callback(_show_title)
	t.tween_property(_splash, "modulate:a", 0.0, 0.7)
	t.tween_callback(_splash.hide)


func _show_title() -> void:
	if _ready_for_input:
		return
	_ready_for_input = true
	create_tween().tween_property(_menus, "modulate:a", 1.0, 0.6)
	_open(_main_menu())


func _input(event: InputEvent) -> void:
	if not _ready_for_input:
		# A tap or button skips the start screen.
		if (event is InputEventScreenTouch or event is InputEventMouseButton or event is InputEventJoypadButton or event is InputEventKey) and event.is_pressed():
			_splash.hide()
			_show_title()
			get_viewport().set_input_as_handled()
		return
	var back := event.is_action_pressed("ui_cancel") or (event is InputEventJoypadButton and (event as InputEventJoypadButton).button_index == JOY_BUTTON_B and event.is_pressed())
	if back and _stack.size() > 1:
		_back()
		get_viewport().set_input_as_handled()
		return
	# A controller press with nothing focused picks the first button.
	if (event is InputEventJoypadButton or event is InputEventJoypadMotion) and get_viewport().gui_get_focus_owner() == null and not _stack.is_empty():
		_focus_first(_stack.back())


func _open(menu: Control) -> void:
	if not _stack.is_empty():
		(_stack.back() as Control).hide()
	_stack.append(menu)
	_menus.add_child(menu)
	_focus_first(menu)


func _back() -> void:
	var top: Control = _stack.pop_back()
	top.queue_free()
	var under: Control = _stack.back()
	under.show()
	_focus_first(under)


func _replace(menu: Control) -> void:
	var top: Control = _stack.pop_back()
	top.queue_free()
	_open(menu)


func _focus_first(menu: Control) -> void:
	var b := _first_button(menu)
	if b != null:
		b.grab_focus.call_deferred()


func _first_button(node: Node) -> Control:
	for c in node.get_children():
		if c is Control and (c as Control).visible and (c as Control).focus_mode == Control.FOCUS_ALL and (c is BaseButton or c is LineEdit or c is Slider):
			return c
		var found := _first_button(c)
		if found != null:
			return found
	return null


func _panel(title_text: String, wide := 520) -> Array:
	var holder := CenterContainer.new()
	holder.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", Hud.window_box())
	panel.custom_minimum_size.x = wide
	holder.add_child(panel)
	var margin := MarginContainer.new()
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 22)
	panel.add_child(margin)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 12)
	margin.add_child(box)
	if title_text != "":
		var title := Label.new()
		title.text = title_text
		title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		title.add_theme_font_size_override("font_size", 30)
		box.add_child(title)
	return [holder, box]


func _button(text: String, on_press: Callable, big := false) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_ALL
	b.custom_minimum_size.y = 64 if big else 54
	if big:
		b.add_theme_font_size_override("font_size", 26)
	b.pressed.connect(func() -> void:
		Sound.play_ui(&"ui_click")
		on_press.call())
	return b


# --------------------------------------------------------------- menus

func _main_menu() -> Control:
	var holder := Control.new()
	holder.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var col := VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	col.grow_horizontal = Control.GROW_DIRECTION_BOTH
	col.grow_vertical = Control.GROW_DIRECTION_BOTH
	col.custom_minimum_size = Vector2(440, 0)
	col.add_theme_constant_override("separation", 14)
	holder.add_child(col)
	var title := Label.new()
	title.text = "Willow"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_override("font", load("res://ui/fonts/InterDisplay-ExtraBold.otf"))
	title.add_theme_font_size_override("font_size", 96)
	title.add_theme_color_override("font_color", Color(1, 0.98, 0.93))
	title.add_theme_color_override("font_outline_color", LEAF_DARK)
	title.add_theme_constant_override("outline_size", 18)
	title.add_theme_color_override("font_shadow_color", Color(0.2, 0.12, 0.05, 0.45))
	title.add_theme_constant_override("shadow_offset_y", 6)
	col.add_child(title)
	var sub := Label.new()
	sub.text = "Craft and Build"
	sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	sub.add_theme_font_size_override("font_size", 26)
	sub.add_theme_color_override("font_color", Color(1, 0.98, 0.93))
	sub.add_theme_color_override("font_outline_color", Color(0.25, 0.17, 0.1, 0.8))
	sub.add_theme_constant_override("outline_size", 8)
	col.add_child(sub)
	var gap := Control.new()
	gap.custom_minimum_size.y = 18
	col.add_child(gap)
	col.add_child(_button("Play", _on_play, true))
	col.add_child(_button("Settings", func() -> void: _open(_settings_menu()), true))
	return holder


func _on_play() -> void:
	if Saves.list_worlds().is_empty():
		_open(_create_menu())
	else:
		_open(_worlds_menu())


func _worlds_menu() -> Control:
	var parts := _panel("Your worlds", 640)
	var box: VBoxContainer = parts[1]
	box.add_child(_button("Create a new world", func() -> void: _open(_create_menu())))
	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size.y = 300
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 8)
	scroll.add_child(list)
	for w in Saves.list_worlds():
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		list.add_child(row)
		var mode_name := "Creative" if int(w.get("mode", 0)) == Game.Mode.CREATIVE else "Survival"
		var when := Time.get_datetime_string_from_unix_time(int(w.get("played", 0)) - _utc_offset()).replace("T", " ").left(16)
		var play := _button("%s\n%s · last played %s" % [w.get("name", "World"), mode_name, when], func() -> void: _start_saved(w["id"]))
		play.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		play.custom_minimum_size.y = 74
		play.alignment = HORIZONTAL_ALIGNMENT_LEFT
		row.add_child(play)
		var del := _button("Delete", func() -> void: _open(_confirm_delete(w)))
		del.custom_minimum_size.x = 110
		row.add_child(del)
	box.add_child(_button("Back", _back))
	return parts[0]


func _utc_offset() -> int:
	return -int(Time.get_time_zone_from_system().get("bias", 0)) * 60


func _confirm_delete(w: Dictionary) -> Control:
	var parts := _panel("Delete \"%s\"?" % w.get("name", "World"), 520)
	var box: VBoxContainer = parts[1]
	var note := Label.new()
	note.text = "This world will be gone for good."
	note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(note)
	box.add_child(_button("Keep it", _back))
	box.add_child(_button("Delete it", func() -> void:
		Saves.delete_world(w["id"])
		_back()
		_back()
		if Saves.list_worlds().is_empty():
			return
		_open(_worlds_menu())))
	return parts[0]


func _create_menu() -> Control:
	var parts := _panel("Create a new world", 560)
	var box: VBoxContainer = parts[1]
	var name_label := Label.new()
	name_label.text = "World name"
	box.add_child(name_label)
	var name_edit := LineEdit.new()
	name_edit.text = Saves.next_world_name()
	name_edit.focus_mode = Control.FOCUS_ALL
	name_edit.custom_minimum_size.y = 52
	name_edit.max_length = 32
	name_edit.select_all_on_focus = true
	box.add_child(name_edit)
	var mode := [Game.Mode.SURVIVAL]
	var mode_label := Label.new()
	mode_label.text = "Game mode"
	box.add_child(mode_label)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	box.add_child(row)
	var survival := _button("Survival", Callable())
	var creative := _button("Creative", Callable())
	for b: Button in [survival, creative]:
		b.toggle_mode = true
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(b)
	var about := Label.new()
	about.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	about.custom_minimum_size.x = 500
	box.add_child(about)
	var pick := func(m: int) -> void:
		mode[0] = m
		survival.set_pressed_no_signal(m == Game.Mode.SURVIVAL)
		creative.set_pressed_no_signal(m == Game.Mode.CREATIVE)
		about.text = "Gather wood, craft tools, and mine your way down. You can switch modes later in the pause menu." if m == Game.Mode.SURVIVAL \
				else "Every block and piece is yours to build with, and you can fly. You can switch modes later in the pause menu."
	survival.pressed.connect(func() -> void: pick.call(Game.Mode.SURVIVAL))
	creative.pressed.connect(func() -> void: pick.call(Game.Mode.CREATIVE))
	pick.call(Game.Mode.SURVIVAL)
	box.add_child(_button("Create world", func() -> void:
		Saves.create_world(name_edit.text, mode[0])
		_go_to_game(), true))
	box.add_child(_button("Back", _back))
	return parts[0]


func _settings_menu() -> Control:
	var parts := _panel("Settings", 560)
	var box: VBoxContainer = parts[1]
	box.add_child(_slider_row("Sound volume", "sound_volume", 0.0, 1.0))
	box.add_child(character_row())
	box.add_child(sensitivity_row())
	box.add_child(render_distance_row())
	var aim := _button("", Callable())
	var aim_text := func() -> void:
		aim.text = "Taps use the crosshair" if Saves.settings["tap_at_crosshair"] else "Taps use where you tap"
	aim.pressed.connect(func() -> void:
		Saves.settings["tap_at_crosshair"] = not Saves.settings["tap_at_crosshair"]
		Saves.save_settings()
		aim_text.call())
	aim_text.call()
	box.add_child(aim)
	box.add_child(_button("Done", _back))
	return parts[0]


func _slider_row(label_text: String, key: String, lo: float, hi: float) -> Control:
	var col := VBoxContainer.new()
	var label := Label.new()
	label.text = label_text
	col.add_child(label)
	var slider := HSlider.new()
	slider.min_value = lo
	slider.max_value = hi
	slider.step = 0.05
	slider.value = Saves.settings[key]
	slider.focus_mode = Control.FOCUS_ALL
	slider.custom_minimum_size.y = 40
	slider.value_changed.connect(func(v: float) -> void:
		Saves.settings[key] = v
		Saves.save_settings())
	col.add_child(slider)
	return col


## "Character: Boy | Girl", shared with the pause menu.
static func character_row() -> Control:
	var col := VBoxContainer.new()
	var label := Label.new()
	label.text = "Character"
	col.add_child(label)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	var group := ButtonGroup.new()
	for kind: String in CharacterModel.KINDS:
		var b := Button.new()
		b.text = kind.capitalize()
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = CharacterModel.chosen() == kind
		b.focus_mode = Control.FOCUS_ALL
		b.custom_minimum_size = Vector2(0, 56)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.toggled.connect(func(on: bool) -> void:
			if on and Saves.settings.get("character") != kind:
				Saves.settings["character"] = kind
				Saves.save_settings())
		row.add_child(b)
	col.add_child(row)
	return col


## "Sensitivity: 100%" for turning the view with a finger or the right stick,
## like Minecraft's setting. Shared with the pause menu.
static func sensitivity_row() -> Control:
	var col := VBoxContainer.new()
	var label := Label.new()
	col.add_child(label)
	var slider := HSlider.new()
	slider.min_value = 0.3
	slider.max_value = 2.5
	slider.step = 0.05
	slider.value = float(Saves.settings.get("look_sensitivity", 1.0))
	slider.focus_mode = Control.FOCUS_ALL
	slider.custom_minimum_size.y = 40
	var show := func(v: float) -> void: label.text = "Sensitivity: %d%%" % roundi(v * 100.0)
	show.call(slider.value)
	slider.value_changed.connect(func(v: float) -> void:
		show.call(v)
		Saves.settings["look_sensitivity"] = v
		Saves.save_settings())
	col.add_child(slider)
	return col


## "Render distance: 5 chunks" with a slider, shared with the pause menu.
static func render_distance_row() -> Control:
	var col := VBoxContainer.new()
	var label := Label.new()
	col.add_child(label)
	var slider := HSlider.new()
	slider.min_value = Saves.RENDER_DISTANCE_MIN
	slider.max_value = Saves.RENDER_DISTANCE_MAX
	slider.step = 1
	slider.value = Saves.settings["render_distance"]
	slider.focus_mode = Control.FOCUS_ALL
	slider.custom_minimum_size.y = 40
	var show := func(v: float) -> void:
		label.text = "Render distance: %d chunks" % int(v)
	show.call(slider.value)
	# Save once the slider is let go, so the world isn't rebuilt on every step.
	slider.value_changed.connect(show)
	slider.drag_ended.connect(func(_changed: bool) -> void:
		Saves.settings["render_distance"] = int(slider.value)
		Saves.save_settings())
	slider.value_changed.connect(func(v: float) -> void:
		if not slider.has_meta("dragging"):
			Saves.settings["render_distance"] = int(v)
			Saves.save_settings())
	slider.drag_started.connect(func() -> void: slider.set_meta("dragging", true))
	slider.drag_ended.connect(func(_c: bool) -> void: slider.remove_meta("dragging"), CONNECT_DEFERRED)
	col.add_child(slider)
	return col


# -------------------------------------------------------------- start

func _start_saved(id: String) -> void:
	if Saves.open_world(id):
		_go_to_game()


func _go_to_game() -> void:
	_ready_for_input = false
	var cover := ColorRect.new()
	cover.color = CREAM_BG
	cover.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ui.add_child(cover)
	var label := Label.new()
	label.text = "Loading world…"
	label.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	label.grow_horizontal = Control.GROW_DIRECTION_BOTH
	label.add_theme_font_size_override("font_size", 30)
	cover.add_child(label)
	await get_tree().process_frame
	await get_tree().process_frame
	get_tree().change_scene_to_file("res://scenes/main.tscn")
