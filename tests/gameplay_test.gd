extends Node
## Plays the main scene without a screen and checks the core actions work:
## standing on the ground, digging, placing a block, shaking and chopping a tree.
##   godot --headless tests/gameplay_test.tscn   (exit code 1 if anything fails)

var _fails := 0


const USE_REPEAT_FOR_TEST := 0.2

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
	# No monsters wandering into the other checks (the life checks bring their own).
	main.monsters.enabled = false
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
	# (Find a dry spot: the animals above can push you near a pond.)
	var gcell: Vector3i
	for off in [Vector3i(5, 0, 5), Vector3i(-5, 0, 5), Vector3i(5, 0, -5), Vector3i(-5, 0, -5), Vector3i(9, 0, 0), Vector3i(0, 0, 9)]:
		gcell = world.cell_of(player.global_position) + off
		gcell.y = world.top_at(gcell.x, gcell.z) + 1
		if world.water_at(gcell) > 0 or world.build.has_piece(gcell):
			continue
		world.set_block(gcell + Vector3i.DOWN, TerrainGenerator.Block.GRASS)
		world.break_plant(gcell)
		if world.plant(gcell, "tall_grass"):
			break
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
	var kind: String = main._kind(hit)
	# A tree or rock can stand right in front after the bee chase; turn until
	# the crosshair is on plain ground.
	for turn in 8:
		if kind == "ground":
			break
		print("  (aim hit %s at %s, player at %s; turning)" % [kind, hit.get("position"), player.global_position])
		cam.yaw += PI / 4.0
		for i in 3:
			await get_tree().process_frame
		hit = main._ray_from_center()
		kind = main._kind(hit)
	_check(not hit.is_empty(), "the crosshair finds something in reach")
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
	_check(is_equal_approx(game.mine_time(&"soil"), 0.75), "dirt by hand takes 0.75 s, like Minecraft (%.2f s)" % game.mine_time(&"soil"))
	_check(is_equal_approx(game.mine_time(&"soil", true), 0.9), "a grass block by hand takes 0.9 s, like Minecraft (%.2f s)" % game.mine_time(&"soil", true))
	_check(is_equal_approx(game.mine_time(&"soil", false, 5.0), 3.75), "breaking in mid-air is 5 times slower (%.2f s)" % game.mine_time(&"soil", false, 5.0))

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
	main.hud._show_touch_buttons()
	_check(not main.hud._jump.visible and not main.hud._crouch.visible and not main.hud._place.visible, "Jump, Crouch and Place hide with a controller")
	Controls.pretend_controller = false
	main.hud._show_touch_buttons()
	_check(main.hud._jump.visible and main.hud._crouch.visible and main.hud._place.visible, "Jump, Crouch and Place come back without a controller")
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
			landed = world.is_solid_cell(Vector3i(sc.x, y - 1, sc.z)) or world.build.item_at(Vector3i(sc.x, y - 1, sc.z)) != &""
			break
	_check(world.block_at(sc) == TerrainGenerator.Block.AIR and landed, "sand falls down to the ground (still there: %s, landed: %s)" % [world.block_at(sc) != TerrainGenerator.Block.AIR, landed])

	# A vein of ore comes out together.
	var v0: Vector3i = world.cell_of(player.global_position) + Vector3i(-3, -6, -3)
	for c in [v0, v0 + Vector3i(1, 0, 0), v0 + Vector3i(1, 1, 0), v0 + Vector3i(2, 1, 1)]:
		world.set_block(c, TerrainGenerator.Block.IRON)
	_check(world.ore_vein(v0).size() >= 4, "touching iron blocks count as one vein (%d)" % world.ore_vein(v0).size())

	# Stone breaks slowly by hand and drops nothing, like Minecraft.
	_check(is_equal_approx(game.mine_time(&"stone"), 7.5) and not game.mine_drops(&"stone"), "stone by hand takes 7.5 s and drops nothing (%.2f s)" % game.mine_time(&"stone"))
	game.add_item(&"wood_pickaxe", 1)
	game.set_slot(0, &"wood_pickaxe")
	game.select_slot(0)
	_check(is_equal_approx(game.mine_time(&"stone"), 1.15) and game.mine_drops(&"stone"), "a wooden pickaxe mines stone in 1.15 s (%.2f s)" % game.mine_time(&"stone"))
	_check(is_equal_approx(game.mine_time(&"iron_ore"), 7.5) and not game.mine_drops(&"iron_ore"), "iron ore needs a stone pickaxe to drop (%.2f s)" % game.mine_time(&"iron_ore"))
	_check(is_equal_approx(game.build_break_time(&"planks_block"), 3.0), "planks by hand take 3 s, like Minecraft (%.2f s)" % game.build_break_time(&"planks_block"))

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

	# Creative breaking is instant, like Minecraft.
	if placed:
		var before_count: int = world.build.cells.size()
		var aim: Dictionary = main._ray_from_center()
		if main._kind(aim) == "build":
			main._hold = { "source": "pad", "key": "", "progress": 0.0 }
			main._update_hold(0.016)
			_check(world.build.cells.size() == before_count - 1, "in creative a block breaks the moment you press, like Minecraft")
			main._update_hold(0.016)
			_check(main._hold.get("pause", 0.0) > 0.1 and main._hold.get("pause", 0.0) < 0.2, "and the next one goes 0.15 s later while you hold")
			main._end_hold()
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

	await _check_beds_saplings_rocks_water(world, player, game)
	await _check_line_placing_and_steps(main, world, player, game)
	await _check_feel(main, world, player, game)
	await _check_life(main, world, player, game)

	print("%d failed" % _fails)
	get_tree().quit(1 if _fails > 0 else 0)


