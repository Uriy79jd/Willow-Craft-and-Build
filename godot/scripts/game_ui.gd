class_name GameUI
extends CanvasLayer
## Screen overlay: clock and coins, speed buttons, Juniper's needs, what she's doing, and the
## menu that pops up when you tap a piece of furniture. Built in code so it scales on any iPhone.

signal action_chosen(item: Dictionary, action: Dictionary)
signal cancel_pressed
signal outfit_pressed
signal hair_pressed
signal body_changed(id: String, value: float)
signal body_reset
signal body_editor_toggled(open: bool)
signal build_pressed
signal island_pressed

const INK := Color("3b2418")
const PAPER := Color(0.97, 0.93, 0.86, 0.94)
const ACCENT := Color("c9714b")
const NEED_COLORS := {"hunger": Color("d88a4a"), "energy": Color("6f9fcf"), "comfort": Color("9a7fc4"), "fun": Color("e0b13c")}

var root: Control
var clock_label: Label
var coin_label: Label
var mood_label: Label
var status_panel: PanelContainer
var status_label: Label
var menu: PanelContainer
var menu_box: VBoxContainer
var bars := {}
var speed_buttons: Array[Button] = []
var outfit_button: Button
var hair_button: Button
var body_button: Button
var body_panel: PanelContainer
var details: VBoxContainer
var open_mark: Label
var body_sliders := {}
var _panels: Array[Control] = []


func _ready() -> void:
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = _make_theme()
	add_child(root)
	_build_top()
	_build_needs()
	_build_status()
	_build_menu()
	_build_body_editor()
	_apply_safe_area()
	get_viewport().size_changed.connect(_apply_safe_area)
	Game.time_changed.connect(_on_time)
	Game.coins_changed.connect(_on_coins)
	Game.needs_changed.connect(_on_needs)
	_on_time()
	_on_coins()
	_on_needs()


func _make_theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 24
	var panel := StyleBoxFlat.new()
	panel.bg_color = PAPER
	panel.set_corner_radius_all(22)
	panel.set_border_width_all(2)
	panel.border_color = Color(0.55, 0.36, 0.24, 0.55)
	panel.shadow_color = Color(0.25, 0.12, 0.05, 0.18)
	panel.shadow_size = 8
	panel.shadow_offset = Vector2(0, 3)
	panel.content_margin_left = 18
	panel.content_margin_right = 18
	panel.content_margin_top = 12
	panel.content_margin_bottom = 12
	t.set_stylebox("panel", "PanelContainer", panel)
	t.set_color("font_color", "Label", INK)
	var btn := StyleBoxFlat.new()
	btn.bg_color = Color(1, 0.98, 0.94)
	btn.set_corner_radius_all(16)
	btn.set_border_width_all(2)
	btn.border_color = Color(0.55, 0.36, 0.24, 0.5)
	btn.content_margin_left = 18
	btn.content_margin_right = 18
	btn.content_margin_top = 10
	btn.content_margin_bottom = 10
	var hover := btn.duplicate() as StyleBoxFlat
	hover.bg_color = Color(1, 0.93, 0.82)
	var pressed := btn.duplicate() as StyleBoxFlat
	pressed.bg_color = ACCENT
	pressed.border_color = ACCENT.darkened(0.2)
	for s in ["normal", "focus"]:
		t.set_stylebox(s, "Button", btn)
	t.set_stylebox("hover", "Button", hover)
	t.set_stylebox("pressed", "Button", pressed)
	t.set_color("font_color", "Button", INK)
	t.set_color("font_hover_color", "Button", INK)
	t.set_color("font_pressed_color", "Button", Color.WHITE)
	t.set_color("font_focus_color", "Button", INK)
	return t


func _panel() -> PanelContainer:
	var p := PanelContainer.new()
	p.mouse_filter = Control.MOUSE_FILTER_STOP
	root.add_child(p)
	_panels.append(p)
	return p


