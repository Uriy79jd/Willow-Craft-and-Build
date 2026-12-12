class_name Controls
extends RefCounted
## Sets up every input action in one place, so the keyboard, PS5 and Xbox
## controllers all drive the same actions as the touch screen.
##
## Controller layout follows Minecraft's console layout (Godot reads PS5 and
## Xbox pads the same way; Cross = A, Circle = B, Square = X, Triangle = Y):
##   Left stick ........ move            Left stick click ... sprint
##   Right stick ....... look            Right stick click .. crouch (sneak)
##   A / Cross ......... jump (double-tap in creative to fly)
##   B / Circle ........ drop held item (back / close in menus)
##   X / Square ........ crafting (opens the inventory on Tools)
##   Y / Triangle ...... inventory
##   RT / R2 ........... break, mine, chop (hold)
##   LT / L2 ........... place, use, shake a tree
##   LB / RB, L1 / R1 .. previous / next hotbar slot
##   D-pad up .......... switch first / third person
##   Menu / Options .... pause menu (mode switch lives there)
## In menus: D-pad or left stick move, A / Cross pick, B / Circle back,
## LB / RB switch inventory tabs.
## Keyboard for testing on a computer: WASD move, arrow keys look, Space jump,
## Shift crouch, Ctrl sprint, F break, R place, E inventory, C crafting,
## Q drop, 1-9 hotbar, F5 camera, Esc menu. (The mouse acts as a finger.)

const DEADZONE := 0.18


static func setup() -> void:
	_action(&"move_left", [_key(KEY_A), _axis(JOY_AXIS_LEFT_X, -1.0)])
	_action(&"move_right", [_key(KEY_D), _axis(JOY_AXIS_LEFT_X, 1.0)])
	_action(&"move_forward", [_key(KEY_W), _axis(JOY_AXIS_LEFT_Y, -1.0)])
	_action(&"move_back", [_key(KEY_S), _axis(JOY_AXIS_LEFT_Y, 1.0)])
	_action(&"look_left", [_key(KEY_LEFT), _axis(JOY_AXIS_RIGHT_X, -1.0)])
	_action(&"look_right", [_key(KEY_RIGHT), _axis(JOY_AXIS_RIGHT_X, 1.0)])
	_action(&"look_up", [_key(KEY_UP), _axis(JOY_AXIS_RIGHT_Y, -1.0)])
	_action(&"look_down", [_key(KEY_DOWN), _axis(JOY_AXIS_RIGHT_Y, 1.0)])
	_action(&"jump", [_key(KEY_SPACE), _button(JOY_BUTTON_A)])
	_action(&"drop", [_key(KEY_Q), _button(JOY_BUTTON_B)])
	_action(&"crafting", [_key(KEY_C), _button(JOY_BUTTON_X)])
	_action(&"inventory", [_key(KEY_E), _button(JOY_BUTTON_Y)])
	_action(&"sprint", [_key(KEY_CTRL), _button(JOY_BUTTON_LEFT_STICK)])
	_action(&"crouch", [_key(KEY_SHIFT), _button(JOY_BUTTON_RIGHT_STICK)])
	# Triggers count once pulled past halfway, so a light touch doesn't place.
	_action(&"break", [_key(KEY_F), _axis(JOY_AXIS_TRIGGER_RIGHT, 1.0)], 0.5)
	_action(&"use", [_key(KEY_R), _axis(JOY_AXIS_TRIGGER_LEFT, 1.0)], 0.5)
	_action(&"hotbar_prev", [_button(JOY_BUTTON_LEFT_SHOULDER)])
	_action(&"hotbar_next", [_button(JOY_BUTTON_RIGHT_SHOULDER)])
	_action(&"toggle_view", [_key(KEY_F5), _button(JOY_BUTTON_DPAD_UP)])
	_action(&"pause", [_key(KEY_ESCAPE), _button(JOY_BUTTON_START)])
	for i in 9:
		_action(StringName("hotbar_%d" % (i + 1)), [_key(KEY_1 + i)])
	# Menus: D-pad and left stick move the highlight, A picks, B goes back.
	_add_events(&"ui_left", [_button(JOY_BUTTON_DPAD_LEFT), _axis(JOY_AXIS_LEFT_X, -1.0)])
	_add_events(&"ui_right", [_button(JOY_BUTTON_DPAD_RIGHT), _axis(JOY_AXIS_LEFT_X, 1.0)])
	_add_events(&"ui_up", [_button(JOY_BUTTON_DPAD_UP), _axis(JOY_AXIS_LEFT_Y, -1.0)])
	_add_events(&"ui_down", [_button(JOY_BUTTON_DPAD_DOWN), _axis(JOY_AXIS_LEFT_Y, 1.0)])
	_add_events(&"ui_accept", [_button(JOY_BUTTON_A)])
	_add_events(&"ui_cancel", [_button(JOY_BUTTON_B)])


## Adds controller events to one of Godot's built-in menu actions, keeping
## the keyboard keys it already has.
static func _add_events(action: StringName, events: Array) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.5)
	InputMap.action_set_deadzone(action, 0.5)
	for e: InputEvent in events:
		if not InputMap.action_has_event(action, e):
			InputMap.action_add_event(action, e)


static func _action(action: StringName, events: Array, deadzone := DEADZONE) -> void:
	if InputMap.has_action(action):
		InputMap.erase_action(action)
	InputMap.add_action(action, deadzone)
	for e: InputEvent in events:
		InputMap.action_add_event(action, e)


static func _key(code: Key) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = code
	return e


static func _button(button: JoyButton) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = button
	e.device = -1
	return e


static func _axis(axis: JoyAxis, direction: float) -> InputEventJoypadMotion:
	var e := InputEventJoypadMotion.new()
	e.axis = axis
	e.axis_value = direction
	e.device = -1
	return e


## True once any controller is plugged in or paired.
## Tests set this to act as if a controller were plugged in.
static var pretend_controller := false


static func has_controller() -> bool:
	return pretend_controller or not Input.get_connected_joypads().is_empty()
