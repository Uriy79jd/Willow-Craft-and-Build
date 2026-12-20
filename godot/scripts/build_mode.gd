class_name BuildMode
extends Node3D
## Build mode: pick up, slide, turn and resize anything in the house, buy new pieces from the catalog,
## place small things freely on tables, shelves and the sofa, draw walls (curve them by dragging their
## middle, raise them for tall rooms) and flat roofs. Undo and redo every change; the house is saved.

signal selection_changed(entry)
signal mode_changed(active: bool)
signal tool_changed(tool: String)
signal message(text: String)

var SAVE_PATH := "user://house_juniper.json"
const GRID := 0.25
const FINE := 0.05
const TURN_STEP := deg_to_rad(15.0)
const HANDLE_PX := 46.0
const SELECTABLE_EXTRA := ["DECO_rug", "DECO_bedrug"]
const SKIP := ["FURN_fridge_door", "FURN_fridge_apple", "FURN_bed_duvet", "FURN_shelfbook", "FURN_vinyl",
	"FURN_platter", "FURN_tonearm", "FURN_sleeve", "FURN_wateringcan", "FURN_mug", "FURN_chair"]
const TINTS := [Color(1, 1, 1), Color(1.0, 0.86, 0.72), Color(0.78, 0.88, 1.0), Color(1.0, 0.8, 0.84),
	Color(0.82, 0.95, 0.8), Color(0.72, 0.68, 0.66)]

var main: Node
var active := false
var tool := "select"       # select, bulldoze, eyedrop, wall, roof, room, door, window
var wall_style := "plaster"
var snap := true
var advanced := true       # show the resize and lift handles
var catalog := {}          # id -> entry
var categories := []
var lib: Node3D            # the catalog pieces the copies are made from
var movables := []         # every piece you can pick up
var structures := []       # walls and roofs
var selected = null        # a movable Dictionary or a BuiltStructure
var thumbs := {}           # catalog id -> Texture2D

var _undo := []
var _redo := []
var _drag := {}            # what the finger is doing
var _gizmo: Node3D
var _ring: MeshInstance3D
var _box: MeshInstance3D
var _handles := {}         # name -> MeshInstance3D
var _preview: BuiltStructure
var _space: World3D
var _magnet_mark: MeshInstance3D   # the little ring that shows where a wall clicked onto another
var _room_preview := []           # the four walls the room tool draws
var fresh = null                  # a piece just taken from the catalog: a tap on the floor puts it there
var overlap := false              # the selected piece bumps into something

const MAGNET_END := 0.42          # wall ends jump together inside this distance (metres)
const MAGNET_LINE := 0.3          # and onto the face of another wall inside this one


func setup(main_node: Node) -> void:
	main = main_node
	SAVE_PATH = "user://house_%s.json" % Game.current_lot
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/catalog.json"))
	categories = data.categories
	for e in data.items:
		catalog[e.id] = e
	lib = (load("res://assets/catalog.glb") as PackedScene).instantiate()
	lib.visible = false
	add_child(lib)
	_collect_room_pieces()
	_make_gizmo()
	_load()
	if main.empty_lot and not FileAccess.file_exists(SAVE_PATH) and not Game.is_bulldozed(Game.current_lot):
		_seed_shell()


## A cottage you visit for the first time has its four walls standing, ready to furnish or rebuild.
func _seed_shell() -> void:
	var c := [Vector3(-3, 0, -2.5), Vector3(3, 0, -2.5), Vector3(3, 0, 2.5), Vector3(-3, 0, 2.5)]
	for i in 4:
		var s := BuiltStructure.new("wall")
		s.a = c[i]
		s.b = c[(i + 1) % 4]
		s.height = 2.8
		add_child(s)
		structures.append(s)
	_update_footprints()
	_save()


# ------------------------------------------------------------------ pieces
func _collect_room_pieces() -> void:
	var by_item := {}
	for it in main.layout.interactables:
		for mname in it.meshes:
			by_item[String(mname)] = it
	var done := {}
	for n in main.room.get_children():
		var nm := String(n.name)
		if not (n is Node3D) or done.has(nm) or nm in SKIP or not (n as Node3D).visible:
			continue
		if not (nm.begins_with("FURN_") or nm in SELECTABLE_EXTRA):
			continue
		var nodes: Array = [n]
		var it = by_item.get(nm)
		if it != null:
			for mname in it.meshes:
				var o: Node = main.room.find_child(String(mname), true, false)
				if o and o != n:
					nodes.append(o)
		for o in nodes:
			done[String(o.name)] = true
		var foot := nm.replace("FURN_", "").replace("DECO_", "")
		var label: String = it.label if it != null else _pretty(foot)
		var m := _new_movable(nodes, label, "room:" + nm, "rug" if nm.begins_with("DECO_") else "floor")
		m.item = it
		m.foot = foot
		movables.append(m)
	# every little thing that sits on the furniture (cups, books, pillows, lamps) is its own piece
	var info := {}
	for e in main.layout.get("items", []):
		info[String(e.node)] = e
	for n in main.room.get_children():
		var nm := String(n.name)
		if not nm.begins_with("ITEM_") or not (n is Node3D) or not (n as Node3D).visible:
			continue
		var e = info.get(nm)
		var m := _new_movable([n], String(e.label) if e != null else "Decor", "room:" + nm, "surface")
		movables.append(m)
	# a lamp's light goes wherever its lamp goes
	for l in main.lamps:
		var best = null
		var best_v := INF
		for m in movables:
			var box := world_aabb(m).grow(0.06)
			if box.has_point((l as Node3D).global_position) and box.get_volume() < best_v:
				best_v = box.get_volume()
				best = m
		if best != null:
			(best.nodes as Array).append(l)
			(best.base as Array).append((l as Node3D).global_transform)


static func _pretty(s: String) -> String:
	var names := {"nightstand": "Nightstand", "dresser": "Dresser", "coffeetable": "Coffee table", "floorlamp": "Floor lamp",
		"kitchen": "Kitchen", "sideboard": "Record cabinet", "rug": "Wool rug", "bedrug": "Bedroom rug", "bigplant": "Monstera"}
	return names.get(s, s.capitalize())


func _new_movable(nodes: Array, label: String, key: String, place: String) -> Dictionary:
	var box := _nodes_aabb(nodes)
	var base := []
	for n in nodes:
		base.append((n as Node3D).global_transform)
	var pivot := Vector3(box.get_center().x, box.position.y, box.get_center().z)
	return {"nodes": nodes, "base": base, "pivot": pivot, "at": pivot, "yaw": 0.0, "scale": Vector3.ONE, "flip": false,
		"tint": 0, "label": label, "key": key, "place": place, "item": null, "foot": "", "removed": false,
		"bodies": [], "cat": "", "size": box.size}


