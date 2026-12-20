extends Node
## Test helper for the island map: LIFESIM_SHOT, LIFESIM_FRAMES, LIFESIM_CAM (yaw,pitch,dist,x,z),
## LIFESIM_PICK=<lot id>, LIFESIM_ASK=1 (show the bulldoze question).

var frames := 0


func _process(_d: float) -> void:
	frames += 1
	var isl = get_parent()
	if frames == 5:
		var cam := OS.get_environment("LIFESIM_CAM")
		if cam != "":
			var p := cam.split(",")
			isl.rig._yaw_goal = deg_to_rad(float(p[0]))
			isl.rig._pitch_goal = deg_to_rad(float(p[1]))
			isl.rig._dist_goal = float(p[2])
			if p.size() >= 5:
				isl.rig._target_goal = Vector3(float(p[3]), 0, float(p[4]))
		var pk := OS.get_environment("LIFESIM_PICK")
		if pk != "":
			isl.pick(pk)
			if cam != "":
				var p := cam.split(",")
				isl.rig._target_goal = Vector3(float(p[3]), 0, float(p[4]))
		if OS.get_environment("LIFESIM_ASK") == "1":
			isl._ask_bulldoze(pk)
	var want := OS.get_environment("LIFESIM_FRAMES").split(" ", false)
	if str(frames) in want:
		var out := OS.get_environment("LIFESIM_SHOT").replace("%F", str(frames))
		get_viewport().get_texture().get_image().save_png(out)
		print("saved ", out)
		if str(frames) == want[want.size() - 1]:
			get_tree().quit()
