class_name Blocks
extends RefCounted
## Everything you can build, read from data/building.json (the same file the
## icon tool reads). Pieces snap to a 1 m grid. Add a material, shape or piece
## of furniture to that file and it shows up in the inventory.

## Tinted glass windows get a soft cream frame.
const FRAME_PAINT := "paint:#efe8dc"
## Doors are painted a dusty blue-green.
const DOOR_PAINT := "paint:#6f8f9c"

static var _data: Dictionary = {}
static var _meshes: Dictionary = {}


static func data() -> Dictionary:
	if _data.is_empty():
		var text := FileAccess.get_file_as_string("res://data/building.json")
		var parsed: Variant = JSON.parse_string(text)
		if parsed is Dictionary:
			_data = parsed
		else:
			push_error("data/building.json could not be read")
			_data = { "materials": {}, "pieces": {}, "furniture": {}, "default_pieces": [] }
	return _data


static func materials() -> Dictionary:
	return data()["materials"]


static func pieces_for(material_id: String) -> Array:
	return materials()[material_id].get("pieces", data()["default_pieces"])


static func furniture() -> Dictionary:
	return data()["furniture"]


## Boxes for an item as [size: Vector3, centre: Vector3, material key].
## shape: another piece's boxes in this item's material (stairs corners).
static func boxes(item: Dictionary, shape := "") -> Array:
	var raw: Array
	var default_material := ""
	if item["kind"] == "piece" and shape.begins_with("thin_"):
		raw = thin_boxes(data()["pieces"][item["piece"]]["boxes"][0][0][2], int(shape.substr(5)))
		default_material = item["material"]
	elif item["kind"] == "piece":
		raw = data()["pieces"][shape if shape != "" else item["piece"]]["boxes"]
		default_material = item["material"]
	else:
		raw = furniture()[item["furniture"]]["parts"]
	var is_glass := default_material.begins_with("glass")
	var out := []
	for b: Array in raw:
		var key: String = b[2] if b.size() > 2 else default_material
		if key == "$frame":
			key = FRAME_PAINT if is_glass else default_material
		elif key == "$glass":
			key = default_material if is_glass else "glass_clear"
		elif key == "$door":
			key = DOOR_PAINT
		out.append([Vector3(b[0][0], b[0][1], b[0][2]), Vector3(b[1][0], b[1][1], b[1][2]), key])
	return out


## Thin walls and panes join up like Minecraft's glass panes: a post in the
## middle with an arm out to each side that meets something. `mask` is in
## world directions: 1 north (-Z), 2 east (+X), 4 south (+Z), 8 west (-X).
const THIN_PIECES := ["wall", "pane"]

static func is_thin(item_id: StringName) -> bool:
	var item := Items.get_item(item_id)
	return item.get("kind") == "piece" and item.get("piece") in THIN_PIECES


static func thin_boxes(t: float, mask: int) -> Array:
	var h := t * 0.5
	var x0 := -0.5 if mask & 8 else -h
	var x1 := 0.5 if mask & 2 else h
	var out := [[[x1 - x0, 1.0, t], [(x0 + x1) * 0.5, 0.5, 0.0]]]
	var arm := 0.5 - h
	if mask & 1:
		out.append([[t, 1.0, arm], [0.0, 0.5, -h - arm * 0.5]])
	if mask & 4:
		out.append([[t, 1.0, arm], [0.0, 0.5, h + arm * 0.5]])
	return out


## Cells tall (a fridge is 2).
static func height(item: Dictionary) -> int:
	if item.get("kind") == "furniture":
		return int(furniture()[item["furniture"]].get("height", 1))
	return 1


## Cells long, front to back (a bed is 2: its foot and its head behind it).
static func length(item: Dictionary) -> int:
	if item.get("kind") == "furniture":
		return int(furniture()[item["furniture"]].get("length", 1))
	return 1


## Furniture that joins with a matching neighbour side by side (two beds
## make one double bed).
static func pairs_up(item_id: StringName) -> bool:
	var item := Items.get_item(item_id)
	return item.get("kind") == "furniture" and furniture()[item["furniture"]].get("model", "") == "bed"


## What placing one costs in survival ({} = free).
static func cost(item: Dictionary) -> Dictionary:
	var c: Dictionary = {}
	if item.get("kind") == "piece":
		c = materials()[item["material"]].get("cost", {})
	elif item.get("kind") == "furniture":
		c = furniture()[item["furniture"]].get("cost", {})
	var out := {}
	for k in c:
		out[StringName(k)] = int(c[k])
	return out


static var _materials: Dictionary = {}


