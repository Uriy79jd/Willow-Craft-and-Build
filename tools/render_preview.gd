extends SceneTree
## Renders preview pictures of the game's art without opening the editor.
## Run with a display (or xvfb-run):
##   godot --rendering-method gl_compatibility --script tools/render_preview.gd -- trees out.png
## The phone uses the Mobile renderer; this preview uses the Compatibility one,
## so lighting is close but not identical.

var _what := "trees"
var _out := "user://preview.png"


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		_what = args[0]
	if args.size() > 1:
		_out = args[1]
	DisplayServer.window_set_size(Vector2i(1920, 1080))
	root.size = Vector2i(1920, 1080)
	_build.call_deferred()


func _build() -> void:
	var scene := Node3D.new()
	root.add_child(scene)
	scene.add_child(_environment())
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-36, 58, 0)
	sun.light_color = Color(1, 0.94, 0.84)
	sun.light_energy = 1.1
	sun.shadow_blur = 1.5
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 60.0
	scene.add_child(sun)

	if _what == "blocks":
		await _blocks(scene)
		quit()
		return
	var gen := TerrainGenerator.new(4242)
	# Find a gentle meadow to stand the trees on.
	var spot := _flat_spot(gen)
	var center := Vector3i(floori(spot.x / 16), floori(spot.y / 16), floori(spot.z / 16))
	for z in range(-2, 3):
		for x in range(-2, 3):
			var col := Vector2i(center.x + x, center.z + z)
			var layers := gen.surface_layers(col)
			for y in range(layers.x, layers.y + 1):
				var coord := Vector3i(col.x, y, col.y)
				var data := gen.generate_chunk(coord, {})
				data["props"] = {} # we place our own trees
				var chunk := TerrainChunk.new(coord)
				scene.add_child(chunk)
				chunk.apply(data, {})

	var cam := Camera3D.new()
	cam.fov = 50
	scene.add_child(cam)
	if _what == "tree_cells":
		await _tree_cells(scene, cam, spot, gen)
		quit()
		return
	var row_back := [["pine", "Pine"], ["spruce", "Spruce"], ["willow", "Willow"], ["birch", "Birch"], ["palm", "Palm"]]
	var row_front := [["oak", "Oak"], ["maple", "Maple"], ["cherry", "Cherry"], ["apple_tree", "Apple tree"]]
	var heights := { "pine": 8.6, "spruce": 7.8, "palm": 6.4, "birch": 6.6 }
	var rows := [[row_back, -9.0, 9.0], [row_front, 3.0, 9.0]]
	var fixed := {}
	if _what == "sizes":
		# Every size of oak in front (young, small, ordinary, big, tall), other
		# species in their bigger sizes behind.
		row_back = [["spruce_v3", "Tall spruce"], ["birch_v3", "Tall birch"], ["maple_v2", "Big maple"], ["cherry_v2", "Big cherry"], ["pine_v0", "Pine"]]
		row_front = [["oak_v4", "Young"], ["oak_v0", "Small"], ["oak_v1", "Ordinary"], ["oak_v2", "Big"], ["oak_v3", "Tall"]]
		rows = [[row_back, -12.0, 11.0], [row_front, 2.0, 9.0]]
		fixed = { "x": true }
	for row: Array in rows:
		var list: Array = row[0]
		for i in list.size():
			var kind: String = list[i][0]
			var p: Vector3 = spot + Vector3((i - (list.size() - 1) * 0.5) * (row[2] as float), 0, row[1])
			p.y = gen.base_height(p.x, p.z) - 0.05
			var mi := MeshInstance3D.new()
			mi.mesh = Art.tree_mesh(kind if fixed else "%s_v%d" % [kind, i % TreeBuilder.VARIANTS])
			mi.position = p
			mi.rotation.y = (i % 4) * PI / 2 if fixed else 0.9 * i
			scene.add_child(mi)
			var label := Label3D.new()
			label.text = list[i][1]
			label.font_size = 64
			label.pixel_size = 0.012
			label.outline_size = 18
			label.modulate = Color(1, 0.98, 0.93)
			label.outline_modulate = Color(0.3, 0.2, 0.12)
			label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
			label.position = p + Vector3(0, mi.mesh.get_aabb().end.y + 0.8 if fixed else heights.get(kind, 6.0), 0)
			scene.add_child(label)
	# A bush, a rock and flowers in front, for scale.
	for extra: Array in [[Art.bush_mesh(), Vector3(-6.0, 0, 8.0)], [Art.rock_mesh(), Vector3(5.5, 0, 8.5)], [Art.flowers_mesh(), Vector3(0.5, 0, 9.0)]]:
		var mi := MeshInstance3D.new()
		mi.mesh = extra[0]
		var q: Vector3 = spot + extra[1]
		q.y = gen.base_height(q.x, q.z) - 0.05
		mi.position = q
		scene.add_child(mi)
	cam.position = spot + Vector3(0, 9.0, 31.0)
	cam.look_at(spot + Vector3(0, 3.0, -2.0))

	for i in 12:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	img.save_png(_out)
	print("saved ", _out)
	quit()


