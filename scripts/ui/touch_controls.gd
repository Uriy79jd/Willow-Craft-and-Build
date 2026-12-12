class_name TouchControls
extends Control
## Finger handling, laid out like Minecraft on a phone:
## - a joystick that always sits in the bottom-left corner; put your thumb
##   anywhere on the left side to move (it jumps under your thumb if you
##   start away from it)
## - drag anywhere else to look around
## - tap: place the held block, or use / shake what the + points at
## - press and hold: break, dig, mine or chop what the + points at, with a
##   ring around the + that fills up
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
const STICK_AREA := 0.4       # share of the screen width that starts the stick
const HOLD_DELAY := 0.3       # seconds before a still finger counts as "hold"
const TAP_SLOP := 18.0
## Where the joystick rests, from the bottom-left corner of the screen.
const STICK_HOME := Vector2(170, 190)

## Returns true when a screen point is on a button or panel.
var is_over_ui: Callable = func(_p: Vector2) -> bool: return false
## Shows a little ring that fills while breaking (0..1, < 0 hides it).
var hold_progress := -1.0
## True when taps and holds act on the + in the middle (the ring shows there).
var ring_at_center := true
## Space kept clear on the left for the iPhone's rounded corners and notch.
var safe_left := 0.0

var _touches: Dictionary = {} # index -> { role, start, pos, time, moved, holding }
var _stick_index := -1
var _stick_origin := Vector2.ZERO
var _stick_vector := Vector2.ZERO
var _pinch_distance := 0.0
var _hold_index := -1
var _hold_pos := Vector2.ZERO


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


## The joystick's resting spot on screen.
func stick_home() -> Vector2:
	var view := get_viewport_rect().size
	return Vector2(safe_left + STICK_HOME.x, view.y - STICK_HOME.y)


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if not is_visible_in_tree():
			# A finger that lifts while a menu is up still has to let go,
			# or the stick stays pushed when the menu closes.
			if not touch.pressed:
				_forget(touch.index)
			return
		if touch.pressed:
			_on_press(touch.index, touch.position)
		else:
			_on_release(touch.index, touch.position, touch.canceled)
	elif event is InputEventScreenDrag:
		if not is_visible_in_tree():
			return
		var drag := event as InputEventScreenDrag
		_on_drag(drag.index, drag.position, drag.relative)


func _notification(what: int) -> void:
	# The phone can swallow a finger lifting (a swipe from the edge, a call,
	# the app going to the background). Let go of everything then.
	if what in [NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_WM_WINDOW_FOCUS_OUT, NOTIFICATION_VISIBILITY_CHANGED]:
		if _touches.size() > 0 or _stick_index != -1 or _hold_index != -1:
			release_all()


## True while the joystick is held (for tests).
func stick_vector() -> Vector2:
	return _stick_vector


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


## Lets go of one finger without tapping, holding or anything else.
func _forget(index: int) -> void:
	_touches.erase(index)
	if index == _stick_index:
		_stick_index = -1
		_stick_vector = Vector2.ZERO
		move_changed.emit(Vector2.ZERO)
	if index == _hold_index:
		_hold_index = -1
		hold_ended.emit()
	_pinch_distance = _look_pinch_distance()
	queue_redraw()


func _on_press(index: int, pos: Vector2) -> void:
	# The same finger number pressing again means we never heard it lift:
	# drop the old one first so it can't stay stuck.
	if _touches.has(index) or index == _stick_index:
		_forget(index)
	if is_over_ui.call(pos):
		return
	var role := "look"
	var view := get_viewport_rect().size
	var on_stick := pos.x < view.x * STICK_AREA or pos.distance_to(stick_home()) < STICK_RADIUS * 1.6
	if on_stick and _stick_index != -1:
		# Nobody puts two thumbs on the joystick; the old one was lost.
		_forget(_stick_index)
	if _stick_index == -1 and (pos.x < view.x * STICK_AREA or pos.distance_to(stick_home()) < STICK_RADIUS * 1.6):
		role = "stick"
		_stick_index = index
		# Start on the joystick and it moves from there; start elsewhere on
		# the left and it comes to your thumb.
		var home := stick_home()
		_stick_origin = home if pos.distance_to(home) < STICK_RADIUS * 1.6 else pos
		_stick_vector = Vector2.ZERO
	_touches[index] = { "role": role, "start": pos, "pos": pos, "time": _now(), "moved": false }
	if role == "stick":
		_on_drag(index, pos, Vector2.ZERO)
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


func _on_release(index: int, pos: Vector2, canceled := false) -> void:
	if not _touches.has(index):
		if index == _stick_index:
			_forget(index)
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
	elif not canceled and not t["moved"] and _now() - t["time"] < HOLD_DELAY and _look_touches().is_empty():
		tapped.emit(pos)
	_pinch_distance = _look_pinch_distance()
	queue_redraw()


func _process(_delta: float) -> void:
	# A finger that stays still on the world turns into a hold.
	if _hold_index == -1:
		for index: int in _touches:
			var t: Dictionary = _touches[index]
			if t["role"] == "look" and not t["moved"] and _look_touches().size() == 1 and _now() - t["time"] >= HOLD_DELAY:
				_hold_index = index
				_hold_pos = t["pos"]
				hold_started.emit(_hold_pos)
				break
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
	# The joystick always shows on touch screens (dimmer while resting).
	if _stick_index != -1:
		draw_circle(_stick_origin, STICK_RADIUS, Color(cream, 0.3))
		draw_arc(_stick_origin, STICK_RADIUS, 0, TAU, 48, Color(cream, 0.85), 3.0, true)
		draw_circle(_stick_origin + _stick_vector * STICK_RADIUS, 32.0, Color(cream, 0.92))
		draw_arc(_stick_origin + _stick_vector * STICK_RADIUS, 32.0, 0, TAU, 32, Color(brown, 0.35), 2.0, true)
	elif not Controls.has_controller():
		var home := stick_home()
		draw_circle(home, STICK_RADIUS, Color(cream, 0.16))
		draw_arc(home, STICK_RADIUS, 0, TAU, 48, Color(cream, 0.6), 3.0, true)
		draw_circle(home, 30.0, Color(cream, 0.55))
		# Little arrows so it reads as "move".
		for i in 4:
			var dir := Vector2.UP.rotated(i * PI / 2)
			var tip := home + dir * (STICK_RADIUS - 12)
			var side := dir.orthogonal() * 7
			draw_colored_polygon(PackedVector2Array([tip, tip - dir * 10 + side, tip - dir * 10 - side]), Color(cream, 0.6))
	if _hold_index != -1 and hold_progress >= 0.0:
		var at := get_viewport_rect().size * 0.5 if ring_at_center else _hold_pos
		draw_arc(at, 30.0, 0, TAU, 40, Color(brown, 0.35), 7.0, true)
		draw_arc(at, 30.0, -PI / 2, -PI / 2 + TAU * clampf(hold_progress, 0.0, 1.0), 40, Color(cream, 0.95), 5.0, true)
