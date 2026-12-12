class_name FurnitureBuilder
extends RefCounted
## Our own furniture and window models, built piece by piece with ModelKit:
## shaker-style cabinet doors with brass pulls, a butcher-block worktop, a
## rounded retro stove and fridge, and the crafting table. Each model fits one
## grid cell (the fridge is two tall) and faces -Z, like every building piece.

const CABINET := "paint:#a7b99d"      # soft sage
const CARCASS := "paint:#98ab8f"
const KICK := "paint:#5d6a58"
const WORKTOP := "butcher"
const BRASS := "brass"
const CHROME := "chrome"
const ENAMEL := "enamel:#f1e9d8"      # warm cream
const ENAMEL_DARK := "enamel:#2f3033"
const FRIDGE := "enamel:#cfe4d8"      # pale mint
const IRON := "iron"
const BLACK_GLASS := "black_glass"
const WOOD := "work_wood"
const WOOD_LIGHT := "work_wood_light"
const WOOD_DARK := "work_wood_dark"
const STEEL := "steel"

## Carcass front face (doors sit just in front of it).
const FRONT := -0.37


static func build(kit: ModelKit, id: String) -> bool:
	match id:
		"countertop":
			_countertop(kit)
		"drawers":
			_drawers(kit)
		"stove":
			_stove(kit)
		"fridge":
			_fridge(kit)
		"crafting_table":
			_crafting_table(kit)
		_:
			return false
	return true


# ------------------------------------------------------------- cabinets

static func _cabinet_body(k: ModelKit) -> void:
	k.box(KICK, Vector3(0.9, 0.09, 0.78), Vector3(0, 0.045, 0.07), 0.006)
	k.box(CARCASS, Vector3(0.96, 0.78, 0.84), Vector3(0, 0.48, 0.05), 0.01)
	# Worktop with a little overhang at the front.
	k.box(WORKTOP, Vector3(1.0, 0.05, 0.97), Vector3(0, 0.895, -0.005), 0.012)


## A shaker door or drawer front: a raised frame round a recessed panel.
static func _shaker(k: ModelKit, key: String, w: float, h: float, center: Vector2) -> void:
	var t := 0.026
	var z := FRONT - t * 0.5
	var fw := minf(0.065, minf(w, h) * 0.22)
	k.box(key, Vector3(w, fw, t), Vector3(center.x, center.y + h * 0.5 - fw * 0.5, z), 0.006)
	k.box(key, Vector3(w, fw, t), Vector3(center.x, center.y - h * 0.5 + fw * 0.5, z), 0.006)
	k.box(key, Vector3(fw, h - fw * 2.0 + 0.004, t), Vector3(center.x - w * 0.5 + fw * 0.5, center.y, z), 0.006)
	k.box(key, Vector3(fw, h - fw * 2.0 + 0.004, t), Vector3(center.x + w * 0.5 - fw * 0.5, center.y, z), 0.006)
	k.box(key, Vector3(w - fw * 2.0 + 0.01, h - fw * 2.0 + 0.01, 0.012), Vector3(center.x, center.y, FRONT - 0.006), 0.004)


## A bar pull on two little posts. Front surface z, centre and length.
static func _pull(k: ModelKit, key: String, at: Vector3, length: float, vertical: bool, stand := 0.03, radius := 0.0085) -> void:
	var along := Vector3.UP if vertical else Vector3.RIGHT
	var half := along * (length * 0.5 - radius * 1.5)
	for s: float in [-1.0, 1.0]:
		var base := at + half * s
		k.lathe(key, base, base + Vector3(0, 0, -stand), PackedVector2Array([
			Vector2(0.0, 0.0), Vector2(radius * 1.25, 0.0), Vector2(radius * 1.1, 0.004),
			Vector2(radius * 0.75, stand * 0.5), Vector2(radius * 0.8, stand)]), 12)
	var bar_mid := at + Vector3(0, 0, -stand)
	k.rod(key, bar_mid - along * length * 0.5, bar_mid + along * length * 0.5, radius, 14)


