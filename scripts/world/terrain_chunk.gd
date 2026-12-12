class_name TerrainChunk
extends Node3D
## One 16 x 16 x 16 m piece of the world: its ground blocks and their collision,
## any water, and the trees, bushes and rocks growing on it.
## Built from data a worker thread made (see TerrainGenerator.generate_chunk).

static var PROP_KINDS: Array = TreeBuilder.all_kinds() + ["bush", "rock"]
## How many times a tree can be shaken before it needs a rest.
const SHAKES_PER_TREE := 3
const SHAKE_REGROW_SECONDS := 90.0

var coord: Vector3i
var has_ground := false

## Trees you can interact with: kind, transform (local), key, shakes left, hits.
var trees: Array[Dictionary] = []

var _ground: MeshInstance3D
var _ground_body: StaticBody3D
var _ground_shape: CollisionShape3D
var _water: MeshInstance3D
var _props_body: StaticBody3D
var _multimeshes: Dictionary = {}
var _props_data: Dictionary = {}


func _init(chunk_coord: Vector3i) -> void:
	coord = chunk_coord
	name = "Chunk_%d_%d_%d" % [coord.x, coord.y, coord.z]
	position = Vector3(coord) * TerrainGenerator.CHUNK_SIZE


## Replaces everything with freshly generated data. `removed` holds keys of
## trees that were chopped down, so they stay gone.
func apply(data: Dictionary, removed: Dictionary, plant_edits: Dictionary = {}) -> void:
	has_ground = not data["empty"]
	if has_ground:
		_ensure_ground()
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = data["vertices"]
		arrays[Mesh.ARRAY_NORMAL] = data["normals"]
		arrays[Mesh.ARRAY_TANGENT] = data["tangents"]
		arrays[Mesh.ARRAY_TEX_UV] = data["uv"]
		arrays[Mesh.ARRAY_COLOR] = data["colors"]
		arrays[Mesh.ARRAY_INDEX] = data["indices"]
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		_ground.mesh = mesh
		var shape := ConcavePolygonShape3D.new()
		shape.backface_collision = true
		shape.set_faces(data["faces"])
		_ground_shape.shape = shape
		_ground_shape.disabled = false
	elif _ground != null:
		_ground.mesh = null
		_ground_shape.disabled = true
	apply_water(data)
	_props_data = data["props"]
	_build_props(data["props"], removed)
	_build_plants(data["props"].get("plants", []), plant_edits)


## Swaps in a new water mesh (or clears it). Water changes on its own as it
## flows, so this also runs without rebuilding the ground.
func apply_water(data: Dictionary) -> void:
	if not data.has("water_vertices"):
		if _water != null:
			_water.mesh = null
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = data["water_vertices"]
	arrays[Mesh.ARRAY_NORMAL] = data["water_normals"]
	arrays[Mesh.ARRAY_INDEX] = data["water_indices"]
	if data.has("water_colors"):
		arrays[Mesh.ARRAY_COLOR] = data["water_colors"]
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	if _water == null:
		_water = MeshInstance3D.new()
		_water.name = "Water"
		_water.material_override = Art.water_material()
		_water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(_water)
	_water.mesh = mesh


func _ensure_ground() -> void:
	if _ground != null:
		return
	_ground = MeshInstance3D.new()
	_ground.name = "Ground"
	_ground.material_override = Art.terrain_material()
	add_child(_ground)
	_ground_body = StaticBody3D.new()
	_ground_body.collision_layer = 1
	_ground_body.collision_mask = 0
	_ground_shape = CollisionShape3D.new()
	_ground_body.add_child(_ground_shape)
	add_child(_ground_body)


func _build_props(props: Dictionary, removed: Dictionary) -> void:
	# Keep the shake state of trees that survive a rebuild (e.g. after digging nearby).
	var old_state := {}
	for t in trees:
		old_state[t["key"]] = t
	trees.clear()
	if _props_body != null:
		for child in _props_body.get_children():
			_props_body.remove_child(child)
			child.queue_free()

	for kind in PROP_KINDS:
		var list: Array = props.get(kind, [])
		if list.is_empty() and not _multimeshes.has(kind):
			continue
		var visible: Array[Transform3D] = []
		for xform: Transform3D in list:
			var key := "%d,%d,%d,%d,%d" % [coord.x, coord.y, coord.z, roundi(xform.origin.x * 10.0), roundi(xform.origin.z * 10.0)]
			if removed.has(key):
				continue
			visible.append(xform)
			if kind in TerrainGenerator.TREE_KINDS:
				var state: Dictionary = old_state.get(key, {})
				var index := trees.size()
				trees.append({
					"kind": kind,
					"xform": xform,
					"key": key,
					"mm_index": visible.size() - 1,
					"shakes": state.get("shakes", SHAKES_PER_TREE),
					"rested_at": state.get("rested_at", 0.0),
					"hits": state.get("hits", 0),
				})
				_add_trunk_shape(xform, index)
			elif kind == "rock":
				_add_rock_shape(xform, key, visible.size() - 1)
		_set_multimesh(kind, visible)


