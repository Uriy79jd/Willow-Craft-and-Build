extends Node
## Screenshot of the title screen (and the start screen with "splash").
##   godot tools/title_shot.tscn -- out.png [splash]

func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	get_window().size = Vector2i(1600, 740)
	var stand_in := Node.new()
	get_tree().root.add_child(stand_in)
	get_tree().current_scene = stand_in
	get_tree().change_scene_to_file("res://scenes/title.tscn")
	await get_tree().create_timer(1.0 if args.size() > 1 else 5.0).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(args[0])
	print("saved ", args[0])
	get_tree().quit()
