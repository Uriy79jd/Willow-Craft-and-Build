class_name RoomNav
extends RefCounted
## Walkable grid over the room floor, built from the furniture footprints in room_layout.json.
## Footprints and the room box are in Godot ground coordinates [x, z].

const CELL := 0.1
const MARGIN := 0.22  # Juniper's radius plus a little room

var grid := AStarGrid2D.new()
var origin := Vector2.ZERO
var size := Vector2i.ZERO


func _init(layout: Dictionary) -> void:
	var rmin := Vector2(layout.room.min[0], layout.room.min[1])
	var rmax := Vector2(layout.room.max[0], layout.room.max[1])
	origin = rmin + Vector2(CELL, CELL) * 0.5
	size = Vector2i(int((rmax.x - rmin.x) / CELL), int((rmax.y - rmin.y) / CELL))
	grid.region = Rect2i(Vector2i.ZERO, size)
	grid.cell_size = Vector2(CELL, CELL)
	grid.offset = origin
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	grid.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	grid.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	grid.update()
	for x in size.x:
		for y in size.y:
			var p := cell_to_world(Vector2i(x, y))
			var solid := p.x < rmin.x + MARGIN or p.x > rmax.x - MARGIN or p.y < rmin.y + MARGIN or p.y > rmax.y - MARGIN
			if not solid:
				for fp in layout.footprints:
					var a := Vector2(fp.min[0], fp.min[1]) - Vector2(MARGIN, MARGIN)
					var b := Vector2(fp.max[0], fp.max[1]) + Vector2(MARGIN, MARGIN)
					if p.x > a.x and p.x < b.x and p.y > a.y and p.y < b.y:
						solid = true
						break
			grid.set_point_solid(Vector2i(x, y), solid)


func cell_to_world(c: Vector2i) -> Vector2:
	return origin + Vector2(c) * CELL


func world_to_cell(p: Vector2) -> Vector2i:
	var c := Vector2i(roundi((p.x - origin.x) / CELL), roundi((p.y - origin.y) / CELL))
	return c.clamp(Vector2i.ZERO, size - Vector2i.ONE)


func is_walkable(p: Vector3) -> bool:
	return not grid.is_point_solid(world_to_cell(Vector2(p.x, p.z)))


func nearest_free(c: Vector2i) -> Vector2i:
	if not grid.is_point_solid(c):
		return c
	for r in range(1, 30):
		var best := Vector2i(-1, -1)
		var best_d := INF
		for dx in range(-r, r + 1):
			for dy in range(-r, r + 1):
				if maxi(absi(dx), absi(dy)) != r:
					continue
				var q := c + Vector2i(dx, dy)
				if grid.is_in_boundsv(q) and not grid.is_point_solid(q):
					var d := Vector2(dx, dy).length()
					if d < best_d:
						best_d = d
						best = q
		if best.x >= 0:
			return best
	return c


## Path from one floor point to another. The last point is the exact goal, so a chair or bed
## spot just inside a footprint margin is still reached.
func find_path(from: Vector3, to: Vector3) -> PackedVector3Array:
	var a := nearest_free(world_to_cell(Vector2(from.x, from.z)))
	var b := nearest_free(world_to_cell(Vector2(to.x, to.z)))
	var pts := grid.get_point_path(a, b)
	var out := PackedVector3Array()
	if pts.is_empty():
		out.append(Vector3(to.x, 0.0, to.z))
		return out
	# keep only the corners we can't walk straight past
	var simple: Array[Vector2] = [Vector2(from.x, from.z)]
	var i := 0
	while i < pts.size():
		var j := pts.size() - 1
		while j > i and not _clear_line(simple[-1], pts[j]):
			j -= 1
		simple.append(pts[maxi(j, i)])
		i = maxi(j, i) + 1
	for k in range(1, simple.size()):
		out.append(Vector3(simple[k].x, 0.0, simple[k].y))
	out.append(Vector3(to.x, 0.0, to.z))
	return out


func _clear_line(a: Vector2, b: Vector2) -> bool:
	var n := int(ceil(a.distance_to(b) / (CELL * 0.5)))
	for k in range(1, n):
		var p := a.lerp(b, float(k) / n)
		if grid.is_point_solid(world_to_cell(p)):
			return false
	return true
