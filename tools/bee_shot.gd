extends Node
## Close-up of the new bee and hive on a real tree.
func _ready():
	_run.call_deferred()

func _run():
	get_window().size = Vector2i(1280, 800)

	var scene := Node3D.new()
	add_child(scene)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.72, 0.84, 0.95)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.78, 0.8)
	env.environment.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	scene.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 40, 0)
	sun.shadow_enabled = true
	scene.add_child(sun)
	var kind := OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() > 0 else "oak_v0"
	var tree := MeshInstance3D.new()
	tree.mesh = Art.tree_mesh(kind)
	scene.add_child(tree)
	var spot: Array = TreeBuilder.hive_spot(kind)
	print("spot ", spot)
	var hive := Beehive.new()
	scene.add_child(hive)
	var along: Vector3 = spot[1]
	along.y = 0
	hive.position = (spot[0] as Vector3) - Vector3.UP * (spot[2] as float) * 0.25
	hive.rotation.y = atan2(-along.z, along.x)
	var bee := Node3D.new()
	scene.add_child(bee)
	var m := Beehive.load_model("bee")
	bee.add_child(m)
	bee.position = hive.position + Vector3(0.35, -0.45, 0.35)
	bee.rotation.y = 0.9
	var bee2 := Node3D.new()
	scene.add_child(bee2)
	bee2.add_child(Beehive.load_model("bee"))
	bee2.position = hive.position + Vector3(-0.2, -0.15, 0.5)
	bee2.rotation.y = -1.6
	var cam := Camera3D.new()
	scene.add_child(cam)
	cam.fov = 45
	var c: Vector3 = hive.position + Vector3(0, -0.3, 0)
	var side := Vector3(-along.z, 0, along.x).normalized()
	cam.position = c + side * 2.2 + Vector3(0.6, -0.3, 0) + along.normalized() * 0.4
	cam.look_at(c)
	for i in 10:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("/tmp/shots/bee_%s.png" % kind)
	print("saved")
	get_tree().quit()
