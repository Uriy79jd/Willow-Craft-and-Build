class_name PadCursor
extends Control
## The controller cursor for the inventory and crafting screens, like
## Minecraft on a console: the left stick glides a pointer around (slower over
## slots so it's easy to stop on one), A / Cross clicks what's under it, and
## the right stick scrolls a list. The pointer stays inside the open window.
## With a controller, this is the only way to pick things in those screens.

## Returns the window the cursor is kept inside, or null when none is open.
var area: Callable

const SPEED_SLOW := 260.0   # px per second at a light push
const SPEED_FAST := 1150.0  # at a full push
const OVER_BUTTON := 0.5    # how much it slows over something you can press
const DEADZONE := 0.18
const RADIUS := 15.0

var _pos := Vector2.ZERO
var _active_panel: Control = null
var _pressing := false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	z_index = 100
	visible = false


func is_active() -> bool:
	return visible


func _panel() -> Control:
	if not area.is_valid() or not Controls.has_controller():
		return null
	var p: Control = area.call()
	return p if p != null and p.is_visible_in_tree() else null


func _process(delta: float) -> void:
	var panel := _panel()
	if panel != _active_panel:
		_active_panel = panel
		if panel != null:
			# Start in the middle of the window that just opened.
			_pos = panel.get_global_rect().get_center()
			get_viewport().gui_release_focus()
			_send_motion(Vector2.ZERO)
	visible = panel != null
	if panel == null:
		return
	var stick := Vector2(Input.get_joy_axis(_pad(), JOY_AXIS_LEFT_X), Input.get_joy_axis(_pad(), JOY_AXIS_LEFT_Y))
	# The D-pad nudges it too.
	stick += Vector2(
		float(Input.is_joy_button_pressed(_pad(), JOY_BUTTON_DPAD_RIGHT)) - float(Input.is_joy_button_pressed(_pad(), JOY_BUTTON_DPAD_LEFT)),
		float(Input.is_joy_button_pressed(_pad(), JOY_BUTTON_DPAD_DOWN)) - float(Input.is_joy_button_pressed(_pad(), JOY_BUTTON_DPAD_UP))) * 0.45
	var strength := stick.length()
	if strength > DEADZONE:
		var amount := clampf((strength - DEADZONE) / (1.0 - DEADZONE), 0.0, 1.0)
		var speed := lerpf(SPEED_SLOW, SPEED_FAST, amount * amount)
		if _hovered() is BaseButton:
			speed *= OVER_BUTTON
		var before := _pos
		_pos += stick / maxf(strength, 1.0) * speed * delta
		_pos = _clamp(_pos, panel)
		if _pos != before:
			_send_motion(_pos - before)
	else:
		_pos = _clamp(_pos, panel)
	# Right stick scrolls whatever list is under the pointer.
	var scroll_y := Input.get_joy_axis(_pad(), JOY_AXIS_RIGHT_Y)
	if absf(scroll_y) > 0.25:
		var list := _scroll_under()
		if list != null:
			list.scroll_vertical += int(scroll_y * 900.0 * delta)
	queue_redraw()


func _input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventJoypadButton:
		var b := event as InputEventJoypadButton
		if b.button_index == JOY_BUTTON_A:
			if b.pressed != _pressing:
				_pressing = b.pressed
				_send_click(b.pressed)
			get_viewport().set_input_as_handled()
		elif b.button_index in [JOY_BUTTON_DPAD_UP, JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_DPAD_LEFT, JOY_BUTTON_DPAD_RIGHT]:
			# The D-pad moves the pointer (see _process), never a highlight.
			get_viewport().set_input_as_handled()
	elif event is InputEventJoypadMotion:
		var axis := (event as InputEventJoypadMotion).axis
		if axis in [JOY_AXIS_LEFT_X, JOY_AXIS_LEFT_Y, JOY_AXIS_RIGHT_X, JOY_AXIS_RIGHT_Y]:
			get_viewport().set_input_as_handled()


func _pad() -> int:
	var pads := Input.get_connected_joypads()
	return pads[0] if not pads.is_empty() else 0


func _clamp(p: Vector2, panel: Control) -> Vector2:
	var r := panel.get_global_rect().grow(-6.0)
	return p.clamp(r.position, r.end)


func _hovered() -> Control:
	return get_viewport().gui_get_hovered_control()


func _scroll_under() -> ScrollContainer:
	var n: Node = _hovered()
	while n != null:
		if n is ScrollContainer:
			return n
		n = n.get_parent()
	return null


func _send_motion(rel: Vector2) -> void:
	var m := InputEventMouseMotion.new()
	m.position = _pos
	m.global_position = _pos
	m.relative = rel
	m.button_mask = MOUSE_BUTTON_MASK_LEFT if _pressing else 0
	get_viewport().push_input(m, true)


func _send_click(down: bool) -> void:
	var c := InputEventMouseButton.new()
	c.position = _pos
	c.global_position = _pos
	c.button_index = MOUSE_BUTTON_LEFT
	c.pressed = down
	c.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
	get_viewport().push_input(c, true)
	if down:
		Sound.play_ui(&"ui_click", -6.0)


## Where the pointer is, for tests.
func cursor_position() -> Vector2:
	return _pos


func move_to(p: Vector2) -> void:
	_pos = p
	_send_motion(Vector2.ZERO)


func _draw() -> void:
	var p := _pos - global_position
	var r := RADIUS * (0.85 if _pressing else 1.0)
	draw_circle(p + Vector2(1.5, 2.5), r + 3.0, Color(0, 0, 0, 0.18))
	draw_circle(p, r + 3.0, Color(1.0, 0.98, 0.94, 0.95))
	draw_circle(p, r, Color(0.36, 0.25, 0.17, 0.9))
	draw_circle(p, r * 0.38, Color(1.0, 0.98, 0.94, 0.95))
