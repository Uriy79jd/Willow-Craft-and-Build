extends Node
## Global game state (autoload "Game"): mode, world seed, what the player
## carries, the 9-slot hotbar and crafting. Kept small; it grows with the game.

enum Mode { SURVIVAL, CREATIVE }

signal mode_changed(mode: Mode)
signal inventory_changed
signal hotbar_changed
signal toast(text: String)

const HOTBAR_SIZE := 9

## Pickaxe level each kind of ground needs (0 = bare hands are fine).
const MINE_LEVEL := {
	&"soil": 0, &"sand": 0, &"stone": 1, &"coal": 1, &"copper_ore": 2, &"iron_ore": 2, &"gold_ore": 3,
}

var world_seed: int = 20261212
var mode: Mode = Mode.SURVIVAL
## Counts of everything carried in survival. Pieces count too (crafted planks).
var inventory: Dictionary = {}
var hotbar: Array[StringName] = []
var selected_slot := 0
## Phone aiming, like Minecraft's crosshair option: true = taps act on what the
## "+" in the middle points at; false = on the spot you tap.
var tap_at_crosshair := true
## True while a menu, the inventory or crafting is open: the world stops
## taking moves, looks, jumps and button presses.
var ui_open := false
## True while you're dead (dropped things don't float back to you).
var player_dead := false


func _ready() -> void:
	Controls.setup()
	# Every new world is different. (Saving and picking a seed come with the world menu.)
	randomize()
	world_seed = randi() % 1_000_000
	hotbar.resize(HOTBAR_SIZE)
	hotbar.fill(&"")
	# Survival starts with empty pockets, like Minecraft. Creative fills the bar.


const CREATIVE_BAR: Array[StringName] = [&"planks_block", &"brick_block", &"planks_slab", &"planks_stairs", &"brick_wall", &"glass_clear_window", &"crafting_table", &"countertop", &"stick_axe"]


func _fill_creative_bar() -> void:
	if hotbar.any(func(i: StringName) -> bool: return i != &""):
		return
	for i in HOTBAR_SIZE:
		hotbar[i] = CREATIVE_BAR[i]
	hotbar_changed.emit()


## Fresh state for a world that's starting or being opened.
func reset_for_world(new_mode: int, items: Dictionary, bar: Array) -> void:
	mode = new_mode as Mode
	inventory = {}
	for k in items:
		inventory[StringName(k)] = int(items[k])
	hotbar.fill(&"")
	for i in mini(bar.size(), HOTBAR_SIZE):
		hotbar[i] = StringName(bar[i])
	selected_slot = 0
	if is_creative():
		_fill_creative_bar()
	inventory_changed.emit()
	hotbar_changed.emit()


func is_creative() -> bool:
	return mode == Mode.CREATIVE


func set_mode(new_mode: Mode) -> void:
	if new_mode == mode:
		return
	mode = new_mode
	if is_creative():
		_fill_creative_bar()
	mode_changed.emit(mode)
	inventory_changed.emit()
	toast.emit("Creative mode" if is_creative() else "Survival mode")


func toggle_mode() -> void:
	set_mode(Mode.CREATIVE if mode == Mode.SURVIVAL else Mode.SURVIVAL)


# ----------------------------------------------------------------- items

func count(item: StringName) -> int:
	return inventory.get(item, 0)


func add_item(item: StringName, amount: int) -> void:
	var before := count(item)
	inventory[item] = maxi(0, before + amount)
	if before == 0 and amount > 0 and not hotbar.has(item):
		_put_in_free_slot(item)
	elif inventory[item] == 0 and not is_creative():
		# Like Minecraft: a used-up stack leaves its slot empty.
		var slot := hotbar.find(item)
		if slot != -1:
			hotbar[slot] = &""
			hotbar_changed.emit()
	inventory_changed.emit()


func _put_in_free_slot(item: StringName) -> void:
	var free := hotbar.find(&"")
	if free != -1:
		hotbar[free] = item
		hotbar_changed.emit()


## Turns the thing in your hand into another (a bucket filling with water).
## In survival one of a stack changes; the new thing takes the slot if the
## stack is used up, else it goes in the next free slot.
func swap_held(to: StringName) -> void:
	var from := held()
	if is_creative():
		var existing := hotbar.find(to)
		if existing != -1 and existing != selected_slot:
			hotbar[existing] = &""
		hotbar[selected_slot] = to
		hotbar_changed.emit()
		return
	inventory[from] = maxi(0, count(from) - 1)
	inventory[to] = count(to) + 1
	if inventory[from] == 0:
		var existing := hotbar.find(to)
		if existing != -1 and existing != selected_slot:
			hotbar[selected_slot] = &""
			selected_slot = existing
		else:
			hotbar[selected_slot] = to
	elif not hotbar.has(to):
		_put_in_free_slot(to)
	hotbar_changed.emit()
	inventory_changed.emit()


