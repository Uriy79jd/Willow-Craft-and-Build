class_name Hud
extends CanvasLayer
## On-screen interface, laid out like Minecraft on a phone and built in code so
## it's easy to restyle in one place:
## - a 9-slot hotbar along the bottom, with a bag button that opens the
##   inventory grid (tabs for Building, Glass, Home, Nature and Tools, where
##   crafting lives)
## - Jump and Crouch buttons on the right, a camera button and a menu at the top
## - an always-on + crosshair, a break ring, and little messages
## Respects the iPhone's rounded corners, camera cut-out and home bar.

signal jump_changed(pressed: bool)
signal crouch_pressed
signal save_and_quit
## The crouch button going down and up (flying uses it as "hold to go down").
signal crouch_held(down: bool)
## The Place button going down and up (hold it to keep placing).
signal place_changed(down: bool)
signal view_pressed
signal menu_changed(open: bool)
signal respawn_pressed

const CREAM := Color(1.0, 0.96, 0.89, 0.94)
const INK := Color(0.33, 0.24, 0.17)
const LEAF := Color(0.55, 0.76, 0.45, 0.96)
const SLOT := 68.0
const COLUMNS := 9

var touch: TouchControls
## Break progress for the controller crosshair ring (0..1, < 0 hides it).
var break_progress := -1.0:
	set(value):
		break_progress = value
		if _crosshair:
			_crosshair.queue_redraw()

var _root := Control.new()
var _safe := MarginContainer.new()
var _layer := Control.new()
var _hotbar := HBoxContainer.new()
var _slots: Array[Button] = []
var _jump: Button
var _crouch: Button
var _place: HoldButton
var _top: HBoxContainer
var _toast := Label.new()
var _toast_tween: Tween
var _crosshair: Crosshair
var _inventory: Control
var _inventory_panel: Control
var pad_cursor: PadCursor
var _tabs := HBoxContainer.new()
var _grid := GridContainer.new()
var _info := Label.new()
var _inv_hotbar := HBoxContainer.new()
var _inv_title := Label.new()
var _tab := "build"
var _menu: Control
var _mode_button: Button
var crafting: CraftingScreen
## Hearts and little apples above the hotbar (survival only).
var vitals_bar: VitalsBar
var _death: Control
var _death_text: Label
var _fade: ColorRect


func _ready() -> void:
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.theme = make_theme()
	add_child(_root)

	touch = TouchControls.new()
	touch.is_over_ui = is_over_ui
	_root.add_child(touch)

	_safe.set_anchors_preset(Control.PRESET_FULL_RECT)
	_safe.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_safe)
	_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_safe.add_child(_layer)

	_crosshair = Crosshair.new()
	_crosshair.hud = self
	_layer.add_child(_crosshair)
	_crosshair.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	menu_changed.connect(func(open: bool) -> void:
		Game.ui_open = open
		_crosshair.queue_redraw())

	_build_hotbar()
	vitals_bar = VitalsBar.new()
	_layer.add_child(vitals_bar)
	_build_buttons()
	_build_toast()
	_build_inventory()
	_build_menu()
	_build_death()
	_fade = ColorRect.new()
	_fade.color = Color(0.02, 0.03, 0.08, 0.0)
	_fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_fade.z_index = 4
	_root.add_child(_fade)
	_fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	crafting = CraftingScreen.new()
	crafting.hud = self
	_root.add_child(crafting)
	crafting.closed.connect(func() -> void: menu_changed.emit(is_blocking()))
	# Last, so it sees controller presses before the windows do.
	pad_cursor = PadCursor.new()
	pad_cursor.area = _pad_area
	_root.add_child(pad_cursor)

	Game.inventory_changed.connect(_refresh)
	Game.hotbar_changed.connect(_refresh)
	Game.mode_changed.connect(func(_m: Game.Mode) -> void: _refresh())
	Game.toast.connect(show_toast)
	get_viewport().size_changed.connect(_apply_safe_area)
	Input.joy_connection_changed.connect(func(_d: int, _c: bool) -> void:
		_crosshair.queue_redraw()
		_show_touch_buttons())
	_apply_safe_area()
	_refresh()


## Menus with a controller, like Minecraft on console: in the inventory and
## crafting screens the left stick moves a cursor (PadCursor) and A / Cross
## picks what's under it; in the pause menu the D-pad moves between buttons.
## B / Circle goes back,
## LB / RB switch inventory tabs, Y / Triangle closes the inventory, and
## Start / Options closes the pause menu. Handled here, before anything else,
## so menu buttons never reach the world (no jumping while picking).
func _input(event: InputEvent) -> void:
	if not is_blocking() or is_crafting_open():
		return
	if not (event is InputEventJoypadButton or event is InputEventJoypadMotion or event is InputEventKey):
		return
	if not event.is_pressed() or event.is_echo():
		return
	var back := event.is_action_pressed("ui_cancel") or (event is InputEventJoypadButton and (event as InputEventJoypadButton).button_index == JOY_BUTTON_B)
	if is_inventory_open():
		if back or event.is_action_pressed("inventory") or event.is_action_pressed("pause"):
			toggle_inventory()
		elif event.is_action_pressed("crafting"):
			open_crafting(2)
		elif event.is_action_pressed("hotbar_next") or event.is_action_pressed("hotbar_prev"):
			var ids: Array = Items.TABS.map(func(t: Array) -> String: return t[0])
			var step := 1 if event.is_action_pressed("hotbar_next") else -1
			_show_tab(ids[posmod(ids.find(_tab) + step, ids.size())], true)
		elif event is InputEventKey and _ensure_focus(_inventory):
			return # keyboard only; a controller uses the stick cursor
	elif is_menu_open():
		if back or event.is_action_pressed("pause"):
			toggle_menu()
		elif _ensure_focus(_menu):
			return
	get_viewport().set_input_as_handled()