func _nodes_aabb(nodes: Array) -> AABB:
	var box := AABB()
	var found := false
	for n in nodes:
		if not (n as Node3D).visible and found:
			continue
		for mi in [n] + (n as Node).find_children("*", "MeshInstance3D", true, false):
			if mi is MeshInstance3D and (mi as MeshInstance3D).mesh:
				var bb: AABB = (mi as MeshInstance3D).global_transform * (mi as MeshInstance3D).get_aabb()
				box = bb if not found else box.merge(bb)
				found = true
	return box


func world_aabb(m: Dictionary) -> AABB:
	return _nodes_aabb(m.nodes)


func _xf(m: Dictionary) -> Transform3D:
	var s: Vector3 = m.scale
	if m.flip:
		s.x = -s.x
	var basis := Basis(Vector3.UP, float(m.yaw)) * Basis.from_scale(s)
	return Transform3D(basis, m.at) * Transform3D(Basis(), -(m.pivot as Vector3))


func apply(m: Dictionary) -> void:
	var t := _xf(m)
	for i in m.nodes.size():
		var n := m.nodes[i] as Node3D
		n.global_transform = t * (m.base[i] as Transform3D)
		n.visible = not m.removed
	for bd in m.bodies:
		var pair: Array = bd
		(pair[0] as StaticBody3D).global_transform = (pair[1] as MeshInstance3D).global_transform
		(pair[0] as StaticBody3D).process_mode = Node.PROCESS_MODE_DISABLED if m.removed else Node.PROCESS_MODE_INHERIT
		_set_body_enabled(pair[0], not m.removed)


func _set_body_enabled(bd: StaticBody3D, on: bool) -> void:
	for c in bd.get_children():
		if c is CollisionShape3D:
			(c as CollisionShape3D).disabled = not on


func _state(m: Dictionary) -> Dictionary:
	return {"at": m.at, "yaw": m.yaw, "scale": m.scale, "flip": m.flip, "tint": m.tint, "removed": m.removed}


func _set_state(m: Dictionary, s: Dictionary) -> void:
	for k in s:
		m[k] = s[k]
	apply(m)
	_apply_tint(m)


## Collision copies of a piece, so small things can be set down on it.
func _make_bodies(m: Dictionary) -> void:
	if not m.bodies.is_empty():
		return
	for n in m.nodes:
		for mi in [n] + (n as Node).find_children("*", "MeshInstance3D", true, false):
			if mi is MeshInstance3D and (mi as MeshInstance3D).mesh:
				var bd := StaticBody3D.new()
				var cs := CollisionShape3D.new()
				var sh := ConcavePolygonShape3D.new()
				sh.set_faces((mi as MeshInstance3D).mesh.get_faces())
				sh.backface_collision = true
				cs.shape = sh
				bd.add_child(cs)
				bd.set_meta("movable", m)
				add_child(bd)
				bd.global_transform = (mi as MeshInstance3D).global_transform
				m.bodies.append([bd, mi])
				_set_body_enabled(bd, not m.removed)


# ------------------------------------------------------------------ catalog
func spawn(id: String, at := Vector3.INF, record := true) -> Dictionary:
	var e: Dictionary = catalog[id]
	var src := lib.find_child(String(e.node), true, false) as Node3D
	if src == null:
		return {}
	var n := src.duplicate() as Node3D
	main.room.add_child(n)
	n.global_transform = Transform3D.IDENTITY
	var m := _new_movable([n], String(e.label), "cat:" + id, String(e.place))
	m.pivot = Vector3.ZERO
	m.cat = id
	m.size = Vector3(e.size[0], e.size[1], e.size[2])
	if at == Vector3.INF:
		at = _free_spot_near(main.rig.target, m)
	m.at = at
	movables.append(m)
	_make_bodies(m)
	apply(m)
	if record:
		_push({"type": "add", "m": m})
		Game.add_coins(-int(e.price))
		fresh = m
	_after_change()
	return m


func _free_spot_near(p: Vector3, m: Dictionary) -> Vector3:
	var q := Vector3(p.x, 0, p.z)
	if snap:
		q = _snapped(q, m)
	q.y = _ground_under(q, m)
	return q


func duplicate_piece(m: Dictionary) -> Dictionary:
	var nodes := []
	for n in m.nodes:
		var d := (n as Node3D).duplicate() as Node3D
		main.room.add_child(d)
		d.global_transform = (n as Node3D).global_transform
		nodes.append(d)
	var c := _new_movable(nodes, String(m.label), String(m.key) + ":copy", String(m.place))
	c.cat = m.cat
	c.foot = ""
	# a copy keeps the same pivot and base, then steps aside so you can see it
	c.base = []
	for i in m.nodes.size():
		c.base.append(m.base[i])
	c.pivot = m.pivot
	c.yaw = m.yaw
	c.scale = m.scale
	c.flip = m.flip
	c.tint = m.tint
	var side := Vector3(cos(-float(m.yaw)), 0, sin(-float(m.yaw))) * maxf(0.3, (m.size as Vector3).x * 0.6 + 0.2)
	c.at = (m.at as Vector3) + side
	c.at.y = _ground_under(c.at, c) if c.place == "surface" else (m.at as Vector3).y
	movables.append(c)
	_make_bodies(c)
	apply(c)
	_apply_tint(c)
	_push({"type": "add", "m": c})
	if c.cat != "":
		Game.add_coins(-int(catalog[c.cat].price))
	_after_change()
	return c


func remove_piece(m: Dictionary) -> void:
	var before := _state(m)
	m.removed = true
	apply(m)
	_push({"type": "state", "m": m, "before": before, "after": _state(m)})
	if m.cat != "":
		Game.add_coins(int(catalog[m.cat].price))
	if is_same(selected, m):
		select(null)
	_after_change()


# ------------------------------------------------------------------ selection and tools
func enter(focus = null) -> void:
	if active:
		return
	active = true
	main.juniper.cancel()
	for m in movables:
		_make_bodies(m)
	_speed_before = Game.speed_index
	Game.set_speed(0)
	set_tool("select")
	mode_changed.emit(true)
	if focus != null:
		select(focus)


var _speed_before := 1


func exit() -> void:
	if not active:
		return
	select(null)
	_cancel_preview()
	active = false
	Game.set_speed(_speed_before)
	_save()
	mode_changed.emit(false)


func set_tool(t: String) -> void:
	tool = t
	if t != "select":
		select(null)
	tool_changed.emit(t)


func select(x) -> void:
	if not is_same(x, fresh):
		fresh = null
	selected = x
	overlap = false
	if x is Dictionary:
		_check_overlap(x)
	_update_gizmo()
	selection_changed.emit(x)


func piece_at(screen: Vector2):
	var cam: Camera3D = main.rig.cam
	var from := cam.project_ray_origin(screen)
	var dir := cam.project_ray_normal(screen)
	var hit := _ray(from, dir, [])
	# walls cut away so you can see in don't catch your finger
	var skip := []
	while not hit.is_empty() and hit.collider and hit.collider.get_parent() is BuiltStructure \
			and not (hit.collider.get_parent() as Node3D).visible and skip.size() < 8:
		skip.append((hit.collider as CollisionObject3D).get_rid())
		hit = _ray(from, dir, skip)
	if hit.is_empty():
		return null
	var col = hit.collider
	if col and col.has_meta("movable"):
		return col.get_meta("movable")
	if col and col.get_parent() is BuiltStructure:
		return col.get_parent()
	return null


