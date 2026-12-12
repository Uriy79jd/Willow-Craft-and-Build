extends SceneTree
## Renders the iPhone home-screen icon: our crafting table floating in the
## middle over a plain dirt background, with a soft shadow below it. Saves a
## 1024x1024 opaque PNG (iOS rounds the corners itself).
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
	view.transparent_bg = true
	root.add_child(view)

	var env := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.42, 0.62, 0.88)
	sky_mat.sky_horizon_color = Color(0.8, 0.88, 0.95)
	env.background_mode = Environment.BG_CLEAR_COLOR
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

	var table := MeshInstance3D.new()
	table.mesh = Blocks.mesh(&"crafting_table")
	table.rotation_degrees.y = 0.0
	view.add_child(table)

	var cam := Camera3D.new()
	cam.fov = 30.0
	view.add_child(cam)
	# Frame the table's own middle, so it sits in the centre of the icon.
	var box := table.get_aabb()
	var middle := box.get_center()
	cam.position = middle + Vector3(-2.6, 2.0, -3.2).normalized() * 4.1
	cam.look_at(middle)

	for i in 6:
		await process_frame
	await RenderingServer.frame_post_draw
	var table_img := view.get_texture().get_image()
	table_img.convert(Image.FORMAT_RGBA8)
	# Also keep the table alone, for the Willow start screen.
	if args.size() > 1:
		table_img.get_region(table_img.get_used_rect()).save_png(args[1])
	var img := _dirt_background()
	_soft_shadow(img, table_img)
	img.blend_rect(table_img, Rect2i(Vector2i.ZERO, table_img.get_size()), Vector2i.ZERO)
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


## Our dirt texture tiled 4 blocks across, a little darker toward the corners.
func _dirt_background() -> Image:
	var tile := (load("res://textures/dirt.png") as Texture2D).get_image()
	tile.decompress()
	tile.convert(Image.FORMAT_RGBA8)
	var cell := SIZE / 4
	tile.resize(cell, cell, Image.INTERPOLATE_LANCZOS)
	var img := Image.create(SIZE, SIZE, false, Image.FORMAT_RGBA8)
	for y in 4:
		for x in 4:
			img.blit_rect(tile, Rect2i(0, 0, cell, cell), Vector2i(x * cell, y * cell))
	var c := Vector2(SIZE, SIZE) * 0.5
	for y in SIZE:
		for x in SIZE:
			var d := Vector2(x, y).distance_to(c) / (SIZE * 0.72)
			var k := 1.0 - smoothstep(0.35, 1.0, d) * 0.35
			var px := img.get_pixel(x, y)
			img.set_pixel(x, y, Color(px.r * k, px.g * k, px.b * k, 1.0))
	return img


## A soft round shadow under the floating table, so it reads as hovering.
func _soft_shadow(img: Image, table_img: Image) -> void:
	var used := table_img.get_used_rect()
	var centre := Vector2(used.get_center().x, used.end.y + SIZE * 0.06)
	var radius := Vector2(used.size.x * 0.42, SIZE * 0.045)
	for y in range(int(centre.y - radius.y * 2), mini(SIZE, int(centre.y + radius.y * 2))):
		for x in range(int(centre.x - radius.x * 1.6), int(centre.x + radius.x * 1.6)):
			if x < 0 or x >= SIZE or y < 0:
				continue
			var q := Vector2((x - centre.x) / radius.x, (y - centre.y) / radius.y)
			var a := (1.0 - smoothstep(0.2, 1.4, q.length())) * 0.38
			var px := img.get_pixel(x, y)
			img.set_pixel(x, y, Color(px.r * (1.0 - a), px.g * (1.0 - a), px.b * (1.0 - a), 1.0))