## The window the controller cursor is kept inside: the crafting screen or
## the inventory, whichever is open.
func _pad_area() -> Control:
	if is_crafting_open():
		return crafting.panel
	if is_inventory_open():
		return _inventory_panel
	return null


## Puts the highlight on the first button when a controller is used and
## nothing has it yet. Returns false when it had to (the press is used up).
func _ensure_focus(panel: Control) -> bool:
	var focused := get_viewport().gui_get_focus_owner()
	if focused != null and panel.is_ancestor_of(focused):
		return true
	var first := _first_focusable(panel)
	if first != null:
		first.grab_focus()
	return false


func _first_focusable(node: Node) -> Control:
	for child in node.get_children():
		if child is Control and (child as Control).is_visible_in_tree() and (child as Control).focus_mode == Control.FOCUS_ALL:
			return child
		var found := _first_focusable(child)
		if found != null:
			return found
	return null


func _unhandled_input(event: InputEvent) -> void:
	if is_blocking():
		return
	if event.is_action_pressed("inventory"):
		toggle_inventory()
	elif event.is_action_pressed("crafting"):
		open_crafting(2)
	elif event.is_action_pressed("pause"):
		toggle_menu()
	else:
		return
	get_viewport().set_input_as_handled()


func show_toast(text: String) -> void:
	_toast.text = text
	if _toast_tween:
		_toast_tween.kill()
	_toast_tween = create_tween()
	_toast.modulate.a = 1.0
	_toast_tween.tween_interval(2.2)
	_toast_tween.tween_property(_toast, "modulate:a", 0.0, 0.6)


func is_inventory_open() -> bool:
	return _inventory.visible


func is_menu_open() -> bool:
	return _menu.visible


func is_crafting_open() -> bool:
	return crafting != null and crafting.visible


## Opens crafting: 2 = the small grid from your pockets, 3 = at a crafting table.
func open_crafting(size: int) -> void:
	if is_menu_open():
		return
	if is_inventory_open():
		_inventory.visible = false
	touch.release_all()
	crafting.open(size)
	menu_changed.emit(true)


## True while a panel covers the world (the game stops taking world input).
func is_blocking() -> bool:
	return is_inventory_open() or is_menu_open() or is_crafting_open() or is_dead_screen()


func is_dead_screen() -> bool:
	return _death != null and _death.visible


## Fades the screen to dark (or back), for falling asleep and waking up.
func fade(alpha: float, seconds: float) -> Tween:
	var t := create_tween()
	t.tween_property(_fade, "color:a", alpha, seconds)
	return t


## Keeps the hearts and apples sitting just above the hotbar.
func _process(_delta: float) -> void:
	if vitals_bar == null or _hotbar.get_child_count() == 0:
		return
	var bar := _hotbar.get_child(0) as Control
	vitals_bar.visible = not Game.is_creative() and not is_dead_screen()
	vitals_bar.size = Vector2(bar.size.x, VitalsBar.HEIGHT)
	vitals_bar.position = _hotbar.position + bar.position - Vector2(0, VitalsBar.HEIGHT + 4)


# ------------------------------------------------------------------- death

func _build_death() -> void:
	_death = _overlay()
	_death.color = Color(0.45, 0.08, 0.06, 0.5)
	_death.z_index = 6
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 16)
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	_centered(_death, box)
	var title := Label.new()
	title.text = "You died!"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 64)
	title.add_theme_color_override("font_color", Color(1, 0.97, 0.92))
	title.add_theme_color_override("font_outline_color", Color(0.3, 0.08, 0.06, 0.9))
	title.add_theme_constant_override("outline_size", 12)
	box.add_child(title)
	_death_text = Label.new()
	_death_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_death_text.add_theme_font_size_override("font_size", 24)
	_death_text.add_theme_color_override("font_color", Color(1, 0.94, 0.88))
	_death_text.add_theme_color_override("font_outline_color", Color(0.3, 0.08, 0.06, 0.8))
	_death_text.add_theme_constant_override("outline_size", 6)
	box.add_child(_death_text)
	var again := _button("Respawn", respawn)
	again.focus_mode = Control.FOCUS_ALL
	again.custom_minimum_size = Vector2(360, 64)
	box.add_child(again)
	var quit := _button("Save and quit to title", func() -> void:
		_death.visible = false
		save_and_quit.emit())
	quit.focus_mode = Control.FOCUS_ALL
	quit.custom_minimum_size = Vector2(360, 64)
	box.add_child(quit)


