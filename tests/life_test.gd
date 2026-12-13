extends "res://tests/gameplay_test.gd"
## Just the day-and-night, health, hunger and monster checks (quicker than
## the whole gameplay test):
##   godot tests/life_test.tscn   (exit code 1 if anything fails)


func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	# Let the world finish loading around you first.
	for i in 600:
		await get_tree().physics_frame
		if i > 90 and Engine.get_frames_per_second() > 8:
			break
	main.monsters.enabled = false
	var world: World = main.world
	var player: Player = main.player
	var game: Node = get_tree().root.get_node("Game")
	await _check_life(main, world, player, game)
	print("%d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)
