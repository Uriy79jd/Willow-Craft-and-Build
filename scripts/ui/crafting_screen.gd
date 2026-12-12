class_name CraftingScreen
extends ColorRect
## The crafting screen: a recipe book on the left, the crafting grid in the
## middle (2x2 from your pockets, 3x3 at a crafting table) with the result next
## to it, and the things you carry on the right.
##
## Touch: tap something you carry to pick it up, then tap squares to lay it
## down. Tap a filled square to clear it. Tap the result to make it. Or tap a
## recipe in the book and the grid fills itself from your pockets.

signal closed

const SLOT := 78.0
const SMALL := 58.0

var grid_size := 2
var hud: Hud

var _grid: Array = []                 # item ids, &"" = empty
var _grid_buttons: Array[Button] = []
var _held: StringName = &""
var _title := Label.new()
var _board := GridContainer.new()
var _output: Button
var _output_name := Label.new()
var _book := VBoxContainer.new()
var _pockets := GridContainer.new()
var _hint := Label.new()
var _craft_button: Button


## The window itself, so the controller cursor can stay inside it.
var panel: PanelContainer


func _ready() -> void:
	color = Color(0.16, 0.11, 0.07, 0.5)
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	visible = false

	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", hud._box(Color(0.94, 0.88, 0.78, 0.98), 24))
	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(center)
	center.add_child(panel)

	var outer := VBoxContainer.new()
	outer.add_theme_constant_override("separation", 10)
	panel.add_child(outer)

	var head := HBoxContainer.new()
	_title.add_theme_font_size_override("font_size", 30)
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	head.add_child(_title)
	head.add_child(hud._button("Close", close))
	outer.add_child(head)

	var body := HBoxContainer.new()
	body.add_theme_constant_override("separation", 18)
	outer.add_child(body)

	# Recipe book.
	var book_box := VBoxContainer.new()
	book_box.add_child(_heading("Recipes"))
	var book_scroll := ScrollContainer.new()
	book_scroll.custom_minimum_size = Vector2(300, 430)
	book_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_book.add_theme_constant_override("separation", 6)
	_book.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	book_scroll.add_child(_book)
	book_box.add_child(book_scroll)
	body.add_child(book_box)

	# The crafting grid on a wooden board, an arrow and the result.
	var middle := VBoxContainer.new()
	middle.add_theme_constant_override("separation", 12)
	middle.alignment = BoxContainer.ALIGNMENT_CENTER
	var bench := HBoxContainer.new()
	bench.add_theme_constant_override("separation", 16)
	bench.alignment = BoxContainer.ALIGNMENT_CENTER
	var board := PanelContainer.new()
	var wood := hud._box(Color(0.6, 0.42, 0.27), 16)
	wood.border_color = Color(0.42, 0.28, 0.17)
	wood.set_border_width_all(4)
	wood.set_content_margin_all(12)
	board.add_theme_stylebox_override("panel", wood)
	_board.add_theme_constant_override("h_separation", 6)
	_board.add_theme_constant_override("v_separation", 6)
	board.add_child(_board)
	bench.add_child(board)
	var arrow := Label.new()
	arrow.text = "➜"
	arrow.add_theme_font_size_override("font_size", 54)
	arrow.add_theme_color_override("font_color", Color(0.45, 0.32, 0.2))
	bench.add_child(arrow)
	var out_box := VBoxContainer.new()
	out_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_output = _slot(SLOT + 22)
	_output.add_theme_stylebox_override("normal", hud._box(Color(0.98, 0.95, 0.86), 14))
	_output.pressed.connect(_craft)
	out_box.add_child(_output)
	bench.add_child(out_box)
	middle.add_child(bench)
	_output_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_output_name.add_theme_font_size_override("font_size", 22)
	middle.add_child(_output_name)
	var buttons := HBoxContainer.new()
	buttons.alignment = BoxContainer.ALIGNMENT_CENTER
	buttons.add_theme_constant_override("separation", 10)
	_craft_button = hud._button("Craft", _craft)
	_craft_button.add_theme_stylebox_override("normal", hud._box(Hud.LEAF))
	buttons.add_child(_craft_button)
	buttons.add_child(hud._button("Clear", _clear))
	middle.add_child(buttons)
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_hint.custom_minimum_size = Vector2(330, 56)
	_hint.add_theme_font_size_override("font_size", 17)
	_hint.modulate.a = 0.8
	middle.add_child(_hint)
	body.add_child(middle)

	# What you carry.
	var pockets_box := VBoxContainer.new()
	pockets_box.add_child(_heading("Your things"))
	var pockets_scroll := ScrollContainer.new()
	pockets_scroll.custom_minimum_size = Vector2(4 * (SMALL + 6) + 14, 430)
	pockets_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_pockets.columns = 4
	_pockets.add_theme_constant_override("h_separation", 6)
	_pockets.add_theme_constant_override("v_separation", 6)
	pockets_scroll.add_child(_pockets)
	pockets_box.add_child(pockets_scroll)
	body.add_child(pockets_box)

	Game.inventory_changed.connect(func() -> void:
		if visible:
			_refresh())