func _build_top() -> void:
	var p := _panel()
	p.name = "TopLeft"
	var v := VBoxContainer.new()
	p.add_child(v)
	clock_label = Label.new()
	clock_label.add_theme_font_size_override("font_size", 26)
	v.add_child(clock_label)
	coin_label = Label.new()
	coin_label.add_theme_color_override("font_color", Color("8a5a12"))
	v.add_child(coin_label)
	# Juniper: her name and mood always show here; tapping the box opens her wardrobe and body buttons
	var who := HBoxContainer.new()
	who.add_theme_constant_override("separation", 10)
	who.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var title := Label.new()
	title.text = "Juniper"
	title.add_theme_font_size_override("font_size", 22)
	who.add_child(title)
	mood_label = Label.new()
	mood_label.add_theme_font_size_override("font_size", 18)
	mood_label.add_theme_color_override("font_color", INK.lightened(0.25))
	mood_label.size_flags_vertical = Control.SIZE_SHRINK_END
	who.add_child(mood_label)
	open_mark = Label.new()
	open_mark.text = "▾"
	open_mark.add_theme_font_size_override("font_size", 20)
	open_mark.add_theme_color_override("font_color", ACCENT)
	who.add_child(open_mark)
	v.add_child(who)
	details = VBoxContainer.new()
	details.add_theme_constant_override("separation", 8)
	var look := HBoxContainer.new()
	look.add_theme_constant_override("separation", 8)
	outfit_button = Button.new()
	outfit_button.custom_minimum_size = Vector2(150, 46)
	outfit_button.add_theme_font_size_override("font_size", 19)
	outfit_button.pressed.connect(func(): outfit_pressed.emit())
	look.add_child(outfit_button)
	hair_button = Button.new()
	hair_button.custom_minimum_size = Vector2(150, 46)
	hair_button.add_theme_font_size_override("font_size", 19)
	hair_button.pressed.connect(func(): hair_pressed.emit())
	look.add_child(hair_button)
	details.add_child(look)
	body_button = Button.new()
	body_button.text = "Edit body"
	body_button.custom_minimum_size = Vector2(0, 46)
	body_button.add_theme_font_size_override("font_size", 19)
	body_button.pressed.connect(func(): show_body_editor(not body_panel.visible))
	details.add_child(body_button)
	details.visible = false
	v.add_child(details)
	for c in [v, clock_label, coin_label]:
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.gui_input.connect(func(e: InputEvent):
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_LEFT:
			toggle_details())

	var sp := _panel()
	sp.name = "Speed"
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 8)
	sp.add_child(h)
	var names := ["II", "1x", "2x", "3x"]
	for i in names.size():
		var b := Button.new()
		b.text = names[i]
		b.toggle_mode = true
		b.custom_minimum_size = Vector2(64, 52)
		b.pressed.connect(func(): Game.set_speed(i))
		h.add_child(b)
		speed_buttons.append(b)
	var bb := Button.new()
	bb.icon = load("res://assets/ui/hammer.png")
	bb.expand_icon = true
	bb.custom_minimum_size = Vector2(64, 52)
	bb.tooltip_text = "Build"
	bb.pressed.connect(func(): build_pressed.emit())
	h.add_child(bb)
	var ib := Button.new()
	ib.icon = load("res://assets/ui/island.png")
	ib.expand_icon = true
	ib.custom_minimum_size = Vector2(64, 52)
	ib.tooltip_text = "Island"
	ib.pressed.connect(func(): island_pressed.emit())
	h.add_child(ib)


func _build_needs() -> void:
	var p := _panel()
	p.name = "Needs"
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	p.add_child(v)
	for n in Game.NEED_NAMES:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 10)
		var l := Label.new()
		l.text = Game.NEED_LABELS[n]
		l.custom_minimum_size = Vector2(110, 0)
		l.add_theme_font_size_override("font_size", 20)
		row.add_child(l)
		var bar := ProgressBar.new()
		bar.custom_minimum_size = Vector2(190, 18)
		bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		bar.show_percentage = false
		bar.max_value = 100.0
		var bg := StyleBoxFlat.new()
		bg.bg_color = Color(0.45, 0.3, 0.2, 0.15)
		bg.set_corner_radius_all(9)
		var fg := StyleBoxFlat.new()
		fg.bg_color = NEED_COLORS[n]
		fg.set_corner_radius_all(9)
		bar.add_theme_stylebox_override("background", bg)
		bar.add_theme_stylebox_override("fill", fg)
		row.add_child(bar)
		v.add_child(row)
		bars[n] = bar


