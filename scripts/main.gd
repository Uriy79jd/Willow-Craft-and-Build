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
## (0.2 s), right from the start.
const USE_REPEAT := 0.2
const USE_FIRST_REPEAT := 0.2
## A short pause between blocks when you keep holding Break, like Minecraft
## (5 ticks in survival; in creative blocks break at once, 6 ticks apart).
const BREAK_PAUSE := 0.25
## Creative: a block still cracks and crumbles as you break it, just quickly
## (about a quarter of a second each, holding the button).
const CREATIVE_BREAK_TIME := 0.15
## Breaking a rock on the ground by hand (a pickaxe is quicker).
const ROCK_HAND_TIME := 1.2
const CREATIVE_BREAK_PAUSE := 0.1
const DOUBLE_TAP := 0.3
const TREE_HIT_TIME := 0.75

@onready var world: World = $World
@onready var player: Player = $Player
@onready var camera: CameraRig = $Camera
@onready var hud: Hud = $Hud

var _outline: MeshInstance3D
var _crack: MeshInstance3D
## What's being broken: { source, screen, key, progress }; empty when nothing is.
var _hold: Dictionary = {}
var _use_timer := 0.0
var _last_jump := -10.0
var _touch_move := Vector2.ZERO


const AUTOSAVE_EVERY := 45.0
var _autosave_timer := 0.0


func _ready() -> void:
	_pick_sky()
	var spawn := world.generator.find_spawn()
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
	if hud.is_blocking():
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
	if hud.is_blocking():
		_outline.visible = false
		_crack.visible = false
		_use_timer = 0.0
		return
	# Controller: one press of LT places once; keep holding to keep placing,
	# locked to the line you started (see _held_place). Hold RT to keep breaking.
	if Input.is_action_just_pressed("use"):
		_line = {}
		_use(_ray_from_center())
		_use_timer = USE_FIRST_REPEAT
	elif Input.is_action_pressed("use"):
		_use_timer -= delta
		_held_place(_ray_from_center())
	elif Input.is_action_just_released("use"):
		_line = {}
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

func _use(hit: Dictionary) -> void:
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
			if item == &"apples":
				hud.show_toast("Crunchy! Apples will fill you up once hunger arrives.")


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
	match kind:
		"plant":
			# Grass and flowers break at a touch, like Minecraft.
			key = "plant:%s" % hit["plant"]
			needed = 0.05
		"tree":
			var tree := world.tree_from_hit(hit)
			key = "tree:%s" % tree[0].trees[tree[1]]["key"]
			needed = TREE_HIT_TIME if Game.chops_needed() > 0 else 0.6
		"rock":
			# Rocks on the ground break by hand, quicker with a pickaxe.
			key = "rock:%s" % hit["position"].snapped(Vector3.ONE * 0.5)
			var with_pick := Game.mine_time(&"stone")
			needed = with_pick if with_pick >= 0.0 else ROCK_HAND_TIME
		"build":
			var cell := _hit_cell(hit, kind)
			key = "build:%s" % cell
			needed = Game.build_break_time()
		"ground":
			var cell := _hit_cell(hit, kind)
			ground_material = world.ground_material(Vector3(cell) + Vector3(0.5, 0.5, 0.5))
			key = "ground:%s" % cell
			needed = Game.mine_time(ground_material)
	if key != _hold["key"]:
		_hold["key"] = key
		_hold["progress"] = 0.0
		_hold["warned"] = false
	if Game.is_creative() and needed >= 0.0 and key != "":
		# Creative: everything breaks fast, trees too, but you still see it crack.
		needed = minf(needed, CREATIVE_BREAK_TIME)
	if needed < 0.0:
		_show_progress(-1.0)
		if kind == "ground" and not _hold.get("warned", false):
			_hold["warned"] = true
			hud.show_toast(_cant_mine_text(ground_material))
		return
	_hold["progress"] += delta / needed
	# The quiet, low tapping while you break something, every 0.2 s.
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
		_hold["pause"] = CREATIVE_BREAK_PAUSE if Game.is_creative() else BREAK_PAUSE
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
			return "You need a pickaxe for %s. Make one from wood and sticks." % Items.display_name(material).to_lower()
		&"copper_ore", &"iron_ore":
			return "%s needs a stone pickaxe or better." % Items.display_name(material)
		&"gold_ore":
			return "Gold ore needs an iron pickaxe."
	return "That's too hard to dig."


func _break(hit: Dictionary, kind: String, material: StringName) -> void:
	player.punch()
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
			if item != &"" and not Game.is_creative():
				# You get the piece itself back, ready to place again.
				world.drop_items({ item: 1 }, Vector3(cell) + Vector3(0.5, 0.5, 0.5), player.global_position, 0.3)
		"ground":
			# One block at a time; it drops itself, like Minecraft.
			# Ore comes out as a whole vein: every touching block of the same ore.
			var cell := _hit_cell(hit, kind)
			var vein := world.ore_vein(cell)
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
				if not Game.is_creative() and material != &"":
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

## Minecraft-style outline around what the crosshair points at, so you can
## see what you'll break or build against. Ours is bolder: thick dark edges
## and the face you're pointing at glows softly (it shows on dark stone), so
## you can always tell where a block will go.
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
var _outline_face: MeshInstance3D


