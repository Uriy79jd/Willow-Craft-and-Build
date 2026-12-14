extends Node
## Test helper: only runs when LIFESIM_SHOT is set. Optionally starts an action, waits,
## saves a screenshot and quits. Example: LIFESIM_SHOT=/tmp/a.png LIFESIM_DO=sofa:sit

var frames := 0
var main: Node


func _ready() -> void:
	main = get_parent()


func _process(_delta: float) -> void:
	frames += 1
	if OS.has_environment("LIFESIM_TRACE") and frames % 30 == 0:
		var j = main.juniper
		print(frames, " state=", j.state, " pos=", j.position, " path=", j._path, " i=", j._path_i, " label=", j.current_label())
	if frames == 5:
		var cam := OS.get_environment("LIFESIM_CAM")
		if cam != "":
			var p := cam.split(",")
			main.rig._yaw_goal = deg_to_rad(float(p[0]))
			main.rig._pitch_goal = deg_to_rad(float(p[1]))
			main.rig._dist_goal = float(p[2])
			if p.size() >= 5:
				main.rig._target_goal = Vector3(float(p[3]), 0.9, float(p[4]))
		var speed := OS.get_environment("LIFESIM_SPEED")
		if speed != "":
			Game.set_speed(int(speed))
		var todo := OS.get_environment("LIFESIM_DO")
		if todo != "":
			var parts := todo.split(":")
			for pk in main.picks:
				if pk.item.id == parts[0]:
					if parts.size() > 1:
						for a in pk.item.actions:
							if a.id == parts[1]:
								main.juniper.use(pk.item, a)
					else:
						main.ui.show_menu(pk.item, Vector2(700, 300))
		var hour := OS.get_environment("LIFESIM_HOUR")
		if hour != "":
			Game.minutes = float(hour) * 60.0
	if frames == int(OS.get_environment("LIFESIM_FRAMES") if OS.has_environment("LIFESIM_FRAMES") else "240"):
		var img := get_viewport().get_texture().get_image()
		img.save_png(OS.get_environment("LIFESIM_SHOT"))
		print("saved ", OS.get_environment("LIFESIM_SHOT"))
		get_tree().quit()