func _check_beds_saplings_rocks_water(world: World, player: Player, game: Node) -> void:
	var feet: Vector3i = world.cell_of(player.global_position)
	var gx := feet.x + 3
	var gz := feet.z + 3
	var gy := world.top_at(gx, gz) + 1

	# Beds: two cells long, and two side by side join into a double.
	var spot := Vector3i(gx, gy + 8, gz)
	_check(world.build.place(spot, &"bed", 0), "a bed can be placed")
	_check(world.build.item_at(spot + BuildGrid.back_of(0)) == &"bed", "a bed fills two cells")
	_check(world.build.bed_pair(spot) == "", "a lone bed is a single bed")
	var spot2 := spot + BuildGrid.right_of(0)
	world.build.place(spot2, &"bed", 0)
	_check(world.build.bed_pair(spot) == "pair_r" and world.build.bed_pair(spot2) == "pair_l", "two beds side by side join into a double bed")
	_check(Blocks.model_mesh(&"bed", "pair_r") != null and Blocks.model_mesh(&"bed", "pair_l") != null, "the double bed halves have models")
	world.build.remove(spot2)
	world.build.remove(spot)
	_check(not world.build.has_piece(spot + BuildGrid.back_of(0)), "taking a bed away clears both cells")

	# Saplings: creative puts a grown tree down at once; survival grows one.
	# Earlier checks build and dig near the feet, so find open ground a bit away.
	var open: Array[Vector3i] = []
	for dx in range(6, 30, 3):
		for dz in [-12, 12]:
			var c := Vector3i(feet.x + dx, world.top_at(feet.x + dx, feet.z + dz) + 1, feet.z + dz)
			if world.can_grow_tree(c) and world.water_at(c) == 0:
				open.append(c)
	_check(open.size() >= 2, "there is open ground for trees (%d spots)" % open.size())
	if open.size() < 2:
		return
	var saved_before: int = world.save_state()["planted_trees"].size()
	_check(world.plant_tree(open[0], "oak"), "creative: a sapling becomes a full tree at once")
	_check(world.save_state()["planted_trees"].size() == saved_before + 1, "a planted tree is saved")
	# A sapling needs soil under it (not sand), so pick a spot that has it.
	var sap := open[1]
	for c: Vector3i in open.slice(1):
		world.break_plant(c)
		if world.can_plant(c, "birch_sapling"):
			sap = c
			break
	world.break_plant(sap)
	if world.plant(sap, "birch_sapling"):
		_check(world.plant_at(sap) == "birch_sapling", "a birch sapling can be planted")
		world._grow_saplings(1000.0)
		_check(world.plant_at(sap) == "" and world.save_state()["planted_trees"].size() == saved_before + 2, "a sapling grows into a tree over time")
	else:
		_check(world.can_grow_tree(sap) == false, "a sapling can be planted on open ground")

	# Rocks on the ground break.
	var rock_hit := {}
	var space := player.get_world_3d().direct_space_state
	for c in world.get_children():
		if not (c is TerrainChunk) or not rock_hit.is_empty():
			continue
		for child in c.get_children():
			if child is StaticBody3D and child.name == "Props":
				for shape in child.get_children():
					if shape.get_meta(&"rock_key", "") != "":
						var at: Vector3 = child.global_transform * (shape as CollisionShape3D).position
						var q := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 3.0, at - Vector3.UP, 4)
						rock_hit = space.intersect_ray(q)
						if not rock_hit.is_empty() and world.is_rock_hit(rock_hit):
							break
						rock_hit = {}
	if not rock_hit.is_empty():
		_check(world.break_rock(rock_hit) != null, "a ground rock can be broken")
		await get_tree().physics_frame
		var again := space.intersect_ray(PhysicsRayQueryParameters3D.create(rock_hit["position"] + Vector3.UP * 2.0, rock_hit["position"] - Vector3.UP * 0.5, 4))
		_check(again.is_empty() or not world.is_rock_hit(again), "a broken rock is gone")
		_check(world.save_state()["removed_rocks"].size() > 0, "broken rocks are saved")
	else:
		print("  (no rock near the start to test)")

	# Wood from trees is a block you can place, and still makes planks.
	_check(Items.is_placeable(&"wood") and Blocks.is_full_block(&"wood"), "wood from trees is a block you can place")
	var wood_spot := Vector3i(gx - 5, world.top_at(gx - 5, gz) + 1, gz)
	if world.build.place(wood_spot, &"wood", 0):
		_check(world.build.remove(wood_spot) == &"wood", "a placed wood block breaks back into wood")

	# Water bucket: pour a block of water, scoop it back up.
	var pour := Vector3i(gx - 3, world.top_at(gx - 3, gz) + 1, gz)
	for dx in 8:
		var c := Vector3i(gx - 3 - dx, world.top_at(gx - 3 - dx, gz) + 1, gz)
		if world.water_at(c) == 0 and world.water_at(c + Vector3i.DOWN) == 0 and not world.build.has_piece(c):
			pour = c
			break
	_check(world.pour_water(pour) and world.water_at(pour) == TerrainGenerator.WATER_SOURCE, "a water bucket pours water")
	_check(world.take_water(pour) and world.water_at(pour) == 0, "a bucket scoops water up")
	game.set_mode(Game.Mode.SURVIVAL)
	game.add_item(&"bucket", 1)
	game.set_slot(0, &"bucket")
	game.select_slot(0)
	game.swap_held(&"water_bucket")
	_check(game.held() == &"water_bucket" and game.count(&"bucket") == 0, "filling a bucket turns it into a water bucket")
	game.swap_held(&"bucket")
	_check(game.held() == &"bucket" and game.count(&"water_bucket") == 0, "pouring it out gives the empty bucket back")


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


