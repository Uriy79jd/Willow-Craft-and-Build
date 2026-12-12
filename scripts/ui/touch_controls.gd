class_name TouchControls
extends Control
## Finger handling, laid out like Minecraft on a phone:
## - left part of the screen: a floating joystick that appears under your thumb
## - right part: drag to look around (left, right, up and down)
## - tap the world: place the held item, or use / shake what you tap
## - press and hold the world: break, dig, mine or chop what's under your finger
## - pinch with two fingers to zoom (third person)
## Touches that start on a button or panel are left to it.

signal move_changed(vector: Vector2)
signal looked(relative: Vector2)
signal tapped(screen_position: Vector2)
signal hold_started(screen_position: Vector2)
signal hold_moved(screen_position: Vector2)
signal hold_ended
signal zoomed(factor: float)

const STICK_RADIUS := 70.0
const STICK_AREA := 0.42      # share of the screen width that starts the stick
const HOLD_DELAY := 0.22      # seconds before a still finger counts as "hold"
const TAP_SLOP := 14.0

## Returns true when a screen point is on a button or panel.
var is_over_ui: Callable = func(_p: Vector2) -> bool: return false
## Shows a little ring that fills while breaking (0..1, < 0 hides it).
var hold_progress := -1.0

var _touches: Dictionary = {} # index -> { role, start, pos, time, moved, holding }
var _stick_index := -1
var _stick_origin := Vector2.ZERO
var _stick_vector := Vector2.ZERO
var _pinch_distance := 0.0
var _hint_alpha := 1.0
var _hold_index := -1
var _hold_pos := Vector2.ZERO


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if touch.pressed:
			_on_press(touch.index, touch.position)
		else:
			_on_release(touch.index, touch.position)
	elif event is InputEventScreenDrag:
		var drag := event as InputEventScreenDrag
		_on_drag(drag.index, drag.position, drag.relative)


## Lets go of every finger (used when a menu opens).
func release_all() -> void:
	if _hold_index != -1:
		hold_ended.emit()
	_touches.clear()
	_hold_index = -1
	_stick_index = -1
	_stick_vector = Vector2.ZERO
	move_changed.emit(Vector2.ZERO)
	queue_redraw()


func _on_press(index: int, pos: Vector2) -> void:
	if is_over_ui.call(pos):
		return
	var role := "look"
	if _stick_index == -1 and pos.x < size.x * STICK_AREA:
		role = "stick"
		_stick_index = index
		_stick_origin = pos
		_stick_vector = Vector2.ZERO
	_touches[index] = { "role": role, "start": pos, "pos": pos, "time": _now(), "moved": false }
	_pinch_distance = _look_pinch_distance()
	queue_redraw()


func _on_drag(index: int, pos: Vector2, relative: Vector2) -> void:
	if not _touches.has(index):
		return
	var t: Dictionary = _touches[index]
	t["pos"] = pos
	if pos.distance_to(t["start"]) > TAP_SLOP:
		t["moved"] = true
	if t["role"] == "stick":
		var offset := pos - _stick_origin
		if offset.length() > STICK_RADIUS:
			# The base follows your thumb if you reach past the edge.
			_stick_origin = pos - offset.normalized() * STICK_RADIUS
			offset = pos - _stick_origin
		_stick_vector = offset / STICK_RADIUS
		move_changed.emit(_stick_vector)
	else:
		var looks := _look_touches()
		if looks.size() >= 2:
			var d := _look_pinch_distance()
			if _pinch_distance > 0.0 and d > 0.0:
				zoomed.emit(d / _pinch_distance)
			_pinch_distance = d
		elif t["moved"]:
			looked.emit(relative)
			if index == _hold_index:
				_hold_pos = pos
				hold_moved.emit(pos)
	queue_redraw()


func _on_release(index: int, pos: Vector2) -> void:
	if not _touches.has(index):
		return
	var t: Dictionary = _touches[index]
	_touches.erase(index)
	if t["role"] == "stick":
		_stick_index = -1
		_stick_vector = Vector2.ZERO
		move_changed.emit(Vector2.ZERO)
	elif index == _hold_index:
		_hold_index = -1
		hold_ended.emit()
	elif not t["moved"] and _now() - t["time"] < HOLD_DELAY and _look_touches().is_empty():
		tapped.emit(pos)
	_pinch_distance = _look_pinch_distance()
	queue_redraw()


func _process(delta: float) -> void:
	# A finger that stays still on the world turns into a hold.
	if _hold_index == -1:
		for index: int in _touches:
			var t: Dictionary = _touches[index]
			if t["role"] == "look" and not t["moved"] and _look_touches().size() == 1 and _now() - t["time"] >= HOLD_DELAY:
				_hold_index = index
				_hold_pos = t["pos"]
				hold_started.emit(_hold_pos)
				break
	# The resting stick hint fades out once you've used the stick.
	var target := 0.0 if _stick_index != -1 else 0.5
	_hint_alpha = lerpf(_hint_alpha, target, 1.0 - exp(-delta * 6.0))
	queue_redraw()


func _now() -> float:
	return Time.get_ticks_msec() / 1000.0


func _look_touches() -> Array:
	return _touches.values().filter(func(t: Dictionary) -> bool: return t["role"] == "look")


func _look_pinch_distance() -> float:
	var looks := _look_touches()
	if looks.size() < 2:
		return 0.0
	return (looks[0]["pos"] as Vector2).distance_to(looks[1]["pos"])


func _draw() -> void:
	var cream := Color(1.0, 0.97, 0.9)
	var brown := Color(0.42, 0.3, 0.22)
	if _stick_index != -1:
		draw_circle(_stick_origin, STICK_RADIUS, Color(cream, 0.28))
		draw_arc(_stick_origin, STICK_RADIUS, 0, TAU, 48, Color(cream, 0.8), 3.0, true)
		draw_circle(_stick_origin + _stick_vector * STICK_RADIUS, 32.0, Color(cream, 0.92))
		draw_arc(_stick_origin + _stick_vector * STICK_RADIUS, 32.0, 0, TAU, 32, Color(brown, 0.35), 2.0, true)
	elif _hint_alpha > 0.02 and not Controls.has_controller():
		var hint := Vector2(150, size.y - 200)
		draw_arc(hint, STICK_RADIUS, 0, TAU, 48, Color(cream, _hint_alpha * 0.8), 3.0, true)
		draw_circle(hint, 26.0, Color(cream, _hint_alpha * 0.6))
	if _hold_index != -1 and hold_progress >= 0.0:
		draw_arc(_hold_pos, 30.0, 0, TAU, 40, Color(brown, 0.35), 7.0, true)
		draw_arc(_hold_pos, 30.0, -PI / 2, -PI / 2 + TAU * clampf(hold_progress, 0.0, 1.0), 40, Color(cream, 0.95), 5.0, true)
