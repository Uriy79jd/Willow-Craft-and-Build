class_name Player
extends CharacterBody3D
## The little explorer. Moves with the on-screen stick (or WASD/arrows when
## testing on a computer), hops up half steps and stairs, and swims.

@export var walk_speed := 4.6
@export var acceleration := 16.0
## Minecraft's jump: up 0.42 blocks a tick, then every tick gravity takes 0.08
## and the air keeps 98% (see _fall). That's a hop 1.25 blocks high and just
## over half a second in the air, snappy rather than floaty.
@export var jump_velocity := 9.0
const FALL_GRAVITY := 32.0
const AIR_DRAG_PER_TICK := 0.98
## In the air you keep your momentum and can only steer a little, like Minecraft.
const AIR_GRIP := 0.25
## Jumping while running gives a little push forward, like a sprint jump.
const SPRINT_JUMP_BOOST := 1.6
@export var step_height := 0.6
## Minecraft sizes: 1.8 m tall, 0.6 m wide, eyes at 1.62 m.
const HEIGHT := 1.8
@export var eye_height := 1.62

## Set by the camera: which way we look, and whether we're in first person.
var face_yaw := 0.0
var face_pitch := 0.0
var first_person := true
## The boy or girl you play as (Settings > Character).
var model: CharacterModel

## Jumped off the ground (sprint: while sprinting), for hunger.
signal jumped(sprint: bool)
## Too hungry to sprint (food at 6 or below), like Minecraft.
var can_sprint := true
## Lying down (asleep in a bed) or dead: no moving or jumping.
var frozen := false

## Stick input: x = right, y = down/back (same as Input.get_vector).
var move_input := Vector2.ZERO
var camera: Camera3D
var world: World
## Minecraft-style movement modes.
var sprinting := false
var crouching := false
## Creative mode only: double-tap Jump to fly, Jump to go up, Crouch to go down.
var flying := false
## Held down while flying: go down (only while the button is held).
var descending := false
## Hop up one-block steps by walking into them (touch only).
var auto_jump := true
@export var sprint_speed := 6.6
## Minecraft's creative flying: about 10.9 blocks a second, 21.6 sprinting,
## with momentum that drifts to a stop (air drag 0.91 a tick) when you let go.
## Up and down: 7.5 blocks a second, settling quickly (drag 0.6 a tick).
@export var fly_speed := 10.92
const FLY_SPRINT_SPEED := 21.6
const FLY_DRAG_PER_TICK := 0.91
const FLY_RISE_SPEED := 7.5
const FLY_RISE_DRAG_PER_TICK := 0.6

var _target: Variant = null
var _stop_distance := 0.4
var _on_arrive := Callable()
var _stuck_time := 0.0
var _want_jump := false
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)

@onready var visual: Node3D = $Visual


func _ready() -> void:
	model = CharacterModel.new()
	model.name = "Character"
	visual.add_child(model)
	# The model is drawn 32 Minecraft pixels tall; grow it to a full 1.8 m.
	visual.scale = Vector3.ONE * (HEIGHT / CharacterModel.MODEL_HEIGHT)
	model.set_kind(CharacterModel.chosen())
	Saves.settings_changed.connect(_on_settings_changed)


func _on_settings_changed() -> void:
	if model != null and model.kind != CharacterModel.chosen():
		model.set_kind(CharacterModel.chosen())
		if camera is CameraRig:
			(camera as CameraRig).refresh_player_visibility()


## Walks to a point; calls `on_arrive` when within `stop_distance` metres.
func walk_to(point: Vector3, stop_distance := 0.4, on_arrive := Callable()) -> void:
	_target = point
	_stop_distance = stop_distance
	_on_arrive = on_arrive
	_stuck_time = 0.0


func cancel_walk() -> void:
	_target = null
	_on_arrive = Callable()


func jump() -> void:
	_want_jump = true


func toggle_fly() -> void:
	flying = Game.is_creative() and not flying
	crouching = false
	descending = false
	velocity.y = 0.0


## True while Jump is held (on screen, controller or keyboard).
var jump_held := false

## In water (feet and a bit), with the head under too, and sprint-swimming.
var swimming := false
var head_under := false
var swim_sprinting := false
## Water numbers from Minecraft's (0.02 a tick pull, 0.8 drag a tick), so you
## sink and rise at its pace: about 1 block a second down, 2.4 up.
const SWIM_SINK := -1.0
const SWIM_UP := 2.4
const SWIM_SPEED := 2.2
const SWIM_SPRINT_SPEED := 5.6
const WATER_DRAG_PER_TICK := 0.8
const WATER_GRIP := 0.45


func distance_to_flat(point: Vector3) -> float:
	return Vector2(point.x - global_position.x, point.z - global_position.z).length()


## A quick squash-and-stretch, used for swings and shakes.
var _knock_left := 0.0