func _check_line_placing_and_steps(main: Node, world: World, player: Player, game: Node) -> void:
	game.set_mode(Game.Mode.CREATIVE)
	var feet: Vector3i = world.cell_of(player.global_position)
	var h := world.top_at(feet.x, feet.z) + 30
	var base := Vector3i(feet.x, h, feet.z)

	# Placing, the Minecraft way: one tap is one block on the face you aim at;
	# holding repeats every 0.2 s, on whatever face you aim at (Java).
	world.build.place(base, &"concrete_block", 0)
	game.set_slot(0, &"stone_bricks_block")
	game.select_slot(0)
	player.flying = true
	player.velocity = Vector3.ZERO
	player.global_position = Vector3(base) + Vector3(0.5, -1.1, -3.5)
	main.camera.pitch = 0.0
	var hit: Dictionary = {}
	for yaw in [0.0, PI, PI * 0.5, -PI * 0.5]:
		main.camera.yaw = yaw
		for i in 4:
			await get_tree().physics_frame
			await get_tree().process_frame
		hit = main._ray_from_center()
		if main._kind(hit) == "build":
			break
	print("  (placing test: camera at %s looking %s)" % [main.camera.global_position, -main.camera.global_basis.z])
	var count_before: int = world.build.cells.size()
	main._line = {}
	main._use_timer = 0.0
	_check(main._kind(hit) == "build", "aiming straight at a block (%s, %s)" % [main._kind(hit), hit.get("position", "none")])
	var face: Vector3i = main._face(hit) if not hit.is_empty() else Vector3i(0, 0, -1)
	main._tap_place(hit)
	_check(world.build.cells.size() == count_before + 1 and world.build.item_at(base + face) == &"stone_bricks_block", "one tap places exactly one block, on the face you aim at")
	await get_tree().physics_frame
	main._use_timer = 0.1
	main._held_place(main._ray_from_center())
	_check(world.build.cells.size() == count_before + 1, "holding place waits 0.2 s before the next block")
	main._use_timer = 0.0
	main._held_place(main._ray_from_center())
	_check(world.build.cells.size() == count_before + 2 and world.build.item_at(base + face * 2) == &"stone_bricks_block", "after 0.2 s held, the next block goes on the same face")
	await get_tree().physics_frame
	var side_hit: Dictionary = main._ray_from_center().duplicate()
	var side_n := Vector3.UP if face.y == 0 else Vector3.RIGHT
	var side_cell := base + face * 2
	if not side_hit.is_empty():
		side_hit["normal"] = side_n
		side_hit["position"] = Vector3(side_cell) + Vector3(0.5, 0.5, 0.5) + side_n * 0.5
	main._use_timer = 0.0
	if not side_hit.is_empty():
		main._held_place(side_hit)
	_check(world.build.cells.size() == count_before + 3 and world.build.item_at(side_cell + Vector3i(side_n)) == &"stone_bricks_block", "a held run places on whatever face you sweep onto, like Java")
	main.camera.pitch = 1.55
	await get_tree().process_frame
	await get_tree().process_frame
	main._use_timer = 0.0
	var sky_hit: Dictionary = main._ray_from_center()
	main._held_place(sky_hit)
	main._tap_place({})
	_check(world.build.cells.size() == count_before + 3, "aiming at the sky places nothing (%d new, aim %s %s)" % [world.build.cells.size() - count_before, main._kind(sky_hit), sky_hit.get("position", "")])
	main._line = {}
	player.flying = false

	# Thin walls and panes join up like Minecraft's glass panes.
	var tw := base + Vector3i(-6, 0, 0)
	world.build.place(tw, &"glass_clear_pane", 0)
	world.build.place(tw + Vector3i(-1, 0, 0), &"glass_clear_pane", 0)
	world.build.place(tw + Vector3i(0, 0, 1), &"glass_clear_pane", 1)
	_check(world.build.thin_shape(tw, 0)[0] == "thin_12", "a pane in a corner joins the panes on both sides (%s)" % world.build.thin_shape(tw, 0)[0])
	var dw := base + Vector3i(-6, 0, -4)
	world.build.place(dw, &"drywall_wall", 0)
	world.build.place(dw + Vector3i(0, 0, -1), &"brick_block", 0)
	_check(world.build.thin_shape(dw, 0) == ["", 1], "a thin drywall wall turns to meet a brick block beside it")

	# Steps: walk up slabs and stairs without stopping or jumping.
	var sx := feet.x + 10
	var start := Vector3i(sx, h + 10, feet.z)
	for z in range(0, -12, -1):
		for x in range(-1, 2):
			world.build.place(start + Vector3i(x, 0, z), &"concrete_block", 0)
	# A slab, a full block, a slab on top, then a run of stairs.
	for x in range(-1, 2):
		world.build.place(start + Vector3i(x, 1, -3), &"planks_slab", 0)
		world.build.place(start + Vector3i(x, 1, -4), &"concrete_block", 0)
		world.build.place(start + Vector3i(x, 1, -5), &"concrete_block", 0)
		world.build.place(start + Vector3i(x, 2, -5), &"planks_slab", 0)
		for z in range(-6, -12, -1):
			world.build.place(start + Vector3i(x, 1, z), &"concrete_block", 0)
		world.build.place(start + Vector3i(x, 2, -6), &"planks_stairs", 2)
		for z in range(-7, -12, -1):
			world.build.place(start + Vector3i(x, 2, z), &"concrete_block", 0)
	for i in 4:
		await get_tree().process_frame
	player.auto_jump = false
	player.global_position = Vector3(start) + Vector3(0.5, 1.05, -0.5)
	player.velocity = Vector3.ZERO
	await get_tree().physics_frame
	player.walk_to(Vector3(start) + Vector3(0.5, 3.0, -10.5), 0.3)
	var t := 0.0
	var slowest := 99.0
	var max_jump_v := 0.0
	while t < 6.0 and player.global_position.z > start.z - 10.0:
		await get_tree().physics_frame
		t += 1.0 / Engine.physics_ticks_per_second
		if t > 0.6 and player.global_position.z > start.z - 9.0:
			slowest = minf(slowest, Vector2(player.velocity.x, player.velocity.z).length())
		max_jump_v = maxf(max_jump_v, player.velocity.y)
	player.cancel_walk()
	player.auto_jump = true
	_check(player.global_position.y > start.y + 2.9, "walking up a slab, a block, a slab and stairs gets to the top (y %.2f)" % (player.global_position.y - start.y))
	_check(t < 4.0, "without getting stuck (%.1f s for 10 blocks)" % t)
	_check(slowest > player.walk_speed * 0.6, "and without slowing at each step (slowest %.2f m/s)" % slowest)
	_check(max_jump_v < 1.0, "it steps up, no jumping (%.2f)" % max_jump_v)


