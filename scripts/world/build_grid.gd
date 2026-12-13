class_name BuildGrid
extends Node3D
## Placed building pieces and furniture on a 1 m grid, Minecraft-style, drawn in
## batches (one MultiMesh per item per 16 m region) so big builds stay cheap.
## A change redraws only its own region (and the next one over when it sits on
## the edge), at once, in the same frame, and only the collision of the cells
## whose shape changed is made again, so building stays quick however much
## you've built.

const REGION := 16

## cell (Vector3i) -> { "item": StringName, "rot": int } for the base cell, or
## { "part_of": Vector3i } for the upper cells of tall things like the fridge.
var cells: Dictionary = {}

var _regions: Dictionary = {}     # Vector2i -> Node3D (drawing)
var _bodies: Dictionary = {}      # Vector2i -> StaticBody3D (collision)
var _shapes: Dictionary = {}      # Vector2i -> { cell: [signature, Array of CollisionShape3D] }
var _by_region: Dictionary = {}   # Vector2i -> { base cell: true }
var _dirty: Dictionary = {}       # Vector2i -> true
var _flush_queued := false


func region_of(cell: Vector3i) -> Vector2i:
	return Vector2i(floori(float(cell.x) / REGION), floori(float(cell.z) / REGION))


func has_piece(cell: Vector3i) -> bool:
	return cells.has(cell)


func can_place(cell: Vector3i, item_id: StringName, rot := 0) -> bool:
	for c in footprint(cell, item_id, rot):
		if cells.has(c):
			return false
	return true


## The way a piece's back points: a bed's head lies one cell this way.
static func back_of(rot: int) -> Vector3i:
	return [Vector3i(0, 0, 1), Vector3i(1, 0, 0), Vector3i(0, 0, -1), Vector3i(-1, 0, 0)][posmod(rot, 4)]


## Its right-hand side (+X in its own space).
static func right_of(rot: int) -> Vector3i:
	return [Vector3i(1, 0, 0), Vector3i(0, 0, -1), Vector3i(-1, 0, 0), Vector3i(0, 0, 1)][posmod(rot, 4)]


## Every cell a piece fills: tall things go up, long things (a bed) go back.
static func footprint(cell: Vector3i, item_id: StringName, rot := 0) -> Array[Vector3i]:
	var item := Items.get_item(item_id)
	var out: Array[Vector3i] = []
	for k in Blocks.length(item):
		for i in Blocks.height(item):
			out.append(cell + back_of(rot) * k + Vector3i(0, i, 0))
	return out


## top: a slab sitting in the upper half of its cell, or stairs upside down,
## like placing them against the top half of a side or under a ceiling.
func place(cell: Vector3i, item_id: StringName, rot: int, top := false) -> bool:
	if not can_place(cell, item_id, rot):
		return false
	for c in footprint(cell, item_id, rot):
		cells[c] = { "part_of": cell }
	cells[cell] = { "item": item_id, "rot": posmod(rot, 4) }
	if top and can_flip(item_id):
		cells[cell]["top"] = true
	for c in footprint(cell, item_id, rot):
		_mark_dirty(c)
	_mark_dirty(cell)
	return true


## The item filling a cell (for tall things, the item they belong to).
func item_at(cell: Vector3i) -> StringName:
	if not cells.has(cell):
		return &""
	var base: Vector3i = cells[cell].get("part_of", cell)
	return cells[base]["item"]


## The cell a piece is anchored at (a bed's foot, a fridge's bottom).
func base_of(cell: Vector3i) -> Vector3i:
	if not cells.has(cell):
		return cell
	return cells[cell].get("part_of", cell)


## The item a door turns into when used ("" for things that don't open).
func toggle_partner(cell: Vector3i) -> String:
	var item := item_at(cell)
	if item == &"":
		return ""
	return Blocks.furniture().get(String(item), {}).get("opens", "")


## Opens or closes a door (any furniture with an "opens" partner). Returns
## true when something changed.
func toggle(cell: Vector3i) -> bool:
	var item := item_at(cell)
	if item == &"":
		return false
	var partner: String = Blocks.furniture().get(String(item), {}).get("opens", "")
	if partner == "":
		return false
	var base: Vector3i = cells[cell].get("part_of", cell)
	cells[base]["item"] = StringName(partner)
	_mark_dirty(base)
	return true


