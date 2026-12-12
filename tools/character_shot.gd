extends Node3D
## Picture of both characters in Minecraft's poses, drawn by the game itself:
##   godot tools/character_shot.tscn -- out.png

const POSES := ["Standing", "Walking", "Running", "Flying", "Sneaking", "Hitting"]


func _ready() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	get_window().size = Vector2i(1800, 900)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.8, 0.88, 0.95)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.85, 0.88, 0.95)
	e.ambient_light_energy = 0.55
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -30, 0)
	sun.light_energy = 1.25
	sun.light_color = Color(1.0, 0.95, 0.86)
	sun.shadow_enabled = true
	add_child(sun)
	var gm := StandardMaterial3D.new()
	gm.albedo_color = Color(0.56, 0.72, 0.42)
	gm.roughness = 1.0
	for row in 2:
		var kind: String = CharacterModel.KINDS[row]
		var y := 0.0 if row == 0 else -1.95
		var ground := MeshInstance3D.new()
		var slab := BoxMesh.new()
		slab.size = Vector3(9.0, 0.12, 1.4)
		ground.mesh = slab
		ground.material_override = gm
		ground.position = Vector3(0, y - 0.06, 0.2)
		add_child(ground)
		for i in POSES.size():
			var m := CharacterModel.new()
			add_child(m)
			m.set_kind(kind)
			m.position = Vector3((2.5 - i) * 1.4, y, 0)
			_pose(m, POSES[i])
			var label := Label3D.new()
			label.text = POSES[i]
			label.font_size = 40
			label.outline_size = 0
			label.modulate = Color(0.3, 0.24, 0.18)
			label.rotation.y = PI
			label.position = Vector3((2.5 - i) * 1.4, y - 0.3, -0.6)
			add_child(label)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.size = 4.1
	add_child(cam)
	cam.position = Vector3(0, -0.1, -8)
	cam.look_at(Vector3(0, -0.35, 0))
	for i in 6:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(args[0])
	print("saved ", args[0])
	get_tree().quit()


## Runs the model's own animation code into each pose, walking towards the
## camera at an angle so the swing shows.
func _pose(m: CharacterModel, pose: String) -> void:
	var speed := 0.0
	var sneak := false
	match pose:
		"Walking":
			speed = 4.6
		"Running":
			speed = 6.6
		"Flying":
			speed = 10.0
		"Sneaking":
			sneak = true
	var yaw := 0.75
	var v := Vector3(-sin(yaw), 0, -cos(yaw)) * speed
	for i in 90:
		m.update(1.0 / 60.0, v, yaw, -0.15, sneak, speed == 0.0)
	if speed > 0:
		# Freeze partway through a stride.
		m._limb_pos = acos(0.8) / 0.6662 if pose != "Flying" else (PI * 0.5 + 0.5) / 0.6662
		m.update(0.0001, v, yaw, -0.15, sneak, false)
	if pose == "Hitting":
		m.swing()
		for i in 4:
			m.update(1.0 / 60.0, Vector3.ZERO, yaw, -0.15, false, true)
