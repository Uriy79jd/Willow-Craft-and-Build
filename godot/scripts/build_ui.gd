class_name BuildUI
extends CanvasLayer
## Build mode's screen: category tabs and the catalog on the left, tools along the top, the bar for the
## piece you picked at the bottom with a big round check, and quick switches at the bottom right.
## Sized for fingers on an iPhone held sideways.

const INK := Color("3b2418")
const PAPER := Color(0.97, 0.93, 0.86, 0.96)
const NAVY := Color("2f4a62")
const TAB_COLORS := {"Furniture": Color("7e977a"), "Lighting": Color("ddb048"), "Decor": Color("6f9fcf"),
	"Plants": Color("5f9a5a"), "Rugs": Color("c9714b"), "Build": Color("b9483a")}
const TAB_ICONS := {"Furniture": "cat_furniture", "Lighting": "cat_lighting", "Decor": "cat_decor",
	"Plants": "cat_plants", "Rugs": "cat_rugs", "Build": "walls"}

var build: BuildMode
var root: Control
var tabs: VBoxContainer
var shelf: PanelContainer
var shelf_title: Label
var grid: GridContainer
var top: PanelContainer
var coin_label: Label
var tool_buttons := {}
var undo_btn: TextureButton
var redo_btn: TextureButton
var bar: PanelContainer
var bar_name: Label
var bar_pic: TextureRect
var hints: VBoxContainer
var snap_hint: Button
var more_panel: PanelContainer
var _cat := "Furniture"
var _icons := {}
var _panels: Array[Control] = []


func _init(b: BuildMode) -> void:
	build = b


func _ready() -> void:
	layer = 5
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = _theme()
	add_child(root)
	_build_tabs()
	_build_shelf()
	_build_top()
	_build_bar()
	_build_hints()
	_build_more()
	build.selection_changed.connect(_on_selection)
	build.tool_changed.connect(_on_tool)
	build.message.connect(_flash)
	Game.coins_changed.connect(_on_coins)
	get_viewport().size_changed.connect(_layout)
	_on_coins()
	visible = false
	_layout()


func icon(name: String) -> Texture2D:
	if not _icons.has(name):
		_icons[name] = load("res://assets/ui/%s.png" % name)
	return _icons[name]


func _theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 20
	var panel := StyleBoxFlat.new()
	panel.bg_color = PAPER
	panel.set_corner_radius_all(18)
	panel.set_border_width_all(2)
	panel.border_color = Color(0.55, 0.36, 0.24, 0.55)
	panel.shadow_color = Color(0.25, 0.12, 0.05, 0.18)
	panel.shadow_size = 6
	panel.content_margin_left = 10
	panel.content_margin_right = 10
	panel.content_margin_top = 8
	panel.content_margin_bottom = 8
	t.set_stylebox("panel", "PanelContainer", panel)
	t.set_color("font_color", "Label", INK)
	var btn := StyleBoxFlat.new()
	btn.bg_color = Color(1, 0.98, 0.94)
	btn.set_corner_radius_all(14)
	btn.set_border_width_all(2)
	btn.border_color = Color(0.55, 0.36, 0.24, 0.5)
	btn.content_margin_left = 12
	btn.content_margin_right = 12
	btn.content_margin_top = 6
	btn.content_margin_bottom = 6
	var pressed := btn.duplicate() as StyleBoxFlat
	pressed.bg_color = Color("c9714b")
	for s in ["normal", "focus", "hover"]:
		t.set_stylebox(s, "Button", btn)
	t.set_stylebox("pressed", "Button", pressed)
	t.set_color("font_color", "Button", INK)
	t.set_color("font_hover_color", "Button", INK)
	t.set_color("font_pressed_color", "Button", Color.WHITE)
	t.set_color("font_focus_color", "Button", INK)
	return t


func _panel(name: String) -> PanelContainer:
	var p := PanelContainer.new()
	p.name = name
	p.mouse_filter = Control.MOUSE_FILTER_STOP
	root.add_child(p)
	_panels.append(p)
	return p


func _icon_button(name: String, size := 52.0, tip := "") -> TextureButton:
	var b := TextureButton.new()
	b.texture_normal = icon(name)
	b.ignore_texture_size = true
	b.stretch_mode = TextureButton.STRETCH_KEEP_ASPECT_CENTERED
	b.custom_minimum_size = Vector2(size, size)
	b.tooltip_text = tip
	return b