## A round knob, like on a stove or a cupboard.
static func _knob(k: ModelKit, key: String, at: Vector3, radius: float, depth: float) -> void:
	k.lathe(key, at, at + Vector3(0, 0, -depth), PackedVector2Array([
		Vector2(0.0, 0.0), Vector2(radius * 1.1, 0.0), Vector2(radius * 1.15, depth * 0.12),
		Vector2(radius * 0.9, depth * 0.3), Vector2(radius * 0.85, depth * 0.75),
		Vector2(radius * 0.8, depth * 0.95), Vector2(radius * 0.6, depth), Vector2(0.0, depth)]), 20)


static func _countertop(k: ModelKit) -> void:
	_cabinet_body(k)
	# One drawer across the top, two doors underneath.
	_shaker(k, CABINET, 0.94, 0.16, Vector2(0, 0.77))
	_pull(k, BRASS, Vector3(0, 0.77, FRONT - 0.026), 0.2, false)
	for s: float in [-1.0, 1.0]:
		_shaker(k, CABINET, 0.464, 0.555, Vector2(s * 0.238, 0.4075))
		_pull(k, BRASS, Vector3(s * 0.05, 0.57, FRONT - 0.026), 0.13, true)


static func _drawers(k: ModelKit) -> void:
	_cabinet_body(k)
	var heights := [0.26, 0.23, 0.2]
	var y := 0.125
	for h: float in heights:
		_shaker(k, CABINET, 0.94, h, Vector2(0, y + h * 0.5))
		_pull(k, BRASS, Vector3(0, y + h * 0.5 + h * 0.12, FRONT - 0.026), 0.22, false)
		y += h + 0.012


# ---------------------------------------------------------------- stove

static func _stove(k: ModelKit) -> void:
	k.box(ENAMEL_DARK, Vector3(0.88, 0.07, 0.76), Vector3(0, 0.035, 0.06), 0.008)
	k.box(ENAMEL, Vector3(0.96, 0.82, 0.84), Vector3(0, 0.48, 0.05), 0.035)
	# Cooktop and back panel.
	k.box(ENAMEL_DARK, Vector3(0.92, 0.02, 0.76), Vector3(0, 0.89, 0.02), 0.008)
	k.box(ENAMEL, Vector3(0.96, 0.2, 0.09), Vector3(0, 0.99, 0.425), 0.035)
	k.box(CHROME, Vector3(0.9, 0.012, 0.03), Vector3(0, 1.093, 0.43), 0.005)
	# A little clock face in the back panel.
	k.lathe(CHROME, Vector3(0, 1.0, 0.38), Vector3(0, 1.0, 0.37), PackedVector2Array([
		Vector2(0, 0), Vector2(0.05, 0), Vector2(0.052, 0.005), Vector2(0.045, 0.01), Vector2(0, 0.01)]), 24)
	k.lathe(ENAMEL, Vector3(0, 1.0, 0.371), Vector3(0, 1.0, 0.366), PackedVector2Array([
		Vector2(0, 0), Vector2(0.04, 0), Vector2(0.04, 0.005), Vector2(0, 0.005)]), 24)
	# Four burners: cast iron grates over a cap and a steel ring.
	for bx: float in [-0.22, 0.22]:
		for bz: float in [-0.17, 0.19]:
			var c := Vector3(bx, 0.9, bz)
			k.ring(STEEL, c + Vector3(0, 0.006, 0), Vector3.UP, 0.055, 0.009, 24, 8)
			k.lathe(IRON, c, c + Vector3(0, 0.03, 0), PackedVector2Array([
				Vector2(0, 0), Vector2(0.048, 0), Vector2(0.046, 0.018), Vector2(0.036, 0.028), Vector2(0, 0.03)]), 20)
			k.ring(IRON, c + Vector3(0, 0.045, 0), Vector3.UP, 0.105, 0.008, 28, 8)
			for a in 4:
				var dir := Vector3.RIGHT.rotated(Vector3.UP, PI * 0.25 + a * PI * 0.5)
				k.rod(IRON, c + dir * 0.04 + Vector3(0, 0.045, 0), c + dir * 0.125 + Vector3(0, 0.045, 0), 0.008, 8)
	# Knob strip above the oven door.
	k.box(ENAMEL_DARK, Vector3(0.88, 0.1, 0.012), Vector3(0, 0.805, FRONT - 0.016), 0.005)
	for x: float in [-0.33, -0.11, 0.11, 0.33]:
		_knob(k, ENAMEL, Vector3(x, 0.805, FRONT - 0.022), 0.03, 0.035)
		k.box(CHROME, Vector3(0.006, 0.025, 0.006), Vector3(x, 0.82, FRONT - 0.058), 0.002)
	# Oven door with a window and a long chrome handle.
	k.box(ENAMEL, Vector3(0.86, 0.5, 0.045), Vector3(0, 0.455, FRONT - 0.03), 0.025)
	k.box(BLACK_GLASS, Vector3(0.58, 0.22, 0.012), Vector3(0, 0.45, FRONT - 0.054), 0.01)
	k.box(CHROME, Vector3(0.62, 0.016, 0.01), Vector3(0, 0.568, FRONT - 0.055), 0.004)
	k.box(CHROME, Vector3(0.62, 0.016, 0.01), Vector3(0, 0.332, FRONT - 0.055), 0.004)
	k.box(CHROME, Vector3(0.016, 0.25, 0.01), Vector3(-0.302, 0.45, FRONT - 0.055), 0.004)
	k.box(CHROME, Vector3(0.016, 0.25, 0.01), Vector3(0.302, 0.45, FRONT - 0.055), 0.004)
	_pull(k, CHROME, Vector3(0, 0.655, FRONT - 0.052), 0.72, false, 0.04, 0.012)
	# Warming drawer.
	k.box(ENAMEL, Vector3(0.86, 0.1, 0.035), Vector3(0, 0.135, FRONT - 0.025), 0.02)
	_pull(k, CHROME, Vector3(0, 0.135, FRONT - 0.043), 0.24, false, 0.02, 0.008)


