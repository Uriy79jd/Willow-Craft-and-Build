extends Node
## A picture of the world from the player's eyes, lifted up a little to see far.
##   godot tools/scene_shot.tscn -- out.png [seed] [yaw] [pitch] [lift] [hour]

func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "user://scene.png"
	get_window().size = Vector2i(1600, 900)
	Game.world_seed = int(args[1]) if args.size() > 1 else 4242
	var main: Node = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 200:
		await get_tree().physics_frame
	var player: Node3D = main.get("player")
	var cam: CameraRig = main.get("camera")
	player.set("flying", true)
	player.global_position += Vector3.UP * (float(args[4]) if args.size() > 4 else 4.0)
	cam.yaw = float(args[2]) if args.size() > 2 else 0.6
	cam.pitch = float(args[3]) if args.size() > 3 else -0.15
	# Optional environment tweaks for trying looks: "fog_enabled=false;glow_intensity=0.2"
	if args.size() > 5:
		var env: Environment = (main.get_node("Environment") as WorldEnvironment).environment
		for pair: String in args[5].split(";", false):
			var kv := pair.split("=")
			env.set(kv[0], str_to_var(kv[1]))
	for i in 150:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("saved ", out)
	get_tree().quit()