func _ray(from: Vector3, dir: Vector3, exclude: Array) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(from, from + dir * 200.0)
	q.exclude = exclude
	return get_world_3d().direct_space_state.intersect_ray(q)


## Height of whatever is under p (the floor, a table, a shelf, the sofa seat), ignoring piece m.
func _ground_under(p: Vector3, m) -> float:
	if m is Dictionary and m.place != "surface":
		return 0.0
	var ex := []
	if m is Dictionary:
		for bd in m.bodies:
			ex.append((bd[0] as StaticBody3D).get_rid())
	var hit := _ray(Vector3(p.x, 4.0, p.z), Vector3.DOWN, ex)
	return (hit.position as Vector3).y if not hit.is_empty() else 0.0


func _snapped(p: Vector3, m) -> Vector3:
	var g := FINE if (m is Dictionary and m.place == "surface") else GRID
	return Vector3(snappedf(p.x, g), p.y, snappedf(p.z, g))


# ------------------------------------------------------------------ touch
## A finger went down. Returns true when build mode takes this finger (it won't turn the camera).
func touch_down(pos: Vector2) -> bool:
	if not active:
		return false
	_drag = {}
	var cam: Camera3D = main.rig.cam
	if tool == "door" or tool == "window":
		return false  # a tap does it
	if tool == "room":
		var g := _floor_point(pos)
		if g == Vector3.INF:
			return false
		g = _magnet(g, [], true)
		for i in 4:
			var w := BuiltStructure.new("wall")
			w.style = wall_style
			add_child(w)
			_room_preview.append(w)
		_drag = {"kind": "room", "start": g}
		return true
	if tool == "wall" or tool == "roof":
		var g := _floor_point(pos)
		if g == Vector3.INF:
			return false
		g = (_magnet(g, [], true) if tool == "wall" else _snapped(g, null)) if snap or tool == "wall" else g
		_preview = BuiltStructure.new(tool)
		_preview.style = wall_style
		_preview.a = g
		_preview.b = g + Vector3(0.01, 0, 0.01)
		add_child(_preview)
		_drag = {"kind": "draw", "start": g}
		return true
	if selected != null:
		var h := _handle_at(pos)
		if h != "":
			_begin_handle(h, pos)
			return true
	var p = piece_at(pos)
	if p != null and is_same(p, selected) and selected is Dictionary:
		var hit := _ray(cam.project_ray_origin(pos), cam.project_ray_normal(pos), [])
		var grab: Vector3 = hit.position if not hit.is_empty() else (selected.at as Vector3)
		_drag = {"kind": "move", "offset": (selected.at as Vector3) - Vector3(grab.x, 0, grab.z), "plane": grab.y,
			"before": _state(selected)}
		_start_riders(selected)
		return true
	return false


func touch_drag(pos: Vector2) -> void:
	if _drag.is_empty():
		return
	match String(_drag.kind):
		"draw":
			var g := _floor_point(pos)
			if g == Vector3.INF:
				return
			if _preview.kind == "wall":
				g = _wall_point(_preview.a, g, [])
			elif snap:
				g = _snapped(g, null)
			_preview.b = g
			if _preview.a.distance_to(g) > 0.05:
				_preview.rebuild()
		"room":
			var g := _floor_point(pos)
			if g == Vector3.INF:
				return
			g = _magnet(g, [], true)
			var a: Vector3 = _drag.start
			var c := [a, Vector3(g.x, 0, a.z), g, Vector3(a.x, 0, g.z)]
			var big := absf(g.x - a.x) > 0.4 and absf(g.z - a.z) > 0.4
			for i in 4:
				var w: BuiltStructure = _room_preview[i]
				w.a = c[i]
				w.b = c[(i + 1) % 4]
				w.visible = big
				if big:
					w.rebuild()
		"move":
			var g := _plane_point(pos, float(_drag.plane))
			if g == Vector3.INF:
				return
			var m: Dictionary = selected
			var p: Vector3 = Vector3(g.x, 0, g.z) + (_drag.offset as Vector3)
			if snap:
				p = _snapped(p, m)
			p.y = _ground_under(p, m) if m.place == "surface" else (m.at as Vector3).y
			m.at = p
			if snap and m.place == "floor":
				_flush_to_wall(m)
			apply(m)
			_carry_riders(m)
			_check_overlap(m)
			_update_gizmo()
		"rotate":
			var g := _plane_point(pos, 0.02)
			if g == Vector3.INF:
				return
			var c: Vector3 = _sel_center()
			var ang := atan2(-(g.z - c.z), g.x - c.x)
			var yaw := float(_drag.yaw0) + (ang - float(_drag.ang0))
			if snap:
				yaw = snappedf(yaw, TURN_STEP)
			_set_yaw(yaw)
			if selected is Dictionary:
				_carry_riders(selected)
				_check_overlap(selected)
		"scale":
			var g := _plane_point(pos, 0.02)
			if g == Vector3.INF:
				return
			var c: Vector3 = _sel_center()
			var k := clampf(Vector2(g.x - c.x, g.z - c.z).length() / maxf(0.05, float(_drag.r0)), 0.4, 3.0)
			if snap:
				k = snappedf(k, 0.05)
			var s0: Vector3 = _drag.s0
			if selected is Dictionary:
				match String(_drag.axis):
					"x": selected.scale = Vector3(s0.x * k, s0.y, s0.z)
					"z": selected.scale = Vector3(s0.x, s0.y, s0.z * k)
					_: selected.scale = s0 * k
				apply(selected)
			_update_gizmo()
		"lift":
			var dy := -(pos.y - float(_drag.y0)) * 0.006 * float(main.rig.distance) / 6.0
			if selected is Dictionary:
				var p: Vector3 = _drag.at0
				p.y = maxf(0.0, p.y + dy)
				if snap:
					p.y = snappedf(p.y, FINE)
				selected.at = p
				apply(selected)
				_carry_riders(selected)
			elif selected is BuiltStructure:
				var h := clampf(float(_drag.h0) + dy * 2.0, 1.0, 6.0)
				selected.height = snappedf(h, 0.1) if snap else h
				selected.rebuild()
			_update_gizmo()
		"wall_end", "wall_bend", "roof_corner":
			var g := _floor_point(pos)
			if g == Vector3.INF:
				return
			var s: BuiltStructure = selected
			if String(_drag.kind) == "wall_end":
				var fixed: Vector3 = s.b if String(_drag.which) == "a" else s.a
				g = _wall_point(fixed, g, [s] + (_drag.joined as Array).map(func(j): return j[0]))
			elif snap:
				g = _snapped(g, null)
			match String(_drag.kind):
				"wall_end":
					if String(_drag.which) == "a":
						s.a = g
					else:
						s.b = g
					# walls joined at this corner stay joined, like magnets
					for j in _drag.joined:
						var o: BuiltStructure = j[0]
						if String(j[1]) == "a":
							o.a = g
						else:
							o.b = g
						o.rebuild()
				"wall_bend":
					var d := s.b - s.a
					var n := Vector3(-d.z, 0, d.x).normalized()
					var off := (g - (s.a + s.b) * 0.5).dot(n)
					s.bend = snappedf(off, 0.05) if snap else off
				"roof_corner":
					if String(_drag.which) == "a":
						s.a = g
					else:
						s.b = g
			s.rebuild()
			_update_gizmo()