func _props() -> StaticBody3D:
	if _props_body == null:
		_props_body = StaticBody3D.new()
		_props_body.name = "Props"
		_props_body.collision_layer = 4
		_props_body.collision_mask = 0
		add_child(_props_body)
	return _props_body


func _add_trunk_shape(xform: Transform3D, tree_index: int) -> void:
	var kind: String = trees[tree_index]["kind"]
	for box: AABB in BlockTree.boxes(kind):
		var shape := CollisionShape3D.new()
		var b := BoxShape3D.new()
		b.size = box.size
		shape.shape = b
		shape.transform = Transform3D(xform.basis.orthonormalized(), xform * box.get_center())
		shape.set_meta(&"tree_index", tree_index)
		_props().add_child(shape)


func _add_smooth_trunk_shape(xform: Transform3D, tree_index: int) -> void:
	var cylinder := CylinderShape3D.new()
	cylinder.radius = 0.35 * xform.basis.get_scale().x
	cylinder.height = 3.2 * xform.basis.get_scale().y
	var shape := CollisionShape3D.new()
	shape.shape = cylinder
	shape.position = xform.origin + Vector3.UP * cylinder.height * 0.5
	shape.set_meta(&"tree_index", tree_index)
	_props().add_child(shape)


func _add_rock_shape(xform: Transform3D, key: String, mm_index: int) -> void:
	var sphere := SphereShape3D.new()
	sphere.radius = 0.55 * xform.basis.get_scale().x
	var shape := CollisionShape3D.new()
	shape.shape = sphere
	shape.position = xform.origin
	shape.set_meta(&"rock_key", key)
	shape.set_meta(&"rock_index", mm_index)
	_props().add_child(shape)


## A tree planted by the player (grown from a sapling), added right away.
func add_prop(kind: String, xform: Transform3D, removed: Dictionary) -> void:
	if not _props_data.has(kind):
		_props_data[kind] = []
	_props_data[kind].append(xform)
	_build_props(_props_data, removed)


## The key of the ground rock a ray hit ("" if it wasn't a rock).
func rock_key_from_hit(shape_index: int) -> String:
	if shape_index < 0 or _props_body == null:
		return ""
	var owner_id := _props_body.shape_find_owner(shape_index)
	var node := _props_body.shape_owner_get_owner(owner_id) as Node
	if node == null or not node.has_meta(&"rock_key"):
		return ""
	return node.get_meta(&"rock_key")


## Takes a broken rock away: hides it and its collision. Returns where it sat.
func remove_rock(key: String) -> Vector3:
	var at := global_position
	for child in _props_body.get_children():
		if child.get_meta(&"rock_key", "") == key:
			var shape := child as CollisionShape3D
			at = global_transform * shape.position
			shape.disabled = true
			shape.set_meta(&"rock_key", "")
			var mm: MultiMesh = (_multimeshes["rock"] as MultiMeshInstance3D).multimesh
			mm.set_instance_transform(int(shape.get_meta(&"rock_index")), Transform3D(Basis().scaled(Vector3.ONE * 0.001), Vector3(0, -50, 0)))
	return at


func _set_multimesh(kind: String, transforms: Array[Transform3D]) -> void:
	var mmi: MultiMeshInstance3D = _multimeshes.get(kind)
	if mmi == null:
		mmi = MultiMeshInstance3D.new()
		mmi.name = kind
		add_child(mmi)
		_multimeshes[kind] = mmi
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	match kind:
		"bush": mm.mesh = Art.bush_mesh()
		"rock": mm.mesh = Art.rock_mesh()
		_: mm.mesh = Art.tree_mesh(kind)
	mm.instance_count = transforms.size()
	for i in transforms.size():
		mm.set_instance_transform(i, transforms[i])
	mmi.multimesh = mm
	# Small things pop out at a distance to save draw time on the phone.
	mmi.visibility_range_end = 60.0 if kind == "bush" else 0.0


## Finds the tree a ray hit, from the collider and shape index of the hit.
func tree_index_from_hit(shape_index: int) -> int:
	if shape_index < 0 or _props_body == null:
		return -1
	var owner_id := _props_body.shape_find_owner(shape_index)
	var node := _props_body.shape_owner_get_owner(owner_id) as Node
	if node == null or not node.has_meta(&"tree_index"):
		return -1
	return node.get_meta(&"tree_index")


func is_props_body(body: Object) -> bool:
	return _props_body != null and body == _props_body


func tree_world_transform(index: int) -> Transform3D:
	return global_transform * (trees[index]["xform"] as Transform3D)


