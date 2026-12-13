extends Node
## Pictures of the night for previews: monsters at dusk with the hearts and
## hunger bar, the moon and stars, and the death screen.
##   godot tools/night_shot.tscn -- out_prefix [seed]

func _ready() -> void:
	_run.call_deferred()


func _save(path: String) -> void:
	for i in 30:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(path)
	print("saved ", path)


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "/tmp/night"
	get_window().size = Vector2i(1600, 900)
	Game.world_seed = int(args[1]) if args.size() > 1 else 4242
	var main: Node = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 240:
		await get_tree().physics_frame
	var world: World = main.get("world")
	var player: Player = main.get("player")
	var cam: CameraRig = main.get("camera")
	var day: DayCycle = main.get("day_cycle")
	var vitals: Vitals = main.get("vitals")
	var monsters: Monsters = main.get("monsters")
	monsters.enabled = false
	monsters.clear()
	world.herd.set_process(false)
	Game.set_mode(Game.Mode.SURVIVAL)
	player.flying = false
	day.paused = true
	day.set_time(13300.0)
	vitals.health = 15.0
	vitals.food = 13.0
	vitals.changed.emit()
	cam.yaw = 0.0
	cam.pitch = -0.12
	var p := player.global_position
	# Clear trees in front so the monsters show.
	var base := world.chunk_coord(p)
	for cx in range(-2, 3):
		for cz in range(-2, 3):
			for cy in range(-2, 3):
				var chunk := world.chunk_at(base + Vector3i(cx, cy, cz))
				if chunk == null:
					continue
				for i in range(chunk.trees.size() - 1, -1, -1):
					if chunk.trees[i].get("felled", false):
						continue
					var o := chunk.tree_world_transform(i).origin
					var flat := Vector2(o.x - p.x, o.z - p.z)
					if flat.length() < 18.0 and flat.y < 2.0:
						chunk.remove_tree(i)
	var made: Array = []
	for s in [["zombie", Vector3(-1.4, 0, -5.5)], ["skeleton", Vector3(2.2, 0, -8.5)], ["zombie", Vector3(4.5, 0, -11.0)]]:
		var at: Vector3 = p + s[1]
		var m := Monster.new()
		m.setup(s[0], world, player, vitals, day)
		monsters.add_child(m)
		m.global_position = Vector3(at.x, world.top_at(floori(at.x), floori(at.z)) + 1.05, at.z)
		made.append(m)
	for i in 40:
		await get_tree().physics_frame
	for m in made:
		m.set_physics_process(false)
	await _save(out + "_monsters.png")

	# The moon and stars.
	for m in made:
		m.queue_free()
	day.set_time(16200.0)
	var moon := -day.sun_direction()
	cam.yaw = atan2(-moon.x, -moon.z)
	cam.pitch = clampf(asin(moon.y) - 0.15, -1.2, 1.2)
	player.global_position += Vector3.UP * 0.01
	await _save(out + "_moon.png")

	# The death screen.
	day.set_time(13300.0)
	cam.yaw = 0.0
	cam.pitch = -0.12
	vitals.damage(100.0, null, "was slain by a zombie")
	for i in 60:
		await get_tree().physics_frame
	await _save(out + "_death.png")
	get_tree().quit()