func _show_outline(box: AABB, normal: Vector3) -> void:
	box = box.grow(0.006)
	if not box.size.is_equal_approx(_outline_size):
		_outline_size = box.size
		_outline.mesh = _outline_mesh(box.size)
	_outline.global_position = box.position
	_outline.visible = true
	_outline_face.visible = normal != Vector3.ZERO
	if _outline_face.visible:
		var axis := 0 if normal.x != 0.0 else (1 if normal.y != 0.0 else 2)
		var centre := box.size * 0.5
		centre[axis] = box.size[axis] if normal[axis] > 0.0 else 0.0
		var u := Vector3.RIGHT if axis != 0 else Vector3.BACK
		var v := Vector3.UP if axis != 1 else Vector3.BACK
		var quad := _outline_face.mesh as QuadMesh
		quad.size = Vector2(box.size.dot(u), box.size.dot(v)) - Vector2(0.03, 0.03)
		_outline_face.transform = Transform3D(Basis(u, v, normal.normalized()), centre + normal * 0.003)
		var glow := _outline_face.material_override as StandardMaterial3D
		glow.albedo_color.a = 0.16 + 0.07 * sin(Time.get_ticks_msec() * 0.004)


## Thick dark edges for a box of this size, one bar along each of the 12.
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
		_bar(st, e[0], e[1], 0.03, Color(0.12, 0.08, 0.05, 0.9))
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
	# The face you're pointing at: a soft, gently pulsing glow.
	_outline_face = MeshInstance3D.new()
	_outline_face.mesh = QuadMesh.new()
	var fm := StandardMaterial3D.new()
	fm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fm.albedo_color = Color(1.0, 0.98, 0.9, 0.22)
	fm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fm.cull_mode = BaseMaterial3D.CULL_DISABLED
	_outline_face.material_override = fm
	_outline_face.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.add_child(_outline_face)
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


# ------------------------------------------------------- placing in a line

## Placing the Minecraft way when you keep going. Holding place (LT) puts a
## block every 4 ticks (0.2 s), and only against faces that point the same
## way as the first one, the way Bedrock locks held placing. On top of that,
## the line you started keeps growing from the block you just placed: fly up
## looking down and each new block goes under your feet; walk backwards off an
## edge and the bridge grows behind you. So a fast pillar or bridge never puts
## a block on the side of the last one, or anywhere else.
## Quick taps on the screen chain the same way.
const LINE_MIN_GAP := 0.1     # a held line can grow this fast (fast flying)
const TAP_CHAIN_WINDOW := 0.6 # taps this close together carry on the line
const LINE_AIM_CONE := 0.55   # how far off (radians) you can look from the next cell

var _line := {}   # cell, dir, item, top, time


func _note_placed(cell: Vector3i, dir: Vector3i, item: StringName, top: bool) -> void:
	if _line.is_empty() or _line.get("item") != item:
		_line = { "dir": dir }
	_line["cell"] = cell
	_line["item"] = item
	_line["top"] = top
	_line["time"] = Time.get_ticks_msec() / 1000.0
	_use_timer = USE_REPEAT


func _line_age() -> float:
	return Time.get_ticks_msec() / 1000.0 - float(_line.get("time", -100.0))


## Held place, each frame.
func _held_place(hit: Dictionary) -> void:
	if _line.is_empty():
		# Nothing placed yet (say you started on air): try again at Minecraft's rate.
		if _use_timer <= 0.0:
			_use_timer = USE_REPEAT
			_use(hit)
		return
	if Game.held() != _line["item"]:
		_line = {}
		return
	# The line grows as soon as there's room for the next block.
	if _line_age() >= LINE_MIN_GAP and _extend_line(hit):
		return
	if _use_timer > 0.0:
		return
	_use_timer = USE_REPEAT
	# Otherwise, like Bedrock: only against faces pointing the same way.
	var kind := _kind(hit)
	if kind in ["ground", "build"] and _face(hit) == _line["dir"]:
		_use(hit)


## A tap: carries on a line you're building fast, otherwise a normal tap.
func _tap_place(hit: Dictionary) -> void:
	var chaining: bool = not _line.is_empty() and _line_age() < TAP_CHAIN_WINDOW and Game.held() == _line["item"]
	if chaining:
		var kind := _kind(hit)
		var aimed_same_way: bool = kind in ["ground", "build"] and _face(hit) == _line["dir"] \
				and _place_cell(hit, kind) != _line["cell"]
		# Hitting the side of the block you just put down, or open air, while
		# racing along: the block goes on the end of the line instead.
		if not aimed_same_way and _extend_line(hit):
			return
	elif _line_age() >= TAP_CHAIN_WINDOW:
		_line = {}
	_use(hit)


## Puts the next block on the end of the line, if it's free, in reach and
## roughly where you're looking. Returns true if it did.
func _extend_line(hit: Dictionary) -> bool:
	var last: Vector3i = _line["cell"]
	if not world.is_solid_cell(last) and not world.build.has_piece(last):
		_line = {} # the line was broken
		return false
	var next: Vector3i = last + (_line["dir"] as Vector3i)
	if not _cell_free(next, 1):
		return false
	if _last_ray.is_empty():
		return false
	var eye: Vector3 = _last_ray[3]
	var reach: float = _last_ray[4]
	var centre := Vector3(next) + Vector3(0.5, 0.5, 0.5)
	if eye.distance_to(centre) > reach + 0.5:
		return false
	# Don't jump to the line when you're plainly looking somewhere else.
	var to := (centre - (_last_ray[0] as Vector3)).normalized()
	if not hit.is_empty() and _kind(hit) in ["ground", "build"]:
		var aimed := _hit_cell(hit, _kind(hit))
		if aimed != last and aimed != next and (_last_ray[1] as Vector3).angle_to(to) > LINE_AIM_CONE:
			return false
	elif (_last_ray[1] as Vector3).angle_to(to) > LINE_AIM_CONE * 1.6:
		return false
	var item: StringName = _line["item"]
	var ok := false
	match Game.held_info().get("kind", ""):
		"block":
			ok = _place_block_at(next, item)
		"piece":
			ok = _place_piece_at(next, item, _line["top"])
	if ok:
		_note_placed(next, _line["dir"], item, _line["top"])
	return ok