## A little wiggle when a tree is shaken or hit.
func wobble_tree(index: int, strength := 1.0) -> void:
	var tree := trees[index]
	var mm: MultiMesh = (_multimeshes[tree["kind"]] as MultiMeshInstance3D).multimesh
	var base: Transform3D = tree["xform"]
	var i: int = tree["mm_index"]
	var tween := create_tween()
	tween.tween_method(func(t: float) -> void:
		# A felled tree stays hidden even if a wiggle was still playing.
		if tree.get("felled", false):
			return
		var angle := sin(t * TAU * 3.0) * (1.0 - t) * 0.08 * strength
		var axis := Vector3(1, 0, 0.4).normalized()
		mm.set_instance_transform(i, Transform3D(Basis(axis, angle) * base.basis, base.origin)),
		0.0, 1.0, 0.55)


## Hides a felled tree and switches off its collision.
func remove_tree(index: int) -> void:
	var tree := trees[index]
	var mm: MultiMesh = (_multimeshes[tree["kind"]] as MultiMeshInstance3D).multimesh
	mm.set_instance_transform(tree["mm_index"], Transform3D(Basis().scaled(Vector3.ONE * 0.001), Vector3(0, -50, 0)))
	for child in _props_body.get_children():
		if child.get_meta(&"tree_index", -1) == index:
			(child as CollisionShape3D).disabled = true
	tree["felled"] = true


## Indexes of standing trees whose trunk rests on a ground cell (world coords).
func trees_on(cell: Vector3i) -> Array[int]:
	var found: Array[int] = []
	for i in trees.size():
		if trees[i].get("felled", false):
			continue
		var base: Vector3 = position + (trees[i]["xform"] as Transform3D).origin
		if Vector3i(floori(base.x), floori(base.y - 0.5), floori(base.z)) == cell:
			found.append(i)
	return found


# ------------------------------------------------------------------ plants

## Grass and flowers on this chunk, by world cell: [kind, tint, yaw, size, offset].
var plants: Dictionary = {}
var _plant_meshes: Dictionary = {}


func _build_plants(natural: Array, plant_edits: Dictionary) -> void:
	plants.clear()
	var origin := coord * TerrainGenerator.CHUNK_SIZE
	for p: Array in natural:
		plants[origin + (p[0] as Vector3i)] = p.slice(1)
	for cell: Vector3i in plant_edits:
		if _owns(cell):
			_put_plant(cell, plant_edits[cell])
	_draw_plants()


## Adds (or with "" removes) one plant right away, without a full rebuild.
func set_plant(cell: Vector3i, kind: String) -> void:
	_put_plant(cell, kind)
	_draw_plants()


func _put_plant(cell: Vector3i, kind: String) -> void:
	if kind == "":
		plants.erase(cell)
		return
	var h := absi(hash(cell))
	var tint := Color(0.9, 1.0, 0.86) if kind in Plants.GRASS else Color.WHITE
	plants[cell] = [kind, tint, (h % 628) / 100.0, 1.0, Vector2.ZERO]


func _owns(cell: Vector3i) -> bool:
	var local := cell - coord * TerrainGenerator.CHUNK_SIZE
	var n := TerrainGenerator.CHUNK_SIZE
	return local.x >= 0 and local.y >= 0 and local.z >= 0 and local.x < n and local.y < n and local.z < n


func _draw_plants() -> void:
	var by_kind := {}
	var origin := Vector3(coord * TerrainGenerator.CHUNK_SIZE)
	for cell: Vector3i in plants:
		var p: Array = plants[cell]
		if not by_kind.has(p[0]):
			by_kind[p[0]] = []
		by_kind[p[0]].append([cell, p])
	for kind: String in _plant_meshes.keys():
		if not by_kind.has(kind):
			(_plant_meshes[kind] as MultiMeshInstance3D).multimesh.instance_count = 0
	for kind: String in by_kind:
		var mmi: MultiMeshInstance3D = _plant_meshes.get(kind)
		if mmi == null:
			mmi = MultiMeshInstance3D.new()
			mmi.name = "plant_" + kind
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			# Grass fades out first; tall flowers stay a little longer.
			mmi.visibility_range_end = 45.0 if kind in Plants.GRASS else 60.0
			add_child(mmi)
			_plant_meshes[kind] = mmi
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_custom_data = true
		mm.mesh = Plants.mesh(kind)
		var list: Array = by_kind[kind]
		mm.instance_count = list.size()
		for i in list.size():
			var cell: Vector3i = list[i][0]
			var p: Array = list[i][1]
			var off: Vector2 = p[4]
			# Like Minecraft's plants: crossed corner to corner, never turned or
			# resized, only nudged a little off the middle of their block.
			mm.set_instance_transform(i, Transform3D(Basis(), Vector3(cell) - origin + Vector3(0.5 + off.x * 0.8, 0.0, 0.5 + off.y * 0.8)))
			mm.set_instance_custom_data(i, p[1])
		mmi.multimesh = mm
