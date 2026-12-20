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
				main.rig._target_goal = Vector3(float(p[3]), float(p[5]) if p.size() >= 6 else 0.9, float(p[4]))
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
								var tp := OS.get_environment("LIFESIM_TAP").split(",")
								var tap := Vector3(float(tp[0]), 0.5, float(tp[1])) if tp.size() == 2 else Vector3.INF
								main.juniper._tap = tap
								if OS.get_environment("LIFESIM_NEAR") == "1":
									var sq: Dictionary = main.juniper._seq_for(pk.item, a)
									var st: Array = sq.anchor if not sq.is_empty() else pk.item.stand
									main.juniper.position = Vector3(st[0], 0.0, st[2]) + Vector3(0.05, 0, 0.05)
								main.juniper.use(pk.item, a, tap)
					else:
						main.ui.show_menu(pk.item, Vector2(700, 300))
		var look := OS.get_environment("LIFESIM_OUTFIT")
		if look != "":
			main.juniper.set_outfit(look)
			main.ui.set_look(main.juniper.outfit, main.juniper.hair)
		if OS.get_environment("LIFESIM_UI_OPEN") == "1":
			main.ui.toggle_details(1)
		if OS.get_environment("LIFESIM_EDITOR") == "1":
			main.ui.show_body_editor(true)
		for item in OS.get_environment("LIFESIM_BODY").split(",", false):
			var kv := item.split("=")
			main.ui.body_sliders[kv[0]].value = float(kv[1])
		var bcmd := OS.get_environment("LIFESIM_BUILD")
		if bcmd != "":
			_build_script(bcmd)
		var hour := OS.get_environment("LIFESIM_HOUR")
		if hour != "":
			Game.minutes = float(hour) * 60.0
	var want := (OS.get_environment("LIFESIM_FRAMES") if OS.has_environment("LIFESIM_FRAMES") else "240").split(" ", false)
	if str(frames) in want:
		var img := get_viewport().get_texture().get_image()
		var out := OS.get_environment("LIFESIM_SHOT")
		if want.size() > 1:
			out = out.replace("%F", str(frames))
		img.save_png(out)
		print("saved ", out)
		if str(frames) == want[want.size() - 1]:
			get_tree().quit()


## Build-mode test steps, separated by ';': enter, cat:<name>, select:<key>, spawn:<id>@x,y,z,
## move:<x>,<z>, yaw:<deg>, wall:<x0>,<z0>,<x1>,<z1>,<bend>,<height>, roof:<x0>,<z0>,<x1>,<z1>,<height>, free
func _build_script(cmd: String) -> void:
	var b: BuildMode = main.build
	for step in cmd.split(";", false):
		var kv := step.split(":", true, 1)
		var k := kv[0]
		var v := kv[1] if kv.size() > 1 else ""
		match k:
			"wait":
				await get_tree().create_timer(float(v)).timeout
			"enter":
				b.enter()
			"free":
				b.snap = false
			"cat":
				await get_tree().create_timer(0.5).timeout
				main.build_ui._open_cat(v)
			"select":
				for m in b.movables:
					if String(m.key) == v:
						b.select(m)
			"spawn":
				var parts := v.split("@")
				var p := parts[1].split(",")
				var m := b.spawn(parts[0], Vector3(float(p[0]), 0, float(p[2])))
				m.at = Vector3(float(p[0]), b._ground_under(Vector3(float(p[0]), 0, float(p[2])), m), float(p[2]))
				b.apply(m)
				b.select(m)
			"move":
				var p := v.split(",")
				var m: Dictionary = b.selected
				m.at = Vector3(float(p[0]), (m.at as Vector3).y, float(p[1]))
				b.apply(m)
				b._update_gizmo()
				b._after_change()
			"yaw":
				b._set_yaw(deg_to_rad(float(v)))
			"drag":
				# drag:tool:x0,z0,x1,z1 with real touches (room, wall)
				var tv := v.split(":")
				b.set_tool(tv[0])
				var p := tv[1].split(",")
				var cam: Camera3D = main.rig.cam
				b.touch_down(cam.unproject_position(Vector3(float(p[0]), 0, float(p[1]))))
				b.touch_drag(cam.unproject_position(Vector3(float(p[2]), 0, float(p[3]))))
				b.touch_up(cam.unproject_position(Vector3(float(p[2]), 0, float(p[3]))))
			"tap":
				# tap:tool:x,y,z
				var tv := v.split(":")
				b.set_tool(tv[0])
				var p := tv[1].split(",")
				b.tap(main.rig.cam.unproject_position(Vector3(float(p[0]), float(p[1]), float(p[2]))))
			"carry":
				# carry:x,z moves the selected piece the way a finger would, things on it riding along
				var p := v.split(",")
				var m: Dictionary = b.selected
				b._drag = {"kind": "move", "offset": Vector3.ZERO, "plane": 0.0, "before": b._state(m)}
				b._start_riders(m)
				var to: Vector2 = main.rig.cam.unproject_position(Vector3(float(p[0]), 0, float(p[1])))
				b.touch_drag(to)
				b.touch_up(to)
			"turn":
				b.rotate_selected(deg_to_rad(float(v)))
			"snapoff":
				b.snap = false
			"wall", "roof":
				var p := v.split(",")
				var s := BuiltStructure.new(k)
				s.a = Vector3(float(p[0]), 0, float(p[1]))
				s.b = Vector3(float(p[2]), 0, float(p[3]))
				if k == "wall":
					s.bend = float(p[4])
					s.height = float(p[5])
				else:
					s.height = float(p[4])
				b.add_child(s)
				b.structures.append(s)
				b.select(s)
				b._after_change()