## Survival spends items; creative never runs out.
func try_spend(item: StringName, amount: int) -> bool:
	if is_creative():
		return true
	if count(item) < amount:
		return false
	add_item(item, -amount)
	return true


# ---------------------------------------------------------------- hotbar

func held() -> StringName:
	return hotbar[selected_slot]


func held_info() -> Dictionary:
	return Items.get_item(held())


func select_slot(slot: int) -> void:
	selected_slot = clampi(slot, 0, HOTBAR_SIZE - 1)
	hotbar_changed.emit()


func set_slot(slot: int, item: StringName) -> void:
	# Moving an item that's already on the bar swaps the two slots.
	var existing := hotbar.find(item)
	if existing != -1 and existing != slot:
		hotbar[existing] = hotbar[slot]
	hotbar[slot] = item
	hotbar_changed.emit()


## Picking something in the inventory, like Minecraft: if it's already on the
## bar you switch to it; otherwise it goes in your hand if that slot is empty,
## else the next free slot (and you switch to it). Only when the bar is full
## does it replace what you're holding. Returns the slot it ended up in.
func pick_into_hotbar(item: StringName) -> int:
	var slot := hotbar.find(item)
	if slot == -1:
		if hotbar[selected_slot] == &"":
			slot = selected_slot
		else:
			slot = hotbar.find(&"")
			if slot == -1:
				slot = selected_slot
		hotbar[slot] = item
	selected_slot = slot
	hotbar_changed.emit()
	return slot


## Hits needed to fell a tree with what's in hand; 0 means no axe in hand.
func chops_needed() -> int:
	# Creative: one hit knocks any tree down, with or without an axe.
	if is_creative():
		return 1
	var info := held_info()
	if info.get("kind") != "axe":
		return 0
	return 2 if info["level"] >= 2 else 4


## How hard a hit lands on an animal: 1 by hand, more with a sword or an axe.
## The same in creative, so animals always take a few hits.
func attack_damage() -> float:
	var info := held_info()
	match info.get("kind"):
		"sword":
			return float(info.get("damage", 2))
		"axe":
			return 1.5 + 0.5 * float(info.get("level", 1))
		"pickaxe":
			return 1.5
	return 1.0


## Pickaxe level in hand (0 = none). Creative mines anything.
func pickaxe_level() -> int:
	if is_creative():
		return 99
	var info := held_info()
	return info["level"] if info.get("kind") == "pickaxe" else 0


# ------------------------------------------------------------- breaking
## Breaking works exactly like Minecraft's: every block has a hardness, the
## right tool multiplies your speed (wood 2, stone 4, iron 6), and each tick
## (1/20 s) adds speed / hardness / 30 to the crack, or / 100 if what you hold
## can't harvest that block (it then drops nothing). Breaking in the air or
## with your head under water is 5 times slower. Creative breaks everything at
## once (except with a sword in hand, like Minecraft).

const TICK := 0.05
## Pause after a block breaks before the next one starts (6 ticks).
const BREAK_DELAY := 0.3
## Creative: blocks go the moment you aim at them, 3 ticks apart, so flying
## along with Break held clears a path as fast as you sweep.
const CREATIVE_BREAK_DELAY := 0.15
## Speed of the right tool by its level: wood, stone, iron.
const TOOL_SPEED := { 1: 2.0, 2: 4.0, 3: 6.0 }
## Ground blocks: [hardness, best tool, pickaxe level needed to get a drop].
const GROUND_BREAK := {
	&"soil": [0.5, "", 0], &"sand": [0.5, "", 0], &"stone": [1.5, "pickaxe", 1],
	&"coal": [3.0, "pickaxe", 1], &"copper_ore": [3.0, "pickaxe", 2],
	&"iron_ore": [3.0, "pickaxe", 2], &"gold_ore": [3.0, "pickaxe", 3],
}
const GRASS_HARDNESS := 0.6


