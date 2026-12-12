extends SceneTree
## Headless check: generate chunks, time them, and sanity-check the mesh data.

func _init() -> void:
	var gen := TerrainGenerator.new(4242)
	var spawn := gen.find_spawn()
	print("spawn ", spawn)
	var center := Vector3i(floori(spawn.x / 16), floori(spawn.y / 16), floori(spawn.z / 16))
	var t0 := Time.get_ticks_usec()
	var count := 0
	var meshed := 0
	var tris := 0
	for z in range(-1, 2):
		for x in range(-1, 2):
			var col := Vector2i(center.x + x, center.z + z)
			var layers := gen.surface_layers(col)
			for y in range(layers.x, layers.y + 1):
				var d := gen.generate_chunk(Vector3i(col.x, y, col.y), {})
				count += 1
				if not d["empty"]:
					meshed += 1
					tris += (d["indices"] as PackedInt32Array).size() / 3
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	print("chunks %d (meshed %d) tris %d in %.1f ms (%.1f ms each)" % [count, meshed, tris, ms, ms / count])
	# Deep underground: fully solid, should be skipped quickly.
	t0 = Time.get_ticks_usec()
	var deep := gen.generate_chunk(Vector3i(center.x, -10, center.z), {})
	print("deep empty=%s in %.2f ms" % [deep["empty"], (Time.get_ticks_usec() - t0) / 1000.0])
	# Dig a shaft: edits make an underground chunk produce a mesh.
	var edits := {}
	var c := Vector3i(center.x, -10, center.z)
	var inner := {}
	for y in range(-160, -150):
		for z in range(-2, 3):
			for x in range(-2, 3):
				var p := c * 16 + Vector3i(8 + x, 0, 8 + z)
				p.y = y
				inner[p] = -1.0 if absi(x) < 2 and absi(z) < 2 else 0.5
	edits[c] = inner
	t0 = Time.get_ticks_usec()
	var dug := gen.generate_chunk(c, edits)
	print("dug chunk empty=%s tris=%d in %.1f ms" % [dug["empty"], (dug.get("indices", PackedInt32Array()) as PackedInt32Array).size() / 3, (Time.get_ticks_usec() - t0) / 1000.0])
	# Bottom of the world
	var bottom := gen.generate_chunk(Vector3i(center.x, -26, center.z), {})
	print("bottom chunk empty=%s" % bottom["empty"])
	# Ores
	var found := {}
	for i in 4000:
		var p := Vector3(randf_range(-300, 300), randf_range(-390, -5), randf_range(-300, 300))
		var o := gen.ore_at(p)
		found[o] = found.get(o, 0) + 1
	print("ore samples ", found)
	# Normals point out of the ground on the surface (mostly up).
	var d0 := gen.generate_chunk(Vector3i(center.x, floori(spawn.y / 16), center.z), {})
	if not d0["empty"]:
		var up := 0
		for nrm: Vector3 in d0["normals"]:
			if nrm.y > 0.0:
				up += 1
		print("normals up: %d of %d" % [up, (d0["normals"] as PackedVector3Array).size()])
	quit()