# ------------------------------------------------------------------ left: tabs and catalog
func _build_tabs() -> void:
	var p := Control.new()
	p.name = "Tabs"
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(p)
	tabs = VBoxContainer.new()
	tabs.add_theme_constant_override("separation", 8)
	p.add_child(tabs)
	for cat in ["Furniture", "Lighting", "Decor", "Plants", "Rugs", "Build"]:
		var b := Button.new()
		var sb := StyleBoxFlat.new()
		sb.bg_color = TAB_COLORS[cat]
		sb.set_corner_radius_all(14)
		sb.set_border_width_all(3)
		sb.border_color = TAB_COLORS[cat].darkened(0.3)
		for s in ["normal", "hover", "focus", "pressed"]:
			b.add_theme_stylebox_override(s, sb)
		b.custom_minimum_size = Vector2(64, 60)
		b.icon = icon(TAB_ICONS[cat])
		b.expand_icon = true
		b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var c: String = cat
		b.pressed.connect(func(): _open_cat(c))
		b.mouse_filter = Control.MOUSE_FILTER_STOP
		tabs.add_child(b)
		_panels.append(b)


func _build_shelf() -> void:
	shelf = _panel("Shelf")
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	shelf.add_child(v)
	shelf_title = Label.new()
	shelf_title.add_theme_font_size_override("font_size", 22)
	v.add_child(shelf_title)
	var sc := ScrollContainer.new()
	sc.custom_minimum_size = Vector2(318, 420)
	sc.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(sc)
	grid = GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 8)
	grid.add_theme_constant_override("v_separation", 8)
	sc.add_child(grid)


func _open_cat(cat: String) -> void:
	if shelf.visible and _cat == cat:
		shelf.visible = false
		_layout()
		return
	_cat = cat
	shelf.visible = true
	shelf_title.text = cat
	for c in grid.get_children():
		c.queue_free()
	if cat == "Build":
		for t in [["room", "room", "Room"], ["wall_plaster", "walls", "Plaster wall"], ["wall_brick", "walls", "Brick wall"],
				["door", "door", "Door"], ["window", "window", "Window"], ["roof", "flatroof", "Flat roof"]]:
			_tile(icon(t[1]), String(t[2]), "", func(): _start_struct(String(t[0])))
		var note := Label.new()
		note.text = "Drag on the floor to draw. Wall ends click\ntogether like magnets (the gold ring).\nDrag a wall's blue dot to curve it,\nthe red arrow to make it taller."
		note.add_theme_font_size_override("font_size", 15)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD
		note.custom_minimum_size = Vector2(300, 0)
		grid.add_child(note)
	else:
		for id in build.catalog:
			var e: Dictionary = build.catalog[id]
			if String(e.category) != cat:
				continue
			var tex: Texture2D = build.thumbs.get(id, icon(TAB_ICONS[cat]))
			var item_id: String = id
			_tile(tex, String(e.label), "%d" % int(e.price), func(): _buy(item_id))
	_layout()


func _tile(tex: Texture2D, label: String, price: String, cb: Callable) -> void:
	var b := Button.new()
	b.custom_minimum_size = Vector2(96, 112)
	b.tooltip_text = label
	var v := VBoxContainer.new()
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.set_anchors_preset(Control.PRESET_FULL_RECT)
	v.add_theme_constant_override("separation", 0)
	b.add_child(v)
	var pic := TextureRect.new()
	pic.texture = tex
	pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	pic.custom_minimum_size = Vector2(90, 80)
	pic.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(pic)
	var l := Label.new()
	l.text = price if price != "" else label
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", 15)
	l.add_theme_color_override("font_color", Color("8a5a12") if price != "" else INK)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.clip_text = true
	v.add_child(l)
	b.pressed.connect(cb)
	grid.add_child(b)


func _buy(id: String) -> void:
	if Game.coins < int(build.catalog[id].price):
		_flash("Not enough coins for the " + String(build.catalog[id].label).to_lower())
		return
	build.set_tool("select")
	build.select(build.spawn(id))


func _start_struct(kind: String) -> void:
	if kind == "room":
		build.set_tool("room")
		_flash("Drag corner to corner for a room with four walls")
	elif kind == "door" or kind == "window":
		build.set_tool(kind)
		_flash("Tap a wall you built to put in a %s. Tap it again to take it out" % kind)
	elif kind.begins_with("wall"):
		build.wall_style = "brick" if kind == "wall_brick" else "plaster"
		build.set_tool("wall")
		_flash("Drag on the floor to draw the wall")
	else:
		build.set_tool("roof")
		_flash("Drag across the floor to cover it with a flat roof")


func refresh_thumbs() -> void:
	if shelf.visible and _cat != "Build":
		var c := _cat
		_cat = ""
		_open_cat(c)