func _heading(text: String) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", 22)
	l.modulate.a = 0.85
	return l


func _slot(size: float) -> Button:
	var b := hud._slot_button()
	b.custom_minimum_size = Vector2(size, size)
	b.add_theme_constant_override("icon_max_width", int(size - 14))
	b.focus_mode = Control.FOCUS_ALL
	return b


## Opens the screen: 2 = from your pockets, 3 = at a crafting table.
func open(size: int) -> void:
	grid_size = size
	_title.text = "Crafting table" if size == 3 else "Crafting"
	_grid.resize(size * size)
	_grid.fill(&"")
	_held = &""
	for b in _grid_buttons:
		b.queue_free()
	_grid_buttons.clear()
	_board.columns = size
	for i in size * size:
		var b := _slot(SLOT)
		b.add_theme_stylebox_override("normal", hud._box(Color(0.93, 0.85, 0.7), 10))
		b.pressed.connect(_on_square.bind(i))
		_board.add_child(b)
		_grid_buttons.append(b)
	visible = true
	# Fill the screen (it may have changed size since we were made).
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_refresh()


func close() -> void:
	visible = false
	var focused := get_viewport().gui_get_focus_owner()
	if focused != null and is_ancestor_of(focused):
		focused.release_focus()
	closed.emit()


## B / Circle (or X / Square again, or Start) closes, like Minecraft. With a
## controller everything else is done with the stick cursor (PadCursor): the
## left stick moves it and A / Cross picks what's under it.
func _input(event: InputEvent) -> void:
	if not visible or not event.is_pressed() or event.is_echo():
		return
	if not (event is InputEventJoypadButton or event is InputEventJoypadMotion or event is InputEventKey):
		return
	var back := event.is_action_pressed("ui_cancel") or event.is_action_pressed("pause") or event.is_action_pressed("crafting") \
			or event.is_action_pressed("inventory") or (event is InputEventJoypadButton and (event as InputEventJoypadButton).button_index == JOY_BUTTON_B)
	if back:
		close()
		get_viewport().set_input_as_handled()
		return
	if event is InputEventKey:
		var focused := get_viewport().gui_get_focus_owner()
		if focused == null or not is_ancestor_of(focused):
			var first: Control = (_book.get_child(0) as Control) if _book.get_child_count() > 0 else (_grid_buttons[0] if not _grid_buttons.is_empty() else null)
			if first != null:
				first.grab_focus()
			get_viewport().set_input_as_handled()
	elif event is InputEventJoypadButton:
		# Buttons other than A (which the cursor uses) do nothing here, so
		# they never reach the world behind the screen.
		get_viewport().set_input_as_handled()


# ------------------------------------------------------------ actions

func _on_square(i: int) -> void:
	if _held != &"" and _grid[i] != _held and _spare(_held) > 0:
		_grid[i] = _held
	else:
		_grid[i] = &""
	_refresh()


func _pick(item: StringName) -> void:
	_held = &"" if _held == item else item
	_refresh()


func _use_recipe(recipe: Dictionary) -> void:
	if not Recipes.fits(recipe, grid_size):
		return
	_grid = Recipes.layout(recipe, grid_size)
	_held = &""
	_refresh()


func _craft() -> void:
	var recipe := Recipes.match_grid(_grid, grid_size)
	if recipe.is_empty():
		return
	if not Game.craft(recipe):
		_hint.text = "You don't have enough for that yet."
		return
	Sound.play_ui(&"craft")
	# Keep the pattern while you still have enough for another go.
	if not Game.can_craft(recipe):
		_grid.fill(&"")
	_refresh()


