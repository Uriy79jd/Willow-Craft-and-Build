extends Node3D
## Wires the pieces together and turns input into actions, the Minecraft way:
## - Use (tap the world, LT, or R): place the held item, or shake a tree
## - Break (press and hold the world, RT, or F): dig, mine, chop or take down
##   a built piece; the ring fills while you hold
## Touch aims where your finger is; a controller aims at the crosshair.

const REACH_SURVIVAL := 5.5
const REACH_CREATIVE := 9.0
const RAY_MASK := 1 | 4 | 8 # ground + trees/rocks + built pieces
const USE_REPEAT := 0.25
const DOUBLE_TAP := 0.3
const TREE_HIT_TIME := 0.5

@onready var world: World = $World
@onready var player: Player = $Player
@onready var camera: CameraRig = $Camera
@onready var hud: Hud = $Hud

var _outline: MeshInstance3D
## What's being broken: { source, screen, key, progress }; empty when nothing is.
var _hold: Dictionary = {}
var _use_timer := 0.0
var _last_jump := -10.0
var _touch_move := Vector2.ZERO


func _ready() -> void:
	var spawn := world.generator.find_spawn()
	world.generate_now(spawn, 1)
	player.global_position = spawn + Vector3.UP * 1.0
	player.camera = camera
	player.world = world
	world.focus = player
	camera.target = player
	camera.world = world
	_outline = _make_outline()
	add_child(_outline)

	hud.touch.move_changed.connect(func(v: Vector2) -> void:
		_touch_move = v
		player.move_input = v
		# Push the stick right to the edge to sprint, like on a phone in Minecraft.
		if v.length() > 0.97 and v.y < -0.7:
			player.sprinting = true)
	hud.touch.looked.connect(camera.look)
	hud.touch.zoomed.connect(camera.zoom)
	hud.touch.tapped.connect(func(pos: Vector2) -> void: _use(_ray_from_screen(_aim_point(pos))))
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
	hud.crouch_pressed.connect(_toggle_crouch)
	hud.view_pressed.connect(camera.toggle_view)
	hud.menu_changed.connect(func(open: bool) -> void:
		if open:
			_end_hold()
			player.move_input = Vector2.ZERO
			player.jump_held = false)
	Game.mode_changed.connect(func(_m: Game.Mode) -> void:
		if not Game.is_creative():
			player.flying = false)
	hud.show_toast("Point the + at a tree and tap to shake it. Hold to dig.")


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
		_toggle_crouch()
	elif event.is_action_pressed("sprint"):
		player.sprinting = true
	elif event.is_action_pressed("toggle_view"):
		camera.toggle_view()
	elif event.is_action_pressed("drop"):
		_drop_held()
	elif event.is_action_pressed("use"):
		_use(_ray_from_center())
		_use_timer = USE_REPEAT * 1.6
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
	if hud.is_blocking():
		_outline.visible = false
		return
	# Controller: hold LT to keep placing, hold RT to keep breaking.
	if Input.is_action_pressed("use"):
		_use_timer -= delta
		if _use_timer <= 0.0:
			_use_timer = USE_REPEAT
			_use(_ray_from_center())
	if Input.is_action_pressed("break"):
		if _hold.get("source") != "pad":
			_hold = { "source": "pad", "key": "", "progress": 0.0 }
	elif _hold.get("source") == "pad":
		_end_hold()
	_update_hold(delta)
	_update_outline()


# ------------------------------------------------------------------ aiming

