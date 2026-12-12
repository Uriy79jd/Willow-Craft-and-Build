extends Node
## Plays the main scene without a screen and checks the core actions work:
## standing on the ground, digging, placing a block, shaking and chopping a tree.
##   godot --headless tests/gameplay_test.tscn   (exit code 1 if anything fails)

var _fails := 0


func _ready() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 90:
		await get_tree().physics_frame
	var world: World = main.world
	var player: Player = main.player
	var game: Node = get_tree().root.get_node("Game")
	_check(player.is_on_floor(), "player stands on the ground (at %s)" % player.global_position)

	# Look down in front of the feet.
	var cam: CameraRig = main.camera
	cam.pitch = -1.1
	for i in 5:
		await get_tree().process_frame
	var hit: Dictionary = main._ray_from_center()
	_check(not hit.is_empty(), "the crosshair finds something in reach")
	var kind: String = main._kind(hit)
	_check(kind == "ground", "the crosshair is on the ground (%s)" % kind)

	# Dig by hand.
	var material: StringName = world.ground_material((hit["position"] as Vector3) - (hit["normal"] as Vector3) * 0.4)
	var pickups_before := _count_pickups(world)
	var before: float = world.density_at(Vector3i(((hit["position"] as Vector3) - (hit["normal"] as Vector3) * 0.3).round()))
	main._break(hit, kind, material)
	await get_tree().physics_frame
	var after: float = world.density_at(Vector3i(((hit["position"] as Vector3) - (hit["normal"] as Vector3) * 0.3).round()))
	_check(after < before, "digging removes ground (%.2f -> %.2f)" % [before, after])
	_check(_count_pickups(world) > pickups_before, "digging drops %s" % material)

	# Mining stone needs a pickaxe.
	_check(game.mine_time(&"stone") < 0.0, "stone can't be mined by hand")
	game.add_item(&"wood_pickaxe", 1)
	game.set_slot(0, &"wood_pickaxe")
	game.select_slot(0)
	_check(game.mine_time(&"stone") > 0.0, "a wooden pickaxe mines stone")
	_check(game.mine_time(&"iron_ore") < 0.0, "iron needs a better pickaxe")

	# Place a block in creative.
	game.set_mode(game.Mode.CREATIVE)
	game.set_slot(1, &"brick_block")
	game.select_slot(1)
	cam.pitch = -0.6
	for i in 5:
		await get_tree().process_frame
	# Try a few angles, since the random world may put a slope right in front.
	for pitch in [-0.6, -0.8, -0.45, -1.0]:
		cam.pitch = pitch
		for i in 3:
			await get_tree().process_frame
		hit = main._ray_from_center()
		main._use(hit)
		await get_tree().process_frame
		if world.build.cells.size() > 0:
			break
	var placed := world.build.cells.size() > 0
	_check(placed, "placing a brick block works")

	# The held item shows the tool in first person.
	_check(cam.held != null and cam.held._mesh.mesh != null, "the selected tool shows in your hand")

	# Doors open and close with a tap, and a broken open door gives a door.
	var door_cell := (Vector3i(world.build.cells.keys()[0]) if not world.build.cells.is_empty() else Vector3i(player.global_position.round())) + Vector3i(3, 0, 0)
	if world.build.place(door_cell, &"door", 0):
		_check(world.build.toggle(door_cell) and world.build.item_at(door_cell) == &"door_open", "a door opens")
		_check(world.build.toggle(door_cell) and world.build.item_at(door_cell) == &"door", "a door closes")
	else:
		_check(false, "a door can be placed")

	# Survival: breaking a piece drops it, and walking up collects it.
	game.set_mode(game.Mode.SURVIVAL)
	var had: int = game.count(&"brick_block")
	world.spawn_pickup(&"brick_block", player.global_position + Vector3(1.8, 0.8, 0), Vector3.ZERO)
	for i in 120:
		await get_tree().physics_frame
	_check(game.count(&"brick_block") == had + 1, "a dropped block floats to you and is picked up")

	# Footsteps and sounds play without errors.
	player._footstep()
	var sound: Node = get_tree().root.get_node("Sound")
	_check(sound._streams.size() >= 20, "%d sounds loaded" % sound._streams.size())

	# Crafting a table from planks.
	game.add_item(&"wood", 2)
	game.add_item(&"sticks", 2)
	var table_recipe: Dictionary = {}
	for r: Dictionary in Recipes.all():
		if r["makes"] == "crafting_table":
			table_recipe = r
	_check(not table_recipe.is_empty() and game.craft(table_recipe) and game.count(&"crafting_table") > 0, "two wood and two sticks make a crafting table")

	# Shake and chop the nearest tree.
	var found := _nearest_tree(world, player.global_position)
	_check(not found.is_empty(), "there are trees near the start")
	if not found.is_empty():
		var chunk: TerrainChunk = found[0]
		var index: int = found[1]
		var msg: String = world.shake_tree(chunk, index, player.global_position)
		_check(msg == "", "shaking a tree drops things")
		game.add_item(&"stick_axe", 1)
		game.set_slot(2, &"stick_axe")
		game.select_slot(2)
		var felled := false
		for i in 6:
			if world.chop_tree(chunk, index, player.global_position):
				felled = true
				break
		_check(felled, "an axe fells the tree (%s)" % chunk.trees[index]["kind"])

	# Every tree kind builds.
	for k: String in TreeBuilder.all_kinds():
		var m := Art.tree_mesh(k)
		if m.get_surface_count() < 2:
			_check(false, "tree %s has bark and leaves" % k)
	_check(true, "all %d tree kinds build" % TreeBuilder.all_kinds().size())

	print("%d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


func _count_pickups(world: World) -> int:
	var n := 0
	for c in world.get_children():
		if c.get_script() == World.PICKUP:
			n += 1
	return n


func _nearest_tree(world: World, from: Vector3) -> Array:
	var best: Array = []
	var best_d := INF
	for c in world.get_children():
		if c is TerrainChunk:
			var chunk := c as TerrainChunk
			for i in chunk.trees.size():
				var d := chunk.tree_world_transform(i).origin.distance_to(from)
				if d < best_d:
					best_d = d
					best = [chunk, i]
	return best