## Closes the "You died!" screen and brings you back.
func respawn() -> void:
	_death.visible = false
	_drop_focus()
	menu_changed.emit(is_blocking())
	respawn_pressed.emit()


## Shows the "You died!" screen with what happened.
func show_death(reason: String) -> void:
	if is_menu_open():
		toggle_menu()
	if is_inventory_open():
		toggle_inventory()
	if is_crafting_open():
		crafting.close()
	touch.release_all()
	_place.release()
	_death_text.text = reason
	_death.visible = true
	_death.modulate.a = 0.0
	create_tween().tween_property(_death, "modulate:a", 1.0, 0.6)
	menu_changed.emit(true)
	if Controls.has_controller():
		(_death.get_child(0).get_child(0).get_child(2) as Control).grab_focus.call_deferred()


func is_over_ui(pos: Vector2) -> bool:
	if is_blocking():
		return true
	for c: Control in [_hotbar, _jump, _crouch, _place, _top]:
		if c.is_visible_in_tree() and c.get_global_rect().grow(6).has_point(pos):
			return true
	return false


# ------------------------------------------------------------------ hotbar

func _build_hotbar() -> void:
	# One connected bar of nine slots in a wood frame, with the "•••" button
	# for the inventory at its right end, like Minecraft on phones.
	_hotbar.add_theme_constant_override("separation", 8)
	_layer.add_child(_hotbar)
	var bar := PanelContainer.new()
	var frame := StyleBoxFlat.new()
	frame.bg_color = Color(WOOD, 0.78)
	frame.set_corner_radius_all(10)
	frame.set_content_margin_all(4)
	frame.border_color = Color(WOOD, 0.95)
	frame.set_border_width_all(2)
	bar.add_theme_stylebox_override("panel", frame)
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 3)
	bar.add_child(row)
	_hotbar.add_child(bar)
	for i in Game.HOTBAR_SIZE:
		var slot := _slot_button()
		slot.add_theme_stylebox_override("normal", slot_box(false, Color(0.93, 0.87, 0.77, 0.9)))
		slot.pressed.connect(func() -> void:
			Sound.play_ui(&"ui_click", -4.0)
			Game.select_slot(i))
		row.add_child(slot)
		_slots.append(slot)
	var bag := _slot_button()
	bag.icon = null
	bag.text = "•••"
	bag.tooltip_text = "Inventory"
	bag.add_theme_stylebox_override("normal", button_box(Color(1.0, 0.96, 0.88)))
	bag.add_theme_stylebox_override("pressed", button_box(LEAF, true))
	bag.pressed.connect(toggle_inventory)
	_hotbar.add_child(bag)
	_hotbar.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE)


func _slot_button() -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(SLOT, SLOT)
	b.expand_icon = true
	b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.focus_mode = Control.FOCUS_NONE
	b.add_theme_stylebox_override("normal", slot_box())
	b.add_theme_stylebox_override("hover", slot_box(false, SLOT_BG.lightened(0.18)))
	b.add_theme_stylebox_override("pressed", slot_box(true))
	b.add_theme_stylebox_override("hover_pressed", slot_box(true))
	b.add_theme_constant_override("icon_max_width", int(SLOT - 16))
	var count := Label.new()
	count.name = "Count"
	# White numbers with a dark edge, bottom right, like Minecraft's.
	count.add_theme_font_size_override("font_size", 18)
	count.add_theme_color_override("font_color", Color(1, 1, 0.97))
	count.add_theme_color_override("font_outline_color", Color(WOOD, 0.95))
	count.add_theme_constant_override("outline_size", 6)
	count.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	count.offset_left = -40
	count.offset_top = -24
	count.offset_right = -6
	count.offset_bottom = -2
	count.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	count.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(count)
	return b


func _show_item(b: Button, item: StringName) -> void:
	b.icon = Items.icon(item) if item != &"" else null
	var count := b.get_node("Count") as Label
	count.text = ""
	if item != &"" and not Game.is_creative():
		count.text = str(Game.count(item))


# ------------------------------------------------------------------ buttons

func _build_buttons() -> void:
	_jump = _round_button("Jump", 112)
	_jump.button_down.connect(func() -> void: jump_changed.emit(true))
	_jump.button_up.connect(func() -> void: jump_changed.emit(false))
	_layer.add_child(_jump)
	_jump.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_jump.offset_left = -112
	_jump.offset_top = -112 - 96
	_jump.offset_bottom = -96

	_crouch = _round_button("Crouch", 84)
	_crouch.toggle_mode = true
	_crouch.button_down.connect(func() -> void: crouch_held.emit(true))
	_crouch.button_up.connect(func() -> void: crouch_held.emit(false))
	_layer.add_child(_crouch)
	_crouch.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_crouch.offset_left = -112 - 100
	_crouch.offset_right = -112 - 16
	_crouch.offset_top = -84 - 96
	_crouch.offset_bottom = -96

	# Place: like Bedrock's split controls, a button you can hold to keep
	# placing (one block every 4 ticks wherever the + points). Tapping the
	# screen still places one block, and holding the screen still breaks.
	_place = HoldButton.new()
	_style_round(_place, "Place", 96)
	_place.held.connect(func(down: bool) -> void: place_changed.emit(down))
	_layer.add_child(_place)
	_place.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_place.offset_left = -104
	_place.offset_right = -8
	_place.offset_top = -112 - 96 - 22 - 96
	_place.offset_bottom = -112 - 96 - 22

	_top = HBoxContainer.new()
	_top.add_theme_constant_override("separation", 10)
	_layer.add_child(_top)
	_top.add_child(_button("Camera", func() -> void: view_pressed.emit()))
	_top.add_child(_button("Menu", toggle_menu))
	_top.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE)


