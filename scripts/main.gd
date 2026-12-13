extends Node3D
## Wires the pieces together and turns input into actions, the Minecraft way:
## - Use (tap the screen, LT / L2, or R): place the held block, or shake a tree
## - Break (press and hold the screen, RT / R2, or F): dig, mine, chop or take
##   down a built piece, one block at a time; the ring fills while you hold
## Both aim at the + in the middle of the screen (a menu option lets taps aim
## where your finger is instead).

const REACH_SURVIVAL := 5.5
const REACH_CREATIVE := 9.0
const RAY_MASK := 1 | 4 | 8 | 16 # ground + trees/rocks + built pieces + animals
## Seconds between hits while you keep holding on an animal.
const ATTACK_EVERY := 0.45
## Holding Use keeps placing at Minecraft's pace: one block every 4 ticks
## (0.2 s) after the first.
const USE_REPEAT := 0.2
const USE_FIRST_REPEAT := 0.2
## Creative, flying and building fast: a held place repeats a little quicker
## (3 ticks), so you can sweep out a wall or a floor as you fly along.
const CREATIVE_USE_REPEAT := 0.15
## A short pause between blocks when you keep holding Break, like Minecraft
## (5 ticks in survival; in creative blocks break at once, 6 ticks apart).
## Creative: a block still cracks and crumbles as you break it, just quickly
## (about a quarter of a second each, holding the button).
## Breaking a rock on the ground by hand (a pickaxe is quicker).
const DOUBLE_TAP := 0.3

@onready var world: World = $World
@onready var player: Player = $Player
@onready var camera: CameraRig = $Camera
@onready var hud: Hud = $Hud

var _outline: MeshInstance3D
var _crack: MeshInstance3D
## What's being broken: { source, screen, key, progress }; empty when nothing is.
var _hold: Dictionary = {}
var _use_timer := 0.0
var _use_was_down := false
## The on-screen Place button is held down (phones: hold to keep placing).
var _place_button := false
var _last_jump := -10.0
var _touch_move := Vector2.ZERO


## Day and night, health and hunger, and the night's monsters.
var day_cycle: DayCycle
var vitals: Vitals
var monsters: Monsters
## The bed you last slept in or tapped (its foot cell), or null for the
## world's own spawn.
var bed_spawn: Variant = null
var world_spawn := Vector3.ZERO
var _sleeping := false
## Seconds into eating (< 0 when not eating), and what's being eaten.
var _eat_time := -1.0
var _eat_item: StringName = &""
var _eat_sounds := 0

const EAT_TIME := 1.6 # 32 ticks, like Minecraft

const AUTOSAVE_EVERY := 45.0
var _autosave_timer := 0.0


func _ready() -> void:
	_pick_sky()
	var spawn := world.generator.find_spawn()
	world_spawn = spawn
	var saved: Dictionary = Saves.pending
	Saves.pending = {}
	if not saved.is_empty():
		world.restore_state(saved)
		if saved.has("player"):
			spawn = saved["player"]
	world.generate_now(spawn, 1)
	player.global_position = spawn + Vector3.UP * 0.1
	if saved.has("yaw"):
		camera.yaw = saved["yaw"]
	player.flying = saved.get("flying", false) and Game.is_creative()
	player.camera = camera
	player.world = world
	world.focus = player
	_apply_render_distance()
	Saves.settings_changed.connect(_apply_render_distance)
	camera.target = player
	camera.world = world
	_setup_life(saved)
	_outline = _make_outline()
	add_child(_outline)
	_crack = _make_crack()
	add_child(_crack)

	hud.touch.move_changed.connect(func(v: Vector2) -> void:
		_touch_move = v
		player.move_input = v
		# Push the stick right to the edge to sprint, like on a phone in Minecraft.
		if v.length() > 0.97 and v.y < -0.7:
			player.sprinting = true)
	hud.touch.looked.connect(camera.look)
	hud.touch.zoomed.connect(camera.zoom)
	hud.touch.tapped.connect(func(pos: Vector2) -> void: _tap_place(_ray_from_screen(_aim_point(pos))))
	hud.touch.hold_started.connect(func(pos: Vector2) -> void: _hold = { "source": "touch", "screen": pos, "key": "", "progress": 0.0 })
	hud.touch.hold_moved.connect(func(pos: Vector2) -> void:
		if _hold.get("source") == "touch":
			_hold["screen"] = pos)
	hud.touch.hold_ended.connect(func() -> void:
		if _hold.get("source") == "touch":
			_end_hold())
	hud.jump_changed.connect(func(pressed: bool) -> void:
		player.jump_held = pressed
		if pressed:
			_on_jump_pressed())
	hud.crouch_held.connect(_on_crouch_held)
	hud.place_changed.connect(func(down: bool) -> void: _place_button = down)
	hud.view_pressed.connect(camera.toggle_view)
	hud.menu_changed.connect(func(open: bool) -> void:
		if open:
			_end_hold()
			player.move_input = Vector2.ZERO
			player.jump_held = false
			player.descending = false)
	Game.mode_changed.connect(func(_m: Game.Mode) -> void:
		if not Game.is_creative():
			player.flying = false)
	hud.save_and_quit.connect(save_and_quit)
	if saved.is_empty():
		hud.show_toast("Point the + at a tree and tap to shake it. Hold to dig.")


## Saves the world now (does nothing for an unsaved test world).
func save_world() -> void:
	var state := world.save_state()
	state["player"] = player.global_position
	state["yaw"] = camera.yaw
	state["flying"] = player.flying
	state["time"] = day_cycle.save_state()
	state["vitals"] = vitals.save_state()
	state["bed"] = bed_spawn
	Saves.save_current(state)


func save_and_quit() -> void:
	save_world()
	Saves.current_id = ""
	get_tree().change_scene_to_file("res://scenes/title.tscn")


func _notification(what: int) -> void:
	# The phone can close the app any time it's in the background, so save
	# whenever it goes there, like Minecraft does.
	if what in [NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_WM_CLOSE_REQUEST]:
		if is_inside_tree() and world != null and world.build != null:
			save_world()