## Materials by key: a building material id ("brick"), a paint ("paint:#hex"),
## a glossy enamel ("enamel:#hex") or one of the furniture finishes below.
static func surface_material(key: String) -> Material:
	if _materials.has(key):
		return _materials[key]
	var m: Material
	if key.begins_with("leaf:"):
		var lf := _finish("", Color.html(key.substr(5)), 0.6, 0.0)
		lf.cull_mode = BaseMaterial3D.CULL_DISABLED
		m = lf
	elif key.begins_with("paint:"):
		m = _finish("painted_wood", Color.html(key.substr(6)), 0.6, 0.35)
	elif key.begins_with("meat:"):
		# Raw meat: a soft, slightly wet sheen.
		var mt := _finish("", Color.html(key.substr(5)), 0.38, 0.0)
		mt.metallic_specular = 0.6
		m = mt
	elif key.begins_with("hide:"):
		m = _finish("", Color.html(key.substr(5)), 0.62, 0.0)
	elif key.begins_with("fleece:"):
		var fl := _finish("", Color.html(key.substr(7)), 1.0, 0.0)
		fl.rim_enabled = true
		fl.rim = 0.3
		fl.rim_tint = 0.5
		m = fl
	elif key.begins_with("enamel:"):
		var e := _finish("", Color.html(key.substr(7)), 0.22, 0.0)
		e.specular_mode = BaseMaterial3D.SPECULAR_SCHLICK_GGX
		e.metallic_specular = 0.7
		m = e
	elif key == "log":
		# Felled trees drop blocks of wood: bark sides, rings on the ends.
		var lg := ShaderMaterial.new()
		lg.shader = preload("res://shaders/log_block.gdshader")
		lg.set_shader_parameter("bark_tex", load("res://textures/bark.png"))
		lg.set_shader_parameter("end_tex", load("res://textures/log_end.png"))
		m = lg
	elif materials().has(key):
		var info: Dictionary = materials()[key]
		m = _glass(info["glass"]) if info.has("glass") else Art.building_material(info["texture"])
	else:
		match key:
			"bone":
				m = _finish("", Color(0.95, 0.91, 0.82), 0.55, 0.0)
			"chrome":
				m = _metal(Color(0.86, 0.88, 0.9), 0.14)
			"brass":
				m = _metal(Color(0.86, 0.68, 0.38), 0.28)
			"steel":
				var st := _finish("brushed_metal", Color(0.9, 0.9, 0.92), 0.34, 0.3)
				st.metallic = 0.85
				m = st
			"iron":
				var ir := _finish("", Color(0.17, 0.17, 0.18), 0.62, 0.0)
				ir.metallic = 0.5
				m = ir
			"black_glass":
				var g := _finish("", Color(0.05, 0.055, 0.065), 0.05, 0.0)
				g.metallic_specular = 1.0
				m = g
			"butcher":
				m = _finish("butcher_block", Color.WHITE, 0.55, 0.6, 1.6)
			"marble":
				m = _finish("marble", Color.WHITE, 0.25, 0.3, 0.8)
			"work_wood":
				m = _finish("work_wood", Color.WHITE, 0.75, 0.8, 1.5)
			"work_wood_light":
				m = _finish("work_wood", Color(1.15, 1.08, 1.0), 0.75, 0.8, 1.5)
			"work_wood_dark":
				m = _finish("work_wood", Color(0.62, 0.52, 0.44), 0.75, 0.8, 1.5)
			"craft_tile":
				m = _finish("planks", Color(1.12, 1.05, 0.92), 0.8, 0.6, 2.5)
			"bark_log":
				m = _finish("bark", Color(1, 1, 1), 0.9, 1.0, 3.0)
			# Tools and gathered things.
			"rock":
				m = _finish("rock", Color(0.66, 0.64, 0.61), 0.85, 1.0, 3.0)
			"sand":
				m = _finish("sand", Color(0.98, 0.86, 0.64), 0.95, 0.8, 3.0)
			"dirt":
				m = _finish("dirt", Color.WHITE, 0.95, 1.0, 3.0)
			"log_end":
				var le := _finish("end_grain", Color.WHITE, 0.8, 0.6, 1.0)
				# Planar from the front so the rings sit centred on the cut.
				le.uv1_triplanar = false
				m = le
			"apple":
				var ap := _finish("", Color(0.78, 0.13, 0.11), 0.28, 0.0)
				ap.rim_enabled = true
				ap.rim = 0.25
				m = ap
			"coal":
				var co := _finish("", Color(0.07, 0.07, 0.08), 0.32, 0.0)
				co.metallic_specular = 0.8
				m = co
			"ore_copper":
				m = _metal(Color(0.85, 0.48, 0.28), 0.38)
			"ore_iron":
				m = _metal(Color(0.8, 0.66, 0.58), 0.42)
			"ore_gold":
				m = _metal(Color(1.0, 0.78, 0.25), 0.22)
			"iron_tool":
				m = _metal(Color(0.72, 0.74, 0.77), 0.3)
			"water_fill":
				var wf := _finish("", Color(0.22, 0.5, 0.78), 0.06, 0.0)
				wf.metallic_specular = 0.9
				m = wf
			_:
				push_warning("Unknown building material: " + key)
				m = Art.material(Color.MAGENTA)
	_materials[key] = m
	return m