## One picture per species (and per look), saved as <out>_<kind>.png, for a
## contact sheet.
func _tree_cells(scene: Node3D, cam: Camera3D, spot: Vector3, gen: TerrainGenerator) -> void:
	DisplayServer.window_set_size(Vector2i(720, 820))
	root.size = Vector2i(720, 820)
	var kinds: Array = OS.get_cmdline_user_args().slice(2)
	for kind: String in kinds:
		var mi := MeshInstance3D.new()
		mi.mesh = Art.tree_mesh(kind)
		var p := spot
		p.y = gen.base_height(p.x, p.z) - 0.05
		mi.position = p
		mi.rotation.y = 0.5
		scene.add_child(mi)
		var box := mi.mesh.get_aabb()
		var h := box.size.y
		var w := maxf(box.size.x, box.size.z)
		var fit := maxf(h * 1.05, w * 1.15)
		var dist := fit * 0.5 / tan(deg_to_rad(cam.fov * 0.5)) + w * 0.4
		cam.position = p + Vector3(0, h * 0.42 + dist * 0.12, dist)
		cam.look_at(p + Vector3(0, h * 0.46, 0))
		for i in 8:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s_%s.png" % [_out, kind])
		print("saved ", kind)
		mi.queue_free()
		await process_frame


## Four pictures of the building pieces: materials, shapes, glass and a kitchen.
## Saved as <out>_materials.png and so on.
func _blocks(scene: Node3D) -> void:
	DisplayServer.window_set_size(Vector2i(1280, 760))
	root.size = Vector2i(1280, 760)
	var cam := Camera3D.new()
	cam.fov = 40
	scene.add_child(cam)
	var shots := ["materials", "shapes", "glass", "kitchen"]
	var asked := OS.get_cmdline_user_args().slice(2)
	if not asked.is_empty():
		shots = asked
	for shot: String in shots:
		var stage := Node3D.new()
		scene.add_child(stage)
		_ground(stage)
		match shot:
			"materials":
				var mats := ["planks", "cobblestone", "brick", "concrete", "stone_tiles", "roof_tiles", "drywall"]
				for i in mats.size():
					var x := (i - 3) * 3
					for dx in 2:
						for dy in 2:
							_piece(stage, "%s_block" % mats[i], Vector3i(x + dx - 1, dy, 0), 0)
					_label(stage, Items.display_name(StringName(mats[i] + "_block")).replace(" block", ""), Vector3(x, 0.02, 1.4), 0.009)
				cam.position = Vector3(0.0, 3.2, 12.5)
				cam.look_at(Vector3(0.0, 0.8, 0))
			"shapes":
				var shapes := ["block", "slab", "stairs", "wall", "pillar", "window"]
				for i in shapes.size():
					var x := (i - 3) * 2 - 1
					_piece(stage, "brick_%s" % shapes[i], Vector3i(x, 0, 0), 2)
					_piece(stage, "planks_%s" % shapes[i], Vector3i(x, 0, -2), 2)
					_label(stage, String(shapes[i]).capitalize(), Vector3(x + 0.5, 0.02, 1.5), 0.008)
				cam.position = Vector3(-1.5, 4.4, 10.5)
				cam.look_at(Vector3(-1.5, 0.4, -0.8))
			"glass":
				var tints := ["glass_clear", "glass_sky", "glass_mint", "glass_amber", "glass_rose", "glass_smoke"]
				for x in range(-7, 7):
					for y in 3:
						var slot := posmod(x + 7, 2) == 1 and y == 1 and (x + 7) / 2 < tints.size()
						if not slot:
							_piece(stage, "brick_block", Vector3i(x, y, -1), 0)
				for i in tints.size():
					var x := -7 + i * 2 + 1
					_piece(stage, "%s_window" % tints[i], Vector3i(x, 1, -1), 0)
					_piece(stage, "%s_block" % tints[i], Vector3i(x, 1, 1), 0)
					_piece(stage, "%s_block" % tints[i], Vector3i(x, 0, 2), 0)
					_piece(stage, "%s_block" % tints[i], Vector3i(x, 0, 1), 0)
					_label(stage, Items.display_name(StringName(tints[i] + "_block")).replace(" block", ""), Vector3(x + 0.5, 0.02, 3.4))
				cam.position = Vector3(1.0, 4.2, 14.5)
				cam.look_at(Vector3(0.0, 1.0, 0.5))
			"kitchen":
				for x in range(-4, 4):
					for z in range(-2, 1):
						_piece(stage, "planks_slab", Vector3i(x, 0, z), 0)
					for y in 3:
						if not (y == 1 and x == 0):
							_piece(stage, "drywall_wall", Vector3i(x, y, -2), 0)
				_piece(stage, "glass_sky_window", Vector3i(0, 1, -2), 0)
				var row := [["fridge", -3], ["countertop", -2], ["drawers", -1], ["countertop", 0], ["stove", 1], ["countertop", 2], ["drawers", 3]]
				var named := {}
				for i in row.size():
					var f: Array = row[i]
					_piece(stage, f[0], Vector3i(f[1], 0, -1), 2, 0.5)
				cam.position = Vector3(0.4, 2.6, 4.6)
				cam.look_at(Vector3(0.2, 0.95, -1.3))
			"furniture":
				for x in range(-4, 5):
					for z in range(-2, 2):
						_piece(stage, "planks_slab", Vector3i(x, 0, z), 0)
					for y in range(1, 4):
						_piece(stage, "brick_block", Vector3i(x, y - 1, -3), 0)
				var row := [["crafting_table", -3], ["countertop", -1], ["stove", 0], ["drawers", 1], ["fridge", 2]]
				for f: Array in row:
					_piece(stage, f[0], Vector3i(f[1], 0, -2), 2, 0.5)
				cam.position = Vector3(0.0, 2.1, 3.4)
				cam.look_at(Vector3(0.0, 1.05, -1.6))
			"doors":
				for x in range(-4, 5):
					for y in 3:
						var gap := (x == -2 or x == 2) and y < 2
						if not gap and not (x == 0 and y == 1):
							_piece(stage, "brick_block", Vector3i(x, y, -1), 0)
				_piece(stage, "planks_window", Vector3i(0, 1, -1), 2)
				_piece(stage, "door", Vector3i(-2, 0, -1), 2)
				_piece(stage, "door_open", Vector3i(2, 0, -1), 2)
				cam.position = Vector3(0.5, 1.9, 5.6)
				cam.look_at(Vector3(0.5, 1.15, -0.6))
			"depth":
				# A close look along a brick wall, down onto cobbles and tiles,
				# to show the joints sinking into the surface.
				for x in range(-5, 3):
					for y in 3:
						_piece(stage, "brick_block", Vector3i(x, y, -2), 0)
					_piece(stage, "cobblestone_block", Vector3i(x, -1, -1), 0)
					_piece(stage, "stone_tiles_block", Vector3i(x, -1, 0), 0)
					_piece(stage, "planks_block", Vector3i(x, -1, 1), 0)
				for y in 3:
					_piece(stage, "roof_tiles_block", Vector3i(3, y, -2), 0)
				cam.fov = 55
				cam.position = Vector3(2.6, 1.35, 1.6)
				cam.look_at(Vector3(-1.2, 0.7, -1.6))
			"halves":
				# Slabs and stairs in the bottom and top halves (upside down).
				for i in 4:
					var x := i * 2 - 4
					_piece(stage, "brick_block", Vector3i(x, 0, -1), 0)
					_piece(stage, "brick_block", Vector3i(x, 1, -1), 0)
					_piece(stage, "brick_block", Vector3i(x, 2, -1), 0)
				var grid: BuildGrid = stage.get_node("Grid")
				grid.place(Vector3i(-3, 0, -1), &"planks_slab", 2)
				grid.place(Vector3i(-3, 2, -1), &"planks_slab", 2, true)
				grid.place(Vector3i(-1, 0, -1), &"planks_stairs", 2)
				grid.place(Vector3i(-1, 2, -1), &"planks_stairs", 2, true)
				grid.place(Vector3i(1, 1, -1), &"brick_slab", 2, true)
				grid.place(Vector3i(1, 0, -1), &"brick_slab", 2)
				cam.position = Vector3(-0.3, 2.0, 5.0)
				cam.look_at(Vector3(-0.3, 1.3, -1.0))
			"stair_corners":
				# Left: a little brick platform ringed by stairs (outside corners).
				# Right: stairs along the inside of an L of bricks (inside corner).
				var grid := BuildGrid.new()
				grid.name = "Grid"
				stage.add_child(grid)
				for x in [-4, -3]:
					for z in [-2, -1]:
						grid.place(Vector3i(x, 0, z), &"brick_block", 0)
				for x in range(-5, -1):
					grid.place(Vector3i(x, 0, -3), &"planks_stairs", 0)
					grid.place(Vector3i(x, 0, 0), &"planks_stairs", 2)
				for z in [-2, -1]:
					grid.place(Vector3i(-5, 0, z), &"planks_stairs", 1)
					grid.place(Vector3i(-2, 0, z), &"planks_stairs", 3)
				for x in range(1, 5):
					grid.place(Vector3i(x, 0, -3), &"brick_block", 0)
					grid.place(Vector3i(x, 1, -3), &"brick_block", 0)
				for z in range(-2, 1):
					grid.place(Vector3i(4, 0, z), &"brick_block", 0)
					grid.place(Vector3i(4, 1, z), &"brick_block", 0)
				for x in range(1, 4):
					grid.place(Vector3i(x, 0, -2), &"planks_stairs", 2)
				for z in range(-1, 1):
					grid.place(Vector3i(3, 0, z), &"planks_stairs", 1)
				cam.fov = 42
				cam.position = Vector3(-0.2, 5.2, 6.4)
				cam.look_at(Vector3(-0.2, 0.2, -1.4))
			"slab_seams":
				# Plank slabs beside plank stairs and a plank wall, on white
				# concrete, close up: the seams between them must be closed.
				var grid := BuildGrid.new()
				grid.name = "Grid"
				stage.add_child(grid)
				for x in range(-3, 4):
					for z in range(-3, 3):
						grid.place(Vector3i(x, -1, z), &"concrete_block", 0)
				for x in range(-3, 4):
					grid.place(Vector3i(x, 0, -3), &"planks_block", 0)
					grid.place(Vector3i(x, 1, -3), &"planks_block", 0)
				for z in range(-2, 2):
					grid.place(Vector3i(-2, 0, z), &"planks_stairs", 1)
				for x in range(-1, 3):
					for z in range(-2, 1):
						grid.place(Vector3i(x, 0, z), &"planks_slab", 0)
				# A wall resting on a post over an open gap, with upper slabs
				# touching it only along an edge.
				for x in range(4, 8):
					grid.place(Vector3i(x, 1, -3), &"planks_block", 0)
					grid.place(Vector3i(x, 0, -2), &"planks_slab", 0, true)
				grid.place(Vector3i(7, 0, -3), &"planks_block", 0)
				cam.fov = 50
				cam.position = Vector3(0.2, 1.75, 0.4)
				cam.look_at(Vector3(-0.6, 0.6, -2.2))
			"corner_gap":
				# Two concrete walls meeting at a corner with the corner block left
				# out: the blocks only touch along an edge, which must stay closed.
				var grid := BuildGrid.new()
				grid.name = "Grid"
				stage.add_child(grid)
				for y in 4:
					for x in range(1, 4):
						grid.place(Vector3i(x, y, 0), &"concrete_block", 0)
					for z in range(-3, 0):
						grid.place(Vector3i(0, y, z), &"concrete_block", 0)
				cam.fov = 50
				cam.position = Vector3(-2.6, 2.2, 3.4)
				cam.look_at(Vector3(1.0, 1.8, 0.0))
			"new_blocks":
				var mats := ["birch_planks", "cherry_planks", "dark_planks", "stone_bricks", "smooth_stone", "sandstone",
					"mossy_cobblestone", "marble", "terracotta", "white_tiles", "checker_tiles", "thatch"]
				for i in mats.size():
					var x := (i % 6 - 3) * 3
					var z := -7 if i < 6 else -2
					for dx in 2:
						for dy in 2:
							_piece(stage, "%s_block" % mats[i], Vector3i(x + dx - 1, dy, z), 0)
					_label(stage, Items.display_name(StringName(mats[i] + "_block")).replace(" block", ""), Vector3(x, 0.02, z + 1.4), 0.008)
				var wools := ["white", "cream", "pink", "red", "orange", "yellow", "lime", "green", "sky", "blue", "purple", "brown", "gray", "black"]
				for i in wools.size():
					_piece(stage, "wool_%s_block" % wools[i], Vector3i(i - 7, 0, 3), 0)
				cam.position = Vector3(0.0, 10.0, 15.0)
				cam.look_at(Vector3(0.0, 0.0, -2.4))
			"beds":
				for x in range(-4, 5):
					for z in range(-3, 3):
						_piece(stage, "dark_planks_block", Vector3i(x, 0, z), 0)
					for y in range(0, 4):
						_piece(stage, "white_tiles_block" if y < 2 else "drywall_block", Vector3i(x, y, -4), 0)
				# One bed on its own, and two side by side that join into a double.
				_piece(stage, "bed", Vector3i(-3, 1, -2), 2)
				_piece(stage, "bed", Vector3i(1, 1, -2), 2)
				_piece(stage, "bed", Vector3i(2, 1, -2), 2)
				_label(stage, "Bed", Vector3(-2.5, 1.6, 0.4), 0.007)
				_label(stage, "Two beds side by side", Vector3(2.0, 1.6, 0.4), 0.007)
				cam.position = Vector3(-0.2, 5.0, 5.4)
				cam.look_at(Vector3(0.0, 1.5, -1.6))
			"saplings":
				var species := ["oak", "apple_tree", "birch", "maple", "cherry", "willow", "pine", "spruce", "palm"]
				for i in species.size():
					var mi := MeshInstance3D.new()
					mi.mesh = Plants.mesh(species[i] + "_sapling")
					mi.position = Vector3((i - 4) * 1.1 + 0.5, 0, 2.2)
					stage.add_child(mi)
				var tree := MeshInstance3D.new()
				tree.mesh = Art.tree_mesh("oak_v1")
				tree.position = Vector3(0.5, 0, -4.0)
				stage.add_child(tree)
				_label(stage, "Saplings", Vector3(0.5, 0.0, 3.4), 0.008)
				_label(stage, "Creative: planting one grows the tree at once", Vector3(0.5, 0.0, -1.6), 0.008)
				cam.position = Vector3(0.5, 3.2, 11.0)
				cam.look_at(Vector3(0.5, 1.8, -1.0))
			"table":
				for x in range(-2, 3):
					for z in range(-2, 3):
						_piece(stage, "planks_slab", Vector3i(x, 0, z), 0)
				_piece(stage, "crafting_table", Vector3i(0, 0, 0), 2, 0.5)
				cam.position = Vector3(1.5, 2.1, 2.0)
				cam.look_at(Vector3(0.5, 1.0, 0.5))
		for i in 8:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s_%s.png" % [_out, shot])
		print("saved ", shot)
		stage.queue_free()
		await process_frame