## Pushes you away (a bee sting). There's no health yet, so this is the sting.
func knock(push: Vector3) -> void:
	velocity += push
	_knock_left = 0.35
	if flying:
		return
	velocity.y = maxf(velocity.y, 3.6)


func punch() -> void:
	if camera is CameraRig and (camera as CameraRig).held != null:
		(camera as CameraRig).held.swing()
	if model != null:
		model.swing()


func _physics_process(delta: float) -> void:
	# With a menu open the world takes no input (A / Cross picks in the menu
	# instead of jumping).
	var pad := Vector2.ZERO if Game.ui_open else Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var input := (move_input + pad).limit_length(1.0)
	if frozen:
		input = Vector2.ZERO
	var dir := Vector3.ZERO
	if input.length() > 0.05:
		cancel_walk()
		var basis := camera.global_basis if camera else Basis()
		var forward := Vector3(-basis.z.x, 0, -basis.z.z).normalized()
		var right := Vector3(basis.x.x, 0, basis.x.z).normalized()
		dir = right * input.x + forward * -input.y
	elif _target != null:
		var to: Vector3 = _target - global_position
		to.y = 0
		if to.length() <= _stop_distance:
			var callback := _on_arrive
			cancel_walk()
			if callback.is_valid():
				callback.call()
		else:
			dir = to.normalized() * clampf(to.length(), 0.35, 1.0)

	if flying and not Game.is_creative():
		flying = false
	swimming = not flying and world != null and world.is_water(global_position + Vector3.UP * 0.5)
	head_under = world != null and world.is_water(global_position + Vector3.UP * eye_height)
	if not swimming:
		swim_sprinting = false
	_water_sounds(swimming, delta)
	var jumping := not Game.ui_open and not frozen and (_want_jump or jump_held or Input.is_action_pressed("jump"))
	# Like Minecraft on a phone or console: a small push walks, pushing the
	# stick all the way forward runs. Ease off and you're back to walking.
	if input.length() > 0.92 and input.y < -0.7 and not crouching:
		sprinting = true
	elif input.length() < 0.6 or input.y > -0.3:
		sprinting = false
	if not can_sprint and not flying:
		sprinting = false
	var speed := walk_speed
	if flying:
		speed = FLY_SPRINT_SPEED if sprinting else fly_speed
	elif crouching:
		speed = walk_speed * 0.35
	elif sprinting:
		speed = sprint_speed
	var target_velocity := dir * speed * (SWIM_SPEED / walk_speed if swimming else 1.0)
	# Sprint underwater to swim like Minecraft: fast, lying flat, heading
	# wherever you look (up, down or along).
	if swimming and head_under and sprinting and dir.length() > 0.5:
		swim_sprinting = true
	elif not sprinting or dir.length() < 0.3 or not swimming:
		swim_sprinting = false
	if swim_sprinting:
		target_velocity = dir.normalized() * SWIM_SPRINT_SPEED * cos(face_pitch)
	# Just after a knock (a bee sting) you slide back before you can steer again.
	_knock_left -= delta
	var grip := acceleration * (0.15 if _knock_left > 0.0 else 1.0)
	if not is_on_floor() and not flying and not swimming and _hover_left <= 0.0:
		grip *= AIR_GRIP
	elif swimming:
		grip *= WATER_GRIP
	if flying:
		# Glide: speed builds up and drifts away the way Minecraft's does.
		var keep := pow(FLY_DRAG_PER_TICK, delta * 20.0)
		var flat_target := Vector2(target_velocity.x, target_velocity.z)
		if _knock_left > 0.0:
			flat_target = Vector2(velocity.x, velocity.z)
		velocity.x = flat_target.x + (velocity.x - flat_target.x) * keep
		velocity.z = flat_target.y + (velocity.z - flat_target.y) * keep
	else:
		velocity.x = move_toward(velocity.x, target_velocity.x, grip * delta)
		velocity.z = move_toward(velocity.z, target_velocity.z, grip * delta)
	if flying:
		var rise := 0.0
		if jumping:
			rise += 1.0
		if descending:
			rise -= 1.0
		var keep_y := pow(FLY_RISE_DRAG_PER_TICK, delta * 20.0)
		velocity.y = rise * FLY_RISE_SPEED + (velocity.y - rise * FLY_RISE_SPEED) * keep_y
		if is_on_floor() and descending:
			flying = false
			descending = false
	elif swimming:
		# Minecraft's water: thick and slow. You drift down gently, hold Jump to
		# swim up (at the top you bob with your head out), hold Crouch to dive,
		# and sprint to swim fast the way you look. At the edge, Jump climbs out.
		var target_y := SWIM_SINK
		if swim_sprinting:
			target_y = sin(face_pitch) * SWIM_SPRINT_SPEED
		elif jumping:
			target_y = SWIM_UP
		elif descending:
			target_y = -SWIM_UP
		var drag := pow(WATER_DRAG_PER_TICK, delta * 20.0)
		velocity.y = target_y + (velocity.y - target_y) * drag
		if jumping and is_on_wall() and dir.length() > 0.1:
			velocity.y = maxf(velocity.y, 4.2)
	elif not is_on_floor():
		if _hover_left > 0.0:
			velocity.y = 0.0 # stepping up: carried level onto the step
		else:
			_fall(delta)
	elif jumping:
		velocity.y = jump_velocity
		jumped.emit(sprinting and dir.length() > 0.1)
		if sprinting and dir.length() > 0.1:
			var push := dir.normalized() * SPRINT_JUMP_BOOST
			velocity.x += push.x
			velocity.z += push.z
	if not jumping or not swimming:
		_want_jump = false
	if flying:
		_want_jump = false

	_keep_on_edge(delta)
	_step_up(dir, delta)
	var before := global_position
	var was_on_floor := is_on_floor()
	move_and_slide()
	_hover_track(before, delta)
	# Walking down a slab or a stair, the floor snap drops you at once; ease
	# the camera down after you the same way it eases up.
	if was_on_floor and is_on_floor() and not flying and before.y - global_position.y > 0.1:
		step_offset = clampf(step_offset + before.y - global_position.y, -step_height * 2.0, step_height * 2.0)
	_landing_sound()
	step_offset = move_toward(step_offset, 0.0, STEP_EASE_SPEED * delta)
	_auto_jump(dir)
	_check_stuck(delta)
	_animate(delta)


