class_name Items
extends RefCounted
## Every item the player can hold, in inventory order. Building items come from
## data/building.json: one item per material and shape (e.g. &"brick_stairs")
## plus furniture. kinds: piece, furniture, block (ground blocks), axe, pickaxe, sword, resource.

const TABS := [
	["build", "Building"],
	["glass", "Glass"],
	["home", "Home"],
	["nature", "Nature"],
	["tools", "Tools"],
]

static var _all: Dictionary = {}
static var _order: Array[StringName] = []


static func all() -> Dictionary:
	if _all.is_empty():
		_register()
	return _all


static func ordered() -> Array[StringName]:
	all()
	return _order


static func get_item(id: StringName) -> Dictionary:
	return all().get(id, {})


static func display_name(id: StringName) -> String:
	return get_item(id).get("name", "")


static func icon(id: StringName) -> Texture2D:
	var path := "res://icons/%s.png" % id
	return load(path) if ResourceLoader.exists(path) else null


static func is_placeable(id: StringName) -> bool:
	return get_item(id).get("kind", "") in ["piece", "furniture", "block"]


static func _add(id: StringName, info: Dictionary) -> void:
	_all[id] = info
	_order.append(id)


static func _register() -> void:
	var pieces: Dictionary = Blocks.data()["pieces"]
	for material_id: String in Blocks.materials():
		var mat: Dictionary = Blocks.materials()[material_id]
		for piece: String in Blocks.pieces_for(material_id):
			_add(StringName("%s_%s" % [material_id, piece]), {
				"name": "%s %s" % [mat["name"], String(pieces[piece]["name"]).to_lower()],
				"kind": "piece", "piece": piece, "material": material_id,
				"tab": "glass" if mat.has("glass") else "build",
			})
	for fid: String in Blocks.furniture():
		var fur: Dictionary = Blocks.furniture()[fid]
		# Hidden ones (an open door) only exist in the world, never in your pockets.
		_add(StringName(fid), { "name": fur["name"], "kind": "furniture", "furniture": fid,
			"tab": "" if fur.get("hidden", false) else "home" })
	_add(&"soil", { "name": "Soil", "kind": "block", "tab": "nature" })
	_add(&"sticks", { "name": "Sticks", "kind": "resource", "tab": "nature" })
	_add(&"leaves", { "name": "Leaves", "kind": "resource", "tab": "nature" })
	# "food": [hunger filled, saturation], Minecraft's values.
	_add(&"apples", { "name": "Apple", "kind": "resource", "tab": "nature", "food": [4, 2.4] })
	# Wood comes off trees as blocks you can place, like Minecraft's logs.
	_add(&"wood", { "name": "Wood", "kind": "piece", "piece": "block", "material": "log", "tab": "nature" })
	_add(&"sand", { "name": "Sand", "kind": "block", "tab": "nature" })
	_add(&"stone", { "name": "Stone", "kind": "block", "tab": "nature" })
	_add(&"coal", { "name": "Coal", "kind": "resource", "tab": "nature" })
	_add(&"copper_ore", { "name": "Copper ore", "kind": "resource", "tab": "nature" })
	_add(&"iron_ore", { "name": "Iron ore", "kind": "resource", "tab": "nature" })
	_add(&"gold_ore", { "name": "Gold ore", "kind": "resource", "tab": "nature" })
	for plant: String in Plants.all():
		_add(StringName(plant), { "name": Plants.display_name(plant), "kind": "plant", "tab": "nature" })
	_add(&"stick_axe", { "name": "Stick axe", "kind": "axe", "level": 1, "tab": "tools" })
	_add(&"sturdy_axe", { "name": "Sturdy axe", "kind": "axe", "level": 2, "tab": "tools" })
	_add(&"wood_pickaxe", { "name": "Wooden pickaxe", "kind": "pickaxe", "level": 1, "tab": "tools" })
	_add(&"stone_pickaxe", { "name": "Stone pickaxe", "kind": "pickaxe", "level": 2, "tab": "tools" })
	_add(&"iron_pickaxe", { "name": "Iron pickaxe", "kind": "pickaxe", "level": 3, "tab": "tools" })
	# Swords: how hard a hit lands on an animal (a bare hand is 1).
	_add(&"wood_sword", { "name": "Wooden sword", "kind": "sword", "level": 1, "damage": 2, "tab": "tools" })
	_add(&"stone_sword", { "name": "Stone sword", "kind": "sword", "level": 2, "damage": 3, "tab": "tools" })
	_add(&"iron_sword", { "name": "Iron sword", "kind": "sword", "level": 3, "damage": 4, "tab": "tools" })
	# From animals.
	_add(&"raw_beef", { "name": "Raw beef", "kind": "resource", "tab": "nature", "food": [3, 1.8] })
	_add(&"raw_porkchop", { "name": "Raw porkchop", "kind": "resource", "tab": "nature", "food": [3, 1.8] })
	_add(&"raw_mutton", { "name": "Raw mutton", "kind": "resource", "tab": "nature", "food": [2, 1.2] })
	_add(&"rotten_flesh", { "name": "Rotten flesh", "kind": "resource", "tab": "nature", "food": [4, 0.8] })
	_add(&"bone", { "name": "Bone", "kind": "resource", "tab": "nature" })
	_add(&"arrow", { "name": "Arrow", "kind": "resource", "tab": "nature" })
	_add(&"leather", { "name": "Leather", "kind": "resource", "tab": "nature" })
	_add(&"wool", { "name": "Wool", "kind": "resource", "tab": "nature" })
	_add(&"bucket", { "name": "Bucket", "kind": "bucket", "tab": "tools" })
	_add(&"water_bucket", { "name": "Water bucket", "kind": "bucket", "tab": "tools" })