func set_crouching(on: bool) -> void:
	_crouch.set_pressed_no_signal(on)


func _round_button(text: String, size: float) -> Button:
	var b := Button.new()
	_style_round(b, text, size)
	return b


func _style_round(b: Button, text: String, size: float) -> void:
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(size, size)
	b.add_theme_font_size_override("font_size", 19 if size < 100 else 22)
	var style := _box(Color(CREAM, 0.7), int(size / 2))
	b.add_theme_stylebox_override("normal", style)
	b.add_theme_stylebox_override("hover", style)
	b.add_theme_stylebox_override("pressed", _box(LEAF, int(size / 2)))
	b.add_theme_stylebox_override("hover_pressed", _box(LEAF, int(size / 2)))


func _button(text: String, on_press: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(120, 54)
	b.pressed.connect(func() -> void: Sound.play_ui(&"ui_click"))
	if on_press.is_valid():
		b.pressed.connect(on_press)
	return b


func _build_toast() -> void:
	_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_toast.add_theme_font_size_override("font_size", 26)
	_toast.add_theme_color_override("font_color", Color(1, 0.98, 0.93))
	_toast.add_theme_color_override("font_outline_color", Color(0.3, 0.2, 0.12, 0.85))
	_toast.add_theme_constant_override("outline_size", 8)
	_toast.modulate.a = 0.0
	_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(_toast)
	_toast.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_toast.offset_top = 70
	_toast.offset_left = -420
	_toast.offset_right = 420


# --------------------------------------------------------------- inventory

func _build_inventory() -> void:
	_inventory = _overlay()
	var panel := PanelContainer.new()
	_inventory_panel = panel
	panel.add_theme_stylebox_override("panel", window_box())
	_centered(_inventory, panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 8)
	panel.add_child(box)

	# Title on the left and the crafting / close buttons on the right, then
	# the tabs, like Minecraft's creative inventory.
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 8)
	_inv_title.add_theme_font_size_override("font_size", 26)
	_inv_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(_inv_title)
	head.add_child(_button("Crafting", func() -> void: open_crafting(2)))
	head.add_child(_button("Close", toggle_inventory))
	box.add_child(head)
	_tabs.add_theme_constant_override("separation", 4)
	for tab: Array in Items.TABS:
		var t := _button(tab[1], func() -> void: _show_tab(tab[0]))
		t.toggle_mode = true
		t.custom_minimum_size = Vector2(124, 50)
		t.add_theme_stylebox_override("normal", tab_box(false))
		t.add_theme_stylebox_override("hover", tab_box(false))
		t.add_theme_stylebox_override("pressed", tab_box(true))
		t.add_theme_stylebox_override("hover_pressed", tab_box(true))
		t.set_meta(&"tab", tab[0])
		_tabs.add_child(t)
	box.add_child(_tabs)

	var scroll := ScrollContainer.new()
	scroll.custom_minimum_size = Vector2(COLUMNS * (SLOT + 4) + 14, (SLOT + 4) * 3 + 4)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_grid.columns = COLUMNS
	_grid.add_theme_constant_override("h_separation", 4)
	_grid.add_theme_constant_override("v_separation", 4)
	scroll.add_child(_grid)
	box.add_child(scroll)

	_info.custom_minimum_size = Vector2(0, 30)
	_info.add_theme_font_size_override("font_size", 20)
	box.add_child(_info)

	var hint := Label.new()
	hint.text = "Tap a thing to put it in your hotbar (the next free slot). Controller: move the cursor with the left stick, A picks, LB / RB change tabs, B closes."
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint.add_theme_font_size_override("font_size", 17)
	hint.modulate.a = 0.75
	box.add_child(hint)
	_inv_hotbar.add_theme_constant_override("separation", 4)
	_inv_hotbar.alignment = BoxContainer.ALIGNMENT_BEGIN
	var gap := Control.new()
	gap.custom_minimum_size.y = 4
	box.add_child(gap)
	for i in Game.HOTBAR_SIZE:
		var slot := _slot_button()
		slot.toggle_mode = true
		slot.focus_mode = Control.FOCUS_ALL
		slot.pressed.connect(func() -> void:
			Sound.play_ui(&"ui_click", -4.0)
			Game.select_slot(i))
		_inv_hotbar.add_child(slot)
	box.add_child(_inv_hotbar)


func toggle_inventory(tab := "") -> void:
	if is_menu_open():
		return
	_inventory.visible = not _inventory.visible
	if _inventory.visible:
		touch.release_all()
		_show_tab(tab if tab != "" else _tab)
	else:
		_drop_focus()
	menu_changed.emit(is_blocking())