# --------------------------------------------------------------- fridge

static func _fridge(k: ModelKit) -> void:
	k.box(ENAMEL_DARK, Vector3(0.8, 0.06, 0.7), Vector3(0, 0.03, 0.08), 0.008)
	k.box(FRIDGE, Vector3(0.94, 1.86, 0.8), Vector3(0, 0.99, 0.07), 0.09)
	var z := FRONT + 0.0 - 0.03
	# Freezer door on top, big door below, with a clear gap between them.
	k.box(FRIDGE, Vector3(0.9, 0.5, 0.06), Vector3(0, 1.64, z), 0.07)
	k.box(FRIDGE, Vector3(0.9, 1.27, 0.06), Vector3(0, 0.72, z), 0.07)
	_pull(k, CHROME, Vector3(0.34, 1.55, z - 0.03), 0.24, true, 0.045, 0.013)
	_pull(k, CHROME, Vector3(0.34, 1.1, z - 0.03), 0.42, true, 0.045, 0.013)
	# Chrome hinge caps and a little badge plate.
	for y: float in [1.86, 1.36, 0.1]:
		k.box(CHROME, Vector3(0.06, 0.03, 0.05), Vector3(-0.41, y, z - 0.005), 0.012)
	k.box(CHROME, Vector3(0.16, 0.035, 0.008), Vector3(0, 1.36 + 0.33, z - 0.032), 0.012)
	k.box(CHROME, Vector3(0.92, 0.018, 0.05), Vector3(0, 0.07, z + 0.01), 0.008)


# ------------------------------------------------------- crafting table

