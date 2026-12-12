extends Node
## Start screen -> Play -> create a world -> play -> save and quit -> the world
## is in the list -> open it again and the change you made is still there.
##   xvfb-run godot tests/menu_test.tscn

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + what)
	if not ok:
		_fails += 1


func _ready() -> void:
	_run.call_deferred()


func _wait(frames: int) -> void:
	for i in frames:
		await get_tree().process_frame


func _run() -> void:
	# Stay alive across scene changes: hand "current scene" to a stand-in.
	var stand_in := Node.new()
	get_tree().root.add_child(stand_in)
	get_tree().current_scene = stand_in
	for w in Saves.list_worlds():
		Saves.delete_world(w["id"])
	get_tree().change_scene_to_file("res://scenes/title.tscn")
	await _wait(10)
	var title: Node = get_tree().current_scene
	_check(title != null and title.name == "Title", "the game opens on the Willow title")
	await get_tree().create_timer(3.6).timeout
	_check(title._ready_for_input and title._stack.size() == 1, "the start screen fades into the main menu")
	title._on_play()
	await _wait(3)
	_check(title._stack.size() == 2, "Play with no worlds asks you to make one")
	Saves.create_world("Test Meadow", Game.Mode.CREATIVE)
	_check(Game.is_creative(), "a new Creative world starts in Creative")
	get_tree().change_scene_to_file("res://scenes/main.tscn")
	await _wait(60)
	var main: Node = get_tree().current_scene
	_check(main.name == "Main", "the world loads")
	var cell: Vector3i = main.world.cell_of(main.player.global_position) + Vector3i(2, 0, 0)
	main.world.set_block(cell, TerrainGenerator.Block.STONE)
	Game.set_mode(Game.Mode.SURVIVAL)
	main.save_and_quit()
	await _wait(20)
	var worlds := Saves.list_worlds()
	_check(worlds.size() == 1 and worlds[0]["name"] == "Test Meadow", "the world shows in the list after saving")
	_check(int(worlds[0]["mode"]) == Game.Mode.SURVIVAL, "the mode you switched to is saved")
	Saves.open_world(worlds[0]["id"])
	get_tree().change_scene_to_file("res://scenes/main.tscn")
	await _wait(60)
	main = get_tree().current_scene
	_check(main.world.block_at(cell) == TerrainGenerator.Block.STONE, "a block you placed is still there after reopening")
	Saves.delete_world(worlds[0]["id"])
	_check(Saves.list_worlds().is_empty(), "a world can be deleted")
	print("%d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)