func _show_tab(tab: String, keep_focus := false) -> void:
	_tab = tab
	for t: Button in _tabs.get_children():
		t.set_pressed_no_signal(t.get_meta(&"tab") == tab)
	for child in _grid.get_children():
		_grid.remove_child(child)
		child.queue_free()
	var first: Control = null
	for id: StringName in Items.ordered():
		var info := Items.get_item(id)
		if info["tab"] != tab:
			continue
		# Survival shows what you carry; creative shows everything.
		if not Game.is_creative() and Game.count(id) <= 0:
			continue
		var cell := _slot_button()
		cell.focus_mode = Control.FOCUS_ALL
		cell.set_meta("item", id)
		_show_item(cell, id)
		cell.tooltip_text = info["name"]
		cell.pressed.connect(func() -> void:
			var slot := Game.pick_into_hotbar(id)
			_info.text = "%s  → slot %d" % [info["name"], slot + 1])
		cell.focus_entered.connect(func() -> void: _info.text = _describe(id))
		cell.mouse_entered.connect(func() -> void: _info.text = _describe(id))
		_grid.add_child(cell)
		if first == null:
			first = cell
	var filled := _grid.get_child_count()
	if filled == 0:
		_info.text = "Nothing here yet. Shake trees, dig, and make things at the crafting grid."
	else:
		_info.text = ""
	# Fill out the rows with empty slots, so it's always a full grid like
	# Minecraft's (three rows at least).
	var total := maxi(COLUMNS * 3, ceili(float(filled) / COLUMNS) * COLUMNS)
	for i in total - filled:
		var empty := Panel.new()
		empty.custom_minimum_size = Vector2(SLOT, SLOT)
		empty.add_theme_stylebox_override("panel", slot_box())
		empty.mouse_filter = Control.MOUSE_FILTER_PASS
		_grid.add_child(empty)
	_inv_title.text = "Creative inventory" if Game.is_creative() else "Inventory"
	if first != null and keep_focus and not Controls.has_controller():
		first.grab_focus.call_deferred()


func _describe(id: StringName) -> String:
	var name: String = Items.display_name(id)
	if Game.is_creative():
		return name
	return "%s (%d)" % [name, Game.count(id)]


# -------------------------------------------------------------------- menu

func _build_menu() -> void:
	_menu = _overlay()
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", window_box())
	_centered(_menu, panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 12)
	panel.add_child(box)
	var title := Label.new()
	title.text = "Game menu"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 30)
	box.add_child(title)
	var resume := _button("Back to the world", toggle_menu)
	resume.focus_mode = Control.FOCUS_ALL
	box.add_child(resume)
	_mode_button = _button("", Game.toggle_mode)
	_mode_button.focus_mode = Control.FOCUS_ALL
	box.add_child(_mode_button)
	var camera := _button("Switch camera", func() -> void: view_pressed.emit())
	camera.focus_mode = Control.FOCUS_ALL
	box.add_child(camera)
	var aim := _button("", Callable())
	aim.focus_mode = Control.FOCUS_ALL
	var aim_text := func() -> void:
		aim.text = "Taps use the crosshair" if Game.tap_at_crosshair else "Taps use where you tap"
	aim.pressed.connect(func() -> void:
		Game.tap_at_crosshair = not Game.tap_at_crosshair
		touch.ring_at_center = Game.tap_at_crosshair
		aim_text.call())
	aim_text.call()
	box.add_child(aim)
	box.add_child(TitleScreen.character_row())
	box.add_child(TitleScreen.sensitivity_row())
	box.add_child(TitleScreen.render_distance_row())
	var quit := _button("Save and quit to title", func() -> void:
		toggle_menu()
		save_and_quit.emit())
	quit.focus_mode = Control.FOCUS_ALL
	box.add_child(quit)
	var help := Label.new()
	help.text = "Controller (same buttons as Minecraft): left stick move, right stick look,\nA / Cross jump, RT / R2 break, LT / L2 place or use, LB / RB hotbar,\nY / Triangle inventory, X / Square crafting, B / Circle drop (and back in menus),\nL3 sprint, R3 sneak, D-pad up camera, Start / Options pause."
	help.add_theme_font_size_override("font_size", 16)
	help.modulate.a = 0.8
	box.add_child(help)


func toggle_menu() -> void:
	if is_inventory_open():
		return
	_menu.visible = not _menu.visible
	if _menu.visible:
		touch.release_all()
		if Controls.has_controller():
			(_menu.get_child(0).get_child(0).get_child(0).get_child(1) as Control).grab_focus.call_deferred()
	else:
		_drop_focus()
	menu_changed.emit(is_blocking())


func _drop_focus() -> void:
	var focused := get_viewport().gui_get_focus_owner()
	if focused != null:
		focused.release_focus()


func _overlay() -> Control:
	var o := ColorRect.new()
	# Above the hotbar (whose chosen slot is raised over its neighbours).
	o.z_index = 5
	o.color = Color(0.16, 0.11, 0.07, 0.45)
	o.visible = false
	o.mouse_filter = Control.MOUSE_FILTER_STOP
	_root.add_child(o)
	o.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return o


## Puts a panel in the middle of an overlay, whatever the screen size.
func _centered(overlay: Control, panel: Control) -> void:
	var center := CenterContainer.new()
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	overlay.add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.add_child(panel)