func _clear() -> void:
	_grid.fill(&"")
	_held = &""
	_refresh()


## How many of an item you could still lay down.
func _spare(item: StringName) -> int:
	if Game.is_creative():
		return 999
	return Game.count(item) - _grid.count(item)


# ------------------------------------------------------------- drawing

func _refresh() -> void:
	for i in _grid.size():
		var b := _grid_buttons[i]
		b.icon = Items.icon(_grid[i]) if _grid[i] != &"" else null
		var short := Game.count(_grid[i]) < _grid.count(_grid[i]) and not Game.is_creative()
		b.modulate = Color(1, 0.7, 0.7) if _grid[i] != &"" and short else Color.WHITE
	var recipe := Recipes.match_grid(_grid, grid_size)
	var can := Game.can_craft(recipe)
	if recipe.is_empty():
		_output.icon = null
		(_output.get_node("Count") as Label).text = ""
		_output_name.text = " "
	else:
		_output.icon = Items.icon(recipe["makes"])
		(_output.get_node("Count") as Label).text = str(recipe["count"]) if recipe["count"] > 1 else ""
		_output_name.text = Items.display_name(recipe["makes"])
	_output.modulate.a = 1.0 if can else 0.45
	_craft_button.disabled = not can
	if _held != &"":
		_hint.text = "Holding %s. Tap squares to lay it down." % Items.display_name(_held).to_lower()
	elif recipe.is_empty():
		_hint.text = "Pick a recipe, or tap your things and lay them out in the grid."
	elif not can:
		_hint.text = "You need more to make this."
	else:
		_hint.text = "Tap the result or Craft to make it."
	_fill_book()
	_fill_pockets()


func _fill_book() -> void:
	for c in _book.get_children():
		_book.remove_child(c)
		c.queue_free()
	var ready: Array = []
	var later: Array = []
	for r: Dictionary in Recipes.all():
		if not Recipes.fits(r, grid_size):
			continue
		if Game.can_craft(r):
			ready.append(r)
		elif _knows(r):
			later.append(r)
	for r: Dictionary in ready + later:
		_book.add_child(_book_row(r, ready.has(r)))
	if _book.get_child_count() == 0:
		var none := Label.new()
		none.text = "Shake trees for sticks and leaves to get started."
		none.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		none.custom_minimum_size = Vector2(280, 0)
		_book.add_child(none)


## Show a recipe once you've held at least one thing it needs (creative: all).
func _knows(recipe: Dictionary) -> bool:
	if Game.is_creative():
		return true
	for item: StringName in Recipes.needs(recipe):
		if Game.count(item) > 0:
			return true
	return false


func _book_row(recipe: Dictionary, can: bool) -> Button:
	var b := Button.new()
	b.custom_minimum_size = Vector2(284, 58)
	b.focus_mode = Control.FOCUS_ALL
	b.icon = Items.icon(recipe["makes"])
	b.expand_icon = false
	b.add_theme_constant_override("icon_max_width", 44)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	var n: int = recipe["count"]
	b.text = Items.display_name(recipe["makes"]) + (" ×%d" % n if n > 1 else "")
	b.add_theme_font_size_override("font_size", 19)
	b.add_theme_stylebox_override("normal", hud._box(Color(0.83, 0.92, 0.75) if can else Color(1, 0.97, 0.9, 0.7), 12))
	b.modulate.a = 1.0 if can else 0.6
	b.pressed.connect(_use_recipe.bind(recipe))
	return b


func _fill_pockets() -> void:
	for c in _pockets.get_children():
		_pockets.remove_child(c)
		c.queue_free()
	var shown: Array[StringName] = []
	for id: StringName in Items.ordered():
		if Game.is_creative():
			if Items.get_item(id).get("tab") in ["nature"] or id.ends_with("_block"):
				shown.append(id)
		elif Game.count(id) > 0:
			shown.append(id)
	for id in shown:
		var b := _slot(SMALL)
		b.icon = Items.icon(id)
		b.tooltip_text = Items.display_name(id)
		var count := b.get_node("Count") as Label
		count.add_theme_font_size_override("font_size", 15)
		count.text = "" if Game.is_creative() else str(_spare(id))
		if id == _held:
			b.add_theme_stylebox_override("normal", hud._box(Hud.LEAF, 10))
		b.pressed.connect(_pick.bind(id))
		_pockets.add_child(b)