## [hardness, best tool, pickaxe level needed] for a built piece or furniture.
func build_break_info(item: StringName) -> Array:
	var info := Items.get_item(item)
	if info.get("kind") == "furniture":
		match String(info.get("furniture", "")):
			"stove", "fridge":
				return [3.5, "pickaxe", 1]
			"door", "door_open":
				return [3.0, "axe", 0]
			"bed":
				return [0.2, "", 0]
		return [2.5, "axe", 0]
	var m := String(info.get("material", ""))
	if m == "log" or m.ends_with("planks") or m == "drywall":
		return [2.0, "axe", 0]
	if m.begins_with("glass"):
		return [0.3, "", 0]
	if m.begins_with("wool"):
		return [0.8, "", 0]
	if m == "thatch":
		return [0.5, "", 0]
	if m == "sandstone":
		return [0.8, "pickaxe", 1]
	if m in ["cobblestone", "mossy_cobblestone", "brick", "roof_tiles", "smooth_stone"]:
		return [2.0, "pickaxe", 1]
	if m == "concrete":
		return [1.8, "pickaxe", 1]
	if m == "terracotta":
		return [1.25, "pickaxe", 1]
	return [1.5, "pickaxe", 1] # stone bricks, tiles, marble


## Whether what you hold gets a drop from a block that needs this pickaxe level.
func can_harvest(need_level: int) -> bool:
	if need_level <= 0 or is_creative():
		return true
	var info := held_info()
	return info.get("kind") == "pickaxe" and int(info.get("level", 0)) >= need_level


## Seconds of holding to break a block, Minecraft's way: 0 breaks at once,
## -1 can't be broken. `slowed` divides your speed (5 in the air, 5 more
## with your head under water).
func break_seconds(hardness: float, tool: String, need_level: int, slowed := 1.0) -> float:
	if hardness < 0.0:
		return -1.0
	if is_creative():
		return -1.0 if held_info().get("kind") == "sword" else 0.0
	if hardness == 0.0:
		return 0.0
	var speed := 1.0
	var info := held_info()
	if tool != "" and info.get("kind") == tool:
		speed = TOOL_SPEED.get(int(info.get("level", 1)), 1.0)
	speed /= slowed
	var damage := speed / hardness / (30.0 if can_harvest(need_level) else 100.0)
	if damage > 1.0:
		return 0.0
	return ceilf(1.0 / damage) * TICK


## Seconds to dig a ground block (-1 = never, like bedrock).
func mine_time(material: StringName, grass := false, slowed := 1.0) -> float:
	if material == &"bedrock" or material == &"" or not GROUND_BREAK.has(material):
		return -1.0
	var b: Array = GROUND_BREAK[material]
	return break_seconds(GRASS_HARDNESS if grass else float(b[0]), b[1], b[2], slowed)


## Whether digging this ground block now gives you the block.
func mine_drops(material: StringName) -> bool:
	return can_harvest(int((GROUND_BREAK.get(material, [0, "", 0]) as Array)[2]))


## Seconds to take down a built piece.
func build_break_time(item: StringName, slowed := 1.0) -> float:
	var b := build_break_info(item)
	return break_seconds(b[0], b[1], b[2], slowed)


# -------------------------------------------------------------- crafting

## Whether you carry enough for one go at a recipe (creative always does).
func can_craft(recipe: Dictionary) -> bool:
	if recipe.is_empty():
		return false
	if is_creative():
		return true
	var need := Recipes.needs(recipe)
	for item: StringName in need:
		if count(item) < need[item]:
			return false
	return true


## Makes a recipe once: uses up one item per filled square, gives the result.
func craft(recipe: Dictionary) -> bool:
	if not can_craft(recipe):
		return false
	if not is_creative():
		var need := Recipes.needs(recipe)
		for item: StringName in need:
			add_item(item, -need[item])
	var made: StringName = recipe["makes"]
	add_item(made, recipe["count"])
	var info := Items.get_item(made)
	var tip := ""
	match info.get("kind"):
		"axe":
			tip = " Hold it and press on a tree to chop."
		"pickaxe":
			tip = " Hold it and press on the ground to mine."
		"sword":
			tip = " Animals go down in fewer hits."
		"furniture", "piece":
			tip = " Place it from your hotbar."
	toast.emit("Made %s%s" % [_amount_text(made, recipe["count"]), tip])
	return true


func _amount_text(item: StringName, n: int) -> String:
	var name := String(Items.display_name(item)).to_lower()
	return "%d %s." % [n, name] if n > 1 else "a %s!" % name