func _build_status() -> void:
	status_panel = _panel()
	status_panel.name = "Status"
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 14)
	status_panel.add_child(h)
	status_label = Label.new()
	status_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(status_label)
	var c := Button.new()
	c.text = "Stop"
	c.pressed.connect(func(): cancel_pressed.emit())
	h.add_child(c)
	status_panel.visible = false


func _build_menu() -> void:
	menu = _panel()
	menu.name = "Menu"
	menu_box = VBoxContainer.new()
	menu_box.add_theme_constant_override("separation", 8)
	menu.add_child(menu_box)
	menu.visible = false


## Body editor: a slider for each part of her body, beside her on the right of the screen.
func _build_body_editor() -> void:
	body_panel = _panel()
	body_panel.name = "Body"
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 0)
	body_panel.add_child(v)
	var title := Label.new()
	title.text = "Body"
	title.add_theme_font_size_override("font_size", 26)
	v.add_child(title)
	var knob := _slider_knob()
	for s in Juniper.BODY_SLIDERS:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		var l := Label.new()
		l.text = s[1]
		l.custom_minimum_size = Vector2(120, 0)
		l.add_theme_font_size_override("font_size", 18)
		row.add_child(l)
		var sl := HSlider.new()
		sl.min_value = s[2]
		sl.max_value = s[3]
		sl.step = 0.01
		sl.value = 0.0
		sl.custom_minimum_size = Vector2(230, 36)
		sl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		sl.add_theme_icon_override("grabber", knob)
		sl.add_theme_icon_override("grabber_highlight", knob)
		var track := StyleBoxFlat.new()
		track.bg_color = Color(0.45, 0.3, 0.2, 0.18)
		track.set_corner_radius_all(6)
		track.content_margin_top = 5
		track.content_margin_bottom = 5
		var fill := track.duplicate() as StyleBoxFlat
		fill.bg_color = ACCENT.lightened(0.15)
		sl.add_theme_stylebox_override("slider", track)
		sl.add_theme_stylebox_override("grabber_area", fill)
		sl.add_theme_stylebox_override("grabber_area_highlight", fill)
		var id: String = s[0]
		sl.value_changed.connect(func(x): body_changed.emit(id, x))
		row.add_child(sl)
		v.add_child(row)
		body_sliders[id] = sl
	var btns := HBoxContainer.new()
	btns.add_theme_constant_override("separation", 10)
	btns.alignment = BoxContainer.ALIGNMENT_END
	var reset := Button.new()
	reset.text = "Reset"
	reset.pressed.connect(func():
		for k in body_sliders:
			body_sliders[k].set_value_no_signal(0.0)
		body_reset.emit())
	btns.add_child(reset)
	var done := Button.new()
	done.text = "Done"
	done.pressed.connect(func(): show_body_editor(false))
	btns.add_child(done)
	v.add_child(btns)
	body_panel.visible = false


func _slider_knob() -> ImageTexture:
	var n := 30
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var c := Vector2(n, n) * 0.5 - Vector2(0.5, 0.5)
	for y in n:
		for x in n:
			var d := Vector2(x, y).distance_to(c)
			var col := Color(0, 0, 0, 0)
			if d < 13.5:
				col = INK.lightened(0.1) if d > 11.5 else Color(1, 0.98, 0.94)
				col.a = clampf(13.5 - d, 0.0, 1.0)
			img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


## Open or close Juniper's wardrobe and body buttons in the top box.
func toggle_details(open := -1) -> void:
	details.visible = (not details.visible) if open < 0 else open == 1
	open_mark.text = "▴" if details.visible else "▾"
	if not details.visible and body_panel.visible:
		show_body_editor(false)
	(root.get_node("TopLeft") as Control).reset_size()
	_apply_safe_area()


func show_body_editor(open: bool) -> void:
	if open and not details.visible:
		details.visible = true
		open_mark.text = "▴"
	body_panel.visible = open
	body_button.text = "Done" if open else "Edit body"
	_apply_safe_area()
	body_editor_toggled.emit(open)