func touch_up(pos: Vector2) -> void:
	if _drag.is_empty():
		return
	var k := String(_drag.kind)
	_magnet_mark.visible = false
	if k == "room":
		var ok: bool = (_room_preview[0] as BuiltStructure).visible
		var made := []
		var segs := _wall_segments(_room_preview)
		for w in _room_preview:
			if ok and _on_a_wall(w, segs):
				(w as BuiltStructure).queue_free()  # a side that runs along a wall already standing shares it
			elif ok:
				(w as BuiltStructure).rebuild()
				structures.append(w)
				made.append(w)
			else:
				(w as BuiltStructure).queue_free()
		_room_preview = []
		ok = ok and not made.is_empty()
		if ok:
			var cost := 0
			for w in made:
				cost += int((w as BuiltStructure).length() * 20)
			_push({"type": "add_room", "walls": made})
			Game.add_coins(-cost)
			set_tool("select")
			select(made[0])
			_after_change()
		_drag = {}
		return
	if k == "draw":
		if _preview and _preview.a.distance_to(_preview.b) > 0.3:
			var s := _preview
			_preview = null
			s.rebuild()
			structures.append(s)
			_push({"type": "add_struct", "s": s})
			Game.add_coins(-(int(s.a.distance_to(s.b) * 20) if s.kind == "wall" else 60))
			set_tool("select")
			select(s)
			_after_change()
		else:
			_cancel_preview()
	elif selected is Dictionary and _drag.has("before"):
		var after := _state(selected)
		if str(after) != str(_drag.before):
			var entry := {"type": "state", "m": selected, "before": _drag.before, "after": after, "riders": []}
			for r in _drag.get("riders", []):
				(entry.riders as Array).append({"m": r.m, "before": r.state, "after": _state(r.m)})
			_push(entry)
			_after_change()
		_check_overlap(selected)
		_update_gizmo()
	elif selected is BuiltStructure and _drag.has("sbefore"):
		var after := (selected as BuiltStructure).to_dict()
		if str(after) != str(_drag.sbefore):
			var entry := {"type": "struct", "s": selected, "before": _drag.sbefore, "after": after, "joined": []}
			for j in _drag.get("joined", []):
				(entry.joined as Array).append({"s": j[0], "before": j[2], "after": (j[0] as BuiltStructure).to_dict()})
			_push(entry)
			_after_change()
	_drag = {}


## A tap in build mode: select, bulldoze, or copy what was tapped.
func tap(pos: Vector2) -> void:
	var p = piece_at(pos)
	match tool:
		"bulldoze":
			if p is Dictionary:
				remove_piece(p)
			elif p is BuiltStructure:
				_remove_struct(p)
		"eyedrop":
			if p is Dictionary:
				select(duplicate_piece(p))
				set_tool("select")
				select(movables[movables.size() - 1])
		"door", "window":
			_add_opening(pos, tool)
		_:
			if fresh != null and is_same(selected, fresh) and (p == null or (fresh.place == "surface" and not is_same(p, fresh))):
				_place_at(fresh, pos)
				return
			select(p)


func _cancel_preview() -> void:
	if _preview:
		_preview.queue_free()
		_preview = null


func _floor_point(pos: Vector2) -> Vector3:
	return _plane_point(pos, 0.0)


func _plane_point(pos: Vector2, y: float) -> Vector3:
	var cam: Camera3D = main.rig.cam
	var from := cam.project_ray_origin(pos)
	var dir := cam.project_ray_normal(pos)
	if absf(dir.y) < 0.0001:
		return Vector3.INF
	var t := (y - from.y) / dir.y
	if t < 0:
		return Vector3.INF
	return from + dir * t


# ------------------------------------------------------------------ the item bar's buttons
func rotate_selected(step := TURN_STEP * 3.0) -> void:
	if selected is Dictionary:
		var before := _state(selected)
		_drag = {}
		_start_riders(selected)
		_set_yaw(float(selected.yaw) + step)
		_carry_riders(selected)
		var entry := {"type": "state", "m": selected, "before": before, "after": _state(selected), "riders": []}
		for r in _drag.riders:
			(entry.riders as Array).append({"m": r.m, "before": r.state, "after": _state(r.m)})
		_drag = {}
		_push(entry)
		_after_change()


func flip_selected() -> void:
	if selected is Dictionary:
		var before := _state(selected)
		selected.flip = not selected.flip
		apply(selected)
		_push({"type": "state", "m": selected, "before": before, "after": _state(selected)})
		_after_change()
	elif selected is BuiltStructure and selected.kind == "wall":
		var before: Dictionary = selected.to_dict()
		selected.bend = -selected.bend
		selected.style = "brick" if selected.style == "plaster" else "plaster"
		selected.rebuild()
		_push({"type": "struct", "s": selected, "before": before, "after": selected.to_dict()})
		_after_change()


func recolor_selected() -> void:
	if selected is Dictionary:
		var before := _state(selected)
		selected.tint = (int(selected.tint) + 1) % TINTS.size()
		_apply_tint(selected)
		_push({"type": "state", "m": selected, "before": before, "after": _state(selected)})
		_after_change()
	elif selected is BuiltStructure and selected.kind == "wall":
		var before: Dictionary = selected.to_dict()
		selected.style = "brick" if selected.style == "plaster" else "plaster"
		selected.rebuild()
		_push({"type": "struct", "s": selected, "before": before, "after": selected.to_dict()})
		_after_change()


func duplicate_selected() -> void:
	if selected is Dictionary:
		select(duplicate_piece(selected))
	elif selected is BuiltStructure:
		var s := BuiltStructure.from_dict(selected.to_dict())
		var d: Vector3 = (selected.b - selected.a).normalized()
		var n := Vector3(-d.z, 0, d.x) * 0.6
		s.a += n
		s.b += n
		add_child(s)
		structures.append(s)
		_push({"type": "add_struct", "s": s})
		select(s)
		_after_change()


func delete_selected() -> void:
	if selected is Dictionary:
		remove_piece(selected)
	elif selected is BuiltStructure:
		_remove_struct(selected)


func reset_size_selected() -> void:
	if selected is Dictionary:
		var before := _state(selected)
		selected.scale = Vector3.ONE
		apply(selected)
		_push({"type": "state", "m": selected, "before": before, "after": _state(selected)})
		_update_gizmo()
		_after_change()