func _piece(stage: Node3D, item: String, cell: Vector3i, rot: int, lift := 0.0) -> void:
	if lift == 0.0:
		# Placed for real, so blocks join up with their neighbours like in the game.
		var grid: BuildGrid = stage.get_node_or_null("Grid")
		if grid == null:
			grid = BuildGrid.new()
			grid.name = "Grid"
			stage.add_child(grid)
		grid.place(cell, StringName(item), rot)
		return
	var mi := MeshInstance3D.new()
	mi.mesh = Blocks.mesh(StringName(item))
	mi.transform = BuildGrid.cell_transform(cell, rot)
	mi.position.y += lift
	stage.add_child(mi)


func _label(stage: Node3D, text: String, at: Vector3, size := 0.006) -> void:
	var label := Label3D.new()
	label.text = text
	label.font_size = 48
	label.pixel_size = size
	label.outline_size = 14
	label.modulate = Color(1, 0.98, 0.93)
	label.outline_modulate = Color(0.3, 0.2, 0.12)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.position = at + Vector3.UP * 0.2
	stage.add_child(label)


## A flat lawn made from our grass texture.
func _ground(stage: Node3D) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	Blocks.rounded_box(st, Vector3(600, 0.2, 600), Vector3(0, -0.1, 0), 0.0)
	var m := Art.block_material("grass").duplicate() as StandardMaterial3D
	m.uv1_scale = Vector3(0.35, 0.35, 0.35)
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = m
	stage.add_child(mi)