func _apply_safe_area() -> void:
	var vp := get_viewport().get_visible_rect().size
	var margin := Vector2(24, 16)
	var safe := DisplayServer.get_display_safe_area()
	var screen := Vector2(DisplayServer.screen_get_size())
	if safe.size.x > 0 and screen.x > 0:
		var scale := vp.x / screen.x
		margin.x = maxf(margin.x, safe.position.x * scale + 8)
		margin.y = maxf(margin.y, safe.position.y * scale + 6)
	var tl := root.get_node("TopLeft") as Control
	tl.reset_size()
	tl.position = margin
	var sp := root.get_node("Speed") as Control
	sp.reset_size()
	sp.position = Vector2(vp.x - margin.x - sp.get_combined_minimum_size().x, margin.y)
	var nd := root.get_node("Needs") as Control
	nd.reset_size()
	nd.position = Vector2(margin.x, vp.y - margin.y - nd.get_combined_minimum_size().y)
	if body_panel:
		body_panel.reset_size()
		var bs := body_panel.get_combined_minimum_size()
		body_panel.position = Vector2(vp.x - margin.x - bs.x, clampf((vp.y - bs.y) * 0.5 + 40, margin.y + 84, vp.y - margin.y - bs.y))
	_place_status()


func _place_status() -> void:
	var vp := get_viewport().get_visible_rect().size
	status_panel.reset_size()
	var s := status_panel.get_combined_minimum_size()
	status_panel.position = Vector2((vp.x - s.x) * 0.5 + 120, vp.y - 16 - s.y - 8)


# ------------------------------------------------------------------ updates
## Show which outfit and hairstyle she has on.
func set_look(outfit: String, hair: String) -> void:
	outfit_button.text = "Outfit: " + outfit
	hair_button.text = "Hair: " + hair


func _on_time() -> void:
	clock_label.text = Game.clock_text()
	for i in speed_buttons.size():
		speed_buttons[i].set_pressed_no_signal(i == Game.speed_index)


func _on_coins() -> void:
	coin_label.text = "%d coins" % Game.coins


func _on_needs() -> void:
	for n in bars:
		bars[n].value = Game.needs[n]
	var m := Game.mood()
	var lowest := ""
	var low_v := 101.0
	for n in Game.NEED_NAMES:
		if Game.needs[n] < low_v:
			low_v = Game.needs[n]
			lowest = n
	var words := "Feeling great" if m > 75 else "Feeling good" if m > 55 else "Doing okay" if m > 38 else "Feeling low"
	if low_v < 25.0:
		words += {"hunger": ", and hungry", "energy": ", and sleepy", "comfort": ", and uncomfortable", "fun": ", and bored"}[lowest]
	mood_label.text = words


func set_status(text: String) -> void:
	status_panel.visible = text != ""
	if text != "" and status_label.text != text:
		status_label.text = text
		_place_status()


# ------------------------------------------------------------------ menu
func show_menu(item: Dictionary, at: Vector2) -> void:
	for c in menu_box.get_children():
		c.queue_free()
	var title := Label.new()
	title.text = String(item.label)
	title.add_theme_font_size_override("font_size", 26)
	menu_box.add_child(title)
	for a in item.actions:
		var b := Button.new()
		var cost := int(a.get("coins", 0))
		var extra := ""
		if cost > 0:
			extra = "   +%d coins" % cost
		elif cost < 0:
			extra = "   %d coins" % cost
		b.text = String(a.label) + extra
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size = Vector2(250, 54)
		var act: Dictionary = a
		b.pressed.connect(func():
			hide_menu()
			action_chosen.emit(item, act))
		menu_box.add_child(b)
	menu.visible = true
	menu.reset_size()
	await get_tree().process_frame
	var vp := get_viewport().get_visible_rect().size
	var s := menu.get_combined_minimum_size()
	menu.position = Vector2(clampf(at.x + 24, 16, vp.x - s.x - 16), clampf(at.y - s.y * 0.5, 16, vp.y - s.y - 16))


func hide_menu() -> void:
	menu.visible = false


func is_over_ui(p: Vector2) -> bool:
	for c in _panels:
		if c.visible and c.get_global_rect().has_point(p):
			return true
	return false