## Building shows at once, flying glides, the view widens, and your arm shows.
func _check_feel(main: Node, world: World, player: Player, game: Node) -> void:
	var space := player.get_world_3d().direct_space_state
	# A dug block is gone by the next frame (no waiting on a worker thread).
	game.set_mode(Game.Mode.SURVIVAL)
	player.flying = false
	var feet: Vector3i = world.cell_of(player.global_position)
	var gx := feet.x + 2
	var gz := feet.z - 2
	var top := world.top_at(gx, gz)
	var cell := Vector3i(gx, top, gz)
	await get_tree().physics_frame
	world.set_block(cell, TerrainGenerator.Block.AIR)
	await get_tree().process_frame
	await get_tree().physics_frame
	var q := PhysicsRayQueryParameters3D.create(Vector3(cell) + Vector3(0.5, 3.0, 0.5), Vector3(cell) + Vector3(0.5, -3.0, 0.5), 1)
	var down := space.intersect_ray(q)
	_check(not down.is_empty() and (down["position"] as Vector3).y < float(top) + 0.1, "a dug block is gone the very next frame (ray lands at %s, top was %d)" % [down.get("position", "nothing"), top + 1])
	world.set_block(cell, TerrainGenerator.Block.DIRT)
	await get_tree().process_frame
	await get_tree().physics_frame
	down = space.intersect_ray(q)
	_check(not down.is_empty() and (down["position"] as Vector3).y > float(top) + 0.9, "a placed block is solid the very next frame")

	# A built piece is drawn and solid the next frame too.
	var bc := Vector3i(gx, top + 6, gz)
	world.build.place(bc, &"planks_block", 0)
	await get_tree().process_frame
	await get_tree().physics_frame
	var bq := PhysicsRayQueryParameters3D.create(Vector3(bc) + Vector3(0.5, 3.0, 0.5), Vector3(bc) + Vector3(0.5, -0.5, 0.5), 8)
	var bh := space.intersect_ray(bq)
	_check(not bh.is_empty() and (bh["position"] as Vector3).y > float(bc.y) + 0.9, "a placed piece is solid the very next frame")
	var region: Vector2i = world.build.region_of(bc)
	var shapes_before: int = (world.build._bodies[region] as Node).get_child_count()
	world.build.place(bc + Vector3i(0, 0, 1), &"planks_block", 0)
	world.build.flush()
	var shapes_after: int = (world.build._bodies[region] as Node).get_child_count()
	_check(shapes_after == shapes_before + 1, "placing one piece adds one collision box, without remaking the rest (%d -> %d)" % [shapes_before, shapes_after])
	world.build.remove(bc + Vector3i(0, 0, 1))
	world.build.remove(bc)
	world.build.flush()

	# Flying: Minecraft's speed, gliding to a stop.
	game.set_mode(Game.Mode.CREATIVE)
	player.global_position = Vector3(feet) + Vector3(0.5, 40.0, 0.5)
	player.flying = true
	player.move_input = Vector2(0, -0.85)
	player.sprinting = false
	for i in 150:
		await get_tree().physics_frame
	var flat := Vector2(player.velocity.x, player.velocity.z).length()
	_check(absf(flat - 10.92 * 0.85) < 0.5, "flying is Minecraft's 10.9 blocks a second at full speed (%.2f at 85%% push)" % flat)
	_check(main.camera.fov > 70.0 * 1.05, "the view widens while flying (%.1f)" % main.camera.fov)
	player.move_input = Vector2(0, -1)
	for i in 150:
		await get_tree().physics_frame
	flat = Vector2(player.velocity.x, player.velocity.z).length()
	_check(absf(flat - 21.6) < 1.0, "sprint-flying is about 21.6 blocks a second (%.2f)" % flat)
	var before := flat
	player.move_input = Vector2.ZERO
	for i in 6:
		await get_tree().physics_frame
	flat = Vector2(player.velocity.x, player.velocity.z).length()
	_check(flat > before * 0.5 and flat < before * 0.95, "letting go while flying drifts to a stop, not dead (%.2f after 0.1 s)" % flat)
	player.flying = false

	# Empty hand: your own arm shows in first person; a swing is quick.
	game.set_slot(0, &"")
	game.select_slot(0)
	await get_tree().process_frame
	await get_tree().process_frame
	var held: HeldItem = main.camera.held
	_check(held._arm.visible and held._arm.get_child_count() > 0, "with nothing in your hand your arm shows in first person")
	held.swing()
	for i in 8:
		await get_tree().process_frame
	var t0 := Time.get_ticks_msec()
	while held.is_swinging() and Time.get_ticks_msec() - t0 < 1000:
		await get_tree().process_frame
	_check(Time.get_ticks_msec() - t0 < 400, "a swing is over in about 6 ticks")