func _remove_struct(s: BuiltStructure) -> void:
	structures.erase(s)
	remove_child(s)
	_push({"type": "remove_struct", "s": s})
	Game.add_coins(int(s.a.distance_to(s.b) * 20) if s.kind == "wall" else 60)
	if is_same(selected, s):
		select(null)
	_after_change()


func _set_yaw(yaw: float) -> void:
	if selected is Dictionary:
		selected.yaw = yaw
		apply(selected)
		_update_gizmo()


func _apply_tint(m: Dictionary) -> void:
	var c: Color = TINTS[int(m.tint)]
	for n in m.nodes:
		for mi in [n] + (n as Node).find_children("*", "MeshInstance3D", true, false):
			if not (mi is MeshInstance3D) or (mi as MeshInstance3D).mesh == null:
				continue
			var mesh_i := mi as MeshInstance3D
			for i in mesh_i.mesh.get_surface_count():
				if int(m.tint) == 0:
					mesh_i.set_surface_override_material(i, null)
					continue
				var src := mesh_i.mesh.surface_get_material(i)
				if src is StandardMaterial3D:
					var mm := (src as StandardMaterial3D).duplicate() as StandardMaterial3D
					mm.albedo_color = (src as StandardMaterial3D).albedo_color * c
					mesh_i.set_surface_override_material(i, mm)


# ------------------------------------------------------------------ undo
func _push(entry: Dictionary) -> void:
	_undo.append(entry)
	_redo.clear()
	if _undo.size() > 80:
		_undo.pop_front()


func can_undo() -> bool:
	return not _undo.is_empty()


func can_redo() -> bool:
	return not _redo.is_empty()


func undo() -> void:
	if _undo.is_empty():
		return
	var e: Dictionary = _undo.pop_back()
	_revert(e, true)
	_redo.append(e)
	_after_change()


func redo() -> void:
	if _redo.is_empty():
		return
	var e: Dictionary = _redo.pop_back()
	_revert(e, false)
	_undo.append(e)
	_after_change()


func _revert(e: Dictionary, back: bool) -> void:
	match String(e.type):
		"state":
			_set_state(e.m, e.before if back else e.after)
			for r in e.get("riders", []):
				_set_state(r.m, r.before if back else r.after)
			var m: Dictionary = e.m
			if m.cat != "" and str(e.before.removed) != str(e.after.removed):
				var price := int(catalog[m.cat].price)
				Game.add_coins(price if m.removed else -price)
		"add":
			var m: Dictionary = e.m
			m.removed = back
			apply(m)
			if m.cat != "":
				Game.add_coins(int(catalog[m.cat].price) * (1 if back else -1))
			if back and is_same(selected, m):
				select(null)
		"add_struct", "remove_struct":
			var s: BuiltStructure = e.s
			var gone: bool = (String(e.type) == "add_struct") == back
			if gone:
				structures.erase(s)
				if s.get_parent() == self:
					remove_child(s)
				if is_same(selected, s):
					select(null)
			else:
				if s.get_parent() == null:
					add_child(s)
				if not structures.has(s):
					structures.append(s)
		"struct":
			var s: BuiltStructure = e.s
			var d: Dictionary = e.before if back else e.after
			var t := BuiltStructure.from_dict(d)
			s.style = t.style
			s.a = t.a
			s.b = t.b
			s.bend = t.bend
			s.height = t.height
			s.openings = t.openings
			s.rebuild()
			t.free()
			for j in e.get("joined", []):
				var o: BuiltStructure = j.s
				var td := BuiltStructure.from_dict(j.before if back else j.after)
				o.a = td.a
				o.b = td.b
				o.rebuild()
				td.free()
		"add_room":
			for w in e.walls:
				_revert({"type": "add_struct", "s": w}, back)
	_update_gizmo()


# ------------------------------------------------------------------ gizmo
func _make_gizmo() -> void:
	_gizmo = Node3D.new()
	add_child(_gizmo)
	_ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.92
	tm.outer_radius = 1.0
	tm.rings = 48
	_ring.mesh = tm
	_ring.material_override = _flat(Color("3fa66a"))
	_gizmo.add_child(_ring)
	_box = MeshInstance3D.new()
	_box.material_override = _flat(Color(1, 1, 1, 0.9))
	_gizmo.add_child(_box)
	for nm in ["turn", "size", "x", "z", "lift", "a", "b", "bend", "height"]:
		var h := MeshInstance3D.new()
		var col: Color = {"turn": Color("3fa66a"), "size": Color.WHITE, "x": Color("4a8fe0"), "z": Color("4a8fe0"),
			"lift": Color("e0544a"), "a": Color.WHITE, "b": Color.WHITE, "bend": Color("4a8fe0"), "height": Color("e0544a")}[nm]
		if nm in ["x", "z", "lift", "height"]:
			var cm := CylinderMesh.new()
			cm.top_radius = 0.0
			cm.bottom_radius = 0.07
			cm.height = 0.16
			h.mesh = cm
		else:
			var sm := SphereMesh.new()
			sm.radius = 0.065
			sm.height = 0.13
			h.mesh = sm
		h.material_override = _flat(col)
		_gizmo.add_child(h)
		_handles[nm] = h
	_gizmo.visible = false
	_magnet_mark = MeshInstance3D.new()
	var mt := TorusMesh.new()
	mt.inner_radius = 0.13
	mt.outer_radius = 0.19
	_magnet_mark.mesh = mt
	_magnet_mark.material_override = _flat(Color("f2b234"))
	_magnet_mark.visible = false
	add_child(_magnet_mark)


static func _flat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = c
	m.no_depth_test = true
	m.render_priority = 10
	if c.a < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return m


func _sel_center() -> Vector3:
	if selected is Dictionary:
		return selected.at
	if selected is BuiltStructure:
		return (selected.a + selected.b) * 0.5
	return Vector3.ZERO


