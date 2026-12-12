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
	# The character: a boy or girl with six moving parts that walk, blink and swap.
	var model: CharacterModel = player.model
	_check(model != null and model.parts.size() == 6, "the player is a Blender-made character with head, body, arms and legs")
	if model != null and model.parts.size() == 6:
		var leg: Node3D = model.parts["leg_r"]
		for i in 20:
			model.update(1.0 / 60.0, Vector3(0, 0, -4.6), 0.0, 0.0, false, false)
		var swung := absf(leg.rotation.x) > 0.05 or absf((model.parts["arm_r"] as Node3D).rotation.x) > 0.05
		_check(swung, "walking swings the arms and legs, like Minecraft")
		var blinked := false
		for i in 480:
			model.update(1.0 / 60.0, Vector3.ZERO, 0.0, 0.0, false, false)
			blinked = blinked or model.blinking()
		_check(blinked, "the character blinks")
		var was: String = Saves.settings["character"]
		Saves.settings["character"] = "girl" if was != "girl" else "boy"
		Saves.apply_settings()
		_check(model.kind == Saves.settings["character"], "choosing the other character swaps the model")
		Saves.settings["character"] = was
		Saves.apply_settings()

	# Animals: a few hits by hand in both modes, fewer with a sword.
	var hits_for := func(held: StringName, mode: int) -> int:
		Game.set_mode(mode)
		Game.add_item(held, 1) if held != &"" else null
		Game.set_slot(0, held)
		Game.select_slot(0)
		var cow: Animal = world.herd.spawn("cow", player.global_position + Vector3(3, 1, 0))
		await get_tree().process_frame
		var n := 0
		while is_instance_valid(cow) and cow.state != "dead" and n < 20:
			cow._hurt_left = 0.0
			main._attack(cow)
			n += 1
		return n
	var by_hand: int = await hits_for.call(&"", Game.Mode.SURVIVAL)
	_check(by_hand >= 3, "a cow takes a few hits by hand in survival (%d)" % by_hand)
	var creative_hand: int = await hits_for.call(&"", Game.Mode.CREATIVE)
	_check(creative_hand == by_hand, "and the same few hits in creative (%d)" % creative_hand)
	var with_sword: int = await hits_for.call(&"iron_sword", Game.Mode.SURVIVAL)
	_check(with_sword < by_hand, "an iron sword takes fewer hits (%d)" % with_sword)
	Game.set_slot(0, &"")
	for i in 70:
		await get_tree().process_frame
	var dropped := false
	for c in world.get_children():
		if c.get("item") in [&"raw_beef", &"leather"]:
			dropped = true
	_check(dropped, "a cow drops beef or leather")
	var pig: Animal = world.herd.spawn("pig", player.global_position + Vector3(-3, 1, 2))
	for i in 90:
		await get_tree().physics_frame
	_check(is_instance_valid(pig) and pig.global_position.y > player.global_position.y - 4.0, "a pig stands on the ground and doesn't fall through")
	_check(pig._parts.size() == 6, "the pig has its Blender body, head and four legs")
	pig.queue_free()

	# Grazing: tall grass gets short, then goes; grass blocks go patchy, then bald.
	var gcell: Vector3i = world.cell_of(player.global_position) + Vector3i(5, 0, 5)
	gcell.y = world.top_at(gcell.x, gcell.z) + 1
	world.set_block(gcell + Vector3i.DOWN, TerrainGenerator.Block.GRASS)
	world.break_plant(gcell)
	world.plant(gcell, "tall_grass")
	world.graze(gcell)
	_check(world.plant_at(gcell) == "short_grass", "an animal eating tall grass leaves short grass")
	world.graze(gcell)
	_check(world.plant_at(gcell) == "", "eating short grass clears it")
	world.graze(gcell)
	_check(world.block_at(gcell + Vector3i.DOWN) == TerrainGenerator.Block.GRASS_GRAZED, "the grass block gets bald patches")
	world.graze(gcell)
	_check(world.block_at(gcell + Vector3i.DOWN) == TerrainGenerator.Block.GRASS_BALD, "then goes mostly bare")
	_check(world.ground_material(Vector3(gcell + Vector3i.DOWN) + Vector3(0.5, 0.5, 0.5)) == &"soil", "nibbled grass still digs up as soil")

	# Bees: knocking a hive down makes its bees chase you.
	var hx := Transform3D(Basis(), player.global_position + Vector3(4, -1, 4))
	world.critters._add_hive("test_hive", hx)
	var hive: Beehive = world.critters._hives["test_hive"]
	_check(hive.bees.size() == 3, "a hive has bees round it")
	hive.hurt(1.0, player.global_position)
	_check(hive.fallen and hive.bees_angry(), "knocking a hive down makes the bees angry")
	var stung := [false]
	for b in hive.bees:
		(b as Bee).stung.connect(func() -> void: stung[0] = true)
	for i in 240:
		await get_tree().physics_frame
		if stung[0]:
			break
	_check(stung[0], "an angry bee chases you and stings (knocks you back)")
	for b in hive.bees:
		if is_instance_valid(b):
			b.queue_free()
	hive.remove()
	world.critters._hives.erase("test_hive")
	player.velocity = Vector3.ZERO
	for i in 20:
		await get_tree().physics_frame

	# Clear grass and flowers around the feet so the checks below aim at soil.
	var feet: Vector3i = world.cell_of(player.global_position)
	for dx in range(-6, 7):
		for dz in range(-6, 7):
			for dy in range(-3, 4):
				world.break_plant(feet + Vector3i(dx, dy, dz))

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

	# With a controller the inventory is used with a stick cursor that stays
	# inside the window, and A picks what's under it, like Minecraft on console.
	Controls.pretend_controller = true
	var mode_before: Game.Mode = game.mode
	game.set_mode(game.Mode.CREATIVE)
	main.hud.toggle_inventory("build")
	for i in 3:
		await get_tree().process_frame
	var cursor: PadCursor = main.hud.pad_cursor
	_check(cursor.is_active(), "a controller shows the inventory cursor")
	var win: Rect2 = main.hud._inventory_panel.get_global_rect()
	_check(win.has_point(cursor.cursor_position()), "the cursor starts inside the inventory")
	var stick := InputEventJoypadMotion.new()
	stick.axis = JOY_AXIS_LEFT_X
	stick.axis_value = -1.0
	Input.parse_input_event(stick)
	var start_x := cursor.cursor_position().x
	for i in 40:
		await get_tree().process_frame
	_check(cursor.cursor_position().x < start_x - 20.0, "the left stick moves the cursor")
	_check(win.grow(1.0).has_point(cursor.cursor_position()), "the cursor can't leave the inventory window")
	stick.axis_value = 0.0
	Input.parse_input_event(stick)
	game.select_slot(0)
	for i in 4:
		await get_tree().process_frame
	var inv_cell: Control = null
	for c: Node in main.hud._grid.get_children():
		if c.has_meta("item") and not c.is_queued_for_deletion():
			inv_cell = c
			break
	if inv_cell == null:
		_check(false, "the inventory has something to pick")
		inv_cell = main.hud._inventory_panel
	var want: StringName = inv_cell.get_meta("item", &"")
	cursor.move_to(inv_cell.get_global_rect().get_center())
	for down in [true, false]:
		var a := InputEventJoypadButton.new()
		a.button_index = JOY_BUTTON_A
		a.pressed = down
		Input.parse_input_event(a)
		await get_tree().process_frame
	_check(want != &"" and game.held() == want, "A on a slot picks it into the hotbar (%s)" % [want])
	_check(player.is_on_floor() or player.velocity.y <= 0.1, "A with the cursor doesn't jump")
	main.hud.toggle_inventory()
	await get_tree().process_frame
	_check(not cursor.is_active(), "the cursor hides when the inventory closes")
	Controls.pretend_controller = false
	game.set_mode(mode_before)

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
	# Give the test a flat patch of ground with open air, so the random world
	# (a cliff edge, a tree, a wandering cow) can't get in the way.
	var pad: Vector3i = world.cell_of(player.global_position)
	for x in range(-4, 5):
		for z in range(-4, 5):
			world.set_block(pad + Vector3i(x, -1, z), TerrainGenerator.Block.STONE)
			for y in range(0, 4):
				world.set_block(pad + Vector3i(x, y, z), TerrainGenerator.Block.AIR)
	for a in world.herd.get_children():
		a.queue_free()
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
		var pc: Vector3i = main._place_cell(hit, main._kind(hit)) if not hit.is_empty() else Vector3i.ZERO
		print("  (placing at pitch %.2f: aimed at %s, cell %s, held %s, solid %s, piece %s, touches player %s, block %s)" % [pitch, main._kind(hit), pc, game.held(), world.is_solid_cell(pc), world.build.has_piece(pc), main._touches_player(pc, 1), world.block_at(pc) if world.has_method("block_at") else "?"])
	var placed := world.build.cells.size() > 0
	_check(placed, "placing a brick block works")

	# Creative breaking is quick but still shows the block cracking.
	if placed:
		var before_count: int = world.build.cells.size()
		var aim: Dictionary = main._ray_from_center()
		if main._kind(aim) == "build":
			main._hold = { "source": "pad", "key": "", "progress": 0.0 }
			main._update_hold(0.05)
			var cracked: bool = main._crack.visible
			for i in 12:
				main._update_hold(0.016)
			main._end_hold()
			_check(cracked, "in creative a block still shows its crack while breaking")
			_check(world.build.cells.size() == before_count - 1, "in creative a block breaks in a moment")
	_check(game.chops_needed() == 1, "in creative one hit knocks a tree down, even without an axe")
	_check(main.USE_REPEAT <= 0.21, "holding Use places a block every 0.2 s, like Minecraft")
	# Placing the Minecraft way: a corner hit never goes diagonal; slabs go in
	# the top half against a ceiling or the upper half of a side; a slab on a
	# matching slab makes a full block.
	_check(main._face({ "normal": Vector3(0.7, 0.71, 0.0) }) == Vector3i(0, 1, 0), "a corner hit picks one face, never a diagonal")
	_check(main._wants_top({ "normal": Vector3.DOWN, "position": Vector3(0, 5.0, 0) }), "a slab placed under a ceiling goes in the top half")
	_check(main._wants_top({ "normal": Vector3.RIGHT, "position": Vector3(0, 5.8, 0) }) and not main._wants_top({ "normal": Vector3.RIGHT, "position": Vector3(0, 5.2, 0) }), "the side's upper or lower half picks the slab's half")
	var sc0: Vector3i = world.cell_of(player.global_position) + Vector3i(4, 3, 4)
	world.build.place(sc0, &"planks_slab", 0)
	_check(main._merge_slab({ "position": Vector3(sc0) + Vector3(0.5, 0.5, 0.5), "normal": Vector3.UP }, "build", &"planks_slab") and world.build.item_at(sc0) == &"planks_block", "a slab on a slab makes a full block")
	world.build.remove(sc0)
	world.build.place(sc0, &"planks_stairs", 1, true)
	_check(world.build.is_top(sc0), "stairs can go upside down")
	var flipped: AABB = main._piece_bounds(sc0)
	_check(flipped.position.y > sc0.y - 0.01 and flipped.end.y < sc0.y + 1.01, "upside-down stairs stay inside their block")
	world.build.remove(sc0)
	world.build.place(sc0, &"planks_slab", 0, true)
	var slab_box: AABB = main._piece_bounds(sc0)
	_check(absf(slab_box.size.y - 0.5) < 0.02 and slab_box.position.y > sc0.y + 0.45, "a top slab sits in the upper half, and its outline is half height")
	world.build.remove(sc0)
	# Crouching on the edge of a lone block keeps you from stepping off.
	var perch: Vector3i = world.cell_of(player.global_position) + Vector3i(0, 8, 0)
	world.build.place(perch, &"planks_block", 0)
	var was_flying: bool = player.flying
	player.flying = false
	player.global_position = Vector3(perch) + Vector3(0.5, 1.05, 0.5)
	player.velocity = Vector3.ZERO
	for i in 30:
		await get_tree().physics_frame
	player.crouching = true
	player.velocity = Vector3(4.0, 0.0, 0.0)
	player.global_position.x = float(perch.x) + 0.95
	player._keep_on_edge(0.1)
	_check(player.is_on_floor() and player.velocity.x == 0.0, "crouching stops you walking off an edge")
	player.crouching = false
	world.build.remove(perch)
	player.flying = was_flying
	for i in 60:
		await get_tree().physics_frame
	# The camera can look straight down, and turns with no smoothing.
	var yaw0: float = cam.yaw
	cam.look(Vector2(100, 0))
	_check(absf(angle_difference(yaw0, cam.yaw)) > 0.2, "dragging turns the view right away")
	cam.look(Vector2(0, 10000))
	_check(cam.pitch < -1.55, "you can look straight down")
	cam.pitch = -0.6
	cam.yaw = yaw0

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
