extends SceneTree
## Renders an inventory icon for every building piece and piece of furniture
## from its real 3D model, on a see-through background, into res://icons/.
## Run with a display (or xvfb-run):
##   godot --rendering-method gl_compatibility --script tools/render_icons.gd [-- id ...]

const SIZE := 256      # rendered size; saved at half for smooth edges
const OUT := 128


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var view := SubViewport.new()
	view.size = Vector2i(SIZE, SIZE)
	view.transparent_bg = false
	view.own_world_3d = true
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)

	var env := Environment.new()
	# Each icon is drawn twice, on black and on white: the difference gives
	# exact see-through edges and properly see-through glass.
	env.background_mode = Environment.BG_COLOR
	# A soft sky for shiny things (metal, apples) to reflect.
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.45, 0.62, 0.85)
	sky_mat.sky_horizon_color = Color(0.85, 0.88, 0.9)
	sky_mat.ground_horizon_color = Color(0.7, 0.66, 0.6)
	sky_mat.ground_bottom_color = Color(0.35, 0.3, 0.26)
	env.sky = Sky.new()
	env.sky.sky_material = sky_mat
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.86, 0.9, 1.0)
	env.ambient_light_energy = 0.62
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.05
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.12
	env.adjustment_contrast = 1.05
	var we := WorldEnvironment.new()
	we.environment = env
	view.add_child(we)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, -32, 0)
	sun.light_color = Color(1, 0.95, 0.86)
	sun.light_energy = 1.15
	sun.shadow_enabled = true
	view.add_child(sun)
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-20, 150, 0)
	fill.light_color = Color(0.75, 0.85, 1.0)
	fill.light_energy = 0.3
	view.add_child(fill)

	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	view.add_child(cam)

	var holder := MeshInstance3D.new()
	view.add_child(holder)

	var wanted := OS.get_cmdline_user_args()
	var done := 0
	for id: StringName in Items.ordered():
		var info := Items.get_item(id)
		if not (info.get("kind") in ["piece", "furniture", "axe", "pickaxe", "sword", "resource", "block", "plant", "bucket"]) or info.get("tab", "") == "":
			continue
		if not wanted.is_empty() and not wanted.has(String(id)):
			continue
		# Plants with a pixel picture get it as their icon (tools/make_plant_icons.py).
		if info.get("kind") == "plant" and ResourceLoader.exists("res://textures/plant_%s.png" % id):
			continue
		var mesh: Mesh
		if info.get("kind") == "plant":
			mesh = Plants.mesh(String(id))
		elif info.get("kind") in ["piece", "furniture"]:
			mesh = Blocks.mesh(id)
		else:
			mesh = Blocks.model_mesh(id)
		if mesh == null:
			continue
		holder.mesh = mesh
		var box := mesh.get_aabb()
		var mid := box.get_center()
		# A three-quarter view from the front-left and a little above, like
		# looking down at a thing on a shelf. Models face -Z.
		var dir := Vector3(-0.62, 0.55, -0.88).normalized()
		if info.get("kind") in ["axe", "pickaxe", "sword"]:
			dir = Vector3(-0.18, 0.12, -1.0).normalized()   # tools face you, like on a label
		elif info.get("kind") == "plant":
			dir = Vector3(-0.3, 0.32, -1.0).normalized()
		elif info.get("kind") in ["resource", "block", "bucket"]:
			dir = Vector3(-0.35, 0.5, -1.0).normalized()
		cam.position = mid + dir * 6.0
		cam.look_at(mid)
		# Fit the box: measure its corners in the camera's view.
		var inv := cam.global_transform.affine_inverse()
		var lo := Vector2(INF, INF)
		var hi := Vector2(-INF, -INF)
		for i in 8:
			var p := inv * box.get_endpoint(i)
			lo = Vector2(minf(lo.x, p.x), minf(lo.y, p.y))
			hi = Vector2(maxf(hi.x, p.x), maxf(hi.y, p.y))
		var extent := maxf(hi.x - lo.x, hi.y - lo.y)
		cam.size = extent * 1.1
		cam.h_offset = (lo.x + hi.x) * 0.5
		cam.v_offset = (lo.y + hi.y) * 0.5
		env.background_color = Color.BLACK
		var on_black := await _grab(view)
		env.background_color = Color.WHITE
		var on_white := await _grab(view)
		var img := Image.create(SIZE, SIZE, false, Image.FORMAT_RGBA8)
		# The background goes through the tone mapper too, so measure how
		# white "white" came out in an empty corner.
		var bw := on_white.get_pixel(0, 0)
		var bb := on_black.get_pixel(0, 0)
		var span := maxf(((bw.r - bb.r) + (bw.g - bb.g) + (bw.b - bb.b)) / 3.0, 0.05)
		for y in SIZE:
			for x in SIZE:
				var b := on_black.get_pixel(x, y)
				var w := on_white.get_pixel(x, y)
				var a := clampf(1.0 - ((w.r - b.r) + (w.g - b.g) + (w.b - b.b)) / 3.0 / span, 0.0, 1.0)
				if a < 0.004:
					img.set_pixel(x, y, Color(0, 0, 0, 0))
				else:
					img.set_pixel(x, y, Color(minf((b.r - bb.r * (1.0 - a)) / a, 1.0), minf((b.g - bb.g * (1.0 - a)) / a, 1.0), minf((b.b - bb.b * (1.0 - a)) / a, 1.0), a))
		img.resize(OUT, OUT, Image.INTERPOLATE_LANCZOS)
		img.save_png("res://icons/%s.png" % id)
		done += 1
	print("icons rendered: ", done)
	quit()


func _grab(view: SubViewport) -> Image:
	for i in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	return view.get_texture().get_image()