func _unhandled_input(event: InputEvent) -> void:
	if hud.is_blocking() or _sleeping or vitals.dead:
		return
	if event.is_action_pressed("hotbar_next"):
		Game.select_slot(posmod(Game.selected_slot + 1, Game.HOTBAR_SIZE))
	elif event.is_action_pressed("hotbar_prev"):
		Game.select_slot(posmod(Game.selected_slot - 1, Game.HOTBAR_SIZE))
	elif event.is_action_pressed("jump"):
		_on_jump_pressed()
	elif event.is_action_pressed("crouch"):
		_on_crouch_held(true)
	elif event.is_action_released("crouch"):
		_on_crouch_held(false)
	elif event.is_action_pressed("sprint"):
		player.sprinting = true
	elif event.is_action_pressed("toggle_view"):
		camera.toggle_view()
	elif event.is_action_pressed("drop"):
		_drop_held()
	elif event is InputEventMouseButton and event.pressed:
		# Mouse wheel scrolls the hotbar, for testing on a computer.
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			Game.select_slot(posmod(Game.selected_slot - 1, Game.HOTBAR_SIZE))
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			Game.select_slot(posmod(Game.selected_slot + 1, Game.HOTBAR_SIZE))
	else:
		for i in Game.HOTBAR_SIZE:
			if event.is_action_pressed("hotbar_%d" % (i + 1)):
				Game.select_slot(i)
				break


func _process(delta: float) -> void:
	_update_foliage(delta)
	_update_underwater()
	_autosave_timer += delta
	if _autosave_timer >= AUTOSAVE_EVERY:
		_autosave_timer = 0.0
		save_world()
	if hud.is_blocking() or _sleeping or vitals.dead:
		_outline.visible = false
		_crack.visible = false
		_use_timer = 0.0
		_stop_eating()
		return
	# Holding Use (or the Place button, or a finger on the screen) with food
	# in hand and room in your tummy eats it, like Minecraft.
	var eat_down: bool = Input.is_action_pressed("use") or _place_button or _hold.get("source") == "touch"
	if eat_down and _can_eat_held():
		if _hold.get("source") == "touch":
			_crack.visible = false
			hud.touch.hold_progress = -1.0
		_eat(delta)
		_use_was_down = Input.is_action_pressed("use") or _place_button
		_update_outline()
		return
	_stop_eating()
	# Controller (or the Place button on the phone): one press places once;
	# keep holding to keep placing every 4 ticks wherever you aim (see
	# _held_place). Hold RT to keep breaking.
	var use_down := Input.is_action_pressed("use") or _place_button
	if use_down and not _use_was_down:
		_line = {}
		_use(_ray_from_center())
		_use_timer = USE_FIRST_REPEAT
	elif use_down:
		_use_timer -= delta
		_held_place(_ray_from_center())
	_use_was_down = use_down
	if Input.is_action_pressed("break"):
		if _hold.get("source") != "pad":
			_hold = { "source": "pad", "key": "", "progress": 0.0 }
	elif _hold.get("source") == "pad":
		_end_hold()
	_update_hold(delta)
	_update_outline()


# ------------------------------------------------------------------ aiming

## The last aiming ray: [from, direction, length, eye, reach] (for water,
## which has no body for a ray to hit).
var _last_ray: Array = []