# ------------------------------------------------------------------- state

func _refresh() -> void:
	for i in Game.HOTBAR_SIZE:
		_show_item(_slots[i], Game.hotbar[i])
		_slots[i].add_theme_stylebox_override("normal", slot_box(true) if i == Game.selected_slot else slot_box(false, Color(0.93, 0.87, 0.77, 0.9)))
		# The chosen slot's frame sits on top of its neighbours.
		_slots[i].z_index = 1 if i == Game.selected_slot else 0
		var inv_slot := _inv_hotbar.get_child(i) as Button
		_show_item(inv_slot, Game.hotbar[i])
		inv_slot.set_pressed_no_signal(i == Game.selected_slot)
	_mode_button.text = "Game mode: Creative (switch)" if Game.is_creative() else "Game mode: Survival (switch)"
	_show_touch_buttons()
	if is_inventory_open():
		_show_tab(_tab)


## The on-screen Jump and Crouch buttons only show without a controller; with
## one plugged in or paired, its own buttons do the jumping and crouching.
func _show_touch_buttons() -> void:
	var touch := not Controls.has_controller()
	_jump.visible = touch
	_crouch.visible = touch
	_place.visible = touch
	if not touch:
		_place.release()
		# Let go of anything a thumb was holding when the controller arrived.
		if _jump.button_pressed:
			jump_changed.emit(false)
		_jump.set_pressed_no_signal(false)


func _apply_safe_area() -> void:
	var margin := Vector4(20, 14, 20, 12) # left, top, right, bottom
	if OS.has_feature("mobile"):
		var safe := DisplayServer.get_display_safe_area()
		var window := Vector2(DisplayServer.window_get_size())
		var view := get_viewport().get_visible_rect().size
		if window.x > 0:
			var k := view.x / window.x
			margin += Vector4(safe.position.x * k, safe.position.y * k, (window.x - safe.end.x) * k, (window.y - safe.end.y) * k)
	_safe.add_theme_constant_override("margin_left", int(margin.x))
	if touch != null:
		touch.safe_left = margin.x
	_safe.add_theme_constant_override("margin_top", int(margin.y))
	_safe.add_theme_constant_override("margin_right", int(margin.z))
	_safe.add_theme_constant_override("margin_bottom", int(margin.w))


static func make_theme() -> Theme:
	var theme := Theme.new()
	theme.default_font_size = 21
	for type in ["Button"]:
		theme.set_stylebox("normal", type, button_box(Color(1.0, 0.96, 0.88)))
		theme.set_stylebox("hover", type, button_box(Color(1.0, 0.99, 0.95)))
		theme.set_stylebox("pressed", type, button_box(LEAF, true))
		theme.set_stylebox("hover_pressed", type, button_box(LEAF, true))
		theme.set_stylebox("disabled", type, button_box(Color(0.9, 0.86, 0.8, 0.8)))
		var focus := button_box(Color(0, 0, 0, 0))
		focus.border_color = Color(1, 1, 1, 0.95)
		focus.draw_center = false
		theme.set_stylebox("focus", type, focus)
		for c in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
			theme.set_color(c, type, INK)
		theme.set_color("font_disabled_color", type, Color(INK, 0.5))
	theme.set_stylebox("panel", "PanelContainer", window_box())
	theme.set_color("font_color", "Label", INK)
	# Sliders: a sunken wood track that fills green, with a round cream knob.
	var track := StyleBoxFlat.new()
	track.bg_color = Color(WOOD, 0.35)
	track.set_corner_radius_all(6)
	track.content_margin_top = 5
	track.content_margin_bottom = 5
	track.border_color = Color(WOOD, 0.6)
	track.border_width_top = 2
	var fill := track.duplicate() as StyleBoxFlat
	fill.bg_color = LEAF
	theme.set_stylebox("slider", "HSlider", track)
	theme.set_stylebox("grabber_area", "HSlider", fill)
	theme.set_stylebox("grabber_area_highlight", "HSlider", fill)
	var knob := _knob_texture(34)
	theme.set_icon("grabber", "HSlider", knob)
	theme.set_icon("grabber_highlight", "HSlider", knob)
	return theme


static func _knob_texture(size: int) -> Texture2D:
	var img := Image.create(size, size, false, Image.FORMAT_RGBA8)
	var c := Vector2(size, size) * 0.5
	for y in size:
		for x in size:
			var d := Vector2(x + 0.5, y + 0.5).distance_to(c)
			var r := size * 0.5 - 1.0
			var col := Color(0, 0, 0, 0)
			if d <= r:
				col = WOOD if d > r - 3.0 else Color(1.0, 0.97, 0.9)
				col.a = clampf(r - d + 0.5, 0.0, 1.0)
			img.set_pixel(x, y, col)
	return ImageTexture.create_from_image(img)


# Minecraft-shaped, Willow-coloured pieces: chunky raised buttons with a
# thick bottom edge, windows with a dark wood outline and a drop shadow, and
# slots sunk into the panel (dark inner edge on top and left).
const WOOD := Color(0.36, 0.25, 0.17)
const PANEL := Color(0.97, 0.92, 0.83, 0.99)
const SLOT_BG := Color(0.84, 0.75, 0.62)
const SLOT_EDGE := Color(0.55, 0.42, 0.31)


