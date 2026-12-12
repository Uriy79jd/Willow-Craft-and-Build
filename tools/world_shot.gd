extends Node
## Takes a screenshot of the game world from the player's view.
##   godot tools/world_shot.tscn -- out.png [yaw] [pitch] [zoom]

func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "user://world.png"
	get_window().size = Vector2i(1600, 900)
	var main: Node = load("res://scenes/main.tscn").instantiate()
	get_tree().root.add_child(main)
	for i in 240:
		await get_tree().physics_frame
	var cam: CameraRig = main.get("camera")
	cam.yaw = float(args[1]) if args.size() > 1 else 0.6
	cam.pitch = float(args[2]) if args.size() > 2 else -0.25
	if args.size() > 3:
		cam.zoom(float(args[3]))
	for i in 60:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(out)
	print("saved ", out)
	get_tree().quit()