func _update_gizmo() -> void:
	if is_same(selected, null) or not active:
		_gizmo.visible = false
		return
	_gizmo.visible = true
	for h in _handles.values():
		(h as Node3D).visible = false
	if selected is Dictionary:
		var box := world_aabb(selected)
		var c: Vector3 = selected.at
		var r := maxf(0.25, Vector2(box.size.x, box.size.z).length() * 0.55)
		_ring.visible = true
		_ring.global_transform = Transform3D(Basis.from_scale(Vector3(r, 1, r)), Vector3(c.x, box.position.y + 0.02, c.z))
		_box.visible = true
		_box.mesh = _box_lines(box)
		_box.global_transform = Transform3D.IDENTITY
		(_box.material_override as StandardMaterial3D).albedo_color = Color(0.93, 0.3, 0.25, 1.0) if overlap else Color(1, 1, 1, 0.9)
		var yaw := float(selected.yaw)
		var fx := Vector3(cos(yaw), 0, -sin(yaw))
		var fz := Vector3(sin(yaw), 0, cos(yaw))
		var hx := (selected.size as Vector3).x * 0.5 * absf((selected.scale as Vector3).x)
		var hz := (selected.size as Vector3).z * 0.5 * absf((selected.scale as Vector3).z)
		_place_handle("turn", Vector3(c.x, box.position.y + 0.02, c.z) + fz * r)
		if advanced:
			_place_handle("size", Vector3(box.end.x, box.end.y, box.end.z))
			_place_handle("x", Vector3(c.x, box.position.y + 0.08, c.z) + fx * (hx + 0.14), Vector3.UP.cross(fx).normalized(), true)
			_place_handle("z", Vector3(c.x, box.position.y + 0.08, c.z) + fz * (hz + 0.14), -Vector3.UP.cross(fz).normalized(), true)
			_place_handle("lift", Vector3(c.x, box.end.y + 0.18, c.z))
	elif selected is BuiltStructure:
		var s: BuiltStructure = selected
		_ring.visible = false
		(_box.material_override as StandardMaterial3D).albedo_color = Color(1, 1, 1, 0.9)
		_box.visible = true
		_box.mesh = _box_lines(s.aabb())
		_box.global_transform = Transform3D.IDENTITY
		if s.kind == "wall":
			_place_handle("a", s.a + Vector3(0, 0.05, 0))
			_place_handle("b", s.b + Vector3(0, 0.05, 0))
			_place_handle("bend", s.mid_point() + Vector3(0, 0.05, 0))
			_place_handle("height", s.mid_point() + Vector3(0, s.height + 0.2, 0))
		else:
			_place_handle("a", Vector3(s.a.x, s.height + 0.25, s.a.z))
			_place_handle("b", Vector3(s.b.x, s.height + 0.25, s.b.z))
			_place_handle("height", (s.a + s.b) * 0.5 + Vector3(0, s.height + 0.45, 0))


func _place_handle(nm: String, p: Vector3, axis := Vector3.UP, lying := false) -> void:
	var h: MeshInstance3D = _handles[nm]
	h.visible = true
	var basis := Basis()
	if lying:
		basis = Basis(axis, PI * 0.5)
	h.global_transform = Transform3D(basis, p)


func _box_lines(box: AABB) -> ImmediateMesh:
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINES)
	var lo := box.position
	var hi := box.end
	var c := [Vector3(lo.x, lo.y, lo.z), Vector3(hi.x, lo.y, lo.z), Vector3(hi.x, lo.y, hi.z), Vector3(lo.x, lo.y, hi.z),
		Vector3(lo.x, hi.y, lo.z), Vector3(hi.x, hi.y, lo.z), Vector3(hi.x, hi.y, hi.z), Vector3(lo.x, hi.y, hi.z)]
	for e in [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]]:
		im.surface_add_vertex(c[e[0]])
		im.surface_add_vertex(c[e[1]])
	im.surface_end()
	return im


func _handle_at(pos: Vector2) -> String:
	var cam: Camera3D = main.rig.cam
	var best := ""
	var best_d := HANDLE_PX
	for nm in _handles:
		var h: MeshInstance3D = _handles[nm]
		if not h.visible or cam.is_position_behind(h.global_position):
			continue
		var d := cam.unproject_position(h.global_position).distance_to(pos)
		if d < best_d:
			best_d = d
			best = nm
	if best == "" and selected is Dictionary and _ring.visible:
		# anywhere on the ring turns it
		var g := _plane_point(pos, _ring.global_position.y)
		if g != Vector3.INF:
			var r := _ring.global_transform.basis.get_scale().x
			var dd := Vector2(g.x - _ring.global_position.x, g.z - _ring.global_position.z).length()
			if absf(dd - r) < maxf(0.08, r * 0.14):
				best = "turn"
	return best


func _begin_handle(h: String, pos: Vector2) -> void:
	if selected is Dictionary:
		var c: Vector3 = _sel_center()
		match h:
			"turn":
				var g := _plane_point(pos, 0.02)
				_drag = {"kind": "rotate", "yaw0": selected.yaw, "ang0": atan2(-(g.z - c.z), g.x - c.x), "before": _state(selected)}
			"size", "x", "z":
				var g := _plane_point(pos, 0.02)
				_drag = {"kind": "scale", "axis": h, "s0": selected.scale, "r0": Vector2(g.x - c.x, g.z - c.z).length(),
					"before": _state(selected)}
			"lift":
				_drag = {"kind": "lift", "y0": pos.y, "at0": selected.at, "before": _state(selected)}
		_start_riders(selected)
	elif selected is BuiltStructure:
		var s: BuiltStructure = selected
		var before := s.to_dict()
		match h:
			"a", "b":
				_drag = {"kind": "wall_end" if s.kind == "wall" else "roof_corner", "which": h, "sbefore": before, "joined": []}
				if s.kind == "wall":
					var end: Vector3 = s.a if h == "a" else s.b
					for o in structures:
						if o == s or o.kind != "wall":
							continue
						if o.a.distance_to(end) < 0.03:
							(_drag.joined as Array).append([o, "a", o.to_dict()])
						elif o.b.distance_to(end) < 0.03:
							(_drag.joined as Array).append([o, "b", o.to_dict()])
			"bend":
				_drag = {"kind": "wall_bend", "sbefore": before}
			"height":
				_drag = {"kind": "lift", "y0": pos.y, "h0": s.height, "sbefore": before}


# ------------------------------------------------------------------ after every change
func _after_change() -> void:
	_update_footprints()
	_save()


## Juniper's walking grid and the tap targets follow the furniture.
func _update_footprints() -> void:
	var fps := []
	var moved_feet := {}
	for m in movables:
		if m.place == "rug" or m.place == "surface":
			continue
		if m.foot != "":
			moved_feet[m.foot] = true
		if m.removed:
			continue
		var box := world_aabb(m)
		fps.append({"name": m.foot if m.foot != "" else String(m.key), "min": [box.position.x, box.position.z], "max": [box.end.x, box.end.z]})
	for fp in main.layout.footprints:
		if not moved_feet.has(String(fp.name)) and not String(fp.name).begins_with("cat:") and not String(fp.name).begins_with("room:") and not String(fp.name).begins_with("wall"):
			fps.append(fp)
	for s in structures:
		var i := 0
		for f in s.footprints():
			fps.append({"name": "wall%d" % i, "min": [f[0], f[1]], "max": [f[2], f[3]]})
			i += 1
	main.layout.footprints = fps
	main.rebuild_nav()
	main.refresh_picks(self)


# ------------------------------------------------------------------ save and load
func _save() -> void:
	var data := {"room": {}, "placed": [], "structures": []}
	for m in movables:
		var st := {"at": [m.at.x, m.at.y, m.at.z], "yaw": m.yaw, "scale": [m.scale.x, m.scale.y, m.scale.z], "flip": m.flip,
			"tint": m.tint, "removed": m.removed}
		var key := String(m.key)
		if key.begins_with("room:") and not key.ends_with(":copy"):
			data.room[key] = st
		elif not m.removed:
			st["key"] = key
			st["cat"] = m.cat
			data.placed.append(st)
	for s in structures:
		data.structures.append(s.to_dict())
	var f := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(data))