## Removes whatever occupies a cell; returns its item id (or &"").
func remove(cell: Vector3i) -> StringName:
	if not cells.has(cell):
		return &""
	var base: Vector3i = cells[cell].get("part_of", cell)
	var info: Dictionary = cells[base]
	for c in footprint(base, info["item"], info.get("rot", 0)):
		cells.erase(c)
		_mark_dirty(c)
	return info["item"]


## Puts saved pieces back (before anything is drawn).
func restore(pieces: Dictionary) -> void:
	for cell: Vector3i in pieces:
		cells[cell] = pieces[cell]
		_mark_dirty(cell)


## Notes a changed cell: keeps the per-region list of pieces up to date and
## queues its region for redrawing. A piece on the edge of a region changes
## how its neighbours across the edge look (joins, corners), so that region
## is redrawn too.
func _mark_dirty(cell: Vector3i) -> void:
	var region := region_of(cell)
	var info: Dictionary = cells.get(cell, {})
	if info.has("item"):
		if not _by_region.has(region):
			_by_region[region] = {}
		_by_region[region][cell] = true
	elif _by_region.has(region):
		(_by_region[region] as Dictionary).erase(cell)
	_dirty[region] = true
	var lx := posmod(cell.x, REGION)
	var lz := posmod(cell.z, REGION)
	var dx := -1 if lx == 0 else (1 if lx == REGION - 1 else 0)
	var dz := -1 if lz == 0 else (1 if lz == REGION - 1 else 0)
	if dx != 0:
		_dirty[region + Vector2i(dx, 0)] = true
	if dz != 0:
		_dirty[region + Vector2i(0, dz)] = true
	if dx != 0 and dz != 0:
		_dirty[region + Vector2i(dx, dz)] = true
	if not _flush_queued and is_inside_tree():
		_flush_queued = true
		flush.call_deferred()


## Slabs and stairs can go in the top half (upside-down stairs).
static func can_flip(item_id: StringName) -> bool:
	return Items.get_item(item_id).get("piece", "") in ["slab", "stairs"]


func is_top(cell: Vector3i) -> bool:
	return cells.get(cell, {}).get("top", false)


## Turns a single slab into a full block of the same material ("double slab").
func merge_slab(cell: Vector3i, full_item: StringName) -> void:
	cells[cell] = { "item": full_item, "rot": 0 }
	_mark_dirty(cell)


## Which cell a ray hit, given the hit point and normal on a piece.
func cell_from_hit(point: Vector3, normal: Vector3) -> Vector3i:
	var p := point - normal * 0.02
	return Vector3i(floori(p.x), floori(p.y), floori(p.z))


func is_build_body(body: Object) -> bool:
	return body is StaticBody3D and (body as Node).has_meta(&"build_region")


const _SIDES := [Vector3i(-1, 0, 0), Vector3i(1, 0, 0), Vector3i(0, -1, 0), Vector3i(0, 1, 0), Vector3i(0, 0, -1), Vector3i(0, 0, 1)]


## Which sides of a cell touch another full block (see ModelKit.box).
## Glass only joins glass, so you never see into the hollow back of a brick.
func joined_sides(cell: Vector3i) -> int:
	var mine: StringName = cells[cell]["item"]
	var glassy := Blocks.is_glass(mine)
	var mask := 0
	for i in 6:
		var info: Dictionary = cells.get(cell + _SIDES[i], {})
		if info.has("item") and Blocks.is_full_block(info["item"]) and Blocks.is_glass(info["item"]) == glassy:
			mask |= 1 << i
	return mask


## Pieces with plain block shapes (not windows, furniture or tall things).
func _is_solid_piece(cell: Vector3i) -> bool:
	var info: Dictionary = cells.get(cell, {})
	if not info.has("item"):
		return false
	var item := Items.get_item(info["item"])
	return item.get("kind") == "piece" and item.get("piece") != "window"


## Which sides of a cell (world directions, _SIDES order) meet another piece,
## straight across or across one of that side's edges. Those edges stay square
## so rounded corners never leave a groove or a see-through slit between a
## slab and a wall, or along the edge where two blocks only touch diagonally.
func flat_sides(cell: Vector3i) -> int:
	var mask := 0
	for i in 6:
		var s: Vector3i = _SIDES[i]
		var hit := _is_solid_piece(cell + s)
		if not hit:
			for j in 6:
				var t: Vector3i = _SIDES[j]
				if t == s or t == -s:
					continue
				if _is_solid_piece(cell + s + t):
					hit = true
					break
		if hit:
			mask |= 1 << i
	return mask


