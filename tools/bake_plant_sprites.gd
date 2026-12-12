extends SceneTree
## Bakes each plant's 3D model (Plants.model_mesh) into the picture the game
## draws on two crossed planes, like Minecraft's flowers but in our own art.
##   godot --rendering-method gl_compatibility --script tools/bake_plant_sprites.gd
## Writes textures/plant_<id>.png.

const PX := 512 # pixels across a picture
const WIDTH := 0.9 * 1.41421356 # each crossed plane runs corner to corner


func _init() -> void:
	_bake.call_deferred()


func _bake() -> void:
	var ids: Array = Plants.all()
	var vp := SubViewport.new()
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_CLEAR_COLOR
	env.environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	vp.add_child(env)
	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	vp.add_child(cam)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/plant_bake.gdshader")
	for id: String in ids:
		var tall := Plants.sprite_height(id)
		var h := roundi(PX * tall / WIDTH)
		vp.size = Vector2i(PX * 2, h * 2)
		# A little from above and to one side, so flower faces and leaves
		# show instead of lining up edge-on.
		cam.size = tall
		var look := Vector3(0, tall * 0.5, 0)
		var from := look + Basis.from_euler(Vector3(-0.2, 0.5, 0)) * Vector3(0, 0, 4)
		cam.look_at_from_position(from, look)
		var mi := MeshInstance3D.new()
		mi.mesh = Plants.model_mesh(id)
		mi.material_override = mat
		vp.add_child(mi)
		for i in 4:
			await process_frame
		await RenderingServer.frame_post_draw
		var img := vp.get_texture().get_image()
		img.resize(PX, h, Image.INTERPOLATE_LANCZOS)
		img.save_png("res://textures/plant_%s.png" % id)

		print("baked ", id)
		mi.queue_free()
		await process_frame
	quit()


## The inventory icon: the picture cropped to what's drawn, centred in 128 px.
func _icon(img: Image, id: String) -> void:
	var used := img.get_used_rect()
	var part := img.get_region(used)
	var side := maxi(used.size.x, used.size.y)
	var square := Image.create(side, side, false, Image.FORMAT_RGBA8)
	square.blit_rect(part, Rect2i(Vector2i.ZERO, used.size), Vector2i((side - used.size.x) / 2, side - used.size.y))
	square.resize(116, 116, Image.INTERPOLATE_LANCZOS)
	var out := Image.create(128, 128, false, Image.FORMAT_RGBA8)
	out.blit_rect(square, Rect2i(0, 0, 116, 116), Vector2i(6, 6))
	out.save_png("res://icons/%s.png" % id)
