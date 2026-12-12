extends Node
## Screenshots of the in-game screens: the hotbar, the inventory, the crafting
## grid and the pause menu.
##   godot tools/ui_shot.tscn -- out_prefix

func _ready() -> void:
	_run.call_deferred()


func _shot(path: String) -> void:
	for i in 6:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(path)
	print("saved ", path)


func _run() -> void:
	var out: String = OS.get_cmdline_user_args()[0]
	get_window().size = Vector2i(1560, 720) # about an iPhone's shape
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	await get_tree().create_timer(4.0).timeout
	var hud: Hud = main.hud
	Game.set_mode(Game.Mode.SURVIVAL)
	for id: StringName in [&"planks_block", &"brick_block", &"cobblestone", &"wood", &"apples", &"stone_pickaxe", &"daisy", &"sand", &"leaves"]:
		if not Items.get_item(id).is_empty():
			Game.add_item(id, 12)
	for i in Game.HOTBAR_SIZE:
		pass
	main.camera.pitch = -0.25
	await _shot(out + "_hud.png")
	hud.toggle_inventory("build")
	await _shot(out + "_inventory.png")
	hud.toggle_inventory()
	Game.set_mode(Game.Mode.CREATIVE)
	hud.toggle_inventory("build")
	await _shot(out + "_creative.png")
	hud.toggle_inventory()
	hud.open_crafting(3)
	await _shot(out + "_crafting.png")
	hud.crafting.close()
	hud.toggle_menu()
	await _shot(out + "_pause.png")
	get_tree().quit()
