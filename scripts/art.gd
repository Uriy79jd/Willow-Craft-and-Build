class_name Art
extends RefCounted
## The game's look in one place: soft, rounded, slightly cartoony shapes and a
## warm palette. Meshes and materials are built once (on the main thread) and shared.

const BARK := Color(0.47, 0.33, 0.24)
const LEAVES := Color(0.35, 0.6, 0.3)
const LEAVES_LIGHT := Color(0.48, 0.7, 0.36)
const APPLE := Color(0.86, 0.22, 0.2)
const ROCK := Color(0.66, 0.65, 0.62)
const WATER := Color(0.42, 0.72, 0.82, 0.72)

static var _cache: Dictionary = {}


static func material(color: Color, roughness := 0.9) -> StandardMaterial3D:
	var key := "mat_%s_%s" % [color.to_html(), roughness]
	if _cache.has(key):
		return _cache[key]
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = roughness
	m.specular_mode = BaseMaterial3D.SPECULAR_TOON
	m.rim_enabled = true
	m.rim = 0.25
	m.rim_tint = 0.6
	if color.a < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_cache[key] = m
	return m


static func terrain_material() -> ShaderMaterial:
	if _cache.has("terrain"):
		return _cache["terrain"]
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/terrain.gdshader")
	for name in ["grass", "dirt", "sand", "rock"]:
		m.set_shader_parameter(name + "_tex", load("res://textures/%s.png" % name))
		m.set_shader_parameter(name + "_n", load("res://textures/%s_n.png" % name))
	m.set_shader_parameter("ore_mask", load("res://textures/ore_mask.png"))
	_cache["terrain"] = m
	return m


## Building materials use world-space projection, so brick and plank patterns
## line up across neighbouring blocks like one continuous wall.
static func block_material(texture_name: String) -> StandardMaterial3D:
	var key := "block_" + texture_name
	if _cache.has(key):
		return _cache[key]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://textures/%s.png" % texture_name)
	m.normal_enabled = true
	m.normal_texture = load("res://textures/%s_n.png" % texture_name)
	m.normal_scale = 0.8
	m.roughness = 0.85
	m.vertex_color_use_as_albedo = true
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_triplanar_sharpness = 8.0
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_cache[key] = m
	return m


## Gently rippling water with a soft, see-through edge.
static func water_material() -> ShaderMaterial:
	if _cache.has("water"):
		return _cache["water"]
	var noise := FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = 0.02
	noise.fractal_octaves = 3
	var ripples := NoiseTexture2D.new()
	ripples.width = 256
	ripples.height = 256
	ripples.seamless = true
	ripples.as_normal_map = true
	ripples.bump_strength = 6.0
	ripples.noise = noise
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/water.gdshader")
	m.set_shader_parameter("ripples", ripples)
	_cache["water"] = m
	return m


## Tinted glass: the tint and its frame are baked into each glass texture.
static func glass_material(texture_name: String) -> StandardMaterial3D:
	var key := "glass_" + texture_name
	if _cache.has(key):
		return _cache[key]
	var m := StandardMaterial3D.new()
	m.albedo_texture = load("res://textures/%s.png" % texture_name)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.roughness = 0.04
	m.metallic_specular = 0.9
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_triplanar_sharpness = 8.0
	_cache[key] = m
	return m


## Merges primitive shapes into one mesh, one surface per material, so a whole
## tree draws in two calls.
static func merged(parts: Array) -> ArrayMesh:
	var by_material: Dictionary = {}
	for part in parts:
		var mat: Material = part[2]
		if not by_material.has(mat):
			var st := SurfaceTool.new()
			by_material[mat] = st
		(by_material[mat] as SurfaceTool).append_from(part[0], 0, part[1])
	var mesh := ArrayMesh.new()
	for mat in by_material:
		(by_material[mat] as SurfaceTool).commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, mat)
	return mesh


static func _sphere(radius: float, segments := 12, rings := 7) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = radius
	s.height = radius * 2.0
	s.radial_segments = segments
	s.rings = rings
	return s


## Our own tree models, grown by TreeBuilder (no ready-made shapes).
static func tree_mesh(kind: String) -> ArrayMesh:
	var key := "tree_" + kind
	if not _cache.has(key):
		_cache[key] = TreeBuilder.build(kind)
	return _cache[key]