static func window_box() -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = PANEL
	s.set_corner_radius_all(12)
	s.border_color = WOOD
	s.set_border_width_all(4)
	s.content_margin_left = 18
	s.content_margin_right = 18
	s.content_margin_top = 14
	s.content_margin_bottom = 16
	s.shadow_color = Color(0.16, 0.1, 0.05, 0.4)
	s.shadow_size = 2
	s.shadow_offset = Vector2(0, 7)
	return s


## A chunky button: down = pushed in (thin bottom edge, sits lower).
static func button_box(color: Color, down := false) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(9)
	s.border_color = Color(WOOD, 0.92)
	s.set_border_width_all(3)
	s.border_width_bottom = 3 if down else 7
	s.border_width_top = 6 if down else 3
	s.content_margin_left = 14
	s.content_margin_right = 14
	s.content_margin_top = 6
	s.content_margin_bottom = 6
	return s


## A slot sunk into the panel, or the chosen one with a bright frame that
## stands out past its neighbours, like Minecraft's hotbar.
static func slot_box(chosen := false, bg := SLOT_BG) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.set_corner_radius_all(7)
	if chosen:
		s.bg_color = Color(1.0, 0.97, 0.88)
		s.border_color = Color(1.0, 1.0, 0.98)
		s.set_border_width_all(5)
		s.set_expand_margin_all(3)
		s.shadow_color = Color(WOOD, 0.9)
		s.shadow_size = 3
	else:
		s.bg_color = bg
		s.border_color = SLOT_EDGE
		s.border_width_top = 4
		s.border_width_left = 4
		s.border_width_right = 1
		s.border_width_bottom = 1
	s.content_margin_left = 6
	s.content_margin_right = 6
	s.content_margin_top = 6
	s.content_margin_bottom = 6
	return s


## A tab on top of a window: the open one is the window's own colour.
static func tab_box(open: bool) -> StyleBoxFlat:
	var s := button_box(PANEL if open else Color(0.86, 0.79, 0.68), open)
	s.border_width_bottom = 0 if open else 3
	s.corner_radius_bottom_left = 0
	s.corner_radius_bottom_right = 0
	return s


static func _box(color: Color, radius := 18) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = color
	s.set_corner_radius_all(radius)
	s.content_margin_left = 12
	s.content_margin_right = 12
	s.content_margin_top = 6
	s.content_margin_bottom = 6
	s.border_color = Color(INK, 0.18)
	s.set_border_width_all(2)
	s.shadow_color = Color(0.2, 0.12, 0.05, 0.18)
	s.shadow_size = 4
	s.shadow_offset = Vector2(0, 2)
	return s


## A small crosshair in the middle of the screen, with a ring that fills while
## breaking. Shown when a controller is connected, like Minecraft on console.
class Crosshair extends Control:
	var hud: Hud

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		if hud.is_blocking():
			return
		var c := size * 0.5
		var cream := Color(1, 0.98, 0.93, 0.9)
		var ink := Color(0.25, 0.18, 0.12, 0.6)
		draw_line(c - Vector2(11, 0), c + Vector2(11, 0), ink, 5.0)
		draw_line(c - Vector2(0, 11), c + Vector2(0, 11), ink, 5.0)
		draw_line(c - Vector2(10, 0), c + Vector2(10, 0), cream, 2.5)
		draw_line(c - Vector2(0, 10), c + Vector2(0, 10), cream, 2.5)
		if hud.break_progress >= 0.0:
			draw_arc(c, 24.0, 0, TAU, 40, ink, 6.0, true)
			draw_arc(c, 24.0, -PI / 2, -PI / 2 + TAU * clampf(hud.break_progress, 0.0, 1.0), 40, cream, 4.0, true)


## A round button any finger can hold, even while another thumb is on the
## move stick (plain buttons only follow the first finger on the screen).
class HoldButton extends Button:
	signal held(down: bool)
	var _finger := -1

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		toggle_mode = true # shows the pressed look while held
		toggle_mode = true # shows the pressed look while held

	func _input(event: InputEvent) -> void:
		if not is_visible_in_tree():
			return
		if event is InputEventScreenTouch:
			var t := event as InputEventScreenTouch
			if t.pressed and _finger == -1 and get_global_rect().has_point(t.position):
				_finger = t.index
				set_pressed_no_signal(true)
				held.emit(true)
			elif not t.pressed and t.index == _finger:
				release()

	func release() -> void:
		if _finger == -1:
			return
		_finger = -1
		set_pressed_no_signal(false)
		held.emit(false)