# ------------------------------------------------------------------ top bar
func _build_top() -> void:
	top = _panel("Top")
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 6)
	top.add_child(h)
	coin_label = Label.new()
	coin_label.add_theme_font_size_override("font_size", 22)
	coin_label.add_theme_color_override("font_color", Color("8a5a12"))
	coin_label.custom_minimum_size = Vector2(96, 0)
	coin_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	h.add_child(coin_label)
	for t in [["select", "select"], ["eyedrop", "eyedropper"], ["bulldoze", "bulldoze"]]:
		var b := _icon_button(String(t[1]), 50)
		var tool_name: String = t[0]
		b.pressed.connect(func(): build.set_tool(tool_name))
		h.add_child(b)
		tool_buttons[tool_name] = b
	h.add_child(VSeparator.new())
	undo_btn = _icon_button("undo", 50)
	undo_btn.pressed.connect(_on_undo)
	h.add_child(undo_btn)
	redo_btn = _icon_button("redo", 50)
	redo_btn.pressed.connect(_on_redo)
	h.add_child(redo_btn)
	h.add_child(VSeparator.new())
	var snap_b := _icon_button("snap", 50)
	snap_b.pressed.connect(_toggle_snap)
	h.add_child(snap_b)
	var roof_b := _icon_button("roof", 50)
	roof_b.pressed.connect(_toggle_roofs)
	h.add_child(roof_b)
	var done := _icon_button("check", 56)
	done.pressed.connect(func(): build.exit())
	h.add_child(done)


func _toggle_roofs() -> void:
	for st in build.structures:
		if st.kind == "roof":
			st.set_meta("shown", not st.get_meta("shown", true))


func _toggle_snap() -> void:
	build.snap = not build.snap
	snap_hint.text = "Snap on" if build.snap else "Free place"
	_flash("Snap on: pieces line up on a grid" if build.snap else "Free place: set things down anywhere, even on tables and the sofa")


func _on_undo() -> void:
	build.undo()
	_refresh_undo()


func _on_redo() -> void:
	build.redo()
	_refresh_undo()


func _toggle_more() -> void:
	more_panel.visible = not more_panel.visible
	_layout()


func _toggle_handles() -> void:
	build.advanced = not build.advanced
	build._update_gizmo()


func _cancel() -> void:
	build.select(null)
	build.set_tool("select")


func _refresh_undo() -> void:
	undo_btn.modulate.a = 1.0 if build.can_undo() else 0.35
	redo_btn.modulate.a = 1.0 if build.can_redo() else 0.35


func _on_tool(t: String) -> void:
	for k in tool_buttons:
		(tool_buttons[k] as TextureButton).modulate = Color(1, 1, 1) if k == t else Color(1, 1, 1, 0.55)
	_refresh_undo()


func _on_coins() -> void:
	coin_label.text = "%d" % Game.coins


# ------------------------------------------------------------------ bottom: the piece you picked
func _build_bar() -> void:
	bar = _panel("Bar")
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 6)
	bar.add_child(h)
	var pic_box := VBoxContainer.new()
	pic_box.add_theme_constant_override("separation", 0)
	bar_name = Label.new()
	bar_name.add_theme_font_size_override("font_size", 16)
	var tag := StyleBoxFlat.new()
	tag.bg_color = Color("f1cd5a")
	tag.set_corner_radius_all(6)
	tag.content_margin_left = 8
	tag.content_margin_right = 8
	bar_name.add_theme_stylebox_override("normal", tag)
	pic_box.add_child(bar_name)
	bar_pic = TextureRect.new()
	bar_pic.custom_minimum_size = Vector2(64, 52)
	bar_pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bar_pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	pic_box.add_child(bar_pic)
	h.add_child(pic_box)
	var acts := [["rotate", func(): build.rotate_selected()], ["duplicate", func(): build.duplicate_selected()],
		["flip", func(): build.flip_selected()], ["color", func(): build.recolor_selected()],
		["delete", func(): build.delete_selected()], ["more", _toggle_more]]
	for a in acts:
		var b := _icon_button(String(a[0]), 54)
		b.pressed.connect(a[1])
		b.pressed.connect(_refresh_undo)
		h.add_child(b)
	var ok := _icon_button("check", 70)
	ok.pressed.connect(func(): build.select(null))
	h.add_child(ok)
	bar.visible = false


func _build_more() -> void:
	more_panel = _panel("More")
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	more_panel.add_child(v)
	for t in [["Reset size", func(): build.reset_size_selected()], ["Turn a little", func(): build.rotate_selected(deg_to_rad(15))],
			["Handles on or off", _toggle_handles]]:
		var b := Button.new()
		b.text = String(t[0])
		b.custom_minimum_size = Vector2(200, 46)
		b.pressed.connect(t[1])
		v.add_child(b)
	more_panel.visible = false