## A material using one of our textures with the mesh's own UVs, tinted.
static func textured(texture_name: String, tint: Color, uv_scale := Vector2.ONE) -> StandardMaterial3D:
	var key := "tex_%s_%s_%s" % [texture_name, tint.to_html(), uv_scale]
	if _cache.has(key):
		return _cache[key]
	var m := material(tint)
	m.albedo_texture = load("res://textures/%s.png" % texture_name)
	m.normal_enabled = true
	m.normal_texture = load("res://textures/%s_n.png" % texture_name)
	m.normal_scale = 0.7
	m.uv1_scale = Vector3(uv_scale.x, uv_scale.y, 1)
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_cache[key] = m
	return m


## A tapered branch from `from` pointing along `dir`, as a mesh part.
static func _branch_part(radius: float, length: float, from: Vector3, dir: Vector3, mat: Material) -> Array:
	var d := dir.normalized()
	var axis := Vector3.UP.cross(d)
	var basis := Basis() if axis.length() < 0.001 else Basis(axis.normalized(), Vector3.UP.angle_to(d))
	return [_trunk(radius * 0.6, radius, length), Transform3D(basis, from + d * length * 0.5), mat]


static func _trunk(top: float, bottom: float, height: float) -> CylinderMesh:
	var trunk := CylinderMesh.new()
	trunk.top_radius = top
	trunk.bottom_radius = bottom
	trunk.height = height
	trunk.radial_segments = 8
	trunk.rings = 1
	return trunk


## A little cluster of wildflowers in mixed colours.
static func flowers_mesh() -> ArrayMesh:
	if _cache.has("flowers"):
		return _cache["flowers"]
	var stem := CylinderMesh.new()
	stem.top_radius = 0.012
	stem.bottom_radius = 0.018
	stem.height = 0.32
	stem.radial_segments = 4
	stem.rings = 1
	var green := material(Color(0.4, 0.66, 0.32))
	var colours := [Color(1.0, 0.86, 0.4), Color(0.98, 0.62, 0.72), Color(0.72, 0.66, 0.98), Color(1, 0.98, 0.94)]
	var parts: Array = []
	var spots := [Vector2(0, 0), Vector2(0.22, 0.1), Vector2(-0.18, 0.16), Vector2(0.05, -0.22), Vector2(-0.2, -0.12), Vector2(0.26, -0.18)]
	for i in spots.size():
		var p: Vector2 = spots[i]
		var h := 0.24 + (i % 3) * 0.05
		parts.append([stem, Transform3D(Basis().scaled(Vector3(1, h / 0.32, 1)), Vector3(p.x, h * 0.5, p.y)), green])
		parts.append([_sphere(0.06, 6, 3), Transform3D(Basis().scaled(Vector3(1, 0.6, 1)), Vector3(p.x, h, p.y)), material(colours[i % colours.size()], 0.7)])
	_cache["flowers"] = merged(parts)
	return _cache["flowers"]


## A tuft of grass: a dozen thin, curved blades of our own, darker at the root.
## Blades lean a little outward from the middle so the tuft looks full.
static func grass_mesh() -> ArrayMesh:
	if _cache.has("grass"):
		return _cache["grass"]
	var rng := RandomNumberGenerator.new()
	rng.seed = 512
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var shades := PackedVector2Array()
	var indices := PackedInt32Array()
	const SEGMENTS := 3
	for blade in 20:
		var a := rng.randf() * TAU
		var r := sqrt(rng.randf()) * 0.24
		var root := Vector3(cos(a) * r, 0.0, sin(a) * r)
		var height := rng.randf_range(0.13, 0.3)
		var width := rng.randf_range(0.028, 0.045)
		var face := rng.randf() * TAU
		var across := Vector3(cos(face), 0.0, sin(face))
		var lean_dir := Vector3(cos(a), 0.0, sin(a)) if r > 0.02 else across.cross(Vector3.UP)
		var lean := rng.randf_range(0.05, 0.16)
		var shade := rng.randf_range(0.85, 1.1)
		var start := verts.size()
		for i in SEGMENTS + 1:
			var t := float(i) / SEGMENTS
			var centre := root + Vector3.UP * height * t + lean_dir * lean * t * t
			var w := width * (1.0 - t * 0.92)
			for side in [-1.0, 1.0]:
				verts.append(centre + across * w * 0.5 * side)
				normals.append(Vector3.UP)
				uvs.append(Vector2(0.5 + side * 0.5, t))
				shades.append(Vector2(lerpf(0.62, 1.12, t) * shade, 0.0))
		for i in SEGMENTS:
			var b := start + i * 2
			indices.append_array([b, b + 2, b + 1, b + 1, b + 2, b + 3])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TEX_UV2] = shades
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/grass.gdshader")
	mesh.surface_set_material(0, mat)
	_cache["grass"] = mesh
	return mesh


