class_name Vitals
extends Node
## Health and hunger, worked out the way Minecraft does, one tick (1/20 s) at
## a time. Only survival uses them; in creative nothing hurts you and you
## never get hungry.
##
## Health: 20 points (10 hearts). Hurt, you can't be hurt again by a weaker
## hit for half a second. A fall hurts 1 point for every block past 3.
## Hunger: 20 points (10 drumsticks in Minecraft, little apples here) and a
## hidden "saturation" store that runs down first. Effort builds up
## "exhaustion"; every 4 of it takes a point of saturation, or of food when
## saturation is gone.
## - Full (food 20) with saturation left: heal fast, 1 point every half second.
## - Food 18 or more: heal 1 point every 4 seconds.
## - Food 6 or less: too hungry to sprint.
## - Food 0: lose 1 point every 4 seconds, down to half a heart.

signal changed
signal hurt(amount: float)
signal healed
signal died

const TICK := 1.0 / 20.0
const MAX_HEALTH := 20.0
const MAX_FOOD := 20
const START_SATURATION := 5.0
const SAFE_FALL := 3.0
const INVULNERABLE := 0.5 # 10 ticks

## Exhaustion for each thing you do (Minecraft's numbers).
const EXHAUST_SPRINT_PER_M := 0.1
const EXHAUST_SWIM_PER_M := 0.01
const EXHAUST_JUMP := 0.05
const EXHAUST_SPRINT_JUMP := 0.2
const EXHAUST_ATTACK := 0.1
const EXHAUST_BREAK := 0.005
const EXHAUST_HURT := 0.1
const EXHAUST_HEAL := 6.0

var player: Player
var health := MAX_HEALTH
var food := MAX_FOOD
var saturation := START_SATURATION
var exhaustion := 0.0
var dead := false
## How far you've fallen since you last stood on something (blocks).
var fall_distance := 0.0
## Where the last hit came from (a point, or null) and what it was, for the
## hurt camera and the "You died!" screen.
var last_from: Variant = null
var last_cause := ""

var _tick_left := 0.0
var _heal_timer := 0
var _starve_timer := 0
var _invulnerable := 0.0
var _last_hit := 0.0
var _last_pos := Vector3.ZERO
var _had_pos := false


func setup(p: Player) -> void:
	player = p
	player.jumped.connect(func(sprint: bool) -> void: exhaust(EXHAUST_SPRINT_JUMP if sprint else EXHAUST_JUMP))
	_had_pos = false


func active() -> bool:
	return not Game.is_creative()


func exhaust(amount: float) -> void:
	if not active() or dead:
		return
	exhaustion = minf(exhaustion + amount, 40.0)


## Hurts you (does nothing in creative or while dead). `from` pushes you
## away from a point, like a hit from a monster. Returns true if it hurt.
func damage(amount: float, from: Variant = null, cause := "") -> bool:
	if dead or not active() or amount <= 0.0:
		return false
	var dealt := amount
	if _invulnerable > 0.0:
		# A stronger hit during the short safe time only adds the difference.
		if amount <= _last_hit:
			return false
		dealt = amount - _last_hit
	else:
		_invulnerable = INVULNERABLE
	_last_hit = amount
	last_from = from
	last_cause = cause
	health = maxf(0.0, health - dealt)
	exhaust(EXHAUST_HURT)
	if from is Vector3 and player != null:
		var away := player.global_position - (from as Vector3)
		away.y = 0.0
		if away.length() < 0.01:
			away = Vector3(randf_range(-1, 1), 0, randf_range(-1, 1))
		player.knock(away.normalized() * 7.0)
	hurt.emit(dealt)
	changed.emit()
	if health <= 0.0:
		dead = true
		died.emit()
	return true


func heal(amount: float) -> void:
	if dead:
		return
	var before := health
	health = minf(MAX_HEALTH, health + amount)
	if health > before:
		healed.emit()
		changed.emit()


## Eats a food: fills hunger and saturation (saturation never above food).
func eat(nutrition: int, sat: float) -> void:
	food = mini(MAX_FOOD, food + nutrition)
	saturation = minf(float(food), saturation + sat)
	changed.emit()


func can_eat() -> bool:
	return active() and not dead and food < MAX_FOOD


## Back to full, after respawning (or starting fresh).
func reset() -> void:
	health = MAX_HEALTH
	food = MAX_FOOD
	saturation = START_SATURATION
	exhaustion = 0.0
	fall_distance = 0.0
	dead = false
	_invulnerable = 0.0
	_heal_timer = 0
	_starve_timer = 0
	_had_pos = false
	changed.emit()


func _physics_process(delta: float) -> void:
	if player == null or dead:
		return
	_invulnerable = maxf(0.0, _invulnerable - delta)
	var pos := player.global_position
	var moved := pos - _last_pos if _had_pos else Vector3.ZERO
	_last_pos = pos
	_had_pos = true
	if moved.length() > 5.0:
		moved = Vector3.ZERO # a teleport, not a walk
	_track_fall(moved)
	if not active():
		return
	var flat := Vector2(moved.x, moved.z).length()
	if player.swimming:
		exhaust(EXHAUST_SWIM_PER_M * moved.length())
	elif player.sprinting and not player.flying:
		exhaust(EXHAUST_SPRINT_PER_M * flat)
	player.can_sprint = food > 6
	_tick_left += delta
	while _tick_left >= TICK:
		_tick_left -= TICK
		_tick()


## Like Minecraft: the drop adds up while you go down; standing on something
## turns it into damage; water, flying and climbing out of water reset it.
func _track_fall(moved: Vector3) -> void:
	if player.flying or player.swimming or Game.is_creative():
		fall_distance = 0.0
		return
	if player.is_on_floor():
		if fall_distance > SAFE_FALL:
			var hit := ceilf(fall_distance - SAFE_FALL)
			if hit > 0.0:
				damage(hit, null, "fell from a high place")
		fall_distance = 0.0
	elif moved.y < 0.0:
		fall_distance += -moved.y


func _tick() -> void:
	while exhaustion >= 4.0:
		exhaustion -= 4.0
		if saturation > 0.0:
			saturation = maxf(0.0, saturation - 1.0)
		else:
			food = maxi(0, food - 1)
		changed.emit()
	if food >= MAX_FOOD and saturation > 0.0 and health < MAX_HEALTH:
		_heal_timer += 1
		if _heal_timer >= 10:
			var use := minf(saturation, 6.0)
			heal(use / 6.0)
			exhaust(use)
			_heal_timer = 0
	elif food >= 18 and health < MAX_HEALTH:
		_heal_timer += 1
		if _heal_timer >= 80:
			heal(1.0)
			exhaust(EXHAUST_HEAL)
			_heal_timer = 0
	elif food <= 0:
		_starve_timer += 1
		if _starve_timer >= 80:
			if health > 1.0:
				damage(1.0, null, "starved")
			_starve_timer = 0
	else:
		_heal_timer = 0


func save_state() -> Dictionary:
	return { "health": health, "food": food, "saturation": saturation, "exhaustion": exhaustion }


func restore_state(data: Dictionary) -> void:
	health = clampf(float(data.get("health", MAX_HEALTH)), 0.5, MAX_HEALTH)
	food = clampi(int(data.get("food", MAX_FOOD)), 0, MAX_FOOD)
	saturation = clampf(float(data.get("saturation", START_SATURATION)), 0.0, float(food))
	exhaustion = float(data.get("exhaustion", 0.0))
	changed.emit()