static func _crafting_table(k: ModelKit) -> void:
	# Four chunky legs.
	for sx: float in [-1.0, 1.0]:
		for sz: float in [-1.0, 1.0]:
			k.box(WOOD_DARK, Vector3(0.13, 0.8, 0.13), Vector3(sx * 0.38, 0.4, sz * 0.38), 0.018)
	# Aprons under the top and stretchers holding the shelf.
	for s: float in [-1.0, 1.0]:
		k.box(WOOD, Vector3(0.64, 0.12, 0.05), Vector3(0, 0.72, s * 0.39), 0.012)
		k.box(WOOD, Vector3(0.05, 0.12, 0.64), Vector3(s * 0.39, 0.72, 0), 0.012)
		k.box(WOOD, Vector3(0.64, 0.06, 0.05), Vector3(0, 0.16, s * 0.39), 0.01)
		k.box(WOOD, Vector3(0.05, 0.06, 0.64), Vector3(s * 0.39, 0.16, 0), 0.01)
	# Lower shelf from three boards, with a couple of logs on it.
	for i in 3:
		k.box(WOOD_LIGHT, Vector3(0.24, 0.03, 0.72), Vector3((i - 1) * 0.245, 0.205, 0), 0.008)
	k.box("bark_log", Vector3(0.12, 0.12, 0.56), Vector3(-0.12, 0.28, 0.02), 0.05)
	k.box("bark_log", Vector3(0.11, 0.11, 0.5), Vector3(0.03, 0.275, -0.03), 0.045)
	k.box("bark_log", Vector3(0.1, 0.1, 0.48), Vector3(-0.05, 0.38, 0.0), 0.04)
	# A thick top from three planks with small gaps.
	for i in 3:
		var x := (i - 1) * 0.334
		k.box(WOOD if i != 1 else WOOD_LIGHT, Vector3(0.33, 0.1, 1.0), Vector3(x, 0.83, 0), 0.016)
	# The crafting grid: nine raised tiles set into a dark frame.
	k.box(WOOD_DARK, Vector3(0.6, 0.02, 0.6), Vector3(0, 0.885, -0.04), 0.01)
	for gx in 3:
		for gz in 3:
			k.box("craft_tile", Vector3(0.17, 0.02, 0.17), Vector3((gx - 1) * 0.185, 0.895, (gz - 1) * 0.185 - 0.04), 0.008)
	# A hammer lying on the top.
	k.rod(WOOD_LIGHT, Vector3(0.34, 0.895, -0.42), Vector3(0.34, 0.895, -0.12), 0.016, 12)
	k.box(STEEL, Vector3(0.14, 0.045, 0.045), Vector3(0.34, 0.9, -0.1), 0.012)
	# A ruler and a pencil along the back.
	k.box("paint:#e6c768", Vector3(0.42, 0.006, 0.045), Vector3(-0.05, 0.884, 0.38), 0.002)
	k.rod("paint:#d9534a", Vector3(0.2, 0.888, 0.4), Vector3(0.38, 0.888, 0.36), 0.008, 8)
	# A vice clamped to the front-left corner.
	k.box(STEEL, Vector3(0.16, 0.08, 0.05), Vector3(-0.3, 0.84, -0.525), 0.01)
	k.box(STEEL, Vector3(0.16, 0.08, 0.04), Vector3(-0.3, 0.84, -0.47), 0.01)
	k.rod(STEEL, Vector3(-0.3, 0.84, -0.55), Vector3(-0.3, 0.84, -0.62), 0.012, 10)
	k.rod(WOOD_DARK, Vector3(-0.38, 0.84, -0.62), Vector3(-0.22, 0.84, -0.62), 0.01, 10)


# --------------------------------------------------------------- window

## A proper window: a frame with a rounded profile, a cross of glazing bars,
## a deep sill that sticks out on both sides, and the glass in the middle.
static func window(k: ModelKit, frame: String, glass: String) -> void:
	var d := 0.25
	var fw := 0.085
	k.box(frame, Vector3(1.0, fw, d), Vector3(0, 1.0 - fw * 0.5, 0), 0.018)
	k.box(frame, Vector3(fw, 1.0 - fw * 2.0, d), Vector3(-0.5 + fw * 0.5, 0.5, 0), 0.018)
	k.box(frame, Vector3(fw, 1.0 - fw * 2.0, d), Vector3(0.5 - fw * 0.5, 0.5, 0), 0.018)
	k.box(frame, Vector3(1.0, fw, d), Vector3(0, fw * 0.5, 0), 0.018)
	# The sill pokes out a little on both sides of the wall.
	k.box(frame, Vector3(1.0, 0.045, d + 0.12), Vector3(0, fw + 0.0225 - 0.01, 0), 0.015)
	# Glazing bars.
	var inner := 1.0 - fw * 2.0
	k.box(frame, Vector3(0.035, inner, 0.07), Vector3(0, 0.5, 0), 0.01)
	k.box(frame, Vector3(inner, 0.035, 0.07), Vector3(0, 0.5 + 0.02, 0), 0.01)
	# Little stops that hold the glass in.
	for s: float in [-1.0, 1.0]:
		k.box(frame, Vector3(inner, 0.02, 0.02), Vector3(0, 1.0 - fw - 0.01, s * 0.016), 0.006)
		k.box(frame, Vector3(inner, 0.02, 0.02), Vector3(0, fw + 0.045 + 0.01, s * 0.016), 0.006)
	k.box(glass, Vector3(inner, inner - 0.04, 0.012), Vector3(0, 0.5 + 0.02, 0), 0.0, 0, false)