## A ray from a point on screen, or {} if nothing is within reach.
func _ray_from_screen(screen_pos: Vector2) -> Dictionary:
	var from := camera.project_ray_origin(screen_pos)
	var dir := camera.project_ray_normal(screen_pos)
	var reach := REACH_CREATIVE if Game.is_creative() else REACH_SURVIVAL
	var eye := player.global_position + Vector3.UP * player.eye_height
	var length := reach + from.distance_to(eye)
	var query := PhysicsRayQueryParameters3D.create(from, from + dir * length, RAY_MASK, [player.get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty() or (hit["position"] as Vector3).distance_to(eye) > reach + 0.5:
		return {}
	return hit


## Where a tap or hold aims: the crosshair, or the touched spot.
func _aim_point(touched: Vector2) -> Vector2:
	return get_viewport().get_visible_rect().size * 0.5 if Game.tap_at_crosshair else touched


func _ray_from_center() -> Dictionary:
	return _ray_from_screen(get_viewport().get_visible_rect().size * 0.5)


## What a hit is: "tree", "build", "ground" or "" (rocks and the like).
func _kind(hit: Dictionary) -> String:
	if hit.is_empty():
		return ""
	if not world.tree_from_hit(hit).is_empty():
		return "tree"
	if world.build.is_build_body(hit["collider"]):
		return "build"
	var body := hit["collider"] as Node
	if body != null and body.get_parent() is TerrainChunk and (body as CollisionObject3D).collision_layer & 1:
		return "ground"
	return ""


# --------------------------------------------------------------------- use

func _use(hit: Dictionary) -> void:
	var kind := _kind(hit)
	if kind == "":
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
		"mound":
			_place_soil(hit)
		"axe", "pickaxe":
			hud.show_toast("Hold to use your %s." % String(info["name"]).to_lower())
		"":
			pass
		_:
			if item == &"apples":
				hud.show_toast("Crunchy! Apples will fill you up once hunger arrives.")


func _place_piece(hit: Dictionary, kind: String, item: StringName) -> void:
	var point: Vector3 = hit["position"]
	var normal: Vector3 = hit["normal"]
	var cell: Vector3i
	if kind == "build":
		cell = world.build.cell_from_hit(point, normal) + Vector3i(normal.round())
	else:
		# On the ground, rest the piece's floor on the nearest whole metre.
		var p := point + normal * 0.45
		cell = Vector3i(floori(p.x), roundi(point.y) if normal.y > 0.6 else floori(p.y), floori(p.z))
	if _touches_player(cell, Blocks.height(Items.get_item(item))):
		return
	if not world.build.can_place(cell, item):
		return
	# In survival you place what you've crafted, one at a time.
	if not Game.is_creative() and Game.count(item) <= 0:
		hud.show_toast("Craft some %s first." % Items.display_name(item).to_lower())
		return
	if not world.build.place(cell, item, camera.build_rotation()):
		return
	if not Game.is_creative():
		Game.add_item(item, -1)
	Sound.play(StringName(Sound.family(item) + "_place"), Vector3(cell) + Vector3(0.5, 0.5, 0.5))
	player.punch()


func _place_soil(hit: Dictionary) -> void:
	var center: Vector3 = hit["position"] + (hit["normal"] as Vector3) * 0.55
	if center.distance_to(player.global_position + Vector3.UP * 0.9) < 1.5:
		return
	if not Game.is_creative() and Game.count(&"soil") <= 0:
		hud.show_toast("Dig some soil first.")
		return
	if world.edit_ground(center, 0.95, true) > 0:
		Sound.play(&"soil_place", center)
		if not Game.is_creative():
			Game.add_item(&"soil", -1)
	player.punch()


func _touches_player(cell: Vector3i, height: int) -> bool:
	var feet := player.global_position
	for i in height:
		var box := AABB(Vector3(cell + Vector3i(0, i, 0)), Vector3.ONE)
		if box.intersects(AABB(feet + Vector3(-0.3, 0.05, -0.3), Vector3(0.6, 1.5, 0.6))):
			return true
	return false


# ------------------------------------------------------------------- break

func _end_hold() -> void:
	_hold = {}
	hud.touch.hold_progress = -1.0
	hud.break_progress = -1.0


func _update_hold(delta: float) -> void:
	if _hold.is_empty():
		return
	var hit := _ray_from_screen(_aim_point(_hold["screen"])) if _hold["source"] == "touch" else _ray_from_center()
	var kind := _kind(hit)
	var key := ""
	var needed := -1.0
	var ground_material := &""
	match kind:
		"tree":
			var tree := world.tree_from_hit(hit)
			key = "tree:%s" % tree[0].trees[tree[1]]["key"]
			needed = TREE_HIT_TIME if Game.chops_needed() > 0 else 0.6
		"build":
			var cell := world.build.cell_from_hit(hit["position"], hit["normal"])
			key = "build:%s" % cell
			needed = 0.15 if Game.is_creative() else 0.45
		"ground":
			var inside: Vector3 = hit["position"] - (hit["normal"] as Vector3) * 0.4
			ground_material = world.ground_material(inside)
			key = "ground:%s" % Vector3i(inside.round())
			needed = Game.mine_time(ground_material)
	if key != _hold["key"]:
		_hold["key"] = key
		_hold["progress"] = 0.0
		_hold["warned"] = false
	if needed < 0.0:
		_show_progress(-1.0)
		if kind == "ground" and not _hold.get("warned", false):
			_hold["warned"] = true
			hud.show_toast(_cant_mine_text(ground_material))
		return
	_hold["progress"] += delta / needed
	_show_progress(_hold["progress"])
	if _hold["progress"] >= 1.0:
		_hold["progress"] = 0.0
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
		"build":
			var cell := world.build.cell_from_hit(hit["position"], hit["normal"])
			var item := world.build.remove(cell)
			if item != &"":
				Sound.play(StringName(Sound.family(item) + "_break"), Vector3(cell) + Vector3(0.5, 0.5, 0.5))
			# An open door gives back a door.
			if item != &"":
				item = StringName(Blocks.furniture().get(String(item), {}).get("drops", item))
			if item != &"" and not Game.is_creative():
				# You get the piece itself back, ready to place again.
				world.drop_items({ item: 1 }, Vector3(cell) + Vector3(0.5, 0.5, 0.5), player.global_position, 0.3)
		"ground":
			var inside: Vector3 = hit["position"] - (hit["normal"] as Vector3) * 0.3
			var radius := 1.5 if Game.is_creative() else 1.0
			var changed := world.edit_ground(inside, radius, false)
			if changed > 0:
				var dig: StringName = { &"sand": &"sand_dig", &"soil": &"soil_dig" }.get(material, &"stone_break")
				Sound.play(dig, hit["position"])
			if changed > 0 and not Game.is_creative():
				world.spawn_pickup(material, hit["position"], (hit["normal"] as Vector3) * 2.0 + Vector3.UP)


# -------------------------------------------------------------- movement

func _on_jump_pressed() -> void:
	var now := Time.get_ticks_msec() / 1000.0
	if Game.is_creative() and now - _last_jump < DOUBLE_TAP:
		player.toggle_fly()
		hud.show_toast("Flying" if player.flying else "Walking")
		_last_jump = -10.0
		return
	_last_jump = now
	player.jump()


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
## see what you'll break or build against.
func _update_outline() -> void:
	_outline.visible = false
	if not Controls.has_controller() and not Game.tap_at_crosshair:
		return
	var hit := _ray_from_center()
	var kind := _kind(hit)
	if kind == "build":
		var cell := world.build.cell_from_hit(hit["position"], hit["normal"])
		_outline.global_position = Vector3(cell) + Vector3(0.5, 0.5, 0.5)
		_outline.scale = Vector3.ONE
		_outline.visible = true
	elif kind == "ground":
		_outline.global_position = (hit["position"] as Vector3).round()
		_outline.scale = Vector3.ONE * 0.9
		_outline.visible = true


func _make_outline() -> MeshInstance3D:
	var mesh := ImmediateMesh.new()
	mesh.surface_begin(Mesh.PRIMITIVE_LINES)
	var c := [Vector3(-1, -1, -1), Vector3(1, -1, -1), Vector3(1, -1, 1), Vector3(-1, -1, 1)]
	for i in 4:
		var a: Vector3 = c[i] * 0.505
		var b: Vector3 = c[(i + 1) % 4] * 0.505
		var up := Vector3(0, 1.01, 0)
		mesh.surface_add_vertex(a); mesh.surface_add_vertex(b)
		mesh.surface_add_vertex(a + up); mesh.surface_add_vertex(b + up)
		mesh.surface_add_vertex(a); mesh.surface_add_vertex(a + up)
	mesh.surface_end()
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(0.2, 0.14, 0.1, 0.75)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.visible = false
	return mi