func _load() -> void:
	if not FileAccess.file_exists(SAVE_PATH):
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(SAVE_PATH))
	if typeof(data) != TYPE_DICTIONARY:
		return
	for m in movables:
		var st = data.get("room", {}).get(String(m.key))
		if st != null:
			_set_state(m, _parse_state(st))
	for st in data.get("placed", []):
		var key := String(st.key)
		var m := {}
		if String(st.get("cat", "")) != "" and catalog.has(String(st.cat)):
			m = spawn(String(st.cat), Vector3.ZERO, false)
		elif key.begins_with("room:"):
			var src_key := key.trim_suffix(":copy")
			while src_key.ends_with(":copy"):
				src_key = src_key.trim_suffix(":copy")
			for o in movables:
				if String(o.key) == src_key:
					var was = selected
					m = duplicate_piece(o)
					_undo.clear()
					selected = was
					break
		if not m.is_empty():
			_set_state(m, _parse_state(st))
	for d in data.get("structures", []):
		var s := BuiltStructure.from_dict(d)
		add_child(s)
		structures.append(s)
	_undo.clear()
	_redo.clear()
	_update_footprints()


static func _parse_state(st: Dictionary) -> Dictionary:
	return {"at": Vector3(st.at[0], st.at[1], st.at[2]), "yaw": float(st.yaw),
		"scale": Vector3(st.scale[0], st.scale[1], st.scale[2]), "flip": bool(st.flip), "tint": int(st.tint),
		"removed": bool(st.removed)}


# ------------------------------------------------------------------ thumbnails
## Draws a picture of every catalog piece, a few per frame, for the catalog tiles.
func make_thumbs() -> void:
	if not thumbs.is_empty():
		return
	var vp := SubViewport.new()
	vp.size = Vector2i(160, 160)
	vp.transparent_bg = true
	vp.own_world_3d = true
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	var stage := Node3D.new()
	vp.add_child(stage)
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("f3dcc2")
	env.ambient_light_energy = 0.8
	we.environment = env
	stage.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_energy = 1.6
	sun.light_color = Color(1.0, 0.9, 0.78)
	stage.add_child(sun)
	sun.look_at_from_position(Vector3(3, 4, 2), Vector3.ZERO, Vector3.UP)
	var cam := Camera3D.new()
	cam.fov = 30.0
	stage.add_child(cam)
	cam.current = true
	for id in catalog:
		var e: Dictionary = catalog[id]
		var src := lib.find_child(String(e.node), true, false) as Node3D
		if src == null:
			continue
		var n := src.duplicate() as Node3D
		n.visible = true
		stage.add_child(n)
		n.transform = Transform3D.IDENTITY
		var sz := Vector3(e.size[0], e.size[1], e.size[2])
		var r := maxf(0.08, sz.length() * 0.5)
		var c := Vector3(0, sz.y * 0.5, 0)
		var dist := r / tan(deg_to_rad(15.0)) * 1.05
		cam.look_at_from_position(c + Vector3(0.75, 0.55, 1.0).normalized() * dist, c, Vector3.UP)
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		thumbs[id] = ImageTexture.create_from_image(vp.get_texture().get_image())
		n.queue_free()
	vp.queue_free()


# ------------------------------------------------------------------ magnet walls
var _caught := false


## The straight runs of every wall in the house: [start, end, half thickness].
func _wall_segments(exclude: Array) -> Array:
	var segs := []
	for s in structures:
		if s.kind != "wall" or exclude.has(s) or s == _preview or _room_preview.has(s):
			continue
		var pts: PackedVector3Array = s.path()
		for i in pts.size() - 1:
			segs.append([pts[i], pts[i + 1], BuiltStructure.THICK * 0.5])
	if not main.empty_lot:
		var r: Dictionary = main.layout.room
		var lo := Vector3(r.min[0], 0, r.min[1])
		var hi := Vector3(r.max[0], 0, r.max[1])
		var c := [lo, Vector3(hi.x, 0, lo.z), hi, Vector3(lo.x, 0, hi.z)]
		for i in 4:
			segs.append([c[i], c[(i + 1) % 4], 0.0])
	return segs


## Pulls a point onto a nearby wall end (strongest) or onto the face of a nearby wall,
## like a magnet; otherwise onto the grid. Shows the gold ring where it clicked.
func _magnet(g: Vector3, exclude: Array, show := false) -> Vector3:
	g.y = 0.0
	_caught = false
	var best := Vector3.INF
	var best_d := MAGNET_END
	var segs := _wall_segments(exclude)
	for sg in segs:
		for e in [sg[0], sg[1]]:
			var d := Vector2(g.x - e.x, g.z - e.z).length()
			if d < best_d:
				best_d = d
				best = Vector3(e.x, 0, e.z)
	if best == Vector3.INF:
		best_d = MAGNET_LINE
		for sg in segs:
			var a: Vector3 = sg[0]
			var b: Vector3 = sg[1]
			var ab := b - a
			var L := ab.length()
			if L < 0.01:
				continue
			var t := clampf((g - a).dot(ab) / (L * L), 0.0, 1.0)
			if snap:
				t = clampf(snappedf(t * L, FINE * 2.0) / L, 0.0, 1.0)
			var q := a + ab * t
			var d := Vector2(g.x - q.x, g.z - q.z).length()
			if d < best_d:
				best_d = d
				best = q
	if best != Vector3.INF:
		_caught = true
		if show:
			_magnet_mark.visible = true
			_magnet_mark.global_position = best + Vector3(0, 0.03, 0)
		return best
	if show:
		_magnet_mark.visible = false
	return _snapped(g, null) if snap else g


## Where the free end of a wall goes: onto a magnet if one is near, or squared up to 15° steps.
func _wall_point(fixed: Vector3, g: Vector3, exclude: Array) -> Vector3:
	var m := _magnet(g, exclude, true)
	if _caught or not snap:
		return m
	var d := g - fixed
	d.y = 0.0
	if d.length() < 0.05:
		return m
	var ang := snappedf(atan2(d.z, d.x), TURN_STEP)
	var L := maxf(GRID, snappedf(d.length(), GRID))
	return fixed + Vector3(cos(ang), 0, sin(ang)) * L


# ------------------------------------------------------------------ things ride along on furniture
func _frame(m: Dictionary) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, float(m.yaw)), m.at)


## Remembers the cups, books and pillows sitting on piece m, so they move with it.
func _start_riders(m: Dictionary) -> void:
	var riders := []
	var box := world_aabb(m)
	for o in movables:
		if is_same(o, m) or o.removed or o.place != "surface":
			continue
		var ob := world_aabb(o)
		var c := ob.get_center()
		if c.x < box.position.x or c.x > box.end.x or c.z < box.position.z or c.z > box.end.z:
			continue
		if ob.position.y < box.position.y + 0.04 or ob.position.y > box.end.y + 0.05:
			continue
		riders.append({"m": o, "state": _state(o)})
	_drag["riders"] = riders
	_drag["frame0"] = _frame(m)


