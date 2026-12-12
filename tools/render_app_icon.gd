extends SceneTree
## Renders the iPhone home-screen icon: our crafting table standing on a
## grass-topped block of dirt. Saves a 1024x1024 opaque PNG (iOS rounds the
## corners itself).
##   xvfb-run godot --rendering-method gl_compatibility --script tools/render_app_icon.gd [-- out.png]

const SIZE := 1024


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "res://icons/app_icon.png"
	var view := SubViewport.new()
	view.size = Vector2i(SIZE, SIZE)
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)

	var env := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.42, 0.62, 0.88)
	sky_mat.sky_horizon_color = Color(0.8, 0.88, 0.95)
	env.background_mode = Environment.BG_SKY
	env.sky = Sky.new()
	env.sky.sky_material = sky_mat
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.82, 0.88, 1.0)
	env.ambient_light_energy = 0.45
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.15
	env.adjustment_contrast = 1.06
	var we := WorldEnvironment.new()
	we.environment = env
	view.add_child(we)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-52, -38, 0)
	sun.light_energy = 1.1
	sun.light_color = Color(1.0, 0.96, 0.88)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 12.0
	sun.shadow_blur = 1.5
	view.add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-25, 150, 0)
	fill.light_energy = 0.3
	view.add_child(fill)

	var grass := Blocks._finish("grass", Color(0.66, 0.82, 0.55), 0.9, 1.0, 1.6)
	var dirt := Blocks._finish("dirt", Color(0.86, 0.78, 0.72), 0.95, 1.0, 1.6)
	for m: StandardMaterial3D in [grass, dirt]:
		m.vertex_color_use_as_albedo = false

	# The block the table stands on: dirt with a thick grass top.
	_box(view, Vector3(1.7, 3.0, 1.7), Vector3(0, -1.5, 0), dirt)
	_box(view, Vector3(1.74, 0.14, 1.74), Vector3(0, -0.055, 0), grass)
	# Lower grass all around, so the corners are green too.
	_box(view, Vector3(40, 0.2, 40), Vector3(0, -2.2, 0), grass)

	var table := MeshInstance3D.new()
	table.mesh = Blocks.mesh(&"crafting_table")
	table.rotation_degrees.y = 0.0
	view.add_child(table)

	var cam := Camera3D.new()
	cam.fov = 30.0
	view.add_child(cam)
	cam.position = Vector3(-2.75, 2.35, -3.4)
	cam.look_at(Vector3(0, -0.12, 0))

	for i in 6:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := view.get_texture().get_image()
	img.convert(Image.FORMAT_RGB8)
	img.save_png(out)
	print("saved ", out)
	quit()


func _box(parent: Node, size: Vector3, at: Vector3, mat: Material) -> void:
	var b := MeshInstance3D.new()
	var mesh := BoxMesh.new()
	mesh.size = size
	b.mesh = mesh
	b.material_override = mat
	b.position = at
	parent.add_child(b)