## Turns a mask of world sides into the piece's own sides for its transform.
static func local_sides(mask: int, basis: Basis) -> int:
	if mask == 0:
		return 0
	var out := 0
	for i in 6:
		var w := basis * Vector3(_SIDES[i])
		for j in 6:
			if Vector3(_SIDES[j]).dot(w) > 0.5:
				if mask & (1 << j):
					out |= 1 << i
				break
	return out


# ------------------------------------------------------- thin walls and panes

## Which sides (1 north, 2 east, 4 south, 8 west) a thin wall or pane joins:
## any full block, another thin wall or pane, or a window, like Minecraft's
## glass panes.
func thin_mask(cell: Vector3i) -> int:
	var mask := 0
	var dirs := [Vector3i(0, 0, -1), Vector3i(1, 0, 0), Vector3i(0, 0, 1), Vector3i(-1, 0, 0)]
	for i in 4:
		var info: Dictionary = cells.get(cell + dirs[i], {})
		if info.has("part_of"):
			info = cells.get(info["part_of"], {})
		if not info.has("item"):
			continue
		var item := Items.get_item(info["item"])
		if Blocks.is_full_block(info["item"]) or Blocks.is_thin(info["item"]) or item.get("piece") == "window":
			mask |= 1 << i
	return mask


## [shape, turn] for a thin piece: straight when it only joins along one line
## (it turns to meet a block beside it), a post with arms at corners and
## crossings, and as placed when nothing is next to it.
func thin_shape(cell: Vector3i, rot: int) -> Array:
	var mask := thin_mask(cell)
	if mask == 0:
		return ["", rot]
	if mask & 5 == 0:
		return ["", 0]   # only east/west: runs along X
	if mask & 10 == 0:
		return ["", 1]   # only north/south: runs along Z
	return ["thin_%d" % mask, 0]


# ---------------------------------------------------------------- stair corners

## Which way a stair's tall side points, by its rot.
const _DIRS := [Vector3i(0, 0, 1), Vector3i(1, 0, 0), Vector3i(0, 0, -1), Vector3i(-1, 0, 0)]


static func _is_stairs(info: Dictionary) -> bool:
	return info.has("item") and Items.get_item(info["item"]).get("piece", "") == "stairs"


## Beds side by side, facing the same way, pair off into double beds from
## the left: "pair_r" is the left half (partner on its right), "pair_l" the
## right half, "" a single bed.
func bed_pair(cell: Vector3i) -> String:
	var info: Dictionary = cells[cell]
	var right := right_of(info["rot"])
	var mate := func(c: Vector3i) -> bool:
		var other: Dictionary = cells.get(c, {})
		return other.get("item", &"") == info["item"] and other.get("rot", -1) == info["rot"]
	var on_left := 0
	var c := cell - right
	while mate.call(c) and on_left < 64:
		on_left += 1
		c -= right
	if on_left % 2 == 1:
		return "pair_l"
	return "pair_r" if mate.call(cell + right) else ""


## Stairs join up at corners the Minecraft way: a stair whose back meets the
## side of another stair turns into an outside corner (one raised quarter),
## and one whose front meets the side of another turns into an inside corner
## (three raised quarters). Returns [shape, rot]: shape "" for straight stairs.
func stair_shape(cell: Vector3i) -> Array:
	var info: Dictionary = cells[cell]
	var a: int = info["rot"]
	var top: bool = info.get("top", false)
	var back: Dictionary = cells.get(cell + _DIRS[a], {})
	if _is_stairs(back) and back.get("top", false) == top:
		var b: int = back["rot"]
		if (b - a) % 2 != 0 and _can_take(cell, a, top, (b + 2) % 4):
			return ["stairs_outer", _corner_rot(a, b, top)]
	var front: Dictionary = cells.get(cell + _DIRS[(a + 2) % 4], {})
	if _is_stairs(front) and front.get("top", false) == top:
		var b: int = front["rot"]
		if (b - a) % 2 != 0 and _can_take(cell, a, top, b):
			return ["stairs_inner", _corner_rot(a, b, top)]
	return ["", a]


## A corner doesn't form if a stair facing the same way already carries the
## straight run on that side.
func _can_take(cell: Vector3i, a: int, top: bool, side: int) -> bool:
	var n: Dictionary = cells.get(cell + _DIRS[side], {})
	return not _is_stairs(n) or n["rot"] != a or n.get("top", false) != top