## Waits a stretch of game time (physics ticks), however slow the machine.
func _wait(seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		await get_tree().physics_frame


func _check_life(main: Node, world: World, player: Player, game: Node) -> void:
	var day: DayCycle = main.day_cycle
	var vitals: Vitals = main.vitals
	var monsters: Monsters = main.monsters
	monsters.enabled = false
	monsters.clear()
	game.set_mode(Game.Mode.SURVIVAL)
	player.flying = false
	var feet: Vector3i = world.cell_of(player.global_position)
	var home := Vector3i(feet.x + 3, world.top_at(feet.x + 3, feet.z + 3) + 1, feet.z + 3)
	player.global_position = Vector3(home) + Vector3(-1.5, 0.3, 0.5)
	for i in 20:
		await get_tree().physics_frame

	# Day and night.
	day.set_time(6000.0)
	var sun: DirectionalLight3D = main.get_node("Sun")
	var noon_light := sun.light_energy
	var noon_sky := (main.get_node("Environment") as WorldEnvironment).environment.ambient_light_energy
	_check(day.daylight() > 0.95 and noon_light > 1.0, "noon is bright, with the sun up (%.2f)" % noon_light)
	_check(not day.can_sleep(), "you can't sleep at noon")
	day.set_time(18000.0)
	_check(day.daylight() < 0.05 and sun.light_energy < 0.4, "midnight is dark, lit only by the moon (%.2f)" % sun.light_energy)
	_check((main.get_node("Environment") as WorldEnvironment).environment.ambient_light_energy < noon_sky, "the world is darker at night")
	_check(day.can_sleep(), "you can sleep at midnight")
	var t := day.time
	day.paused = false
	await _wait(1.0)
	_check(day.time - t > 15.0 and day.time - t < 25.0, "time passes at 20 ticks a second (%.1f in a second)" % (day.time - t))

	# A bed: tap it at night to sleep and wake at sunrise; it's your new home.
	world.build.place(home, &"bed", 0)
	world.build.flush()
	player.global_position = Vector3(home) + Vector3(-1.5, 0.3, 0.5)
	player.velocity = Vector3.ZERO
	await get_tree().physics_frame
	print("bed test: player at ", player.global_position, " bed at ", home, " item ", world.build.item_at(home), " time ", day.time)
	main._use_bed(home)
	_check(main._sleeping and player.frozen, "using a bed at night lies you down to sleep")
	await _wait(4.5)
	_check(not main._sleeping and day.time < 1500.0, "you wake up at sunrise (time %.0f)" % day.time)
	_check(main.bed_spawn == home, "the bed becomes your respawn point")
	_check(not player.frozen, "you can move again after waking")
	day.set_time(18000.0)
	var zombie := Monster.new()
	zombie.setup("zombie", world, player, vitals, day)
	monsters.add_child(zombie)
	zombie.global_position = Vector3(home) + Vector3(3.5, 0.5, 0.5)
	player.global_position = Vector3(home) + Vector3(-1.5, 0.3, 0.5)
	await get_tree().physics_frame
	main._use_bed(home)
	_check(not main._sleeping, "you can't sleep with a monster close by")
	if is_instance_valid(zombie):
		zombie.queue_free()
	await get_tree().physics_frame

	# Falling hurts 1 for every block past 3.
	vitals.reset()
	player.global_position = Vector3(home) + Vector3(-1.5, 9.0, 0.5)
	player.velocity = Vector3.ZERO
	await get_tree().physics_frame
	var start_y := player.global_position.y
	var landed := false
	for i in 400:
		await get_tree().physics_frame
		if player.is_on_floor() and i > 10:
			landed = true
			break
	await get_tree().physics_frame
	var expected := ceilf(start_y - player.global_position.y - 3.0)
	_check(landed and absf((20.0 - vitals.health) - expected) <= 1.0, "a fall hurts 1 for every block past 3 (fell %.1f, lost %.1f)" % [start_y - player.global_position.y, 20.0 - vitals.health])
	await _wait(0.6)
	var lost := 20.0 - vitals.health
	vitals.damage(1.0)
	_check(vitals.health == 20.0 - lost - 1.0, "a hit after the safe moment hurts")
	vitals.damage(0.5)
	_check(vitals.health == 20.0 - lost - 1.0, "a weaker hit during the safe moment does nothing")

	# Eating: hold Use with an apple; 1.6 s later it's gone and you're fuller.
	vitals.reset()
	vitals.food = 10
	vitals.saturation = 0.0
	game.add_item(&"apples", 2)
	game.set_slot(0, &"apples")
	game.select_slot(0)
	main._place_button = true
	await _wait(0.8)
	_check(main.camera.held.eating, "holding Place with food in hand eats it")
	_check(vitals.food == 10, "it isn't eaten until it's finished")
	await _wait(1.2)
	main._place_button = false
	await get_tree().physics_frame
	_check(vitals.food == 14 and game.count(&"apples") == 1, "an apple fills 4 hunger (food %d, apples left %d)" % [vitals.food, game.count(&"apples")])
	vitals.food = 20
	main._place_button = true
	await _wait(0.4)
	main._place_button = false
	_check(game.count(&"apples") == 1, "you can't eat when you're full")

	# Healing and starving.
	vitals.reset()
	vitals.health = 10.0
	vitals.saturation = 5.0
	await _wait(1.0)
	_check(vitals.health > 10.5, "full and fed, you heal quickly (%.1f)" % vitals.health)
	vitals.health = 5.0
	vitals.food = 0
	vitals.saturation = 0.0
	await _wait(4.4)
	_check(vitals.health == 4.0, "starving takes a point every 4 seconds (%.1f)" % vitals.health)
	vitals.health = 2.0
	await _wait(8.5)
	_check(vitals.health == 1.0, "starving stops at half a heart (%.1f)" % vitals.health)
	vitals.reset()
	_check(main.hud.vitals_bar.visible, "hearts and apples show in survival")

	# A zombie walks up and hits you; hit it back and it drops rotten flesh.
	zombie = Monster.new()
	zombie.setup("zombie", world, player, vitals, day)
	monsters.add_child(zombie)
	zombie.global_position = player.global_position + Vector3(4.0, 0.5, 0.0)
	await _wait(4.0)
	_check(vitals.health < 20.0, "a zombie comes and hurts you (health %.1f)" % vitals.health)
	vitals.reset()
	var hits := 0
	while is_instance_valid(zombie) and zombie.state != "dead" and hits < 40:
		if zombie.can_hurt():
			zombie.hurt(1.0, player.global_position)
			hits += 1
		await get_tree().physics_frame
	_check(hits == 20, "a zombie takes 20 hits by hand (%d)" % hits)
	await _wait(1.2)

	# A skeleton shoots arrows from a distance.
	vitals.reset()
	var skeleton := Monster.new()
	skeleton.setup("skeleton", world, player, vitals, day)
	monsters.add_child(skeleton)
	day.set_time(18000.0)
	var pc: Vector3i = world.cell_of(player.global_position)
	for d in [Vector2i(8, 0), Vector2i(-8, 0), Vector2i(0, 8), Vector2i(0, -8), Vector2i(6, 6), Vector2i(-6, -6)]:
		var sx: int = pc.x + d.x
		var sz: int = pc.z + d.y
		skeleton.global_position = Vector3(sx + 0.5, world.top_at(sx, sz) + 1.05, sz + 0.5)
		await get_tree().physics_frame
		if skeleton._can_see():
			break
	print("skeleton test: at ", skeleton.global_position, " player ", player.global_position, " sees ", skeleton._can_see())
	var arrows := 0
	for i in 6 * Engine.physics_ticks_per_second:
		await get_tree().physics_frame
		for c in world.get_parent().get_children() + monsters.get_children():
			if c is Arrow:
				arrows = maxi(arrows, 1)
	_check(arrows > 0, "a skeleton shoots arrows")
	_check(vitals.health < 20.0, "skeleton arrows hurt (health %.1f)" % vitals.health)
	skeleton.queue_free()

	# In daylight, out in the open, monsters catch fire.
	day.set_time(6000.0)
	vitals.reset()
	var sunny := Monster.new()
	sunny.setup("zombie", world, player, vitals, day)
	monsters.add_child(sunny)
	sunny.global_position = player.global_position + Vector3(0.0, 0.3, 0.0)
	await _wait(1.5)
	_check(sunny.burning > 0.0 or not sunny._sky_above(), "monsters burn in the sun (sky above: %s)" % sunny._sky_above())
	sunny.queue_free()

	# Death: you drop what you carry and come back at your bed.
	game.add_item(&"stone", 5)
	vitals.damage(40.0, null, "was slain by a zombie")
	await get_tree().physics_frame
	_check(vitals.dead and main.hud.is_dead_screen(), "running out of health shows the \"You died!\" screen")
	_check(game.count(&"stone") == 0 and game.count(&"apples") == 0, "dying drops everything you carry")
	await _wait(1.5)
	_check(game.count(&"stone") == 0, "you can't pick things back up while dead")
	main.hud.respawn()
	await get_tree().physics_frame
	_check(not vitals.dead and vitals.health == 20.0, "respawning brings you back at full health")
	var dist := player.global_position.distance_to(Vector3(home) + Vector3(0.5, 0, 0.5))
	_check(dist < 4.0, "you respawn beside your bed (%.1f away)" % dist)
	# Creative: nothing hurts.
	game.set_mode(Game.Mode.CREATIVE)
	_check(not vitals.damage(5.0), "nothing hurts you in creative")
	await get_tree().process_frame
	_check(not main.hud.vitals_bar.visible, "hearts and apples hide in creative")

	# Night spawning: monsters come out in the dark.
	game.set_mode(Game.Mode.SURVIVAL)
	day.set_time(18000.0)
	monsters.clear()
	await get_tree().physics_frame
	for i in 300:
		monsters._try_spawn()
		if monsters.count() > 0:
			break
	_check(monsters.count() > 0, "zombies and skeletons come out at night (%d)" % monsters.count())
	var near := false
	for m in monsters.all():
		near = near or m.global_position.distance_to(player.global_position) < Monsters.MIN_DIST - 0.5
	_check(not near, "monsters never appear right next to you")
	monsters.clear()
	day.set_time(1000.0)
	world.build.remove(home)
	game.set_mode(Game.Mode.CREATIVE)