## A ray from a point on screen, or {} if nothing is within reach.
func _ray_from_screen(screen_pos: Vector2) -> Dictionary:
	var from := camera.project_ray_origin(screen_pos)
	var dir := camera.project_ray_normal(screen_pos)
	var reach := REACH_CREATIVE if Game.is_creative() else REACH_SURVIVAL
	var eye := player.global_position + Vector3.UP * player.eye_height
	var length := reach + from.distance_to(eye)
	_last_ray = [from, dir, length, eye, reach]
	var query := PhysicsRayQueryParameters3D.create(from, from + dir * length, RAY_MASK, [player.get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if not hit.is_empty() and (hit["position"] as Vector3).distance_to(eye) > reach + 0.5:
		hit = {}
	# Grass and flowers have no solid body: walk the ray through the spaces
	# in front of whatever it hit and see if it passes through a plant.
	var max_t := from.distance_to(hit["position"]) if not hit.is_empty() else length
	var plant := _plant_along(from, dir, max_t, eye, reach)
	return plant if not plant.is_empty() else hit


func _plant_along(from: Vector3, dir: Vector3, max_t: float, eye: Vector3, reach: float) -> Dictionary:
	var t := 0.0
	while t < max_t:
		var p := from + dir * t
		t += 0.04
		if p.distance_to(eye) > reach + 0.5:
			continue
		var cell := world.cell_of(p)
		for down in 2:
			var root := cell - Vector3i(0, down, 0)
			var kind := world.plant_at(root)
			if kind == "":
				continue
			var local := p - Vector3(root)
			if local.x > 0.12 and local.x < 0.88 and local.z > 0.12 and local.z < 0.88 and local.y < Plants.height(kind):
				return { "plant": root, "plant_kind": kind, "position": p, "normal": Vector3.UP }
	return {}


## Where a tap or hold aims: the crosshair, or the touched spot.
func _aim_point(touched: Vector2) -> Vector2:
	return get_viewport().get_visible_rect().size * 0.5 if Game.tap_at_crosshair else touched


func _ray_from_center() -> Dictionary:
	return _ray_from_screen(get_viewport().get_visible_rect().size * 0.5)


## What a hit is: "animal", "plant", "tree", "rock", "build", "ground" or "".
func _kind(hit: Dictionary) -> String:
	if hit.is_empty():
		return ""
	if hit.has("plant"):
		return "plant"
	var target: Object = hit.get("collider")
	if target != null and target.has_method("hurt"):
		return "animal" # animals, bees and beehives
	if not world.tree_from_hit(hit).is_empty():
		return "tree"
	if world.is_rock_hit(hit):
		return "rock"
	if world.build.is_build_body(hit["collider"]):
		return "build"
	var body := hit["collider"] as Node
	if body != null and body.get_parent() is TerrainChunk and (body as CollisionObject3D).collision_layer & 1:
		return "ground"
	return ""


# --------------------------------------------------------------------- use

func _use(hit: Dictionary, repeat := false) -> void:
	if Game.held_info().get("kind", "") == "bucket":
		_use_bucket(hit)
		return
	var kind := _kind(hit)
	if kind == "":
		return
	if kind == "plant" and Game.held_info().get("kind", "") == "plant":
		return
	# Tapping an animal hits it, like Minecraft on a phone.
	if kind == "animal":
		_attack(hit["collider"])
		return
	if kind == "tree":
		var tree := world.tree_from_hit(hit)
		player.punch()
		var message := world.shake_tree(tree[0], tree[1], player.global_position)
		if message != "":
			hud.show_toast(message)
		return
	# Using a crafting table opens the big 3x3 crafting grid.
	if kind == "build":
		var cell := world.build.cell_from_hit(hit["position"], hit["normal"])
		# A bed: sleep through the night and wake up there next time.
		if Blocks.pairs_up(world.build.item_at(cell)) and not player.crouching:
			if not repeat:
				_use_bed(world.build.base_of(cell))
			return
		if repeat and not player.crouching and (world.build.item_at(cell) == &"crafting_table" or world.build.toggle_partner(cell) != ""):
			return
		if world.build.item_at(cell) == &"crafting_table" and not player.crouching:
			hud.open_crafting(3)
			return
		# Doors open and close (crouch to place things against them instead).
		if not player.crouching and world.build.toggle(cell):
			var opened := world.build.item_at(cell) == &"door_open"
			Sound.play(&"door_open" if opened else &"door_close", Vector3(cell) + Vector3(0.5, 1.0, 0.5))
			return
	var item := Game.held()
	var info := Game.held_info()
	match info.get("kind", ""):
		"piece", "furniture":
			_place_piece(hit, kind, item)
		"block":
			_place_block(hit, kind, item)
		"plant":
			_place_plant(hit, kind, item)
		"axe", "pickaxe":
			hud.show_toast("Hold to use your %s." % String(info["name"]).to_lower())
		"":
			pass
		_:
			pass


## Buckets, like Minecraft's: an empty one scoops up the still water you
## point at; a full one pours a block of water against the face you point at.
## In creative a full bucket never runs dry.
func _use_bucket(hit: Dictionary) -> void:
	if Game.held() == &"bucket":
		var cell := _water_along_ray(hit)
		if cell == Vector3i(0, -9999, 0) or not world.take_water(cell):
			return
		Sound.play(&"bucket_fill", Vector3(cell) + Vector3(0.5, 0.8, 0.5))
		Game.swap_held(&"water_bucket")
		player.punch()
		return
	var kind := _kind(hit)
	if kind == "" or kind == "animal":
		return
	var cell := _place_cell(hit, kind)
	if kind == "plant":
		cell = hit["plant"]
	if not world.pour_water(cell):
		return
	Sound.play(&"bucket_empty", Vector3(cell) + Vector3(0.5, 0.5, 0.5))
	if not Game.is_creative():
		Game.swap_held(&"bucket")
	player.punch()


## The first still water block along the aiming ray, before anything solid.
func _water_along_ray(hit: Dictionary) -> Vector3i:
	var none := Vector3i(0, -9999, 0)
	if _last_ray.is_empty():
		return none
	var from: Vector3 = _last_ray[0]
	var dir: Vector3 = _last_ray[1]
	var max_t: float = _last_ray[2]
	if not hit.is_empty() and not hit.has("plant"):
		max_t = from.distance_to(hit["position"]) + 0.05
	var t := 0.0
	while t < max_t:
		var p := from + dir * t
		t += 0.05
		if p.distance_to(_last_ray[3]) > float(_last_ray[4]) + 0.5:
			break
		var cell := world.cell_of(p)
		if world.water_at(cell) == TerrainGenerator.WATER_SOURCE:
			return cell
	return none


## The cell a hit points at (the block you'd break).
func _hit_cell(hit: Dictionary, kind: String) -> Vector3i:
	if kind == "plant":
		return hit["plant"]
	if kind == "build":
		return world.build.cell_from_hit(hit["position"], hit["normal"])
	return world.cell_of((hit["position"] as Vector3) - (hit["normal"] as Vector3) * 0.01)


## The empty cell in front of the face you point at (where a block goes).
func _place_cell(hit: Dictionary, kind: String) -> Vector3i:
	# Placing at a plant puts the block where the plant grows, replacing it.
	if kind == "plant":
		return hit["plant"]
	return _hit_cell(hit, kind) + _face(hit)


## The face you point at, as one of the six block directions (the strongest
## axis of the hit normal, so a corner never puts a block diagonally).
func _face(hit: Dictionary) -> Vector3i:
	var n: Vector3 = hit["normal"]
	var a := n.abs()
	if a.y >= a.x and a.y >= a.z:
		return Vector3i(0, signi(roundi(signf(n.y))), 0)
	if a.x >= a.z:
		return Vector3i(signi(roundi(signf(n.x))), 0, 0)
	return Vector3i(0, 0, signi(roundi(signf(n.z))))


## Whether a slab or stairs should go in the top half, the Minecraft way:
## against a ceiling (the underside of a block), or the upper half of a side.
func _wants_top(hit: Dictionary) -> bool:
	var face := _face(hit)
	if face.y != 0:
		return face.y < 0
	var y: float = (hit["position"] as Vector3).y
	return y - floorf(y) > 0.5


func _cell_free(cell: Vector3i, height: int) -> bool:
	for i in height:
		var c := cell + Vector3i(0, i, 0)
		if world.is_solid_cell(c) or world.build.has_piece(c):
			return false
	if _touches_player(cell, height):
		return false
	# No blocks inside an animal either.
	for a in world.herd.animals():
		var box := AABB(Vector3(cell), Vector3(1, height, 1))
		var size: Vector3 = Animal.SPECIES[a.species]["size"]
		if box.intersects(AABB(a.global_position - Vector3(size.x, 0, size.z) * 0.5, size)):
			return false
	return true


func _place_piece(hit: Dictionary, kind: String, item: StringName) -> void:
	# In survival you place what you've crafted, one at a time.
	if not Game.is_creative() and Game.count(item) <= 0:
		hud.show_toast("Craft some %s first." % Items.display_name(item).to_lower())
		return
	var top := _wants_top(hit)
	# A slab on a matching slab makes a full block, like Minecraft's double slab.
	if _merge_slab(hit, kind, item):
		return
	var cell := _place_cell(hit, kind)
	if _place_piece_at(cell, item, top, true):
		_note_placed(cell, _face(hit) if kind != "plant" else Vector3i.UP, item, top)


## Puts a piece in a cell, if there's room. Returns true if it went in.
func _place_piece_at(cell: Vector3i, item: StringName, top: bool, explain := false) -> bool:
	var rot := camera.build_rotation()
	var spots := BuildGrid.footprint(cell, item, rot)
	for c in spots:
		if not _cell_free(c, 1):
			if explain and spots.size() > 1 and Blocks.length(Items.get_item(item)) > 1:
				hud.show_toast("A bed needs two free spaces.")
			return false
	if not world.build.can_place(cell, item, rot):
		return false
	if not world.build.place(cell, item, rot, top):
		return false
	for c in spots:
		world.break_plant(c)
	if not Game.is_creative():
		Game.add_item(item, -1)
	Sound.block(Sound.group_for_item(item), &"place", Vector3(cell) + Vector3(0.5, 0.5, 0.5))
	player.punch()
	return true


## Clicking the open side of a slab with the same slab fills the cell: either
## the slab you point at, or a half-filled cell in front of the face.
func _merge_slab(hit: Dictionary, kind: String, item: StringName) -> bool:
	var info := Items.get_item(item)
	if info.get("piece", "") != "slab":
		return false
	var full := StringName("%s_block" % info.get("material", ""))
	if Items.get_item(full).is_empty():
		return false
	var cell := Vector3i.ZERO
	var face := _face(hit)
	if kind == "build" and world.build.item_at(_hit_cell(hit, kind)) == item \
			and face.y == (-1 if world.build.is_top(_hit_cell(hit, kind)) else 1):
		cell = _hit_cell(hit, kind)
	else:
		var front := _place_cell(hit, kind)
		if world.build.item_at(front) != item or world.build.is_top(front) == _wants_top(hit):
			return false
		cell = front
	if _touches_player(cell, 1):
		return false
	world.build.merge_slab(cell, full)
	if not Game.is_creative():
		Game.add_item(item, -1)
	Sound.block(Sound.group_for_item(item), &"place", Vector3(cell) + Vector3(0.5, 0.5, 0.5))
	player.punch()
	_note_placed(cell, face, item, _wants_top(hit))
	return true


## Places a ground block (soil, sand or stone) against the face you point at.
func _place_block(hit: Dictionary, kind: String, item: StringName) -> void:
	var cell := _place_cell(hit, kind)
	if not Game.is_creative() and Game.count(item) <= 0:
		hud.show_toast("Dig some %s first." % Items.display_name(item).to_lower())
		return
	if _place_block_at(cell, item):
		_note_placed(cell, _face(hit) if kind != "plant" else Vector3i.UP, item, false)


func _place_block_at(cell: Vector3i, item: StringName) -> bool:
	if not _cell_free(cell, 1):
		return false
	if not Game.is_creative() and Game.count(item) <= 0:
		return false
	var block: int = TerrainGenerator.ITEM_BLOCKS.get(item, TerrainGenerator.Block.DIRT)
	if world.set_block(cell, block) < 0:
		return false
	Sound.block(Sound.group_for_item(item), &"place", Vector3(cell) + Vector3(0.5, 0.5, 0.5))
	if not Game.is_creative():
		Game.add_item(item, -1)
	player.punch()
	return true


## Plants grass or a flower on top of the grass or soil block you point at.
func _place_plant(hit: Dictionary, kind: String, item: StringName) -> void:
	if kind != "ground" or (hit["normal"] as Vector3).y < 0.5:
		return
	if not Game.is_creative() and Game.count(item) <= 0:
		return
	var cell := _place_cell(hit, kind)
	var species := Plants.sapling_species(String(item))
	if species != "" and Game.is_creative():
		# Creative: a sapling plants the whole tree, no waiting.
		if not world.can_plant(cell, String(item)) or not world.plant_tree(cell, species):
			hud.show_toast("A tree needs open grass or soil with room above.")
			return
		Sound.block(&"grass", &"place", Vector3(cell) + Vector3(0.5, 0.3, 0.5))
		Sound.play(&"leaves_rustle", Vector3(cell) + Vector3(0.5, 2.5, 0.5))
		player.punch()
		return
	if not world.plant(cell, String(item)):
		hud.show_toast("Saplings grow on grass or soil." if species != "" else "Plants grow on grass or soil.")
		return
	Sound.block(&"grass", &"place", Vector3(cell) + Vector3(0.5, 0.2, 0.5))
	if not Game.is_creative():
		Game.add_item(item, -1)
	player.punch()


func _touches_player(cell: Vector3i, height: int) -> bool:
	var feet := player.global_position
	for i in height:
		var box := AABB(Vector3(cell + Vector3i(0, i, 0)), Vector3.ONE)
		# The player's own size (0.6 m wide, 1.8 m tall, like Minecraft).
		if box.intersects(AABB(feet + Vector3(-0.29, 0.01, -0.29), Vector3(0.58, 1.78, 0.58))):
			return true
	return false


# ------------------------------------------------------------------- break

## One swing at an animal: a few hits by hand, fewer with a sword, in
## survival and creative alike.
func _attack(target: Object) -> void:
	player.punch()
	vitals.exhaust(Vitals.EXHAUST_ATTACK)
	if target == null or not is_instance_valid(target):
		return
	target.hurt(Game.attack_damage(), player.global_position)


func _end_hold() -> void:
	_hold = {}
	_crack.visible = false
	hud.touch.hold_progress = -1.0
	hud.break_progress = -1.0


func _update_hold(delta: float) -> void:
	if _hold.is_empty():
		return
	if _hold.get("pause", 0.0) > 0.0:
		_hold["pause"] -= delta
		_show_progress(-1.0)
		return
	var hit := _ray_from_screen(_aim_point(_hold["screen"])) if _hold["source"] == "touch" else _ray_from_center()
	var kind := _kind(hit)
	if kind == "animal":
		# Holding on an animal keeps hitting it, a swing at a time.
		_show_progress(-1.0)
		_crack.visible = false
		_hold["key"] = "animal"
		_hold["attack"] = _hold.get("attack", 0.0) - delta
		if _hold["attack"] <= 0.0:
			_hold["attack"] = ATTACK_EVERY
			_attack(hit["collider"])
		return
	var key := ""
	var needed := -1.0
	var ground_material := &""
	# Minecraft's slowdowns: 5x in the air, 5x more with your head under water.
	var slowed := 1.0
	if not player.is_on_floor() and not player.flying:
		slowed *= 5.0
	if _underwater:
		slowed *= 5.0
	match kind:
		"plant":
			# Grass and flowers break at a touch, like Minecraft.
			key = "plant:%s" % hit["plant"]
			needed = 0.0
			if Game.is_creative() and Game.held_info().get("kind") == "sword":
				needed = -1.0
		"tree":
			var tree := world.tree_from_hit(hit)
			key = "tree:%s" % tree[0].trees[tree[1]]["key"]
			# Like a log (hardness 2): each swing with an axe takes as long as
			# breaking one log block would.
			needed = Game.break_seconds(2.0, "axe", 0, slowed)
			if Game.chops_needed() <= 0 and needed > 0.6:
				needed = 0.6 # bare hands only shake it
		"rock":
			# Rocks on the ground: like stone, but they come away by hand too.
			key = "rock:%s" % hit["position"].snapped(Vector3.ONE * 0.5)
			needed = Game.break_seconds(1.5, "pickaxe", 0, slowed)
		"build":
			var cell := _hit_cell(hit, kind)
			key = "build:%s" % cell
			needed = Game.build_break_time(world.build.item_at(cell), slowed)
		"ground":
			var cell := _hit_cell(hit, kind)
			ground_material = world.ground_material(Vector3(cell) + Vector3(0.5, 0.5, 0.5))
			var block := world.block_at(cell)
			var grass := block in [TerrainGenerator.Block.GRASS, TerrainGenerator.Block.GRASS_GRAZED, TerrainGenerator.Block.GRASS_BALD]
			key = "ground:%s" % cell
			needed = Game.mine_time(ground_material, grass, slowed)
	if key != _hold["key"]:
		_hold["key"] = key
		_hold["progress"] = 0.0
		_hold["warned"] = false
	if needed < 0.0:
		_show_progress(-1.0)
		if kind == "ground" and ground_material == &"bedrock" and not _hold.get("warned", false):
			_hold["warned"] = true
			hud.show_toast(_cant_mine_text(ground_material))
		return
	if needed <= 0.0:
		# Breaks at once. Creative waits 6 ticks before the next one, like
		# Minecraft; instant blocks in survival only wait a tick.
		_hold["progress"] = 0.0
		_hold["pause"] = Game.CREATIVE_BREAK_DELAY if Game.is_creative() else Game.TICK
		_crack.visible = false
		_show_progress(-1.0)
		_break(hit, kind, ground_material)
		return
	_hold["progress"] += delta / needed
	# The quiet, low tapping while you break something, every 4 ticks.
	_hold["tick"] = _hold.get("tick", 0.0) - delta
	if _hold["tick"] <= 0.0 and kind == "rock":
		_hold["tick"] = 0.2
		Sound.block(&"stone", &"hit", hit["position"])
	elif _hold["tick"] <= 0.0 and kind != "tree" and kind != "plant":
		_hold["tick"] = 0.2
		var tick_cell := _hit_cell(hit, kind)
		var tick_group := Sound.group_for_item(world.build.item_at(tick_cell)) if kind == "build" else Sound.group_for_block(world.block_at(tick_cell))
		Sound.block(tick_group, &"hit", Vector3(tick_cell) + Vector3(0.5, 0.5, 0.5))
	_show_progress(_hold["progress"])
	_show_crack(hit, kind, _hold["progress"])
	if _hold["progress"] >= 1.0:
		_hold["progress"] = 0.0
		_hold["pause"] = Game.BREAK_DELAY
		_crack.visible = false
		_break(hit, kind, ground_material)


func _show_progress(value: float) -> void:
	if _hold.get("source") == "touch":
		hud.touch.hold_progress = value
	else:
		hud.break_progress = value


func _cant_mine_text(material: StringName) -> String:
	match material:
		&"bedrock":
			return "This is the bottom of the world."
		&"stone", &"coal":
			return "%s drops nothing without a pickaxe. Make one from wood and sticks." % Items.display_name(material)
		&"copper_ore", &"iron_ore":
			return "%s drops nothing without a stone pickaxe or better." % Items.display_name(material)
		&"gold_ore":
			return "Gold ore drops nothing without an iron pickaxe."
	return "That's too hard to dig."


func _break(hit: Dictionary, kind: String, material: StringName) -> void:
	player.punch()
	vitals.exhaust(Vitals.EXHAUST_BREAK)
	match kind:
		"plant":
			var cell: Vector3i = hit["plant"]
			var plant := world.break_plant(cell)
			if plant == "":
				return
			var at := Vector3(cell) + Vector3(0.5, 0.3, 0.5)
			Sound.block(&"grass", &"break", at)
			if not Game.is_creative():
				world.spawn_pickup(StringName(plant), at, Vector3(randf_range(-0.6, 0.6), 2.0, randf_range(-0.6, 0.6)))
		"tree":
			var tree := world.tree_from_hit(hit)
			if Game.chops_needed() > 0:
				Sound.play(&"wood_hit", hit["position"])
				if world.chop_tree(tree[0], tree[1], player.global_position):
					Sound.play(&"tree_creak", hit["position"])
			else:
				Sound.play(&"leaves_rustle", hit["position"] + Vector3.UP * 2.0)
				var message := world.shake_tree(tree[0], tree[1], player.global_position)
				hud.show_toast(message if message != "" else "Craft an axe to chop trees down.")
		"rock":
			var at: Variant = world.break_rock(hit)
			if at == null:
				return
			Sound.block(&"stone", &"break", at)
			Debris.burst(world, at + Vector3.UP * 0.2, &"stone", 14)
			if not Game.is_creative():
				world.drop_items({ &"stone": randi_range(1, 3) }, at + Vector3.UP * 0.3, player.global_position, 0.4)
		"build":
			var cell := world.build.cell_from_hit(hit["position"], hit["normal"])
			var item := world.build.remove(cell)
			if item != &"":
				Sound.block(Sound.group_for_item(item), &"break", Vector3(cell) + Vector3(0.5, 0.5, 0.5))
				Debris.burst(world, Vector3(cell) + Vector3(0.5, 0.5, 0.5), item)
			# An open door gives back a door.
			if item != &"":
				item = StringName(Blocks.furniture().get(String(item), {}).get("drops", item))
			var harvest := Game.can_harvest(int(Game.build_break_info(item)[2])) if item != &"" else false
			if item != &"" and not Game.is_creative() and not harvest:
				hud.show_toast("That needs a pickaxe to come away in one piece.")
			if item != &"" and not Game.is_creative() and harvest:
				# You get the piece itself back, ready to place again.
				world.drop_items({ item: 1 }, Vector3(cell) + Vector3(0.5, 0.5, 0.5), player.global_position, 0.3)
		"ground":
			# One block at a time; it drops itself, like Minecraft.
			# Ore comes out as a whole vein: every touching block of the same ore.
			var cell := _hit_cell(hit, kind)
			var drops := Game.mine_drops(material)
			var vein: Array = world.ore_vein(cell) if drops else [cell]
			if not drops and not Game.is_creative():
				hud.show_toast(_cant_mine_text(material))
			var group := Sound.group_for_block(world.block_at(cell))
			var block_item: StringName = TerrainGenerator.BLOCK_ITEMS.get(world.block_at(cell), &"")
			var broke := 0
			for c in vein:
				var center := Vector3(c) + Vector3(0.5, 0.5, 0.5)
				if world.set_block(c, TerrainGenerator.Block.AIR) < 0:
					continue
				broke += 1
				if broke <= 6:
					Debris.burst(world, center, block_item if block_item != &"" else material, 16 if broke == 1 else 8)
				if drops and not Game.is_creative() and material != &"":
					world.spawn_pickup(material, center, Vector3(randf_range(-0.8, 0.8), 2.2, randf_range(-0.8, 0.8)))
			if broke == 0:
				return
			Sound.block(group, &"break", Vector3(cell) + Vector3(0.5, 0.5, 0.5))
			if broke > 1:
				hud.show_toast("Mined the whole vein: %d %s" % [broke, Items.display_name(material)])


# -------------------------------------------------------------- movement

func _on_jump_pressed() -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if Game.is_creative() and now - _last_jump < DOUBLE_TAP:
		player.toggle_fly()
		hud.set_crouching(false)
		hud.show_toast("Flying" if player.flying else "Walking")
		_last_jump = -10.0
		return
	_last_jump = now
	player.jump()


## Crouch (R3, Shift or the button): on the ground it toggles sneaking, like
## Minecraft on a console. While flying it only takes you down while held.
func _on_crouch_held(down: bool) -> void:
	if player.flying or player.swimming:
		player.descending = down
		if player.crouching:
			player.crouching = false
		hud.set_crouching(down)
		return
	player.descending = false
	if down:
		_toggle_crouch()
	else:
		hud.set_crouching(player.crouching)


func _toggle_crouch() -> void:
	player.crouching = not player.crouching
	hud.set_crouching(player.crouching)


func _drop_held() -> void:
	var item := Game.held()
	if item == &"" or Game.is_creative():
		return
	if Game.count(item) <= 0:
		return
	Game.add_item(item, -1)
	var forward := -camera.global_basis.z
	var p := world.spawn_pickup(item, player.global_position + Vector3.UP * 1.2 + forward * 0.6, forward * 3.0 + Vector3.UP * 1.5)
	p.magnet_delay = 2.0


# --------------------------------------------------------------- outline

## Minecraft's outline around what the crosshair points at, so you can see
## what you'll break or build against: thin, see-through black edges, nothing
## else.
func _update_outline() -> void:
	_outline.visible = false
	if not Controls.has_controller() and not Game.tap_at_crosshair:
		return
	var hit := _ray_from_center()
	var kind := _kind(hit)
	if kind == "build":
		# Hug the piece's own shape (a slab gets a half-height box), like Minecraft.
		_show_outline(_piece_bounds(_hit_cell(hit, kind)), Vector3(_face(hit)))
	elif kind == "ground":
		_show_outline(AABB(Vector3(_hit_cell(hit, kind)), Vector3.ONE), Vector3(_face(hit)))
	elif kind == "plant":
		# A smaller box around the plant, like Minecraft's.
		var h := minf(Plants.height(hit["plant_kind"]), 1.0)
		_show_outline(AABB(Vector3(hit["plant"]) + Vector3(0.12, 0.0, 0.12), Vector3(0.76, h, 0.76)), Vector3.ZERO)


var _outline_size := Vector3.ZERO


func _show_outline(box: AABB, _normal: Vector3) -> void:
	box = box.grow(0.004)
	if not box.size.is_equal_approx(_outline_size):
		_outline_size = box.size
		_outline.mesh = _outline_mesh(box.size)
	_outline.global_position = box.position
	_outline.visible = true


## Thin dark edges for a box of this size, one bar along each of the 12.
static func _outline_mesh(size: Vector3) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var corners := [Vector3.ZERO, Vector3(size.x, 0, 0), Vector3(size.x, 0, size.z), Vector3(0, 0, size.z)]
	var edges: Array = []
	for i in 4:
		var a: Vector3 = corners[i]
		var b: Vector3 = corners[(i + 1) % 4]
		edges.append([a, b])
		edges.append([a + Vector3(0, size.y, 0), b + Vector3(0, size.y, 0)])
		edges.append([a, a + Vector3(0, size.y, 0)])
	for e in edges:
		_bar(st, e[0], e[1], 0.011, Color(0.0, 0.0, 0.0, 0.55))
	st.generate_normals()
	return st.commit()


## A square bar from a to b (grown past both ends so corners close up).
static func _bar(st: SurfaceTool, a: Vector3, b: Vector3, thick: float, colour: Color) -> void:
	var p := a.min(b) - Vector3.ONE * thick * 0.5
	var q := a.max(b) + Vector3.ONE * thick * 0.5
	var c := [Vector3(p.x, p.y, p.z), Vector3(q.x, p.y, p.z), Vector3(q.x, q.y, p.z), Vector3(p.x, q.y, p.z),
		Vector3(p.x, p.y, q.z), Vector3(q.x, p.y, q.z), Vector3(q.x, q.y, q.z), Vector3(p.x, q.y, q.z)]
	var faces := [[0, 1, 2, 3], [5, 4, 7, 6], [4, 0, 3, 7], [1, 5, 6, 2], [3, 2, 6, 7], [4, 5, 1, 0]]
	st.set_color(colour)
	for f in faces:
		st.add_vertex(c[f[0]]); st.add_vertex(c[f[2]]); st.add_vertex(c[f[1]])
		st.add_vertex(c[f[0]]); st.add_vertex(c[f[3]]); st.add_vertex(c[f[2]])


## The box around a placed piece (all of its parts, turned the way it faces).
func _piece_bounds(cell: Vector3i) -> AABB:
	var base: Vector3i = world.build.cells.get(cell, {}).get("part_of", cell)
	var info: Dictionary = world.build.cells.get(base, {})
	if info.is_empty():
		return AABB(Vector3(cell), Vector3.ONE)
	var item: StringName = info["item"]
	var xform := BuildGrid.cell_transform(base, info.get("rot", 0), info.get("top", false))
	if Blocks.is_full_block(item):
		xform = BuildGrid.cell_transform(base, 0)
	var bounds := AABB()
	var first := true
	for b in Blocks.boxes(Items.get_item(item)):
		var size: Vector3 = b[0]
		var part := xform * AABB(b[1] - size * 0.5, size)
		bounds = part if first else bounds.merge(part)
		first = false
	if first:
		return AABB(Vector3(base), Vector3(1, Blocks.height(Items.get_item(item)), 1))
	return bounds.grow(0.002)


## Darkening cracks over the block you're breaking, growing as you hold.
func _show_crack(hit: Dictionary, kind: String, progress: float) -> void:
	if kind != "build" and kind != "ground":
		_crack.visible = false
		return
	_crack.global_position = Vector3(_hit_cell(hit, kind)) + Vector3(0.5, 0.5, 0.5)
	(_crack.material_override as ShaderMaterial).set_shader_parameter("progress", clampf(progress, 0.0, 1.0))
	_crack.visible = true


func _make_crack() -> MeshInstance3D:
	var box := BoxMesh.new()
	box.size = Vector3.ONE * 1.004
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/crack.gdshader")
	var mi := MeshInstance3D.new()
	mi.mesh = box
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.visible = false
	return mi


func _make_outline() -> MeshInstance3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.vertex_color_use_as_albedo = true
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var mi := MeshInstance3D.new()
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.visible = false
	return mi


## Tells the grass and bush shaders where you are, and where you were a moment
## ago, so plants lean away as you pass and then wobble back into place.
var _foliage_clock := 0.0
var _foliage_trail: Array[Vector4] = [Vector4(0, -10000, 0, -100), Vector4(0, -10000, 0, -100), Vector4(0, -10000, 0, -100)]
var _foliage_last := Vector3(0, -10000, 0)
var _foliage_timer := 0.0

func _update_foliage(delta: float) -> void:
	_foliage_clock += delta
	var at := player.global_position
	_foliage_timer += delta
	if _foliage_timer >= 0.12 and at.distance_to(_foliage_last) > 0.15:
		_foliage_timer = 0.0
		_foliage_trail.push_front(Vector4(_foliage_last.x, _foliage_last.y, _foliage_last.z, _foliage_clock))
		_foliage_trail.resize(3)
		_foliage_last = at
		for i in 3:
			RenderingServer.global_shader_parameter_set(&"foliage_trail_%d" % (i + 1), _foliage_trail[i])
	RenderingServer.global_shader_parameter_set(&"foliage_clock", _foliage_clock)
	RenderingServer.global_shader_parameter_set(&"player_pos", at)


## Draws the world as far as the Render distance setting says, and thins the
## haze to match, so the far edge always fades softly into the sky.
## The phone's renderer works the clouds out at quarter resolution; the
## Compatibility renderer has no such pass, so it gets the per-pixel version.
func _pick_sky() -> void:
	if RenderingServer.get_current_rendering_method() != "gl_compatibility":
		return
	var env_node := get_node_or_null("Environment") as WorldEnvironment
	if env_node == null or env_node.environment == null or env_node.environment.sky == null:
		return
	var mat := env_node.environment.sky.sky_material as ShaderMaterial
	if mat != null:
		mat.shader = load("res://shaders/sky_simple.gdshader")


func _apply_render_distance() -> void:
	var chunks: int = Saves.settings["render_distance"]
	world.view_radius = chunks
	var env_node := get_node_or_null("Environment") as WorldEnvironment
	if env_node != null and env_node.environment != null:
		_air_fog_density = 0.0045 * 5.0 / chunks
		# Clear air close by; a light blue haze only toward the far edge.
		var env := env_node.environment
		env.fog_depth_begin = chunks * 16.0 * 0.82
		env.fog_depth_end = chunks * 16.0 * 1.0
		if not _underwater:
			env.fog_mode = Environment.FOG_MODE_DEPTH
			env.fog_density = 1.0
	var cam := get_viewport().get_camera_3d()
	if cam != null:
		cam.far = maxf(200.0, chunks * 16.0 * 2.5)


# ------------------------------------------------------------------ underwater

## Like Minecraft: with your head in water the world turns blue and close,
## and sounds go soft and muffled. Everything goes back the moment you surface.
const WATER_FOG_COLOR := Color(0.09, 0.27, 0.5)
const WATER_FOG_DENSITY := 0.2
const WATER_TINT := Color(0.1, 0.32, 0.72, 0.34)

var _underwater := false
var _air_fog_density := 0.0045
var _air_fog_color := Color(0.93, 0.87, 0.8)
var _air_fog_sky := 0.25
var _water_tint: ColorRect
var _muffle_index := -1


func _update_underwater() -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var under := world.is_water(cam.global_position)
	if under == _underwater:
		return
	_underwater = under
	var env_node := get_node_or_null("Environment") as WorldEnvironment
	if env_node != null and env_node.environment != null:
		var env := env_node.environment
		if under:
			_air_fog_color = env.fog_light_color
			_air_fog_sky = env.fog_sky_affect
			env.fog_light_color = WATER_FOG_COLOR
			env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
			env.fog_density = WATER_FOG_DENSITY
			env.fog_sky_affect = 1.0
		else:
			env.fog_light_color = _air_fog_color
			env.fog_mode = Environment.FOG_MODE_DEPTH
			env.fog_density = 1.0
			env.fog_sky_affect = _air_fog_sky
			if day_cycle != null:
				day_cycle.apply(true)
	if _water_tint == null:
		var layer := CanvasLayer.new()
		layer.layer = 0
		add_child(layer)
		_water_tint = ColorRect.new()
		_water_tint.color = WATER_TINT
		_water_tint.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_water_tint.set_anchors_preset(Control.PRESET_FULL_RECT)
		layer.add_child(_water_tint)
	_water_tint.visible = under
	if _muffle_index < 0:
		var low := AudioEffectLowPassFilter.new()
		low.cutoff_hz = 900.0
		AudioServer.add_bus_effect(0, low)
		_muffle_index = AudioServer.get_bus_effect_count(0) - 1
	AudioServer.set_bus_effect_enabled(0, _muffle_index, under)


func _exit_tree() -> void:
	if _muffle_index >= 0 and _muffle_index < AudioServer.get_bus_effect_count(0):
		AudioServer.remove_bus_effect(0, _muffle_index)
		_muffle_index = -1


# ------------------------------------------------------- placing, held

## Placing exactly the Minecraft way:
## - One tap (or one press of LT) puts down one block, on the face of the
##   block you're aiming at, and nothing else.
## - Keep holding LT and it places again every 4 ticks (0.2 s), each time on
##   whatever face you're aiming at then, and only if you're aiming at a
##   block. Nothing is ever placed on its own or where you aren't looking.
## - Like Java, a held run places on whatever face you aim at, so sweeping
##   across a floor or along a bridge fills every block you pass over.
##   Doors and crafting tables only answer the first press, not a held one.
var _line := {}   # cell, dir, item, top, time (the last block placed)


func _use_repeat() -> float:
	return CREATIVE_USE_REPEAT if Game.is_creative() else USE_REPEAT


func _note_placed(cell: Vector3i, dir: Vector3i, item: StringName, top: bool) -> void:
	_line = { "dir": dir, "cell": cell, "item": item, "top": top, "time": Time.get_ticks_msec() / 1000.0 }
	_use_timer = _use_repeat()
	if camera.held != null:
		camera.held.dip()


## Held place (LT, or the Place button on the phone), each frame.
func _held_place(hit: Dictionary) -> void:
	if _use_timer > 0.0:
		return
	_use_timer = _use_repeat()
	_use(hit, true)


## A tap on the screen: one use, exactly where you aim.
func _tap_place(hit: Dictionary) -> void:
	_line = {}
	_use(hit)


# ------------------------------------------------------- day, health, hunger

func _setup_life(saved: Dictionary) -> void:
	day_cycle = DayCycle.new()
	day_cycle.name = "DayCycle"
	day_cycle.underwater = func() -> bool: return _underwater
	add_child(day_cycle)
	var env_node := get_node_or_null("Environment") as WorldEnvironment
	day_cycle.setup(get_node_or_null("Sun") as DirectionalLight3D, env_node.environment if env_node != null else null)
	if saved.get("time") is Dictionary:
		day_cycle.restore_state(saved["time"])

	vitals = Vitals.new()
	vitals.name = "Vitals"
	add_child(vitals)
	vitals.setup(player)
	if saved.get("vitals") is Dictionary:
		vitals.restore_state(saved["vitals"])
	vitals.changed.connect(_show_vitals)
	vitals.hurt.connect(func(_amount: float) -> void:
		Sound.play(&"player_hurt", player.global_position + Vector3.UP * 1.5, 0.0, 0.08)
		camera.hurt_tilt(vitals.last_from))
	vitals.died.connect(_on_died)
	_show_vitals()

	if saved.get("bed") is Vector3i:
		bed_spawn = saved["bed"]

	monsters = Monsters.new()
	monsters.name = "Monsters"
	monsters.world = world
	monsters.player = player
	monsters.vitals = vitals
	monsters.day = day_cycle
	add_child(monsters)
	hud.respawn_pressed.connect(_respawn)
	Game.player_dead = false


func _show_vitals() -> void:
	hud.vitals_bar.set_values(vitals.health, vitals.food, vitals.saturation)


## The food in your hand, if you could eat it now.
func _can_eat_held() -> bool:
	var info := Game.held_info()
	if not info.has("food"):
		return false
	if _eat_time >= 0.0 and _eat_item == Game.held():
		return not Game.is_creative() and not vitals.dead
	return vitals.can_eat() and Game.count(Game.held()) > 0


func _eat(delta: float) -> void:
	var item := Game.held()
	if _eat_time < 0.0 or _eat_item != item:
		_eat_time = 0.0
		_eat_item = item
		_eat_sounds = 0
	_eat_time += delta
	camera.held.eating = true
	player.sprinting = false
	# A munch every 4 ticks once the food is up at your mouth, with crumbs.
	var munches := int((_eat_time - 0.35) / 0.2)
	if _eat_time > 0.35 and munches >= _eat_sounds:
		_eat_sounds = munches + 1
		var mouth := camera.global_position + (-camera.global_basis.z) * 0.45 + Vector3.DOWN * 0.18
		Sound.play(&"eat", mouth, -2.0, 0.12)
		Debris.burst(world, mouth, item, 4)
	if _eat_time >= EAT_TIME:
		var food: Array = Game.held_info()["food"]
		vitals.eat(int(food[0]), float(food[1]))
		Game.add_item(item, -1)
		Sound.play(&"burp", player.global_position + Vector3.UP * 1.6, -3.0, 0.08)
		# Keep holding to start the next one.
		_eat_time = -1.0
		camera.held.eating = false


func _stop_eating() -> void:
	if _eat_time >= 0.0 or camera.held.eating:
		_eat_time = -1.0
		camera.held.eating = false


# --------------------------------------------------------------------- beds

## Using a bed, Minecraft's way: it always becomes your respawn point; at
## night (and with no monsters close by) you lie down, the screen fades,
## and you wake up at sunrise.
func _use_bed(foot: Vector3i) -> void:
	var middle := Vector3(foot) + Vector3(0.5, 0.5, 0.5)
	var to := middle - player.global_position
	if Vector2(to.x, to.z).length() > 3.5 or absf(to.y) > 3.0:
		hud.show_toast("You may not rest now; the bed is too far away")
		return
	var newly_set: bool = bed_spawn != foot
	bed_spawn = foot
	if not day_cycle.can_sleep():
		hud.show_toast(("Respawn point set. " if newly_set else "") + "You can only sleep at night")
		return
	if newly_set:
		hud.show_toast("Respawn point set")
	if not Game.is_creative() and monsters.any_near(middle):
		hud.show_toast("You may not rest now; there are monsters nearby")
		return
	_sleep(foot)


func _sleep(foot: Vector3i) -> void:
	_sleeping = true
	_end_hold()
	_stop_eating()
	player.frozen = true
	player.velocity = Vector3.ZERO
	player.flying = false
	var lie := Vector3(foot) + Vector3(0.5, 0.56, 0.5)
	player.global_position = lie
	Sound.play(&"sleep", lie + Vector3.UP, -2.0, 0.0)
	var fade := hud.fade(0.97, 2.4)
	fade.tween_interval(1.4)
	fade.tween_callback(func() -> void:
		day_cycle.set_time(0.0)
		var up: Variant = _bed_stand_spot(foot)
		player.global_position = up if up != null else lie + Vector3.UP * 0.6
		player.velocity = Vector3.ZERO
		player.frozen = false
		_sleeping = false
		hud.fade(0.0, 1.2)
		save_world())


## Somewhere to stand beside a bed (or on it), with room for you and ground
## under your feet; null if it's boxed in.
func _bed_stand_spot(foot: Vector3i) -> Variant:
	var spots: Array[Vector3i] = []
	for dz in [-1, 0, 1, 2, -2]:
		for dx in [-1, 1, 0, -2, 2]:
			for dy in [0, 1, -1]:
				spots.append(foot + Vector3i(dx, dy, dz))
	for c in spots:
		if world.build.has_piece(c) or world.is_solid_cell(c):
			continue
		if world.build.has_piece(c + Vector3i.UP) or world.is_solid_cell(c + Vector3i.UP):
			continue
		var below := c + Vector3i.DOWN
		if world.is_solid_cell(below) or (world.build.has_piece(below) and not Blocks.pairs_up(world.build.item_at(below))):
			return Vector3(c) + Vector3(0.5, 0.02, 0.5)
	return null


# -------------------------------------------------------------------- death

func _on_died() -> void:
	Game.player_dead = true
	_end_hold()
	_stop_eating()
	_place_button = false
	player.frozen = true
	player.sprinting = false
	camera.dead = true
	# Like Minecraft: everything you carried spills out where you fell.
	if not Game.is_creative():
		var at := player.global_position + Vector3.UP * 0.8
		for item: StringName in Game.inventory.keys():
			var n: int = Game.inventory[item]
			if n <= 0:
				continue
			world.spawn_pickup(item, at, Vector3(randf_range(-2.0, 2.0), randf_range(2.0, 4.0), randf_range(-2.0, 2.0)), n)
		Game.inventory.clear()
		for i in Game.HOTBAR_SIZE:
			Game.hotbar[i] = &""
		Game.hotbar_changed.emit()
		Game.inventory_changed.emit()
	var name_text := "You"
	var cause := vitals.last_cause if vitals.last_cause != "" else "died"
	hud.show_death("%s %s." % [name_text, cause.replace("was ", "were ")])


func _respawn() -> void:
	var at: Variant = null
	if bed_spawn != null:
		if Blocks.pairs_up(world.build.item_at(bed_spawn)):
			at = _bed_stand_spot(bed_spawn)
		if at == null:
			bed_spawn = null
			hud.show_toast("Your home bed was missing or blocked")
	if at == null:
		at = world_spawn + Vector3.UP * 0.1
	world.generate_now(at, 1)
	player.global_position = at
	player.velocity = Vector3.ZERO
	player.frozen = false
	camera.dead = false
	vitals.reset()
	Game.player_dead = false
	save_world()
