extends SceneTree
## Headless check: generate block chunks, time them, and sanity-check the data.
##   godot --headless --script tests/terrain_test.gd

func _init() -> void:
	var gen := TerrainGenerator.new(4242)
	var spawn := gen.find_spawn()
	print("spawn ", spawn)
	var center := Vector3i(floori(spawn.x / 16), floori(spawn.y / 16), floori(spawn.z / 16))
	var t0 := Time.get_ticks_usec()
	var count := 0
	var meshed := 0
	var tris := 0
	var water := 0
	for z in range(-2, 3):
		for x in range(-2, 3):
			var col := Vector2i(center.x + x, center.z + z)
			var layers := gen.surface_layers(col)
			for y in range(layers.x, layers.y + 1):
				var d := gen.generate_chunk(Vector3i(col.x, y, col.y), {})
				count += 1
				if d.has("water_vertices"):
					water += 1
				if not d["empty"]:
					meshed += 1
					tris += (d["indices"] as PackedInt32Array).size() / 3
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	print("chunks %d (meshed %d, with water %d) tris %d in %.1f ms (%.1f ms each)" % [count, meshed, water, tris, ms, ms / count])
	# Deep underground: fully solid, skipped quickly.
	t0 = Time.get_ticks_usec()
	var deep := gen.generate_chunk(Vector3i(center.x, -10, center.z), {})
	print("deep empty=%s in %.2f ms" % [deep["empty"], (Time.get_ticks_usec() - t0) / 1000.0])
	# Dig a shaft: edits make an underground chunk produce a mesh.
	var c := Vector3i(center.x, -10, center.z)
	var inner := {}
	for y in range(-160, -150):
		for z in range(-1, 2):
			for x in range(-1, 2):
				inner[Vector3i(c.x * 16 + 8 + x, y, c.z * 16 + 8 + z)] = TerrainGenerator.Block.AIR
	t0 = Time.get_ticks_usec()
	var dug := gen.generate_chunk(c, { c: inner })
	print("dug chunk empty=%s tris=%d in %.1f ms" % [dug["empty"], (dug.get("indices", PackedInt32Array()) as PackedInt32Array).size() / 3, (Time.get_ticks_usec() - t0) / 1000.0])
	# Block mix near the surface.
	var kinds := {}
	for i in 3000:
		var x := randi_range(-200, 200)
		var z := randi_range(-200, 200)
		var top := gen.column_top(x, z)
		var b := gen.base_block(x, top - randi_range(0, 8), z, top, 0)
		kinds[b] = kinds.get(b, 0) + 1
	print("blocks near the surface ", kinds)
	# Every surface face points along an axis.
	var d0 := gen.generate_chunk(Vector3i(center.x, floori(spawn.y / 16), center.z), {})
	if not d0["empty"]:
		var up := 0
		for nrm: Vector3 in d0["normals"]:
			if nrm == Vector3.UP:
				up += 1
		print("faces up: %d of %d vertices" % [up, (d0["normals"] as PackedVector3Array).size()])
	quit()