static func bush_mesh() -> ArrayMesh:
	if not _cache.has("bush"):
		_cache["bush"] = TreeBuilder.build_bush()
	return _cache["bush"]


static func rock_mesh() -> ArrayMesh:
	if not _cache.has("rock"):
		_cache["rock"] = TreeBuilder.build_rock()
	return _cache["rock"]


static func pickup_mesh(item: StringName) -> Mesh:
	var key := "pickup_%s" % item
	if _cache.has(key):
		return _cache[key]
	var mesh: Mesh
	match item:
		&"wood":
			var log := CylinderMesh.new()
			log.top_radius = 0.12
			log.bottom_radius = 0.12
			log.height = 0.45
			log.radial_segments = 8
			mesh = merged([[log, Transform3D(Basis(Vector3.FORWARD, PI / 2), Vector3.ZERO), material(BARK)]])
		&"leaves":
			mesh = merged([[_sphere(0.2, 8, 4), Transform3D(Basis().scaled(Vector3(1.2, 0.5, 1)), Vector3.ZERO), material(LEAVES_LIGHT)]])
		&"sticks":
			var twig := CylinderMesh.new()
			twig.top_radius = 0.03
			twig.bottom_radius = 0.04
			twig.height = 0.5
			twig.radial_segments = 5
			var bark := material(BARK.lightened(0.1))
			mesh = merged([
				[twig, Transform3D(Basis(Vector3.FORWARD, PI / 2.2), Vector3.ZERO), bark],
				[twig, Transform3D(Basis(Vector3.FORWARD, -PI / 2.6).scaled(Vector3(1, 0.6, 1)), Vector3(0.05, 0.04, 0.05)), bark],
			])
		&"apples":
			var stem := CylinderMesh.new()
			stem.top_radius = 0.015
			stem.bottom_radius = 0.02
			stem.height = 0.1
			mesh = merged([
				[_sphere(0.14, 10, 6), Transform3D(), material(APPLE, 0.45)],
				[stem, Transform3D(Basis(), Vector3(0, 0.15, 0)), material(BARK)],
			])
		&"stone", &"coal", &"copper_ore", &"iron_ore", &"gold_ore":
			var lump := BoxMesh.new()
			lump.size = Vector3(0.26, 0.22, 0.24)
			var parts := [[lump, Transform3D(Basis(Vector3(1, 1, 0).normalized(), 0.5), Vector3.ZERO), material(Color(0.6, 0.59, 0.56), 0.8)]]
			var ore_colors := { &"coal": Color(0.12, 0.12, 0.13), &"copper_ore": Color(0.86, 0.5, 0.3), &"iron_ore": Color(0.88, 0.7, 0.58), &"gold_ore": Color(1.0, 0.82, 0.28) }
			if ore_colors.has(item):
				var nugget := material(ore_colors[item], 0.3 if item == &"gold_ore" else 0.6)
				for p in [Vector3(0.1, 0.07, 0.06), Vector3(-0.08, 0.1, -0.05), Vector3(0.02, -0.06, 0.12)]:
					parts.append([_sphere(0.055, 6, 4), Transform3D(Basis(), p), nugget])
			mesh = merged(parts)
		&"sand", &"soil":
			var heap := _sphere(0.18, 8, 4)
			var tint := Color(0.92, 0.84, 0.62) if item == &"sand" else Color(0.5, 0.36, 0.24)
			mesh = merged([[heap, Transform3D(Basis().scaled(Vector3(1.1, 0.55, 1.1)), Vector3.ZERO), material(tint)]])
		_:
			mesh = merged([[_sphere(0.15, 8, 4), Transform3D(), material(Color(0.6, 0.45, 0.32))]])
	_cache[key] = mesh
	return mesh