## The corner models raise the quarter between local +z and local +x. Pick the
## turn that lines those up with the two tall sides a and b (the corner is the
## same whichever side is called which). Upside down, local +x lands one turn
## the other way.
static func _corner_rot(a: int, b: int, top: bool) -> int:
	var next := (a + 3) % 4 if top else (a + 1) % 4
	return a if b == next else b


static func cell_transform(cell: Vector3i, rot: int, top := false) -> Transform3D:
	if top:
		# Turned over (half a turn about the side axis), so it hangs from the
		# top of the cell; the extra half turn keeps it facing the same way.
		var flip := Basis(Vector3.UP, (rot + 2) * PI * 0.5) * Basis(Vector3.RIGHT, PI)
		return Transform3D(flip, Vector3(cell.x + 0.5, cell.y + 1, cell.z + 0.5))
	return Transform3D(Basis(Vector3.UP, rot * PI * 0.5), Vector3(cell.x + 0.5, cell.y, cell.z + 0.5))


func _process(_delta: float) -> void:
	flush()


## Redraws every changed region now (also runs at the end of the frame the
## change happened in, so a placed block shows up straight away).
func flush() -> void:
	_flush_queued = false
	if _dirty.is_empty():
		return
	var regions := _dirty.keys()
	_dirty.clear()
	for region: Vector2i in regions:
		_rebuild(region)


func _rebuild(region: Vector2i) -> void:
	var old: Node3D = _regions.get(region)
	if old != null:
		old.queue_free()
		_regions.erase(region)
	var body: StaticBody3D = _bodies.get(region)
	if body == null:
		body = StaticBody3D.new()
		body.name = "BuildBody_%d_%d" % [region.x, region.y]
		body.collision_layer = 1 | 8
		body.collision_mask = 0
		body.set_meta(&"build_region", region)
		add_child(body)
		_bodies[region] = body
		_shapes[region] = {}
	var old_shapes: Dictionary = _shapes[region]
	var new_shapes := {}

	var groups: Dictionary = {}   # [item id, joined sides, variant, flat] -> Array[Transform3D]
	for cell: Vector3i in _by_region.get(region, {}):
		var info: Dictionary = cells[cell]
		var variant := ""
		var rot: int = info["rot"]
		if _is_stairs(info):
			var corner := stair_shape(cell)
			variant = corner[0]
			rot = corner[1]
		if Blocks.pairs_up(info["item"]):
			variant = bed_pair(cell)
		var top: bool = info.get("top", false)
		if Blocks.is_thin(info["item"]):
			var shape := thin_shape(cell, rot)
			variant = shape[0]
			rot = shape[1]
			top = false
		var xform := cell_transform(cell, rot, top)
		var joined := 0
		if Blocks.is_full_block(info["item"]):
			# Full blocks join up with their neighbours: no rounded seams between them.
			xform = cell_transform(cell, 0)
			joined = joined_sides(cell)
		var flat := 0
		if _is_solid_piece(cell):
			flat = local_sides(flat_sides(cell), xform.basis) & ~joined
		var group := [info["item"], joined, variant, flat]
		if not groups.has(group):
			groups[group] = []
		groups[group].append(xform)
		# Collision: keep the cell's shapes when its shape hasn't changed.
		var sig := [info["item"], variant, rot, top]
		var had: Array = old_shapes.get(cell, [])
		if not had.is_empty() and had[0] == sig:
			new_shapes[cell] = had
			old_shapes.erase(cell)
			continue
		var made: Array = []
		for b in Blocks.boxes(Items.get_item(info["item"]), variant):
			var size: Vector3 = b[0]
			if size.x < 0.05 or size.y < 0.05 or size.z < 0.03:
				continue # knobs and handles don't need collision
			var cs := CollisionShape3D.new()
			var box := BoxShape3D.new()
			box.size = size
			cs.shape = box
			cs.transform = xform * Transform3D(Basis(), b[1])
			body.add_child(cs)
			made.append(cs)
		new_shapes[cell] = [sig, made]
	# Shapes of cells that changed or went away.
	for cell: Vector3i in old_shapes:
		for cs: CollisionShape3D in old_shapes[cell][1]:
			body.remove_child(cs)
			cs.free()
	_shapes[region] = new_shapes
	if groups.is_empty():
		return

	var node := Node3D.new()
	node.name = "Build_%d_%d" % [region.x, region.y]
	for group: Array in groups:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = Blocks.mesh(group[0], group[1], group[2], group[3])
		var list: Array = groups[group]
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, list[i])
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		node.add_child(mmi)
	add_child(node)
	_regions[region] = node
