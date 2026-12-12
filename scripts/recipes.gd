class_name Recipes
extends RefCounted
## Willow's crafting recipes, read from data/recipes.json, plus the building
## shapes made for every material. Lay items out in a crafting grid (2x2 from
## your pockets, 3x3 at a crafting table) and the matching recipe shows its result.

## Shapes cut from a material's full block: [pattern, how many you get].
const SHAPES := {
	"slab": [["MMM"], 6],
	"stairs": [["M  ", "MM ", "MMM"], 4],
	"wall": [["MMM", "MMM"], 6],
	"pillar": [["M", "M", "M"], 4],
	"pane": [["MMM", "MMM"], 8],
}

static var _list: Array = []


## Every recipe as { makes, count, rows (Array of Array of item ids, "" = empty),
## shapeless (Array of item ids) }.
static func all() -> Array:
	if _list.is_empty():
		_load()
	return _list


static func _load() -> void:
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/recipes.json"))
	if parsed is Dictionary:
		for r: Dictionary in parsed["recipes"]:
			if r.has("shapeless"):
				_add_shapeless(StringName(r["makes"]), int(r.get("count", 1)), r["shapeless"])
			else:
				_add(StringName(r["makes"]), int(r.get("count", 1)), r["pattern"], r["key"])
	else:
		push_error("data/recipes.json could not be read")
	# Shapes for every building material, made from its full block.
	for mat: String in Blocks.materials():
		var block := mat + "_block"
		for piece: String in Blocks.pieces_for(mat):
			var id := StringName("%s_%s" % [mat, piece])
			if piece == "window":
				if mat.begins_with("glass"):
					_add(id, 2, ["PPP", "PMP", "PPP"], { "P": "planks_block", "M": block })
				else:
					_add(id, 2, ["MMM", "MGM", "MMM"], { "M": block, "G": "glass_clear_block" })
			elif SHAPES.has(piece):
				_add(id, SHAPES[piece][1], SHAPES[piece][0], { "M": block })


static func _add(makes: StringName, count: int, pattern: Array, key: Dictionary) -> void:
	if not Items.all().has(makes):
		return
	var rows: Array = []
	for line: String in pattern:
		var row: Array = []
		for ch in line:
			row.append(StringName(key.get(ch, "")) if ch != " " else &"")
		rows.append(row)
	_list.append({ "makes": makes, "count": count, "rows": rows, "shapeless": [] })


static func _add_shapeless(makes: StringName, count: int, items: Array) -> void:
	if not Items.all().has(makes):
		return
	var need: Array = []
	for i: String in items:
		need.append(StringName(i))
	_list.append({ "makes": makes, "count": count, "rows": [], "shapeless": need })


## Width and height of a recipe's pattern (shapeless ones fit anywhere).
static func size_of(recipe: Dictionary) -> Vector2i:
	if recipe["rows"].is_empty():
		return Vector2i(1, 1) if recipe["shapeless"].size() <= 1 else Vector2i(2, 1)
	return Vector2i(recipe["rows"][0].size(), recipe["rows"].size())


## Whether it fits a grid of this size (2 = pockets, 3 = crafting table).
static func fits(recipe: Dictionary, grid_size: int) -> bool:
	var s := size_of(recipe)
	if recipe["rows"].is_empty():
		return recipe["shapeless"].size() <= grid_size * grid_size
	return s.x <= grid_size and s.y <= grid_size


## Finds the recipe laid out in `grid` (row-major item ids, &"" = empty).
static func match_grid(grid: Array, grid_size: int) -> Dictionary:
	var trimmed := _trim(grid, grid_size)
	var items: Array = []
	for id: StringName in grid:
		if id != &"":
			items.append(id)
	if items.is_empty():
		return {}
	for r: Dictionary in all():
		if not r["rows"].is_empty():
			if r["rows"] == trimmed:
				return r
		else:
			var a: Array = (r["shapeless"] as Array).duplicate()
			var b := items.duplicate()
			a.sort()
			b.sort()
			if a == b:
				return r
	return {}


## Cuts empty rows and columns off the grid, so a pattern can sit anywhere.
static func _trim(grid: Array, n: int) -> Array:
	var x0 := n
	var y0 := n
	var x1 := -1
	var y1 := -1
	for y in n:
		for x in n:
			if grid[y * n + x] != &"":
				x0 = mini(x0, x)
				y0 = mini(y0, y)
				x1 = maxi(x1, x)
				y1 = maxi(y1, y)
	var out: Array = []
	for y in range(y0, y1 + 1):
		var row: Array = []
		for x in range(x0, x1 + 1):
			row.append(grid[y * n + x])
		out.append(row)
	return out


## Lays a recipe into an empty grid (top-left), for the recipe book.
static func layout(recipe: Dictionary, grid_size: int) -> Array:
	var grid: Array = []
	grid.resize(grid_size * grid_size)
	grid.fill(&"")
	if recipe["rows"].is_empty():
		for i in recipe["shapeless"].size():
			grid[i] = recipe["shapeless"][i]
		return grid
	for y in recipe["rows"].size():
		for x in recipe["rows"][y].size():
			grid[y * grid_size + x] = recipe["rows"][y][x]
	return grid


## How many of each item a recipe uses.
static func needs(recipe: Dictionary) -> Dictionary:
	var out := {}
	var flat: Array = recipe["shapeless"].duplicate()
	for row: Array in recipe["rows"]:
		flat.append_array(row)
	for id: StringName in flat:
		if id != &"":
			out[id] = out.get(id, 0) + 1
	return out
