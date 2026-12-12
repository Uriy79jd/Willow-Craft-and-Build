extends Node
## A picture of the world's animals and critters for previews.
##   godot tools/life_shot.tscn -- out.png

func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "user://life.png"
	get_window().size = Vector2i(1600, 900)
	Game.world_seed = int(args[1]) if args.size() > 1 else 4242
	var main: Node = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 200:
		await get_tree().physics_frame
	var world: World = main.get("world")
	var player: Node3D = main.get("player")
	world.herd.set_process(false)
	var cam: CameraRig = main.get("camera")
	cam.yaw = 0.0
	cam.pitch = -0.2
	if cam.view == CameraRig.View.FIRST:
		cam.toggle_view()
	var p := player.global_position
	var spots := [["cow", Vector3(-3.4, 0, -5.0), 0.5], ["sheep", Vector3(-1.6, 0, -9.0), -0.4], ["pig", Vector3(2.8, 0, -4.6), -1.2], ["sheep", Vector3(1.6, 0, -8.0), 2.4]]
	for s in spots:
		var at: Vector3 = p + s[1]
		var top := world.top_at(floori(at.x), floori(at.z))
		var a := world.herd.spawn(s[0], Vector3(at.x, top + 1.05, at.z))
		a.rotation.y = s[2]
		a.set("_heading", s[2])
		a.set("state", "graze" if s[0] == "sheep" else "idle")
		a.set("_state_left", 99.0)
		# Grass nibbled around them.
		for dx in range(-1, 2):
			for dz in range(-1, 2):
				var c := Vector3i(floori(at.x) + dx, top, floori(at.z) + dz)
				if world.block_at(c) == TerrainGenerator.Block.GRASS and (dx + dz) % 2 == 0:
					world.set_block(c, TerrainGenerator.Block.GRASS_GRAZED if dx == 0 else TerrainGenerator.Block.GRASS_BALD)
	# Clear the trees in front of the camera, keeping one off to the side
	# for the hive to hang from.
	var hp := p + Vector3(6.0, 0, -9.0)
	var keep: Array = []
	var best := 1e9
	var base := world.chunk_coord(p)
	var near: Array = []
	for cx in range(-2, 3):
		for cz in range(-2, 3):
			for cy in range(-2, 3):
				var chunk := world.chunk_at(base + Vector3i(cx, cy, cz))
				if chunk == null:
					continue
				for i in chunk.trees.size():
					if chunk.trees[i].get("felled", false):
						continue
					var o := chunk.tree_world_transform(i).origin
					var flat := Vector2(o.x - p.x, o.z - p.z)
					if flat.length() < 20.0 and flat.y < 4.0:
						near.append([chunk, i])
						var d := Vector2(o.x - hp.x, o.z - hp.z).length()
						if TreeBuilder.species_of(chunk.trees[i]["kind"]) in Critters.HIVE_TREES and d < best:
							best = d
							keep = [chunk, i]
	for t in near:
		if t != keep:
			t[0].remove_tree(t[1])
	if keep.size() > 0:
		world.critters._add_hive("shot", keep[0].tree_world_transform(keep[1]), keep[0].trees[keep[1]]["kind"])
	else:
		var htop := world.top_at(floori(hp.x), floori(hp.z))
		world.critters._add_hive("shot", Transform3D(Basis(), Vector3(hp.x, htop + 1.0, hp.z)))
	for i in 5:
		var f := Butterfly.new()
		f.world = world
		f.colour = Critters.BUTTERFLY_COLOURS[i]
		world.critters.add_child(f)
		f.global_position = p + Vector3(-4.0 + i * 2.0, 1.6 + (i % 2) * 0.6, -4.5 - i * 0.7)
	for i in 90:
		await get_tree().physics_frame
	for a in world.herd.get_children():
		print(a.get("species"), " ", a.get("state"), " at ", a.global_position, " rot ", a.rotation)
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("saved ", out)
	get_tree().quit()