## Ten hearts on the left and ten little apples on the right, above the
## hotbar, like Minecraft's health and hunger bars, drawn in Willow's own
## soft style. Each holds 2 points, so halves show. The hearts flash white
## when you're hurt and jiggle when you're low; the apples jiggle when you're
## running out of food.
class VitalsBar extends Control:
	const HEIGHT := 30.0
	const ICON := 25.0
	const GAP := 1.5
	var health := 20.0
	var food := 20
	var saturation := 5.0
	var _flash := 0.0
	var _last_health := 20.0
	var _clock := 0.0
	var _jiggle := 0.0
	var _heart: PackedVector2Array
	var _apple: PackedVector2Array

	func _ready() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		_heart = _make_heart()
		_apple = _make_apple()

	func set_values(new_health: float, new_food: int, new_saturation: float) -> void:
		if new_health < _last_health:
			_flash = 0.5
		_last_health = new_health
		health = new_health
		food = new_food
		saturation = new_saturation
		queue_redraw()

	func _process(delta: float) -> void:
		_flash = maxf(0.0, _flash - delta)
		_clock += delta
		_jiggle += delta
		if _flash > 0.0 or health <= 4.0 or (saturation <= 0.0 and food <= 6):
			queue_redraw()

	func _draw() -> void:
		var step := ICON + GAP
		var y := HEIGHT * 0.5
		var tick := int(_clock * 20.0)
		var white := _flash > 0.0 and int(_flash * 10.0) % 2 == 0
		var seed_shake := RandomNumberGenerator.new()
		seed_shake.seed = tick
		for i in 10:
			var c := Vector2(ICON * 0.5 + i * step, y)
			if health <= 4.0:
				c.y += seed_shake.randi_range(-1, 1) * 2.0
			var fill := clampf(health - i * 2.0, 0.0, 2.0)
			_draw_icon(_heart, c, fill, Color(0.93, 0.27, 0.33), Color(0.55, 0.1, 0.16), white)
		for i in 10:
			var c := Vector2(size.x - ICON * 0.5 - i * step, y)
			if saturation <= 0.0 and food <= 6 and (tick + i) % 7 == 0:
				c.y += seed_shake.randi_range(-1, 1) * 2.0
			var fill := clampf(float(food) - i * 2.0, 0.0, 2.0)
			_draw_icon(_apple, c, fill, Color(0.95, 0.42, 0.26), Color(0.5, 0.18, 0.1), false, true, true)

	## One icon: a dark outline, a soft empty shape, then the filled part
	## (whole, or the half that's left; apples empty from the right side, like
	## Minecraft's bar which drains toward the middle).
	func _draw_icon(shape: PackedVector2Array, c: Vector2, fill: float, colour: Color, edge: Color,
			white: bool, apple := false, from_right := false) -> void:
		var scale := ICON * 0.5
		var pts := PackedVector2Array()
		for p in shape:
			pts.append(c + p * scale)
		var outline := pts.duplicate()
		outline.append(pts[0])
		draw_colored_polygon(pts, Color(0.2, 0.12, 0.1, 0.45))
		draw_polyline(outline, Color(0.2, 0.1, 0.08, 0.85) if not white else Color(1, 1, 1), 3.0, true)
		if fill > 0.0:
			var part := pts
			if fill < 2.0:
				var half: PackedVector2Array
				if from_right:
					half = PackedVector2Array([c + Vector2(0, -scale * 2), c + Vector2(scale * 2, -scale * 2), c + Vector2(scale * 2, scale * 2), c + Vector2(0, scale * 2)])
				else:
					half = PackedVector2Array([c + Vector2(-scale * 2, -scale * 2), c + Vector2(0, -scale * 2), c + Vector2(0, scale * 2), c + Vector2(-scale * 2, scale * 2)])
				var cut := Geometry2D.intersect_polygons(pts, half)
				part = cut[0] if not cut.is_empty() else PackedVector2Array()
			if part.size() >= 3:
				draw_colored_polygon(part, Color(1, 1, 1) if white else colour)
				# A soft shine at the top left.
				if fill >= 2.0:
					draw_circle(c + Vector2(-scale * 0.38, -scale * 0.3), scale * 0.2, Color(1, 1, 1, 0.55))
		if apple:
			# Stem and leaf.
			draw_line(c + Vector2(0, -scale * 0.55), c + Vector2(scale * 0.12, -scale * 1.0), Color(0.36, 0.22, 0.12), 2.5, true)
			var leaf := PackedVector2Array()
			for k in 10:
				var t := float(k) / 9.0 * TAU
				leaf.append(c + Vector2(scale * 0.42, -scale * 0.88) + Vector2(cos(t) * scale * 0.3, sin(t) * scale * 0.14).rotated(-0.5))
			draw_colored_polygon(leaf, Color(0.45, 0.72, 0.36) if fill > 0.0 else Color(0.35, 0.45, 0.3, 0.6))

	static func _make_heart() -> PackedVector2Array:
		var pts := PackedVector2Array()
		for k in 40:
			var t := float(k) / 40.0 * TAU
			var x := 16.0 * pow(sin(t), 3)
			var y := -(13.0 * cos(t) - 5.0 * cos(2 * t) - 2.0 * cos(3 * t) - cos(4 * t))
			pts.append(Vector2(x, y + 2.0) / 17.0)
		return pts

	static func _make_apple() -> PackedVector2Array:
		var pts := PackedVector2Array()
		for k in 40:
			var t := float(k) / 40.0 * TAU
			# A round apple, a little wider at the top with a dip for the stem.
			var r := 0.86 - 0.12 * pow(maxf(0.0, -sin(t)), 8.0)
			var p := Vector2(cos(t) * r * (1.0 + 0.06 * -sin(t)), sin(t) * r * 0.92 + 0.08)
			pts.append(p)
		return pts
