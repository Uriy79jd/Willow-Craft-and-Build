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

	# Dig by hand: one whole block goes, and it drops.
	var material: StringName = world.ground_material((hit["position"] as Vector3) - (hit["normal"] as Vector3) * 0.4)
	var pickups_before := _count_pickups(world)
	var cell: Vector3i = main._hit_cell(hit, kind)
	var before: int = world.block_at(cell)
	main._break(hit, kind, material)
	await get_tree().physics_frame
	var after: int = world.block_at(cell)
	_check(before != TerrainGenerator.Block.AIR and after == TerrainGenerator.Block.AIR, "digging removes one block (%d -> %d)" % [before, after])
	_check(_count_pickups(world) > pickups_before, "digging drops %s" % material)
	# Put a soil block back in the hole.
	_check(world.set_block(cell, TerrainGenerator.Block.DIRT) == TerrainGenerator.Block.AIR and world.block_at(cell) == TerrainGenerator.Block.DIRT, "a soil block can be placed back")
	_check(Items.is_placeable(&"soil"), "soil is a placeable block")
	_check(game.mine_time(&"soil") >= 0.9, "breaking soil by hand takes about a second (%.2f s)" % game.mine_time(&"soil"))

	# Water: dig a hole next to the sea or a river and it fills.
	var water_cell := _find_shore(world, player.global_position)
	if water_cell != Vector3i(9999, 0, 0):
		world.set_block(water_cell, TerrainGenerator.Block.AIR)
		for i in 40:
			await get_tree().process_frame
			world._tick_water()
		_check(world.water_at(water_cell) > 0, "water flows into a hole dug next to it (level %d)" % world.water_at(water_cell))
	else:
		print("SKIP  no water near the start")

	# Touch: the joystick on the left moves you.
	var touch: Node = main.hud.touch
	_check(touch != null, "touch controls exist")
	if touch:
		var start: Vector3 = player.global_position
		var home: Vector2 = touch.stick_home()
		var press := InputEventScreenTouch.new()
		press.index = 3
		press.position = home
		press.pressed = true
		Input.parse_input_event(press)
		await get_tree().process_frame
		var drag := InputEventScreenDrag.new()
		drag.index = 3
		drag.position = home + Vector2(0, -80)
		drag.relative = Vector2(0, -80)
		Input.parse_input_event(drag)
		for i in 40:
			await get_tree().physics_frame
		var moved := Vector2(player.global_position.x - start.x, player.global_position.z - start.z).length()
		var lift := InputEventScreenTouch.new()
		lift.index = 3
		lift.position = home + Vector2(0, -80)
		lift.pressed = false
		Input.parse_input_event(lift)
		await get_tree().process_frame
		_check(moved > 0.5, "the on-screen joystick walks you (%.2f m)" % moved)

	# A menu blocks jumping, and B closes it.
	main.hud.toggle_inventory()
	await get_tree().process_frame
	_check(game.ui_open, "opening the inventory pauses gameplay input")
	Input.action_press("jump")
	for i in 10:
		await get_tree().physics_frame
	Input.action_release("jump")
	_check(player.is_on_floor() or player.velocity.y <= 0.1, "A / Cross in the inventory doesn't jump")
	var b := InputEventJoypadButton.new()
	b.button_index = JOY_BUTTON_B
	b.pressed = true
	Input.parse_input_event(b)
	await get_tree().process_frame
	var b_up := InputEventJoypadButton.new()
	b_up.button_index = JOY_BUTTON_B
	b_up.pressed = false
	Input.parse_input_event(b_up)
	await get_tree().process_frame
	_check(not main.hud.is_inventory_open() and not game.ui_open, "B / Circle closes the inventory")

	# Sand with nothing under it falls, like Minecraft.
	var sc: Vector3i = world.cell_of(player.global_position) + Vector3i(2, 4, 2)
	world.set_block(sc, TerrainGenerator.Block.SAND)
	for i in 120:
		await get_tree().process_frame
		world._tick_falling()
		if world.block_at(sc) == TerrainGenerator.Block.AIR and world._falling.is_empty():
			break
	var landed := false
	for y in range(sc.y, sc.y - 12, -1):
		if world.block_at(Vector3i(sc.x, y, sc.z)) == TerrainGenerator.Block.SAND:
			landed = world.is_solid_cell(Vector3i(sc.x, y - 1, sc.z))
			break
	_check(world.block_at(sc) == TerrainGenerator.Block.AIR and landed, "sand falls down to the ground")

	# A vein of ore comes out together.
	var v0: Vector3i = world.cell_of(player.global_position) + Vector3i(-3, -6, -3)
	for c in [v0, v0 + Vector3i(1, 0, 0), v0 + Vector3i(1, 1, 0), v0 + Vector3i(2, 1, 1)]:
		world.set_block(c, TerrainGenerator.Block.IRON)
	_check(world.ore_vein(v0).size() >= 4, "touching iron blocks count as one vein (%d)" % world.ore_vein(v0).size())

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

	# Grass and flowers: they grow on their own, break with a hit, drop, and
	# can be planted again on grass.
	var plant_counts := {}
	var a_plant := Vector3i(9999, 0, 0)
	for c in world.get_children():
		if c is TerrainChunk:
			for pc: Vector3i in (c as TerrainChunk).plants:
				var pk: String = (c as TerrainChunk).plants[pc][0]
				plant_counts[pk] = plant_counts.get(pk, 0) + 1
				if a_plant.x == 9999:
					a_plant = pc
	print("  plants near the start: ", plant_counts)
	_check(plant_counts.get("short_grass", 0) > 50, "short grass grows on grass blocks")
	_check(plant_counts.size() >= 3, "there are different kinds of plants (%d)" % plant_counts.size())
	for pid: String in Plants.all():
		if Plants.mesh(pid).get_surface_count() != 1 or Plants.mesh(pid).get_aabb().size.y < 0.1:
			_check(false, "%s has a shape" % pid)
	_check(true, "all %d grass and flower kinds build" % Plants.all().size())
	if a_plant.x != 9999:
		game.set_mode(Game.Mode.SURVIVAL)
		var pk := world.plant_at(a_plant)
		var before_pickups := _count_pickups(world)
		var aim := { "plant": a_plant, "plant_kind": pk, "position": Vector3(a_plant) + Vector3(0.5, 0.1, 0.5), "normal": Vector3.UP }
		main._break(aim, "plant", &"")
		await get_tree().process_frame
		_check(world.plant_at(a_plant) == "" and _count_pickups(world) > before_pickups, "hitting %s breaks it and drops it" % pk)
		_check(world.plant(a_plant, "poppy") and world.plant_at(a_plant) == "poppy", "a poppy can be planted on grass")
		world.set_block(a_plant, TerrainGenerator.Block.DIRT)
		_check(world.plant_at(a_plant) == "", "a block put on a flower replaces it")
		var saved_plants: Dictionary = world.save_state()["plants"]
		_check(saved_plants.has(a_plant), "broken and planted flowers are saved")
	# Aiming: a ray straight down onto a plant finds the plant, not the ground.
	var probe := Vector3i(9999, 0, 0)
	for c in world.get_children():
		if c is TerrainChunk:
			for pc: Vector3i in (c as TerrainChunk).plants:
				probe = pc
				break
		if probe.x != 9999:
			break
	if probe.x != 9999:
		var from := Vector3(probe) + Vector3(0.5, 1.6, 0.5)
		var found_plant: Dictionary = main._plant_along(from, Vector3.DOWN, 2.0, from, 5.0)
		_check(found_plant.get("plant", Vector3i(-1, -1, -1)) == probe, "the crosshair can aim at grass and flowers")

	print("%d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


func _count_pickups(world: World) -> int:
	var n := 0
	for c in world.get_children():
		if c.get_script() == World.PICKUP:
			n += 1
	return n


func _find_touch(node: Node) -> Node:
	if node.has_method("stick_home"):
		return node
	for c in node.get_children():
		var f := _find_touch(c)
		if f:
			return f
	return null


func _find_shore(world: World, from: Vector3) -> Vector3i:
	var c := world.cell_of(from)
	for r in range(1, 60):
		for dz in range(-r, r + 1):
			for dx in [-r, r]:
				for pair in [[dx, dz], [dz, dx]]:
					var x: int = c.x + pair[0]
					var z: int = c.z + pair[1]
					var top: int = world.top_at(x, z)
					var cell := Vector3i(x, top, z)
					if top < 0 and world.block_at(cell) != TerrainGenerator.Block.BEDROCK:
						for n in [Vector3i(1, 0, 0), Vector3i(-1, 0, 0), Vector3i(0, 0, 1), Vector3i(0, 0, -1)]:
							if world.water_at(cell + n) > 0:
								return cell
	return Vector3i(9999, 0, 0)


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