## A wide, gentle meadow near the start, so the trees stand on even ground.
func _flat_spot(gen: TerrainGenerator) -> Vector3:
	var best := gen.find_spawn()
	var best_score := INF
	for i in 400:
		var a := i * 2.4
		var r := 8.0 + i * 1.5
		var p := Vector3(cos(a) * r, 0, sin(a) * r)
		var h := gen.base_height(p.x, p.z)
		if h < 3.0 or h > 14.0:
			continue
		var score := 0.0
		for dx in [-12.0, -6.0, 6.0, 12.0]:
			for dz in [-4.0, 6.0, 18.0]:
				var hh := gen.base_height(p.x + dx, p.z + dz)
				score += absf(hh - h)
				if hh < 1.0:
					score += 20.0
		if score < best_score:
			best_score = score
			best = Vector3(p.x, h, p.z)
	return best


func _environment() -> WorldEnvironment:
	var sky_mat := ShaderMaterial.new()
	sky_mat.shader = load("res://shaders/sky_simple.gdshader")
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_color = Color(0.95, 0.9, 0.85)
	env.ambient_light_sky_contribution = 0.75
	env.ambient_light_energy = 0.42
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 0.92
	env.fog_enabled = true
	env.fog_light_color = Color(0.93, 0.87, 0.8)
	env.fog_density = 0.0012
	env.fog_sky_affect = 0.2
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.12
	env.adjustment_contrast = 1.08
	var we := WorldEnvironment.new()
	we.environment = env
	return we