func _on_selection(x) -> void:
	bar.visible = x != null
	more_panel.visible = false
	if x is Dictionary:
		bar_name.text = String(x.label)
		bar_pic.texture = build.thumbs.get(String(x.cat), icon("cat_furniture")) if String(x.cat) != "" else icon("cat_furniture")
	elif x is BuiltStructure:
		bar_name.text = ("Brick wall" if x.style == "brick" else "Plaster wall") if x.kind == "wall" else "Flat roof"
		bar_pic.texture = icon("walls" if x.kind == "wall" else "flatroof")
	_refresh_undo()
	_layout()


# ------------------------------------------------------------------ bottom right: quick switches
func _build_hints() -> void:
	var p := Control.new()
	p.name = "Hints"
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(p)
	hints = VBoxContainer.new()
	hints.add_theme_constant_override("separation", 6)
	p.add_child(hints)
	var items := [["Sell", func(): build.delete_selected()], ["Cancel", _cancel],
		["Snap on", _toggle_snap], ["Switch side", func(): build.flip_selected()],
		["Handles", _toggle_handles]]
	for it in items:
		var b := Button.new()
		b.text = String(it[0])
		b.custom_minimum_size = Vector2(150, 40)
		b.add_theme_font_size_override("font_size", 16)
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(NAVY, 0.82)
		sb.set_corner_radius_all(12)
		sb.content_margin_left = 12
		sb.content_margin_right = 12
		for s in ["normal", "hover", "focus", "pressed"]:
			b.add_theme_stylebox_override(s, sb)
		for c in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
			b.add_theme_color_override(c, Color.WHITE)
		b.pressed.connect(it[1])
		b.pressed.connect(_refresh_undo)
		hints.add_child(b)
		_panels.append(b)
		if String(it[0]) == "Snap on":
			snap_hint = b


# ------------------------------------------------------------------ layout and helpers
func _layout() -> void:
	var vp := get_viewport().get_visible_rect().size
	var m := Vector2(20, 14)
	var safe := DisplayServer.get_display_safe_area()
	var screen := Vector2(DisplayServer.screen_get_size())
	if safe.size.x > 0 and screen.x > 0:
		var k := vp.x / screen.x
		m.x = maxf(m.x, safe.position.x * k + 6)
		m.y = maxf(m.y, safe.position.y * k + 4)
	(root.get_node("Tabs") as Control).position = Vector2(m.x, m.y + 8)
	shelf.reset_size()
	shelf.position = Vector2(m.x + 76, m.y)
	top.reset_size()
	top.position = Vector2(vp.x - m.x - top.get_combined_minimum_size().x, m.y)
	bar.reset_size()
	var bs := bar.get_combined_minimum_size()
	bar.position = Vector2((vp.x - bs.x) * 0.5 + (120 if shelf.visible else 0), vp.y - m.y - bs.y)
	more_panel.reset_size()
	more_panel.position = bar.position + Vector2(bs.x - more_panel.get_combined_minimum_size().x - 80, -more_panel.get_combined_minimum_size().y - 8)
	var hs := hints.get_combined_minimum_size()
	(root.get_node("Hints") as Control).position = Vector2(vp.x - m.x - hs.x, vp.y - m.y - hs.y - (0 if not bar.visible else 0))


func is_over_ui(p: Vector2) -> bool:
	if not visible:
		return false
	for c in _panels:
		if c.is_visible_in_tree() and c.get_global_rect().has_point(p):
			return true
	return false


var _flash_label: Label


func _flash(text: String) -> void:
	if _flash_label == null:
		_flash_label = Label.new()
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(NAVY, 0.88)
		sb.set_corner_radius_all(12)
		sb.content_margin_left = 14
		sb.content_margin_right = 14
		sb.content_margin_top = 6
		sb.content_margin_bottom = 6
		_flash_label.add_theme_stylebox_override("normal", sb)
		_flash_label.add_theme_color_override("font_color", Color.WHITE)
		_flash_label.add_theme_font_size_override("font_size", 18)
		_flash_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		root.add_child(_flash_label)
	_flash_label.text = text
	_flash_label.reset_size()
	var vp := get_viewport().get_visible_rect().size
	_flash_label.position = Vector2((vp.x - _flash_label.get_combined_minimum_size().x) * 0.5, 96)
	_flash_label.modulate.a = 1.0
	_flash_label.visible = true
	var tw := create_tween()
	tw.tween_interval(2.4)
	tw.tween_property(_flash_label, "modulate:a", 0.0, 0.6)