## Minecraft's falling, smoothed over our frames: gravity of 0.08 blocks a
## tick per tick, then 2% air drag each tick (so a long fall tops out).
func _fall(delta: float) -> void:
	velocity.y = (velocity.y - FALL_GRAVITY * delta) * pow(AIR_DRAG_PER_TICK, delta * 20.0)


## Crouching keeps you from walking off an edge, like sneaking in Minecraft:
## a step that would leave nothing under your feet is stopped, one direction
## at a time, so you can still slide along the edge.
func _keep_on_edge(delta: float) -> void:
	if not crouching or flying or not is_on_floor() or velocity.y > 0.0:
		return
	var drop := Vector3.DOWN * (step_height + 0.05)
	var dx := Vector3(velocity.x * delta, 0, 0)
	var dz := Vector3(0, 0, velocity.z * delta)
	if dx.length() > 0.0 and not test_move(global_transform.translated(dx * 1.5), drop):
		velocity.x = 0.0
		dx = Vector3.ZERO
	if dz.length() > 0.0 and not test_move(global_transform.translated(dz * 1.5), drop):
		velocity.z = 0.0
		dz = Vector3.ZERO
	if (dx + dz).length() > 0.0 and not test_move(global_transform.translated((dx + dz) * 1.5), drop):
		velocity.x = 0.0
		velocity.z = 0.0


## Lets the player walk up slabs, stairs and anything up to 0.6 high
## without jumping, like Minecraft. It looks ahead before moving: if your feet
## would bump something low with room above it, you're lifted onto it first,
## so you keep your speed instead of stopping at the edge. The lift happens to
## the body at once (like Minecraft's), but the camera and your model ease up
## over a moment (step_offset), so going up a staircase is smooth.
const STEP_EASE_SPEED := 4.5
const STEP_PROBE := 0.32 # a touch more than the body's radius
var step_offset := 0.0


## After a lift you're carried level (no falling, no floor snap pulling you
## back down) until your middle is over the step, then you settle onto it.
var _hover_left := 0.0
var _hover_dist := 0.0
var _snap_length := -1.0


func _hover_track(before: Vector3, delta: float) -> void:
	if _hover_left <= 0.0:
		return
	_hover_left -= delta
	_hover_dist -= Vector2(global_position.x - before.x, global_position.z - before.z).length()
	if _hover_dist <= 0.0 or is_on_floor() or Vector2(velocity.x, velocity.z).length() < 0.05:
		_hover_left = 0.0
	if _hover_left <= 0.0:
		floor_snap_length = _snap_length


