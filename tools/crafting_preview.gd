extends Node
## Takes a picture of a menu over the real game, for previews:
##   godot --rendering-method gl_compatibility tools/crafting_preview.tscn -- out.png [0 pause|1 inventory|2|3 crafting]

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "user://crafting.png"
	var size := int(args[1]) if args.size() > 1 else 3
	get_window().size = Vector2i(1600, 740)
	var main: Node = load("res://scenes/main.tscn").instantiate()
	add_child(main)
	for item: String in ["planks_block:14", "sticks:9", "wood:6", "leaves:12", "apples:3", "stone:10",
			"sand:6", "glass_clear_block:4", "iron_ore:5", "coal:4", "copper_ore:2"]:
		var bits := item.split(":")
		Game.add_item(StringName(bits[0]), int(bits[1]))
	await get_tree().create_timer(4.0).timeout
	var hud: Hud = main.get("hud")
	if size >= 4:
		# Just the game, holding something: 4 = arg 2 item id.
		var item := StringName(args[2]) if args.size() > 2 else &"iron_pickaxe"
		Game.add_item(item, 1)
		Game.set_slot(0, item)
		Game.select_slot(0)
		if size == 5:
			main.get("player").punch()
			for i in 6:
				await get_tree().process_frame
	elif size == 0:
		hud.toggle_menu()
	elif size == 1:
		hud.call("toggle_inventory") if hud.has_method("toggle_inventory") else null
	else:
		hud.open_crafting(size)
	for r: Dictionary in (Recipes.all() if size in [2, 3] else []):
		if r["makes"] == ("door" if size == 3 else "sticks"):
			hud.crafting._use_recipe(r)
			break
	for i in 10:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("saved ", out)
	get_tree().quit()
