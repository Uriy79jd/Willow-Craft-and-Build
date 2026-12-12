extends "res://tests/gameplay_test.gd"
## Quick run of just the line-placing and step-up checks.

func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 90:
		await get_tree().physics_frame
	await _check_line_placing_and_steps(main, main.world, main.player, get_tree().root.get_node("Game"))
	print("%d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)