func _carry_riders(m: Dictionary) -> void:
	if not _drag.has("frame0"):
		return
	var f0: Transform3D = _drag.frame0
	var dt := _frame(m) * f0.affine_inverse()
	var dyaw := float(m.yaw) - f0.basis.get_euler().y
	for r in _drag.riders:
		var o: Dictionary = r.m
		var st: Dictionary = r.state
		o.at = dt * (st.at as Vector3)
		o.yaw = float(st.yaw) + dyaw
		apply(o)


# ------------------------------------------------------------------ furniture against walls, bumps
## Slides a piece flat against a wall it comes near and squares it up to the wall.
func _flush_to_wall(m: Dictionary) -> void:
	var best = null
	var best_gap := 0.28
	var box := world_aabb(m)
	for sg in _wall_segments([]):
		var a: Vector3 = sg[0]
		var b: Vector3 = sg[1]
		var d := b - a
		var L := d.length()
		if L < 0.3:
			continue
		var dir := d / L
		var c := Vector3(box.get_center().x, 0, box.get_center().z)
		var t := (c - a).dot(dir)
		if t < -0.1 or t > L + 0.1:
			continue
		var n := Vector3(-dir.z, 0, dir.x)
		var dist := (c - a).dot(n)
		var ext := absf(n.x) * box.size.x * 0.5 + absf(n.z) * box.size.z * 0.5
		var gap := absf(dist) - ext - float(sg[2])
		if gap < best_gap and gap > -ext:
			best_gap = gap
			best = [dir, n, signf(dist) if absf(dist) > 0.001 else 1.0, a, float(sg[2])]
	if best == null:
		return
	var dir: Vector3 = best[0]
	var wall_yaw := atan2(-dir.z, dir.x)
	var diff := wrapf(float(m.yaw) - wall_yaw, -PI * 0.25, PI * 0.25)
	if absf(diff) < deg_to_rad(20.0) and absf(diff) > 0.0001:
		m.yaw = float(m.yaw) - diff
		apply(m)
	box = world_aabb(m)
	var n: Vector3 = best[1]
	var side: float = best[2]
	var c := Vector3(box.get_center().x, 0, box.get_center().z)
	var ext := absf(n.x) * box.size.x * 0.5 + absf(n.z) * box.size.z * 0.5
	var dist := (c - (best[3] as Vector3)).dot(n)
	var gap := absf(dist) - ext - float(best[4])
	m.at = (m.at as Vector3) - n * side * (gap - 0.01)


## True when the piece pushes into another piece of furniture or a wall: the box turns red.
func _check_overlap(m: Dictionary) -> void:
	overlap = false
	if m.place != "floor":
		return
	var box := world_aabb(m).grow(-0.04)
	box.position.y = 0.0
	box.size.y = 2.0
	for o in movables:
		if is_same(o, m) or o.removed or o.place != "floor":
			continue
		var ob := world_aabb(o).grow(-0.04)
		ob.position.y = 0.0
		ob.size.y = 2.0
		if box.intersects(ob):
			overlap = true
			return
	for s in structures:
		for f in s.footprints():
			var fb := AABB(Vector3(f[0] + 0.04, 0, f[1] + 0.04), Vector3(f[2] - f[0] - 0.08, 2.0, f[3] - f[1] - 0.08))
			if box.intersects(fb):
				overlap = true
				return
	if not main.empty_lot:
		var r: Dictionary = main.layout.room
		if box.position.x < r.min[0] or box.position.z < r.min[1] or box.end.x > r.max[0] or box.end.z > r.max[1]:
			overlap = true


# ------------------------------------------------------------------ doors and windows, tap to place
## Cuts a door or a window into the wall you tapped; tapping one that is there takes it out.
func _add_opening(pos: Vector2, kind: String) -> void:
	var p = piece_at(pos)
	if not (p is BuiltStructure) or p.kind != "wall":
		message.emit("Tap a wall you built to add a %s" % kind)
		return
	var cam: Camera3D = main.rig.cam
	var skip := []
	for o in structures:
		if not o.visible and o.body:
			skip.append(o.body.get_rid())
	var hit := _ray(cam.project_ray_origin(pos), cam.project_ray_normal(pos), skip)
	if hit.is_empty():
		return
	var s: BuiltStructure = p
	var before := s.to_dict()
	var at := s.along(hit.position)
	for o in s.openings:
		if absf(at - float(o.at)) < float(o.width) * 0.5:
			s.openings.erase(o)
			s.rebuild()
			_push({"type": "struct", "s": s, "before": before, "after": s.to_dict()})
			Game.add_coins(40)
			_after_change()
			return
	var w := 0.92 if kind == "door" else 1.1
	var h := minf(2.1 if kind == "door" else 1.25, s.height - 0.25)
	var sill := 0.0 if kind == "door" else 0.85
	var L := s.length()
	if L < w + 0.3:
		message.emit("That wall is too short for a %s" % kind)
		return
	at = clampf(snappedf(at, FINE) if snap else at, w * 0.5 + 0.12, L - w * 0.5 - 0.12)
	for o in s.openings:
		if absf(at - float(o.at)) < (w + float(o.width)) * 0.5 + 0.1:
			message.emit("There's no room there")
			return
	s.openings.append({"kind": kind, "at": at, "width": w, "height": h, "sill": sill})
	s.rebuild()
	_push({"type": "struct", "s": s, "before": before, "after": s.to_dict()})
	Game.add_coins(-(90 if kind == "door" else 70))
	_after_change()


## Puts a piece you just bought where you tapped: on the floor, or on a table, shelf or the sofa.
func _place_at(m: Dictionary, pos: Vector2) -> void:
	var cam: Camera3D = main.rig.cam
	var g := Vector3.INF
	if m.place == "surface":
		var ex := []
		for bd in m.bodies:
			ex.append((bd[0] as StaticBody3D).get_rid())
		var hit := _ray(cam.project_ray_origin(pos), cam.project_ray_normal(pos), ex)
		g = hit.position if not hit.is_empty() else _floor_point(pos)
	else:
		g = _floor_point(pos)
	if g == Vector3.INF:
		return
	var before := _state(m)
	var p := Vector3(g.x, 0, g.z)
	if snap:
		p = _snapped(p, m)
	p.y = _ground_under(p, m) if m.place == "surface" else (m.at as Vector3).y
	m.at = p
	if snap and m.place == "floor":
		_flush_to_wall(m)
	apply(m)
	_push({"type": "state", "m": m, "before": before, "after": _state(m)})
	_check_overlap(m)
	_update_gizmo()
	_after_change()


## True when both ends of wall w lie along one of the walls in segs.
func _on_a_wall(w: BuiltStructure, segs: Array) -> bool:
	for sg in segs:
		var a: Vector3 = sg[0]
		var b: Vector3 = sg[1]
		var ab := b - a
		var L2 := ab.length_squared()
		if L2 < 0.0001:
			continue
		var ok := true
		for p in [w.a, w.b]:
			var t := clampf((p - a).dot(ab) / L2, 0.0, 1.0)
			if (a + ab * t).distance_to(p) > 0.05:
				ok = false
		if ok:
			return true
	return false
