extends SceneTree
## Checks that stairs join into corners the Minecraft way.
## Run: godot --headless --script tests/stairs_test.gd

var failed := 0


func _initialize() -> void:
	# Outside corner: a stair whose back meets the side of another.
	var g := BuildGrid.new()
	g.place(Vector3i(0, 0, 0), &"planks_stairs", 2)   # tall side to -z
	g.place(Vector3i(0, 0, -1), &"planks_stairs", 1)  # tall side to +x
	var s := g.stair_shape(Vector3i(0, 0, 0))
	_check(s[0] == "stairs_outer", "outside corner forms (%s)" % s[0])
	_check(_raised(g, Vector3i(0, 0, 0)) == [Vector3(0.75, 0.75, 0.25)], "outside corner raises the far quarter %s" % [_raised(g, Vector3i(0, 0, 0))])
	_check(g.stair_shape(Vector3i(0, 0, -1))[0] == "", "the other stair stays straight")
	g.free()

	# Inside corner: a stair whose front meets the side of another.
	g = BuildGrid.new()
	g.place(Vector3i(0, 0, 0), &"planks_stairs", 2)
	g.place(Vector3i(0, 0, 1), &"planks_stairs", 1)
	s = g.stair_shape(Vector3i(0, 0, 0))
	_check(s[0] == "stairs_inner", "inside corner forms (%s)" % s[0])
	var r := _raised(g, Vector3i(0, 0, 0))
	r.sort()
	_check(r == [Vector3(0.25, 0.75, 0.25), Vector3(0.75, 0.75, 0.25), Vector3(0.75, 0.75, 0.75)], "inside corner raises three quarters %s" % [r])
	g.free()

	# The same corners with the other turn, and upside down.
	for top in [false, true]:
		g = BuildGrid.new()
		g.place(Vector3i(0, 0, 0), &"planks_stairs", 2, top)
		g.place(Vector3i(0, 0, -1), &"planks_stairs", 3, top)  # tall side to -x
		var y := 0.25 if top else 0.75
		_check(_raised(g, Vector3i(0, 0, 0)) == [Vector3(0.25, y, 0.25)], "outside corner to the other side%s %s" % [" (upside down)" if top else "", _raised(g, Vector3i(0, 0, 0))])
		g.free()
		g = BuildGrid.new()
		g.place(Vector3i(0, 0, 0), &"planks_stairs", 2, top)
		g.place(Vector3i(0, 0, 1), &"planks_stairs", 3, top)
		r = _raised(g, Vector3i(0, 0, 0))
		r.sort()
		_check(r == [Vector3(0.25, y, 0.25), Vector3(0.25, y, 0.75), Vector3(0.75, y, 0.25)], "inside corner to the other side%s %s" % [" (upside down)" if top else "", r])
		g.free()

	# A straight run stays straight, and an upside-down stair doesn't bend a normal one.
	g = BuildGrid.new()
	g.place(Vector3i(0, 0, 0), &"planks_stairs", 2)
	g.place(Vector3i(1, 0, 0), &"planks_stairs", 2)
	g.place(Vector3i(0, 0, -1), &"planks_stairs", 1, true)
	_check(g.stair_shape(Vector3i(0, 0, 0))[0] == "" and g.stair_shape(Vector3i(1, 0, 0))[0] == "", "straight stairs and mixed halves stay straight")
	g.free()

	print("stairs test: %d failed" % failed)
	quit(1 if failed > 0 else 0)


## Centres (in the cell, 0..1) of the raised quarter-blocks of a stair.
func _raised(g: BuildGrid, cell: Vector3i) -> Array:
	var info: Dictionary = g.cells[cell]
	var shape: Array = g.stair_shape(cell)
	var xform := BuildGrid.cell_transform(cell, shape[1], info.get("top", false))
	var out := []
	for b in Blocks.boxes(Items.get_item(info["item"]), shape[0]):
		var size: Vector3 = b[0]
		var c: Vector3 = xform * b[1] - Vector3(cell)
		# Split each step box into quarters.
		var nx := int(round(size.x / 0.5))
		var nz := int(round(size.z / 0.5))
		if size.y > 0.6 or size.x > 0.9 and size.z > 0.9:
			continue # the slab half
		var ax := (xform.basis * Vector3(size.x, 0, 0)).abs()
		var az := (xform.basis * Vector3(0, 0, size.z)).abs()
		var wx := ax.x + az.x
		var wz := ax.z + az.z
		for i in int(round(wx / 0.5)):
			for k in int(round(wz / 0.5)):
				var q := Vector3(c.x - wx / 2 + 0.25 + i * 0.5, c.y, c.z - wz / 2 + 0.25 + k * 0.5)
				out.append(Vector3(snappedf(q.x, 0.01), snappedf(q.y, 0.01), snappedf(q.z, 0.01)))
	return out


func _check(ok: bool, what: String) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	if not ok:
		failed += 1
