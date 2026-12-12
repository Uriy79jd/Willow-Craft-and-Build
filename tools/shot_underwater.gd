extends Node
## Takes a picture from inside the game with your head under water.
func _ready() -> void:
	_run.call_deferred()
func _run() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 760))
	get_tree().root.size = Vector2i(1280, 760)
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 90:
		await get_tree().physics_frame
	var world: World = main.world
	var player: Player = main.player
	var p := world.cell_of(player.global_position)
	var found := Vector3i(0, -999, 0)
	for r in range(0, 120, 2):
		for dx in range(-r, r + 1, 2):
			for dz in [-r, r]:
				for c in [Vector3i(p.x + dx, 0, p.z + dz), Vector3i(p.x + dz, 0, p.z + dx)]:
					var top := world.top_at(c.x, c.z)
					var cell := Vector3i(c.x, top + 2, c.z)
					if world.water_at(cell) > 0 and world.water_at(cell + Vector3i.UP * 2) > 0:
						found = cell
						break
				if found.y != -999: break
			if found.y != -999: break
		if found.y != -999: break
	print("water at ", found)
	if found.y == -999:
		get_tree().quit()
		return
	player.global_position = Vector3(found) + Vector3(0.5, 0.0, 0.5)
	for i in 40:
		await get_tree().physics_frame
	print("swimming ", player.swimming, " cam ", main.camera.global_position, " under ", world.is_water(get_viewport().get_camera_3d().global_position))
	for i in 20:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/shots/underwater.png")
	print("saved")
	get_tree().quit()