func _step_up(dir: Vector3, delta: float) -> void:
	if _snap_length < 0.0:
		_snap_length = floor_snap_length
	if _hover_left > 0.0:
		return
	if flying or swimming or not is_on_floor() or velocity.y > 0.5:
		return
	var flat := Vector3(velocity.x, 0.0, velocity.z)
	if flat.length() < 0.2:
		if dir.length() < 0.1:
			return
		flat = dir.normalized() * 0.2
	var ahead := flat.normalized() * maxf(flat.length() * delta * 2.0, 0.12)
	var hit := KinematicCollision3D.new()
	# Blocked at the feet?
	if not test_move(global_transform, ahead, hit):
		return
	if absf(hit.get_normal().y) > 0.7:
		return # that's floor, not a step
	# Room to go up and then on?
	var lift := Vector3.UP * step_height
	if test_move(global_transform, lift):
		return
	var raised := global_transform.translated(lift)
	if test_move(raised, ahead):
		return
	# How high is the step really? Reach in until your middle is over it (a
	# rounded foot would only catch its edge) and drop back down onto it.
	var probe := flat.normalized() * (STEP_PROBE + ahead.length())
	var block := KinematicCollision3D.new()
	if test_move(raised, probe, block):
		probe = block.get_travel()
	var over := raised.translated(probe)
	var down := KinematicCollision3D.new()
	if not test_move(over, Vector3.DOWN * step_height, down):
		return # nothing there to stand on
	var rise := step_height - down.get_travel().length()
	if rise < 0.05:
		return
	global_position.y += rise + 0.01
	step_offset = clampf(step_offset - rise, -step_height * 2.0, step_height * 2.0)
	velocity.y = 0.0
	_hover_left = 0.5
	_hover_dist = probe.length()
	floor_snap_length = 0.0


## Minecraft's auto-jump for touch screens: walk into a one-block step and you
## hop up it. (Off with a controller, like on consoles.)
func _auto_jump(dir: Vector3) -> void:
	if not auto_jump or Controls.has_controller() or flying or crouching:
		return
	if dir.length() < 0.3 or not is_on_floor() or not is_on_wall():
		return
	var ahead := dir.normalized() * 0.35
	# Blocked at foot level, but clear one block up (and room for your head).
	if test_move(global_transform, ahead) and not test_move(global_transform.translated(Vector3.UP * 1.05), ahead):
		velocity.y = jump_velocity


func _check_stuck(delta: float) -> void:
	if _target == null:
		return
	if Vector2(velocity.x, velocity.z).length() < 0.4:
		_stuck_time += delta
		if _stuck_time > 1.2:
			cancel_walk()
	else:
		_stuck_time = 0.0


func _animate(delta: float) -> void:
	var flat := Vector2(velocity.x, velocity.z)
	visual.position.y = step_offset
	if model != null:
		model.swim = swim_sprinting
		model.paddle = swimming and not is_on_floor()
		model.update(delta, velocity, face_yaw, face_pitch, crouching and not flying, first_person)
	# A footstep every 1.7 blocks walked, Minecraft's pace.
	if flat.length() > 0.2 and is_on_floor() and not flying:
		_step_distance += flat.length() * delta
		if _step_distance >= STEP_EVERY:
			_step_distance -= STEP_EVERY
			_footstep()


var _was_swimming := false
var _was_on_floor := true
var _fall_speed := 0.0
var _swim_distance := 0.0


## A splash going into water and soft strokes while you swim, like Minecraft.
func _water_sounds(swimming: bool, delta: float) -> void:
	if swimming and not _was_swimming and velocity.y < -2.0:
		Sound.play(&"splash", global_position, clampf(-velocity.y * 0.6 - 6.0, -6.0, 0.0), 0.1)
	if swimming:
		_swim_distance += Vector3(velocity.x, velocity.y * 0.5, velocity.z).length() * delta
		if _swim_distance > 2.2:
			_swim_distance = 0.0
			Sound.play(&"swim", global_position, -4.0, 0.12)
	_was_swimming = swimming


## A landing thump on whatever's underfoot after a fall.
func _landing_sound() -> void:
	var on_floor := is_on_floor()
	if on_floor and not _was_on_floor and not _was_swimming:
		# Like Minecraft: a hop lands with a footstep, a real drop with a thump.
		if _fall_speed > 13.0:
			Sound.block(_ground_group(), &"land", global_position, clampf(_fall_speed - 18.0, -6.0, 2.0))
		elif _fall_speed > 3.0:
			Sound.block(_ground_group(), &"step", global_position, 0.0)
	if not on_floor:
		_fall_speed = maxf(-velocity.y, 0.0)
	_was_on_floor = on_floor


const STEP_EVERY := 1.7
var _step_distance := 0.0


## The sound set of what's underfoot (a built piece or a ground block).
func _ground_group() -> StringName:
	var feet := global_position
	var cell := Vector3i(floori(feet.x), floori(feet.y - 0.1), floori(feet.z))
	var on_piece: StringName = world.build.item_at(cell)
	if on_piece != &"":
		return Sound.group_for_item(on_piece)
	return Sound.group_for_block(world.block_at(world.cell_of(feet + Vector3.DOWN * 0.2)))


## One footstep, sounding like whatever is underfoot.
func _footstep() -> void:
	if world == null:
		return
	Sound.block(_ground_group(), &"step", global_position, -3.0 if crouching else (1.0 if sprinting else 0.0))