static func _finish(texture: String, color: Color, roughness: float, normal: float, scale := 1.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = roughness
	m.vertex_color_use_as_albedo = true
	if texture != "":
		m.albedo_texture = load("res://textures/%s.png" % texture)
		m.uv1_triplanar = true
		m.uv1_triplanar_sharpness = 6.0
		m.uv1_scale = Vector3.ONE * scale
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
		if normal > 0.0 and ResourceLoader.exists("res://textures/%s_n.png" % texture):
			m.normal_enabled = true
			m.normal_texture = load("res://textures/%s_n.png" % texture)
			m.normal_scale = normal
	return m


static func _glass(c: Array) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/glass.gdshader")
	m.set_shader_parameter("tint", Color(c[0], c[1], c[2]))
	m.set_shader_parameter("clarity", c[3])
	m.render_priority = 1
	return m


static func _metal(color: Color, roughness: float) -> StandardMaterial3D:
	var m := _finish("", color, roughness, 0.0)
	m.metallic = 1.0
	m.metallic_specular = 0.6
	return m


## One mesh per item, one surface per material it uses. Furniture and windows
## are our own detailed models; plain shapes are soft rounded boxes.
## `joined` (full blocks only) says which sides touch another block, so the
## edges between neighbours stay square and only the outside is rounded.
## `flat` says which sides touch any other piece: those edges stay square too
## (their faces are still drawn), so slabs and stairs close up against walls.
static func mesh(item_id: StringName, joined := 0, shape := "", flat := 0) -> ArrayMesh:
	var key := "%s#%d#%s#%d" % [item_id, joined, shape, flat]
	if _meshes.has(key):
		return _meshes[key]
	var is_furniture: bool = Items.get_item(item_id).get("kind") == "furniture"
	var model := model_mesh(item_id, shape) if shape == "" or is_furniture else null
	_meshes[key] = model if model != null else build_mesh(item_id, true, joined, shape, flat)
	return _meshes[key]


## The Blender-made model for furniture, windows and doors (res://models/*.glb,
## made by tools/blender/build_models.py), with the game's own materials put
## on by name. null when the item has no model.
## variant picks another model of the same furniture ("pair_r" -> bed_pair_r).
static func model_mesh(item_id: StringName, variant := "") -> ArrayMesh:
	var item := Items.get_item(item_id)
	var model := ""
	var frame := ""
	var glass := "glass_clear"
	if item.get("kind") == "furniture":
		model = furniture()[item["furniture"]].get("model", "")
	elif item.get("kind") == "piece" and item["piece"] == "window":
		model = "window"
		var glassy := (item["material"] as String).begins_with("glass")
		frame = FRAME_PAINT if glassy else item["material"]
		glass = item["material"] if glassy else "glass_clear"
	elif item.get("kind") in ["axe", "pickaxe", "sword", "resource", "block", "bucket"]:
		model = "items/" + String(item_id)
	if model != "" and variant != "":
		model += "_" + variant
	var path := "res://models/%s.glb" % model
	if model == "" or not ResourceLoader.exists(path):
		return null
	var scene: Node = (load(path) as PackedScene).instantiate()
	var found := _first_mesh(scene)
	var out: ArrayMesh = null
	if found != null:
		out = found.mesh.duplicate()
		for i in out.get_surface_count():
			var mat := out.surface_get_material(i)
			var name := mat.resource_name if mat != null else out.surface_get_name(i)
			if name == "$frame":
				name = frame if frame != "" else FRAME_PAINT
			elif name == "$glass":
				name = glass
			out.surface_set_material(i, surface_material(name))
	scene.free()
	return out


static func _first_mesh(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh is ArrayMesh:
		return node
	for child in node.get_children():
		var m := _first_mesh(child)
		if m != null:
			return m
	return null


static func is_glass(item_id: StringName) -> bool:
	return String(Items.get_item(item_id).get("material", "")).begins_with("glass")


## True for pieces that fill their whole cell (they join up with neighbours).
static func is_full_block(item_id: StringName) -> bool:
	var item := Items.get_item(item_id)
	return item.get("kind") == "piece" and item.get("piece") == "block"


## Builds an item's model from scratch (tools/bake_models.gd saves these).
static func build_mesh(item_id: StringName, bake := true, joined := 0, shape := "", flat := 0) -> ArrayMesh:
	var item := Items.get_item(item_id)
	var kit := ModelKit.new()
	kit.bake = bake
	if item.get("kind") == "furniture":
		kit.ground = true
		if not FurnitureBuilder.build(kit, item["furniture"]):
			for b in boxes(item):
				kit.box(b[2], b[0], b[1], 0.02)
	elif item.get("kind") == "piece" and item["piece"] == "window":
		kit.ground = false
		var glassy := (item["material"] as String).begins_with("glass")
		FurnitureBuilder.window(kit, FRAME_PAINT if glassy else item["material"], item["material"] if glassy else "glass_clear")
	else:
		kit.ground = false
		for b in boxes(item, shape):
			var size: Vector3 = b[0]
			var key: String = b[2]
			var r := minf(0.028, minf(size.x, minf(size.y, size.z)) * 0.18)
			if key.begins_with("glass"):
				r = 0.006
			kit.box(key, size, b[1], r, -1, true, joined, _box_flat(size, b[1], flat))
	return kit.commit(surface_material)


## The sides of one box (in the piece's own space, cell from y 0 to 1 and
## -0.5 to 0.5 across) that lie on the cell's edge where `flat` says another
## piece is. Sides inside the cell, like a slab's top, keep their rounding.
static func _box_flat(size: Vector3, center: Vector3, flat: int) -> int:
	if flat == 0:
		return 0
	var out := 0
	var lo := Vector3(-0.5, 0.0, -0.5)
	var hi := Vector3(0.5, 1.0, 0.5)
	for a in 3:
		if flat & (1 << (a * 2)) and absf(center[a] - size[a] * 0.5 - lo[a]) < 0.002:
			out |= 1 << (a * 2)
		if flat & (1 << (a * 2 + 1)) and absf(center[a] + size[a] * 0.5 - hi[a]) < 0.002:
			out |= 1 << (a * 2 + 1)
	return out


## Our own box with softly bevelled edges, so blocks catch a little light along
## their edges instead of looking razor sharp. bevel 0 gives a plain box.
static func rounded_box(st: SurfaceTool, size: Vector3, center: Vector3, bevel: float) -> void:
	var h := size * 0.5
	var inner := h - Vector3.ONE * bevel
	var axes := [Vector3.RIGHT, Vector3.UP, Vector3.BACK]
	# Faces.
	for a in 3:
		for s: float in [-1.0, 1.0]:
			var n: Vector3 = axes[a] * s
			var u: Vector3 = axes[(a + 1) % 3]
			var v: Vector3 = axes[(a + 2) % 3]
			var c := center + n * h[a]
			var du: Vector3 = u * inner[(a + 1) % 3]
			var dv: Vector3 = v * inner[(a + 2) % 3]
			_quad(st, c - du - dv, c + du - dv, c + du + dv, c - du + dv, n)
	if bevel <= 0.0:
		return
	# Edge strips.
	for a in 3:
		var b := (a + 1) % 3
		var k := (a + 2) % 3
		for sa: float in [-1.0, 1.0]:
			for sb: float in [-1.0, 1.0]:
				var n: Vector3 = ((axes[a] as Vector3) * sa + (axes[b] as Vector3) * sb).normalized()
				var p1: Vector3 = center + axes[a] * sa * h[a] + axes[b] * sb * inner[b]
				var p2: Vector3 = center + axes[a] * sa * inner[a] + axes[b] * sb * h[b]
				var dk: Vector3 = axes[k] * inner[k]
				_quad(st, p1 - dk, p2 - dk, p2 + dk, p1 + dk, n)
	# Corners.
	for sx: float in [-1.0, 1.0]:
		for sy: float in [-1.0, 1.0]:
			for sz: float in [-1.0, 1.0]:
				var n := Vector3(sx, sy, sz).normalized()
				var c0 := center + Vector3(sx * h.x, sy * inner.y, sz * inner.z)
				var c1 := center + Vector3(sx * inner.x, sy * h.y, sz * inner.z)
				var c2 := center + Vector3(sx * inner.x, sy * inner.y, sz * h.z)
				_tri(st, c0, c1, c2, n)


static func _quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, n: Vector3) -> void:
	_tri(st, a, b, c, n)
	_tri(st, a, c, d, n)


## Godot draws clockwise faces, so wind each triangle to face along `n`.
static func _tri(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, n: Vector3) -> void:
	var order := [a, c, b] if (b - a).cross(c - a).dot(n) > 0.0 else [a, b, c]
	for p: Vector3 in order:
		st.set_normal(n)
		st.set_uv(Vector2(p.x + p.z, p.y))
		st.add_vertex(p)
