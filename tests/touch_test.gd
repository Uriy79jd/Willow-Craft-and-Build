extends SceneTree
## Checks that the on-screen joystick can't get stuck and that lost fingers
## never turn into taps (which would place blocks on their own).
## Run: godot --headless --script tests/touch_test.gd

var failed := 0
var taps := 0
var last_move := Vector2.ZERO


func _initialize() -> void:
	var touch := TouchControls.new()
	root.add_child(touch)
	touch.tapped.connect(func(_p: Vector2) -> void: taps += 1)
	touch.move_changed.connect(func(v: Vector2) -> void: last_move = v)
	await process_frame
	var home := touch.stick_home()

	# 1. Push the stick, the lift gets lost, the same finger number comes back.
	_touch(touch, 0, home, true)
	_drag(touch, 0, home + Vector2(0, -60))
	_check(last_move.length() > 0.5, "stick moves the player")
	_touch(touch, 0, Vector2(900, 300), true) # iOS reuses the number elsewhere
	_check(last_move == Vector2.ZERO, "reused finger number lets go of the stick")
	_touch(touch, 0, Vector2(900, 300), false)
	_check(taps == 1, "a real tap on the world still places once")

	# 2. Stick lift lost, the thumb comes back on the stick with a new number.
	taps = 0
	_touch(touch, 1, home, true)
	_drag(touch, 1, home + Vector2(50, 0))
	_touch(touch, 2, home + Vector2(5, 5), true)
	_drag(touch, 2, home + Vector2(5, 5))
	_check(last_move.length() < 0.2, "a new thumb on the stick replaces the lost one")
	_touch(touch, 2, home, false)
	_check(last_move == Vector2.ZERO and touch.stick_vector() == Vector2.ZERO, "stick returns to the middle when the thumb lifts")
	_check(taps == 0, "stick touches never place")

	# 3. App loses focus with a finger on the stick.
	_touch(touch, 3, home, true)
	_drag(touch, 3, home + Vector2(0, 60))
	touch.notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	_check(last_move == Vector2.ZERO, "stick lets go when the app goes to the background")

	# 4. A finger that lifts while the controls are hidden (a menu is up).
	_touch(touch, 4, home, true)
	_drag(touch, 4, home + Vector2(-60, 0))
	touch.visible = false
	_touch(touch, 4, home, false)
	touch.visible = true
	_check(touch.stick_vector() == Vector2.ZERO, "stick lets go when a finger lifts behind a menu")

	# 5. A cancelled touch (system swipe) doesn't place.
	taps = 0
	_touch(touch, 5, Vector2(900, 300), true)
	var cancel := InputEventScreenTouch.new()
	cancel.index = 5
	cancel.position = Vector2(900, 300)
	cancel.pressed = false
	cancel.canceled = true
	touch._input(cancel)
	_check(taps == 0, "a cancelled touch doesn't place a block")

	print("touch test: %d failed" % failed)
	quit(1 if failed > 0 else 0)


func _touch(t: TouchControls, index: int, pos: Vector2, pressed: bool) -> void:
	var e := InputEventScreenTouch.new()
	e.index = index
	e.position = pos
	e.pressed = pressed
	t._input(e)


func _drag(t: TouchControls, index: int, pos: Vector2) -> void:
	var e := InputEventScreenDrag.new()
	e.index = index
	e.position = pos
	e.relative = Vector2(1, 1)
	t._input(e)


func _check(ok: bool, what: String) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	if not ok:
		failed += 1
